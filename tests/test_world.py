"""Module 1: world loader, validation and the market model."""
import copy
from statistics import mean

import numpy as np
import pytest

from pyramid.world import (
    League,
    base_values,
    load_world,
    expected_media_cents,
    tier_reference_revenue_cents,
    validate_world,
)

SEED = 20300701
START_YEAR = 2030


@pytest.fixture(scope="module")
def world(data_dir):
    return load_world(data_dir, START_YEAR, np.random.default_rng(SEED))


def fresh(world):
    return copy.deepcopy(world)


# --- shape -------------------------------------------------------------------

def test_shape_matches_config(world):
    shape = world.config["pyramid"]
    for tier_index, divisions in enumerate(shape["divisions"]):
        tier = tier_index + 1
        leagues = [lg for lg in world.leagues if lg.tier == tier]
        assert sorted(lg.division for lg in leagues) == sorted(divisions)
        assert all(len(lg.club_ids) == shape["league_sizes"][tier_index] for lg in leagues)


def test_shape_is_1x20_2x18_4x16(world):
    sizes = {t: sorted(len(lg.club_ids) for lg in world.leagues if lg.tier == t) for t in (1, 2, 3)}
    assert sizes == {1: [20], 2: [18, 18], 3: [16, 16, 16, 16]}
    pool = world.config["tier4"]["generated_pool_clubs"]
    assert len(world.clubs) == 120 + pool and len(world.tier4_pool) == pool


def test_every_club_in_exactly_one_league(world):
    placed = [cid for lg in world.leagues for cid in lg.club_ids] + world.tier4_pool
    assert sorted(placed) == sorted(world.clubs)
    for lg in world.leagues:
        for cid in lg.club_ids:
            assert (world.clubs[cid].tier, world.clubs[cid].division) == (lg.tier, lg.division)


def test_unique_ids(world):
    assert len({c.club_id for c in world.clubs.values()}) == len(world.clubs)
    assert all(key == c.club_id for key, c in world.clubs.items())


def test_valid_world_passes(world):
    validate_world(world)


def test_league_too_small_raises(world):
    w = fresh(world)
    lg = next(lg for lg in w.leagues if lg.tier == 1)
    removed = lg.club_ids.pop()
    del w.clubs[removed]
    with pytest.raises(ValueError, match="must have 20 clubs"):
        validate_world(w)


def test_club_moved_to_wrong_tier_raises(world):
    w = fresh(world)
    t1 = next(lg for lg in w.leagues if lg.tier == 1)
    east = next(lg for lg in w.leagues if lg.tier == 2 and lg.division == "East")
    cid = t1.club_ids.pop()
    east.club_ids.append(cid)
    with pytest.raises(ValueError, match="Invalid world shape"):
        validate_world(w)


def test_club_in_two_leagues_raises(world):
    w = fresh(world)
    west = next(lg for lg in w.leagues if lg.tier == 2 and lg.division == "West")
    east = next(lg for lg in w.leagues if lg.tier == 2 and lg.division == "East")
    east.club_ids[0] = west.club_ids[0]
    with pytest.raises(ValueError, match="appears in"):
        validate_world(w)


def test_missing_division_raises(world):
    w = fresh(world)
    w.leagues = [lg for lg in w.leagues if not (lg.tier == 3 and lg.division == "West")]
    with pytest.raises(ValueError, match="Tier 3 must have leagues"):
        validate_world(w)


def test_extra_league_raises(world):
    w = fresh(world)
    w.leagues.append(League(tier=2, division="Central", club_ids=[]))
    with pytest.raises(ValueError, match="Tier 2 must have leagues"):
        validate_world(w)


def test_duplicate_id_raises(world):
    w = fresh(world)
    first, second = list(w.clubs)[:2]
    w.clubs[second].club_id = first
    with pytest.raises(ValueError, match="has club_id"):
        validate_world(w)


# --- creation rules -----------------------------------------------------------

def test_creation_defaults(world):
    assert world.season_year == START_YEAR
    assert world.tier4_pool == sorted(c for c, club in world.clubs.items() if club.tier == 4)
    for c in world.clubs.values():
        assert c.identity is not None
        assert c.standing == 0.0 and c.morale == 0.0
        assert c.owner.owner_type in world.config["owners"]["types"]
        assert type(c.owner.wealth_cents) is int and c.owner.wealth_cents > 0
        assert c.owner.chosen_cents is None


def test_same_seed_gives_identical_clubs(data_dir, world):
    again = load_world(data_dir, START_YEAR, np.random.default_rng(SEED))
    assert again.clubs == world.clubs
    assert again.leagues == world.leagues


def test_different_seed_changes_owners(data_dir, world):
    other = load_world(data_dir, START_YEAR, np.random.default_rng(SEED + 1))
    assert [c.owner for c in other.clubs.values()] != [c.owner for c in world.clubs.values()]


def test_owner_draws_match_config(data_dir, tmp_path):
    """Types follow each tier's shares (the pool uses Tier 3's) and wealth is lognormal around
    each type's median. Owners are drawn before the off-screen history, so worlds without
    history test them just as well, in a fraction of the time."""
    import shutil
    from collections import Counter
    quick = tmp_path / "data"
    shutil.copytree(data_dir, quick)
    cfg = (quick / "config.toml").read_text()
    years = load_world(data_dir, START_YEAR, np.random.default_rng(SEED)).config["world"]["history_years"]
    (quick / "config.toml").write_text(cfg.replace(f"history_years = {years}", "history_years = 0", 1))
    worlds = [load_world(quick, START_YEAR, np.random.default_rng(s)) for s in range(40)]
    o = worlds[0].config["owners"]
    counts = {t: Counter() for t in (1, 2, 3)}
    log_wealth = {t: [] for t in o["types"]}
    for w in worlds:
        for c in w.clubs.values():
            counts[min(c.tier, 3)][c.owner.owner_type] += 1
            log_wealth[c.owner.owner_type].append(np.log(c.owner.wealth_cents / 100 / 1e6))
            assert c.owner.patience == o["patience"][o["types"].index(c.owner.owner_type)]
    for tier, shares in zip((1, 2, 3), o["type_shares"]):
        n = sum(counts[tier].values())
        for kind, p in zip(o["types"], shares):
            assert abs(counts[tier][kind] / n - p) < 5 * (p * (1 - p) / n) ** 0.5 + 1e-9
    for kind, median, sd in zip(o["types"], o["wealth_median_musd"], o["wealth_sd_ln"]):
        x = log_wealth[kind]
        assert abs(mean(x) - np.log(median)) < 5 * sd / len(x) ** 0.5
        assert abs(np.std(x) - sd) < 0.15 * sd


# --- market model and cash ------------------------------------------------------

@pytest.mark.parametrize("tier, target", [(1, 25_000), (2, 7_500), (3, 3_000)])
def test_mean_tier_attendance_near_target(world, tier, target):
    att = [base_values(c, world).attendance for c in world.clubs.values() if c.tier == tier]
    assert abs(mean(att) - target) / target < 0.15


def league_clubs(world):
    return [world.clubs[c] for lg in world.leagues for c in lg.club_ids]


def test_base_values_are_int_cents(world):
    for c in league_clubs(world):
        bv = base_values(c, world)
        for v in (bv.attendance, bv.ticket_yield_cents, bv.commercial_cents, bv.other_cents,
                  bv.revenue_cents):
            assert isinstance(v, int) and v > 0
        t = world.tiers[c.tier]
        assert bv.revenue_cents == (
            bv.attendance * t.league_home_games * (bv.ticket_yield_cents + t.per_cap_cents)
            + bv.commercial_cents + bv.other_cents + bv.media_cents
        )


def test_reference_club_hits_tier_references(world):
    for tier, t in world.tiers.items():
        expected = (
            t.attendance_ref * t.league_home_games * (t.ticket_yield_ref_cents + t.per_cap_cents)
            + t.commercial_ref_cents + t.other_ref_cents
            + expected_media_cents(tier, world.config)
        )
        assert tier_reference_revenue_cents(tier, world) == expected


def test_cash_is_int_and_positive(world):
    for c in league_clubs(world):
        assert type(c.cash_cents) is int
        assert c.cash_cents > 0
    assert all(world.clubs[c].cash_cents == 0 for c in world.tier4_pool)


def test_pool_clubs_loaded(world):
    for cid in world.tier4_pool:
        c = world.clubs[cid]
        assert (c.tier, c.division, c.market_share) == (4, "Pool", 0.0)
        assert c.identity is not None and c.attack > 0 and c.defense > 0
        assert c.state in world.state_divisions


def test_expected_media_matches_pool(world):
    m = world.config["media"]
    for tier, n_clubs in ((1, 20), (2, 36), (3, 64)):
        total = expected_media_cents(tier, world.config) * n_clubs
        assert abs(total - m["pool"] * 100 * m["tier_shares"][tier - 1]) <= n_clubs


def test_ticket_yield_ignores_share_and_culture(world):
    pop_ref = world.config["market"]["pop_ref"]
    for c in league_clubs(world):
        t = world.tiers[c.tier]
        expected = round(t.ticket_yield_ref_cents * (c.metro_pop / pop_ref) ** t.ticket_yield_beta)
        assert base_values(c, world).ticket_yield_cents == expected
