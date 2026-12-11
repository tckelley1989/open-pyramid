"""Module 7: standings, playoffs, promotion and relegation, media settlement, rollover.

Spec: docs/phase_a_spec.md, section "Module 7: season-end pass".
Constants: config.toml [movement], [playoffs], [media], [performance], [tier4], [market].
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from numpy.random import Generator

from pyramid.finance import LEAGUE, Cat, annual_media_equal_cents, post, table_score
from pyramid.match import play_knockout, play_match
from pyramid.goals import club_sales, renew_contracts, set_objectives
from pyramid.owners import post_owner_figures, set_owner_figures
from pyramid.players import _window_day, transfer_window
from pyramid.schedule import Fixture, _season_date
from pyramid.world import CENTS_PER_DOLLAR

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import League, World


@dataclass
class Row:
    club_id: str
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0


@dataclass
class PlayoffResult:
    winner_id: str | None = None
    rounds: list[list[tuple[str, str, str]]] = field(default_factory=list)   # (home, away, winner)
    fixtures: list[Fixture] = field(default_factory=list)                     # every match played


@dataclass
class Movement:
    promoted: list[tuple[str, int, str]] = field(default_factory=list)       # (club_id, new_tier, new_division)
    relegated: list[tuple[str, int, str]] = field(default_factory=list)


# --- tables ------------------------------------------------------------------------------------

def _points(gf: int, ga: int) -> int:
    return 3 if gf > ga else 1 if gf == ga else 0


def standings(fixtures: list[Fixture], league: League, rng: Generator) -> list[Row]:
    """The league table from its played fixtures, sorted by the spec's tiebreakers.

    Points, goal difference, goals scored, points between the tied clubs (a mini-league
    of all of them), then a seeded draw.
    """
    rows = {cid: Row(cid) for cid in league.club_ids}
    played = [fx for fx in fixtures
              if (fx.tier, fx.division) == (league.tier, league.division)
              and fx.home_goals is not None and fx.home_id in rows and fx.away_id in rows]
    for fx in played:
        for cid, gf, ga in ((fx.home_id, fx.home_goals, fx.away_goals),
                            (fx.away_id, fx.away_goals, fx.home_goals)):
            r = rows[cid]
            r.played += 1
            r.goals_for += gf
            r.goals_against += ga
            pts = _points(gf, ga)
            r.points += pts
            r.won += pts == 3
            r.drawn += pts == 1
            r.lost += pts == 0

    def key(r: Row) -> tuple[int, int, int]:
        return (-r.points, -(r.goals_for - r.goals_against), -r.goals_for)

    ordered = sorted(rows.values(), key=lambda r: (key(r), r.club_id))
    out: list[Row] = []
    i = 0
    while i < len(ordered):
        j = i
        while j < len(ordered) and key(ordered[j]) == key(ordered[i]):
            j += 1
        group = ordered[i:j]
        if len(group) > 1:
            group = _break_tie(group, played, rng)
        out += group
        i = j
    return out


def _break_tie(group: list[Row], played: list[Fixture], rng: Generator) -> list[Row]:
    """Points between the tied clubs, then a seeded draw over what is still level."""
    ids = {r.club_id for r in group}
    h2h = {cid: 0 for cid in ids}
    for fx in played:
        if fx.home_id in ids and fx.away_id in ids:
            h2h[fx.home_id] += _points(fx.home_goals, fx.away_goals)
            h2h[fx.away_id] += _points(fx.away_goals, fx.home_goals)
    by_h2h = sorted(group, key=lambda r: (-h2h[r.club_id], r.club_id))
    out: list[Row] = []
    i = 0
    while i < len(by_h2h):
        j = i
        while j < len(by_h2h) and h2h[by_h2h[j].club_id] == h2h[by_h2h[i].club_id]:
            j += 1
        level = by_h2h[i:j]
        if len(level) > 1:
            level = [level[int(k)] for k in rng.permutation(len(level))]
        out += level
        i = j
    return out


# --- playoffs ------------------------------------------------------------------------------------

def bracket_order(n: int) -> list[int]:
    """Seeds in bracket order, so 1 and 2 can only meet in the final: 8 -> 1,8,4,5,2,7,3,6."""
    order = [1]
    while len(order) < n:
        size = 2 * len(order)
        order = [s for seed in order for s in (seed, size + 1 - seed)]
    return order


class _Playoff:
    """Plays and records playoff matches for one PlayoffResult."""

    def __init__(self, world: World, rng: Generator, tier: int, label: str) -> None:
        self.world, self.rng, self.tier, self.label = world, rng, tier, label
        self.result = PlayoffResult()

    def _day(self, key: str):
        cal = self.world.config["calendar"]
        return _season_date(self.world.config["playoffs"][key], self.world.season_year,
                            cal["season_start"])

    def _play(self, rnd: int, tag: str, home: str, away: str, day_key: str) -> Fixture:
        fx = Fixture(f"{self.world.season_year}-{self.label}-{tag}", self.tier, self.label,
                     rnd, self._day(day_key), home, away)
        fx = play_match(fx, self.world, self.rng)
        self.result.fixtures.append(fx)
        return fx

    def single(self, rnd: int, tag: str, home: str, away: str, day_key: str) -> str:
        fx = self._play(rnd, tag, home, away, day_key)
        winner = play_knockout(fx, self.world, self.rng)
        self._record(rnd, (home, away, winner))
        return winner

    def two_legs(self, rnd: int, tag: str, host2: str, host1: str, day1: str, day2: str) -> str:
        """host1 is at home first; host2 hosts the second leg and any penalties."""
        leg1 = self._play(rnd, f"{tag}-L1", host1, host2, day1)
        leg2 = self._play(rnd, f"{tag}-L2", host2, host1, day2)
        winner = play_knockout(leg2, self.world, self.rng, first_leg=leg1)
        self._record(rnd, (host2, host1, winner))
        return winner

    def _record(self, rnd: int, entry: tuple[str, str, str]) -> None:
        while len(self.result.rounds) < rnd:
            self.result.rounds.append([])
        self.result.rounds[rnd - 1].append(entry)


def title_playoff(table: list[Row], world: World, rng: Generator) -> PlayoffResult:
    """Tier 1 top 8: two-leg quarterfinals, single-match semifinals and final at the higher seed."""
    n = world.config["movement"]["title_playoff_clubs"]
    seed_of = {r.club_id: i + 1 for i, r in enumerate(table[:n])}
    club_of = {s: c for c, s in seed_of.items()}
    po = _Playoff(world, rng, 1, "Title")
    order = bracket_order(n)
    alive = []
    for k in range(0, n, 2):
        hi, lo = sorted((order[k], order[k + 1]))
        alive.append(po.two_legs(1, f"QF{k // 2 + 1}", club_of[hi], club_of[lo],
                                 "title_qf_leg1", "title_qf_leg2"))
    rnd = 2
    while len(alive) > 1:
        day = "title_final" if len(alive) == 2 else "title_sf"
        tag = "F" if len(alive) == 2 else "SF"
        nxt = []
        for k in range(0, len(alive), 2):
            home, away = sorted(alive[k:k + 2], key=lambda c: seed_of[c])
            nxt.append(po.single(rnd, f"{tag}{k // 2 + 1}", home, away, day))
        alive, rnd = nxt, rnd + 1
    po.result.winner_id = alive[0]
    return po.result


def _tables_for(tables: dict, tier: int, world: World) -> list[tuple[str, list[Row]]]:
    divisions = world.config["pyramid"]["divisions"][tier - 1]
    return [(d, tables[(tier, d)]) for d in divisions]


def promotion_playoffs(world: World, tables: dict, rng: Generator) -> PlayoffResult:
    """Tier 2 playoff (2nd-5th each conference), then its winner against Tier 1's 18th over
    two legs. winner_id is the club that plays in Tier 1 next season."""
    mv = world.config["movement"]
    lo_pos, hi_pos = mv["t2_playoff_positions"]
    n = hi_pos - lo_pos + 1
    po = _Playoff(world, rng, 2, "Playoff")
    finalists: list[tuple[int, Row]] = []
    for conf, table in _tables_for(tables, 2, world):
        seeds = table[lo_pos - 1:hi_pos]
        pos_of = {r.club_id: lo_pos + i for i, r in enumerate(seeds)}
        club_at = {lo_pos + i: r.club_id for i, r in enumerate(seeds)}
        order = [lo_pos - 1 + s for s in bracket_order(n)]
        alive = []
        for k in range(0, n, 2):
            hi, lo = sorted((order[k], order[k + 1]))
            alive.append(po.single(1, f"{conf}-SF{k // 2 + 1}", club_at[hi], club_at[lo], "t2_sf"))
        home, away = sorted(alive, key=lambda c: pos_of[c])
        winner = po.single(2, f"{conf}-CF", home, away, "t2_conference_final")
        finalists.append((pos_of[winner], next(r for r in table if r.club_id == winner)))

    def rank(item: tuple[int, Row]) -> tuple[int, int, int, int]:
        pos, r = item
        return (pos, -r.points, -(r.goals_for - r.goals_against), -r.goals_for)

    a, b = finalists
    if rank(a) == rank(b):
        a, b = (finalists[int(i)] for i in rng.permutation(2))   # seeded draw for the host
    else:
        a, b = sorted(finalists, key=rank)
    t2_winner = po.single(3, "F", a[1].club_id, b[1].club_id, "t2_final")

    t1_table = tables[(1, world.config["pyramid"]["divisions"][0][0])]
    t1_club = t1_table[len(t1_table) - mv["t1_relegated"] - 1].club_id
    po.tier = 1
    po.label = "Promotion"
    winner = po.two_legs(4, "T1T2", t1_club, t2_winner, "promotion_leg1", "promotion_leg2")
    po.result.winner_id = winner
    return po.result


# --- movement ----------------------------------------------------------------------------------------

def _pool_lottery(world: World, rng: Generator) -> list[str]:
    """Pool clubs that rise: one per Tier 3 region where possible, weighted by
    (attack + defense) / 2; any remaining picks from the whole pool."""
    n = world.config["tier4"]["promoted_per_season"]
    regions = world.config["pyramid"]["divisions"][2]
    pool = sorted(world.tier4_pool)
    picked: list[str] = []

    def draw(candidates: list[str]) -> str:
        weights = [(world.clubs[c].attack + world.clubs[c].defense) / 2 for c in candidates]
        total = sum(weights)
        return candidates[int(rng.choice(len(candidates), p=[w / total for w in weights]))]

    for region in regions:
        if len(picked) == n:
            break
        candidates = [c for c in pool if c not in picked
                      and world.state_divisions[world.clubs[c].state][1] == region]
        if candidates:
            picked.append(draw(candidates))
    while len(picked) < n:
        candidates = [c for c in pool if c not in picked]
        if not candidates:
            raise ValueError("Tier 4 pool has too few clubs to promote")
        picked.append(draw(candidates))
    return picked


def _home_division(state: str, tier: int, world: World) -> str:
    if tier == 1:
        return world.config["pyramid"]["divisions"][0][0]
    conference, region = world.state_divisions[state]
    return conference if tier == 2 else region


def _rebalance(world: World, tier: int) -> None:
    """Oversized divisions give their club closest to an undersized division's centroid."""
    divisions = world.config["pyramid"]["divisions"][tier - 1]
    size = world.config["pyramid"]["league_sizes"][tier - 1]

    def members(d: str) -> list[str]:
        return sorted(c for c, club in world.clubs.items() if (club.tier, club.division) == (tier, d))

    while True:
        over = [d for d in divisions if len(members(d)) > size]
        under = [d for d in divisions if len(members(d)) < size]
        if not over:
            return
        if not under:
            raise ValueError(f"Tier {tier} has too many clubs")
        target = under[0]
        ids = members(target)
        lat = sum(world.clubs[c].lat for c in ids) / len(ids) if ids else 0.0
        lon = sum(world.clubs[c].lon for c in ids) / len(ids) if ids else 0.0
        mover = min(members(over[0]), key=lambda c: (
            (world.clubs[c].lat - lat) ** 2 + (world.clubs[c].lon - lon) ** 2, c))
        world.clubs[mover].division = target


def move_clubs(world: World, tables: dict, playoffs: PlayoffResult, rng: Generator) -> Movement:
    """Promote and relegate between Tiers 1-3 and the Tier 4 pool, reassign divisions,
    update club standing, release relegated pool clubs' squads."""
    mv, perf, cfg4 = world.config["movement"], world.config["performance"], world.config["tier4"]
    t1_div = world.config["pyramid"]["divisions"][0][0]
    t1 = [r.club_id for r in tables[(1, t1_div)]]
    playoff_spot = t1[len(t1) - mv["t1_relegated"] - 1]

    down1 = t1[len(t1) - mv["t1_relegated"]:]
    up2: list[str] = []
    down2: list[str] = []
    for _, table in _tables_for(tables, 2, world):
        ids = [r.club_id for r in table]
        up2 += ids[:mv["t2_promoted_per_conference"]]
        down2 += ids[len(ids) - mv["t2_relegated_per_conference"]:]
    if playoffs.winner_id != playoff_spot:
        down1.append(playoff_spot)
        up2.append(playoffs.winner_id)
    up3: list[str] = []
    down3: list[str] = []
    for _, table in _tables_for(tables, 3, world):
        ids = [r.club_id for r in table]
        up3 += ids[:mv["t3_promoted_per_division"]]
        down3 += ids[len(ids) - mv["t3_relegated_per_division"]:]
    up4 = _pool_lottery(world, rng)

    # Finish scores for standing, before anyone moves.
    finish: dict[str, float] = {}
    for (_, _), table in sorted(tables.items()):
        for pos, r in enumerate(table, start=1):
            finish[r.club_id] = table_score(pos, len(table))
    for cid in up2 + up3 + up4:
        finish[cid] = perf["promoted_finish_score"]
    for cid in down1 + down2 + down3:
        finish[cid] = perf["relegated_finish_score"]
    for cid in sorted(finish):
        club = world.clubs[cid]
        club.standing = (perf["standing_last_season"] * finish[cid]
                         + perf["standing_carryover"] * club.standing)

    new_tier: dict[str, int] = {}
    for movers, tier in ((up2, 1), (down1, 2), (up3, 2), (down2, 3), (up4, 3),
                         (down3, cfg4["tier"])):
        for cid in movers:
            new_tier[cid] = tier
    for cid in sorted(new_tier):
        club = world.clubs[cid]
        club.tier = new_tier[cid]
        if club.tier == cfg4["tier"]:
            club.division = cfg4["division"]
            for p in world.players.values():
                if p.club_id == cid:
                    p.club_id, p.wage_cents = None, 0
        else:
            club.division = _home_division(club.state, club.tier, world)
    for tier in (2, 3):
        _rebalance(world, tier)

    for lg in world.leagues:
        lg.club_ids = sorted(c for c, club in world.clubs.items()
                             if (club.tier, club.division) == (lg.tier, lg.division))
    world.tier4_pool = sorted(c for c, club in world.clubs.items() if club.tier == cfg4["tier"])

    out = Movement()
    for cid in sorted(new_tier):
        club = world.clubs[cid]
        target = out.promoted if cid in up2 + up3 + up4 else out.relegated
        target.append((cid, club.tier, club.division))
    return out


# --- settlement ------------------------------------------------------------------------------------------

def _split(total: int, weights: list[float]) -> list[int]:
    """Whole cents in proportion to weights, summing exactly to total (largest remainder)."""
    wsum = sum(weights)
    exact = [total * w / wsum for w in weights]
    parts = [int(x // 1) for x in exact]
    left = total - sum(parts)
    for i in sorted(range(len(weights)), key=lambda i: (-(exact[i] - parts[i]), i))[:left]:
        parts[i] += 1
    return parts


def settle_media(world: World, ledger: list[Entry], tables: dict, season_pool: list[str]) -> None:
    """June 1: parachutes, Tier 1 broadcast (equal) and merit (20 shares for 1st down to 1),
    and the grassroots fund to season_pool, the clubs that spent the season in the Tier 4
    pool (taken before move_clubs). Parachutes are funded from the merit pot, which takes
    whatever is left in the league account, so the pool pays out exactly."""
    media = world.config["media"]
    day = _season_date(world.config["calendar"]["settlement_day"], world.season_year,
                       world.config["calendar"]["season_start"])
    t1_div = world.config["pyramid"]["divisions"][0][0]
    t1 = [r.club_id for r in tables[(1, t1_div)]]
    pool_cents = media["pool"] * CENTS_PER_DOLLAR
    t1_share = pool_cents * media["tier_shares"][0]
    broadcast = round(t1_share * media["tier1_split"]["broadcast"])
    grassroots = round(pool_cents * media["tier_shares"][3])
    equal = annual_media_equal_cents(1, world.config)

    def pay(cid: str, cat: Cat, cents: int, memo: str) -> None:
        post(world, ledger, LEAGUE, day, cat, -cents, f"{memo} to {cid}")
        post(world, ledger, cid, day, cat, cents, memo)

    # Parachutes already running are paid for the season just spent below Tier 1.
    chutes: list[tuple[str, int]] = []
    for cid in sorted(world.parachutes):
        rates = world.parachutes[cid]
        chutes.append((cid, round(rates[0] * equal)))
        rest = rates[1:]
        if rest and world.clubs[cid].tier != 1:
            world.parachutes[cid] = rest
        else:
            del world.parachutes[cid]
    for cid in t1:
        if world.clubs[cid].tier != 1:
            world.parachutes[cid] = list(media["parachute_rates"][media["parachute"]])

    merit = world.league_cash_cents - broadcast - grassroots - sum(c for _, c in chutes)
    if merit < 0:
        raise ValueError(f"league account cannot fund settlement (merit pot {merit})")
    for cid, cents in chutes:
        pay(cid, Cat.PARACHUTE, cents, "parachute")
    for cid, cents in zip(t1, _split(broadcast, [1.0] * len(t1))):
        pay(cid, Cat.BROADCAST, cents, "broadcast share")
    n = len(t1)
    for cid, cents in zip(t1, _split(merit, [float(n - i) for i in range(n)])):
        pay(cid, Cat.MERIT, cents, "merit")
    pool = sorted(season_pool)
    for cid, cents in zip(pool, _split(grassroots, [1.0] * len(pool))):
        pay(cid, Cat.GRASSROOTS, cents, "grassroots fund")


# --- rollover ------------------------------------------------------------------------------------------

def recompute_market_shares(world: World) -> None:
    """share = (club weight / weights in its metro)^share_exponent; pool clubs weigh 0."""
    m = world.config["market"]
    weights = {cid: (m["tier_weights"][c.tier - 1] if c.tier <= len(m["tier_weights"]) else 0)
               for cid, c in world.clubs.items()}
    totals: dict[str, float] = {}
    for cid, c in world.clubs.items():
        totals[c.metro] = totals.get(c.metro, 0) + weights[cid]
    for cid, c in world.clubs.items():
        total = totals[c.metro]
        c.market_share = (weights[cid] / total) ** m["share_exponent"] if weights[cid] else 0.0


def roll_over(world: World, ledger: list[Entry], rng: Generator) -> None:
    """New year, recompute market shares, club sales, contract renewals, owner figures (set and
    posted) and objectives, then the transfer window (which re-rates clubs)."""
    world.season_year += 1
    recompute_market_shares(world)
    world.last_sales = club_sales(world, rng)     # Ruling 5: before owner figures are set
    renew_contracts(world, rng)
    set_owner_figures(world)          # next season's owner figures shape the window's budgets
    set_objectives(world)             # from type and the fans' expectation (budget rank)
    # BM.7a: the figures post now, out of June 30 cash, so an investment funds the window and
    # a dividend isn't spent by it first. Dated the window's day, the new season's first.
    post_owner_figures(world, ledger, _window_day(world))
    world.figures_posted = world.season_year
    transfer_window(world, ledger, rng)
