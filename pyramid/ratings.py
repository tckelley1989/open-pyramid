"""Module 4: placeholder club ratings from squad spending.

Spec: docs/phase_a_spec.md, section "Module 4: placeholder ratings".
"""

from __future__ import annotations

import math
from statistics import median
from typing import TYPE_CHECKING

from pyramid.world import base_values

if TYPE_CHECKING:
    from pyramid.world import Club, World


def squad_cost_cents(club: Club, world: World) -> int:
    """Base revenue from the market model x tier squad share x the club's spending multiplier."""
    t = world.tiers[club.tier]
    return round(base_values(club, world).revenue_cents * t.squad_pct * club.spend_mult)


def rating_from_cost(cost_cents: int, tier_median_cents: float, cfg: dict) -> float:
    """clamp(base + slope * ln(cost / tier_median), floor, cap) with cfg = [ratings]."""
    raw = cfg["base"] + cfg["slope"] * math.log(cost_cents / tier_median_cents)
    return min(max(raw, cfg["floor"]), cfg["cap"])


def rate_clubs(world: World) -> None:
    """rating = clamp(base + slope * ln(cost / tier_median), floor, cap), from [ratings].

    Rates every club in a league against the median squad cost of its current tier,
    using its base revenue in that tier. Tier 4 pool clubs keep their rating.
    """
    cfg = world.config["ratings"]
    costs: dict[int, dict[str, int]] = {}
    for lg in world.leagues:
        tier_costs = costs.setdefault(lg.tier, {})
        for cid in lg.club_ids:
            tier_costs[cid] = squad_cost_cents(world.clubs[cid], world)
    for tier_costs in costs.values():
        tier_median = median(tier_costs.values())
        for cid, cost in tier_costs.items():
            world.clubs[cid].rating = rating_from_cost(cost, tier_median, cfg)
