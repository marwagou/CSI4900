import pandas as pd
import numpy as np
import json as js


original_data_path = js.load(open("data_list.json"))

for path in original_data_path:
    old_path = "resources/" + path
    df = pd.read_csv(old_path, skiprows=6)

    #formalize the date
    df['date'] = pd.to_datetime(df['year'].astype(int), format='%Y') + \
             pd.to_timedelta(df['yday'].astype(int) - 1, unit='D')
    df.columns = ['year', 'yday', 'dayl', 'prcp', 'srad', 'swe', 'tmax', 'tmin', 'vp', 'date']

    #check if the temperature data is logical, if not, fix it by taking the average of tmax and tmin
    mask = df['tmax'] < df['tmin']
    if mask.any():
        print(f"warning:  {mask.sum()} temp error was found in {path}, auto corrected.")
        avg_temp = (df['tmax'] + df['tmin']) / 2
        df.loc[mask, 'tmax'] = avg_temp
        df.loc[mask, 'tmin'] = avg_temp

    #check if the temperature is out of range
    df.loc[(df['tmax'] > 55) | (df['tmax'] < -50), 'tmax'] = np.nan
    df['tmax'] = df['tmax'].interpolate()

    #check for missing values in tmax and fill them by linear interpolation
    df['tmax'] = df['tmax'].interpolate(method='linear')

    #check for missing values in prcp and mark as 0 because there's high chance that it hasn't rain
    df['prcp'] = df['prcp'].fillna(0)

    df.to_csv('cleaned_data/' + path, index=False)



    # print(df.isnull().sum())
    print(df.head())

    