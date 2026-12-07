"""A stand-in for sim.py (step 8): every finance tick for one season, in date order.

Form and table position come from results so far (points only; module 7 builds real tables).
"""
from collections import defaultdict
from datetime import date, timedelta

from pyramid.finance import (
    away_trip,
    cover_negative_cash,
    deposit_media,
    form_index,
    home_gate,
    monthly_income,
    table_score,
    weekly_costs,
)
from pyramid.match import play_match
from pyramid.players import transfer_window
from pyramid.schedule import build_schedule


def points_for(goals_for: int, goals_against: int) -> int:
    return 3 if goals_for > goals_against else 1 if goals_for == goals_against else 0


def mini_season(world, rng, window=False, played=None):
    """Run one season's finance ticks; return the ledger. Played fixtures go into `played`."""
    ledger = []
    start = date(world.season_year, 7, 1)
    if window:
        transfer_window(world, ledger, rng)
    deposit_media(world, ledger, start)
    by_day = defaultdict(list)
    for f in build_schedule(world, rng):
        by_day[f.date].append(f)
    points = defaultdict(list)
    perf = world.config["performance"]
    day = start
    while day < date(world.season_year + 1, 7, 1):
        if day.day == 1:
            monthly_income(world, ledger, day)
        if day.weekday() == 0:
            weekly_costs(world, ledger, day)
        for f in sorted(by_day.get(day, []), key=lambda f: f.fixture_id):
            f = play_match(f, world, rng)
            if played is not None:
                played.append(f)
            tier_pts = [p for c in world.clubs.values() if c.tier == f.tier
                        for p in points[c.club_id]]
            avg = sum(tier_pts) / len(tier_pts) if tier_pts else 0.0
            league = sorted(c for c, club in world.clubs.items()
                            if (club.tier, club.division) == (f.tier, f.division))
            ranked = sorted(league, key=lambda c: (-sum(points[c]), c))
            home_gate(f, world, ledger, form_index(points[f.home_id], avg, perf),
                      table_score(ranked.index(f.home_id) + 1, len(league)))
            away_trip(f, world, ledger)
            points[f.home_id].append(points_for(f.home_goals, f.away_goals))
            points[f.away_id].append(points_for(f.away_goals, f.home_goals))
        cover_negative_cash(world, ledger, day)
        day += timedelta(1)
    return ledger


def full_season(world, rng):
    """One season end to end, as sim.py will run it: ticks, tables, playoffs, movement,
    settlement, rollover. Returns a dict of what happened."""
    from pyramid.season import (
        move_clubs,
        promotion_playoffs,
        roll_over,
        settle_media,
        standings,
        title_playoff,
    )
    played = []
    start_cash = {cid: c.cash_cents for cid, c in world.clubs.items()}
    start_league = world.league_cash_cents
    ledger = mini_season(world, rng, played=played)
    tables = {(lg.tier, lg.division): standings(played, lg, rng) for lg in world.leagues}
    title = title_playoff(tables[(1, "National")], world, rng)
    promo = promotion_playoffs(world, tables, rng)
    movement = move_clubs(world, tables, promo, rng)
    settle_media(world, ledger, tables)
    after_settlement = {
        "league_cash": world.league_cash_cents,
        "leagues": [(lg.tier, lg.division, list(lg.club_ids)) for lg in world.leagues],
        "pool": list(world.tier4_pool),
    }
    roll_over(world, ledger, rng)
    return {"ledger": ledger, "played": played, "tables": tables, "title": title,
            "promo": promo, "movement": movement, "start_cash": start_cash,
            "start_league": start_league, "after_settlement": after_settlement}
