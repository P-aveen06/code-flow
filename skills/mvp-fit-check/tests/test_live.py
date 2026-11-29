"""Exercise live collection and authorization without network calls."""

import json
import sys
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import fitcheck
import pytest
from lib.config import ARMS, load
from lib.evidence import native_results
from lib.runlog import RunLog, now, timestamp

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/fitcheck.yaml"
LIVE = """
live:
  eligibility: First activation visit
  completion: First project created
  conversion_window_seconds: 600
  meaningful_lift: 0.02
  samples: {bundle: 1200}
"""


class FakeAdmin:
    base = "https://test.example/api/v1/"
    project_path = "projects/1/"

    def __init__(self):
        self.calls = []
        self.fail_close = False

    def target(self, env):
        return env

    def start(self, env, row, save, *, require_native, app_results):
        self.calls.append(("start", env, row["n"], require_native, app_results))
        if require_native:
            row["experiment"] = 123
            save(row)

    def stop_enrollment(self, env, row):
        self.calls.append(("stop", row["cohort"]))

    def finish(self, env, row, *, recover=False):
        self.calls.append(("abort" if recover else "finish", row["cohort"]))
        if self.fail_close:
            raise ValueError("transient failure")


@pytest.fixture
def cli(tmp_path, monkeypatch):
    config = tmp_path / "config.yaml"
    config.write_text(TEMPLATE.read_text() + LIVE)
    admin = FakeAdmin()
    logs = tmp_path / "runs"
    monkeypatch.setattr(
        fitcheck, "remote", lambda args, cfg, lane="a": (admin, lane, {})
    )

    def call(*args):
        monkeypatch.setattr(
            sys,
            "argv",
            ["fitcheck", "--config", str(config), "--run-dir", str(logs), *args],
        )
        fitcheck.main(fitcheck.parse())

    return call, config, admin, RunLog(logs, load(config).digest, "live")


@pytest.mark.parametrize(
    "args",
    [
        ("setup", "--confirm-remote"),
        ("run", "--phase", "bundle", "--live", "--environment", "Production"),
        ("results", "--round", "bundle", "--refresh"),
        ("results", "--round", "bundle", "--abort", "--live"),
        ("results", "--round", "bundle", "--stop-enrollment", "--live"),
        ("results", "--round", "bundle", "--finalize"),
        ("pin", "--lane", "a", "--piece", "onboarding", "--value", "b"),
    ],
)
def test_remote_mutations_require_confirmation_and_named_environment(
    cli, args, monkeypatch
):
    call, _, _, _ = cli
    monkeypatch.setattr(fitcheck, "remote", lambda *args: pytest.fail("remote called"))
    with pytest.raises(ValueError, match="--confirm-remote"):
        call(*args)


def test_live_requires_locked_plan_and_disallows_runtime_sample(cli, capsys):
    call, config, admin, _ = cli
    call("budget", "--phase", "bundle", "--live")
    assert "1,200 observed" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        call("run", "--phase", "bundle", "--live", "--n", "12")
    config.write_text(TEMPLATE.read_text())
    with pytest.raises(ValueError, match="Define the live plan"):
        call(
            "run",
            "--phase",
            "bundle",
            "--live",
            "--environment",
            "Development",
            "--confirm-remote",
        )
    assert not admin.calls


def export(path, row, sizes=(408, 396, 396), *, source="live", as_of=None):
    path.write_text(
        json.dumps(
            {
                "round": row["cohort"],
                "source": source,
                "as_of": as_of or now(),
                "arms": {
                    arm: {"n": n, "success": n if arm == "a" else 0, "steps": {}}
                    for arm, n in zip(ARMS, sizes)
                },
            }
        )
    )


def test_live_stops_drains_and_freezes_fresh_app_evidence(cli, tmp_path, capsys):
    call, _, admin, log = cli
    approved = ("--live", "--environment", "Development", "--confirm-remote")
    call("run", "--phase", "bundle", "--local-results", *approved)
    assert admin.calls == [("start", "a", 1200, False, True)]
    row = log.get("bundle")
    file = tmp_path / "cohort.json"
    report = tmp_path / "report.md"
    results = ("results", "--round", "bundle", *approved)
    with pytest.raises(ValueError, match="below its planned sample"):
        call(*results, "--stop-enrollment")
    export(file, row, source="sdk-sim")
    with pytest.raises(ValueError, match="declare live"):
        call(*results, "--snapshot", str(file))
    export(file, row)
    call(*results, "--snapshot", str(file), "--stop-enrollment")
    assert "Recorded exposures: 1,200" in capsys.readouterr().out
    assert "outcomes" not in log.get("bundle")
    with pytest.raises(ValueError, match="Conversion window ends"):
        call(*results, "--finalize", "--snapshot", str(file))
    row = log.get("bundle")
    row.update(
        started="2020-01-01T00:00:00Z", enrollment_stopped_at="2020-01-01T00:10:00Z"
    )
    log.save(row)
    call(*results, "--stop-enrollment")
    assert admin.calls.count(("stop", row["cohort"])) == 1
    export(file, row, as_of="2020-01-01T00:11:00Z")
    with pytest.raises(ValueError, match="after the conversion window"):
        call(*results, "--finalize", "--snapshot", str(file))
    with pytest.raises(ValueError, match="Fresh evidence"):
        call(*results, "--finalize")
    export(file, row, sizes=(1198, 1, 1))
    with pytest.raises(ValueError, match="allocation differs"):
        call(*results, "--finalize", "--snapshot", str(file))
    assert "outcomes" not in log.get("bundle")
    export(file, row)
    admin.fail_close = True
    with pytest.raises(ValueError, match="transient"):
        call(*results, "--finalize", "--snapshot", str(file))
    assert log.get("bundle")["status"] == "closing"
    call("report", "--live", "--output", str(report))
    assert "Completions" not in report.read_text()
    assert "Verdict: Pending" in report.read_text()
    admin.fail_close = False
    call(*results, "--finalize")
    assert "Completions" in capsys.readouterr().out
    assert log.get("bundle")["decision"]["winner"] == "a"
    assert log.get("bundle")["status"] == "final"


def test_native_round_rejects_snapshot_and_can_be_aborted(cli, tmp_path):
    call, _, admin, log = cli
    approved = ("--live", "--environment", "Development", "--confirm-remote")
    call("run", "--phase", "bundle", *approved)
    results = ("results", "--round", "bundle", *approved)
    with pytest.raises(ValueError, match="uses native evidence"):
        call(*results, "--snapshot", str(tmp_path / "snapshot.json"))
    call(*results, "--abort")
    row = log.get("bundle")
    assert row["status"] == "aborted"
    assert "decision" not in row
    assert admin.calls[-1] == ("abort", row["cohort"])
    with pytest.raises(ValueError, match="fresh --run-dir|recover the open round"):
        call("run", "--phase", "confirm", *approved)


def test_native_stale_post_window_results_are_unavailable():
    stale = (timestamp(now()) - timedelta(minutes=5)).isoformat()
    admin = SimpleNamespace(
        experiment_path=lambda env, row: "experiments/1/",
        call=lambda method, path: {
            "results": {"as_of": stale, "payload": {"metrics": []}}
        },
    )
    assert (
        native_results(load(TEMPLATE), admin, {}, {}, False, cutoff=timestamp(now()))
        is None
    )


def test_runlog_rejects_wrong_source(cli):
    _, config, _, log = cli
    log.save({"id": "bundle", "source": "sdk-sim", "config": load(config).digest})
    with pytest.raises(ValueError, match="different traffic source"):
        log.get("bundle")
