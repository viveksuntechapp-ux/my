"""Renderer for 'Blaupunkt Front / Reverse View Camera (BC DH3.1 AHD)'.

  python3 render.py still OUTDIR t1 t2 ...     -> preview JPGs
  python3 render.py full  OUTDIR [from to name] -> silent H.264 video

Footage covers box / hero / table / unboxing / presenter. Everything the script
asks for that was not filmed (parking, blind spots, 170 deg view, temperature,
rain, white balance) is built here as animated graphics.
"""
import os
import sys
import subprocess
import time

from core import *  # noqa: F401,F403

GREY = (120, 120, 128)
RED = (60, 60, 230)
GREEN = (110, 215, 80)
SKY = (255, 200, 110)
COLD = (250, 190, 90)


def idx(t0):
    return next(i for i, s in enumerate(SHOTS) if abs(s["t0"] - t0) < 1e-6)


# ====================================================================== top-down car (from the combo/coax reels)
CAB = (520, 340, 1250, 780)
SEATS_F = [(1040, 450), (1040, 670)]
SEATS_R = [(665, 450), (665, 560), (665, 670)]

def rrect_pts(x0, y0, x1, y1, rl, rr):
    """Rounded rectangle with left radius rl and right radius rr (car nose = right)."""
    pts = []
    for (cx, cy, r, a0) in ((x1 - rr, y0 + rr, rr, -90), (x1 - rr, y1 - rr, rr, 0),
                            (x0 + rl, y1 - rl, rl, 90), (x0 + rl, y0 + rl, rl, 180)):
        for k in range(13):
            a = math.radians(a0 + 90 * k / 12)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return (np.array(pts) * 16).astype(np.int32)


def fpoly(img, pts, col):
    cv2.fillPoly(img, [pts], col, cv2.LINE_AA, SH)


def spoly(img, pts, col, th):
    cv2.polylines(img, [pts], True, col, th, cv2.LINE_AA, SH)


def C(x, y):
    return (int(x * 16), int(y * 16))


@functools.lru_cache(None)
def car_base():
    img = np.zeros((H, W, 3), np.uint8)
    # backdrop: dark radial + blueprint grid
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.52) / H) ** 2)
    bg = np.clip(1 - rad * 1.25, 0, 1)
    for ch, (lo, hi) in enumerate(((16, 46), (14, 36), (12, 30))):
        img[:, :, ch] = (lo + (hi - lo) * bg).astype(np.uint8)
    grid = img.copy()
    for x in range(0, W, 60):
        cv2.line(grid, (x, 0), (x, H), (60, 52, 46), 1)
    for y in range(0, H, 60):
        cv2.line(grid, (0, y), (W, y), (60, 52, 46), 1)
    img = cv2.addWeighted(img, 0.55, grid, 0.45, 0)
    # floor shadow
    sh = np.zeros((H, W), np.uint8)
    fpoly(sh, rrect_pts(330, 300, 1640, 870, 120, 170), 255)
    sh = cv2.GaussianBlur(sh, (0, 0), 28).astype(np.float32) / 255
    img = (img * (1 - 0.6 * sh[..., None])).astype(np.uint8)
    # wheels
    for wx in (470, 1390):
        for wy in (262, 818):
            cv2.rectangle(img, C(wx, wy), C(wx + 130, wy + 40), (24, 24, 26), -1, cv2.LINE_AA, SH)
            cv2.rectangle(img, C(wx, wy), C(wx + 130, wy + 40), (70, 70, 74), 2, cv2.LINE_AA, SH)
    # mirrors
    for my, d in ((262, -1), (858, 1)):
        p = np.array([(1290, my), (1325, my + d * 34), (1350, my + d * 34), (1340, my)]) * 16
        fpoly(img, p.astype(np.int32), (58, 58, 64))
    # body
    body = rrect_pts(310, 280, 1610, 840, 110, 170)
    fpoly(img, body, (44, 46, 52))
    inner = rrect_pts(330, 298, 1592, 822, 96, 155)
    spoly(img, inner, (70, 72, 80), 2)
    spoly(img, body, (190, 192, 200), 4)
    # hood creases + bumper lines
    for dy in (-130, 130):
        cv2.line(img, C(1380, 560 + dy * 0.9), C(1575, 560 + dy * 0.75), (80, 82, 90), 3, cv2.LINE_AA, SH)
    cv2.line(img, C(345, 400), C(345, 720), (80, 82, 90), 3, cv2.LINE_AA, SH)
    # headlights / tail lights
    for y in (318, 802):
        cv2.ellipse(img, C(1560, y), (40 * 16, 14 * 16), 0, 0, 360, (210, 230, 240), -1, cv2.LINE_AA, SH)
        cv2.rectangle(img, C(318, y - 22), C(334, y + 22), (40, 40, 200), -1, cv2.LINE_AA, SH)
    # glass
    ws = np.array([(1255, 340), (1350, 372), (1350, 748), (1255, 780)]) * 16
    fpoly(img, ws.astype(np.int32), (78, 66, 52))
    rw = np.array([(518, 340), (462, 372), (462, 748), (518, 780)]) * 16
    fpoly(img, rw.astype(np.int32), (78, 66, 52))
    # cabin cut-away
    cab = rrect_pts(*CAB, 46, 30)
    fpoly(img, cab, (30, 31, 35))
    spoly(img, cab, (96, 98, 108), 3)
    # dashboard
    cv2.rectangle(img, C(1172, 356), C(1232, 764), (52, 54, 60), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(1150, 450), 34 * 16, (64, 66, 72), 6, cv2.LINE_AA, SH)  # steering
    # seats
    for (x, y) in SEATS_F:
        p = rrect_pts(x - 70, y - 62, x + 70, y + 62, 30, 22)
        fpoly(img, p, (56, 58, 66)); spoly(img, p, (84, 86, 96), 2)
        cv2.rectangle(img, C(x - 82, y - 52), C(x - 66, y + 52), (66, 68, 76), -1, cv2.LINE_AA, SH)
    p = rrect_pts(600, 372, 740, 748, 34, 24)
    fpoly(img, p, (56, 58, 66)); spoly(img, p, (84, 86, 96), 2)
    for y in (505, 615):
        cv2.line(img, C(610, y), C(730, y), (40, 42, 48), 3, cv2.LINE_AA, SH)
    # doors split lines
    for x in (880, 1240):
        cv2.line(img, C(x, 286), C(x, 318), (120, 122, 132), 3, cv2.LINE_AA, SH)
        cv2.line(img, C(x, 802), C(x, 834), (120, 122, 132), 3, cv2.LINE_AA, SH)
    return img


def glow_add(img, lay, k=1.1):
    g = cv2.GaussianBlur(cv2.resize(lay, (W // 4, H // 4)), (0, 0), 6)
    cv2.add(img, lay, dst=img)
    cv2.add(img, cv2.convertScaleAbs(cv2.resize(g, (W, H)), alpha=k), dst=img)


def paste(img, spr, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    """Composite a BGRA sprite onto a BGR canvas, centred, with scale/rotation."""
    if alpha <= 0.003:
        return
    h, w = spr.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
    M[0, 2] += cx - w / 2; M[1, 2] += cy - h / 2
    warped = cv2.warpAffine(spr, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    a = warped[:, :, 3:4].astype(np.float32) / 255 * alpha
    ys, xs = np.where(warped[:, :, 3] > 0)
    if len(ys) == 0:
        return
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    roi = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = (roi * (1 - a[y0:y1, x0:x1]) + warped[y0:y1, x0:x1, :3] * a[y0:y1, x0:x1]).astype(np.uint8)


@functools.lru_cache(None)
def backdrop(tint=(1.0, 1.0, 1.0)):
    img = np.zeros((H, W, 3), np.uint8)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.5) / H) ** 2)
    bg = np.clip(1 - rad * 1.25, 0, 1)
    for ch, (lo, hi) in enumerate(((16, 46), (14, 36), (12, 30))):
        img[:, :, ch] = np.clip((lo + (hi - lo) * bg) * tint[ch], 0, 255).astype(np.uint8)
    grid = img.copy()
    for x in range(0, W, 60):
        cv2.line(grid, (x, 0), (x, H), (60, 52, 46), 1)
    for y in range(0, H, 60):
        cv2.line(grid, (0, y), (W, y), (60, 52, 46), 1)
    return cv2.addWeighted(img, 0.6, grid, 0.4, 0)




# ====================================================================== car sprite + parking lot
CAR_K = 0.5


@functools.lru_cache(None)
def car_sprite(tint=None):
    """Top-down car (nose to the right) as a BGRA sprite at CAR_K scale."""
    img = car_base().copy()
    m = np.zeros((H, W), np.uint8)
    fpoly(m, rrect_pts(310, 280, 1610, 840, 110, 170), 255)
    for wx in (470, 1390):
        for wy in (262, 818):
            cv2.rectangle(m, C(wx, wy), C(wx + 130, wy + 40), 255, -1, cv2.LINE_AA, SH)
    for my, d in ((262, -1), (858, 1)):
        p = np.array([(1290, my), (1325, my + d * 34), (1350, my + d * 34), (1340, my)]) * 16
        fpoly(m, p.astype(np.int32), 255)
    if tint is not None:   # parked neighbours: recolour the body, hide the cut-away cabin
        body = np.zeros((H, W), np.uint8)
        fpoly(body, rrect_pts(310, 280, 1610, 840, 110, 170), 255)
        roof = np.zeros((H, W), np.uint8)
        fpoly(roof, rrect_pts(*CAB, 46, 30), 255)
        col = np.full_like(img, tint)
        shade = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)[..., None] / 60.0
        rec = np.clip(col * (0.55 + 0.45 * shade), 0, 255).astype(np.uint8)
        img = np.where(body[..., None] > 0, rec, img)
        rf = np.clip(np.array(tint) * 0.8, 0, 255).astype(np.uint8)
        img[roof > 0] = rf
        cv2.polylines(img, [rrect_pts(*CAB, 46, 30)], True, tuple(int(v * 1.15) for v in tint), 3, cv2.LINE_AA, SH)
    crop = (290, 240, 1630, 880)
    spr = np.dstack([img, m])[crop[1]:crop[3], crop[0]:crop[2]]
    return cv2.resize(spr, None, fx=CAR_K, fy=CAR_K, interpolation=cv2.INTER_AREA)


CAR_HALF = 650 * CAR_K          # centre -> bumper
MIRROR = (180, 149)             # mirror offset from car centre (x, +/-y) at CAR_K


def car_shadow(img, cx, cy):
    sh = np.zeros((H, W), np.uint8)
    fpoly(sh, rrect_pts(cx - CAR_HALF - 10, cy - 150, cx + CAR_HALF + 14, cy + 165, 60, 80), 255)
    sh = cv2.GaussianBlur(sh, (0, 0), 18).astype(np.float32) / 255
    img[:] = (img * (1 - 0.55 * sh[..., None])).astype(np.uint8)


@functools.lru_cache(None)
def lot_base():
    rng = np.random.default_rng(7)
    n = rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
    n = cv2.resize(cv2.GaussianBlur(n, (0, 0), 1.2), (W, H)) * 6 + rng.normal(0, 3, (H, W)).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - H * 0.5) / H) ** 2)
    base = 54 - rad * 34 + n
    img = np.dstack([base + 2, base + 1, base]).clip(0, 255).astype(np.uint8)
    # wall / kerb on the left with hazard stripes
    cv2.rectangle(img, (0, 0), (150, H), (92, 94, 98), -1)
    cv2.rectangle(img, (150, 0), (172, H), (60, 62, 66), -1)
    for y in range(-60, H + 60, 90):
        p = np.array([(150, y), (172, y + 22), (172, y + 67), (150, y + 45)], np.int32)
        cv2.fillPoly(img, [p], (40, 190, 235))
    # parking bay lines (tight bays above and below)
    for y in (372, 708):
        cv2.line(img, C(172, y), C(1000, y), (225, 225, 225), 6, cv2.LINE_AA, SH)
    for y in (38, 1042):
        cv2.line(img, C(172, y), C(1000, y), (200, 200, 200), 6, cv2.LINE_AA, SH)
    # lane arrows on the right
    for y in (300, 780):
        p = np.array([(1680, y - 26), (1760, y - 26), (1760, y - 52), (1830, y), (1760, y + 52), (1760, y + 26),
                      (1680, y + 26)]) * 16
        cv2.fillPoly(img, [p.astype(np.int32)], (150, 150, 152), cv2.LINE_AA, SH)
    # parked neighbours
    for cy, tint in ((205, (150, 92, 52)), (875, (70, 70, 165))):
        car_shadow(img, 640, cy)
        paste(img, car_sprite(tint), 640, cy)
    return img


# ---- objects that hide in the blind spots (top-down glyphs)
def pole(img, c, k=1.0):
    x, y = c
    cv2.ellipse(img, C(x + 14 * k, y + 16 * k), (int(30 * k * 16), int(26 * k * 16)), 0, 0, 360, (26, 26, 28), -1,
                cv2.LINE_AA, SH)
    for r, col in ((28, (30, 30, 30)), (24, (40, 200, 245)), (16, (30, 30, 30)), (10, (40, 200, 245))):
        cv2.circle(img, C(x, y), int(r * k * 16), col, -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - 6 * k, y - 6 * k), int(4 * k * 16), (230, 240, 250), -1, cv2.LINE_AA, SH)


def child(img, c, k=1.0):
    x, y = c
    cv2.ellipse(img, C(x + 10 * k, y + 14 * k), (int(40 * k * 16), int(26 * k * 16)), 0, 0, 360, (26, 26, 28), -1,
                cv2.LINE_AA, SH)
    cv2.ellipse(img, C(x, y), (int(38 * k * 16), int(22 * k * 16)), 90, 0, 360, (70, 90, 225), -1, cv2.LINE_AA, SH)
    for d in (-1, 1):
        cv2.circle(img, C(x - 4 * k, y + d * 34 * k), int(9 * k * 16), (120, 160, 205), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(17 * k * 16), (30, 34, 40), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - 4 * k, y - 4 * k), int(6 * k * 16), (70, 76, 84), -1, cv2.LINE_AA, SH)


def bike(img, c, k=1.0):
    """Motorbike crossing vertically (top-down)."""
    x, y = c
    cv2.ellipse(img, C(x + 14 * k, y + 14 * k), (int(26 * k * 16), int(92 * k * 16)), 0, 0, 360, (26, 26, 28), -1,
                cv2.LINE_AA, SH)
    for dy in (-70, 70):
        cv2.ellipse(img, C(x, y + dy * k), (int(9 * k * 16), int(24 * k * 16)), 0, 0, 360, (20, 20, 22), -1,
                    cv2.LINE_AA, SH)
    cv2.ellipse(img, C(x, y), (int(20 * k * 16), int(62 * k * 16)), 0, 0, 360, (60, 60, 210), -1, cv2.LINE_AA, SH)
    cv2.line(img, C(x - 34 * k, y - 44 * k), C(x + 34 * k, y - 44 * k), (200, 200, 205), int(6 * k), cv2.LINE_AA, SH)
    cv2.ellipse(img, C(x, y + 6 * k), (int(24 * k * 16), int(20 * k * 16)), 0, 0, 360, (150, 110, 60), -1,
                cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y - 6 * k), int(17 * k * 16), (40, 40, 44), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - 5 * k, y - 11 * k), int(6 * k * 16), (120, 120, 128), -1, cv2.LINE_AA, SH)


LOT_CAR = (1000, 540)
OBJ = {"pole": (470, 455), "child": (520, 640), "bike": (1530, 520)}


def zone_poly(cx, cy, side):
    """Blind-spot trapezoid off the rear (side=-1) or front (side=+1) bumper."""
    bx = cx + side * (CAR_HALF + 6)
    return np.array([(bx, cy - 125), (bx + side * 380, cy - 215), (bx + side * 380, cy + 215), (bx, cy + 125)],
                    np.float32)


def tint_poly(img, pts, col, a, feather=10):
    if a <= 0.003:
        return
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [(pts * 16).astype(np.int32)], 255, cv2.LINE_AA, SH)
    if feather:
        m = cv2.GaussianBlur(m, (0, 0), feather)
    x0, y0 = np.maximum(pts.min(0).astype(int) - 3 * feather - 2, 0)
    x1, y1 = np.minimum(pts.max(0).astype(int) + 3 * feather + 2, (W, H))
    mm = m[y0:y1, x0:x1].astype(np.float32)[..., None] / 255 * a
    roi = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = (roi * (1 - mm) + np.array(col, np.float32) * mm).astype(np.uint8)


def fan_pts(c, r, a_mid, span, n=48):
    pts = [c]
    for k in range(n + 1):
        a = math.radians(a_mid - span / 2 + span * k / n)
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return np.array(pts, np.float32)


def dashed(img, a, b, col, th, dash=18, gap=12, phase=0.0):
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    s = -phase % (dash + gap) - (dash + gap)
    while s < L:
        s0, s1 = max(s, 0), min(s + dash, L)
        if s1 > s0:
            cv2.line(img, C(a[0] + ux * s0, a[1] + uy * s0), C(a[0] + ux * s1, a[1] + uy * s1), col, th, cv2.LINE_AA, SH)
        s += dash + gap


def ring(img, c, r, col, th=4):
    cv2.circle(img, C(*c), int(r * 16), col, th, cv2.LINE_AA, SH)


def lot_canvas(sh, t):
    mode = sh["mode"]
    T0 = sh["t0"]
    img = lot_base().copy()
    cx, cy = LOT_CAR
    if mode == "park":                                  # reversing in, can't see behind or ahead
        cx = lerp(1260, 1060, e_inout(prog(t, T0, 2.4)))
    rear_x = cx - CAR_HALF
    lay = np.zeros_like(img)
    # objects
    show = {"pole": 8.95, "child": 9.55, "bike": 10.15} if mode != "park" else {"pole": 0, "child": 0, "bike": 0}
    k_obj = {}
    for name, ts in show.items():
        if mode == "park" or t >= ts:
            k_obj[name] = 1.0 if mode != "zones" else e_back(prog(t, ts, 0.3)) if prog(t, ts, 0.3) < 1 else 1.0
    # blind-spot zones
    if mode in ("zones", "mirror", "cam"):
        pulse = 0.5 + 0.5 * math.sin((t - T0) * 7)
        az = (0.22 + 0.10 * pulse) * (clamp((t - 8.75) / 0.4) if mode == "zones" else 1)
        if mode == "cam":
            az *= 1 - clamp((t - 14.2) / 0.8) * 0.8
        for side in (-1, 1):
            tint_poly(img, zone_poly(cx, cy, side), RED, az, 6)
            zp = zone_poly(cx, cy, side)
            for a_, b_ in ((zp[1], zp[2]),):
                dashed(img, a_, b_, (90, 90, 240), 3, phase=(t - T0) * 60)
    for name, k in k_obj.items():
        if mode == "park":
            break
        {"pole": pole, "child": child, "bike": bike}[name](img, OBJ[name], max(k, 0.01))
    if mode == "park":                                  # fog of uncertainty
        for side, x0 in ((-1, 172), (1, cx + CAR_HALF + 10)):
            x1 = rear_x - 8 if side < 0 else W
            fog = np.zeros((H, W), np.float32)
            cv2.rectangle(fog, (int(x0), 120), (int(x1), 960), 1.0, -1)
            fog = cv2.GaussianBlur(fog, (0, 0), 40)
            n = 0.75 + 0.1 * math.sin(t * 3)
            img[:] = (img * (1 - n * fog[..., None]) + np.array((20, 18, 16)) * n * fog[..., None]).astype(np.uint8)
        # reverse lights
        for d in (-1, 1):
            g = fan_pts((rear_x, cy + d * 110), 260, 180 + d * 8, 40)
            tint_poly(img, g, (235, 240, 245), 0.16, 20)
    car_shadow(img, cx, cy)
    paste(img, car_sprite(), cx, cy)
    if mode == "park":
        for d in (-1, 1):                                   # glowing tail lamps
            cv2.circle(lay, C(rear_x + 6, cy + d * 128), 14 * 16, (60, 60, 255), -1, cv2.LINE_AA, SH)
    if mode == "mirror":                                # what the mirrors and windscreen actually see
        p = prog(t, 11.4, 0.5)
        for d in (-1, 1):
            m = (cx + MIRROR[0], cy + d * MIRROR[1])
            pts = np.array([m, (m[0] - 720, m[1] + d * 300), (m[0] - 420, m[1] + d * 520)], np.float32)
            pts[1:] = m + (pts[1:] - m) * e_out3(p)
            tint_poly(img, pts, SKY, 0.30 * clamp(p * 2), 4)
            dashed(img, m, pts[1], SKY, 3, phase=(t - 11.25) * 60)
        drv = (cx + 70, cy - 55)
        hood = cx + CAR_HALF
        q = e_out3(prog(t, 11.7, 0.5))
        if q > 0:
            pts = np.array([(hood + 230, cy - 260), (hood + 230 + 400 * q, cy - 380), (hood + 230 + 400 * q, cy + 380),
                            (hood + 230, cy + 260)], np.float32)
            tint_poly(img, pts, SKY, 0.22, 4)
            dashed(img, drv, (hood + 230, cy - 260), SKY, 2, phase=(t - 11.25) * 50)
            dashed(img, drv, (hood + 230, cy + 260), SKY, 2, phase=(t - 11.25) * 50)
    if mode == "cam":                                   # camera cones clear the blind spots
        for side, ts in ((-1, 13.95), (1, 14.9)):
            p = e_out3(prog(t, ts, 0.7))
            if p <= 0:
                continue
            cam = (cx + side * (CAR_HALF + 2), cy)
            span = lerp(20, 170, p)
            fan = fan_pts(cam, lerp(120, 470, p), 0 if side > 0 else 180, span)
            tint_poly(img, fan, GREEN, 0.22, 3)
            for kk in range(1, 4):
                r = 470 * p * kk / 3.6
                cv2.ellipse(lay, C(*cam), (int(r * 16), int(r * 16)), 0, (0 if side > 0 else 180) - span / 2,
                            (0 if side > 0 else 180) + span / 2, (40, 110, 30), 2, cv2.LINE_AA, SH)
            for d in (-1, 1):
                a = math.radians((0 if side > 0 else 180) + d * span / 2)
                cv2.line(lay, C(*cam), C(cam[0] + 470 * p * math.cos(a), cam[1] + 470 * p * math.sin(a)),
                         (70, 170, 50), 3, cv2.LINE_AA, SH)
            cv2.circle(img, C(*cam), 15 * 16, (30, 30, 34), -1, cv2.LINE_AA, SH)
            cv2.circle(img, C(*cam), 8 * 16, (240, 190, 90), -1, cv2.LINE_AA, SH)
            ring(lay, cam, 22 + 10 * math.sin(t * 9), (60, 170, 40), 3)
        for name, ts in (("pole", 14.35), ("child", 14.55), ("bike", 15.3)):
            if t >= ts:
                r = 62 if name != "bike" else 100
                ring(lay, OBJ[name], r * (1 + 0.25 * math.exp(-(t - ts) / 0.12)), (90, 230, 70), 5)
    glow_add(img, lay, 1.0)
    return img


# ====================================================================== FOV: 170 degree wide angle
FOV_C = (960, 900)


def cam_icon(img, c, r=70):
    x, y = c
    cv2.circle(img, C(x + 8, y + 12), int(r * 1.05 * 16), (12, 12, 14), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 16), (40, 40, 44), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 16), (120, 120, 128), 3, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 0.62 * 16), (22, 22, 24), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 0.40 * 16), (120, 70, 30), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 0.24 * 16), (200, 140, 60), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - r * 0.15, y - r * 0.15), int(r * 0.09 * 16), (250, 240, 230), -1, cv2.LINE_AA, SH)


def fov_canvas(sh, t):
    img = backdrop().copy()
    lay = np.zeros_like(img)
    p = e_out3(prog(t, 46.45, 0.9))
    span = lerp(30, 170, p)
    R = 700
    fan = fan_pts(FOV_C, R, -90, span)
    tint_poly(img, fan, (90, 200, 255), 0.16, 4)
    for kk in range(1, 6):
        r = R * kk / 5
        cv2.ellipse(lay, C(*FOV_C), (int(r * 16), int(r * 16)), 0, -90 - span / 2, -90 + span / 2,
                    (40, 70, 110), 2, cv2.LINE_AA, SH)
    for k in range(-8, 9):
        a = math.radians(-90 + span / 2 * k / 8.5)
        cv2.line(lay, C(*FOV_C), C(FOV_C[0] + R * math.cos(a), FOV_C[1] + R * math.sin(a)), (30, 50, 80), 1,
                 cv2.LINE_AA, SH)
    for d in (-1, 1):
        a = math.radians(-90 + d * span / 2)
        cv2.line(lay, C(*FOV_C), C(FOV_C[0] + R * math.cos(a), FOV_C[1] + R * math.sin(a)), (60, 160, 245), 5,
                 cv2.LINE_AA, SH)
    # what sits in the corners: lit up as the view opens
    for name, pos, need in (("bike", (300, 760), 150), ("child", (1620, 770), 150)):
        k = clamp((span - need + 10) / 10)
        if k > 0:
            (bike if name == "bike" else child)(img, pos, 1.25)
            ring(lay, pos, 110 if name == "bike" else 80, tuple(int(v * k) for v in (90, 230, 70)), 5)
    cam_icon(img, FOV_C, 78)
    glow_add(img, lay, 1.1)
    return img


# ====================================================================== TEMP: -20 .. +70
TH_X, TH_TOP, TH_BOT = 640, 230, 780
TMIN, TMAX = -30, 80


def temp_val(t):
    if t < 53.0:
        return 25
    if t < 53.9:
        return lerp(25, -20, e_inout(prog(t, 53.0, 0.9)))
    if t < 54.15:
        return -20
    if t < 55.05:
        return lerp(-20, 70, e_inout(prog(t, 54.15, 0.9)))
    return 70


def temp_col(v):
    if v < 25:
        e = clamp((25 - v) / 45)
        return tuple(int(lerp(a, b, e)) for a, b in zip((60, 150, 245), (255, 190, 80)))
    e = clamp((v - 25) / 45)
    return tuple(int(lerp(a, b, e)) for a, b in zip((60, 150, 245), (50, 60, 235)))


def ty(v):
    return lerp(TH_BOT, TH_TOP, (v - TMIN) / (TMAX - TMIN))


def snowflake(img, c, r, col, th=6, rot=0.0):
    for k in range(6):
        a = math.radians(rot + k * 60)
        e = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
        cv2.line(img, C(*c), C(*e), col, th, cv2.LINE_AA, SH)
        for f in (0.55, 0.8):
            m = (c[0] + r * f * math.cos(a), c[1] + r * f * math.sin(a))
            for s in (-1, 1):
                b = a + s * math.radians(40)
                cv2.line(img, C(*m), C(m[0] + r * 0.28 * math.cos(b), m[1] + r * 0.28 * math.sin(b)), col, th - 2,
                         cv2.LINE_AA, SH)


def sun(img, c, r, col, rot=0.0):
    cv2.circle(img, C(*c), int(r * 0.55 * 16), col, -1, cv2.LINE_AA, SH)
    for k in range(10):
        a = math.radians(rot + k * 36)
        cv2.line(img, C(c[0] + r * 0.72 * math.cos(a), c[1] + r * 0.72 * math.sin(a)),
                 C(c[0] + r * math.cos(a), c[1] + r * math.sin(a)), col, 8, cv2.LINE_AA, SH)


def temp_canvas(sh, t):
    img = backdrop().copy()
    lay = np.zeros_like(img)
    v = temp_val(t)
    col = temp_col(v)
    # tube
    w = 46
    cv2.rectangle(img, C(TH_X - w, TH_TOP - 30), C(TH_X + w, TH_BOT + 20), (30, 30, 34), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(TH_X, TH_TOP - 30), w * 16, (30, 30, 34), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(TH_X, TH_BOT + 80), 86 * 16, (30, 30, 34), -1, cv2.LINE_AA, SH)
    for (a, b) in (((TH_X - w, TH_TOP - 30), (TH_X - w, TH_BOT + 20)), ((TH_X + w, TH_TOP - 30), (TH_X + w, TH_BOT + 20))):
        cv2.line(img, C(*a), C(*b), (200, 200, 205), 4, cv2.LINE_AA, SH)
    cv2.ellipse(img, C(TH_X, TH_TOP - 30), (w * 16, w * 16), 0, 180, 360, (200, 200, 205), 4, cv2.LINE_AA, SH)
    cv2.ellipse(img, C(TH_X, TH_BOT + 80), (86 * 16, 86 * 16), 0, -58, 238, (200, 200, 205), 4, cv2.LINE_AA, SH)
    # mercury
    top = ty(v)
    cv2.rectangle(img, C(TH_X - 24, top), C(TH_X + 24, TH_BOT + 40), col, -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(TH_X, top), 24 * 16, col, -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(TH_X, TH_BOT + 80), 66 * 16, col, -1, cv2.LINE_AA, SH)
    cv2.circle(lay, C(TH_X, TH_BOT + 80), 70 * 16, tuple(int(c_ * 0.5) for c_ in col), -1, cv2.LINE_AA, SH)
    # scale
    for val in range(-20, 71, 10):
        y = ty(val)
        big = val in (-20, 0, 70)
        cv2.line(img, C(TH_X + w + 14, y), C(TH_X + w + (52 if big else 34), y), (210, 210, 215), 4 if big else 2,
                 cv2.LINE_AA, SH)
    # operating range bracket
    q = e_out3(prog(t, 55.1, 0.5))
    if q > 0:
        y0, y1 = ty(70), ty(-20)
        ym = (y0 + y1) / 2
        a, b = lerp(ym, y0, q), lerp(ym, y1, q)
        xb = TH_X - w - 40
        for yy_ in (a, b):
            cv2.line(lay, C(xb, yy_), C(xb + 22, yy_), (60, 170, 245), 5, cv2.LINE_AA, SH)
        cv2.line(lay, C(xb, a), C(xb, b), (60, 170, 245), 5, cv2.LINE_AA, SH)
    # cold / hot icons
    kc = clamp((25 - v) / 30)
    kh = clamp((v - 30) / 30)
    if kc > 0:
        snowflake(lay, (1520, 300), 70 * (0.6 + 0.4 * kc), tuple(int(c_ * kc) for c_ in (255, 210, 140)), 7,
                  rot=(t - 53) * 40)
    if kh > 0:
        sun(lay, (1520, 300), 80 * (0.6 + 0.4 * kh), tuple(int(c_ * kh) for c_ in (60, 170, 255)), rot=(t - 54) * 50)
    glow_add(img, lay, 1.2)
    return img


# ====================================================================== scene registry
CANVAS = {"lot": lot_canvas, "fov": fov_canvas, "temp": temp_canvas}


def make_scene(fn):
    def scene(i, t, zmul):
        can = fn(SHOTS[i], t)
        M = shot_matrix(i, t, zmul)
        out = cv2.warpAffine(can, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return finish(out, t, sharpen=False)
    return scene


for _k, _fn in CANVAS.items():
    SCENES[_k] = make_scene(_fn)
def chip(frame, t, ts, te, pos, text, style="orange", size=40, anchor="cc"):
    if not (ts <= t < te):
        return
    sc, al = pop_in(t, ts)
    fo = fade_out(t, te, 0.2)
    blit(frame, pill_sprite(text, "black", size, style, padx=26, pady=12), pos[0], pos[1], anchor,
         scale=sc, alpha=al * fo)


def title(frame, t, ts, te, text, y, size=96, fill="white", glow=False, anchor="cc", x=None):
    if not (ts <= t < te):
        return
    sc, al = pop_in(t, ts)
    fo = fade_out(t, te, 0.2)
    blit(frame, text_sprite(text, "black", size, fill, glow=glow), W / 2 if x is None else x, y, anchor,
         scale=sc * lerp(0.9, 1, fo), alpha=al * fo)


def stamp(frame, t, ts, te, text, y, size=150, fill="orange", x=None):
    """Big slam: drops from 1.6x to 1x with a short squash."""
    if not (ts <= t < te):
        return
    p = prog(t, ts, 0.22)
    s = lerp(1.6, 1.0, e_out3(p)) if p < 1 else 1 + 0.03 * math.exp(-(t - ts - 0.22) / 0.08)
    fo = fade_out(t, te, 0.2)
    blit(frame, text_sprite(text, "black", size, fill, glow=True), W / 2 if x is None else x, y, "cc",
         scale=s, alpha=clamp(p * 3) * fo)


def underline(frame, t, ts, te, cx, y, half, col=ORANGE, th=12):
    if not (ts <= t < te):
        return
    uw = e_out3(prog(t, ts, 0.35))
    fo = fade_out(t, te, 0.2)

    def ul(img, ox, oy):
        cv2.rectangle(img, (int(cx - half * uw + ox), int(y + oy)), (int(cx + half * uw + ox), int(y + th + oy)),
                      col, -1)
    overlay_alpha(frame, fo, ul, (cx - half - 10, y - 10, cx + half + 10, y + th + 10))


def persistent(frame, t, fo):
    lg = logo_sprite(180)
    blit(frame, lg, W - 60, 52, "tr", alpha=0.9 * fo)
    pw = int(W * clamp(t / LOGO_START))

    def bar(img, ox, oy):
        cv2.rectangle(img, (0, H - 7 + oy), (W, H + oy), (60, 60, 60), -1)
        cv2.rectangle(img, (0, H - 7 + oy), (pw, H + oy), ORANGE, -1)
        cv2.rectangle(img, (pw - 3, H - 7 + oy), (pw, H + oy), BLUE, -1)
    overlay_alpha(frame, 0.9 * fo, bar, (0, H - 7, W, H))




def xpill(frame, t, ts, te, pos, text, anchor="cl"):
    """Dark 'problem' pill with a red X that shakes as it lands."""
    if not (ts <= t < te):
        return
    sc, al = pop_in(t, ts)
    jit = 14 * math.sin((t - ts) * 60) * math.exp(-(t - ts) / 0.08)
    blit(frame, pill_sprite(text, "bold", 52, "dark", padx=30, pady=14, icon="x"), pos[0] + jit, pos[1], anchor,
         scale=sc, alpha=al * fade_out(t, te, 0.2))




# ====================================================================== footage effects
def tag(frame, t, ts, te, pt, text, up=110, style="dark", size=34):
    """Dot on an item + stem + label pill above it."""
    if not (ts <= t < te):
        return
    fo = fade_out(t, te, 0.2)
    p = e_out3(prog(t, ts, 0.3))
    x, y = pt
    top = y - up * p

    def draw(img, ox, oy):
        cv2.circle(img, P(x, y, ox, oy), 11 * 16, ORANGE, -1, cv2.LINE_AA, SH)
        circle(img, (x, y), 11, ox, oy, WHITE, 3)
        line(img, (x, y - 12), (x, top), ox, oy, WHITE, 3)
    overlay_alpha(frame, fo, draw, (x - 30, top - 10, x + 30, y + 30))
    if p > 0.6:
        sc, al = pop_in(t, ts + 0.18)
        blit(frame, pill_sprite(text, "bold", size, style, padx=20, pady=9), x, top + 4, "bc", scale=sc, alpha=al * fo)


def pixel_wipe(frame, t, ts, d):
    """Blocky low-res picture that is wiped away into the sharp HD frame."""
    p = prog(t, ts, d)
    if p >= 1:
        return
    q = e_inout(p)
    small = cv2.resize(frame, (W // 30, H // 30), interpolation=cv2.INTER_AREA)
    pix = cv2.resize(small, (W, H), interpolation=cv2.INTER_NEAREST)
    pix = cv2.GaussianBlur(pix, (0, 0), 2)
    x = int(W * q)
    frame[:, x:] = pix[:, x:]
    if 0 < q < 1:
        cv2.rectangle(frame, (x - 3, 0), (x + 3, H), (255, 240, 220), -1)
        g = frame[:, max(0, x - 60):x].astype(np.float32)
        ramp = np.linspace(0, 0.35, g.shape[1])[None, :, None]
        frame[:, max(0, x - 60):x] = np.clip(g + 255 * ramp, 0, 255).astype(np.uint8)


def brackets(frame, t, ts, te, box, col=WHITE, L=80, th=6):
    if not (ts <= t < te):
        return
    p = e_out3(prog(t, ts, 0.4))
    fo = fade_out(t, te, 0.2)
    x0, y0, x1, y1 = box
    cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
    x0, x1 = lerp(cxm - 40, x0, p), lerp(cxm + 40, x1, p)
    y0, y1 = lerp(cym - 30, y0, p), lerp(cym + 30, y1, p)

    def draw(img, ox, oy):
        for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            line(img, (x, y), (x + sx * L, y), ox, oy, col, th)
            line(img, (x, y), (x, y + sy * L), ox, oy, col, th)
    overlay_alpha(frame, p * fo, draw)


_rr = np.random.default_rng(11)
RAIN = [(_rr.uniform(-200, W + 200), _rr.uniform(0, H + 300), _rr.uniform(1500, 2300), _rr.uniform(40, 110),
         _rr.uniform(0.25, 0.6)) for _ in range(170)]
DROPS = [(_rr.uniform(80, W - 80), _rr.uniform(60, H - 60), _rr.uniform(9, 26), _rr.uniform(4, 30), _rr.uniform(0, 1.5))
         for _ in range(34)]


def rain(frame, t, ts, te):
    if not (ts <= t < te):
        return
    k = clamp((t - ts) / 0.35) * fade_out(t, te, 0.3)
    tint = np.full_like(frame, (60, 36, 18))
    cv2.addWeighted(frame, 1 - 0.18 * k, tint, 0.18 * k, 0, dst=frame)
    lay = np.zeros_like(frame)
    tt_ = t - ts
    for x0, y0, sp, ln, a in RAIN:
        y = (y0 + sp * tt_) % (H + 300) - 150
        x = x0 - 0.18 * (y - y0)
        c = tuple(int(v * a) for v in (255, 235, 215))
        cv2.line(lay, C(x, y), C(x - 0.18 * ln, y - ln), c, 2, cv2.LINE_AA, SH)
    cv2.add(frame, cv2.convertScaleAbs(lay, alpha=k), dst=frame)
    # beads that land and slide
    for x, y0, r, sp, t_on in DROPS:
        if tt_ < t_on:
            continue
        y = y0 + sp * (tt_ - t_on)
        a = k * clamp((tt_ - t_on) / 0.1)
        x0_, y0_ = int(x - r - 3), int(y - r - 3)
        x1_, y1_ = int(x + r + 4), int(y + r * 1.3 + 4)
        if x0_ < 0 or y0_ < 0 or x1_ > W or y1_ > H:
            continue
        roi = frame[y0_:y1_, x0_:x1_]
        lens = cv2.resize(cv2.flip(roi, -1), (roi.shape[1], roi.shape[0]))
        m = np.zeros(roi.shape[:2], np.float32)
        cv2.ellipse(m, (int(x - x0_), int(y - y0_)), (int(r), int(r * 1.15)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
        m = cv2.GaussianBlur(m, (0, 0), 1.2)[..., None] * a
        roi[:] = (roi * (1 - m) + (lens * 0.75 + 40) * m).clip(0, 255).astype(np.uint8)
        cv2.circle(frame, (int(x - r * 0.35), int(y - r * 0.4)), max(2, int(r * 0.22)), (255, 255, 255), -1, cv2.LINE_AA)


def white_balance(frame, t):
    """56.25-60: cool tube light -> warm sodium light -> AWB snaps it back to natural."""
    if not (56.25 <= t < 60.0):
        return None
    cool = np.array([1.32, 1.02, 0.70])
    warm = np.array([0.62, 0.92, 1.30])
    if t < 57.3:
        g = cool
    elif t < 57.55:
        g = lerp(cool, warm, e_inout(prog(t, 57.3, 0.25)))
    else:
        g = warm
    wipe = e_inout(prog(t, 58.45, 0.45))
    lut = [np.clip(np.arange(256) * g[c], 0, 255).astype(np.uint8) for c in range(3)]
    cast = cv2.merge([cv2.LUT(frame[:, :, c], lut[c]) for c in range(3)])
    x = int(W * wipe)
    frame[:, x:] = cast[:, x:]
    if 0 < wipe < 1:
        cv2.rectangle(frame, (x - 2, 0), (x + 2, H), (255, 255, 255), -1)
    return wipe


def feat_chip(frame, t, ts, te, n, name):
    if not (ts <= t < te):
        return
    sc, al = pop_in(t, ts)
    fo = fade_out(t, te, 0.2)
    num = pill_sprite(f"0{n}", "black", 40, "orange", padx=18, pady=10)
    nm = pill_sprite(name, "bold", 34, "dark", padx=22, pady=12)
    blit(frame, num, 70, 70, "tl", scale=sc, alpha=al * fo)
    blit(frame, nm, 70 + num.shape[1] - 30, 70 + (num.shape[0] - nm.shape[0]) / 2, "tl", alpha=al * fo,
         wipe=e_out3(prog(t, ts + 0.12, 0.35)))


def big_counter(frame, t, text, pos, size, fill, ts):
    sc, al = pop_in(t, ts, 0.25)
    blit(frame, text_sprite(text, "black", size, fill, glow=True), pos[0], pos[1], "cc", scale=sc, alpha=al)


# ====================================================================== graphics timeline
def graphics(frame, t):
    # ---------------- HOOK 0-6.25
    if t < 3.75:
        darken(frame, GRAD_BOTTOM, 0.55)
        words_line(frame, t, [("Parking", "white"), ("mein", "white"), ("ANDAZA", "orange")],
                   H - 250, 104, [0.25, 0.4, 0.9], 3.75)
        words_line(frame, t, [("lagana", "white"), ("band", "white"), ("karo!", "white")],
                   H - 125, 104, [1.4, 1.55, 1.7], 3.75)
    if 3.75 <= t < 6.25:
        i = idx(3.75)
        cx = lerp(1260, 1060, e_inout(prog(t, 3.75, 2.4)))
        q1 = to_out(i, t, (430, 540))
        q2 = to_out(i, t, (cx + CAR_HALF + 330, 540))
        for (q, ts, txt) in ((q1, 4.1, "PEECHE?"), (q2, 4.7, "AAGE?")):
            if t >= ts:
                bob = 8 * math.sin((t - ts) * 6)
                sc, al = pop_in(t, ts)
                blit(frame, text_sprite("?", "black", 200, "orange", glow=True), q[0], q[1] - 60 + bob, "cc",
                     scale=sc, alpha=al * fade_out(t, 6.25, 0.2))
                blit(frame, pill_sprite(txt, "black", 40, "dark", padx=22, pady=10), q[0], q[1] + 90, "cc",
                     scale=sc, alpha=al * fade_out(t, 6.25, 0.2))
        title(frame, t, 5.3, 6.25, "Dikhta hi nahi!", 120, 92)

    # ---------------- WHY 6.25-16.25
    if 6.25 <= t < 8.75:
        darken(frame, GRAD_BOTTOM, 0.5)
        stamp(frame, t, 6.6, 8.75, "BLIND SPOTS", H - 190, 150, "orange")
        title(frame, t, 7.3, 8.75, "Asli problem yahi hai", H - 80, 56)
    if 8.75 <= t < 11.25:
        i = idx(8.75)
        chip(frame, t, 8.9, 11.25, (70, 70), "BLIND SPOTS: AAGE + PEECHE", "orange", 38, "tl")
        for name, ts, txt, off in (("pole", 9.0, "Chhota pole", (0, -95)), ("child", 9.6, "Bachcha", (0, 95)),
                                    ("bike", 10.2, "Bike", (0, -150))):
            if t >= ts:
                p = to_out(i, t, (OBJ[name][0] + off[0], OBJ[name][1] + off[1]))
                sc, al = pop_in(t, ts + 0.1)
                blit(frame, pill_sprite(txt, "black", 38, "dark", padx=22, pady=10, icon="warn"), p[0], p[1], "cc",
                     scale=sc, alpha=al * fade_out(t, 11.25, 0.2))
    if 11.25 <= t < 13.75:
        words_line(frame, t, [("Sheeshe", "white"), ("mein", "white"), ("NAHI", "orange"), ("dikhta", "white")],
                   110, 88, [11.5, 11.62, 11.74, 11.86], 13.75)
        i = idx(11.25)
        for name, ts in (("pole", 12.0), ("bike", 12.4)):
            if t >= ts:
                p = to_out(i, t, OBJ[name])
                sc, al = pop_in(t, ts)
                jit = 10 * math.sin((t - ts) * 60) * math.exp(-(t - ts) / 0.08)
                blit(frame, pill_sprite("", "black", 30, "dark", padx=4, pady=4, icon="x"), p[0] + jit, p[1], "cc",
                     scale=sc * 1.3, alpha=al * fade_out(t, 13.75, 0.2))
    if 13.75 <= t < 16.25:
        darken(frame, GRAD_BOTTOM, 0.55 * prog(t, 14.6, 0.3))
        title(frame, t, 14.6, 16.25, "Isiliye chahiye", H - 225, 64)
        stamp(frame, t, 15.0, 16.25, "FRONT / REVERSE VIEW CAMERA", H - 125, 92, "orange")

    # ---------------- WHO 16.25-26.25
    if 16.25 <= t < 26.25:
        darken(frame, GRAD_LEFT, 0.85 * prog(t, 16.3, 0.3) * fade_out(t, 26.25, 0.25))
        title(frame, t, 16.35, 26.2, "Ye camera kiske liye?", 270, 58, anchor="cl", x=110)
        underline(frame, t, 16.5, 26.2, 110 + 300, 312, 300)
        for k, (ts, txt) in enumerate(zip(TICKS, ["Naye driver", "Roz tight parking", "Society ya gali mein reverse",
                                                  "Badi gaadi"])):
            check_item(frame, t, ts, 420 + k * 125, txt, 26.2)
        if t >= 25.1:
            sc, al = pop_in(t, 25.1, 0.3)
            blit(frame, pill_sprite("To ye camera AAPKE LIYE hai", "black", 50, "orange", padx=34, pady=16),
                 W - 90, H - 120, "br", scale=sc, alpha=al * fade_out(t, 26.25, 0.2))

    # ---------------- REVEAL / UNBOXING 26.25-41.25
    if 26.25 <= t < 28.75:
        darken(frame, GRAD_BOTTOM, 0.7 * prog(t, 26.4, 0.3))
        chip(frame, t, 26.6, 28.75, (110, H - 300), "BLAUPUNKT", "blue", 40, "cl")
        title(frame, t, 26.75, 28.75, "Front / Reverse View Camera", H - 190, 86, anchor="cl", x=100)
        chip(frame, t, 27.2, 28.75, (110, H - 90), "BC DH 3.1 AHD", "orange", 40, "cl")
    if 28.75 <= t < 31.25:
        darken(frame, GRAD_BOTTOM, 0.55)
        title(frame, t, 28.9, 31.25, "Front aur reverse, dono ke liye", H - 215, 70)
        if t >= 29.1:
            sc, al = pop_in(t, 29.1, 0.35)
            blit(frame, pill_sprite("AHD  +  SD  COMPATIBLE", "black", 52, "blue", padx=36, pady=14), W / 2, H - 105,
                 "cc", scale=sc, alpha=al * fade_out(t, 31.25, 0.2))
    if 31.25 <= t < 33.75:
        p = e_out3(prog(t, 31.3, 0.5))
        fo = fade_out(t, 33.7, 0.25)
        darken(frame, GRAD_BOTTOM, 0.5 * fo)
        spr = text_sprite("UNBOXING", "black", 170, "white", tracking=int(lerp(60, 20, p)))
        blit(frame, spr, W / 2, H - 200, "cc", scale=lerp(1.25, 1.0, p), alpha=clamp(p * 2) * fo)
        underline(frame, t, 31.55, 33.7, W / 2, H - 105, 290)
    if 33.75 <= t < 36.25:
        chip(frame, t, 33.9, 36.25, (70, 70), "1x  CAMERA  (RCA lead ke saath)", "orange", 38, "tl")
    if 36.25 <= t < 38.75:
        chip(frame, t, 36.5, 37.5, (70, 70), "POWER CABLE", "orange", 40, "tl")
        chip(frame, t, 37.5, 38.75, (70, 70), "VIDEO EXTENSION CABLE", "orange", 40, "tl")
    if 38.75 <= t < 41.25:
        i = idx(38.75)
        darken(frame, GRAD_BOTTOM, 0.35)
        chip(frame, t, 38.85, 41.25, (70, 70), "BOX MEIN KYA HAI", "orange", 44, "tl")
        for k, (key, txt) in enumerate((("kit", "Fitting kit"), ("saw", "Hole saw"), ("video", "Video cable"),
                                         ("power", "Power cable"), ("cam", "Camera"))):
            tag(frame, t, 39.0 + 0.3 * k, 41.25, track(i, t, LAYOUT[key]), txt, up=150 if k % 2 else 230)

    # ---------------- FEATURES 41.25-60
    if 41.25 <= t < 45.0:
        pixel_wipe(frame, t, 41.5, 0.55)
        feat_chip(frame, t, 41.3, 45.0, 1, "HD PICTURE")
        brackets(frame, t, 41.6, 45.0, (300, 200, W - 300, H - 200))
        if t >= 41.6:
            darken(frame, GRAD_BOTTOM, 0.55 * prog(t, 41.6, 0.3))
            stamp(frame, t, 41.6, 45.0, "1280 x 720", H - 210, 130, "white")
            chip(frame, t, 42.6, 45.0, (W / 2 - 160, H - 95), "HD", "orange", 52)
            chip(frame, t, 43.0, 45.0, (W / 2 + 90, H - 95), "Saaf aur sharp", "dark", 40)
    if 45.0 <= t < 48.75:
        feat_chip(frame, t, 45.15, 48.75, 2, "WIDE ANGLE")
    if 46.25 <= t < 48.75:
        i = idx(46.25)
        p = e_out3(prog(t, 46.45, 0.9))
        deg = int(round(lerp(30, 170, p)))
        q = to_out(i, t, (960, 560))
        big_counter(frame, t, f"{deg}°", q, 200, "orange", 46.3)
        if t >= 47.3:
            sc, al = pop_in(t, 47.3)
            blit(frame, text_sprite("WIDE ANGLE", "black", 70, "white"), q[0], q[1] + 140, "cc", scale=sc, alpha=al)
        if t >= 47.7:
            sc, al = pop_in(t, 47.7)
            blit(frame, pill_sprite("Side ke kone bhi dikhte hain", "bold", 40, "dark", padx=26, pady=12),
                 W / 2, H - 70, "cc", scale=sc, alpha=al * fade_out(t, 48.75, 0.2))
    if 48.75 <= t < 52.5:
        rain(frame, t, 48.75, 52.5)
        feat_chip(frame, t, 48.9, 52.5, 3, "WATER RESISTANT")
        darken(frame, GRAD_BOTTOM, 0.55 * prog(t, 49.0, 0.3))
        title(frame, t, 49.0, 52.5, "WATER RESISTANT", H - 200, 112, fill="blue", glow=False)
        title(frame, t, 49.6, 52.5, "Baarish mein bhi tension nahi", H - 95, 56)
    if 52.5 <= t < 56.25:
        i = idx(52.5)
        feat_chip(frame, t, 52.65, 56.25, 4, "TEMPERATURE")
        v = temp_val(t)
        q = to_out(i, t, (1240, 560))
        col = "blue" if v < 25 else "orange"
        big_counter(frame, t, f"{int(round(v)):+d}°C".replace("+-", "-"), q, 190, col, 52.8)
        lbl = None
        if 53.3 <= t < 54.4:
            lbl = ("Sardi ho...", 53.3)
        elif 54.4 <= t < 55.1:
            lbl = ("...ya garmi", 54.4)
        if lbl and t < 55.1:
            sc, al = pop_in(t, lbl[1])
            blit(frame, text_sprite(lbl[0], "bold", 60, "white"), q[0], q[1] + 150, "cc", scale=sc, alpha=al)
        if t >= 55.1:
            darken(frame, GRAD_BOTTOM, 0.5 * prog(t, 55.1, 0.3))
            stamp(frame, t, 55.1, 56.25, "-20°C se +70°C", q[1] + 175, 84, "white", x=q[0])
            title(frame, t, 55.4, 56.25, "Kaam karta rahega", q[1] + 265, 48, x=q[0])
    if 56.25 <= t < 60.0:
        wipe = white_balance(frame, t)
        feat_chip(frame, t, 56.4, 60.0, 5, "AUTO WHITE BALANCE")
        if t < 58.45:
            txt = "Safed tube light" if t < 57.4 else "Peeli street light"
            ts = 56.5 if t < 57.4 else 57.5
            sc, al = pop_in(t, ts)
            blit(frame, pill_sprite(txt, "bold", 40, "dark", padx=24, pady=12, icon="warn"), W / 2, H - 110, "cc",
                 scale=sc, alpha=al * fade_out(t, 58.45, 0.15))
        if t >= 58.85:
            darken(frame, GRAD_BOTTOM, 0.55 * prog(t, 58.85, 0.3))
            stamp(frame, t, 58.85, 60.0, "AUTO WHITE BALANCE", H - 200, 100, "orange")
            title(frame, t, 59.2, 60.0, "Picture rahe natural", H - 95, 54)

    # ---------------- CLOSE 60-65
    if 60.0 <= t < 62.5:
        darken(frame, GRAD_BOTTOM, 0.6)
        words_line(frame, t, [("Parking", "white"), ("ab", "white"), ("GUESSWORK", "orange"), ("nahi.", "white")],
                   H - 230, 92, [60.3, 60.42, 60.6, 60.8], 62.5)
        title(frame, t, 61.1, 62.5, "Dekho, phir chalao.", H - 110, 80)
    if 62.5 <= t < 65.0:
        darken(frame, GRAD_BOTTOM, 0.75)
        title(frame, t, 62.8, 65.0, "Drive safe, drive smart!", H - 175, 92, fill="orange", glow=True)
        chip(frame, t, 63.4, 65.0, (W / 2, H - 70), "www.nhone.in", "dark", 36)

    if t < LOGO_START:
        persistent(frame, t, prog(t, 0.0, 0.3) * fade_out(t, LOGO_START - 0.05, 0.3))


def compose(t):
    frame, post = video_layer(t)
    if post["flash"] > 0:
        a = clamp(post["flash"])
        cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0, dst=frame)
    graphics(frame, t)
    if post["dip"] > 0:
        cv2.convertScaleAbs(frame, dst=frame, alpha=1 - clamp(post["dip"]))
    return frame


# ====================================================================== main
if __name__ == "__main__":
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    get_clips()
    if mode == "still":
        for ts in sys.argv[3:]:
            cv2.imwrite(os.path.join(out, f"still_{float(ts):06.2f}.jpg"), compose(float(ts)),
                        [cv2.IMWRITE_JPEG_QUALITY, 88])
        sys.exit()
    nframes = int(round(TOTAL * FPS))
    t_from = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    t_to = float(sys.argv[4]) if len(sys.argv) > 4 else TOTAL
    f0, f1 = int(round(t_from * FPS)), min(nframes, int(round(t_to * FPS)))
    path = os.path.join(out, sys.argv[5] if len(sys.argv) > 5 else "video_noaudio.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                            "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    st = time.time()
    for fi in range(f0, f1):
        enc.stdin.write(compose(fi / FPS).tobytes())
        if fi % 150 == 0:
            print(f"frame {fi}/{f1}  {time.time() - st:.0f}s", flush=True)
    enc.stdin.close(); enc.wait()
    print("done", path, f"{time.time() - st:.0f}s")
