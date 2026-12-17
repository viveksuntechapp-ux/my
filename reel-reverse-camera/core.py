"""Shared engine for the NH ONE reels: sprites, compositing, camera moves,
transitions and on-demand 1080p frame loading. Graphics live in render.py."""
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
OR_TOP, OR_BOT = (255, 200, 122), (234, 124, 38)      # brand gradient (RGB)  = COMPONENT
BL_TOP, BL_BOT = (160, 222, 255), (64, 150, 235)      # sky-blue gradient (RGB) = COAXIAL
BLUE = (235, 165, 70)                                  # BGR solid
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
def make_lut(contrast, gamma=1.0, lift=0, gain=1.0):
    x = np.arange(256) / 255.0
    x = np.clip(x * gain + lift / 255, 0, 1) ** gamma
    s = x * x * (3 - 2 * x)
    return np.clip((1 - contrast) * x + contrast * s, 0, 1)


GRADES = {
    "table": dict(c=0.38, g=0.97, lift=2, gain=1.03, sat=1.15, warm=(1.04, 1.0, 0.95)),
    "unbox": dict(c=0.34, g=1.03, lift=-3, gain=1.00, sat=1.12, warm=(1.03, 1.0, 0.96)),
    "box":   dict(c=0.32, g=1.00, lift=0, gain=1.02, sat=1.08, warm=(1.02, 1.0, 0.97)),
    "feat":  dict(c=0.30, g=1.02, lift=-2, gain=1.00, sat=1.04, warm=(1.00, 1.0, 1.00)),
    "hero":  dict(c=0.30, g=1.00, lift=-2, gain=1.00, sat=1.08, warm=(1.01, 1.0, 0.98)),
}


@functools.lru_cache(None)
def grade_luts(name):
    cfg = GRADES[name]
    lut = make_lut(cfg["c"], cfg["g"], cfg["lift"], cfg["gain"])
    return [np.clip(lut * k * 255, 0, 255).astype(np.uint8) for k in cfg["warm"][::-1]], cfg["sat"]


def grade(f, name):
    if name not in GRADES:
        return f
    luts, sat = grade_luts(name)
    b, g, r = cv2.split(f)
    f2 = cv2.merge([cv2.LUT(b, luts[0]), cv2.LUT(g, luts[1]), cv2.LUT(r, luts[2])])
    gray = cv2.cvtColor(f2, cv2.COLOR_BGR2GRAY)
    return cv2.addWeighted(f2, sat, cv2.merge([gray, gray, gray]), 1 - sat, 0)


class Source:
    """Decodes a clip in windows on demand (1080p sources don't fit in RAM)."""
    WIN = 120

    def __init__(self, name, path):
        self.name, self.path = name, path
        self.w, self.h = SRC_SIZE[name]
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "csv=p=0", path], capture_output=True, text=True).stdout)
        self.n = int(dur * 30) - 1
        self.wins = {}   # start -> frames
        self.order = []

    def _load(self, start):
        cnt = min(self.WIN, self.n - start + 1)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start / 30.0:.4f}", "-i", self.path,
                              "-map", "0:v:0", "-frames:v", str(cnt), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             capture_output=True, check=True).stdout
        fr = np.frombuffer(raw, np.uint8).reshape(-1, self.h, self.w, 3)
        self.wins[start] = [grade(f, self.name) for f in fr]
        self.order.append(start)
        while len(self.order) > 3:
            del self.wins[self.order.pop(0)]

    def __len__(self):
        return self.n + 1

    def __getitem__(self, idx):
        idx = int(clamp(idx, 0, self.n))
        for s, frs in self.wins.items():
            if s <= idx < s + len(frs):
                return frs[idx - s]
        self._load(max(0, idx - 2))
        s = max(0, idx - 2)
        frs = self.wins[s]
        return frs[min(idx - s, len(frs) - 1)]


SRC = {}


def get_clips():
    if not SRC:
        for k, p in CLIPS.items():
            SRC[k] = Source(k, p)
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
    if fill in ("orange", "blue"):
        tp, bt = (OR_TOP, OR_BOT) if fill == "orange" else (BL_TOP, BL_BOT)
        bb = mask.getbbox() or (0, 0, W_, H_)
        col = Image.new("RGB", (W_, H_), bt)
        col.paste(gradient_fill(bb[2] - bb[0], bb[3] - bb[1], tp, bt), (bb[0], bb[1]))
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
    if style in ("orange", "blue"):
        tp, bt = (OR_TOP, OR_BOT) if style == "orange" else (BL_TOP, BL_BOT)
        bg = gradient_fill(img.size[0], img.size[1], tp, bt).convert("RGBA"); tcol = (20, 14, 8) if style == "orange" else (8, 18, 34)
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
    f = get_clips()["logo"][int(3.2 * 30)]  # logo frame used for the watermark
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
def shot_at(t):
    for i, s in enumerate(SHOTS):
        if s["t0"] <= t < s["t1"]:
            return i
    return len(SHOTS) - 1


def src_time(sh, t, t0=None, t1=None):
    t0 = sh["t0"] if t0 is None else t0
    t1 = sh["t1"] if t1 is None else t1
    if "freeze" in sh:
        return sh["freeze"], 1.0
    D = t1 - t0
    n = len(sh["segs"])
    local = t - t0
    k = int(clamp(local // (D / n), 0, n - 1))
    a, b = sh["segs"][k]
    seg_d = D / n
    sp = (b - a) / seg_d
    return a + (local - k * seg_d) * sp, sp


@functools.lru_cache(maxsize=24)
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


def src_frame(sh, t, t0=None, t1=None):
    clip = get_clips()[sh["clip"]]
    st, sp = src_time(sh, t, t0, t1)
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
    for T in BUMPS:
        if 0 <= t - T < 0.3:
            m *= 1 + 0.032 * math.exp(-(t - T) / 0.09)
    return m


def shake(t):
    dx = dy = 0.0
    for T in SHAKES:
        d = t - T
        if 0 <= d < 0.45:
            a = 14 * math.exp(-d / 0.11)
            dx += a * math.sin(d * 97.0); dy += a * math.cos(d * 71.0)
    return dx, dy


def view_matrix(sh, t, t0, t1, ow, oh, sw, shh, zmul=1.0, ease="inout", fx=True):
    """Source->output affine for a view (zoom z, centre c, optional rot)."""
    p = clamp((t - t0) / (t1 - t0))
    e = EASE[ease](p)
    z = lerp(sh["z"][0], sh["z"][1], e) * zmul * (bump(t) if fx else 1)
    cx = lerp(sh["c"][0][0], sh["c"][1][0], e) * sw
    cy = lerp(sh["c"][0][1], sh["c"][1][1], e) * shh
    rot = math.radians(lerp(*sh.get("rot", (0, 0)), e))
    cs, sn = abs(math.cos(rot)), abs(math.sin(rot))
    asp = oh / ow
    base_w, base_h = (shh / asp, shh) if sw * asp > shh else (sw, sw * asp)
    for _ in range(2):
        cw, ch = base_w / z, base_h / z
        hx = cw / 2 * cs + ch / 2 * sn; hy = cw / 2 * sn + ch / 2 * cs
        k = max(hx / (sw / 2), hy / (shh / 2))
        if k > 1:
            z *= k * 1.0005
        else:
            break
    cw, ch = base_w / z, base_h / z
    hx = cw / 2 * cs + ch / 2 * sn; hy = cw / 2 * sn + ch / 2 * cs
    cx = clamp(cx, hx, sw - hx); cy = clamp(cy, hy, shh - hy)
    s = ow / cw
    c, si = math.cos(rot), math.sin(rot)
    A = np.array([[s * c, -s * si], [s * si, s * c]])
    dx, dy = shake(t) if fx else (0, 0)
    tvec = np.array([ow / 2 + dx, oh / 2 + dy]) - A @ np.array([cx, cy])
    return np.hstack([A, tvec[:, None]])


def interp_keys(keys, st):
    if st <= keys[0][0]:
        return keys[0][1]
    if st >= keys[-1][0]:
        return keys[-1][1]
    for (ta, pa), (tb, pb) in zip(keys, keys[1:]):
        if ta <= st <= tb:
            e = e_inout2((st - ta) / (tb - ta))
            return (lerp(pa[0], pb[0], e), lerp(pa[1], pb[1], e))


def shot_matrix(i, t, zmul=1.0):
    sh = SHOTS[i]
    sw, shh = SRC_SIZE.get(sh["clip"], (W, H))
    if "ctrack" in sh:     # camera follows a tracked point (source px), with optional offset
        p = interp_keys(sh["ctrack"], src_time(sh, t)[0])
        off = sh.get("coff", (0, 0))
        c = ((p[0] + off[0]) / sw, (p[1] + off[1]) / shh)
        sh = dict(sh, c=(c, c))
    return view_matrix(sh, t, sh["t0"], sh["t1"], W, H, sw, shh, zmul, sh["ease"], sh["clip"] != "logo")


def to_out(i, t, pt):
    M = shot_matrix(i, t)
    return (M[0, 0] * pt[0] + M[0, 1] * pt[1] + M[0, 2], M[1, 0] * pt[0] + M[1, 1] * pt[1] + M[1, 2])


def track(i, t, keys):
    st = src_time(SHOTS[i], t)[0]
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


def finish(out, t, sharpen=True):
    if sharpen:
        bl = cv2.GaussianBlur(out, (0, 0), 1.4)
        out = cv2.addWeighted(out, 1.35, bl, -0.35, 0)
    cv2.multiply(out, VIGNETTE, dst=out, scale=1 / 255)
    gp, gn = GRAIN[int(t * 30) % len(GRAIN)]
    cv2.add(out, gp, dst=out); cv2.subtract(out, gn, dst=out)
    return out


SCENES = {}   # clip name -> fn(sh, t) returning a WxH canvas (car graphic, split screen)


def render_shot(i, t, zmul=1.0):
    sh = SHOTS[i]
    if sh["clip"] in SCENES:
        return SCENES[sh["clip"]](i, t, zmul)
    f = src_frame(sh, t)
    if sh["clip"] == "logo":
        return f.copy()
    M = shot_matrix(i, t, zmul)
    out = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return finish(out, t)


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
    S_ = SHOTS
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


def callout(frame, t, anchor, ts, te, title, sub, side=1, up=-1, dx=120, dy=105, run=170, col=ORANGE, style="orange"):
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
        circle(img, (ax, ay), r + 10 + 34 * ph, ox, oy, col, 3)
        cv2.circle(img, P(ax, ay, ox, oy), r * 16, col, -1, cv2.LINE_AA, SH)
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
        S_ = pill_sprite(sub, "bold", 30, style, padx=20, pady=8)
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


