"""The Phase B invariants (docs/phase_b_spec.md, B0 invariants)."""
import copy
import json
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from conftest import skip_preseason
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
    """A Game from new_game with every decision on Auto gives the Phase A hashes. Your club is
    never sold (Ruling 5), so the game owns the first club in the tier that run_season keeps
    with its owner over these seasons."""
    rng = np.random.default_rng(int(seed))
    probe = load_world(data_dir, GOLDEN["start_year"], rng)
    sold = set(GOLDEN["sold"][seed])
    club_id = next(c for lg in probe.leagues if lg.tier == tier for c in lg.club_ids
                   if c not in sold)
    game = new_game(data_dir, int(seed), GOLDEN["start_year"], club_id)
    hashes, decided = [], 0
    while len(hashes) < GOLDEN["seasons"]:
        for event in advance(game, "season"):
            if event.kind == "season_end":
                hashes.append(result_hash(event.data["result"]))
        for point in list(game.pending):
            decide(game, point.decision_id, dict(AUTO))
            decided += point.decision_id == "season_budget"
    assert hashes == GOLDEN["hashes"][seed]
    in_league = sum(h.new_tier < game.world.config["tier4"]["tier"] for h in game.history)
    assert decided == in_league + 1      # a budget point every June the club is in a league,
                                         # and season 1's in the game's first June (BM.7a)


# --- invariant 16 ------------------------------------------------------------------------------

BAD_CHOICES = {
    "season_objective": [{"objective": "glory"}, {"objective": 1}, {"aim": "survival"},
                         {"objective": "survival", "x": 1}, "survival"],
    "fire_coach": [{"fire": "yes"}, {"fire": 1}, {}, {"fire": True, "x": 1}],
    "fire_gm": [{"fire": None}, {}, "fire"],
    "season_budget": [{"owner_figure_usd": -1e15}, {"owner_figure_usd": 1e15},
                      {"owner_figure_usd": "high"}, {"owner_figure_usd": True},
                      {"owner_figure_usd": float("nan")}, {"ambition": 0.5},
                      {"owner_figure_usd": 0, "extra": 1}, "0.5"],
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
    "season_objective": [{}, {"objective": "survival"}, {"objective": "profit"}],
    "fire_coach": [{"fire": False}, {"fire": True}],
    "fire_gm": [{"fire": False}, {"fire": True}],
    "season_budget": [{}, {"owner_figure_usd": 0}, {"owner_figure_usd": 1_000_000},
                      {"owner_figure_usd": -1.5}],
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
    sold = set(GOLDEN["sold"][seed])               # your club is never sold (Ruling 5)
    club_id = next(c for lg in load_world(data_dir, GOLDEN["start_year"], rng).leagues
                   if lg.tier == 1 for c in lg.club_ids if c not in sold)
    path = tmp_path / "saves.sqlite"
    game = skip_preseason(new_game(data_dir, int(seed), GOLDEN["start_year"], club_id))

    for _ in range(4):
        advance(game, "month")                           # mid-season, November 1
    mid = save_game(game, path, "mid-season")
    while not any(p.decision_id == "season_budget" for p in game.pending):
        for p in list(game.pending):                     # a firing suggestion: Auto, as _play
            decide(game, p.decision_id, dict(AUTO))
        advance(game, "decision")                        # stopped at the budget point
    waiting = [p.decision_id for p in game.pending]
    at_point = save_game(game, path, "budget point")
    unbroken = _play(game, 2)
    assert unbroken == expected

    resumed = load_game(path, mid)
    assert resumed.day == date(GOLDEN["start_year"], 11, 1)
    assert _play(resumed, 2) == expected

    resumed = load_game(path, at_point)
    assert [p.decision_id for p in resumed.pending] == waiting
    assert {"season_budget", "season_objective"} <= set(waiting)
    assert _play(resumed, 2) == expected
    assert resumed.history == game.history
    assert {c: x.cash_cents for c, x in resumed.world.clubs.items()} == \
        {c: x.cash_cents for c, x in game.world.clubs.items()}
    assert [s.label for s in list_saves(path)] == ["budget point", "mid-season"]


# --- invariant 20 ------------------------------------------------------------------------------

def _owner_flows(ledger):
    from collections import Counter
    from pyramid.finance import Cat
    flows = Counter()
    for e in ledger:
        if e.cat in (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND):
            flows[e.account] += e.cents
    return flows


@pytest.mark.parametrize("seed", [1, 2])
def test_invariant_20(data_dir, seed):
    """Owner money is traced: every owner's wealth change = -(owner equity in) + (dividends
    out), every season, to the cent: the July 1 figure and every automatic cover alike. A
    billionaire's war chest is drawn by owner equity first, never refilled, never below 0:
    replaying his equity entries in ledger order from the season's opening chest gives the
    chest he ends with."""
    from pyramid.finance import Cat
    rng = np.random.default_rng(seed)
    world = load_world(data_dir, 2030, rng)
    kinds, chest_used = set(), 0
    for _ in range(3):
        start = {cid: c.owner.wealth_cents for cid, c in world.clubs.items()}
        chest = {cid: c.owner.chest_cents for cid, c in world.clubs.items()}
        ledger = []
        result = run_season(world, ledger, rng)
        sold = {cid for cid, _, _ in result.owner_changes}   # a new owner, a new purse (Ruling 5)
        flows = _owner_flows(ledger)
        for e in ledger:
            if e.cat == Cat.OWNER_EQUITY and chest.get(e.account) is not None:
                draw = min(e.cents, chest[e.account])
                chest[e.account] -= draw
                chest_used += draw
        for cid, c in world.clubs.items():
            if cid in sold:
                continue
            assert type(c.owner.wealth_cents) is int
            assert c.owner.wealth_cents - start[cid] == -flows[cid], cid
            assert c.owner.chest_cents == chest[cid], cid
            assert c.owner.chest_cents is None or c.owner.chest_cents >= 0
        kinds |= {(e.cat, e.memo) for e in ledger if e.cat in (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND)}
    assert {m for _, m in kinds} == {"owner investment", "owner dividend", "owner cover"}
    assert chest_used > 0


def test_invariant_20_your_figure(data_dir):
    """The same through a Game where you invest one season and take a dividend the next.
    A Game drops each finished season's ledger, so the count is the season summaries' owner
    money plus what the current ledger holds: together they cover every entry."""
    from pyramid.finance import Cat
    rng = np.random.default_rng(3)
    club_id = next(lg.club_ids[0] for lg in load_world(data_dir, 2030, rng).leagues if lg.tier == 2)
    game = skip_preseason(new_game(data_dir, 3, 2030, club_id))   # rollover figures (BM.7a)
    you = game.world.clubs[club_id]
    start = you.owner.wealth_cents
    for usd in (5_000_000.0, -1_000_000.0):
        while not any(p.decision_id == "season_budget" for p in game.pending):
            for p in list(game.pending):            # BM.5: a firing suggestion, on Auto
                decide(game, p.decision_id, dict(AUTO))
            advance(game, "decision")
        budget = next(p for p in game.pending if p.decision_id == "season_budget")
        lo, hi = budget.context["range_usd"]
        decide(game, "season_budget", {"owner_figure_usd": max(lo, min(hi, usd))})
        for p in list(game.pending):                # the objective, and any firing point
            decide(game, p.decision_id, dict(AUTO))
        while not any(e.kind == "season_end" for e in advance(game, "season")):
            for p in list(game.pending):            # a firing suggestion on the way: Auto
                decide(game, p.decision_id, dict(AUTO))
        figure = you.owner.figure_cents          # the figure after the June 30 cash cap
        july1 = date(game.world.season_year, 7, 1)
        posted = [e for e in game.ledger if e.account == club_id and e.day == july1
                  and e.memo in ("owner investment", "owner dividend")]   # at the rollover (BM.7a)
        if usd > 0:
            assert [(e.cat, e.cents) for e in posted] == [(Cat.OWNER_EQUITY, round(usd * 100))]
        else:                                    # a dividend is capped at cash, possibly to 0
            assert [e.cents for e in posted] == ([figure] if figure else [])
    counted = sum(h.owner_cents for h in game.history) + _owner_flows(game.ledger)[club_id]
    assert you.owner.wealth_cents - start == -counted


# --- invariants 17, 18 and 21 (BM.3, the market) ------------------------------------------------

@pytest.fixture(scope="module")
def market_seasons(data_dir):
    """Four seasons on two seeds. For each: every player's (club, wage, contract end) at the
    season's start and on January 1, the world after its window, and the window's report."""
    from pyramid.game import season_game
    out = []
    for seed in (1, 2):
        rng = np.random.default_rng(seed)
        world = load_world(data_dir, 2030, rng)
        for _ in range(4):
            snap = lambda: {pid: (p.club_id, p.wage_cents, p.contract_end)
                            for pid, p in world.players.items()}
            start = snap()
            game = season_game(world, [], rng)
            while game.day < date(world.season_year + 1, 1, 1):
                step_day(game)
            mid = snap()
            while step_day(game) is None:
                pass
            out.append((start, mid, copy.deepcopy(world), dict(world.last_window)))
    return out


def test_invariant_17(market_seasons):
    """Budget is a ceiling: after every window, each club's wage bill is at most its squad
    budget x (1 + its owner type's overspend_tol, Ruling 6), or the floor squad; where wages
    carried over from earlier contracts already exceed that (BM.4 brings releases), the
    window added nothing but minimum-wage fills."""
    from pyramid.players import squad_budget_cents, squad_of
    over = 0
    for start, _, world, _ in market_seasons:
        for lg in world.leagues:
            floor = world.config["transfers"]["min_wage_usd"][lg.tier - 1] * 100
            for cid in lg.club_ids:
                squad = squad_of(cid, world)
                bill = sum(p.wage_cents for p in squad)
                club = world.clubs[cid]
                tol = world.config["gm"]["overspend_tol"][club.owner.owner_type]
                budget = squad_budget_cents(club, world) * (1 + tol)   # Ruling 6 tolerance
                kept = [p for p in squad if start.get(p.player_id, (None,))[0] == cid
                        and start[p.player_id][2] == p.contract_end]
                carried = sum(p.wage_cents for p in kept)
                new = [p for p in squad if p not in kept]
                if bill > max(budget, floor * len(squad)):
                    over += 1
                    assert carried + floor * len(new) >= bill, cid
                    assert all(p.wage_cents == floor for p in new), cid
    assert over < sum(len(lg.club_ids) for lg in market_seasons[0][2].leagues)


def test_invariant_18(market_seasons):
    """Wages are what was agreed: a player's wage changes only when he signs a new contract
    (nothing moves it during the season, and a player who stays under the same contract
    through the window keeps his wage). Ruling 8: a released player can't sign again with the
    club that released him in the same window, so no exception is needed for him."""
    for start, mid, world, _ in market_seasons:
        for pid, (club, wage, end) in start.items():
            if pid in mid and mid[pid][0] == club:
                assert mid[pid][1] == wage, pid
        for pid, p in world.players.items():
            if pid in start and start[pid][0] == p.club_id and start[pid][2] == p.contract_end:
                assert p.wage_cents == start[pid][1], pid


def test_ruling_8_no_release_and_resign(market_seasons):
    """Ruling 8: a player released in a window does not sign again with that club in it."""
    released = 0
    for start, _, _, report in market_seasons:
        moves = set(report["moves"])
        for pid in report["released"]:
            released += 1
            assert (pid, start[pid][0]) not in moves, pid
    assert released


def test_invariant_21(market_seasons, data_dir):
    """The market is deterministic and ends: the same seed gives the same signings at the same
    wages, and no season's window reaches max_rounds."""
    max_rounds = market_seasons[0][2].config["market"]["max_rounds"]
    for _, _, _, report in market_seasons:
        assert 0 < report["rounds"] < max_rounds
    runs = []
    for _ in range(2):
        rng = np.random.default_rng(9)
        world = load_world(data_dir, 2030, rng)
        run_season(world, [], rng)
        runs.append((world.last_window["moves"],
                     sorted((pid, p.club_id, p.wage_cents, p.contract_end)
                            for pid, p in world.players.items())))
    assert runs[0] == runs[1] and runs[0][0]


# --- invariant 19 (BM.4) --------------------------------------------------------------------------

def test_invariant_19(market_seasons, data_dir):
    """Contracts hold: a player under contract at a league club leaves it only by sale (a fee
    posted out of the buyer and into his club, or a fee from abroad), release (a buyout posted
    by his club), retirement, or his club's drop into the Tier 4 pool."""
    rng = np.random.default_rng(31)
    world = load_world(data_dir, 2030, rng)
    retire_from = world.config["players"]["retire_from_age"]
    exits = Counter()
    for _ in range(3):
        league = {c for lg in world.leagues for c in lg.club_ids}
        start = {pid: (p.club_id, p.contract_end, p.age) for pid, p in world.players.items()
                 if p.club_id in league}
        ledger = []
        run_season(world, ledger, rng)
        window = date(world.season_year, 7, 1)
        memos = [(e.account, e.cents, e.memo) for e in ledger
                 if e.cat.value == "transfer" and e.day == window]
        pool = set(world.tier4_pool)
        for pid, (club, end, age) in start.items():
            if end < world.season_year:
                continue                                   # his contract ran out: free to go
            p = world.players.get(pid)
            if p is not None and p.club_id == club:
                continue                                   # still there
            tag = f"({pid})"
            mine = [(a, c, m) for a, c, m in memos if tag in m]
            if club in pool:
                kind = "pool"
            elif p is None and any("sold abroad" in m and a == club and c > 0 for a, c, m in mine):
                kind = "abroad"
            elif p is None:
                assert age + 1 >= retire_from and not mine, pid
                kind = "retired"
            elif any("released" in m and a == club and c < 0 for a, c, m in mine):
                kind = "released"
            else:
                sold = [c for a, c, m in mine if a == club and "sold to" in m and c > 0]
                bought = [c for a, c, m in mine if a == p.club_id and "bought from" in m and c < 0]
                assert sold and bought and sold[0] == -bought[0], pid
                kind = "sold"
            exits[kind] += 1
    assert exits["sold"] and exits["retired"]
