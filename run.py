"""Command-line entry point.

    python run.py --seed 42 --seasons 10 --start 2030
"""
import argparse
from pathlib import Path

import numpy as np

from pyramid.report import print_season, write_outputs
from pyramid.sim import run_season
from pyramid.world import load_config, load_world


def main() -> None:
    ap = argparse.ArgumentParser(description="Simulate seasons of the Open Pyramid.")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seasons", type=int, default=10)
    ap.add_argument("--start", type=int, default=None, help="first season year (default from config.toml)")
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    args = ap.parse_args()

    start = args.start or load_config(args.data)["world"]["default_start_year"]
    rng = np.random.default_rng(args.seed)
    world = load_world(args.data, start, rng)
    ledger = []
    results = []
    for _ in range(args.seasons):
        result = run_season(world, ledger, rng)
        print_season(result, world, ledger)
        results.append(result)
    write_outputs(results, world, ledger, args.out)
    print(f"Wrote {args.out}/standings.csv, fixtures.csv, ledger_summary.csv and world.sqlite")


if __name__ == "__main__":
    main()
