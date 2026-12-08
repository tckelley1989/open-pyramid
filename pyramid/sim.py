"""Phase A's season runner and result hash. run_season is a loop over game.step_day.

Spec: docs/phase_a_spec.md, section "The simulation loop"; docs/phase_b_spec.md, B0.
Constants: config.toml [calendar], [playoffs], [performance].
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING

from numpy.random import Generator

from pyramid.schedule import Fixture, _season_date
from pyramid.season import Movement, PlayoffResult, Row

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
    # BM.5: owners' objectives at settlement, firings, and club sales at the rollover.
    objectives: list = field(default_factory=list)     # (club, objective, met)
    staff_changes: list = field(default_factory=list)  # (club, "coach" or "gm", day, buyout)
    owner_changes: list = field(default_factory=list)  # (club, old owner type, new owner type)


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


def _players_digest(world: World) -> str:
    rows = [(pid, p.club_id, p.ability, p.potential, p.wage_cents, p.contract_end)
            for pid, p in sorted(world.players.items())]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def run_season(world: World, ledger: list[Entry], rng: Generator) -> SeasonResult:
    """One season on the daily clock, July 1 to June 30, then the rollover into the next."""
    from pyramid.game import season_game, step_day   # game.py builds on this module

    game = season_game(world, ledger, rng)
    while (result := step_day(game)) is None:
        pass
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
