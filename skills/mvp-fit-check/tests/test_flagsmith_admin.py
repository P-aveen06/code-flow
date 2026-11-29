"""Keep the two Flagsmith string payload conventions distinct."""

from pathlib import Path

import pytest
from lib.config import load
from lib.flagsmith_admin import Admin

FIXTURE = Path(__file__).resolve().parents[1] / "templates/fitcheck.yaml"


@pytest.mark.parametrize("versioned", [False, True])
def test_string_encoding_in_managed_flags_and_environment_state(versioned, monkeypatch):
    admin = Admin.__new__(Admin)
    admin.config = load(FIXTURE)
    admin.feature_path = "projects/1/features/"
    admin.marker = "fixture"
    calls = []

    def call(method, path, payload):
        calls.append((method, path, payload))
        if path == admin.feature_path:
            return {
                "id": len(calls),
                "name": payload["name"],
                "multivariate_options": [],
            }
        if path.endswith("mv-options/"):
            assert payload["type"] == "unicode"
            return {
                "id": len(calls),
                "string_value": payload["string_value"],
                "key": payload["key"],
            }
        return None

    monkeypatch.setattr(admin, "call", call)
    monkeypatch.setattr(admin, "list", lambda path: [])
    features = admin.features(create=True)
    assert admin.options(features[admin.config.flow_flag]).keys() == {"a", "b", "c"}
    assert all(
        payload["default_enabled"] is False
        for _, path, payload in calls
        if path == admin.feature_path
    )

    state = {
        "id": 23,
        "enabled": False,
        "feature_state_value": None,
        "multivariate_feature_state_values": [],
    }
    monkeypatch.setattr(admin, "list", lambda path: [state])
    environment = {"id": 42, "api_key": "fake", "use_v2_feature_versioning": versioned}
    admin.set_flag(environment, features[admin.config.plan_flag], '{"round":"fake"}')
    method, path, payload = calls[-1]
    if versioned:
        assert method == "POST"
        assert path.startswith("environments/42/")
        payload = payload["feature_states_to_update"][0]
    else:
        assert method == "PATCH"
        assert payload["environment"] == 42
    assert payload["feature_state_value"] == {
        "type": "unicode",
        "string_value": '{"round":"fake"}',
    }
