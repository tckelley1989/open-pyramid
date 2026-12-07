"""Module 1: data classes, world loader, validation and the market model.

Spec: docs/phase_a_spec.md, section "Module 1: world loader".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.identity import Identity


def load_config(data_dir: Path) -> dict:
    """Read data/config.toml. Every tunable constant comes from here."""
    with open(Path(data_dir) / "config.toml", "rb") as f:
        return tomllib.load(f)


@dataclass(frozen=True)
class TierRef:
    """One row of tiers.csv. Dollar columns are converted to integer cents on load."""
    tier: int
    league_home_games: int
    attendance_ref: int
    attendance_beta: float
    attendance_min_pct: float
    attendance_max_pct: float
    ticket_yield_ref_cents: int
    ticket_yield_beta: float
    ticket_yield_min_pct: float
    ticket_yield_max_pct: float
    per_cap_cents: int
    commercial_ref_cents: int
    commercial_beta: float
    commercial_min_pct: float
    commercial_max_pct: float
    other_ref_cents: int
    other_beta: float
    other_min_pct: float
    other_max_pct: float
    squad_pct: float
    ops_ref_cents: int
    academy_ref_cents: int
    stadium_fixed_ref_cents: int
    admin_ref_cents: int
    cost_elasticity: float
    charter_base_cents: int
    charter_per_rt_mile_cents: int
    default_bus_max_miles: int
    default_far_mode: str
    default_hotel: str
    default_day_before_miles: int


@dataclass(frozen=True)
class BaseValues:
    """A club's base (p = 0) values from the market model, before performance ranges."""
    attendance: int
    ticket_yield_cents: int
    commercial_cents: int
    other_cents: int
    revenue_cents: int


@dataclass
class Club:
    club_id: str
    market: str
    state: str
    metro: str
    metro_pop: int
    lat: float
    lon: float
    tier: int
    division: str            # "National", "East", "West", "Northeast", ...
    market_share: float      # recomputed after movement
    culture: float           # seeded from culture_seed, fixed in Phase A
    standing: float          # performance momentum, -1 to +1
    spend_mult: float        # lognormal draw, fixed for the club
    identity: Identity | None
    cash_cents: int
    rating: float = 10.0     # set by module 4 each season
    morale: float = 0.0      # travel morale, -1 to +1


@dataclass
class League:
    tier: int
    division: str
    club_ids: list[str]


@dataclass
class World:
    season_year: int
    clubs: dict[str, Club]
    leagues: list[League]
    config: dict
    tiers: dict[int, TierRef]
    tier4_pool: list[str] = field(default_factory=list)


def load_world(data_dir: Path, start_year: int, rng: Generator) -> World:
    raise NotImplementedError


def validate_world(world: World) -> None:
    """Raise ValueError on any shape error: 1x20, 2x18, 4x16, unique ids, one league per club."""
    raise NotImplementedError


def base_values(club: Club, world: World) -> BaseValues:
    """The market model: ref x (metro_pop / pop_ref)^beta x share x culture (exponents per line)."""
    raise NotImplementedError
