import numpy as np
from den_tem import dens, temp
from scipy.interpolate import LinearNDInterpolator
import pandas as pd


r_earth = 6378000#radius earth, m
omega_earth = 7.29*10**(-5)

m_orion = 10000#kg
me=5.972*10**(24)#mass earth, kg
G = 6.6743*10**(-11)#gravitational constant
A_orion = 19.6 #m^2, area


s_dep = 0.5#drogue chute deployment time(s)
m_dep = 10#main chute deployment time(s)
cd_drogue = 0.55
cd_main=1.5
fullA_main= 1500 #full main chute area(m^2) for all 3
fullA_drogue = 45 #full drogue chute area(m^2) for both

drogue_deptime = None #to keep track of when deployed 
main_deptime = None 
last_orientation = 1 #for clockwiseness of the craft

pre_drogue_deptime = None
pre_main_deptime = None 
pre_last_orientation = 1 #for clockwiseness of the craft

max_time = 432000# seconds, for a total of 5 days


lines_high = pd.read_csv('orion_09above.csv')
lines_alt = pd.read_csv('orion_alt.csv')

# read csv for orion under altitude
lis_highmach = lines_high['mach'].values
lis_high_cd = lines_high['Cd'].values
lis_high_cl = lines_high['Cl'].values
lis_high_angle = lines_high['alpha'].values

lis_alt_angle = lines_alt['alpha'].values
lis_alt_altitude = lines_alt['altitude(m)'].values
lis_alt_cl = lines_alt['Cl'].values
lis_alt_cd = lines_alt['Cd'].values

points_high = np.column_stack((lis_highmach,lis_high_angle))
cd_finder_high = LinearNDInterpolator(points_high,lis_high_cd)
cl_finder_high = LinearNDInterpolator(points_high,lis_high_cl)

points_alt = np.column_stack((lis_alt_altitude,lis_alt_angle))
cd_finder_alt = LinearNDInterpolator(points_alt,lis_alt_cd)
cl_finder_alt = LinearNDInterpolator(points_alt,lis_alt_cl)


def dlcoefficients(r,angle,den, v):# drag and lift coefficients
    R = 287.053 #Specific gas constant(J/kg-K)
    gamma = 1.4 #Specific heat ratio for air
    r= r/100000
    if angle > 180:#flips lift above 180 degrees
        lookup_angle = (360 - angle)/100  
        lift_multiplier = -1        
    else:
        lookup_angle = angle/100
        lift_multiplier = 1         

    if r < 75000/100000: 

        v_sound = (temp(r)*R*gamma)**(1/2) #speed of sound based on temperature
        mach = v/v_sound
        cd = cd_finder_high([[mach, lookup_angle]])[0]
        cl = cl_finder_high([[mach, lookup_angle]])[0]
            
    else:
        cd = cd_finder_alt([[r, lookup_angle]])[0]
        cl = cl_finder_alt([[r, lookup_angle]])[0]

    if np.isnan(cd): cd = 1.0 # Default fallback
    if np.isnan(cl): cl = 0.0
    #flip angle based on if the angle is above 180
    cl = cl * lift_multiplier
    return cd,cl



def dSdt(t, S,angle, prediction = False):
    global drogue_deptime, main_deptime, last_orientation, pre_drogue_deptime, pre_last_orientation, pre_main_deptime
    x,y,vx,vy = S
    r = np.sqrt((x**2) + (y**2)) - r_earth# altitude

    gx = -x*G*me/((r+r_earth)**3)#gravitational acceleration of earth
    gy = -y*G*me/((r+r_earth)**3)

    
    if r > 1000000:
        ay = gy
        ax = gx

    else: #everything under is a force so divide by mass
        p = dens(r) #density
        if p is None:
            p=0
        vx_wind = -omega_earth * y #wind speed due to earth rotation
        vy_wind = omega_earth * x
        vx_rel = vx - vx_wind #relative to earth's rotation
        vy_rel = vy- vy_wind
        v = np.sqrt((vx_rel**2) + (vy_rel**2)) # speedm m/s

        cd, cl = dlcoefficients(r, angle, p, v)
        cross_product = x*vy_rel - y*vx_rel
        if cross_product > 0.001: # Use a tiny threshold instead of 0 so that it can actually hit 0
            current_direction = 1 # counter clockwise
            if prediction == True:
                pre_last_orientation = 1
            else:
                last_orientation = 1  
        
        elif cross_product < -0.001:
            current_direction = -1 # clockwise
            if prediction == True:
                pre_last_orientation = -1
            else:
                last_orientation = -1 
        
        else:
            if prediction == True:
                current_direction = pre_last_orientation
            else:
                current_direction = last_orientation 

        if current_direction == 1: 
            # counter clockwise logic
            ly = (p/2)*cl*A_orion*v*(-vx_rel)
            lx = (p/2)*cl*A_orion*v*(vy_rel)
        else: 
            # clockwise logic
            ly = (p/2)*cl*A_orion*v*(vx_rel)
            lx = (p/2)*cl*A_orion*v*(-vy_rel)
            
        dx = -(p/2)*cd*A_orion*v*(vx_rel)
        dy = -(p/2)*cd*A_orion*v*(vy_rel)

        p1_x=0 #setting parachute drag to 0
        p2_x=0
        p1_y=0#p1 stands for parachute 1, drogue
        p2_y=0#p2 for main chutes
        if r <= 7600 and r >2700: #drogue chute zone
            if prediction == True:
                if pre_drogue_deptime is None:
                    pre_drogue_deptime = t
                dt_drogue = t - pre_drogue_deptime
            else:
                if drogue_deptime is None:
                    drogue_deptime = t
                dt_drogue = t - drogue_deptime

            area = fullA_drogue *(1-np.exp(-(dt_drogue)/s_dep))
            p1_y = -(p/2)*cd_drogue*area*v*(vy_rel) 
            p1_x = -(p/2)*cd_drogue*area*v*(vx_rel)
        
        elif r<=2600:
            if prediction == True:
                if pre_main_deptime is None:
                    pre_main_deptime = t
                dt_main = t - pre_main_deptime
            else:
                if main_deptime is None:
                    main_deptime = t
                dt_main = t - main_deptime

            area = fullA_main*(1-np.exp(-(dt_main)/m_dep))
            p2_y = -(p/2)*cd_main*area*v*(vy_rel)
            p2_x = -(p/2)*cd_main*area*v*(vx_rel)
        
        ay = gy + (dy + ly + p1_y + p2_y)/m_orion
        ax = gx + (dx + lx + p1_x + p2_x)/m_orion


        
    return [vx, vy, ax,ay]

# start_time = time.perf_counter()
# end_time = time.perf_counter()
# execution_time = end_time - start_time
# print(f"Simulation finished in {execution_time:.4f} seconds")


def step_physics(t, state, dt, angle):
    s = np.array(state)
    k1 = np.array(dSdt(t, s, angle))
    k2 = np.array(dSdt(t + dt/2, s + k1 * dt/2, angle))
    k3 = np.array(dSdt(t + dt/2, s + k2 * dt/2, angle))
    k4 = np.array(dSdt(t + dt, s + k3 * dt, angle))


    x = state[0]
    y = state[1]
    new_s = s + (dt / 6.0) * (k1 + 2*k2 + 2*k3 + k4)    
    dist = np.sqrt(x**2 + y**2)
    altitude = dist - r_earth
    
    if altitude <= 0:
        #detect landing
        scale = r_earth / dist
        new_s[0] = x * scale 
        new_s[1] = y * scale 
        new_s[2] = 0
        new_s[3] = 0
    vx_wind = -omega_earth * y #wind speed due to earth rotation
    vy_wind = omega_earth * x
    vx_rel = new_s[2] - vx_wind #relative to earth's rotation
    vy_rel = new_s[3] - vy_wind
    results = new_s.tolist()
    results.append(vx_rel)
    results.append(vy_rel)
    return results




def get_prediction(t, state, angle):
    global pre_drogue_deptime, pre_last_orientation, pre_main_deptime
    s = np.array(state)
    t = 0
    path_x = [s[0]]
    path_y = [s[1]]
    pre_main_deptime = None 
    pre_drogue_deptime = None
    pre_last_orientation = last_orientation
    initial_time = t

    while (t-initial_time) < max_time:
        r = np.sqrt(s[0]**2 + s[1]**2) - r_earth
        
        # smart steps
        if r > 100000: step_size = 10.0 
        elif r > 10000: step_size = 1
        else: step_size = 0.5
        
        prediction = True    
        k1 = np.array(dSdt(t, s, angle, prediction ))
        k2 = np.array(dSdt(t, s + k1 * step_size/2, angle, prediction ))
        k3 = np.array(dSdt(t, s + k2 * step_size/2, angle, prediction ))
        k4 = np.array(dSdt(t, s + k3 * step_size, angle, prediction ))
        
        s = s + (step_size / 6.0) * (k1 + 2*k2 + 2*k3 + k4)
        t += step_size
        
        if r <= 0: break
        path_x.append(s[0])
        path_y.append(s[1])
    

    return path_x, path_y

def reset_sim_globals():
    global drogue_deptime, main_deptime, last_orientation
    drogue_deptime = None
    main_deptime = None
    last_orientation = 1