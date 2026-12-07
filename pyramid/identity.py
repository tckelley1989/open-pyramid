"""Module 2: fictional club identity generator.

Spec: docs/phase_a_spec.md, section "Module 2: club identity generator".
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from numpy.random import Generator

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
NICKNAME_ARTICLE = "the"


@dataclass(frozen=True)
class Identity:
    name: str                  # "Grand River FC"
    short: str                 # "Grand River"
    nickname: str              # "the Rivermen"
    colors: tuple[str, str]
    founded: int
    ground: str                # "Millrace Park"


@lru_cache(maxsize=None)
def load_names(data_dir: Path = DATA_DIR) -> dict:
    """Read data/names.toml: word lists, identity constants and the block list."""
    with open(Path(data_dir) / "names.toml", "rb") as f:
        return tomllib.load(f)


@lru_cache(maxsize=None)
def load_identity_config(data_dir: Path = DATA_DIR) -> dict:
    """Read the [identity] section of data/config.toml."""
    with open(Path(data_dir) / "config.toml", "rb") as f:
        return tomllib.load(f)["identity"]


def normalize(name: str) -> str:
    """Lower case, letters and digits only: the form used for block-list matching."""
    return "".join(ch for ch in name.casefold() if ch.isalnum())


@lru_cache(maxsize=None)
def _blocked_set(blocklist: tuple[str, ...]) -> frozenset[str]:
    return frozenset(normalize(b) for b in blocklist)


def is_blocked_player(name: str, names: dict | None = None) -> bool:
    """True if a player name matches a real player or a club name in [blocklist],
    ignoring case and punctuation."""
    names = names if names is not None else load_names()
    blocklist = names["blocklist"]
    return normalize(name) in _blocked_set(tuple(blocklist["players"]) + tuple(blocklist["names"]))


def is_blocked(name: str, names: dict | None = None) -> bool:
    """True if the name matches a [blocklist] entry, ignoring case and punctuation."""
    names = names if names is not None else load_names()
    return normalize(name) in _blocked_set(tuple(names["blocklist"]["names"]))


def naming_word(identity: Identity) -> str:
    """The suffix ("FC") or prefix ("Real") that turns the short name into the full name."""
    if identity.name.startswith(identity.short + " "):
        return identity.name[len(identity.short) + 1:]
    return identity.name[: -len(identity.short) - 1]


def founding_centre(metro_pop: int, cfg: dict) -> float:
    """Expected founding year: later for small metros, earlier for large ones (log scale)."""
    lo, hi = math.log(cfg["founded_pop_small"]), math.log(cfg["founded_pop_large"])
    frac = min(max((math.log(metro_pop) - lo) / (hi - lo), 0.0), 1.0)
    small, large = cfg["founded_center_small"], cfg["founded_center_large"]
    return small + frac * (large - small)


def _choose_name(
    market: str, places: list[str], rng: Generator, taken: set[str],
    siblings: list[Identity], names: dict, cfg: dict,
) -> tuple[str, str]:
    """Pick (name, short) by one weighted draw over every valid combination."""
    plain_p, prefix_p = cfg["plain_market_prob"], cfg["prefix_prob"]
    suffixes, prefixes = names["suffixes"], names["prefixes"]
    sib_shorts = {s.short for s in siblings}
    sib_words = {naming_word(s) for s in siblings}
    taken_norm = {normalize(t) for t in taken}

    shorts = [(p, (1 - plain_p) / len(places)) for p in places]
    if market not in places:
        shorts.append((market, plain_p))
    words = [(w, (1 - prefix_p) / len(suffixes), False) for w in suffixes]
    words += [(w, prefix_p / len(prefixes), True) for w in prefixes]

    candidates: list[tuple[str, str, float, bool]] = []
    for short, ws in shorts:
        for word, ww, is_prefix in words:
            if word in sib_words:
                continue
            name = f"{word} {short}" if is_prefix else f"{short} {word}"
            if normalize(name) in taken_norm or is_blocked(name, names):
                continue
            candidates.append((name, short, ws * ww, short not in sib_shorts))
    fresh = [c for c in candidates if c[3]]
    pool = fresh or candidates
    if not pool:
        raise ValueError(f"No unused, unblocked club name left for market {market!r}")
    weights = np.array([c[2] for c in pool])
    pick = pool[int(rng.choice(len(pool), p=weights / weights.sum()))]
    return pick[0], pick[1]


def _pick(options: list[str], rng: Generator) -> str:
    return options[int(rng.integers(len(options)))]


def make_identity(
    market: str, state: str, metro_pop: int, rng: Generator, taken: set[str],
    market_siblings: list[Identity], *, data_dir: Path = DATA_DIR,
) -> Identity:
    """A fictional identity for one club in a market.

    `taken` holds names and nicknames already used in the world; the caller adds the
    new ones. `market_siblings` are identities of other clubs in the same market, which
    this club's suffix (or prefix), short name and colors avoid.
    """
    names = load_names(Path(data_dir))
    cfg = load_identity_config(Path(data_dir))
    key = f"{market}|{state}"
    if key not in names["places"]:
        raise ValueError(f"names.toml [places] has no entry for {key!r}")
    places: list[str] = names["places"][key]

    name, short = _choose_name(market, places, rng, taken, market_siblings, names, cfg)

    nouns: list[str] = names["nickname_nouns"]
    sib_nicks = {s.nickname for s in market_siblings}
    nicknames = [f"{NICKNAME_ARTICLE} {n}" for n in nouns]
    nick_pool = ([n for n in nicknames if n not in taken]
                 or [n for n in nicknames if n not in sib_nicks] or nicknames)
    nickname = _pick(nick_pool, rng)

    sib_colors = {c for s in market_siblings for c in s.colors}
    color_pool = [c for c in names["colors"] if c not in sib_colors]
    if len(color_pool) < 2:
        raise ValueError(f"Not enough unused colors left for another club in {market!r}")
    i, j = rng.choice(len(color_pool), size=2, replace=False)
    colors = (color_pool[int(i)], color_pool[int(j)])

    sib_grounds = {s.ground for s in market_siblings}
    ground_places = [p for p in places if p != short] or places
    ground_options = [f"{p} {t}" for p in ground_places for t in names["ground_types"]
                      if f"{p} {t}" not in sib_grounds]
    ground = _pick(ground_options, rng)

    first, last = cfg["founded_range"]
    year = round(rng.normal(founding_centre(metro_pop, cfg), cfg["founded_sd"]))
    founded = min(max(year, first), last)

    return Identity(name=name, short=short, nickname=nickname, colors=colors,
                    founded=founded, ground=ground)
