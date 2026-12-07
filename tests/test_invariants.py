"""The ten Phase A invariants (docs/phase_a_spec.md, Tests).

Each is a placeholder that fails until its module is built. When you build a module,
replace the matching placeholder with a real test (here or in tests/test_<module>.py).
"""
import pytest


def test_invariant_01():
    """Ledger matches cash: for every account, end cash - start cash = sum of its entries, to the cent."""
    pytest.fail("Invariant 1 not implemented yet (module: finance).")


def test_invariant_02():
    """Media pool is conserved: pool deposited = sum of media, merit, broadcast, parachute and grassroots payouts."""
    pytest.fail("Invariant 2 not implemented yet (module: finance).")


def test_invariant_03():
    """Fixtures are complete: every pair meets twice, once at each ground; 380 / 612 / 960 league matches by tier."""
    pytest.fail("Invariant 3 not implemented yet (module: schedule).")


def test_invariant_04():
    """One match per round: no club plays twice in a round or twice on one date."""
    pytest.fail("Invariant 4 not implemented yet (module: schedule).")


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


def test_invariant_09():
    """Ratings stay in range: every rating between floor and cap (5 and 15)."""
    pytest.fail("Invariant 9 not implemented yet (module: ratings).")


def test_invariant_10():
    """Same seed, same world: two runs with one seed produce identical result hashes."""
    pytest.fail("Invariant 10 not implemented yet (module: sim).")
