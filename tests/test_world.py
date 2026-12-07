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
    assert len(world.clubs) == 120


def test_every_club_in_exactly_one_league(world):
    placed = [cid for lg in world.leagues for cid in lg.club_ids]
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
    assert world.tier4_pool == []
    for c in world.clubs.values():
        assert c.identity is not None
        assert c.standing == 0.0 and c.morale == 0.0 and c.rating == 10.0
        assert c.spend_mult > 0


def test_same_seed_gives_identical_clubs(data_dir, world):
    again = load_world(data_dir, START_YEAR, np.random.default_rng(SEED))
    assert again.clubs == world.clubs
    assert again.leagues == world.leagues


def test_different_seed_changes_spend_mult(data_dir, world):
    other = load_world(data_dir, START_YEAR, np.random.default_rng(SEED + 1))
    assert [c.spend_mult for c in other.clubs.values()] != [
        c.spend_mult for c in world.clubs.values()
    ]


def test_spend_mult_mean_near_one(data_dir):
    sigma = load_world(data_dir, START_YEAR, np.random.default_rng(SEED)).config["world"][
        "spend_mult_sigma"
    ]
    draws = [
        c.spend_mult
        for s in range(40)
        for c in load_world(data_dir, START_YEAR, np.random.default_rng(s)).clubs.values()
    ]
    # 4,800 draws: standard error of the mean is about sigma / sqrt(n) < 0.003.
    assert abs(mean(draws) - 1) < 5 * sigma / len(draws) ** 0.5


# --- market model and cash ------------------------------------------------------

@pytest.mark.parametrize("tier, target", [(1, 25_000), (2, 7_500), (3, 3_000)])
def test_mean_tier_attendance_near_target(world, tier, target):
    att = [base_values(c, world).attendance for c in world.clubs.values() if c.tier == tier]
    assert abs(mean(att) - target) / target < 0.15


def test_base_values_are_int_cents(world):
    for c in world.clubs.values():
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
    for c in world.clubs.values():
        assert type(c.cash_cents) is int
        assert c.cash_cents > 0


def test_expected_media_matches_pool(world):
    m = world.config["media"]
    for tier, n_clubs in ((1, 20), (2, 36), (3, 64)):
        total = expected_media_cents(tier, world.config) * n_clubs
        assert abs(total - m["pool"] * 100 * m["tier_shares"][tier - 1]) <= n_clubs


def test_ticket_yield_ignores_share_and_culture(world):
    pop_ref = world.config["market"]["pop_ref"]
    for c in world.clubs.values():
        t = world.tiers[c.tier]
        expected = round(t.ticket_yield_ref_cents * (c.metro_pop / pop_ref) ** t.ticket_yield_beta)
        assert base_values(c, world).ticket_yield_cents == expected
