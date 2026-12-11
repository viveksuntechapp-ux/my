"""Edit decision list for 'Combo: Front Component + Rear Coaxial'.

Single source of truth for timing: renderer and audio engine both import it.
96 BPM -> beat 0.625 s, bar 2.5 s; cuts sit on the 1.25 s grid.

Colour code used everywhere: COMPONENT = brand orange, COAXIAL = sky blue.
"""
import os

UP = "/root/.claude/uploads/779e3234-147c-55bd-bbb1-fbc238c09e9a"
CLIPS = {
    "box":   os.path.join(UP, "739e9333-Combo_spekaer_scene_001.mp4"),
    "table": os.path.join(UP, "1c398607-Combo_speaker_scene_table_top_view.mp4"),
    "unbox": "/mnt/user-data/uploads/03d8f4b2-08f9-42e3-a4f4-6e81cb5099e8/Combo speaker senne unboxing.mp4",
    "logo":  os.path.join(UP, "d7136ba4-NH_ONE_ENDING_16-9.mp4"),
}
SRC_SIZE = {k: (1920, 1080) for k in CLIPS}

FPS = 30
W, H = 1920, 1080
BPM = 96
BEAT = 60.0 / BPM
BAR = BEAT * 4
LOGO_START = 70.0
LOGO_DUR = 9.1333
TOTAL = LOGO_START + LOGO_DUR

# ---- anchors in source pixels (1920x1080), measured from stills
T_COMP_WOOFER = (1065, 795)     # table: component woofer (front)
T_COMP_WOOFER_B = (495, 795)    # table: component woofer (back, adapter)
T_COMP_TWEETER = (472, 375)     # table: component tweeter
T_COAX_FRONT = (1335, 292)      # table: coaxial (front, centre tweeter)
T_COAX_BACK = (802, 307)        # table: coaxial (back)
U_BOX_COMP = (840, 560)         # unbox t~1: left box = component (IP-HYU62)
U_BOX_COAX = (1320, 560)        # unbox t~1: right box = coaxial (IP-HYU6C)
B_BOX_COAX = (520, 420)         # box clip settled: left box = coaxial
B_BOX_COMP = (1450, 450)        # box clip settled: right box = component
TRACK_WOOFER = [(47.0, (998, 578)), (48.0, (1000, 600)), (49.0, (960, 640)), (50.5, (930, 650))]
TRACK_TWEETER = [(56.6, (900, 518)), (58.0, (900, 518)), (59.6, (900, 530))]
TRACK_COAX = [(28.5, (990, 600)), (29.7, (990, 578)), (31.0, (1000, 600))]


def N(p, w=1920, h=1080):
    return (p[0] / w, p[1] / h)


def sub(clip, segs=None, freeze=None, z=(1, 1), c=((.5, .5), (.5, .5)), **kw):
    d = dict(clip=clip, z=z, c=c, **kw)
    if freeze is not None:
        d["freeze"] = freeze
    else:
        d["segs"] = segs
    return d


SHOTS = [
    # ===== INTRO 0-7.5: question-led =====================================
    dict(t0=0.0, t1=2.5, clip="box", segs=[(0.0, 2.5)], z=(1.30, 1.12), c=((.5, .5), (.52, .5)),
         ease="inout", tin="cut", grade="box", desat=0.45, blur=3, dim=0.45),
    dict(t0=2.5, t1=5.0, clip="car", mode="intro", z=(1.0, 1.10), c=((.5, .52), (.46, .52)),
         ease="inout", tin="whip"),
    dict(t0=5.0, t1=7.5, clip="table", freeze=10.0, z=(1.15, 1.35), c=((.5, .5), (.5, .5)),
         ease="inout", tin="glitch", grade="table", desat=0.3, blur=7, dim=0.6),
    # ===== HOOK 7.5-12.5: split screen ====================================
    dict(t0=7.5, t1=10.0, clip="split", ease="inout", tin="flash",
         L=sub("table", [(9.0, 11.5)], z=(2.1, 2.35), c=(N(T_COMP_WOOFER), N((1040, 770))), grade="table"),
         R=sub("table", [(9.0, 11.5)], z=(2.1, 2.35), c=(N(T_COAX_FRONT), N((1320, 300))), grade="table")),
    dict(t0=10.0, t1=12.5, clip="split", ease="inout", tin="punch",
         L=sub("unbox", [(47.0, 49.5)], z=(1.35, 1.5), c=(N((998, 578)), N((990, 600))), grade="unbox"),
         R=sub("unbox", [(29.0, 31.0)], z=(1.35, 1.5), c=(N((990, 578)), N((995, 595))), grade="unbox")),
    # ===== WHY 12.5-27.5 ==================================================
    dict(t0=12.5, t1=17.5, clip="car", mode="front", z=(1.0, 1.32), c=((.5, .52), (.62, .52)),
         ease="inout", tin="flash"),
    dict(t0=17.5, t1=21.25, clip="table", segs=[(8.8, 12.55)], z=(1.55, 1.70), c=(N((790, 600)), N((800, 610))),
         ease="inout", tin="whip", grade="table"),
    dict(t0=21.25, t1=25.0, clip="car", mode="rear", z=(1.30, 1.15), c=((.36, .52), (.42, .52)),
         ease="inout", tin="punch"),
    dict(t0=25.0, t1=27.5, clip="box", segs=[(10.5, 13.0)], z=(1.12, 1.0), c=((.5, .52), (.5, .5)),
         ease="out3", tin="glitch", grade="box", dim=0.25),
    # ===== WHO 27.5-45 ====================================================
    dict(t0=27.5, t1=30.0, clip="car", mode="family", z=(1.08, 1.0), c=((.5, .52), (.5, .52)),
         ease="inout", tin="whip"),
    dict(t0=30.0, t1=32.5, clip="unbox", segs=[(10.0, 12.5)], z=(1.15, 1.25), c=((.55, .5), (.55, .5)),
         ease="inout", tin="cut", grade="unbox", dim=0.35),
    dict(t0=32.5, t1=35.0, clip="box", segs=[(7.5, 10.0)], z=(1.25, 1.12), c=((.6, .5), (.6, .5)),
         ease="inout", tin="cut", grade="box", dim=0.35),
    dict(t0=35.0, t1=37.5, clip="table", segs=[(9.5, 12.0)], z=(1.15, 1.30), c=((.6, .5), (.6, .5)),
         ease="inout", tin="cut", grade="table", dim=0.35),
    dict(t0=37.5, t1=40.0, clip="table", segs=[(5.5, 8.0)], z=(1.10, 1.0), c=((.5, .5), (.5, .5)),
         ease="out3", tin="flash", grade="table", dim=0.45),
    dict(t0=40.0, t1=42.5, clip="car", mode="surround", z=(1.0, 1.10), c=((.5, .52), (.5, .52)),
         ease="inout", tin="glitch"),
    dict(t0=42.5, t1=45.0, clip="car", mode="surround", z=(1.15, 1.02), c=((.45, .52), (.5, .52)),
         ease="inout", tin="punch"),
    # ===== UNBOXING 45-65 =================================================
    dict(t0=45.0, t1=47.5, clip="unbox", segs=[(0.0, 2.5)], z=(1.20, 1.03), c=((.56, .5), (.56, .5)),
         ease="out3", tin="zoomblur", grade="unbox", dim=0.2),
    dict(t0=47.5, t1=50.0, clip="unbox", segs=[(5.0, 10.0)], z=(1.03, 1.12), c=((.52, .5), (.52, .5)),
         ease="inout", tin="cut", grade="unbox"),
    dict(t0=50.0, t1=52.5, clip="unbox", segs=[(10.0, 15.0)], z=(1.12, 1.02), c=((.53, .5), (.53, .5)),
         ease="inout", tin="whip", grade="unbox"),
    dict(t0=52.5, t1=56.25, clip="unbox", segs=[(40.0, 44.5), (44.5, 47.0)], z=(1.05, 1.25),
         c=((.48, .55), N((998, 578))), ease="inout", tin="punch", grade="unbox"),
    dict(t0=56.25, t1=58.75, clip="unbox", segs=[(47.0, 50.5)], z=(1.25, 1.10), c=(N((998, 578)), N((960, 600))),
         ease="inout", tin="cut", grade="unbox"),
    dict(t0=58.75, t1=61.25, clip="unbox", segs=[(56.6, 59.6)], z=(1.30, 1.50), c=(N((900, 518)), N((880, 520))),
         ease="inout", tin="zoomblur", grade="unbox"),
    dict(t0=61.25, t1=65.0, clip="unbox", segs=[(24.5, 28.5), (28.5, 31.0)], z=(1.05, 1.30),
         c=((.5, .55), N((990, 578))), ease="inout", tin="whip", grade="unbox"),
    # ===== CLOSE 65-70 ====================================================
    dict(t0=65.0, t1=67.5, clip="table", segs=[(9.5, 12.0)], z=(1.25, 1.02), c=((.5, .5), (.5, .5)),
         ease="out3", tin="flash", grade="table", dim=0.40),
    dict(t0=67.5, t1=70.0, clip="car", mode="final", z=(1.12, 1.0), c=((.5, .52), (.5, .52)),
         ease="out3", tin="zoomblur"),
    # ===== END CARD =======================================================
    dict(t0=LOGO_START, t1=TOTAL, clip="logo", segs=[(0.0, LOGO_DUR)], z=(1, 1), c=((.5, .5), (.5, .5)),
         ease="lin", tin="dip"),
]

BUMPS = [7.5 + i * BEAT * 2 for i in range(4)] + [45.0 + i * BEAT * 2 for i in range(32) if 45.0 + i * BEAT * 2 < 65.0]
SHAKES = [7.5, 12.5, 45.0, 65.0]

# sound cues for graphics
POPS = [0.25, 1.0, 2.7, 3.4, 5.2, 5.9, 8.0, 8.3, 9.0, 13.0, 14.6, 17.8, 18.4, 19.8, 21.6, 25.3, 25.5,
        27.7, 40.3, 42.2, 43.0, 45.6, 45.9, 50.3, 52.7, 56.6, 59.1, 61.5, 63.1, 65.2, 65.8, 68.4]
TICKS = [30.2, 32.7, 35.2]
STAMPS = [6.5, 26.0, 37.7, 42.0]   # heavier "thud" hits
