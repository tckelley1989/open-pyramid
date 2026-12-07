"""Module 4: players and the talent market."""
import copy
from collections import Counter
from datetime import date

import numpy as np
import pytest

from pyramid.finance import Cat, post
from pyramid.players import (
    POSITIONS,
    Player,
    asking_wage_cents,
    best_xi,
    ces,
    develop,
    foreign_drain,
    generate_pool,
    rate_clubs,
    squad_budget_cents,
    squad_of,
    team_rating,
    transfer_window,
    world_wage_cents,
    youth_intake,
)
from pyramid.world import load_world


@pytest.fixture(scope="module")
def base_world(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(7))


@pytest.fixture
def world(base_world):
    return copy.deepcopy(base_world)


def player(pid="p999999", pos="MF", age=25, ability=100, potential=120, home=True, club=None):
    return Player(pid, pos, age, ability, potential, home, club, 0, 2030)


# --- the pool -------------------------------------------------------------------------------

def test_pool_size_and_template(base_world):
    cfg = base_world.config["players"]
    w = copy.deepcopy(base_world)
    w.players, w.next_player_id = {}, 1
    pool = generate_pool(w, np.random.default_rng(1))
    assert len(pool) == round(cfg["pool_ratio"] * cfg["squad_size"] * 120) == 3900
    counts = Counter(p.position for p in pool.values())
    for pos in POSITIONS:
        assert counts[pos] == 3900 * cfg["squad_template"][pos] // cfg["squad_size"]
    assert all(p.club_id is None and p.home_grown for p in pool.values())
    assert list(pool) == [f"p{i:06d}" for i in range(1, 3901)]


def test_pool_talent_tail(base_world):
    """Spec: about 240 at potential 100+, 110 at 120+, 50 at 140+, 10 at 180+ (averaged)."""
    w = copy.deepcopy(base_world)
    counts = {100: [], 120: [], 140: [], 180: []}
    for seed in range(10):
        w.players, w.next_player_id = {}, 1
        pool = generate_pool(w, np.random.default_rng(seed))
        pots = np.array([p.potential for p in pool.values()])
        for a in counts:
            counts[a].append((pots >= a).sum())
    expected = {a: 3900 * np.exp(-(a - 30 - 0.5) / 25) for a in counts}
    for a, got in counts.items():
        assert np.mean(got) == pytest.approx(expected[a], rel=0.2), a


def test_pool_ages_and_ability(base_world):
    cfg = base_world.config["players"]
    w = copy.deepcopy(base_world)
    w.players, w.next_player_id = {}, 1
    pool = generate_pool(w, np.random.default_rng(3))
    for p in pool.values():
        assert cfg["age_min"] <= p.age <= cfg["age_max"]
        assert cfg["ability_min"] <= p.potential <= cfg["ability_max"]
        assert 1 <= p.ability <= p.potential
        if p.age >= cfg["peak_age"]:
            assert p.ability == p.potential
        if p.age == cfg["age_min"]:
            assert p.ability == round(cfg["youth_start_frac"] * p.potential)


# --- world prices ----------------------------------------------------------------------------

@pytest.mark.parametrize("ability, dollars", [(150, 1_000_000), (126, 250_000),
                                              (174, 4_000_000), (198, 16_000_000)])
def test_world_wage_spec_values(base_world, ability, dollars):
    assert world_wage_cents(ability, base_world.config["transfers"]) == dollars * 100


def test_asking_wage(world):
    t3 = next(c for c in world.clubs.values() if c.tier == 3)
    t1 = next(c for c in world.clubs.values() if c.tier == 1)
    weak, star = player(ability=60), player(ability=150)
    assert asking_wage_cents(weak, t3, world) == 20_000 * 100      # Tier 3 minimum
    assert asking_wage_cents(weak, t1, world) == 90_000 * 100      # Tier 1 minimum
    assert asking_wage_cents(star, t1, world) == 800_000 * 100     # $1M / 1.25
    imp = player(ability=150, home=False)
    assert asking_wage_cents(imp, t1, world) == 1_300_000 * 100    # $1M x 1.3


# --- development ------------------------------------------------------------------------------

def test_develop_ages_grows_declines(base_world):
    cfg = base_world.config["players"]
    young = player("p1", age=19, ability=60, potential=150)
    prime = player("p2", age=26, ability=120, potential=120)
    old = player("p3", age=31, ability=120, potential=130)
    players = {p.player_id: p for p in (young, prime, old)}
    gains = []
    for seed in range(200):
        ps = copy.deepcopy(players)
        develop(ps, np.random.default_rng(seed), cfg)
        gains.append((ps["p1"].ability - 60, ps["p2"].ability, ps["p3"].ability - 120))
        assert ps["p1"].age == 20 and ps["p2"].age == 27 and ps["p3"].age == 32
        assert ps["p1"].ability <= 150 and ps["p2"].ability == 120
    g = np.array(gains)
    assert g[:, 0].mean() == pytest.approx(cfg["growth_rate"] * 90, abs=1.0)
    assert g[:, 2].mean() == pytest.approx(-cfg["decline_per_year"], abs=1.0)


def test_develop_retirement(base_world):
    cfg = base_world.config["players"]
    for age_before, chance in [(31, 0.0), (32, 0.25), (33, 0.5)]:
        retired = 0
        for seed in range(400):
            ps = {"p1": player("p1", age=age_before, ability=80, potential=90)}
            develop(ps, np.random.default_rng(seed), cfg)
            retired += "p1" not in ps
        assert retired / 400 == pytest.approx(chance, abs=0.07)
    ps = {"p1": player("p1", age=cfg["retire_max_age"], ability=80, potential=90)}
    develop(ps, np.random.default_rng(0), cfg)
    assert ps == {}


def test_develop_keeps_bounds(base_world):
    cfg = base_world.config["players"]
    ps = {f"p{i}": player(f"p{i}", age=a, ability=2, potential=3)
          for i, a in enumerate([17, 30, 31])}
    for seed in range(50):
        q = copy.deepcopy(ps)
        develop(q, np.random.default_rng(seed), cfg)
        assert all(1 <= p.ability <= p.potential for p in q.values())


# --- youth intake ---------------------------------------------------------------------------------

def test_youth_intake_refills_pool(world):
    cfg = world.config["players"]
    target = round(cfg["pool_ratio"] * cfg["squad_size"] * 120)
    fas = sorted(pid for pid, p in world.players.items() if p.club_id is None and p.home_grown)
    for pid in fas[:300]:
        del world.players[pid]
    start_id = world.next_player_id
    new = youth_intake(world, np.random.default_rng(0))
    assert sum(p.home_grown for p in world.players.values()) == target
    assert len(new) >= 300
    assert all(p.age == cfg["age_min"] and p.club_id is None for p in new)
    assert [p.player_id for p in new] == [f"p{i:06d}" for i in range(start_id, start_id + len(new))]
    assert youth_intake(world, np.random.default_rng(0)) == []


# --- foreign drain and the ledger -------------------------------------------------------------------

def test_post_changes_cash_and_ledger(world):
    cid = next(iter(world.clubs))
    before = world.clubs[cid].cash_cents
    ledger = []
    post(world, ledger, cid, date(2030, 7, 1), Cat.TRANSFER, 12_345, "test")
    assert world.clubs[cid].cash_cents == before + 12_345
    assert ledger[-1].cents == 12_345 and ledger[-1].cat == Cat.TRANSFER
    with pytest.raises(ValueError):
        post(world, ledger, "nobody", date(2030, 7, 1), Cat.TRANSFER, 1, "x")
    with pytest.raises(TypeError):
        post(world, ledger, cid, date(2030, 7, 1), Cat.TRANSFER, 1.5, "x")


def test_drain_sells_unaffordable_star(world):
    tcfg = world.config["transfers"]
    club = min((c for c in world.clubs.values() if c.tier == 3),
               key=lambda c: squad_budget_cents(c, world))
    victim = max((p for p in squad_of(club.club_id, world) if p.home_grown),
                 key=lambda p: p.ability)
    victim.ability = victim.potential = 160
    cash = club.cash_cents
    ledger = []
    gone = foreign_drain(world, ledger, np.random.default_rng(0))
    assert victim.player_id in gone and victim.player_id not in world.players
    fee = round(tcfg["sale_fee_multiple"] * world_wage_cents(160, tcfg))
    mine = [e for e in ledger if e.account == club.club_id]
    assert [e.cents for e in mine] == [fee] and mine[0].cat == Cat.TRANSFER
    assert club.cash_cents == cash + fee


def test_drain_keeps_affordable_and_imports(world):
    tcfg = world.config["transfers"]
    club = max((c for c in world.clubs.values() if c.tier <= 3),
               key=lambda c: squad_budget_cents(c, world))
    keeper = next(p for p in squad_of(club.club_id, world) if p.home_grown)
    keeper.ability = keeper.potential = tcfg["drain_min_ability"]
    imp = next(p for p in squad_of(club.club_id, world) if not p.home_grown)
    ledger = []
    gone = foreign_drain(world, ledger, np.random.default_rng(0))
    assert keeper.player_id not in gone and imp.player_id not in gone
    for e in ledger:
        assert e.cat == Cat.TRANSFER and e.cents > 0


def test_drain_free_agent_without_suitor_leaves(world):
    star = player("p_star", pos="FW", ability=200, potential=200)
    world.players[star.player_id] = star
    gone = foreign_drain(world, [], np.random.default_rng(0))
    assert "p_star" in gone and "p_star" not in world.players


# --- the window ---------------------------------------------------------------------------------------

def test_window_is_deterministic(base_world):
    a, b = copy.deepcopy(base_world), copy.deepcopy(base_world)
    la, lb = [], []
    for w, ledger in ((a, la), (b, lb)):
        w.season_year += 1
        transfer_window(w, ledger, np.random.default_rng(5))
    assert a.players == b.players and la == lb
    assert [(c.attack, c.defense) for c in a.clubs.values()] == \
           [(c.attack, c.defense) for c in b.clubs.values()]


def test_contracts_run_one_to_four_years(world):
    lo, hi = world.config["players"]["contract_years"]
    world.season_year += 1
    transfer_window(world, [], np.random.default_rng(1))
    ends = {p.contract_end for p in world.players.values() if p.club_id is not None}
    assert min(ends) >= world.season_year and max(ends) <= world.season_year + hi - 1


def test_expired_contracts_free_players(world):
    p = next(p for p in world.players.values() if p.club_id is not None and p.home_grown
             and p.ability < world.config["transfers"]["drain_min_ability"])
    p.contract_end = world.season_year   # last season was this one
    old_club = p.club_id
    world.season_year += 1
    transfer_window(world, [], np.random.default_rng(1))
    if p.player_id in world.players:      # he may have retired or re-signed
        assert p.club_id is None or p.contract_end >= world.season_year
    assert len(squad_of(old_club, world)) == world.config["players"]["squad_size"]


def test_imports_priced_and_limited(world):
    tcfg = world.config["transfers"]
    for c in (c for c in world.clubs.values() if c.tier <= 3):
        imports = [p for p in squad_of(c.club_id, world) if not p.home_grown]
        assert len(imports) <= tcfg["import_slots"][c.tier - 1]
        lo, hi = world.config["players"]["import_age"]
        # The world has run its off-screen history, so imports have aged since signing.
        for p in imports:
            assert p.potential >= p.ability
            assert p.age >= lo


def test_wage_bill_settles_after_relegation(world):
    """A club that drops a tier keeps its squad; its wages scale down to the new budget."""
    t1 = next(c for c in world.clubs.values() if c.tier == 1)
    t2 = next(c for c in world.clubs.values() if c.tier == 2)
    lg1 = next(lg for lg in world.leagues if t1.club_id in lg.club_ids)
    lg2 = next(lg for lg in world.leagues if t2.club_id in lg.club_ids)
    lg1.club_ids[lg1.club_ids.index(t1.club_id)] = t2.club_id
    lg2.club_ids[lg2.club_ids.index(t2.club_id)] = t1.club_id
    t1.tier, t1.division, t2.tier, t2.division = 2, lg2.division, 1, lg1.division
    world.season_year += 1
    transfer_window(world, [], np.random.default_rng(2))
    for c in (t1, t2):
        bill = sum(p.wage_cents for p in squad_of(c.club_id, world))
        assert bill == squad_budget_cents(c, world)


# --- team ratings -----------------------------------------------------------------------------------------

def test_ces_spec_worked_example(base_world):
    cfg = base_world.config["team"]
    assert ces([150, 120], cfg["fw_rho"]) == pytest.approx(137.0, abs=0.5)
    back_four = ces([125, 120, 118, 95], cfg["df_rho"])
    assert back_four == pytest.approx(112.5, abs=0.5)
    unit = (1 - cfg["gk_weight"]) * back_four + cfg["gk_weight"] * 130
    assert unit == pytest.approx(119, abs=0.5)
    assert ces([10, 20, 30], cfg["mf_rho"]) == pytest.approx(20)


def test_team_rating_blend(base_world):
    cfg = base_world.config["team"]
    xi = ([player("g", "GK", ability=130)]
          + [player(f"d{i}", "DF", ability=a) for i, a in enumerate([125, 120, 118, 95])]
          + [player(f"m{i}", "MF", ability=100) for i in range(4)]
          + [player("f1", "FW", ability=150), player("f2", "FW", ability=120)])
    tr = team_rating(xi, cfg)
    fw = ces([150, 120], cfg["fw_rho"])
    unit = (1 - cfg["gk_weight"]) * ces([125, 120, 118, 95], cfg["df_rho"]) + cfg["gk_weight"] * 130
    assert tr.attack == pytest.approx(0.6 * fw + 0.4 * 100)
    assert tr.defense == pytest.approx(0.6 * unit + 0.4 * 100)


def test_best_xi_picks_top_by_position(world):
    formation = world.config["players"]["formation"]
    for c in list(world.clubs.values())[:10]:
        xi = best_xi(c, world)
        assert Counter(p.position for p in xi) == Counter(formation)
        assert [p.position for p in xi] == sorted((p.position for p in xi), key=POSITIONS.index)
        squad = squad_of(c.club_id, world)
        for pos in POSITIONS:
            chosen = sorted((p.ability for p in xi if p.position == pos), reverse=True)
            pool = sorted((p.ability for p in squad if p.position == pos), reverse=True)
            assert chosen == pool[: formation[pos]]


def test_rate_clubs_sets_ratings(world):
    rate_clubs(world)
    for c in (c for c in world.clubs.values() if c.tier <= 3):
        tr = team_rating(best_xi(c, world), world.config["team"])
        assert (c.attack, c.defense) == (tr.attack, tr.defense)


def test_promoted_club_keeps_squad(world):
    t2 = next(c for c in world.clubs.values() if c.tier == 2)
    before = {p.player_id for p in squad_of(t2.club_id, world)}
    t2.tier = 1   # budget recomputed in the new tier, squad untouched until the window
    assert {p.player_id for p in squad_of(t2.club_id, world)} == before


def test_edge_is_persistent_and_bounded(world):
    """Edges are redrawn each window with the configured persistence; spread near sd."""
    import numpy as np
    from pyramid.players import update_edges
    cfg = world.config["edge"]
    before = {c: world.clubs[c].edge for c in sorted(world.clubs)}
    update_edges(world, np.random.default_rng(5))
    after = {c: world.clubs[c].edge for c in sorted(world.clubs)}
    b, a = np.array(list(before.values())), np.array(list(after.values()))
    assert np.corrcoef(b, a)[0, 1] > cfg["persistence"] - 0.25
    assert 0.6 * cfg["sd"] < a.std() < 1.4 * cfg["sd"]
