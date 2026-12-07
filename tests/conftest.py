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


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return DATA
