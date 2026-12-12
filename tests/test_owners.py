"""BM.1b: goal-driven, capped billionaire investment and the war chest (Ruling 4)."""
import copy

import numpy as np
import pytest

from pyramid.decisions import budget_forecast
from pyramid.finance import Cat, post
from pyramid.owners import (
    BILLIONAIRE,
    base_budget_cents,
    investment_cents,
    set_owner_figures,
    target_budgets_cents,
)
from pyramid.sim import run_season
from pyramid.world import expected_revenue_cents, load_world


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(7))


def billionaire(world, tier=1):
    return next(world.clubs[c] for lg in world.leagues if lg.tier == tier for c in lg.club_ids
                if world.clubs[c].owner.owner_type == BILLIONAIRE)


def bases_of(world):
    return {c: base_budget_cents(world.clubs[c], world) for lg in world.leagues for c in lg.club_ids}


def unlimited(club):
    """Lift every cap well above any gap, so the target alone decides."""
    club.owner.wealth_cents = club.owner.chest_cents = 10**15


def test_top_budget_invests_nothing(base):
    w = copy.deepcopy(base)
    club = billionaire(w)
    unlimited(club)
    bases = bases_of(w)
    target = target_budgets_cents(club, w, bases)["title_or_promotion"]
    others = [bases[c] for lg in w.leagues if lg.tier == 1 for c in lg.club_ids if c != club.club_id]
    bases[club.club_id] = max(max(others) + 1, target)      # the league's top budget, clear of the target
    assert investment_cents(club, w, bases) == 0
    bases[club.club_id] = target - 1_000_000_00              # $1M short of the target
    assert investment_cents(club, w, bases) == 1_000_000_00


def test_target_is_measured_on_the_others(base):
    w = copy.deepcopy(base)
    club = billionaire(w)
    bases = bases_of(w)
    others = sorted(bases[c] for lg in w.leagues if lg.tier == 1 for c in lg.club_ids
                    if c != club.club_id)
    cfg = w.config["owners"]
    t = target_budgets_cents(club, w, bases)
    assert t["title_or_promotion"] == round(others[-cfg["title_rank"]] * (1 + cfg["target_margin"]))
    assert t["survival"] == others[cfg["survival_rank"] - 1]
    assert others[len(others) // 2 - 1] <= t["top_half"] <= others[len(others) // 2]
    bases[club.club_id] *= 10                       # its own budget doesn't move its targets
    assert target_budgets_cents(club, w, bases) == t


@pytest.mark.parametrize("binding", ["annual", "revenue", "chest"])
def test_each_cap_binds(base, binding):
    w = copy.deepcopy(base)
    club = billionaire(w)
    cfg = w.config["owners"]
    bases = {c: 100 * b for c, b in bases_of(w).items()}   # rivals far richer: the caps decide
    bases[club.club_id] = 0
    revenue_cap = round(cfg["revenue_cap"] * expected_revenue_cents(club, w))
    unlimited(club)
    if binding == "annual":
        club.owner.wealth_cents = round(revenue_cap / cfg["annual_share"] / 2)
        expected = round(cfg["annual_share"] * club.owner.wealth_cents)
    elif binding == "revenue":
        expected = revenue_cap
    else:
        club.owner.chest_cents = revenue_cap // 3
        expected = club.owner.chest_cents
    assert investment_cents(club, w, bases) == expected


def test_investment_never_exceeds_a_cap(base):
    """Over three seasons, every billionaire's July figure is within all three caps."""
    w = copy.deepcopy(base)
    rng = np.random.default_rng(70)
    cfg = w.config["owners"]
    for _ in range(3):
        for club in w.clubs.values():
            o = club.owner
            if o.owner_type == BILLIONAIRE and club.tier in w.tiers:
                paid = o.figure_cents if w.figures_posted == w.season_year else 0   # BM.7a: posted
                wealth, chest = o.wealth_cents + paid, o.chest_cents + paid       # at the rollover
                assert 0 <= o.figure_cents <= round(cfg["annual_share"] * max(wealth, 0))
                assert o.figure_cents <= round(cfg["revenue_cap"] * expected_revenue_cents(club, w))
                assert o.figure_cents <= chest
        run_season(w, [], rng)


def test_empty_chest_invests_nothing(base):
    w = copy.deepcopy(base)
    club = billionaire(w)
    bases = bases_of(w)
    bases[club.club_id] = 0
    club.owner.chest_cents = 0
    assert investment_cents(club, w, bases) == 0
    set_owner_figures(w)
    assert club.owner.figure_cents == 0


def test_cover_draws_chest_first_then_wealth(base):
    w = copy.deepcopy(base)
    club = billionaire(w)
    club.owner.chest_cents, wealth = 500, club.owner.wealth_cents
    day = __import__("datetime").date(2030, 7, 1)
    post(w, [], club.club_id, day, Cat.OWNER_EQUITY, 300, "owner cover")
    assert (club.owner.chest_cents, club.owner.wealth_cents) == (200, wealth - 300)
    post(w, [], club.club_id, day, Cat.OWNER_EQUITY, 900, "owner cover")
    assert (club.owner.chest_cents, club.owner.wealth_cents) == (0, wealth - 1200)
    post(w, [], club.club_id, day, Cat.OWNER_DIVIDEND, -400, "owner dividend")
    assert (club.owner.chest_cents, club.owner.wealth_cents) == (0, wealth - 800)


def test_chest_never_negative(base):
    w = copy.deepcopy(base)
    rng = np.random.default_rng(71)
    for _ in range(4):
        run_season(w, [], rng)
        for c in w.clubs.values():
            if c.owner.owner_type == BILLIONAIRE:
                assert c.owner.chest_cents >= 0
            else:
                assert c.owner.chest_cents is None


def test_club_order_does_not_matter(base):
    a, b = copy.deepcopy(base), copy.deepcopy(base)
    b.clubs = dict(reversed(list(b.clubs.items())))
    for lg in b.leagues:
        lg.club_ids = list(reversed(lg.club_ids))
    b.leagues = list(reversed(b.leagues))
    set_owner_figures(a)
    set_owner_figures(b)
    assert {c: x.owner.figure_cents for c, x in a.clubs.items()} == \
        {c: x.owner.figure_cents for c, x in b.clubs.items()}
    assert any(x.owner.figure_cents > 0 for x in a.clubs.values()
               if x.owner.owner_type == BILLIONAIRE)


def test_chests_drawn_in_range(base):
    lo, hi = base.config["owners"]["chest_range"]
    shares = [c.owner.chest_cents / c.owner.wealth_cents for c in base.clubs.values()
              if c.owner.owner_type == BILLIONAIRE]
    assert shares and all(lo - 1e-9 <= s for s in shares)
    assert all(s <= hi + 1e-9 for s in shares)       # drawn before any season spends from them


def test_forecast_shows_targets(data_dir):
    from pyramid.decisions import AUTO
    from pyramid.game import advance, new_game
    w = load_world(data_dir, 2030, np.random.default_rng(8))
    cid = next(c for lg in w.leagues if lg.tier == 2 for c in lg.club_ids)
    g = new_game(data_dir, 8, 2030, cid)
    while not g.pending:
        advance(g, "decision")
    f = budget_forecast(g, {})
    assert set(f["targets"]) == {"title_or_promotion", "top_half", "survival"}
    assert f["targets"] == target_budgets_cents(g.world.clubs[cid], g.world)
    assert f["targets"]["survival"] <= f["targets"]["top_half"] <= f["targets"]["title_or_promotion"]
    assert g.pending[0].context["forecast"]["stance"]["targets"] == f["targets"]
    del AUTO


# --- BM.7a: owner figures post at the rollover (round 3, bug 1) ----------------------------------

def test_owner_figures_post_at_the_rollover_before_the_window(data_dir):
    """Next season's figures post at the rollover, before the window: a dividend comes out of
    June 30 cash in full (the figure is already capped at it), and an investment is in the bank
    before the window spends. Nothing posts again on July 1."""
    from pyramid.game import season_game, step_day
    rng = np.random.default_rng(5)
    game = season_game(load_world(data_dir, 2030, rng), [], rng)
    while step_day(game) is None:
        pass
    world = game.world                                   # rolled over into 2031
    from datetime import date
    july1 = date(world.season_year, 7, 1)                # the window's and the new season's day
    window = [i for i, e in enumerate(game.ledger) if e.cat == Cat.TRANSFER and e.day == july1]
    owner = {e.account: (i, e) for i, e in enumerate(game.ledger) if e.day == july1
             and e.memo in ("owner investment", "owner dividend")}
    figures = {cid: c.owner.figure_cents for cid, c in world.clubs.items()
               if c.owner and c.owner.figure_cents}
    assert figures and set(owner) == set(figures)
    for cid, (i, e) in owner.items():
        assert e.cents == figures[cid], cid              # in full: no window spent it first
        assert i < window[0]                             # before the window's first fee
    n = len(game.ledger)
    step_day(game)                                       # July 1: the season starts
    assert not [e for e in game.ledger[n:] if e.memo in ("owner investment", "owner dividend")]
