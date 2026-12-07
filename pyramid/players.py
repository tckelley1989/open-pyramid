"""Module 4: players, the talent market and team ratings.

Spec: docs/phase_a_spec.md, section "Module 4: players and the talent market".
Constants: config.toml [players], [transfers], [team].
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import numpy as np
from numpy.random import Generator

from pyramid.finance import Cat, post
from pyramid.identity import is_blocked_player, load_names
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


def foreign_drain(world: World, ledger: list[Entry], rng: Generator) -> list[str]:
    """Sell abroad every player whose club cannot meet world wage / home_preference; return ids.

    Club players go first (a sale earns sale_fee_multiple x world wage, TRANSFER income),
    then free agents, who leave unless a club with an open slot at their position could
    pay them. Imports and players at Tier 4 pool clubs are not drained.
    """
    tcfg = world.config["transfers"]
    league_ids = _league_club_ids(world)
    in_window = set(league_ids)
    budgets = {cid: squad_budget_cents(world.clubs[cid], world) for cid in league_ids}
    cap = {cid: tcfg["max_wage_share"] * b for cid, b in budgets.items()}
    day = _window_day(world)

    def offered(p: Player) -> float:
        return world_wage_cents(p.ability, tcfg) / tcfg["home_preference"]

    gone: list[str] = []
    candidates = sorted(
        (p for p in world.players.values()
         if p.home_grown and p.ability >= tcfg["drain_min_ability"]),
        key=lambda p: p.player_id,
    )
    for p in candidates:
        if p.club_id in in_window and offered(p) > cap[p.club_id]:
            fee = round(tcfg["sale_fee_multiple"] * world_wage_cents(p.ability, tcfg))
            post(world, ledger, p.club_id, day, Cat.TRANSFER, fee,
                 f"{p.player_id} sold abroad (ability {p.ability})")
            gone.append(p.player_id)
            del world.players[p.player_id]

    open_slots = {cid: _open_slots(cid, world) for cid in league_ids}
    for p in candidates:
        if p.club_id is None and p.player_id in world.players:
            wanted = any(open_slots[cid][p.position] > 0 and offered(p) <= cap[cid]
                         for cid in league_ids)
            if not wanted:
                gone.append(p.player_id)
                del world.players[p.player_id]
    return gone


# --- domestic transfers (step 4b) -----------------------------------------------------------

def domestic_transfers(world: World, ledger: list[Entry], rng: Generator) -> list[tuple[str, str, str]]:
    """Step 4b: richer clubs buy contracted players from clubs with smaller squad budgets.

    Clubs act in rounds by squad budget (highest first, ties by club_id), one purchase per
    club per round, up to max_buys_per_window each. A club buys the eligible player with the
    largest edge (perceived ability - its weakest starter there, 0 for an empty starting
    place). A player moves at most once per window. Returns (player, seller, buyer).
    """
    tcfg, pcfg = world.config["transfers"], world.config["players"]
    formation, template = pcfg["formation"], pcfg["squad_template"]
    club_ids = _league_club_ids(world)
    in_window = set(club_ids)
    clubs = {cid: world.clubs[cid] for cid in club_ids}
    budgets = {cid: squad_budget_cents(clubs[cid], world) for cid in club_ids}
    min_wage = {cid: _min_wage_cents(clubs[cid].tier, world) for cid in club_ids}
    slots = {cid: tcfg["import_slots"][clubs[cid].tier - 1] for cid in club_ids}
    day = _window_day(world)

    squads: dict[str, list[Player]] = {cid: [] for cid in club_ids}
    for pid in sorted(world.players):
        p = world.players[pid]
        if p.club_id in in_window:
            squads[p.club_id].append(p)

    def ask(p: Player, cid: str) -> int:
        return asking_wage_cents(p, clubs[cid], world)

    committed = {cid: sum(ask(p, cid) for p in squads[cid]) for cid in club_ids}
    imports = {cid: sum(not p.home_grown for p in squads[cid]) for cid in club_ids}
    fees = {cid: 0 for cid in club_ids}
    buys = {cid: 0 for cid in club_ids}

    # Targets: players under contract at window clubs, in player_id order.
    targets = [p for cid in club_ids for p in squads[cid]]
    targets.sort(key=lambda p: p.player_id)
    index = {p.player_id: j for j, p in enumerate(targets)}
    pos_index = {pos: i for i, pos in enumerate(POSITIONS)}
    t_pos = np.array([pos_index[p.position] for p in targets], dtype=int)
    t_home = np.array([p.home_grown for p in targets], dtype=bool)
    t_wage = np.array([p.wage_cents for p in targets], dtype=float)
    t_ab = np.array([p.ability for p in targets], dtype=float)
    t_seller_budget = np.array([budgets[p.club_id] for p in targets], dtype=float)
    t_seller_tier = np.array([clubs[p.club_id].tier for p in targets], dtype=int)
    active = np.ones(len(targets), dtype=bool)
    tiers = sorted({c.tier for c in clubs.values()})
    t_ask = {tier: np.array([asking_wage_cents(p, next(c for c in clubs.values() if c.tier == tier),
                                               world) for p in targets], dtype=float)
             for tier in tiers}
    perceived = {cid: t_ab + rng.normal(0, tcfg["scout_sd"], size=len(targets))
                 for cid in club_ids}

    def try_buy(cid: str) -> tuple[str, str, str] | None:
        club, budget = clubs[cid], budgets[cid]
        weakest = np.zeros(len(POSITIONS))
        release: list[Player | None] = []
        open_total = sum(template.values()) - len(squads[cid])
        for i, pos in enumerate(POSITIONS):
            at_pos = sorted((p for p in squads[cid] if p.position == pos),
                            key=lambda p: (p.ability, p.player_id))
            starters = sorted((p.ability for p in at_pos), reverse=True)[:formation[pos]]
            weakest[i] = starters[-1] if len(starters) == formation[pos] else 0
            release.append(at_pos[0] if len(at_pos) >= template[pos] else None)
        rel_ask = np.array([ask(r, cid) if r else 0 for r in release], dtype=float)
        rel_import = np.array([bool(r) and not r.home_grown for r in release], dtype=int)
        open_after = np.array([open_total - (r is None) for r in release], dtype=float)

        a = t_ask[club.tier]
        fee = np.rint(tcfg["transfer_fee_multiple"] * a)
        edge = perceived[cid] - weakest[t_pos]
        imports_after = imports[cid] + (~t_home) - rel_import[t_pos]
        ok = (active
              & (t_seller_budget < budget)
              & (edge >= tcfg["transfer_min_edge"])
              & (a <= tcfg["max_wage_share"] * budget)
              & (committed[cid] + a - rel_ask[t_pos] + min_wage[cid] * open_after[t_pos] <= budget)
              & (fees[cid] + fee <= tcfg["transfer_budget_share"] * budget)
              & ((club.tier <= t_seller_tier) | (a >= t_wage))
              & (t_home | (imports_after <= slots[cid])))
        if not ok.any():
            return None
        j = int(np.argmax(np.where(ok, edge, -np.inf)))
        p, seller = targets[j], targets[j].club_id
        cents = int(fee[j])
        post(world, ledger, cid, day, Cat.TRANSFER, -cents, f"{p.player_id} bought from {seller}")
        post(world, ledger, seller, day, Cat.TRANSFER, cents, f"{p.player_id} sold to {cid}")
        squads[seller].remove(p)
        committed[seller] -= ask(p, seller)
        imports[seller] -= not p.home_grown
        r = release[t_pos[j]]
        if r is not None:
            squads[cid].remove(r)
            committed[cid] -= ask(r, cid)
            imports[cid] -= not r.home_grown
            r.club_id, r.wage_cents = None, 0
            active[index[r.player_id]] = False
        _sign(p, club, world, rng)
        squads[cid].append(p)
        committed[cid] += ask(p, cid)
        imports[cid] += not p.home_grown
        fees[cid] += cents
        buys[cid] += 1
        active[j] = False
        return (p.player_id, seller, cid)

    order = sorted(club_ids, key=lambda c: (-budgets[c], c))
    moves: list[tuple[str, str, str]] = []
    while True:
        bought = False
        for cid in order:
            if buys[cid] >= tcfg["max_buys_per_window"]:
                continue
            move = try_buy(cid)
            if move:
                moves.append(move)
                bought = True
        if not bought or all(buys[c] >= tcfg["max_buys_per_window"] for c in order):
            return moves


# --- the market (steps 5 to 8) ------------------------------------------------------------

def _import_ability(afford: float, min_wage: int, world: World) -> int | None:
    """Highest ability an import can have whose asking wage fits in `afford`."""
    pcfg, tcfg = world.config["players"], world.config["transfers"]

    def ask(a: int) -> int:
        return max(min_wage, round(world_wage_cents(a, tcfg) * tcfg["import_premium"]))

    if ask(pcfg["ability_min"]) > afford:
        return None
    ref = tcfg["world_wage_ref_usd"] * CENTS_PER_DOLLAR * tcfg["import_premium"]
    guess = tcfg["world_wage_ref_ability"] + tcfg["world_wage_doubling"] * math.log2(
        max(afford, 1) / ref)
    a = int(min(max(math.floor(guess) + 1, pcfg["ability_min"]), pcfg["ability_max"]))
    while a > pcfg["ability_min"] and ask(a) > afford:
        a -= 1
    while a < pcfg["ability_max"] and ask(a + 1) <= afford:
        a += 1
    return a


def _sign(p: Player, club: Club, world: World, rng: Generator) -> None:
    lo, hi = world.config["players"]["contract_years"]
    years = int(rng.integers(lo, hi + 1))
    p.club_id = club.club_id
    p.contract_end = world.season_year + years - 1
    p.wage_cents = asking_wage_cents(p, club, world)


def _make_import(ability: int, position: str, world: World, rng: Generator) -> Player:
    lo, hi = world.config["players"]["import_age"]
    pid = _new_id(world)
    p = Player(player_id=pid, position=position, age=int(rng.integers(lo, hi + 1)),
               ability=ability, potential=ability, home_grown=False, club_id=None,
               wage_cents=0, contract_end=world.season_year - 1)
    _give_identity(p, world, rng, _taken_names(world))
    world.players[pid] = p
    return p


def _market(world: World, rng: Generator) -> None:
    """Steps 5 to 8: domestic market rounds with imports, fill, then wages settle."""
    tcfg = world.config["transfers"]
    club_ids = _league_club_ids(world)
    clubs = [world.clubs[cid] for cid in club_ids]
    budgets = {c.club_id: squad_budget_cents(c, world) for c in clubs}
    min_wage = {c.club_id: _min_wage_cents(c.tier, world) for c in clubs}
    open_slots = {c.club_id: _open_slots(c.club_id, world) for c in clubs}
    committed = {c.club_id: 0 for c in clubs}
    imports_used = {c.club_id: 0 for c in clubs}
    for p in world.players.values():
        if p.club_id in committed:
            committed[p.club_id] += asking_wage_cents(p, world.clubs[p.club_id], world)
            imports_used[p.club_id] += not p.home_grown

    # Free agents as arrays, in player_id order.
    fa = sorted((p for p in world.players.values() if p.club_id is None),
                key=lambda p: p.player_id)
    n_fa = len(fa)
    pos_index = {pos: i for i, pos in enumerate(POSITIONS)}
    fa_pos = np.array([pos_index[p.position] for p in fa], dtype=int)
    fa_home = np.array([p.home_grown for p in fa], dtype=bool)
    available = np.ones(n_fa, dtype=bool)
    asking = {}  # tier -> asking wage array
    for tier in sorted({c.tier for c in clubs}):
        probe = next(c for c in clubs if c.tier == tier)
        asking[tier] = np.array([asking_wage_cents(p, probe, world) for p in fa], dtype=float)
    true_ab = np.array([p.ability for p in fa], dtype=float)
    perceived = true_ab[None, :] + rng.normal(0, tcfg["scout_sd"], size=(len(clubs), n_fa))
    slots_allowed = {c.club_id: tcfg["import_slots"][c.tier - 1] for c in clubs}

    def n_open(cid: str) -> int:
        return sum(open_slots[cid].values())

    def take(ci: int, club: Club, j: int) -> None:
        p = fa[j]
        available[j] = False
        _sign(p, club, world, rng)
        committed[club.club_id] += int(asking[club.tier][j])
        open_slots[club.club_id][p.position] -= 1
        imports_used[club.club_id] += not p.home_grown

    while True:
        order = sorted(
            (c for c in clubs if n_open(c.club_id) > 0),
            key=lambda c: (-(budgets[c.club_id] - committed[c.club_id]) / n_open(c.club_id),
                           c.club_id),
        )
        signed_any = False
        for club in order:
            cid = club.club_id
            ci = club_ids.index(cid)
            remaining = budgets[cid] - committed[cid]
            reserve = min_wage[cid] * (n_open(cid) - 1)
            afford = min(tcfg["max_wage_share"] * budgets[cid], remaining - reserve)
            if afford < min_wage[cid]:
                continue
            import_ok = imports_used[cid] < slots_allowed[cid]
            need = _needed_positions(open_slots[cid], world)
            mask = available & need[fa_pos] & (asking[club.tier] <= afford)
            if not import_ok:
                mask &= fa_home
            best_by_pos: dict[str, tuple[float, int]] = {}
            for pos in POSITIONS:
                if not need[pos_index[pos]]:
                    continue
                m = mask & (fa_pos == pos_index[pos])
                if m.any():
                    scores = np.where(m, perceived[ci], -np.inf)
                    j = int(np.argmax(scores))
                    best_by_pos[pos] = (float(scores[j]), j)
                else:
                    best_by_pos[pos] = (-np.inf, -1)
            imp = _import_ability(afford, min_wage[cid], world) if import_ok else None
            top_pos = max(best_by_pos, key=lambda pos: (best_by_pos[pos][0],
                                                        -POSITIONS.index(pos)))
            top_score, top_j = best_by_pos[top_pos]
            if imp is not None and imp > top_score:
                weak_pos = min(best_by_pos, key=lambda pos: (best_by_pos[pos][0],
                                                             POSITIONS.index(pos)))
                p = _make_import(imp, weak_pos, world, rng)
                _sign(p, club, world, rng)
                committed[cid] += p.wage_cents
                open_slots[cid][weak_pos] -= 1
                imports_used[cid] += 1
                signed_any = True
            elif top_j >= 0:
                take(ci, club, top_j)
                signed_any = True
        if not signed_any:
            break

    # Step 7: fill. Best free agents willing to take the minimum wage, else the cheapest.
    for ci, club in enumerate(clubs):
        cid = club.club_id
        for pos in POSITIONS:
            while open_slots[cid][pos] > 0:
                at_pos = available & (fa_pos == pos_index[pos])
                if not import_ok_for(cid, imports_used, slots_allowed):
                    at_pos &= fa_home
                if not at_pos.any():
                    raise RuntimeError(f"No free agent left at {pos} to fill {cid}")
                willing = at_pos & (asking[club.tier] <= min_wage[cid])
                if willing.any():
                    j = int(np.argmax(np.where(willing, perceived[ci], -np.inf)))
                else:
                    cost = np.where(at_pos, asking[club.tier], np.inf)
                    cheapest = at_pos & (cost == cost.min())
                    j = int(np.argmax(np.where(cheapest, perceived[ci], -np.inf)))
                take(ci, club, j)

    for club in clubs:
        _settle_wages(club, world)


def _needed_positions(open_slots: dict[str, int], world: World) -> np.ndarray:
    """Positions a club shops for: open starting-XI places first, bench places after."""
    pcfg = world.config["players"]
    template, formation = pcfg["squad_template"], pcfg["formation"]
    starters = [template[pos] - open_slots[pos] < formation[pos] for pos in POSITIONS]
    if any(starters):
        return np.array(starters)
    return np.array([open_slots[pos] > 0 for pos in POSITIONS])


def import_ok_for(cid: str, imports_used: dict[str, int], slots: dict[str, int]) -> bool:
    return imports_used[cid] < slots[cid]


def _settle_wages(club: Club, world: World) -> None:
    """Step 8: scale asking wages to the squad budget, never below the minimum wage.

    The wage bill equals the budget exactly, unless the squad's minimum wages exceed it.
    """
    squad = squad_of(club.club_id, world)
    budget = squad_budget_cents(club, world)
    floor = _min_wage_cents(club.tier, world)
    asks = {p.player_id: asking_wage_cents(p, club, world) for p in squad}
    if floor * len(squad) >= budget:
        for p in squad:
            p.wage_cents = floor
        return
    # Water-filling: players whose scaled wage would fall below the floor get the floor.
    floored: set[str] = set()
    while True:
        free = [p for p in squad if p.player_id not in floored]
        scale = (budget - floor * len(floored)) / sum(asks[p.player_id] for p in free)
        newly = {p.player_id for p in free if asks[p.player_id] * scale < floor}
        if not newly:
            break
        floored |= newly
    exact = {p.player_id: floor if p.player_id in floored else asks[p.player_id] * scale
             for p in squad}
    wages = {pid: math.floor(v) for pid, v in exact.items()}
    left = budget - sum(wages.values())
    order = sorted(wages, key=lambda pid: (-(exact[pid] - wages[pid]), pid))
    for pid in order[:left]:
        wages[pid] += 1
    for p in squad:
        p.wage_cents = wages[p.player_id]


def opening_market(world: World, rng: Generator) -> None:
    """World creation: every club fills its squad from the fresh pool (steps 5 to 8 only)."""
    _market(world, rng)


def update_edges(world: World, rng: Generator) -> None:
    """Redraw every club's edge: persistence x last edge + a shock with the stationary sd."""
    cfg = world.config["edge"]
    rho, sd = cfg["persistence"], cfg["sd"]
    shock_sd = sd * (1 - rho * rho) ** 0.5
    for cid in sorted(world.clubs):
        club = world.clubs[cid]
        club.edge = rho * club.edge + float(rng.normal(0.0, shock_sd))


def transfer_window(world: World, ledger: list[Entry], rng: Generator) -> None:
    """The July 1 window: develop, intake, expiry, drain, domestic transfers, market rounds,
    imports, fill, wages settle."""
    develop(world.players, rng, world.config["players"])
    youth_intake(world, rng)
    _expire_contracts(world)
    foreign_drain(world, ledger, rng)
    domestic_transfers(world, ledger, rng)
    _market(world, rng)
    update_edges(world, rng)
    rate_clubs(world)


# --- team ratings ----------------------------------------------------------------------------

def best_xi(club: Club, world: World) -> list[Player]:
    """Highest-ability players filling the formation, ordered GK, DF, MF, FW."""
    formation = world.config["players"]["formation"]
    squad = squad_of(club.club_id, world)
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
    for cid in ids:
        club = world.clubs[cid]
        tr = team_rating(best_xi(club, world), cfg)
        club.attack, club.defense = tr.attack, tr.defense
    # Attack runs above defense by construction (CES shapes, goalkeeper weight); the match
    # model removes that gap so goals depend on strength differences only.
    # Measured per tier: the gap widens with the spread of talent in a tier.
    world.rating_offset = {}
    for tier in sorted({world.clubs[c].tier for c in ids}):
        tids = [c for c in ids if world.clubs[c].tier == tier]
        world.rating_offset[tier] = (sum(world.clubs[c].attack for c in tids)
                                     - sum(world.clubs[c].defense for c in tids)) / len(tids)
