"""Module 1: data classes, world loader, validation and the market model.

Spec: docs/phase_a_spec.md, sections "Inputs" and "Module 1: world loader".
"""

from __future__ import annotations

import csv
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from numpy.random import Generator

from pyramid.identity import Identity, make_identity

if TYPE_CHECKING:
    from pyramid.finance import TravelPolicy
    from pyramid.owners import Owner
    from pyramid.staff import Coach, GeneralManager

# Unit conversions, not tunable constants.
CENTS_PER_DOLLAR = 100
MONTHS_PER_YEAR = 12

_USD_SUFFIX = "_usd"
_TEXT_COLUMNS = {"default_far_mode", "default_hotel"}


def load_config(data_dir: Path) -> dict:
    """Read data/config.toml. Every tunable constant comes from here."""
    with open(Path(data_dir) / "config.toml", "rb") as f:
        return tomllib.load(f)


@dataclass(frozen=True)
class TierRef:
    """One row of tiers.csv. Dollar columns are converted to integer cents on load."""
    tier: int
    league_home_games: int
    attendance_ref: int
    attendance_beta: float
    attendance_min_pct: float
    attendance_max_pct: float
    ticket_yield_ref_cents: int
    ticket_yield_beta: float
    ticket_yield_min_pct: float
    ticket_yield_max_pct: float
    per_cap_cents: int
    commercial_ref_cents: int
    commercial_beta: float
    commercial_min_pct: float
    commercial_max_pct: float
    other_ref_cents: int
    other_beta: float
    other_min_pct: float
    other_max_pct: float
    ops_ref_cents: int
    academy_ref_cents: int
    stadium_fixed_ref_cents: int
    admin_ref_cents: int
    cost_elasticity: float
    charter_base_cents: int
    charter_per_rt_mile_cents: int
    default_bus_max_miles: int
    default_far_mode: str
    default_hotel: str
    default_day_before_miles: int


@dataclass(frozen=True)
class BaseValues:
    """A club's base (p = 0) values from the market model, before performance ranges."""
    attendance: int
    ticket_yield_cents: int
    commercial_cents: int
    other_cents: int
    media_cents: int         # expected media share: tier pool / clubs in the tier
    revenue_cents: int       # matchday + commercial + other + media


@dataclass
class Club:
    club_id: str
    market: str
    state: str
    metro: str
    metro_pop: int
    lat: float
    lon: float
    tier: int
    division: str            # "National", "East", "West", "Northeast", ...
    market_share: float      # recomputed after movement
    culture: float           # seeded from culture_seed, fixed in Phase A
    standing: float          # performance momentum, -1 to +1
    identity: Identity | None
    cash_cents: int
    attack: float = 0.0      # team rating in ability units, set by module 4
    defense: float = 0.0
    morale: float = 0.0      # travel morale, -1 to +1
    edge: float = 0.0        # operations and chemistry, ability points; module 4 redraws it
    pro_teams: int = 0       # NFL, MLB, NBA and NHL teams in the metro (metro_sports.csv)
    college_programs: int = 0   # Power Four college football programs in the metro
    owner: Owner | None = None   # BM: type, wealth, the season's owner figure
    gm: GeneralManager | None = None   # BM.3b: the general manager
    coach: Coach | None = None   # BM.5: the head coach
    travel_policy: TravelPolicy | None = None   # Phase B owner's policy; None = tier default


@dataclass
class League:
    tier: int
    division: str
    club_ids: list[str]


@dataclass
class World:
    season_year: int
    clubs: dict[str, Club]
    leagues: list[League]
    config: dict
    tiers: dict[int, TierRef]
    tier4_pool: list[str] = field(default_factory=list)
    players: dict = field(default_factory=dict)   # player_id -> Player (module 4)
    next_player_id: int = 1      # running counter, so a player id is never reused
    league_cash_cents: int = 0   # the "league" account that holds the media pool
    parachutes: dict = field(default_factory=dict)   # club_id -> remaining parachute rates
    state_divisions: dict = field(default_factory=dict)  # state -> (tier2 conference, tier3 region)
    rating_offset: dict = field(default_factory=dict)   # tier -> mean attack - mean defense (module 4)
    last_window: dict = field(default_factory=dict)   # the latest market's report (BM.3)
    last_sales: list = field(default_factory=list)    # the latest rollover's club sales (BM.5)
    figures_posted: int | None = None   # the season whose owner figures have posted (BM.7a)


def load_tiers(data_dir: Path) -> dict[int, TierRef]:
    """Read data/tiers.csv into TierRefs keyed by tier; dollar columns become integer cents."""
    int_fields = {f for f, t in TierRef.__annotations__.items() if t == "int"}
    tiers: dict[int, TierRef] = {}
    with open(Path(data_dir) / "tiers.csv", newline="") as f:
        for row in csv.DictReader(f):
            values: dict[str, object] = {}
            for col, raw in row.items():
                if col.endswith(_USD_SUFFIX):
                    values[col[: -len(_USD_SUFFIX)] + "_cents"] = round(float(raw) * CENTS_PER_DOLLAR)
                elif col in _TEXT_COLUMNS:
                    values[col] = raw
                elif col in int_fields:
                    values[col] = int(raw)
                else:
                    values[col] = float(raw)
            ref = TierRef(**values)
            tiers[ref.tier] = ref
    return tiers


def _read_clubs(data_dir: Path) -> list[dict[str, str]]:
    """clubs.csv then pool_clubs.csv (the Tier 4 pool), each in club_id order."""
    rows = []
    for name in ("clubs.csv", "pool_clubs.csv"):
        with open(Path(data_dir) / name, newline="") as f:
            rows += sorted(csv.DictReader(f), key=lambda r: r["club_id"])
    return rows


def load_state_divisions(data_dir: Path) -> dict[str, tuple[str, str]]:
    """state_divisions.csv: state -> (Tier 2 conference, Tier 3 region)."""
    with open(Path(data_dir) / "state_divisions.csv", newline="") as f:
        return {r["state"]: (r["tier2_conference"], r["tier3_region"]) for r in csv.DictReader(f)}


def _read_pro_teams(data_dir: Path) -> dict[str, tuple[int, int]]:
    """metro -> (NFL + MLB + NBA + NHL teams, Power Four college programs)."""
    path = Path(data_dir) / "metro_sports.csv"
    with open(path, newline="") as f:
        return {r["metro"]: (sum(int(r[k]) for k in ("nfl", "mlb", "nba", "nhl")),
                             int(r["p4_college"]))
                for r in csv.DictReader(f)}


def load_world(data_dir: Path, start_year: int, rng: Generator) -> World:
    """Build and validate the World from the data files; draws each club's owner."""
    config = load_config(data_dir)
    tiers = load_tiers(data_dir)
    rows = _read_clubs(data_dir)
    pro_teams = _read_pro_teams(data_dir)

    from pyramid.owners import draw_owner, set_owner_figures  # owners imports this module
    from pyramid.staff import draw_coach, hire_gm

    clubs: dict[str, Club] = {}
    for row in rows:  # club_id order, so the draws are reproducible
        club = Club(
            club_id=row["club_id"],
            market=row["market"],
            state=row["state"],
            metro=row["metro"],
            metro_pop=int(row["metro_pop"]),
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            tier=int(row["tier"]),
            division=row["division"],
            market_share=float(row["market_share"]),
            culture=float(row["culture_seed"]),
            standing=0.0,
            identity=None,
            cash_cents=0,
            pro_teams=pro_teams.get(row["metro"], (0, 0))[0],
            college_programs=pro_teams.get(row["metro"], (0, 0))[1],
        )
        club.owner = draw_owner(club.tier, config, rng)
        club.gm = hire_gm(club.tier, start_year, config, rng)
        club.coach = draw_coach(club.tier, start_year, config, rng)
        if club.club_id in clubs:
            raise ValueError(f"Duplicate club_id {club.club_id!r} in clubs.csv")
        clubs[club.club_id] = club

    _assign_identities(clubs, rng, Path(data_dir))

    leagues: list[League] = []
    for tier_index, divisions in enumerate(config["pyramid"]["divisions"]):
        tier = tier_index + 1
        for division in divisions:
            ids = [cid for cid, c in clubs.items() if c.tier == tier and c.division == division]
            leagues.append(League(tier=tier, division=division, club_ids=ids))

    pool_tier = config["tier4"]["tier"]
    pool = sorted(cid for cid, c in clubs.items() if c.tier == pool_tier)
    if len(pool) != config["tier4"]["generated_pool_clubs"]:
        raise ValueError(f"pool_clubs.csv has {len(pool)} clubs, config expects "
                         f"{config['tier4']['generated_pool_clubs']}")
    world = World(
        season_year=start_year,
        clubs=clubs,
        leagues=leagues,
        config=config,
        tiers=tiers,
        tier4_pool=pool,
        state_divisions=load_state_divisions(data_dir),
    )
    validate_world(world)

    # Off-screen history: the pool is generated history_years before season 1 and run
    # through that many windows, so season 1 starts from a settled talent pool.
    from pyramid import players as _players  # module 4 imports this module
    # Owners' intended figures shape the history windows' budgets; nothing posts.
    set_owner_figures(world, cap_at_cash=False)
    history = config["world"]["history_years"]
    world.season_year = start_year - history
    world.players = _players.generate_pool(world, rng)
    _players.opening_market(world, rng)
    for _ in range(history):
        world.season_year += 1
        _players.transfer_window(world, [], rng)   # history's money is not kept
    _players.rate_clubs(world)
    for p in world.players.values():          # tenure counts from season 1 (BM.4)
        if p.club_id is not None:
            p.joined, p.joined_club = start_year, p.club_id
    # Generated pool clubs start at the weakest Tier 3 attack and defense, for the lottery.
    bottom = [c for c in clubs.values() if c.tier == len(config["pyramid"]["divisions"])]
    for cid in pool:
        clubs[cid].attack = min(c.attack for c in bottom)
        clubs[cid].defense = min(c.defense for c in bottom)

    for club in clubs.values():
        if club.tier != pool_tier:
            club.cash_cents = opening_cash_cents(club, world)
    world.league_cash_cents = 0
    set_owner_figures(world)      # season 1's figures, a dividend at most the opening cash
    from pyramid.goals import set_objectives
    set_objectives(world)
    return world


def _assign_identities(clubs: dict[str, Club], rng: Generator, data_dir: Path) -> None:
    """Give every club an identity, in club_id order, unique across the world."""
    taken: set[str] = set()
    by_market: dict[str, list[Identity]] = {}
    for club in clubs.values():  # clubs is already in club_id order
        siblings = by_market.setdefault(club.market, [])
        identity = make_identity(
            club.market, club.state, club.metro_pop, rng, taken, list(siblings),
            data_dir=data_dir,
        )
        club.identity = identity
        siblings.append(identity)
        taken.update((identity.name, identity.nickname))


def validate_world(world: World) -> None:
    """Raise ValueError on any shape error: 1x20, 2x18, 4x16, unique ids, one league per club."""
    shape = world.config["pyramid"]
    divisions: list[list[str]] = shape["divisions"]
    sizes: list[int] = shape["league_sizes"]
    errors: list[str] = []

    for key, club in world.clubs.items():
        if key != club.club_id:
            errors.append(f"club stored under {key!r} has club_id {club.club_id!r}")

    for tier_index, expected in enumerate(divisions):
        tier = tier_index + 1
        found = [lg.division for lg in world.leagues if lg.tier == tier]
        if sorted(found) != sorted(expected):
            errors.append(f"Tier {tier} must have leagues {expected}, found {found}")
    known_tiers = range(1, len(divisions) + 1)
    for lg in world.leagues:
        if lg.tier not in known_tiers:
            errors.append(f"league {lg.division!r} has unknown tier {lg.tier}")
            continue
        size = sizes[lg.tier - 1]
        if len(lg.club_ids) != size:
            errors.append(
                f"Tier {lg.tier} {lg.division} must have {size} clubs, has {len(lg.club_ids)}"
            )
        dupes = sorted(cid for cid, n in Counter(lg.club_ids).items() if n > 1)
        if dupes:
            errors.append(f"Tier {lg.tier} {lg.division} lists clubs more than once: {dupes}")
        for cid in lg.club_ids:
            club = world.clubs.get(cid)
            if club is None:
                errors.append(f"Tier {lg.tier} {lg.division} lists unknown club {cid!r}")
            elif (club.tier, club.division) != (lg.tier, lg.division):
                errors.append(
                    f"club {cid} is Tier {club.tier} {club.division} "
                    f"but listed in Tier {lg.tier} {lg.division}"
                )

    pool_cfg = world.config["tier4"]
    for cid in world.tier4_pool:
        club = world.clubs.get(cid)
        if club is None:
            errors.append(f"Tier 4 pool lists unknown club {cid!r}")
        elif (club.tier, club.division) != (pool_cfg["tier"], pool_cfg["division"]):
            errors.append(f"pool club {cid} is Tier {club.tier} {club.division}")

    placements = Counter(cid for lg in world.leagues for cid in lg.club_ids)
    placements.update(world.tier4_pool)
    for cid in world.clubs:
        if placements[cid] != 1:
            errors.append(f"club {cid} appears in {placements[cid]} leagues (must be exactly 1)")

    if errors:
        raise ValueError("Invalid world shape:\n  " + "\n  ".join(errors))


def expected_media_cents(tier: int, config: dict) -> int:
    """Average media income per club in a tier: pool x tier share / clubs in the tier.

    Merit, broadcast and parachute money average out to this; Phase A uses it for the
    revenue base that squad cost and cost scaling depend on.
    """
    media, shape = config["media"], config["pyramid"]
    clubs_in_tier = shape["league_sizes"][tier - 1] * len(shape["divisions"][tier - 1])
    pool_cents = media["pool"] * CENTS_PER_DOLLAR
    return round(pool_cents * media["tier_shares"][tier - 1] / clubs_in_tier)


def _market_line(
    ref: float, metro_pop: float, beta: float, share: float, culture: float, culture_exp: float,
    pop_ref: float,
) -> float:
    return ref * (metro_pop / pop_ref) ** beta * share * culture**culture_exp


def attention_factor(pro_teams: int, config: dict, college_programs: int = 0) -> float:
    """Share of fans' attention left by other major-league teams and Power Four college
    programs: 1.0 at ref_teams."""
    comp = config["competition"]
    rivals = pro_teams + comp["college_weight"] * college_programs
    return ((1 + comp["ref_teams"]) / (1 + rivals)) ** comp["gamma"]


def _base_values(
    t: TierRef, metro_pop: float, share: float, culture: float, config: dict,
    attention: float = 1.0,
) -> BaseValues:
    market = config["market"]
    pop_ref = market["pop_ref"]
    com_exp = market["commercial_culture_exponent"]
    attendance = round(
        _market_line(t.attendance_ref, metro_pop, t.attendance_beta, share, culture, 1, pop_ref)
        * attention
    )
    ticket_yield = round(
        # Ticket yield: no market share and no culture term.
        _market_line(t.ticket_yield_ref_cents, metro_pop, t.ticket_yield_beta, 1.0, culture, 0,
                     pop_ref)
    )
    commercial = round(
        _market_line(t.commercial_ref_cents, metro_pop, t.commercial_beta, share, culture, com_exp,
                     pop_ref)
        * attention
    )
    other = round(
        _market_line(t.other_ref_cents, metro_pop, t.other_beta, share, culture, com_exp, pop_ref)
    )
    media = expected_media_cents(t.tier, config)
    revenue = (
        attendance * t.league_home_games * (ticket_yield + t.per_cap_cents)
        + commercial + other + media
    )
    return BaseValues(
        attendance=attendance,
        ticket_yield_cents=ticket_yield,
        commercial_cents=commercial,
        other_cents=other,
        media_cents=media,
        revenue_cents=revenue,
    )


def base_values(club: Club, world: World) -> BaseValues:
    """The market model: ref x (metro_pop / pop_ref)^beta x share x culture (exponents per line)."""
    return _base_values(
        world.tiers[club.tier], club.metro_pop, club.market_share, club.culture, world.config,
        attention_factor(club.pro_teams, world.config, club.college_programs),
    )


def tier_reference_revenue_cents(tier: int, world: World) -> int:
    """Base revenue of a reference club: metro_pop = pop_ref, share = 1, culture = 1."""
    pop_ref = world.config["market"]["pop_ref"]
    return _base_values(world.tiers[tier], pop_ref, 1.0, 1.0, world.config).revenue_cents


def annual_base_costs_cents(club: Club, world: World) -> int:
    """Squad budget plus ops, academy, stadium fixed and admin at base values (no travel)."""
    t = world.tiers[club.tier]
    revenue = base_values(club, world).revenue_cents
    scale = (revenue / tier_reference_revenue_cents(club.tier, world)) ** t.cost_elasticity
    squad = squad_budget_cents(club, world)
    fixed_refs = (t.ops_ref_cents, t.academy_ref_cents, t.stadium_fixed_ref_cents,
                  t.admin_ref_cents)
    return round(squad + sum(ref * scale for ref in fixed_refs))


def expected_revenue_cents(club: Club, world: World) -> int:
    """This season's expected revenue: base attendance and media, with ticket yield,
    commercial and other income moved by the club's standing (module 6 ranges)."""
    from pyramid.finance import (  # finance imports this module
        annual_commercial_cents, annual_other_cents, ticket_yield_cents)
    t = world.tiers[club.tier]
    bv = base_values(club, world)
    matchday = bv.attendance * t.league_home_games * (ticket_yield_cents(club, world)
                                                      + t.per_cap_cents)
    return (matchday + annual_commercial_cents(club, world) + annual_other_cents(club, world)
            + bv.media_cents)


def squad_budget_cents(club: Club, world: World) -> int:
    """Expected revenue - fixed costs - league away travel + the owner figure (a fan-owned
    club also holds back fan_surplus x revenue), never below squad_size x the tier's
    minimum wage."""
    from pyramid.finance import annual_fixed_costs_cents, expected_travel_cents
    revenue = expected_revenue_cents(club, world)
    figure = club.owner.figure_cents if club.owner else 0
    surplus = (world.config["owners"]["fan_surplus"] * revenue
               if club.owner and club.owner.owner_type == "fan_owned" else 0)
    budget = (revenue - sum(annual_fixed_costs_cents(club, world).values())
              - expected_travel_cents(club, world) + figure - surplus)
    floor = (world.config["players"]["squad_size"]
             * world.config["transfers"]["min_wage_usd"][club.tier - 1] * CENTS_PER_DOLLAR)
    return round(max(budget, floor))


def opening_cash_cents(club: Club, world: World) -> int:
    """Opening cash: [world].opening_cash_months of annual base costs, in integer cents."""
    months = world.config["world"]["opening_cash_months"]
    return round(annual_base_costs_cents(club, world) * months / MONTHS_PER_YEAR)
