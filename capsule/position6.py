import numpy as np
from den_tem import dens, temp
from scipy.interpolate import LinearNDInterpolator
import pandas as pd
from scipy.integrate import solve_ivp


r_earth = 6378000
omega_earth = 7.29*10**(-5)
m_orion = 10000
me = 5.972*10**(24)
G = 6.6743*10**(-11)
A_orion = 19.6 

s_dep = 0.5
m_dep = 10
cd_drogue = 0.55
cd_main = 1.5
fullA_main = 1500 
fullA_drogue = 45 

# Global state trackers
drogue_deptime = None 
main_deptime = None 
last_orientation = 1 

pre_drogue_deptime = None
pre_main_deptime = None 
pre_last_orientation = 1 

max_time = 432000

# --- Load Data ---
lines_high = pd.read_csv('orion_09above.csv')
lines_alt = pd.read_csv('orion_alt.csv')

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


def dlcoefficients(r_raw, angle, den, v):
    R = 287.053
    gamma = 1.4
    
    # Scale for lookup (CSV uses 100km scale)
    r_scaled = r_raw / 100000.0

    # 1. FIX: Correct Angle Math
    if angle > 180:
        lookup_angle = (360 - angle) / 100.0
        lift_multiplier = -1        
    else:
        lookup_angle = angle / 100.0
        lift_multiplier = 1         

    # 2. SAFETY: Clamp lookup_angle to CSV bounds (1.4 to 1.8)
    # This prevents NaN if physics wobbles slightly out of range
    lookup_angle = max(1.4, min(1.8, lookup_angle))

    # 3. FIX: Switch based on RAW altitude (75,000m)
    if r_raw < 75000: 
        # Safety: pass RAW r to temp()
        T_val = temp(r_raw)
        if T_val is None or T_val <= 0: T_val = 200.0
            
        v_sound = (T_val * R * gamma)**0.5
        if v_sound <= 0: v_sound = 300.0
            
        mach = v / v_sound
        # Clamp Mach to CSV range
        mach = max(0.2, min(1000.0, mach))
        
        cd = cd_finder_high([[mach, lookup_angle]])[0]
        cl = cl_finder_high([[mach, lookup_angle]])[0]
            
    else:
        # Clamp altitude to CSV range (0.75 to 10)
        r_lookup = max(0.75, min(10.0, r_scaled))
        
        cd = cd_finder_alt([[r_lookup, lookup_angle]])[0]
        cl = cl_finder_alt([[r_lookup, lookup_angle]])[0]

    if np.isnan(cd): cd = 1.5 
    if np.isnan(cl): cl = 0.0

    cl = cl * lift_multiplier
    return cd, cl

def hit_ground_event(t, state, *args):
    # state is [x, y, vx, vy]
    r = np.sqrt(state[0]**2 + state[1]**2)
    return r - r_earth

hit_ground_event.terminal = True  # Stop the integration!
hit_ground_event.direction = -1   # Only trigger when going DOWN (decreasing altitude)
def dSdt(t, S, angle, prediction=False):
    global drogue_deptime, main_deptime, last_orientation, pre_drogue_deptime, pre_last_orientation, pre_main_deptime
    x, y, vx, vy = S
    
    dist_sq = x**2 + y**2
    r = np.sqrt(dist_sq) - r_earth

    # --- SAFETY: Stop calculating if underground ---
    if r < 0:
        return [vx, vy, 0, 0]

    gx = -x * G * me / ((r + r_earth)**3)
    gy = -y * G * me / ((r + r_earth)**3)

    if r > 1000000:
        ay = gy
        ax = gx
    else:
        p = dens(r)
        if p is None: p = 0
            
        vx_wind = -omega_earth * y
        vy_wind = omega_earth * x
        vx_rel = vx - vx_wind
        vy_rel = vy - vy_wind
        v = np.sqrt((vx_rel**2) + (vy_rel**2))

        # --- FIX: INERTIAL STABILITY CHECK ---
        # We use INERTIAL velocity (vx, vy) to determine Left/Right orbit.
        # This avoids the "wind singularity" when falling straight down.
        cross_product_inertial = x*vy - y*vx
        
        # Threshold for straight-down stability
        THRESHOLD = 100.0 
        
        if cross_product_inertial > THRESHOLD:
            current_direction = 1 # CCW
            if prediction: pre_last_orientation = 1
            else: last_orientation = 1  
        elif cross_product_inertial < -THRESHOLD:
            current_direction = -1 # CW
            if prediction: pre_last_orientation = -1
            else: last_orientation = -1 
        else:
            # Falling straight down: Maintain previous spin
            if prediction: current_direction = pre_last_orientation
            else: current_direction = last_orientation 

        cd, cl = dlcoefficients(r, angle, p, v)

    
        stability_factor = 1.0
        if abs(cross_product_inertial) < THRESHOLD * 50:
             stability_factor = abs(cross_product_inertial) / (THRESHOLD * 50)
        
        cl = cl * stability_factor

        # Aerodynamic Forces
        if current_direction == 1: 
            ly = (p/2)*cl*A_orion*v*(-vx_rel)
            lx = (p/2)*cl*A_orion*v*(vy_rel)
        else: 
            ly = (p/2)*cl*A_orion*v*(vx_rel)
            lx = (p/2)*cl*A_orion*v*(-vy_rel)
            
        dx = -(p/2)*cd*A_orion*v*(vx_rel)
        dy = -(p/2)*cd*A_orion*v*(vy_rel)

        # --- Parachute Logic ---
        p1_x, p1_y, p2_x, p2_y = 0, 0, 0, 0

        # Drogues
        if 2700 < r <= 7600: 
            if prediction:
                if pre_drogue_deptime is None: pre_drogue_deptime = t
                dt_drogue = t - pre_drogue_deptime
            else:
                if drogue_deptime is None: drogue_deptime = t
                dt_drogue = t - drogue_deptime
            
            # Safety: Ensure positive time for exp
            if dt_drogue < 0: dt_drogue = 0
            area = fullA_drogue *(1-np.exp(-(dt_drogue)/s_dep))
            p1_y = -(p/2)*cd_drogue*area*v*(vy_rel) 
            p1_x = -(p/2)*cd_drogue*area*v*(vx_rel)
        
        # Mains
        elif r <= 2600:
            if prediction:
                if pre_main_deptime is None: pre_main_deptime = t
                dt_main = t - pre_main_deptime
            else:
                if main_deptime is None: main_deptime = t
                dt_main = t - main_deptime
            
            if dt_main < 0: dt_main = 0
            area = fullA_main*(1-np.exp(-(dt_main)/m_dep))
            p2_y = -(p/2)*cd_main*area*v*(vy_rel)
            p2_x = -(p/2)*cd_main*area*v*(vx_rel)
        
        ay = gy + (dy + ly + p1_y + p2_y)/m_orion
        ax = gx + (dx + lx + p1_x + p2_x)/m_orion

        # --- SAFETY: Clamp Acceleration ---
        # Prevents "Math Domain Error" explosions
        ax = max(-2000.0, min(2000.0, ax))
        ay = max(-2000.0, min(2000.0, ay))
        
    return [vx, vy, ax, ay]

def step_physics(t, state, dt, angle):
    s = np.array(state)
    k1 = np.array(dSdt(t, s, angle))
    k2 = np.array(dSdt(t + dt/2, s + k1 * dt/2, angle))
    k3 = np.array(dSdt(t + dt/2, s + k2 * dt/2, angle))
    k4 = np.array(dSdt(t + dt, s + k3 * dt, angle))

    new_s = s + (dt / 6.0) * (k1 + 2*k2 + 2*k3 + k4)    
    dist = np.sqrt(new_s[0]**2 + new_s[1]**2)
    altitude = dist - r_earth
    
    if altitude <= 0:
        scale = r_earth / dist
        new_s[0] *= scale 
        new_s[1] *= scale 
        new_s[2] = 0
        new_s[3] = 0

    vx_wind = -omega_earth * new_s[1]
    vy_wind = omega_earth * new_s[0]
    vx_rel = new_s[2] - vx_wind
    vy_rel = new_s[3] - vy_wind
    
    results = new_s.tolist()
    results.append(vx_rel)
    results.append(vy_rel)
    return results

def get_prediction(t_start, state, angle):
    global pre_drogue_deptime, pre_last_orientation, pre_main_deptime, last_orientation
    
    # 1. Reset Ghost Ship Memory (Same as before)
    pre_main_deptime = None 
    pre_drogue_deptime = None
    pre_last_orientation = last_orientation
    
    # 2. Slice State (CRITICAL for threading)
    # Ensure we only have [x, y, vx, vy]
    y0 = np.array(state[:4]) 
    
    # 3. Define the Wrapper for solve_ivp
    # This tricks solve_ivp into passing 'angle' and 'prediction=True'
    def fun_wrapper(t, y):
        return dSdt(t, y, angle, prediction=True)

    # 4. Run the Solver
    # t_span: Start time to End time (look ahead 2 hours max)
    # max_step: Force it to plot points frequently enough so the line isn't jagged

    sol = solve_ivp(
        fun_wrapper, 
        [t_start, t_start + 7200],  # Look ahead 2 hours
        y0, 
        events=hit_ground_event,
        max_step=10.0,              # Resolution of the red line (lower = smoother)
        rtol=1e-3,                  # Accuracy tolerance
        atol=1e-3
    )
    
    return sol.y[0].tolist(), sol.y[1].tolist()

def reset_sim_globals():
    global drogue_deptime, main_deptime, last_orientation
    drogue_deptime = None
    main_deptime = None
    last_orientation = 1