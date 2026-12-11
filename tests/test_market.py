"""BM.3: the deferred-acceptance market, abroad offers and locked wages."""
import copy
import math

import numpy as np
import pytest

from pyramid.finance import Cat
from pyramid.players import (
    Player,
    Preferences,
    _contract_years,
    _metro_coords,
    abroad_eligible,
    abroad_utility,
    asking_wage_cents,
    home_score,
    market_score,
    role_time,
    REASONS,
    squad_budget_cents,
    squad_of,
    squad_roles,
    top_reason,
    transfer_window,
    utility,
    world_wage_cents,
)
from pyramid.world import load_world


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(13))


def window(world, seed=1):
    w = copy.deepcopy(world)
    w.season_year += 1
    ledger = []
    before = {pid: (p.club_id, p.wage_cents, p.contract_end) for pid, p in w.players.items()}
    transfer_window(w, ledger, np.random.default_rng(seed))
    return w, ledger, before


# --- scores ---------------------------------------------------------------------------------------

def test_market_score(base):
    m = base.config["market"]
    for c in base.clubs.values():
        if c.tier in base.tiers:
            assert market_score(c, base) == pytest.approx(
                math.log(c.metro_pop / m["metro_ref"]) / m["metro_scale"] + m["tier_bonus"][c.tier - 1])


def test_home_score(base):
    coords = _metro_coords(base)
    club = next(c for c in base.clubs.values() if c.tier == 1)
    local = Player("x", "MF", 25, 100, 100, True, None, 0, 2030, home_metro=club.metro)
    far = next(m for m in coords if abs(coords[m][1] - club.lon) > 30)
    away = Player("y", "MF", 25, 100, 100, True, None, 0, 2030, home_metro=far)
    imp = Player("z", "MF", 25, 100, 100, False, None, 0, 2030)
    first = min(cid for cid, c in base.clubs.items() if c.metro == club.metro)
    assert home_score(local, base.clubs[first], base, coords) == pytest.approx(1.0)
    assert home_score(away, club, base, coords) < 0.01
    assert home_score(imp, club, base, coords) == base.config["market"]["import_home"]


def test_role_time(base):
    t, f = base.config["market"]["time_by_role"], base.config["players"]["formation"]
    assert role_time(f["DF"], "DF", base) == t["starter"]
    assert role_time(f["DF"] + 1, "DF", base) == t["rotation"]
    assert role_time(f["DF"] + 2, "DF", base) == t["bench"]
    assert role_time(1, "GK", base) == t["starter"] and role_time(2, "GK", base) == t["rotation"]


def test_utility_formula():
    p = Player("x", "MF", 25, 100, 100, True, None, 0, 2030,
               pref=Preferences(0.4, 0.3, 0.2, 0.1))
    assert utility(p, 200, 100, 1.0, 0.5, 0.25) == pytest.approx(
        0.4 * math.log(2) + 0.3 * 1.0 + 0.2 * 0.5 + 0.1 * 0.25)


def test_abroad_offer(base):
    tcfg, m = base.config["transfers"], base.config["market"]
    p = Player("x", "FW", 25, 150, 150, True, None, 0, 2030, pref=Preferences(0.4, 0.3, 0.2, 0.1))
    assert abroad_eligible(p, base)
    assert abroad_utility(p, base) == pytest.approx(
        0.4 * math.log(tcfg["home_preference"]) + 0.3 * m["abroad_time"] + 0.2 * m["abroad_market"])
    assert not abroad_eligible(Player("y", "FW", 25, 109, 150, True, None, 0, 2030), base)
    assert not abroad_eligible(Player("z", "FW", 25, 150, 150, False, None, 0, 2030), base)


def test_contract_years_by_age(base):
    pcfg, bands = base.config["players"], base.config["market"]["contract_years_by_age"]
    rng = np.random.default_rng(0)
    for age, band in ((pcfg["peak_age"], bands[0]), (pcfg["peak_age"] + 1, bands[1]),
                      (pcfg["decline_age"], bands[1]), (pcfg["decline_age"] + 1, bands[2])):
        seen = {_contract_years(age, rng, base) for _ in range(200)}
        assert seen == set(range(band[0], band[1] + 1)), age


# --- the window -----------------------------------------------------------------------------------

def test_contracted_star_leaves_abroad_with_fee(base):
    w = copy.deepcopy(base)
    club = next(c for c in w.clubs.values() if c.tier == 3)
    star = max((p for p in squad_of(club.club_id, w) if p.home_grown), key=lambda p: p.ability)
    star.ability = star.potential = 195            # his world offer dwarfs a Tier 3 wage
    star.age = 25                                   # far from retirement
    star.contract_end = w.season_year + 3
    cash = club.cash_cents
    w2, ledger, _ = window(w)
    assert star.player_id not in w2.players
    tcfg = w.config["transfers"]
    fee = [e for e in ledger if e.account == club.club_id and "sold abroad" in e.memo]
    assert len(fee) == 1 and fee[0].cat == Cat.TRANSFER
    sold_at = int(fee[0].memo.rsplit("ability ", 1)[1].rstrip(")"))   # after this July's development
    assert abs(sold_at - 195) <= 10
    assert fee[0].cents == round(tcfg["sale_fee_multiple"] * world_wage_cents(sold_at, tcfg))
    (line,) = [x for x in w2.last_window["detail"] if x["player_id"] == star.player_id]
    assert (line["kind"], line["from"], line["to"], line["fee_cents"]) == \
        ("abroad", club.club_id, None, fee[0].cents)
    assert line["reason"] in REASONS
    assert w2.clubs[club.club_id].cash_cents == cash + sum(
        e.cents for e in ledger if e.account == club.club_id)    # fees in and out, buyouts


def test_contracted_players_move_only_by_sale(base):
    w2, ledger, before = window(base)
    sold = {e.memo.split("(")[1].split(")")[0] for e in ledger if "sold to" in e.memo}
    released = {e.memo.split("(")[1].split(")")[0] for e in ledger if "released" in e.memo}
    moved = 0
    for pid, p in w2.players.items():
        if pid in before and before[pid][0] is not None and before[pid][2] >= w2.season_year:
            if p.club_id != before[pid][0]:
                assert pid in sold or pid in released, pid
                moved += 1
    assert moved


def test_signings_on_the_raise_grid_and_capped(base):
    """Every wage signed in the window is the player's reference wage x (1 + raise_step)^k
    and, unless it is a minimum-wage fill, within max_wage_share x the club's budget."""
    w2, _, before = window(base)
    m, tcfg = w2.config["market"], w2.config["transfers"]
    moves = w2.last_window["moves"]
    assert moves
    for pid, cid in moves:
        p, club = w2.players[pid], w2.clubs[cid]
        ref = asking_wage_cents(p, club, w2)
        k = math.log(p.wage_cents / ref) / math.log(1 + m["raise_step"])
        assert k > -1e-6 and abs(k - round(k)) < 1e-3, (pid, p.wage_cents, ref)
        floor = tcfg["min_wage_usd"][club.tier - 1] * 100
        assert p.wage_cents <= max(tcfg["max_wage_share"] * squad_budget_cents(club, w2), floor) + 1


def test_money_buys_players(base):
    """Richer clubs sign better players: the market's average signing ability rises with
    the buyer's budget (Spearman over clubs that signed anyone)."""
    w2, _, _ = window(base)
    by_club = {}
    for pid, cid in w2.last_window["moves"]:
        by_club.setdefault(cid, []).append(w2.players[pid].ability)
    clubs = sorted(by_club)
    budgets = [squad_budget_cents(w2.clubs[c], w2) for c in clubs]
    ability = [np.mean(by_club[c]) for c in clubs]
    ra, rb = np.argsort(np.argsort(budgets)), np.argsort(np.argsort(ability))
    assert np.corrcoef(ra, rb)[0, 1] > 0.5


def test_unsigned_imports_leave(base):
    w2, _, before = window(base)
    new = [p for pid, p in w2.players.items() if pid not in before and not p.home_grown]
    assert new and all(p.club_id is not None for p in new)
    slots = w2.config["transfers"]["import_slots"]
    for lg in w2.leagues:
        for cid in lg.club_ids:
            assert sum(not p.home_grown for p in squad_of(cid, w2)) <= slots[lg.tier - 1]


def test_every_club_ends_full(base):
    w2, _, _ = window(base)
    size = w2.config["players"]["squad_size"]
    assert all(len(squad_of(cid, w2)) == size for lg in w2.leagues for cid in lg.club_ids)
    report = w2.last_window
    assert report["signed"] > report["fills"]             # most places fill through offers


def test_window_report(base):
    w2, _, _ = window(base)
    r = w2.last_window
    assert set(r) >= {"rounds", "signed", "fills", "abroad_contracted", "abroad_free", "moves"}
    assert r["signed"] + r["fills"] == len(r["moves"])


# --- the Window screen's lines (BM.6a) ----------------------------------------------------------

def test_window_detail_matches_the_report(base):
    """One line per move, consistent with the report and the ledger: every signing and fill,
    every sale at its fee, every release at its buyout, every departure abroad."""
    w2, ledger, before = window(base)
    r, lines = w2.last_window, w2.last_window["detail"]
    kinds = [x["kind"] for x in lines]
    assert set(kinds) <= {"signing", "sale", "fill", "release", "abroad"}
    assert kinds.count("fill") == r["fills"]
    assert kinds.count("signing") + kinds.count("sale") == r["signed"]
    assert kinds.count("abroad") == r["abroad_contracted"] + r["abroad_free"]
    assert sorted((x["player_id"], x["to"]) for x in lines
                  if x["kind"] in ("signing", "sale", "fill")) == sorted(r["moves"])
    assert sorted((x["player_id"], x["from"], x["to"], x["fee_cents"]) for x in lines
                  if x["kind"] == "sale") == sorted(r["sales"])
    released = [x for x in lines if x["kind"] == "release"]
    assert [x["player_id"] for x in released] == r["released"]
    for x in released:
        assert x["from"] == before[x["player_id"]][0] and x["wage_cents"] == before[x["player_id"]][1]
        (buyout,) = [e.cents for e in ledger if e.memo.endswith(f"({x['player_id']}) released")] or [0]
        assert x["fee_cents"] == -buyout and x["reason"] == ""
    for x in lines:
        if x["kind"] in ("signing", "sale", "fill"):
            assert x["wage_cents"] == w2.players[x["player_id"]].wage_cents
        if x["kind"] != "release":
            assert x["reason"] in REASONS


def test_window_detail_changes_nothing(base):
    """The lines are a record: a window's results are the same with or without reading them."""
    a, _, _ = window(base)
    b, _, _ = window(base)
    assert a.last_window["moves"] == b.last_window["moves"]
    assert a.last_window["detail"] == b.last_window["detail"]


def test_top_reason():
    assert top_reason([0.1, 0.5, 0.2, 0.0]) == "playing time"
    assert top_reason([0.3, 0.3, -1.0, 0.0]) == "money"          # ties: the first
    assert top_reason([-0.2, -0.1, -0.3, -0.4]) == "playing time"


def test_squad_roles(base):
    cid = next(c for c, club in base.clubs.items() if club.tier == 1)
    squad = squad_of(cid, base)
    roles = squad_roles(squad, base)
    formation = base.config["players"]["formation"]
    for pos, n in formation.items():
        at_pos = sorted((p for p in squad if p.position == pos), key=lambda p: (-p.ability, p.player_id))
        assert [roles[p.player_id] for p in at_pos[:n]] == ["starter"] * n
        assert all(roles[p.player_id] == "rotation" for p in at_pos[n:n + 1])
        assert all(roles[p.player_id] == "bench" for p in at_pos[n + 1:])
