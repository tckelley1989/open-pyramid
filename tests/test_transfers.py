"""Window step 4b: domestic transfers (docs/phase_a_spec.md, Module 4).

Most tests use a small controlled world: three or four real clubs in their own leagues,
squads built by hand, scouting error off, and squad budgets fixed by monkeypatch.
"""
import copy
from collections import Counter

import numpy as np
import pytest

from pyramid import players as P
from pyramid.finance import Cat
from pyramid.players import Player, asking_wage_cents, domestic_transfers, squad_of
from pyramid.world import League, load_world

M = 100 * 1_000_000          # $1M in cents


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(3))


def pick(world, tier, n):
    return sorted(c for c, club in world.clubs.items() if club.tier == tier)[:n]


class Mini:
    """A controlled world for step 4b."""

    def __init__(self, base, monkeypatch, spec):
        """spec: list of (tier, budget in $M); clubs get id-ordered real clubs of that tier."""
        w = copy.deepcopy(base)
        w.config["transfers"]["scout_sd"] = 0
        used = Counter()
        self.ids = []
        for tier, _ in spec:
            cid = pick(w, tier, used[tier] + 1)[used[tier]]
            used[tier] += 1
            self.ids.append(cid)
        w.leagues = [League(tier=w.clubs[c].tier, division=f"T{i}", club_ids=[c])
                     for i, c in enumerate(self.ids)]
        w.players = {}
        self.budget = {c: int(b * M) for c, (_, b) in zip(self.ids, spec)}
        monkeypatch.setattr(P, "squad_budget_cents", lambda club, world: self.budget[club.club_id])
        self.w = w
        for cid in self.ids:
            self.fill(cid, 50)

    def add(self, cid, pos, ability, home=True, wage=None):
        w = self.w
        pid = P._new_id(w)
        p = Player(pid, pos, 25, ability, ability, home, cid, 0, w.season_year + 2)
        p.wage_cents = wage if wage is not None else (
            asking_wage_cents(p, w.clubs[cid], w) if cid else 0)
        w.players[pid] = p
        return p

    def fill(self, cid, ability, skip=None):
        """A full squad at one ability (minus `skip` = {pos: n})."""
        skip = skip or {}
        for pos, n in self.w.config["players"]["squad_template"].items():
            for _ in range(n - skip.get(pos, 0)):
                self.add(cid, pos, ability)

    def set_pos(self, cid, pos, ability):
        for p in squad_of(cid, self.w):
            if p.position == pos:
                p.ability = p.potential = ability

    def run(self, rng_seed=0):
        self.ledger = []
        return domestic_transfers(self.w, self.ledger, np.random.default_rng(rng_seed))


@pytest.fixture
def mini(base, monkeypatch):
    def make(spec):
        return Mini(base, monkeypatch, spec)
    return make


def one_star(m, seller, ability, pos="FW", **kw):
    """Replace one of the seller's players at pos with a star."""
    victim = next(p for p in squad_of(seller, m.w) if p.position == pos)
    del m.w.players[victim.player_id]
    return m.add(seller, pos, ability, **kw)


# --- who buys, from whom, in what order ---------------------------------------------------

def test_buys_from_smaller_budget_only(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 100)
    star = one_star(m, rich, 140)          # the star sits at the RICHER club
    assert m.run() == []
    assert star.club_id == rich


def test_equal_budgets_do_not_trade(mini):
    m = mini([(1, 60), (1, 60)])
    a, b = m.ids
    m.set_pos(a, "FW", 100)
    one_star(m, b, 140)
    assert m.run() == []


def test_min_edge(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 100)
    edge = m.w.config["transfers"]["transfer_min_edge"]
    below = one_star(m, poor, 100 + edge - 1)
    assert copy.deepcopy(m).run() == []
    below.ability = below.potential = 100 + edge
    assert m.run() == [(below.player_id, poor, rich)]


def test_largest_edge_wins_across_positions(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    for pos in ("GK", "DF", "MF", "FW"):
        m.set_pos(rich, pos, 100)
    fw = one_star(m, poor, 120, "FW")
    gk = one_star(m, poor, 130, "GK")
    moves = m.run()
    assert moves[0] == (gk.player_id, poor, rich)
    assert (fw.player_id, poor, rich) in moves


def test_edge_against_weakest_starter_not_bench(mini):
    """Edge is measured against the weakest of the formation's starters at that position."""
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    fws = [p for p in squad_of(rich, m.w) if p.position == "FW"]
    fws[0].ability = fws[0].potential = 130       # starters 130 and 115, bench 50s
    fws[1].ability = fws[1].potential = 115
    edge = m.w.config["transfers"]["transfer_min_edge"]
    target = one_star(m, poor, 115 + edge - 1)
    assert copy.deepcopy(m).run() == []                           # beats the bench by far, not the starter
    target.ability = target.potential = 115 + edge
    assert [mv[0] for mv in m.run()] == [target.player_id]


def test_empty_starting_place_counts_as_zero(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    for p in [p for p in squad_of(rich, m.w) if p.position == "GK"]:
        del m.w.players[p.player_id]
    m.set_pos(rich, "FW", 100)
    gk = one_star(m, poor, 60, "GK")
    moves = m.run()
    assert moves[0] == (gk.player_id, poor, rich)          # the best GK, edge 60 - 0
    assert all(m.w.players[pid].position == "GK" for pid, _, _ in moves)


def test_order_by_budget_one_buy_per_round(mini):
    m = mini([(1, 50), (1, 90), (1, 70), (1, 30)])
    c50, c90, c70, c30 = m.ids
    for cid in m.ids:
        m.set_pos(cid, "FW", 60)
    stars = [one_star(m, c30, 100) for _ in range(3)]
    moves = m.run()
    # Round 1: 90 then 70 then 50, each buying one of the 30 club's stars.
    assert [b for _, _, b in moves[:3]] == [c90, c70, c50]
    assert {pid for pid, _, _ in moves[:3]} == {s.player_id for s in stars}


def test_max_buys_per_window(mini):
    m = mini([(1, 90), (1, 30)])
    rich, poor = m.ids
    cap = m.w.config["transfers"]["max_buys_per_window"]
    for pos in ("GK", "DF", "MF", "FW"):
        m.set_pos(rich, pos, 40)
    for p in squad_of(poor, m.w):
        p.ability = p.potential = 70
    moves = m.run()
    assert len(moves) == cap
    assert Counter(b for _, _, b in moves) == {rich: cap}


def test_player_moves_once_per_window(mini):
    """The star won't drop a tier for less money, so only the Tier 1 club gets him in
    round 1; at his new wage the richer Tier 2 club could buy him in round 2, but a player
    moves once per window."""
    m = mini([(2, 90), (1, 70), (1, 30)])
    top, mid, low = m.ids
    m.set_pos(top, "FW", 60)
    m.set_pos(mid, "FW", 60)
    star = one_star(m, low, 130)
    star.wage_cents = 100 * asking_wage_cents(star, m.w.clubs[mid], m.w)
    assert asking_wage_cents(star, m.w.clubs[top], m.w) >= asking_wage_cents(
        star, m.w.clubs[mid], m.w)          # so top would be accepted once he's at mid
    assert m.run() == [(star.player_id, low, mid)]
    assert star.club_id == mid


# --- the four conditions -------------------------------------------------------------------

def test_wage_cap(mini):
    m = mini([(1, 20), (1, 10)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    star = one_star(m, poor, 160)
    ask = asking_wage_cents(star, m.w.clubs[rich], m.w)
    share = m.w.config["transfers"]["max_wage_share"]
    m.budget[poor] = 1
    m.w.config["transfers"]["transfer_budget_share"] = 100.0    # fees out of the way
    m.budget[rich] = int(ask / share) - 1
    assert copy.deepcopy(m).run() == []
    m.budget[rich] = int(ask / share) + 1
    assert [pid for pid, _, _ in m.run()] == [star.player_id]


def test_buyer_must_cover_squad_and_open_places(mini):
    m = mini([(1, 20), (1, 10)])
    rich, poor = m.ids
    m.w.config["transfers"]["transfer_budget_share"] = 100.0
    m.w.config["transfers"]["max_wage_share"] = 1.0
    # Two open MF places at the buyer; the star fills a FW place, releasing a 50.
    for p in [p for p in squad_of(rich, m.w) if p.position == "MF"][:2]:
        del m.w.players[p.player_id]
    m.set_pos(rich, "FW", 60)
    star = one_star(m, poor, 120)
    club = m.w.clubs[rich]
    squad = squad_of(rich, m.w)
    committed = sum(asking_wage_cents(p, club, m.w) for p in squad)
    released = min((p for p in squad if p.position == "FW"), key=lambda p: (p.ability, p.player_id))
    need = (committed + asking_wage_cents(star, club, m.w)
            - asking_wage_cents(released, club, m.w) + 2 * P._min_wage_cents(club.tier, m.w))
    m.budget[poor] = 1
    m.budget[rich] = need - 1
    assert star.player_id not in [pid for pid, _, _ in copy.deepcopy(m).run()]
    m.budget[rich] = need
    assert star.player_id in [pid for pid, _, _ in m.run()]


def test_fee_budget(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    star = one_star(m, poor, 130)
    t = m.w.config["transfers"]
    fee = round(t["transfer_fee_multiple"] * asking_wage_cents(star, m.w.clubs[rich], m.w))
    t["transfer_budget_share"] = (fee - 1) / m.budget[rich]
    assert copy.deepcopy(m).run() == []
    t["transfer_budget_share"] = fee / m.budget[rich]
    assert [pid for pid, _, _ in m.run()] == [star.player_id]


def test_fee_budget_is_cumulative(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    stars = [one_star(m, poor, 130) for _ in range(2)]
    t = m.w.config["transfers"]
    fee = round(t["transfer_fee_multiple"] * asking_wage_cents(stars[0], m.w.clubs[rich], m.w))
    t["transfer_budget_share"] = (2 * fee - 1) / m.budget[rich]
    assert len(copy.deepcopy(m).run()) == 1
    t["transfer_budget_share"] = 2 * fee / m.budget[rich]
    assert len(m.run()) == 2


def test_player_refuses_lower_tier_pay_cut(mini):
    m = mini([(2, 80), (1, 60)])       # a Tier 2 club richer than a Tier 1 club
    t2, t1 = m.ids
    m.set_pos(t2, "FW", 60)
    star = one_star(m, t1, 120)
    ask = asking_wage_cents(star, m.w.clubs[t2], m.w)
    star.wage_cents = ask + 1
    assert copy.deepcopy(m).run() == []
    star.wage_cents = ask
    assert [pid for pid, _, _ in m.run()] == [star.player_id]


def test_player_joins_same_or_higher_tier_on_less(mini):
    m = mini([(1, 80), (2, 60)])
    t1, t2 = m.ids
    m.set_pos(t1, "FW", 60)
    star = one_star(m, t2, 120)
    star.wage_cents = 100 * asking_wage_cents(star, m.w.clubs[t1], m.w)
    assert [pid for pid, _, _ in m.run()] == [star.player_id]


# --- what a purchase does ---------------------------------------------------------------------

def test_fee_posts_twice_as_transfer(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    cash = {c: m.w.clubs[c].cash_cents for c in m.ids}
    star = one_star(m, poor, 130)
    m.run()
    fee = round(m.w.config["transfers"]["transfer_fee_multiple"]
                * asking_wage_cents(star, m.w.clubs[rich], m.w))
    assert [(e.account, e.cat, e.cents) for e in m.ledger] == [
        (rich, Cat.TRANSFER, -fee), (poor, Cat.TRANSFER, fee)]
    assert m.w.clubs[rich].cash_cents == cash[rich] - fee
    assert m.w.clubs[poor].cash_cents == cash[poor] + fee
    assert all(e.day == P._window_day(m.w) for e in m.ledger)


def test_contract_restarts_at_buyer(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    lo, hi = m.w.config["players"]["contract_years"]
    ends = set()
    for seed in range(30):
        mm = copy.deepcopy(m)
        star = one_star(mm, poor, 130)
        star.contract_end = mm.w.season_year + 3
        mm.run(seed)
        assert star.club_id == rich
        assert star.wage_cents == asking_wage_cents(star, mm.w.clubs[rich], mm.w)
        ends.add(star.contract_end - mm.w.season_year + 1)
    assert ends == set(range(lo, hi + 1))


def test_full_position_releases_lowest(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    fws = sorted((p for p in squad_of(rich, m.w) if p.position == "FW"), key=lambda p: p.player_id)
    fws[3].ability = fws[3].potential = 55        # the lowest FW, not first by id
    star = one_star(m, poor, 130)
    m.run()
    assert fws[3].club_id is None and fws[3].wage_cents == 0
    size = m.w.config["players"]["squad_size"]
    assert len(squad_of(rich, m.w)) == size
    assert len(squad_of(poor, m.w)) == size - 1         # the seller's hole waits for step 5


def test_open_place_is_filled_without_release(mini):
    m = mini([(1, 80), (1, 60)])
    rich, poor = m.ids
    m.set_pos(rich, "FW", 60)
    victim = next(p for p in squad_of(rich, m.w) if p.position == "FW")
    del m.w.players[victim.player_id]
    star = one_star(m, poor, 130)
    m.run()
    size = m.w.config["players"]["squad_size"]
    assert star.club_id == rich and len(squad_of(rich, m.w)) == size
    assert not [p for p in m.w.players.values() if p.club_id is None]


def test_imports_can_move_within_slots(mini):
    m = mini([(3, 80), (3, 60)])
    rich, poor = m.ids
    slots = m.w.config["transfers"]["import_slots"][2]
    m.set_pos(rich, "FW", 40)
    for _ in range(slots):                       # the buyer's slots are full, at MF
        victim = next(p for p in squad_of(rich, m.w) if p.position == "MF" and p.home_grown)
        del m.w.players[victim.player_id]
        m.add(rich, "MF", 50, home=False)
    imp = one_star(m, poor, 80, home=False)
    m.w.config["transfers"]["max_wage_share"] = 1.0
    m.w.config["transfers"]["transfer_budget_share"] = 100.0
    m.budget[rich] = 10_000 * M
    assert imp.player_id not in [pid for pid, _, _ in copy.deepcopy(m).run()]
    # Swapping an import for an import at the same position keeps the count.
    for p in squad_of(rich, m.w):
        if p.position == "FW" and p.home_grown:
            p.ability = p.potential = 45
    lowest = min((p for p in squad_of(rich, m.w) if p.position == "FW"),
                 key=lambda p: (p.ability, p.player_id))
    lowest.home_grown = False
    for p in [p for p in squad_of(rich, m.w) if p.position == "MF" and not p.home_grown][:1]:
        p.home_grown = True
    lowest.ability = lowest.potential = 30
    assert imp.player_id in [pid for pid, _, _ in m.run()]
    assert sum(not p.home_grown for p in squad_of(rich, m.w)) <= slots


# --- in the window --------------------------------------------------------------------------------

def test_window_runs_step_4b_after_drain(base, monkeypatch):
    w = copy.deepcopy(base)
    calls = []
    for name in ("foreign_drain", "domestic_transfers", "_market"):
        real = getattr(P, name)
        monkeypatch.setattr(P, name, lambda *a, _n=name, _r=real: calls.append(_n) or _r(*a))
    P.transfer_window(w, [], np.random.default_rng(1))
    assert calls == ["foreign_drain", "domestic_transfers", "_market"]


def test_real_window_moves_talent_up(base):
    w = copy.deepcopy(base)
    budgets = {c: P.squad_budget_cents(w.clubs[c], w) for lg in w.leagues for c in lg.club_ids}
    moves = domestic_transfers(w, [], np.random.default_rng(2))
    assert moves
    assert all(budgets[b] > budgets[s] for _, s, b in moves)
    cap = w.config["transfers"]["max_buys_per_window"]
    assert max(Counter(b for _, _, b in moves).values()) <= cap
    assert len({pid for pid, _, _ in moves}) == len(moves)


def test_same_seed_same_transfers(base):
    a, b = copy.deepcopy(base), copy.deepcopy(base)
    assert (domestic_transfers(a, [], np.random.default_rng(9))
            == domestic_transfers(b, [], np.random.default_rng(9)))
