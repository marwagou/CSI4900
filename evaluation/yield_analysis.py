# evaluation/yield_analysis.py
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import numpy as np
from pathlib import Path
import sys

import pandas as pd

if __package__ in {None, ""}:
    repo_root = Path(__file__).resolve().parents[1]
    repo_root_str = str(repo_root)
    if repo_root_str not in sys.path:
        sys.path.insert(0, repo_root_str)

from integration.crop_runner import (
    CropModelConfig,
    _load_zhao_functions,
    prepare_weather_frame,
    run_crop_model,
    run_crop_model_with_predicted_tavg,
)
from integration.pipeline import build_prediction_window
from integration.weather_adapter import load_weather_artifacts, predict_tavg_next_days


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUTS_DIR = REPO_ROOT / "outputs" / "yield_eval"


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


@dataclass
class YieldEvaluationResult:
    evaluation_year: int | None
    forecast_start_index: int
    forecast_start_yday: int
    forecast_start_date: str | None
    forecast_horizon: int
    baseline_grain: float
    hybrid_grain: float
    delta: float
    forecast_mae: float
    forecast_rmse: float
    notes: str


def _resolve_outputs_dir(outputs_dir: str | Path | None) -> Path:
    if outputs_dir is None:
        return DEFAULT_OUTPUTS_DIR

    candidate = Path(outputs_dir).expanduser()
    if candidate.is_absolute():
        return candidate
    return (REPO_ROOT / candidate).resolve()


def _select_weather_year(df_raw: pd.DataFrame, year: int | None) -> tuple[pd.DataFrame, int | None, list[str]]:
    df = df_raw.copy()
    notes: list[str] = []

    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        years = sorted(df["date"].dt.year.unique().tolist())
        if year is None:
            selected_year = years[-1] if len(years) > 1 else years[0]
            if len(years) > 1:
                notes.append(f"Selected the latest available year ({selected_year}) from the multi-year weather file.")
        else:
            selected_year = year
            if selected_year not in years:
                raise ValueError(f"Year {selected_year} is not available in the weather CSV. Available years: {years}")
        df = df[df["date"].dt.year == selected_year].reset_index(drop=True)
        return df, int(selected_year), notes

    if "year" in df.columns:
        years = sorted(pd.Series(df["year"]).astype(int).unique().tolist())
        if year is None:
            selected_year = years[-1] if len(years) > 1 else years[0]
            if len(years) > 1:
                notes.append(f"Selected the latest available year ({selected_year}) from the multi-year weather file.")
        else:
            selected_year = year
            if selected_year not in years:
                raise ValueError(f"Year {selected_year} is not available in the weather CSV. Available years: {years}")
        df = df[pd.Series(df["year"]).astype(int) == selected_year].reset_index(drop=True)
        return df, int(selected_year), notes

    return df.reset_index(drop=True), None, notes


def _resolve_forecast_start_index(
    df: pd.DataFrame,
    forecast_horizon: int,
    crop_config: CropModelConfig,
    forecast_start_index: int | None,
    forecast_yday: int | None,
) -> int:
    if forecast_start_index is not None and forecast_yday is not None:
        raise ValueError("Use either forecast_start_index or forecast_yday, not both.")

    if forecast_yday is not None:
        if "yday" not in df.columns:
            raise ValueError("forecast_yday requires a weather CSV with a yday/date column.")
        matches = df.index[pd.Series(df["yday"]).astype(int) == int(forecast_yday)]
        if len(matches) == 0:
            raise ValueError(f"forecast_yday={forecast_yday} was not found in the selected weather slice.")
        resolved = int(matches[0])
    elif forecast_start_index is not None:
        resolved = int(forecast_start_index)
    else:
        resolved = int(crop_config.start_day - 1)

    if resolved < 0:
        raise ValueError("forecast_start_index must be non-negative.")
    if resolved + forecast_horizon > len(df):
        raise ValueError(
            f"Forecast window [{resolved}, {resolved + forecast_horizon}) exceeds the selected weather slice length {len(df)}."
        )

    return resolved


def _mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def evaluate_hybrid_yield(
    weather_csv_path: str | Path,
    outputs_dir: str | Path | None = None,
    model_dir: str | Path | None = None,
    year: int | None = None,
    forecast_start_index: int | None = None,
    forecast_yday: int | None = None,
    crop_config: CropModelConfig | None = None,
) -> tuple[YieldEvaluationResult, Path, Path]:
    crop_config = crop_config or CropModelConfig()
    outputs_dir = _resolve_outputs_dir(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    df_raw = pd.read_csv(weather_csv_path)
    df_slice, selected_year, notes = _select_weather_year(df_raw, year=year)

    art = load_weather_artifacts(model_dir=model_dir)
    start_index = _resolve_forecast_start_index(
        df=df_slice,
        forecast_horizon=art.n_future,
        crop_config=crop_config,
        forecast_start_index=forecast_start_index,
        forecast_yday=forecast_yday,
    )
    X_window = build_prediction_window(
        df_raw=df_slice,
        input_features=art.input_features,
        n_past=art.n_past,
        forecast_start_index=start_index,
    )
    tavg_pred = predict_tavg_next_days(art, X_window)

    baseline = run_crop_model(df_slice, config=crop_config)
    hybrid = run_crop_model_with_predicted_tavg(
        weather_source=df_slice,
        tavg_pred=tavg_pred,
        config=crop_config,
        injection_mode="replace",
        forecast_start_index=start_index,
    )

    weather_df = prepare_weather_frame(df_slice, _load_zhao_functions())
    observed_window = weather_df.iloc[start_index:start_index + art.n_future].copy()
    observed_tavg = observed_window["tavg"].to_numpy(dtype=float)

    forecast_vs_observed = pd.DataFrame(
        {
            "step": range(1, art.n_future + 1),
            "observed_tavg": observed_tavg,
            "predicted_tavg": tavg_pred,
            "error": tavg_pred - observed_tavg,
        }
    )
    if "date" in observed_window.columns:
        forecast_vs_observed["date"] = pd.to_datetime(observed_window["date"]).dt.strftime("%Y-%m-%d").to_list()
    if "yday" in observed_window.columns:
        forecast_vs_observed["yday"] = pd.Series(observed_window["yday"]).astype(int).to_list()

    forecast_csv_path = outputs_dir / "forecast_vs_observed.csv"
    forecast_vs_observed.to_csv(forecast_csv_path, index=False)

    comparison = compare_yield(
        baseline_grain=baseline.grain_final,
        hybrid_grain=hybrid.grain_final,
        notes=hybrid.notes,
    )
    notes.append(
        "Hybrid yield replaces observed tavg with model-predicted tavg for the selected 3-day window while keeping the other crop weather inputs observed."
    )
    notes.append(hybrid.notes)

    start_date = None
    if "date" in observed_window.columns:
        start_date = pd.to_datetime(observed_window["date"].iloc[0]).strftime("%Y-%m-%d")
    start_yday = int(observed_window["yday"].iloc[0]) if "yday" in observed_window.columns else start_index + 1

    result = YieldEvaluationResult(
        evaluation_year=selected_year,
        forecast_start_index=start_index,
        forecast_start_yday=start_yday,
        forecast_start_date=start_date,
        forecast_horizon=art.n_future,
        baseline_grain=comparison.baseline_grain,
        hybrid_grain=comparison.hybrid_grain,
        delta=comparison.delta,
        forecast_mae=_mae(observed_tavg, tavg_pred),
        forecast_rmse=_rmse(observed_tavg, tavg_pred),
        notes=" ".join(notes),
    )

    summary_path = outputs_dir / "yield_comparison.json"
    summary_path.write_text(json.dumps(asdict(result), indent=2), encoding="utf-8")

    return result, forecast_csv_path, summary_path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare baseline vs hybrid Zhao crop yield on one weather season.")
    parser.add_argument("weather_csv", help="Path to the raw weather CSV.")
    parser.add_argument("--outputs-dir", default=None, help="Directory for the comparison outputs.")
    parser.add_argument("--model-dir", default=None, help="Override the CNN model artifact directory.")
    parser.add_argument("--year", type=int, default=None, help="Year to evaluate when the weather CSV spans multiple years.")
    parser.add_argument(
        "--forecast-start-index",
        type=int,
        default=None,
        help="0-based row index in the selected season where the forecast replacement begins.",
    )
    parser.add_argument(
        "--forecast-yday",
        type=int,
        default=None,
        help="Day-of-year in the selected season where the forecast replacement begins.",
    )
    parser.add_argument("--start-day", type=int, default=121, help="Crop model planting/start day.")
    parser.add_argument("--crop-id", type=int, default=1, help="Crop type passed to Zhao's crop model.")
    parser.add_argument("--nitrogen", type=float, default=150.0, help="Nitrogen level passed to the crop model.")
    parser.add_argument("--farm-practice", type=int, default=1, help="Farm practice id for the crop model.")
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    crop_config = CropModelConfig(
        start_day=args.start_day,
        crop_id=args.crop_id,
        nitrogen=args.nitrogen,
        farm_practice=args.farm_practice,
    )
    result, forecast_csv_path, summary_path = evaluate_hybrid_yield(
        weather_csv_path=args.weather_csv,
        outputs_dir=args.outputs_dir,
        model_dir=args.model_dir,
        year=args.year,
        forecast_start_index=args.forecast_start_index,
        forecast_yday=args.forecast_yday,
        crop_config=crop_config,
    )

    print(f"Forecast comparison saved to: {forecast_csv_path}")
    print(f"Yield comparison saved to: {summary_path}")
    print(f"Baseline grain: {result.baseline_grain:.3f}")
    print(f"Hybrid grain: {result.hybrid_grain:.3f}")
    print(f"Delta: {result.delta:.3f}")
    print(f"Forecast MAE: {result.forecast_mae:.3f}")
    print(f"Forecast RMSE: {result.forecast_rmse:.3f}")


if __name__ == "__main__":
    main()
