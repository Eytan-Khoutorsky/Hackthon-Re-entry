import pygame
import random
import math
import numpy as np
from den_tem import  dens, temp
from position6 import step_physics
from position6 import reset_sim_globals
from position6 import r_earth
from position6 import get_prediction
import threading
pygame.init()
pygame.mixer.init()

# ------------------ Constants -----------------

screen = pygame.display.set_mode((0, 0), pygame.RESIZABLE)
WIDTH, HEIGHT = screen.get_size()
CX = WIDTH // 2
CY = HEIGHT // 2
GROUND_VIS_START = 1500.0      # meters
METERS_PER_PIXEL = 5.0
VIEW1_ZOOM = 2.0
SPEED_LEVELS = [1, 2, 3, 4, 5, 10,20, 50, 100,300]
omega_earth = 7.29*10**(-5)
G = 6.6743e-11
me = 5.972e24
earth_angle = 0
prediction_thread = None
prediction_lock = threading.Lock()
prediction_running = False
prediction_timer = 0.0

# -------- Ablation constants --------
T_ablate = 1500.0        # K  (phenolic chars ~1800–2200)
L_ablation = 4e6         # J/kg  (heat absorbed per kg ablated)
ablation_coeff = 0.015  # kg/s per MW/m^2

EARTH_RADIUS = 6378000
SCALE_PLANET = (0.25 * min(WIDTH, HEIGHT)) / EARTH_RADIUS
BUTTON_RECT = pygame.Rect(300, 350, 200, 80)
BUTTON_COLOR = (70, 130, 180)
VIEW_BUTTON_RECT = pygame.Rect(620, 20, 160, 40)
VIEW_BUTTON_COLOR = (100, 100, 160)

RESET_BUTTON_RECT = pygame.Rect(WIDTH - 110, 70, 90, 36)
RESET_BUTTON_COLOR = (180, 70, 70)
ZOOM_BUTTON_RECT = pygame.Rect(WIDTH - 200, 20, 150, 40)
ZOOM_BUTTON_COLOR = (80, 140, 180)

ZOOM_NORMAL = SCALE_PLANET
ZOOM_IN = SCALE_PLANET * 5   # 4x zoom, adjust as you like

zoom_scale = ZOOM_NORMAL

# -------- SPEED CONTrol UI--------
SPEED_PANEL_RECT = pygame.Rect(300, 20, 200, 40)

SPEED_MINUS_RECT = pygame.Rect(310, 25, 30, 30)
SPEED_PLUS_RECT  = pygame.Rect(460, 25, 30, 30)

# ------------------View 1 ----------------
CAM_VIEW1 = 1
CAM_VIEW2 = 2

camera_mode = CAM_VIEW2

# ------------Temp Constants -----------------


k_sg = 1.83e-4
sigma = 5.67e-8

A = 5.0
Rn = 1.0

ms = 500.0
ms0 = ms
cs = 1200.0
mb = 9500.0
cb = 900.0

k_cond = 1.0
epsilon = 0.8
k_sg = 1.83e-4

T_surface_max = 2500.0

omega_earth = 7.29*10**(-5)

# ------------------ STATE -----
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Capsule Re-entry (Dummy)")
clock = pygame.time.Clock()

font = pygame.font.SysFont(None, 36)
big_font = pygame.font.SysFont(None, 60)
pygame.mixer.set_num_channels(8)

jet_sound = pygame.mixer.Sound("sounds/jet_sound.mp3")

jet_channel = pygame.mixer.Channel(0)   # force channel 0
jet_channel.set_volume(0.0)   # full volume for testing




drogue_sound = pygame.mixer.Sound("sounds/drogue_sound.mp3")
drogue_sound.set_volume(1.0)
drogue_channel = pygame.mixer.Channel(1)


capsuleImage = pygame.image.load("./images/nasa_capsule.png").convert_alpha()
capsuleImage = pygame.transform.scale(capsuleImage, (40,40))
capsuleRect = capsuleImage.get_rect()
capsuleImage_raw = capsuleImage

earthImage = pygame.image.load("./images/earth_pole.png").convert_alpha()
EARTH_IMG_W, EARTH_IMG_H = earthImage.get_size()
bgImage_view2 = pygame.image.load("./images/view2_bg3.jpg").convert()
bgImage_view2 = pygame.transform.scale(bgImage_view2, (WIDTH, HEIGHT))

bgImage = pygame.image.load("./images/bg_1.png").convert()
bgImage = pygame.transform.scale(bgImage, (WIDTH, HEIGHT))
drogueImage = pygame.image.load("./images/drogue_chutes.png").convert_alpha()
DROGUE_SCALE = 0.4

drogueImage = pygame.transform.smoothscale(
    drogueImage,
    (int(drogueImage.get_width() * DROGUE_SCALE),
     int(drogueImage.get_height() * DROGUE_SCALE))
)
mainImage = pygame.image.load("./images/main_chutes.png").convert_alpha()

MAIN_SCALE = 0.5
mainImage = pygame.transform.smoothscale(
    mainImage,
    (int(mainImage.get_width() * MAIN_SCALE),
     int(mainImage.get_height() * MAIN_SCALE))
)




def generate_ground_texture():
    surf = pygame.Surface((WIDTH, HEIGHT))

    # ========= BASE =========
    soil_base = (125, 85, 45)
    surf.fill(soil_base)

    # ========= STRATA (CLEAR BUT REALISTIC) =========
    y = 0
    while y < HEIGHT:
        layer_h = random.randint(12, 22)
        shade = random.choice([-45, -25, -10, 0, 10, 25])

        color = (
            max(0, min(255, soil_base[0] + shade)),
            max(0, min(255, soil_base[1] + shade)),
            max(0, min(255, soil_base[2] + shade)),
        )
        pygame.draw.rect(surf, color, (0, y, WIDTH, layer_h))
        y += layer_h

    # ========= GRAIN (VISIBLE, NOT NOISY) =========
    for _ in range(80_000):
        x = random.randint(0, WIDTH - 1)
        y = random.randint(0, HEIGHT - 1)

        grain = random.randint(-35, 35)
        r = max(0, min(255, soil_base[0] + grain))
        g = max(0, min(255, soil_base[1] + grain))
        b = max(0, min(255, soil_base[2] + grain))

        surf.set_at((x, y), (r, g, b))

    # ========= ROCKS =========
    for _ in range(140):
        rx = random.randint(0, WIDTH)
        ry = random.randint(70, HEIGHT)
        rr = random.randint(5, 11)

        rock = random.choice([
            (70, 70, 70),
            (110, 110, 95),
            (160, 140, 110)
        ])

        pygame.draw.circle(surf, rock, (rx, ry), rr)

        pygame.draw.circle(
            surf,
            (min(255, rock[0] + 30),
             min(255, rock[1] + 30),
             min(255, rock[2] + 30)),
            (rx - rr // 3, ry - rr // 3),
            rr // 2
        )

    # ========= DEPTH SHADOW (NON-DESTRUCTIVE) =========
    shadow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for y in range(HEIGHT):
        depth = y / HEIGHT
        alpha = int(80 * depth)
        pygame.draw.line(
            shadow,
            (0, 0, 0, alpha),
            (0, y), (WIDTH, y)
        )
    surf.blit(shadow, (0, 0))

    # ========= GRASS CAP =========
    grass_h = 50
    for y in range(grass_h):
        t = y / grass_h
        grass_color = (
            int(30 * (1 - t) + soil_base[0] * t),
            int(170 * (1 - t) + soil_base[1] * t),
            int(30 * (1 - t) + soil_base[2] * t),
        )
        pygame.draw.line(surf, grass_color, (0, y), (WIDTH, y))

        for _ in range(260):
            x = random.randint(0, WIDTH - 1)
            blade = random.randint(110, 200)
            surf.set_at((x, y), (25, blade, 25))
    return surf

groundTexture = generate_ground_texture()

def reset():
    reset_sim_globals()

    return {
        "x_sim": 6700000.0,
        "y_sim": 7000000.0,
        "vx_sim": 1010.0,
        "vy_sim": -12300.0,
        "alt_sim": np.sqrt(6700000**2 + 7000000**2) - EARTH_RADIUS,
        "mach_sim": 0.0,
        "t_sim": 0.0,
        "Ts": 300.0,
        "Tb": 300.0,
        "temp": 0.0,
        "running": False,
        "landed": False,
        "melted": False,
        "bg_y": 0,
        "ms": ms,
        "speed_index": 0,
        "angle": 180.0,
        "pred_x": [],
        "pred_y": [],
        "q_conv":0,
        "vx_rel":1010 + omega_earth * 7000000, 
        "vy_rel":-12300 - omega_earth * 6700000, #Totally something that I will remember,
        "cloud_offset": 0.0,
        "click_points": [],
        "g_force": 0.0,          # current g force
        "g_timer": 0.0,          # time of sustained 10g
        "dead": False,           # did sustained 10g for 10 seconds
        "jet_intensity": 0.0,
        "drogue_played": False,
        "main_played": False,









    }

state = reset()
# ------------------ DRAW HELPERS ------------------
def run_prediction_thread(t_sim, current_state, angle):
    global prediction_running

    try:
        # Attempt to run the prediction
        pred_x, pred_y = get_prediction(t_sim, current_state, angle)

        with prediction_lock:
            state["pred_x"] = pred_x
            state["pred_y"] = pred_y
            
    except Exception as e:
        # If it crashes, print WHY so we can fix the math later
        print(f"PREDICTION CRASHED: {e}")
        
    finally:
        # THIS runs 100% of the time, even if there was a crash.
        # This un-freezes the main loop so it can try again.
        prediction_running = False

def draw_zoom_button():
    label = "ZOOM CAPSULE"
    pygame.draw.rect(screen, ZOOM_BUTTON_COLOR, ZOOM_BUTTON_RECT)
    text = font.render(label, True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=ZOOM_BUTTON_RECT.center))


def visual_angle_local(vx, vy, x, y):
    # flip y to convert to math coordinates
    y_math = -y
    vy_math = -vy

    r = math.hypot(x, y_math)

    # radial (local vertical)
    urx = x / r
    ury = y_math / r

    # tangential (local horizontal)
    utx = ury
    uty = -urx

    v_vert  = vx*urx + vy_math*ury
    v_horiz = vx*utx + vy_math*uty

    # angle from vertical
    return math.degrees(math.atan2(v_horiz, v_vert))

def draw_sky_gradient(screen, altitude):
    HEIGHT = screen.get_height()
    WIDTH = screen.get_width()

    alt = max(0.0, min(altitude, 150000.0))

    # Nonlinear compression (smooth transition)
    t = alt / 150000.0
    t = t ** 0.7   # controls how fast it darkens

    # Top of screen (zenith color)
    zenith_ground = (120, 190, 255)
    zenith_space  = (0, 0, 0)

    zr = int(zenith_ground[0] * (1 - t) + zenith_space[0] * t)
    zg = int(zenith_ground[1] * (1 - t) + zenith_space[1] * t)
    zb = int(zenith_ground[2] * (1 - t) + zenith_space[2] * t)

    top_color = (zr, zg, zb)

    # Horizon should ALSO darken with altitude
    horizon_ground = (180, 220, 255)
    horizon_space  = (0, 0, 0)

    hr = int(horizon_ground[0] * (1 - t) + horizon_space[0] * t)
    hg = int(horizon_ground[1] * (1 - t) + horizon_space[1] * t)
    hb = int(horizon_ground[2] * (1 - t) + horizon_space[2] * t)

    bottom_color = (hr, hg, hb)

    # Draw vertical gradient
    for y in range(HEIGHT):
        blend = y / HEIGHT

        r = int(top_color[0] * (1 - blend) + bottom_color[0] * blend)
        g = int(top_color[1] * (1 - blend) + bottom_color[1] * blend)
        b = int(top_color[2] * (1 - blend) + bottom_color[2] * blend)

        pygame.draw.line(screen, (r, g, b), (0, y), (WIDTH, y))

def draw_speed_control():
    # Panel background
    pygame.draw.rect(screen, (40, 40, 60), SPEED_PANEL_RECT)
    pygame.draw.rect(screen, (100, 100, 140), SPEED_PANEL_RECT, 2)

    # Minus button
    pygame.draw.rect(screen, (120, 80, 80), SPEED_MINUS_RECT)
    minus_text = font.render("-", True, (255, 255, 255))
    screen.blit(minus_text, minus_text.get_rect(center=SPEED_MINUS_RECT.center))

    # Plus button
    pygame.draw.rect(screen, (80, 120, 80), SPEED_PLUS_RECT)
    plus_text = font.render("+", True, (255, 255, 255))
    screen.blit(plus_text, plus_text.get_rect(center=SPEED_PLUS_RECT.center))

    # Speed label
    speed_label = font.render(f"{SPEED_LEVELS[state['speed_index']]}x", True, (255, 255, 255))
    screen.blit(speed_label, speed_label.get_rect(center=SPEED_PANEL_RECT.center))

def draw_clouds(state):
    alt_cam = state["alt_sim"]


    CLOUD_CENTER = 5650.0      # middle of cloud deck
    METERS_PER_PIXEL = 5.0


    # vertical offset relative to cloud center

    # convert to screen position
    CLOUD_CENTER = 5650.0  # cloud layer altitude (meters)

    base_y = CY - ((CLOUD_CENTER - state["alt_sim"]) / METERS_PER_PIXEL) * VIEW1_ZOOM

    cloud_y = base_y - state["cloud_offset"]


    tex_h = 500
    tex_w = 2500

    # If completely off screen vertically, skip
    if cloud_y > HEIGHT + tex_h or cloud_y < -tex_h:
        return

    # -------- generate texture ONCE --------
    if not hasattr(draw_clouds, "cloud_tex"):

        tex = pygame.Surface((tex_w, tex_h), pygame.SRCALPHA)

        for _ in range(20):  # few clusters
            cluster_x = random.randint(0, tex_w)
            cluster_y = random.randint(100, tex_h - 100)

            for _ in range(random.randint(5, 10)):
                offset_x = random.randint(-150, 150)
                offset_y = random.randint(-80, 80)

                r = random.randint(40, 120)

                # --- vertical fade (no hard border) ---
                distance_from_center = abs(cluster_y + offset_y - tex_h/2)
                fade = max(0, 1 - distance_from_center / (tex_h/2))

                alpha = int(random.randint(150, 220) * fade)

                pygame.draw.circle(
                    tex,
                    (255, 255, 255, alpha),
                    (cluster_x + offset_x, cluster_y + offset_y),
                    r
                )

        draw_clouds.cloud_tex = tex
        draw_clouds.tex_w = tex_w

    tex = draw_clouds.cloud_tex
    tex_w = draw_clouds.tex_w
    offset_x = 0
    # tile horizontally
    x = offset_x - tex_w
    while x < WIDTH:
        screen.blit(tex, (x, cloud_y - tex_h / 2))
        x += tex_w

def draw_reset_button():
    pygame.draw.rect(screen, RESET_BUTTON_COLOR, RESET_BUTTON_RECT)
    text = font.render("RESET", True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=RESET_BUTTON_RECT.center))

def draw_button():
    pygame.draw.rect(screen, BUTTON_COLOR, BUTTON_RECT)
    text = font.render("START", True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=BUTTON_RECT.center))

def draw_view_button():
    label = "VIEW: CAPSULE" if camera_mode == CAM_VIEW1 else "VIEW: PLANET"
    pygame.draw.rect(screen, VIEW_BUTTON_COLOR, VIEW_BUTTON_RECT)
    text = font.render(label, True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=VIEW_BUTTON_RECT.center))


def draw_text(text, x, y):
    label = font.render(text, True, (255, 255, 255))
    screen.blit(label, (x, y))
def draw_ground_flat(state):

    alt = state["alt_sim"]
 
    if alt > GROUND_VIS_START:
        return
    # where ground surface should be on screen
    ground_surface_y = CY + (alt / METERS_PER_PIXEL) * VIEW1_ZOOM

    # fade-in
    fade_range = 500.0
    alpha = 255
    if alt > GROUND_VIS_START - fade_range:
        alpha = int(255 * (GROUND_VIS_START - alt) / fade_range)

    # how much ground is visible on screen
    visible_height = HEIGHT - ground_surface_y
    if visible_height <= 0:
        return

    # crop ONLY the visible portion from the TOP of the texture
    src_rect = pygame.Rect(
        0,
        0,
        WIDTH,
        min(int(visible_height), HEIGHT)
    )

    surf = groundTexture.subsurface(src_rect).copy()
    surf.set_alpha(alpha)

    screen.blit(surf, (0, ground_surface_y))

def get_reentry_angle():
    vx = state["vx_sim"]
    vy = state["vy_sim"]

    v_mag = math.hypot(vx, vy)
    if v_mag == 0:
        return 180.0

    # unit velocity
    ux = vx / v_mag
    uy = vy / v_mag

    # capsule "top" direction (straight up on screen)
    top_x = 0
    top_y = -1  # up on screen

    # convert physics vy (up positive) to screen space
    uy_screen = -uy

    # dot product
    dot = ux * top_x + uy_screen * top_y
    dot = max(-1.0, min(1.0, dot))

    angle = math.degrees(math.acos(dot))

    return max(142.0, min(218.0, angle))

def draw_flame(q_conv, altitude, mach, capsule_rect, angle):

    # -------- PHYSICAL GATING --------
    if altitude > 120000 or mach < 5:
        return

    Q_PEAK_REF = 6e6  # 6 MW/m^2 realistic peak
    intensity = min(1.0, q_conv / Q_PEAK_REF)

    if intensity <= 0:
        return

    flicker = random.uniform(0.95, 1.05)

    # -------- SMALLER + TIGHT --------
    band = int(4 + 4 * intensity)
    outer_band = int(band * 1.5)

    gap = int(band * 0.9)

    w = capsule_rect.width + outer_band * 2 - gap * 2
    h = capsule_rect.height + outer_band * 2 - gap * 2

    flame = pygame.Surface((w, h), pygame.SRCALPHA)

    # -------- OUTER DARK RED --------
    outer_color = (
        180,
        30,
        0,
        int(220 * intensity * flicker)
    )

    pygame.draw.arc(flame, outer_color,
                    pygame.Rect(0, h // 2, w, h // 2),
                    math.pi, 2 * math.pi, outer_band)

    pygame.draw.arc(flame, outer_color,
                    pygame.Rect(0, 0, w // 2, h),
                    math.pi/2, 3*math.pi/2, outer_band)

    pygame.draw.arc(flame, outer_color,
                    pygame.Rect(w // 2, 0, w // 2, h),
                    -math.pi/2, math.pi/2, outer_band)

    # -------- INNER BRIGHT ORANGE --------
    inner_color = (
        255,
        90,
        0,
        int(255 * intensity)
    )

    pygame.draw.arc(flame, inner_color,
                    pygame.Rect(gap, h // 2, w - gap * 2, h // 2),
                    math.pi, 2 * math.pi, band)

    pygame.draw.arc(flame, inner_color,
                    pygame.Rect(gap, gap, w // 2, h - gap * 2),
                    math.pi/2, 3*math.pi/2, band)

    pygame.draw.arc(flame, inner_color,
                    pygame.Rect(w // 2, gap, w // 2 - gap, h - gap * 2),
                    -math.pi/2, math.pi/2, band)

    # -------- CUT OUT CAPSULE --------
    mask = pygame.mask.from_surface(capsuleImage)
    mask_surf = mask.to_surface(
        setcolor=(0, 0, 0, 255),
        unsetcolor=(0, 0, 0, 0)
    )
    cutout = pygame.Surface((w, h), pygame.SRCALPHA)
    cutout.blit(mask_surf, (outer_band - gap, outer_band - gap))

    flame.blit(cutout, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)

    # -------- ROTATE + DRAW --------
    flame_rot = pygame.transform.rotate(flame, angle)
    flame_rect = flame_rot.get_rect(center=capsule_rect.center)

    screen.blit(flame_rot, flame_rect)

def draw_fireball(capsuleRect, temp):
    radius = 60

    fire = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)

    # base fireball
    pygame.draw.circle(
        fire,
        (255, 140, 0, 200),
        (radius, radius),
        radius
    )
    # noisy interior flames
    for _ in range(80):
        r = random.randint(2, 6)
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(0, radius)

        fx = int(radius + dist * math.cos(angle))
        fy = int(radius + dist * math.sin(angle))

        color = random.choice([
            (255, 60, 0, 180),
            (255, 120, 0, 200),
            (255, 220, 120, 220)
        ])

        pygame.draw.circle(fire, color, (fx, fy ), r)

    #  position fireball relative to capsule
    fire_rect = fire.get_rect(
        center=(
            capsuleRect.centerx ,
            capsuleRect.centery - 30 + capsuleRect.height // 2
        )
    )

    screen.blit(fire, fire_rect)

def update_thermal(state, dt):
    if state["ms"] <= 0:
        state["melted"] = True
    if state["melted"] or state["landed"]:
        return

    # --- atmosphere ---
    rho = dens(state["alt_sim"])

    # --- speed magnitude ---
    v = math.hypot(state["vx_sim"], state["vy_sim"])
    gamma = 1.4
    R_air = 287.0
    T_raw = temp(state["alt_sim"])
    T_air = max(180.0, T_raw if T_raw is not None else 1000.0)

    Mach = state["mach_sim"]

    # --- Sutton–Graves convective heating ---
    # --- convective heating ---
    if rho < 1e-6 or state["alt_sim"] > 100_000:
        q_conv = 0.0
    else:
        q_sg = k_sg * math.sqrt(rho / Rn) * v**3
        k_low = 5e-5
        q_low = k_low * rho * v**2

        if Mach >= 8:
            q_conv = q_sg
        elif Mach <= 3:
            q_conv = q_low
        else:
            w = (Mach - 3) / 5.0
            q_conv = w * q_sg + (1 - w) * q_low

   # --- surface energy BEFORE ablation ---
    Q_surface_pre = (
        q_conv * A
        - k_cond * (state["ms"] / ms0) * (state["Ts"] - state["Tb"])
    )
    # --- ablation ---
    Q_abl = 0.0
    if state["Ts"] >= T_ablate and state["ms"] > 0 and Q_surface_pre > 0:
        dm = max(0.0, Q_surface_pre * dt / L_ablation)
        dm = min(dm, state["ms"])
        state["ms"] -= dm
        Q_abl = dm * L_ablation / dt
    if state["ms"] <= 0:
        state["melted"] = True
        return

    # --- final surface balance ---
    Q_surface = (
    Q_surface_pre
    - Q_abl
    - epsilon * sigma * A * (state["Ts"]**4 - temp(state["alt_sim"])**4))
    # --- bulk energy balance ---
    Q_bulk = k_cond * (state["Ts"] - state["Tb"])

    # --- temperature updates ---
    state["Ts"] += (Q_surface * dt) / (state["ms"] * cs)
    state["Tb"] += (Q_bulk * dt) / (mb * cb)
    state["q_conv"] = q_conv

    # --- failure check ---
    if state["ms"] <= 0:
        state["melted"] = True

# ------------------ MAIN LOOP ------------------
running = True

while running:
    base_dt = clock.tick(60) / 1000
    prediction_timer += base_dt

    dt = base_dt * SPEED_LEVELS[state["speed_index"]]
    earth_angle += omega_earth * dt * (180 / math.pi)
    earth_angle %= 360




    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN:
            if ZOOM_BUTTON_RECT.collidepoint(event.pos) and camera_mode == CAM_VIEW2:
                if zoom_scale == ZOOM_NORMAL:
                    zoom_scale = ZOOM_IN

                else:
                    zoom_scale = ZOOM_NORMAL

            # SPEED DOWN
            if SPEED_MINUS_RECT.collidepoint(event.pos):
                if state["speed_index"] > 0:
                    state["speed_index"] -= 1
                continue

            # SPEED UP
            if SPEED_PLUS_RECT.collidepoint(event.pos):
                if state["alt_sim"] < 1000000:
                    # limit to 100x max below 1000km
                    if SPEED_LEVELS[state["speed_index"]] < 100:
                        state["speed_index"] += 1
                if state["alt_sim"] < 100000:
                    # limit to 10x max below 100km
                    if SPEED_LEVELS[state["speed_index"]] < 20:
                        state["speed_index"] += 1
                else:
                    if state["speed_index"] < len(SPEED_LEVELS) - 1:
                        state["speed_index"] += 1

                continue

            # VIEW button — ALWAYS allowed (even before START)
            if VIEW_BUTTON_RECT.collidepoint(event.pos):
                camera_mode = CAM_VIEW2 if camera_mode == CAM_VIEW1 else CAM_VIEW1

                continue

            # RESET button — only after START
            if state["running"] and RESET_BUTTON_RECT.collidepoint(event.pos):
                state = reset()
                camera_mode = CAM_VIEW2
                continue
            # ---- Pre-start click capture (View 2 only) ----
            # ---- Pre-start click capture (View 2 only) ----
            if (
                not state["running"]
                and camera_mode == CAM_VIEW2
            ):

                if len(state["click_points"]) < 2:

                    mx, my = event.pos

                    if zoom_scale == ZOOM_NORMAL:
                        world_x = (mx - WIDTH//2) / zoom_scale
                        world_y = -(my - HEIGHT//2) / zoom_scale
                    else:
                        world_x = state["x_sim"] + (mx - WIDTH//2) / zoom_scale
                        world_y = state["y_sim"] - (my - HEIGHT//2) / zoom_scale

                    # --- altitude check ---
                    r_total = math.sqrt(world_x**2 + world_y**2)
                    altitude = r_total - EARTH_RADIUS

                    # Reject if inside Earth OR below 100 km
                    if altitude < 100000:
                        print("Invalid start point: too low.")
                        continue

                    state["click_points"].append((world_x, world_y))



            # START button — only before running
            if not state["running"] and len(state["click_points"]) == 2 and BUTTON_RECT.collidepoint(event.pos):
                state["running"] = True
                # --- Use user-drawn points to initialize state ---

                p1 = state["click_points"][0]
                p2 = state["click_points"][1]

                # Initial position
                state["x_sim"] = p1[0]
                state["y_sim"] = p1[1]

                # Direction vector from p1 to p2
                dx = p2[0] - p1[0]
                dy = p2[1] - p1[1]

                distance = math.hypot(dx, dy)

                if distance == 0:
                    dx, dy = 1.0, 0.0
                    distance = 1.0

                # Normalize direction
                ux = dx / distance
                uy = dy / distance

                # --- Velocity magnitude scaling ---
                # You can tune this scale factor
                VELOCITY_SCALE = 0.002   # adjust as needed

                v_mag = distance * VELOCITY_SCALE

                state["vx_sim"] = ux * v_mag
                state["vy_sim"] = uy * v_mag
                state["t_sim"] = 0.0
                r_total = math.sqrt(state["x_sim"]**2 + state["y_sim"]**2)

                prev_alt = state["alt_sim"]
                state["alt_sim"] = r_total - r_earth





                current_state = np.array([
                    state["x_sim"],
                    state["y_sim"],
                    state["vx_sim"],
                    state["vy_sim"]
                ])
                # ------------------ PREDICTION THREAD ------------------
            # Only start if simulation is running, we are not landed, 
            # and the PREVIOUS thread is dead.
            if state["running"] and not state["landed"]:
                
                # Check if thread is dead (finished OR crashed)
                if prediction_thread is None or not prediction_thread.is_alive():
                    
                    # Reset flag (optional, but good for safety)
                    prediction_running = True 
                    
                    current_state = np.array([
                        state["x_sim"],
                        state["y_sim"],
                        state["vx_sim"],
                        state["vy_sim"]
                    ])
                    
                    # Start a fresh thread
                    prediction_thread = threading.Thread(
                        target=run_prediction_thread,
                        args=(state["t_sim"], current_state, state["angle"]),
                        daemon=True
                    )
                    prediction_thread.start()

            # -------- HOLD TO ROTATE --------
# -------- HOLD TO ROTATE (OUTSIDE EVENT LOOP) --------
    keys = pygame.key.get_pressed()

    angle_changed = False
    ROT_SPEED = 6  # faster

    if keys[pygame.K_RIGHT]:
        state["angle"] += ROT_SPEED * base_dt
        angle_changed = True

    if keys[pygame.K_LEFT]:
        state["angle"] -= ROT_SPEED * base_dt
        angle_changed = True

    state["angle"] = max(142.0, min(218.0, state["angle"]))

    if angle_changed and state["running"] and not state["landed"]:
        state["speed_index"] = 0

        current_state = np.array([
            state["x_sim"],
            state["y_sim"],
            state["vx_sim"],
            state["vy_sim"]
        ])

        if prediction_timer >= 0.5 and not prediction_running:

            prediction_timer = 0.0
            prediction_running = True

            current_copy = current_state.copy()

            prediction_thread = threading.Thread(
                target=run_prediction_thread,
                args=(state["t_sim"], current_copy, state["angle"]),
                daemon=True
            )
            prediction_thread.start()




    # ------------------ UPDATE ------------------
    if (
        state["running"]
        and not state["landed"]
        and not state["melted"]
        and not state["dead"]
    ):
        state["t_sim"] += dt
        vx_prev = state["vx_sim"]
        vy_prev = state["vy_sim"]

        current_state = np.array([
            state["x_sim"],
            state["y_sim"],
            state["vx_sim"],
            state["vy_sim"]
        ])

        new_state = step_physics(state["t_sim"],current_state, dt, state["angle"])
        state["x_sim"] = new_state[0]
        state["y_sim"] = new_state[1]
        state["vx_sim"] = new_state[2]
        state["vy_sim"] = new_state[3]
        state["vx_rel"] = new_state[4]
        state["vy_rel"] = new_state[5]
        state["cloud_offset"] -= (state["vy_sim"] * dt / METERS_PER_PIXEL) * 0.0001
        current_state = np.array([
            state["x_sim"],
            state["y_sim"],
            state["vx_sim"],
            state["vy_sim"]
        ])


        # ---- altitude ----
        r_total = math.sqrt(state["x_sim"]**2 + state["y_sim"]**2)

        prev_alt = state["alt_sim"]
        state["alt_sim"] = r_total - r_earth


        # --- Cap speed below 100 km ---
        if state["alt_sim"] < 100000:
            if SPEED_LEVELS[state["speed_index"]] > 20:
                state["speed_index"] = SPEED_LEVELS.index(20)
        # 2. CALCULATE G-FORCE
        # A. Total Kinematic Acceleration (dv/dt)
        ax_total = (state["vx_sim"] - vx_prev) / dt
        ay_total = (state["vy_sim"] - vy_prev) / dt
        
        # B. Gravity Acceleration at current position (The "Freefall" part)
        # We subtract this because astronauts don't "feel" gravity in orbit.
        r_sq = state["x_sim"]**2 + state["y_sim"]**2
        r_mag = math.sqrt(r_sq)
        grav_mag = (G * me) / r_sq
        gx = -state["x_sim"] / r_mag * grav_mag
        gy = -state["y_sim"] / r_mag * grav_mag
        
        # C. "Felt" Acceleration (Aerodynamic Drag/Lift)
        ax_felt = ax_total - gx
        ay_felt = ay_total - gy
        
        # Convert to Gs (1 G = 9.81 m/s^2)
        # We ignore Gs if we just landed (prevent frame 1 spike)
        if state["alt_sim"] > 0:
            if state["alt_sim"] < 100:
                state["g_force"] = 1.0
            else:
                state["g_force"] = math.sqrt(ax_felt**2 + ay_felt**2) / 9.81
        else:
            state["g_force"] = 0

        # 3. "10 Gs for 10 Seconds" LOGIC
        if state["g_force"] >10.0:
            state["g_timer"] += dt
        else:
            state["g_timer"] = 0 # Reset if they recover

        if state["g_timer"] > 10.0:
            state["dead"] = True

        # 1. Instant failure if > 15G
        if state["g_force"] > 15.0:
            state["dead"] = True


        # ---- Mach calculation ----
        v = math.sqrt(state["vx_sim"]**2 + state["vy_sim"]**2)

        T_air = temp(state["alt_sim"])
        if T_air is None:
            T_air = 200.0

        gamma = 1.4
        R_air = 287.0
        v_sound = math.sqrt(gamma * R_air * T_air)

        state["mach_sim"] = v / v_sound if v_sound > 0 else 0
        # Drogue deployment logic


        if state["alt_sim"] <= 0:
            state["landed"] = True

        # ------------------ DRAW ------------------
    angle_deg = visual_angle_local(state["vx_rel"], state["vy_rel"], state["x_sim"],state["y_sim"])

    if camera_mode == CAM_VIEW1:
# -------- DROGUES --------



        draw_sky_gradient(screen, state["alt_sim"])
        draw_ground_flat(state)
        draw_clouds(state)


        capsule_rot = pygame.transform.rotate(capsuleImage_raw, angle_deg+state["angle"] )
        capsuleRect = capsule_rot.get_rect(center=(CX, CY))

        screen.blit(capsule_rot, capsuleRect)

        if 2700 < state["alt_sim"] < 7600 and not state["melted"] and not state["landed"]:
            if not state["drogue_played"]:
                drogue_channel.play(drogue_sound)
                state["drogue_played"] = True

            start_x = capsuleRect.midtop[0] - 3
            start_y = capsuleRect.midtop[1] + 7

            start_pos = (start_x, start_y)
            end_pos = (start_x, start_y - 20)

            drogue_rot = pygame.transform.rotate(drogueImage, angle_deg + 180)

            drogue_rect = drogue_rot.get_rect()
            drogue_rect.centerx = capsuleRect.centerx
            drogue_rect.bottom = end_pos[1] + 25

            screen.blit(drogue_rot, drogue_rect)


        # -------- MAIN PARACHUTES --------
        if 1 < state["alt_sim"] <= 2600 and not state["melted"] and not state["landed"]:

            if not state["main_played"]:
                drogue_channel.play(drogue_sound)
                state["main_played"] = True

            main_rot = pygame.transform.rotate(mainImage, angle_deg + 180)

            main_rect = main_rot.get_rect()
            main_rect.centerx = capsuleRect.centerx

            screen.blit(main_rot, main_rect)


        


    else:
        screen.blit(bgImage_view2, (0, 0))

        # -------- MAP VIEW 2 (KSP-style) --------
        cx, cy = WIDTH // 2, HEIGHT // 2

        # ----- Earth image -----
        earth_scale = int(2 * EARTH_RADIUS * zoom_scale)

        earth_img_scaled = pygame.transform.smoothscale(
            earthImage,
            (earth_scale, earth_scale)
        )

        # 🔥 ADD THIS LINE (rotate AFTER scaling)
        earth_img_rotated = pygame.transform.rotate(
            earth_img_scaled,
            earth_angle
        )

        earth_rect = earth_img_rotated.get_rect()

        if zoom_scale == ZOOM_NORMAL:
            earth_rect.center = (cx, cy)
        else:
            earth_rect.center = (
                cx - state["x_sim"] * zoom_scale,
                cy + state["y_sim"] * zoom_scale
            )

        screen.blit(earth_img_rotated, earth_rect)

        # ----- Capsule position relative to Earth center -----
        # ----- Capsule image (map view: small + transparent) -----

        # scale capsule smaller than CAM_VIEW1
        MAP_CAPSULE_SCALE = 0.45   # tweak: 0.3–0.6 is a good range

        cap_w = int(capsuleImage_raw.get_width() * MAP_CAPSULE_SCALE)
        cap_h = int(capsuleImage_raw.get_height() * MAP_CAPSULE_SCALE)

        capsule_map = pygame.transform.smoothscale(
            capsuleImage_raw,
            (cap_w, cap_h)
        ).copy()

        # make it semi-transparent
        capsule_map.set_alpha(160)   # 0 = invisible, 255 = opaque

        # position relative to Earth center (world origin)
        if zoom_scale == ZOOM_NORMAL:
            capsule_x = cx + state["x_sim"] * zoom_scale
            capsule_y = cy - state["y_sim"] * zoom_scale
        else:
            capsule_x = cx
            capsule_y = cy


        capsule_rect = capsule_map.get_rect(
            center=(int(capsule_x), int(capsule_y))
        )

        screen.blit(capsule_map, capsule_rect)
        with prediction_lock:
            pred_x_copy = list(state["pred_x"])
            pred_y_copy = list(state["pred_y"])

        points = []
        STEP = 20
        length = min(len(pred_x_copy), len(pred_y_copy))

        for i in range(0, length, STEP):

            if zoom_scale == ZOOM_NORMAL:
                px = cx + pred_x_copy[i] * zoom_scale
                py = cy - pred_y_copy[i] * zoom_scale
            else:
                px = cx + (pred_x_copy[i] - state["x_sim"]) * zoom_scale
                py = cy - (pred_y_copy[i] - state["y_sim"]) * zoom_scale

            if math.isfinite(px) and math.isfinite(py):
                points.append((int(px), int(py)))

        if len(points) >= 2:
            pygame.draw.lines(screen, (0, 255, 255), False, points, 1)


    if not state["running"] and len(state["click_points"]) == 2:
        draw_button()

    else:

            
            
            
        if (not state["landed"] and not state["melted"]and not state["dead"]):
            update_thermal(state, dt)
            state["temp"] = min(1.0, state["Ts"] / T_surface_max)
            


        if camera_mode == CAM_VIEW1 and not state["melted"] and not state["landed"]:
            draw_flame(state["q_conv"], state["alt_sim"], state["mach_sim"], capsuleRect, angle_deg+180)

        if state["melted"]:

            if camera_mode == CAM_VIEW1:
                draw_fireball(capsuleRect, state["temp"])
            else:
                draw_fireball(capsule_rect, state["temp"])


        draw_text(f"Altitude: {int(state['alt_sim'] / 1000)} km", 20, 20)
        draw_text(f"Temp_surface: {int(state['Ts'] ) } K", 20, 50)
        draw_text(f"Shield mass: {state['ms']:.1f} kg", 20, 80)
        draw_text(f" Absolute Speed: {np.sqrt(state['vx_sim']**2 + state["vy_sim"]**2):.1f} m/s", 20, 110)
        draw_text(f" Relative Speed: {np.sqrt(state['vx_rel']**2 + state["vy_rel"]**2):.1f} m/s", 20, 140)

        draw_text(f"Time(s): {state['t_sim']:.1f} s", 20, 170)

        angle_display = angle_deg % 360
        # --- G-FORCE UI (Positioned at y=270, below Angle) ---
        
        # Turn RED if in danger
        if state["g_force"] > 10.0:
            text_color = (255, 50, 50) # Red
            # Show the countdown timer
            draw_text(f"WARNING: OVER G! {10.0 - state['g_timer']:.1f}s", 20, 300)
        else:
            text_color = (255, 255, 255) # White

        # Draw the G-Meter
        g_surf = font.render(f"G-Force: {state['g_force']:.1f} G", True, text_color)
        screen.blit(g_surf, (20, 270))

        # --- GAME OVER SCREEN (If dead) ---
        if state["dead"]:
            msg = big_font.render("CREW FATALITY: G-LOC", True, (255, 0, 0))
            sub = font.render("Limit Exceeded >15G or 10s >10G", True, (255, 200, 200))
            
            # Center on screen
            screen.blit(msg, msg.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
            screen.blit(sub, sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 50)))
            
            draw_text("Click RESET to try again", 20, HEIGHT//2 + 100)
        draw_text(f"Angle: {state['angle']:.1f}°", 20, 240)


        
        if state["landed"]:
            crash_text = big_font.render("Landed", True, (255, 80, 80))
            screen.blit(crash_text, crash_text.get_rect(center=(WIDTH//2, HEIGHT//2)))
            draw_text("Click to restart", 20,  HEIGHT//2 + 50)

        if state["melted"]:

            text = big_font.render("YOU MELTED", True, (255, 100, 0))
            screen.blit(text, text.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
            draw_text("Click to restart", 20, HEIGHT//2 + 50)
    draw_view_button()
    draw_speed_control()
    if camera_mode == CAM_VIEW2:
        # ---- Draw saved click points ----
        for px, py in state["click_points"]:

            if zoom_scale == ZOOM_NORMAL:
                sx = WIDTH//2 + px * zoom_scale
                sy = HEIGHT//2 - py * zoom_scale
            else:
                sx = WIDTH//2 + (px - state["x_sim"]) * zoom_scale
                sy = HEIGHT//2 - (py - state["y_sim"]) * zoom_scale

            pygame.draw.circle(screen, (255, 0, 0), (int(sx), int(sy)), 5)

        draw_zoom_button()
    if state["running"]:
        draw_reset_button()
    # -------- Jet Sound Volume From Heat Flux --------
# -------- Jet Sound Volume From Heat Flux --------
# -------- Smooth Jet Sound Volume --------
# -------- Smooth Jet Sound Volume --------
# -------- Smooth Jet Sound Volume --------
        # -------- HARD STOP IF DEAD / LANDED / MELTED --------
    if state["melted"] or state["landed"] or state["dead"]:
        jet_channel.stop()
        drogue_channel.stop()
        state["jet_intensity"] = 0.0

    else:
        # -------- Smooth Jet Sound Volume --------
        sim_alive = (
            state["running"]
            and not state["melted"]
            and not state["landed"]
            and not state["dead"]
        )

        reentry_active = (
            sim_alive
            and state["alt_sim"] <= 120000
            and state["mach_sim"] >= 3
        )

        if reentry_active:
            if not jet_channel.get_busy():
                jet_channel.play(jet_sound, loops=-1)

            Q_REF = 20000
            raw_intensity = min(1.0, state["q_conv"] / Q_REF)

            smoothing = 0.05
            state["jet_intensity"] += smoothing * (raw_intensity - state["jet_intensity"])

            jet_channel.set_volume(state["jet_intensity"])

        else:
            state["jet_intensity"] = 0.0
            jet_channel.stop()





    pygame.display.flip()
pygame.quit()