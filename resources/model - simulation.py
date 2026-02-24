# -*- coding: utf-8 -*-
"""
Created on Tue Oct  6 23:51:08 2020
Note: 
    In this implementation, Two equations are simpified. 
    1. FTSW, TVN are given a fixed value. 
    2. Cumulatvie Leaf nitrogen should be decreased after N translocation instead of unchanged. 
"""

import numpy as np
import matplotlib.pyplot as plt

from functions import *

plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300

weatherdata = select_weather_stations()
tempAve = weatherdata["tempAve"]
solarRad = weatherdata["solarRad"]
rainAve = weatherdata["rainAve"]
vpd = weatherdata["vpd"]
delt = weatherdata["delt"]

crop_id = select_corn_type()

#threshold temperature for soil microorganism to be active
tThreshold = 11

#FarmPractice = 3
farmpractice = int(input("Farming Practice: (Conventional Broadcast Cropping - 1, Conventional Strip Tilling - 2, Innovative Strip Tilling - 3): "))
if farmpractice == 1:
    print("Farming Practice: Conventional Broadcast Cropping")
elif farmpractice == 2:
    print("Farming Practice: Conventional Strip Tilling")
elif farmpractice == 3:
    print("Farming Practice: Innovative Strip Tilling")
else:
    print("Not a supported farming practice")
    exit()

startday = int(input("Start day: "))
initUrea =  int(input("Urea (kg/hectare): "))
fertilizerRatio = int(input("Initial Urea Ratio (%): "))
fertilizerDelay = int(input("Urea Delay (DoY): "))
#percentage loss due to water leaching (25%) 
#loss = int(input("Nitrogen Loss Due to Leaching (%): "))
loss = 0 
trace = 1

data, data1 = simulate_corn_crop_with_N2O_loss(trace, farmpractice, initUrea, loss, startday, fertilizerRatio, fertilizerDelay, tempAve, solarRad, rainAve, vpd, delt, crop_id)

lsIndex = data["lsIndex"]
lsEATU = data1["lsEATU"]
lsLN = data1["lsLN"]
lsA = data1["lsA"]
lsLAI = data1["lsLAI"]
lsFAS = data1["lsFAS"]
lsBM = data1["lsBM"]
lsHI = data1["lsHI"]
lsPHS = data1["lsPHS"]
lsPLA = data1["lsPLA"]

plt.figure(1)
fig, axs = plt.subplots(5,2)
plt.subplots_adjust(wspace=0.5, hspace=2)
axs[0,0].plot(lsEATU[:len(lsLN)], lsLN)
axs[0,0].set_title('Leaf number vs. ATU')
axs[0,1].plot(lsLN, lsA)
axs[0,1].set_title('Leaf number vs. individual leaf area')
axs[1,0].plot(lsIndex[-len(lsLAI):], lsLAI)
axs[1,0].set_title('index vs. Leaf area index')
axs[1,1].plot(lsEATU, lsFAS)
axs[1,1].set_title('ATU vs. FAS')
axs[2,0].plot(lsIndex[-len(lsBM):],lsBM)
axs[2,0].set_title('Index vs. Accumu. biomass')
axs[2,1].plot(lsIndex[-len(lsHI):], lsHI)
axs[2,1].set_title('index vs. Harvest index ')
axs[3,0].plot(lsIndex[-len(lsPHS):], lsPHS)
axs[3,0].set_title('index vs. PHS ')
axs[3,1].plot(lsLN,lsPLA)
axs[3,1].set_title('Leaf N vs. PLA ')
axs[4,0].plot(lsLAI, lsPHS)
axs[4,0].set_title('LAI vs. PHS ')
plt.show()


plt.figure(1)
plt.plot(data["lsIndex"], data["lsFTSW"])
plt.xlabel('Time (DoY)')
plt.ylabel('FTSW')
plt.title('Fractional Transpirable Soil Water')
plt.show()

"""
plt.figure(2)
plt.plot(data["lsIndex"], data["lsNUP"])
plt.xlabel('Time (DoY)')
plt.ylabel('nitrogen uptake (gN/m^2d)')
plt.title('Nitrogen uptake potential rate')
plt.show()

plt.figure(5)
plt.plot(data["lsIndex"], data["lsNU"])
plt.xlabel('Time (DoY)')
plt.ylabel('Nitrogen Update (gN/m^2d)')
plt.title('Nitrogen Uptake (gN/m^2d)')
plt.show()
"""

plt.figure(2)
plt.plot(data["lsIndex"], data["lsNUP"], 'b', label="Potential uptake")
plt.plot(data["lsIndex"], data["lsNU"], 'r', label="Actual uptake")
#plt.plot(data["lsIndex"], data1["lsNitrate_middle"], 'g', label="Nitrate Available")
plt.xlabel('Time (DoY)')
plt.ylabel('Nitrogen uptake (gN/m^2d)')
plt.title('Nitrogen uptake rate')
plt.legend()
plt.show()


plt.figure(3)
plt.plot(data["lsIndex"], data["lsGrain"])
plt.xlabel('Time (DoY)')
plt.ylabel('Grain yield (g/m^2)')
plt.title('Grain harvest')
plt.show()

"""
plt.plot(data["lsIndex"], data["lsN2O_middle"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('N2O Emission from Middle Strip')
plt.show()

plt.plot(data["lsIndex"], data["lsN2O_middle_nit"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (Nitrification g/m^2d)')
plt.title('N2O Emission due to Nitrication from Middle Strip')
plt.show()

plt.plot(data["lsIndex"], data["lsN2O_middle_den"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (Denitrification g/m^2d)')
plt.title('N2O Emission due to Denitrification from Middle Strip')
plt.show()
"""

plt.plot(data["lsIndex"], data["lsN2O_middle"], 'b', label="Total emissions" )
plt.plot(data["lsIndex"], data["lsN2O_middle_nit"], 'r', label="Emissions from nitrification")
plt.plot(data["lsIndex"], data["lsN2O_middle_den"], 'g', label="Emissions from denitrification")
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Daily N2O Emissions from middle strip')
plt.legend()
plt.show()

"""
plt.plot(data["lsIndex"], data["lsN2O_sides"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('N2O Emission (2 Side Strips)')
plt.show()

plt.plot(data["lsIndex"], data["lsN2O_sides_nit"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (Nitrification g/m^2d)')
plt.title('N2O Emission due to Nitrication from 2 Side Strips')
plt.show()

plt.plot(data["lsIndex"], data["lsN2O_sides_den"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (Denitrification g/m^2d)')
plt.title('N2O Emission due to Denitrification from 2 Side Strips')
plt.show()
"""

plt.plot(data["lsIndex"], data["lsN2O_sides"], 'b', label="Total emissions" )
plt.plot(data["lsIndex"], data["lsN2O_sides_nit"], 'r', label="Emissions from nitrification")
plt.plot(data["lsIndex"], data["lsN2O_sides_den"], 'g', label="Emissions from denitrification")
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Daily N2O Emissions from 2 side strips')
plt.legend()
plt.show()

plt.plot(data["lsIndex"], data["lsN2O"])
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Daily Total N2O Emissions')
plt.show()

plt.plot(data["lsIndex"], data["lsN2O"], 'b', label="Total" )
plt.plot(data["lsIndex"], data["lsN2O_middle"], 'r', label="Middle strip")
plt.plot(data["lsIndex"], data["lsN2O_sides"], 'g', label="Side strips")
plt.xlabel('Time (DoY)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Daily Total N2O Emissions')
plt.legend()
plt.show()

plt.plot(data["lsIndex"], data1["lsUrea_middle"])
plt.xlabel('Time (DoY)')
plt.ylabel('Urea (g/m^2d)')
plt.title('Urea (Middle Strip)')
plt.show()

plt.plot(data["lsIndex"], data1["lsAmmonium_middle"])
plt.xlabel('Time (DoY)')
plt.ylabel('Ammonium (g/m^2d)')
plt.title('Ammonium (Middle Strip)')
plt.show()

plt.plot(data["lsIndex"], data1["lsNitrate_middle"])
plt.xlabel('Time (DoY)')
plt.ylabel('Nitrate (g/m^2d)')
plt.title('Nitrate (Middle Strip)')
plt.show()

plt.plot(data["lsIndex"], data1["lsUrea_side"])
plt.xlabel('Time (DoY)')
plt.ylabel('Urea (g/m^2d)')
plt.title('Urea (Side Strip)')
plt.show()

plt.plot(data["lsIndex"], data1["lsAmmonium_side"])
plt.xlabel('Time (DoY)')
plt.ylabel('Ammonium (g/m^2d)')
plt.title('Ammonium (Side Strip)')
plt.show()

plt.plot(data["lsIndex"], data1["lsNitrate_side"])
plt.xlabel('Time  (DoY)')
plt.ylabel('Nitrate (g/m^2d)')
plt.title('Nitrate (Side Strip)')
plt.show()

print("Potential Nitrogen Uptake = ", sum(data["lsNUP"])*10, "kg/ha")
print("Grain harvest = ", data["lsGrain"][-1]*10, "kg/ha")
print("N2O gas emission: ", sum(data["lsN2O"])*10000/1000, "kg per hectre per season")

N2O = np.array(data["lsN2O"])
with open('SimulatedN2O.npy', 'wb') as f:
    np.save(f, N2O)
