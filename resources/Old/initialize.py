# -*- coding: utf-8 -*-
"""
Created on Thu Nov  5 18:56:43 2020

@author: damien
"""
import numpy as np
from excelReader import weatherData
from variables import *

#Initialization 
'''
TLN: Total Number of leaves initiated
tMax: Daily max temp. (C)
AM: Area of largest leaf (cm2)
ATU: Accumulated thermal units
Popu: Population was used as number of plants per squared meter
SR: Solar Radiation 
E: Radiation use efficiency
BM: Biomass
TLN: 
'''

#Daily NO3N consumption rate by soil bacterial in g/m^2d
NO3Nconsumerate = 0.025  


# mineralization of N of top layer, g N /m^3 per day
NMIN1 = 0
# mineralization of N of second layer, g N /m^3 per day
NMIN2 = 0
# fraction of soil organic N available for mineralization
FM = 0.15
# soil organic N content of the top layer, g N/kg
NORG1 = 0.5
# soil organic N content of the second layer, g N/kg
NORG2 = 0.1
# soil water content coefficient, calculated based on the fraction of transpirable soil water FTSW using the eqn developed by Watts and Hanks 1978
RS = 1 #should be rechecked?
# temperature sensitivity coefficient, calculated from the exponential eqn for temp response used by Watts and Hanks 1978
KS = 1 #should be rechecked?
# soluble N content of the top layer, mg N /L H2O, initilize it
# the inhibition of mineralization as NCON approached the very high concentration of 200 mg N/L, so NCON max=200

# soluble N content of the first layer, mg N/L H2O, maximum = 200, initilize it
NCON1 = 3.5
# soluble N content of the second layer, mg N/L H2O, maximum = 200, initilize it
NCON2 = 1.0
# depth of the top layer = 25 cm or 0.25m
topdepth = 0.25
# depth of top soil layer was wet to 25 cm, second was set from 25 to 40 cm

def initList():
    global lsIndex, lsNUP, lsNU, lsEATU, lsLNT, lsLN, lsA, lsPLA, lsFAS, lsLAI, lsE
    global lsPHS, lsHI, lsBM, lsGrain, lsGN, lsSN_middle, lsSN_sides, lssilkIndex
    global lsN2O, lsN2O_middle, lsN2O_sides, lsKden, lsFTSW, lsNMIN, lsRain, lsNU

    #List of emergATU, LN, Area, FAS, LAI, PHS, HI
    lsEATU = []
    lsLN = []
    lsA = []
    lsFAS = []
    lsLAI = []
    lsPHS = []
    lsHI = []
    lsIndex = []
    lsBM = []
    lsPLA = []
    lsGrain = []
    lsNUP = []
    lsLNT = []
    lsE = []
    lssilkIndex = []

    lsNU = []
    lsSN_middle = []
    lsSN_sides = []
    lsN2O_middle = []
    lsN2O_sides = []
    lsN2O = []
    lsRain = []
    lsKden = []

    lsNMIN = []
    lsGN = []
    
    lsFTSW = []

#This code accounts for N2O generation from the amount SN in the soil
#NO3- --> NO2- --> NO --> N2O --> N2 (nitrate --> nitrite --> nitric oxide --> nitrous oxide --> dinitrogen gas)
#molecular weight of NO3- is 69.0049 g/mol
#molecular weight of N2O is 44.013 g/mol
#molecular weight of N2 is 28.0134 g/mol
#nitrate --> 80% N2 + 20% N2O
def NO3NtoN2O (SN, NO3Nrate):
    if SN > NO3Nrate:
        #Amount of NO3 consume in gram per square meter per day
        Nitrateconsumerate = NO3Nrate/0.22
        #Amount of N2O consume in gram per square meter per day
        N2O=Nitrateconsumerate*0.2*(44.013/69.0049)
    else:
        N2O = 0    
    return N2O


#This function reduce the soil nitrogen (SN) by the daily amount of NO3N consumed
def reduceSN (SN, SNconsume):
    if SN > SNconsume:
        SNleft = SN - SNconsume
    else:
        SNleft = 0
    return SNleft

def denitrification (rain_yesterday,rain_2days_before, temperature):
    if rain_yesterday > 5:
        kden1 = 6 * np.exp(0.07738*temperature - 6.593)
    else:
        kden1 = 0
    if rain_2days_before > 5:
        kden2 = 3 * np.exp(0.07738*temperature - 6.593)
    else:
        kden2 = 0
    return kden1+kden2
