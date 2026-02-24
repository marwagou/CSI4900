# -*- coding: utf-8 -*-
"""
Created on Thu Jul  6 10:34:32 2023

@author: tyeap
"""

import matplotlib.pyplot as plt

urea = 22.5 #g/m^2
urealst = []
urealst.append(urea)

ammonium = 0
ammoniumlst = []
ammoniumlst.append(ammonium)

nitrate = 0
nitratelst = []
nitratelst.append(nitrate)

polymer_coated_urea0 = 25.0 #g/m^2

urea2ammoniumrate = 0.1
urea2ammoniumrate1 = 0.6

ammonium_consume_rate = 0.1
ammonium2nitraterate1 = 0.1

for i in range(1,160):
    #polymer coatepolymer_coatepolymer_coated_fertilizer_fertilizer fertilizer
    if i >= 60:
        if i == 60: polymer_coated_urea = polymer_coated_urea0
        polymer_coated_urea = polymer_coated_urea * (1 - urea2ammoniumrate1)
    else:
        polymer_coated_urea = 0
    
    urea = urea * (1-urea2ammoniumrate) + polymer_coated_urea
    ammonium += urea*urea2ammoniumrate - ammonium*ammonium_consume_rate
    if nitrate > 0:
        nitrate += ammonium*ammonium2nitraterate1  - 0.1
    else:
        nitrate += ammonium*ammonium2nitraterate1  - 0.01
    urealst.append(urea)
    ammoniumlst.append(ammonium)
    nitratelst.append(nitrate)

plt.plot(urealst)    
plt.plot(ammoniumlst)
plt.plot(nitratelst)  
    