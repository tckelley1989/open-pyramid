"""The owner's decisions: decision points, the registry and the two B0 decisions.

Spec: docs/phase_b_spec.md, sections "Decision points" and "The two B0 decisions".
Constants: config.toml [decisions], [travel], [calendar].
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta
from numbers import Real
from typing import TYPE_CHECKING, Callable

from pyramid.finance import (
    TravelPolicy,
    annual_fixed_costs_cents,
    great_circle_miles,
    plan_for,
    time_zone,
    trip_cost_cents,
    trip_fatigue,
)
from pyramid.players import release_plan, squad_budget_cents, squad_of
from pyramid.schedule import _season_date
from pyramid.sim import season_days
from pyramid.owners import capped, stance_figure_cents, target_budgets_cents
from pyramid.world import CENTS_PER_DOLLAR, expected_revenue_cents

if TYPE_CHECKING:
    from pyramid.game import Game
    from pyramid.world import Club, World

AUTO = {"auto": True}     # the interface's "Auto" choice: use the decision's default


@dataclass(frozen=True)
class DecisionPoint:
    decision_id: str        # "season_budget", "travel_policy", ...
    due: date               # the clock will not run this day until you decide
    context: dict           # what the interface shows: options, current values, forecasts


@dataclass(frozen=True)
class DecisionType:
    decision_id: str
    cadence: str            # "season_start", "window", "monthly", "weekly", "per_match", "event", "standing"
    default: Callable[[Game], dict]          # what an AI owner (and a skipped decision) does
    validate: Callable[[Game, dict], None]   # raises ValueError with a plain message
    apply: Callable[[Game, dict], None]      # changes state only through world fields and post()
    forecast: Callable[[Game, dict], dict]   # what a choice would mean, for the interface
    point: Callable[[Game], DecisionPoint | None]   # a point to raise before game.day, if any
    standing: bool = False                   # set once, applies until changed, raises no point
    anytime: bool = False                    # can be decided with no point waiting (event)


def _club(game: Game) -> Club:
    if game.club_id is None:
        raise ValueError("this game has no owned club")
    return game.world.clubs[game.club_id]


def _in_league(club: Club, world: World) -> bool:
    return club.tier in world.tiers


def _check_keys(choice: dict, keys: set[str]) -> None:
    if not isinstance(choice, dict):
        raise ValueError("a choice must be a dict")
    if set(choice) != keys:
        raise ValueError(f"expected exactly the fields {sorted(keys)}, got {sorted(choice)}")


def _number(choice: dict, key: str, lo: float, hi: float | None = None) -> float:
    v = choice[key]
    if isinstance(v, bool) or not isinstance(v, Real):
        raise ValueError(f"{key} must be a number")
    if not math.isfinite(v):
        raise ValueError(f"{key} must be a finite number, not {v}")
    if v < lo or (hi is not None and v > hi):
        raise ValueError(f"{key} must be between {lo} and {hi}" if hi is not None
                         else f"{key} must be at least {lo}")
    return float(v)


# --- season budget ----------------------------------------------------------------------------

def _policy_choice(club: Club) -> dict:
    """A club's travel policy as a decision choice ({} = the tier default)."""
    p = club.travel_policy
    if p is None:
        return {}
    return {"bus_max_miles": p.bus_max_miles, "far_mode": p.far_mode, "hotel": p.hotel,
            "day_before_miles": p.day_before_miles}


def _figure_range_usd(club: Club) -> tuple[int, int]:
    """Take at most the club's cash; put in at most the owner's wealth. Whole dollars, rounded
    toward zero, so both ends as shown are allowed (BM.7a)."""
    return (-(max(club.cash_cents, 0) // CENTS_PER_DOLLAR),
            max(club.owner.wealth_cents, 0) // CENTS_PER_DOLLAR)


def _figure_cents(game: Game, choice: dict) -> int:
    """The figure a choice means: {} = the owner type's stance, else the dollars given."""
    club = _club(game)
    if not choice:
        return stance_figure_cents(club, game.world)
    return capped(round(choice["owner_figure_usd"] * CENTS_PER_DOLLAR), club)


def window_costs_cents(game: Game, club: Club, squad_budget: int) -> dict[str, int]:
    """What next July's window is likely to cost the club before any revenue arrives (BM.7a):
    release buyouts (the release rule run on the planned budget: exact, for the squad as it
    stands without the contracts that end this June), net transfer fees (bought less sold in
    the club's last window: a guess), and the wages its owner type's overspend tolerance lets
    it commit beyond budget."""
    world = game.world
    if game.preseason:                   # season 1's window ran before the game (BM.7a)
        return {"buyouts": 0, "fees": 0, "overspend": 0}
    year = world.season_year + 1                         # the window opens next season
    squad = [p for p in squad_of(club.club_id, world) if p.contract_end >= year]
    buyouts = sum(b for _, b in release_plan(club, squad, squad_budget, year, world))
    fees = 0
    for line in (world.last_window or {}).get("detail", []):
        if line["kind"] == "sale" and line["to"] == club.club_id:
            fees += line["fee_cents"]
        elif line["kind"] in ("sale", "abroad") and line["from"] == club.club_id:
            fees -= line["fee_cents"]
    tol = world.config["gm"]["overspend_tol"].get(club.owner.owner_type, 0.0)
    return {"buyouts": buyouts, "fees": fees, "overspend": round(tol * squad_budget)}


def budget_forecast(game: Game, choice: dict) -> dict:
    """The squad budget an owner figure buys next season, and an estimate of the owner money
    it needs, from the club as it stands (after movement, next season's tier): the figure if
    it invests, plus the cover likely needed on top (BM.7a). The window's buyouts and net
    fees are paid first, out of cash after the figure; the season then costs squad budget x
    (1 + overspend tolerance) + fixed costs + travel under the current policy - expected
    revenue, out of whatever cash is left. Cover makes up each shortfall. Also the window
    costs, and the target budget for each objective (title or promotion, top half,
    survival), from the other league clubs' budgets before investment."""
    _budget_validate(game, choice)
    club = _club(game)
    if not _in_league(club, game.world):
        return {"owner_figure_cents": 0, "squad_budget_cents": 0, "owner_money_cents": 0,
                "cover_cents": 0, "window_cents": {}, "targets": {}}
    world = game.world
    figure = _figure_cents(game, choice)
    planned = replace(club, owner=replace(club.owner, figure_cents=figure))
    squad = squad_budget_cents(planned, world)
    window = window_costs_cents(game, planned, squad)
    cash = max(club.cash_cents + figure, 0)
    outlay = window["buyouts"] + window["fees"]           # paid in July, before any revenue
    season = (squad + window["overspend"] + sum(annual_fixed_costs_cents(planned, world).values())
              + travel_forecast(game, _policy_choice(club))["travel_cents"]
              - expected_revenue_cents(planned, world))
    cover = max(0, outlay - cash) + max(0, season - max(cash - outlay, 0))
    return {"owner_figure_cents": figure, "squad_budget_cents": squad,
            "owner_money_cents": max(figure, 0) + cover, "cover_cents": cover,
            "window_cents": window, "targets": target_budgets_cents(club, world)}


def _budget_default(game: Game) -> dict:
    return {}            # the owner type's stance


def _budget_validate(game: Game, choice: dict) -> None:
    if choice == {}:
        return
    _check_keys(choice, {"owner_figure_usd"})
    lo, hi = _figure_range_usd(_club(game))
    _number(choice, "owner_figure_usd", lo, hi)


def _budget_apply(game: Game, choice: dict) -> None:
    owner = _club(game).owner
    owner.chosen_cents = (None if choice == {}
                          else round(choice["owner_figure_usd"] * CENTS_PER_DOLLAR))


def _june_due(game: Game, decision_id: str) -> date | None:
    """The June decisions' due date (season_budget_due) on the day after settlement, once next
    season's tier is known, if this one hasn't been raised yet; else None."""
    st, world = game.season, game.world
    cal = world.config["calendar"]
    due = world.config["decisions"]["season_budget_due"]
    if game.club_id is None or decision_id in st.raised or not _in_league(_club(game), world):
        return None
    if game.preseason:                   # a new game's June: season 1's decisions (BM.7a)
        first = _season_date(cal["settlement_day"], world.season_year - 1, cal["season_start"])
        return (_season_date(due, world.season_year - 1, cal["season_start"])
                if game.day == first else None)
    if not st.started or game.day != st.settle_on + timedelta(1):
        return None
    return _season_date(due, world.season_year, cal["season_start"])


def _budget_point(game: Game) -> DecisionPoint | None:
    """Raised the day after settlement, once next season's tier is known; due June 15."""
    due = _june_due(game, "season_budget")
    if due is None:
        return None
    return DecisionPoint("season_budget", due, _budget_context(game))


def _budget_context(game: Game) -> dict:
    """The budget prompt: owner, stance, the allowed range and the forecasts, as of today."""
    world, club = game.world, _club(game)
    lo, hi = _figure_range_usd(club)
    return {
        "owner": {"type": club.owner.owner_type, "wealth_cents": club.owner.wealth_cents},
        "stance_figure_cents": stance_figure_cents(club, world),
        "range_usd": [lo, hi],
        "forecast": {"stance": budget_forecast(game, {}),
                     "min": budget_forecast(game, {"owner_figure_usd": lo}),
                     "max": budget_forecast(game, {"owner_figure_usd": hi})},
    }


def refresh_points(game: Game) -> None:
    """Bring a waiting budget point's range and forecasts up to today: cash moves between
    the day it is raised and the day it is due (BM.7a)."""
    game.pending = [replace(p, context=_budget_context(game)) if p.decision_id == "season_budget"
                    else p for p in game.pending]


# --- travel policy ------------------------------------------------------------------------------

def _policy(choice: dict) -> TravelPolicy | None:
    if not choice:
        return None
    return TravelPolicy(float(choice["bus_max_miles"]), choice["far_mode"], choice["hotel"],
                        float(choice["day_before_miles"]))


def travel_forecast(game: Game, choice: dict) -> dict:
    """The travel bill and average fatigue penalty over this season's league away games
    (one at every other club in your league) under a policy ({} = the tier default)."""
    _travel_validate(game, choice)
    world, cfg = game.world, game.world.config["travel"]
    club = replace(_club(game), travel_policy=_policy(choice))
    league = next((lg for lg in world.leagues if club.club_id in lg.club_ids), None)
    if league is None:
        return {"travel_cents": 0, "avg_penalty": 0.0, "away_games": 0}
    bill, penalty = 0, 0.0
    hosts = [world.clubs[c] for c in league.club_ids if c != club.club_id]
    for home in hosts:
        miles = great_circle_miles(club.lat, club.lon, home.lat, home.lon, cfg)
        plan = plan_for(miles, club, world)
        bill += trip_cost_cents(miles, plan, world.tiers[club.tier], cfg)
        zones = abs(time_zone(home.lon, cfg) - time_zone(club.lon, cfg))
        penalty += min(cfg["fatigue_penalty_cap"],
                       cfg["fatigue_to_ability"] * trip_fatigue(miles, zones, plan, cfg))
    return {"travel_cents": bill, "avg_penalty": penalty / len(hosts), "away_games": len(hosts)}


def _travel_default(game: Game) -> dict:
    return {}


def _travel_validate(game: Game, choice: dict) -> None:
    if choice == {}:
        return
    _check_keys(choice, {"bus_max_miles", "far_mode", "hotel", "day_before_miles"})
    _number(choice, "bus_max_miles", 0)
    _number(choice, "day_before_miles", 0)
    modes = game.world.config["decisions"]["far_modes"]
    if choice["far_mode"] not in modes:
        raise ValueError(f"far_mode must be one of {modes}")
    hotels = list(game.world.config["travel"]["hotel_prices"])
    if choice["hotel"] not in hotels:
        raise ValueError(f"hotel must be one of {hotels}")


def _travel_apply(game: Game, choice: dict) -> None:
    _club(game).travel_policy = _policy(choice)


def _no_point(game: Game) -> None:
    return None


# --- season objective (BM.5) ----------------------------------------------------------------------

def _objective_default(game: Game) -> dict:
    return {}            # the owner's own rule (the fans' expectation for most owners)


def _objective_validate(game: Game, choice: dict) -> None:
    if choice == {}:
        return
    _check_keys(choice, {"objective"})
    names = game.world.config["coach"]["objectives"]
    if choice["objective"] not in names:
        raise ValueError(f"objective must be one of {names}")


def _objective_apply(game: Game, choice: dict) -> None:
    _club(game).owner.chosen_objective = choice.get("objective")


def objective_forecast(game: Game, choice: dict) -> dict:
    """The fans' expectation, the owner's own objective, and the target budgets."""
    from pyramid.goals import budget_ranks, fan_expectation, owner_objective
    _objective_validate(game, choice)
    club = _club(game)
    ranks = budget_ranks(game.world)
    return {"fan_expectation": fan_expectation(club.club_id, game.world, ranks),
            "owner_objective": owner_objective(club, game.world, ranks),
            "chosen": choice.get("objective"),
            "targets": target_budgets_cents(club, game.world)}


def _objective_point(game: Game) -> DecisionPoint | None:
    """Raised with the season budget, the day after settlement; due with it."""
    due = _june_due(game, "season_objective")
    if due is None:
        return None
    return DecisionPoint("season_objective", due, {
        "options": list(game.world.config["coach"]["objectives"]),
        "forecast": objective_forecast(game, {})})


# --- firing the head coach or general manager (BM.5) ---------------------------------------------

def _fire_type(kind: str) -> DecisionType:
    def default(game: Game) -> dict:
        return {"fire": kind in _club(game).owner.suggest}

    def validate(game: Game, choice: dict) -> None:
        _check_keys(choice, {"fire"})
        if not isinstance(choice["fire"], bool):
            raise ValueError("fire must be true or false")

    def apply(game: Game, choice: dict) -> None:
        owner = _club(game).owner
        due = owner.suggest.pop(kind, None)   # this suggestion only: the other stands (BM.7a)
        if choice["fire"]:                    # takes effect at the start of the due day
            first = season_days(game.world)[0]
            owner.fire_on[kind] = due or (first if game.preseason else game.day)   # June: July 1

    def forecast(game: Game, choice: dict) -> dict:
        from pyramid.staff import years_left
        club = _club(game)
        person = club.coach if kind == "coach" else club.gm
        return {"confidence": club.owner.confidence,
                "buyout_cents": person.wage_cents * years_left(person, game.world.season_year)}

    def point(game: Game) -> DecisionPoint | None:
        if game.club_id is None:
            return None
        owner = _club(game).owner
        if kind not in owner.suggest or any(p.decision_id == f"fire_{kind}" for p in game.pending):
            return None
        return DecisionPoint(f"fire_{kind}", owner.suggest[kind],
                             {"suggested": True, **forecast(game, {"fire": True})})

    return DecisionType(f"fire_{kind}", "event", default, validate, apply, forecast, point,
                        anytime=True)


# --- registry ------------------------------------------------------------------------------------

REGISTRY: dict[str, DecisionType] = {
    "season_budget": DecisionType("season_budget", "window", _budget_default, _budget_validate,
                                  _budget_apply, budget_forecast, _budget_point),
    "travel_policy": DecisionType("travel_policy", "standing", _travel_default, _travel_validate,
                                  _travel_apply, travel_forecast, _no_point, standing=True),
    "season_objective": DecisionType("season_objective", "window", _objective_default,
                                     _objective_validate, _objective_apply, objective_forecast,
                                     _objective_point),
    "fire_coach": _fire_type("coach"),
    "fire_gm": _fire_type("gm"),
}


def resolve(game: Game, decision_id: str, choice: dict) -> dict:
    """The choice a decision will apply: the default for Auto, else the choice itself."""
    if decision_id not in REGISTRY:
        raise ValueError(f"unknown decision {decision_id!r}")
    if choice == AUTO:
        return REGISTRY[decision_id].default(game)
    if isinstance(choice, dict) and "auto" in choice:
        raise ValueError('Auto is {"auto": true} on its own')
    return choice
