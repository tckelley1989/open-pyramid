"""The owner's game: the Game object and the daily clock it runs on.

Spec: docs/phase_b_spec.md, section "B0: decision points, saves and the interface".
Step B0.1: Game, SeasonState and step_day; run_season (sim.py) is a loop over step_day.
Constants: config.toml [calendar], [playoffs], [performance].
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from numpy.random import Generator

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
from pyramid.schedule import Fixture, build_schedule
from pyramid.season import (
    Row,
    move_clubs,
    promotion_playoffs,
    roll_over,
    settle_media,
    standings,
    title_playoff,
)
from pyramid.sim import (
    SeasonResult,
    _players_digest,
    _top_key,
    playoff_start,
    season_days,
    settlement_day,
)

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import World


class GateTable:
    """Running league tables for the home gate: points, goal difference, goals, then club id
    (no draw, so the gate never consumes the rng)."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.rows = {cid: Row(cid) for lg in world.leagues for cid in lg.club_ids}
        self.leagues = {(lg.tier, lg.division): list(lg.club_ids) for lg in world.leagues}
        self.points: dict[str, list[int]] = defaultdict(list)
        self.tier_points: dict[int, int] = defaultdict(int)
        self.tier_games: dict[int, int] = defaultdict(int)

    def inputs(self, fx: Fixture) -> tuple[float, float]:
        """(form, table score) for the home club before this match."""
        games = self.tier_games[fx.tier]
        avg = self.tier_points[fx.tier] / games if games else 0.0
        form = form_index(self.points[fx.home_id], avg, self.world.config["performance"])
        league = self.leagues[(fx.tier, fx.division)]

        def key(cid: str) -> tuple[int, int, int, str]:
            r = self.rows[cid]
            return (-r.points, -(r.goals_for - r.goals_against), -r.goals_for, cid)

        position = sorted(league, key=key).index(fx.home_id) + 1
        return form, table_score(position, len(league))

    def record(self, fx: Fixture) -> None:
        """Add a played match to both clubs' rows."""
        for cid, gf, ga in ((fx.home_id, fx.home_goals, fx.away_goals),
                            (fx.away_id, fx.away_goals, fx.home_goals)):
            r = self.rows[cid]
            pts = 3 if gf > ga else 1 if gf == ga else 0
            r.played += 1
            r.won += gf > ga
            r.drawn += gf == ga
            r.lost += gf < ga
            r.goals_for += gf
            r.goals_against += ga
            r.points += pts
            self.points[cid].append(pts)
            self.tier_points[fx.tier] += pts
            self.tier_games[fx.tier] += 1


@dataclass
class SeasonState:
    """One season in progress: fixtures left, the gate table, tables and results so far.

    A state is created at the rollover and started on the season's first day, which builds
    the schedule (the same point in the rng sequence as Phase A).
    """
    season_year: int
    started: bool = False
    fixtures_left: dict[date, list[Fixture]] = field(default_factory=dict)
    gate: GateTable | None = None
    result: SeasonResult | None = None      # tables, playoffs, movement, fixtures played
    ledger_start: int = 0                   # where this season's entries begin in the ledger
    last_day: date | None = None            # set when the season starts
    playoffs_on: date | None = None
    settle_on: date | None = None


@dataclass
class Game:
    world: World
    ledger: list[Entry]          # this season's entries; earlier seasons kept as summaries
    rng: Generator
    club_id: str | None          # your club; None when run_season drives the world alone
    day: date                    # the next day to run
    season: SeasonState          # fixtures left, gate table, tables so far, results
    decisions: dict[str, Any] = field(default_factory=dict)   # standing choices (B0.2)
    pending: list[Any] = field(default_factory=list)          # DecisionPoints (B0.2)
    history: list[Any] = field(default_factory=list)          # SeasonSummaries (B0.3)


def season_game(world: World, ledger: list[Entry], rng: Generator,
                club_id: str | None = None) -> Game:
    """A Game at the first day of the world's current season, not yet started."""
    return Game(world=world, ledger=ledger, rng=rng, club_id=club_id,
                day=season_days(world)[0], season=SeasonState(world.season_year))


def _start_season(game: Game) -> None:
    """First day: build the schedule and the gate table, deposit the media pool."""
    world, st = game.world, game.season
    st.result = SeasonResult(season_year=world.season_year)
    st.ledger_start = len(game.ledger)
    for fx in build_schedule(world, game.rng):
        st.fixtures_left.setdefault(fx.date, []).append(fx)
    st.gate = GateTable(world)
    st.last_day = season_days(world)[-1]
    st.playoffs_on, st.settle_on = playoff_start(world), settlement_day(world)
    deposit_media(world, game.ledger, game.day)
    st.started = True


def step_day(game: Game) -> SeasonResult | None:
    """Run one Phase A day. On the season's last day, run the rollover, leave the next
    season's state ready to start, and return the finished season's result."""
    world, ledger, rng, day, st = game.world, game.ledger, game.rng, game.day, game.season
    if st.season_year != world.season_year:
        raise ValueError(f"season state {st.season_year} does not match world {world.season_year}")
    if not st.started:
        first = season_days(world)[0]
        if day != first:
            raise ValueError(f"season {st.season_year} must start on {first}, not {day}")
        _start_season(game)
    elif day > st.last_day:
        raise ValueError(f"{day} is after the last day of season {st.season_year}")
    result = st.result

    if day.day == 1:
        monthly_income(world, ledger, day)
    if day.weekday() == 0:
        weekly_costs(world, ledger, day)
    todays = sorted(st.fixtures_left.pop(day, []), key=lambda f: f.fixture_id)
    played = []
    for fx in todays:
        form, score = st.gate.inputs(fx)
        fx = play_match(fx, world, rng)
        home_gate(fx, world, ledger, form, score)
        away_trip(fx, world, ledger)
        played.append(fx)
    result.fixtures += played
    for fx in played:
        st.gate.record(fx)
    cover_negative_cash(world, ledger, day)
    if day == st.playoffs_on:
        if st.fixtures_left:
            raise ValueError(f"league matches left after the playoffs start on {day}")
        result.tables = {(lg.tier, lg.division): standings(result.fixtures, lg, rng)
                         for lg in world.leagues}
        result.playoffs["title"] = title_playoff(result.tables[_top_key(world)], world, rng)
        result.playoffs["promotion"] = promotion_playoffs(world, result.tables, rng)
    if day == st.settle_on:
        result.movement = move_clubs(world, result.tables, result.playoffs["promotion"], rng)
        settle_media(world, ledger, result.tables)

    game.day = day + timedelta(1)
    if day != st.last_day:
        return None
    roll_over(world, ledger, rng)
    new = ledger[st.ledger_start:]
    result.end_cash = {cid: c.cash_cents for cid, c in sorted(world.clubs.items())}
    result.league_cash_cents = world.league_cash_cents
    result.ledger_entries = len(new)
    result.ledger_total_cents = sum(e.cents for e in new)
    result.players_digest = _players_digest(world)
    game.season = SeasonState(world.season_year)
    return result
