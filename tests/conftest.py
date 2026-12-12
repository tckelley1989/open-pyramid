import copy
import json
from pathlib import Path

import pytest

import pyramid.world as _world

DATA = Path(__file__).resolve().parent.parent / "data"

# --- world cache ------------------------------------------------------------------------------
# Building a world runs 20 off-screen transfer windows (about 2.5 s). Most tests build the same
# few worlds, so the first build for a (data folder, start year, generator state) is kept and
# later builds get a deep copy, with the caller's generator moved to the state a real build
# leaves it in. Results are identical to building afresh; only the time changes.
_real_load_world = _world.load_world
_cache: dict = {}


def _cached_load_world(data_dir, start_year, rng):
    key = (str(Path(data_dir).resolve()), int(start_year),
           json.dumps(rng.bit_generator.state, sort_keys=True, default=str))
    hit = _cache.get(key)
    if hit is None:
        world = _real_load_world(data_dir, start_year, rng)
        _cache[key] = (copy.deepcopy(world), rng.bit_generator.state)
        return world
    world, after = hit
    rng.bit_generator.state = after
    return copy.deepcopy(world)


_world.load_world = _cached_load_world   # before any test module imports it


def player_free_world(data_dir, start_year, rng):
    """A world built exactly as load_world builds it up to the player pool (clubs, leagues,
    identities, owners and general managers come out identical, since they are drawn first),
    with no players, no off-screen history and no market. For tests that only need those."""
    import pyramid.players as _players
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(_players, "generate_pool", lambda world, rng: {})
        mp.setattr(_players, "opening_market", lambda world, rng: None)
        mp.setattr(_players, "transfer_window", lambda world, ledger, rng: None)
        mp.setattr(_players, "rate_clubs", lambda world: None)
        return _real_load_world(data_dir, start_year, rng)


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return DATA


def skip_preseason(game):
    """A new game starts in June before season 1 (BM.7a). Tests about a game in progress from
    season 1's first day answer the June points on Auto and run to July 1."""
    from pyramid.decisions import AUTO
    from pyramid.game import advance, decide
    while game.preseason:
        for p in list(game.pending):
            decide(game, p.decision_id, dict(AUTO))
        advance(game, "day")
    return game
