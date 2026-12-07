"""Module 3: double round-robin fixtures and match dates.

Spec: docs/phase_a_spec.md, section "Module 3: fixture scheduler".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.world import World


@dataclass
class Fixture:
    fixture_id: str
    tier: int
    division: str
    round: int
    date: date
    home_id: str
    away_id: str
    home_goals: int | None = None
    away_goals: int | None = None


def round_robin(club_ids: list[str], rng: Generator) -> list[list[tuple[str, str]]]:
    raise NotImplementedError


def assign_dates(n_rounds: int, season_year: int, calendar: dict) -> list[date]:
    raise NotImplementedError


def build_schedule(world: World, rng: Generator) -> list[Fixture]:
    raise NotImplementedError
