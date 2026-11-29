"""Validate the portable fit check configuration before planning any rounds."""

import re
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path

import yaml

ARMS = ("a", "b", "c")
VERSIONS = ("today", *ARMS)
SAMPLES = {
    "bundle": 1000,
    "confirm": 10_000,
    "ablate": 10_000,
    "swap": 10_000,
    "faceoff": 30_000,
}
CONFIRM = (10_000, 30_000)
SECRET = re.compile(
    r"(?:\b(?:ser\.|fs_[a-z]+_|gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{8,}"
    r"|https?://[^\s/]+:[^\s/]+@|\bFLAGSMITH_(?:ADMIN_TOKEN|ENV_KEY_[ABC])\s*[:=]"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)",
    re.IGNORECASE,
)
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
class LivePlan:
    eligibility: str
    completion: str
    conversion_window_seconds: int
    meaningful_lift: float
    samples: dict[str, int]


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
    live: LivePlan | None = None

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
            f"{label}: missing {sorted(missing)}; {len(unknown)} unrecognized field(s)."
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
    slug(key, "step")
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
            raise ValueError(f"{label} names an unknown step.")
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


def read_live(value: object) -> LivePlan:
    row = fields(
        value,
        "live",
        {"eligibility", "completion", "conversion_window_seconds", "meaningful_lift"},
        {"samples"},
    )
    minimums = {key: size for key, size in SAMPLES.items() if key != "confirm"}
    minimums.update({f"confirm-{index}": size for index, size in enumerate(CONFIRM, 1)})
    sizes = fields(row.get("samples", {}), "live.samples", set(), set(minimums))
    samples = {
        key: integer(sizes.get(key, size), f"live.samples.{key}", size)
        for key, size in minimums.items()
    }
    if not samples["bundle"] < samples["confirm-1"] < samples["confirm-2"]:
        raise ValueError(
            "Live bundle and confirmation samples must increase at each round."
        )
    return LivePlan(
        name(row["eligibility"], "live.eligibility"),
        name(row["completion"], "live.completion"),
        integer(row["conversion_window_seconds"], "live.conversion_window_seconds", 1),
        number(row["meaningful_lift"], "live.meaningful_lift", maximum=1),
        samples,
    )


def load(path: Path) -> Config:
    source = path.read_bytes()
    if SECRET.search(source.decode("utf-8")):
        raise ValueError(
            "Possible credentials in config. Use environment variables or an ignored .env file."
        )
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
        {"success_event", "seed", "live"},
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
        read_live(root["live"]) if "live" in root else None,
    )
