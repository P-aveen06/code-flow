"""Plan rounds, retain controls on ties, and carry only qualified swaps forward."""

from .config import ARMS, CONFIRM, SAMPLES, Config
from .stats import THRESHOLD, Count, compare, decision

PHASES = ("bundle", "confirm", "ablate", "swap", "faceoff")


def counts(row: dict) -> dict[str, Count]:
    return {
        arm: Count(data["n"], data["success"]) for arm, data in row["outcomes"].items()
    }


def outcome(row: dict, seed: int) -> dict:
    if saved := row.get("decision"):
        return saved
    return decision(
        counts(row),
        seed,
        row.get("native", {}),
        row["control"],
        row["phase"] != "swap",
        row.get("meaningful_lift", 0),
    )


def gap_persists(row: dict, seed: int) -> bool:
    if not (pair := row.get("tracked_pair")):
        return bool(outcome(row, seed)["winner"])
    leader, runner = pair
    observed = counts(row)
    first, second = observed[leader].rate, observed[runner].rate
    if first is None or second is None or first <= second:
        return False
    probability = compare(
        observed, seed, row.get("native", {}), row["control"], leader, runner
    )
    return probability >= THRESHOLD and first - second >= row.get("meaningful_lift", 0)


def bundle_history(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row["phase"] in ("bundle", "confirm")]


def mix_for(config: Config, arm: str, rows: list[dict]) -> dict[str, str]:
    mix = dict.fromkeys(config.pieces, arm)
    for row in rows:
        if row["phase"] == "swap" and row["lane"] == arm and row.get("pin"):
            mix[row["piece"]] = row["pin"]
    return mix


def plan(
    config: Config,
    rows: list[dict],
    phase: str,
    piece: str | None,
    lane: str,
    n: int | None,
) -> dict:
    if phase in ("ablate", "swap") and piece not in config.pieces:
        raise ValueError(f"{phase} requires --piece from: {', '.join(config.pieces)}.")
    if phase not in ("ablate", "swap") and piece is not None:
        raise ValueError("--piece is for ablate and swap.")
    if phase != "swap" and lane != "a":
        raise ValueError(
            "--lane is for swap rounds. The other phases use the base environment."
        )
    if any(row["lane"] == lane and row["status"] != "final" for row in rows):
        raise ValueError(
            f"Finalize or recover the open round in lane {lane.upper()} first."
        )
    by_phase = {key: [row for row in rows if row["phase"] == key] for key in PHASES}
    history = bundle_history(rows)
    control = lane if phase == "swap" else "a"
    mixes = {arm: dict.fromkeys(config.pieces, arm) for arm in ARMS}
    removed = []
    tracked_pair = None
    size = SAMPLES[phase]
    reference = history[-1]["id"] if history else None
    if phase == "bundle":
        if history:
            raise ValueError("A bundle already exists. Use confirm or a new --run-dir.")
        round_id = "bundle"
    elif not history or history[-1]["status"] != "final":
        raise ValueError("Finish the bundle test first.")
    elif phase == "confirm":
        index = len(by_phase["confirm"])
        if index >= len(CONFIRM) or outcome(history[-1], config.seed)["winner"]:
            raise ValueError("Confirmation is finished. Use the latest bundle result.")
        if any(by_phase[key] for key in ("ablate", "swap", "faceoff")):
            raise ValueError("Finish confirmations before starting later phases.")
        size = CONFIRM[index]
        round_id = f"confirm-{index + 1}"
    else:
        bundle = history[-1]
        winner = outcome(bundle, config.seed)["winner"]
        if not winner and len(by_phase["confirm"]) < len(CONFIRM):
            raise ValueError(
                "Confirm the inconclusive bundle before starting later phases."
            )
        ablations = by_phase["ablate"]
        latest_ablation = ablations[-1] if ablations else None
        ablation_finished = not winner or (
            latest_ablation is not None
            and latest_ablation["status"] == "final"
            and (
                not gap_persists(latest_ablation, config.seed)
                or len(ablations) == len(config.pieces)
            )
        )
        if phase == "ablate":
            if not winner:
                raise ValueError(
                    "The bundle ended in a tie. There is no established gap to ablate."
                )
            if ablation_finished or by_phase["swap"] or by_phase["faceoff"]:
                raise ValueError("Ablation has finished. Continue to swap-stacking.")
            removed = [row["piece"] for row in ablations]
            if piece in removed:
                raise ValueError(f"{piece} is already at today's baseline.")
            if latest_ablation:
                reference = latest_ablation["id"]
            tracked_pair = [winner, outcome(bundle, config.seed)["runner_up"]]
            removed.append(piece)
            for mix in mixes.values():
                mix.update(dict.fromkeys(removed, "today"))
            round_id = f"ablate-{piece}"
        elif not ablation_finished:
            raise ValueError(
                "Continue ablation until the first unresolved comparison or all pieces are reset."
            )
        elif phase == "swap":
            lane_rows = [row for row in by_phase["swap"] if row["lane"] == lane]
            if by_phase["faceoff"] or any(row["piece"] == piece for row in lane_rows):
                raise ValueError(
                    "This lane already tested the piece or the face-off has started."
                )
            if lane_rows:
                previous = lane_rows[-1]
                check_pin(previous, config.seed)
                reference = previous["id"]
            base = mix_for(config, lane, rows)
            mixes = {arm: {**base, piece: arm} for arm in ARMS}
            round_id = f"swap-{lane}-{piece}"
        else:
            if by_phase["faceoff"]:
                raise ValueError("The face-off already exists.")
            for arm in ARMS:
                lane_rows = [row for row in by_phase["swap"] if row["lane"] == arm]
                if {
                    row["piece"] for row in lane_rows if row["status"] == "final"
                } != set(config.pieces):
                    raise ValueError(
                        f"Finish all swap rounds in lane {arm.upper()} before face-off."
                    )
                for row in lane_rows:
                    check_pin(row, config.seed)
            mixes = {arm: mix_for(config, arm, rows) for arm in ARMS}
            round_id = "faceoff"

    return {
        "id": round_id,
        "phase": phase,
        "lane": lane,
        "piece": piece,
        "n": n or size,
        "control": control,
        "weights": {arm: 34 if arm == control else 33 for arm in ARMS},
        "mixes": mixes,
        "removed": removed,
        "tracked_pair": tracked_pair,
        "reference": reference,
    }


def check_pin(row: dict, seed: int) -> None:
    winner = outcome(row, seed)["winner"]
    if winner not in (None, row["control"]) and row.get("pin") != winner:
        raise ValueError(
            f"Record the qualified swap from {row['id']} before advancing."
        )


def budget(
    pieces: int, phase: str, n: int | None, live: dict[str, int] | None = None
) -> tuple[int, int]:
    sizes = {**SAMPLES, "confirm": sum(CONFIRM)}
    if live:
        sizes = {**live, "confirm": live["confirm-1"] + live["confirm-2"]}
    rounds = {
        "bundle": 1,
        "confirm": len(CONFIRM),
        "ablate": pieces,
        "swap": 3 * pieces,
        "faceoff": 1,
    }
    phases = PHASES if phase == "all" else (phase,)
    users = sum(
        n * rounds[key] if n else sizes[key] * (1 if key == "confirm" else rounds[key])
        for key in phases
    )
    return users, users * 3
