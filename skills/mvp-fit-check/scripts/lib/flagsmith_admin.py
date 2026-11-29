"""Provision scoped Flagsmith flags, environments and experiment rounds."""

from __future__ import annotations

import json
import os
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

from .config import ARMS, VERSIONS, Config

CLOUD = "https://api.flagsmith.com/api/v1/"


class APIError(ValueError):
    def __init__(self, method: str, status: int):
        self.status = status
        super().__init__(f"Flagsmith Admin API {method} returned HTTP {status}.")


def settings(path: Path) -> dict[str, str]:
    result = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not (
                match := re.fullmatch(
                    r"\s*(?:export\s+)?(FLAGSMITH_\w+)\s*=\s*(.*?)\s*", line
                )
            ):
                continue
            key, value = match.groups()
            if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            result[key] = value
    return {**result, **os.environ}


def api_base(value: str, *, sdk: bool = False) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
        or (
            parsed.scheme == "http"
            and parsed.hostname not in ("localhost", "127.0.0.1", "::1")
        )
        or (sdk and not parsed.path.rstrip("/").endswith("/api/v1"))
    ):
        location = " ending in /api/v1/" if sdk else ""
        raise ValueError(
            f"Use an HTTPS URL{location}, or HTTP on loopback, without credentials, query or fragment."
        )
    return value.rstrip("/") + "/"


def plan_data(row: dict) -> dict:
    experiment = row.get("experiment")
    return {
        "round": row["cohort"],
        "arms": row["mixes"],
        "experiment": experiment is not None,
        "experiment_id": experiment,
        "source": row["source"],
    }


class Admin:
    def __init__(self, config: Config, env: dict[str, str]):
        if not (token := env.get("FLAGSMITH_ADMIN_TOKEN")):
            raise ValueError(
                "Set FLAGSMITH_ADMIN_TOKEN in the environment or local .env."
            )
        self.base = api_base(env.get("FLAGSMITH_API_URL", CLOUD), sdk=True)
        self.token = token
        self.scheme = "Api-Key"
        self.session = requests.Session()
        self.config = config
        self.marker = f"Managed by MVP Fit Check ({config.prefix})"
        project = self.find(self.list("projects/"), config.project, "project")
        self.project_path = f"projects/{project['id']}/"
        self.feature_path = f"{self.project_path}features/"

    def call(self, method: str, target: str, payload: dict | None = None):
        url = urljoin(self.base, target)
        if not url.startswith(self.base):
            raise ValueError(
                "Flagsmith returned a pagination path outside its configured API."
            )
        for scheme in dict.fromkeys((self.scheme, "Token")):
            try:
                response = self.session.request(
                    method,
                    url,
                    json=payload,
                    headers={
                        "Authorization": f"{scheme} {self.token}",
                        "Accept": "application/json",
                    },
                    allow_redirects=False,
                    timeout=20,
                )
            except requests.RequestException:
                raise ValueError(
                    f"Flagsmith Admin API {method} request failed."
                ) from None
            if response.status_code != 401:
                break
        if not 200 <= response.status_code < 300:
            raise APIError(method, response.status_code)
        self.scheme = scheme
        try:
            return response.json() if response.content else None
        except ValueError:
            raise ValueError("Flagsmith Admin API returned invalid JSON.") from None

    def list(self, path: str) -> list[dict]:
        rows = []
        seen = set()
        while path:
            if path in seen:
                raise ValueError("Flagsmith repeated a pagination path.")
            seen.add(path)
            page = self.call("GET", path)
            if isinstance(page, list):
                return rows + page
            rows.extend(page["results"])
            path = page.get("next")
        return rows

    @staticmethod
    def find(
        records: list[dict], name: str, resource: str, *, optional: bool = False
    ) -> dict | None:
        matches = [row for row in records if row["name"].casefold() == name.casefold()]
        if not matches and optional:
            return None
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one Flagsmith {resource} named {name}.")
        return matches[0]

    def environment(self, base: str, lane: str = "a", *, clone: bool = False) -> dict:
        environments = self.list(f"{self.project_path}environments/")
        source = self.find(environments, base, "environment")
        if lane == "a":
            return source
        lane_name = f"{source['name']} - {self.config.prefix} lane {lane.upper()}"
        existing = self.find(environments, lane_name, "lane", optional=True)
        if existing:
            return existing
        if not clone:
            raise ValueError(f"Run setup --lanes to provision {lane_name}.")
        self.call("POST", f"{self.env_path(source)}clone/", {"name": lane_name})
        return self.environment(base, lane)

    @staticmethod
    def env_path(environment: dict) -> str:
        return f"environments/{environment['api_key']}/"

    def target(self, environment: dict) -> str:
        return sha256(
            f"{self.base}:{self.project_path}:{environment['id']}".encode()
        ).hexdigest()

    def specifications(self) -> dict[str, tuple[str, ...]]:
        return {
            self.config.flow_flag: ARMS,
            self.config.plan_flag: (),
            **{self.config.piece_flag(piece): VERSIONS for piece in self.config.pieces},
        }

    def features(self, *, create: bool = False) -> dict[str, dict]:
        found = {row["name"].casefold(): row for row in self.list(self.feature_path)}
        specifications = self.specifications()
        for name in specifications:
            if name in found and found[name].get("description") != self.marker:
                raise ValueError(
                    f"Flag {name} already exists outside this fit check. Choose a new prefix."
                )
        for name, versions in specifications.items():
            feature = found.get(name)
            if feature is None:
                if not create:
                    raise ValueError(f"Flag {name} is missing. Run setup first.")
                feature = self.call(
                    "POST",
                    self.feature_path,
                    {
                        "name": name,
                        "description": self.marker,
                        "type": "MULTIVARIATE" if versions else "STANDARD",
                        "default_enabled": False,
                    },
                )
                found[name] = feature
            options = self.options(feature)
            for value in versions:
                if value in options:
                    if options[value].get("key") != value:
                        raise ValueError(f"Flag {name} has an unexpected option key.")
                elif create:
                    option = self.call(
                        "POST",
                        f"{self.feature_path}{feature['id']}/mv-options/",
                        {
                            "feature": feature["id"],
                            "type": "unicode",
                            "string_value": value,
                            "key": value,
                            "default_percentage_allocation": 0,
                        },
                    )
                    feature.setdefault("multivariate_options", []).append(option)
                else:
                    raise ValueError(
                        f"Flag {name} is missing option {value}. Run setup again."
                    )
            if self.options(feature).keys() != set(versions):
                raise ValueError(f"Flag {name} has unexpected options.")
        return {name: found[name] for name in specifications}

    @staticmethod
    def options(feature: dict) -> dict[str, dict]:
        return {
            option["string_value"]: option
            for option in feature.get("multivariate_options", [])
        }

    def set_flag(
        self,
        environment: dict,
        feature: dict,
        value: str,
        weights: dict[str, int] | None = None,
        *,
        enabled: bool = True,
    ) -> None:
        feature_id = feature["id"]
        states = self.list(
            f"{self.env_path(environment)}featurestates/?feature={feature_id}"
        )
        if len(states) != 1:
            raise ValueError(f"Expected one environment state for {feature['name']}.")
        state = states[0]
        current = {
            row["multivariate_feature_option"]: row
            for row in state["multivariate_feature_state_values"]
        }
        options = self.options(feature)
        desired = {
            row["id"]: (weights or {}).get(key, 0) for key, row in options.items()
        }
        actual = {
            option: row["percentage_allocation"]
            for option, row in current.items()
            if row["percentage_allocation"]
        }
        if (
            state["enabled"] == enabled
            and state["feature_state_value"] == value
            and actual
            == {option: weight for option, weight in desired.items() if weight}
        ):
            return
        payload = {
            "enabled": enabled,
            "feature_state_value": {"type": "unicode", "string_value": value},
        }
        if desired:
            payload["multivariate_feature_state_values"] = [
                {
                    **({"id": current[option]["id"]} if option in current else {}),
                    "multivariate_feature_option": option,
                    "percentage_allocation": weight,
                }
                for option, weight in desired.items()
            ]
        if environment.get("use_v2_feature_versioning"):
            self.call(
                "POST",
                f"environments/{environment['id']}/features/{feature_id}/versions/",
                {"publish_immediately": True, "feature_states_to_update": [payload]},
            )
        else:
            self.call(
                "PATCH",
                f"features/featurestates/{state['id']}/",
                {"environment": environment["id"], **payload},
            )

    def experiment_api(self, environment: dict) -> list[dict] | None:
        try:
            return self.list(f"{self.env_path(environment)}experiments/")
        except APIError as error:
            if error.status in (404, 405, 501):
                return None
            raise

    def assert_idle(self, environment: dict, feature: dict) -> bool:
        experiments = self.experiment_api(environment)
        if experiments is None:
            return False
        if any(
            exp["feature"]["id"] == feature["id"]
            and exp["status"] in ("running", "paused")
            for exp in experiments
        ):
            raise ValueError(
                "A Flagsmith experiment is still active on the flow flag. Finalize it before changing rounds."
            )
        return bool(
            self.list(
                f"{self.env_path(environment)}warehouse-connections/?exclude_event_stats=true"
            )
        )

    def native_start(
        self, environment: dict, feature: dict, row: dict, weights: dict[str, int]
    ) -> int:
        path = self.env_path(environment)
        metrics_path = f"{path}experiment-metrics/"
        existing = {metric["name"]: metric for metric in self.list(metrics_path)}
        attachments = []
        events = [
            self.config.success_event,
            *(self.config.step_event(step) for step in self.config.steps),
        ]
        for event in events:
            metric_name = f"{self.config.prefix}: {event}"
            body = {
                "name": metric_name,
                "aggregation": "occurrence",
                "direction": "up",
                "definition": {"version": 1, "event": event},
            }
            metric = existing.get(metric_name)
            if metric is None:
                metric = self.call("POST", metrics_path, body)
            elif any(metric.get(key) != value for key, value in body.items()):
                raise ValueError(
                    f"Existing metric {metric_name} has a different definition."
                )
            attachments.append(
                {"metric": metric["id"], "expected_direction": "increase"}
            )
        options = self.options(feature)
        experiment = self.call(
            "POST",
            f"{path}experiments/",
            {
                "feature": feature["id"],
                "name": row["cohort"],
                "hypothesis": f"Compare journey completion for the {row['phase']} round.",
                "metrics": attachments,
                "experiment_rollout": {
                    "enabled": False,
                    "rollout_percentage": 100,
                    "feature_state_value": {"type": "string", "value": row["control"]},
                    "multivariate_feature_state_values": [
                        {
                            "multivariate_feature_option": option["id"],
                            "percentage_allocation": weights[arm],
                        }
                        for arm, option in options.items()
                    ],
                },
            },
        )
        return experiment["id"]

    def experiment_path(self, environment: dict, row: dict) -> str:
        return f"{self.env_path(environment)}experiments/{row['experiment']}/"

    def start(
        self,
        environment: dict,
        row: dict,
        save,
        *,
        require_native: bool,
        app_results: bool = False,
    ) -> None:
        features = self.features()
        enabled = self.assert_idle(environment, features[self.config.flow_flag])
        if require_native and not enabled:
            raise ValueError(
                "Connect a warehouse or pass --local-results for your own live telemetry."
            )
        plan = features[self.config.plan_flag]
        if self.flag_state(environment, plan)["enabled"]:
            raise ValueError(
                "A different plan is already admitting traffic in this environment."
            )
        weights = {
            arm: weight if arm != row["control"] else 0
            for arm, weight in row["weights"].items()
        }
        flow = features[self.config.flow_flag]
        self.set_flag(environment, flow, row["control"], weights)
        for piece in self.config.pieces:
            value = "today" if piece in row["removed"] else "flow"
            if row["phase"] == "swap" and piece != row["piece"]:
                value = row["mixes"][row["control"]][piece]
            self.set_flag(environment, features[self.config.piece_flag(piece)], value)
        if enabled and not app_results:
            row["experiment"] = self.native_start(environment, flow, row, weights)
            save(row)
            self.call("POST", f"{self.experiment_path(environment, row)}start/", {})
        self.set_flag(environment, plan, self.payload(row))

    def payload(self, row: dict) -> str:
        return json.dumps(plan_data(row), separators=(",", ":"))

    def flag_state(self, environment: dict, feature: dict) -> dict:
        states = self.list(
            f"{self.env_path(environment)}featurestates/?feature={feature['id']}"
        )
        if len(states) != 1:
            raise ValueError(f"Cannot verify one state for {feature['name']}.")
        return states[0]

    def stop_enrollment(self, environment: dict, row: dict) -> None:
        plan = self.features()[self.config.plan_flag]
        state = self.flag_state(environment, plan)
        if state["enabled"]:
            active = state["feature_state_value"]
            if (
                not isinstance(active, str)
                or json.loads(active).get("round") != row["cohort"]
            ):
                raise ValueError("A different cohort is active in this environment.")
        self.set_flag(environment, plan, "{}", enabled=False)

    def finish(self, environment: dict, row: dict, *, recover: bool = False) -> None:
        self.stop_enrollment(environment, row)
        if recover and row.get("experiment") is None:
            flow = self.features()[self.config.flow_flag]
            matches = [
                exp
                for exp in self.experiment_api(environment) or []
                if exp["feature"]["id"] == flow["id"] and exp["name"] == row["cohort"]
            ]
            if len(matches) > 1:
                raise ValueError(
                    "Inspect the matching native experiments before closing this round."
                )
            if matches:
                row["experiment"] = matches[0]["id"]
        if row.get("experiment") is not None:
            path = self.experiment_path(environment, row)
            experiment = self.call("GET", path)
            if experiment["status"] in ("running", "paused"):
                self.call("POST", f"{path}complete/", {"rollout_decision": "control"})

    def pin(self, environment: dict, piece: str, value: str) -> None:
        features = self.features()
        if self.flag_state(environment, features[self.config.plan_flag])["enabled"]:
            raise ValueError("Finalize the active cohort before pinning.")
        self.set_flag(environment, features[self.config.piece_flag(piece)], value)
