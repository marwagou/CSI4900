# From Forecast to Yield: A Hybrid CNN-LSTM + Crop-Model Framework

> 🏆 **Winner, Cognos Prize — Best Project, Winter 2026**
>
> **Marwa Goudar** · CSI 4900 Honours Project · School of Electrical Engineering and Computer Science, University of Ottawa  
> **Supervised by:** Prof. Tet Yeap & Prof. Iluju Kiringa

Short-term weather forecasts are usually judged by temperature error alone. This project asks the question farmers actually care about: **how much does forecast error change the predicted crop yield?** We built a CNN-LSTM that forecasts daily mean temperature three days ahead, coupled it to the process-based Zhao crop model, and measured the downstream effect on grain yield.

## Highlights

- **Beats standard baselines** on a strictly held-out, chronological test set: day-ahead MAE of **2.16 °C** vs. 2.29 °C (persistence) and 2.88 °C (climatology).
- **Leak-free methodology:** chronological 70/20/10 split, scalers fitted on the training split only, early stopping on a separate validation set.
- **End-to-end system:** raw weather → forecast → crop simulation → baseline-vs-hybrid yield comparison, runnable with one command.
- **Honest evaluation:** forecast skill is reported per horizon, including where the model's advantage fades (see [Results](#results)).

## Team & Contributions

This was a collaborative honours capstone project supervised by **Prof. Tet Yeap** and **Prof. Iluju Kiringa**:
- **CNN-LSTM Weather Forecasting (`CNN_Model/`, `evaluation/baselines.py`):** **Marwa Goudar** and **Yacine Dosso** co-designed, trained, and evaluated the hybrid CNN-LSTM weather-forecasting model, including feature engineering, the leak-free preprocessing pipeline, architecture and regularization choices, and baseline benchmarking.
- **Crop-Model Integration & Evaluation (`integration/`, `evaluation/yield_analysis.py`):** **John Ghaiman Yang** led incorporating the weather-model outputs into the process-based Zhao crop model, building the integration adapter and yield-evaluation pipeline.
- **Data, Crop Model & Application Components (`cleaned_data/`, `resources/`, `prediction_app/`):** **Carl Li** and **Audrey Koffi** developed the remaining system components, supporting data preparation, crop-model resources, and the prediction application interface.

## System Architecture

The framework couples a data-driven spatio-temporal forecaster with a mechanistic crop simulator in four stages:

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. Data & Preprocessing (cleaned_data/raw_*.csv)                        │
│    Raw physical-unit daily weather (15 features, 30-day lookback)       │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 2. Weather Forecasting Module (CNN_Model/)                              │
│    Saved joblib input scaler → Hybrid CNN-LSTM (.keras, 47,907 params)  │
│    Output: 3-day ahead daily mean temperature (`tavg`) forecast         │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 3. Integration Adapter (integration/)                                   │
│    Injects 3-day predicted `tavg` window into physical-unit weather     │
│    series while keeping remaining meteorological variables observed     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 4. Crop Simulation & Evaluation (resources/, evaluation/)               │
│    Zhao Crop Model runs on observed weather (Baseline) vs. forecast     │
│    window (Hybrid) → Outputs Δ yield, Forecast MAE/RMSE, and plots      │
└─────────────────────────────────────────────────────────────────────────┘
```

| Directory | Purpose |
|---|---|
| `CNN_Model/` | Training notebook, saved `.keras` model, `joblib` scalers, preprocessed arrays |
| `integration/` | Adapter and pipeline connecting ML forecasts to physical crop-model inputs |
| `evaluation/` | Weather metrics, baseline benchmark, baseline-vs-hybrid yield analysis |
| `resources/` | Mechanistic Zhao crop model implementation (`functions.py`) |
| `prediction_app/` | Interface for running end-to-end predictions |
| `cleaned_data/` | Raw physical-unit and scaled weather files |
| `docs/` | Figures and documentation assets |

## Results

**Weather model.** Held-out test set of 297 forecast windows, errors pooled over the 3-day horizon:

| Model | MAE (°C) | RMSE (°C) |
|---|---|---|
| **CNN-LSTM (this work)** | **2.62** | **3.36** |
| Persistence (last observed day) | 3.12 | 4.16 |
| Climatology (day-of-year mean, train split) | 2.88 | 3.87 |

By forecast horizon (MAE, °C):

| | Day +1 | Day +2 | Day +3 |
|---|---|---|---|
| **CNN-LSTM** | **2.16** | **2.74** | 2.95 |
| Persistence | 2.29 | 3.34 | 3.74 |
| Climatology | 2.88 | 2.88 | 2.88 |

![MAE by forecast horizon](baseline_comparison.png)

The model's advantage is largest at short range, and its error grows with horizon as expected for weather forecasting. By day +3 it is roughly on par with climatology (2.95 vs. 2.88 °C MAE), so most of its value is in the first two days. Persistence degrades much faster (3.74 °C by day +3).

![Day-ahead forecast vs observed](forecast_vs_actual.png)

**Yield impact.** For each season, the pipeline replaces a 3-day window of observed temperature with model forecasts inside the Zhao crop model and reports the change in simulated grain yield (`delta = hybrid − baseline`) alongside the forecast MAE and RMSE for that window. Run `evaluation/yield_analysis.py --all-years` (see [Quick Start](#quick-start)) to reproduce the per-season results and plots.

## Method

### Data
Daily weather records for Ottawa, Ontario (45.3°N, 75.8°W, 103 m elevation): 3,285 days (about 9 years, 2015 onward) with no missing values. Features: `tmax`, `tmin`, `srad`, `vp`, `prcp`, `swe`, `dayl`, elevation, cyclical day-of-year encoding (`day_sin`, `day_cos`), and engineered temperature features (lags, first difference, 3- and 7-day rolling means), 15 inputs in total.

### Problem Setup
A 30-day lookback window predicts the next 3 days of mean temperature (`tavg`). The data is split **chronologically** (2,299 / 657 / 329 days for train / validation / test), and both scalers are fitted on the training split only, so no future information reaches the model.

### CNN-LSTM Model Architecture
A compact hybrid (47,907 parameters) in which 1D convolutions extract short-term local patterns and stacked LSTMs model sequential temporal dependencies:

```text
Input (30 days × 15 features)
 → Conv1D(64, k=3) → BatchNorm → Dropout(0.2)
 → Conv1D(32, k=3, stride 2) → BatchNorm
 → LSTM(64, return sequences) → Dropout(0.2)
 → LSTM(32)
 → Dense(32) → Dropout(0.2)
 → Dense(3)            # temperature for days +1, +2, +3
```

Training: Adam (lr 1e-3), MSE loss, L2 regularization on the convolutions, batch size 32, up to 200 epochs with early stopping (patience 10, best weights restored) and learning-rate reduction on plateau. Training converged in 70 epochs.

![Training curves](training_curves.png)

---

## Quick Start

**Requirements:** Python 3.11

```bash
git clone [https://github.com/marwagou/CSI4900.git](https://github.com/marwagou/CSI4900.git)
cd CSI4900
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> **Input rule:** use the **raw** weather files (`cleaned_data/raw_*.csv`). The crop model works in physical units, so scaled inputs give meaningless yields. The pipeline applies the saved scaler automatically.

**1. Forecast and run the crop model**
```bash
python -m integration.pipeline cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --outputs-dir outputs/integration_test
```

**2. Evaluate the weather model against baselines** (regenerates the tables and figures above)
```bash
python evaluation/weather_metrics.py
python evaluation/baselines.py          # auto-detects the model folder; add --model-dir <folder> if needed
```

**3. Compare baseline vs. hybrid yield for one season**
```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --year 2023 --outputs-dir outputs/yield_eval_2023
```

**4. Evaluate every season and generate plots**
```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv \
  --all-years --outputs-dir outputs/yield_eval_all_years
```

<details>
<summary><b>More options and output reference</b></summary>

**Choose the forecast window**
```bash
python evaluation/yield_analysis.py <raw_csv> --year 2023 --forecast-yday 150 --outputs-dir outputs/yield_eval_yday150
python evaluation/yield_analysis.py <raw_csv> --year 2023 --forecast-start-index 149 --outputs-dir outputs/yield_eval_idx149
python evaluation/yield_analysis.py <raw_csv> --all-years --years 2021 2022 2023 --outputs-dir outputs/yield_eval_recent
```

**`forecast_vs_observed.csv`:** `step`, `observed_tavg`, `predicted_tavg`, `error` (predicted − observed), `date`, `yday`.

**`yield_comparison.json`:** `evaluation_year`, `forecast_start_index`, `forecast_start_yday`, `forecast_start_date`, `forecast_horizon`, `baseline_grain`, `hybrid_grain`, `delta` (hybrid − baseline), `forecast_mae`, `forecast_rmse`.

**Multi-year outputs:** `yield_summary_all_years.csv/.json`, `yield_by_year.png`, `yield_delta_by_year.png`, `forecast_error_and_yield_delta.png`.

**Regenerate cleaned data:** `python data_cleaning.py`

**Keras compatibility:** `integration/weather_adapter.py` patches loading of the saved `.keras` model for current Keras versions; no manual downgrade is needed.

</details>

---

## Limitations and Future Work

- **Scope:** only `tavg` is forecast by the ML model; other crop inputs stay observed. After discussion with supervisors and the model team, this temperature-only hybrid was the approved final scope, which isolates the effect of one variable on yield.
- **Single location, ~9 years of data.** Generalization to other climates and longer records is untested.
- **One test year.** The chronological test split covers roughly the final year of the record (2023), so seasonal coverage and extreme events are limited.
- **Horizon:** skill is strongest at days +1 and +2 and converges toward climatology by day +3.
- **Next steps:** forecast additional crop inputs (precipitation, radiation, humidity), add probabilistic forecasts to propagate uncertainty into yield, and validate across more sites and crops.

## Acknowledgements

Thanks to our faculty supervisors **Prof. Tet Yeap** and **Prof. Iluju Kiringa**, project teammates **Yacine Dosso**, **John Ghaiman Yang**, **Carl Li**, and **Audrey Koffi**, the authors of the Zhao crop model, and **Cognos** for the recognition.
