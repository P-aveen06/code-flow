"""Render round tables and an MVP verdict with traffic provenance."""

from pathlib import Path
from string import Template

from .config import ARMS, CONFIRM, SAMPLES, Config
from .method import bundle_history, counts, gap_persists, outcome
from .runlog import write_atomic
from .stats import THRESHOLD, chance, lift, sample_problem

LABELS = {
    "dry-run": "Simulated (offline assumptions)",
    "sdk-sim": "Simulated (Flagsmith SDK and configured assumptions)",
    "live": "Live (observed eligible visitors)",
}


def plain(text: str) -> str:
    return text.translate({ord(char): f"&#{ord(char)};" for char in "&<>[]()|`*_#\\"})


def percent(value: float | None, *, signed: bool = False) -> str:
    if value is None:
        return "—"
    return f"{value:+.2%}" if signed else f"{value:.2%}"


def metric_table(config: Config, row: dict) -> str:
    header = [
        f"**Traffic:** {LABELS[row['source']]} · **Evidence:** {row['evidence']} · **State:** {row['status']}",
        "",
        "| Arm | Exposures | Completions | Rate | Relative lift [95% interval] | P(beat control) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    observed = counts(row)
    base = row["control"]
    reference = observed[base]
    native = row.get("native", {})
    for arm in (base, *(other for other in ARMS if other != base)):
        number = observed[arm]
        interval = lift(number, reference) if arm != base else None
        probability = chance(number, reference, config.seed) if arm != base else None
        if arm in native:
            metric = native[arm]
            interval = metric["lift"], metric["ci_low"], metric["ci_high"]
            probability = metric["chance_to_win"]
        label = f"{arm.upper()} (control)" if arm == base else arm.upper()
        relative = "—"
        if interval is not None:
            mid, lower, upper = (percent(value, signed=True) for value in interval)
            relative = f"{mid} [{lower}, {upper}]"
        header.append(
            f"| {label} | {number.n:,} | {number.success:,} | {percent(number.rate)} | {relative} | {percent(probability)} |"
        )

    pick = outcome(row, config.seed)
    if row["status"] != "final":
        decision = "Provisional. Complete this round before advancing."
    elif row["phase"] == "ablate" and row.get("tracked_pair"):
        leader, runner = row["tracked_pair"]
        state = "persists" if gap_persists(row, config.seed) else "no longer qualifies"
        decision = f"The tracked gap {leader.upper()} minus {runner.upper()} {state}."
    elif pick["winner"]:
        decision = f"Selected {pick['winner'].upper()} under the round's decision rule."
    else:
        decision = f"Inconclusive. Retained control {base.upper()}."
    return "\n".join(
        [
            *header,
            "",
            (
                f"{decision} Point-estimate leader {pick['leader'].upper()} versus "
                f"runner-up {pick['runner_up'].upper()}: {percent(pick['p_vs_runner'])}."
            ),
        ]
    )


def funnel(config: Config, row: dict, arm: str) -> tuple[list[str], list[str], bool]:
    arm_counts = row["outcomes"][arm]
    at_risk = arm_counts["n"]
    counts_by_step = arm_counts["steps"]
    guardrail_known = bool(at_risk)
    failures = []
    table = ["| Step | Entered | Passed | Drop-off |", "| --- | ---: | ---: | ---: |"]
    for step in config.steps:
        passed = counts_by_step.get(step.id)
        dropoff = (
            (at_risk - passed) / at_risk if passed is not None and at_risk else None
        )
        if dropoff is None:
            guardrail_known = False
        elif dropoff > config.max_dropoff:
            failures.append(step.id)
        table.append(
            f"| `{step.id}` | {at_risk if at_risk is not None else '—'} | "
            f"{passed if passed is not None else '—'} | {percent(dropoff)} |"
        )
        at_risk = passed
    return table, failures, guardrail_known


def faceoff(config: Config, row: dict) -> dict:
    pick = outcome(row, config.seed)
    arm = pick["retained"]
    number = counts(row)[arm]
    table, failures, known = funnel(config, row, arm)
    probability = chance(number, config.target, config.seed)
    sampling = sample_problem(
        counts(row), max(row["n"], SAMPLES["faceoff"]), row["weights"]
    )
    if row.get("source") == "live" and not row.get("enrollment_stopped_at"):
        sampling = "The live face-off has no recorded conversion-window close."
    duplicate = pick["winner"] and any(
        mix == row["mixes"][arm] for other, mix in row["mixes"].items() if other != arm
    )
    if number.rate is None or (row.get("source") == "live" and sampling):
        verdict = "Pending"
    elif number.rate < config.target:
        verdict = "Not yet"
    elif (
        pick["winner"]
        and probability >= THRESHOLD
        and known
        and not failures
        and not sampling
        and not duplicate
    ):
        verdict = "Fit"
    else:
        verdict = "Close"
    return {
        "verdict": verdict,
        "pick": pick,
        "arm": arm,
        "number": number,
        "probability": probability,
        "table": table,
        "failures": failures,
        "known": known,
        "sampling": sampling,
        "duplicate": duplicate,
    }


def comparison(rows: list[dict], config: Config) -> list[str]:
    history = bundle_history(rows)
    if not history:
        return ["Bundle evidence pending."]
    baseline = history[-1]
    if baseline["status"] != "final":
        return ["Bundle or confirmation still collecting."]
    pick = outcome(baseline, config.seed)
    if not pick["winner"]:
        if len(history) <= len(CONFIRM):
            return [
                "The bundle is inconclusive. Continue with a fresh confirmation cohort."
            ]
        return [
            "Ablation was skipped because the bundle remained inconclusive after both confirmations."
        ]
    leader, runner = pick["leader"], pick["runner_up"]
    indexed = {row["id"]: row for row in rows}
    table = [
        f"Ablation tracks the signed completion gap {leader.upper()} minus {runner.upper()} in the order tested.",
        "",
        "| Piece reset to today | Prior gap | Gap after reset | Observed shrinkage |",
        "| --- | ---: | ---: | ---: |",
    ]

    def gap(row: dict) -> float | None:
        arms = counts(row)
        p, q = arms[leader].rate, arms[runner].rate
        return p - q if p is not None and q is not None else None

    tested = 0
    candidates = []
    for row in rows:
        if row["phase"] != "ablate" or row["status"] != "final":
            continue
        tested += 1
        before, after = gap(indexed[row["reference"]]), gap(row)
        shrinkage = before - after if before is not None and after is not None else None
        if shrinkage is not None and shrinkage > 0:
            candidates.append((shrinkage, row["piece"]))
        change = f"{shrinkage * 100:+.2f} pp" if shrinkage is not None else "—"
        prior_gap = f"{before * 100:+.2f} pp" if before is not None else "—"
        next_gap = f"{after * 100:+.2f} pp" if after is not None else "—"
        table.append(f"| `{row['piece']}` | {prior_gap} | {next_gap} | {change} |")
    if not tested:
        return [
            "Ablation pending. Use the confirmed bundle as the starting comparison."
        ]
    summary = "No tested reset narrowed the tracked gap."
    if candidates:
        ranked = ", ".join(
            f"`{piece}` ({shrinkage * 100:+.2f} pp)"
            for shrinkage, piece in sorted(candidates, reverse=True)
        )
        summary = f"Candidate contributors by observed shrinkage: {ranked}."
    table.extend(
        [
            "",
            summary,
            "Fresh cohorts and piece interactions can change the gap.",
        ]
    )
    if tested < len(config.pieces):
        table.append(
            f"Ablation has evidence for {tested} of {len(config.pieces)} configured pieces."
        )
    return table


def write_report(
    template: Path, output: Path, config: Config, source: str, rows: list[dict]
) -> str:
    final = next(
        (row for row in rows if row["phase"] == "faceoff" and row["status"] == "final"),
        None,
    )
    decision_lines = [
        "**Verdict: Pending**",
        "",
        "A finalized face-off is required to assess fit.",
    ]
    mix = ["Final lane mixes pending."]
    if final:
        result = faceoff(config, final)
        arm = result["arm"]
        pick = result["pick"]
        owner = (
            "Selected"
            if pick["winner"]
            else "Retained control after an inconclusive face-off"
        )
        decision_lines = [
            f"**Verdict: {result['verdict']}**",
            "",
            (
                f"{owner}: **{arm.upper()}**. Its observed completion was {percent(result['number'].rate)} "
                f"({result['number'].success:,}/{result['number'].n:,}). "
                f"Probability of clearing the completion target: {percent(result['probability'])}."
            ),
            "",
            f"**Traffic:** {LABELS[source]}",
            "",
            *result["table"],
        ]
        if result["sampling"]:
            decision_lines.extend(["", result["sampling"]])
        if result["duplicate"]:
            decision_lines.extend(
                ["", "Another arm tested the same mix as the selected arm."]
            )
        if result["failures"]:
            decision_lines.extend(
                [
                    "",
                    "Over the step drop-off limit: "
                    + ", ".join(f"`{step}`" for step in result["failures"])
                    + ".",
                ]
            )
        if not result["known"]:
            decision_lines.extend(
                ["", "Guardrail evidence is incomplete for at least one step."]
            )
        mix = ["| Piece | Lane A | Lane B | Lane C |", "| --- | --- | --- | --- |"]
        for piece in config.pieces:
            variants = config.variant_notes[piece]
            values = []
            for lane in ARMS:
                version = final["mixes"][lane][piece]
                detail = plain(variants.get(version, ""))
                values.append(f"`{version}` {detail}".strip())
            mix.append(f"| `{piece}` | " + " | ".join(values) + " |")
    trail = []
    for row in rows:
        detail = f" ({row['piece']})" if row["piece"] else ""
        trail.extend([f"### {row['id']}{detail}", ""])
        trail.append(
            f"Cohort `{row['cohort']}` · planned sample {row['n']:,} · lane {row['lane'].upper()}."
        )
        if row.get("experiment") is not None:
            trail.append(f"Flagsmith experiment ID `{row['experiment']}`.")
        if row.get("pin"):
            trail.append(f"Recorded pin: `{row['piece']}` → `{row['pin']}`.")
        trail.append("")
        if row.get("outcomes") and (source != "live" or row["status"] == "final"):
            trail.append(metric_table(config, row))
        else:
            detail = (
                f" Recorded exposures: {row['exposures_seen']:,}."
                if "exposures_seen" in row
                else ""
            )
            trail.append(f"State: {row['status']}.{detail}")
        trail.append("")
    caveats = [
        (
            "Local relative-lift intervals use a normal approximation and are undefined when the control rate is zero. "
            "Local win probabilities use a uniform Beta prior and seeded posterior draws. Flagsmith inference is shown "
            "where available for comparisons with its control. Decisions use unrounded probabilities."
        ),
        "",
        (
            "Confirmation uses fresh cohorts to refine early small-sample results. The tables preserve each round. "
            "Repeated comparisons and adaptive choices make ablation and swaps exploratory. "
            "The face-off uses a fresh cohort."
        ),
    ]
    if source != "live":
        caveats.extend(
            [
                "",
                (
                    "All observations in this report are simulated under configured hypotheses. "
                    "Use a fresh live cohort to validate readiness against real behaviour."
                ),
            ]
        )
    if source == "live" and config.live:
        caveats.extend(
            [
                "",
                (
                    f"Eligible exposure: {plain(config.live.eligibility)}. Completion: {plain(config.live.completion)}. "
                    f"Conversion window: {config.live.conversion_window_seconds:,} seconds. "
                    f"Minimum meaningful absolute lift: {percent(config.live.meaningful_lift)}."
                ),
            ]
        )
    replacements = {
        "title": plain(config.name),
        "traffic": LABELS[source],
        "bar": f"`{config.success_event}` completion ≥ {percent(config.target)}. "
        f"Each step's conditional drop-off ≤ {percent(config.max_dropoff)}.",
        "verdict": "\n".join(decision_lines),
        "mix": "\n".join(mix),
        "ablation": "\n".join(comparison(rows, config)),
        "evidence": "\n".join(trail) if trail else "No rounds recorded.",
        "limitations": "\n".join(caveats),
    }
    report = Template(template.read_text(encoding="utf-8")).substitute(replacements)
    write_atomic(output, report)
    return result["verdict"] if final else "Pending"
