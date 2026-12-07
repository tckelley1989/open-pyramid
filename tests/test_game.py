"""Step B0.1: SeasonState and step_day (docs/phase_b_spec.md, Refactoring the clock)."""
import copy
from datetime import date, timedelta

import numpy as np
import pytest

from pyramid.finance import LEAGUE, Cat
from pyramid.game import Game, SeasonState, season_game, step_day
from pyramid.sim import result_hash, run_season
from pyramid.world import load_world


@pytest.fixture(scope="module")
def fresh(data_dir):
    rng = np.random.default_rng(17)
    return season_game(load_world(data_dir, 2030, rng), [], rng)


def game_copy(fresh):
    return copy.deepcopy(fresh)


def test_new_season_game(fresh):
    g = fresh
    assert isinstance(g, Game) and g.club_id is None
    assert g.day == date(2030, 7, 1)
    assert g.season == SeasonState(2030)
    assert g.decisions == {} and g.pending == [] and g.history == []


def test_first_day_starts_the_season(fresh):
    g = game_copy(fresh)
    assert step_day(g) is None
    st = g.season
    assert st.started and st.result.season_year == 2030
    assert st.last_day == date(2031, 6, 30)
    assert st.playoffs_on == date(2031, 5, 14) and st.settle_on == date(2031, 6, 1)
    assert sum(len(v) for v in st.fixtures_left.values()) == 1952
    pool = g.world.config["media"]["pool"] * 100
    assert g.ledger[0].account == LEAGUE and g.ledger[0].cents == pool
    owner = [e for e in g.ledger[1:] if e.cat in (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND)]
    assert owner and g.ledger[1:len(owner) + 1] == owner   # owner figures post next (BM.1)
    assert g.ledger[len(owner) + 1].cat == Cat.COMMERCIAL  # then July 1 monthly income
    assert g.day == date(2030, 7, 2)


def test_days_run_in_order_and_fixtures_drain(fresh):
    g = game_copy(fresh)
    while g.day < date(2030, 9, 1):
        assert step_day(g) is None
    st = g.season
    assert min(st.fixtures_left) >= date(2030, 9, 1)
    played = st.result.fixtures
    assert played and all(f.home_goals is not None for f in played)
    assert sum(r.played for r in st.gate.rows.values()) == 2 * len(played)
    assert [e.day for e in g.ledger] == sorted(e.day for e in g.ledger)


def test_a_season_end_to_end(fresh):
    g = game_copy(fresh)
    day, result = g.day, None
    while result is None:
        result = step_day(g)
        day += timedelta(1)
    assert day == date(2031, 7, 1) == g.day
    assert result.season_year == 2030 and g.world.season_year == 2031
    assert g.season == SeasonState(2031)
    assert result.movement and result.tables and set(result.playoffs) == {"title", "promotion"}
    assert result.league_cash_cents == 0


def test_step_day_matches_run_season(fresh):
    a, b = game_copy(fresh), game_copy(fresh)
    stepped = None
    while stepped is None:
        stepped = step_day(a)
    assert result_hash(stepped) == result_hash(run_season(b.world, b.ledger, b.rng))


def test_season_must_start_on_its_first_day(fresh):
    g = game_copy(fresh)
    g.day = date(2030, 7, 2)
    with pytest.raises(ValueError, match="must start on 2030-07-01"):
        step_day(g)


def test_state_must_match_world_year(fresh):
    g = game_copy(fresh)
    g.season = SeasonState(2031)
    with pytest.raises(ValueError, match="does not match"):
        step_day(g)


def test_cannot_run_past_the_last_day(fresh):
    g = game_copy(fresh)
    step_day(g)
    g.day = date(2031, 7, 1)
    with pytest.raises(ValueError, match="after the last day"):
        step_day(g)
