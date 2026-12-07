"""Module 6: the ledger, finance ticks, performance ranges and travel.

Spec: docs/phase_a_spec.md, section "Module 6: finance ticks and the ledger".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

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


def default_plan(miles: float, tier: TierRef) -> TripPlan:
    raise NotImplementedError


def trip_cost_cents(miles: float, plan: TripPlan, tier: TierRef) -> int:
    raise NotImplementedError


def trip_fatigue(miles: float, zones: int, plan: TripPlan, cfg: dict) -> float:
    raise NotImplementedError


def comfort(plan: TripPlan) -> int:
    raise NotImplementedError
