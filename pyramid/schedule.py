"""Module 3: double round-robin fixtures and match dates.

Spec: docs/phase_a_spec.md, section "Module 3: fixture scheduler".
"""

from __future__ import annotations

import calendar as _calendar
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import TYPE_CHECKING

from numpy.random import Generator

if TYPE_CHECKING:
    from pyramid.world import World

DAYS_PER_WEEK = 7


@dataclass
class Fixture:
    fixture_id: str
    tier: int
    division: str
    round: int
    date: date
    home_id: str
    away_id: str
    home_goals: int | None = None
    away_goals: int | None = None


# --- round-robin ------------------------------------------------------------------

def _circle_rounds(n: int) -> list[list[tuple[int, int]]]:
    """Single round-robin on slots 0..n-1 by the circle method, venues alternating."""
    m = n - 1
    rounds = []
    for r in range(m):
        pairs = [(r, m) if r % 2 == 0 else (m, r)]
        for k in range(1, n // 2):
            a, b = (r + k) % m, (r - k) % m
            pairs.append((a, b) if k % 2 == 1 else (b, a))
        rounds.append(pairs)
    return rounds


def _mirror(rounds: list[list[tuple[int, int]]]) -> list[list[tuple[int, int]]]:
    return rounds + [[(a, h) for h, a in r] for r in rounds]


def longest_venue_run(rounds: list[list[tuple[str, str]]] | list[list[tuple[int, int]]]) -> int:
    """Longest run of consecutive home (or away) matches by any club."""
    venues: dict = {}
    for r in rounds:
        for h, a in r:
            venues.setdefault(h, []).append(True)
            venues.setdefault(a, []).append(False)
    worst = 0
    for seq in venues.values():
        run = 0
        for i, v in enumerate(seq):
            run = run + 1 if i and v == seq[i - 1] else 1
            worst = max(worst, run)
    return worst


@lru_cache(maxsize=None)
def _slot_schedule(n: int, max_run: int) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Double round-robin on slots, with the first round order that keeps venue runs <= max_run."""
    base = _circle_rounds(n)
    for start in range(len(base)):
        rotated = base[start:] + base[:start]
        double = _mirror(rotated)
        if longest_venue_run(double) <= max_run:
            return tuple(tuple(r) for r in double)
    raise ValueError(f"No round order keeps venue runs to {max_run} for {n} clubs")


def round_robin(club_ids: list[str], rng: Generator, *, max_run: int) -> list[list[tuple[str, str]]]:
    """Double round-robin as rounds of (home, away); club order shuffled by the seed.

    max_run is [calendar].max_same_venue_run: the longest home or away streak allowed.
    """
    n = len(club_ids)
    if n < 2 or n % 2:
        raise ValueError(f"round_robin needs an even number of clubs (>= 2), got {n}")
    order = [club_ids[int(i)] for i in rng.permutation(n)]
    return [[(order[h], order[a]) for h, a in r] for r in _slot_schedule(n, max_run)]


# --- dates ---------------------------------------------------------------------------

def _weekday(name: str) -> int:
    return list(_calendar.day_name).index(name)


def _season_date(mm_dd: str, season_year: int, season_start: str) -> date:
    """A month-day in the season that starts on season_start of season_year."""
    month, day = (int(x) for x in mm_dd.split("-"))
    start_month, start_day = (int(x) for x in season_start.split("-"))
    year = season_year if (month, day) >= (start_month, start_day) else season_year + 1
    return date(year, month, day)


def assign_dates(n_rounds: int, season_year: int, calendar: dict) -> list[date]:
    """One date per round: matchdays from league_start to league_end outside the winter
    break, spare matchdays spread evenly, extra rounds on evenly spaced midweek days."""
    def d(key: str) -> date:
        return _season_date(calendar[key], season_year, calendar["season_start"])

    start, end = d("league_start"), d("league_end")
    break_start, break_end = d("break_start"), d("break_end")

    def playable(day: date) -> bool:
        return start <= day <= end and not (break_start <= day <= break_end)

    first = start + timedelta((_weekday(calendar["matchday"]) - start.weekday()) % DAYS_PER_WEEK)
    weekends = []
    day = first
    while day <= end:
        if playable(day):
            weekends.append(day)
        day += timedelta(DAYS_PER_WEEK)
    n_weekends = len(weekends)

    if n_rounds <= n_weekends:
        if n_rounds == 1:
            return [weekends[0]]
        picks = [round(i * (n_weekends - 1) / (n_rounds - 1)) for i in range(n_rounds)]
        return [weekends[i] for i in picks]

    n_midweek = n_rounds - n_weekends
    if n_midweek > calendar["tier1_midweek_rounds"]:
        raise ValueError(
            f"{n_rounds} rounds need {n_midweek} midweek rounds; "
            f"calendar allows {calendar['tier1_midweek_rounds']}"
        )
    offset = timedelta((_weekday(calendar["midweek_day"]) - first.weekday()) % DAYS_PER_WEEK)

    def midweek_after(i: int) -> date | None:
        """The midweek day between weekend i and weekend i+1, if playable and in one week."""
        if not 0 <= i < n_weekends - 1:
            return None
        mid = weekends[i] + offset
        return mid if playable(mid) and mid < weekends[i + 1] else None

    chosen: set[int] = set()
    for k in range(1, n_midweek + 1):
        target = round(k * n_weekends / (n_midweek + 1)) - 1
        for step in range(n_weekends):
            hit = next((i for i in (target + step, target - step)
                        if i not in chosen and midweek_after(i) is not None), None)
            if hit is not None:
                chosen.add(hit)
                break
        else:
            raise ValueError("No playable midweek date left")
    return sorted(weekends + [midweek_after(i) for i in chosen])


# --- whole schedule ----------------------------------------------------------------

def build_schedule(world: World, rng: Generator) -> list[Fixture]:
    """Every league's double round-robin, dated, in league order then round order."""
    fixtures: list[Fixture] = []
    for lg in world.leagues:
        rounds = round_robin(lg.club_ids, rng,
                             max_run=world.config["calendar"]["max_same_venue_run"])
        dates = assign_dates(len(rounds), world.season_year, world.config["calendar"])
        for r, (pairs, day) in enumerate(zip(rounds, dates, strict=True), start=1):
            for m, (home, away) in enumerate(pairs, start=1):
                fixtures.append(Fixture(
                    fixture_id=f"{world.season_year}-T{lg.tier}-{lg.division}-R{r:02d}-M{m:02d}",
                    tier=lg.tier, division=lg.division, round=r, date=day,
                    home_id=home, away_id=away,
                ))
    return fixtures
