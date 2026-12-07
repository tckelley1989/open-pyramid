"""Owners: types, wealth and the owner figure (BM.1).

Spec: docs/phase_b_spec.md, section "BM: the market", Owners and Squad budget.
Constants: config.toml [owners].
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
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


def draw_owner(tier: int, config: dict, rng: Generator) -> Owner:
    """A type by the tier's shares (the pool uses the last row), then lognormal wealth."""
    cfg = config["owners"]
    shares = cfg["type_shares"][min(tier, len(cfg["type_shares"])) - 1]
    i = int(rng.choice(len(cfg["types"]), p=shares))
    median = cfg["wealth_median_musd"][i] * USD_PER_MUSD
    wealth = median * math.exp(cfg["wealth_sd_ln"][i] * rng.standard_normal())
    return Owner(owner_type=cfg["types"][i], wealth_cents=round(wealth * CENTS_PER_DOLLAR),
                 patience=float(cfg["patience"][i]))


def in_league(club: Club, world: World) -> bool:
    return club.tier in world.tiers


def stance_figure_cents(club: Club, world: World, cap_at_cash: bool = True) -> int:
    """What an owner of this type puts in (+) or takes out (-) next season.

    Billionaire: invest_share x wealth. Consortium and fan-owned: 0 (a fan-owned club's
    surplus is held back from the budget, not paid out). Private equity: pe_take x expected
    revenue as a dividend, at most the club's cash. Pool clubs: 0.
    """
    owner, cfg = club.owner, world.config["owners"]
    if owner is None or not in_league(club, world):
        return 0
    if owner.owner_type == BILLIONAIRE:
        return round(cfg["invest_share"] * max(owner.wealth_cents, 0))
    if owner.owner_type == PRIVATE_EQUITY:
        take = round(cfg["pe_take"] * expected_revenue_cents(club, world))
        return -(min(take, max(club.cash_cents, 0)) if cap_at_cash else take)
    return 0


def capped(figure: int, club: Club) -> int:
    """A dividend can't exceed the club's cash."""
    return max(figure, -max(club.cash_cents, 0))


def set_owner_figures(world: World, cap_at_cash: bool = True) -> None:
    """Next season's figures: your chosen figure where there is one, else each type's stance."""
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        owner = club.owner
        if owner is None:
            continue
        if owner.chosen_cents is not None and in_league(club, world):
            owner.figure_cents = capped(owner.chosen_cents, club) if cap_at_cash else owner.chosen_cents
        else:
            owner.figure_cents = stance_figure_cents(club, world, cap_at_cash)
        owner.chosen_cents = None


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
