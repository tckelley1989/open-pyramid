"""Printed tables and CSV/SQLite outputs.

Spec: docs/phase_a_spec.md, section "The simulation loop".
Constants: config.toml [report], [tier4], [calendar].
"""

from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from pyramid.finance import LEAGUE, Cat
from pyramid.world import CENTS_PER_DOLLAR

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.sim import SeasonResult
    from pyramid.world import World

REVENUE_CATS = {Cat.MATCHDAY, Cat.MEDIA, Cat.MERIT, Cat.BROADCAST, Cat.PARACHUTE,
                Cat.GRASSROOTS, Cat.COMMERCIAL, Cat.OTHER, Cat.TRANSFER}


# --- helpers ---------------------------------------------------------------------------------------

def season_of(day: date, world: World) -> int:
    """The season year a date falls in (seasons start on [calendar] season_start)."""
    month, dom = (int(x) for x in world.config["calendar"]["season_start"].split("-"))
    return day.year if (day.month, day.day) >= (month, dom) else day.year - 1


def season_tiers(result: SeasonResult, world: World) -> dict[str, int]:
    """Each club's tier during the season: its league table's tier, else the Tier 4 pool."""
    tiers = {cid: world.config["tier4"]["tier"] for cid in world.clubs}
    for (tier, _), table in result.tables.items():
        for r in table:
            tiers[r.club_id] = tier
    return tiers


def club_season_money(result: SeasonResult, world: World,
                      ledger: list[Entry]) -> dict[str, dict[str, int]]:
    """Per club for the season: revenue, owner money (equity in less dividends out) and profit
    (all entries but owner money)."""
    money: dict[str, dict[str, int]] = defaultdict(lambda: {"revenue": 0, "owner": 0, "profit": 0})
    for e in ledger:
        if e.account == LEAGUE or season_of(e.day, world) != result.season_year:
            continue
        m = money[e.account]
        if e.cat in (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND):
            m["owner"] += e.cents
            continue
        m["profit"] += e.cents
        if e.cat in REVENUE_CATS and e.cents > 0:
            m["revenue"] += e.cents
    return money


def _name(cid: str, world: World) -> str:
    identity = world.clubs[cid].identity
    return identity.name if identity else cid


def _dollars(cents: int) -> str:
    return f"${cents / CENTS_PER_DOLLAR:,.0f}"


def _table_lines(table: list, world: World, limit: int | None = None) -> list[str]:
    lines = [f"  {'#':>2}  {'Club':<32} {'P':>3} {'W':>3} {'D':>3} {'L':>3} {'GF':>4} {'GA':>4} {'Pts':>4}"]
    for pos, r in enumerate(table[:limit], 1):
        lines.append(f"  {pos:>2}  {_name(r.club_id, world):<32} {r.played:>3} {r.won:>3} "
                     f"{r.drawn:>3} {r.lost:>3} {r.goals_for:>4} {r.goals_against:>4} {r.points:>4}")
    return lines


# --- printing ----------------------------------------------------------------------------------------

def print_season(result: SeasonResult, world: World, ledger: list[Entry]) -> None:
    """Tier 1 table and title bracket, lower-league leaders, movement and finance lines."""
    cfg = world.config["report"]
    out = [f"=== Season {result.season_year}-{(result.season_year + 1) % 100:02d} ==="]
    keys = sorted(result.tables)
    top = keys[0]
    out.append(f"\nTier {top[0]} {top[1]}")
    out += _table_lines(result.tables[top], world)

    title = result.playoffs.get("title")
    if title:
        out.append("\nTitle playoff")
        for n, rnd in enumerate(title.rounds, 1):
            ties = ", ".join(f"{_name(h, world)} v {_name(a, world)} -> {_name(w, world)}"
                             for h, a, w in rnd)
            out.append(f"  Round {n}: {ties}")
        out.append(f"  Champion: {_name(title.winner_id, world)}")

    for key in keys[1:]:
        out.append(f"\nTier {key[0]} {key[1]} (top {cfg['lower_league_top']})")
        out += _table_lines(result.tables[key], world, cfg["lower_league_top"])

    promo = result.playoffs.get("promotion")
    if promo:
        h, a, w = promo.rounds[-1][0]
        out.append(f"\nPromotion tie: {_name(a, world)} v {_name(h, world)} -> {_name(w, world)}")
    if result.movement:
        out.append("\nPromoted")
        out += [f"  {_name(c, world):<32} to Tier {t} {d}" for c, t, d in result.movement.promoted]
        out.append("Relegated")
        out += [f"  {_name(c, world):<32} to Tier {t} {d}" for c, t, d in result.movement.relegated]

    money = club_season_money(result, world, ledger)
    tiers = season_tiers(result, world)
    revenue: dict[int, int] = defaultdict(int)
    owner: dict[int, int] = defaultdict(int)
    for cid, m in money.items():
        revenue[tiers[cid]] += m["revenue"]
        owner[tiers[cid]] += m["owner"]
    out.append("\nFinance")
    for tier in sorted(revenue):
        out.append(f"  Tier {tier}: revenue {_dollars(revenue[tier])}, "
                   f"owner cash injections {_dollars(owner[tier])}")
    league_clubs = sorted((cid for cid in money if tiers[cid] != world.config["tier4"]["tier"]),
                          key=lambda c: (-money[c]["profit"], c))
    n = cfg["profit_clubs"]
    out.append(f"  Most profitable")
    out += [f"    {_name(c, world):<32} {_dollars(money[c]['profit'])}" for c in league_clubs[:n]]
    out.append(f"  Least profitable")
    out += [f"    {_name(c, world):<32} {_dollars(money[c]['profit'])}"
            for c in reversed(league_clubs[-n:])]
    print("\n".join(out) + "\n")


# --- files -------------------------------------------------------------------------------------------

def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_outputs(results: list[SeasonResult], world: World, ledger: list[Entry], out_dir: Path) -> None:
    """out/standings.csv, out/fixtures.csv, out/ledger_summary.csv, out/world.sqlite."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    standings_rows, fixture_rows = [], []
    for res in results:
        moved = {}
        if res.movement:
            moved = {c: (t, d) for c, t, d in res.movement.promoted + res.movement.relegated}
        for (tier, division), table in sorted(res.tables.items()):
            for pos, r in enumerate(table, 1):
                to = moved.get(r.club_id, ("", ""))
                standings_rows.append([res.season_year, tier, division, pos, r.club_id,
                                       _name(r.club_id, world), r.played, r.won, r.drawn, r.lost,
                                       r.goals_for, r.goals_against, r.points, *to])
        tagged = [("league", f) for f in res.fixtures]
        tagged += [(name, f) for name, po in sorted(res.playoffs.items()) for f in po.fixtures]
        for comp, f in tagged:
            fixture_rows.append([res.season_year, comp, f.fixture_id, f.tier, f.division, f.round,
                                 f.date.isoformat(), f.home_id, f.away_id, f.home_goals, f.away_goals])
    _write_csv(out_dir / "standings.csv",
               ["season", "tier", "division", "position", "club_id", "club", "played", "won",
                "drawn", "lost", "goals_for", "goals_against", "points", "new_tier", "new_division"],
               standings_rows)
    _write_csv(out_dir / "fixtures.csv",
               ["season", "competition", "fixture_id", "tier", "division", "round", "date",
                "home_id", "away_id", "home_goals", "away_goals"], fixture_rows)

    sums: dict[tuple[int, str, str], int] = defaultdict(int)
    for e in ledger:
        sums[(season_of(e.day, world), e.account, e.cat.value)] += e.cents
    tiers = {res.season_year: season_tiers(res, world) for res in results}
    _write_csv(out_dir / "ledger_summary.csv", ["season", "account", "tier", "category", "cents"],
               [[s, acc, tiers.get(s, {}).get(acc, ""), cat, cents]
                for (s, acc, cat), cents in sorted(sums.items())])

    _write_sqlite(out_dir / "world.sqlite", world)


def _player_row(p) -> dict:
    """A player's fields, with preferences flattened to pref_money ... pref_home."""
    row = {k: v for k, v in asdict(p).items() if k != "pref"}
    pref = asdict(p.pref) if p.pref else {}
    row.update({f"pref_{k}": pref.get(k) for k in ("money", "time", "market", "home")})
    return row


def _write_sqlite(path: Path, world: World) -> None:
    """The world at the end of the run: meta, clubs, leagues, players."""
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        con.executemany("INSERT INTO meta VALUES (?, ?)",
                        [("season_year", str(world.season_year)),
                         ("league_cash_cents", str(world.league_cash_cents)),
                         ("next_player_id", str(world.next_player_id))])
        con.execute("""CREATE TABLE clubs (club_id TEXT PRIMARY KEY, name TEXT, short TEXT,
            nickname TEXT, ground TEXT, founded INTEGER, market TEXT, state TEXT, metro TEXT,
            metro_pop INTEGER, lat REAL, lon REAL, tier INTEGER, division TEXT,
            market_share REAL, culture REAL, standing REAL, owner_type TEXT, owner_wealth_cents INTEGER,
            owner_figure_cents INTEGER, cash_cents INTEGER,
            attack REAL, defense REAL, morale REAL)""")
        rows = []
        for cid, c in sorted(world.clubs.items()):
            i = c.identity
            rows.append((cid, i and i.name, i and i.short, i and i.nickname, i and i.ground,
                         i and i.founded, c.market, c.state, c.metro, c.metro_pop, c.lat, c.lon,
                         c.tier, c.division, c.market_share, c.culture, c.standing,
                         c.owner and c.owner.owner_type, c.owner and c.owner.wealth_cents,
                         c.owner and c.owner.figure_cents,
                         c.cash_cents, c.attack, c.defense, c.morale))
        con.executemany(f"INSERT INTO clubs VALUES ({','.join('?' * len(rows[0]))})", rows)
        con.execute("CREATE TABLE leagues (tier INTEGER, division TEXT, club_id TEXT)")
        con.executemany("INSERT INTO leagues VALUES (?, ?, ?)",
                        [(lg.tier, lg.division, cid) for lg in world.leagues for cid in lg.club_ids]
                        + [(world.config["tier4"]["tier"], world.config["tier4"]["division"], cid)
                           for cid in world.tier4_pool])
        rows = [_player_row(p) for _, p in sorted(world.players.items())]
        if rows:
            cols = list(rows[0])
            con.execute(f"CREATE TABLE players ({', '.join(cols)})")
            con.executemany(f"INSERT INTO players VALUES ({','.join('?' * len(cols))})",
                            [tuple(r.values()) for r in rows])
        con.commit()
    finally:
        con.close()
