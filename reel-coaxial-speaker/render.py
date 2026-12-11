"""Renderer for 'Coaxial Speaker: the simple first upgrade'.

  python3 render.py still OUTDIR t1 t2 ...     -> preview JPGs
  python3 render.py full  OUTDIR [from to name] -> silent H.264 video

Footage covers box / table / unboxing. Everything the script asks for that was
not filmed (door grille, factory speaker, driving, installed shot) is built
here as animated graphics.
"""
import os
import sys
import subprocess
import time

from core import *  # noqa: F401,F403

ORANGE_HOT = (110, 200, 255)
GREY = (120, 120, 128)
RED = (70, 70, 235)
SKY = (255, 200, 110)       # BGR light blue for "highs"

def idx(t0):
    return next(i for i, s in enumerate(SHOTS) if abs(s["t0"] - t0) < 1e-6)


# ====================================================================== car graphic
CAB = (520, 340, 1250, 780)                      # cabin cut-away (x0, y0, x1, y1)
SPK = {                                           # speaker positions on the canvas
    "FL": (1065, 322), "FR": (1065, 798),         # front door woofers
    "TL": (1215, 352), "TR": (1215, 768),         # A-pillar tweeters
    "RL": (690, 322), "RR": (690, 798),           # rear door speakers
    "CL": (575, 352), "CR": (575, 768),           # C-pillar (only for 4x component)
}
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


@functools.lru_cache(None)
def cabin_mask():
    m = np.zeros((H, W), np.uint8)
    fpoly(m, rrect_pts(*CAB, 46, 30), 255)
    return cv2.merge([m, m, m])


def speaker(img, c, kind, k=1.0, beat=0.0, a=1.0):
    """Top-down speaker glyph. kind: comp | coax | tweet | mute ; k scales size."""
    x, y = c
    r = (30 if kind != "tweet" else 17) * k * (1 + 0.10 * beat)
    if kind == "comp" or kind == "tweet":
        col = ORANGE
    elif kind == "coax":
        col = ORANGE
    else:
        col = GREY
    col = tuple(int(v * a + 30 * (1 - a)) for v in col)
    cv2.circle(img, C(x, y), int((r + 7) * 16), (22, 22, 24), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 16), col, -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 0.62 * 16), (26, 26, 30), -1, cv2.LINE_AA, SH)
    if kind == "coax":
        cv2.circle(img, C(x, y), int(r * 0.30 * 16), (255, 245, 225), -1, cv2.LINE_AA, SH)
    elif kind in ("comp", "tweet"):
        cv2.circle(img, C(x, y), int(r * 0.30 * 16), col, -1, cv2.LINE_AA, SH)
    else:
        cv2.circle(img, C(x, y), int(r * 0.30 * 16), (70, 70, 76), -1, cv2.LINE_AA, SH)


def mute_x(img, c, s):
    x, y = c
    if s <= 0:
        return
    r = 26 * s
    cv2.circle(img, C(x, y), int(r * 16), RED, -1, cv2.LINE_AA, SH)
    d = r * 0.42
    cv2.line(img, C(x - d, y - d), C(x + d, y + d), WHITE, 5, cv2.LINE_AA, SH)
    cv2.line(img, C(x - d, y + d), C(x + d, y - d), WHITE, 5, cv2.LINE_AA, SH)


def head(img, c, a=1.0, hl=0.0, col=None):
    x, y = c
    base = (150, 150, 158)
    if col is not None:
        base = tuple(int(lerp(b, cc, hl)) for b, cc in zip(base, col))
    cv2.circle(img, C(x - 6, y + 4), 34 * 16, (12, 12, 14), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), 31 * 16, base, -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - 9, y), 20 * 16, tuple(int(v * 0.55) for v in base), -1, cv2.LINE_AA, SH)  # hair


def arcs(layer, c, t, col, a0, a1, n=4, period=1.25, rmax=330, rmin=20, th=4, gain=1.0, phase=0.0):
    """Travelling arc waves from c, spanning angles a0..a1 (deg, image coords)."""
    for k in range(n):
        q = ((t + phase) / period + k / n) % 1.0
        r = rmin + (rmax - rmin) * q
        inten = gain * (1 - q) ** 1.3 * clamp(q * 6)
        if inten <= 0.01:
            continue
        cc = tuple(int(v * inten) for v in col)
        cv2.ellipse(layer, C(*c), (int(r * 16), int(r * 16)), 0, a0, a1, cc, th, cv2.LINE_AA, SH)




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


# ====================================================================== shared backdrop + product sprite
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


@functools.lru_cache(None)
def coax_sprite(r):
    """Real coaxial speaker face, cut from the table footage, as a round BGRA sprite of radius r."""
    f = get_clips()["table"][int(10.7 * 30)]
    cx, cy, R0 = 1535, 500, 360
    crop = f[cy - R0:cy + R0, cx - R0:cx + R0].copy()
    rr = int(r * 0.86)
    face = cv2.resize(crop, (2 * rr, 2 * rr), interpolation=cv2.INTER_AREA)
    out = np.zeros((2 * r, 2 * r, 4), np.uint8)
    # basket / surround ring
    cv2.circle(out, (r * 16, r * 16), (r - 2) * 16, (30, 30, 34, 255), -1, cv2.LINE_AA, SH)
    cv2.circle(out, (r * 16, r * 16), int(r * 0.93) * 16, (58, 58, 64, 255), -1, cv2.LINE_AA, SH)
    off = r - rr
    m = np.zeros((2 * rr, 2 * rr), np.uint8)
    cv2.circle(m, (rr * 16, rr * 16), (rr - 1) * 16, 255, -1, cv2.LINE_AA, SH)
    a = m[..., None].astype(np.float32) / 255
    roi = out[off:off + 2 * rr, off:off + 2 * rr, :3].astype(np.float32)
    out[off:off + 2 * rr, off:off + 2 * rr, :3] = (roi * (1 - a) + face * a).astype(np.uint8)
    for k in range(4):                                    # mounting screws
        ang = math.radians(45 + 90 * k)
        cv2.circle(out, (int((r + r * 0.885 * math.cos(ang)) * 16), int((r + r * 0.885 * math.sin(ang)) * 16)),
                   int(r * 0.03 * 16) + 16, (150, 150, 158, 255), -1, cv2.LINE_AA, SH)
    return out


# ====================================================================== MERGE: woofer + tweeter -> one coaxial
def draw_woofer(img, c, r, a=1.0):
    x, y = c
    cols = [(26, 26, 30), (70, 70, 78), (44, 44, 50), (110, 110, 118), (36, 36, 40)]
    for k, (f, col) in enumerate(zip((1.0, 0.92, 0.84, 0.36, 0.30), cols)):
        cv2.circle(img, C(x, y), int(r * f * 16), col, -1, cv2.LINE_AA, SH)


def draw_tweeter(img, c, r):
    x, y = c
    cv2.circle(img, C(x, y), int(r * 16), (30, 30, 34), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), int(r * 0.8 * 16), (90, 92, 100), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(x - r * 0.15, y - r * 0.15), int(r * 0.45 * 16), (170, 172, 180), -1, cv2.LINE_AA, SH)


def scene_merge_canvas(sh, t):
    img = backdrop().copy()
    lay = np.zeros_like(img)
    m = e_inout(prog(t, 3.3, 0.55))                     # slide together
    done = prog(t, 3.85, 0.25)
    wx = lerp(560, 960, m); tx = lerp(1380, 960, m)
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    if done < 1:
        a = 1 - done
        draw_woofer(img, (wx, 540), 230 * (1 + 0.03 * beat))
        draw_tweeter(img, (tx, 540), lerp(95, 60, m))
        for (x, txt, st) in ((wx, "WOOFER", "dark"), (tx, "TWEETER", "dark")):
            if m < 0.6:
                spr = text_sprite(txt, "black", 54, "white")
                paste(img, spr[0], x, 840, alpha=1 - m / 0.6)
        arcs(lay, (wx, 540), t, ORANGE, 0, 360, n=3, period=1.25, rmin=240, rmax=420, gain=0.7 * a)
        arcs(lay, (tx, 540), t, SKY, 0, 360, n=3, period=0.8, rmin=100, rmax=260, th=3, gain=0.7 * a)
    if done > 0:
        s = e_back(done) if done < 1 else 1.0
        paste(img, coax_sprite(260), 960, 540, scale=s, alpha=clamp(done * 2))
        arcs(lay, (960, 540), t, ORANGE, 0, 360, n=4, period=1.25, rmin=270, rmax=560, gain=done)
        burst = prog(t, 3.85, 0.45)
        if 0 < burst < 1:
            cv2.circle(lay, C(960, 540), int((260 + 400 * burst) * 16), tuple(int(255 * (1 - burst)) for _ in range(3)),
                       8, cv2.LINE_AA, SH)
    glow_add(img, lay)
    return img


# ====================================================================== DOOR: grille pop / factory / installed
HOLE = (640, 740)
HOLE_R = 190


@functools.lru_cache(None)
def door_base():
    img = backdrop((0.95, 1.0, 1.08)).copy()
    # glass
    glass = np.array([(300, 330), (560, 95), (1640, 95), (1720, 330)]) * 16
    fpoly(img, glass.astype(np.int32), (64, 48, 34))
    refl = np.array([(900, 95), (1040, 95), (820, 330), (680, 330)]) * 16
    over = img.copy(); fpoly(over, refl.astype(np.int32), (120, 100, 86))
    img = cv2.addWeighted(img, 0.75, over, 0.25, 0)
    spoly(img, glass.astype(np.int32), (110, 112, 122), 6)
    # door body
    body = np.array([(200, 330), (1740, 330), (1790, 420), (1790, 960), (260, 960), (190, 870)]) * 16
    fpoly(img, body.astype(np.int32), (48, 50, 57))
    spoly(img, body.astype(np.int32), (150, 152, 162), 4)
    cv2.rectangle(img, C(200, 330), C(1740, 362), (28, 28, 32), -1, cv2.LINE_AA, SH)
    # upper trim insert with stitching
    ins = rrect_pts(380, 400, 1660, 520, 30, 30)
    fpoly(img, ins, (66, 68, 77)); spoly(img, ins, (86, 88, 98), 2)
    for x in range(400, 1640, 26):
        cv2.line(img, C(x, 410), C(x + 12, 410), (120, 122, 132), 2, cv2.LINE_AA, SH)
        cv2.line(img, C(x, 510), C(x + 12, 510), (120, 122, 132), 2, cv2.LINE_AA, SH)
    # handle
    hd = rrect_pts(1180, 425, 1340, 462, 16, 16)
    fpoly(img, hd, (160, 160, 170)); spoly(img, hd, (210, 210, 220), 2)
    # armrest + window switches
    arm = np.array([(900, 565), (1720, 565), (1720, 650), (980, 668)]) * 16
    fpoly(img, arm.astype(np.int32), (38, 40, 46)); spoly(img, arm.astype(np.int32), (80, 82, 92), 2)
    for k in range(2):
        cv2.rectangle(img, C(1450 + k * 90, 585), C(1520 + k * 90, 620), (70, 72, 80), -1, cv2.LINE_AA, SH)
    # pocket
    pk = rrect_pts(920, 800, 1680, 905, 24, 24)
    fpoly(img, pk, (32, 33, 38)); spoly(img, pk, (70, 72, 80), 2)
    # speaker hole (what sits behind the grille)
    cv2.circle(img, C(*HOLE), int((HOLE_R + 14) * 16), (70, 72, 80), -1, cv2.LINE_AA, SH)
    cv2.circle(img, C(*HOLE), int(HOLE_R * 16), (12, 12, 14), -1, cv2.LINE_AA, SH)
    return img


@functools.lru_cache(None)
def grille_sprite():
    r = HOLE_R + 10
    s = np.zeros((2 * r + 4, 2 * r + 4, 4), np.uint8)
    c = r + 2
    cv2.circle(s, (c * 16, c * 16), r * 16, (40, 41, 47, 255), -1, cv2.LINE_AA, SH)
    cv2.circle(s, (c * 16, c * 16), r * 16, (100, 102, 112, 255), 4, cv2.LINE_AA, SH)
    for yy in range(-r, r, 16):
        off = 8 if (yy // 16) % 2 else 0
        for xx in range(-r + off, r, 16):
            if xx * xx + yy * yy < (r - 22) ** 2:
                cv2.circle(s, ((c + xx) * 16, (c + yy) * 16), 4 * 16, (16, 16, 18, 255), -1, cv2.LINE_AA, SH)
    return s


def factory_speaker(img, c, beat):
    x, y = c
    cv2.circle(img, C(x, y), 172 * 16, (78, 80, 86), -1, cv2.LINE_AA, SH)       # tin basket
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        cv2.circle(img, C(x + 160 * math.cos(ang), y + 160 * math.sin(ang)), 8 * 16, (130, 130, 136), -1,
                   cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), 140 * 16, (60, 66, 72), -1, cv2.LINE_AA, SH)       # thin surround
    cv2.circle(img, C(x, y), int((128 + 1.5 * beat) * 16), (118, 132, 142), -1, cv2.LINE_AA, SH)  # paper cone
    for f in (0.8, 0.6, 0.45):
        cv2.circle(img, C(x, y), int(128 * f * 16), (104, 118, 128), 2, cv2.LINE_AA, SH)
    cv2.circle(img, C(x, y), 42 * 16, (74, 82, 90), -1, cv2.LINE_AA, SH)        # dust cap
    lab = text_sprite("OEM", "bold", 30, (180, 180, 180), shadow=0)
    paste(img, lab[0], x, y + 82, alpha=0.8)


def door_canvas(sh, t):
    mode = sh["mode"]
    img = door_base().copy()
    lay = np.zeros_like(img)
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    if mode in ("hook", "factory"):
        factory_speaker(img, HOLE, beat)
        # weak, muffled waves
        arcs(lay, HOLE, t, (110, 110, 116), 200, 340, n=3, period=1.6, rmin=180, rmax=290, th=3, gain=0.45)
    else:
        paste(img, coax_sprite(178), HOLE[0], HOLE[1], scale=1.0 + 0.012 * beat)
        arcs(lay, HOLE, t, ORANGE, 0, 360, n=5, period=1.25, rmin=200, rmax=640, th=5, gain=1.0)
        arcs(lay, HOLE, t, SKY, 0, 360, n=3, period=0.75, rmin=200, rmax=420, th=3, gain=0.6, phase=0.2)
    glow_add(img, lay, 1.0)
    if mode == "hook":
        p = prog(t, GRILLE_POP, 0.6)
        wig = 0.0
        if GRILLE_POP - 0.5 < t < GRILLE_POP:
            wig = 3.5 * math.sin((t - GRILLE_POP) * 60)
        if p < 1:
            e = e_out3(p)
            paste(img, grille_sprite(), HOLE[0] + 330 * e, HOLE[1] - 380 * e + 260 * p * p,
                  scale=1 + 0.18 * e, alpha=1 - p ** 2, rot=wig - 28 * e)
    return img


# ====================================================================== FREQ: low / mid / high -> one unit
STREAMS = [("LOW", 300, 0.006, (60, 110, 240), 0), ("MID", 540, 0.014, (60, 170, 250), 0.3),
           ("HIGH", 780, 0.032, SKY, 0.6)]
SPK_X = 1380


def freq_canvas(sh, t):
    img = backdrop().copy()
    lay = np.zeros_like(img)
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    x0, x1 = 230, SPK_X - 270
    xs = np.linspace(x0, x1, 400)
    for k, (name, y0, fr, col, dl) in enumerate(STREAMS):
        rev = e_out3(prog(t, 18.95 + dl, 0.8))
        if rev <= 0:
            continue
        q = (xs - x0) / (x1 - x0)
        yc = y0 + (540 - y0) * (q ** 1.6)
        amp = 46 * (1 - q * 0.75)
        ys = yc + amp * np.sin(xs * fr * 6.283 / 6 - t * 9)
        n = max(2, int(len(xs) * rev))
        pts = (np.stack([xs[:n], ys[:n]], 1) * 16).astype(np.int32)
        cv2.polylines(lay, [pts], False, col, 7, cv2.LINE_AA, SH)
        cv2.circle(lay, C(x0, ys[0]), 14 * 16, col, -1, cv2.LINE_AA, SH)
    full = prog(t, 20.4, 0.6)
    paste(img, coax_sprite(270), SPK_X, 540, scale=1 + 0.015 * beat)
    if full > 0:
        arcs(lay, (SPK_X, 540), t, ORANGE, -70, 70, n=4, period=1.25, rmin=290, rmax=620, th=5, gain=full)
    glow_add(img, lay, 1.0)
    return img


# ====================================================================== COMPARE: factory vs coaxial bars
def compare_canvas(sh, t):
    img = backdrop().copy()
    lay = np.zeros_like(img)
    base = 790
    rise = e_out3(prog(t, 25.15, 0.6))
    rng = np.random.default_rng(int(t * 30 * 0.5))
    beat = math.exp(-((t + 0.02) % BEAT) / 0.14)
    for g, (cx, name) in enumerate(((560, "FACTORY"), (1360, "COAXIAL"))):
        for k in range(9):
            x = cx - 4 * 72 + k * 72
            if g == 0:
                hgt = (55 + 50 * abs(math.sin(k * 1.7 + t * 3))) * (0.85 + 0.3 * rng.random())
                col = (96, 96, 104)
            else:
                env = 260 + 110 * math.sin(k / 8 * math.pi)
                hgt = env * (0.75 + 0.25 * abs(math.sin(k * 2.3 + t * 5))) * (1 + 0.12 * beat)
                col = ORANGE if k < 6 else SKY
            hgt *= rise
            cv2.rectangle(img, C(x - 26, base - hgt), C(x + 26, base), col, -1, cv2.LINE_AA, SH)
            if g == 1:
                cv2.rectangle(lay, C(x - 26, base - hgt), C(x + 26, base), tuple(int(v * 0.45) for v in col), -1,
                              cv2.LINE_AA, SH)
        cv2.line(img, C(cx - 330, base + 6), C(cx + 330, base + 6), (140, 140, 150), 3, cv2.LINE_AA, SH)
        spr = text_sprite(name, "black", 64, "white" if g == 0 else "orange")
        paste(img, spr[0], cx, base + 80, alpha=clamp(prog(t, 25.3 + 0.9 * g, 0.3) * 2))
    glow_add(img, lay, 0.9)
    return img


# ====================================================================== DRIVE: side-view everyday scenes
SKIES = {"traffic": ((70, 40, 60), (30, 24, 34)),       # dusk (BGR top, bottom)
         "commute": ((120, 80, 40), (60, 40, 26)),       # early morning blue
         "family": ((60, 110, 190), (40, 40, 70))}       # golden hour
SPEED = {"traffic": 90, "commute": 520, "family": 300}
CARX = 300                                               # car shifted right of centre


@functools.lru_cache(None)
def sky_img(mode):
    top, bot = SKIES[mode]
    q = np.linspace(0, 1, 760)[:, None, None]
    col = np.array(top)[None, None] * (1 - q) + np.array(bot)[None, None] * q
    return np.repeat(col, W, 1).astype(np.uint8)


@functools.lru_cache(None)
def skyline(seed, hmin, hmax, col, lit):
    rng = np.random.default_rng(seed)
    w = 2 * W
    img = np.zeros((760, w, 4), np.uint8)
    x = 0
    while x < w:
        bw = int(rng.integers(90, 220)); bh = int(rng.integers(hmin, hmax))
        cv2.rectangle(img, (x, 760 - bh), (x + bw - 6, 760), (*col, 255), -1)
        if lit:
            for wy in range(760 - bh + 20, 740, 34):
                for wx in range(x + 14, x + bw - 24, 30):
                    if rng.random() < 0.35:
                        cv2.rectangle(img, (wx, wy), (wx + 12, wy + 16), (90, 190, 240, 255), -1)
        x += bw
    return img


def comp_strip(img, strip, off):
    w = strip.shape[1]
    off = int(off) % w
    view = np.concatenate([strip[:, off:], strip[:, :off]], 1)[:, :W]
    a = view[:, :, 3:4].astype(np.float32) / 255
    img[:760] = (img[:760] * (1 - a) + view[:, :, :3] * a).astype(np.uint8)


def side_car(img, lay, x0, y0, t, heads=0, wheel_rot=0.0):
    """Side-view hatchback. (x0, y0) = rear-bottom reference."""
    P_ = lambda pts: (np.array([(x0 + a, y0 + b) for a, b in pts]) * 16).astype(np.int32)
    body = P_([(0, -30), (10, -112), (120, -140), (230, -228), (470, -238), (600, -140), (650, -128),
               (662, -48), (640, -18), (20, -18)])
    fpoly(img, body, (52, 54, 62)); spoly(img, body, (170, 172, 182), 3)
    cv2.line(img, C(x0 + 16, y0 - 92), C(x0 + 650, y0 - 92), ORANGE, 4, cv2.LINE_AA, SH)
    win = P_([(250, -214), (460, -222), (560, -142), (160, -136)])
    fpoly(img, win, (70, 55, 42))
    cv2.line(img, C(x0 + 365, y0 - 220), C(x0 + 355, y0 - 138), (52, 54, 62), 10, cv2.LINE_AA, SH)
    for k in range(heads):
        hx = x0 + [250, 440, 300, 200][k]
        cv2.circle(img, C(hx, y0 - 172), 24 * 16, (22, 22, 26), -1, cv2.LINE_AA, SH)
        cv2.ellipse(img, C(hx, y0 - 132), (36 * 16, 22 * 16), 0, 180, 360, (22, 22, 26), -1, cv2.LINE_AA, SH)
    cv2.ellipse(img, C(x0 + 640, y0 - 112), (18 * 16, 12 * 16), 0, 0, 360, (190, 235, 255), -1, cv2.LINE_AA, SH)
    cv2.ellipse(lay, C(x0 + 700, y0 - 108), (90 * 16, 30 * 16), 0, 0, 360, (60, 110, 130), -1, cv2.LINE_AA, SH)
    cv2.rectangle(img, C(x0 + 2, y0 - 120), C(x0 + 16, y0 - 84), (40, 40, 210), -1, cv2.LINE_AA, SH)
    for wx in (x0 + 140, x0 + 530):
        cv2.circle(img, C(wx, y0 - 18), 64 * 16, (18, 18, 20), -1, cv2.LINE_AA, SH)
        cv2.circle(img, C(wx, y0 - 18), 36 * 16, (120, 122, 130), -1, cv2.LINE_AA, SH)
        for k in range(5):
            a = wheel_rot + k * 2 * math.pi / 5
            cv2.line(img, C(wx, y0 - 18), C(wx + 33 * math.cos(a), y0 - 18 + 33 * math.sin(a)), (60, 60, 66), 6,
                     cv2.LINE_AA, SH)


def drive_canvas(sh, t):
    mode = sh["mode"]
    img = np.zeros((H, W, 3), np.uint8)
    img[:760] = sky_img(mode)
    lay = np.zeros_like(img)
    sp = SPEED[mode]
    if mode == "commute":
        cv2.circle(lay, C(380, 560), 120 * 16, (90, 170, 230), -1, cv2.LINE_AA, SH)
    if mode == "family":
        cv2.circle(lay, C(420, 600), 150 * 16, (60, 140, 240), -1, cv2.LINE_AA, SH)
    comp_strip(img, skyline(3, 220, 520, (44, 36, 40) if mode != "family" else (40, 46, 70), mode == "traffic"),
               t * sp * 0.12)
    comp_strip(img, skyline(9, 120, 330, (30, 26, 30) if mode != "family" else (28, 32, 50), mode != "family"),
               t * sp * 0.35)
    # road
    img[760:] = (38, 38, 42)
    cv2.rectangle(img, (0, 752), (W, 768), (70, 72, 80), -1)
    off = int(t * sp) % 220
    for x in range(-off, W, 220):
        cv2.rectangle(img, (x, 920), (x + 120, 934), (200, 200, 200), -1)
    if mode == "commute":                                   # lamp posts streaming past
        for x in range(-int(t * sp * 1.2) % 700, W + 700, 700):
            cv2.rectangle(img, (x, 420), (x + 12, 760), (60, 60, 66), -1)
            cv2.rectangle(img, (x - 60, 414), (x + 12, 426), (60, 60, 66), -1)
            cv2.circle(lay, (x - 54, 432), 40, (90, 180, 230), -1, cv2.LINE_AA)
    bob = 3 * math.sin(t * 13) if mode != "traffic" else 0
    rot = -t * sp / 64
    cx0 = 960 - 330 + CARX
    if mode == "traffic":                                   # cars ahead and behind, brake lights, signal
        for bx in (cx0 + 760, cx0 - 900):
            body = np.array([(bx, 840), (bx + 12, 730), (bx + 160, 700), (bx + 260, 610), (bx + 480, 605),
                             (bx + 600, 720), (bx + 640, 840)]) * 16
            fpoly(img, body.astype(np.int32), (34, 34, 40))
            for wx in (bx + 140, bx + 520):
                cv2.circle(img, C(wx, 842), 58 * 16, (14, 14, 16), -1, cv2.LINE_AA, SH)
        cv2.circle(lay, C(cx0 + 770, 760), 26 * 16, (40, 40, 240), -1, cv2.LINE_AA, SH)
        cv2.rectangle(img, (1820, 330), (1836, 760), (50, 50, 56), -1)
        cv2.rectangle(img, (1790, 300), (1866, 470), (24, 24, 28), -1)
        cv2.circle(lay, (1828, 340), 26, (40, 40, 255), -1, cv2.LINE_AA)
    side_car(img, lay, cx0, 860 + bob, t, heads=4 if mode == "family" else 1, wheel_rot=rot)
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    arcs(lay, (cx0 + 330, 640 + bob), t, ORANGE, 220, 320, n=4, period=1.25, rmin=120, rmax=380, th=5,
         gain=0.9 + 0.2 * beat)
    glow_add(img, lay, 1.2)
    return img


# ====================================================================== CAR (top-down): rear coaxials
def car_canvas(sh, t):
    img = car_base().copy()
    lay_cab = np.zeros_like(img)
    lay = np.zeros_like(img)
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    fill = e_out3(prog(t, 40.3, 1.0))
    for key in ("RL", "RR"):
        arcs(lay_cab, SPK[key], t, ORANGE, 0, 360, n=5, period=1.6, rmax=60 + 520 * fill, th=4, gain=1.0)
    cv2.multiply(lay_cab, cabin_mask(), dst=lay_cab, scale=1 / 255)
    cv2.add(lay, lay_cab, dst=lay)
    glow_add(img, lay, 1.1)
    for p in SEATS_F:
        head(img, (p[0] + 8, p[1]))
    for p in (SEATS_R[0], SEATS_R[2]):
        head(img, (p[0] + 6, p[1]))
    for key in ("FL", "FR"):
        speaker(img, SPK[key], "mute", 1.0)
    for key in ("RL", "RR"):
        speaker(img, SPK[key], "coax", 1.15, beat)
    return img


# ====================================================================== scene registry
CANVAS = {"merge": scene_merge_canvas, "door": door_canvas, "freq": freq_canvas, "compare": compare_canvas,
          "drive": drive_canvas, "car": car_canvas}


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


# ====================================================================== graphics timeline
def graphics(frame, t):
    # ---------------- INTRO 0-7.5
    if t < 2.5:
        darken(frame, GRAD_BOTTOM, 0.4)
        words_line(frame, t, [("Car", "white"), ("audio", "white"), ("ka", "white"), ("SABSE", "orange"),
                              ("AASAAN", "orange")], H / 2 - 70, 118, [0.25, 0.35, 0.45, 0.6, 0.7], 2.5)
        words_line(frame, t, [("upgrade", "white"), ("kya", "white"), ("hai?", "white")],
                   H / 2 + 75, 118, [1.2, 1.35, 1.5], 2.5)
    if 2.5 <= t < 5.0:
        title(frame, t, 2.8, 5.0, "Do speaker...", 120, 92)
        stamp(frame, t, 3.9, 5.0, "...EK mein?", H - 150, 140, "orange")
    if 5.0 <= t < 7.5:
        out = e_inout(prog(t, 7.1, 0.4))
        for k, (ts, txt, col) in enumerate(((5.2, "Simple.", "white"), (5.9, "Budget mein.", "white"),
                                             (6.6, "Better sound.", "orange"))):
            if t >= ts:
                p = prog(t, ts, 0.2)
                s = (lerp(1.5, 1.0, e_out3(p)) if p < 1 else 1.0) * (1 + 0.8 * out)
                blit(frame, text_sprite(txt, "black", 120, col, glow=(col == "orange")), W / 2, H / 2 - 160 + k * 160,
                     "cc", scale=s, alpha=clamp(p * 3) * (1 - out))

    # ---------------- HOOK 7.5-15
    if 7.5 <= t < 11.25:
        words_line(frame, t, [("FACTORY", "orange"), ("speaker", "white"), ("se", "white"), ("thak", "white"),
                              ("gaye?", "white")], 110, 80, [7.8 + 0.1 * k for k in range(5)], 11.25)
        i = shot_at(t)
        callout(frame, t, to_out(i, t, HOLE), 9.8, 11.2, "FACTORY", "Stock & basic", side=1, up=-1,
                dx=200, dy=120, run=140, col=(160, 160, 168), style="dark")
    if 11.25 <= t < 13.75:
        xpill(frame, t, 11.5, 13.75, (1080, 430), "Bas chal raha hai...")
        xpill(frame, t, 12.2, 13.75, (1080, 560), "Maza nahi aa raha")
    if 13.75 <= t < 15.0:
        darken(frame, GRAD_BOTTOM, 0.5)
        title(frame, t, 13.8, 15.0, "Sabse pehle ye hona chahiye", H - 250, 66)
        stamp(frame, t, 14.0, 15.0, "PEHLA UPGRADE", H - 140, 128, "orange")

    # ---------------- WHY 15-27.5
    if 15.0 <= t < 18.75:
        i = idx(15.0)
        chip(frame, t, 16.4, 18.75, (80, 80), "COAXIAL  =  WOOFER + TWEETER", "orange", 40, "tl")
        callout(frame, t, track(i, t, TRACK_U_TWEETER), 15.4, 18.7, "TWEETER", "Speaker ke andar hi inbuilt",
                side=1, up=-1, dx=170, dy=140, run=150)
    if 18.75 <= t < 22.5:
        i = idx(18.75)
        for k, (name, y0, fr, col, dl) in enumerate(STREAMS):
            ts = 19.0 + 0.6 * k
            if t >= ts:
                x, y = to_out(i, t, (230, y0))
                sc, al = pop_in(t, ts)
                blit(frame, pill_sprite(name, "black", 36, "orange" if k < 2 else "blue", padx=20, pady=8),
                     x - 20, y - 62, "cl", scale=sc, alpha=al * fade_out(t, 22.5, 0.2))
        words_line(frame, t, [("Sab", "white"), ("frequency.", "white"), ("EK", "orange"), ("unit.", "orange")],
                   110, 92, [21.3, 21.4, 21.6, 21.7], 22.5)
    if 22.5 <= t < 25.0:
        i = idx(22.5)
        callout(frame, t, track(i, t, TRACK_T_CAP), 22.8, 24.95, "CROSSOVER", "Inbuilt, alag wiring nahi",
                side=1, up=1, dx=130, dy=150, run=140)
        chip(frame, t, 23.6, 25.0, (80, 80), "SIMPLE SETUP", "orange", 44, "tl")
    if 25.0 <= t < 27.5:
        words_line(frame, t, [("Seedha", "white"), ("BETTER", "orange"), ("sound", "white")],
                   130, 100, [26.2, 26.35, 26.5], 27.5)

    # ---------------- WHO 27.5-42.5
    if 27.5 <= t < 37.5:
        words = [("Ye", "white"), ("aapke", "white"), ("liye", "white"), ("hai", "white"), ("agar...", "orange")]
        if t < 30.0:
            words_line(frame, t, words, 110, 100, [27.7 + 0.12 * k for k in range(5)], 99)
        else:
            darken(frame, GRAD_LEFT, 0.85 * prog(t, 30.0, 0.3) * fade_out(t, 37.5, 0.25))
            q = e_inout(prog(t, 30.0, 0.35))
            spr = text_sprite("Ye aapke liye hai agar...", "black", 100, "white")
            sw = spr[0].shape[1] - 2 * spr[1]
            s = lerp(1.0, 0.62, q)
            blit(frame, spr, lerp(W / 2, 130 + sw * 0.62 / 2, q), lerp(110, 250, q), "cc", scale=s,
                 alpha=fade_out(t, 37.4, 0.3))
            for k, (ts, txt) in enumerate(zip(TICKS, ["Budget friendly upgrade?", "Zyada tamjham nahi?",
                                                        "Bas basic upgrade chahiye?"])):
                check_item(frame, t, ts, 410 + k * 130, txt, 37.4)
        for ts, te, txt in ((27.6, 30.0, "CITY TRAFFIC"), (30.05, 32.5, "DAILY COMMUTE"), (32.55, 35.0, "FAMILY TRIPS")):
            chip(frame, t, ts, te, (W - 80, H - 70), txt, "dark", 36, "br")
    if 37.5 <= t < 40.0:
        title(frame, t, 37.55, 40.0, "To", H / 2 - 200, 80)
        stamp(frame, t, 37.7, 40.0, "COAXIAL", H / 2 - 40, 210, "orange")
        title(frame, t, 38.1, 40.0, "aapke liye hai", H / 2 + 120, 80)
    if 40.0 <= t < 42.5:
        words_line(frame, t, [("Rear", "white"), ("speakers", "white"), ("ke", "white"), ("liye", "white"), ("bhi", "white")],
                   100, 76, [40.3, 40.4, 40.5, 40.6, 40.7], 42.5)
        stamp(frame, t, 41.0, 42.5, "SABSE POPULAR", H - 120, 110, "orange")

    # ---------------- UNBOXING 42.5-60
    if 42.55 <= t < 45.0:
        p = e_out3(prog(t, 42.55, 0.5))
        fo = fade_out(t, 44.95, 0.25)
        spr = text_sprite("UNBOXING", "black", 170, "white", tracking=int(lerp(60, 20, p)))
        blit(frame, spr, W / 2, H - 200, "cc", scale=lerp(1.25, 1.0, p), alpha=clamp(p * 2) * fo)
        underline(frame, t, 42.8, 44.95, W / 2, H - 105, 290)
    if 45.0 <= t < 47.5:
        chip(frame, t, 45.6, 47.5, (80, 80), "INSTALLATION GUIDE", "dark", 40, "tl")
    if 47.5 <= t < 50.0:
        darken(frame, GRAD_BOTTOM, 0.65 * prog(t, 47.6, 0.3) * fade_out(t, 50.0, 0.2))
        fo = fade_out(t, 50.0, 0.2)
        if t >= 47.8:
            sc, al = pop_in(t, 47.8)
            blit(frame, text_sprite("BOX MEIN KYA HAI", "black", 56, "orange"), W / 2, H - 205, "cc", scale=sc, alpha=al * fo)
        items = ["2x Coaxial speakers", "Mounting adapters", "Installation guide"]
        sprs = [pill_sprite("✓  " + s, "bold", 40, "dark", padx=26, pady=12) for s in items]
        tot = sum(s.shape[1] for s in sprs) + 30 * 2
        x = W / 2 - tot / 2
        for k, s_ in enumerate(sprs):
            ts = 48.3 + 0.5 * k
            if t >= ts:
                sc, al = pop_in(t, ts)
                blit(frame, s_, x + s_.shape[1] / 2, H - 110, "cc", scale=sc, alpha=al * fo)
            x += s_.shape[1] + 30
    if 50.0 <= t < 52.5:
        chip(frame, t, 50.2, 52.5, (80, 80), "SPEAKER KI PAIR", "orange", 40, "tl")
    if 52.5 <= t < 55.0:
        callout(frame, t, track(idx(52.5), t, TRACK_U_TWEETER), 52.8, 54.95, "TWEETER", "Beech mein hi laga hai",
                side=1, up=-1, dx=170, dy=150, run=150)
    if 55.0 <= t < 57.5:
        callout(frame, t, track(idx(55.0), t, TRACK_U_PLUG), 55.4, 57.45, "PLUG & PLAY", "Alag se kuch jodna nahi",
                side=1, up=-1, dx=150, dy=170, run=150)
        chip(frame, t, 56.3, 57.5, (80, 80), "MOUNTING KA SAAMAN SAATH MEIN", "dark", 38, "tl")
    if 57.5 <= t < 60.0:
        chip(frame, t, 57.9, 60.0, (80, 80), '6.5"  •  HYUNDAI DIRECTFIT', "orange", 46, "tl")
        if t >= 58.0:
            sc, al = pop_in(t, 58.0, 0.4)
            fo = fade_out(t, 60.0, 0.2)
            blit(frame, pill_sprite("Size apni car ke hisaab se check karein", "bold", 50, "dark", icon="warn"),
                 W / 2, H - 120 + 30 * (1 - clamp(al)), "cc", scale=sc, alpha=al * fo)

    # ---------------- CLOSE 60-65
    if 60.0 <= t < 62.5:
        title(frame, t, 60.2, 62.5, "Basic upgrade,", H / 2 - 90, 110)
        title(frame, t, 60.8, 62.5, "simple tareeka.", H / 2 + 60, 130, "orange", glow=True)
    if 62.5 <= t < 65.0:
        chip(frame, t, 62.7, 65.0, (W / 2, 95), '6.5" COAXIAL  •  PLUG & PLAY', "dark", 38)
        title(frame, t, 63.3, 65.0, "Drive safe, drive smart!", H - 110, 84)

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
