"""Fixed precision for floats that decide an order or a threshold (BM.6a).

numpy's vectorized exp, log, power and trigonometry take CPU-specific SIMD paths whose
results can differ in the last bit between machines; a near-tie can then tip one way here and
the other way there. Such values are rounded to [determinism] decimals before they are
compared, and money is compared in integer cents.

Spec: docs/phase_b_spec.md, Step BM.6a. Constants: config.toml [determinism].
"""

from __future__ import annotations

import numpy as np


def fix(x: float, config: dict) -> float:
    """x rounded to [determinism] decimals."""
    return round(float(x), config["determinism"]["decimals"])


def fix_array(x: np.ndarray, config: dict) -> np.ndarray:
    """Every element rounded to [determinism] decimals."""
    return np.round(x, config["determinism"]["decimals"])


def multipliers(step: float, top: float) -> np.ndarray:
    """(1 + step)^k for k = 0, 1, ... until the last passes `top`, by repeated multiplication
    (exact IEEE arithmetic, so the same on every CPU, unlike pow)."""
    out = [1.0]
    while out[-1] <= top:
        out.append(out[-1] * (1 + step))
    return np.array(out)
