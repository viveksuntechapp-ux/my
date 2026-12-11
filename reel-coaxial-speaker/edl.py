"""Edit decision list for 'Coaxial Speaker: the simple first upgrade'.

Single source of truth for timing: renderer and audio engine both import it.
96 BPM -> beat 0.625 s, bar 2.5 s; cuts sit on the 1.25 s grid.
"""
import os

UP = "/root/.claude/uploads/779e3234-147c-55bd-bbb1-fbc238c09e9a"
CLIPS = {
    "box":   os.path.join(UP, "0ac6280c-Coaxial_speaker_scene_001.mp4"),
    "table": os.path.join(UP, "41041099-Coaxial_speaker_table_top_view.mp4"),
    "unbox": os.path.join(UP, "4d241845-Coaxial_speaker_unboxing.mp4"),     # 854x480 source
    "logo":  os.path.join(UP, "e947d6f9-NH_ONE_ENDING_16-9.mp4"),
}
SRC_SIZE = {"box": (1920, 1080), "table": (1920, 1080), "unbox": (854, 480), "logo": (1920, 1080)}

FPS = 30
W, H = 1920, 1080
BPM = 96
BEAT = 60.0 / BPM
BAR = BEAT * 4
LOGO_START = 65.0
LOGO_DUR = 9.1333
TOTAL = LOGO_START + LOGO_DUR

# ---- anchors / tracks in source pixels
# table (1920x1080): camera creeps in from 6 s to 10.9 s
TRACK_T_TWEETER = [(6.0, (1215, 370)), (7.5, (1320, 360)), (9.0, (1490, 510)), (10.7, (1540, 490))]
TRACK_T_CAP = [(6.0, (710, 430)), (7.5, (750, 460)), (9.0, (760, 560)), (10.7, (760, 600))]
# unboxing (854x480)
TRACK_U_TWEETER = [(23.0, (300, 230)), (23.5, (340, 185)), (24.0, (372, 214)), (24.5, (373, 216)),
                   (25.0, (305, 204)), (25.5, (285, 245)), (26.0, (296, 269)), (26.5, (328, 304)),
                   (27.0, (422, 309))]
TRACK_U_PLUG = [(29.6, (480, 395)), (30.0, (467, 392)), (30.5, (440, 398)), (31.0, (413, 403))]   # spade terminals
U_BOX = (350, 170)
U_SPK_L, U_SPK_R = (321, 252), (613, 252)


def N(p, w=1920, h=1080):
    return (p[0] / w, p[1] / h)


def NU(p):
    return N(p, 854, 480)


SHOTS = [
    # ===== INTRO 0-7.5 ===================================================
    dict(t0=0.0, t1=2.5, clip="table", freeze=10.7, z=(1.12, 1.30), c=(N((1540, 490)), N((1540, 490))),
         ease="inout", tin="cut", grade="table", desat=0.35, blur=6, dim=0.5),
    dict(t0=2.5, t1=5.0, clip="merge", z=(1.0, 1.10), c=((.5, .5), (.5, .5)), ease="inout", tin="whip"),
    dict(t0=5.0, t1=7.5, clip="box", segs=[(4.0, 6.4)], z=(1.10, 1.30), c=((.5, .55), (.55, .55)),
         ease="inout", tin="glitch", grade="box", blur=4, dim=0.45),
    # ===== HOOK 7.5-15 ===================================================
    dict(t0=7.5, t1=11.25, clip="door", mode="hook", z=(1.0, 1.10), c=((.5, .5), (.42, .58)),
         ease="inout", tin="flash"),
    dict(t0=11.25, t1=13.75, clip="door", mode="factory", z=(1.75, 2.05), c=(N((640, 740)), N((640, 740))),
         ease="inout", tin="punch"),
    dict(t0=13.75, t1=15.0, clip="unbox", segs=[(24.0, 25.0)], z=(1.25, 1.05), c=(NU((363, 210)), NU((363, 215))),
         ease="out3", tin="zoomblur", grade="unbox"),
    # ===== WHY 15-27.5 ===================================================
    dict(t0=15.0, t1=18.75, clip="unbox", segs=[(25.2, 27.0)], z=(1.10, 1.30), c=(NU((300, 250)), NU((330, 300))),
         ease="inout", tin="whip", grade="unbox"),
    dict(t0=18.75, t1=22.5, clip="freq", z=(1.0, 1.08), c=((.5, .5), (.55, .5)), ease="inout", tin="flash"),
    dict(t0=22.5, t1=25.0, clip="table", segs=[(6.0, 8.5)], z=(1.05, 1.18), c=((.5, .5), (.48, .5)),
         ease="inout", tin="punch", grade="table"),
    dict(t0=25.0, t1=27.5, clip="compare", z=(1.06, 1.0), c=((.5, .5), (.5, .5)), ease="out3", tin="glitch"),
    # ===== WHO 27.5-42.5 =================================================
    dict(t0=27.5, t1=30.0, clip="drive", mode="traffic", z=(1.12, 1.0), c=((.5, .55), (.5, .55)),
         ease="inout", tin="whip"),
    dict(t0=30.0, t1=32.5, clip="drive", mode="commute", z=(1.0, 1.10), c=((.55, .55), (.55, .55)),
         ease="inout", tin="cut"),
    dict(t0=32.5, t1=35.0, clip="drive", mode="family", z=(1.10, 1.0), c=((.6, .55), (.6, .55)),
         ease="inout", tin="cut"),
    dict(t0=35.0, t1=37.5, clip="table", segs=[(9.0, 10.9)], z=(1.10, 1.25), c=((.6, .5), (.62, .5)),
         ease="inout", tin="flash", grade="table", dim=0.45),
    dict(t0=37.5, t1=40.0, clip="unbox", segs=[(11.0, 13.5)], z=(1.15, 1.02), c=((.5, .5), (.5, .5)),
         ease="out3", tin="cut", grade="unbox", dim=0.45),
    dict(t0=40.0, t1=42.5, clip="car", mode="rear", z=(1.0, 1.12), c=((.5, .52), (.42, .52)),
         ease="inout", tin="glitch"),
    # ===== UNBOXING 42.5-60 ==============================================
    dict(t0=42.5, t1=45.0, clip="unbox", segs=[(0.0, 2.5)], z=(1.20, 1.03), c=(NU(U_BOX), NU(U_BOX)),
         ease="out3", tin="zoomblur", grade="unbox", dim=0.2),
    dict(t0=45.0, t1=47.5, clip="unbox", segs=[(3.5, 7.0)], z=(1.03, 1.12), c=((.52, .45), (.52, .45)),
         ease="inout", tin="cut", grade="unbox"),
    dict(t0=47.5, t1=50.0, clip="unbox", segs=[(10.0, 12.5)], z=(1.12, 1.02), c=((.53, .45), (.53, .45)),
         ease="inout", tin="whip", grade="unbox"),
    dict(t0=50.0, t1=52.5, clip="unbox", segs=[(17.0, 22.0)], z=(1.05, 1.15), c=((.55, .5), (.55, .5)),
         ease="inout", tin="punch", grade="unbox"),
    dict(t0=52.5, t1=55.0, clip="unbox", segs=[(23.0, 25.0)], z=(1.05, 1.25), c=(NU((330, 200)), NU((340, 220))),
         ease="inout", tin="cut", grade="unbox"),
    dict(t0=55.0, t1=57.5, clip="unbox", segs=[(29.6, 31.0)], z=(1.05, 1.12), c=((.5, .55), (.5, .6)),
         ease="inout", tin="zoomblur", grade="unbox"),
    dict(t0=57.5, t1=60.0, clip="table", segs=[(8.4, 10.9)], z=(1.02, 1.15), c=((.5, .5), (.5, .5)),
         ease="inout", tin="flash", grade="table"),
    # ===== CLOSE 60-65 ===================================================
    dict(t0=60.0, t1=62.5, clip="table", segs=[(6.0, 8.5)], z=(1.25, 1.05), c=((.5, .5), (.5, .5)),
         ease="out3", tin="whip", grade="table", dim=0.40),
    dict(t0=62.5, t1=65.0, clip="door", mode="final", z=(1.12, 1.0), c=(N((700, 640)), (.5, .5)),
         ease="out3", tin="zoomblur"),
    # ===== END CARD ======================================================
    dict(t0=LOGO_START, t1=TOTAL, clip="logo", segs=[(0.0, LOGO_DUR)], z=(1, 1), c=((.5, .5), (.5, .5)),
         ease="lin", tin="dip"),
]

BUMPS = [7.5 + i * BEAT * 2 for i in range(3)] + [42.5 + i * BEAT * 2 for i in range(28) if 42.5 + i * BEAT * 2 < 60.0]
SHAKES = [7.5, 13.75, 42.5]

# sound cues for graphics
POPS = [0.25, 0.6, 1.2, 2.8, 3.3, 5.2, 5.9, 6.6, 7.8, 9.8, 11.5, 12.2, 15.4, 19.0, 19.6, 20.2, 21.3,
        22.8, 23.6, 25.3, 26.2, 27.7, 40.3, 41.0, 45.6, 47.8, 48.3, 48.8, 49.3, 52.8, 55.4, 56.3, 58.0,
        60.2, 60.8, 63.3]
TICKS = [30.2, 32.7, 35.2]
STAMPS = [3.9, 14.0, 37.7, 57.9]   # heavier "thud" hits
GRILLE_POP = 8.6
