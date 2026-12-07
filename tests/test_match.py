"""Module 5: Poisson match model and knockout ties (plus the travel pieces it uses)."""
import copy
import math
from datetime import date

import numpy as np
import pytest

from pyramid.finance import (
    TripPlan,
    default_plan,
    great_circle_miles,
    time_zone,
    travel_hours,
    trip_fatigue,
)
from pyramid.match import (
    away_penalty,
    expected_goals,
    home_penalty_win_prob,
    match_offset,
    play_knockout,
    play_match,
)
from pyramid.schedule import Fixture
from pyramid.world import load_world


@pytest.fixture(scope="module")
def base_world(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(3))


@pytest.fixture
def world(base_world):
    return copy.deepcopy(base_world)


def two_clubs(world, same_place=True):
    ids = sorted(world.clubs)
    a, b = world.clubs[ids[0]], world.clubs[ids[1]]
    if same_place:
        b.lat, b.lon = a.lat, a.lon
    a.edge = b.edge = 0.0   # tests that need an edge set one
    return a, b


def fixture(home, away, hg=None, ag=None, fid="f1"):
    return Fixture(fid, 1, "National", 1, date(2031, 5, 20), home.club_id, away.club_id, hg, ag)


# --- travel ----------------------------------------------------------------------------------

def test_great_circle_known_distance(base_world):
    cfg = base_world.config["travel"]
    # New York to Los Angeles is about 2,450 miles.
    assert great_circle_miles(40.71, -74.01, 34.05, -118.24, cfg) == pytest.approx(2446, rel=0.01)
    assert great_circle_miles(40.0, -80.0, 40.0, -80.0, cfg) == 0


@pytest.mark.parametrize("lon, zone", [(-74.0, 0), (-87.4, 0), (-90.0, 1), (-105.0, 2),
                                       (-118.2, 3)])
def test_time_zones(base_world, lon, zone):
    assert time_zone(lon, base_world.config["travel"]) == zone


def test_default_plans(base_world):
    t1, t2, t3 = (base_world.tiers[t] for t in (1, 2, 3))
    assert default_plan(150, t1) == TripPlan("bus", 0, "standard")
    assert default_plan(300, t1) == TripPlan("bus", 1, "standard")
    assert default_plan(800, t1) == TripPlan("charter", 1, "standard")
    assert default_plan(600, t2).mode == "commercial"
    assert default_plan(250, t3) == TripPlan("bus", 0, "budget")
    assert default_plan(650, t3) == TripPlan("bus", 1, "budget")


def test_travel_hours(base_world):
    cfg = base_world.config["travel"]
    assert travel_hours(100, "bus", cfg) == pytest.approx(2.0)
    assert travel_hours(900, "commercial", cfg) == pytest.approx(5.5)
    assert travel_hours(960, "charter", cfg) == pytest.approx(3.0)
    with pytest.raises(ValueError):
        travel_hours(1, "boat", cfg)


def test_trip_fatigue_formula(base_world):
    cfg = base_world.config["travel"]
    # Bus 250 miles on match day: 5 hours x 1.0 x 1.0, plus the surcharge (over 4 hours).
    assert trip_fatigue(250, 0, TripPlan("bus", 0, "budget"), cfg) == pytest.approx(5 + 2)
    # Charter 960 miles, two zones, night before: 0.4 x 3 x 0.5 + 2 x 0.5.
    assert trip_fatigue(960, 2, TripPlan("charter", 1, "standard"), cfg) == pytest.approx(1.6)
    # Two nights before: zones cost nothing.
    assert trip_fatigue(960, 3, TripPlan("charter", 2, "standard"), cfg) == pytest.approx(0.3)


def test_away_penalty_capped_and_zero_at_home(world):
    a, b = two_clubs(world)
    assert away_penalty(a, b, world) == 0.0
    cfg = world.config["travel"]
    for h in world.clubs.values():
        for x in list(world.clubs.values())[:10]:
            assert 0 <= away_penalty(h, x, world) <= cfg["fatigue_penalty_cap"]


# --- expected goals ----------------------------------------------------------------------------

def test_spec_worked_examples(world):
    a, b = two_clubs(world)
    a.attack = a.defense = b.attack = b.defense = 110.0
    a.morale = b.morale = 0.0
    a.edge = b.edge = 0.0
    lh, la = expected_goals(a, b, world.config)
    assert lh == pytest.approx(math.exp(0.44)) and la == pytest.approx(math.exp(0.18))
    assert lh + la == pytest.approx(2.75, abs=0.05)
    a.attack = a.defense = 125.0
    b.attack = b.defense = 100.0
    lh, la = expected_goals(a, b, world.config)
    assert lh == pytest.approx(math.exp(0.89)) and lh == pytest.approx(2.44, abs=0.01)
    assert la == pytest.approx(math.exp(-0.27)) and la == pytest.approx(0.76, abs=0.01)


def test_morale_and_penalty_shift_ratings(world):
    a, b = two_clubs(world)
    a.attack = a.defense = b.attack = b.defense = 100.0
    k = world.config["match"]["k"]
    w = world.config["morale"]["ability_weight"]
    base_h, base_a = expected_goals(a, b, world.config)
    b.morale = 0.5
    lh, la = expected_goals(a, b, world.config)
    assert la / base_a == pytest.approx(math.exp(k * w * 0.5))
    assert lh / base_h == pytest.approx(math.exp(-k * w * 0.5))
    b.morale = 0.0
    lh, la = expected_goals(a, b, world.config, away_penalty=3.0)
    assert la / base_a == pytest.approx(math.exp(-k * 3.0))
    assert lh / base_h == pytest.approx(math.exp(k * 3.0))


# --- play_match ------------------------------------------------------------------------------------

def test_play_match_returns_scored_copy(world):
    a, b = two_clubs(world, same_place=False)
    fx = fixture(a, b)
    out = play_match(fx, world, np.random.default_rng(0))
    assert fx.home_goals is None and fx.away_goals is None
    assert out.fixture_id == fx.fixture_id and out.date == fx.date
    assert isinstance(out.home_goals, int) and out.home_goals >= 0 and out.away_goals >= 0


def test_play_match_deterministic(world):
    a, b = two_clubs(world, same_place=False)
    fx = fixture(a, b)
    r1 = [play_match(fx, world, np.random.default_rng(9)) for _ in range(3)]
    assert r1[0] == r1[1] == r1[2]


def test_play_match_means_match_lambdas(world):
    a, b = two_clubs(world, same_place=False)
    lh, la = expected_goals(a, b, world.config, away_penalty=away_penalty(a, b, world),
                            offset=match_offset(a, b, world))
    rng = np.random.default_rng(1)
    fx = fixture(a, b)
    g = np.array([(r.home_goals, r.away_goals)
                  for r in (play_match(fx, world, rng) for _ in range(20000))])
    assert g[:, 0].mean() == pytest.approx(lh, rel=0.03)
    assert g[:, 1].mean() == pytest.approx(la, rel=0.03)


# --- knockouts ----------------------------------------------------------------------------------------

def test_knockout_decided_match(world):
    a, b = two_clubs(world)
    assert play_knockout(fixture(a, b, 2, 1), world, np.random.default_rng(0)) == a.club_id
    assert play_knockout(fixture(a, b, 0, 3), world, np.random.default_rng(0)) == b.club_id


def test_knockout_requires_played_match(world):
    a, b = two_clubs(world)
    with pytest.raises(ValueError, match="not been played"):
        play_knockout(fixture(a, b), world, np.random.default_rng(0))


def test_knockout_aggregate(world):
    a, b = two_clubs(world)
    leg1 = fixture(b, a, 2, 0, "leg1")       # b at home first
    leg2 = fixture(a, b, 1, 0, "leg2")
    assert play_knockout(leg2, world, np.random.default_rng(0), first_leg=leg1) == b.club_id
    leg2 = fixture(a, b, 3, 0, "leg2")
    assert play_knockout(leg2, world, np.random.default_rng(0), first_leg=leg1) == a.club_id


def test_knockout_aggregate_rejects_wrong_pairing(world):
    a, b = two_clubs(world)
    with pytest.raises(ValueError, match="reversed"):
        play_knockout(fixture(a, b, 1, 1), world, np.random.default_rng(0),
                      first_leg=fixture(a, b, 0, 0))


def test_penalty_probability_formula_and_clamp(world):
    a, b = two_clubs(world)
    a.morale = b.morale = 0.0
    kcfg = world.config["knockout"]
    a.attack, a.defense, b.attack, b.defense = 110.0, 100.0, 100.0, 90.0
    assert home_penalty_win_prob(a, b, world) == pytest.approx(0.5 + kcfg["penalty_slope"] * 10)
    a.attack = a.defense = 190.0
    assert home_penalty_win_prob(a, b, world) == kcfg["penalty_max"]
    assert home_penalty_win_prob(b, a, world) == kcfg["penalty_min"]


def test_tied_knockout_goes_to_penalties(world):
    a, b = two_clubs(world)
    p = home_penalty_win_prob(a, b, world)
    rng = np.random.default_rng(4)
    wins = sum(play_knockout(fixture(a, b, 1, 1), world, rng) == a.club_id for _ in range(4000))
    assert wins / 4000 == pytest.approx(p, abs=0.03)
    leg1, leg2 = fixture(b, a, 1, 0, "l1"), fixture(a, b, 1, 0, "l2")
    winners = {play_knockout(leg2, world, rng, first_leg=leg1) for _ in range(50)}
    assert winners == {a.club_id, b.club_id}


def test_offset_removes_attack_defense_gap(world):
    """An offset equal to the attack - defense gap gives the baseline scoring rate."""
    a, b = two_clubs(world, same_place=False)
    m = world.config["match"]
    lh, _ = expected_goals(a, b, world.config, offset=a.attack - b.defense)
    assert lh == pytest.approx(np.exp(m["mu"] + m["home"]))


def test_edge_adds_to_both_ratings(world):
    a, b = two_clubs(world)
    a.attack = a.defense = b.attack = b.defense = 100.0
    a.morale = b.morale = 0.0
    a.edge = b.edge = 0.0
    k = world.config["match"]["k"]
    base_h, base_a = expected_goals(a, b, world.config)
    a.edge = 5.0
    lh, la = expected_goals(a, b, world.config)
    assert lh / base_h == pytest.approx(math.exp(k * 5.0))
    assert la / base_a == pytest.approx(math.exp(-k * 5.0))
