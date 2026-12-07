"""The daily clock. The only module that mutates world state.

Spec: docs/phase_a_spec.md, section "The simulation loop".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import World


@dataclass
class SeasonResult:
    season_year: int
    tables: dict = field(default_factory=dict)
    playoffs: dict = field(default_factory=dict)
    movement: object | None = None


def run_season(world: World, ledger: list[Entry], rng: Generator) -> SeasonResult:
    raise NotImplementedError


def result_hash(result: SeasonResult) -> str:
    """Stable hash of a season's results, for invariant 10."""
    raise NotImplementedError
