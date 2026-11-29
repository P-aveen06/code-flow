"""Exercise the user-facing CLI through confirmed, tied and final decisions."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from lib.config import load
from lib.evidence import snapshot
from lib.method import plan
from lib.report import faceoff

SKILL = Path(__file__).resolve().parents[1]


def command(tmp_path, config, *args, check=True):
    return subprocess.run(
        [
            sys.executable,
            str(SKILL / "scripts/fitcheck.py"),
            "--dry-run",
            "--config",
            str(config),
            "--run-dir",
            str(tmp_path / "rounds"),
            *args,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=check,
    )


def records(tmp_path):
    return {
        path.stem: json.loads(path.read_text())
        for path in (tmp_path / "rounds" / "dry-run").glob("*.jsonl")
    }


def test_full_offline_example(tmp_path, monkeypatch):
    config = SKILL / "examples/code-flow.yaml"
    monkeypatch.setenv("FLAGSMITH_API_URL", "unusable")
    monkeypatch.setenv("FLAGSMITH_ADMIN_TOKEN", "unusable")
    assert "Lane B and C" in command(tmp_path, config, "setup", "--lanes").stdout
    assert "50,000" in command(tmp_path, config, "budget").stdout
    command(tmp_path, config, "run", "--phase", "all", "--n", "2000")
    rows = records(tmp_path)
    assert {"bundle", "confirm-1", "confirm-2", "faceoff"} <= rows.keys()
    assert len({row["cohort"] for row in rows.values()}) == len(rows)
    assert all(
        sum(outcome["n"] for outcome in row["outcomes"].values()) == 2000
        for row in rows.values()
    )
    assert len([row for row in rows.values() if row["phase"] == "swap"]) == 33
    assert (
        "Retained control"
        in command(tmp_path, config, "results", "--round", "bundle").stdout
    )
    final = rows["faceoff"]["mixes"]
    pins = {row["lane"]: {} for row in rows.values()}
    for row in rows.values():
        if "pin" in row:
            pins[row["lane"]][row["piece"]] = row["pin"]
        if row["phase"] == "swap":
            changed = {
                piece
                for mix in row["mixes"].values()
                for piece, value in mix.items()
                if value != row["mixes"][row["control"]][piece]
            }
            assert changed == {row["piece"]}
    assert any(pins.values())
    for lane, mix in final.items():
        assert mix == {
            piece: pins[lane].get(piece, lane) for piece in load(config).pieces
        }
    command(tmp_path, config, "report")
    report = (tmp_path / "mvp-fit-report.md").read_text()
    assert "**Verdict: Not yet**" in report
    assert report.count("**Traffic:** Simulated (offline assumptions)") >= len(rows)
    assert "Face-off mixes" in report


def test_ablation_runs_after_a_confirmed_gap_and_stops_at_tie(tmp_path):
    config = tmp_path / "fitcheck.yaml"
    config.write_text(
        """name: Strong onboarding hypothesis
prefix: strong
project: Test
mvp: {target_completion: 0.5, max_step_dropoff: 0.4}
journey:
  first_value: {probability: 0.5}
pieces:
  onboarding: {today: {}, a: {first_value: {probability: 2}}, b: {}, c: {}}
"""
    )
    command(tmp_path, config, "run", "--phase", "all", "--n", "1000")
    rows = records(tmp_path)
    assert set(rows["ablate-onboarding"]["removed"]) == {"onboarding"}
    assert all(
        mix["onboarding"] == "today"
        for mix in rows["ablate-onboarding"]["mixes"].values()
    )
    assert all(mix["onboarding"] == "a" for mix in rows["faceoff"]["mixes"].values())
    failed = command(
        tmp_path,
        config,
        "pin",
        "--lane",
        "B",
        "--piece",
        "onboarding",
        "--value",
        "c",
        check=False,
    )
    assert failed.returncode != 0
    assert "qualifying treatment" in failed.stderr


def test_report_fit_requires_measured_guardrails_and_winner(tmp_path):
    config = load(SKILL / "templates/fitcheck.yaml")
    row = plan(config, [], "bundle", None, "a", 30_000)
    row["phase"] = "faceoff"
    row["outcomes"] = {
        "a": {
            "n": 10_200,
            "success": 10_000,
            "steps": {"landing": 10_200, "sign_in": 10_100, "first_value": 10_000},
        },
        "b": {"n": 9900, "success": 2500, "steps": {}},
        "c": {"n": 9900, "success": 2500, "steps": {}},
    }
    assert faceoff(config, row)["verdict"] == "Fit"
    row["outcomes"]["a"]["steps"] = {}
    assert faceoff(config, row)["verdict"] == "Close"
    row["outcomes"]["a"]["steps"] = {
        "landing": 10_200,
        "sign_in": 10_100,
        "first_value": 6000,
    }
    row["outcomes"]["a"]["success"] = 6000
    result = faceoff(config, row)
    assert result["verdict"] == "Close"
    assert result["failures"] == ["first_value"]
    row["cohort"] = "cohort-1"
    path = tmp_path / "export.json"
    path.write_text(json.dumps({"round": "cohort-2", "arms": row["outcomes"]}))
    with pytest.raises(ValueError, match="cohort does not match"):
        snapshot(config, row, path)


def test_tiny_faceoff_and_duplicate_mixes_cannot_claim_fit():
    config = load(SKILL / "templates/fitcheck.yaml")
    row = plan(config, [], "bundle", None, "a", 30)
    row.update(phase="faceoff", source="dry-run")
    row["outcomes"] = {
        arm: {
            "n": 10,
            "success": 10 if arm == "a" else 0,
            "steps": dict.fromkeys(
                (step.id for step in config.steps), 10 if arm == "a" else 0
            ),
        }
        for arm in ("a", "b", "c")
    }
    result = faceoff(config, row)
    assert result["verdict"] == "Close"
    assert "30,000" in result["sampling"]
    for data in row["outcomes"].values():
        data.update(
            n=data["n"] * 1000,
            success=data["success"] * 1000,
            steps={step: n * 1000 for step, n in data["steps"].items()},
        )
    assert faceoff(config, row)["verdict"] == "Fit"
    row["mixes"]["b"] = row["mixes"]["a"].copy()
    assert faceoff(config, row)["verdict"] == "Close"
    row["source"] = "live"
    assert faceoff(config, row)["verdict"] == "Pending"


def test_ablation_stops_when_original_gap_reverses():
    config = load(SKILL / "templates/fitcheck.yaml")
    bundle = plan(config, [], "bundle", None, "a", 3000)
    bundle.update(
        status="final",
        outcomes={
            arm: {"n": 1000, "success": successes}
            for arm, successes in zip(("a", "b", "c"), (800, 400, 200))
        },
    )
    reset = plan(config, [bundle], "ablate", "onboarding", "a", 3000)
    assert reset["tracked_pair"] == ["a", "b"]
    reset.update(
        status="final",
        outcomes={
            arm: {"n": 1000, "success": successes}
            for arm, successes in zip(("a", "b", "c"), (200, 800, 400))
        },
    )
    with pytest.raises(ValueError, match="Ablation has finished"):
        plan(config, [bundle, reset], "ablate", "sign_in_placement", "a", 3000)
    assert (
        plan(config, [bundle, reset], "swap", "onboarding", "a", 3000)["phase"]
        == "swap"
    )


def test_report_text_cannot_inject_html_or_markdown(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        (SKILL / "templates/fitcheck.yaml")
        .read_text()
        .replace(
            "Example app activation", "<script>[Report](https://example.test)</script>"
        )
    )
    command(tmp_path, config, "report")
    report = (tmp_path / "mvp-fit-report.md").read_text()
    assert "<script>" not in report
    assert "[Report](" not in report
    assert "&#60;script&#62;" in report
