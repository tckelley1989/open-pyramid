"""The Phase B invariants (docs/phase_b_spec.md, B0 invariants)."""
import copy
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from pyramid.decisions import AUTO, REGISTRY
from pyramid.game import advance, decide, new_game, season_game, step_day
from pyramid.sim import result_hash, run_season
from pyramid.world import load_world

GOLDEN = json.loads((Path(__file__).parent / "data" / "phase_a_hashes.json").read_text())


@pytest.mark.parametrize("seed", sorted(GOLDEN["hashes"]))
def test_invariant_14(data_dir, seed):
    """Defaults change nothing: run_season and a Game stepped day by day give the Phase A
    season hashes (recorded before the clock moved to step_day), three seeds, five seasons."""
    expected = GOLDEN["hashes"][seed]

    rng = np.random.default_rng(int(seed))
    world = load_world(data_dir, GOLDEN["start_year"], rng)
    ledger = []
    assert [result_hash(run_season(world, ledger, rng))
            for _ in range(GOLDEN["seasons"])] == expected

    rng = np.random.default_rng(int(seed))
    game = season_game(load_world(data_dir, GOLDEN["start_year"], rng), [], rng)
    hashes = []
    while len(hashes) < GOLDEN["seasons"]:
        result = step_day(game)
        if result is not None:
            hashes.append(result_hash(result))
            assert game.day == date(game.world.season_year, 7, 1)
            assert not game.season.started
    assert hashes == expected


@pytest.mark.parametrize("seed, tier", [("1", 1), ("2", 2), ("3", 3)])
def test_invariant_14_auto_game(data_dir, seed, tier):
    """A Game from new_game with every decision on Auto gives the Phase A hashes."""
    rng = np.random.default_rng(int(seed))
    probe = load_world(data_dir, GOLDEN["start_year"], rng)
    club_id = next(lg.club_ids[0] for lg in probe.leagues if lg.tier == tier)
    game = new_game(data_dir, int(seed), GOLDEN["start_year"], club_id)
    hashes, decided = [], 0
    while len(hashes) < GOLDEN["seasons"]:
        for event in advance(game, "season"):
            if event.kind == "season_end":
                hashes.append(result_hash(event.data["result"]))
        for point in list(game.pending):
            decide(game, point.decision_id, dict(AUTO))
            decided += 1
    assert hashes == GOLDEN["hashes"][seed]
    assert decided >= GOLDEN["seasons"] - 1          # a budget point every June it was in a league


# --- invariant 16 ------------------------------------------------------------------------------

BAD_CHOICES = {
    "season_budget": [{"ambition": -0.01}, {"ambition": 1.01}, {"ambition": "high"},
                      {"ambition": True}, {}, {"ambition": 0.5, "extra": 1}, "0.5"],
    "travel_policy": [
        {"bus_max_miles": -1, "far_mode": "charter", "hotel": "standard", "day_before_miles": 200},
        {"bus_max_miles": 300, "far_mode": "charter", "hotel": "standard", "day_before_miles": -5},
        {"bus_max_miles": 300, "far_mode": "bus", "hotel": "standard", "day_before_miles": 200},
        {"bus_max_miles": 300, "far_mode": "rocket", "hotel": "standard", "day_before_miles": 200},
        {"bus_max_miles": 300, "far_mode": "charter", "hotel": "palace", "day_before_miles": 200},
        {"bus_max_miles": "far", "far_mode": "charter", "hotel": "standard", "day_before_miles": 200},
        {"bus_max_miles": 300, "far_mode": "charter", "hotel": "standard"},
    ],
}
GOOD_CHOICES = {
    "season_budget": [{"ambition": 0.0}, {"ambition": 1.0}, {"ambition": 0.37}],
    "travel_policy": [{}, {"bus_max_miles": 0, "far_mode": "charter", "hotel": "premium",
                           "day_before_miles": 0},
                      {"bus_max_miles": 5000, "far_mode": "commercial", "hotel": "budget",
                       "day_before_miles": 5000}],
}


@pytest.fixture(scope="module")
def budget_game(data_dir):
    """A game stopped at its first season budget point."""
    rng = np.random.default_rng(4)
    club_id = next(lg.club_ids[0] for lg in load_world(data_dir, 2030, rng).leagues if lg.tier == 2)
    game = new_game(data_dir, 4, 2030, club_id)
    while not game.pending:
        advance(game, "decision")
    return game


def test_invariant_16_registry_covered():
    assert set(BAD_CHOICES) == set(GOOD_CHOICES) == set(REGISTRY)


@pytest.mark.parametrize("decision_id", sorted(REGISTRY))
def test_invariant_16(budget_game, decision_id):
    """Decisions stay inside the rules: validate rejects out-of-range choices, decide stores
    nothing for them, and no decision moves money except through post."""
    dtype = REGISTRY[decision_id]
    for bad in BAD_CHOICES[decision_id]:
        game = copy.deepcopy(budget_game)
        before = (copy.deepcopy(game.decisions), list(game.pending))
        with pytest.raises(ValueError):
            dtype.validate(game, bad)
        with pytest.raises(ValueError):
            decide(game, decision_id, bad)
        assert (game.decisions, game.pending) == before
    for good in GOOD_CHOICES[decision_id] + [dict(AUTO)]:
        game = copy.deepcopy(budget_game)
        cash = {cid: c.cash_cents for cid, c in game.world.clubs.items()}
        league, n = game.world.league_cash_cents, len(game.ledger)
        decide(game, decision_id, good)
        moved = {cid: c.cash_cents - cash[cid] for cid, c in game.world.clubs.items()}
        posted = {}
        for e in game.ledger[n:]:
            posted[e.account] = posted.get(e.account, 0) + e.cents
        assert all(moved[cid] == posted.get(cid, 0) for cid in moved)
        assert game.world.league_cash_cents - league == posted.get("league", 0)
        assert game.decisions[decision_id] == good
        assert not [p for p in game.pending if p.decision_id == decision_id]


# --- invariant 15 ------------------------------------------------------------------------------

def _play(game, seasons, hashes=None):
    """Advance on Auto until `seasons` more seasons have ended; return their hashes."""
    hashes = [] if hashes is None else hashes
    target = len(hashes) + seasons
    while len(hashes) < target:
        for event in advance(game, "season"):
            if event.kind == "season_end":
                hashes.append(result_hash(event.data["result"]))
        for point in list(game.pending):
            decide(game, point.decision_id, dict(AUTO))
    return hashes


def test_invariant_15(data_dir, tmp_path):
    """Saves round-trip: save mid-season and at a waiting decision, load, continue: the same
    hashes as an unbroken game (the Phase A hashes, since every decision is on Auto)."""
    from pyramid.saves import list_saves, load_game, save_game
    seed = "2"
    expected = GOLDEN["hashes"][seed][:2]
    rng = np.random.default_rng(int(seed))
    club_id = next(lg.club_ids[0] for lg in load_world(data_dir, GOLDEN["start_year"], rng).leagues
                   if lg.tier == 1)
    path = tmp_path / "saves.sqlite"
    game = new_game(data_dir, int(seed), GOLDEN["start_year"], club_id)

    for _ in range(4):
        advance(game, "month")                           # mid-season, November 1
    mid = save_game(game, path, "mid-season")
    while not game.pending:
        advance(game, "decision")                        # stopped at the budget point
    at_point = save_game(game, path, "budget point")
    unbroken = _play(game, 2)
    assert unbroken == expected

    resumed = load_game(path, mid)
    assert resumed.day == date(GOLDEN["start_year"], 11, 1)
    assert _play(resumed, 2) == expected

    resumed = load_game(path, at_point)
    assert [p.decision_id for p in resumed.pending] == ["season_budget"]
    assert _play(resumed, 2) == expected
    assert resumed.history == game.history
    assert {c: x.cash_cents for c, x in resumed.world.clubs.items()} == \
        {c: x.cash_cents for c, x in game.world.clubs.items()}
    assert [s.label for s in list_saves(path)] == ["budget point", "mid-season"]
