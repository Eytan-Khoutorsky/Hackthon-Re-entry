
import numpy as np

def temp(r): 
    r /= 1000 #converts meter to km

    if r < 11:
        return 288.15 - 6.5 * r
    elif r < 20:
        return 216.65
    elif r < 32:
        return 196.65 + r
    elif r < 47:
        return 139.05 + 2.8 * r
    elif r < 51:
        return 270.65
    elif r < 71:
        return 413.45-2.8*r
    elif r < 86:
        return 356.65-2*r
    elif r<91:
        return 186.8673
    elif r<110:
        return 263.1905 - 76.3232 *(1 - ((r - 91) / (-19.9429))**2)**(1/2)
    elif r<120:
        return 240+12*(r-110)
    elif r<=1000:
        return 1000 - 640 * np.exp(-0.01875 * (r - 120) * (6356.766 + 120) / (6356.766 + r))
    else: return 999

def dens(r):#density in kg/m3, all the formulas use km
    R=287.053 #Specific gas constant(J/kg-K)
    temperature = temp(r)
    r /= 1000 #converts meter to km


    if r < 11:
        return 101325.0 * (288.15 / (288.15 - 6.5 * r))** (34.1632 / -6.5)/(R*temperature)
    elif r<20:
        return 22632.06 * np.exp(-34.1632 * (r - 11) / 216.65) / (R*temperature)
    elif r<32:
        return 5474.889 * (216.65 / (216.65 + (r - 20)))** (34.1632) / (R*temperature)
    elif r< 47:
        return 868.0187 * (228.65 / (228.65 + 2.8 * (r - 32)))**(34.1632 / 2.8) / (R*temperature)
    elif r<51:
        return 110.9063 * np.exp(-34.1632 * (r - 47) / 270.65) /(R*temperature)
    elif r<71:
        return 66.93887 * (270.65 / (270.65 - 2.8 * (r - 51))) ** (34.1632 / -2.8)  /(R*temperature)
    elif r<86:
        return 3.956420 * (214.65 / (214.65 - 2 * (r - 71))) **(34.1632 /( -2)) / (R*temperature)
    elif r<120:
        return  np.exp( 0.000000075691*r**5 -  0.0000376113*r**4 + 0.0074765*r**3 - 0.743012*r**2 +36.7290*r - 729.346)
    elif r<150:
        return np.exp((r**4)*3.661771*10**-7 - (r**3)*2.154344*10**-4 +(r**2)*0.04809214-r*4.884744+172.3597)
    elif r<200:
        return np.exp((1.906032 * (10**-8) *( r**4) - 1.527799 * (10**-5) * (r**3) + 0.004724294 *( r**2 )- 0.6992340 * r + 20.50921))
    elif r<300:
        return np.exp((1.199282 * 10**-9) * r**4 + (-1.451051 * 10**-6) * r**3 + (6.910474 * 10**-4) * r**2 + (-0.1736220) * r + (-5.321644))
    elif r<500:
        return np.exp((1.140564 * 10**-10) * r**4 + (-2.130756 * 10**-7) * r**3 + (1.570762 * 10**-4) * r**2 + (-0.07029296) * r + (-12.89844))
    elif r<750:
        return np.exp((8.105631 * 10**-12) * r**4 + (-2.358417 * 10**-9) * r**3 + (-2.635110 * 10**-6) * r**2 + (-0.01562608) * r + (-20.02246))
    elif r<=1000:
        return np.exp((-3.701195 * 10**-12) * r**4 + (-8.608611 * 10**-9) * r**3 + (5.118829 * 10**-5) * r**2 + (-0.06600998) * r + (-6.137674))
    else: return 0


