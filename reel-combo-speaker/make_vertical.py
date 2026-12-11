"""Reframe the finished 16:9 reel into a 9:16 Instagram Reel.

Layout (1080x1920):
  - background: the same video, cover-scaled, blurred and darkened
  - centre: the full 16:9 frame at 1080 px wide (nothing cropped, so the
    left/right-placed graphics survive), edges feathered into the background
  - top: NH ONE logo + title; bottom: product info + site
    (both inside Instagram's UI-safe zone; they fade out for the end card)

  python3 make_vertical.py INPUT.mp4 OUTPUT.mp4 [END_CARD_START_SEC]
"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image
import core as R  # reuse brand fonts / sprite builders

VW, VH = 1080, 1920
FG_H = 608                       # 1920x1080 -> 1080x608
FG_Y = (VH - FG_H) // 2          # 656


def logo_png(width):
    f = subprocess.run(["ffmpeg", "-v", "error", "-ss", "3.2", "-i", R.CLIPS["logo"], "-map", "0:v:0",
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       capture_output=True, check=True).stdout
    f = np.frombuffer(f, np.uint8).reshape(1080, 1920, 3)
    crop = f[300:740, 420:1500].astype(np.float32)
    a = np.clip((crop.max(axis=2) - 55) / 130, 0, 1)
    rgb = np.clip(crop / np.maximum(a[..., None], 0.35), 0, 255)
    spr = np.dstack([rgb, a * 255]).astype(np.uint8)
    ys, xs = np.where(a > 0.05)
    spr = spr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h = int(spr.shape[0] * width / spr.shape[1])
    import cv2
    return cv2.resize(spr, (width, h), interpolation=cv2.INTER_AREA)


def build_overlay(path):
    canvas = np.zeros((VH, VW, 3), np.uint8)
    alpha_canvas = np.zeros((VH, VW), np.float32)

    def put(spr, x, y, anchor="cc"):
        # composite a BGRA sprite into a transparent canvas (straight alpha)
        if isinstance(spr, tuple):
            spr = spr[0]
        h, w = spr.shape[:2]
        x0 = int(x - {"l": 0, "c": w / 2, "r": w}[anchor[1]])
        y0 = int(y - {"t": 0, "c": h / 2, "b": h}[anchor[0]])
        a = spr[:, :, 3:4].astype(np.float32) / 255
        roi = canvas[y0:y0 + h, x0:x0 + w].astype(np.float32)
        ra = alpha_canvas[y0:y0 + h, x0:x0 + w][..., None]
        out_a = a + ra * (1 - a)
        rgb = (spr[:, :, :3] * a + roi * ra * (1 - a)) / np.maximum(out_a, 1e-6)
        canvas[y0:y0 + h, x0:x0 + w] = rgb.astype(np.uint8)
        alpha_canvas[y0:y0 + h, x0:x0 + w] = out_a[..., 0]

    put(logo_png(250), VW / 2, 300)
    put(R.text_sprite("COMBO SPEAKER SETUP", "black", 80, "white"), VW / 2, 445)
    # colour-coded formula: orange = component, blue = coaxial
    a = R.pill_sprite("FRONT COMPONENT", "black", 36, "orange", padx=24, pady=10)
    b = R.pill_sprite("REAR COAXIAL", "black", 36, "blue", padx=24, pady=10)
    p = R.text_sprite("+", "black", 56, "white")
    wa, wb, wp = a.shape[1], b.shape[1], p[0].shape[1] - 2 * p[1]
    gap = 14
    x0 = VW / 2 - (wa + wp + wb + 2 * gap) / 2
    put(a, x0 + wa / 2, 548)
    put(p, x0 + wa + gap + wp / 2, 544)
    put(b, x0 + wa + wp + 2 * gap + wb / 2, 548)
    put(R.pill_sprite('6.5" 2-WAY  •  Hyundai DirectFit', "bold", 40), VW / 2, 1370)
    put(R.text_sprite("www.nhone.in", "semi", 40, (235, 235, 235)), VW / 2, 1465)
    bgra = np.dstack([canvas, (alpha_canvas * 255).astype(np.uint8)])
    Image.fromarray(bgra[:, :, [2, 1, 0, 3]], "RGBA").save(path)


def build_mask(path, feather=36):
    """Alpha mask that softens the top/bottom edge of the centre video."""
    y = np.arange(FG_H, dtype=np.float32)
    a = np.clip(np.minimum(y, FG_H - 1 - y) / feather, 0, 1)
    a = a * a * (3 - 2 * a)
    m = np.repeat((a * 255).astype(np.uint8)[:, None], VW, 1)
    Image.fromarray(m, "L").save(path)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    end_card = float(sys.argv[3]) if len(sys.argv) > 3 else 70.0
    tmp = tempfile.mkdtemp()
    ov, mk = os.path.join(tmp, "overlay.png"), os.path.join(tmp, "mask.png")
    build_overlay(ov); build_mask(mk)
    fade_st = end_card - 0.45
    fc = (
        "[0:v:0]split=2[a][b];"
        # background: cover-fill, blur, darken, slightly desaturate
        "[a]scale=-2:1920,crop=1080:1920,gblur=sigma=70,eq=brightness=-0.20:saturation=0.70,"
        "format=yuv420p[bg];"
        # centre video with feathered top/bottom edge
        f"[b]scale=1080:{FG_H}:flags=lanczos,format=rgba[fg0];"
        "[2:v]format=gray[m];[fg0][m]alphamerge[fg];"
        f"[bg][fg]overlay=0:{FG_Y}[v1];"
        # header/footer graphics, faded out for the end card
        f"[1:v]format=rgba,fade=t=out:st={fade_st:.2f}:d=0.45:alpha=1[ov];"
        "[v1][ov]overlay=0:0:shortest=1,format=yuv420p[v]"
    )
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src,
           "-loop", "1", "-framerate", "30", "-i", ov,
           "-loop", "1", "-framerate", "30", "-i", mk,
           "-filter_complex", fc, "-map", "[v]", "-map", "0:a:0",
           "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-profile:v", "high", "-r", "30",
           "-c:a", "copy", "-shortest", "-movflags", "+faststart", dst]
    subprocess.run(cmd, check=True)
    print("wrote", dst)
