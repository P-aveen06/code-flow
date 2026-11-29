"""Validate the portable fit check configuration before planning any rounds."""

import re
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path

import yaml

ARMS = ("a", "b", "c")
VERSIONS = ("today", *ARMS)
SLUG = re.compile(r"[a-z][a-z0-9_]{0,39}")


@dataclass(frozen=True)
class Step:
    id: str
    probability: float
    median_ms: float
    sigma: float
    clicks: int
    dead_clicks: float


@dataclass(frozen=True)
class Effect:
    probability: float
    duration: float
    dead_click_rate: float


@dataclass(frozen=True)
class Config:
    digest: str
    name: str
    prefix: str
    project: str
    success_event: str
    target: float
    max_dropoff: float
    steps: tuple[Step, ...]
    pieces: dict[str, dict[str, dict[str, Effect]]]
    seed: int
    variant_notes: dict[str, dict[str, str]]

    @property
    def flow_flag(self) -> str:
        return f"{self.prefix}_flow"

    @property
    def plan_flag(self) -> str:
        return f"{self.prefix}_plan"

    def piece_flag(self, piece: str) -> str:
        return f"ui_{self.prefix}_{piece}"

    def step_event(self, step: Step) -> str:
        return f"{self.prefix}_step_{step.id}"


def mapping(value: object, label: str) -> dict:
    if not isinstance(value, dict) or any(not isinstance(k, str) for k in value):
        raise ValueError(f"{label} must be a mapping with string keys.")
    return value


def fields(
    value: object, label: str, required: set[str], optional: set[str] = frozenset()
) -> dict:
    row = mapping(value, label)
    missing = required - row.keys()
    unknown = row.keys() - required - optional
    if missing or unknown:
        raise ValueError(
            f"{label}: missing {sorted(missing)}; unknown {sorted(unknown)}."
        )
    return row


def slug(value: object, label: str) -> str:
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError(
            f"{label} must start with a lowercase letter and use up to 40 letters, digits or underscores."
        )
    return value


def number(
    value: object, label: str, minimum: float = 0, maximum: float = 1_000_000
) -> float:
    if (
        type(value) not in (int, float)
        or not minimum <= value <= maximum
        or not isfinite(value)
    ):
        raise ValueError(f"{label} must be a number between {minimum} and {maximum}.")
    return float(value)


def integer(value: object, label: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer of at least {minimum}.")
    return value


def name(value: object, label: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or "\n" in value
        or "\r" in value
    ):
        raise ValueError(f"{label} must be a nonempty single line of text.")
    return value.strip()


def read_step(key: str, value: object) -> Step:
    row = fields(
        value, key, {"probability"}, {"median_ms", "sigma", "clicks", "dead_clicks"}
    )
    return Step(
        slug(key, "step"),
        number(row["probability"], key, maximum=1),
        number(row.get("median_ms", 0), key, maximum=86_400_000),
        number(row.get("sigma", 0), key, maximum=3),
        integer(row.get("clicks", 0), key),
        number(row.get("dead_clicks", 0), key, maximum=1000),
    )


def read_effects(value: object, label: str, steps: set[str]) -> dict[str, Effect]:
    effects = {}
    for key, params in mapping(value, label).items():
        if key not in steps and key != "all":
            raise ValueError(f"{label} names unknown step {key!r}.")
        row = fields(
            params,
            f"{label}.{key}",
            set(),
            {"probability", "duration", "dead_click_rate"},
        )
        effects[key] = Effect(
            *(
                number(row.get(field, 1), f"{label}.{field}", maximum=10)
                for field in ("probability", "duration", "dead_click_rate")
            )
        )
    return effects


class ConfigLoader(yaml.SafeLoader):
    """Reject duplicated entries before they can change a hypothesis silently."""

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep=deep)
        if len(result) != len(node.value):
            raise ValueError(
                f"Duplicate YAML key near line {node.start_mark.line + 1}."
            )
        return result


def load(path: Path) -> Config:
    source = path.read_bytes()
    try:
        parsed = yaml.load(source, Loader=ConfigLoader)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        location = f" near line {mark.line + 1}" if mark is not None else ""
        raise ValueError(f"Invalid YAML{location}.") from None
    root = fields(
        parsed,
        "config",
        {"name", "prefix", "project", "journey", "pieces", "mvp"},
        {"success_event", "seed"},
    )
    steps = tuple(
        read_step(key, value)
        for key, value in mapping(root["journey"], "journey").items()
    )
    step_ids = {step.id for step in steps}
    if "all" in step_ids or not steps:
        raise ValueError(
            "Define at least one journey step and reserve 'all' for shared effects."
        )
    pieces = {}
    notes = {}
    for piece, value in mapping(root["pieces"], "pieces").items():
        slug(piece, "piece")
        versions = fields(value, piece, set(VERSIONS), {"notes"})
        note_values = fields(
            versions.get("notes", {}), f"{piece}.notes", set(), set(VERSIONS)
        )
        notes[piece] = {
            key: name(note, f"{piece}.notes.{key}") for key, note in note_values.items()
        }
        pieces[piece] = {
            key: read_effects(versions[key], f"{piece}.{key}", step_ids)
            for key in VERSIONS
        }
    if not pieces:
        raise ValueError("Define at least one piece.")
    mvp = fields(root["mvp"], "mvp", {"target_completion", "max_step_dropoff"})
    prefix = slug(root["prefix"], "prefix")
    event = slug(root.get("success_event", "journey_completed"), "success_event")
    if event in {f"{prefix}_step_{step.id}" for step in steps}:
        raise ValueError("The success event must differ from every step event.")
    return Config(
        sha256(source).hexdigest(),
        name(root["name"], "name"),
        prefix,
        name(root["project"], "project"),
        event,
        number(mvp["target_completion"], "target_completion", maximum=1),
        number(mvp["max_step_dropoff"], "max_step_dropoff", maximum=1),
        steps,
        pieces,
        integer(root.get("seed", 7), "seed"),
        notes,
    )
