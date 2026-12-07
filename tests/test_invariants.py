"""The twelve Phase A invariants (docs/phase_a_spec.md, Tests).

Each is a placeholder that fails until its module is built. When you build a module,
replace the matching placeholder with a real test (here or in tests/test_<module>.py).
"""
import copy
from collections import Counter

import numpy as np
import pytest

from pyramid.finance import LEAGUE, Cat
from pyramid.players import squad_budget_cents, squad_of, transfer_window
from pyramid.schedule import build_schedule
from pyramid.world import load_world
from season_helper import mini_season

MEDIA_CATS = {Cat.MEDIA, Cat.MERIT, Cat.BROADCAST, Cat.PARACHUTE, Cat.GRASSROOTS}

SCHEDULE_CASES = [(1, 2030), (2, 2031), (3, 2033), (4, 2040)]   # 36, 35, 35 and 34 Saturdays


@pytest.fixture(scope="module")
def seasons(data_dir):
    """(start cash, start league cash, world, ledger) for two seasons on each of two seeds."""
    out = []
    for seed in (1, 2):
        world = load_world(data_dir, 2030, np.random.default_rng(seed))
        rng = np.random.default_rng(seed + 10)
        for n in range(2):
            if n:
                world.season_year += 1
            start = {cid: c.cash_cents for cid, c in world.clubs.items()}
            start_league = world.league_cash_cents
            ledger = mini_season(world, rng, window=bool(n))
            out.append((start, start_league, copy.deepcopy(world), ledger))
    return out


def test_invariant_01(seasons):
    """Ledger matches cash: for every account, end cash - start cash = sum of its entries, to the cent."""
    for start, start_league, world, ledger in seasons:
        sums = Counter()
        for e in ledger:
            assert type(e.cents) is int
            sums[e.account] += e.cents
        for cid, club in world.clubs.items():
            assert type(club.cash_cents) is int
            assert club.cash_cents - start[cid] == sums[cid], cid
        assert world.league_cash_cents - start_league == sums[LEAGUE]
        assert set(sums) <= set(world.clubs) | {LEAGUE}
        assert all(c.cash_cents >= 0 for c in world.clubs.values())   # owner cover


def test_invariant_02(seasons):
    """Media pool is conserved: pool deposited = sum of media, merit, broadcast, parachute and grassroots payouts."""
    # Until module 7 pays merit, broadcast, parachute and grassroots at settlement, this
    # checks conservation: deposits = payouts to clubs + what the league account still holds.
    for start, start_league, world, ledger in seasons:
        league = [e for e in ledger if e.account == LEAGUE]
        deposits = sum(e.cents for e in league if e.cents > 0)
        out = -sum(e.cents for e in league if e.cents < 0)
        to_clubs = sum(e.cents for e in ledger if e.account != LEAGUE
                       and e.cat in MEDIA_CATS)
        assert deposits == world.config["media"]["pool"] * 100
        assert out == to_clubs
        assert deposits == to_clubs + (world.league_cash_cents - start_league)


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


@pytest.fixture(scope="module")
def windows(data_dir):
    """Worlds after creation and after each of four transfer windows, for two seeds."""
    out = []
    for seed in (1, 2):
        world = load_world(data_dir, 2030, np.random.default_rng(seed))
        rng = np.random.default_rng(seed + 100)
        ledger = []
        out.append(snapshot(world))
        for _ in range(4):
            world.season_year += 1
            transfer_window(world, ledger, rng)
            out.append(snapshot(world))
    return out


def snapshot(world):
    return copy.deepcopy(world)


def test_invariant_09(windows):
    """Squads are legal: 25 players matching the template, imports within tier slots, attack and defense in 1-200."""
    for world in windows:
        template = world.config["players"]["squad_template"]
        slots = world.config["transfers"]["import_slots"]
        lo, hi = 1, world.config["players"]["ability_max"]
        for lg in world.leagues:
            for cid in lg.club_ids:
                squad = squad_of(cid, world)
                assert len(squad) == world.config["players"]["squad_size"]
                assert Counter(p.position for p in squad) == Counter(template)
                assert sum(not p.home_grown for p in squad) <= slots[lg.tier - 1]
                club = world.clubs[cid]
                assert lo <= club.attack <= hi and lo <= club.defense <= hi


def test_invariant_10():
    """Same seed, same world: two runs with one seed produce identical result hashes."""
    pytest.fail("Invariant 10 not implemented yet (module: sim).")


def test_invariant_11(windows):
    """Every player in one place: at exactly one club or in the free-agent pool."""
    for world in windows:
        for pid, p in world.players.items():
            assert pid == p.player_id
            assert p.club_id is None or p.club_id in world.clubs
            assert 1 <= p.ability <= p.potential <= world.config["players"]["ability_max"]
        placed = sum(len(squad_of(cid, world)) for cid in world.clubs)
        free = sum(p.club_id is None for p in world.players.values())
        assert placed + free == len(world.players)
    # Players who leave (sold abroad, retired) are gone; ids are never reused.
    for before, after in zip(windows, windows[1:]):
        if after.season_year == before.season_year + 1:
            new = set(after.players) - set(before.players)
            assert all(int(pid[1:]) >= before.next_player_id for pid in new)


def test_invariant_12(windows):
    """Wage bills match budgets: after each window, wage bill = squad budget unless minimum wages force it above."""
    for world in windows:
        for lg in world.leagues:
            floor = world.config["transfers"]["min_wage_usd"][lg.tier - 1] * 100
            for cid in lg.club_ids:
                squad = squad_of(cid, world)
                bill = sum(p.wage_cents for p in squad)
                budget = squad_budget_cents(world.clubs[cid], world)
                assert all(type(p.wage_cents) is int and p.wage_cents >= floor for p in squad)
                assert bill == max(budget, floor * len(squad))


