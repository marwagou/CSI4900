# CSI4900

This repository contains the weather-model integration and crop-yield evaluation workflow for the CSI4900 project.

The current integration connects:
- the CNN/LSTM weather model in `CNN_Model/`
- the integration code in `integration/`
- the Zhao crop model in `resources/functions.py`
- the evaluation scripts in `evaluation/`

## 1. Pull The Latest Team Branch

If you are working on the shared integration branch:

```bash
git checkout integration-eval
git pull origin integration-eval
```

## 2. Set Up The Environment

Recommended: use Python 3.11.

If the virtual environment already exists:

```bash
cd /Users/johnghaimanyang/CSI4900
source .venv/bin/activate
```

If you need to create it from scratch:

```bash
cd /Users/johnghaimanyang/CSI4900 (You can use path directory)
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Optional Data Cleaning Step

If you need to regenerate cleaned weather files: ( ignore this, that is in case)

```bash
python data_cleaning.py
```

## 4. Important Input Rule

Use the raw weather CSV files for integration and evaluation.
As I mention last time that the crop model uses physical units so scaled data won't give us a meaningful results.

Good example:

```bash
cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv
```

Do not use the scaled files for the integration pipeline:!!!!

```bash
cleaned_data/scaled_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv
```

The pipeline already applies the saved input scaler automatically.

## 5. Run The Weather-To-Crop Pipeline

This command:
- loads the `.keras` weather model and both joblib scalers
- builds the model input features from the raw weather CSV
- predicts the next 3 days of `tavg`
- runs the crop-model integration step

```bash
python -m integration.pipeline cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --outputs-dir outputs/integration_test
```

You can also run it directly:(any of these two works)

```bash
python integration/pipeline.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --outputs-dir outputs/integration_test
```

Expected output(as run using the above commands, the expected outputs will saved in the csv files as mentioned below.):

```bash
Forecast saved to: /Users/johnghaimanyang/CSI4900/outputs/integration_test/forecast_tavg.csv
Crop summary saved to: /Users/johnghaimanyang/CSI4900/outputs/integration_test/crop_run_summary.json
```

Files produced:
- `outputs/integration_test/forecast_tavg.csv`: 3-day predicted temperature forecast
- `outputs/integration_test/crop_run_summary.json`: crop integration summary for that run

## 6. Run Weather Model Evaluation

This evaluates the saved weather model on the test set stored in `hybrid_preprocessed_data.npz`.

```bash
python evaluation/weather_metrics.py
```

Expected output includes:
- `MAE_tavg`
- `RMSE_tavg`
- `y_test_shape`
- `yhat_shape`

## 7. Run Baseline Vs Hybrid Yield Evaluation

This is the main integration-and-evaluation command for comparing:
- baseline crop yield using observed weather(the actual weather from weather file)
- hybrid crop yield after replacing a selected 3-day observed `tavg` window with model-predicted `tavg`

See here!!( the output will be saved as below):

```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --year 2023 --outputs-dir outputs/yield_eval_2023
```

Expected terminal output (as pull the changes it will automatically replace my directory path to yours):

```bash
Forecast comparison saved to: /Users/johnghaimanyang/CSI4900/outputs/yield_eval_2023/forecast_vs_observed.csv
Yield comparison saved to: /Users/johnghaimanyang/CSI4900/outputs/yield_eval_2023/yield_comparison.json
Baseline grain: ...
Hybrid grain: ...
Delta: ...
Forecast MAE: ...
Forecast RMSE: ...
```

Files produced:
- `outputs/yield_eval_2023/forecast_vs_observed.csv`
- `outputs/yield_eval_2023/yield_comparison.json`

## 8. What The Yield Evaluation Outputs Mean

`forecast_vs_observed.csv` contains:
- `step`: forecast day 1, 2, or 3
- `observed_tavg`: actual average temperature from the weather file
- `predicted_tavg`: weather-model forecast
- `error`: `predicted_tavg - observed_tavg`
- `date`: calendar date of the forecasted day
- `yday`: day-of-year of the forecasted day

`yield_comparison.json` contains:
- `evaluation_year`: selected season used for the test
- `forecast_start_index`: zero-based row where replacement begins in that season
- `forecast_start_yday`: day-of-year where replacement begins
- `forecast_start_date`: date of the first replaced day
- `forecast_horizon`: number of forecasted days used
- `baseline_grain`: Zhao crop-model yield using observed weather
- `hybrid_grain`: Zhao crop-model yield after replacing the selected `tavg` window
- `delta`: `hybrid_grain - baseline_grain`
- `forecast_mae`: average absolute temperature error on that forecast window
- `forecast_rmse`: root mean squared temperature error on that forecast window

## 9. Change The Forecast Window

By default, yield evaluation starts the replacement window at the crop-model `start_day` value.

To test another day-of-year:

```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --year 2023 --forecast-yday 150 --outputs-dir outputs/yield_eval_yday150
```

You can also use a 0-based row index instead:

```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --year 2023 --forecast-start-index 149 --outputs-dir outputs/yield_eval_idx149
```

## 10. Run Multi-Year Evaluation And Plots

To evaluate the approved temperature-only hybrid workflow across all available years in the same weather file and generate summary plots:

```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --all-years --outputs-dir outputs/yield_eval_all_years
```

This produces:
- `outputs/yield_eval_all_years/yield_summary_all_years.csv`
- `outputs/yield_eval_all_years/yield_summary_all_years.json`
- `outputs/yield_eval_all_years/yield_by_year.png`
- `outputs/yield_eval_all_years/yield_delta_by_year.png`
- `outputs/yield_eval_all_years/forecast_error_and_yield_delta.png`

Optional: run only selected years:

```bash
python evaluation/yield_analysis.py cleaned_data/raw_12113_lat_45.3_lon_-75.8_2026-03-05_151732.csv --all-years --years 2021 2022 2023 --outputs-dir outputs/yield_eval_recent
```

## 11. Notes On The Keras Compatibility Fix

The repository already includes a compatibility patch in `integration/weather_adapter.py` for loading the saved `.keras` model under the current Keras version.

You do not need to manually downgrade Keras to run the pipeline.

## 12. Main Project Goal For This Part

The integration/evaluation goal is to:
- generate short-term weather forecasts from the CNN/LSTM model
- inject those forecasts into the Zhao crop model
- compare baseline crop yield vs hybrid crop yield
- quantify both weather forecast error and resulting yield impact

Current limitation:
- only `tavg` is forecasted by the ML model in this workflow
- the other crop weather inputs remain observed during the yield comparison

Scope decision:
- after discussion with the supervisors and model team, this temperature-only hybrid setup is the approved final project scope
- we are not extending this project to multi-target weather forecasting
