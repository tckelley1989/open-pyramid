"""Module 4: placeholder ratings."""
import math
from statistics import median

import numpy as np
import pytest

from pyramid.ratings import rate_clubs, rating_from_cost, squad_cost_cents
from pyramid.world import base_values, load_world


@pytest.fixture
def world(data_dir):
    w = load_world(data_dir, 2030, np.random.default_rng(42))
    rate_clubs(w)
    return w


@pytest.fixture
def cfg(world):
    return world.config["ratings"]


def test_squad_cost_formula(world):
    for c in world.clubs.values():
        t = world.tiers[c.tier]
        expected = round(base_values(c, world).revenue_cents * t.squad_pct * c.spend_mult)
        cost = squad_cost_cents(c, world)
        assert cost == expected and type(cost) is int and cost > 0


def test_spec_worked_example(cfg):
    assert rating_from_cost(200, 100, cfg) == pytest.approx(12.77, abs=0.01)
    assert rating_from_cost(50, 100, cfg) == pytest.approx(7.23, abs=0.01)
    assert rating_from_cost(100, 100, cfg) == cfg["base"]


def test_clamped_to_floor_and_cap(cfg):
    assert rating_from_cost(1, 10**9, cfg) == cfg["floor"]
    assert rating_from_cost(10**9, 1, cfg) == cfg["cap"]


def test_rating_matches_formula_against_tier_median(world, cfg):
    for tier in world.tiers:
        clubs = [c for c in world.clubs.values() if c.tier == tier]
        med = median(squad_cost_cents(c, world) for c in clubs)
        for c in clubs:
            raw = cfg["base"] + cfg["slope"] * math.log(squad_cost_cents(c, world) / med)
            assert c.rating == pytest.approx(min(max(raw, cfg["floor"]), cfg["cap"]))


def test_half_of_each_tier_on_each_side_of_base(world, cfg):
    for tier in world.tiers:
        ratings = [c.rating for c in world.clubs.values() if c.tier == tier]
        above = sum(r > cfg["base"] for r in ratings)
        below = sum(r < cfg["base"] for r in ratings)
        assert above == below == len(ratings) // 2


def test_bigger_spender_rates_higher(world):
    for tier in world.tiers:
        clubs = sorted((c for c in world.clubs.values() if c.tier == tier),
                       key=lambda c: squad_cost_cents(c, world))
        ratings = [c.rating for c in clubs]
        assert ratings == sorted(ratings)


def test_rate_clubs_is_deterministic(data_dir, world):
    again = load_world(data_dir, 2030, np.random.default_rng(42))
    rate_clubs(again)
    assert [c.rating for c in again.clubs.values()] == [c.rating for c in world.clubs.values()]


def swap(world, up, down):
    """Exchange two clubs between their leagues, as module 7 will."""
    up_lg = next(lg for lg in world.leagues if up.club_id in lg.club_ids)
    down_lg = next(lg for lg in world.leagues if down.club_id in lg.club_ids)
    up_lg.club_ids[up_lg.club_ids.index(up.club_id)] = down.club_id
    down_lg.club_ids[down_lg.club_ids.index(down.club_id)] = up.club_id
    up.tier, up.division, down.tier, down.division = (
        down_lg.tier, down_lg.division, up_lg.tier, up_lg.division)


def test_promoted_club_rerated_with_new_tier_revenue(world):
    """A typical Tier 2 club promoted to Tier 1 uses its Tier 1 base revenue and starts low."""
    t2 = sorted((c for c in world.clubs.values() if c.tier == 2), key=lambda c: c.rating)
    up = t2[len(t2) // 2]
    down = min((c for c in world.clubs.values() if c.tier == 1), key=lambda c: c.rating)
    rating_before = up.rating
    swap(world, up, down)
    rate_clubs(world)
    assert up.tier == 1 and down.tier == 2
    t1 = world.tiers[1]
    assert squad_cost_cents(up, world) == round(
        base_values(up, world).revenue_cents * t1.squad_pct * up.spend_mult)
    assert up.rating < rating_before
    assert up.rating < world.config["ratings"]["base"]
    assert down.rating > min(c.rating for c in world.clubs.values() if c.tier == 2)


def test_promoted_clubs_usually_start_low(data_dir):
    """Spec: a promoted club starts near the bottom of its new tier (big markets excepted)."""
    below_median = []
    for seed in range(10):
        w = load_world(data_dir, 2030, np.random.default_rng(seed))
        rate_clubs(w)
        cfg = w.config["ratings"]
        t1_median = median(squad_cost_cents(c, w) for c in w.clubs.values() if c.tier == 1)
        for c in [c for c in w.clubs.values() if c.tier == 2]:
            c.tier = 1
            below_median.append(
                rating_from_cost(squad_cost_cents(c, w), t1_median, cfg) < cfg["base"])
            c.tier = 2
    assert np.mean(below_median) >= 0.8


def test_pool_clubs_keep_rating(world):
    cid = next(iter(world.clubs))
    for lg in world.leagues:
        if cid in lg.club_ids:
            lg.club_ids.remove(cid)
    world.tier4_pool.append(cid)
    world.clubs[cid].rating = 6.5
    rate_clubs(world)
    assert world.clubs[cid].rating == 6.5
