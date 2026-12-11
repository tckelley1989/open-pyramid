"""Owner goals, confidence, firing the head coach or general manager, and club sales (BM.5).

Spec: docs/phase_b_spec.md, section "BM: the market": Owner goals, fan expectations and the
head coach; Rulings 5 and 6.
Constants: config.toml [coach], [owner_sales], [movement], [edge].
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from numpy.random import Generator

from pyramid.finance import Cat, post
from pyramid.owners import BILLIONAIRE, OWNER_CATS, PRIVATE_EQUITY, draw_owner
from pyramid.precision import fix
from pyramid.staff import draw_coach, hire_gm, renew, years_left

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import Club, League, World

TITLE, TOP_HALF, SURVIVAL, PROFIT = "title_or_promotion", "top_half", "survival", "profit"


def league_of(cid: str, world: World) -> League | None:
    return next((lg for lg in world.leagues if cid in lg.club_ids), None)


def budget_ranks(world: World) -> dict[str, int]:
    """Each league club's rank by squad budget in its league (1 = biggest; ties by club_id)."""
    from pyramid.players import squad_budget_cents   # players imports this module's callers
    ranks = {}
    for lg in world.leagues:
        budgets = {c: squad_budget_cents(world.clubs[c], world) for c in lg.club_ids}
        for i, c in enumerate(sorted(lg.club_ids, key=lambda c: (-budgets[c], c)), start=1):
            ranks[c] = i
    return ranks


def places_up(tier: int, world: World) -> int:
    """Clubs that go up from (or win) a league of this tier: the champion in Tier 1."""
    mv = world.config["movement"]
    return {1: 1, 2: mv["t2_promoted_per_conference"], 3: mv["t3_promoted_per_division"]}[tier]


def fan_expectation(cid: str, world: World, ranks: dict[str, int]) -> str | None:
    """The finish the club's budget rank implies: title or promotion, top half, or survival."""
    lg = league_of(cid, world)
    if lg is None:
        return None
    r = ranks[cid]
    if r <= places_up(lg.tier, world):
        return TITLE
    return TOP_HALF if r <= len(lg.club_ids) // 2 else SURVIVAL


def owner_objective(club: Club, world: World, ranks: dict[str, int]) -> str | None:
    """An AI owner's objective by type: billionaires chase the title or promotion, private
    equity a profit, consortium and fan-owned owners the fans' expectation."""
    if league_of(club.club_id, world) is None:
        return None
    if club.owner.owner_type == BILLIONAIRE:
        return TITLE
    if club.owner.owner_type == PRIVATE_EQUITY:
        return PROFIT
    return fan_expectation(club.club_id, world, ranks)


def set_objectives(world: World) -> None:
    """June, after owner figures: next season's objective for every owner (yours: your choice,
    else the owner's own rule)."""
    ranks = budget_ranks(world)
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        if club.owner is None:
            continue
        own = owner_objective(club, world, ranks)
        chosen = club.owner.chosen_objective
        club.owner.objective = chosen if (chosen and own is not None) else own
        club.owner.chosen_objective = None


def objective_met(cid: str, objective: str, result, world: World, profit_cents: int) -> bool:
    """At settlement: title (Tier 1 champion) or promotion; a top-half finish; no relegation;
    or a season profit before owner money of at least zero."""
    if objective == PROFIT:
        return profit_cents >= 0
    table = next(rows for (t, d), rows in result.tables.items()
                 if any(r.club_id == cid for r in rows))
    position = next(i for i, r in enumerate(table, start=1) if r.club_id == cid)
    tier = next(t for (t, d), rows in result.tables.items() if any(r.club_id == cid for r in rows))
    if objective == TITLE:
        if tier == 1:
            return result.playoffs["title"].winner_id == cid
        return any(c == cid for c, _, _ in result.movement.promoted)
    if objective == TOP_HALF:
        return position <= len(table) // 2
    return not any(c == cid for c, _, _ in result.movement.relegated)


# --- confidence ------------------------------------------------------------------------------

def _scale(club: Club) -> float:
    """Patience damps every move: 2 x (1 - patience)."""
    return 2 * (1 - club.owner.patience)


def _clamp(x: float, world: World) -> float:
    """Confidence stays in 0 to 1, at fixed precision (BM.6a): it is compared with
    fire_threshold."""
    return fix(min(max(x, 0.0), 1.0), world.config)


def monthly_confidence(world: World, table: dict[str, list], month_base: dict, ranks: dict) -> None:
    """Month end: each league owner's confidence moves by confidence_step x (this month's points
    per game - the season-so-far points per game of the club at its budget rank), x 2(1 - patience)."""
    cfg = world.config["coach"]
    for key, rows in table.items():
        for r in rows:
            p0, g0 = month_base.get(r.club_id, (0, 0))
            games = r.played - g0
            if games <= 0:
                continue
            ppg = (r.points - p0) / games
            par = rows[ranks[r.club_id] - 1]
            expected = par.points / par.played if par.played else ppg
            owner = world.clubs[r.club_id].owner
            owner.confidence = _clamp(owner.confidence + cfg["confidence_step"] * (ppg - expected)
                                      * _scale(world.clubs[r.club_id]), world)


def season_confidence(world: World, result, profits: dict[str, int]) -> list[tuple[str, str, bool]]:
    """Settlement: objective met or missed moves confidence (x 2(1 - patience)) and the run of
    misses. Returns (club, objective, met) for every league club."""
    cfg, out = world.config["coach"], []
    for key, rows in sorted(result.tables.items()):
        for r in rows:
            club = world.clubs[r.club_id]
            objective = club.owner.objective
            if objective is None:
                continue
            met = objective_met(r.club_id, objective, result, world, profits.get(r.club_id, 0))
            step = cfg["objective_met"] if met else cfg["objective_missed"]
            club.owner.confidence = _clamp(club.owner.confidence + step * _scale(club), world)
            club.owner.misses = 0 if met else club.owner.misses + 1
            out.append((r.club_id, objective, met))
    return out


def season_profit(cid: str, entries: list[Entry]) -> int:
    return sum(e.cents for e in entries if e.account == cid and e.cat not in OWNER_CATS)


# --- firing ----------------------------------------------------------------------------------

def firing_target(cid: str, world: World, ranks: dict[str, int], table_rows: list) -> str:
    """Whichever is further below expectation: the general manager when the squad rates below
    the budget (rating rank - budget rank), the coach when results fall below the squad
    (points rank - rating rank). Ties: the coach."""
    ids = [r.club_id for r in table_rows]          # the league he played in this season
    rating = sorted(ids, key=lambda c: (-(world.clubs[c].attack + world.clubs[c].defense), c))
    rating_rank = rating.index(cid) + 1
    points_rank = next(i for i, r in enumerate(table_rows, start=1) if r.club_id == cid)
    gm_short = rating_rank - ranks[cid]
    coach_short = points_rank - rating_rank
    return "gm" if gm_short > coach_short else "coach"


def check_firings(world: World, tables: dict[str, list], ranks: dict[str, int], next_day: date) -> None:
    """Owners below fire_threshold fire someone at the start of next_day: AI owners by the
    rule; for your club the same choice becomes a suggestion (a decision point). A person is
    suggested once while confidence stays below the threshold: an owner back at or above it
    may suggest anyone again (BM.7a)."""
    threshold = world.config["coach"]["fire_threshold"]
    for rows in tables.values():
        for r in rows:
            owner = world.clubs[r.club_id].owner
            if owner.confidence >= threshold:
                owner.suggested = []
                continue
            if owner.fire_on or owner.suggest:
                continue
            target = firing_target(r.club_id, world, ranks, rows)
            if not owner.yours:
                owner.fire_on[target] = next_day
            elif target not in owner.suggested:
                owner.suggest[target] = next_day
                owner.suggested.append(target)


def run_firings(world: World, ledger: list[Entry], day: date, rng: Generator) -> list[tuple]:
    """Start of day: carry out every firing due today, in club_id order. The buyout (his
    remaining contract wages) posts as STAFF; a new coach or general manager is hired; a new
    coach resets the club's edge to his quality; confidence resets."""
    cfg, done = world.config["coach"], []
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        owner = club.owner
        if owner is None:
            continue
        for target in ("coach", "gm"):                 # both can go on one day (BM.7a)
            if owner.fire_on.get(target) != day:
                continue
            person = club.coach if target == "coach" else club.gm
            buyout = person.wage_cents * years_left(person, world.season_year)
            if buyout:
                post(world, ledger, cid, day, Cat.STAFF, -buyout,
                     f"{'coach' if target == 'coach' else 'general manager'} buyout")
            if target == "coach":
                club.coach = draw_coach(club.tier, world.season_year, world.config, rng)
                club.edge = club.coach.quality
            else:
                club.gm = hire_gm(club.tier, world.season_year, world.config, rng)
            owner.confidence = cfg["after_firing_confidence"]
            owner.suggested = []                      # confidence is back above the threshold
            del owner.fire_on[target]
            done.append((cid, target, day, buyout))
    return done


# --- the rollover ----------------------------------------------------------------------------

def renew_contracts(world: World, rng: Generator) -> None:
    """Coaches and general managers whose contracts have run out stay on new 2-3 year deals."""
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        if club.coach:
            renew(club.coach, club.tier, world.season_year, world.config, rng, "wage_usd")
        if club.gm and club.gm.contract_end is not None:
            renew(club.gm, club.tier, world.season_year, world.config, rng, "gm_wage_usd")


def club_sales(world: World, rng: Generator) -> list[tuple[str, str, str]]:
    """Ruling 5: every AI-owned club may be sold, in club_id order, with probability
    sale_prob_empty (billionaire, empty chest), sale_prob_frustrated (objective missed
    frustrated_misses seasons running) or sale_prob_base. The buyer is drawn like a new
    world's owner for the club's tier; he may bring a new general manager
    (new_owner_gm_change). Cash stays; nothing posts. Your club is never sold (its draws are
    made and discarded, so the rng stays in step). Returns (club, old type, new type)."""
    scfg, cfg = world.config["owner_sales"], world.config["coach"]
    sold = []
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        owner = club.owner
        if owner is None:
            continue
        if owner.owner_type == BILLIONAIRE and (owner.chest_cents or 0) <= 0:
            p = scfg["sale_prob_empty"]
        elif owner.misses >= scfg["frustrated_misses"]:
            p = scfg["sale_prob_frustrated"]
        else:
            p = scfg["sale_prob_base"]
        if rng.random() >= p:
            continue
        new = draw_owner(club.tier, world.config, rng)
        new.confidence = cfg["start_confidence"]
        gm = (hire_gm(club.tier, world.season_year, world.config, rng)
              if rng.random() < world.config["gm"]["new_owner_gm_change"] else None)
        if owner.yours:
            continue        # your club is never sold; the same draws keep the rng in step
        if gm is not None:
            club.gm = gm
        sold.append((cid, owner.owner_type, new.owner_type))
        club.owner = new
    return sold
