"""Club staff: the general manager (BM.3b, Ruling 6).

Spec: docs/phase_b_spec.md, section "BM: the market", Ruling 6.
Constants: config.toml [gm], [transfers].
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from numpy.random import Generator

from pyramid.precision import fix


@dataclass
class GeneralManager:
    skill: float          # N(0, gm_sd)
    s: float              # Phi(skill), 0 to 1: how well he values and scouts players
    contract_end: int | None = None   # BM.5: last season of his contract
    wage_cents: int = 0               # BM.5: annual, posted weekly as STAFF


@dataclass
class Coach:
    quality: float        # N(0, coach_sd), ability points: the level club edge reverts to
    contract_end: int     # last season of his contract
    wage_cents: int       # annual, posted weekly as STAFF


def _wage(usd: list, tier: int) -> int:
    return round(usd[min(tier, len(usd)) - 1] * 100)


def contract_end(season_year: int, config: dict, rng: Generator) -> int:
    lo, hi = config["coach"]["contract_years"]
    return season_year + int(rng.integers(lo, hi + 1)) - 1


def draw_coach(tier: int, season_year: int, config: dict, rng: Generator) -> Coach:
    """A new head coach: quality, then a 2-3 year contract at the tier's wage."""
    quality = float(rng.normal(0.0, config["coach"]["coach_sd"]))
    return Coach(quality, contract_end(season_year, config, rng),
                 _wage(config["coach"]["wage_usd"], tier))


def hire_gm(tier: int, season_year: int, config: dict, rng: Generator) -> GeneralManager:
    """A new general manager: skill, then a 2-3 year contract at the tier's wage."""
    gm = draw_gm(config, rng)
    gm.contract_end = contract_end(season_year, config, rng)
    gm.wage_cents = _wage(config["coach"]["gm_wage_usd"], tier)
    return gm


def renew(person, tier: int, season_year: int, config: dict, rng: Generator, usd_key: str) -> None:
    """A contract that has run out renews for 2-3 years at the current tier's wage."""
    if person.contract_end is not None and person.contract_end < season_year:
        person.contract_end = contract_end(season_year, config, rng)
        person.wage_cents = _wage(config["coach"][usd_key], tier)


def years_left(person, season_year: int) -> int:
    return max((person.contract_end or season_year) - season_year + 1, 0)


def phi(x: float) -> float:
    """The standard normal distribution function."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def draw_gm(config: dict, rng: Generator) -> GeneralManager:
    skill = float(rng.normal(0.0, config["gm"]["gm_sd"]))
    return GeneralManager(skill=skill, s=fix(phi(skill), config))


def band(s: float, config: dict) -> str:
    """poor, average, good or elite by s against [gm] bands."""
    cut, names = config["gm"]["bands"], config["gm"]["band_names"]
    return names[sum(s >= c for c in cut)]


def coach_band(quality: float, config: dict) -> str:
    """poor, average, good or elite: the coach's quality as a share of N(0, coach_sd)."""
    return band(fix(phi(quality / config["coach"]["coach_sd"]), config), config)


def star_bias(s: float, starter: bool, config: dict) -> float:
    """Extra premium on a player who would start: star_bias_max x (1 - s); 0 otherwise."""
    return config["gm"]["star_bias_max"] * (1 - s) if starter else 0.0


def price_multiplier(s: float, starter: bool, config: dict) -> float:
    """What the general manager pays over plan: (1 + overbid) x (1 + star bias)."""
    return (1 + config["gm"]["overbid"]) * (1 + star_bias(s, starter, config))


def scout_sd(s: float, config: dict) -> float:
    """Perceived-ability error: scout_sd x (1.5 - s)."""
    return config["transfers"]["scout_sd"] * (1.5 - s)
