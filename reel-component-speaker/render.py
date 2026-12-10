"""Frame-accurate renderer for 'Reel 2: Component Speaker'.

  python3 render.py full  OUT_DIR            -> OUT_DIR/video_noaudio.mp4
  python3 render.py still OUT_DIR t1 t2 ...  -> preview PNGs at those times
"""
import os, sys, subprocess, math, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from edl import *

cv2.setNumThreads(4)
FD = "/usr/share/fonts/opentype/inter/"
FONTS = {
    "black": FD + "InterDisplay-Black.otf",
    "xbold": FD + "InterDisplay-ExtraBold.otf",
    "bold": FD + "Inter-Bold.otf",
    "semi": FD + "Inter-SemiBold.otf",
    "med": FD + "Inter-Medium.otf",
}
OR_TOP, OR_BOT = (255, 200, 122), (234, 124, 38)      # brand gradient (RGB)
ORANGE = (60, 150, 245)                                # BGR solid
WHITE = (255, 255, 255)


# ============================================================ easing helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def e_out3(p): return 1 - (1 - p) ** 3
def e_inout(p): return p * p * (3 - 2 * p)
def e_inout2(p): return 0.5 - 0.5 * math.cos(math.pi * p)
def e_back(p, s=1.9):
    p -= 1
    return 1 + p * p * ((s + 1) * p + s)


EASE = {"lin": lambda p: p, "out3": e_out3, "inout": e_inout, "inout2": e_inout2}


def prog(t, ts, d):
    return clamp((t - ts) / d)


def lerp(a, b, e):
    return a + (b - a) * e


# ============================================================ source loading
def load_clip(path):
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0", path],
                          capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(info[0]), int(info[1])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-f", "rawvideo",
                          "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def make_lut(contrast, gamma=1.0, lift=0, gain=1.0):
    x = np.arange(256) / 255.0
    x = np.clip(x * gain + lift / 255, 0, 1) ** gamma
    s = x * x * (3 - 2 * x)
    return np.clip((1 - contrast) * x + contrast * s, 0, 1)


def grade_frames(frames, name):
    """Per-clip colour grade so three different shoots feel like one."""
    cfg = {
        "table": dict(c=0.40, g=0.95, lift=4, gain=1.04, sat=1.18, warm=(1.04, 1.0, 0.95)),
        "unbox": dict(c=0.55, g=1.10, lift=-6, gain=1.00, sat=1.22, warm=(1.05, 1.0, 0.93)),
        "box":   dict(c=0.35, g=1.02, lift=0, gain=1.02, sat=1.08, warm=(1.02, 1.0, 0.97)),
    }[name]
    lut = make_lut(cfg["c"], cfg["g"], cfg["lift"], cfg["gain"])
    luts = [np.clip(lut * k * 255, 0, 255).astype(np.uint8) for k in cfg["warm"][::-1]]  # BGR
    out = np.empty_like(frames)
    for i, f in enumerate(frames):
        b, g, r = cv2.split(f)
        f2 = cv2.merge([cv2.LUT(b, luts[0]), cv2.LUT(g, luts[1]), cv2.LUT(r, luts[2])])
        gray = cv2.cvtColor(f2, cv2.COLOR_BGR2GRAY)
        gray3 = cv2.merge([gray, gray, gray])
        out[i] = cv2.addWeighted(f2, cfg["sat"], gray3, 1 - cfg["sat"], 0)
    return out


SRC = {}


def get_clips():
    if not SRC:
        for k in ("box", "table", "unbox"):
            SRC[k] = grade_frames(load_clip(CLIPS[k]), k)
        SRC["logo"] = load_clip(CLIPS["logo"])
    return SRC


# ============================================================ sprites (PIL)
@functools.lru_cache(None)
def font(name, size):
    return ImageFont.truetype(FONTS[name], size)


def gradient_fill(w, h, top=OR_TOP, bot=OR_BOT):
    g = np.linspace(0, 1, h)[:, None, None]
    arr = np.array(top)[None, None, :] * (1 - g) + np.array(bot)[None, None, :] * g
    return Image.fromarray(np.repeat(arr, w, 1).astype(np.uint8), "RGB")


def to_bgra(img):
    a = np.array(img.convert("RGBA"))
    return a[:, :, [2, 1, 0, 3]].copy()


@functools.lru_cache(None)
def text_sprite(text, fname="black", size=100, fill="white", tracking=0, shadow=0.6, glow=False):
    f = font(fname, size)
    pad = int(size * 0.35) + 10
    if tracking:
        widths = [f.getlength(ch) for ch in text]
        tw = int(sum(widths) + tracking * (len(text) - 1))
    else:
        tw = int(f.getlength(text))
    asc, desc = f.getmetrics()
    th = asc + desc
    W_, H_ = tw + pad * 2, th + pad * 2
    mask = Image.new("L", (W_, H_), 0)
    d = ImageDraw.Draw(mask)
    if tracking:
        x = pad
        for ch, wd in zip(text, widths):
            d.text((x, pad), ch, font=f, fill=255)
            x += wd + tracking
    else:
        d.text((pad, pad), text, font=f, fill=255)
    if fill == "orange":
        bb = mask.getbbox() or (0, 0, W_, H_)
        col = Image.new("RGB", (W_, H_), OR_BOT)
        col.paste(gradient_fill(bb[2] - bb[0], bb[3] - bb[1]), (bb[0], bb[1]))
    else:
        col = Image.new("RGB", (W_, H_), WHITE if fill == "white" else fill)
    out = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    if shadow:
        sh = mask.filter(ImageFilter.GaussianBlur(size * 0.07 + 3))
        sh = sh.point(lambda v: int(v * shadow))
        sh_img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        sh_img.putalpha(sh)
        out.alpha_composite(sh_img, (0, int(size * 0.05) + 2))
    if glow:
        gl = mask.filter(ImageFilter.GaussianBlur(size * 0.18)).point(lambda v: int(v * 0.55))
        gimg = Image.new("RGBA", (W_, H_), OR_BOT + (0,))
        gimg.putalpha(gl)
        out.alpha_composite(gimg)
    txt = col.convert("RGBA")
    txt.putalpha(mask)
    out.alpha_composite(txt)
    spr = to_bgra(out)
    spr = spr[:, :, :]
    return spr, pad  # pad lets callers align the real glyph box


@functools.lru_cache(None)
def pill_sprite(text, fname="bold", size=44, style="orange", padx=34, pady=16, icon=None):
    f = font(fname, size)
    tw = int(f.getlength(text))
    asc, desc = f.getmetrics()
    icon_w = int(size * 1.45) if icon else 0
    w, h = tw + padx * 2 + icon_w, asc + desc + pady * 2
    S = 2  # supersample for clean edges
    img = Image.new("RGBA", ((w + 40) * S, (h + 40) * S), (0, 0, 0, 0))
    # shadow
    shm = Image.new("L", img.size, 0)
    ImageDraw.Draw(shm).rounded_rectangle([20 * S, 26 * S, (20 + w) * S, (26 + h) * S], radius=h * S // 2, fill=150)
    shm = shm.filter(ImageFilter.GaussianBlur(10 * S))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); sh.putalpha(shm)
    img.alpha_composite(sh)
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([20 * S, 20 * S, (20 + w) * S, (20 + h) * S], radius=h * S // 2, fill=255)
    if style == "orange":
        bg = gradient_fill(img.size[0], img.size[1]).convert("RGBA"); tcol = (20, 14, 8)
        bg.putalpha(m)
    else:  # dark glass with orange rim
        bg = Image.new("RGBA", img.size, (14, 14, 16, 0))
        bg.putalpha(m.point(lambda v: int(v * 0.82)))
        rim = Image.new("L", img.size, 0)
        ImageDraw.Draw(rim).rounded_rectangle([20 * S, 20 * S, (20 + w) * S, (20 + h) * S], radius=h * S // 2,
                                              outline=255, width=3 * S)
        rimc = Image.new("RGBA", img.size, OR_BOT + (0,)); rimc.putalpha(rim)
        bg.alpha_composite(rimc)
        tcol = (255, 255, 255)
    img.alpha_composite(bg)
    d = ImageDraw.Draw(img)
    fS = font(fname, size * S)
    x0 = (20 + padx) * S
    if icon == "warn":
        cx, cy, r = x0 + int(size * 0.5) * S, (20 + h / 2) * S, size * 0.55 * S
        d.polygon([(cx, cy - r), (cx + r * 1.1, cy + r * 0.8), (cx - r * 1.1, cy + r * 0.8)], fill=OR_TOP)
        d.rectangle([cx - 2.2 * S, cy - r * 0.45, cx + 2.2 * S, cy + r * 0.25], fill=(20, 14, 8))
        d.ellipse([cx - 3 * S, cy + r * 0.38, cx + 3 * S, cy + r * 0.38 + 6 * S], fill=(20, 14, 8))
        x0 += icon_w * S
    if icon == "x":
        cx, cy, rr = x0 + int(size * 0.5) * S, (20 + h / 2) * S, size * 0.62 * S
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(225, 50, 50))
        k = rr * 0.42
        d.line([cx - k, cy - k, cx + k, cy + k], fill=(255, 255, 255), width=int(6 * S))
        d.line([cx - k, cy + k, cx + k, cy - k], fill=(255, 255, 255), width=int(6 * S))
        x0 += icon_w * S
    d.text((x0, (20 + pady) * S), text, font=fS, fill=tcol)
    img = img.resize((img.size[0] // S, img.size[1] // S), Image.LANCZOS)
    return to_bgra(img)


@functools.lru_cache(None)
def panel_sprite(w, h, radius=28, alpha=0.78, rim=True):
    S = 2
    img = Image.new("RGBA", ((w + 60) * S, (h + 60) * S), (0, 0, 0, 0))
    shm = Image.new("L", img.size, 0)
    ImageDraw.Draw(shm).rounded_rectangle([30 * S, 40 * S, (30 + w) * S, (40 + h) * S], radius=radius * S, fill=170)
    shm = shm.filter(ImageFilter.GaussianBlur(18 * S))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); sh.putalpha(shm); img.alpha_composite(sh)
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([30 * S, 30 * S, (30 + w) * S, (30 + h) * S], radius=radius * S,
                                        fill=int(255 * alpha))
    bg = Image.new("RGBA", img.size, (16, 15, 18, 0)); bg.putalpha(m); img.alpha_composite(bg)
    if rim:
        r = Image.new("L", img.size, 0)
        ImageDraw.Draw(r).rounded_rectangle([30 * S, 30 * S, (30 + w) * S, (30 + h) * S], radius=radius * S,
                                            outline=255, width=3 * S)
        rc = gradient_fill(*img.size).convert("RGBA"); rc.putalpha(r); img.alpha_composite(rc)
    img = img.resize((img.size[0] // S, img.size[1] // S), Image.LANCZOS)
    return to_bgra(img)


def pil_speaker(d, cx, cy, r, S):
    """Stylised driver icon (drawn at supersampled scale S)."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(38, 38, 42), outline=(235, 235, 235), width=int(3 * S))
    d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78], outline=(110, 110, 115), width=int(2 * S))
    d.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], fill=(58, 58, 64))
    d.ellipse([cx - r * 0.28, cy - r * 0.28, cx + r * 0.28, cy + r * 0.28], fill=OR_BOT)


@functools.lru_cache(None)
def way_card(kind):
    """2-WAY / 3-WAY explainer card."""
    w, h, S = 560, 470, 2
    base = Image.fromarray(panel_sprite(w, h)[:, :, [2, 1, 0, 3]], "RGBA").resize(((w + 60) * S, (h + 60) * S))
    d = ImageDraw.Draw(base)
    title = "2-WAY" if kind == 2 else "3-WAY"
    ft = font("black", 104 * S)
    tw = ft.getlength(title)
    tm = Image.new("L", base.size, 0)
    ImageDraw.Draw(tm).text(((base.size[0] - tw) / 2, 58 * S), title, font=ft, fill=255)
    gc = gradient_fill(*base.size).convert("RGBA"); gc.putalpha(tm); base.alpha_composite(gc)
    cy = 330 * S
    if kind == 2:
        items = [("Woofer", 92), ("Tweeter", 42)]
        xs = [base.size[0] / 2 - 120 * S, base.size[0] / 2 + 140 * S]
    else:
        items = [("Woofer", 80), ("Mid", 58), ("Tweeter", 36)]
        xs = [base.size[0] / 2 - 175 * S, base.size[0] / 2 + 20 * S, base.size[0] / 2 + 185 * S]
    fl = font("semi", 34 * S)
    for (lbl, r), x in zip(items, xs):
        pil_speaker(d, x, cy - 20 * S, r * S, S)
        lw = fl.getlength(lbl)
        d.text((x - lw / 2, cy + 92 * S), lbl, font=fl, fill=(235, 235, 235))
    base = base.resize((w + 60, h + 60), Image.LANCZOS)
    return to_bgra(base)


@functools.lru_cache(None)
def logo_sprite(width=190):
    f = get_clips()["logo"][int(3.2 * 30)]
    crop = f[300:740, 420:1500].astype(np.float32)
    lum = crop.max(axis=2)
    a = np.clip((lum - 55) / 130, 0, 1)
    rgb = np.clip(crop / np.maximum(a[..., None], 0.35), 0, 255)
    spr = np.dstack([rgb, a * 255]).astype(np.uint8)
    ys, xs = np.where(a > 0.05)
    spr = spr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    hgt = int(spr.shape[0] * width / spr.shape[1])
    return cv2.resize(spr, (width, hgt), interpolation=cv2.INTER_AREA)


# ============================================================ compositing
def blit(frame, spr, x, y, anchor="cc", scale=1.0, alpha=1.0, wipe=1.0, wipe_dir="lr"):
    if alpha <= 0.003 or scale <= 0.01 or wipe <= 0:
        return
    if isinstance(spr, tuple):
        spr = spr[0]
    if abs(scale - 1) > 1e-3:
        spr = cv2.resize(spr, None, fx=scale, fy=scale,
                         interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    h, w = spr.shape[:2]
    if wipe < 1:
        if wipe_dir == "lr":
            spr = spr[:, : max(1, int(w * wipe))]
        else:  # bottom-up reveal
            cut = int(h * (1 - wipe)); spr = spr[cut:]; y += cut if anchor[0] == "t" else 0
    hh, ww = spr.shape[:2]
    ax = {"l": 0, "c": w / 2, "r": w}[anchor[1]]
    ay = {"t": 0, "c": h / 2, "b": h}[anchor[0]]
    x0, y0 = int(round(x - ax)), int(round(y - ay))
    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(frame.shape[1], x0 + ww), min(frame.shape[0], y0 + hh)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    s = spr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = s[:, :, 3:4].astype(np.float32) * (alpha / 255.0)
    roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = (roi * (1 - a) + s[:, :, :3] * a).astype(np.uint8)


def overlay_alpha(frame, alpha, draw, roi=None):
    """Draw with cv2 (opaque, AA) then blend in at `alpha` within roi."""
    if alpha <= 0.003:
        return
    x0, y0, x1, y1 = roi if roi else (0, 0, W, H)
    x0, y0 = max(0, int(x0)), max(0, int(y0)); x1, y1 = min(W, int(x1)), min(H, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    sub = frame[y0:y1, x0:x1]
    ov = sub.copy()
    draw(ov, -x0, -y0)
    if alpha >= 0.999:
        sub[:] = ov
    else:
        cv2.addWeighted(ov, alpha, sub, 1 - alpha, 0, dst=sub)


def P(x, y, ox, oy, k=4):
    return (int(round((x + ox) * (1 << k))), int(round((y + oy) * (1 << k))))


SH = 4  # cv2 sub-pixel shift bits


def line(img, a, b, ox, oy, col, th):
    cv2.line(img, P(*a, ox, oy), P(*b, ox, oy), col, th, cv2.LINE_AA, SH)


def circle(img, c, r, ox, oy, col, th):
    cv2.circle(img, P(*c, ox, oy), int(r * 16), col, th, cv2.LINE_AA, SH)


# precomputed masks
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIGNETTE = np.clip(1.0 - 0.38 * (((_xx - W / 2) / (W * 0.62)) ** 2 + ((_yy - H / 2) / (H * 0.70)) ** 2), 0.55, 1)
VIGNETTE = (np.dstack([VIGNETTE] * 3) * 255).astype(np.uint8)
GRAD_BOTTOM = np.clip((_yy - H * 0.45) / (H * 0.55), 0, 1) ** 1.3
GRAD_LEFT = np.clip(1 - _xx / (W * 0.62), 0, 1) ** 1.2
del _yy, _xx
_rng = np.random.default_rng(3)
GRAIN = [(_rng.normal(0, 3.2, (H // 2, W // 2))).astype(np.float32) for _ in range(6)]
GRAIN = [cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR) for g in GRAIN]
GRAIN = [(np.clip(g, 0, 255).astype(np.uint8), np.clip(-g, 0, 255).astype(np.uint8)) for g in GRAIN]


def darken(frame, mask, amount):
    if amount <= 0.003:
        return
    m = (255 * (1 - amount * mask)).astype(np.uint8)
    cv2.multiply(frame, cv2.merge([m, m, m]), dst=frame, scale=1 / 255)


# ============================================================ camera / shots
CUR = {"shots": SHOTS, "bumps": BUMPS, "shakes": SHAKES}


def use_timeline(intro):
    CUR["shots"] = INTRO_SHOTS if intro else SHOTS
    CUR["bumps"] = INTRO_BUMPS if intro else BUMPS
    CUR["shakes"] = INTRO_SHAKES if intro else SHAKES


def shot_at(t):
    S_ = CUR["shots"]
    for i, s in enumerate(S_):
        if s["t0"] <= t < s["t1"]:
            return i
    return len(S_) - 1


def src_time(sh, t):
    if "freeze" in sh:
        return sh["freeze"], 1.0
    D = sh["t1"] - sh["t0"]
    n = len(sh["segs"])
    local = t - sh["t0"]
    k = int(clamp(local // (D / n), 0, n - 1))
    a, b = sh["segs"][k]
    seg_d = D / n
    sp = (b - a) / seg_d
    return a + (local - k * seg_d) * sp, sp


@functools.lru_cache(maxsize=48)
def treated(clip, idx, blur, dim, desat=0):
    f = get_clips()[clip][idx]
    if desat:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        f = cv2.addWeighted(f, 1 - desat, cv2.merge([g, g, g]), desat, 0)
    if blur:
        f = cv2.GaussianBlur(f, (0, 0), blur)
    if dim:
        f = cv2.convertScaleAbs(f, alpha=1 - dim)
    return f


def src_frame(sh, t):
    clip = get_clips()[sh["clip"]]
    st, sp = src_time(sh, t)
    fi = st * 30.0
    n = len(clip)
    i0 = int(clamp(math.floor(fi), 0, n - 1))
    i1 = int(clamp(i0 + 1, 0, n - 1))
    blur, dim, ds = sh.get("blur", 0), sh.get("dim", 0), sh.get("desat", 0)
    f0 = treated(sh["clip"], i0, blur, dim, ds)
    if sp >= 1.5 or (sp < 0.95 and "freeze" not in sh):
        f1 = treated(sh["clip"], i1, blur, dim, ds)
        wgt = 0.5 if sp >= 1.5 else fi - math.floor(fi)
        return cv2.addWeighted(f0, 1 - wgt, f1, wgt, 0)
    return f0


def bump(t):
    m = 1.0
    for T in CUR["bumps"]:
        if 0 <= t - T < 0.3:
            m *= 1 + 0.032 * math.exp(-(t - T) / 0.09)
    return m


def shake(t):
    dx = dy = 0.0
    for T in CUR["shakes"]:
        d = t - T
        if 0 <= d < 0.45:
            a = 16 * math.exp(-d / 0.11)
            dx += a * math.sin(d * 97.0); dy += a * math.cos(d * 71.0)
    return dx, dy


def shot_matrix(i, t, zmul=1.0):
    sh = CUR["shots"][i]
    sw, shh = (852 if sh["clip"] == "box" else 854), 480
    if sh["clip"] == "logo":
        sw, shh = 1920, 1080
    p = clamp((t - sh["t0"]) / (sh["t1"] - sh["t0"]))
    e = EASE[sh["ease"]](p)
    z = lerp(sh["z"][0], sh["z"][1], e) * zmul * (bump(t) if sh["clip"] != "logo" else 1)
    cx = lerp(sh["c"][0][0], sh["c"][1][0], e) * sw
    cy = lerp(sh["c"][0][1], sh["c"][1][1], e) * shh
    rot = math.radians(lerp(*sh.get("rot", (0, 0)), e))
    cs, sn = abs(math.cos(rot)), abs(math.sin(rot))
    for _ in range(2):
        cw = sw / z; ch = cw * H / W
        hx = cw / 2 * cs + ch / 2 * sn; hy = cw / 2 * sn + ch / 2 * cs
        k = max(hx / (sw / 2), hy / (shh / 2))
        if k > 1:
            z *= k * 1.0005
        else:
            break
    cw = sw / z; ch = cw * H / W
    hx = cw / 2 * cs + ch / 2 * sn; hy = cw / 2 * sn + ch / 2 * cs
    cx = clamp(cx, hx, sw - hx); cy = clamp(cy, hy, shh - hy)
    s = W / cw
    c, si = math.cos(rot), math.sin(rot)
    A = np.array([[s * c, -s * si], [s * si, s * c]])
    dx, dy = shake(t) if sh["clip"] != "logo" else (0, 0)
    tvec = np.array([W / 2 + dx, H / 2 + dy]) - A @ np.array([cx, cy])
    return np.hstack([A, tvec[:, None]])


def to_out(i, t, pt):
    M = shot_matrix(i, t)
    return (M[0, 0] * pt[0] + M[0, 1] * pt[1] + M[0, 2], M[1, 0] * pt[0] + M[1, 1] * pt[1] + M[1, 2])


def track(i, t, keys):
    st = src_time(CUR["shots"][i], t)[0]
    if st <= keys[0][0]:
        p = keys[0][1]
    elif st >= keys[-1][0]:
        p = keys[-1][1]
    else:
        for (ta, pa), (tb, pb) in zip(keys, keys[1:]):
            if ta <= st <= tb:
                e = (st - ta) / (tb - ta)
                p = (lerp(pa[0], pb[0], e), lerp(pa[1], pb[1], e))
                break
    return to_out(i, t, p)


def render_shot(i, t, zmul=1.0):
    sh = CUR["shots"][i]
    f = src_frame(sh, t)
    if sh["clip"] == "logo":
        return f.copy()
    M = shot_matrix(i, t, zmul)
    out = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    bl = cv2.GaussianBlur(out, (0, 0), 1.6)
    out = cv2.addWeighted(out, 1.55, bl, -0.55, 0)
    cv2.multiply(out, VIGNETTE, dst=out, scale=1 / 255)
    gp, gn = GRAIN[int(t * 30) % len(GRAIN)]
    cv2.add(out, gp, dst=out); cv2.subtract(out, gn, dst=out)
    return out


def radial_blur(img, strength):
    if strength < 0.02:
        return img
    acc = img.astype(np.float32)
    n = 5
    for k in range(1, n):
        s = 1 + 0.025 * strength * k
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
        acc += cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return (acc / n).astype(np.uint8)


WIN = {"whip": (0.18, 0.18), "zoomblur": (0.2, 0.3), "flash": (0.1, 0.35), "glitch": (0.06, 0.18),
       "punch": (0.0, 0.24), "dip": (0.3, 0.4), "cut": (0, 0)}


def video_layer(t):
    """Returns (frame, post) where post holds flash/dip amounts."""
    i = shot_at(t)
    post = {"flash": 0.0, "dip": 0.0}
    S_ = CUR["shots"]
    cands = [(S_[i]["t0"], S_[i]["tin"], i - 1, i)]
    if i + 1 < len(S_):
        cands.append((S_[i + 1]["t0"], S_[i + 1]["tin"], i, i + 1))
    for T, kind, a, b in cands:
        pre, pst = WIN[kind]
        if not (T - pre <= t < T + pst) or a < 0:
            continue
        cur = b if t >= T else a
        if kind == "punch":
            e = e_out3(prog(t, T, pst))
            return render_shot(cur, t, 1 + 0.11 * (1 - e)), post
        if kind == "flash":
            post["flash"] = (t - (T - pre)) / pre if t < T else (1 - (t - T) / pst) ** 2
            return render_shot(cur, t), post
        if kind == "dip":
            post["dip"] = (t - (T - pre)) / pre if t < T else 1 - (t - T) / pst
            return render_shot(cur, t), post
        if kind == "whip":
            p = e_inout2((t - (T - pre)) / (pre + pst))
            A, B = render_shot(a, t), render_shot(b, t)
            off = int(p * W)
            canvas = np.empty_like(A)
            canvas[:, : W - off] = A[:, off:]
            canvas[:, W - off:] = B[:, : off]
            k = int(260 * math.sin(math.pi * p)) | 1
            if k > 2:
                canvas = cv2.blur(canvas, (k, 1))
            return canvas, post
        if kind == "zoomblur":
            if t < T:
                q = (t - (T - pre)) / pre
                return radial_blur(render_shot(a, t, 1 + 0.55 * q * q), q * 1.6), post
            r = (t - T) / pst
            return radial_blur(render_shot(b, t, 1 + 0.35 * (1 - r) ** 2), (1 - r) * 1.6), post
        if kind == "glitch":
            fi = int(t * 30)
            rr = np.random.default_rng(fi)
            src = render_shot(b if (t >= T or rr.random() < 0.4) else a, t)
            out = src.copy()
            dx = int(rr.integers(10, 34))
            out[:, :, 2] = np.roll(src[:, :, 2], dx, 1)
            out[:, :, 0] = np.roll(src[:, :, 0], -dx, 1)
            for _ in range(7):
                y0 = int(rr.integers(0, H - 40)); hgt = int(rr.integers(8, 70))
                out[y0:y0 + hgt] = np.roll(out[y0:y0 + hgt], int(rr.integers(-140, 140)), 1)
            return out, post
    return render_shot(i, t), post


# ============================================================ graphics
def pop_in(t, ts, d=0.32):
    p = prog(t, ts, d)
    return e_back(p) if p < 1 else 1.0, clamp(p * 2.5)


def fade_out(t, te, d=0.22):
    return clamp((te - t) / d)


def words_line(frame, t, words, y, size, starts, t_out, fname="black", gap=None):
    sprites = [text_sprite(w, fname, size, col) for w, col in words]
    gap = gap or size * 0.28
    widths = [s[0].shape[1] - 2 * s[1] for s in sprites]
    total = sum(widths) + gap * (len(words) - 1)
    x = W / 2 - total / 2
    fo = fade_out(t, t_out)
    for (spr, pad), wd, ts in zip(sprites, widths, starts):
        if t < ts:
            x += wd + gap; continue
        sc, al = pop_in(t, ts)
        sc *= lerp(0.85, 1.0, fo)
        blit(frame, spr, x + wd / 2, y, "cc", scale=sc, alpha=al * fo)
        x += wd + gap


def callout(frame, t, anchor, ts, te, title, sub, side=1, up=-1, dx=120, dy=105, run=170):
    if not (ts <= t < te):
        return
    fo = fade_out(t, te, 0.25)
    ax, ay = anchor
    bx, by = ax + side * dx, ay + up * dy
    cx = bx + side * run
    pl = e_out3(prog(t, ts, 0.38))
    seg1 = min(pl / 0.45, 1); seg2 = clamp((pl - 0.45) / 0.55)

    def draw(img, ox, oy):
        r = 13
        ph = ((t - ts) % 1.0)
        circle(img, (ax, ay), r + 10 + 34 * ph, ox, oy, ORANGE, 3)
        cv2.circle(img, P(ax, ay, ox, oy), r * 16, ORANGE, -1, cv2.LINE_AA, SH)
        circle(img, (ax, ay), r, ox, oy, WHITE, 3)
        if seg1 > 0:
            line(img, (ax, ay), (ax + (bx - ax) * seg1, ay + (by - ay) * seg1), ox, oy, WHITE, 4)
        if seg2 > 0:
            line(img, (bx, by), (bx + (cx - bx) * seg2, by), ox, oy, WHITE, 4)

    xs = sorted([ax, cx]); ys = sorted([ay, by])
    overlay_alpha(frame, fo, draw, (xs[0] - 70, ys[0] - 70, xs[1] + 70, ys[1] + 70))
    tw = prog(t, ts + 0.28, 0.32)
    if tw > 0:
        T_, pad = text_sprite(title, "black", 70, "white", shadow=0.85)
        S_ = pill_sprite(sub, "bold", 30, "orange", padx=20, pady=8)
        gap = 40
        if side > 0:
            tx = bx + gap
            blit(frame, T_, tx - pad, by + pad - 6, "bl", alpha=fo, wipe=e_out3(tw))
            blit(frame, S_, tx - 20, by - 10, "tl", alpha=fo * clamp(tw * 1.5))
        else:
            tx = bx - gap
            blit(frame, T_, tx + pad, by + pad - 6, "br", alpha=fo * clamp(tw * 1.5))
            blit(frame, S_, tx + 20, by - 10, "tr", alpha=fo * clamp(tw * 1.5))


def check_item(frame, t, ts, y, text, t_out):
    if t < ts:
        return
    fo = fade_out(t, t_out, 0.25)
    p = e_out3(prog(t, ts, 0.35))
    x = 175 - 40 * (1 - p)
    ck = prog(t, ts + 0.05, 0.25)

    def draw(img, ox, oy):
        cv2.circle(img, P(x, y, ox, oy), 32 * 16, ORANGE, -1, cv2.LINE_AA, SH)
        pts = [(x - 14, y + 1), (x - 4, y + 12), (x + 15, y - 11)]
        if ck > 0:
            q = ck * 2
            a = pts[1] if q >= 1 else (pts[0][0] + (pts[1][0] - pts[0][0]) * q, pts[0][1] + (pts[1][1] - pts[0][1]) * q)
            line(img, pts[0], a, ox, oy, (20, 20, 20), 7)
            if q > 1:
                q2 = q - 1
                b = (pts[1][0] + (pts[2][0] - pts[1][0]) * q2, pts[1][1] + (pts[2][1] - pts[1][1]) * q2)
                line(img, pts[1], b, ox, oy, (20, 20, 20), 7)

    overlay_alpha(frame, p * fo, draw, (x - 45, y - 45, x + 45, y + 45))
    spr, pad = text_sprite(text, "bold", 60, "white")
    blit(frame, spr, x + 60 - pad, y, "cl", alpha=p * fo)


def g_staging(frame, t):
    """Front-staging animation: L/R drivers throwing sound to a centre stage."""
    a = prog(t, 16.35, 0.4) * fade_out(t, 20.0, 0.2)
    if a <= 0:
        return
    cy = 610
    L, R = (W / 2 - 470, cy), (W / 2 + 470, cy)

    def draw(img, ox, oy):
        for k in range(4):
            ph = (t * 1.25 + k / 4) % 1.0
            rad = 70 + ph * 330
            col = tuple(int(c * (1 - ph) ** 1.2) for c in ORANGE)
            cv2.ellipse(img, P(*L, ox, oy), (int(rad * 16), int(rad * 16)), 0, -38, 38, col, 5, cv2.LINE_AA, SH)
            cv2.ellipse(img, P(*R, ox, oy), (int(rad * 16), int(rad * 16)), 0, 142, 218, col, 5, cv2.LINE_AA, SH)
        for c in (L, R):
            cv2.circle(img, P(*c, ox, oy), 62 * 16, (42, 38, 38), -1, cv2.LINE_AA, SH)
            circle(img, c, 62, ox, oy, (235, 235, 235), 4)
            circle(img, c, 44, ox, oy, (115, 110, 110), 2)
            cv2.circle(img, P(*c, ox, oy), 20 * 16, ORANGE, -1, cv2.LINE_AA, SH)
        # centre stage + EQ bars dancing on the beat
        beat = math.exp(-((t % BEAT) / 0.12))
        cv2.ellipse(img, P(W / 2, cy + 105, ox, oy), (210 * 16, 30 * 16), 0, 0, 360, ORANGE, 3, cv2.LINE_AA, SH)
        for k in range(11):
            hgt = 26 + 150 * abs(math.sin(t * 5.1 + k * 0.85)) * (0.55 + 0.45 * beat) * (1 - abs(k - 5) / 7)
            x = W / 2 + (k - 5) * 30
            cv2.rectangle(img, (int(x - 9 + ox), int(cy + 92 - hgt + oy)), (int(x + 9 + ox), int(cy + 92 + oy)),
                          (90, 185, 255) if k % 2 else ORANGE, -1, cv2.LINE_AA)

    overlay_alpha(frame, a, draw, (0, cy - 420, W, cy + 160))
    sc, al = pop_in(t, 16.5)
    fo = fade_out(t, 20.0, 0.2)
    spr = text_sprite("CLARITY", "black", 150, "white", tracking=6)
    blit(frame, spr, W / 2 - 40, 225, "cc", scale=sc, alpha=al * fo)
    # bouncing up-arrow next to the word
    if t >= 16.6:
        bob = 10 * math.sin((t - 16.6) * 7)
        ax = W / 2 - 40 + spr[0].shape[1] / 2 - spr[1] + 25
        def arrow(img, ox, oy):
            pts = np.array([[ax, 175 + bob], [ax + 44, 228 + bob], [ax + 16, 228 + bob], [ax + 16, 280 + bob],
                            [ax - 16, 280 + bob], [ax - 16, 228 + bob], [ax - 44, 228 + bob]])
            pts = ((pts + [ox, oy]) * 16).astype(np.int32)
            cv2.fillPoly(img, [pts], ORANGE, cv2.LINE_AA, SH)
        overlay_alpha(frame, prog(t, 16.6, 0.25) * fo, arrow, (ax - 60, 150, ax + 60, 310))
    sc2, al2 = pop_in(t, 18.0)
    blit(frame, text_sprite("Music ek stage par bajta hua", "semi", 58, "white"), W / 2, 900, "cc",
         scale=sc2, alpha=al2 * fo)


def g_angle(frame, t):
    if not (12.6 <= t < 16.3):
        return
    a = prog(t, 12.7, 0.3) * fade_out(t, 16.25, 0.2)
    O = (1430, 760)
    ang = 34 * e_inout(prog(t, 13.0, 1.4))
    Ln = 300

    def draw(img, ox, oy):
        line(img, O, (O[0] + Ln, O[1]), ox, oy, WHITE, 5)
        ex = O[0] + Ln * math.cos(math.radians(ang)); ey = O[1] - Ln * math.sin(math.radians(ang))
        line(img, O, (ex, ey), ox, oy, ORANGE, 7)
        if ang > 0.5:
            cv2.ellipse(img, P(*O, ox, oy), (180 * 16, 180 * 16), 0, -ang, 0, ORANGE, 4, cv2.LINE_AA, SH)
        cv2.circle(img, P(ex, ey, ox, oy), 22 * 16, (40, 36, 36), -1, cv2.LINE_AA, SH)
        circle(img, (ex, ey), 22, ox, oy, WHITE, 3)
        cv2.circle(img, P(ex, ey, ox, oy), 8 * 16, ORANGE, -1, cv2.LINE_AA, SH)
        cv2.circle(img, P(*O, ox, oy), 9 * 16, WHITE, -1, cv2.LINE_AA, SH)

    overlay_alpha(frame, a, draw, (O[0] - 40, O[1] - 260, O[0] + Ln + 60, O[1] + 40))
    fo = fade_out(t, 16.25, 0.2)
    sc, al = pop_in(t, 12.75)
    blit(frame, text_sprite("Tweeter angle par", "black", 76, "white"), 1430, 330, "cc", scale=sc, alpha=al * fo)
    sc, al = pop_in(t, 13.1)
    blit(frame, text_sprite("= Front staging", "xbold", 66, "orange"), 1430, 425, "cc", scale=sc, alpha=al * fo)


def graphics(frame, t):
    # ----- legibility gradients
    if t < 5.0:
        darken(frame, GRAD_BOTTOM, 0.7 * fade_out(t, 5.0, 0.15))
    if 5.0 <= t < 8.75:
        darken(frame, GRAD_LEFT, 0.75 * prog(t, 5.0, 0.3) * fade_out(t, 8.75, 0.25))
    if 12.5 <= t < 16.25:
        darken(frame, 1 - GRAD_LEFT * 0.9, 0.55 * prog(t, 12.5, 0.3) * fade_out(t, 16.25, 0.2))
    if 22.3 <= t < 30.0:
        darken(frame, GRAD_LEFT, 0.8 * prog(t, 22.3, 0.3) * fade_out(t, 30.0, 0.3))
    if 51.3 <= t < 55.0:
        darken(frame, GRAD_BOTTOM, 0.75 * prog(t, 52.2, 0.3) * fade_out(t, 55.0, 0.2))

    # ----- 0-2.5 hook line
    if t < 2.5:
        words_line(frame, t, [("Sound", "orange"), ("quality", "orange"), ("chahiye?", "white")],
                   H - 190, 124, [0.15, 0.45, 0.80], 2.5)
    # ----- 2.5-5 "Ye dekho" + viewfinder
    if 2.5 <= t < 5.0:
        fo = fade_out(t, 5.0, 0.12)
        sc, al = pop_in(t, 2.6)
        spr = text_sprite("Ye dekho", "black", 150, "white")
        blit(frame, spr, W / 2, H - 200, "cc", scale=sc, alpha=al * fo)
        uw = e_out3(prog(t, 2.8, 0.35))
        def ul(img, ox, oy):
            cv2.rectangle(img, (int(W / 2 - 300 + ox), int(H - 108 + oy)),
                          (int(W / 2 - 300 + 600 * uw + ox), int(H - 96 + oy)), ORANGE, -1)
        overlay_alpha(frame, fo, ul, (W / 2 - 320, H - 120, W / 2 + 320, H - 80))
        q = e_out3(prog(t, 2.6, 0.45))
        hw, hh = lerp(860, 640, q), lerp(470, 330, q)
        cyv = H / 2 - 70
        def vf(img, ox, oy):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    x, y = W / 2 + sx * hw, cyv + sy * hh
                    line(img, (x, y), (x - sx * 80, y), ox, oy, ORANGE, 8)
                    line(img, (x, y), (x, y - sy * 80), ox, oy, ORANGE, 8)
        overlay_alpha(frame, q * fo, vf)
    # ----- 5-8.75 product title
    if 5.2 <= t < 8.75:
        fo = e_out3(fade_out(t, 8.75, 0.3))
        sl = -60 * (1 - fo)
        sc, al = pop_in(t, 5.25)
        blit(frame, pill_sprite("INTRODUCING", "bold", 34), 130 - 20 + sl, 360, "cl", scale=sc, alpha=al * fo)
        spr = text_sprite("COMPONENT", "black", 132, "white")
        blit(frame, spr, 130 - spr[1] + sl, 500, "cl", alpha=fo, wipe=e_out3(prog(t, 5.4, 0.45)))
        sp2 = text_sprite("SPEAKER SYSTEM", "xbold", 62, "orange", tracking=10)
        blit(frame, sp2, 130 - sp2[1] + sl, 600, "cl", alpha=prog(t, 5.55, 0.3) * fo,
             wipe=e_out3(prog(t, 5.55, 0.45)))
    # ----- 8.75-12.5 woofer / tweeter callouts (freeze-frame pan)
    if 8.75 <= t < 12.5:
        i = 3
        callout(frame, t, to_out(i, t, P_TABLE_WOOFER), 9.05, 10.9, "WOOFER", "Bass + Mid", side=1, up=-1)
        callout(frame, t, to_out(i, t, P_TABLE_TWEETER), 11.1, 12.45, "TWEETER", "Highs + Detail", side=1, up=-1)
        fo = fade_out(t, 12.5, 0.2)
        sc, al = pop_in(t, 9.0)
        blit(frame, pill_sprite("Woofer + Tweeter = ALAG ALAG", "bold", 40, "dark"), W / 2, 90, "cc",
             scale=sc, alpha=al * fo)
    # ----- 12.5-16.25 angle mounting
    g_angle(frame, t)
    # ----- 16.25-20 staging
    if 16.25 <= t < 20.0:
        g_staging(frame, t)
    # ----- 20-22.65 headline that flies into the checklist title
    if 20.0 <= t < 30.0:
        words = [("Ye", "white"), ("aapke", "white"), ("liye", "white"), ("hai", "white"), ("agar...", "orange")]
        if t < 22.3:
            words_line(frame, t, words, H / 2, 112, [20.2 + 0.14 * k for k in range(5)], 99)
        else:
            q = e_inout(prog(t, 22.3, 0.35))
            spr = text_sprite("Ye aapke liye hai agar...", "black", 112, "white")
            fo = fade_out(t, 29.9, 0.3)
            sw = spr[0].shape[1] - 2 * spr[1]
            s = lerp(1.0, 0.56, q)
            x = lerp(W / 2, 130 + sw * 0.56 / 2, q); y = lerp(H / 2, 250, q)
            blit(frame, spr, x, y, "cc", scale=s, alpha=fo)
        for k, (ts, txt) in enumerate(zip(TICKS, ["Detailed sound chahiye?", "Quality mein zero compromise?",
                                                    "Pure SQ ka shauk hai?"])):
            check_item(frame, t, ts, 400 + k * 125, txt, 29.9)
    # ----- 30-35 2-way / 3-way cards
    if 30.0 <= t < 35.0:
        fo = fade_out(t, 35.0, 0.2)
        sc, al = pop_in(t, 30.1)
        blit(frame, text_sprite("2-WAY ya 3-WAY?", "black", 78, "white"), W / 2, 150, "cc", scale=sc, alpha=al * fo)
        sc, al = pop_in(t, 30.2, 0.4)
        blit(frame, way_card(2), W / 2 - 330, 520, "cc", scale=sc, alpha=al * fo)
        sc, al = pop_in(t, 32.6, 0.4)
        blit(frame, way_card(3), W / 2 + 330, 520, "cc", scale=sc, alpha=al * fo)
        if t >= 32.9:
            sc, al = pop_in(t, 32.9)
            blit(frame, pill_sprite("+ MID", "black", 30, padx=22, pady=8), W / 2 + 350, 470, "cc", scale=sc, alpha=al * fo)
        sc, al = pop_in(t, 33.3)
        blit(frame, pill_sprite("Apni requirement + budget se chuno", "bold", 46), W / 2, 880, "cc",
             scale=sc, alpha=al * fo)
    # ----- 35-37.5 UNBOXING slam
    if 35.05 <= t < 37.5:
        p = e_out3(prog(t, 35.05, 0.5))
        fo = fade_out(t, 37.45, 0.25)
        trk = int(lerp(70, 22, p))
        spr = text_sprite("UNBOXING", "black", 196, "white", tracking=trk)
        blit(frame, spr, W / 2, H / 2 - 20, "cc", scale=lerp(1.25, 1.0, p) * lerp(1.15, 1, fo), alpha=clamp(p * 2) * fo)
        uw = e_out3(prog(t, 35.35, 0.4))
        def ul(img, ox, oy):
            cv2.rectangle(img, (int(W / 2 - 330 * uw + ox), int(H / 2 + 105 + oy)),
                          (int(W / 2 + 330 * uw + ox), int(H / 2 + 119 + oy)), ORANGE, -1)
        overlay_alpha(frame, fo, ul, (W / 2 - 340, H / 2 + 95, W / 2 + 340, H / 2 + 130))
    # ----- unboxing callouts
    if 45.9 <= t < 47.5:
        callout(frame, t, track(15, t, TRACK_WOOFER), 46.0, 47.45, "WOOFER", "6.5\" driver", side=1, up=-1,
                dx=150, dy=150, run=150)
    if 51.4 <= t < 55.0:
        callout(frame, t, track(17, t, TRACK_TWEETER), 51.55, 54.95, "TWEETER", "Highs + Detail", side=-1, up=-1,
                dx=170, dy=150, run=150)
        sc, al = pop_in(t, 52.4, 0.4)
        fo = fade_out(t, 55.0, 0.2)
        blit(frame, pill_sprite("Tweeter ki mounting jagah pehle dekh lein", "bold", 48, "dark", icon="warn"),
             W / 2, H - 120 + 30 * (1 - clamp(al)), "cc", scale=sc, alpha=al * fo)
    # ----- 55-57.5 close
    if 55.0 <= t < 57.5:
        fo = 1.0
        sc, al = pop_in(t, 55.15)
        blit(frame, text_sprite("Clarity chahiye?", "black", 104, "white"), W / 2, H / 2 - 120, "cc", scale=sc, alpha=al)
        p = e_out3(prog(t, 55.7, 0.3))
        if t >= 55.7:
            blit(frame, text_sprite("To COMPONENT.", "black", 158, "orange", glow=True), W / 2, H / 2 + 30, "cc",
                 scale=lerp(1.45, 1.0, p), alpha=clamp(p * 2))
        sc, al = pop_in(t, 56.2)
        blit(frame, pill_sprite("Drive safe, drive smart!", "bold", 46), W / 2, H / 2 + 210, "cc", scale=sc, alpha=al)

    # ----- persistent: watermark + retention progress bar
    if t < LOGO_START:
        persistent(frame, t + INTRO, fade_out(t, LOGO_START - 0.05, 0.3))


def persistent(frame, T, fo):
    """Watermark + retention progress bar; T is absolute reel time."""
    if True:
        lg = logo_sprite(180)
        blit(frame, lg, W - 60, 52, "tr", alpha=0.9 * fo)
        pw = int(W * clamp(T / (INTRO + LOGO_START)))
        def bar(img, ox, oy):
            cv2.rectangle(img, (0, H - 7 + oy), (W, H + oy), (60, 60, 60), -1)
            cv2.rectangle(img, (0, H - 7 + oy), (pw, H + oy), ORANGE, -1)
        overlay_alpha(frame, 0.9 * fo, bar, (0, H - 7, W, H))


def flat_wave(frame, t, a):
    """A weak, flat waveform: what 'dull' sound looks like."""
    def draw(img, ox, oy):
        xs = np.linspace(160, W - 160, 220)
        amp = 6 + 4 * math.sin(t * 3)
        ys = H - 165 + amp * np.sin(xs * 0.045 + t * 9) * np.sin(xs * 0.007 + t * 2)
        pts = (np.stack([xs + ox, ys + oy], 1) * 16).astype(np.int32)
        cv2.polylines(img, [pts], False, (150, 150, 150), 4, cv2.LINE_AA, SH)
    overlay_alpha(frame, a, draw, (140, H - 200, W - 140, H - 130))


@functools.lru_cache(None)
def problem_pill(text):
    """Dark pill with a red X badge."""
    spr = pill_sprite(text, "bold", 54, "dark", padx=36, pady=16).copy()
    h = spr.shape[0]
    return spr, h


def intro_graphics(frame, t):
    # ---- 0-2.5: Q1
    if t < 2.5:
        fo = fade_out(t, 2.5, 0.15)
        words_line(frame, t, [("Gaane", "white"), ("sunte", "white"), ("ho...", "white")],
                   H / 2 - 95, 96, [0.25, 0.4, 0.55], 2.5)
        words_line(frame, t, [("par", "white"), ("MAZA", "orange"), ("nahi", "white"), ("aata?", "white")],
                   H / 2 + 40, 118, [1.0, 1.2, 1.4, 1.6], 2.5)
    if t < 5.0:
        flat_wave(frame, t, 0.8 * prog(t, 0.1, 0.4) * fade_out(t, 5.0, 0.2))
    # ---- 2.5-5: pain points with X marks
    if 2.5 <= t < 5.0:
        fo = fade_out(t, 5.0, 0.15)
        for k, (ts, txt) in enumerate(zip(INTRO_ERRS, ["Vocals dabe hue?", "Bass muddy?", "Detail missing?"])):
            if t < ts:
                continue
            sc, al = pop_in(t, ts)
            # a little horizontal "error" shake as each lands
            jit = 14 * math.sin((t - ts) * 60) * math.exp(-(t - ts) / 0.08)
            y = 330 + k * 150
            spr = pill_sprite(txt, "bold", 56, "dark", padx=30, pady=16, icon="x")
            blit(frame, spr, W / 2 - 330 + jit, y, "cl", scale=sc, alpha=al * fo)
    # ---- 5-7.5: "To aapko kya chahiye?" + giant question mark
    if 5.0 <= t < 7.5:
        out = e_inout(prog(t, 7.1, 0.4))           # rush toward camera into the flash
        fo = 1 - out
        grow = 1 + 0.7 * out
        p = prog(t, 5.0, 0.35)
        beat = math.exp(-((t - 5.0) % BEAT) / 0.1) if t > 5.3 else 0
        q = text_sprite("?", "black", 420, "orange", glow=True)
        wob = 1 + 0.06 * beat
        blit(frame, q, W / 2, H / 2 - 150, "cc", scale=e_back(p) * wob * grow, alpha=clamp(p * 3) * fo)
        sprs = [("To", "white"), ("aapko", "white"), ("kya", "orange"), ("chahiye?", "white")]
        if out < 1:
            words_line(frame, t, sprs, H / 2 + 200, 104, [5.15, 5.4, 5.65, 5.9], 99)
    # ---- brand + progress bar from the very first frame
    persistent(frame, t, prog(t, 0.0, 0.3))


def compose_full(T):
    """Absolute reel time: intro (0..INTRO) then the main edit."""
    if T < INTRO:
        use_timeline(True)
        frame, post = video_layer(T)
        if post["flash"] > 0:
            a = clamp(post["flash"])
            cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0, dst=frame)
        intro_graphics(frame, T)
        w = (T - (INTRO - 0.12)) / 0.12          # white flash into the hook
        if w > 0:
            cv2.addWeighted(frame, 1 - clamp(w), np.full_like(frame, 255), clamp(w), 0, dst=frame)
        return frame
    use_timeline(False)
    t = T - INTRO
    frame = compose(t)
    if t < 0.4:  # flash decays as the hook lands in full colour
        a = (1 - t / 0.4) ** 2
        cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0, dst=frame)
    return frame


def compose(t):
    frame, post = video_layer(t)
    if post["flash"] > 0:
        a = clamp(post["flash"])
        cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0, dst=frame)
    graphics(frame, t)
    if post["dip"] > 0:
        cv2.convertScaleAbs(frame, dst=frame, alpha=1 - clamp(post["dip"]))
    return frame


# ============================================================ main
if __name__ == "__main__":
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    get_clips()
    if mode == "still":
        for ts in sys.argv[3:]:
            cv2.imwrite(os.path.join(out, f"still_{float(ts):06.2f}.jpg"), compose_full(float(ts)),
                        [cv2.IMWRITE_JPEG_QUALITY, 88])
        sys.exit()
    nframes = int(round(TOTAL_FULL * FPS))
    t_from = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    t_to = float(sys.argv[4]) if len(sys.argv) > 4 else TOTAL_FULL
    f0, f1 = int(round(t_from * FPS)), min(nframes, int(round(t_to * FPS)))
    path = os.path.join(out, sys.argv[5] if len(sys.argv) > 5 else "video_noaudio.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                            "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    import time
    st = time.time()
    for fi in range(f0, f1):
        enc.stdin.write(compose_full(fi / FPS).tobytes())
        if fi % 150 == 0:
            print(f"frame {fi}/{f1}  {time.time() - st:.0f}s", flush=True)
    enc.stdin.close(); enc.wait()
    print("done", path, f"{time.time() - st:.0f}s")
