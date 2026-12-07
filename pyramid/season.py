"""Module 7: standings, playoffs, promotion and relegation, media settlement, rollover.

Spec: docs/phase_a_spec.md, section "Module 7: season-end pass".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.schedule import Fixture
    from pyramid.world import League, World


@dataclass
class Row:
    club_id: str
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0


@dataclass
class PlayoffResult:
    winner_id: str | None = None
    rounds: list[list[tuple[str, str, str]]] = field(default_factory=list)   # (home, away, winner)


@dataclass
class Movement:
    promoted: list[tuple[str, int, str]] = field(default_factory=list)       # (club_id, new_tier, new_division)
    relegated: list[tuple[str, int, str]] = field(default_factory=list)


def standings(fixtures: list[Fixture], league: League, rng: Generator) -> list[Row]:
    raise NotImplementedError


def title_playoff(table: list[Row], world: World, rng: Generator) -> PlayoffResult:
    raise NotImplementedError


def promotion_playoffs(world: World, tables: dict, rng: Generator) -> PlayoffResult:
    raise NotImplementedError


def move_clubs(world: World, tables: dict, playoffs: PlayoffResult, rng: Generator) -> Movement:
    raise NotImplementedError


def settle_media(world: World, ledger: list[Entry], tables: dict) -> None:
    raise NotImplementedError


def roll_over(world: World, rng: Generator) -> None:
    """New year, recompute market shares, re-rate, rebuild schedule."""
    raise NotImplementedError
