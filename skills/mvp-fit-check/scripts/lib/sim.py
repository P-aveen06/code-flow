"""Walk an ordered journey using sticky identity assignments and configured hypotheses."""

from dataclasses import dataclass, field
from hashlib import sha256
from itertools import accumulate
from math import prod
from random import Random

from .config import ARMS, Config, Effect


def assigned_arm(identity: str, weights: dict[str, int]) -> str:
    bucket = (
        int.from_bytes(sha256(identity.encode()).digest()[:8], "big") * 100 // 2**64
    )
    return next(
        arm
        for arm, cutoff in zip(ARMS, accumulate(weights[arm] for arm in ARMS))
        if bucket < cutoff
    )


@dataclass
class Outcomes:
    n: int = 0
    success: int = 0
    steps: dict[str, int] = field(default_factory=dict)
    total_ms: float = 0
    total_clicks: int = 0
    dead_clicks: int = 0

    def walk(
        self, config: Config, mix: dict[str, str], identity: str
    ) -> list[tuple[str, float]]:
        random = Random(f"{config.seed}:{identity}")
        self.n += 1
        elapsed = 0.0
        events = []
        for step in config.steps:
            effects: list[Effect] = []
            for piece, version in mix.items():
                configured = config.pieces[piece][version]
                effects.extend(
                    configured[key] for key in ("all", step.id) if key in configured
                )
            elapsed += (
                random.lognormvariate(0, step.sigma)
                * step.median_ms
                * prod(effect.duration for effect in effects)
            )
            expected_dead = step.dead_clicks * prod(
                effect.dead_click_rate for effect in effects
            )
            whole_dead = int(expected_dead)
            dead = whole_dead + (random.random() < expected_dead - whole_dead)
            self.dead_clicks += dead
            self.total_clicks += step.clicks + dead
            probability = min(
                1, step.probability * prod(effect.probability for effect in effects)
            )
            if random.random() >= probability:
                break
            self.steps[step.id] = self.steps.get(step.id, 0) + 1
            events.append((config.step_event(step), elapsed))
        else:
            self.success += 1
            events.append((config.success_event, elapsed))
        self.total_ms += elapsed
        return events
