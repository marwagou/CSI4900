# -*- coding: utf-8 -*-
"""
Created on Tue Oct 13 12:17:44 2020

@author: zhaoyang xie
Load data from maize yield in the year of 1982
Note here: To avoid data variance among counties, select the median value as the 
actual value from each state. 
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

#Corn yield in 1982 at Ohio (Actual yield:787g/m^2)  
OH = "lat_40.0_lon_-83.5.csv"
#Corn yield in 1982 at Cororado (Actual yield:901g/m^2)  
CO = "lat_38.9_lon_-108.6.csv"
#Corn yield in 1982 at Illinois (Actual yield:722g/m^2)  
IL = "lat_39.7_lon_-90.0.csv"
#Corn yield in 1982 at Iowa (Actual yield:841.5g/m^2)  
IA = "lat_42.1_lon_-92.0.csv"
#Corn yield in 1982 at Kentucky (Actual yield:630g/m^2)   
KY = "lat_38.2_lon_-84.0.csv"
#Corn yield in 1982 at Okalhoma (Actual yield:412g/m^2)   
OK = "lat_36.8_lon_-94.8.csv"
#Corn yield in 1982 at Utah (Actual yield:691g/m^2)   
UT = "lat_38.7_lon_-111.7.csv"
#Corn yield in 1982 at Michigan (Actual yield:605/m^2)   
MI = "lat_46.6_lon_-85.5.csv"
#Corn yield in 1982 at Florida (Actual yield:385g/m^2)   
FL = "lat_29.8_lon_-82.5.csv"
# Corn yield in 2020 at Ottawa X.O. 
#OT = "lat_45.4_lon_-75.7_2020.csv"
# Corn yield in 2021 at Area X.O at Ottawa X.O.
OT = "lat_45.3_lon_-75.8_2021.csv"

# Calculate saturated vapor pressure
def vaporPres(t):
    # Convert celsius to kelvin
    k = t + 273
    return np.exp(20.386-5132/k)

# Calculate slope of the saturation vapor pressure curve m
def delt(t):
    # Convert celsius to kelvin
    k = t + 273
    return (5336/k**2)*np.exp(21.07-5336/k)

#Load data into subset
def loadWeather(f): 
    df = pd.read_csv(f, skiprows=[0,1,2,3,4,5,6])
    #Convert the solar radiation from watt to MJ    
    df['srad (MJ/m^2)'] = df['srad (W/m^2)'].multiply(86400/1000000)
    #Obtain the daily average temperature    
    df['tave (deg c)'] = (df['tmin (deg c)'] + df['tmax (deg c)']).divide(2)
    # Obtain vapor pressure deflict
    df['vpd'] = (df['tmax (deg c)'].apply(vaporPres) - df['tmin (deg c)'].apply(vaporPres)).multiply(0.75)
    # Obtain vapor pressure curve m
    df['delt'] = df['tave (deg c)'].apply(delt)
    data = df[['tmin (deg c)','tmax (deg c)','tave (deg c)','prcp (mm/day)','srad (W/m^2)','srad (MJ/m^2)', 'vpd', 'delt']]
    return data


def soilEvap(sr, delt, lai, vpd):
    # Calclute daily evaporation rate
    SEP = (sr*delt*np.exp(-0.5*lai)+0.68*0.4*vpd)/(0.68*delt)
    # SEP is limited between 1.5 and 5
    if SEP < 1.5:
        SEP = 1.5
    elif SEP > 5:
        SEP = 5
    return SEP


def soilTrans(phs, vpd, sw1):
    # Step 1: Directly from biomass accumulation
    TR = phs*vpd/(0.09*1000)
    # Step 2: Water loss from top layer
    TR = TR*(2/(1+np.exp(-14*sw1/19.5)) - 1)
    return TR


def calculateFTSW(index, sRad, rFall, vpd, delt, SW, SW1, DSII, TTSW, LAI, FTSW, PHS):
    #global SW, SW1, DSII, TTSW, LAI, FTSW, PHS
    # If rainfall and irrigation greater than 4mm, reset 2nd stage evaporation
    DSII = 1 if rFall[index] > 4 else DSII
    # Add railfall/irrigation into top layer
    SW1 += rFall[index]
    # Top layer water storage cannot above TTSW
    SW1 = TTSW if SW1 > TTSW else SW1
    # Add railfall/irrigation into total layer
    SW += rFall[index]
    SEP = soilEvap(sRad[index], delt[index], LAI, vpd[index])
    # Conditions that triggers evaporation stageII.
    if SW1 < 1 or FTSW < 0.5:
        DSII += 1
        SEP *= (np.sqrt(DSII)-np.sqrt(DSII-1))
    # Transpiration rate
    TR = soilTrans(PHS, vpd[index], SW1)
    TR1 = TR*(2/(1+np.exp(-14*SW1/19.5))-1)
    # Update soil water
    SW1 = SW1 - TR1 - SEP
    SW = SW - TR - SEP
    # Soil water cannot be negative
    SW1 = 0 if SW1 < 0 else SW1
    SW = 0 if SW < 0 else SW
    # Update fraction of transpirable soil water
    newFTSW = SW/135
    return(newFTSW, DSII, SW1, SW)


#Everytime a new leaf emerges, add the individual leaf area into the plant leaf area. 
def helper(dic, LN, A):
    if np.floor(LN) not in dic: 
        dic[np.floor(LN)] = A
    else: 
        A = 0
    return dic,A    

# define auxiliary functions

def laFTSW(ftsw):
    # Calculate the relationship between relative leaf area development and FTSW
    return 1/(1+270*np.exp(-32.2*ftsw))

def accumuPla(pla, dic, LN, A, inhibit, ftsw):
    # If the current leaf is growing and no new leaf emerge, replace the previous leaf area with the current leaf area.
    # Leaf area development will be inhibited if leaf nitrogen less than the minimum value (0.55gN/m2)
    A = A * laFTSW(ftsw)    
    if not inhibit:
        if np.floor(LN) in dic: 
            pla = pla - dic[np.floor(LN)] + A
        else: 
            pla = pla + A
        dic[np.floor(LN)] = A
    return dic,pla

#weatherData = loadWeather(IA)
location = OT
if location == OT:
    print("******************** Ottawa Area X.O ****************************")
elif location == IA:
    print("******************** Iowa ****************************")
weatherData = loadWeather(location)

