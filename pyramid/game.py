"""The owner's game: the Game object and the daily clock it runs on.

Spec: docs/phase_b_spec.md, section "B0: decision points, saves and the interface".
Step B0.1: Game, SeasonState and step_day; run_season (sim.py) is a loop over step_day.
Constants: config.toml [calendar], [playoffs], [performance].
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.random import Generator

from pyramid.decisions import AUTO, REGISTRY, DecisionPoint, refresh_points, resolve
from pyramid.goals import (
    budget_ranks,
    check_firings,
    monthly_confidence,
    run_firings,
    season_confidence,
    season_profit,
    set_objectives,
)
from pyramid.finance import (
    COVER_MEMO,
    Cat,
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
from pyramid.owners import OWNER_CATS, post_owner_figures, set_owner_figures
from pyramid.players import squad_of
from pyramid.report import REVENUE_CATS, season_of
from pyramid.schedule import Fixture, _season_date, build_schedule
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

from pyramid.world import MONTHS_PER_YEAR, load_world

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import World

UNITS = ("decision", "day", "week", "month", "season")
DAYS_PER_WEEK = 7          # a calendar fact, not a tunable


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

    def tables(self) -> dict[str, list[Row]]:
        """Every league's table so far, in gate order: points, goal difference, goals, club id."""
        def key(r: Row) -> tuple[int, int, int, str]:
            return (-r.points, -(r.goals_for - r.goals_against), -r.goals_for, r.club_id)
        return {f"{t} {d}": sorted((self.rows[c] for c in ids), key=key)
                for (t, d), ids in sorted(self.leagues.items())}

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
    raised: list[str] = field(default_factory=list)   # decision ids raised this season
    closing_cash: dict[str, int] = field(default_factory=dict)  # last day, before the rollover
    ranks: dict[str, int] = field(default_factory=dict)        # BM.5: budget rank at the start
    month_base: dict = field(default_factory=dict)             # BM.5: (points, played) at month start


@dataclass
class SeasonSummary:
    """A finished season for your club, kept after its ledger entries are dropped."""
    season_year: int
    club_id: str
    tier: int                     # where the club played; the pool's tier if in no league
    division: str
    position: int | None          # league finish; None in the pool
    league_size: int
    row: Row | None               # its final league row
    champion_id: str | None       # title playoff winner
    title: bool
    movement: str | None          # "promoted", "relegated" or None
    new_tier: int
    new_division: str
    money: dict[str, int]         # this season's entries by ledger category, in cents
    revenue_cents: int
    owner_cents: int
    profit_cents: int
    end_cash_cents: int           # cash on the last day, before the rollover window
    tables: dict[str, list[Row]]  # every final table, keyed "tier division"
    title_rounds: list            # (home, away, winner) per round
    promotion_rounds: list
    moves: dict[str, list]        # "promoted" / "relegated": (club, new tier, new division)
    figure_cents: int = 0         # owner money: the figure posted (+ in, - dividend) ...
    cover_cents: int = 0          # ... and automatic cover; they sum to owner_cents (BM.7a)


@dataclass
class Game:
    world: World
    ledger: list[Entry]          # this season's entries; earlier seasons kept as summaries
    rng: Generator
    club_id: str | None          # your club; None when run_season drives the world alone
    day: date                    # the next day to run
    season: SeasonState          # fixtures left, gate table, tables so far, results
    decisions: dict[str, Any] = field(default_factory=dict)   # your choices, by decision id
    pending: list[DecisionPoint] = field(default_factory=list)  # decisions waiting for you
    history: list[SeasonSummary] = field(default_factory=list)  # one per finished season
    seed: int | None = None      # the seed new_game used, for the saves table
    preseason: bool = False      # BM.7a: a new game's June, before season 1, for its decisions


def season_game(world: World, ledger: list[Entry], rng: Generator,
                club_id: str | None = None) -> Game:
    """A Game at the first day of the world's current season, not yet started."""
    return Game(world=world, ledger=ledger, rng=rng, club_id=club_id,
                day=season_days(world)[0], season=SeasonState(world.season_year))


def _start_season(game: Game) -> None:
    """First day: build the schedule and the gate table, deposit the media pool, and post the
    owner figures if no rollover has (season 1)."""
    world, st = game.world, game.season
    st.result = SeasonResult(season_year=world.season_year)
    st.ledger_start = len(game.ledger)
    for fx in build_schedule(world, game.rng):
        st.fixtures_left.setdefault(fx.date, []).append(fx)
    st.gate = GateTable(world)
    st.last_day = season_days(world)[-1]
    st.playoffs_on, st.settle_on = playoff_start(world), settlement_day(world)
    deposit_media(world, game.ledger, game.day)
    if world.figures_posted != world.season_year:   # season 1: no rollover posted them (BM.7a)
        post_owner_figures(world, game.ledger, game.day)
        world.figures_posted = world.season_year
    st.ranks = budget_ranks(world)
    st.started = True


def preseason_days(world: World) -> list[date]:
    """A new game's June before season 1: settlement day of the start year to the day before
    the season starts (BM.7a)."""
    cal = world.config["calendar"]
    first = _season_date(cal["settlement_day"], world.season_year - 1, cal["season_start"])
    return [first + timedelta(n) for n in range((season_days(world)[0] - first).days)]


def _preseason_day(game: Game) -> None:
    """One day of the June before season 1: nothing is played or paid. On its last day your
    June decisions take effect: next season's owner figures (yours as chosen, a dividend capped
    at cash) and objectives are set again, as a rollover would; season 1 posts the figures when
    it starts (BM.7a). Season 1's squad came from the last off-screen window."""
    world, day = game.world, game.day
    if day == preseason_days(world)[-1]:
        set_owner_figures(world)
        set_objectives(world)
        game.preseason = False
        game.season.raised = []             # season 1's own June points are still to come
    game.day = day + timedelta(1)
    return None


def step_day(game: Game) -> SeasonResult | None:
    """Run one Phase A day. On the season's last day, run the rollover, leave the next
    season's state ready to start, and return the finished season's result."""
    world, ledger, rng, day, st = game.world, game.ledger, game.rng, game.day, game.season
    if st.season_year != world.season_year:
        raise ValueError(f"season state {st.season_year} does not match world {world.season_year}")
    if game.preseason:
        return _preseason_day(game)
    if not st.started:
        first = season_days(world)[0]
        if day != first:
            raise ValueError(f"season {st.season_year} must start on {first}, not {day}")
        _start_season(game)
    elif day > st.last_day:
        raise ValueError(f"{day} is after the last day of season {st.season_year}")
    result = st.result
    result.staff_changes += run_firings(world, ledger, day, rng)   # firings due today (BM.5)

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
        season_pool = list(world.tier4_pool)          # the grassroots fund's clubs
        result.movement = move_clubs(world, result.tables, result.playoffs["promotion"], rng)
        settle_media(world, ledger, result.tables, season_pool)
        entries = ledger[st.ledger_start:]
        profits = {r.club_id: season_profit(r.club_id, entries)
                   for rows in result.tables.values() for r in rows}
        result.objectives = season_confidence(world, result, profits)
        check_firings(world, {f"{t} {d}": rows for (t, d), rows in sorted(result.tables.items())},
                      st.ranks, day + timedelta(1))
    if (day + timedelta(1)).day == 1:                 # month end: owners take stock (BM.5)
        tables = st.gate.tables()
        monthly_confidence(world, tables, st.month_base, st.ranks)
        check_firings(world, tables, st.ranks, day + timedelta(1))
        st.month_base = {c: (r.points, r.played) for c, r in st.gate.rows.items()}

    game.day = day + timedelta(1)
    if day != st.last_day:
        return None
    st.closing_cash = {cid: c.cash_cents for cid, c in sorted(world.clubs.items())}
    roll_over(world, ledger, rng)
    result.owner_changes = list(world.last_sales)
    new = ledger[st.ledger_start:]
    result.end_cash = {cid: c.cash_cents for cid, c in sorted(world.clubs.items())}
    result.league_cash_cents = world.league_cash_cents
    result.ledger_entries = len(new)
    result.ledger_total_cents = sum(e.cents for e in new)
    result.players_digest = _players_digest(world)
    game.season = SeasonState(world.season_year)
    return result


# --- the owner's game (B0.2) ------------------------------------------------------------------

@dataclass(frozen=True)
class Event:
    """Something the interface shows: a result, a move, a signing, a decision, a season end."""
    day: date
    kind: str      # "result", "movement", "joined", "left", "decision", "season_end"
    text: str
    data: dict = field(default_factory=dict)


def new_game(data_dir: Path, seed: int, start_year: int, club_id: str) -> Game:
    """A new world from one seed, with you owning club_id; travel policy on Auto. The game
    starts on settlement day of the start year, so season 1's budget and objective are yours
    to decide (BM.7a)."""
    rng = np.random.default_rng(seed)
    world = load_world(data_dir, start_year, rng)
    if not any(club_id in lg.club_ids for lg in world.leagues):
        raise ValueError(f"{club_id!r} is not a club in a league")
    game = season_game(world, [], rng, club_id)
    game.seed = seed
    game.preseason, game.day = True, preseason_days(world)[0]   # June: season 1's decisions
    world.clubs[club_id].owner.yours = True       # never sold; asks before firing (BM.5)
    for decision_id, dtype in REGISTRY.items():
        if dtype.standing:
            decide(game, decision_id, dict(AUTO))
    _raise_points(game)                     # season 1's budget and objective, waiting at once
    return game


def decide(game: Game, decision_id: str, choice: dict) -> None:
    """Validate a choice (or Auto), apply it, store it and clear its pending point."""
    dtype = REGISTRY.get(decision_id)
    if dtype is None:
        raise ValueError(f"unknown decision {decision_id!r}")
    points = [p for p in game.pending if p.decision_id == decision_id]
    if not dtype.standing and not dtype.anytime and not points:
        raise ValueError(f"no {decision_id} decision is waiting")
    effective = resolve(game, decision_id, choice)
    dtype.validate(game, effective)
    dtype.apply(game, effective)
    game.decisions[decision_id] = dict(choice)
    game.pending = [p for p in game.pending if p.decision_id != decision_id]


def _raise_points(game: Game) -> list[Event]:
    """Raise every decision point due to appear before game.day runs, after bringing any
    waiting point's context up to date."""
    refresh_points(game)
    events = []
    for decision_id, dtype in REGISTRY.items():
        point = dtype.point(game)
        if point is not None:
            game.pending.append(point)
            game.season.raised.append(decision_id)
            events.append(Event(game.day, "decision", f"Decision needed: {decision_id}, due {point.due}",
                                {"decision_id": decision_id, "due": point.due}))
    return events


def _blocked(game: Game) -> bool:
    return any(p.due <= game.day for p in game.pending)


def _name(world: World, cid: str) -> str:
    identity = world.clubs[cid].identity
    return identity.name if identity else cid


def _day_events(game: Game, before_played: int, squad_before: dict[str, str], st: SeasonState,
                day: date, result: SeasonResult | None) -> list[Event]:
    """Your club's results, movement and window changes from the day just run."""
    world, cid, events = game.world, game.club_id, []
    played = list(st.result.fixtures[before_played:])
    if day == st.playoffs_on:
        played += [f for po in st.result.playoffs.values() for f in po.fixtures]
    for f in sorted(played, key=lambda f: (f.date, f.fixture_id)):
        if cid in (f.home_id, f.away_id):
            events.append(Event(f.date, "result", f"{_name(world, f.home_id)} {f.home_goals}-"
                                f"{f.away_goals} {_name(world, f.away_id)}", {"fixture": f}))
    if day == st.settle_on and st.result.movement:
        mv = st.result.movement
        for kind, moves in (("promoted", mv.promoted), ("relegated", mv.relegated)):
            for c, tier, division in moves:
                if c == cid:
                    events.append(Event(day, "movement", f"{kind.title()} to Tier {tier} {division}",
                                        {"kind": kind, "tier": tier, "division": division}))
    if result is not None:
        after = {p.player_id: p.name for p in squad_of(cid, world)}
        for pid in sorted(after.keys() - squad_before.keys()):
            events.append(Event(day, "joined", f"{after[pid] or pid} joined", {"player_id": pid}))
        for pid in sorted(squad_before.keys() - after.keys()):
            events.append(Event(day, "left", f"{squad_before[pid] or pid} left", {"player_id": pid}))
        events.append(Event(day, "season_end", f"Season {result.season_year} complete",
                            {"result": result}))
    return events


def advance(game: Game, until: str = "decision") -> list[Event]:
    """Run whole days until the target, a new decision point, or a day blocked by a due
    decision. "day" = 1 day, "week" = 7 days, "month" = to the 1st of next month,
    "season" = through the rollover, "decision" = until a point is raised or blocks."""
    if until not in UNITS:
        raise ValueError(f"until must be one of {UNITS}")
    start = game.day
    next_month = date(start.year + start.month // MONTHS_PER_YEAR,
                      start.month % MONTHS_PER_YEAR + 1, 1)
    events = _raise_points(game)
    if events:
        return events
    days_run = 0
    while not _blocked(game):
        st, day, pre = game.season, game.day, game.preseason
        before = len(st.result.fixtures) if st.started else 0
        squad = ({p.player_id: p.name for p in squad_of(game.club_id, game.world)}
                 if game.club_id and st.started and day == st.last_day else {})
        result = step_day(game)
        days_run += 1
        if game.club_id and not pre:             # nothing is played in June before season 1
            events += _day_events(game, before, squad, st, day, result)
        if result is not None:
            _close_season(game, result, st)
        new = _raise_points(game)
        events += new
        if (new or (until == "day" and days_run >= 1)
                or (until == "week" and days_run >= DAYS_PER_WEEK)
                or (until == "month" and game.day >= next_month)
                or (until == "season" and result is not None)):
            break
    return events


def summarize(game: Game, result: SeasonResult,
              closing_cash: dict[str, int]) -> SeasonSummary:
    """Your club's season: finish, title, movement, money by category, final tables."""
    world, cid = game.world, game.club_id
    tier4 = world.config["tier4"]
    tier, division, position, size, row = tier4["tier"], tier4["division"], None, 0, None
    for (t, d), table in result.tables.items():
        for i, r in enumerate(table):
            if r.club_id == cid:
                tier, division, position, size, row = t, d, i + 1, len(table), r
    money: dict[str, int] = {}
    revenue = owner = profit = cover = 0
    for e in game.ledger:
        if e.account != cid or season_of(e.day, world) != result.season_year:
            continue
        money[e.cat.value] = money.get(e.cat.value, 0) + e.cents
        if e.cat in OWNER_CATS:
            owner += e.cents
            cover += e.cents if e.memo == COVER_MEMO else 0
            continue
        profit += e.cents
        if e.cat in REVENUE_CATS and e.cents > 0:
            revenue += e.cents
    mv = result.movement
    moves = {"promoted": list(mv.promoted), "relegated": list(mv.relegated)} if mv else {}
    movement = next((k for k, lst in moves.items() if any(c == cid for c, _, _ in lst)), None)
    title = result.playoffs.get("title")
    promo = result.playoffs.get("promotion")
    club = world.clubs[cid]
    return SeasonSummary(
        season_year=result.season_year, club_id=cid, tier=tier, division=division,
        position=position, league_size=size, row=row,
        champion_id=title.winner_id if title else None,
        title=bool(title and title.winner_id == cid), movement=movement,
        new_tier=club.tier, new_division=club.division, money=dict(sorted(money.items())),
        revenue_cents=revenue, owner_cents=owner, profit_cents=profit,
        end_cash_cents=closing_cash[cid],
        tables={f"{t} {d}": list(table) for (t, d), table in sorted(result.tables.items())},
        title_rounds=list(title.rounds) if title else [],
        promotion_rounds=list(promo.rounds) if promo else [],
        moves=moves, figure_cents=owner - cover, cover_cents=cover)


def owner_money_cents(game: Game, year: int | None = None) -> tuple[int, int]:
    """Your owner money so far in a season (default: this one): (figure, cover). The figure is
    what posted as investment (+) or dividend (-); cover is the automatic top-up (BM.7a)."""
    world, year = game.world, game.world.season_year if year is None else year
    figure = cover = 0
    for e in game.ledger:
        if e.account == game.club_id and e.cat in OWNER_CATS and season_of(e.day, world) == year:
            if e.memo == COVER_MEMO:
                cover += e.cents
            else:
                figure += e.cents
    return figure, cover


def _close_season(game: Game, result: SeasonResult, finished: SeasonState) -> None:
    """Season end in a Game: record your club's summary, then keep only the new season's
    ledger entries (the rollover window's are dated in it)."""
    if game.club_id:
        game.history.append(summarize(game, result, finished.closing_cash))
    year = game.world.season_year
    game.ledger = [e for e in game.ledger if season_of(e.day, game.world) >= year]
