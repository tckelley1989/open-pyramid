"""Club staff: the general manager (BM.3b, Ruling 6).

Spec: docs/phase_b_spec.md, section "BM: the market", Ruling 6.
Constants: config.toml [gm], [transfers].
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from numpy.random import Generator


@dataclass
class GeneralManager:
    skill: float          # N(0, gm_sd)
    s: float              # Phi(skill), 0 to 1: how well he values and scouts players


def phi(x: float) -> float:
    """The standard normal distribution function."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def draw_gm(config: dict, rng: Generator) -> GeneralManager:
    skill = float(rng.normal(0.0, config["gm"]["gm_sd"]))
    return GeneralManager(skill=skill, s=phi(skill))


def band(s: float, config: dict) -> str:
    """poor, average, good or elite by s against [gm] bands."""
    cut, names = config["gm"]["bands"], config["gm"]["band_names"]
    return names[sum(s >= c for c in cut)]


def star_bias(s: float, starter: bool, config: dict) -> float:
    """Extra premium on a player who would start: star_bias_max x (1 - s); 0 otherwise."""
    return config["gm"]["star_bias_max"] * (1 - s) if starter else 0.0


def price_multiplier(s: float, starter: bool, config: dict) -> float:
    """What the general manager pays over plan: (1 + overbid) x (1 + star bias)."""
    return (1 + config["gm"]["overbid"]) * (1 + star_bias(s, starter, config))


def scout_sd(s: float, config: dict) -> float:
    """Perceived-ability error: scout_sd x (1.5 - s)."""
    return config["transfers"]["scout_sd"] * (1.5 - s)
