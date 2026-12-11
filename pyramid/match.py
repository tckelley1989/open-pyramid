"""Module 5: Poisson match model and knockout ties.

Spec: docs/phase_a_spec.md, section "Module 5: Poisson match model".
Constants: config.toml [match], [knockout], [morale], [travel].
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING

from numpy.random import Generator

from pyramid.finance import great_circle_miles, plan_for, time_zone, trip_fatigue
from pyramid.precision import fix

if TYPE_CHECKING:
    from pyramid.schedule import Fixture
    from pyramid.world import Club, World


def away_penalty(home: Club, away: Club, world: World) -> float:
    """Ability points the away side loses to travel: min(cap, fatigue_to_ability x F),
    with F from the away club's travel plan (its policy, else the tier default)."""
    cfg = world.config["travel"]
    miles = great_circle_miles(away.lat, away.lon, home.lat, home.lon, cfg)
    zones = abs(time_zone(home.lon, cfg) - time_zone(away.lon, cfg))
    plan = plan_for(miles, away, world)
    f = trip_fatigue(miles, zones, plan, cfg)
    return min(cfg["fatigue_penalty_cap"], cfg["fatigue_to_ability"] * f)


def match_ratings(club: Club, cfg: dict, penalty: float = 0.0) -> tuple[float, float]:
    """(attack, defense) for one match: season ratings, minus travel penalty, plus morale
    and the club's edge."""
    bonus = cfg["morale"]["ability_weight"] * club.morale + club.edge - penalty
    return club.attack + bonus, club.defense + bonus


def expected_goals(home: Club, away: Club, cfg: dict, *,
                   away_penalty: float = 0.0, offset: float = 0.0) -> tuple[float, float]:
    """(lambda home, lambda away). cfg is the whole config; away_penalty in ability points;
    offset = match_offset(): the tier's mean attack minus mean defense."""
    m = cfg["match"]
    a_h, d_h = match_ratings(home, cfg)
    a_a, d_a = match_ratings(away, cfg, away_penalty)
    lam_home = fix(math.exp(m["mu"] + m["home"] + m["k"] * (a_h - d_a - offset)), cfg)
    lam_away = fix(math.exp(m["mu"] + m["k"] * (a_a - d_h - offset)), cfg)
    return lam_home, lam_away


def match_offset(home: Club, away: Club, world: World) -> float:
    """The attack-defense gap to remove: the tier's offset, or the mean of two tiers'."""
    off = world.rating_offset
    return (off.get(home.tier, 0.0) + off.get(away.tier, 0.0)) / 2


def play_match(fx: Fixture, world: World, rng: Generator) -> Fixture:
    """Fill the score: a copy of fx with Poisson goals (home drawn first)."""
    home, away = world.clubs[fx.home_id], world.clubs[fx.away_id]
    lam_h, lam_a = expected_goals(home, away, world.config,
                                  away_penalty=away_penalty(home, away, world),
                                  offset=match_offset(home, away, world))
    return replace(fx, home_goals=int(rng.poisson(lam_h)), away_goals=int(rng.poisson(lam_a)))


def home_penalty_win_prob(home: Club, away: Club, world: World) -> float:
    """base + slope x (home avg - away avg of match attack and defense), held in [min, max]."""
    cfg, k = world.config, world.config["knockout"]
    h = sum(match_ratings(home, cfg)) / 2
    a = sum(match_ratings(away, cfg, away_penalty(home, away, world))) / 2
    p = k["penalty_base"] + k["penalty_slope"] * (h - a)
    return min(max(p, k["penalty_min"]), k["penalty_max"])


def play_knockout(fx: Fixture, world: World, rng: Generator, *,
                  first_leg: Fixture | None = None) -> str:
    """Return the winner's club_id. Ties go to penalties per [knockout].

    fx must already be played (play_match). With first_leg, fx is the second leg and the
    tie is decided on aggregate; penalties are taken at the second leg's ground. Phase A
    has no extra time and no away-goals rule.
    """
    for leg in (fx, first_leg):
        if leg is not None and (leg.home_goals is None or leg.away_goals is None):
            raise ValueError(f"knockout leg {leg.fixture_id} has not been played")
    goals = {fx.home_id: fx.home_goals, fx.away_id: fx.away_goals}
    if first_leg is not None:
        if (first_leg.home_id, first_leg.away_id) != (fx.away_id, fx.home_id):
            raise ValueError("first leg must be the same tie with home and away reversed")
        goals[first_leg.home_id] += first_leg.home_goals
        goals[first_leg.away_id] += first_leg.away_goals
    if goals[fx.home_id] != goals[fx.away_id]:
        return max(goals, key=goals.get)
    home, away = world.clubs[fx.home_id], world.clubs[fx.away_id]
    return fx.home_id if rng.random() < home_penalty_win_prob(home, away, world) else fx.away_id
