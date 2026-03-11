# -*- coding: utf-8 -*-
"""
Created on Tue Jul  4 17:18:06 2023
@author: tyeap
"""

import numpy as np

#Hydrolysis of Urea to Ammonium
def Urea2Ammonium (Urea, rate, FTSW):
    if FTSW > 0.1:
        Ammonium = Urea * rate
        return Ammonium

#Hydrolysis of Urea to Ammonium
def Ammonium2Nitrate (Ammonium, efficiency):
    Nitrate = Ammonium * efficiency
    return Nitrate