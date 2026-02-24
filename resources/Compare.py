# -*- coding: utf-8 -*-
"""
Created on Sun Jul 16 14:59:58 2023

@author: tyeap
"""
import numpy as np
import matplotlib.pyplot as plt


plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300

with open('MeasuredDailyN2O_2022.npy', 'rb') as f:
    MeasuredDailyN2O = np.load(f)

with open('SimulatedN2O_1.npy', 'rb') as f1:
    SimulatedDailyN2O = np.load(f1)
    
plt.plot(MeasuredDailyN2O, 'b', label="Measured Nitrous Oxide Emissions")
plt.plot(SimulatedDailyN2O[17:117]*2, 'r', label="Simulated Nitrous Oxide Emissions")
plt.xlabel('Time (d)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Daily Nitrous Oxide Emissions 2022')
plt.legend()
plt.show()

with open('SimulatedN2O_2.npy', 'rb') as f2:
    SimulatedDailyN2O_2 = np.load(f2)

with open('SimulatedN2O_3.npy', 'rb') as f3:
    SimulatedDailyN2O_3 = np.load(f3)
    
with open('SimulatedN2O_4.npy', 'rb') as f4:
    SimulatedDailyN2O_4 = np.load(f4)
    
plt.plot(SimulatedDailyN2O_2, 'b', label="Conventional Broadcast")
plt.plot(SimulatedDailyN2O_3, 'r', label="Conventional Strip-till")
plt.plot(SimulatedDailyN2O_4, 'g', label="Innovative Strip-till")
plt.xlabel('Time (d)')
plt.ylabel('Daily N2O Emission (g/m^2d)')
plt.title('Simulated Daily Nitrous Oxide Emissions')
plt.legend()
plt.show()