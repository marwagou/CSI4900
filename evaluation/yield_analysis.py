# evaluation/yield_analysis.py
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import numpy as np
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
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


def _extract_available_years(df_raw: pd.DataFrame) -> list[int]:
    if "date" in df_raw.columns:
        dates = pd.to_datetime(df_raw["date"])
        return [int(year) for year in sorted(dates.dt.year.unique().tolist())]

    if "year" in df_raw.columns:
        return [int(year) for year in sorted(pd.Series(df_raw["year"]).astype(int).unique().tolist())]

    return []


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
    art=None,
) -> tuple[YieldEvaluationResult, Path, Path]:
    crop_config = crop_config or CropModelConfig()
    outputs_dir = _resolve_outputs_dir(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    df_raw = pd.read_csv(weather_csv_path)
    df_slice, selected_year, notes = _select_weather_year(df_raw, year=year)

    art = art or load_weather_artifacts(model_dir=model_dir)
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


def _save_multi_year_plots(summary_df: pd.DataFrame, outputs_dir: Path) -> list[Path]:
    plot_paths: list[Path] = []
    years = summary_df["evaluation_year"].astype(int).tolist()
    x = np.arange(len(years))

    plt.style.use("seaborn-v0_8-whitegrid")

    fig, ax = plt.subplots(figsize=(10, 5))
    width = 0.35
    ax.bar(x - width / 2, summary_df["baseline_grain"], width=width, label="Baseline")
    ax.bar(x + width / 2, summary_df["hybrid_grain"], width=width, label="Hybrid")
    ax.set_xticks(x)
    ax.set_xticklabels(years)
    ax.set_xlabel("Year")
    ax.set_ylabel("Grain Yield (g/m^2)")
    ax.set_title("Baseline vs Hybrid Grain Yield by Year")
    ax.legend()
    fig.tight_layout()
    yield_plot_path = outputs_dir / "yield_by_year.png"
    fig.savefig(yield_plot_path, dpi=200)
    plt.close(fig)
    plot_paths.append(yield_plot_path)

    fig, ax = plt.subplots(figsize=(10, 5))
    colors = ["#2f855a" if value >= 0 else "#c53030" for value in summary_df["delta"]]
    ax.bar(x, summary_df["delta"], color=colors)
    ax.axhline(0, color="black", linewidth=1)
    ax.set_xticks(x)
    ax.set_xticklabels(years)
    ax.set_xlabel("Year")
    ax.set_ylabel("Hybrid - Baseline Yield (g/m^2)")
    ax.set_title("Yield Impact of Forecasted Temperature by Year")
    fig.tight_layout()
    delta_plot_path = outputs_dir / "yield_delta_by_year.png"
    fig.savefig(delta_plot_path, dpi=200)
    plt.close(fig)
    plot_paths.append(delta_plot_path)

    fig, ax1 = plt.subplots(figsize=(10, 5))
    line1 = ax1.plot(x, summary_df["forecast_mae"], marker="o", label="Forecast MAE", color="#1f77b4")
    line2 = ax1.plot(x, summary_df["forecast_rmse"], marker="s", label="Forecast RMSE", color="#ff7f0e")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Temperature Error (deg C)")
    ax1.set_title("Forecast Error by Year")

    ax2 = ax1.twinx()
    bars = ax2.bar(x, summary_df["delta"], alpha=0.25, color="#2f855a", label="Yield Delta")
    ax2.set_ylabel("Yield Delta (g/m^2)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(years)

    handles = line1 + line2 + [bars]
    labels = [h.get_label() for h in handles]
    ax1.legend(handles, labels, loc="upper left")
    fig.tight_layout()
    error_plot_path = outputs_dir / "forecast_error_and_yield_delta.png"
    fig.savefig(error_plot_path, dpi=200)
    plt.close(fig)
    plot_paths.append(error_plot_path)

    return plot_paths


def evaluate_hybrid_yield_across_years(
    weather_csv_path: str | Path,
    outputs_dir: str | Path | None = None,
    model_dir: str | Path | None = None,
    years: list[int] | None = None,
    forecast_start_index: int | None = None,
    forecast_yday: int | None = None,
    crop_config: CropModelConfig | None = None,
) -> tuple[pd.DataFrame, Path, Path, list[Path]]:
    outputs_dir = _resolve_outputs_dir(outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    df_raw = pd.read_csv(weather_csv_path)
    available_years = _extract_available_years(df_raw)
    if years is None:
        years = available_years
    else:
        missing = sorted(set(years) - set(available_years))
        if missing:
            raise ValueError(f"Requested years are not available in the weather CSV: {missing}")

    art = load_weather_artifacts(model_dir=model_dir)
    rows: list[dict] = []
    for year in years:
        year_dir = outputs_dir / f"year_{year}"
        result, _, _ = evaluate_hybrid_yield(
            weather_csv_path=weather_csv_path,
            outputs_dir=year_dir,
            model_dir=model_dir,
            year=year,
            forecast_start_index=forecast_start_index,
            forecast_yday=forecast_yday,
            crop_config=crop_config,
            art=art,
        )
        rows.append(asdict(result))

    summary_df = pd.DataFrame(rows).sort_values("evaluation_year").reset_index(drop=True)
    summary_csv_path = outputs_dir / "yield_summary_all_years.csv"
    summary_json_path = outputs_dir / "yield_summary_all_years.json"
    summary_df.to_csv(summary_csv_path, index=False)
    summary_json_path.write_text(summary_df.to_json(orient="records", indent=2), encoding="utf-8")
    plot_paths = _save_multi_year_plots(summary_df, outputs_dir)
    return summary_df, summary_csv_path, summary_json_path, plot_paths


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare baseline vs hybrid Zhao crop yield on one weather season.")
    parser.add_argument("weather_csv", help="Path to the raw weather CSV.")
    parser.add_argument("--outputs-dir", default=None, help="Directory for the comparison outputs.")
    parser.add_argument("--model-dir", default=None, help="Override the CNN model artifact directory.")
    parser.add_argument("--year", type=int, default=None, help="Year to evaluate when the weather CSV spans multiple years.")
    parser.add_argument(
        "--all-years",
        action="store_true",
        help="Run the approved temperature-only hybrid evaluation across all available years and generate summary plots.",
    )
    parser.add_argument(
        "--years",
        nargs="+",
        type=int,
        default=None,
        help="Optional list of years to evaluate together when using --all-years.",
    )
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
    if args.all_years:
        summary_df, summary_csv_path, summary_json_path, plot_paths = evaluate_hybrid_yield_across_years(
            weather_csv_path=args.weather_csv,
            outputs_dir=args.outputs_dir,
            model_dir=args.model_dir,
            years=args.years,
            forecast_start_index=args.forecast_start_index,
            forecast_yday=args.forecast_yday,
            crop_config=crop_config,
        )
        print(f"Multi-year summary saved to: {summary_csv_path}")
        print(f"Multi-year JSON saved to: {summary_json_path}")
        for plot_path in plot_paths:
            print(f"Plot saved to: {plot_path}")
        print(f"Years evaluated: {', '.join(str(year) for year in summary_df['evaluation_year'].tolist())}")
        print(f"Average delta: {summary_df['delta'].mean():.3f}")
        print(f"Average forecast MAE: {summary_df['forecast_mae'].mean():.3f}")
        print(f"Average forecast RMSE: {summary_df['forecast_rmse'].mean():.3f}")
        return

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
