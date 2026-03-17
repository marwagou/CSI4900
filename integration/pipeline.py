# integration/pipeline.py
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from .weather_adapter import load_weather_artifacts, predict_tavg_next_days


def _ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "day" not in df.columns and "day1" in df.columns:
        df = df.rename(columns={"day1": "day"})

    # date parsing + ordering
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        df["yday"] = df["date"].dt.dayofyear.astype(int)
    elif "yday" in df.columns:
        df = df.sort_values(["year", "yday"]).reset_index(drop=True)
    else:
        raise ValueError("CSV must contain either 'date' or 'yday'.")

    # compute tavg if missing
    if "tavg" not in df.columns:
        if "tmax" in df.columns and "tmin" in df.columns:
            df["tavg"] = (df["tmax"] + df["tmin"]) / 2.0
        else:
            raise ValueError("Missing tavg and cannot compute it (need tmax & tmin).")

    # elevation placeholder if missing
    if "elevation" not in df.columns:
        df["elevation"] = 0.0

    return df


def _add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    theta = 2 * np.pi * (df["yday"].astype(float) / 365.25)
    df["day_sin"] = np.sin(theta)
    df["day_cos"] = np.cos(theta)
    return df


def _add_lags_and_rolling(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # lag features (previous days)
    df["tavg_lag1"] = df["tavg"].shift(1)
    df["tavg_lag2"] = df["tavg"].shift(2)

    # difference features (today-yesterday)
    df["tavg_diff"] = df["tavg"].diff()

    # rolling mean - shift(1)avoids leakage (only past info)
    df["tavg_rolling_3d"] = df["tavg"].shift(1).rolling(3, min_periods=1).mean()
    df["tavg_rolling_7d"] = df["tavg"].shift(1).rolling(7, min_periods=1).mean()

    # drop rows where we can't build required lag inputs
    df.dropna(subset=["tavg_lag1", "tavg_lag2", "tavg_diff"]).reset_index(drop=True)
    return df
def build_model_features(df_raw: pd.DataFrame, input_features: list[str]) -> pd.DataFrame:
    df = _ensure_columns(df_raw)
    df = _add_time_features(df)
    df = _add_lags_and_rolling(df)

    # sanity check: make sure all model features exist
    missing = [c for c in input_features if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required model feature columns: {missing}")

    return df[input_features].copy()


def predict_from_csv(weather_csv_path: str | Path, outputs_dir: str | Path = "outputs") -> Path:
    outputs_dir = Path(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    art = load_weather_artifacts()

    df_raw = pd.read_csv(weather_csv_path)
    feats = build_model_features(df_raw, art.input_features)

    if len(feats) < art.n_past:
        raise ValueError(f"Not enough rows ({len(feats)}) to form n_past={art.n_past} window.")

    X_window = feats.tail(art.n_past).to_numpy(dtype=float).reshape(1, art.n_past, len(art.input_features))
    tavg_pred = predict_tavg_next_days(art, X_window)

    out = pd.DataFrame({"step": range(1, art.n_future + 1), "tavg_pred": tavg_pred})
    out_path = outputs_dir / "forecast_tavg.csv"
    out.to_csv(out_path, index=False)
    return out_path