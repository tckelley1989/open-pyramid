"""The daily clock. The only module that mutates world state.

Spec: docs/phase_a_spec.md, section "The simulation loop".
Constants: config.toml [calendar], [playoffs], [performance].
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING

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
from pyramid.schedule import Fixture, _season_date, build_schedule
from pyramid.season import (
    Movement,
    PlayoffResult,
    Row,
    move_clubs,
    promotion_playoffs,
    roll_over,
    settle_media,
    standings,
    title_playoff,
)

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import World


@dataclass
class SeasonResult:
    season_year: int
    tables: dict[tuple[int, str], list[Row]] = field(default_factory=dict)
    playoffs: dict[str, PlayoffResult] = field(default_factory=dict)   # "title", "promotion"
    movement: Movement | None = None
    fixtures: list[Fixture] = field(default_factory=list)              # league matches played
    # End-of-season state (after rollover), for the result hash and reports.
    end_cash: dict[str, int] = field(default_factory=dict)
    league_cash_cents: int = 0
    ledger_entries: int = 0          # entries this season posted
    ledger_total_cents: int = 0      # their sum
    players_digest: str = ""         # every player's club, ability and wage


def season_days(world: World) -> list[date]:
    """Every day of the season: season start up to the day before next season's start."""
    start = world.config["calendar"]["season_start"]
    first = _season_date(start, world.season_year, start)
    last = _season_date(start, world.season_year + 1, start)
    return [first + timedelta(n) for n in range((last - first).days)]


def playoff_start(world: World) -> date:
    """The first playoff date in [playoffs]."""
    start = world.config["calendar"]["season_start"]
    return min(_season_date(d, world.season_year, start)
               for d in world.config["playoffs"].values())


def settlement_day(world: World) -> date:
    """June 1: movement and media settlement."""
    cal = world.config["calendar"]
    return _season_date(cal["settlement_day"], world.season_year, cal["season_start"])


class _GateTable:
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


def _players_digest(world: World) -> str:
    rows = [(pid, p.club_id, p.ability, p.potential, p.wage_cents, p.contract_end)
            for pid, p in sorted(world.players.items())]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def run_season(world: World, ledger: list[Entry], rng: Generator) -> SeasonResult:
    """One season on the daily clock, July 1 to June 30, then the rollover into the next."""
    result = SeasonResult(season_year=world.season_year)
    ledger_start = len(ledger)
    by_day: dict[date, list[Fixture]] = defaultdict(list)
    for fx in build_schedule(world, rng):
        by_day[fx.date].append(fx)
    gate = _GateTable(world)
    days = season_days(world)
    playoffs_on, settle_on = playoff_start(world), settlement_day(world)
    deposit_media(world, ledger, days[0])

    for day in days:
        if day.day == 1:
            monthly_income(world, ledger, day)
        if day.weekday() == 0:
            weekly_costs(world, ledger, day)
        todays = sorted(by_day.pop(day, []), key=lambda f: f.fixture_id)
        for fx in todays:
            form, score = gate.inputs(fx)
            fx = play_match(fx, world, rng)
            home_gate(fx, world, ledger, form, score)
            away_trip(fx, world, ledger)
            result.fixtures.append(fx)
        for fx in result.fixtures[len(result.fixtures) - len(todays):]:
            gate.record(fx)
        cover_negative_cash(world, ledger, day)
        if day == playoffs_on:
            if by_day:
                raise ValueError(f"league matches left after the playoffs start on {day}")
            result.tables = {(lg.tier, lg.division): standings(result.fixtures, lg, rng)
                             for lg in world.leagues}
            result.playoffs["title"] = title_playoff(result.tables[_top_key(world)], world, rng)
            result.playoffs["promotion"] = promotion_playoffs(world, result.tables, rng)
        if day == settle_on:
            result.movement = move_clubs(world, result.tables, result.playoffs["promotion"], rng)
            settle_media(world, ledger, result.tables)

    roll_over(world, ledger, rng)
    new = ledger[ledger_start:]
    result.end_cash = {cid: c.cash_cents for cid, c in sorted(world.clubs.items())}
    result.league_cash_cents = world.league_cash_cents
    result.ledger_entries = len(new)
    result.ledger_total_cents = sum(e.cents for e in new)
    result.players_digest = _players_digest(world)
    return result


def _top_key(world: World) -> tuple[int, str]:
    lg = next(lg for lg in world.leagues if lg.tier == min(l.tier for l in world.leagues))
    return (lg.tier, lg.division)


def result_hash(result: SeasonResult) -> str:
    """Stable hash of a season's results, for invariant 10."""
    def plain(obj: object) -> object:
        if isinstance(obj, dict):
            return sorted([plain(k), plain(v)] for k, v in obj.items())
        if isinstance(obj, (list, tuple)):
            return [plain(x) for x in obj]
        if isinstance(obj, date):
            return obj.isoformat()
        if hasattr(obj, "__dataclass_fields__"):
            return plain(asdict(obj))
        return obj
    return hashlib.sha256(json.dumps(plain(result)).encode()).hexdigest()
