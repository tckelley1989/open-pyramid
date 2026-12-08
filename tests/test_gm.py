"""BM.3b: general managers, the budget plan, prices with star bias, overspending (Ruling 6)."""
import copy

import numpy as np
import pytest

from conftest import _real_load_world
from pyramid import players as P
from pyramid.players import best_xi, squad_budget_cents, squad_of, team_rating, transfer_window
from pyramid.sim import run_season
from pyramid.staff import GeneralManager, band, phi, price_multiplier, scout_sd, star_bias
from pyramid.world import League, load_world


@pytest.fixture(scope="module")
def base(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(17))


# --- the general manager -----------------------------------------------------------------------

def test_star_bias(base):
    cfg = base.config
    assert star_bias(1.0, True, cfg) == 0.0                     # a perfect GM pays no premium
    assert star_bias(0.0, True, cfg) == pytest.approx(cfg["gm"]["star_bias_max"])
    assert star_bias(0.3, False, cfg) == 0.0                    # only would-be starters
    assert price_multiplier(1.0, True, cfg) == pytest.approx(1 + cfg["gm"]["overbid"])
    assert scout_sd(1.0, cfg) == pytest.approx(0.5 * cfg["transfers"]["scout_sd"])
    assert scout_sd(0.0, cfg) == pytest.approx(1.5 * cfg["transfers"]["scout_sd"])


def test_every_club_has_a_general_manager(base):
    for c in base.clubs.values():
        assert c.gm is not None and c.gm.s == pytest.approx(phi(c.gm.skill))
        assert band(c.gm.s, base.config) in base.config["gm"]["band_names"]
    assert band(0.1, base.config) == "poor" and band(0.5, base.config) == "average"
    assert band(0.9, base.config) == "good" and band(0.99, base.config) == "elite"


def test_same_seed_same_general_managers_and_signings(data_dir, tmp_path):
    import shutil
    quick = tmp_path / "data"
    shutil.copytree(data_dir, quick)
    cfg = (quick / "config.toml").read_text()
    (quick / "config.toml").write_text(cfg.replace("history_years = 20", "history_years = 2", 1))
    a = _real_load_world(quick, 2030, np.random.default_rng(4))
    b = _real_load_world(quick, 2030, np.random.default_rng(4))
    c = _real_load_world(quick, 2030, np.random.default_rng(5))
    gms = lambda w: [(cid, x.gm) for cid, x in sorted(w.clubs.items())]
    assert gms(a) == gms(b) and gms(a) != gms(c)
    assert a.last_window["moves"] == b.last_window["moves"]
    assert sorted((p.player_id, p.club_id, p.wage_cents) for p in a.players.values()) == \
        sorted((p.player_id, p.club_id, p.wage_cents) for p in b.players.values())


# --- limits ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def windows(base):
    """Three seasons from the module world: (club and contract of every player at the season's
    start, world after the window)."""
    w = copy.deepcopy(base)
    rng = np.random.default_rng(18)
    out = []
    for _ in range(3):
        start = {pid: (p.club_id, p.contract_end) for pid, p in w.players.items()}
        run_season(w, [], rng)
        out.append((start, copy.deepcopy(w)))
    return out


def over_limit(start, w, cid, tol):
    """The wage bill above budget x (1 + tol), beyond what carried-over wages and minimum-wage
    fills explain (0 when the club is within its limit)."""
    club = w.clubs[cid]
    squad = squad_of(cid, w)
    bill = sum(p.wage_cents for p in squad)
    floor = w.config["transfers"]["min_wage_usd"][club.tier - 1] * 100
    kept = [p for p in squad if start.get(p.player_id) == (cid, p.contract_end)]
    new = len(squad) - len(kept)
    allowed = max(squad_budget_cents(club, w) * (1 + tol), floor * len(squad),
                  sum(p.wage_cents for p in kept) + floor * new)
    return max(0, bill - allowed)


def test_no_club_commits_past_its_hard_limit(windows):
    tolerances = windows[0][1].config["gm"]["overspend_tol"]
    over_budget = 0
    for start, w in windows:
        for lg in w.leagues:
            for cid in lg.club_ids:
                club = w.clubs[cid]
                assert over_limit(start, w, cid, tolerances[club.owner.owner_type]) <= 1, cid
                over_budget += over_limit(start, w, cid, 0.0) > 1
    assert over_budget > 0          # some clubs do use their tolerance


def test_fan_owned_never_past_budget(windows):
    fan = 0
    for start, w in windows:
        for lg in w.leagues:
            for cid in lg.club_ids:
                if w.clubs[cid].owner.owner_type == "fan_owned":
                    fan += 1
                    assert over_limit(start, w, cid, 0.0) <= 1, cid
    assert fan


# --- a controlled two-club case -------------------------------------------------------------------

def two_club_market(base, monkeypatch, s_a, s_b, seed):
    """Two identical rich Tier 1 clubs with empty squads bid against each other for the free
    agents; only their general managers differ. Returns both team ratings (attack + defense)."""
    w = copy.deepcopy(base)
    a, b = sorted(cid for cid, c in w.clubs.items() if c.tier == 1)[:2]
    for cid in (a, b):
        club = w.clubs[cid]
        club.metro, club.metro_pop = w.clubs[a].metro, w.clubs[a].metro_pop
        club.lat, club.lon = w.clubs[a].lat, w.clubs[a].lon
        club.owner = copy.deepcopy(w.clubs[a].owner)
        for p in squad_of(cid, w):
            p.club_id, p.wage_cents = None, 0
    w.clubs[a].gm, w.clubs[b].gm = GeneralManager(0.0, s_a), GeneralManager(0.0, s_b)
    w.leagues = [League(1, "A", [a]), League(1, "B", [b])]
    budget = 60_000_000_00
    monkeypatch.setattr(P, "squad_budget_cents", lambda club, world: budget)
    P._market(w, [], np.random.default_rng(seed))
    rate = lambda cid: sum(vars(team_rating(best_xi(w.clubs[cid], w), w.config["team"])).values())
    assert len(squad_of(a, w)) == len(squad_of(b, w)) == w.config["players"]["squad_size"]
    return rate(a), rate(b)


def test_poor_general_manager_rates_below_a_good_one(base, monkeypatch):
    """Over four seeds and both club orders, the club with the poor general manager (s = 0.02)
    rates below the one with the good general manager (s = 0.98) on average and in most runs.
    Single runs can flip: the poor general manager's scouting error is large, and a draw can
    happen to land well."""
    poor, good = [], []
    for seed in (1, 2, 3, 4):
        p1, g1 = two_club_market(base, monkeypatch, 0.02, 0.98, seed)
        g2, p2 = two_club_market(base, monkeypatch, 0.98, 0.02, seed)
        poor += [p1, p2]
        good += [g1, g2]
    assert np.mean(good) - np.mean(poor) > 3                # ability points of attack + defense
    assert sum(g > p for g, p in zip(good, poor)) >= 6       # of 8
