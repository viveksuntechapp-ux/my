"""Edit decision list for 'Blaupunkt Front / Reverse View Camera (BC DH3.1 AHD)'.

Single source of truth for timing: renderer and audio engine both import it.
96 BPM -> beat 0.625 s, bar 2.5 s; cuts sit on the 1.25 s grid.
"""
import os

UP = "/root/.claude/uploads/779e3234-147c-55bd-bbb1-fbc238c09e9a"
CLIPS = {
    "box":   os.path.join(UP, "55f23acd-Box_video_close_up.mp4"),
    "hero":  os.path.join(UP, "06e8ff93-NH_ONE_logo_and_product_close_up.mp4"),
    "table": os.path.join(UP, "3835c16d-Product_table_top_video.mp4"),
    "unbox": os.path.join(UP, "de0e0607-Unboxing.mp4"),                      # 854x480 source
    "feat":  "/mnt/user-data/uploads/f9fe3cde-ed48-4b49-9ca6-9d3ee7b4937b/Features.mp4",
    "logo":  os.path.join(UP, "e947d6f9-NH_ONE_ENDING_16-9.mp4"),
}
SRC_SIZE = {"box": (1920, 1080), "hero": (1920, 1080), "table": (1920, 1080), "unbox": (854, 480),
            "feat": (1920, 1080), "logo": (1920, 1080)}

FPS = 30
W, H = 1920, 1080
BPM = 96
BEAT = 60.0 / BPM
BAR = BEAT * 4
LOGO_START = 65.0
LOGO_DUR = 9.1333
TOTAL = LOGO_START + LOGO_DUR

# ---- tracks in source pixels (measured on decoded frames)
# table close-up pan (1920x1080): camera body
TRACK_T_CAM = [(12.2, (1270, 700)), (13.0, (1030, 680)), (13.6, (1170, 690)), (14.4, (1530, 660))]
# table full layout 6.2 -> 7.6 s
LAYOUT = {
    "cam":   [(6.2, (1575, 850)), (7.6, (1590, 830))],
    "video": [(6.2, (835, 760)), (7.6, (820, 740))],
    "power": [(6.2, (1140, 780)), (7.6, (1160, 770))],
    "saw":   [(6.2, (600, 800)), (7.6, (575, 780))],
    "kit":   [(6.2, (405, 810)), (7.6, (365, 800))],
}
# unboxing (854x480): camera in hand; 15.6-16.3 lens faces the lens, 19-20 side view
TRACK_U_CAM = [(15.0, (400, 330)), (16.0, (410, 330)), (16.8, (500, 280)), (17.6, (450, 260)),
               (18.4, (470, 290)), (19.2, (480, 300)), (20.0, (440, 300))]


def N(p, w=1920, h=1080):
    return (p[0] / w, p[1] / h)


def NU(p):
    return N(p, 854, 480)


SHOTS = [
    # ===== HOOK 0-6.25 ===================================================
    dict(t0=0.0, t1=1.25, clip="table", segs=[(12.2, 13.2)], z=(1.55, 1.75), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_T_CAM, ease="inout", tin="cut"),
    dict(t0=1.25, t1=3.75, clip="unbox", segs=[(15.2, 18.4)], z=(1.30, 1.50), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_U_CAM, coff=(0, 20), ease="inout", tin="punch"),
    dict(t0=3.75, t1=6.25, clip="lot", mode="park", z=(1.12, 1.0), c=((.52, .5), (.5, .5)), ease="out3",
         tin="whip"),
    # ===== WHY 6.25-16.25 ================================================
    dict(t0=6.25, t1=8.75, clip="unbox", segs=[(15.5, 16.4)], z=(1.55, 2.05), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_U_CAM, ease="inout", tin="zoomblur"),
    dict(t0=8.75, t1=11.25, clip="lot", mode="zones", z=(1.0, 1.10), c=((.5, .5), (.47, .5)), ease="inout",
         tin="flash"),
    dict(t0=11.25, t1=13.75, clip="lot", mode="mirror", z=(1.10, 1.0), c=((.53, .5), (.5, .5)), ease="inout",
         tin="cut"),
    dict(t0=13.75, t1=16.25, clip="lot", mode="cam", z=(1.0, 1.14), c=((.5, .5), (.42, .5)), ease="inout",
         tin="glitch"),
    # ===== WHO 16.25-26.25 ===============================================
    dict(t0=16.25, t1=18.75, clip="table", segs=[(17.6, 20.6)], z=(1.20, 1.05), c=((.58, .55), (.58, .55)),
         ease="out3", tin="whip", dim=0.25),
    dict(t0=18.75, t1=21.25, clip="feat", segs=[(1.0, 3.5)], z=(1.25, 1.40), c=((.35, .42), (.35, .40)),
         ease="inout", tin="cut"),
    dict(t0=21.25, t1=23.75, clip="table", segs=[(9.0, 11.0)], z=(1.10, 1.25), c=((.6, .5), (.62, .5)),
         ease="inout", tin="cut", dim=0.25),
    dict(t0=23.75, t1=26.25, clip="feat", segs=[(15.4, 17.9)], z=(1.45, 1.25), c=((.35, .40), (.35, .42)),
         ease="out3", tin="cut"),
    # ===== REVEAL / UNBOXING 26.25-41.25 =================================
    dict(t0=26.25, t1=28.75, clip="box", segs=[(5.6, 8.1)], z=(1.12, 1.30), c=((.52, .5), (.55, .5)),
         ease="inout", tin="zoomblur"),
    dict(t0=28.75, t1=31.25, clip="unbox", segs=[(0.0, 2.5)], z=(1.25, 1.08), c=(NU((420, 230)), NU((430, 260))),
         ease="out3", tin="flash"),
    dict(t0=31.25, t1=33.75, clip="unbox", segs=[(3.5, 8.0)], z=(1.05, 1.18), c=((.55, .40), (.55, .40)),
         ease="inout", tin="whip"),
    dict(t0=33.75, t1=36.25, clip="unbox", segs=[(12.5, 15.5)], z=(1.20, 1.32), c=(NU((440, 320)), NU((430, 320))),
         ease="inout", tin="cut"),
    dict(t0=36.25, t1=38.75, clip="unbox", segs=[(22.5, 25.5), (26.0, 28.6)], z=(1.10, 1.20),
         c=((.52, .55), (.52, .55)), ease="inout", tin="punch"),
    dict(t0=38.75, t1=41.25, clip="table", segs=[(6.2, 7.6)], z=(1.02, 1.12), c=((.52, .6), (.52, .62)),
         ease="inout", tin="flash"),
    # ===== FEATURES 41.25-60 =============================================
    dict(t0=41.25, t1=45.0, clip="table", segs=[(12.2, 13.6)], z=(1.75, 2.05), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_T_CAM, coff=(0, 40), ease="inout", tin="zoomblur"),
    dict(t0=45.0, t1=46.25, clip="unbox", segs=[(19.2, 20.0)], z=(1.35, 1.55), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_U_CAM, ease="inout", tin="whip"),
    dict(t0=46.25, t1=48.75, clip="fov", z=(1.12, 1.0), c=((.5, .55), (.5, .5)), ease="out3", tin="punch"),
    dict(t0=48.75, t1=52.5, clip="unbox", segs=[(17.4, 19.4)], z=(1.30, 1.55), c=((.5, .5), (.5, .5)),
         ctrack=TRACK_U_CAM, ease="inout", tin="whip"),
    dict(t0=52.5, t1=56.25, clip="temp", z=(1.0, 1.10), c=((.5, .5), (.5, .5)), ease="inout", tin="glitch"),
    dict(t0=56.25, t1=60.0, clip="box", segs=[(9.0, 12.6)], z=(1.10, 1.28), c=((.5, .5), (.5, .48)),
         ease="inout", tin="flash"),
    # ===== CLOSE 60-65 ===================================================
    dict(t0=60.0, t1=62.5, clip="hero", segs=[(0.0, 2.5)], z=(1.18, 1.03), c=((.5, .45), (.5, .45)),
         ease="out3", tin="zoomblur"),
    dict(t0=62.5, t1=65.0, clip="hero", segs=[(3.7, 6.4)], z=(1.12, 1.24), c=((.5, .64), (.5, .62)),
         ease="inout", tin="cut"),
    # ===== END CARD ======================================================
    dict(t0=LOGO_START, t1=TOTAL, clip="logo", segs=[(0.0, LOGO_DUR)], z=(1, 1), c=((.5, .5), (.5, .5)),
         ease="lin", tin="dip"),
]
for _s in SHOTS:
    _s.setdefault("grade", _s["clip"])

# camera "bumps" on the beat (3-second rule kept alive inside long shots)
BUMPS = ([1.25 + i * BEAT * 2 for i in range(2)] +
         [41.25 + i * BEAT * 2 for i in range(30) if 41.25 + i * BEAT * 2 < 60.0])
SHAKES = [6.25, 13.75, 26.25]

# sound cues for graphics
POPS = [0.25, 0.9, 4.1, 4.7, 9.0, 9.6, 10.2, 11.5, 14.0, 16.5, 19.0, 21.5, 24.0, 26.6, 27.2, 29.1,
        33.9, 36.5, 37.5, 39.0, 39.3, 39.6, 39.9, 40.2, 42.6, 43.0, 45.2, 46.6, 49.0, 49.6, 52.8, 56.5,
        57.5, 58.9, 60.3, 61.0, 62.8, 63.4]
TICKS = [16.5, 19.0, 21.5, 24.0]
STAMPS = [6.6, 15.0, 25.1, 41.6, 47.3, 55.1]
ERRORS = [12.0, 12.4]        # "mirror can't see" buzzers
