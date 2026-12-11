"""Step B0.2: new_game, advance, decide, the registry and the two B0 decisions."""
import copy
from datetime import date

import numpy as np
import pytest

from conftest import skip_preseason
from pyramid.decisions import AUTO, REGISTRY, budget_forecast, travel_forecast
from pyramid.owners import stance_figure_cents
from pyramid.finance import Cat, TravelPolicy, TripPlan, away_trip, default_plan, plan_for
from pyramid.game import advance, decide, new_game
from pyramid.match import away_penalty
from pyramid.players import squad_budget_cents, squad_of
from pyramid.schedule import Fixture

SEED = 9
CHARTER = {"bus_max_miles": 0, "far_mode": "charter", "hotel": "premium", "day_before_miles": 0}
BUS = {"bus_max_miles": 10_000, "far_mode": "commercial", "hotel": "budget",
       "day_before_miles": 10_000}


@pytest.fixture(scope="module")
def start(data_dir):
    """A new game owning the first Tier 2 East club."""
    from pyramid.world import load_world
    world = load_world(data_dir, 2030, np.random.default_rng(SEED))
    cid = next(lg.club_ids[0] for lg in world.leagues if (lg.tier, lg.division) == (2, "East"))
    return skip_preseason(new_game(data_dir, SEED, 2030, cid))     # from season 1's July 1


@pytest.fixture(scope="module")
def at_point(start):
    """The same game stopped at its first season budget point."""
    g = copy.deepcopy(start)
    while not g.pending:
        advance(g, "decision")
    if any(p.decision_id == "season_objective" for p in g.pending):
        decide(g, "season_objective", dict(AUTO))     # BM.5: arrives with the budget
    return g


def fresh(game):
    return copy.deepcopy(game)


# --- new_game and decide --------------------------------------------------------------------------

def test_new_game(data_dir, start):
    g = new_game(data_dir, SEED, 2030, start.club_id)
    assert g.day == date(2030, 6, 1) and g.world.season_year == 2030 and g.preseason   # BM.7a
    assert g.decisions == {"travel_policy": AUTO}
    assert g.world.clubs[g.club_id].travel_policy is None
    assert [p.decision_id for p in g.pending] == ["season_budget", "season_objective"]
    assert not g.season.started
    assert start.day == date(2030, 7, 1) and not start.preseason and not start.season.started


def test_new_game_rejects_non_league_clubs(data_dir, start):
    pool = start.world.tier4_pool[0]
    with pytest.raises(ValueError, match="not a club in a league"):
        new_game(data_dir, SEED, 2030, pool)
    with pytest.raises(ValueError, match="not a club in a league"):
        new_game(data_dir, SEED, 2030, "nope")


def test_decide_rejects_unknown_and_unasked(start):
    g = fresh(start)
    with pytest.raises(ValueError, match="unknown decision"):
        decide(g, "stadium", {})
    with pytest.raises(ValueError, match="no season_budget decision is waiting"):
        decide(g, "season_budget", {"owner_figure_usd": 0})
    with pytest.raises(ValueError, match="Auto"):
        decide(g, "travel_policy", {"auto": True, "hotel": "premium"})


def test_standing_travel_policy_applies_until_changed(start):
    g = fresh(start)
    decide(g, "travel_policy", CHARTER)
    club = g.world.clubs[g.club_id]
    assert club.travel_policy == TravelPolicy(0.0, "charter", "premium", 0.0)
    assert g.decisions["travel_policy"] == CHARTER
    advance(g, "month")
    assert club.travel_policy == TravelPolicy(0.0, "charter", "premium", 0.0)
    decide(g, "travel_policy", dict(AUTO))
    assert club.travel_policy is None and g.decisions["travel_policy"] == AUTO


# --- the travel policy in finance and match ----------------------------------------------------------

def test_plan_for_follows_policy_or_tier(start):
    w = start.world
    club = copy.deepcopy(w.clubs[start.club_id])
    for miles in (100, 450, 1500):
        assert plan_for(miles, club, w) == default_plan(miles, w.tiers[club.tier])
    club.travel_policy = TravelPolicy(300, "charter", "premium", 250)
    assert plan_for(299, club, w) == TripPlan("bus", 1, "premium")
    assert plan_for(300, club, w) == TripPlan("charter", 1, "premium")
    assert plan_for(250, club, w) == TripPlan("bus", 0, "premium")


def far_fixture(g):
    """An away league fixture for your club at its farthest league opponent."""
    from pyramid.finance import great_circle_miles
    w, me = g.world, g.world.clubs[g.club_id]
    league = next(lg for lg in w.leagues if g.club_id in lg.club_ids)
    host = max((c for c in league.club_ids if c != g.club_id),
               key=lambda c: great_circle_miles(me.lat, me.lon, w.clubs[c].lat, w.clubs[c].lon,
                                                w.config["travel"]))
    return Fixture("t-1", me.tier, me.division, 1, date(2030, 9, 1), host, g.club_id)


def test_away_trip_and_penalty_use_policy(start):
    costs, penalties = {}, {}
    for name, choice in (("auto", AUTO), ("charter", CHARTER), ("bus", BUS)):
        g = fresh(start)
        decide(g, "travel_policy", dict(choice))
        fx = far_fixture(g)
        ledger = []
        away_trip(fx, g.world, ledger)
        costs[name] = -ledger[0].cents
        penalties[name] = away_penalty(g.world.clubs[fx.home_id], g.world.clubs[g.club_id], g.world)
        assert ledger[0].cat == Cat.TRAVEL
    assert costs["bus"] < costs["auto"] < costs["charter"]
    assert penalties["charter"] < penalties["auto"] <= penalties["bus"]


def test_other_clubs_keep_tier_defaults(start):
    g = fresh(start)
    decide(g, "travel_policy", CHARTER)
    assert all(c.travel_policy is None for cid, c in g.world.clubs.items() if cid != g.club_id)


def test_travel_forecast(start):
    g = fresh(start)
    auto, charter, bus = (travel_forecast(g, c) for c in ({}, CHARTER, BUS))
    assert auto["away_games"] == 17
    assert bus["travel_cents"] < auto["travel_cents"] < charter["travel_cents"]
    assert charter["avg_penalty"] < bus["avg_penalty"]
    assert g.world.clubs[g.club_id].travel_policy is None       # forecasting changes nothing


# --- the season budget ---------------------------------------------------------------------------------

def test_budget_point_raised_day_after_settlement(at_point):
    g = at_point
    assert g.day == date(2031, 6, 2)
    (p,) = g.pending
    assert p.decision_id == "season_budget" and p.due == date(2031, 6, 15)
    club = g.world.clubs[g.club_id]
    assert p.context["owner"] == {"type": club.owner.owner_type,
                                  "wealth_cents": club.owner.wealth_cents}
    assert p.context["stance_figure_cents"] == stance_figure_cents(club, g.world)
    lo, hi = p.context["range_usd"]
    assert lo == -(max(club.cash_cents, 0) // 100) and hi == max(club.owner.wealth_cents, 0) // 100
    f = p.context["forecast"]
    assert f["min"]["squad_budget_cents"] <= f["stance"]["squad_budget_cents"] <= f["max"]["squad_budget_cents"]
    assert all(v["owner_money_cents"] >= 0 for v in f.values())


def test_budget_blocks_its_due_day(at_point):
    g = fresh(at_point)
    events = advance(g, "season")
    assert g.day == date(2031, 6, 15) and not any(e.kind == "season_end" for e in events)
    assert advance(g, "day") == [] and g.day == date(2031, 6, 15)
    decide(g, "season_budget", {"owner_figure_usd": 0})
    assert g.pending == []
    events = advance(g, "season")
    assert events[-1].kind == "season_end" and g.day == date(2031, 7, 1)


def test_budget_is_not_raised_twice(at_point):
    g = fresh(at_point)
    decide(g, "season_budget", dict(AUTO))
    advance(g, "day")
    assert g.pending == [] and g.season.raised == ["season_budget", "season_objective"]


@pytest.mark.parametrize("usd", [2_000_000.0, 0.0, -500_000.0])
def test_budget_figure_sets_next_season(at_point, usd):
    """The figure is stored for next season, shapes the window's budget at the rollover and
    posts there, before the window, as owner investment or a dividend (BM.7a)."""
    g = fresh(at_point)
    club = g.world.clubs[g.club_id]
    club.cash_cents = max(club.cash_cents, 1_000_000_00)
    decide(g, "season_budget", {"owner_figure_usd": usd})
    assert club.owner.chosen_cents == round(usd * 100)
    advance(g, "season")
    assert club.owner.chosen_cents is None
    if usd >= 0:
        assert club.owner.figure_cents == round(usd * 100)
    else:                                                 # a dividend is capped at cash
        assert round(usd * 100) <= club.owner.figure_cents < 0
    assert len(squad_of(g.club_id, g.world)) == g.world.config["players"]["squad_size"]
    july1 = date(g.world.season_year, 7, 1)               # the rollover posts on the window day
    posted = [e for e in g.ledger if e.account == g.club_id and e.day == july1
              and e.memo in ("owner investment", "owner dividend")]
    if usd == 0:
        assert not posted
    else:                                                 # in full: June 30 cash, not July's
        (e,) = posted
        assert e.cat == (Cat.OWNER_EQUITY if usd > 0 else Cat.OWNER_DIVIDEND)
        assert e.cents == club.owner.figure_cents


def test_budget_auto_follows_the_owner_stance(at_point):
    g = fresh(at_point)
    decide(g, "season_budget", dict(AUTO))
    club = g.world.clubs[g.club_id]
    assert club.owner.chosen_cents is None and g.decisions["season_budget"] == AUTO


# --- advance --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("unit, day", [("day", date(2030, 7, 2)), ("week", date(2030, 7, 8)),
                                       ("month", date(2030, 8, 1))])
def test_advance_units(start, unit, day):
    g = fresh(start)
    advance(g, unit)
    assert g.day == day


def test_advance_month_from_mid_month(start):
    g = fresh(start)
    advance(g, "week")
    advance(g, "month")
    assert g.day == date(2030, 8, 1)


def test_advance_rejects_unknown_unit(start):
    with pytest.raises(ValueError, match="until must be one of"):
        advance(fresh(start), "fortnight")


def test_result_events_are_your_matches(start):
    g = fresh(start)
    events = advance(g, "month")
    results = [e for e in events if e.kind == "result"]
    assert results
    assert all(g.club_id in (e.data["fixture"].home_id, e.data["fixture"].away_id) for e in results)
    assert all(e.data["fixture"].home_goals is not None for e in results)


def test_season_events(at_point):
    g = fresh(at_point)
    decide(g, "season_budget", dict(AUTO))
    events = advance(g, "season")
    end = events[-1]
    assert end.kind == "season_end" and end.data["result"].season_year == 2030
    moved = {e.data["player_id"] for e in events if e.kind in ("joined", "left")}
    joined = {e.data["player_id"] for e in events if e.kind == "joined"}
    assert joined <= {p.player_id for p in squad_of(g.club_id, g.world)}
    assert moved            # the window always changes a squad a little


# --- playtest fixes -----------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_choices_are_refused(at_point, bad):
    """Bug 1: NaN and inf failed both range comparisons and were stored, bricking the game."""
    g = fresh(at_point)
    stored = g.decisions.get("season_budget")           # season 1's June choice (BM.7a)
    with pytest.raises(ValueError, match="finite"):
        decide(g, "season_budget", {"owner_figure_usd": bad})
    assert [p.decision_id for p in g.pending] == ["season_budget"]
    assert g.decisions.get("season_budget") == stored
    for key in ("bus_max_miles", "day_before_miles"):
        with pytest.raises(ValueError, match="finite"):
            decide(g, "travel_policy", {**CHARTER, key: bad})
    assert g.decisions["travel_policy"] == AUTO
    assert g.world.clubs[g.club_id].travel_policy is None
    decide(g, "season_budget", dict(AUTO))
    events = advance(g, "season")
    assert events[-1].kind == "season_end"


@pytest.mark.parametrize("choice", [{"owner_figure_usd": -1e15}, {"owner_figure_usd": 1e15},
                                    {"owner_figure_usd": "max"}, {"owner_figure_usd": float("nan")},
                                    {"ambition": 0.5}, {"owner_figure_usd": 0, "x": 1}])
def test_budget_forecast_validates(at_point, choice):
    """Bug 2: forecasts ran on choices decide would refuse instead of rejecting them."""
    with pytest.raises(ValueError):
        budget_forecast(fresh(at_point), choice)
    with pytest.raises(ValueError):
        REGISTRY["season_budget"].forecast(fresh(at_point), choice)


@pytest.mark.parametrize("change", [{"far_mode": "bus"}, {"hotel": "palace"},
                                    {"bus_max_miles": -5}, {"day_before_miles": float("inf")}])
def test_travel_forecast_validates(start, change):
    """Bug 2: far_mode "bus" and unknown hotels were forecast instead of refused."""
    with pytest.raises(ValueError):
        travel_forecast(fresh(start), {**CHARTER, **change})
    with pytest.raises(ValueError):
        REGISTRY["travel_policy"].forecast(fresh(start), {**CHARTER, **change})


def owner_money_rule(g, usd):
    """The forecast rule, written out: the figure if it invests, plus the cover on top: squad
    budget + fixed costs + travel at the current policy - expected revenue - cash after the
    figure, never below zero."""
    from dataclasses import replace
    from pyramid.finance import annual_fixed_costs_cents
    from pyramid.world import expected_revenue_cents
    club = g.world.clubs[g.club_id]
    figure = max(round(usd * 100), -max(club.cash_cents, 0))
    planned = replace(club, owner=replace(club.owner, figure_cents=figure))
    p = club.travel_policy
    policy = {} if p is None else {"bus_max_miles": p.bus_max_miles, "far_mode": p.far_mode,
                                   "hotel": p.hotel, "day_before_miles": p.day_before_miles}
    cover = (squad_budget_cents(planned, g.world)
             + sum(annual_fixed_costs_cents(planned, g.world).values())
             + travel_forecast(g, policy)["travel_cents"]
             - expected_revenue_cents(planned, g.world) - max(club.cash_cents + figure, 0))
    return max(figure, 0) + max(0, cover)


def test_budget_forecast_on_july_1(start):
    """Bug 3: on July 1 this season's ledger is empty, so the forecast asked for the whole
    squad budget. It uses expected revenue and cash, so it is well below that."""
    g = fresh(start)
    assert g.day == date(2030, 7, 1) and not g.season.started
    for usd in (0.0, 1_000_000.0):
        f = budget_forecast(g, {"owner_figure_usd": usd})
        assert f["owner_money_cents"] < f["squad_budget_cents"]
        assert f["owner_money_cents"] == owner_money_rule(g, usd)
    assert budget_forecast(g, {})["owner_figure_cents"] == stance_figure_cents(
        g.world.clubs[g.club_id], g.world)


def test_budget_forecast_after_promotion_uses_new_tier(at_point):
    """Bug 3: after a move the forecast used the old tier's revenue from the ledger."""
    from dataclasses import replace
    from pyramid.world import expected_revenue_cents
    g = fresh(at_point)
    promoted = [(c, t) for c, t, _ in g.season.result.movement.promoted
                if g.world.clubs[c].cash_cents >= 0]
    cid, new_tier = next((c, t) for c, t in promoted if t == 1)
    g.club_id = cid                          # forecast for a club promoted to Tier 1 this June
    club = g.world.clubs[cid]
    assert club.tier == new_tier == 1
    assert expected_revenue_cents(club, g.world) != expected_revenue_cents(
        replace(club, tier=2), g.world)
    for usd in (0.0, 3_000_000.0):
        f = budget_forecast(g, {"owner_figure_usd": usd})
        planned = replace(club, owner=replace(club.owner, figure_cents=round(usd * 100)))
        assert f["squad_budget_cents"] == squad_budget_cents(planned, g.world)
        assert f["owner_money_cents"] == owner_money_rule(g, usd)


def test_budget_forecast_more_cash_needs_less(at_point, monkeypatch):
    """When even the floor squad costs more than the club earns, the season needs cover, and
    cash on hand pays for it dollar for dollar. No real club is that poor at the starting
    cost levels, so expected revenue is cut to a sliver for this test."""
    import pyramid.decisions as D
    import pyramid.world as W
    from pyramid.finance import annual_fixed_costs_cents, expected_travel_cents
    g = fresh(at_point)
    club = g.world.clubs[g.club_id]
    for module in (D, W):
        monkeypatch.setattr(module, "expected_revenue_cents", lambda c, w: 100_000_00)
    margin = (100_000_00 - sum(annual_fixed_costs_cents(club, g.world).values())
              - expected_travel_cents(club, g.world))
    floor = squad_budget_cents(club, g.world)
    assert margin < floor
    club.cash_cents = 0
    f = budget_forecast(g, {"owner_figure_usd": 0})
    need, w = f["owner_money_cents"], f["window_cents"]     # BM.7a: plus the window's costs
    assert w["buyouts"] + w["fees"] >= 0
    assert need == floor - margin + w["overspend"] + w["buyouts"] + w["fees"] > 0
    club.cash_cents = need // 2
    assert budget_forecast(g, {"owner_figure_usd": 0})["owner_money_cents"] == need - need // 2
    club.cash_cents = need
    assert budget_forecast(g, {"owner_figure_usd": 0})["owner_money_cents"] == 0


# --- BM.7a: owner money (round 3, bug 2) ----------------------------------------------------------

def test_forecast_counts_the_windows_costs(at_point):
    """The owner money likely needed includes what next July's window costs before revenue:
    release buyouts (exact, by the release rule on the planned budget), net fees from the last
    window, and the overspend tolerance's wages."""
    from pyramid.players import release_plan
    g = fresh(at_point)
    club = g.world.clubs[g.club_id]
    year = g.world.season_year + 1
    squad = [p for p in squad_of(g.club_id, g.world) if p.contract_end >= year]
    for p in squad:
        p.wage_cents *= 4                                # far over budget: releases are certain
    club.cash_cents = 0
    f = budget_forecast(g, {"owner_figure_usd": 0.0})
    plan = release_plan(club, squad, f["squad_budget_cents"], year, g.world)
    w = f["window_cents"]
    assert plan and w["buyouts"] == sum(b for _, b in plan) > 0
    tol = g.world.config["gm"]["overspend_tol"].get(club.owner.owner_type, 0.0)
    assert w["overspend"] == round(tol * f["squad_budget_cents"])
    assert f["owner_money_cents"] == f["cover_cents"] >= w["buyouts"] + w["fees"]   # no cash


def test_owner_money_split_into_figure_and_cover(start):
    """A finished season's summary splits owner money into the figure and automatic cover."""
    from pyramid.finance import COVER_MEMO
    g = fresh(start)
    while not g.history:
        for p in list(g.pending):
            decide(g, p.decision_id, dict(AUTO))
        advance(g, "season")
    h = g.history[-1]
    assert h.figure_cents + h.cover_cents == h.owner_cents
    assert h.cover_cents >= 0
    covers = [e for e in g.ledger if e.account == g.club_id and e.memo == COVER_MEMO]
    assert all(e.cents > 0 for e in covers)


def test_status_shows_owner_money(start, capsys):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "playtest", Path(__file__).resolve().parent.parent / "tools" / "playtest.py")
    playtest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(playtest)
    playtest.show_status(fresh(start))
    assert "Owner money this season: figure" in capsys.readouterr().out


# --- BM.7a: the figure range (round 3, bug 5 of the findings) ------------------------------------

def test_figure_range_is_whole_dollars_and_both_ends_allowed(at_point):
    g = fresh(at_point)
    club = g.world.clubs[g.club_id]
    from pyramid.decisions import refresh_points
    club.cash_cents = 3_160_676_284                      # $31,606,762.84: a fraction of a dollar
    refresh_points(g)                                    # what the clock does each day it waits
    point = next(p for p in g.pending if p.decision_id == "season_budget")
    lo, hi = point.context["range_usd"]
    assert lo == -31_606_762 and hi == club.owner.wealth_cents // 100
    assert all(float(x).is_integer() for x in (lo, hi))
    for end in (lo, hi):
        REGISTRY["season_budget"].validate(g, {"owner_figure_usd": end})   # both ends allowed


def test_figure_range_is_recomputed_while_the_point_waits(at_point):
    """Cash moves between the day the point is raised and the day it is due; the prompt's range
    and forecasts follow it."""
    g = fresh(at_point)
    club = g.world.clubs[g.club_id]
    club.cash_cents += 5_000_000_00
    advance(g, "day")
    point = next(p for p in g.pending if p.decision_id == "season_budget")
    assert point.context["range_usd"][0] == -(max(club.cash_cents, 0) // 100)
    assert point.context["forecast"]["min"]["owner_figure_cents"] == -(max(club.cash_cents, 0) // 100) * 100


# --- BM.7a: a new game starts in June (round 3, bug 6 of the findings) ---------------------------

def test_new_game_starts_on_june_1_with_season_1_decisions(data_dir):
    """A new game starts on settlement day of the start year, with the budget and objective
    for season 1 yours to decide; they take effect before season 1 starts on July 1. Season 1's
    squad was bought in the last off-screen window, so an investment arrives as cash."""
    from pyramid.world import load_world
    world = load_world(data_dir, 2030, np.random.default_rng(SEED))
    cid = next(lg.club_ids[1] for lg in world.leagues if lg.tier == 2)
    g = new_game(data_dir, SEED, 2030, cid)
    assert g.day == date(2030, 6, 1) and g.world.season_year == 2030
    due = {p.decision_id: p.due for p in g.pending}      # waiting from the first day
    assert due == {"season_budget": date(2030, 6, 15), "season_objective": date(2030, 6, 15)}
    decide(g, "season_budget", {"owner_figure_usd": 2_000_000.0})
    decide(g, "season_objective", {"objective": "survival"})
    advance(g, "month")                                  # to July 1: season 1 is ready to start
    owner = g.world.clubs[cid].owner
    assert g.day == date(2030, 7, 1) and owner.objective == "survival"
    assert owner.figure_cents == 200_000_000
    advance(g, "day")                                    # July 1: the season starts, the figure posts
    posted = [e for e in g.ledger if e.account == cid and e.memo == "owner investment"]
    assert [e.cents for e in posted] == [200_000_000]
