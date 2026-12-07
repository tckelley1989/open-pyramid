"""Module 8: the daily clock, result hash and reports."""
import copy
import csv
import sqlite3
from collections import Counter
from datetime import date

import numpy as np
import pytest

from pyramid.finance import LEAGUE, Cat
from pyramid.report import club_season_money, print_season, season_of, write_outputs
from pyramid.sim import (
    playoff_start,
    result_hash,
    run_season,
    season_days,
    settlement_day,
)
from pyramid.world import load_world, validate_world


@pytest.fixture(scope="module")
def run(data_dir):
    """Two seasons from one seed: (world before, world after, ledger, results)."""
    rng = np.random.default_rng(31)
    world = load_world(data_dir, 2030, rng)
    before = copy.deepcopy(world)
    ledger = []
    results = [run_season(world, ledger, rng) for _ in range(2)]
    return before, world, ledger, results


def test_calendar(data_dir):
    world = load_world(data_dir, 2030, np.random.default_rng(1))
    days = season_days(world)
    assert days[0] == date(2030, 7, 1) and days[-1] == date(2031, 6, 30) and len(days) == 365
    assert playoff_start(world) == date(2031, 5, 14)
    assert settlement_day(world) == date(2031, 6, 1)


def test_season_plays_every_league_match(run):
    _, world, _, results = run
    for res in results:
        assert Counter(f.tier for f in res.fixtures) == {1: 380, 2: 612, 3: 960}
        assert all(f.home_goals is not None for f in res.fixtures)
        assert max(f.date for f in res.fixtures) < min(
            f.date for po in res.playoffs.values() for f in po.fixtures)
    validate_world(world)


def test_year_advances_and_results_differ(run):
    before, world, _, results = run
    assert [r.season_year for r in results] == [2030, 2031]
    assert world.season_year == 2032
    assert result_hash(results[0]) != result_hash(results[1])


def test_tables_match_fixtures(run):
    _, _, _, results = run
    res = results[0]
    for (tier, division), table in res.tables.items():
        games = [f for f in res.fixtures if (f.tier, f.division) == (tier, division)]
        assert sum(r.goals_for for r in table) == sum(f.home_goals + f.away_goals for f in games)


def test_every_home_match_has_a_gate_and_every_away_a_trip(run):
    _, _, ledger, results = run
    res = results[0]
    gates = Counter(e.memo.split()[0] for e in ledger if e.cat == Cat.MATCHDAY)
    trips = Counter(e.memo.split()[0] for e in ledger if e.cat == Cat.TRAVEL)
    league_ids = {f.fixture_id for f in res.fixtures}
    assert league_ids <= set(gates) and league_ids <= set(trips)
    playoff_ids = {f.fixture_id for po in res.playoffs.values() for f in po.fixtures}
    assert not playoff_ids & (set(gates) | set(trips))      # playoffs carry no money


def test_settlement_and_owner_cover(run):
    _, world, ledger, results = run
    for res in results:
        assert res.league_cash_cents == 0
        # Owners cover every day; only the rollover window's domestic fees (dated the next
        # July 1, covered that day) can leave a club below zero at the end of run_season.
        window = date(res.season_year + 1, 7, 1)
        payers = {e.account for e in ledger if e.cat == Cat.TRANSFER and e.cents < 0
                  and e.day == window}
        assert all(c >= 0 or cid in payers for cid, c in res.end_cash.items())
    june1 = [e for e in ledger if e.cat == Cat.MERIT and e.account != LEAGUE]
    assert {e.day for e in june1} == {date(2031, 6, 1), date(2032, 6, 1)}


def test_result_hash_sees_small_changes(run):
    _, _, _, results = run
    res = copy.deepcopy(results[0])
    h = result_hash(res)
    res.end_cash[next(iter(res.end_cash))] += 1
    assert result_hash(res) != h
    res = copy.deepcopy(results[0])
    res.fixtures[0].home_goals += 1
    assert result_hash(res) != h


def test_same_seed_same_run(data_dir, run):
    _, _, _, results = run
    rng = np.random.default_rng(31)
    world = load_world(data_dir, 2030, rng)
    again = run_season(world, [], rng)
    assert result_hash(again) == result_hash(results[0])


# --- report ----------------------------------------------------------------------------------------

def test_season_of(run):
    _, world, _, _ = run
    assert season_of(date(2031, 6, 30), world) == 2030
    assert season_of(date(2031, 7, 1), world) == 2031


def test_club_money_adds_up(run):
    _, world, ledger, results = run
    money = club_season_money(results[0], world, ledger)
    for cid, m in money.items():
        entries = [e for e in ledger if e.account == cid and season_of(e.day, world) == 2030]
        assert m["profit"] + m["owner"] == sum(e.cents for e in entries)
        assert m["revenue"] >= 0                 # owner money can be negative: dividends


def test_print_season(run, capsys):
    _, world, ledger, results = run
    print_season(results[0], world, ledger)
    out = capsys.readouterr().out
    assert "Season 2030-31" in out and "Title playoff" in out and "Champion" in out
    assert "Promoted" in out and "Relegated" in out and "Most profitable" in out
    champ = world.clubs[results[0].playoffs["title"].winner_id].identity.name
    assert f"Champion: {champ}" in out


def test_write_outputs(run, tmp_path):
    _, world, ledger, results = run
    write_outputs(results, world, ledger, tmp_path)
    with open(tmp_path / "standings.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2 * 120
    with open(tmp_path / "fixtures.csv") as f:
        fixtures = list(csv.DictReader(f))
    n_playoff = sum(len(po.fixtures) for r in results for po in r.playoffs.values())
    assert len(fixtures) == 2 * 1952 + n_playoff
    with open(tmp_path / "ledger_summary.csv") as f:
        summary = list(csv.DictReader(f))
    assert sum(int(r["cents"]) for r in summary) == sum(e.cents for e in ledger)
    con = sqlite3.connect(tmp_path / "world.sqlite")
    assert con.execute("SELECT COUNT(*) FROM clubs").fetchone()[0] == len(world.clubs)
    assert con.execute("SELECT COUNT(*) FROM players").fetchone()[0] == len(world.players)
    assert con.execute("SELECT value FROM meta WHERE key='season_year'").fetchone()[0] == "2032"
    con.close()


def test_run_py(tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    done = subprocess.run([sys.executable, "run.py", "--seed", "5", "--seasons", "1",
                           "--out", str(tmp_path)], cwd=root, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "Season 2030-31" in done.stdout
    assert {p.name for p in tmp_path.iterdir()} == {
        "standings.csv", "fixtures.csv", "ledger_summary.csv", "world.sqlite"}
