"""Module 5: Poisson match model and knockout ties.

Spec: docs/phase_a_spec.md, section "Module 5: Poisson match model".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.schedule import Fixture
    from pyramid.world import Club, World


def expected_goals(home: Club, away: Club, cfg: dict) -> tuple[float, float]:
    raise NotImplementedError


def play_match(fx: Fixture, world: World, rng: Generator) -> Fixture:
    """Fill the score."""
    raise NotImplementedError


def play_knockout(fx: Fixture, world: World, rng: Generator) -> str:
    """Return the winner's club_id. Ties go to penalties per [knockout]."""
    raise NotImplementedError
