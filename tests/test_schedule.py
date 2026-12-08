"""Module 3: fixture scheduler."""
from collections import Counter
from datetime import date

import numpy as np
import pytest
from conftest import player_free_world

from pyramid.schedule import (
    assign_dates,
    build_schedule,
    longest_venue_run,
    round_robin,
)
from pyramid.world import load_config, load_world
from tests.conftest import DATA

MAX_RUN = load_config(DATA)["calendar"]["max_same_venue_run"]

YEARS = range(2030, 2060)   # includes 34-, 35- and 36-Saturday seasons


@pytest.fixture(scope="module")
def world(data_dir):
    return player_free_world(data_dir, 2030, np.random.default_rng(11))   # leagues only


@pytest.fixture(scope="module")
def cal(world):
    return world.config["calendar"]


def ids(n):
    return [f"x{i:02d}" for i in range(n)]


# --- round_robin -------------------------------------------------------------------

@pytest.mark.parametrize("n", [6, 16, 18, 20])
def test_round_robin_shape(n):
    rounds = round_robin(ids(n), np.random.default_rng(0), max_run=MAX_RUN)
    assert len(rounds) == 2 * (n - 1)
    for r in rounds:
        assert len(r) == n // 2
        assert sorted(c for pair in r for c in pair) == ids(n)
    pairs = Counter(pair for r in rounds for pair in r)
    assert set(pairs) == {(h, a) for h in ids(n) for a in ids(n) if h != a}


@pytest.mark.parametrize("n", [16, 18, 20])
def test_second_half_mirrors_first(n):
    rounds = round_robin(ids(n), np.random.default_rng(3), max_run=MAX_RUN)
    half = n - 1
    for r in range(half):
        assert rounds[half + r] == [(a, h) for h, a in rounds[r]]


@pytest.mark.parametrize("n", [16, 18, 20])
@pytest.mark.parametrize("seed", range(5))
def test_no_three_home_or_away_in_a_row(n, seed):
    rounds = round_robin(ids(n), np.random.default_rng(seed), max_run=MAX_RUN)
    assert longest_venue_run(rounds) <= 2


def test_longest_venue_run_counts():
    assert longest_venue_run([[("a", "b")], [("a", "b")], [("a", "b")]]) == 3
    assert longest_venue_run([[("a", "b")], [("b", "a")]]) == 1


def test_round_robin_shuffles_by_seed():
    a = round_robin(ids(20), np.random.default_rng(1), max_run=MAX_RUN)
    b = round_robin(ids(20), np.random.default_rng(1), max_run=MAX_RUN)
    c = round_robin(ids(20), np.random.default_rng(2), max_run=MAX_RUN)
    assert a == b and a != c


def test_round_robin_does_not_mutate_input():
    clubs = ids(16)
    round_robin(clubs, np.random.default_rng(0), max_run=MAX_RUN)
    assert clubs == ids(16)


@pytest.mark.parametrize("n", [0, 1, 5, 17])
def test_round_robin_rejects_odd_or_tiny(n):
    with pytest.raises(ValueError):
        round_robin(ids(n), np.random.default_rng(0), max_run=MAX_RUN)


# --- assign_dates --------------------------------------------------------------------

def in_break(d, year):
    return date(year, 12, 15) <= d <= date(year + 1, 2, 7)


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("n_rounds", [30, 34, 38])
def test_dates_in_window_and_ordered(cal, year, n_rounds):
    ds = assign_dates(n_rounds, year, cal)
    assert len(ds) == n_rounds
    assert ds == sorted(ds) and len(set(ds)) == n_rounds
    for d in ds:
        assert date(year, 7, 15) <= d <= date(year + 1, 5, 10)
        assert not in_break(d, year)


@pytest.mark.parametrize("year", YEARS)
def test_tier1_uses_every_saturday_plus_wednesdays(cal, year):
    ds = assign_dates(38, year, cal)
    sats = [d for d in ds if d.weekday() == 5]
    weds = [d for d in ds if d.weekday() == 2]
    assert len(sats) + len(weds) == 38
    assert 1 <= len(weds) <= cal["tier1_midweek_rounds"]
    # Every playable Saturday is used, so the midweek count is the shortfall.
    assert len(sats) == len(assign_dates(len(sats), year, cal))
    # Midweek rounds never open or close the season and sit between two Saturdays a week apart.
    assert ds[0].weekday() == 5 and ds[-1].weekday() == 5
    for w in weds:
        i = ds.index(w)
        assert (ds[i + 1] - ds[i - 1]).days == 7


@pytest.mark.parametrize("year", YEARS)
def test_midweek_rounds_spread_out(cal, year):
    ds = assign_dates(38, year, cal)
    positions = [i for i, d in enumerate(ds) if d.weekday() == 2]
    gaps = np.diff([0, *positions, len(ds) - 1])
    assert gaps.min() >= 5


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("n_rounds", [30, 34])
def test_lower_tiers_saturdays_spread_evenly(cal, year, n_rounds):
    ds = assign_dates(n_rounds, year, cal)
    assert all(d.weekday() == 5 for d in ds)
    all_sats = assign_dates(len([d for d in assign_dates(38, year, cal) if d.weekday() == 5]),
                            year, cal)
    assert ds[0] == all_sats[0] and ds[-1] == all_sats[-1]
    # Spare weekends are never back to back: no gap longer than two weeks outside the break.
    for a, b in zip(ds, ds[1:]):
        if not (a.month == 12 or b.month == 2):
            assert (b - a).days <= 14


def test_dates_depend_only_on_inputs(cal):
    assert assign_dates(38, 2031, cal) == assign_dates(38, 2031, cal)


def test_too_many_rounds_raises(cal):
    with pytest.raises(ValueError, match="midweek"):
        assign_dates(45, 2031, cal)


# --- build_schedule -------------------------------------------------------------------

def test_build_schedule_matches_rounds_and_dates(world):
    fixtures = build_schedule(world, np.random.default_rng(5))
    for lg in world.leagues:
        mine = [fx for fx in fixtures if (fx.tier, fx.division) == (lg.tier, lg.division)]
        n_rounds = 2 * (len(lg.club_ids) - 1)
        assert {fx.round for fx in mine} == set(range(1, n_rounds + 1))
        dates = assign_dates(n_rounds, world.season_year, world.config["calendar"])
        for fx in mine:
            assert fx.date == dates[fx.round - 1]
            assert fx.home_goals is None and fx.away_goals is None


def test_fixture_ids_unique(world):
    fixtures = build_schedule(world, np.random.default_rng(5))
    assert len({fx.fixture_id for fx in fixtures}) == len(fixtures)


def test_build_schedule_reproducible(world):
    a = build_schedule(world, np.random.default_rng(9))
    b = build_schedule(world, np.random.default_rng(9))
    c = build_schedule(world, np.random.default_rng(10))
    assert a == b and a != c


def test_schedule_venue_runs(world):
    fixtures = build_schedule(world, np.random.default_rng(5))
    for lg in world.leagues:
        rounds = {}
        for fx in fixtures:
            if (fx.tier, fx.division) == (lg.tier, lg.division):
                rounds.setdefault(fx.round, []).append((fx.home_id, fx.away_id))
        assert longest_venue_run([rounds[r] for r in sorted(rounds)]) <= 2
