import pandas as pd
import numpy as np
import json as js
import os

# 1. Setup
if not os.path.exists('cleaned_data/'):
    os.makedirs('cleaned_data/')

with open("data_list.json", "r") as f:
    original_data_path = js.load(f)

all_dfs = []

# 2. Load, Feature Engineering, and Cleaning
for path in original_data_path:
    old_path = os.path.join("resources", path)

    if not os.path.exists(old_path):
        print(f"Warning: file not found -> {old_path}")
        continue

    df = pd.read_csv(old_path, skiprows=6).copy()
    df.columns = ['year', 'yday', 'dayl', 'prcp', 'srad', 'swe', 'tmax', 'tmin', 'vp']

    # Physical Features
    df['tavg'] = (df['tmax'] + df['tmin']) / 2

    # Momentum Features
    df['tavg_lag1'] = df['tavg'].shift(1)
    df['tavg_lag2'] = df['tavg'].shift(2)
    df['tavg_diff'] = df['tavg'].diff()
    df['tavg_rolling_3d'] = df['tavg'].rolling(window=3).mean()
    df['tavg_rolling_7d'] = df['tavg'].rolling(window=7).mean()

    # Seasonality and Geography
    df['day_sin'] = np.sin(2 * np.pi * df['yday'] / 365.25)
    df['day_cos'] = np.cos(2 * np.pi * df['yday'] / 365.25)
    df['elevation'] = 103

    # Clean Logical Errors
    mask = df['tmax'] < df['tmin']
    df.loc[mask, 'tmax'] = df.loc[mask, 'tavg']
    df.loc[mask, 'tmin'] = df.loc[mask, 'tavg']

    # Recompute tavg after fixing logical errors
    df['tavg'] = (df['tmax'] + df['tmin']) / 2

    # Clean Outliers
    df.loc[(df['tmax'] > 55) | (df['tmax'] < -50), 'tmax'] = np.nan
    df.loc[df['srad'] < 0, 'srad'] = np.nan

    # Recompute tavg again in case tmax changed
    df['tavg'] = (df['tmax'] + df['tmin']) / 2

    # Fill NaNs created by shifts/diffs and outliers
    cols_to_fix = [
        'tmax', 'tmin', 'tavg', 'srad', 'vp', 'prcp', 'swe',
        'tavg_lag1', 'tavg_lag2', 'tavg_diff',
        'tavg_rolling_3d', 'tavg_rolling_7d'
    ]

    df[cols_to_fix] = (
        df[cols_to_fix]
        .interpolate(method='linear', limit_direction='both')
        .bfill()
        .fillna(0)
    )

    df['origin_file'] = path
    all_dfs.append(df)

# 3. Save cleaned files only
if not all_dfs:
    raise ValueError("No valid files were loaded. Check data_list.json and resources/ paths.")

combined_df = pd.concat(all_dfs, ignore_index=True)

for path in original_data_path:
    file_df = combined_df[combined_df['origin_file'] == path].drop(columns=['origin_file'])

    output_path = os.path.join('cleaned_data', path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    file_df.to_csv(output_path, index=False)

print(f"Cleaned {len(all_dfs)} files successfully.")
print("Saved cleaned files to cleaned_data/")
