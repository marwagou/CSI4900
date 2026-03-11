# -*- coding: utf-8 -*-
"""
Created on Thu Dec  2 16:55:16 2021

@author: Project
"""
import numpy as np
from initialize import *
from variables import *
from excelReader import accumuPla, calculateFTSW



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


def denitrification (FTSW, temperature):
    kden =  5 * FTSW * np.exp(0.07738*temperature - 6.593)
    return kden

#threshold temperature for soil microorganism to be active
tThreshold = 11

def simulate_corn_crop_with_N2O_loss(trace, FarmPractice, nitrogen, nLoss, startDay, fratio, fdelay, tAve, sRad, rAve, vpd, delt):    
    
    #global variables
    global lsIndex, lsNUP, lsNU, lsEATU, lsLNT, lsLN, lsA, lsPLA, lsFAS, lsLAI, lsE
    global lsPHS, lsHI, lsBM, lsGrain, lsGN, lsSN_middle, lsSN_sides, lssilkIndex
    global lsFTSW
    
    #Assume the max leaf number is 18.3
    leafMax = 18.3
    #Initiate the leaf number
    LN = 0
    #Assume the total number of initiated leaves is 5
    TLN = 5
    #Leaf number having the largest area
    LNM = 3.53+0.46*TLN
    #Assume that the largest leaf area is 750(cm^2) 
    AM = 750
    #Initiate the accumulated thermal units starting from crop planting
    ATU = 0
    #Accumulated thermal units after emergence
    emergATU = 0
    #Accumulated thermal units after silking
    silkATU = 0
    #Assume the plant population is 7 (plants/m^2)
    Popu = 7
    #Initiate the accumulated biomass
    BM = 0 
    #Initiate the silking state
    silk = False
    #Initiate the grain state
    grain = False 
    #Thermal units needed from silking to maturity
    finish = 1150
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
    PNU = 26.4
    #Fraction of transpirable soil water (FTSW) Assume FTSW is 0.5
    FTSW = 0.5
    #Amount of N availabe in the soil Assume SN is sufficient (above 1mgN/L)
    SN = 1.1 
    #Accumulated amount of leaf N
    LFN = 0
    #Accumulated amount of stem N
    STEMN = 0
    #60% accumulated N during vegetative development do to leaves, the rest go to stems.
    PROPLFN = 0.6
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
    #Initialize daily root growth rate in inch
    #normal is 0.29 inch
    #in the absence of fertilizer, I guess is 0.15 inch
    rootgrowthrate = 0.15 
    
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
    
    
    #Percentages of early fertilizer and delayed fertilizer
    earlyfertilizer = fratio
    delayfertilizer = 100 - earlyfertilizer
    
    NO3N_kg_per_hectre = nitrogen*(100-nLoss)/100.00
    #Amount of NO3-N in gram per square meter 
    NO3N = (NO3N_kg_per_hectre/10000)*1000
    
    #threshold temperature for soil microorganism to be active
    tThreshold = 11
    
    
    if FarmPractice == 1:
        if trace == 1: print("Farming Practice: Conventional Broadcast Cropping")
        #For the middle strip, soil nitrogen will be the NO3N added
        SN_middle = NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be two third of the NO3N added
        SN_sides = NO3N*earlyfertilizer/100.00
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = 100
    elif FarmPractice == 2:
        if trace == 1: print("Farming Practice: Conventional Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0.0
        #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
        #Assume that the percentage absortion efficiency is only 30%
        rootabsorption = 30
    elif FarmPractice == 3:
        if trace == 1: print("Farming Practice: Innovative Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0.0
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = 100
    
    NO3Ndelayed = NO3N*delayfertilizer/100.00 
    
    #Since dataframe is zero-index. Index starts from startDay - 1
    index = startDay - 1
    #Loop stop either the accumulated thermal unit after silking greater than the targetted number or run out of daily data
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
                print("ERROR in FarmTech")
                break
        
        #Thermal unit is in different value before and after silking 
        TU = tAve[index] - 8 if not silk else tAve[index]
        #Thermal unit cannot be negative 
        TU = 0 if TU < 0 else TU
        ATU += TU
        if trace == 1: lsIndex.append(index)
        #Daily N uptake potential rate(gN/m2d)
        NUP = TU * (PNU*5.24*(10**(-8))*(ATU**1.58)*np.exp(-(ATU/958)**2.58))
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
            print("ERROR in assigning farming practice")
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
            if trace == 1: lsFTSW.append(FTSW)
            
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
                    Grain = BM * HI
                if trace == 1: lsGrain.append(Grain)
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
        
        
        # Account for N2O Loss
        #Kden = denitrification(rAve[index-1], rAve[index-2], tAve[index])
        Kden = denitrification(FTSW, tAve[index])
        lsKden.append(Kden)
        NO3Nconsumerate = Kden

        #Account for lost to the emissions (N2O and N2) to the atmosphere from middle strip
        NO3Nconsumerate_middle = NO3Nconsumerate if tAve[index] > tThreshold else 0.0
        N2O_middle = NO3NtoN2O(SN_middle, NO3Nconsumerate_middle) 
        NO3Nconsumerate_middle = 0.0
        SN_middle = reduceSN(SN_middle, NO3Nconsumerate_middle + NU)
        
        if trace == 1: lsN2O_middle.append(N2O_middle)
        if trace == 1: lsSN_middle.append(SN_middle)
        
        # Account for lost to the emissions (N2O and N2) to the atmosphere from 2 side strips    
        # the rate is multiplied by 2 because there are two side strip
        NO3Nconsumerate_sides = NO3Nconsumerate * 2 if tAve[index] > tThreshold else 0.0
        N2O_sides = NO3NtoN2O(SN_sides, NO3Nconsumerate_sides)
        SN_sides = reduceSN(SN_sides, NO3Nconsumerate_sides)        
        lsN2O_sides.append(N2O_sides)
        if trace == 1: lsN2O_sides.append(N2O_sides)
        if trace == 1: lsSN_sides.append(SN_sides)
        
        # Total N2O emissions
        if trace == 1: lsN2O.append(N2O_middle+N2O_sides)        
                        
        index += 1
        if trace == 1: lssilkIndex.append(silkIndex)
           
    return Grain

def simulate_corn_crop(trace, FarmPractice, nitrogen, nLoss, startDay, fratio, fdelay, tAve, sRad, rAve, vpd, delt):    
    
    #global variables
    global lsIndex, lsNUP, lsNU, lsEATU, lsLNT, lsLN, lsA, lsPLA, lsFAS, lsLAI, lsE
    global lsPHS, lsHI, lsBM, lsGrain, lsGN, lsSN_middle, lsSN_sides, lssilkIndex
    global lsFTSW
    
    #Assume the max leaf number is 18.3
    leafMax = 18.3
    #Initiate the leaf number
    LN = 0
    #Assume the total number of initiated leaves is 5
    TLN = 5
    #Leaf number having the largest area
    LNM = 3.53+0.46*TLN
    #Assume that the largest leaf area is 750(cm^2) 
    AM = 750
    #Initiate the accumulated thermal units starting from crop planting
    ATU = 0
    #Accumulated thermal units after emergence
    emergATU = 0
    #Accumulated thermal units after silking
    silkATU = 0
    #Assume the plant population is 7 (plants/m^2)
    Popu = 7
    #Initiate the accumulated biomass
    BM = 0 
    #Initiate the silking state
    silk = False
    #Initiate the grain state
    grain = False 
    #Thermal units needed from silking to maturity
    finish = 1150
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
    PNU = 26.4
    #Fraction of transpirable soil water (FTSW) Assume FTSW is 0.5
    FTSW = 0.5
    #Amount of N availabe in the soil Assume SN is sufficient (above 1mgN/L)
    SN = 1.1 
    #Accumulated amount of leaf N
    LFN = 0
    #Accumulated amount of stem N
    STEMN = 0
    #60% accumulated N during vegetative development do to leaves, the rest go to stems.
    PROPLFN = 0.6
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
    #Initialize daily root growth rate in inch
    #normal is 0.29 inch
    #in the absence of fertilizer, I guess is 0.15 inch
    rootgrowthrate = 0.15 
    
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
    
    
    #Percentages of early fertilizer and delayed fertilizer
    earlyfertilizer = fratio
    delayfertilizer = 100 - earlyfertilizer
    
    #Note that 40% at the beginning and 60% later
    #This is the amount given by Morley Wallace
    NO3N_kg_per_hectre = nitrogen*(100-nLoss)/100.00
    #Amount of NO3-N in gram per square meter 
    NO3N = (NO3N_kg_per_hectre/10000)*1000
    
    if FarmPractice == 1:
        if trace == 1: print("Farming Practice: Conventional Broadcast Cropping")
        #For the middle strip, soil nitrogen will be the NO3N added
        SN_middle = NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be two third of the NO3N added
        SN_sides = NO3N*earlyfertilizer/100.00
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = 100
    elif FarmPractice == 2:
        if trace == 1: print("Farming Practice: Conventional Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0
        #Because the fertilizer is located in a groove, not all parts of the root is exposed to the fertilizer
        #Assume that the percentage absortion efficiency is only 30%
        rootabsorption = 30
    elif FarmPractice == 3:
        if trace == 1: print("Farming Practice: Innovative Strip Tilling")
        #For the middle strip, SN will be 3 times the dense
        SN_middle = 3*NO3N*earlyfertilizer/100.00
        #For the two side strips, soil nitrogen will be zero
        SN_sides = 0.0
        #Because the fertilizer is spread out, all parts of the root is exposed to the fertilizer
        rootabsorption = 100
    
    NO3Ndelayed = NO3N*delayfertilizer/100.00 
    
    #Since dataframe is zero-index. Index starts from startDay - 1
    index = startDay - 1
    #Loop stop either the accumulated thermal unit after silking greater than the targetted number or run out of daily data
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
                print("ERROR in FarmTech")
                break
        
        #Thermal unit is in different value before and after silking 
        TU = tAve[index] - 8 if not silk else tAve[index]
        #Thermal unit cannot be negative 
        TU = 0 if TU < 0 else TU
        ATU += TU
        if trace == 1: lsIndex.append(index)
        #Daily N uptake potential rate(gN/m2d)
        NUP = TU * (PNU*5.24*(10**(-8))*(ATU**1.58)*np.exp(-(ATU/958)**2.58))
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
            print("ERROR in assigning farming practice")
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
            if trace == 1: lsFTSW.append(FTSW)
            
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
                    Grain = BM * HI
                if trace == 1: lsGrain.append(Grain)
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
        SN_middle = reduceSN(SN_middle, 0 + NU)
        if trace == 1: lsSN_middle.append(SN_middle)
        SN_sides = reduceSN(SN_sides, 0)
        if trace == 1: lsSN_sides.append(SN_sides)
        #Increment the index for the next iteration.         
        index += 1
        if trace == 1: lssilkIndex.append(silkIndex)            
    return Grain

