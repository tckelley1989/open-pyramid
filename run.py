"""Command-line entry point.

    python run.py --seed 42 --seasons 10 --start 2030

Built in step 8 of docs/phase_a_spec.md. Until then it only parses arguments.
"""
import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description="Simulate seasons of the Open Pyramid.")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--seasons", type=int, default=10)
    ap.add_argument("--start", type=int, default=None, help="first season year (default from config.toml)")
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("out"))
    args = ap.parse_args()
    raise SystemExit("Not built yet: see step 8 in docs/phase_a_spec.md.")


if __name__ == "__main__":
    main()
