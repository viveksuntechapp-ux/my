"""Renderer for 'Combo: Front Component + Rear Coaxial'.

  python3 render.py still OUTDIR t1 t2 ...     -> preview JPGs
  python3 render.py full  OUTDIR [from to name] -> silent H.264 video

Colour code: COMPONENT = brand orange, COAXIAL = sky blue.
"""
import os
import sys
import subprocess
import time

from core import *  # noqa: F401,F403  (numpy, cv2, sprites, camera, transitions, EDL)

ORANGE_HOT = (110, 200, 255)
GREY = (120, 120, 128)
RED = (70, 70, 235)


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
        col = BLUE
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


def car_canvas(sh, t):
    mode = sh["mode"]
    img = car_base().copy()
    lay = np.zeros_like(img)          # additive glow layer (waves)
    lay_cab = np.zeros_like(img)      # waves clipped to cabin
    beat = math.exp(-((t + 0.02) % BEAT) / 0.12)
    tl = t - sh["t0"]

    front_on = mode in ("intro", "front", "family", "surround", "final")
    rear_on = mode in ("rear", "family", "surround", "final")
    rear_kind = "coax"
    morph = 0.0
    if mode == "surround":
        morph = e_inout(prog(t, 42.0, 0.35))
        rear_kind = "comp" if morph > 0.5 else "coax"
    if mode == "intro":
        rear_kind = "mute"

    # --- front stage: arcs into the cabin + glow across the dashboard
    if front_on:
        g = 1.0 if mode in ("front", "intro") else 0.7
        for key, a0, a1 in (("FL", 30, 150), ("FR", 210, 330)):
            arcs(lay_cab, SPK[key], t, ORANGE, a0, a1, n=4, rmax=300, gain=g)
        for key, a0, a1 in (("TL", 60, 170), ("TR", 190, 300)):
            arcs(lay_cab, SPK[key], t, ORANGE_HOT, a0, a1, n=3, period=0.9, rmax=230, th=3, gain=g)
        if mode in ("front", "final", "family", "surround"):
            st = 1.0 if mode != "front" else e_out3(prog(t, 13.4, 0.8))
            cv2.ellipse(lay, C(1205, 560), (int(70 * 16), int((60 + 150 * st) * 16)), 0, 0, 360,
                        tuple(int(v * 0.28 * st) for v in ORANGE), -1, cv2.LINE_AA, SH)
            arcs(lay_cab, (1205, 560), t, ORANGE_HOT, 125, 235, n=4, period=1.25, rmax=520 * max(st, 0.01),
                 th=5, gain=0.9 * st, phase=0.3)
    # --- rear fill: concentric rings that flood the cabin
    if rear_on:
        g = 1.0 if mode == "rear" else 0.75
        fill = e_out3(prog(t, 21.6, 1.2)) if mode == "rear" else 1.0
        col = BLUE if morph < 0.5 else ORANGE
        for key in ("RL", "RR"):
            arcs(lay_cab, SPK[key], t, col, 0, 360, n=5, period=1.6, rmax=60 + 520 * fill, th=4, gain=g)
        if mode == "rear":
            tint = np.zeros_like(img)
            tint[:] = (70, 45, 10)
            cv2.add(lay_cab, cv2.convertScaleAbs(tint, alpha=0.6 * fill), dst=lay_cab)
    cv2.multiply(lay_cab, cabin_mask(), dst=lay_cab, scale=1 / 255)
    cv2.add(lay, lay_cab, dst=lay)
    glow = cv2.GaussianBlur(cv2.resize(lay, (W // 4, H // 4)), (0, 0), 6)
    glow = cv2.resize(glow, (W, H))
    cv2.add(img, lay, dst=img)
    cv2.add(img, cv2.convertScaleAbs(glow, alpha=1.1), dst=img)

    # --- passengers
    heads_f = SEATS_F[:1] if mode == "intro" else SEATS_F
    if mode in ("front",):
        heads_f = SEATS_F[:1]
    for p in heads_f:
        head(img, (p[0] + 8, p[1]))
    if mode in ("intro", "family", "rear", "final", "surround"):
        rear = SEATS_R if mode in ("family", "final") else [SEATS_R[0], SEATS_R[2]]
        for k, p in enumerate(rear):
            s = clamp(prog(t, 3.2 + 0.12 * k, 0.25)) if mode == "intro" else (
                clamp(prog(t, 27.6 + 0.12 * k, 0.25)) if mode == "family" else 1.0)
            if s > 0:
                hl = 0.0
                if mode == "intro":
                    hl = 0.35 + 0.25 * math.sin(t * 8)
                head(img, (p[0] + 6, p[1]), hl=hl, col=(90, 90, 200))

    # --- speakers
    pulse_f = beat if front_on else 0
    for key in ("FL", "FR"):
        speaker(img, SPK[key], "comp", 1.0, pulse_f)
    for key in ("TL", "TR"):
        speaker(img, SPK[key], "tweet", 1.0, pulse_f)
    for key in ("RL", "RR"):
        if mode == "surround" and 0 < morph < 1:
            sq = 1 - 0.6 * math.sin(math.pi * morph)
            speaker(img, SPK[key], rear_kind, sq, 0)
        else:
            speaker(img, SPK[key], rear_kind, 1.0, beat if rear_on else 0)
    if mode == "surround" and morph > 0:
        for key in ("CL", "CR"):
            speaker(img, SPK[key], "tweet", e_back(morph) if morph < 1 else 1.0, beat)
    if mode == "intro":
        for k, key in enumerate(("RL", "RR")):
            s = pop_in(t, 3.4 + 0.1 * k)[0] if t >= 3.4 + 0.1 * k else 0
            mute_x(img, (SPK[key][0] + 30, SPK[key][1] + (-30 if key == "RL" else 30)), s)
    return img


def scene_car(i, t, zmul):
    sh = SHOTS[i]
    can = car_canvas(sh, t)
    M = shot_matrix(i, t, zmul)
    out = cv2.warpAffine(can, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return finish(out, t, sharpen=False)


# ====================================================================== split screen
def scene_split(i, t, zmul):
    sh = SHOTS[i]
    t0, t1 = sh["t0"], sh["t1"]
    canvas = np.zeros((H, W, 3), np.uint8)
    slide = e_out3(prog(t, 7.5, 0.45)) if abs(t0 - 7.5) < 1e-6 else 1.0
    for side, key in ((0, "L"), (1, "R")):
        sub_ = sh[key]
        f = src_frame(sub_, t, t0, t1)
        M = view_matrix(sub_, t, t0, t1, W // 2, H, 1920, 1080, zmul, sh["ease"])
        pane = cv2.warpAffine(f, M, (W // 2, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        off = int((1 - slide) * (W // 2)) * (-1 if side == 0 else 1)
        x0 = side * (W // 2) + off
        a, b = max(0, x0), min(W, x0 + W // 2)
        if b > a:
            canvas[:, a:b] = pane[:, a - x0:b - x0]
    canvas = finish(canvas, t)
    # tint bottoms with the colour code
    for side, col in ((0, ORANGE), (1, BLUE)):
        x0 = side * (W // 2)
        g = (GRAD_BOTTOM[:, x0:x0 + W // 2] * 0.55 * slide)[..., None]
        canvas[:, x0:x0 + W // 2] = (canvas[:, x0:x0 + W // 2] * (1 - g) +
                                     np.array(col, np.float32) * 0.25 * g).astype(np.uint8)
    # divider
    hgt = e_out3(prog(t, 7.6, 0.4)) if abs(t0 - 7.5) < 1e-6 else 1.0
    if hgt > 0:
        y0, y1 = int(H / 2 - H / 2 * hgt), int(H / 2 + H / 2 * hgt)
        canvas[y0:y1, W // 2 - 5:W // 2 + 5] = (255, 255, 255)
        canvas[y0:y1, W // 2 - 5:W // 2 - 2] = ORANGE
        canvas[y0:y1, W // 2 + 2:W // 2 + 5] = BLUE
    return canvas


SCENES["car"] = scene_car
SCENES["split"] = scene_split


# ====================================================================== graphics helpers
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


# ====================================================================== graphics timeline
def graphics(frame, t):
    # ---------------- INTRO 0-7.5
    if t < 2.5:
        darken(frame, GRAD_BOTTOM, 0.5)
        words_line(frame, t, [("Music", "white"), ("sirf", "white"), ("AAGE", "orange"), ("wale", "white")],
                   H / 2 - 70, 112, [0.25, 0.4, 0.55, 0.7], 2.5)
        words_line(frame, t, [("enjoy", "white"), ("karte", "white"), ("hain?", "white")],
                   H / 2 + 70, 112, [1.0, 1.15, 1.3], 2.5)
    if 2.5 <= t < 5.0:
        words_line(frame, t, [("Aur", "white"), ("PEECHE", "blue"), ("baithe", "white"), ("log?", "white")],
                   120, 100, [2.7, 2.85, 3.0, 3.15], 5.0)
        chip(frame, t, 3.4, 5.0, (W / 2, H - 95), "Rear speakers: dull / missing", "dark", 40)
    if 5.0 <= t < 7.5:
        out = e_inout(prog(t, 7.1, 0.4))
        fo = 1 - out
        if t < 6.5:
            title(frame, t, 5.0, 6.5, "Upgrade kya karein?", H / 2 - 210, 92)
            chip(frame, t, 5.2, 6.5, (W / 2 - 230, H / 2 - 20), "FRONT?", "orange", 70)
            chip(frame, t, 5.9, 6.5, (W / 2 + 230, H / 2 - 20), "REAR?", "blue", 70)
        else:
            p = prog(t, 6.5, 0.22)
            s = (lerp(1.6, 1.0, e_out3(p)) if p < 1 else 1.0) * (1 + 0.8 * out)
            blit(frame, text_sprite("Kyun na", "black", 96, "white"), W / 2, H / 2 - 120, "cc",
                 scale=s, alpha=clamp(p * 3) * fo)
            blit(frame, text_sprite("DONO?", "black", 230, "orange", glow=True), W / 2, H / 2 + 60, "cc",
                 scale=s, alpha=clamp(p * 3) * fo)

    # ---------------- HOOK 7.5-12.5 split screen
    if 7.5 <= t < 12.5:
        fo = fade_out(t, 12.5, 0.15)
        darken(frame, 1 - GRAD_BOTTOM, 0.45 * prog(t, 7.6, 0.3) * fo)
        chip(frame, t, 7.7, 12.5, (W / 2, 70), "PRO SETUP KA POPULAR FORMULA", "dark", 32)
        words_line(frame, t, [("Front", "white"), ("Component,", "orange"), ("Rear", "white"),
                              ("Coaxial", "blue")], 175, 92, [8.0, 8.1, 8.3, 8.4], 12.5)
        for side, (big, small, st, ts) in enumerate((("FRONT", "COMPONENT", "orange", 9.0),
                                                     ("REAR", "COAXIAL", "blue", 9.15))):
            if t < ts:
                continue
            cx = W / 4 + side * W / 2
            sc, al = pop_in(t, ts)
            blit(frame, text_sprite(big, "black", 120, "white"), cx, H - 210, "cc", scale=sc, alpha=al * fo)
            blit(frame, pill_sprite(small, "black", 46, st, padx=30, pady=12), cx, H - 100, "cc",
                 scale=sc, alpha=al * fo)

    # ---------------- WHY 12.5-27.5
    if 12.5 <= t < 17.5:
        chip(frame, t, 13.0, 17.5, (80, 80), "01  FRONT STAGING", "orange", 40, "tl")
        title(frame, t, 14.6, 17.5, "Asli sound AAGE se aata hai", H - 110, 66)
    if 17.5 <= t < 21.25:
        i = idx(17.5)
        chip(frame, t, 18.4, 21.25, (80, H - 70), "FRONT  =  COMPONENT SET", "orange", 40, "bl")
        callout(frame, t, to_out(i, t, T_COMP_WOOFER), 17.8, 21.2, "WOOFER", "Mid + Bass", side=1, up=-1,
                dx=110, dy=110, run=140)
        callout(frame, t, to_out(i, t, T_COMP_TWEETER), 19.8, 21.2, "TWEETER", "Clarity + Stage", side=1, up=1,
                dx=110, dy=120, run=140)
    if 21.25 <= t < 25.0:
        chip(frame, t, 21.6, 25.0, (80, 80), "02  REAR FILL", "blue", 40, "tl")
        title(frame, t, 22.4, 25.0, "Coaxial = sound poori cabin mein", H - 110, 66)
    if 25.0 <= t < 27.5:
        i = idx(25.0)
        darken(frame, GRAD_BOTTOM, 0.6)
        bc = to_out(i, t, B_BOX_COAX); bp = to_out(i, t, B_BOX_COMP)
        chip(frame, t, 25.3, 27.5, (bc[0], bc[1] - 250), "REAR  •  COAXIAL", "blue", 40)
        chip(frame, t, 25.5, 27.5, (bp[0], bp[1] - 250), "FRONT  •  COMPONENT", "orange", 40)
        title(frame, t, 25.8, 27.5, "Dono saath =", H - 260, 70)
        stamp(frame, t, 26.0, 27.5, "BALANCED SOUND", H - 140, 120, "orange")

    # ---------------- WHO 27.5-45
    if 27.5 <= t < 37.5:
        words = [("Ye", "white"), ("aapke", "white"), ("liye", "white"), ("hai", "white"), ("agar...", "orange")]
        if t < 30.0:
            words_line(frame, t, words, 110, 96, [27.7 + 0.12 * k for k in range(5)], 99)
        else:
            darken(frame, GRAD_LEFT, 0.85 * prog(t, 30.0, 0.3) * fade_out(t, 37.5, 0.25))
            q = e_inout(prog(t, 30.0, 0.35))
            spr = text_sprite("Ye aapke liye hai agar...", "black", 96, "white")
            sw = spr[0].shape[1] - 2 * spr[1]
            s = lerp(1.0, 0.62, q)
            blit(frame, spr, lerp(W / 2, 130 + sw * 0.62 / 2, q), lerp(110, 250, q), "cc", scale=s,
                 alpha=fade_out(t, 37.4, 0.3))
            for k, (ts, txt) in enumerate(zip(TICKS, ["Poori car ka audio upgrade?",
                                                        "Rear mein bhi acchi awaaz?",
                                                        "Setup smart rakhna hai?"])):
                check_item(frame, t, ts, 410 + k * 130, txt, 37.4)
    if 37.5 <= t < 40.0:
        title(frame, t, 37.55, 40.0, "To ye", H / 2 - 200, 80)
        stamp(frame, t, 37.7, 40.0, "COMBO", H / 2 - 40, 230, "orange")
        title(frame, t, 38.1, 40.0, "aapke liye hai", H / 2 + 120, 80)
        chip(frame, t, 38.5, 40.0, (W / 2, H / 2 + 250), "FRONT COMPONENT  +  REAR COAXIAL", "dark", 40)
    if 40.0 <= t < 45.0:
        words_line(frame, t, [("Chaaron", "white"), ("taraf", "white"), ("se", "white"), ("FULL", "orange"),
                              ("SURROUND?", "orange")], 100, 76, [40.3 + 0.1 * k for k in range(5)], 45.0)
        stamp(frame, t, 42.0, 45.0, "4x COMPONENT", H - 160, 120, "orange")
        title(frame, t, 43.0, 45.0, "chaaron doors mein component bhi laga sakte ho", H - 62, 44)

    # ---------------- UNBOXING 45-65
    if 45.05 <= t < 47.5:
        i = idx(45.0)
        p = e_out3(prog(t, 45.05, 0.5))
        fo = fade_out(t, 47.45, 0.25)
        spr = text_sprite("UNBOXING", "black", 150, "white", tracking=int(lerp(60, 20, p)))
        blit(frame, spr, W / 2, 140, "cc", scale=lerp(1.25, 1.0, p), alpha=clamp(p * 2) * fo)
        underline(frame, t, 45.3, 47.45, W / 2, 225, 260)
        a = to_out(i, t, U_BOX_COMP); b = to_out(i, t, U_BOX_COAX)
        chip(frame, t, 45.6, 47.5, (a[0], a[1] + 260), "COMPONENT", "orange", 44)
        chip(frame, t, 45.9, 47.5, (b[0], b[1] + 260), "COAXIAL", "blue", 44)
    if 50.0 <= t < 52.5:
        darken(frame, GRAD_BOTTOM, 0.6 * prog(t, 50.1, 0.3) * fade_out(t, 52.5, 0.2))
        if t >= 50.3:
            sc, al = pop_in(t, 50.3)
            fo = fade_out(t, 52.45, 0.2)
            spr = text_sprite("Front + Rear = Full Cabin Sound", "black", 84, "white")
            blit(frame, spr, W / 2, H - 140, "cc", scale=sc, alpha=al * fo)
            underline(frame, t, 50.5, 52.45, W / 2 - 180, H - 82, 170, ORANGE, 10)
            underline(frame, t, 50.6, 52.45, W / 2 + 180, H - 82, 170, BLUE, 10)
    if 52.5 <= t < 61.25:
        chip(frame, t, 52.7, 61.25, (80, 80), "01  COMPONENT SET", "orange", 40, "tl")
    if 52.5 <= t < 56.25:
        for k, txt in enumerate(["2x Woofer", "2x Tweeter"]):
            ts = 53.6 + 0.25 * k
            if t >= ts:
                sc, al = pop_in(t, ts)
                blit(frame, pill_sprite(txt, "bold", 36, "dark", padx=22, pady=10), 80, 170 + k * 72, "tl",
                     scale=sc, alpha=al * fade_out(t, 56.2, 0.2))
    if 56.25 <= t < 58.75:
        callout(frame, t, track(idx(56.25), t, TRACK_WOOFER), 56.6, 58.7, "WOOFER", "Mid + Bass", side=1, up=-1,
                dx=150, dy=150, run=150)
    if 58.75 <= t < 61.25:
        callout(frame, t, track(idx(58.75), t, TRACK_TWEETER), 59.1, 61.2, "TWEETER", "Highs + Clarity",
                side=1, up=-1, dx=170, dy=150, run=150)
    if 61.25 <= t < 65.0:
        chip(frame, t, 61.5, 65.0, (80, 80), "02  COAXIAL PAIR", "blue", 40, "tl")
        callout(frame, t, track(idx(61.25), t, TRACK_COAX), 63.1, 64.95, "COAXIAL", "Woofer + Tweeter ek saath",
                side=1, up=-1, dx=150, dy=150, run=150, col=BLUE, style="blue")

    # ---------------- CLOSE 65-70
    if 65.0 <= t < 67.5:
        title(frame, t, 65.2, 67.5, "Ek combo,", H / 2 - 90, 110)
        title(frame, t, 65.8, 67.5, "poori car ka sound upgrade.", H / 2 + 50, 96, "orange", glow=True)
    if 67.5 <= t < 70.0:
        chip(frame, t, 67.8, 70.0, (W / 2, 95), "FRONT COMPONENT  +  REAR COAXIAL", "dark", 38)
        title(frame, t, 68.4, 70.0, "Drive safe, drive smart!", H - 110, 84)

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
