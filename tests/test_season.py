"""Module 7: standings, playoffs, movement, media settlement and rollover."""
import copy
from collections import Counter
from datetime import date

import numpy as np
import pytest

from pyramid.finance import LEAGUE, Cat, annual_media_equal_cents, post
from pyramid.match import play_match
from pyramid.players import squad_of
from pyramid.schedule import Fixture, build_schedule
from pyramid.season import (
    PlayoffResult,
    Row,
    bracket_order,
    move_clubs,
    promotion_playoffs,
    recompute_market_shares,
    roll_over,
    settle_media,
    standings,
    title_playoff,
)
from pyramid.world import League, load_world, validate_world


@pytest.fixture(scope="module")
def played_world(data_dir):
    """A world with one season of league matches played and its tables."""
    world = load_world(data_dir, 2030, np.random.default_rng(11))
    rng = np.random.default_rng(12)
    played = [play_match(f, world, rng) for f in build_schedule(world, rng)]
    tables = {(lg.tier, lg.division): standings(played, lg, rng) for lg in world.leagues}
    return world, played, tables


@pytest.fixture
def season(played_world):
    world, played, tables = copy.deepcopy(played_world)
    return world, played, tables


def fx(home, away, hg, ag, n=1):
    return Fixture(f"f{n}", 9, "Test", 1, date(2031, 1, 1), home, away, hg, ag)


LEAGUE_ABCD = League(tier=9, division="Test", club_ids=["a", "b", "c", "d"])


# --- standings --------------------------------------------------------------------------------

def test_standings_counts_and_order():
    games = [fx("a", "b", 2, 0, 1), fx("b", "c", 1, 1, 2), fx("c", "a", 0, 3, 3),
             fx("d", "a", 1, 0, 4)]
    table = standings(games, LEAGUE_ABCD, np.random.default_rng(0))
    rows = {r.club_id: r for r in table}
    assert rows["a"] == Row("a", 3, 2, 0, 1, 5, 1, 6)
    assert rows["b"] == Row("b", 2, 0, 1, 1, 1, 3, 1)
    assert [r.club_id for r in table][0] == "a"


def test_unplayed_and_other_league_fixtures_ignored():
    games = [fx("a", "b", None, None), Fixture("x", 1, "Other", 1, date(2031, 1, 1), "a", "b", 5, 0)]
    table = standings(games, LEAGUE_ABCD, np.random.default_rng(0))
    assert all(r.played == 0 for r in table)


def test_tiebreak_goal_difference_then_goals():
    games = [fx("a", "c", 3, 0, 1), fx("b", "d", 1, 0, 2), fx("c", "d", 4, 3, 3)]
    order = [r.club_id for r in standings(games, LEAGUE_ABCD, np.random.default_rng(0))]
    assert order.index("a") < order.index("b")      # same points, better goal difference
    games = [fx("a", "c", 3, 2, 1), fx("b", "d", 1, 0, 2)]
    order = [r.club_id for r in standings(games, LEAGUE_ABCD, np.random.default_rng(0))]
    assert order.index("a") < order.index("b")      # same points and GD, more goals


def test_tiebreak_head_to_head():
    # a and b level on points, GD and goals; a beat b, so a is ahead.
    games = [fx("a", "b", 1, 0, 1), fx("a", "c", 1, 0, 2), fx("d", "a", 1, 0, 3),
             fx("b", "c", 1, 0, 4), fx("b", "d", 1, 0, 5)]
    rows = {r.club_id: r for r in standings(games, LEAGUE_ABCD, np.random.default_rng(0))}
    assert (rows["a"].points, rows["a"].goals_for - rows["a"].goals_against, rows["a"].goals_for) == \
        (rows["b"].points, rows["b"].goals_for - rows["b"].goals_against, rows["b"].goals_for)
    order = [r.club_id for r in standings(games, LEAGUE_ABCD, np.random.default_rng(0))]
    assert order.index("a") < order.index("b")


def test_seeded_draw_breaks_full_ties():
    table = lambda seed: [r.club_id for r in standings([], LEAGUE_ABCD, np.random.default_rng(seed))]
    assert table(1) == table(1)
    assert len({tuple(table(s)) for s in range(20)}) > 1


# --- playoffs ----------------------------------------------------------------------------------------

def test_bracket_order():
    assert bracket_order(8) == [1, 8, 4, 5, 2, 7, 3, 6]
    assert bracket_order(4) == [1, 4, 2, 3]


def test_title_playoff_structure(season):
    world, _, tables = season
    table = tables[(1, "National")]
    seed = {r.club_id: i + 1 for i, r in enumerate(table)}
    res = title_playoff(table, world, np.random.default_rng(1))
    assert [len(r) for r in res.rounds] == [4, 2, 1]
    assert [(seed[h], seed[a]) for h, a, _ in res.rounds[0]] == [(1, 8), (4, 5), (2, 7), (3, 6)]
    for rnd in res.rounds:
        for home, away, winner in rnd:
            assert seed[home] < seed[away] and winner in (home, away)
    assert res.winner_id == res.rounds[-1][0][2]
    assert len(res.fixtures) == 8 + 2 + 1
    assert all(f.home_goals is not None and f.date > date(2031, 5, 10) for f in res.fixtures)
    days = Counter((f.date, c) for f in res.fixtures for c in (f.home_id, f.away_id))
    assert max(days.values()) == 1
    # Quarterfinal second legs are at the higher seed.
    legs2 = [f for f in res.fixtures if f.fixture_id.endswith("-L2")]
    assert all(seed[f.home_id] < seed[f.away_id] for f in legs2)


def test_title_playoff_deterministic(season):
    world, _, tables = season
    a = title_playoff(tables[(1, "National")], copy.deepcopy(world), np.random.default_rng(5))
    b = title_playoff(tables[(1, "National")], copy.deepcopy(world), np.random.default_rng(5))
    assert a == b


def test_promotion_playoffs_structure(season):
    world, _, tables = season
    res = promotion_playoffs(world, tables, np.random.default_rng(2))
    pos = {}
    for conf in ("East", "West"):
        for i, r in enumerate(tables[(2, conf)]):
            pos[r.club_id] = i + 1
    entrants = {c for rnd in res.rounds[:1] for h, a, _ in rnd for c in (h, a)}
    assert {pos[c] for c in entrants} == {2, 3, 4, 5} and len(entrants) == 8
    assert [len(r) for r in res.rounds] == [4, 2, 1, 1]
    t1_18th = tables[(1, "National")][17].club_id
    home, away, winner = res.rounds[3][0]
    assert home == t1_18th and winner == res.winner_id and winner in (home, away)
    tie = [f for f in res.fixtures if "T1T2" in f.fixture_id]
    assert [f.home_id for f in tie] == [away, home]          # Tier 2 club hosts the first leg


def test_move_clubs_counts_and_divisions(season):
    world, _, tables = season
    promo = promotion_playoffs(world, tables, np.random.default_rng(3))
    old = {cid: (c.tier, c.division) for cid, c in world.clubs.items()}
    mv = move_clubs(world, tables, promo, np.random.default_rng(4))
    validate_world(world)
    t1 = [r.club_id for r in tables[(1, "National")]]
    down1 = {c for c, t, _ in mv.relegated if old[c][0] == 1}
    assert set(t1[18:]) <= down1 and len(down1) in (2, 3)
    assert (t1[17] in down1) == (promo.winner_id != t1[17])
    for conf in ("East", "West"):
        ids = [r.club_id for r in tables[(2, conf)]]
        assert world.clubs[ids[0]].tier == 1
        assert all(world.clubs[c].tier == 3 for c in ids[-2:])
    for region in world.config["pyramid"]["divisions"][2]:
        ids = [r.club_id for r in tables[(3, region)]]
        assert world.clubs[ids[0]].tier == 2
        assert world.clubs[ids[-1]].tier == 4 and not squad_of(ids[-1], world)
    risen = [c for c, t, _ in mv.promoted if old[c][0] == 4]
    regions = {world.state_divisions[world.clubs[c].state][1] for c in risen}
    assert len(risen) == 4 and len(regions) == 4


def test_new_divisions_follow_state(season):
    world, _, tables = season
    promo = promotion_playoffs(world, tables, np.random.default_rng(3))
    mv = move_clubs(world, tables, promo, np.random.default_rng(4))
    moved_off_state = 0
    for cid, tier, division in mv.promoted + mv.relegated:
        conf, region = world.state_divisions[world.clubs[cid].state]
        home = {1: "National", 2: conf, 3: region, 4: "Pool"}[tier]
        moved_off_state += division != home
    # Only rebalancing moves a club away from its state's division.
    assert moved_off_state <= 4


def test_rebalance_moves_nearest_club(season):
    world, _, _ = season
    east = next(lg for lg in world.leagues if (lg.tier, lg.division) == (2, "East"))
    west = next(lg for lg in world.leagues if (lg.tier, lg.division) == (2, "West"))
    mover = west.club_ids[0]
    world.clubs[mover].division = "East"
    from pyramid.season import _rebalance
    _rebalance(world, 2)
    sizes = Counter(c.division for c in world.clubs.values() if c.tier == 2)
    assert sizes == {"East": 18, "West": 18}


def test_standing_update(season):
    world, _, tables = season
    perf = world.config["performance"]
    champ = tables[(1, "National")][0].club_id
    before = world.clubs[champ].standing
    promo = promotion_playoffs(world, tables, np.random.default_rng(3))
    move_clubs(world, tables, promo, np.random.default_rng(4))
    assert world.clubs[champ].standing == pytest.approx(
        perf["standing_last_season"] * 1.0 + perf["standing_carryover"] * before)


def test_pool_lottery_weights(season):
    """Stronger pool clubs rise more often."""
    world, _, _ = season
    from pyramid.season import _pool_lottery
    strong = world.tier4_pool[0]
    world.clubs[strong].attack = world.clubs[strong].defense = 1000.0
    region = world.state_divisions[world.clubs[strong].state][1]
    rivals = [c for c in world.tier4_pool if c != strong
              and world.state_divisions[world.clubs[c].state][1] == region]
    wins = sum(strong in _pool_lottery(world, np.random.default_rng(s)) for s in range(200))
    assert rivals and wins > 180


# --- settlement ------------------------------------------------------------------------------------------

def funded_league(world):
    """League account holding what is left after the season's equal media payments."""
    ledger = []
    pool = world.config["media"]["pool"] * 100
    paid = sum(annual_media_equal_cents(lg.tier, world.config) * len(lg.club_ids)
               for lg in world.leagues)
    post(world, ledger, LEAGUE, date(2030, 7, 1), Cat.MEDIA, pool - paid, "test funding")
    return ledger


def test_settle_media_pays_exactly(season):
    world, _, tables = season
    season_pool = list(world.tier4_pool)
    promo = promotion_playoffs(world, tables, np.random.default_rng(3))
    move_clubs(world, tables, promo, np.random.default_rng(4))
    ledger = funded_league(world)
    settle_media(world, ledger, tables, season_pool)
    assert world.league_cash_cents == 0
    t1 = [r.club_id for r in tables[(1, "National")]]
    merit = {e.account: e.cents for e in ledger if e.cat == Cat.MERIT and e.account != LEAGUE}
    broadcast = {e.account: e.cents for e in ledger if e.cat == Cat.BROADCAST and e.account != LEAGUE}
    assert set(merit) == set(broadcast) == set(t1)
    assert merit[t1[0]] == pytest.approx(20 * merit[t1[19]], abs=20)
    assert max(broadcast.values()) - min(broadcast.values()) <= 1
    media = world.config["media"]
    assert sum(broadcast.values()) == round(media["pool"] * 100 * media["tier_shares"][0]
                                           * media["tier1_split"]["broadcast"])
    grass = [e for e in ledger if e.cat == Cat.GRASSROOTS and e.account != LEAGUE]
    assert {e.account for e in grass} == set(season_pool)
    assert sum(e.cents for e in grass) == media["pool"] * 100 * media["tier_shares"][3]
    # Relegated Tier 1 clubs are queued for a parachute, paid next settlement.
    assert set(world.parachutes) == {c for c in t1 if world.clubs[c].tier != 1}
    assert not any(e.cat == Cat.PARACHUTE for e in ledger)


def test_parachute_paid_next_season_and_stops_on_return(season):
    world, _, tables = season
    media = world.config["media"]
    down = tables[(2, "East")][5].club_id          # relegated last year, still in Tier 2
    back = tables[(1, "National")][10].club_id     # relegated last year, already back up
    world.parachutes = {down: [0.55, 0.45], back: [0.55, 0.45]}
    ledger = funded_league(world)
    settle_media(world, ledger, tables, list(world.tier4_pool))
    paid = {e.account: e.cents for e in ledger if e.cat == Cat.PARACHUTE and e.account != LEAGUE}
    equal = annual_media_equal_cents(1, world.config)
    assert paid == {down: round(0.55 * equal), back: round(0.55 * equal)}
    assert world.parachutes[down] == [0.45]
    assert back not in world.parachutes
    assert world.league_cash_cents == 0
    assert media["parachute"] in media["parachute_rates"]


def test_settle_refuses_unfunded(season):
    world, _, tables = season
    with pytest.raises(ValueError, match="cannot fund"):
        settle_media(world, [], tables, list(world.tier4_pool))


# --- rollover ------------------------------------------------------------------------------------------

def test_market_shares_follow_tiers(season):
    world, _, _ = season
    recompute_market_shares(world)
    la = [c for c in world.clubs.values() if c.metro.startswith("Los Angeles")]
    assert all(c.market_share > 0 for c in la)
    assert all(world.clubs[c].market_share == 0 for c in world.tier4_pool)
    before = {c.club_id: c.market_share for c in la}
    down = max(la, key=lambda c: c.tier if c.tier <= 2 else 0)
    down.tier = 3
    recompute_market_shares(world)
    assert down.market_share < before[down.club_id]
    assert any(c.market_share > before[c.club_id] for c in la if c is not down)


def test_shares_match_csv_at_start(data_dir):
    world = load_world(data_dir, 2030, np.random.default_rng(1))
    before = {c: w.market_share for c, w in world.clubs.items()}
    recompute_market_shares(world)
    for c, share in before.items():
        assert world.clubs[c].market_share == pytest.approx(share, abs=0.002)


def test_roll_over_fills_risen_pool_clubs(season):
    world, _, tables = season
    promo = promotion_playoffs(world, tables, np.random.default_rng(3))
    mv = move_clubs(world, tables, promo, np.random.default_rng(4))
    year = world.season_year
    roll_over(world, [], np.random.default_rng(5))
    assert world.season_year == year + 1
    size = world.config["players"]["squad_size"]
    for lg in world.leagues:
        for cid in lg.club_ids:
            assert len(squad_of(cid, world)) == size
            assert world.clubs[cid].attack > 0
    assert all(not squad_of(c, world) for c in world.tier4_pool)


def test_grassroots_goes_to_the_season_pool(data_dir):
    """Bug 5: the fund was paid after movement, so it went to clubs relegated to the pool
    that day. It goes to the clubs that spent the season in the pool, including those
    promoted out of it that day; the media pool is still paid out exactly."""
    from pyramid.sim import run_season
    rng = np.random.default_rng(21)
    world = load_world(data_dir, 2030, rng)
    season_pool = list(world.tier4_pool)
    ledger = []
    res = run_season(world, ledger, rng)
    pool_tier = world.config["tier4"]["tier"]
    relegated_in = {c for c, t, _ in res.movement.relegated if t == pool_tier}
    promoted_out = {c for c, _, _ in res.movement.promoted if c in season_pool}
    assert relegated_in and promoted_out
    paid = {e.account: e.cents for e in ledger if e.cat == Cat.GRASSROOTS and e.account != LEAGUE}
    assert set(paid) == set(season_pool)
    assert not relegated_in & set(paid)
    assert promoted_out <= set(paid)
    media = world.config["media"]
    assert sum(paid.values()) == media["pool"] * 100 * media["tier_shares"][3]
    deposits = sum(e.cents for e in ledger if e.account == LEAGUE and e.cents > 0)
    payouts = sum(e.cents for e in ledger if e.account != LEAGUE and e.cat in (
        Cat.MEDIA, Cat.MERIT, Cat.BROADCAST, Cat.PARACHUTE, Cat.GRASSROOTS))
    assert deposits == payouts and res.league_cash_cents == 0
