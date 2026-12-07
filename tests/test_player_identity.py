"""BM.2: every player's home metro, preferences and generated name."""
import copy
import shutil
from collections import Counter

import numpy as np
import pytest

from conftest import _real_load_world          # the uncached loader, for same-seed checks
from pyramid.identity import is_blocked_player, load_names, normalize
from pyramid.players import Preferences, _make_import, youth_intake
from pyramid.world import load_world


@pytest.fixture(scope="module")
def world(data_dir):
    return load_world(data_dir, 2030, np.random.default_rng(5))


@pytest.fixture(scope="module")
def quick_data(data_dir, tmp_path_factory):
    """data/ with no off-screen history, for building several worlds quickly."""
    quick = tmp_path_factory.mktemp("quick") / "data"
    shutil.copytree(data_dir, quick)
    cfg = (quick / "config.toml").read_text()
    years = load_world(data_dir, 2030, np.random.default_rng(5)).config["world"]["history_years"]
    (quick / "config.toml").write_text(cfg.replace(f"history_years = {years}", "history_years = 0", 1))
    return quick


def test_every_player_has_an_identity(world):
    for p in world.players.values():
        assert p.name and isinstance(p.pref, Preferences)
        assert (p.home_metro is None) == (not p.home_grown)
    metros = {c.metro for c in world.clubs.values()}
    assert {p.home_metro for p in world.players.values() if p.home_grown} <= metros


def test_preferences_sum_to_one(world):
    for p in world.players.values():
        w = [p.pref.money, p.pref.time, p.pref.market, p.pref.home]
        assert all(x >= 0 for x in w)
        assert sum(w) == pytest.approx(1.0, abs=1e-12)


def test_preferences_follow_the_dirichlet(world):
    alpha = np.array(world.config["market_pref"]["dirichlet"])
    means = np.mean([[p.pref.money, p.pref.time, p.pref.market, p.pref.home]
                     for p in world.players.values()], axis=0)
    expected = alpha / alpha.sum()
    n = len(world.players)
    sd = np.sqrt(expected * (1 - expected) / (alpha.sum() + 1) / n)
    assert np.all(np.abs(means - expected) < 5 * sd)


def test_home_metros_follow_population(quick_data):
    """Pooled over worlds without history (every player drawn at creation, none retired)."""
    counts, n = Counter(), 0
    for seed in range(5):
        w = _real_load_world(quick_data, 2030, np.random.default_rng(seed))
        for p in w.players.values():
            if p.home_grown:
                counts[p.home_metro] += 1
                n += 1
    pops = {c.metro: c.metro_pop for c in w.clubs.values()}
    total = sum(pops.values())
    for metro, pop in pops.items():
        share = pop / total
        assert abs(counts[metro] - n * share) < 5 * (n * share * (1 - share)) ** 0.5 + 1, metro


def test_no_name_hits_the_blocklist(world):
    names = load_names()
    blocked = {normalize(b) for b in names["blocklist"]["players"] + names["blocklist"]["names"]}
    assert not {normalize(p.name) for p in world.players.values()} & blocked


class ScriptedRng:
    """Returns the given indices from integers(), in order."""
    def __init__(self, picks):
        self.picks = list(picks)

    def integers(self, n):
        return self.picks.pop(0)


def test_blocked_and_taken_names_are_redrawn(monkeypatch):
    from pyramid.players import _draw_name
    lists = load_names()["player_names"]
    first, last = lists["domestic_first"], lists["domestic_last"]
    blocked = f"{first[0]} {last[0]}"
    monkeypatch.setitem(load_names()["blocklist"], "players",
                        load_names()["blocklist"]["players"] + [blocked.upper()])
    assert is_blocked_player(blocked)
    taken = {f"{first[1]} {last[1]}"}
    # draws: blocked, then taken, then a free name
    name = _draw_name(True, ScriptedRng([0, 0, 1, 1, 2, 2]), taken)
    assert name == f"{first[2]} {last[2]}" and name in taken


def test_names_unique_among_living_players(world):
    names = [p.name for p in world.players.values()]
    assert len(names) == len(set(names))


def test_names_come_from_the_right_lists(world):
    lists = load_names()["player_names"]
    for p in world.players.values():
        first, last = p.name.split(" ", 1)
        if p.home_grown:
            assert first in lists["domestic_first"] and last in lists["domestic_last"]
        else:
            assert first in lists["import_first"] and last in lists["import_last"]


def test_same_seed_same_names(quick_data):
    a = _real_load_world(quick_data, 2030, np.random.default_rng(11))
    b = _real_load_world(quick_data, 2030, np.random.default_rng(11))
    c = _real_load_world(quick_data, 2030, np.random.default_rng(12))
    key = lambda w: [(pid, p.name, p.home_metro, p.pref) for pid, p in sorted(w.players.items())]
    assert key(a) == key(b)
    assert key(a) != key(c)


def test_new_players_get_an_identity(world):
    w = copy.deepcopy(world)
    rng = np.random.default_rng(3)
    for p in list(w.players.values())[:200]:           # make room in the pool
        del w.players[p.player_id]
    before = set(w.players)
    youth = youth_intake(w, rng)
    imp = _make_import(120, "FW", w, rng)
    assert youth and all(p.name and p.pref and p.home_metro for p in youth)
    assert imp.name and imp.pref and imp.home_metro is None
    assert [p.player_id for p in youth] == sorted(p.player_id for p in youth)
    names = [p.name for p in w.players.values()]
    assert len(names) == len(set(names)) and not before & {p.player_id for p in youth}
