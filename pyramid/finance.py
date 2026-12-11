"""Module 6: the ledger, finance ticks, performance ranges and travel.

Spec: docs/phase_a_spec.md, section "Module 6: finance ticks and the ledger".
Constants: config.toml [finance], [media], [performance], [travel], [morale]; tiers.csv.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING

from pyramid.world import (
    CENTS_PER_DOLLAR,
    base_values,
    tier_reference_revenue_cents,
)

if TYPE_CHECKING:
    from pyramid.schedule import Fixture
    from pyramid.world import Club, TierRef, World

LEAGUE = "league"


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
    OWNER_DIVIDEND = "owner_dividend"
    STAFF = "staff"
    TRANSFER = "transfer"


@dataclass(frozen=True)
class Entry:
    day: date
    account: str       # a club_id, or "league" for the media pool
    cat: Cat
    cents: int         # positive in, negative out
    memo: str


@dataclass(frozen=True)
class TravelPolicy:
    """An owner's standing travel policy (Phase B): bus under bus_max_miles, else far_mode;
    a night in a `hotel` before the match beyond day_before_miles."""
    bus_max_miles: float
    far_mode: str      # "commercial" or "charter"
    hotel: str         # "budget", "standard", "premium"
    day_before_miles: float


@dataclass(frozen=True)
class TripPlan:
    mode: str          # "bus", "commercial", "charter"
    nights: int        # 0 = match day, 1 = day before, 2 = two days before
    hotel: str         # "budget", "standard", "premium"


def post(world: World, ledger: list[Entry], account: str, day: date, cat: Cat, cents: int, memo: str) -> None:
    """The only function allowed to change cash_cents (and the league account's cash); owner
    money (OWNER_EQUITY in, OWNER_DIVIDEND out) moves the club owner's wealth the other way,
    and owner equity draws a billionaire's war chest first."""
    if type(cents) is not int:
        raise TypeError(f"post: cents must be int, got {type(cents).__name__}")
    if account == LEAGUE:
        world.league_cash_cents += cents
    elif account in world.clubs:
        club = world.clubs[account]
        club.cash_cents += cents
        owner = club.owner
        if cat in (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND) and owner is not None:
            owner.wealth_cents -= cents      # money in comes from the owner, out goes to it
            if cat == Cat.OWNER_EQUITY and owner.chest_cents is not None and cents > 0:
                owner.chest_cents -= min(cents, max(owner.chest_cents, 0))   # chest first
    else:
        raise ValueError(f"post: unknown account {account!r}")
    ledger.append(Entry(day=day, account=account, cat=cat, cents=cents, memo=memo))


# --- performance ranges and indexes --------------------------------------------------------

def range_value(base: float, lo_pct: float, hi_pct: float, p: float) -> float:
    """Piecewise-linear v(p) between base x lo_pct, base and base x hi_pct, p in [-1, 1]."""
    p = min(max(p, -1.0), 1.0)
    if p >= 0:
        return base + p * (base * hi_pct - base)
    return base + p * (base - base * lo_pct)


def form_index(points: list[int], tier_avg_ppg: float, cfg: dict) -> float:
    """Points per game over the last form_matches against the tier average, in [-1, 1].

    cfg = [performance]. No matches yet gives 0.
    """
    recent = points[-cfg["form_matches"]:]
    if not recent:
        return 0.0
    return min(max(sum(recent) / len(recent) - tier_avg_ppg, -1.0), 1.0)


def table_score(position: int, clubs: int) -> float:
    """1 - 2 x (position - 1) / (clubs - 1): first is +1, last is -1."""
    return 1 - 2 * (position - 1) / (clubs - 1)


def attendance(club: Club, world: World, form: float, table_score: float) -> int:
    """Crowd for a home match: base attendance moved inside its range by
    p = form weight x form + table weight x table score."""
    perf = world.config["performance"]
    t = world.tiers[club.tier]
    p = perf["attendance_form_weight"] * form + perf["attendance_table_weight"] * table_score
    base = base_values(club, world).attendance
    return round(range_value(base, t.attendance_min_pct, t.attendance_max_pct, p))


def ticket_yield_cents(club: Club, world: World) -> int:
    """Ticket yield this season: base yield moved by the club's standing."""
    t = world.tiers[club.tier]
    base = base_values(club, world).ticket_yield_cents
    return round(range_value(base, t.ticket_yield_min_pct, t.ticket_yield_max_pct, club.standing))


def annual_commercial_cents(club: Club, world: World) -> int:
    t = world.tiers[club.tier]
    base = base_values(club, world).commercial_cents
    return round(range_value(base, t.commercial_min_pct, t.commercial_max_pct, club.standing))


def annual_other_cents(club: Club, world: World) -> int:
    t = world.tiers[club.tier]
    base = base_values(club, world).other_cents
    return round(range_value(base, t.other_min_pct, t.other_max_pct, club.standing))


def annual_media_equal_cents(tier: int, config: dict) -> int:
    """A club's equal media share for the season: the Tier 1 equal split, or the whole
    tier share in Tiers 2 and 3, divided by the clubs in the tier."""
    media, shape = config["media"], config["pyramid"]
    clubs_in_tier = shape["league_sizes"][tier - 1] * len(shape["divisions"][tier - 1])
    share = media["pool"] * CENTS_PER_DOLLAR * media["tier_shares"][tier - 1]
    if tier == 1:
        share *= media["tier1_split"]["equal"]
    return round(share / clubs_in_tier)


def annual_fixed_costs_cents(club: Club, world: World) -> dict[Cat, int]:
    """Ops, academy, stadium fixed and admin: ref x (base revenue / tier ref revenue)^elasticity;
    plus the head coach's and general manager's wages (STAFF, from BM.5)."""
    t = world.tiers[club.tier]
    revenue = base_values(club, world).revenue_cents
    scale = (revenue / tier_reference_revenue_cents(club.tier, world)) ** t.cost_elasticity
    costs = {
        Cat.OPS: round(t.ops_ref_cents * scale),
        Cat.ACADEMY: round(t.academy_ref_cents * scale),
        Cat.STADIUM: round(t.stadium_fixed_ref_cents * scale),
        Cat.ADMIN: round(t.admin_ref_cents * scale),
    }
    staff = (club.coach.wage_cents if club.coach else 0) + (club.gm.wage_cents if club.gm else 0)
    if staff:
        costs[Cat.STAFF] = staff                     # the head coach and general manager (BM.5)
    return costs


# --- the ticks ---------------------------------------------------------------------------------

def _league_clubs(world: World) -> list[Club]:
    return [world.clubs[cid] for cid in sorted(c for lg in world.leagues for c in lg.club_ids)]


def deposit_media(world: World, ledger: list[Entry], day: date) -> None:
    """Season start: the whole media pool goes into the league account."""
    pool = world.config["media"]["pool"] * CENTS_PER_DOLLAR
    post(world, ledger, LEAGUE, day, Cat.MEDIA, pool, f"media pool {world.season_year}")


def _payment_number(day: date, world: World) -> int:
    """1 for the season's first month (July) up to monthly_payments (June)."""
    start_month = int(world.config["calendar"]["season_start"].split("-")[0])
    return (day.month - start_month) % world.config["media"]["monthly_payments"] + 1


def _monthly_part(annual: int, number: int, payments: int) -> int:
    """Equal monthly parts, with the last payment taking the remainder."""
    part = annual // payments
    return annual - part * (payments - 1) if number == payments else part


def monthly_income(world: World, ledger: list[Entry], day: date) -> None:
    """1st of the month: commercial and other income (annual / 12) and the equal media share."""
    payments = world.config["media"]["monthly_payments"]
    number = _payment_number(day, world)
    for club in _league_clubs(world):
        cid = club.club_id
        post(world, ledger, cid, day, Cat.COMMERCIAL,
             round(annual_commercial_cents(club, world) / payments), "commercial")
        post(world, ledger, cid, day, Cat.OTHER,
             round(annual_other_cents(club, world) / payments), "other income")
        media = _monthly_part(annual_media_equal_cents(club.tier, world.config), number, payments)
        post(world, ledger, LEAGUE, day, Cat.MEDIA, -media, f"media share to {cid}")
        post(world, ledger, cid, day, Cat.MEDIA, media, "media share")


def weekly_costs(world: World, ledger: list[Entry], day: date) -> None:
    """Monday: wages and fixed costs, each annual / weeks_per_year; morale decays toward 0."""
    weeks = world.config["finance"]["weeks_per_year"]
    wages: dict[str, int] = {}
    for p in world.players.values():
        if p.club_id is not None:
            wages[p.club_id] = wages.get(p.club_id, 0) + p.wage_cents
    for club in _league_clubs(world):
        cid = club.club_id
        post(world, ledger, cid, day, Cat.SQUAD, -round(wages.get(cid, 0) / weeks), "wages")
        for cat, annual in annual_fixed_costs_cents(club, world).items():
            post(world, ledger, cid, day, cat, -round(annual / weeks), cat.value)
    decay = world.config["morale"]["weekly_decay"]
    for cid in sorted(world.clubs):
        world.clubs[cid].morale *= 1 - decay


def home_gate(fx: Fixture, world: World, ledger: list[Entry], form: float,
              table_score: float) -> None:
    """Home match: matchday revenue = attendance x (ticket yield + per cap); cost a share of it."""
    club = world.clubs[fx.home_id]
    crowd = attendance(club, world, form, table_score)
    revenue = crowd * (ticket_yield_cents(club, world) + world.tiers[club.tier].per_cap_cents)
    cost = round(revenue * world.config["finance"]["matchday_cost_share"])
    post(world, ledger, club.club_id, fx.date, Cat.MATCHDAY, revenue,
         f"{fx.fixture_id} gate {crowd}")
    post(world, ledger, club.club_id, fx.date, Cat.MATCHDAY_COST, -cost, fx.fixture_id)


def away_trip(fx: Fixture, world: World, ledger: list[Entry]) -> None:
    """Away match: the away club's travel cost on its plan (policy or tier default), and the morale step."""
    cfg = world.config["travel"]
    home, away = world.clubs[fx.home_id], world.clubs[fx.away_id]
    miles = great_circle_miles(away.lat, away.lon, home.lat, home.lon, cfg)
    tier = world.tiers[away.tier]
    plan = plan_for(miles, away, world)
    post(world, ledger, away.club_id, fx.date, Cat.TRAVEL, -trip_cost_cents(miles, plan, tier, cfg),
         f"{fx.fixture_id} {plan.mode} {round(miles)} mi")
    mcfg = world.config["morale"]
    step = mcfg["step_per_comfort"] * (comfort(plan, cfg)
                                       - cfg["comfort_expectation"][away.tier - 1])
    away.morale = min(max(away.morale + step, mcfg["min"]), mcfg["max"])


def expected_travel_cents(club: Club, world: World) -> int:
    """A season's league away travel under the club's plan: one trip to every other club in
    its league (0 outside a league)."""
    cfg = world.config["travel"]
    league = next((lg for lg in world.leagues if club.club_id in lg.club_ids), None)
    if league is None:
        return 0
    bill = 0
    for cid in league.club_ids:
        if cid != club.club_id:
            home = world.clubs[cid]
            miles = great_circle_miles(club.lat, club.lon, home.lat, home.lon, cfg)
            bill += trip_cost_cents(miles, plan_for(miles, club, world), world.tiers[club.tier], cfg)
    return bill


COVER_MEMO = "owner cover"      # the memo that tells automatic cover from the owner's figure


def cover_negative_cash(world: World, ledger: list[Entry], day: date) -> None:
    """Any club below zero: owner equity brings its cash back to zero."""
    for cid in sorted(world.clubs):
        cash = world.clubs[cid].cash_cents
        if cash < 0:
            post(world, ledger, cid, day, Cat.OWNER_EQUITY, -cash, COVER_MEMO)


# --- travel ----------------------------------------------------------------------------------------

def great_circle_miles(lat1: float, lon1: float, lat2: float, lon2: float, cfg: dict) -> float:
    """One-way great-circle distance between two grounds. cfg = [travel]."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * cfg["earth_radius_miles"] * math.asin(math.sqrt(h))


def time_zone(lon: float, cfg: dict) -> int:
    """0 Eastern, 1 Central, 2 Mountain, 3 Pacific, from [travel].time_zone_longitudes."""
    return sum(lon < boundary for boundary in cfg["time_zone_longitudes"])


def _plan(miles: float, bus_max_miles: float, far_mode: str, hotel: str,
          day_before_miles: float) -> TripPlan:
    mode = "bus" if miles < bus_max_miles else far_mode
    nights = 1 if miles > day_before_miles else 0
    return TripPlan(mode=mode, nights=nights, hotel=hotel)


def default_plan(miles: float, tier: TierRef) -> TripPlan:
    """The tier's default: bus under default_bus_max_miles, else default_far_mode;
    a night in a default_hotel before the match beyond default_day_before_miles."""
    return _plan(miles, tier.default_bus_max_miles, tier.default_far_mode, tier.default_hotel,
                 tier.default_day_before_miles)


def plan_for(miles: float, club: Club, world: World) -> TripPlan:
    """The club's travel policy where it has one (Phase B), else its tier's default plan."""
    p = club.travel_policy
    if p is None:
        return default_plan(miles, world.tiers[club.tier])
    return _plan(miles, p.bus_max_miles, p.far_mode, p.hotel, p.day_before_miles)


def trip_cost_cents(miles: float, plan: TripPlan, tier: TierRef, cfg: dict) -> int:
    """Round trip on a plan: bus per round-trip mile; commercial fares for every traveler
    both ways; charter base plus per round-trip mile; hotel rooms per night. cfg = [travel]."""
    rt_miles = 2 * miles
    if plan.mode == "bus":
        transport = cfg["bus_per_rt_mile"] * CENTS_PER_DOLLAR * rt_miles
    elif plan.mode == "commercial":
        fare = cfg["commercial_fare_base"] + cfg["commercial_fare_per_mile"] * miles
        transport = cfg["travelers"] * fare * 2 * CENTS_PER_DOLLAR
    elif plan.mode == "charter":
        transport = tier.charter_base_cents + tier.charter_per_rt_mile_cents * rt_miles
    else:
        raise ValueError(f"unknown travel mode {plan.mode!r}")
    hotel = cfg["travelers"] * cfg["hotel_prices"][plan.hotel] * CENTS_PER_DOLLAR * plan.nights
    return round(transport + hotel)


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


def comfort(plan: TripPlan, cfg: dict) -> int:
    """Mode comfort plus hotel comfort; the hotel counts only for an overnight stay. cfg = [travel]."""
    hotel = cfg["comfort_hotel"][plan.hotel] if plan.nights >= 1 else 0
    return cfg["comfort_mode"][plan.mode] + hotel
