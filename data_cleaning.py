import pandas as pd
import numpy as np
import json as js
import os
from sklearn.preprocessing import MinMaxScaler

# Ensure output directory exists
if not os.path.exists('cleaned_data/'):
    os.makedirs('cleaned_data/')

# Initialize the Scaler
scaler = MinMaxScaler()
    
original_data_path = js.load(open("data_list.json"))

for path in original_data_path:
    old_path = "resources/" + path
    df = pd.read_csv(old_path, skiprows=6)

    # 1. Formalize the date
    df['date'] = pd.to_datetime(df['year'].astype(int), format='%Y') + \
                 pd.to_timedelta(df['yday'].astype(int) - 1, unit='D')
    df.columns = ['year', 'yday', 'dayl', 'prcp', 'srad', 'swe', 'tmax', 'tmin', 'vp', 'date']

    # 2. Check if the temperature data is logical (Tmax < Tmin)
    mask = df['tmax'] < df['tmin']
    if mask.any():
        print(f"warning: {mask.sum()} temp error was found in {path}, auto corrected.")
        avg_temp = (df['tmax'] + df['tmin']) / 2
        df.loc[mask, 'tmax'] = avg_temp
        df.loc[mask, 'tmin'] = avg_temp

    # 3. Handle outliers and missing values
    df.loc[(df['tmax'] > 55) | (df['tmax'] < -50), 'tmax'] = np.nan
    df.loc[df['srad'] < 0, 'srad'] = np.nan 
    
    # Check for missing values in prcp and mark as 0 
    df['prcp'] = df['prcp'].fillna(0)

    # Interpolate ALL numeric columns to ensure no NaNs for the LSTM
    cols_to_fix = ['tmax', 'tmin', 'srad', 'vp', 'prcp']
    df[cols_to_fix] = df[cols_to_fix].interpolate(method='linear').fillna(0)

    df.to_csv('cleaned_data/raw_' + path, index=False)


    # 4. Feature Scaling
    # This must be the final step so the checks above work on raw numbers
    df[cols_to_fix] = scaler.fit_transform(df[cols_to_fix])

    df.to_csv('cleaned_data/scaled_' + path, index=False)

    print(f"Cleaned and Scaled: {path}")
    print(df.head())
