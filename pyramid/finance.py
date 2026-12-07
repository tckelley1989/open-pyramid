"""Module 6: the ledger, finance ticks, performance ranges and travel.

Spec: docs/phase_a_spec.md, section "Module 6: finance ticks and the ledger".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyramid.world import Club, TierRef, World


class Cat(StrEnum):
    MATCHDAY = "matchday"
    MEDIA = "media"
    MERIT = "merit"
    BROADCAST = "broadcast"
    PARACHUTE = "parachute"
    GRASSROOTS = "grassroots"
    COMMERCIAL = "commercial"
    OTHER = "other"
    SQUAD = "squad"
    OPS = "ops"
    ACADEMY = "academy"
    STADIUM = "stadium"
    MATCHDAY_COST = "matchday_cost"
    TRAVEL = "travel"
    ADMIN = "admin"
    OWNER_EQUITY = "owner_equity"
    TRANSFER = "transfer"


@dataclass(frozen=True)
class Entry:
    day: date
    account: str       # a club_id, or "league" for the media pool
    cat: Cat
    cents: int         # positive in, negative out
    memo: str


@dataclass(frozen=True)
class TripPlan:
    mode: str          # "bus", "commercial", "charter"
    nights: int        # 0 = match day, 1 = day before, 2 = two days before
    hotel: str         # "budget", "standard", "premium"


def post(world: World, ledger: list[Entry], account: str, day: date, cat: Cat, cents: int, memo: str) -> None:
    """The only function allowed to change cash_cents.

    Minimal version (built with module 4): club accounts only. Module 6 adds the
    league account for the media pool.
    """
    if account not in world.clubs:
        raise ValueError(f"post: unknown account {account!r}")
    if type(cents) is not int:
        raise TypeError(f"post: cents must be int, got {type(cents).__name__}")
    ledger.append(Entry(day=day, account=account, cat=cat, cents=cents, memo=memo))
    world.clubs[account].cash_cents += cents


def range_value(base: float, lo_pct: float, hi_pct: float, p: float) -> float:
    """Piecewise-linear v(p) between base x lo_pct, base and base x hi_pct, p in [-1, 1]."""
    raise NotImplementedError


def attendance(club: Club, world: World, recent_ppg: float) -> int:
    raise NotImplementedError


def great_circle_miles(lat1: float, lon1: float, lat2: float, lon2: float, cfg: dict) -> float:
    """One-way great-circle distance between two grounds. cfg = [travel]."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * cfg["earth_radius_miles"] * math.asin(math.sqrt(h))


def time_zone(lon: float, cfg: dict) -> int:
    """0 Eastern, 1 Central, 2 Mountain, 3 Pacific, from [travel].time_zone_longitudes."""
    return sum(lon < boundary for boundary in cfg["time_zone_longitudes"])


def default_plan(miles: float, tier: TierRef) -> TripPlan:
    """The tier's default: bus under default_bus_max_miles, else default_far_mode;
    a night in a default_hotel before the match beyond default_day_before_miles."""
    mode = "bus" if miles < tier.default_bus_max_miles else tier.default_far_mode
    nights = 1 if miles > tier.default_day_before_miles else 0
    return TripPlan(mode=mode, nights=nights, hotel=tier.default_hotel)


def trip_cost_cents(miles: float, plan: TripPlan, tier: TierRef) -> int:
    raise NotImplementedError


def travel_hours(miles: float, mode: str, cfg: dict) -> float:
    """One-way travel time: bus miles / bus_mph; flights add their overhead hours."""
    if mode == "bus":
        return miles / cfg["bus_mph"]
    if mode == "commercial":
        return cfg["commercial_overhead_hours"] + miles / cfg["commercial_mph"]
    if mode == "charter":
        return cfg["charter_overhead_hours"] + miles / cfg["charter_mph"]
    raise ValueError(f"unknown travel mode {mode!r}")


def trip_fatigue(miles: float, zones: int, plan: TripPlan, cfg: dict) -> float:
    """F = mode factor x hours x rest factor + zones x zone factor, plus the match-day
    surcharge for a same-day trip over the threshold. cfg = [travel]."""
    hours = travel_hours(miles, plan.mode, cfg)
    f = (cfg["mode_fatigue"][plan.mode] * hours * cfg["rest_factor"][plan.nights]
         + zones * cfg["zone_factor"][plan.nights])
    if plan.nights == 0 and hours > cfg["match_day_surcharge_hours"]:
        f += cfg["match_day_surcharge"]
    return f


def comfort(plan: TripPlan) -> int:
    raise NotImplementedError
