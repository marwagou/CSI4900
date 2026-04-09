# integration/crop_runner.py
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
RESOURCES_DIR = REPO_ROOT / "resources"


@dataclass
class CropModelConfig:
    trace: int = 0
    farm_practice: int = 1
    nitrogen: float = 150.0
    n_loss: float = 0.0
    start_day: int = 121
    fertilizer_ratio: float = 100.0
    fertilizer_delay: int = 0
    crop_id: int = 1


@dataclass
class CropRunResult:
    grain_final: float
    notes: str
    injection_mode: str
    forecast_start_index: int | None


def _load_zhao_functions():
    resources_path = str(RESOURCES_DIR)
    if resources_path not in sys.path:
        sys.path.insert(0, resources_path)

    import functions as zhao_functions

    return zhao_functions


def _load_weather_frame(weather_source: str | Path | pd.DataFrame) -> pd.DataFrame:
    if isinstance(weather_source, pd.DataFrame):
        return weather_source.copy()
    return pd.read_csv(weather_source)


def prepare_weather_frame(
    weather_source: str | Path | pd.DataFrame,
    zhao_functions,
) -> pd.DataFrame:
    df = _load_weather_frame(weather_source)

    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
    elif "yday" in df.columns:
        sort_columns = ["yday"]
        if "year" in df.columns:
            sort_columns = ["year", "yday"]
        df = df.sort_values(sort_columns).reset_index(drop=True)

    if "tavg" not in df.columns:
        if "tmax" not in df.columns or "tmin" not in df.columns:
            raise ValueError("Weather data must include 'tavg' or both 'tmax' and 'tmin'.")
        df["tavg"] = (df["tmax"] + df["tmin"]) / 2.0

    if "srad_mj" not in df.columns:
        if "srad" in df.columns:
            df["srad_mj"] = df["srad"] * 86400.0 / 1_000_000.0
        elif "srad (MJ/m^2)" in df.columns:
            df["srad_mj"] = df["srad (MJ/m^2)"]
        else:
            raise ValueError("Weather data must include 'srad' or 'srad (MJ/m^2)'.")

    if "rain" not in df.columns:
        if "prcp" in df.columns:
            df["rain"] = df["prcp"]
        elif "precipitation" in df.columns:
            df["rain"] = df["precipitation"]
        elif "prcp (mm/day)" in df.columns:
            df["rain"] = df["prcp (mm/day)"]
        else:
            raise ValueError("Weather data must include a precipitation column.")

    if "vpd" not in df.columns:
        if "tmax" not in df.columns or "tmin" not in df.columns:
            raise ValueError("Weather data must include 'vpd' or both 'tmax' and 'tmin'.")
        df["vpd"] = (
            df["tmax"].apply(zhao_functions.vaporPres) - df["tmin"].apply(zhao_functions.vaporPres)
        ) * 0.75

    if "delt" not in df.columns:
        df["delt"] = df["tavg"].apply(zhao_functions.delt)

    return df.reset_index(drop=True)


def _run_crop_model_from_frame(df: pd.DataFrame, config: CropModelConfig, zhao_functions) -> float:
    crop_output, _ = zhao_functions.simulate_corn_crop(
        config.trace,
        config.farm_practice,
        config.nitrogen,
        config.n_loss,
        config.start_day,
        config.fertilizer_ratio,
        config.fertilizer_delay,
        df["tavg"].to_numpy(dtype=float),
        df["srad_mj"].to_numpy(dtype=float),
        df["rain"].to_numpy(dtype=float),
        df["vpd"].to_numpy(dtype=float),
        df["delt"].to_numpy(dtype=float),
        config.crop_id,
    )
    return float(crop_output["Grain"])


def _build_future_rows(df: pd.DataFrame, horizon: int) -> pd.DataFrame:
    fallback_window = min(7, len(df))
    recent = df.tail(fallback_window)
    future = pd.DataFrame(index=range(horizon))

    future["srad_mj"] = recent["srad_mj"].mean()
    future["rain"] = recent["rain"].mean()
    future["vpd"] = recent["vpd"].mean()

    if "date" in df.columns:
        start_date = df["date"].iloc[-1]
        future["date"] = [start_date + pd.Timedelta(days=step) for step in range(1, horizon + 1)]
        future["yday"] = future["date"].dt.dayofyear.astype(int)
        if "year" in df.columns:
            future["year"] = future["date"].dt.year.astype(int)
    elif "yday" in df.columns:
        start_yday = int(df["yday"].iloc[-1])
        future["yday"] = np.arange(start_yday + 1, start_yday + horizon + 1, dtype=int)
        if "year" in df.columns:
            future["year"] = df["year"].iloc[-1]

    return future


def _inject_temperature_forecast(
    df: pd.DataFrame,
    tavg_pred: np.ndarray,
    zhao_functions,
    injection_mode: str,
    forecast_start_index: int | None,
) -> tuple[pd.DataFrame, int, str]:
    tavg_pred = np.asarray(tavg_pred, dtype=float).reshape(-1)
    if tavg_pred.size == 0:
        raise ValueError("tavg_pred must contain at least one forecast value.")

    if injection_mode == "replace":
        if forecast_start_index is None:
            forecast_start_index = len(df) - tavg_pred.size
        if forecast_start_index < 0 or forecast_start_index + tavg_pred.size > len(df):
            raise ValueError("Forecast replacement window is outside the available weather data.")

        hybrid = df.copy()
        end_index = forecast_start_index + tavg_pred.size
        hybrid.loc[forecast_start_index:end_index - 1, "tavg"] = tavg_pred
        hybrid.loc[forecast_start_index:end_index - 1, "delt"] = [
            zhao_functions.delt(value) for value in tavg_pred
        ]
        notes = (
            "Replaced observed tavg values with the weather-model forecast inside the existing crop-weather series. "
            "Other weather drivers stayed unchanged."
        )
        return hybrid, forecast_start_index, notes

    if injection_mode != "append":
        raise ValueError("injection_mode must be either 'append' or 'replace'.")

    future = _build_future_rows(df, tavg_pred.size)
    future["tavg"] = tavg_pred
    future["delt"] = future["tavg"].apply(zhao_functions.delt)
    hybrid = pd.concat([df, future], ignore_index=True)
    notes = (
        "Appended forecasted tavg values to the end of the crop-weather series. "
        "Future solar radiation, rainfall, and VPD use a trailing 7-day mean fallback."
    )
    return hybrid, len(df), notes


def run_crop_model_with_predicted_tavg(
    weather_source: str | Path | pd.DataFrame,
    tavg_pred: np.ndarray,
    config: CropModelConfig | None = None,
    injection_mode: str = "append",
    forecast_start_index: int | None = None,
) -> CropRunResult:
    config = config or CropModelConfig()
    zhao_functions = _load_zhao_functions()
    df = prepare_weather_frame(weather_source, zhao_functions)
    hybrid_df, applied_index, notes = _inject_temperature_forecast(
        df=df,
        tavg_pred=tavg_pred,
        zhao_functions=zhao_functions,
        injection_mode=injection_mode,
        forecast_start_index=forecast_start_index,
    )

    return CropRunResult(
        grain_final=_run_crop_model_from_frame(hybrid_df, config, zhao_functions),
        notes=notes,
        injection_mode=injection_mode,
        forecast_start_index=applied_index,
    )


def run_crop_model(
    weather_source: str | Path | pd.DataFrame,
    config: CropModelConfig | None = None,
) -> CropRunResult:
    config = config or CropModelConfig()
    zhao_functions = _load_zhao_functions()
    df = prepare_weather_frame(weather_source, zhao_functions)
    return CropRunResult(
        grain_final=_run_crop_model_from_frame(df, config, zhao_functions),
        notes="Baseline crop-model run with observed weather inputs.",
        injection_mode="baseline",
        forecast_start_index=None,
    )
