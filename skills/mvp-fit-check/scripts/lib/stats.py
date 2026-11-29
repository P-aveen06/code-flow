"""Estimate journey conversion, relative lift and Bayesian win probability."""

from dataclasses import dataclass
from math import exp, sqrt
from random import Random

THRESHOLD = 0.95
DRAWS = 20_000


@dataclass(frozen=True)
class Count:
    n: int
    success: int

    @property
    def rate(self) -> float | None:
        return self.success / self.n if self.n else None


def posterior(count: Count, random: Random) -> float:
    return random.betavariate(1 + count.success, 1 + count.n - count.success)


def chance(treatment: Count, control: Count | float, seed: int) -> float | None:
    if not treatment.n or (isinstance(control, Count) and not control.n):
        return None
    random = Random(seed)
    wins = 0
    for _ in range(DRAWS):
        sampled_treatment = posterior(treatment, random)
        sampled_control = (
            posterior(control, random) if isinstance(control, Count) else control
        )
        wins += sampled_treatment > sampled_control
    return wins / DRAWS


def lift(treatment: Count, control: Count) -> tuple[float, float, float] | None:
    """Normal interval for the rate difference, scaled by the observed control rate."""
    p, q = treatment.rate, control.rate
    if p is None or not q:
        return None
    delta = p - q
    margin = 1.96 * sqrt(p * (1 - p) / treatment.n + q * (1 - q) / control.n)
    return delta / q, (delta - margin) / q, (delta + margin) / q


def compare(
    counts: dict[str, Count],
    seed: int,
    native: dict,
    control: str,
    arm: str,
    against: str,
) -> float | None:
    if against == control and arm in native:
        return native[arm]["chance_to_win"]
    if arm == control and against in native:
        return 1 - native[against]["chance_to_win"]
    return chance(counts[arm], counts[against], seed)


def sample_problem(
    counts: dict[str, Count], planned: int, weights: dict[str, int]
) -> str | None:
    total = sum(count.n for count in counts.values())
    if total < planned:
        return f"Recorded {total:,} of {planned:,} planned exposures."
    if any(count.n == 0 for count in counts.values()):
        return "Every arm needs exposures."
    expected = {arm: total * weight / 100 for arm, weight in weights.items()}
    statistic = sum(
        (counts[arm].n - mean) ** 2 / mean for arm, mean in expected.items()
    )
    # With three arms, the chi-square statistic has two degrees of freedom.
    if exp(-statistic / 2) < 0.001:
        return "Arm allocation differs significantly from the planned split. Investigate before advancing."
    return None


def decision(
    counts: dict[str, Count],
    seed: int,
    native: dict,
    control: str,
    require_runner: bool,
    meaningful_lift: float = 0,
) -> dict:
    # Stable sorting preserves the control on an exact point-estimate tie.
    eligible = all(row.n for row in counts.values())
    ranked = sorted(
        (control, *(arm for arm in counts if arm != control)),
        key=lambda arm: counts[arm].rate or 0,
        reverse=True,
    )
    leader, runner = ranked[:2]
    confidence = (
        compare(counts, seed, native, control, leader, runner) if eligible else None
    )
    versus_control = (
        compare(counts, seed, native, control, leader, control)
        if eligible and leader != control
        else None
    )
    qualified = eligible and (leader == control or versus_control >= THRESHOLD)
    comparators = {runner} if require_runner or leader == control else set()
    if comparators:
        qualified = qualified and confidence is not None and confidence >= THRESHOLD
    if leader != control:
        comparators.add(control)
    if qualified:
        gaps = [counts[leader].rate - counts[arm].rate for arm in comparators]
        qualified = all(gap > 0 and gap >= meaningful_lift for gap in gaps)
    return {
        "leader": leader,
        "runner_up": runner,
        "p_vs_runner": confidence,
        "p_vs_control": versus_control,
        "winner": leader if qualified else None,
        "retained": leader if qualified else control,
    }
