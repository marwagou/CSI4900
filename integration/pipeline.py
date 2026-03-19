# integration/pipeline.py
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .crop_runner import CropModelConfig, run_crop_model_with_predicted_tavg
    from .weather_adapter import load_weather_artifacts, predict_tavg_next_days
except ImportError:
    from crop_runner import CropModelConfig, run_crop_model_with_predicted_tavg
    from weather_adapter import load_weather_artifacts, predict_tavg_next_days


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUTS_DIR = REPO_ROOT / "outputs"


@dataclass
class IntegrationRunResult:
    forecast_path: Path
    crop_summary_path: Path | None


def _resolve_outputs_dir(outputs_dir: str | Path | None) -> Path:
    if outputs_dir is None:
        return DEFAULT_OUTPUTS_DIR

    candidate = Path(outputs_dir).expanduser()
    if candidate.is_absolute():
        return candidate
    return (REPO_ROOT / candidate).resolve()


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


def _ensure_raw_weather_inputs(df: pd.DataFrame) -> None:
    scaled_candidates = [col for col in ("tmax", "tmin", "srad", "prcp", "vp") if col in df.columns]
    if not scaled_candidates:
        return

    candidate_values = df[scaled_candidates].to_numpy(dtype=float)
    if np.nanmin(candidate_values) >= 0.0 and np.nanmax(candidate_values) <= 1.5:
        raise ValueError(
            "The weather CSV appears to already be scaled. Use the raw daily weather CSV so the saved "
            "input scaler is only applied once."
        )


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
    df = df.dropna(subset=["tavg_lag1", "tavg_lag2", "tavg_diff"]).reset_index(drop=True)
    return df


def build_model_features(df_raw: pd.DataFrame, input_features: list[str]) -> pd.DataFrame:
    df = build_feature_frame(df_raw)

    # sanity check: make sure all model features exist
    missing = [c for c in input_features if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required model feature columns: {missing}")

    return df[input_features].copy()


def build_feature_frame(df_raw: pd.DataFrame) -> pd.DataFrame:
    df = _ensure_columns(df_raw)
    _ensure_raw_weather_inputs(df)
    df["_raw_row_idx"] = np.arange(len(df))
    df = _add_time_features(df)
    df = _add_lags_and_rolling(df)
    return df


def build_prediction_window(
    df_raw: pd.DataFrame,
    input_features: list[str],
    n_past: int,
    forecast_start_index: int,
) -> np.ndarray:
    df = build_feature_frame(df_raw)

    if forecast_start_index < 0:
        raise ValueError("forecast_start_index must be non-negative.")

    eligible = df[df["_raw_row_idx"] < forecast_start_index]
    if len(eligible) < n_past:
        raise ValueError(
            f"Not enough history before forecast_start_index={forecast_start_index} to form n_past={n_past}."
        )

    return eligible[input_features].tail(n_past).to_numpy(dtype=float).reshape(1, n_past, len(input_features))


def _build_forecast_frame(df_raw: pd.DataFrame, tavg_pred: np.ndarray) -> pd.DataFrame:
    forecast = pd.DataFrame({"step": range(1, len(tavg_pred) + 1), "tavg_pred": tavg_pred})

    if "date" in df_raw.columns:
        dates = pd.to_datetime(df_raw["date"])
        last_date = dates.max()
        forecast["date"] = [last_date + pd.Timedelta(days=step) for step in range(1, len(tavg_pred) + 1)]
        forecast["yday"] = pd.to_datetime(forecast["date"]).dt.dayofyear.astype(int)
    elif "yday" in df_raw.columns:
        last_yday = int(pd.Series(df_raw["yday"]).iloc[-1])
        forecast["yday"] = range(last_yday + 1, last_yday + len(tavg_pred) + 1)

    return forecast


def predict_from_csv(
    weather_csv_path: str | Path,
    outputs_dir: str | Path | None = None,
    model_dir: str | Path | None = None,
) -> Path:
    outputs_dir = _resolve_outputs_dir(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    art = load_weather_artifacts(model_dir=model_dir)

    df_raw = pd.read_csv(weather_csv_path)
    X_window = build_prediction_window(
        df_raw=df_raw,
        input_features=art.input_features,
        n_past=art.n_past,
        forecast_start_index=len(df_raw),
    )
    tavg_pred = predict_tavg_next_days(art, X_window)

    out = _build_forecast_frame(df_raw, tavg_pred)
    out_path = outputs_dir / "forecast_tavg.csv"
    out.to_csv(out_path, index=False)
    return out_path


def run_integration_pipeline(
    weather_csv_path: str | Path,
    outputs_dir: str | Path | None = None,
    model_dir: str | Path | None = None,
    crop_config: CropModelConfig | None = None,
    injection_mode: str = "append",
    forecast_start_index: int | None = None,
    run_crop: bool = True,
) -> IntegrationRunResult:
    outputs_dir = _resolve_outputs_dir(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    forecast_path = predict_from_csv(
        weather_csv_path=weather_csv_path,
        outputs_dir=outputs_dir,
        model_dir=model_dir,
    )

    crop_summary_path: Path | None = None
    if run_crop:
        forecast_df = pd.read_csv(forecast_path)
        crop_result = run_crop_model_with_predicted_tavg(
            weather_source=weather_csv_path,
            tavg_pred=forecast_df["tavg_pred"].to_numpy(dtype=float),
            config=crop_config,
            injection_mode=injection_mode,
            forecast_start_index=forecast_start_index,
        )
        crop_summary_path = outputs_dir / "crop_run_summary.json"
        crop_summary_path.write_text(
            json.dumps(asdict(crop_result), indent=2),
            encoding="utf-8",
        )

    return IntegrationRunResult(
        forecast_path=forecast_path,
        crop_summary_path=crop_summary_path,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the weather-to-crop integration pipeline.")
    parser.add_argument("weather_csv", help="Path to the raw daily weather CSV.")
    parser.add_argument("--outputs-dir", default=None, help="Directory for forecast and crop outputs.")
    parser.add_argument("--model-dir", default=None, help="Override the CNN model artifact directory.")
    parser.add_argument(
        "--injection-mode",
        choices=("append", "replace"),
        default="append",
        help="Append forecast days or replace an existing window inside the crop-weather series.",
    )
    parser.add_argument(
        "--forecast-start-index",
        type=int,
        default=None,
        help="0-based start index for replace mode. Defaults to the trailing forecast window.",
    )
    parser.add_argument("--skip-crop", action="store_true", help="Only generate the weather forecast CSV.")
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    result = run_integration_pipeline(
        weather_csv_path=args.weather_csv,
        outputs_dir=args.outputs_dir,
        model_dir=args.model_dir,
        injection_mode=args.injection_mode,
        forecast_start_index=args.forecast_start_index,
        run_crop=not args.skip_crop,
    )

    print(f"Forecast saved to: {result.forecast_path}")
    if result.crop_summary_path is not None:
        print(f"Crop summary saved to: {result.crop_summary_path}")


if __name__ == "__main__":
    main()
