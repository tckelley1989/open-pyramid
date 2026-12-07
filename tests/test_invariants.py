"""The ten Phase A invariants (docs/phase_a_spec.md, Tests).

Each is a placeholder that fails until its module is built. When you build a module,
replace the matching placeholder with a real test (here or in tests/test_<module>.py).
"""
from collections import Counter

import numpy as np
import pytest

from pyramid.ratings import rate_clubs
from pyramid.schedule import build_schedule
from pyramid.world import load_world

SCHEDULE_CASES = [(1, 2030), (2, 2031), (3, 2033), (4, 2040)]   # 36, 35, 35 and 34 Saturdays


def test_invariant_01():
    """Ledger matches cash: for every account, end cash - start cash = sum of its entries, to the cent."""
    pytest.fail("Invariant 1 not implemented yet (module: finance).")


def test_invariant_02():
    """Media pool is conserved: pool deposited = sum of media, merit, broadcast, parachute and grassroots payouts."""
    pytest.fail("Invariant 2 not implemented yet (module: finance).")


@pytest.fixture(scope="module")
def schedules(data_dir):
    """(world, fixtures) for several seeds and season years."""
    out = []
    for seed, year in SCHEDULE_CASES:
        world = load_world(data_dir, year, np.random.default_rng(seed))
        out.append((world, build_schedule(world, np.random.default_rng(seed))))
    return out


def test_invariant_03(schedules):
    """Fixtures are complete: every pair meets twice, once at each ground; 380 / 612 / 960 league matches by tier."""
    for world, fixtures in schedules:
        by_tier = Counter(fx.tier for fx in fixtures)
        assert dict(by_tier) == {1: 380, 2: 612, 3: 960}
        for lg in world.leagues:
            games = Counter(
                (fx.home_id, fx.away_id)
                for fx in fixtures if (fx.tier, fx.division) == (lg.tier, lg.division)
            )
            expected = {(h, a) for h in lg.club_ids for a in lg.club_ids if h != a}
            assert set(games) == expected
            assert all(n == 1 for n in games.values())


def test_invariant_04(schedules):
    """One match per round: no club plays twice in a round or twice on one date."""
    for world, fixtures in schedules:
        per_round = Counter()
        per_date = Counter()
        for fx in fixtures:
            for cid in (fx.home_id, fx.away_id):
                per_round[(fx.tier, fx.division, fx.round, cid)] += 1
                per_date[(fx.date, cid)] += 1
        assert max(per_round.values()) == 1
        assert max(per_date.values()) == 1


def test_invariant_05():
    """Tables add up: W + D + L = games; total points = 3 x decisive matches + 2 x draws."""
    pytest.fail("Invariant 5 not implemented yet (module: season).")


def test_invariant_06():
    """Tiers keep their size: 20 / 36 / 64 after movement; conferences 18; divisions 16."""
    pytest.fail("Invariant 6 not implemented yet (module: season).")


def test_invariant_07():
    """Movement balances: clubs promoted between two tiers = clubs relegated between them."""
    pytest.fail("Invariant 7 not implemented yet (module: season).")


def test_invariant_08():
    """No club in two places: every club in exactly one league or the Tier 4 pool."""
    pytest.fail("Invariant 8 not implemented yet (module: season).")


def test_invariant_09(data_dir):
    """Ratings stay in range: every rating between floor and cap (5 and 15)."""
    for seed in range(10):
        world = load_world(data_dir, 2030, np.random.default_rng(seed))
        # Exaggerate owner spending so some clubs would fall outside the range unclamped.
        for i, club in enumerate(world.clubs.values()):
            club.spend_mult *= (0.01, 1.0, 100.0)[i % 3]
        rate_clubs(world)
        cfg = world.config["ratings"]
        ratings = [c.rating for c in world.clubs.values()]
        assert all(cfg["floor"] <= r <= cfg["cap"] for r in ratings)
        assert min(ratings) == cfg["floor"] and max(ratings) == cfg["cap"]


def test_invariant_10():
    """Same seed, same world: two runs with one seed produce identical result hashes."""
    pytest.fail("Invariant 10 not implemented yet (module: sim).")
