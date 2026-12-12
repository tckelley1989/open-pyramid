"""BM.5: owner objectives, confidence, the head coach, firing, and club sales (Ruling 5)."""
import copy
from datetime import date

import numpy as np
import pytest

from conftest import skip_preseason
from pyramid.decisions import AUTO
from pyramid.finance import Cat, annual_fixed_costs_cents
from pyramid.game import advance, decide, new_game
from pyramid.goals import (
    PROFIT,
    SURVIVAL,
    TITLE,
    TOP_HALF,
    budget_ranks,
    check_firings,
    club_sales,
    fan_expectation,
    firing_target,
    monthly_confidence,
    owner_objective,
    renew_contracts,
    run_firings,
)
from pyramid.players import update_edges
from pyramid.season import Row
from pyramid.sim import run_season
from pyramid.world import load_world


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(29))


@pytest.fixture(scope="module")
def season(base):
    """One season run from the module world: (world after it, its ledger, its result)."""
    w = copy.deepcopy(base)
    ledger = []
    result = run_season(w, ledger, np.random.default_rng(30))
    return w, ledger, result


# --- objectives ---------------------------------------------------------------------------------

def test_fan_expectation_from_budget_rank(base):
    ranks = budget_ranks(base)
    for lg in base.leagues:
        n, up = len(lg.club_ids), 1
        for cid in lg.club_ids:
            r = ranks[cid]
            expected = TITLE if r <= up else TOP_HALF if r <= n // 2 else SURVIVAL
            assert fan_expectation(cid, base, ranks) == expected
    assert fan_expectation(base.tier4_pool[0], base, ranks) is None


def test_owner_objective_by_type(base):
    ranks = budget_ranks(base)
    for cid, club in base.clubs.items():
        obj = owner_objective(club, base, ranks)
        if club.tier not in base.tiers:
            assert obj is None
        elif club.owner.owner_type == "billionaire":
            assert obj == TITLE
        elif club.owner.owner_type == "private_equity":
            assert obj == PROFIT
        else:
            assert obj == fan_expectation(cid, base, ranks)
        assert club.owner.objective == obj          # set at world creation


def test_objectives_judged_at_settlement(season):
    w, ledger, res = season
    assert len(res.objectives) == sum(len(rows) for rows in res.tables.values())
    promoted = {c for c, _, _ in res.movement.promoted}
    relegated = {c for c, _, _ in res.movement.relegated}
    for cid, objective, met in res.objectives:
        rows = next(r for r in res.tables.values() if any(x.club_id == cid for x in r))
        pos = next(i for i, x in enumerate(rows, 1) if x.club_id == cid)
        tier = next(t for (t, _), r in res.tables.items() if r is rows)
        if objective == TITLE:
            assert met == (res.playoffs["title"].winner_id == cid if tier == 1 else cid in promoted)
        elif objective == TOP_HALF:
            assert met == (pos <= len(rows) // 2)
        elif objective == SURVIVAL:
            assert met == (cid not in relegated)
        else:
            assert objective == PROFIT


# --- confidence and firing -------------------------------------------------------------------

def test_monthly_confidence_moves_by_ppg_and_patience(base):
    w = copy.deepcopy(base)
    lg = next(lg for lg in w.leagues if lg.tier == 1)
    ids = lg.club_ids[:3]
    rows = [Row(c, played=4, points=p) for c, p in zip(ids, (12, 6, 0))]
    ranks = {ids[0]: 3, ids[1]: 1, ids[2]: 2}       # budget ranks: first is the poorest
    for c in ids:
        w.clubs[c].owner.confidence, w.clubs[c].owner.patience = 0.5, 0.5
    monthly_confidence(w, {"t": rows}, {}, ranks)
    step = w.config["coach"]["confidence_step"]
    # club 0 (3 ppg) is measured against the 3rd row (0 ppg): up by step x 3 x 2(1 - 0.5)
    assert w.clubs[ids[0]].owner.confidence == pytest.approx(0.5 + step * 3)
    assert w.clubs[ids[1]].owner.confidence == pytest.approx(0.5 + step * (1.5 - 3))
    assert w.clubs[ids[2]].owner.confidence == pytest.approx(0.5 + step * (0 - 1.5))
    w.clubs[ids[0]].owner.patience = 1.0                # a perfectly patient owner never moves
    monthly_confidence(w, {"t": rows}, {}, ranks)
    assert w.clubs[ids[0]].owner.confidence == pytest.approx(0.5 + step * 3)


def test_firing_target_rank_gaps(base):
    w = copy.deepcopy(base)
    lg = next(lg for lg in w.leagues if lg.tier == 1)
    ids = lg.club_ids
    for i, c in enumerate(ids):                         # rating rank = list order
        w.clubs[c].attack, w.clubs[c].defense = 200.0 - i, 100.0
    target = ids[5]                                     # rating rank 6
    rows = [Row(c) for c in ids]
    ranks = {c: i + 1 for i, c in enumerate(ids)}
    ranks[target] = 1                                   # richest: squad rates 5 below budget
    assert firing_target(target, w, ranks, rows) == "gm"
    rows = [Row(c) for c in ids[::-1]]                  # finishing last: 14 below the squad
    assert firing_target(target, w, ranks, rows) == "coach"


def test_firing_posts_buyout_and_hires(base):
    w = copy.deepcopy(base)
    w.season_year += 1
    club = next(c for c in w.clubs.values() if c.tier == 1)
    old = club.coach
    day = date(w.season_year, 10, 1)
    club.owner.fire_on = {"coach": day}
    cash = club.cash_cents
    ledger = []
    done = run_firings(w, ledger, day, np.random.default_rng(1))
    years = max(old.contract_end - w.season_year + 1, 0)
    assert done == [(club.club_id, "coach", day, old.wage_cents * years)]
    assert [(e.account, e.cat, e.cents) for e in ledger] == \
        ([(club.club_id, Cat.STAFF, -old.wage_cents * years)] if years else [])
    assert club.cash_cents == cash - old.wage_cents * years
    assert club.coach is not old and club.edge == club.coach.quality
    assert club.owner.confidence == w.config["coach"]["after_firing_confidence"]
    assert club.owner.fire_on == {}


def test_low_confidence_schedules_a_firing_next_day(base):
    w = copy.deepcopy(base)
    lg = next(lg for lg in w.leagues if lg.tier == 2)
    rows = [Row(c) for c in lg.club_ids]
    low = lg.club_ids[0]
    w.clubs[low].owner.confidence = 0.0
    check_firings(w, {"t": rows}, budget_ranks(w), date(2030, 11, 1))
    (target, day), = w.clubs[low].owner.fire_on.items()
    assert day == date(2030, 11, 1) and target in ("coach", "gm")
    assert all(w.clubs[c].owner.fire_on == {} for c in lg.club_ids[1:]
               if w.clubs[c].owner.confidence >= w.config["coach"]["fire_threshold"])


def test_coaches_fired_in_a_season(season):
    _, ledger, res = season
    assert res.staff_changes
    buyouts = [e for e in ledger if e.cat == Cat.STAFF and "buyout" in e.memo]
    assert sum(-e.cents for e in buyouts) == sum(b for *_, b in res.staff_changes)


# --- the head coach ---------------------------------------------------------------------------

def test_staff_wages_in_fixed_costs(base):
    club = next(c for c in base.clubs.values() if c.tier == 1)
    costs = annual_fixed_costs_cents(club, base)
    assert costs[Cat.STAFF] == club.coach.wage_cents + club.gm.wage_cents
    assert club.coach.wage_cents == base.config["coach"]["wage_usd"][0] * 100


def test_edge_reverts_to_coach_quality(base):
    w = copy.deepcopy(base)
    rng = np.random.default_rng(3)
    for c in w.clubs.values():
        c.coach.quality, c.edge = 5.0, -5.0
    for _ in range(30):
        update_edges(w, rng)
    assert np.mean([c.edge for c in w.clubs.values()]) == pytest.approx(5.0, abs=0.8)


def test_contracts_renew(base):
    w = copy.deepcopy(base)
    w.season_year += 5
    renew_contracts(w, np.random.default_rng(4))
    lo, hi = w.config["coach"]["contract_years"]
    for c in w.clubs.values():
        for person in (c.coach, c.gm):
            assert w.season_year + lo - 1 <= person.contract_end <= w.season_year + hi - 1


# --- club sales ---------------------------------------------------------------------------------

def test_club_sales(base):
    w = copy.deepcopy(base)
    cfg = w.config["owner_sales"]
    for c in w.clubs.values():
        c.owner.misses = 0
    bill = next(c for c in w.clubs.values() if c.owner.owner_type == "billionaire")
    bill.owner.chest_cents = 0
    yours = next(c for c in w.clubs.values() if c.owner.owner_type == "billionaire" and c is not bill)
    yours.owner.chest_cents, yours.owner.yours = 0, True
    cash = {cid: c.cash_cents for cid, c in w.clubs.items()}
    w.config["owner_sales"] = dict(cfg, sale_prob_empty=1.0, sale_prob_base=0.0)
    sold = club_sales(w, np.random.default_rng(5))
    assert [c for c, _, _ in sold] == [bill.club_id]       # yours is never sold
    assert bill.owner.chest_cents != 0 or bill.owner.owner_type != "billionaire"
    assert bill.owner.confidence == w.config["coach"]["start_confidence"]
    assert {cid: c.cash_cents for cid, c in w.clubs.items()} == cash   # nothing posts
    assert yours.owner.yours and yours.owner.chest_cents == 0


def test_sales_rate_near_base(season):
    _, _, res = season
    w = season[0]
    assert len(res.owner_changes) <= 0.2 * len(w.clubs)


# --- your decisions -------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def game(data_dir, base):
    cid = next(lg.club_ids[2] for lg in base.leagues if lg.tier == 2)
    return skip_preseason(new_game(data_dir, 29, 2030, cid))       # from season 1's July 1


def test_objective_point_with_the_budget(game):
    g = copy.deepcopy(game)
    while not g.pending:
        advance(g, "decision")
    ids = sorted(p.decision_id for p in g.pending)
    assert ids == ["season_budget", "season_objective"]
    point = next(p for p in g.pending if p.decision_id == "season_objective")
    assert point.due == next(p for p in g.pending if p.decision_id == "season_budget").due
    assert point.context["options"] == g.world.config["coach"]["objectives"]
    decide(g, "season_budget", dict(AUTO))
    decide(g, "season_objective", {"objective": "survival"})
    advance(g, "season")
    assert g.world.clubs[g.club_id].owner.objective == "survival"
    with pytest.raises(ValueError):
        decide(g, "season_objective", {"objective": "glory"})


def test_your_club_gets_a_point_not_a_firing(game):
    g = copy.deepcopy(game)
    owner = g.world.clubs[g.club_id].owner
    owner.confidence = 0.0
    while not any(p.decision_id.startswith("fire_") for p in g.pending):
        advance(g, "decision")
        for p in list(g.pending):
            if not p.decision_id.startswith("fire_"):
                decide(g, p.decision_id, dict(AUTO))
    point = next(p for p in g.pending if p.decision_id.startswith("fire_"))
    assert owner.fire_on == {} and list(owner.suggest) in (["coach"], ["gm"])
    assert point.due == g.day and point.context["suggested"]
    kind = point.decision_id
    decide(g, kind, {"fire": False})                   # keep him
    assert owner.fire_on == {} and owner.suggest == {}


def test_fire_anytime(game):
    g = copy.deepcopy(game)
    club = g.world.clubs[g.club_id]
    old = club.gm
    decide(g, "fire_gm", {"fire": True})
    assert club.owner.fire_on == {"gm": g.day}
    advance(g, "day")
    assert club.gm is not old


# --- BM.7a: firing suggestions (round 3, bugs 3 and 4 of the findings) --------------------------

def _your_rows(g):
    lg = next(lg for lg in g.world.leagues if g.club_id in lg.club_ids)
    return {"t": [Row(c) for c in lg.club_ids]}


def _suggested(g):
    """Which firings the game would suggest now, by decision id."""
    from pyramid.decisions import REGISTRY
    return sorted(k for k in ("fire_coach", "fire_gm") if REGISTRY[k].point(g) is not None)


def test_a_suggestion_once_per_person_until_confidence_recovers(game):
    """The AI rule's choice is suggested once; while confidence stays below fire_threshold the
    same person is not suggested again, however often owners take stock. Once confidence has
    been back above the threshold and falls again, he can be."""
    g = copy.deepcopy(game)
    owner, threshold = g.world.clubs[g.club_id].owner, g.world.config["coach"]["fire_threshold"]
    ranks, day = budget_ranks(g.world), g.day
    owner.confidence = 0.0
    check_firings(g.world, _your_rows(g), ranks, day)
    (first,) = _suggested(g)
    decide(g, first, {"fire": False})                    # keep him
    for _ in range(3):                                   # three more month ends, still low
        check_firings(g.world, _your_rows(g), ranks, day)
        assert first not in _suggested(g)
    owner.confidence = threshold + 0.1                   # recovers above the threshold ...
    check_firings(g.world, _your_rows(g), ranks, day)
    owner.confidence = 0.0                               # ... and falls back below it
    check_firings(g.world, _your_rows(g), ranks, day)
    assert first in _suggested(g)


def test_firing_both_on_one_day_replaces_both(game):
    g = copy.deepcopy(game)
    club = g.world.clubs[g.club_id]
    coach, gm = club.coach, club.gm
    decide(g, "fire_coach", {"fire": True})
    decide(g, "fire_gm", {"fire": True})
    advance(g, "day")
    assert club.coach is not coach and club.gm is not gm


def test_answering_one_suggestion_keeps_the_other(game):
    g = copy.deepcopy(game)
    g.world.clubs[g.club_id].owner.confidence = 0.0
    check_firings(g.world, _your_rows(g), budget_ranks(g.world), g.day)
    (first,) = _suggested(g)
    other = "fire_gm" if first == "fire_coach" else "fire_coach"
    decide(g, other, {"fire": False})                    # answering the other, unasked
    assert _suggested(g) == [first]
