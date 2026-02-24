# -*- coding: utf-8 -*-
"""
Created on Wed Mar 16 09:43:41 2022

@author: Project
"""
import numpy as np

# Scaled factor of soil temperature
def fTsoil (Tsoil):
    tmp = 1/(1+np.exp(0.08*Tsoil - 0.64))
    return(tmp)

#  The soil temperature’s effect on nitrification (unitless)
def fTNsoil (Tsoil):
    tmp = -3.432+0.168*Tsoil*(1.0-0.5*Tsoil/36.9)
    tmp1 = 7.24*np.exp(tmp)
    return(tmp1)

# Soil moisture effect
def g(wfp):
    tmp = (-12.904*wfp**4)+(17.651*wfp**3)+(5.5368*wfp**2)+(0.9975*wfp)-0.0243
    return(tmp)

# Effect of water-filled porosity
def f(wfp):
    tmp = (wfp-0.815)/0.0896
    tmp1 = 0.0116 + 1.36/(1+np.exp(-1 * tmp))
    return(tmp1)

# the effect of nitrate concentration
def fDNO3 (DNO3):
    tmp = 1.17*(DNO3/(32.7+DNO3))
    return(tmp)

#  the potential rate of denitrification
def NPotDen (PClay, Rh, kden):
    # Pclay is the percentage of clay content in soil
    #  Rh is the soil respiration rate
    tmp = (0.151+0.015*PClay)*Rh*kden
    return(tmp)

# nitrification rate      
def Nnit (Tsoil, wfp, DNH4, knit):
    tmp = knit * fTNsoil(Tsoil) * g(wfp) * DNH4
    return(tmp)

# denitrification rate
def Nden (Tsoil, wfp, AvNO3, PClay, Rh, kden, BDsoil):
    # avNO3 is the nitrate content in the soil per unit area
    # BDsoil is the soil bulk density
    DNO3 = AvNO3/BDsoil
    tmp = NPotDen(PClay, Rh, kden)*fTNsoil(Tsoil)*f(wfp)*fDNO3(DNO3)
    return(tmp)


def GN2O (Tsoil, wfp, DNH4, AvNO3, PClay, Rh, kden, BDsoil, knit):
    N1 = Nnit(Tsoil, wfp, DNH4, knit)
    N2 = Nden(Tsoil, wfp, AvNO3, PClay, Rh, kden, BDsoil)
    totalN2O = (N1+N2)*fTsoil(Tsoil)*(1-f(wfp))
    return(totalN2O)

def GN2Odetail (Tsoil, wfp, DNH4, AvNO3, PClay, Rh, kden, BDsoil, knit):
    N1 = Nnit(Tsoil, wfp, DNH4, knit)
    N2 = Nden(Tsoil, wfp, AvNO3, PClay, Rh, kden, BDsoil)
    totalN2Onit = N1*fTsoil(Tsoil)*(1-f(wfp))
    totalN2Oden = N2*fTsoil(Tsoil)*(1-f(wfp))
    totalN2O = totalN2Onit + totalN2Oden
    return(totalN2Onit, totalN2Oden, totalN2O)