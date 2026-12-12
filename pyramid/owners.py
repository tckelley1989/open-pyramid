"""Owners: types, wealth, the war chest and the owner figure (BM.1, BM.1b).

Spec: docs/phase_b_spec.md, section "BM: the market", Owners and Squad budget.
Constants: config.toml [owners].
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import date
from statistics import median
from typing import TYPE_CHECKING

from numpy.random import Generator

from pyramid.finance import Cat, post
from pyramid.world import CENTS_PER_DOLLAR, expected_revenue_cents

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import Club, World

BILLIONAIRE, CONSORTIUM, FAN_OWNED, PRIVATE_EQUITY = (
    "billionaire", "consortium", "fan_owned", "private_equity")
OWNER_CATS = (Cat.OWNER_EQUITY, Cat.OWNER_DIVIDEND)
USD_PER_MUSD = 1_000_000       # config wealth is in millions of dollars


@dataclass
class Owner:
    owner_type: str               # one of [owners].types
    wealth_cents: int             # changes only through OWNER_EQUITY and OWNER_DIVIDEND posts
    patience: float               # from the type (used from BM.5)
    figure_cents: int = 0         # this season's owner figure: + invests, - takes a dividend
    chosen_cents: int | None = None   # your decision for next season; None = the type's stance
    chest_cents: int | None = None    # billionaire's war chest, part of wealth; None otherwise
    confidence: float = 0.7           # BM.5: 0 to 1; starts at [coach] start_confidence
    objective: str | None = None      # BM.5: this season's objective
    chosen_objective: str | None = None   # your decision for next season; None = Auto
    misses: int = 0                   # BM.5: objectives missed in a row
    yours: bool = False               # your club's owner: never sold, asks before firing
    # BM.7a: one slot per staff member ("coach", "gm"), so both can go on the same day.
    fire_on: dict[str, date] = field(default_factory=dict)   # firings due at the start of a day
    suggest: dict[str, date] = field(default_factory=dict)   # your club: the AI rule's firings ...
    suggested: list[str] = field(default_factory=list)       # ... once each while confidence
                                                             # stays below fire_threshold


def draw_owner(tier: int, config: dict, rng: Generator) -> Owner:
    """A type by the tier's shares (the pool uses the last row), then lognormal wealth; a
    billionaire also sets a war chest: a lognormal share of wealth, clipped to chest_range."""
    cfg = config["owners"]
    shares = cfg["type_shares"][min(tier, len(cfg["type_shares"])) - 1]
    i = int(rng.choice(len(cfg["types"]), p=shares))
    median = cfg["wealth_median_musd"][i] * USD_PER_MUSD
    wealth = median * math.exp(cfg["wealth_sd_ln"][i] * rng.standard_normal())
    owner = Owner(owner_type=cfg["types"][i], wealth_cents=round(wealth * CENTS_PER_DOLLAR),
                  patience=float(cfg["patience"][i]),
                  confidence=float(config["coach"]["start_confidence"]))
    if owner.owner_type == BILLIONAIRE:
        lo, hi = cfg["chest_range"]
        share = min(max(cfg["chest_median"] * math.exp(cfg["chest_sd_ln"] * rng.standard_normal()),
                        lo), hi)
        owner.chest_cents = round(share * owner.wealth_cents)
    return owner


def in_league(club: Club, world: World) -> bool:
    return club.tier in world.tiers


def _league_of(club: Club, world: World):
    return next((lg for lg in world.leagues if club.club_id in lg.club_ids), None)


def base_budget_cents(club: Club, world: World) -> int:
    """The club's squad budget before any owner investment (dividends and surplus kept)."""
    from pyramid.world import squad_budget_cents   # world imports this module at load time
    owner = club.owner
    if owner is None or owner.figure_cents <= 0:
        return squad_budget_cents(club, world)
    return squad_budget_cents(replace(club, owner=replace(owner, figure_cents=0)), world)


def target_budgets_cents(club: Club, world: World, bases: dict[str, int] | None = None) -> dict[str, int]:
    """Target budgets by objective, from the other league clubs' budgets before investment:
    title or promotion = the title_rank-highest x (1 + target_margin); top half = the median;
    survival = the survival_rank-lowest."""
    cfg = world.config["owners"]
    league = _league_of(club, world)
    if league is None:
        return {}
    others = sorted((bases[c] if bases is not None else base_budget_cents(world.clubs[c], world))
                    for c in league.club_ids if c != club.club_id)
    return {"title_or_promotion": round(others[-cfg["title_rank"]] * (1 + cfg["target_margin"])),
            "top_half": round(median(others)),
            "survival": others[cfg["survival_rank"] - 1]}


def investment_cents(club: Club, world: World, bases: dict[str, int] | None = None) -> int:
    """A billionaire's season investment: the gap from his own budget before investment to
    the title (Tier 1) or promotion (Tiers 2 and 3) target, capped at the smallest of
    annual_share x wealth, revenue_cap x expected revenue and the war chest left."""
    cfg, owner = world.config["owners"], club.owner
    if owner is None or owner.owner_type != BILLIONAIRE or not in_league(club, world):
        return 0
    own = bases[club.club_id] if bases is not None else base_budget_cents(club, world)
    gap = target_budgets_cents(club, world, bases)["title_or_promotion"] - own
    caps = (round(cfg["annual_share"] * max(owner.wealth_cents, 0)),
            round(cfg["revenue_cap"] * expected_revenue_cents(club, world)),
            max(owner.chest_cents or 0, 0))
    return max(0, min(gap, *caps))


def stance_figure_cents(club: Club, world: World, cap_at_cash: bool = True) -> int:
    """What an owner of this type puts in (+) or takes out (-) next season.

    Billionaire: the goal-driven, capped investment (investment_cents). Consortium and
    fan-owned: 0 (a fan-owned club's surplus is held back from the budget, not paid out).
    Private equity: pe_take x expected revenue as a dividend, at most the club's cash.
    Pool clubs: 0.
    """
    owner, cfg = club.owner, world.config["owners"]
    if owner is None or not in_league(club, world):
        return 0
    if owner.owner_type == BILLIONAIRE:
        return investment_cents(club, world)
    if owner.owner_type == PRIVATE_EQUITY:
        take = round(cfg["pe_take"] * expected_revenue_cents(club, world))
        return -(min(take, max(club.cash_cents, 0)) if cap_at_cash else take)
    return 0


def capped(figure: int, club: Club) -> int:
    """A dividend can't exceed the club's cash."""
    return max(figure, -max(club.cash_cents, 0))


def set_owner_figures(world: World, cap_at_cash: bool = True) -> None:
    """Next season's figures: your chosen figure where there is one, else each type's stance.

    Every figure but a billionaire's stance is set first; billionaires then invest toward
    targets measured on every club's budget before investment, so club order can't matter.
    """
    billionaires = []
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        owner = club.owner
        if owner is None:
            continue
        if owner.chosen_cents is not None and in_league(club, world):
            owner.figure_cents = capped(owner.chosen_cents, club) if cap_at_cash else owner.chosen_cents
        elif owner.owner_type == BILLIONAIRE:
            owner.figure_cents = 0
            billionaires.append(club)
        else:
            owner.figure_cents = stance_figure_cents(club, world, cap_at_cash)
        owner.chosen_cents = None
    bases = {cid: base_budget_cents(world.clubs[cid], world)
             for lg in world.leagues for cid in lg.club_ids}
    figures = {club.club_id: investment_cents(club, world, bases) for club in billionaires}
    for cid, figure in figures.items():
        world.clubs[cid].owner.figure_cents = figure


def post_owner_figures(world: World, ledger: list[Entry], day: date) -> None:
    """July 1: each figure posts as OWNER_EQUITY (in) or OWNER_DIVIDEND (out, at most cash)."""
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        if club.owner is None or club.owner.figure_cents == 0:
            continue
        figure = capped(club.owner.figure_cents, club)
        if figure > 0:
            post(world, ledger, cid, day, Cat.OWNER_EQUITY, figure, "owner investment")
        elif figure < 0:
            post(world, ledger, cid, day, Cat.OWNER_DIVIDEND, figure, "owner dividend")
