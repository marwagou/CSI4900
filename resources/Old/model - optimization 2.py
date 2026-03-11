# -*- coding: utf-8 -*-
"""
Created on Tue Oct  6 23:51:08 2020
Note: 
    In this implementation, Two equations are simpified. 
    1. FTSW, TVN are given a fixed value. 
    2. Cumulatvie Leaf nitrogen should be decreased after N translocation instead of unchanged. 
"""
import numpy as np
#from excelReader import accumuPla, plot
from excelReader import accumuPla
from mpl_toolkits import mplot3d
import matplotlib.pyplot as plt
from initialize import *
from variables import *
from cropmodels import simulate_corn_crop, simulate_corn_crop_with_N2O_loss


#Load weather data (tAve: daily average temperature (C)
#sRad: solar radiation (MJ/m^2)
tempAve = weatherData['tave (deg c)'];
solarRad = weatherData['srad (MJ/m^2)']
rainAve = weatherData['prcp (mm/day)']
vpd = weatherData['vpd']
delt = weatherData['delt']

#threshold temperature for soil microorganism to be active
tThreshold = 11

#FarmPractice = 3
FarmPractice = int(input("Farming Practice: (Conventional Broadcast Cropping - 1, Conventional Strip Tilling - 2, Innovative Strip Tilling - 3): "))

if FarmPractice == 1:
    print("Farming Practice: Conventional Broadcast Cropping")
elif FarmPractice == 2:
    print("Farming Practice: Conventional Strip Tilling")
elif FarmPractice == 3:
    print("Farming Practice: Innovative Strip Tilling")
else:
    print("Not a supported farming practice")
    exit()

#initNitrogen = 91 #kg/ha
initNitrogen = int(input("Nitrogen (kg/ha): "))
# Only around half of the conventional N fertilizers applied are utilized by the plants, while the
#rest is lost to the environment, with around 3, 20, and 25% of N lost through accumulation in the
#soil, leaching to aquatic systems, and emissions to the atmosphere, respectively
loss = 25 #percentage loss due to nitrate leaching only
startday = 120
#fertilizerRatio = 40
lsY = []
lsX1 = []
lsX2 = []
maxgrain = 0
trace = 0
for fertilizerRatio in range(5, 20, 1):
    print("Fertilizer ratio:", fertilizerRatio, "/", (100 - fertilizerRatio))
    for fertilizerDelay in range(170,210,1):
        grain = simulate_corn_crop_with_N2O_loss(trace, FarmPractice, initNitrogen, loss, startday, fertilizerRatio, fertilizerDelay, tempAve, solarRad, rainAve, vpd, delt)
        #grain = simulate_corn_crop(trace, FarmPractice, initNitrogen, loss, startday, fertilizerRatio, fertilizerDelay, tempAve, solarRad, rainAve, vpd, delt)      
        if grain > maxgrain:
            bestfratio = fertilizerRatio
            bestfdelay = fertilizerDelay
            maxgrain = grain
        lsY.append(grain)
        lsX1.append(fertilizerRatio)
        lsX2.append(fertilizerDelay)
        
print("Best Fertilizer Ratio", bestfratio, "/ ", (100 - bestfratio))
print("Best Fertilizer Delay =", bestfdelay, "DoY")
print("Best grain harvest = ", maxgrain, " g/m^2")


#3-D Plot
fig = plt.figure()
ax = plt.axes(projection='3d')
ax.plot_trisurf(lsX1, lsX2, lsY, cmap='viridis', edgecolor='none')
ax.set_xlabel('Fertilizer Ratio')
ax.set_ylabel('Fertilizer Delay')
ax.set_zlabel('Grain Yield')


fertilizerRatio = bestfratio
fertilizerDelay = bestfdelay
initList()
trace = 1
grain = simulate_corn_crop_with_N2O_loss(trace, FarmPractice, initNitrogen, loss, startday, fertilizerRatio, fertilizerDelay, tempAve, solarRad, rainAve, vpd, delt)
#grain = simulate_corn_crop(trace, FarmPractice, initNitrogen, loss, startday, fertilizerRatio, fertilizerDelay, tempAve, solarRad, rainAve, vpd, delt)      
print("Here is the response of the corn crop with best fertilizer delay")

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



plt.figure(2)
plt.plot(lsIndex[-len(lsGrain):], lsGrain)
plt.xlabel('time (day)')
plt.ylabel('Grain yield (g/m^2)')
plt.title('Grain harvest starting from silk')
plt.show()

plt.figure(3)
plt.plot(lsFAS, lsLAI)
plt.xlabel('Leaf Area Index')
plt.ylabel('Daily biomass')
plt.title('Relationship between photosynthesis and LAI')
plt.show()

plt.figure(4)
plt.plot(lsIndex, lsNUP)
plt.xlabel('time (day)')
plt.ylabel('nitrogen uptake (gN/m^2d)')
plt.title('Nitrogen uptake potential rate')
plt.show()

plt.plot(lsIndex, lsSN_middle)
plt.xlabel('time (doy)')
plt.ylabel('nitrogen (gN/m^2d)')
plt.title('Soil Nitrogen (middle strip)')
plt.show()

plt.plot(lsIndex, lsSN_sides)
plt.xlabel('time (doy)')
plt.ylabel('nitrogen (gN/m^2d)')
plt.title('Soil Nitrogen (side strips)')
plt.show()

plt.plot(lsIndex, lsNU)
plt.xlabel('time (doy)')
plt.ylabel('Nitrogen Update (gN/m^2d)')
plt.title('Nitrogen Uptake (gN/m^2d)')
plt.show()

plt.plot(lsFTSW)
plt.xlabel('time')
plt.ylabel('FTSW')
plt.title('Fractional Transpirable Soil Water')
plt.show()

plt.plot(lsIndex, lsN2O)
plt.xlabel('time')
plt.ylabel('Daily N2O Emission (kg/hectre)')
plt.title('N2O Emission')
plt.show()

print("N2O gas emission: ", sum(lsN2O)*10000/1000, "kg per hectre per season")
