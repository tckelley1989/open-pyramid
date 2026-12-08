"""The twelve Phase A invariants (docs/phase_a_spec.md, Tests).

Each is a placeholder that fails until its module is built. When you build a module,
replace the matching placeholder with a real test (here or in tests/test_<module>.py).
"""
import copy
from collections import Counter
from datetime import date

import numpy as np
import pytest

from pyramid.finance import LEAGUE, Cat
from pyramid.players import squad_budget_cents, squad_of, transfer_window
from pyramid.schedule import build_schedule
from pyramid.sim import result_hash, run_season
from pyramid.world import load_world, validate_world
from conftest import player_free_world
from season_helper import full_season, mini_season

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
        world = player_free_world(data_dir, year, np.random.default_rng(seed))   # leagues only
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


@pytest.fixture(scope="module")
def full_seasons(data_dir):
    """Three complete seasons (ticks, tables, playoffs, movement, settlement, rollover) on
    each of two seeds, with a snapshot of the world after each."""
    out = []
    for seed in (3, 4):
        world = load_world(data_dir, 2030, np.random.default_rng(seed))
        rng = np.random.default_rng(seed + 20)
        for _ in range(3):
            result = full_season(world, rng)
            out.append((result, copy.deepcopy(world)))
    return out


def test_invariant_01_full_season(full_seasons):
    """Ledger matches cash over a full season on the daily clock, rollover window included."""
    for result, world in full_seasons:
        sums = Counter()
        for e in result["ledger"]:
            sums[e.account] += e.cents
        for cid, club in world.clubs.items():
            assert club.cash_cents - result["start_cash"][cid] == sums[cid], cid
        assert world.league_cash_cents - result["start_league"] == sums[LEAGUE]


def test_invariant_02_full_settlement(full_seasons):
    """After settlement the league account is empty: the pool paid out exactly."""
    for result, world in full_seasons:
        assert result["after_settlement"]["league_cash"] == 0
        league = [e for e in result["ledger"] if e.account == LEAGUE]
        deposits = sum(e.cents for e in league if e.cents > 0)
        payouts = sum(e.cents for e in result["ledger"]
                      if e.account != LEAGUE and e.cat in MEDIA_CATS)
        assert deposits == payouts == world.config["media"]["pool"] * 100
        assert any(e.cat == Cat.MERIT for e in result["ledger"])
        assert any(e.cat == Cat.GRASSROOTS for e in result["ledger"])


def test_invariant_05(full_seasons):
    """Tables add up: W + D + L = games; total points = 3 x decisive matches + 2 x draws."""
    for result, _ in full_seasons:
        for (tier, division), table in result["tables"].items():
            games = [f for f in result["played"] if (f.tier, f.division) == (tier, division)]
            draws = sum(f.home_goals == f.away_goals for f in games)
            decisive = len(games) - draws
            assert len(games) == len(table) * (len(table) - 1)
            for r in table:
                assert r.won + r.drawn + r.lost == r.played == 2 * (len(table) - 1)
                assert r.points == 3 * r.won + r.drawn
            assert sum(r.points for r in table) == 3 * decisive + 2 * draws
            assert sum(r.goals_for for r in table) == sum(r.goals_against for r in table)
            points = [r.points for r in table]
            assert points == sorted(points, reverse=True)


def test_invariant_06(full_seasons):
    """Tiers keep their size: 20 / 36 / 64 after movement; conferences 18; divisions 16."""
    for result, world in full_seasons:
        for tier, division, ids in result["after_settlement"]["leagues"]:
            assert len(ids) == world.config["pyramid"]["league_sizes"][tier - 1]
        sizes = Counter()
        for tier, _, ids in result["after_settlement"]["leagues"]:
            sizes[tier] += len(ids)
        assert dict(sizes) == {1: 20, 2: 36, 3: 64}
        assert len(result["after_settlement"]["pool"]) == world.config["tier4"]["generated_pool_clubs"]


def test_invariant_07(full_seasons):
    """Movement balances: clubs promoted between two tiers = clubs relegated between them."""
    for result, _ in full_seasons:
        mv = result["movement"]
        up = Counter(tier for _, tier, _ in mv.promoted)          # arrived in `tier` from below
        down = Counter(tier - 1 for _, tier, _ in mv.relegated)   # left `tier - 1` downward
        assert up == down
        assert set(up) == {1, 2, 3}
        assert not {c for c, _, _ in mv.promoted} & {c for c, _, _ in mv.relegated}


def test_invariant_08(full_seasons):
    """No club in two places: every club in exactly one league or the Tier 4 pool."""
    for result, world in full_seasons:
        validate_world(world)
        placed = Counter(c for lg in world.leagues for c in lg.club_ids)
        placed.update(world.tier4_pool)
        assert set(placed) == set(world.clubs) and set(placed.values()) == {1}
        for cid in world.tier4_pool:
            assert not squad_of(cid, world)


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


def _hashes(data_dir, seed, seasons):
    rng = np.random.default_rng(seed)
    world = load_world(data_dir, 2030, rng)
    ledger = []
    return [result_hash(run_season(world, ledger, rng)) for _ in range(seasons)]


def test_invariant_10(data_dir):
    """Same seed, same world: two runs with one seed produce identical result hashes."""
    first = _hashes(data_dir, 7, 2)
    assert first == _hashes(data_dir, 7, 2)
    assert len(set(first)) == 2
    assert _hashes(data_dir, 8, 1)[0] != first[0]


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
    """Wage bills fit budgets. Phase A settled every wage bill to exactly the squad budget; BM.3
    removed that step (wages are locked, unspent budget stays as cash), so this now checks
    the BM rule: every wage at least the tier minimum, and no club's bill above its budget
    unless the floor squad or wages carried over from earlier contracts put it there
    (invariant 17 in test_invariants_b.py checks the carried-over part window by window)."""
    for i, world in enumerate(windows):
        before = windows[i - 1] if i % 5 else None          # 5 snapshots per seed
        for lg in world.leagues:
            floor = world.config["transfers"]["min_wage_usd"][lg.tier - 1] * 100
            for cid in lg.club_ids:
                squad = squad_of(cid, world)
                bill = sum(p.wage_cents for p in squad)
                club = world.clubs[cid]
                budget = squad_budget_cents(club, world) * (
                    1 + world.config["gm"]["overspend_tol"][club.owner.owner_type])
                assert all(type(p.wage_cents) is int and p.wage_cents >= floor for p in squad)
                if before is None:          # wages from the off-screen history: no window to check
                    continue
                carried = sum(p.wage_cents for p in squad if p.player_id in before.players
                              and before.players[p.player_id].club_id == cid
                              and before.players[p.player_id].contract_end == p.contract_end)
                new = len(squad) - sum(1 for p in squad if p.player_id in before.players
                                       and before.players[p.player_id].club_id == cid
                                       and before.players[p.player_id].contract_end == p.contract_end)
                assert bill <= max(budget, floor * len(squad), carried + floor * new), cid


@pytest.fixture(scope="module")
def transfer_seasons(data_dir):
    """Two seasons on the daily clock for two seeds: (club of every player before the window,
    world after rollover, that window's TRANSFER entries)."""
    out = []
    for seed in (5, 6):
        rng = np.random.default_rng(seed)
        world = load_world(data_dir, 2030, rng)
        for _ in range(2):
            before = {pid: (p.club_id, p.contract_end) for pid, p in world.players.items()}
            ledger = []
            run_season(world, ledger, rng)
            window = date(world.season_year, 7, 1)
            entries = [e for e in ledger if e.cat == Cat.TRANSFER and e.day == window]
            out.append((before, copy.deepcopy(world), entries))
    return out


def test_invariant_13(transfer_seasons):
    """Domestic fees net to zero: every window, domestic transfer fees paid = fees received, to
    the cent; every bought player starts the next season at his buyer; and no player under
    contract changes club except by a sale or after a release (BM.4)."""
    sales = 0
    for before, world, entries in transfer_seasons:
        domestic = [e for e in entries if "bought from" in e.memo or "sold to" in e.memo]
        paid = -sum(e.cents for e in domestic if e.cents < 0)
        received = sum(e.cents for e in domestic if e.cents > 0)
        assert paid == received
        bought = {e.memo.split("(")[1].split(")")[0]: e.account for e in domestic if e.cents < 0}
        released = {e.memo.split("(")[1].split(")")[0] for e in entries if "released" in e.memo}
        for pid, buyer in bought.items():
            assert world.players[pid].club_id == buyer
        sales += len(bought)
        pool = set(world.tier4_pool)
        for pid, p in world.players.items():
            if pid in before and before[pid][0] is not None and p.club_id is not None:
                old_club, old_end = before[pid]
                if (old_end >= world.season_year and old_club not in pool
                        and p.club_id != old_club):
                    assert bought.get(pid) == p.club_id or pid in released, pid   # a sale or release
    assert sales


