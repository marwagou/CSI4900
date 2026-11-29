# Hybrid Deep Learning–Crop Model Framework for Yield Estimation

> **Winner, Cognos Prize — Best Honours Project (Winter 2026)** · Awarded by Cognos & the School of Electrical Engineering and Computer Science (EECS)  
> **CSI 4900 Honours Project** · University of Ottawa (Faculty of Engineering)

A hybrid **CNN-LSTM** weather-forecasting model coupled to a process-based crop model (**Zhao**), enabling short-term machine-learning forecasts to be evaluated by what matters agronomically: their downstream effect on predicted crop yield, not solely meteorological forecast error.

---

## Highlights
- **Hybrid pipeline:** Raw physical-unit weather data → CNN-LSTM 3-day `tavg` forecast → Zhao crop model → grain yield estimate.
- **Evaluates downstream impact, not just accuracy:** Compares baseline yield (observed weather) against hybrid yield (3-day window replaced by model forecasts), reporting both forecast error (`MAE`, `RMSE`) and the resulting yield delta (Δ yield).
- **Reproducible and modular:** Separate packages for the weather model, integration layer, evaluation scripts, and prediction interface—every result can be regenerated from the command line.
- **Deliberately scoped:** Approved final scope isolates short-term `tavg` forecasting while holding secondary meteorological inputs at observed values, cleanly measuring single-variable error propagation without confounding variables.

---

## Results

| Metric | Value |
| :--- | :--- |
| **Weather model MAE (`tavg`)** | `See outputs/ (weather_metrics.py)` |
| **Weather model RMSE (`tavg`)** | `See outputs/ (weather_metrics.py)` |
| **Mean absolute yield delta (hybrid − baseline)** | `See outputs/yield_summary_all_years.csv` |
| **Evaluation location & scope** | Lat `45.3`, Lon `-75.8` (Multi-year historical seasons) |

---

## My Contribution
This was a collaborative honours capstone project at the University of Ottawa. **Marwa Goudar** led:
- Designing, training, and hyperparameter-tuning the hybrid **CNN-LSTM** spatio-temporal weather forecasting architecture (`CNN_Model/`).
- Building automated preprocessing and validation pipelines for high-variance environmental sensor time series (`data_cleaning.py` / `hybrid_preprocessed_data.npz`).
- Running cross-validation, error analysis, and multi-year sensitivity evaluations (`evaluation/`).

**Teammate:** John Ghaiman Yang (weather-to-crop integration adapter, Zhao model wiring, and evaluation pipeline tooling).

---

## Architecture & Repository Structure

```text
raw weather CSV (cleaned_data/raw_*.csv)
      │
      ▼
feature builder + saved input scaler (joblib)
      │
      ▼
CNN-LSTM model (.keras)  ──►  3-day `tavg` forecast
      │
      ▼
Zhao crop model (resources/functions.py)
      │
      ▼
baseline yield  vs  hybrid yield  ──►  Δ yield, MAE, RMSE, plots
```

| Directory | Purpose |
| :--- | :--- |
| `CNN_Model/` | Hybrid CNN-LSTM weather model: training notebooks, saved `.keras` weights, and `joblib` scalers |
| `integration/` | Adapter and pipeline connecting ML forecasts to physical crop-model inputs |
| `evaluation/` | Weather-metric (`MAE`, `RMSE`) and baseline-vs-hybrid yield evaluation scripts |
| `resources/` | Mechanistic Zhao crop-growth model implementation (`functions.py`) |
| `prediction_app/` | Interface for running end-to-end yield predictions |
| `cleaned_data/` | Raw physical-unit and scaled weather time series (`lat 45.3, lon -75.8`) |

### Model Details
- **Architecture:** Hybrid 1D Convolutional + Long Short-Term Memory (CNN-LSTM) network capturing local temporal features and sequential dependencies.
- **Inputs:** Multi-modal historical weather sequences (`cleaned_data/raw_*.csv`, scaled internally via saved `joblib` scalers).
- **Output:** 3-day ahead daily average temperature (`tavg`) forecast.
- **Evaluation:** Held-out test split (`hybrid_preprocessed_data.npz`) for meteorological error and multi-year historical growing seasons for downstream crop yield sensitivity.

---

## Quick Start

**Requirements:** Python 3.11

```bash
git clone [https://github.com/marwagou/CSI4900.git](https://github.com/marwagou/CSI4900.git)
cd CSI4900
git checkout integration-eval
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> **Important Input Rule:** Always pass raw weather files (`cleaned_data/raw_*.csv`). The Zhao crop model operates in physical meteorological units, so pre-scaled files (`scaled_*.csv`) produce invalid yields. The pipeline applies the saved input scaler automatically.

### 1. Run the Weather-to-Crop Pipeline
```bash
python -m integration.pipeline \
  cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --outputs-dir outputs/integration_test
```
Produces `forecast_tavg.csv` (3-day forecast) and `crop_run_summary.json`.

### 2. Evaluate the Weather Model
```bash
python evaluation/weather_metrics.py
```
Reports `MAE_tavg`, `RMSE_tavg`, `y_test_shape`, and `yhat_shape` on the held-out test set (`hybrid_preprocessed_data.npz`).

### 3. Compare Baseline vs. Hybrid Yield (Single Season)
```bash
python evaluation/yield_analysis.py \
  cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --year 2023 \
  --outputs-dir outputs/yield_eval_2023
```

### 4. Evaluate Across All Years and Generate Plots
```bash
python evaluation/yield_analysis.py \
  cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --all-years \
  --outputs-dir outputs/yield_eval_all_years
```
Produces `yield_summary_all_years.csv`, `yield_summary_all_years.json`, `yield_by_year.png`, `yield_delta_by_year.png`, and `forecast_error_and_yield_delta.png`.

<details>
<summary><b>More options and output reference</b></summary>

#### Customize the Forecast Window
```bash
# By day-of-year
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --year 2023 --forecast-yday 150 --outputs-dir outputs/yield_eval_yday150

# By 0-based row index
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --year 2023 --forecast-start-index 149 --outputs-dir outputs/yield_eval_idx149

# Selected years only
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --all-years --years 2021 2022 2023 --outputs-dir outputs/yield_eval_recent
```

#### Output Reference
- **`forecast_vs_observed.csv`:** `step`, `observed_tavg`, `predicted_tavg`, `error` (`predicted − observed`), `date`, `yday`.
- **`yield_comparison.json`:** `evaluation_year`, `forecast_start_index`, `forecast_start_yday`, `forecast_start_date`, `forecast_horizon`, `baseline_grain` (yield with observed weather), `hybrid_grain` (yield with forecast window), `delta` (`hybrid − baseline`), `forecast_mae`, `forecast_rmse`.
- **Optional preprocessing:** `python data_cleaning.py` regenerates cleaned weather files from raw source data.
- **Keras compatibility:** `integration/weather_adapter.py` patches loading of the saved `.keras` model for current Keras versions—no manual downgrade is required.

</details>

---

## Scope and Limitations
- **Single-variable forecast isolation:** Only `tavg` is forecast by the ML model; all secondary crop-model meteorological inputs remain observed during yield comparison. Per faculty supervision, this temperature-only hybrid setup was the approved final scope.
- **Spatial & horizon bounds:** Evaluated on a single geographic station (`lat 45.3, lon -75.8`) over a 3-day short-term forecast horizon.

## Future Work
- Extend multi-target forecasting to additional crop-model inputs (precipitation, solar radiation, relative humidity).
- Validate yield sensitivity across additional geographic regions, soil profiles, and crop cultivars.
- Incorporate uncertainty-aware ensemble forecasts to propagate prediction intervals into yield estimates.

## Acknowledgements
Completed as part of the **CSI 4900 Honours Project** at the University of Ottawa (School of EECS). Thanks to our faculty supervisors, Cognos for awarding the Winter 2026 Best Honours Project Prize, and the authors of the process-based Zhao crop model.

## License
MIT
