"""Check reproducible simulated walks and the interpretation of piece effects."""

from pathlib import Path

import pytest
from lib.config import load
from lib.evidence import simulate
from lib.method import plan
from lib.sim import Outcomes, assigned_arm

SKILL = Path(__file__).resolve().parents[1]


def test_seeded_rehearsal_preserves_cohort_and_funnel_counts():
    config = load(SKILL / "templates/fitcheck.yaml")
    row = plan(config, [], "bundle", None, "a", 500)
    row["cohort"] = "activation_fit-one"
    first = simulate(config, row)
    assert first == simulate(config, row)
    assert sum(arm["n"] for arm in first.values()) == 500
    assert all(
        result["n"]
        >= result["steps"]["landing"]
        >= result["steps"]["sign_in"]
        >= result["steps"]["first_value"]
        == result["success"]
        for result in first.values()
    )
    next_cohort = simulate(config, {**row, "cohort": "activation_fit-two"})
    assert first != next_cohort


def test_no_success_after_first_failed_step(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        """name: App
prefix: trial
project: App
mvp: {target_completion: 0.5, max_step_dropoff: 0.4}
journey:
  open: {probability: 1}
  click: {probability: 0}
  finish: {probability: 1}
pieces:
  entry: {today: {}, a: {}, b: {}, c: {}}
"""
    )
    config = load(path)
    result = Outcomes()
    assert result.walk(config, {"entry": "a"}, "identity") == [("trial_step_open", 0.0)]
    assert result.n == 1
    assert result.success == 0


def test_duplicate_yaml_keys_are_rejected(tmp_path):
    path = tmp_path / "copy.yaml"
    template = (SKILL / "templates/fitcheck.yaml").read_text()
    path.write_text(template.replace("seed: 7", "seed: 7\nseed: 9"))
    with pytest.raises(ValueError, match="Duplicate YAML key"):
        load(path)


def test_offline_swap_allocates_the_extra_percent_to_its_control(monkeypatch):
    class HashAtBoundary:
        def digest(self):
            return (33 * 2**64 // 100 + 1).to_bytes(8, "big")

    monkeypatch.setattr("lib.sim.sha256", lambda _: HashAtBoundary())
    assert assigned_arm("stable", {"a": 34, "b": 33, "c": 33}) == "a"
    assert assigned_arm("stable", {"a": 33, "b": 34, "c": 33}) == "b"
