"""Collect synthetic or live evidence and validate arm and funnel counts."""

import json
from dataclasses import asdict
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from .config import ARMS, Config, fields, integer, number
from .flagsmith_admin import CLOUD, Admin, APIError, api_base, plan_data
from .runlog import now, timestamp
from .sim import Outcomes, assigned_arm


def simulate(config: Config, row: dict, sdk=None) -> dict:
    results = {
        arm: Outcomes(steps=dict.fromkeys((step.id for step in config.steps), 0))
        for arm in ARMS
    }
    for index in range(row["n"]):
        identity = f"sim-fitcheck-{row['cohort']}-{index:06d}"
        if sdk is None:
            arm = assigned_arm(identity, row["weights"])
            mix = row["mixes"][arm]
        else:
            flags = sdk.get_identity_flags(identity)
            plan = flags.get_flag(config.plan_flag)
            flow = flags.get_flag(config.flow_flag)
            if (
                not plan.enabled
                or json.loads(plan.value) != plan_data(row)
                or not flow.enabled
                or flow.value not in ARMS
            ):
                raise ValueError(
                    "The SDK key did not return this round's active plan and flow."
                )
            arm = flow.value
            mix = row["mixes"][arm]
            for piece, version in mix.items():
                switch = flags.get_flag(config.piece_flag(piece))
                resolved = (
                    "today"
                    if not switch.enabled
                    else version
                    if switch.value == "flow"
                    else switch.value
                )
                if resolved != version:
                    raise ValueError(
                        f"The SDK evaluated an unexpected value for {config.piece_flag(piece)}."
                    )
            if row.get("experiment") is not None:
                if not (
                    flow.experiment
                    and flow.experiment.in_experiment
                    and str(flow.experiment.id) == str(row["experiment"])
                    and flow.variant
                ):
                    raise ValueError(
                        "The SDK returned an unexpected experiment assignment."
                    )
                sdk.track_exposure_event(
                    config.flow_flag,
                    identity,
                    flow.variant,
                    metadata={"experiment_id": flow.experiment.id},
                )
        for event, elapsed in results[arm].walk(config, mix, identity):
            if sdk is not None and row.get("experiment") is not None:
                sdk.track_event(event, identifier=identity, value=elapsed)
    return {arm: asdict(result) for arm, result in results.items()}


def simulate_remote(
    config: Config, row: dict, admin: Admin, env: dict[str, str]
) -> dict:
    from flagsmith import Flagsmith
    from flagsmith.analytics import DEFAULT_EVENT_API_URL, EventProcessorConfig
    from flagsmith.exceptions import FlagsmithClientError

    key_name = f"FLAGSMITH_ENV_KEY_{row['lane'].upper()}"
    key = env.get(key_name)
    if not key:
        raise ValueError(
            f"Set {key_name} to the server-side SDK key for this environment."
        )
    default_events = (
        DEFAULT_EVENT_API_URL if admin.base == CLOUD else admin.base.removesuffix("v1/")
    )
    events = api_base(env.get("FLAGSMITH_EVENTS_URL", default_events))
    try:
        client = Flagsmith(
            environment_key=key,
            api_url=admin.base,
            enable_events=row.get("experiment") is not None,
            event_processor_config=EventProcessorConfig(events_api_url=events),
        )
        try:
            return simulate(config, row, client)
        finally:
            client.close()
    except FlagsmithClientError:
        raise ValueError(
            "Flagsmith SDK evaluation failed. Check the SDK key, endpoint and round status."
        ) from None


def validate_counts(config: Config, values: dict) -> dict:
    outcomes = fields(values, "arms", set(ARMS))
    checked = {}
    for arm in ARMS:
        data = fields(outcomes[arm], arm, {"n", "success", "steps"})
        n = integer(data["n"], f"{arm}.n")
        success = integer(data["success"], f"{arm}.success")
        if success > n:
            raise ValueError(f"{arm}.success exceeds exposures.")
        steps = fields(
            data["steps"], f"{arm}.steps", set(), {step.id for step in config.steps}
        )
        if steps and set(steps) != {step.id for step in config.steps}:
            raise ValueError(
                f"{arm} has only partial step counts. Supply all steps or an empty mapping."
            )
        at_risk = n
        for step in config.steps:
            if step.id in steps:
                passed = integer(steps[step.id], step.id)
                if not success <= passed <= at_risk:
                    raise ValueError(
                        f"{arm}.{step.id} violates the funnel count order."
                    )
                at_risk = passed
        checked[arm] = {"n": n, "success": success, "steps": steps}
    return checked


def snapshot(
    config: Config, row: dict, path: Path, *, cutoff: datetime | None = None
) -> dict:
    data = fields(
        json.loads(path.read_text(encoding="utf-8")),
        "snapshot",
        {"round", "arms"},
        {"source", "as_of"},
    )
    if data["round"] != row["cohort"]:
        raise ValueError("The snapshot cohort does not match the active round.")
    if row.get("source") == "live":
        if data.get("source") != "live":
            raise ValueError("The cohort export must declare live traffic.")
        as_of = timestamp(data.get("as_of"))
        if not timestamp(row["started"]) <= as_of <= timestamp(now()):
            raise ValueError(
                "The export timestamp must be between enrollment start and now."
            )
        if cutoff is not None and as_of < cutoff:
            raise ValueError(
                "Supply an export taken after the conversion window closed."
            )
    return validate_counts(config, data["arms"])


def native_results(
    config: Config,
    admin: Admin,
    environment: dict,
    row: dict,
    refresh: bool,
    *,
    cutoff: datetime | None = None,
) -> tuple[dict, dict] | None:
    path = admin.experiment_path(environment, row)
    if refresh:
        try:
            admin.call("POST", f"{path}results/refresh/", {})
        except APIError as error:
            if error.status != 429:
                raise
    try:
        computation = admin.call("GET", f"{path}results/").get("results") or {}
    except APIError as error:
        if error.status in (404, 405, 501):
            return None
        raise
    if not (payload := computation.get("payload")):
        return None
    if (
        (request := computation.get("refresh_requested_at"))
        and not computation.get("is_final")
        and (
            not computation.get("as_of")
            or timestamp(computation["as_of"]) < timestamp(request)
        )
    ):
        return None
    if cutoff is not None:
        as_of = computation.get("as_of")
        if not as_of or not cutoff <= timestamp(as_of) <= timestamp(now()):
            return None
    experiment = admin.call("GET", path)
    ids = {item["metric_name"]: item["metric"] for item in experiment["metrics"]}
    metrics = {item["metric_id"]: item for item in payload["metrics"]}
    primary = metrics.get(ids.get(f"{config.prefix}: {config.success_event}"))
    if not primary:
        return None

    results = {}
    inference = {}
    for arm in ARMS:
        key = "control" if arm == row["control"] else arm
        source = primary["variants"].get(key, {"n": 0, "sum": 0})
        results[arm] = {
            "n": whole(source["n"]),
            "success": whole(source["sum"]),
            "steps": {},
        }
        for step in config.steps:
            metric = (
                metrics.get(ids.get(f"{config.prefix}: {config.step_event(step)}"))
                or {}
            )
            cell = metric.get("variants", {}).get(key)
            if cell is not None and whole(cell["n"]) == results[arm]["n"]:
                results[arm]["steps"][step.id] = whole(cell["sum"])
        step_counts = results[arm]["steps"]
        funnel = [results[arm]["n"], *step_counts.values(), results[arm]["success"]]
        if len(step_counts) != len(config.steps) or any(
            earlier < later for earlier, later in pairwise(funnel)
        ):
            results[arm]["steps"] = {}
        if arm != row["control"] and (item := primary.get("inference", {}).get(key)):
            inference[arm] = {
                "chance_to_win": number(
                    item["chance_to_win"], "win probability", maximum=1
                ),
                **{
                    field: number(item[field], field, -1_000_000, 1_000_000)
                    for field in ("lift", "ci_low", "ci_high")
                },
            }
    return validate_counts(config, results), inference


def whole(value: object) -> int:
    if type(value) not in (int, float) or not 0 <= value < 2**53 or value != int(value):
        raise ValueError(
            "Flagsmith occurrence results must be nonnegative whole counts."
        )
    return int(value)
