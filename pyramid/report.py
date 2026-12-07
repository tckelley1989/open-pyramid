"""Printed tables and CSV/SQLite outputs.

Spec: docs/phase_a_spec.md, section "The simulation loop".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyramid.finance import Entry
    from pyramid.sim import SeasonResult
    from pyramid.world import World


def print_season(result: SeasonResult, world: World, ledger: list[Entry]) -> None:
    raise NotImplementedError


def write_outputs(results: list[SeasonResult], world: World, ledger: list[Entry], out_dir: Path) -> None:
    """out/standings.csv, out/fixtures.csv, out/ledger_summary.csv, out/world.sqlite."""
    raise NotImplementedError
