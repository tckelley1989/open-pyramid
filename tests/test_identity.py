"""Module 2: club identity generator."""
from collections import defaultdict

import numpy as np
import pytest
from conftest import player_free_world

from pyramid.identity import (
    Identity,
    founding_centre,
    is_blocked,
    load_identity_config,
    load_names,
    make_identity,
    naming_word,
    normalize,
)
from pyramid.world import load_world

SEEDS = [1, 2, 3, 20300701]


@pytest.fixture(scope="module")
def names():
    return load_names()


@pytest.fixture(scope="module")
def cfg():
    return load_identity_config()


@pytest.fixture(scope="module")
def worlds(data_dir):
    return [player_free_world(data_dir, 2030, np.random.default_rng(s)) for s in SEEDS]   # identities come before players


def identities(world):
    return [c.identity for c in world.clubs.values()]


# --- whole-world rules ---------------------------------------------------------

def test_every_club_has_identity(worlds):
    for w in worlds:
        assert all(isinstance(i, Identity) for i in identities(w))


def test_names_unique_in_world(worlds):
    for w in worlds:
        ids = identities(w)
        assert len({normalize(i.name) for i in ids}) == len(ids)


def test_no_blocked_name(worlds, names):
    blocked = {normalize(b) for b in names["blocklist"]["names"]}
    for w in worlds:
        for i in identities(w):
            assert normalize(i.name) not in blocked, i.name
            assert normalize(i.short) not in blocked, i.short


def test_name_is_place_or_market_plus_naming_word(worlds, names):
    words = set(names["suffixes"]) | set(names["prefixes"])
    for w in worlds:
        for c in w.clubs.values():
            i = c.identity
            assert i.short in names["places"][f"{c.market}|{c.state}"] or i.short == c.market
            word = naming_word(i)
            assert word in words
            if word in names["prefixes"]:
                assert i.name == f"{word} {i.short}"
            else:
                assert i.name == f"{i.short} {word}"


def test_same_market_differs_in_suffix_and_colors(worlds):
    for w in worlds:
        by_market = defaultdict(list)
        for c in w.clubs.values():
            by_market[c.market].append(c.identity)
        for market, ids in by_market.items():
            used_words = [naming_word(i) for i in ids]
            assert len(set(used_words)) == len(ids), market
            used_colors = [col for i in ids for col in i.colors]
            assert len(set(used_colors)) == len(used_colors), market


def test_colors_are_two_listed_and_different(worlds, names):
    for w in worlds:
        for i in identities(w):
            assert len(i.colors) == 2 and i.colors[0] != i.colors[1]
            assert set(i.colors) <= set(names["colors"])


def test_nickname_and_ground_from_lists(worlds, names):
    for w in worlds:
        for c in w.clubs.values():
            i = c.identity
            assert i.nickname.removeprefix("the ") in names["nickname_nouns"]
            place, _, kind = i.ground.rpartition(" ")
            assert kind in names["ground_types"]
            assert place in names["places"][f"{c.market}|{c.state}"]


def test_nicknames_unique_while_nouns_last(worlds, names):
    n_nouns = len(names["nickname_nouns"])
    for w in worlds:
        nicks = [i.nickname for i in identities(w)]
        k = min(n_nouns, len(nicks))
        assert len(set(nicks[:k])) == k
        assert len(set(nicks)) == k


def test_founded_in_range(worlds, cfg):
    first, last = cfg["founded_range"]
    for w in worlds:
        assert all(first <= i.founded <= last for i in identities(w))


def test_larger_markets_older(worlds):
    big, small = [], []
    for w in worlds:
        pops = sorted(c.metro_pop for c in w.clubs.values())
        cut_lo, cut_hi = pops[len(pops) // 4], pops[3 * len(pops) // 4]
        big += [c.identity.founded for c in w.clubs.values() if c.metro_pop >= cut_hi]
        small += [c.identity.founded for c in w.clubs.values() if c.metro_pop <= cut_lo]
    assert np.mean(big) < np.mean(small) - 20


def test_founding_centre_monotone(cfg):
    pops = [10_000, cfg["founded_pop_small"], 1_000_000, cfg["founded_pop_large"], 10**8]
    centres = [founding_centre(p, cfg) for p in pops]
    assert centres == sorted(centres, reverse=True)
    assert centres[0] == centres[1] == cfg["founded_center_small"]
    assert centres[-1] == centres[-2] == cfg["founded_center_large"]


def test_same_seed_same_identities(data_dir, worlds):
    again = load_world(data_dir, 2030, np.random.default_rng(SEEDS[0]))
    assert identities(again) == identities(worlds[0])


def test_different_seed_different_identities(worlds):
    assert identities(worlds[0]) != identities(worlds[1])


# --- make_identity directly -----------------------------------------------------

def test_make_identity_is_deterministic():
    a = make_identity("Boston", "MA", 5_000_000, np.random.default_rng(7), set(), [])
    b = make_identity("Boston", "MA", 5_000_000, np.random.default_rng(7), set(), [])
    assert a == b


def test_make_identity_does_not_mutate_taken():
    taken = {"Charles FC"}
    make_identity("Boston", "MA", 5_000_000, np.random.default_rng(7), taken, [])
    assert taken == {"Charles FC"}


def test_make_identity_avoids_taken_names(names):
    places = names["places"]["Boston|MA"] + ["Boston"]
    all_names = {f"{p} {w}" for p in places for w in names["suffixes"]}
    all_names |= {f"{w} {p}" for p in places for w in names["prefixes"]}
    keep = "Charles Rovers"
    taken = all_names - {keep}
    i = make_identity("Boston", "MA", 5_000_000, np.random.default_rng(0), taken, [])
    assert i.name == keep


def test_make_identity_raises_when_names_exhausted(names):
    places = names["places"]["Boston|MA"] + ["Boston"]
    taken = {f"{p} {w}" for p in places for w in names["suffixes"]}
    taken |= {f"{w} {p}" for p in places for w in names["prefixes"]}
    with pytest.raises(ValueError, match="No unused"):
        make_identity("Boston", "MA", 5_000_000, np.random.default_rng(0), taken, [])


def test_unknown_market_raises():
    with pytest.raises(ValueError, match="no entry"):
        make_identity("Atlantis", "ZZ", 1_000_000, np.random.default_rng(0), set(), [])


def test_blocklist_ignores_case_and_punctuation():
    assert is_blocked("d.c. UNITED")
    assert is_blocked("dc united")
    assert is_blocked("Atletico Hudson") is False


def test_blocked_names_never_generated():
    # "Austin FC" and "Inter Miami" are plain-market candidates that must be skipped.
    for seed in range(300):
        rng = np.random.default_rng(seed)
        assert make_identity("Austin", "TX", 2_600_000, rng, set(), []).name != "Austin FC"
        rng = np.random.default_rng(seed)
        assert make_identity("Miami", "FL", 6_400_000, rng, set(), []).name != "Inter Miami"
