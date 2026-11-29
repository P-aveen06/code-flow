"""Check estimates, sampling boundaries and control retention."""

import pytest
from lib.stats import Count, chance, decision, lift


def test_known_rate_lift_and_interval():
    control = Count(10_000, 4500)
    treatment = Count(10_000, 5400)
    assert treatment.rate == 0.54
    assert lift(treatment, control) == pytest.approx(
        (0.2, 0.1693285, 0.2306715), abs=0.00001
    )
    assert chance(treatment, control, 7) == 1.0


def test_empty_and_zero_control():
    assert lift(Count(50, 10), Count(50, 0)) is None
    assert chance(Count(50, 10), Count(0, 0), 7) is None
    assert chance(Count(0, 0), 0.5, 7) is None
    assert 0.48 < chance(Count(50, 25), 0.5, 7) < 0.52


def test_runner_up_gate_differs_from_swap_control_gate():
    counts = {"a": Count(400, 100), "b": Count(400, 210), "c": Count(400, 205)}
    assert decision(counts, 7, {}, "a", True)["retained"] == "a"
    assert decision(counts, 7, {}, "a", False)["winner"] == "b"


def test_a_control_can_win_and_native_inference_is_used():
    counts = {"a": Count(2_000, 1500), "b": Count(2_000, 500), "c": Count(2_000, 1010)}
    assert decision(counts, 7, {}, "a", True)["winner"] == "a"
    estimates = {"c": {"chance_to_win": 0.10}}
    assert decision(counts, 7, estimates, "a", True)["winner"] is None


def test_equal_arms_keep_control():
    counts = dict.fromkeys(("a", "b", "c"), Count(1000, 500))
    result = decision(counts, 7, {}, "b", False)
    assert result["winner"] is None
    assert result["retained"] == "b"


def test_live_lead_requires_meaningful_absolute_improvement():
    counts = {
        "a": Count(100_000, 49_000),
        "b": Count(100_000, 50_000),
        "c": Count(100_000, 40_000),
    }
    assert decision(counts, 7, {}, "a", True)["winner"] == "b"
    assert decision(counts, 7, {}, "a", True, meaningful_lift=0.02)["winner"] is None
    counts["a"] = counts["b"]
    assert (
        decision(counts, 7, {"b": {"chance_to_win": 0.01}}, "a", True)["winner"] is None
    )
