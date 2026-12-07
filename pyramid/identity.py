"""Module 2: fictional club identity generator.

Spec: docs/phase_a_spec.md, section "Module 2: club identity generator".
Status: stub. Signatures are fixed by the spec; bodies raise NotImplementedError.
"""

from __future__ import annotations

from dataclasses import dataclass

from numpy.random import Generator


@dataclass(frozen=True)
class Identity:
    name: str                  # "Grand River FC"
    short: str                 # "Grand River"
    nickname: str              # "the Rivermen"
    colors: tuple[str, str]
    founded: int
    ground: str                # "Millrace Park"


def make_identity(market: str, state: str, rng: Generator, taken: set[str]) -> Identity:
    """Words come from data/names.toml ([places] key is "Market|ST"). Never a [blocklist] name."""
    raise NotImplementedError
