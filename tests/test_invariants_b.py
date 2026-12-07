"""The Phase B invariants (docs/phase_b_spec.md, B0 invariants)."""
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from pyramid.game import season_game, step_day
from pyramid.sim import result_hash, run_season
from pyramid.world import load_world

GOLDEN = json.loads((Path(__file__).parent / "data" / "phase_a_hashes.json").read_text())


@pytest.mark.parametrize("seed", sorted(GOLDEN["hashes"]))
def test_invariant_14(data_dir, seed):
    """Defaults change nothing: run_season and a Game stepped day by day give the Phase A
    season hashes (recorded before the clock moved to step_day), three seeds, five seasons."""
    expected = GOLDEN["hashes"][seed]

    rng = np.random.default_rng(int(seed))
    world = load_world(data_dir, GOLDEN["start_year"], rng)
    ledger = []
    assert [result_hash(run_season(world, ledger, rng))
            for _ in range(GOLDEN["seasons"])] == expected

    rng = np.random.default_rng(int(seed))
    game = season_game(load_world(data_dir, GOLDEN["start_year"], rng), [], rng)
    hashes = []
    while len(hashes) < GOLDEN["seasons"]:
        result = step_day(game)
        if result is not None:
            hashes.append(result_hash(result))
            assert game.day == date(game.world.season_year, 7, 1)
            assert not game.season.started
    assert hashes == expected
