"""
from django.shortcuts import render
from django.shortcuts import get_object_or_404, render
from django.contrib.auth.models import User
from django.http import HttpResponse
from plotly.offline import plot
from plotly.graph_objs import Scatter
import os
"""
import numpy as np
import pandas as pd
import sys

from N2OEmissionEstimation import *



#from corncrop.models import CornModel

def simulate_corn_crop(trace, FarmPractice, nitrogen, nLoss, startDay, fratio, fdelay, tAve, sRad, rAve, vpd, delt, crop_id):    

    corndata = get_corn_type(crop_id)
    leafMax = corndata["leafMax"]
    Popu = corndata["Popu"]
    finish = corndata["finish"]
    PNU = corndata["PNU"]
    TLN = corndata["TLN"]
    AM = corndata["AM"]
    PROPLFN = corndata["PROPLFN"]
    rootgrowthrate = corndata["rootgrowthrate"]
    gf = corndata["gf"]
    
    #Leaf number having the largest area
    LNM = 3.53+0.46*TLN
    #Initiate the leaf number
    LN = 0
    ATU = 0
    #Accumulated thermal units after emergence
    emergATU = 0
    #Accumulated thermal units after silking
    silkATU = 0
    #Initiate the accumulated biomass
    BM = 0 
    #Initiate the silking state
    silk = False
    #Initiate the grain state
    grain = False 
    #Thermal units needed from silking to maturity

    #Initiate harvest index
    HI = 0
    #Initiate grain 
    Grain = 0
    #When silk index is greater than 3, grain starts growing 
    silkIndex = 0
    #Initiate plant lear area 
    PLA = 0
    #Define a helper dictionary key/value: Leaf number/individual leaf area
    dic = {}
    #the total potential N uptake (PNU) and had a value of 26.4 (g N^2)

    #Fraction of transpirable soil water (FTSW) Assume FTSW is 0.5
    FTSW = 0.5
    #Amount of N availabe in the soil Assume SN is sufficient (above 1mgN/L)
    SN = 1.1 
    #Accumulated amount of leaf N
    LFN = 0
    #Accumulated amount of stem N
    STEMN = 0
    #Initialize leaf area index
    LAI = 0 
    #Accumulated amount of grain N
    GRAINN = 0
    #Initialize grain N concentration
    GN = 0 
    #Initialize grain growht inhibit status is false
    GInhibit = False
    #Give a start value of LNT
    LNT = 0.55
    #Initialize daily N translocation
    DTVN = 0
    #Nitrogen Uptake
    NO3NUptake = 0.0
    #Root length
    rootlength = 0.0
    
    # Initialize of evaporation stage II
    DSII = 1
    # Initialize soil water in the top layer
    SW1 = 0
    # Initialize soil water in all layer
    SW = 0
    # Total transpirable soil water in top layer (Assume top layer: 150mm)
    TTSW = 0.13*150+4
    # Initialize fraction of transpirable soil water (Assume no water deflict in the beginning)
    FTSW = 0.5
    
    b = get_farm_practice_parameters(FarmPractice)
    
    #Percentages of early fertilizer and delayed fertilizer
    earlyfertilizer = fratio
    delayfertilizer = 100 - earlyfertilizer
    
    totalLoss = nLoss + b["fertilizerrunoff"]
    NO3N_kg_per_hectre = nitrogen*(100-totalLoss)/100.00
    #Amount of NO3-N in gram per square meter 
    NO3N = (NO3N_kg_per_hectre/10000)*1000
    
    if FarmPractice == 1:
        if trace == 1: print("Farming Practice: Conventional Broadcast Cropping")
        #For the middle strip, soil nitrogen will be the NO3N added
        SN_middle = NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be two third of the NO3N added
        SN_sides = NO3N*earlyfertilizer/100.00
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = b["rootabsorption"]
    elif FarmPractice == 2:
        if trace == 1: print("Farming Practice: Conventional Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0
        #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
        #Assume that the percentage absortion efficiency is only 30%
        rootabsorption = b["rootabsorption"]
    elif FarmPractice == 3:
        if trace == 1: print("Farming Practice: Innovative Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0.0
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = b["rootabsorption"]
    
    NO3Ndelayed = NO3N*delayfertilizer/100.00 
    
    #Since dataframe is zero-index. Index starts from startDay - 1
    index = startDay - 1
    #Loop stop either the accumulated thermal unit after silking greater than the targetted number or run out of daily data
    
    lsIndex = []
    lsFTSW = []
    lsGrainComplete = []
    lsNUP = []
    lsNU = []
    lsSN_middle = []
    lsSN_sides = []
    
    
    lsFAS = []
    lsLAI = []    
    lsEATU = []
    lsLN = []
    lsA = []
    lsFAS = []
    lsLAI = []
    lsPHS = []
    lsHI = []
    lsBM = []
    lsPLA = []
    lsLNT = []
    lsE = []
    lssilkIndex = []
    lsRain = []
    lsKden = []
    lsNMIN = []
    lsGN = []
    
    lsFTSW = []
    
    while silkATU <= finish and index < 300:
        if index >=  fdelay and index < fdelay+20:
            if FarmPractice == 1:
                SN_middle += NO3Ndelayed*0.05
                SN_sides += NO3Ndelayed*0.05
            elif FarmPractice == 2:
                SN_middle += 3*NO3Ndelayed*0.05
            elif FarmPractice == 3:
                SN_middle += 3*NO3Ndelayed*0.05
            else:
                #print("ERROR in FarmTech")
                break
        
        #Thermal unit is in different value before and after silking 
        TU = tAve[index] - 8 if not silk else tAve[index]
        #Thermal unit cannot be negative 
        TU = 0 if TU < 0 else TU
        ATU += TU
        if trace == 1: lsIndex.append(index)
        #Daily N uptake potential rate(gN/m2d)
        NUP = TU * (PNU*5.24*(10**(-8))*(ATU**1.58)*np.exp(-(ATU/958)**2.58))
        if trace == 1: lsNUP.append(NUP) 
        if FarmPractice == 1:
            #If no sufficient N in the soil, N uptake will be N available in the soil 
            NU = NUP*rootabsorption/100.00 if SN_middle > NUP else 0.001
        elif FarmPractice == 2:
            #if the root is not longer 6 inches, there is little fertilizer available
            if rootlength > 6:
                if SN_middle > NUP:
                    #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
                    #Assume that the absortion efficiency is only 35%
                    NU = NUP*rootabsorption/100.00
                else:
                    NU = 0.001
            else:
                NU = 0.001
        elif FarmPractice == 3:
            #If no sufficient N in the soil, N uptake will be N available in the soil 
            NU = NUP*rootabsorption/100.00 if SN_middle > NUP else 0.001
        else:
            #print("ERROR in assigning farming practice")
            break
        if trace == 1: lsNUP.append(NUP)
        #N uptake will be affected if water is not sufficient
        NU = NU/(1+9*np.exp(-15.3*FTSW))   
        #print(">>>", 1+9*np.exp(-15.3*FTSW))    
        NO3NUptake += NU
        if trace == 1: lsNU.append(NU)   
        #Crop emergence occured when accumulated thermal units greater than 87 
        if ATU > 87:        
            rootlength += rootgrowthrate        
            emergATU += TU
            if trace == 1: lsEATU.append(emergATU)
            #If number of leaves is less than the max leaf number. Parameters like leaf number, fully expanded area and plant leaf area will keep updating. 
            if LN < leafMax: 
                #Calculte the accumuluated leaf N 
                LFN += NU * PROPLFN
                #Calculte the accumuluated stem N 
                STEMN += NU * (1 - PROPLFN)
                #If LAI is zero, skip the calculation of N per unit leaf area (gN/m2)
                if LAI != 0: 
                    LNT = LFN/LAI *1000
                    if trace == 1: lsLNT.append(LNT)
                #Check if leaf nitrogen greater than the minimum value (0.55)
                inhibit = True if LNT < 0.55 else False            
                #Calculate the daily leaf number 
                LN = 2.5 * np.exp(ATU*0.00225)
                if trace == 1: lsLN.append(LN)
                A = AM * np.exp(-0.0344*((LN-LNM)**2)+0.000731*((LN-LNM)**3))
                #Append individual leaf area at each index step
                if trace == 1: lsA.append(A)
                #Everytime a new leaf emerges, add the individual leaf area into the plant leaf area. 
                dic, PLA = accumuPla(PLA, dic, LN, A, inhibit, FTSW)
                if trace == 1: lsPLA.append(PLA)
                #Mark the day that leaves stop growing        
                flagLeafDay = index
                #Mark the ATU that leaves stop growing
                flagLeafATU = ATU
                #Total amount of vegetative N available for translocation to seed 
                TVN = (LFN - 0.4) + (STEMN - 2.5)            
                #if number of leaf is greater or equal to 5
                if LN >= 5:
                    rootgrowthrate = 1            
            #Fraction of senesced leaf area depends on the accumulated thermal unit        
            FAS = 0.00161*np.exp(0.00328*emergATU)
            if trace == 1: lsFAS.append(FAS)
            #Green leaf area index     
            LAI = Popu * (PLA-PLA*FAS) 
            #Add a condition to determine the leaf area index so that it cannot be negative number
            LAI = LAI if LAI >0 else 0
            if trace == 1: lsLAI.append(LAI)
            #The radiation use efficiency (RUE) linearly depends on leaf nitrogen
            LNT = LNT if LNT > 0.55 else 0.55
            #In the reproductive development stage, N loss in leaves results in decreasing in RUE.
            E = 0.12 + 1.5*LNT if not grain else 0.12 + 1.5*(LNT-DTVN*0.6)
            #RUE is limited under 1.6 
            E = 1.6 if E > 1.6 else E
            if trace == 1: lsE.append(E)
            #Daily photoSynthesis depends on daily solar radiation    
            PHS = sRad[index]*E*(1-np.exp(-0.4*LAI))
            if trace == 1: lsPHS.append(PHS) 
            
            FTSW, DSII, SW1, SW = calculateFTSW(index, sRad, rAve, vpd, delt, SW, SW1, DSII, TTSW, LAI, FTSW, PHS)
            
            #Silking was found to occur 67 thermal units after flag leaf full expanded
            if ATU >= flagLeafATU+67:
                #Set the silk to be true, which will change thermal unit equation.        
                silk = True
                #silk accumulated thermal units starts incrementing since silking 
                silkATU += TU
                #increment silkIndex. 3 days after silking, grains start growing
                silkIndex += 1            
            #Grain growth was assumed to begin 3 days after silking
            if silkIndex > 3:
                #Set the grain to be true, which will affect leaf nitrogen in the next iteration.        
                grain = True
                #Harvest index will keep increasing linearly by 0.015 per day. The maximum harvest index is 0.5    
                if HI < 0.5:
                    HI += 0.015
                else:
                    HI = 0.5
                if trace == 1: lsHI.append(HI)
                #Check the status of the grain development 
                if not GInhibit: 
                    #Keep updating the accumulated biomass    
                    BM += PHS
                    if trace == 1: lsBM.append(BM)
                    #Keep updating the grain yield (g/m^2)            
                    Grain = BM * HI * gf
                if trace == 1: lsGrainComplete.append(Grain)
                #Daily N translocation
                DTVN = TVN*TU/1150
                #Calculate the accumulated grain N 
                GRAINN += NU + DTVN
                #Grain N concentration 
                GN = GRAINN/Grain
                #Grain growth will be inhibited if grain nitrogen less than the minimum value (11gN/kg). 
                #Grain N concentration will be reduced if grain nitrogen greater than the maximum value (15)
                if GN < 0.011:
                    GInhibit = True
                elif GN > 0.016:
                    GN = (GRAINN - (TVN/3)*TU/1150)/Grain
                else: 
                    GInhibit = False
                lsGN.append(GN)
            else:
                Grain = 0
                if trace == 1: lsGrainComplete.append(Grain)
        else:
            Grain = 0
            if trace == 1: lsGrainComplete.append(Grain)
            PHS=0
            FTSW, DSII, SW1, SW = calculateFTSW(index, sRad, rAve, vpd, delt, SW, SW1, DSII, TTSW, LAI, FTSW, PHS)   
        if trace == 1: lsFTSW.append(FTSW)        
        SN_middle = reduceSN(SN_middle, 0 + NU)
        if trace == 1: lsSN_middle.append(SN_middle)
        SN_sides = reduceSN(SN_sides, 0)
        if trace == 1: lsSN_sides.append(SN_sides)
        #Increment the index for the next iteration.         
        index += 1
        if trace == 1: lssilkIndex.append(silkIndex)
    data = {
            "Grain": Grain,
            "lsIndex": lsIndex,
            "lsFTSW": lsFTSW,
            "lsNUP": lsNUP,
            "lsNU": lsNU,
            "lsGrain": lsGrainComplete,
            "lsSN_middle": lsSN_middle,
            "lsSN_sides": lsSN_sides,
            }
    data1 = {
            "lsFAS": lsFAS,
            "lsLAI": lsLAI,
            "lsEATU": lsEATU,
            "lsLN": lsLN,
            "lsA": lsA,
            "lsPHS": lsPHS,
            "lsHI": lsHI,
            "lsBM": lsBM,
            "lsPLA": lsPLA,
            "lsLNT": lsLNT,
            "lsE": lsE,
            "lssilkIndex": lssilkIndex,
            "lsRain": lsRain,
            "lsKden": lsKden,
            "lsNMIN": lsNMIN,
            "lsGN": lsGN,
            }   
    return data, data1


def simulate_corn_crop_with_N2O_loss(trace, FarmPractice, InitUrea, nLoss, startDay, fratio, fdelay, tAve, sRad, rAve, vpd, delt, crop_id):    
       
    #nitrogen = 150
    
    corndata = get_corn_type(crop_id)
    leafMax = corndata["leafMax"]
    Popu = corndata["Popu"]
    finish = corndata["finish"]
    PNU = corndata["PNU"]
    TLN = corndata["TLN"]
    AM = corndata["AM"]
    PROPLFN = corndata["PROPLFN"]
    rootgrowthrate = corndata["rootgrowthrate"]
    gf = corndata["gf"]
    
    #Leaf number having the largest area
    LNM = 3.53+0.46*TLN
    #Initiate the leaf number
    LN = 0
    ATU = 0
    #Accumulated thermal units after emergence
    emergATU = 0
    #Accumulated thermal units after silking
    silkATU = 0
    #Initiate the accumulated biomass
    BM = 0 
    #Initiate the silking state
    silk = False
    #Initiate the grain state
    grain = False 
    #Thermal units needed from silking to maturity

    #Initiate harvest index
    HI = 0
    #Initiate grain 
    Grain = 0
    #When silk index is greater than 3, grain starts growing 
    silkIndex = 0
    #Initiate plant lear area 
    PLA = 0
    #Define a helper dictionary key/value: Leaf number/individual leaf area
    dic = {}
    #the total potential N uptake (PNU) and had a value of 26.4 (g N^2)

    #Fraction of transpirable soil water (FTSW) Assume FTSW is 0.5
    #FTSW = 0.5
    #Amount of N availabe in the soil Assume SN is sufficient (above 1mgN/L)
    SN = 1.1 
    #Accumulated amount of leaf N
    LFN = 0
    #Accumulated amount of stem N
    STEMN = 0
    #Initialize leaf area index
    LAI = 0 
    #Accumulated amount of grain N
    GRAINN = 0
    #Initialize grain N concentration
    GN = 0 
    #Initialize grain growht inhibit status is false
    GInhibit = False
    #Give a start value of LNT
    LNT = 0.55
    #Initialize daily N translocation
    DTVN = 0
    #Nitrogen Uptake
    NO3NUptake = 0.0
    #Root length
    rootlength = 0.0
    
    # Initialize of evaporation stage II
    DSII = 1
    # Initialize soil water in the top layer
    SW1 = 0
    # Initialize soil water in all layer
    SW = 0
    # Total transpirable soil water in top layer (Assume top layer: 150mm)
    TTSW = 0.13*150+4
    # Initialize fraction of transpirable soil water (Assume no water deflict in the beginning)
    FTSW = 0.5
    #FTSW = 0.0
    
    #Percentages of early fertilizer and delayed fertilizer
    earlyfertilizer = fratio
    delayfertilizer = 100 - earlyfertilizer
    
    #Note that 40% at the beginning and 60% later
    #This is the amount given by Morley Wallace
    #NO3N_kg_per_hectre = nitrogen*(100-nLoss)/100.00
    #Amount of NO3-N in gram per square meter 
    #NO3N = (NO3N_kg_per_hectre/10000)*1000
    
    urea = (InitUrea/10) * (fratio/100) # g/m^2
    polymer_coated_urea0 = (InitUrea/10) * ((100-fratio)/100)  #g/m^2
    
    b = get_farm_practice_parameters(FarmPractice)
    
    if FarmPractice == 1:
        if trace == 1: print("Farming Practice: Conventional Broadcast Cropping")
        
        #For the middle strip, soil nitrogen will be the NO3N added
        #SN_middle = NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be two third of the NO3N added
        #SN_sides = NO3N*earlyfertilizer/100.00
        #>>>>>> New
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = b["rootabsorption"]
        urea_middle = urea
        urea_side = urea
        #>>>>>> New
    elif FarmPractice == 2:
        if trace == 1: print("Farming Practice: Conventional Strip Tilling")
        
        #For the middle strip, SN will be 3 times the dense
        #SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        #SN_sides = 0
        #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
        #Assume that the percentage absortion efficiency is only 30%
        #>>>>>> New
        rootabsorption = b["rootabsorption"]
        urea_middle = 3 * urea
        urea_side = 0
        polymer_coated_urea0 = 3 * polymer_coated_urea0  #g/m^2
        #>>>>>> New
    elif FarmPractice == 3:
        if trace == 1: print("Farming Practice: Innovative Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        #SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        #SN_sides = 0.0
        #>>>>>> New
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = b["rootabsorption"]
        urea_middle = 3 * urea
        urea_side = 0
        polymer_coated_urea0 = 3 * polymer_coated_urea0  #g/m^2
        #>>>>>> New
    #NO3Ndelayed = NO3N*delayfertilizer/100.00 
    
    #Since dataframe is zero-index. Index starts from startDay - 1
    index = startDay - 1
    #Loop stop either the accumulated thermal unit after silking greater than the targetted number or run out of daily data
    
    #threshold temperature for soil microorganism to be active
    tThreshold = 11
    
    lsIndex = []
    lsFTSW = []
    lsSW1 = []
    lsSW = []
    lsGrainComplete = []
    lsNUP = []
    lsNU = []
    lsSN_middle = []
    lsSN_sides = []
    lsN2O = []
    lsN2O_middle = []
    lsN2O_middle_nit = []
    lsN2O_middle_den = []
    lsN2O_sides = []
    lsN2O_sides_nit = []
    lsN2O_sides_den = []
    
    lsFAS = []
    lsLAI = []    
    lsEATU = []
    lsLN = []
    lsA = []
    lsFAS = []
    lsLAI = []
    lsPHS = []
    lsHI = []
    lsBM = []
    lsPLA = []
    lsLNT = []
    lsE = []
    lssilkIndex = []
    lsRain = []
    lsKden = []
    lsNMIN = []
    lsGN = []
    
    lsFTSW = []
    lsN2OFz = []
    lsTmp = []
    

    lsurea_middle = []
    #lsurea_middle.append(urea_middle)
    lsurea_side = []
    #lsurea_side.append(urea_side)

    ammonium_middle = 0
    lsammonium_middle = []
    ammonium_side = 0
    lsammonium_side = []
    #lsammonium_middle.append(ammonium_middle)
    #lsammonium_side.append(ammonium_side)

    nitrate_middle = 0
    lsnitrate_middle = []
    nitrate_side = 0
    lsnitrate_side = []
    #lsnitrate_middle.append(nitrate_middle)
    #lsnitrate_side.append(nitrate_side)

    urea2ammoniumrate = 0.05
    urea2ammoniumrate1 = 0.6

    ammonium_consume_rate = 0.15
    #ammonium2nitraterate1 = 0.1
    #ammonium2nitraterate1 = 0.075
    #ammonium2nitraterate1 = 0.09
    ammonium2nitraterate1 = 0.13
    
    # Nitrification rate
    knit = 0.02
    
    while silkATU <= finish and index < 300:   
        #polymer coatepolymer_coatepolymer_coated_fertilizer_fertilizer fertilizer
        if index >= fdelay:
            if index == fdelay: polymer_coated_urea = polymer_coated_urea0
            polymer_coated_urea = polymer_coated_urea * (1 - urea2ammoniumrate1)
        else:
            polymer_coated_urea = 0
                   
        if FarmPractice == 1:
            urea_middle = urea_middle * (1-urea2ammoniumrate) + polymer_coated_urea
            ammonium_middle += urea_middle*urea2ammoniumrate - ammonium_middle*ammonium_consume_rate
            nitrate_middle += ammonium_middle*ammonium2nitraterate1
            urea_side = urea_side * (1-urea2ammoniumrate) + polymer_coated_urea
            ammonium_side += urea_side*urea2ammoniumrate - ammonium_side*ammonium_consume_rate
            nitrate_side += ammonium_side*ammonium2nitraterate1
        elif FarmPractice == 2:
            urea_middle = urea_middle * (1-urea2ammoniumrate) + polymer_coated_urea
            ammonium_middle += urea_middle*urea2ammoniumrate - ammonium_middle*ammonium_consume_rate
            nitrate_middle += ammonium_middle*ammonium2nitraterate1
        elif FarmPractice == 3:
            urea_middle = urea_middle * (1-urea2ammoniumrate) + polymer_coated_urea
            ammonium_middle += urea_middle*urea2ammoniumrate - ammonium_middle*ammonium_consume_rate
            nitrate_middle += ammonium_middle*ammonium2nitraterate1
        else:
            #print("ERROR in FarmTech")
            break
        
        if trace == 1: lsurea_middle.append(urea_middle)
        if trace == 1: lsurea_side.append(urea_side)
        if trace == 1: lsammonium_middle.append(ammonium_middle)
        if trace == 1: lsammonium_side.append(ammonium_side)
        if trace == 1: lsnitrate_middle.append(nitrate_middle)
        if trace == 1: lsnitrate_side.append(nitrate_side)

        
        #Daily Rain Fall
        lsRain.append(rAve[index])        
        #Thermal unit is in different value before and after silking 
        TU = tAve[index] - 8 if not silk else tAve[index]
        #Thermal unit cannot be negative 
        TU = 0 if TU < 0 else TU
        ATU += TU
        if trace == 1: lsIndex.append(index)
        #Daily N uptake potential rate(gN/m2d)
        NUP = TU * (PNU*5.24*(10**(-8))*(ATU**1.58)*np.exp(-(ATU/958)**2.58))
        #if trace == 1: lsNUP.append(NUP) 
        if FarmPractice == 1:
            #If no sufficient N in the soil, N uptake will be N available in the soil 
            #NU = NUP*rootabsorption/100.00 if SN_middle > NUP else 0.001
            NU = NUP*rootabsorption/100.00 if nitrate_middle > NUP else 0.001
        elif FarmPractice == 2:
            #if the root is not longer 6 inches, there is little fertilizer available
            if rootlength > 6:
                if nitrate_middle > NUP:
                    #if nitrate_middle > NUP:
                    #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
                    #Assume that the absortion efficiency is only 35%
                    NU = NUP*rootabsorption/100.00
                else:
                    NU = 0.001
            else:
                NU = 0.001
        elif FarmPractice == 3:
            #If no sufficient N in the soil, N uptake will be N available in the soil 
            #NU = NUP*rootabsorption/100.00 if SN_middle > NUP else 0.001
            NU = NUP*rootabsorption/100.00 if nitrate_middle > NUP else 0.001
        else:
            #print("ERROR in assigning farming practice")
            break
        if trace == 1: lsNUP.append(NUP)
        #N uptake will be affected if water is not sufficient
        NU = NU/(1+9*np.exp(-15.3*FTSW))   
        #print(">>>", 1+9*np.exp(-15.3*FTSW))    
        NO3NUptake += NU
        if trace == 1: lsNU.append(NU)   
        #Crop emergence occured when accumulated thermal units greater than 87 
        if ATU > 87:        
            rootlength += rootgrowthrate        
            emergATU += TU
            if trace == 1: lsEATU.append(emergATU)
            #If number of leaves is less than the max leaf number. Parameters like leaf number, fully expanded area and plant leaf area will keep updating. 
            if LN < leafMax: 
                #Calculte the accumuluated leaf N 
                LFN += NU * PROPLFN
                #Calculte the accumuluated stem N 
                STEMN += NU * (1 - PROPLFN)
                #If LAI is zero, skip the calculation of N per unit leaf area (gN/m2)
                if LAI != 0: 
                    LNT = LFN/LAI *1000
                    if trace == 1: lsLNT.append(LNT)
                #Check if leaf nitrogen greater than the minimum value (0.55)
                inhibit = True if LNT < 0.55 else False            
                #Calculate the daily leaf number 
                LN = 2.5 * np.exp(ATU*0.00225)
                if trace == 1: lsLN.append(LN)
                A = AM * np.exp(-0.0344*((LN-LNM)**2)+0.000731*((LN-LNM)**3))
                #Append individual leaf area at each index step
                if trace == 1: lsA.append(A)
                #Everytime a new leaf emerges, add the individual leaf area into the plant leaf area. 
                dic, PLA = accumuPla(PLA, dic, LN, A, inhibit, FTSW)
                if trace == 1: lsPLA.append(PLA)
                #Mark the day that leaves stop growing        
                flagLeafDay = index
                #Mark the ATU that leaves stop growing
                flagLeafATU = ATU
                #Total amount of vegetative N available for translocation to seed 
                TVN = (LFN - 0.4) + (STEMN - 2.5)            
                #if number of leaf is greater or equal to 5
                if LN >= 5:
                    rootgrowthrate = 1            
            #Fraction of senesced leaf area depends on the accumulated thermal unit        
            FAS = 0.00161*np.exp(0.00328*emergATU)
            if trace == 1: lsFAS.append(FAS)
            #Green leaf area index     
            LAI = Popu * (PLA-PLA*FAS) 
            #Add a condition to determine the leaf area index so that it cannot be negative number
            LAI = LAI if LAI >0 else 0
            if trace == 1: lsLAI.append(LAI)
            #The radiation use efficiency (RUE) linearly depends on leaf nitrogen
            LNT = LNT if LNT > 0.55 else 0.55
            #In the reproductive development stage, N loss in leaves results in decreasing in RUE.
            E = 0.12 + 1.5*LNT if not grain else 0.12 + 1.5*(LNT-DTVN*0.6)
            #RUE is limited under 1.6 
            E = 1.6 if E > 1.6 else E
            if trace == 1: lsE.append(E)
            #Daily photoSynthesis depends on daily solar radiation    
            PHS = sRad[index]*E*(1-np.exp(-0.4*LAI))
            if trace == 1: lsPHS.append(PHS) 
            
            FTSW, DSII, SW1, SW = calculateFTSW(index, sRad, rAve, vpd, delt, SW, SW1, DSII, TTSW, LAI, FTSW, PHS)
            
            #Silking was found to occur 67 thermal units after flag leaf full expanded
            if ATU >= flagLeafATU+67:
                #Set the silk to be true, which will change thermal unit equation.        
                silk = True
                #silk accumulated thermal units starts incrementing since silking 
                silkATU += TU
                #increment silkIndex. 3 days after silking, grains start growing
                silkIndex += 1            
            #Grain growth was assumed to begin 3 days after silking
            if silkIndex > 3:
                #Set the grain to be true, which will affect leaf nitrogen in the next iteration.        
                grain = True
                #Harvest index will keep increasing linearly by 0.015 per day. The maximum harvest index is 0.5    
                if HI < 0.5:
                    HI += 0.015
                else:
                    HI = 0.5
                if trace == 1: lsHI.append(HI)
                #Check the status of the grain development 
                if not GInhibit: 
                    #Keep updating the accumulated biomass    
                    BM += PHS
                    if trace == 1: lsBM.append(BM)
                    #Keep updating the grain yield (g/m^2)            
                    Grain = BM * HI * gf
                if trace == 1: lsGrainComplete.append(Grain)
                #Daily N translocation
                DTVN = TVN*TU/1150
                #Calculate the accumulated grain N 
                GRAINN += NU + DTVN
                #Grain N concentration 
                GN = GRAINN/Grain
                #Grain growth will be inhibited if grain nitrogen less than the minimum value (11gN/kg). 
                #Grain N concentration will be reduced if grain nitrogen greater than the maximum value (15)
                if GN < 0.011:
                    GInhibit = True
                elif GN > 0.016:
                    GN = (GRAINN - (TVN/3)*TU/1150)/Grain
                else: 
                    GInhibit = False
                #lsGN.append(GN)
            else:
                Grain = 0
                if trace == 1: lsGrainComplete.append(Grain)
        else:
            Grain = 0
            if trace == 1: lsGrainComplete.append(Grain)
            PHS=0
            FTSW, DSII, SW1, SW = calculateFTSW(index, sRad, rAve, vpd, delt, SW, SW1, DSII, TTSW, LAI, FTSW, PHS)   
        
        if trace == 1: lsFTSW.append(FTSW)
        if trace == 1: lsSW1.append(SW1)
        if trace == 1: lsSW.append(SW)

        
        # Account for N2O Loss
        #GN2O (Tsoil, wfp, DNH4, AvNO3, PClay, Rh, kden, BDsoil)
        #avNO3 is the NO3−content in the soil per unit area (g N m−2),
        #BDsoil = soil bulk density (g soil m−3)
        #N2OEmission = GN2O(tAve[index], rAve[index], 0, SN_middle, 20, 1, 0.0001, 5000)
        """
        N2OEmission_middle = GN2O(tAve[index], SW1, 0, SN_middle, 20, 2000, 1.5, 5000)
        lsTmp.append(fWp(rAve[index]))
        NO3Nconsumeratemiddle = N2OEmission_middle*69.0049/(0.2*44.013)
        NO3Nconsumerate_middle = 5 * NO3Nconsumeratemiddle
        N2O_middle = N2OEmission_middle
        SN_middle = reduceSN(SN_middle, NO3Nconsumerate_middle + NU)        
        if trace == 1: lsN2O_middle.append(N2O_middle)
        if trace == 1: lsSN_middle.append(SN_middle)
        """
        #Assuming the min and max of wfp is 00.3 and 0.7
        #The wfp variation is proportional to SW1 by assuming that SW1 max value is 30
        wfp = (0.9 - 0.1)*(SW1/30)
        
        #N2OEmission_middle = GN2O(tAve[index], wfp, ammonium_middle, nitrate_middle, 20, 2000, 1.5, 5000)
        PClay = 20     # percentage of clay
        Rh = 2000      # soil respiration rate
        kden = 1.5     # denitrification rate
        BDsoil = 5000  # soil bulk density
        
        N2OEmission_middle_nit, N2OEmission_middle_den, N2OEmission_middle = GN2Odetail(tAve[index], wfp, ammonium_middle, nitrate_middle, PClay, Rh, kden, BDsoil, knit)
        if FarmPractice == 1:
            N2O_middle = N2OEmission_middle
            N2O_middle_nit = N2OEmission_middle_nit
            N2O_middle_den = N2OEmission_middle_den
        elif FarmPractice == 2:
            N2O_middle = N2OEmission_middle/3
            N2O_middle_nit = N2OEmission_middle_nit/3
            N2O_middle_den = N2OEmission_middle_den/3
        elif FarmPractice == 3:
            N2O_middle = N2OEmission_middle/3
            N2O_middle_nit = N2OEmission_middle_nit/3
            N2O_middle_den = N2OEmission_middle_den/3
        else:
            #print("ERROR in FarmTech")
            break
               
        if trace == 1: lsN2O_middle.append(N2O_middle)
        if trace == 1: lsN2O_middle_nit.append(N2O_middle_nit)
        if trace == 1: lsN2O_middle_den.append(N2O_middle_den)
        NO3Nconsumeratemiddle = N2OEmission_middle*62.0049/44.013
        NO3Nconsumerate_middle = NO3Nconsumeratemiddle
        #nitrate_middle = reduceSN(nitrate_middle, 0 + NU)
        nitrate_middle = reduceSN(nitrate_middle, NO3Nconsumerate_middle + NU)
        
        
        # Account for lost to the emissions (N2O and N2) to the atmosphere from 2 side strips    
        # the rate is multiplied by 2 because there are two side strip
        """
        N2OEmission_sides = GN2O(tAve[index], SW1, 0, SN_sides, 20, 2000, 1.5, 5000)
        NO3Nconsumeratesides = N2OEmission_sides*69.0049/(0.2*44.013)
        NO3Nconsumerate_sides = 5 * NO3Nconsumeratesides
        N2O_sides = N2OEmission_sides*2
        SN_sides = reduceSN(SN_sides, NO3Nconsumerate_sides)                
        if trace == 1: lsN2O_sides.append(N2O_sides)
        if trace == 1: lsSN_sides.append(SN_sides)
        
        # Total N2O emissions
        if trace == 1: lsN2O.append(N2O_middle+N2O_sides)  
        """

        #N2OEmission_side = GN2O(tAve[index], wfp, ammonium_side, nitrate_side, 20, 2000, 1.5, 5000)
        N2OEmission_side_nit, N2OEmission_side_den, N2OEmission_side = GN2Odetail(tAve[index], wfp, ammonium_side, nitrate_side, PClay, Rh, kden, BDsoil, knit)
        if FarmPractice == 1:
            #there are two sides
            N2O_sides = N2OEmission_side*2
            N2O_sides_nit = N2OEmission_side_nit*2 #there are 2 sides
            N2O_sides_den = N2OEmission_side_den*2 #there are 2 sides
        elif FarmPractice == 2:
            N2O_sides = N2OEmission_side/3*2
            N2O_sides_nit = N2OEmission_side_nit/3
            N2O_sides_den = N2OEmission_side_den/3
        elif FarmPractice == 3:
            N2O_sides = N2OEmission_side/3*2
            N2O_sides_nit = N2OEmission_side_nit/3
            N2O_sides_den = N2OEmission_side_den/3
        else:
            #print("ERROR in FarmTech")
            break                      
        if trace == 1: lsN2O_sides.append(N2O_sides)
        if trace == 1: lsN2O_sides_nit.append(N2O_sides_nit)
        if trace == 1: lsN2O_sides_den.append(N2O_sides_den)
        
        NO3Nconsumerateside = N2OEmission_side*62.0049/44.013
        NO3Nconsumerate_side = NO3Nconsumerateside
        nitrate_side = reduceSN(nitrate_side, NO3Nconsumerate_side)
        
        # Total N2O emissions
        if trace == 1: lsN2O.append(N2O_middle+N2O_sides) 
        
        index += 1
        if trace == 1: lssilkIndex.append(silkIndex)
    
    data = {
            "Grain": Grain,
            "lsIndex": lsIndex,
            "lsFTSW": lsFTSW,
            "lsNUP": lsNUP,
            "lsNU": lsNU,
            "lsGrain": lsGrainComplete,
            "lsN2O": lsN2O,
            "lsN2O_middle": lsN2O_middle,
            "lsN2O_middle_nit": lsN2O_middle_nit,
            "lsN2O_middle_den": lsN2O_middle_den,
            "lsN2O_sides": lsN2O_sides,
            "lsN2O_sides_nit": lsN2O_sides_nit,
            "lsN2O_sides_den": lsN2O_sides_den,
            }
    
    data1 = {
            "lsFAS": lsFAS,
            "lsLAI": lsLAI,
            "lsEATU": lsEATU,
            "lsLN": lsLN,
            "lsA": lsA,
            "lsPHS": lsPHS,
            "lsHI": lsHI,
            "lsBM": lsBM,
            "lsPLA": lsPLA,
            "lsLNT": lsLNT,
            "lsE": lsE,
            "lssilkIndex": lssilkIndex,
            "lsRain": lsRain,
            "lsKden": lsKden,
            "lsNMIN": lsNMIN,
            "lsGN": lsGN,
            "lsSW":lsSW,
            "lsSW1":lsSW1,
            "lsTmp":lsTmp,
            "lsUrea_middle": lsurea_middle,
            "lsUrea_side": lsurea_side,
            "lsAmmonium_middle": lsammonium_middle,
            "lsAmmonium_side": lsammonium_side,
            "lsNitrate_middle": lsnitrate_middle,
            "lsNitrate_side": lsnitrate_side,
            }
     
    return data, data1


    
#This code accounts for N2O generation from the amount SN in the soil
#NO3- --> NO2- --> NO --> N2O --> N2 (nitrate --> nitrite --> nitric oxide --> nitrous oxide --> dinitrogen gas)
#molecular weight of NO3- is 69.0049 g/mol
#molecular weight of N2O is 44.013 g/mol
#molecular weight of N2 is 28.0134 g/mol
#nitrate --> 80% N2 + 20% N2O
"""
def NO3NtoN2O (SN, NO3Nrate):
    if SN > NO3Nrate:
        #Amount of NO3 consume in gram per square meter per day
        Nitrateconsumerate = NO3Nrate/0.22
        #Amount of N2O consume in gram per square meter per day
        N2O=Nitrateconsumerate*0.2*(44.013/69.0049)
    else:
        N2O = 0    
    return N2O
"""

#This function reduce the soil nitrogen (SN) by the daily amount of NO3N consumed
def reduceSN (SN, SNconsume):
    if SN > SNconsume:
        SNleft = SN - SNconsume
    else:
        SNleft = 0
    return SNleft

"""
def denitrification (FTSW, temperature):
    kden =  5 * FTSW/100 * np.exp(0.07738*temperature - 6.593)
    #kden =   FTSW * np.exp(0.3*temperature - 11.50)
    return kden
"""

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

"""
#Everytime a new leaf emerges, add the individual leaf area into the plant leaf area. 
def helper(dic, LN, A):
    if np.floor(LN) not in dic: 
        dic[np.floor(LN)] = A
    else: 
        A = 0
    return dic,A    
"""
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

#Load Canadian Weather Data
def loadCdnNormalWeather(f): 
    df = pd.read_csv(f)
    #Convert the solar radiation from watt to MJ    
    df['srad (MJ/m^2)'] = df['solar_radiation_v'].divide(1000)
    #Obtain the daily average temperature    
    df['tave (deg c)'] = (df['max_temperature_v'] + df['min_temperature_v']).divide(2)
    # Obtain vapor pressure deflict
    df['vpd'] = (df['max_temperature_v'].apply(vaporPres) - df['min_temperature_v'].apply(vaporPres)).multiply(0.75)
    # Obtain vapor pressure curve m
    df['delt'] = df['tave (deg c)'].apply(delt)
    df['precipitation']=df['precipitation_v']
    data = df[['min_temperature_v','max_temperature_v','tave (deg c)','precipitation','srad (MJ/m^2)', 'vpd', 'delt']]
    return data

#*************************************** This part is added for Python version **********************************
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
# Corn yield in 2021 at Area X.O at Ottawa South Normal
OTNormal = "weatherstats_ottawasouth_normal_daily - 2021.csv"

def select_weather_stations():    
    print("Select a weather station:")
    print("     Ottawa South (lat_45.3, long_-75.8, year 2021: 1")
    print("     Iowa (lat_42.1, long_-92.0, 1982): 2")
    print("     Ottawa South Normal: 3")
    locationnumber = int(input("Enter Weather Station Number: "))
    if locationnumber == 1:
        print("******************** Ottawa South ****************************")
        location = OT
    elif locationnumber == 2:
        print("******************** Iowa ****************************")
        location = IA
    elif locationnumber == 3:
        print("******************** Ottawa South Normal ****************************")
        location = OTNormal
    else:
        print("location not supported")
        sys.exit()
    if locationnumber != 3:
        Data = loadWeather(location)
        #Load weather data (tAve: daily average temperature (C)
        #sRad: solar radiation (MJ/m^2)
        tempAve = Data['tave (deg c)'];
        solarRad = Data['srad (MJ/m^2)']
        rainAve = Data['prcp (mm/day)']
        vpd = Data['vpd']
        delt = Data['delt']
    else:
        Data = loadCdnNormalWeather(location)
        tempAve = Data['tave (deg c)'];
        solarRad = Data['srad (MJ/m^2)']
        rainAve = Data['precipitation']
        vpd = Data['vpd']
        delt = Data['delt']
    weatherdata = {
        "tempAve": tempAve,
        "solarRad": solarRad,
        "rainAve": rainAve,
        "vpd": vpd,
        "delt": delt,
        }
    return weatherdata

def select_corn_type():
    print("Select a corn type:")
    print("     Sweet Corn: 1")
    print("     Peaches and cream: 2")
    corn_id = int(input("Choice: "))
    return corn_id


def get_corn_type(corn_id):    
    if corn_id == 1:
        #Assume the max leaf number is 18.3
        leafMax = 18.3
        #Assume the plant population is 7 (plants/m^2)
        Popu = 8
        finish = 1150
        PNU = 26.4
        #Assume the total number of initiated leaves is 5
        TLN = 5
        #Leaf number having the largest area
        LNM = 3.53+0.46*TLN
        #Assume that the largest leaf area is 750(cm^2) 
        AM = 750
        #60% accumulated N during vegetative development do to leaves, the rest go to stems.
        PROPLFN = 0.6
        #Initiate the accumulated thermal units starting from crop planting
        #Initialize daily root growth rate in inch
        #normal is 0.29 inch
        #in the absence of fertilizer, I guess is 0.15 inch
        rootgrowthrate = 0.15
        gf = 2
    elif corn_id == 2:
        #Assume the max leaf number is 18.3
        leafMax = 18.3
        #Assume the plant population is 7 (plants/m^2)
        Popu = 7
        finish = 1150
        PNU = 26.4
        #Assume the total number of initiated leaves is 5
        TLN = 5
        #Assume that the largest leaf area is 750(cm^2) 
        AM = 750
        #60% accumulated N during vegetative development do to leaves, the rest go to stems.
        PROPLFN = 0.6
        #Initiate the accumulated thermal units starting from crop planting
        #Initialize daily root growth rate in inch
        #normal is 0.29 inch
        #in the absence of fertilizer, I guess is 0.15 inch
        rootgrowthrate = 0.15
        gf = 2
    else:
        print("corn type not supported")
        sys.exit()
    corndata = {
        "leafMax": leafMax,
        "Popu": Popu,
        "finish": finish,
        "PNU": PNU,
        "TLN": TLN,
        "AM": AM,
        "PROPLFN": PROPLFN,
        "rootgrowthrate": rootgrowthrate,
        "gf": gf,
        }
    return corndata

def get_farm_practice_parameters(practice_id):    
    if practice_id == 1:
        rootabsorption = 100 #%
        fertilizerrunoff = 0 #%
    elif practice_id == 2:
        rootabsorption = 81 #% 
        fertilizerrunoff = 0 #%
    elif practice_id == 3:
        rootabsorption = 100 #%
        fertilizerrunoff = 0 #%
    else:
        print("farm practice not supported")
        sys.exit()
    
    farmpractice = {
        "rootabsorption": rootabsorption,
        "fertilizerrunoff": fertilizerrunoff,
        }
    return farmpractice