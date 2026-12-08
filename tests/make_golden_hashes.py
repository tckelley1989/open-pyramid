"""Record Phase A season hashes for invariant 14: `python tests/make_golden_hashes.py`.

Rerun only after a deliberate, documented change to default-decision seasons.
"""
import json
from pathlib import Path

import numpy as np

from pyramid.sim import result_hash, run_season
from pyramid.world import load_world

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "phase_a_hashes.json"
SEEDS = (1, 2, 3)
SEASONS = 5
START_YEAR = 2030


def main() -> None:
    out = {"start_year": START_YEAR, "seasons": SEASONS, "hashes": {}, "sold": {}}
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        world = load_world(ROOT / "data", START_YEAR, rng)
        ledger = []
        results = [run_season(world, ledger, rng) for _ in range(SEASONS)]
        out["hashes"][str(seed)] = [result_hash(r) for r in results]
        # Clubs sold in these seasons (Ruling 5): your club is never sold, so invariant 14's
        # all-Auto game owns a club from outside this list.
        out["sold"][str(seed)] = sorted({c for r in results for c, _, _ in r.owner_changes})
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
