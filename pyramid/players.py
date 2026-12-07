"""Module 4: players, the talent market and team ratings.

Spec: docs/phase_a_spec.md, section "Module 4: players and the talent market".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import Club, World


@dataclass
class Player:
    player_id: str
    position: str            # "GK", "DF", "MF", "FW"
    age: int
    ability: int             # hidden current ability, 1-200
    potential: int           # hidden ceiling, ability <= potential <= 200
    home_grown: bool         # False for imports
    club_id: str | None      # a club_id; None = free agent
    wage_cents: int          # annual
    contract_end: int        # last season year of the contract


@dataclass(frozen=True)
class TeamRating:
    attack: float            # ability units
    defense: float


def generate_pool(world: World, rng: Generator) -> dict[str, Player]:
    """The domestic pool at world creation: pool_ratio x roster spots, exponential talent tail."""
    raise NotImplementedError


def squad_budget_cents(club: Club, world: World) -> int:
    """Re-exported from world.py so module 4 callers have one import."""
    from pyramid.world import squad_budget_cents as _sb
    return _sb(club, world)


def world_wage_cents(ability: int, cfg: dict) -> int:
    """world_wage_ref x 2^((ability - ref_ability) / doubling), in cents."""
    raise NotImplementedError


def develop(players: dict[str, Player], rng: Generator, cfg: dict) -> None:
    """Age a year; grow toward potential before peak_age, decline after decline_age; retire."""
    raise NotImplementedError


def youth_intake(world: World, rng: Generator) -> list[Player]:
    """New 17-year-old free agents, enough to hold the pool near pool_ratio x roster spots."""
    raise NotImplementedError


def foreign_drain(world: World, ledger: list[Entry], rng: Generator) -> list[str]:
    """Sell abroad every player whose club cannot meet world wage / home_preference; return ids."""
    raise NotImplementedError


def transfer_window(world: World, ledger: list[Entry], rng: Generator) -> None:
    """The July 1 window: develop, intake, expiry, drain, market rounds, imports, fill, wages settle."""
    raise NotImplementedError


def best_xi(club: Club, world: World) -> list[Player]:
    raise NotImplementedError


def team_rating(xi: list[Player], cfg: dict) -> TeamRating:
    """CES by unit (FW rho 4, MF rho 1, DF rho -2), GK weight in defense, midfield blend."""
    raise NotImplementedError


def rate_clubs(world: World) -> None:
    """Set club.attack and club.defense from each club's best XI."""
    raise NotImplementedError
