#!/usr/bin/env python3
"""Run a portable Flagsmith MVP Fit Check from an application repository."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from lib.config import ARMS, Config, load
from lib.evidence import native_results, simulate, simulate_remote, snapshot
from lib.flagsmith_admin import Admin, settings
from lib.method import (
    PHASES,
    budget,
    bundle_history,
    counts,
    gap_persists,
    outcome,
    plan,
)
from lib.report import LABELS, metric_table, write_report
from lib.runlog import RunLog, now, timestamp
from lib.stats import sample_problem

ROOT = Path(__file__).resolve().parents[1]


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("sample size must be positive")
    return number


def parse() -> argparse.Namespace:
    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument(
        "--config", type=Path, help="app config (default: ./fitcheck.yaml)"
    )
    common.add_argument(
        "--run-dir",
        type=Path,
        help="local cohort history (default: .runs/mvp-fit-check)",
    )
    common.add_argument(
        "--dry-run", action="store_true", help="simulate offline; never call Flagsmith"
    )
    common.add_argument(
        "--environment", help="Flagsmith base environment (default: Development)"
    )
    common.add_argument(
        "--env-file",
        type=Path,
        help="optional local credentials file (default: ./.env)",
    )
    common.add_argument(
        "--live",
        action="store_true",
        help="use observed app traffic instead of simulated traffic",
    )
    common.add_argument(
        "--confirm-remote",
        action="store_true",
        help="confirm the named Flagsmith project and environment for this remote write",
    )
    parser = argparse.ArgumentParser(description=__doc__, parents=[common])
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, description: str) -> argparse.ArgumentParser:
        return commands.add_parser(name, parents=[common], help=description)

    add("init", "copy the commented config template")
    cost = add("budget", "estimate traffic and requests before contacting Flagsmith")
    cost.add_argument("--phase", choices=(*PHASES, "all"), default="all")
    cost.add_argument("--n", type=positive, help="override the sample per round")
    cost.add_argument("--request-limit", type=positive, default=50_000)
    setup = add(
        "setup", "create namespaced flags and optionally clone B/C from the base"
    )
    setup.add_argument("--lanes", action="store_true")
    run = add("run", "start one round, or rehearse the entire method offline")
    run.add_argument("--phase", choices=(*PHASES, "all"), required=True)
    run.add_argument("--piece")
    run.add_argument("--lane", type=str.lower, choices=ARMS, default="a")
    run.add_argument("--n", type=positive)
    run.add_argument(
        "--local-results",
        action="store_true",
        help="allow a live round without a warehouse",
    )
    results = add(
        "results", "read evidence and optionally close enrollment or finalize the round"
    )
    results.add_argument("--round", required=True, dest="round_id")
    results.add_argument(
        "--refresh",
        action="store_true",
        help="request a native Flagsmith results refresh",
    )
    results.add_argument(
        "--snapshot", type=Path, help="read a live cohort's JSON export from your app"
    )
    results.add_argument(
        "--stop-enrollment",
        action="store_true",
        help="stop new exposure before draining outcomes",
    )
    results.add_argument(
        "--finalize",
        action="store_true",
        help="freeze sufficiently sampled live or SDK evidence",
    )
    pin = add("pin", "carry a qualified swap forward into that lane")
    pin.add_argument("--lane", type=str.lower, choices=ARMS, required=True)
    pin.add_argument("--piece", required=True)
    pin.add_argument("--value", choices=ARMS, required=True)
    results.add_argument(
        "--abort",
        action="store_true",
        help="close an interrupted round without a decision",
    )
    report = add("report", "write the verdict and supporting round evidence")
    report.add_argument("--output", type=Path, default=Path("mvp-fit-report.md"))

    args = parser.parse_args()
    args.explicit_environment = hasattr(args, "environment")
    defaults = {
        "config": Path("fitcheck.yaml"),
        "run_dir": Path(".runs/mvp-fit-check"),
        "environment": "Development",
        "dry_run": False,
        "live": False,
        "confirm_remote": False,
        "env_file": Path(".env"),
    }
    for key, value in defaults.items():
        if not hasattr(args, key):
            setattr(args, key, value)
    if args.live and args.dry_run:
        parser.error("--live and --dry-run are mutually exclusive.")
    if args.command in ("run", "budget") and args.live and args.n is not None:
        parser.error("Set live sample sizes in fitcheck.yaml before the bundle round.")
    if args.command == "run" and args.local_results and not args.live:
        parser.error("--local-results requires --live.")
    if args.command == "results":
        if args.abort and (
            args.dry_run
            or args.snapshot
            or args.refresh
            or args.finalize
            or args.stop_enrollment
        ):
            parser.error("Use --abort by itself on a remote round.")
        if args.dry_run and (args.refresh or args.finalize):
            parser.error(
                "Offline rehearsal rounds finalize automatically and cannot be refreshed."
            )
        if args.snapshot and (not args.live or args.refresh):
            parser.error(
                "--snapshot requires --live and cannot be used with --refresh."
            )
        if args.stop_enrollment and (not args.live or args.finalize):
            parser.error(
                "Use --stop-enrollment with --live in a separate call before --finalize."
            )
    return args


def authorize_write(args: argparse.Namespace, config: Config) -> None:
    mutates = args.command in ("setup", "run", "pin") or (
        args.command == "results"
        and (args.refresh or args.finalize or args.stop_enrollment or args.abort)
    )
    if args.dry_run or not mutates:
        return
    if not args.explicit_environment or not args.confirm_remote:
        raise ValueError(
            f"Confirm the remote operation on {config.project} with an explicit --environment and --confirm-remote."
        )
    if (
        args.environment.casefold() == "production"
        and not args.live
        and args.command != "setup"
    ):
        raise ValueError("Run SDK simulations in a test environment.")


def remote(
    args: argparse.Namespace, config: Config, lane: str = "a"
) -> tuple[Admin, dict, dict]:
    credentials = settings(args.env_file)
    admin = Admin(config, credentials)
    return admin, admin.environment(args.environment, lane), credentials


def verify_target(admin: Admin, env: dict, row: dict) -> None:
    if admin.target(env) != row["target"]:
        raise ValueError("The Flagsmith target does not match the recorded round.")


def setup(args: argparse.Namespace, config: Config) -> None:
    if args.lanes and args.environment.casefold() == "production":
        raise ValueError("Use a staging base environment when cloning lanes.")
    print(
        f"{'Offline plan for' if args.dry_run else 'Provisioning'} {config.project}/{args.environment}:"
    )
    print(
        "  Flags: "
        + ", ".join(
            [
                config.flow_flag,
                config.plan_flag,
                *(config.piece_flag(piece) for piece in config.pieces),
            ]
        )
    )
    if args.lanes:
        print("  Lane B and C each use an isolated clone of the base environment.")
    if args.dry_run:
        return
    admin, _, _ = remote(args, config)
    admin.features(create=True)
    if args.lanes:
        for lane in ("b", "c"):
            admin.environment(args.environment, lane, clone=True)


def run_round(
    args: argparse.Namespace,
    config: Config,
    log: RunLog,
    phase: str,
    piece=None,
    lane="a",
) -> dict:
    with log.lock(lane):
        rows = log.rounds()
        row = plan(config, rows, phase, piece, lane, args.n)
        if args.live:
            if any("evidence_mode" not in previous for previous in rows):
                raise ValueError("Start a fresh live run with a locked live plan.")
            live = config.live
            sample_key = row["id"] if phase == "confirm" else phase
            row.update(
                n=live.samples[sample_key],
                meaningful_lift=live.meaningful_lift,
                conversion_window_seconds=live.conversion_window_seconds,
                evidence_mode="app" if args.local_results else "native",
            )
        # Repeatable dry runs, distinct identities for every independently sampled remote round.
        suffix = row["id"] if args.dry_run else uuid4().hex[:12]
        row.update(
            config=config.digest,
            source=log.source,
            started=now(),
            cohort=f"{config.prefix}-{suffix}",
            status="starting",
        )
        if args.dry_run:
            row.update(
                outcomes=simulate(config, row),
                status="final",
                evidence="local simulated event counts",
            )
        else:
            admin, environment, credentials = remote(args, config, lane)
            key = f"FLAGSMITH_ENV_KEY_{lane.upper()}"
            if not args.live and not credentials.get(key):
                raise ValueError(f"Set {key} before starting an SDK simulation.")
            scope = sha256(
                f"{admin.base}:{admin.project_path}:{args.environment.casefold()}".encode()
            ).hexdigest()
            target = admin.target(environment)
            if any(
                previous["scope"] != scope
                or (previous["lane"] == lane and previous["target"] != target)
                for previous in rows
            ):
                raise ValueError(
                    "Use the recorded Flagsmith project and environments or a new --run-dir."
                )
            row.update(scope=scope, target=target)
            log.save(row)
            admin.start(
                environment,
                row,
                log.save,
                require_native=args.live and not args.local_results,
                app_results=args.local_results,
            )
            if not args.live:
                row.update(
                    outcomes=simulate_remote(config, row, admin, credentials),
                    evidence="local simulated SDK event counts",
                )
            row["status"] = "collecting"
        if row["status"] == "final":
            row["decision"] = outcome(row, config.seed)
        log.save(row)
        return row


def pin(
    config: Config,
    log: RunLog,
    args: argparse.Namespace,
    lane: str,
    piece: str,
    value: str,
) -> None:
    with log.lock(lane):
        row = log.get(f"swap-{lane}-{piece}")
        if (
            row["status"] != "final"
            or value == lane
            or value != outcome(row, config.seed)["winner"]
        ):
            raise ValueError(
                "A pin requires a finalized swap with a qualifying treatment."
            )
        if row.get("pin") == value:
            print(f"Lane {lane.upper()} already records {piece} = {value}.")
            return
        if any(
            (later["lane"] == lane or later["phase"] == "faceoff")
            and later["started"] > row["started"]
            for later in log.rounds()
        ):
            raise ValueError("Only the most recent swap in a lane can be pinned.")
        if not args.dry_run:
            admin, environment, _ = remote(args, config, lane)
            verify_target(admin, environment, row)
            admin.pin(environment, piece, value)
        row["pin"] = value
        log.save(row)
    print(f"Lane {lane.upper()} pinned {piece} = {value}.")


def dry_pipeline(args: argparse.Namespace, config: Config, log: RunLog) -> None:
    if log.rounds():
        raise ValueError(
            "The full rehearsal requires an empty --run-dir. Use individual phases to continue an existing run."
        )

    def perform(phase: str, piece=None, lane="a") -> dict:
        row = run_round(args, config, log, phase, piece, lane)
        print(f"{row['id']}: {row['n']:,} simulated visitors")
        if phase == "ablate":
            return {"winner": gap_persists(row, config.seed)}
        return outcome(row, config.seed)

    pick = perform("bundle")
    for _ in range(2):
        if pick["winner"]:
            break
        pick = perform("confirm")
    if pick["winner"]:
        for piece in config.pieces:
            if not perform("ablate", piece)["winner"]:
                break
    else:
        print(
            "Bundle still inconclusive after confirmation. Ablation has no established gap."
        )
    for lane in ARMS:
        for piece in config.pieces:
            pick = perform("swap", piece, lane)
            if (winner := pick["winner"]) not in (None, lane):
                pin(config, log, args, lane, piece, winner)
    perform("faceoff")
    print(
        "Run report --dry-run with the same config and --run-dir to write the verdict."
    )


def results(args: argparse.Namespace, config: Config, log: RunLog) -> None:
    initial = log.get(args.round_id)
    with log.lock(initial["lane"]):
        row = log.get(args.round_id)
        if args.abort:
            if row["status"] in ("final", "closing", "aborted"):
                raise ValueError(
                    "Abort requires an open round before its decision is frozen."
                )
            admin, environment, _ = remote(args, config, row["lane"])
            verify_target(admin, environment, row)
            admin.finish(environment, row, recover=True)
            row.update(status="aborted", aborted=now())
            log.save(row)
            print(
                "Round aborted. Keep this history and use a fresh --run-dir and cohort."
            )
            return
        if row["status"] == "aborted":
            raise ValueError(
                "This round was aborted. Use a fresh --run-dir and cohort."
            )
        if row["status"] == "final":
            if args.snapshot or args.refresh or args.stop_enrollment:
                raise ValueError("This round is finalized. Its evidence is frozen.")
        elif row["status"] == "starting":
            raise ValueError(
                "This round did not finish starting or sending traffic. Inspect the environment, then use results --abort."
            )
        elif not args.dry_run:
            read_remote(args, config, log, row)
    if row["status"] == "final" and row.get("outcomes"):
        print(metric_table(config, row))
    elif args.live:
        exposures = row.get("exposures_seen", 0)
        print(
            f"Round {row['id']} ({row['cohort']}) · {row['status']}. Recorded exposures: {exposures:,}. Decisions remain sealed until finalization."
        )
    elif row.get("outcomes"):
        print(metric_table(config, row))
    else:
        print(
            f"Round {row['id']} ({row['cohort']}) is collecting. Results are pending."
        )
    if row["status"] != "final":
        print(f"Planned sample: {row['n']:,}.")
    if row["phase"] in ("bundle", "confirm") and row["status"] == "final":
        history = bundle_history(log.rounds())
        if (
            row["id"] == history[-1]["id"]
            and len(history) < 3
            and not outcome(row, config.seed)["winner"]
        ):
            print("Inconclusive comparison. Use a fresh confirm cohort.")


def read_remote(
    args: argparse.Namespace, config: Config, log: RunLog, row: dict
) -> None:
    admin, environment, _ = remote(args, config, row["lane"])
    verify_target(admin, environment, row)
    if row["status"] == "closing":
        if not args.finalize or args.snapshot or args.refresh:
            raise ValueError(
                "Retry results --finalize to close the round with the frozen evidence."
            )
        finish_round(admin, environment, log, row)
        return
    if args.live:
        read_live(args, config, log, row, admin, environment)
        return
    if row.get("experiment") is not None:
        native = native_results(config, admin, environment, row, args.refresh)
        if native:
            values, inference = native
            current = row.get("outcomes")
            # The full SDK simulation is known locally. Partial ingestion must not replace it.
            matches = current is not None and all(
                all(
                    values[arm][key] == current[arm][key]
                    for key in ("n", "success", "steps")
                )
                for arm in ARMS
            )
            if matches:
                row.update(
                    outcomes=values,
                    native=inference,
                    evidence="Flagsmith Experimentation",
                )
    elif args.refresh:
        raise ValueError("This round has no native Flagsmith experiment to refresh.")
    log.save(row)
    if args.finalize:
        freeze_round(config, log, row, admin, environment)


def read_live(
    args, config: Config, log: RunLog, row: dict, admin: Admin, environment: dict
) -> None:
    mode = row.get("evidence_mode")
    if mode is None:
        raise ValueError(
            "This round predates the locked live plan. Reconcile it with results --abort."
        )
    if args.snapshot and mode != "app":
        raise ValueError(
            "This round uses native evidence. A snapshot belongs to a --local-results round."
        )
    if args.refresh and mode != "native":
        raise ValueError(
            "This round uses app telemetry. Supply its cohort export with --snapshot."
        )
    cutoff = None
    if args.finalize:
        if not (stopped := row.get("enrollment_stopped_at")):
            raise ValueError("Stop enrollment before finalizing.")
        cutoff = timestamp(stopped) + timedelta(
            seconds=row["conversion_window_seconds"]
        )
        if timestamp(now()) < cutoff:
            raise ValueError(
                f"Conversion window ends at {cutoff.isoformat()}. Finalize after it closes."
            )
    result = None
    evidence = "Flagsmith Experimentation"
    if mode == "native":
        result = native_results(
            config, admin, environment, row, args.refresh, cutoff=cutoff
        )
    elif args.snapshot:
        result = snapshot(config, row, args.snapshot, cutoff=cutoff), {}
        evidence = "app cohort export"
    if result:
        values, inference = result
        row["exposures_seen"] = sum(item["n"] for item in values.values())
        log.save(row)
    if args.stop_enrollment and not row.get("enrollment_stopped_at"):
        if row.get("exposures_seen", 0) < row["n"]:
            raise ValueError(
                "Enrollment is below its planned sample. Check exposures first, or use --abort."
            )
        admin.stop_enrollment(environment, row)
        row["enrollment_stopped_at"] = now()
        log.save(row)
    if args.finalize:
        if not result:
            raise ValueError(
                "Fresh evidence is pending. Supply a post-window snapshot or refresh the native results."
            )
        row.update(outcomes=values, native=inference, evidence=evidence)
        freeze_round(config, log, row, admin, environment)


def freeze_round(
    config: Config, log: RunLog, row: dict, admin: Admin, environment: dict
) -> None:
    if not row.get("outcomes"):
        raise ValueError("No cohort evidence is available.")
    if problem := sample_problem(counts(row), row["n"], row["weights"]):
        raise ValueError(
            problem
            + " Continue collecting or abort this round if it cannot be reconciled."
        )
    row.update(status="closing", decision=outcome(row, config.seed))
    log.save(row)
    finish_round(admin, environment, log, row)


def finish_round(admin: Admin, environment: dict, log: RunLog, row: dict) -> None:
    admin.finish(environment, row)
    row.update(status="final", finalized=now())
    log.save(row)


def main(args: argparse.Namespace) -> None:
    if args.command == "init":
        args.config.parent.mkdir(parents=True, exist_ok=True)
        with (
            args.config.open("xb") as output,
            (ROOT / "templates/fitcheck.yaml").open("rb") as template,
        ):
            shutil.copyfileobj(template, output)
        print(
            f"Created {args.config}. Confirm the journey, pieces, assumptions and MVP bar."
        )
        return
    config = load(args.config)
    authorize_write(args, config)
    if args.live and args.command in ("run", "budget") and config.live is None:
        raise ValueError(
            "Define the live plan in fitcheck.yaml before running or budgeting live traffic."
        )
    source = "dry-run" if args.dry_run else ("live" if args.live else "sdk-sim")
    log = RunLog(args.run_dir, config.digest, source)
    if args.command == "budget":
        visitors, requests = budget(
            len(config.pieces),
            args.phase,
            args.n,
            config.live.samples if args.live else None,
        )
        print(
            f"Maximum planned sample: {visitors:,} {'observed' if args.live else 'simulated'} visitors."
        )
        if args.live:
            print(
                f"Planning estimate: ~{requests:,} SDK requests at 3 per visitor. Check actual traffic and usage."
            )
        else:
            print(
                f"Planning estimate: ~{requests:,} SDK requests at 3 per simulated visitor. Offline rehearsal uses 0."
            )
        if requests > args.request_limit:
            print(
                f"Above the {args.request_limit:,}-request planning limit. See docker/compose.yaml for self-hosting."
            )
    elif args.command == "setup":
        setup(args, config)
    elif args.command == "run":
        if args.phase == "all":
            if not args.dry_run or args.piece is not None or args.lane != "a":
                raise ValueError(
                    "--phase all requires --dry-run and takes no --piece or --lane."
                )
            dry_pipeline(args, config, log)
        else:
            row = run_round(args, config, log, args.phase, args.piece, args.lane)
            print(f"Round: {row['id']} · cohort: {row['cohort']} · {LABELS[source]}")
            if row.get("outcomes"):
                print(metric_table(config, row))
            if not args.dry_run:
                print(f"Check results --round {row['id']} with the same run options.")
    elif args.command == "results":
        results(args, config, log)
    elif args.command == "pin":
        pin(config, log, args, args.lane, args.piece, args.value)
    elif args.command == "report":
        verdict = write_report(
            ROOT / "references/report-template.md",
            args.output,
            config,
            source,
            log.rounds(),
        )
        print(f"{args.output} · Verdict: {verdict} · {LABELS[source]}")


if __name__ == "__main__":
    try:
        main(parse())
    except FileExistsError:
        sys.exit(
            "fitcheck: the config already exists. Choose a different --config path."
        )
    except OSError as error:
        sys.exit(f"fitcheck: {error}")
    except (ValueError, KeyError, TypeError) as error:
        if isinstance(error, (KeyError, TypeError, json.JSONDecodeError)):
            sys.exit(
                "fitcheck: unexpected data shape. Check the config, cohort export or API response."
            )
        sys.exit(f"fitcheck: {error}")
