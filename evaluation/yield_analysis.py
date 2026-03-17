# evaluation/yield_analysis.py
from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class YieldComparison:
    baseline_grain: float
    hybrid_grain: float
    delta: float
    notes: str


def compare_yield(baseline_grain: float, hybrid_grain: float, notes: str = "") -> YieldComparison:
    delta = hybrid_grain - baseline_grain
    return YieldComparison(
        baseline_grain=baseline_grain,
        hybrid_grain=hybrid_grain,
        delta=delta,
        notes=notes,
    )