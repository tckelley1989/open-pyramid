"""Module 4: players, the talent market and team ratings.

Spec: docs/phase_a_spec.md, section "Module 4: players and the talent market".
Constants: config.toml [players], [transfers], [team].
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import numpy as np
from numpy.random import Generator

from pyramid.finance import Cat, great_circle_miles, post
from pyramid.identity import is_blocked_player, load_names
from pyramid.precision import fix, fix_array, multipliers
from pyramid.staff import price_multiplier
from pyramid.staff import scout_sd as gm_scout_sd
from pyramid.world import CENTS_PER_DOLLAR
from pyramid.world import squad_budget_cents as _squad_budget_cents

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.world import Club, World

POSITIONS = ("GK", "DF", "MF", "FW")
PLAYER_ID_FORMAT = "p{:06d}"


@dataclass(frozen=True)
class Preferences:
    """Weights a player puts on a move, summing to 1 (BM.2; used from BM.3)."""
    money: float          # weight on wage
    time: float           # weight on playing time
    market: float         # weight on market size and tier
    home: float           # weight on being near home


@dataclass
class Player:
    player_id: str
    position: str            # "GK", "DF", "MF", "FW"
    age: int
    ability: int             # hidden current ability, 1-200
    potential: int           # hidden ceiling, ability <= potential <= 200
    home_grown: bool         # False for imports
    club_id: str | None      # a club_id; None = free agent
    wage_cents: int          # annual
    contract_end: int        # last season year of the contract
    name: str = ""           # generated (BM.2), unique among living players
    home_metro: str | None = None   # domestic players: a metro drawn by population; imports None
    pref: Preferences | None = None # what the player weighs when choosing a club (used from BM.3)
    joined: int | None = None       # BM.4: the season he joined his current club
    joined_club: str | None = None  # ... and that club (kept through a re-signing there)


@dataclass(frozen=True)
class TeamRating:
    attack: float            # ability units
    defense: float


# --- small helpers ---------------------------------------------------------------------

def _new_id(world: World) -> str:
    pid = PLAYER_ID_FORMAT.format(world.next_player_id)
    world.next_player_id += 1
    return pid


def _metros(world: World) -> tuple[list[str], np.ndarray]:
    """Every club metro (sorted) and its share of their combined population."""
    pops = {c.metro: c.metro_pop for c in world.clubs.values()}
    names = sorted(pops)
    weights = np.array([pops[m] for m in names], dtype=float)
    return names, weights / weights.sum()


def _taken_names(world: World) -> set[str]:
    return {p.name for p in world.players.values() if p.name}


def _draw_name(home_grown: bool, rng: Generator, taken: set[str]) -> str:
    """First + last from the domestic or import lists; redrawn while blocked (a real player
    or club in [blocklist]) or already held by a living player."""
    lists = load_names()["player_names"]
    first, last = (("domestic_first", "domestic_last") if home_grown
                   else ("import_first", "import_last"))
    while True:
        name = f"{lists[first][int(rng.integers(len(lists[first])))]} " \
               f"{lists[last][int(rng.integers(len(lists[last])))]}"
        if name not in taken and not is_blocked_player(name):
            taken.add(name)
            return name


def _give_identity(p: Player, world: World, rng: Generator, taken: set[str],
                   metros: tuple[list[str], np.ndarray] | None = None) -> None:
    """A new player's home metro (domestic only), preferences and name, in that order."""
    if p.home_grown:
        names, weights = metros or _metros(world)
        p.home_metro = names[int(rng.choice(len(names), p=weights))]
    p.pref = Preferences(*(float(x) for x in rng.dirichlet(world.config["market_pref"]["dirichlet"])))
    p.name = _draw_name(p.home_grown, rng, taken)


def _league_club_ids(world: World) -> list[str]:
    """Clubs that take part in the window: every club in a league, in club_id order."""
    return sorted(cid for lg in world.leagues for cid in lg.club_ids)


def _roster_spots(world: World) -> int:
    return world.config["players"]["squad_size"] * len(_league_club_ids(world))


def _pool_target(world: World) -> int:
    return round(world.config["players"]["pool_ratio"] * _roster_spots(world))


def _apportion(total: int, weights: dict[str, float]) -> dict[str, int]:
    """Split total into integers proportional to weights (largest remainder, ties by key order)."""
    wsum = sum(weights.values())
    if total <= 0 or wsum <= 0:
        return {k: 0 for k in weights}
    exact = {k: total * w / wsum for k, w in weights.items()}
    out = {k: math.floor(v) for k, v in exact.items()}
    left = total - sum(out.values())
    order = sorted(weights, key=lambda k: (-(exact[k] - out[k]), list(weights).index(k)))
    for k in order[:left]:
        out[k] += 1
    return out


def _draw_potential(n: int, rng: Generator, cfg: dict) -> np.ndarray:
    """Exponential talent tail: count at or above a falls by e every ability_scale points."""
    raw = cfg["ability_min"] + rng.exponential(cfg["ability_scale"], size=n)
    return np.clip(np.rint(raw), cfg["ability_min"], cfg["ability_max"]).astype(int)


def _ability_at_age(potential: np.ndarray, age: np.ndarray, cfg: dict) -> np.ndarray:
    """youth_start_frac of potential at age_min, rising linearly to potential at peak_age."""
    span = cfg["peak_age"] - cfg["age_min"]
    t = np.clip((age - cfg["age_min"]) / span, 0.0, 1.0)
    frac = cfg["youth_start_frac"] + (1 - cfg["youth_start_frac"]) * t
    return np.clip(np.rint(potential * frac), 1, potential).astype(int)


def _min_wage_cents(tier: int, world: World) -> int:
    return round(world.config["transfers"]["min_wage_usd"][tier - 1] * CENTS_PER_DOLLAR)


def _window_day(world: World) -> date:
    month, day = (int(x) for x in world.config["transfers"]["window"].split("-"))
    return date(world.season_year, month, day)


def asking_wage_cents(player: Player, club: Club, world: World) -> int:
    """What the player asks of this club: imports want world wage x import_premium,
    home-grown players world wage / home_preference; never below the club's minimum wage."""
    tcfg = world.config["transfers"]
    ww = world_wage_cents(player.ability, tcfg)
    want = ww * tcfg["import_premium"] if not player.home_grown else ww / tcfg["home_preference"]
    return max(_min_wage_cents(club.tier, world), round(want))


def squad_of(club_id: str, world: World) -> list[Player]:
    """Players under contract at a club, in player_id order."""
    return sorted((p for p in world.players.values() if p.club_id == club_id),
                  key=lambda p: p.player_id)


def _squads(world: World) -> dict[str, list[Player]]:
    """Every club's squad in one pass: club_id -> players in player_id order (squad_of for all)."""
    out: dict[str, list[Player]] = {}
    for pid in sorted(world.players):
        p = world.players[pid]
        if p.club_id is not None:
            out.setdefault(p.club_id, []).append(p)
    return out


# --- public functions ---------------------------------------------------------------------

def generate_pool(world: World, rng: Generator) -> dict[str, Player]:
    """The domestic pool at world creation: pool_ratio x roster spots, exponential talent tail."""
    cfg = world.config["players"]
    n = _pool_target(world)
    counts = _apportion(n, {pos: cfg["squad_template"][pos] for pos in POSITIONS})
    positions = np.array([pos for pos in POSITIONS for _ in range(counts[pos])])
    positions = positions[rng.permutation(n)]
    ages = rng.integers(cfg["age_min"], cfg["age_max"] + 1, size=n)
    potentials = _draw_potential(n, rng, cfg)
    abilities = _ability_at_age(potentials, ages, cfg)
    pool: dict[str, Player] = {}
    for i in range(n):
        pid = _new_id(world)
        pool[pid] = Player(
            player_id=pid, position=str(positions[i]), age=int(ages[i]),
            ability=int(abilities[i]), potential=int(potentials[i]), home_grown=True,
            club_id=None, wage_cents=0, contract_end=world.season_year - 1,
        )
    taken, metros = _taken_names(world), _metros(world)
    for pid in sorted(pool):
        _give_identity(pool[pid], world, rng, taken, metros)
    return pool


def squad_budget_cents(club: Club, world: World) -> int:
    """Re-exported from world.py so module 4 callers have one import."""
    return _squad_budget_cents(club, world)


def world_wage_cents(ability: int, cfg: dict) -> int:
    """world_wage_ref x 2^((ability - ref_ability) / doubling), in cents. cfg = [transfers]."""
    ref = cfg["world_wage_ref_usd"] * CENTS_PER_DOLLAR
    return round(ref * 2 ** ((ability - cfg["world_wage_ref_ability"]) / cfg["world_wage_doubling"]))


def develop(players: dict[str, Player], rng: Generator, cfg: dict) -> None:
    """Age a year; grow toward potential before peak_age, decline after decline_age; retire.

    cfg = [players]. Retired players are removed from `players`.
    """
    retired = []
    for pid in sorted(players):
        p = players[pid]
        p.age += 1
        if p.age < cfg["peak_age"]:
            gain = cfg["growth_rate"] * (p.potential - p.ability) + rng.normal(0, cfg["growth_sd"])
            p.ability = int(min(max(round(p.ability + gain), 1), p.potential))
        elif p.age >= cfg["decline_age"]:
            loss = cfg["decline_per_year"] + rng.normal(0, cfg["decline_sd"])
            p.ability = int(min(max(round(p.ability - loss), 1), p.potential))
        if p.age > cfg["retire_max_age"]:
            retired.append(pid)
        elif p.age >= cfg["retire_from_age"]:
            chance = cfg["retire_prob_per_year"] * (p.age - cfg["retire_from_age"] + 1)
            if rng.random() < chance:
                retired.append(pid)
    for pid in retired:
        del players[pid]


def youth_intake(world: World, rng: Generator) -> list[Player]:
    """New 17-year-old free agents, enough to hold the pool near pool_ratio x roster spots.

    The pool counts home-grown players. Positions go where the pool is short of the template.
    """
    cfg = world.config["players"]
    target = _pool_target(world)
    home = [p for p in world.players.values() if p.home_grown]
    n = max(0, target - len(home))
    if n == 0:
        return []
    shares = _apportion(target, {pos: cfg["squad_template"][pos] for pos in POSITIONS})
    have = {pos: sum(p.position == pos for p in home) for pos in POSITIONS}
    deficits = {pos: max(0, shares[pos] - have[pos]) for pos in POSITIONS}
    if sum(deficits.values()) == 0:
        deficits = {pos: cfg["squad_template"][pos] for pos in POSITIONS}
    counts = _apportion(n, deficits)
    potentials = _draw_potential(n, rng, cfg)
    ages = np.full(n, cfg["age_min"])
    abilities = _ability_at_age(potentials, ages, cfg)
    new: list[Player] = []
    taken, metros = _taken_names(world), _metros(world)
    i = 0
    for pos in POSITIONS:
        for _ in range(counts[pos]):
            pid = _new_id(world)
            p = Player(player_id=pid, position=pos, age=int(ages[i]), ability=int(abilities[i]),
                       potential=int(potentials[i]), home_grown=True, club_id=None,
                       wage_cents=0, contract_end=world.season_year - 1)
            _give_identity(p, world, rng, taken, metros)
            world.players[pid] = p
            new.append(p)
            i += 1
    return new


def _expire_contracts(world: World) -> None:
    """Players at league clubs whose contract has ended become free agents."""
    in_window = set(_league_club_ids(world))
    for p in world.players.values():
        if p.club_id in in_window and p.contract_end < world.season_year:
            p.club_id = None
            p.wage_cents = 0


def _open_slots(club_id: str, world: World) -> dict[str, int]:
    template = world.config["players"]["squad_template"]
    have = {pos: 0 for pos in POSITIONS}
    for p in world.players.values():
        if p.club_id == club_id:
            have[p.position] += 1
    return {pos: template[pos] - have[pos] for pos in POSITIONS}


# --- the market (steps 5 to 8) ------------------------------------------------------------

def _import_ability(afford: float, min_wage: int, world: World) -> int | None:
    """Highest ability an import can have whose asking wage fits in `afford`."""
    pcfg, tcfg = world.config["players"], world.config["transfers"]

    def ask(a: int) -> int:
        return max(min_wage, round(world_wage_cents(a, tcfg) * tcfg["import_premium"]))

    if ask(pcfg["ability_min"]) > afford:
        return None
    ref = tcfg["world_wage_ref_usd"] * CENTS_PER_DOLLAR * tcfg["import_premium"]
    guess = fix(tcfg["world_wage_ref_ability"] + tcfg["world_wage_doubling"] * math.log2(
        max(afford, 1) / ref), world.config)
    a = int(min(max(math.floor(guess) + 1, pcfg["ability_min"]), pcfg["ability_max"]))
    while a > pcfg["ability_min"] and ask(a) > afford:
        a -= 1
    while a < pcfg["ability_max"] and ask(a + 1) <= afford:
        a += 1
    return a


def _contract_years(age: int, rng: Generator, world: World) -> int:
    """Contract length by age band: up to peak_age, to decline_age, older ([market])."""
    pcfg, bands = world.config["players"], world.config["market"]["contract_years_by_age"]
    band = (bands[0] if age <= pcfg["peak_age"] else bands[1] if age <= pcfg["decline_age"]
            else bands[2])
    return int(rng.integers(band[0], band[1] + 1))


def _sign(p: Player, club: Club, world: World, rng: Generator, wage: int) -> None:
    """A new contract at the agreed wage, locked until it ends or he moves. Tenure restarts
    unless he re-signs with the club he joined."""
    if p.joined_club != club.club_id:
        p.joined, p.joined_club = world.season_year, club.club_id
    p.club_id = club.club_id
    p.contract_end = world.season_year + _contract_years(p.age, rng, world) - 1
    p.wage_cents = wage


def _make_import(ability: int, position: str, world: World, rng: Generator,
                 taken: set[str] | None = None) -> Player:
    lo, hi = world.config["players"]["import_age"]
    pid = _new_id(world)
    p = Player(player_id=pid, position=position, age=int(rng.integers(lo, hi + 1)),
               ability=ability, potential=ability, home_grown=False, club_id=None,
               wage_cents=0, contract_end=world.season_year - 1)
    _give_identity(p, world, rng, _taken_names(world) if taken is None else taken)
    world.players[pid] = p
    return p


# --- the market (BM.3: deferred acceptance; replaces Phase A steps 4, 4b, 5, 6 and 8) --------

ABROAD = -2          # a player holding the abroad offer
NOBODY = -1


def _metro_coords(world: World) -> dict[str, tuple[float, float]]:
    """Each metro's location: its first club's ground, in club_id order."""
    out: dict[str, tuple[float, float]] = {}
    for cid in sorted(world.clubs):
        c = world.clubs[cid]
        out.setdefault(c.metro, (c.lat, c.lon))
    return out


def market_score(club: Club, world: World) -> float:
    """ln(metro population / metro_ref) / metro_scale + the tier's bonus."""
    m = world.config["market"]
    return fix(math.log(club.metro_pop / m["metro_ref"]) / m["metro_scale"]
               + m["tier_bonus"][club.tier - 1], world.config)


def home_score(p: Player, club: Club, world: World, coords: dict) -> float:
    """exp(-miles from home / home_miles); a flat import_home for imports."""
    m = world.config["market"]
    if p.home_metro is None:
        return m["import_home"]
    lat, lon = coords[p.home_metro]
    return _home_at(lat, lon, club, world)


_HOME_CACHE: dict[tuple, float] = {}   # a pure function of coordinates and config


def _home_at(lat: float, lon: float, club: Club, world: World) -> float:
    """exp(-miles from (lat, lon) to the club / home_miles), at fixed precision."""
    cfg = world.config
    key = (lat, lon, club.lat, club.lon, cfg["market"]["home_miles"],
           cfg["travel"]["earth_radius_miles"], cfg["determinism"]["decimals"])
    if key not in _HOME_CACHE:
        miles = great_circle_miles(lat, lon, club.lat, club.lon, cfg["travel"])
        _HOME_CACHE[key] = fix(math.exp(-miles / cfg["market"]["home_miles"]), cfg)
    return _HOME_CACHE[key]


def _home_scores(home_of: np.ndarray, homes: list[tuple[float, float]], club: Club,
                 world: World) -> np.ndarray:
    """home_score for many players at once: home_of[j] indexes homes (the distinct home metros'
    coordinates), -1 for an import. Scalar math once per home metro, not numpy's vectorized
    trigonometry, whose last bit depends on the CPU (BM.6a)."""
    scores = np.array([_home_at(lat, lon, club, world) for lat, lon in homes]
                      + [world.config["market"]["import_home"]])
    return scores[home_of]          # -1 picks the import score at the end


def squad_roles(squad: list[Player], world: World) -> dict[str, str]:
    """Each player's role in his squad: starter, rotation or bench, by ability rank at his
    position (ties: player_id), as role_time counts it."""
    formation, out = world.config["players"]["formation"], {}
    for pos in POSITIONS:
        at_pos = sorted((p for p in squad if p.position == pos), key=lambda p: (-p.ability, p.player_id))
        for rank, p in enumerate(at_pos, start=1):
            out[p.player_id] = ("starter" if rank <= formation[pos] else
                                "rotation" if rank == formation[pos] + 1 else "bench")
    return out


def role_time(rank: int, position: str, world: World) -> float:
    """Playing time for the rank a player would hold at his position (1 = best)."""
    starters = world.config["players"]["formation"][position]
    t = world.config["market"]["time_by_role"]
    return t["starter"] if rank <= starters else t["rotation"] if rank == starters + 1 else t["bench"]


def utility(p: Player, wage: float, reference: float, time: float, market: float,
            home: float) -> float:
    """U = money x ln(wage / reference) + time x playing time + market x market score
    + home x home score."""
    w = p.pref
    return (w.money * math.log(wage / reference) + w.time * time + w.market * market
            + w.home * home)


REASONS = ("money", "playing time", "market", "home")   # the Window screen's top reason


def utility_terms(p: Player, wage: float, reference: float, time: float, market: float,
                  home: float) -> list[float]:
    """utility's four weighted terms, in REASONS order (they sum to the utility)."""
    w = p.pref
    return [w.money * math.log(wage / reference), w.time * time, w.market * market,
            w.home * home]


def top_reason(gain: list[float]) -> str:
    """The REASONS entry with the largest gain (ties: the first)."""
    return REASONS[max(range(len(REASONS)), key=lambda i: (gain[i], -i))]


def _abroad_terms(p: Player, world: World) -> list[float]:
    tcfg, m = world.config["transfers"], world.config["market"]
    ww = world_wage_cents(p.ability, tcfg)
    return utility_terms(p, ww, ww / tcfg["home_preference"], m["abroad_time"], m["abroad_market"],
                         0.0)


def abroad_eligible(p: Player, world: World) -> bool:
    """Home-grown players at or above drain_min_ability get an offer from abroad."""
    return p.home_grown and p.ability >= world.config["transfers"]["drain_min_ability"]


def abroad_utility(p: Player, world: World) -> float:
    """The world offer: world wage against world wage / home_preference, abroad_time,
    abroad_market, home 0."""
    tcfg, m = world.config["transfers"], world.config["market"]
    ww = world_wage_cents(p.ability, tcfg)
    return fix(utility(p, ww, ww / tcfg["home_preference"], m["abroad_time"], m["abroad_market"],
                       0.0), world.config)


def _rank_at(ability: float, position: str, squad: list[Player], exclude: str | None = None) -> int:
    return 1 + sum(1 for q in squad if q.position == position and q.player_id != exclude
                   and q.ability > ability)


def _abroad_departures(world: World, ledger: list[Entry], coords: dict) -> list[dict]:
    """Contracted players weigh abroad against staying; those who prefer abroad leave and
    their club books the sale fee (sale_fee_multiple x world wage, TRANSFER). Returns the
    Window screen's line for each."""
    tcfg = world.config["transfers"]
    in_window = set(_league_club_ids(world))
    day = _window_day(world)
    index = _squads(world)
    squads = {cid: index.get(cid, []) for cid in sorted(in_window)}
    gone = []
    for pid in sorted(world.players):
        p = world.players[pid]
        if p.club_id not in in_window or not abroad_eligible(p, world):
            continue
        club = world.clubs[p.club_id]
        stay_args = (p, p.wage_cents, asking_wage_cents(p, club, world),
                     role_time(_rank_at(p.ability, p.position, squads[club.club_id], pid),
                               p.position, world),
                     market_score(club, world), home_score(p, club, world, coords))
        stay = fix(utility(*stay_args), world.config)
        if abroad_utility(p, world) > stay:
            fee = round(tcfg["sale_fee_multiple"] * world_wage_cents(p.ability, tcfg))
            post(world, ledger, club.club_id, day, Cat.TRANSFER, fee,
                 f"{p.name or pid} ({pid}) sold abroad (ability {p.ability})")
            gain = [a - b for a, b in zip(_abroad_terms(p, world), utility_terms(*stay_args))]
            gone.append(_line("abroad", p, club.club_id, None, fee,
                              world_wage_cents(p.ability, tcfg), top_reason(gain)))
    for line in gone:
        del world.players[line["player_id"]]
    return gone


def _line(kind: str, p: Player, from_club: str | None, to_club: str | None, fee: int,
          wage: int, reason: str) -> dict:
    """One line of the Window screen (world.last_window["detail"])."""
    return {"kind": kind, "player_id": p.player_id, "name": p.name or p.player_id,
            "position": p.position, "age": p.age, "ability": p.ability, "from": from_club,
            "to": to_club, "fee_cents": int(fee), "wage_cents": int(wage), "reason": reason}


OWN = -3             # a contracted player holding his own club (staying)


def _years_left(p: Player, world: World) -> int:
    return max(p.contract_end - world.season_year + 1, 0)


def value_to_club_cents(p: Player, squad: list[Player], world: World) -> int:
    """What a player is worth to his club: the world-wage edge over the next-best player at his
    position who'd take his place in the XI, x his remaining contract years, x a tenure premium
    (tenure_premium per season at the club, at most tenure_cap). 0 if he doesn't start."""
    pcfg, tcfg, mcfg = world.config["players"], world.config["transfers"], world.config["market"]
    at_pos = sorted((q for q in squad if q.position == p.position),
                    key=lambda q: (-q.ability, q.player_id))
    starters = pcfg["formation"][p.position]
    if p not in at_pos[:starters]:
        return 0
    others = [q for q in at_pos if q is not p]
    replacement = others[starters - 1].ability if len(others) >= starters else pcfg["ability_min"]
    edge = world_wage_cents(p.ability, tcfg) - world_wage_cents(replacement, tcfg)
    tenure = world.season_year - p.joined if p.joined is not None else 0
    premium = 1 + min(mcfg["tenure_premium"] * max(tenure, 0), mcfg["tenure_cap"])
    return max(0, round(edge * _years_left(p, world) * premium))


def sale_floor_cents(p: Player, club: Club, squad: list[Player], world: World) -> int:
    """The smallest fee his club accepts: sell_fee_floor (pe_sell_fee_floor for a private
    equity owner and a player at or past peak_age) x his remaining contract wages, and at least
    his value to the club."""
    mcfg = world.config["market"]
    pe = club.owner is not None and club.owner.owner_type == "private_equity"
    floor = (mcfg["pe_sell_fee_floor"] if pe and p.age >= world.config["players"]["peak_age"]
             else mcfg["sell_fee_floor"])
    return max(round(floor * p.wage_cents * _years_left(p, world)),
               value_to_club_cents(p, squad, world))


def release_plan(club: Club, squad: list[Player], budget_cents: int, year: int,
                 world: World) -> list[tuple[Player, int]]:
    """Who a club would release to fit budget x (1 + its owner type's overspend_tol), and the
    buyout of each, at a window in `year`: its lowest ability-per-dollar players, until its
    locked wages plus the minimum wage for every open place fit. Changes nothing."""
    mcfg, size = world.config["market"], world.config["players"]["squad_size"]
    tol = world.config["gm"]["overspend_tol"].get(club.owner.owner_type, 0.0) if club.owner else 0.0
    hard = budget_cents * (1 + tol)
    floor = _min_wage_cents(club.tier, world)
    squad, out = list(squad), []
    while squad and sum(q.wage_cents for q in squad) + floor * (size - len(squad)) > hard:
        p = min(squad, key=lambda q: (q.ability / max(q.wage_cents, 1), q.player_id))
        years = max(p.contract_end - year + 1, 0)
        out.append((p, round(mcfg["release_buyout"] * p.wage_cents * years)))
        squad.remove(p)
    return out


def release_over_budget(world: World, ledger: list[Entry]) -> list[str]:
    """Before offers: a club whose locked wages plus the minimum wage for every open place
    exceed budget x (1 + its owner type's overspend_tol) releases its lowest ability-per-dollar
    players until it fits, each for release_buyout x his remaining contract wages (TRANSFER)."""
    day = _window_day(world)
    released = []
    index = _squads(world)
    for cid in _league_club_ids(world):
        club = world.clubs[cid]
        plan = release_plan(club, index.get(cid, []), squad_budget_cents(club, world),
                            world.season_year, world)
        for p, buyout in plan:
            if buyout:
                post(world, ledger, cid, day, Cat.TRANSFER, -buyout,
                     f"{p.name or p.player_id} ({p.player_id}) released")
            p.club_id, p.wage_cents = None, 0
            released.append(p.player_id)
    return released


def _market(world: World, ledger: list[Entry], rng: Generator) -> dict:
    """The window's market: abroad departures, import candidates, deferred-acceptance offer
    rounds, signing, fill. Returns a report (also kept in world.last_window)."""
    tcfg, mcfg, pcfg = world.config["transfers"], world.config["market"], world.config["players"]
    coords = _metro_coords(world)
    abroad_gone = _abroad_departures(world, ledger, coords)
    was_at = {pid: p.club_id for pid, p in world.players.items() if p.club_id is not None}
    wage_was = {pid: p.wage_cents for pid, p in world.players.items() if p.club_id is not None}
    n_posted = len(ledger)
    released = release_over_budget(world, ledger)
    buyout = {pid: -e.cents for e in ledger[n_posted:] for pid in released
              if e.memo.endswith(f"({pid}) released")}
    detail = list(abroad_gone)
    detail += [_line("release", world.players[pid], was_at[pid], None, buyout.get(pid, 0),
                     wage_was[pid], "") for pid in released]

    club_ids = _league_club_ids(world)
    clubs = [world.clubs[cid] for cid in club_ids]
    ci_of = {cid: i for i, cid in enumerate(club_ids)}
    budgets = np.array([squad_budget_cents(c, world) for c in clubs], dtype=float)
    cap = np.floor(tcfg["max_wage_share"] * budgets)     # money limits in whole cents (BM.6a)
    gcfg = world.config["gm"]
    gm_s = np.array([c.gm.s if c.gm else 0.5 for c in clubs])
    tol = np.array([gcfg["overspend_tol"].get(c.owner.owner_type, 0.0) if c.owner else 0.0
                    for c in clubs])
    hard = np.floor(budgets * (1 + tol))   # the hard budget: owner type's overspend tolerance
    min_wage = np.array([_min_wage_cents(c.tier, world) for c in clubs], dtype=float)
    index = _squads(world)
    squads = {cid: index.get(cid, []) for cid in club_ids}
    committed = np.array([sum(p.wage_cents for p in squads[cid]) for cid in club_ids], dtype=float)
    template = pcfg["squad_template"]
    open_slots = [{pos: template[pos] - sum(q.position == pos for q in squads[cid])
                   for pos in POSITIONS} for cid in club_ids]
    slots_allowed = [tcfg["import_slots"][c.tier - 1] for c in clubs]
    imports_used = [sum(not p.home_grown for p in squads[cid]) for cid in club_ids]

    # The general manager's plan: budget left after locked wages, split over open places by
    # the role each place would have (starter, rotation, bench) in proportion to plan_weight.
    weights = gcfg["plan_weight"]
    plan = []
    for i, cid in enumerate(club_ids):
        roles = []
        for pos in POSITIONS:
            have = sum(q.position == pos for q in squads[cid])
            for extra in range(open_slots[i][pos]):
                n_ahead = have + extra
                roles.append("starter" if n_ahead < pcfg["formation"][pos] else
                             "rotation" if n_ahead == pcfg["formation"][pos] else "bench")
        total = sum(weights[r] for r in roles)
        left = max(budgets[i] - committed[i], 0.0)
        plan.append({r: (left * w / total if total else 0.0) for r, w in weights.items()})

    # Import candidates: one per club with an open place and a free import slot.
    candidates: list[str] = []
    taken = _taken_names(world)
    for i, club in enumerate(clubs):
        n_open = sum(open_slots[i].values())
        if n_open == 0 or imports_used[i] >= slots_allowed[i]:
            continue
        afford = min(cap[i], hard[i] - committed[i] - min_wage[i] * (n_open - 1),
                     math.floor(plan[i]["starter"] * price_multiplier(gm_s[i], True, world.config)))
        ability = _import_ability(afford, int(min_wage[i]), world)
        if ability is None:
            continue

        def weakest(pos: str) -> float:
            have = sorted((q.ability for q in squads[club.club_id] if q.position == pos),
                          reverse=True)[:pcfg["formation"][pos]]
            return have[-1] if len(have) == pcfg["formation"][pos] else 0.0

        pos = min((q for q in POSITIONS if open_slots[i][q] > 0),
                  key=lambda q: (weakest(q), POSITIONS.index(q)))
        candidates.append(_make_import(ability, pos, world, rng, taken).player_id)

    # The available players, in player_id order: every free agent, and every player under
    # contract at a league club (his club sells only for a fee it accepts).
    fa = sorted((p for p in world.players.values() if p.club_id is None or p.club_id in ci_of),
                key=lambda p: p.player_id)
    n, k = len(fa), len(clubs)
    seller = np.array([ci_of[p.club_id] if p.club_id is not None else -1 for p in fa], dtype=int)
    contracted = seller >= 0
    fee_mult = tcfg["transfer_fee_multiple"]
    fee_cap = np.floor(tcfg["transfer_budget_share"] * budgets)
    req_fee = np.zeros(n)                 # the smallest fee his club accepts
    for j in np.flatnonzero(contracted):
        p = fa[j]
        req_fee[j] = sale_floor_cents(p, world.clubs[p.club_id], squads[p.club_id], world)
    fees_held = np.zeros(k)
    sold = np.zeros(n, dtype=bool)        # a bid accepted: his old place is open
    pos_index = {pos: i for i, pos in enumerate(POSITIONS)}
    fa_pos = np.array([pos_index[p.position] for p in fa], dtype=int)
    fa_home = np.array([p.home_grown for p in fa], dtype=bool)
    tiers = sorted({c.tier for c in clubs})
    want = []                             # asking_wage_cents before the tier minimum, per player
    for p in fa:
        ww = world_wage_cents(p.ability, tcfg)
        want.append(round(ww * tcfg["import_premium"] if not p.home_grown
                          else ww / tcfg["home_preference"]))
    ref = {t: np.array([max(_min_wage_cents(t, world), w) for w in want], dtype=float)
           for t in tiers}
    sds = np.array([gm_scout_sd(x, world.config) for x in gm_s])
    perceived = fix_array(np.array([p.ability for p in fa], dtype=float)[None, :]
                          + rng.normal(0, 1, size=(k, n)) * sds[:, None], world.config)
    mscore = [market_score(c, world) for c in clubs]
    held_by = np.full(n, NOBODY, dtype=int)
    held_wage = np.zeros(n)
    held_u = np.full(n, -np.inf)
    stay_terms: dict[int, list[float]] = {}   # a contracted player's terms for staying
    runner_up = np.full(n, NOBODY, dtype=int)  # his best other alternative at the last settlement
    runner_steps = np.zeros(n, dtype=int)
    held_steps = np.zeros(n, dtype=int)        # raise steps of the offer he holds
    for j, p in enumerate(fa):
        if contracted[j]:                                # he holds staying at his club
            club = world.clubs[p.club_id]
            rank = _rank_at(p.ability, p.position, squads[p.club_id], p.player_id)
            stay_args = (p, p.wage_cents, asking_wage_cents(p, club, world),
                         role_time(rank, p.position, world), market_score(club, world),
                         home_score(p, club, world, coords))
            held_by[j], held_u[j] = OWN, fix(utility(*stay_args), world.config)
            stay_terms[j] = utility_terms(*stay_args)
        elif abroad_eligible(p, world):
            held_by[j], held_u[j] = ABROAD, abroad_utility(p, world)
    covered = [{pos: 0 for pos in POSITIONS} for _ in clubs]
    held_sum = np.zeros(k)
    held_imports = [0] * k
    order = sorted(range(k), key=lambda i: (-budgets[i], club_ids[i]))
    place = {ci: i for i, ci in enumerate(order)}
    rank_key = lambda ci: (budgets[ci], -place[ci])        # ties: richer, then earlier
    by_pos = {pos: np.flatnonzero(fa_pos == pos_index[pos]) for pos in POSITIONS}
    rounds = 0
    history: list[int] = []
    bid_counts: list[int] = []

    step = math.log(1 + mcfg["raise_step"])
    # The raise grid: wage k = round(reference x (1 + raise_step)^k), from a table built by
    # repeated multiplication. Steps are found by search in the table and exact comparison
    # in whole cents, with no log or pow (BM.6a).
    lowest_ref = min(float(r.min()) for r in ref.values()) if n else 1.0
    mult = multipliers(mcfg["raise_step"], max(float(cap.max()) if k else 1.0, 1.0) / lowest_ref)
    last = len(mult) - 1

    def grid_steps(top: np.ndarray, r: np.ndarray) -> np.ndarray:
        """The most raise steps whose grid wage fits in `top` (whole cents), for top >= r. The
        table runs past every top / r, so the search stays inside it."""
        kk = np.searchsorted(mult, top / r, side="right") - 1   # mult[kk] <= top / r
        kk -= np.rint(r * mult[kk]) > top          # rounding to whole cents moves it one step
        return kk + (np.rint(r * mult[kk + 1]) <= top)      # at most, either way

    mult_list = mult.tolist()

    def grid_step(top: float, r: float) -> int:
        """grid_steps for one wage: the same exact comparisons in plain floats."""
        if top < r:
            return -1
        kk = min(bisect.bisect_right(mult_list, top / r) - 1, last)
        if round(r * mult_list[kk]) > top:
            kk -= 1
        elif kk < last and round(r * mult_list[kk + 1]) <= top:
            kk += 1
        return kk

    def fee_steps(r: float, req: float) -> int:
        """The fewest raise steps whose fee (transfer_fee_multiple x grid wage) reaches req."""
        kk = max(grid_step(req / fee_mult, r), 0)
        while kk < last and round(fee_mult * round(r * mult[kk])) < req:
            kk += 1
        while kk > 0 and round(fee_mult * round(r * mult[kk - 1])) >= req:
            kk -= 1
        return kk
    money = np.array([p.pref.money for p in fa])
    fa_pref = np.array([[p.pref.time, p.pref.market, p.pref.home] for p in fa])
    t_cfg, formation = mcfg["time_by_role"], pcfg["formation"]
    metros = sorted({p.home_metro for p in fa if p.home_metro})
    homes = [coords[m] for m in metros]
    metro_at = {m: i for i, m in enumerate(metros)}
    home_of = np.array([metro_at[p.home_metro] if p.home_metro else -1 for p in fa], dtype=int)
    start = np.array([formation[POSITIONS[q]] for q in fa_pos])
    time_of, home_of_club = [], []   # each club's playing time and home score, per player
    useful = []   # spec: a contracted target must start for the club or beat its weakest there
    base_u = []   # each club's offer utility for each player at his reference wage
    price = []    # each club's general manager's price for each player (Ruling 6)
    for ci, club in enumerate(clubs):
        rank = np.ones(n)
        for pos in POSITIONS:
            sel = fa_pos == pos_index[pos]
            have = np.sort([q.ability for q in squads[club.club_id] if q.position == pos])[::-1]
            rank[sel] = 1 + np.searchsorted(-have, -perceived[ci, sel], side="left")
        time = np.where(rank <= start, t_cfg["starter"],
                        np.where(rank == start + 1, t_cfg["rotation"], t_cfg["bench"]))
        weakest = np.array([min((q.ability for q in squads[club.club_id] if q.position == pos),
                                default=0.0) for pos in POSITIONS])
        useful.append(~contracted | (rank <= start) | (perceived[ci] > weakest[fa_pos]))
        home = _home_scores(home_of, homes, club, world)
        time_of.append(time)
        home_of_club.append(home)
        base_u.append(fix_array(fa_pref[:, 0] * time + fa_pref[:, 1] * mscore[ci]
                                + fa_pref[:, 2] * home, world.config))
        pl = plan[ci]
        price.append(np.floor(np.where(
            rank <= start, pl["starter"] * price_multiplier(gm_s[ci], True, world.config),
            np.where(rank == start + 1, pl["rotation"], pl["bench"])
            * price_multiplier(gm_s[ci], False, world.config))))
    held_umax = held_u.copy()     # what the holder could still offer: rivals must beat it
    void = np.zeros((k, n), dtype=bool)   # bids found out of reach at settlement
    # Ruling 8: a released player can't sign again with the club that released him this window.
    barred = np.zeros((k, n), dtype=bool)
    j_of = {p.player_id: j for j, p in enumerate(fa)}
    for pid in released:
        if pid in j_of and was_at[pid] in ci_of:
            barred[ci_of[was_at[pid]], j_of[pid]] = True
    void |= barred

    def limit_for(ci: int, extra: float = 0.0, place_open: bool = True) -> float:
        """The hard limit on one more wage: budget x (1 + the owner type's overspend_tol) less
        locked wages, held offers and `extra`, less the minimum wage for every other open
        place, at most max_wage_share x budget. place_open: his place is not yet covered."""
        uncovered = sum(open_slots[ci][q] - covered[ci][q] for q in POSITIONS)
        others = max(uncovered - 1, 0) if place_open else uncovered
        left = hard[ci] - committed[ci] - held_sum[ci] - extra
        return min(cap[ci], left - min_wage[ci] * others)

    def best_offer(ci: int, j: int, limit: float, fee_extra: float = 0.0) -> tuple[float, int]:
        """(utility, raise steps) of a club's best possible offer: the highest grid wage within
        its general manager's price and its hard limit."""
        r = ref[clubs[ci].tier][j]
        limit = min(limit, price[ci][j])
        if contracted[j]:                                # the fee must fit his fee budget
            limit = min(limit, math.floor((fee_cap[ci] - fees_held[ci] - fee_extra) / fee_mult))
            if limit * fee_mult < req_fee[j] or seller[j] == ci:
                return -np.inf, -1
        steps = grid_step(float(math.floor(limit)), float(r))
        if steps < 0:
            return -np.inf, -1
        if contracted[j] and round(fee_mult * round(r * mult[steps])) < req_fee[j]:
            return -np.inf, -1                           # no grid wage gives a fee he'd accept
        return fix(base_u[ci][j] + money[j] * steps * step, world.config), steps

    slices: dict = {}   # (club, position) -> that club's fixed arrays for the position
    # A (club, position) that found nothing to bid for, and the state it found nothing in. The
    # set of targets only grows when the club's limit or fee room grows, its import slots free
    # up, it loses a player it held (club_ver), or a rival's best offer for a player at that
    # position falls (pos_ver); until then the search would find nothing again.
    empty: dict = {}
    club_ver = [0] * k
    pos_ver = {pos: 0 for pos in POSITIONS}
    while rounds < mcfg["max_rounds"]:
        rounds += 1
        bids: dict[int, list[tuple[float, int, int]]] = {}
        bid_on = np.zeros((k, n), dtype=bool)
        for ci in order:
            tier = clubs[ci].tier
            pending, pending_imports, pending_fees = 0.0, 0, 0.0
            for pos in POSITIONS:
                for slot in range(open_slots[ci][pos] - covered[ci][pos]):
                    limit = limit_for(ci, pending)
                    if limit < 1:
                        break
                    fee_room = (fee_cap[ci] - fees_held[ci] - pending_fees) / fee_mult
                    full = imports_used[ci] + held_imports[ci] + pending_imports >= slots_allowed[ci]
                    if slot == 0:
                        seen = empty.get((ci, pos))
                        if (seen is not None and limit <= seen[0] and fee_room <= seen[1]
                                and (full or not seen[2]) and seen[3] == pos_ver[pos]
                                and seen[4] == club_ver[ci]):
                            break
                    sl = slices.get((ci, pos))
                    if sl is None:                           # fixed for the window
                        idx = by_pos[pos]                    # only players it could ever want
                        idx = idx[useful[ci][idx] & (seller[idx] != ci)]
                        sl = slices[(ci, pos)] = (
                            idx, ref[tier][idx], price[ci][idx], contracted[idx], base_u[ci][idx],
                            money[idx], req_fee[idx], fa_home[idx], perceived[ci, idx])
                    idx, r, price_s, con, bu, money_s, req_s, home_s, perc_s = sl
                    top = np.minimum(math.floor(limit), price_s)    # his price, within the limit
                    fee_top = math.floor((fee_cap[ci] - fees_held[ci] - pending_fees) / fee_mult)
                    top = np.where(con, np.minimum(top, fee_top), top)
                    pre = ((held_by[idx] != ci) & ~bid_on[ci, idx] & ~void[ci, idx] & (top >= r))
                    if imports_used[ci] + held_imports[ci] + pending_imports >= slots_allowed[ci]:
                        pre &= home_s
                    sub = np.flatnonzero(pre)                # the steps only where they can matter
                    steps_s = grid_steps(top[sub], r[sub])
                    umax = fix_array(bu[sub] + money_s[sub] * steps_s * step, world.config)
                    grid = np.rint(r[sub] * mult[steps_s])
                    mask = ((umax > held_umax[idx[sub]])
                            & (~con[sub] | (np.round(grid * fee_mult) >= req_s[sub])))
                    if not mask.any():
                        if slot == 0:
                            empty[(ci, pos)] = (limit, fee_room, full, pos_ver[pos], club_ver[ci])
                        break
                    best = int(np.argmax(np.where(mask, perc_s[sub], -np.inf)))
                    j = int(idx[sub[best]])
                    steps = {j: steps_s[best]}
                    bids.setdefault(j, []).append((float(umax[best]), ci, int(steps[j])))
                    bid_on[ci, j] = True
                    covered[ci][pos] += 1                    # provisional, settled below
                    w_max = float(round(ref[tier][j] * mult[steps[j]]))
                    pending += w_max
                    if contracted[j]:
                        pending_fees += fee_mult * w_max
                    pending_imports += not fa[j].home_grown
        history.append(int((held_by >= 0).sum()))
        bid_counts.append(sum(len(v) for v in bids.values()))
        if not bids:
            rounds -= 1
            break
        for j in sorted(bids):
            pos = fa[j].position
            for _, ci, _ in bids[j]:
                covered[ci][pos] -= 1
        for j in sorted(bids):                               # proxy auction for each player
            pos, holder = fa[j].position, held_by[j]
            entries = []
            for _, ci, _ in bids[j]:                          # each bidder's best offer now
                u_c, s_c = best_offer(ci, j, limit_for(ci))
                if s_c >= 0:
                    entries.append((u_c, ci, s_c))
            if not entries:
                for _, ci, _ in bids[j]:
                    void[ci, j] = True                       # out of reach: don't bid again
                continue
            if holder >= 0:                                  # the holder defends within its limit
                held_fee = fee_mult * held_wage[j] if contracted[j] else 0.0
                u_h, s_h = best_offer(holder, j, limit_for(holder, -held_wage[j], place_open=False),
                                      fee_extra=-held_fee)
                entries.append((max(u_h, held_u[j]), holder, max(s_h, 0)))
            elif holder in (ABROAD, OWN):                    # abroad, or staying at his club
                entries.append((held_u[j], holder, 0))
            entries.sort(key=lambda e: (e[0], rank_key(e[1]) if e[1] >= 0 else (-np.inf, 0)),
                         reverse=True)
            u_win, winner, max_steps = entries[0]
            runner = entries[1][0] if len(entries) > 1 else -np.inf
            runner_up[j], runner_steps[j] = entries[1][1:] if len(entries) > 1 else (NOBODY, 0)
            if winner in (ABROAD, OWN):
                for _, ci, _ in bids[j]:
                    void[ci, j] = True                       # beaten by staying or abroad
                continue                                     # abroad, or staying, still holds him
            if contracted[j] and not sold[j]:                # can his club afford to sell?
                s_ci = seller[j]                             # his place reopens at min wage
                unc = sum(open_slots[s_ci][q] - covered[s_ci][q] for q in POSITIONS)
                if (hard[s_ci] - committed[s_ci] + fa[j].wage_cents - held_sum[s_ci]
                        - min_wage[s_ci] * (unc + 1) < 0):
                    for _, ci, _ in bids[j]:
                        void[ci, j] = True                   # he stays: no sale breaks a budget
                    continue
            tier = clubs[winner].tier
            k_need = 0 if not np.isfinite(runner) else max(0, math.floor(fix(
                (runner - base_u[winner][j]) / (money[j] * step), world.config)) + 1)
            if contracted[j]:                                # the fee must reach his club's floor
                k_need = max(k_need, fee_steps(ref[tier][j], req_fee[j]))
            k_need = min(k_need, max_steps)
            wage = float(round(ref[tier][j] * mult[k_need]))
            if winner == holder and wage <= held_wage[j]:
                if u_win < held_umax[j]:
                    pos_ver[pos] += 1
                held_umax[j] = u_win                         # rivals now know what beats it
                for _, ci, _ in bids[j]:
                    void[ci, j] = True
                continue                                     # he keeps his offer as it stands
            if holder >= 0:                                  # release the holder's place
                club_ver[holder] += 1
                covered[holder][pos] -= 1
                held_sum[holder] -= held_wage[j]
                held_imports[holder] -= not fa[j].home_grown
                if contracted[j]:
                    fees_held[holder] -= fee_mult * held_wage[j]
            if contracted[j] and not sold[j]:                # his club accepts: his place opens
                sold[j] = True
                s_ci = seller[j]
                open_slots[s_ci][pos] += 1
                committed[s_ci] -= fa[j].wage_cents
                imports_used[s_ci] -= not fa[j].home_grown
            if contracted[j]:
                fees_held[winner] += fee_mult * wage
            held_by[j], held_wage[j], held_steps[j] = winner, wage, k_need
            held_u[j] = fix(base_u[winner][j] + money[j] * k_need * step, world.config)
            if u_win < held_umax[j]:
                pos_ver[pos] += 1
            held_umax[j] = u_win
            covered[winner][pos] += 1
            held_sum[winner] += wage
            held_imports[winner] += not fa[j].home_grown

    def terms(j: int, who: int, steps: int) -> list[float]:
        """Player j's four utility terms for an alternative: a club's offer at `steps` raise
        steps, staying (OWN), or abroad."""
        p = fa[j]
        if who == OWN:
            return stay_terms[j]
        if who == ABROAD:
            return _abroad_terms(p, world)
        w = p.pref
        return [w.money * steps * step, w.time * time_of[who][j], w.market * mscore[who],
                w.home * home_of_club[who][j]]

    def reason(j: int, who: int, steps: int) -> str:
        """Where the alternative he took beat his runner-up most (his offer's largest term if
        he had no other)."""
        mine = terms(j, who, steps)
        if runner_up[j] == NOBODY:
            return top_reason(mine)
        other = terms(j, int(runner_up[j]), int(runner_steps[j]))
        return top_reason([a - b for a, b in zip(mine, other)])

    # Signing: players sign the offers they hold; free agents holding abroad leave.
    signed, left_abroad, moves = 0, [], []
    day = _window_day(world)
    sales = []
    for j, p in enumerate(fa):
        if held_by[j] >= 0 and contracted[j]:            # a sale: the fee goes to his club
            buyer, from_club = clubs[held_by[j]].club_id, p.club_id
            fee = round(fee_mult * held_wage[j])
            post(world, ledger, buyer, day, Cat.TRANSFER, -fee,
                 f"{p.name or p.player_id} ({p.player_id}) bought from {from_club}")
            post(world, ledger, from_club, day, Cat.TRANSFER, fee,
                 f"{p.name or p.player_id} ({p.player_id}) sold to {buyer}")
            sales.append((p.player_id, from_club, buyer, fee))
            detail.append(_line("sale", p, from_club, buyer, fee, int(held_wage[j]),
                                reason(j, int(held_by[j]), int(held_steps[j]))))
        elif held_by[j] >= 0:
            detail.append(_line("signing", p, None, clubs[held_by[j]].club_id, 0,
                                int(held_wage[j]), reason(j, int(held_by[j]), int(held_steps[j]))))
        elif held_by[j] == ABROAD and not contracted[j]:
            detail.append(_line("abroad", p, None, None, 0, world_wage_cents(p.ability, tcfg),
                                reason(j, ABROAD, 0)))
        if held_by[j] >= 0:
            _sign(p, clubs[held_by[j]], world, rng, int(held_wage[j]))
            open_slots[held_by[j]][p.position] -= 1
            imports_used[held_by[j]] += not p.home_grown
            moves.append((p.player_id, clubs[held_by[j]].club_id))
            signed += 1
        elif held_by[j] == ABROAD:
            left_abroad.append(p.player_id)
    for pid in left_abroad:
        del world.players[pid]
    for pid in candidates:                             # unsigned imports leave the world
        if world.players[pid].club_id is None:
            del world.players[pid]

    # Fill: best free agents willing to take the minimum wage, else the cheapest.
    fills = 0
    alive = np.array([p.player_id in world.players and p.club_id is None and not contracted[j]
                      for j, p in enumerate(fa)], dtype=bool)
    for ci, club in enumerate(clubs):
        for pos in POSITIONS:
            while open_slots[ci][pos] > 0:
                at_pos = alive & (fa_pos == pos_index[pos]) & ~barred[ci]
                if imports_used[ci] >= slots_allowed[ci]:
                    at_pos &= fa_home
                if not at_pos.any():
                    raise RuntimeError(f"No free agent left at {pos} to fill {club.club_id}")
                willing = at_pos & (ref[club.tier] <= min_wage[ci])
                if willing.any():
                    j = int(np.argmax(np.where(willing, perceived[ci], -np.inf)))
                else:
                    cost = np.where(at_pos, ref[club.tier], np.inf)
                    cheapest = at_pos & (cost == cost.min())
                    j = int(np.argmax(np.where(cheapest, perceived[ci], -np.inf)))
                detail.append(_line("fill", fa[j], None, club.club_id, 0, int(ref[club.tier][j]),
                                    top_reason(terms(j, ci, 0))))
                _sign(fa[j], club, world, rng, int(ref[club.tier][j]))
                alive[j] = False
                open_slots[ci][pos] -= 1
                imports_used[ci] += not fa[j].home_grown
                moves.append((fa[j].player_id, club.club_id))
                fills += 1

    report = {"rounds": rounds, "signed": signed, "fills": fills,
              "abroad_contracted": len(abroad_gone), "abroad_free": len(left_abroad),
              "released": released, "sales": sales,
              "moves": moves, "held_by_round": history, "bids_by_round": bid_counts,
              "detail": detail}   # the Window screen: one line per move (BM.6a)
    world.last_window = report
    return report


def opening_market(world: World, rng: Generator) -> None:
    """World creation: every club fills its squad from the fresh pool (the market, no ledger)."""
    _market(world, [], rng)


def update_edges(world: World, rng: Generator) -> None:
    """Redraw every club's edge: it reverts toward its head coach's quality (BM.5; 0 without
    one): quality + persistence x (last edge - quality) + a shock, sd x sqrt(1 - persistence^2)."""
    cfg = world.config["edge"]
    rho, sd = cfg["persistence"], cfg["sd"]
    shock_sd = sd * (1 - rho * rho) ** 0.5
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        q = club.coach.quality if club.coach else 0.0
        club.edge = fix(q + rho * (club.edge - q) + float(rng.normal(0.0, shock_sd)), world.config)


def transfer_window(world: World, ledger: list[Entry], rng: Generator) -> None:
    """The July 1 window: develop, intake, expiry, then the market (abroad departures, import
    candidates, offer rounds, signing, fill); wages are locked; edges and ratings update."""
    develop(world.players, rng, world.config["players"])
    youth_intake(world, rng)
    _expire_contracts(world)
    _market(world, ledger, rng)
    update_edges(world, rng)
    rate_clubs(world)


# --- team ratings ----------------------------------------------------------------------------

def best_xi(club: Club, world: World) -> list[Player]:
    """Highest-ability players filling the formation, ordered GK, DF, MF, FW."""
    return _best_xi_of(club, squad_of(club.club_id, world), world)


def _best_xi_of(club: Club, squad: list[Player], world: World) -> list[Player]:
    formation = world.config["players"]["formation"]
    xi: list[Player] = []
    for pos in POSITIONS:
        at_pos = sorted((p for p in squad if p.position == pos),
                        key=lambda p: (-p.ability, p.player_id))
        if len(at_pos) < formation[pos]:
            raise ValueError(f"{club.club_id} has {len(at_pos)} {pos}, needs {formation[pos]}")
        xi += at_pos[: formation[pos]]
    return xi


def ces(values: list[float], rho: float) -> float:
    """Equal-weight CES mean: (mean of x^rho)^(1/rho)."""
    return (sum(v**rho for v in values) / len(values)) ** (1 / rho)


def team_rating(xi: list[Player], cfg: dict) -> TeamRating:
    """CES by unit (FW rho 4, MF rho 1, DF rho -2), GK weight in defense, midfield blend.

    cfg = [team].
    """
    by = {pos: [float(p.ability) for p in xi if p.position == pos] for pos in POSITIONS}
    fw = ces(by["FW"], cfg["fw_rho"])
    mf = ces(by["MF"], cfg["mf_rho"])
    df = ces(by["DF"], cfg["df_rho"])
    gk = ces(by["GK"], 1.0)
    defense_unit = (1 - cfg["gk_weight"]) * df + cfg["gk_weight"] * gk
    attack = (1 - cfg["attack_mid_weight"]) * fw + cfg["attack_mid_weight"] * mf
    defense = (1 - cfg["defense_mid_weight"]) * defense_unit + cfg["defense_mid_weight"] * mf
    return TeamRating(attack=attack, defense=defense)


def rate_clubs(world: World) -> None:
    """Set club.attack and club.defense from each league club's best XI."""
    cfg = world.config["team"]
    ids = _league_club_ids(world)
    index = _squads(world)
    for cid in ids:
        club = world.clubs[cid]
        tr = team_rating(_best_xi_of(club, index.get(cid, []), world), cfg)
        club.attack, club.defense = fix(tr.attack, world.config), fix(tr.defense, world.config)
    # Attack runs above defense by construction (CES shapes, goalkeeper weight); the match
    # model removes that gap so goals depend on strength differences only.
    # Measured per tier: the gap widens with the spread of talent in a tier.
    world.rating_offset = {}
    for tier in sorted({world.clubs[c].tier for c in ids}):
        tids = [c for c in ids if world.clubs[c].tier == tier]
        world.rating_offset[tier] = fix((sum(world.clubs[c].attack for c in tids)
                                         - sum(world.clubs[c].defense for c in tids)) / len(tids),
                                        world.config)
