"""BM.4: keeping, selling and releasing contracted players."""
import copy
from collections import defaultdict

import numpy as np
import pytest

from pyramid.finance import Cat
from pyramid.players import (
    _years_left,
    release_over_budget,
    sale_floor_cents,
    squad_budget_cents,
    squad_of,
    transfer_window,
    value_to_club_cents,
    world_wage_cents,
)
from pyramid.world import load_world


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(23))


def window(world, seed=1):
    w = copy.deepcopy(world)
    w.season_year += 1
    ledger = []
    before = {pid: (p.club_id, p.wage_cents, p.contract_end) for pid, p in w.players.items()}
    transfer_window(w, ledger, np.random.default_rng(seed))
    return w, ledger, before


def a_club(w, tier=1):
    return next(c for c in w.clubs.values() if c.tier == tier)


# --- value and the sale floor ---------------------------------------------------------------------

def test_value_is_world_wage_edge_over_replacement(base):
    w = copy.deepcopy(base)
    w.season_year += 1
    club = a_club(w)
    squad = squad_of(club.club_id, w)
    gks = sorted((p for p in squad if p.position == "GK"), key=lambda p: -p.ability)
    first, second = gks[0], gks[1]
    first.joined = w.season_year                           # no tenure premium
    edge = world_wage_cents(first.ability, w.config["transfers"]) - \
        world_wage_cents(second.ability, w.config["transfers"])
    assert value_to_club_cents(first, squad, w) == max(0, round(edge * _years_left(first, w)))
    assert value_to_club_cents(gks[-1], squad, w) == 0      # a backup keeper isn't a starter


def test_tenure_premium_and_cap(base):
    w = copy.deepcopy(base)
    w.season_year += 1
    m = w.config["market"]
    club = a_club(w)
    squad = squad_of(club.club_id, w)
    star = max((p for p in squad if _years_left(p, w) > 0), key=lambda p: p.ability)
    star.joined = w.season_year
    v0 = value_to_club_cents(star, squad, w)
    assert v0 > 0
    star.joined = w.season_year - 2
    assert value_to_club_cents(star, squad, w) == round(v0 * (1 + 2 * m["tenure_premium"]))
    star.joined = w.season_year - 40
    assert value_to_club_cents(star, squad, w) == round(v0 * (1 + m["tenure_cap"]))


def test_private_equity_sells_older_players_cheaper(base):
    w = copy.deepcopy(base)
    w.season_year += 1
    club = a_club(w)
    squad = squad_of(club.club_id, w)
    p = min(squad, key=lambda q: q.ability)                # a non-starter: value 0
    p.age = w.config["players"]["peak_age"]
    club.owner.owner_type = "consortium"
    full = sale_floor_cents(p, club, squad, w)
    club.owner.owner_type = "private_equity"
    cheap = sale_floor_cents(p, club, squad, w)
    m = w.config["market"]
    assert full == round(m["sell_fee_floor"] * p.wage_cents * _years_left(p, w))
    assert cheap == round(m["pe_sell_fee_floor"] * p.wage_cents * _years_left(p, w))
    p.age = w.config["players"]["peak_age"] - 1
    assert sale_floor_cents(p, club, squad, w) == full


# --- releases ---------------------------------------------------------------------------------------

def test_over_budget_club_releases_until_it_fits(base, monkeypatch):
    from pyramid import players as P
    w = copy.deepcopy(base)
    w.season_year += 1
    club = a_club(w)
    cid = club.club_id
    real = P.squad_budget_cents
    squeeze = real(club, w) // 2
    monkeypatch.setattr(P, "squad_budget_cents",
                        lambda c, world: squeeze if c.club_id == cid else real(c, world))
    squad = squad_of(cid, w)
    wages = {p.player_id: p.wage_cents for p in squad}
    cash = club.cash_cents
    ledger = []
    gone = release_over_budget(w, ledger)
    mine = [pid for pid in gone if pid in {p.player_id for p in squad}]
    assert mine
    tol = w.config["gm"]["overspend_tol"][club.owner.owner_type]
    left = squad_of(cid, w)
    floor = w.config["transfers"]["min_wage_usd"][club.tier - 1] * 100
    size = w.config["players"]["squad_size"]
    assert sum(p.wage_cents for p in left) + floor * (size - len(left)) <= squeeze * (1 + tol)
    buyouts = [e for e in ledger if e.account == cid]
    assert all(e.cat == Cat.TRANSFER and e.cents < 0 and "released" in e.memo for e in buyouts)
    assert club.cash_cents == cash + sum(e.cents for e in buyouts)
    for pid in mine:
        assert w.players[pid].club_id is None and w.players[pid].wage_cents == 0
    # lowest ability per dollar went first
    first = w.players[mine[0]]
    assert all(first.ability / max(wages[first.player_id], 1)
               <= q.ability / max(q.wage_cents, 1) for q in left)


# --- sales in the window --------------------------------------------------------------------------

def test_sales_post_fees_both_ways(base):
    w2, ledger, before = window(base)
    sales = w2.last_window["sales"]
    assert sales
    by_memo = defaultdict(list)
    for e in ledger:
        if "bought from" in e.memo or "sold to" in e.memo:
            by_memo[e.memo.split("(")[1].split(")")[0]].append(e)
    m = w2.config["transfers"]["transfer_fee_multiple"]
    for pid, seller, buyer, fee in sales:
        entries = by_memo[pid]
        assert sorted((e.account, e.cents) for e in entries) == sorted([(seller, fee), (buyer, -fee)])
        assert w2.players[pid].club_id == buyer and before[pid][0] == seller
        assert fee == round(m * w2.players[pid].wage_cents)
        assert w2.players[pid].joined == w2.season_year


def test_fees_within_the_buyers_fee_budget(base):
    w2, _, _ = window(base)
    share = w2.config["transfers"]["transfer_budget_share"]
    spent = defaultdict(int)
    for _, _, buyer, fee in w2.last_window["sales"]:
        spent[buyer] += fee
    for buyer, total in spent.items():
        assert total <= share * squad_budget_cents(w2.clubs[buyer], w2) + 1


def test_sellers_refill_and_squads_stay_full(base):
    w2, _, _ = window(base)
    size = w2.config["players"]["squad_size"]
    sellers = {s for _, s, _, _ in w2.last_window["sales"]}
    assert sellers
    assert all(len(squad_of(c, w2)) == size for lg in w2.leagues for c in lg.club_ids)


def test_no_sales_when_floors_are_out_of_reach(base):
    w = copy.deepcopy(base)
    w.config["market"]["sell_fee_floor"] = w.config["market"]["pe_sell_fee_floor"] = 1e6
    w2, ledger, _ = window(w)
    assert w2.last_window["sales"] == []
    assert not [e for e in ledger if "bought from" in e.memo]


def test_tenure_kept_on_resigning_and_reset_on_moving(base):
    from pyramid.players import _sign
    w = copy.deepcopy(base)
    club, other = a_club(w, 1), a_club(w, 2)
    p = squad_of(club.club_id, w)[0]
    joined = p.joined
    w.season_year += 2
    p.club_id = None                                       # his contract ran out
    _sign(p, club, w, np.random.default_rng(0), p.wage_cents or 1)
    assert p.joined == joined                              # back at the same club
    _sign(p, other, w, np.random.default_rng(0), 1)
    assert (p.joined, p.joined_club) == (w.season_year, other.club_id)


def test_world_creation_tenure_starts_at_season_one(base):
    contracted = [p for p in base.players.values() if p.club_id is not None]
    assert all(p.joined == base.season_year and p.joined_club == p.club_id for p in contracted)
