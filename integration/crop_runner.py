# integration/crop_runner.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import numpy as np


@dataclass
class CropRunResult:
    grain_final: float
    notes: str


def run_crop_model_with_predicted_tavg(
    tavg_pred: np.ndarray,
    notes: str = "Crop integration placeholder: feed predicted tavg into Zhao crop arrays next.",
) -> CropRunResult:
    """
    Placeholder for now.
    Next step: build tempAve/solarRad/rainAve/vpd/delt arrays and call Zhao simulate function.
    """
    # We return something simple so the pipeline can demonstrate an end-to-end "call"
    return CropRunResult(grain_final=float("nan"), notes=notes)