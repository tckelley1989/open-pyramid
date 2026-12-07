"""Module 4: placeholder club ratings from squad spending.

Spec: docs/phase_a_spec.md, section "Module 4: placeholder ratings".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyramid.world import Club, World


def squad_cost_cents(club: Club, world: World) -> int:
    """Base revenue from the market model x tier squad share x the club's spending multiplier."""
    raise NotImplementedError


def rate_clubs(world: World) -> None:
    """rating = clamp(base + slope * ln(cost / tier_median), floor, cap), from [ratings]."""
    raise NotImplementedError
