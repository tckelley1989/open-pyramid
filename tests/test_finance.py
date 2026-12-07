"""Module 6: the ledger, finance ticks, performance ranges and travel."""
import copy
import statistics
from collections import Counter
from datetime import date

import numpy as np
import pytest

from pyramid.finance import (
    LEAGUE,
    Cat,
    TripPlan,
    annual_commercial_cents,
    annual_fixed_costs_cents,
    annual_media_equal_cents,
    annual_other_cents,
    attendance,
    away_trip,
    comfort,
    cover_negative_cash,
    default_plan,
    deposit_media,
    form_index,
    great_circle_miles,
    home_gate,
    monthly_income,
    post,
    range_value,
    table_score,
    ticket_yield_cents,
    trip_cost_cents,
    weekly_costs,
)
from pyramid.schedule import Fixture, build_schedule
from pyramid.world import base_values, load_world


@pytest.fixture(scope="module")
def base_world(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(5))


@pytest.fixture
def world(base_world):
    return copy.deepcopy(base_world)


def club_in(world, tier):
    return world.clubs[min(c for c, club in world.clubs.items() if club.tier == tier)]


def fixture(home, away, day=date(2030, 8, 2)):
    return Fixture("f1", home.tier, home.division, 1, day, home.club_id, away.club_id, 1, 1)


# --- post and the league account ----------------------------------------------------------------

def test_post_league_account(world):
    ledger = []
    post(world, ledger, LEAGUE, date(2030, 7, 1), Cat.MEDIA, 500, "in")
    post(world, ledger, LEAGUE, date(2030, 7, 1), Cat.MEDIA, -200, "out")
    assert world.league_cash_cents == 300
    assert [e.account for e in ledger] == [LEAGUE, LEAGUE]


def test_deposit_media(world):
    ledger = []
    deposit_media(world, ledger, date(2030, 7, 1))
    assert world.league_cash_cents == world.config["media"]["pool"] * 100
    assert ledger[0].cat == Cat.MEDIA


# --- performance ranges ---------------------------------------------------------------------------

def test_range_value():
    assert range_value(100, 0.7, 1.25, 0) == 100
    assert range_value(100, 0.7, 1.25, 1) == pytest.approx(125)
    assert range_value(100, 0.7, 1.25, -1) == pytest.approx(70)
    assert range_value(100, 0.7, 1.25, 0.5) == pytest.approx(112.5)
    assert range_value(100, 0.7, 1.25, -0.5) == pytest.approx(85)
    assert range_value(100, 0.7, 1.25, 3) == pytest.approx(125)     # p held to [-1, 1]


def test_spec_attendance_worked_example():
    """Base 7,000 in a 70%-125% range: p = 0.68 draws 8,190 and p = -0.82 about 5,280."""
    p = 0.5 * 0.6 + 0.5 * table_score(3, 18)
    assert table_score(3, 18) == pytest.approx(0.76, abs=0.01)
    assert range_value(7000, 0.7, 1.25, 0.68) == pytest.approx(8190)
    p = 0.5 * -1 + 0.5 * table_score(15, 18)
    assert table_score(15, 18) == pytest.approx(-0.65, abs=0.01)
    assert range_value(7000, 0.7, 1.25, p) == pytest.approx(5280, abs=10)


def test_form_and_table_indexes(base_world):
    perf = base_world.config["performance"]
    assert form_index([], 1.4, perf) == 0.0
    assert form_index([0, 0, 0, 0, 0], 1.4, perf) == -1.0
    assert form_index([3, 3, 3, 3, 3], 1.4, perf) == 1.0
    assert form_index([3, 3, 3, 3, 0, 1, 3], 1.4, perf) == pytest.approx(2.0 - 1.4)  # last 5
    assert table_score(1, 20) == 1.0 and table_score(20, 20) == -1.0


def test_attendance_uses_range(world):
    c = club_in(world, 2)
    t, base = world.tiers[2], base_values(c, world).attendance
    assert attendance(c, world, 0.0, 0.0) == base
    assert attendance(c, world, 1.0, 1.0) == round(base * t.attendance_max_pct)
    assert attendance(c, world, -1.0, -1.0) == round(base * t.attendance_min_pct)


def test_standing_moves_season_lines(world):
    c = club_in(world, 1)
    t, bv = world.tiers[1], base_values(c, world)
    c.standing = 0.0
    assert annual_commercial_cents(c, world) == bv.commercial_cents
    assert ticket_yield_cents(c, world) == bv.ticket_yield_cents
    c.standing = 1.0
    assert annual_commercial_cents(c, world) == round(bv.commercial_cents * t.commercial_max_pct)
    assert annual_other_cents(c, world) == round(bv.other_cents * t.other_max_pct)
    assert ticket_yield_cents(c, world) == round(bv.ticket_yield_cents * t.ticket_yield_max_pct)


# --- ticks ------------------------------------------------------------------------------------------

def test_media_equal_shares(base_world):
    cfg = base_world.config
    assert annual_media_equal_cents(1, cfg) == 600_000_000 * 100 * 0.75 * 0.5 // 20
    assert annual_media_equal_cents(2, cfg) == round(600_000_000 * 100 * 0.15 / 36)
    assert annual_media_equal_cents(3, cfg) == round(600_000_000 * 100 * 0.07 / 64)


def test_monthly_media_adds_to_annual(world):
    ledger = []
    deposit_media(world, ledger, date(2030, 7, 1))
    for month in [7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6]:
        year = 2030 if month >= 7 else 2031
        monthly_income(world, ledger, date(year, month, 1))
    paid = Counter()
    for e in ledger:
        if e.cat == Cat.MEDIA and e.account != LEAGUE:
            paid[e.account] += e.cents
    for cid, club in world.clubs.items():
        expected = annual_media_equal_cents(club.tier, world.config) if club.tier <= 3 else 0
        assert paid[cid] == expected
    assert world.league_cash_cents == 600_000_000 * 100 - sum(paid.values())


def test_monthly_income_amounts(world):
    ledger = []
    monthly_income(world, ledger, date(2030, 8, 1))
    c = club_in(world, 3)
    mine = {e.cat: e.cents for e in ledger if e.account == c.club_id}
    assert mine[Cat.COMMERCIAL] == round(annual_commercial_cents(c, world) / 12)
    assert mine[Cat.OTHER] == round(annual_other_cents(c, world) / 12)
    assert mine[Cat.MEDIA] == annual_media_equal_cents(3, world.config) // 12


def test_weekly_costs(world):
    c = club_in(world, 2)
    c.morale = 0.5
    ledger = []
    weekly_costs(world, ledger, date(2030, 7, 7))
    mine = {e.cat: e.cents for e in ledger if e.account == c.club_id}
    wages = sum(p.wage_cents for p in world.players.values() if p.club_id == c.club_id)
    assert mine[Cat.SQUAD] == -round(wages / 52)
    for cat, annual in annual_fixed_costs_cents(c, world).items():
        assert mine[cat] == -round(annual / 52)
    assert c.morale == pytest.approx(0.45)


def test_fixed_costs_scale_with_revenue(world):
    t = world.tiers[1]
    big = max((c for c in world.clubs.values() if c.tier == 1),
              key=lambda c: base_values(c, world).revenue_cents)
    small = min((c for c in world.clubs.values() if c.tier == 1),
                key=lambda c: base_values(c, world).revenue_cents)
    assert annual_fixed_costs_cents(big, world)[Cat.OPS] > annual_fixed_costs_cents(small, world)[Cat.OPS]
    ratio = base_values(big, world).revenue_cents / base_values(small, world).revenue_cents
    ops = annual_fixed_costs_cents(big, world)[Cat.OPS] / annual_fixed_costs_cents(small, world)[Cat.OPS]
    assert ops == pytest.approx(ratio ** t.cost_elasticity, rel=1e-6)


def test_home_gate(world):
    home, away = club_in(world, 2), club_in(world, 3)
    ledger = []
    home_gate(fixture(home, away), world, ledger, 0.2, 0.4)
    crowd = attendance(home, world, 0.2, 0.4)
    revenue = crowd * (ticket_yield_cents(home, world) + world.tiers[2].per_cap_cents)
    assert [(e.cat, e.cents) for e in ledger] == [
        (Cat.MATCHDAY, revenue), (Cat.MATCHDAY_COST, -round(revenue * 0.25))]


def test_away_trip_cost_and_morale(world):
    home = world.clubs["c001"]    # Los Angeles
    away = club_in(world, 1)
    away.morale = 0.0
    ledger = []
    away_trip(fixture(home, away), world, ledger)
    cfg = world.config["travel"]
    miles = great_circle_miles(away.lat, away.lon, home.lat, home.lon, cfg)
    plan = default_plan(miles, world.tiers[away.tier])
    assert ledger[0].account == away.club_id and ledger[0].cat == Cat.TRAVEL
    assert ledger[0].cents == -trip_cost_cents(miles, plan, world.tiers[away.tier], cfg)
    expected = 0.03 * (comfort(plan, cfg) - cfg["comfort_expectation"][away.tier - 1])
    assert away.morale == pytest.approx(expected)


def test_morale_clamped(world):
    home, away = world.clubs["c001"], club_in(world, 1)
    away.morale = 0.999
    for _ in range(5):
        away_trip(fixture(home, away), world, [])
    assert away.morale <= world.config["morale"]["max"]


def test_cover_negative_cash(world):
    c = club_in(world, 3)
    ledger = []
    post(world, ledger, c.club_id, date(2030, 9, 1), Cat.OPS, -(c.cash_cents + 12_345), "big bill")
    cover_negative_cash(world, ledger, date(2030, 9, 1))
    assert c.cash_cents == 0
    assert ledger[-1].cat == Cat.OWNER_EQUITY and ledger[-1].cents == 12_345


# --- travel costs and comfort -----------------------------------------------------------------------

def test_trip_cost_formulas(base_world):
    cfg, t1, t3 = base_world.config["travel"], base_world.tiers[1], base_world.tiers[3]
    assert trip_cost_cents(100, TripPlan("bus", 0, "budget"), t3, cfg) == 8 * 200 * 100
    assert trip_cost_cents(1000, TripPlan("commercial", 1, "budget"), t3, cfg) == \
        (30 * (150 + 0.2 * 1000) * 2 + 30 * 110) * 100
    assert trip_cost_cents(1000, TripPlan("charter", 1, "standard"), t1, cfg) == \
        (40_000 + 20 * 2000 + 30 * 160) * 100


def test_comfort(base_world):
    cfg = base_world.config["travel"]
    assert comfort(TripPlan("charter", 1, "premium"), cfg) == 4
    assert comfort(TripPlan("charter", 0, "premium"), cfg) == 2     # no overnight stay
    assert comfort(TripPlan("bus", 1, "standard"), cfg) == 1


@pytest.mark.parametrize("tier, mean, low, low_market, high, high_market", [
    (1, 1.66, 1.34, "Cincinnati", 2.20, "Seattle"),
    (2, 0.33, 0.24, "Lexington", 0.46, "Madison"),
    (3, 0.15, 0.04, "New York", 0.36, "Corpus Christi"),
])
def test_spec_travel_table(base_world, tier, mean, low, low_market, high, high_market):
    w, cfg = base_world, base_world.config["travel"]
    cost = Counter()
    for f in build_schedule(w, np.random.default_rng(0)):
        h, a = w.clubs[f.home_id], w.clubs[f.away_id]
        miles = great_circle_miles(a.lat, a.lon, h.lat, h.lon, cfg)
        cost[a.club_id] += trip_cost_cents(miles, default_plan(miles, w.tiers[a.tier]),
                                           w.tiers[a.tier], cfg)
    clubs = [c for c in w.clubs.values() if c.tier == tier]
    dollars = {c.club_id: cost[c.club_id] / 1e8 for c in clubs}
    assert statistics.mean(dollars.values()) == pytest.approx(mean, abs=0.01)
    cheapest = min(clubs, key=lambda c: dollars[c.club_id])
    dearest = max(clubs, key=lambda c: dollars[c.club_id])
    assert (cheapest.market, round(dollars[cheapest.club_id], 2)) == (low_market, low)
    assert (dearest.market, round(dollars[dearest.club_id], 2)) == (high_market, high)
