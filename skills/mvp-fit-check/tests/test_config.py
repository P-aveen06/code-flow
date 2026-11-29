"""Verify the config and export validation fail with useful, credential-safe errors."""

from pathlib import Path

import pytest
from lib.config import load

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/fitcheck.yaml"


@pytest.mark.parametrize(
    ("suffix", "problem"),
    [
        ("  conversion_window_seconds: 0", "conversion_window_seconds"),
        ("  conversion_window_seconds: true", "conversion_window_seconds"),
        (
            "  conversion_window_seconds: 60\n  samples: {faceoff: 100}",
            "live.samples.faceoff",
        ),
        (
            "  conversion_window_seconds: 60\n  samples: {confirm-1: 32000}",
            "must increase",
        ),
        (
            "  conversion_window_seconds: 60\n  samples: {final: 40000}",
            "unrecognized field",
        ),
    ],
)
def test_live_plan_rejects_invalid_window_and_samples(tmp_path, suffix, problem):
    path = tmp_path / "fitcheck.yaml"
    path.write_text(
        TEMPLATE.read_text()
        + "\nlive:\n  eligibility: First visit\n  completion: Creates project\n  meaningful_lift: 0.02\n"
        + suffix
    )
    with pytest.raises(ValueError, match=problem):
        load(path)


@pytest.mark.parametrize(
    "line",
    [
        "# pasted key ser.fakekey123456",
        "# FLAGSMITH_ADMIN_TOKEN=opaque-value",
        "# https://user:pasted-password@example.com",
    ],
)
def test_possible_credentials_never_echoed(tmp_path, line):
    path = tmp_path / "fitcheck.yaml"
    path.write_text(TEMPLATE.read_text() + "\n" + line)
    with pytest.raises(ValueError, match="Possible credentials") as error:
        load(path)
    assert line[2:] not in str(error.value)
