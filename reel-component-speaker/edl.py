"""Edit decision list for 'Reel 2: Component Speaker'.

Single source of truth for timing: the video renderer and the audio engine
both import this, so every cut, graphic and SFX lands on the same frame.

Music is 96 BPM -> 1 beat = 0.625 s, 1 bar = 2.5 s. All cuts sit on the
1.25 s (half-bar) grid so the edit breathes with the track.
"""
import os

UP = "/root/.claude/uploads/779e3234-147c-55bd-bbb1-fbc238c09e9a"
CLIPS = {
    "box":   os.path.join(UP, "7796e502-Scene_01.mp4"),
    "table": os.path.join(UP, "681ad3cf-table_view.mp4"),
    "unbox": os.path.join(UP, "8f6ad5be-Unboxing.mp4"),
    "logo":  os.path.join(UP, "fbef610c-NH_ONE_ENDING_16-9.mp4"),
}

FPS = 30
W, H = 1920, 1080
BPM = 96
BEAT = 60.0 / BPM          # 0.625
BAR = BEAT * 4             # 2.5
LOGO_START = 57.5
LOGO_DUR = 9.1333
TOTAL = LOGO_START + LOGO_DUR

# Source-pixel anchors (854x480 frames) measured from stills.
P_TABLE_WOOFER = (425, 190)     # bare woofer @ table t=4.0
P_TABLE_WOOFER_ADP = (185, 185)  # woofer with adapter ring
P_TABLE_TWEETER = (275, 375)    # tweeter @ table t=4.0
P_UNBOX_TWEETER = (475, 325)    # tweeter in hand @ unbox t~37.5
P_UNBOX_WOOFER = (450, 330)     # woofer reveal @ unbox t~23
# Hand-tracked keyframes (source time -> source px) for moving parts.
TRACK_TWEETER = [(36.6, (448, 330)), (37.0, (455, 320)), (38.0, (475, 330)),
                 (38.4, (495, 330)), (39.0, (510, 325)), (39.4, (522, 345))]
TRACK_WOOFER = [(21.5, (455, 330)), (23.0, (451, 350)), (23.4, (500, 345)), (23.8, (580, 335))]

# ---------------------------------------------------------------------------
# Shots. zoom z: crop window = source / z. center: normalised (0..1) source
# coords. 'segs' = list of (src_in, src_out) played back-to-back across the
# shot (lets us speed-ramp). 'freeze' = hold one source frame.
# 'tin' = transition INTO this shot from the previous one.
# ---------------------------------------------------------------------------
def N(p, w=854, h=480):
    return (p[0] / w, p[1] / h)

SHOTS = [
    # ---- 0-5 HOOK ---------------------------------------------------------
    dict(t0=0.00, t1=2.50, clip="table", segs=[(3.0, 5.5)],
         z=(1.85, 1.08), c=(N(P_TABLE_WOOFER), (0.47, 0.47)), ease="out3",
         tin="cut", grade="table"),
    dict(t0=2.50, t1=5.00, clip="table", segs=[(5.6, 8.1)],
         z=(1.00, 1.14), c=((0.45, 0.50), (0.45, 0.52)), ease="inout",
         tin="punch", grade="table"),
    # ---- 5-20 WHY YOU NEED -------------------------------------------------
    dict(t0=5.00, t1=8.75, clip="box", segs=[(2.0, 7.0)],
         z=(1.04, 1.16), c=((0.55, 0.45), (0.60, 0.48)), ease="inout",
         tin="flash", grade="box"),
    dict(t0=8.75, t1=12.50, clip="table", freeze=4.0,
         z=(1.70, 1.80), c=(N(P_TABLE_WOOFER), N((262, 330))), ease="inout2",
         tin="whip", grade="table"),
    dict(t0=12.50, t1=16.25, clip="unbox", segs=[(33.0, 36.0)],
         z=(1.45, 1.70), c=(N((470, 300)), N((475, 315))), ease="inout",
         rot=(0.0, -9.0), tin="punch", grade="unbox"),
    dict(t0=16.25, t1=20.00, clip="box", segs=[(0.0, 3.75)],
         z=(1.10, 1.00), c=((0.5, 0.5), (0.5, 0.5)), ease="inout",
         tin="glitch", grade="box", dim=0.55, blur=9),
    # ---- 20-35 WHO NEEDS THIS ----------------------------------------------
    dict(t0=20.00, t1=22.50, clip="table", segs=[(0.0, 2.5)],
         z=(1.00, 1.12), c=((0.5, 0.5), (0.5, 0.5)), ease="inout",
         tin="whip", grade="table", dim=0.35),
    dict(t0=22.50, t1=25.00, clip="unbox", segs=[(40.0, 42.2)],
         z=(1.25, 1.10), c=((0.62, 0.48), (0.60, 0.48)), ease="inout",
         tin="cut", grade="unbox", dim=0.30),
    dict(t0=25.00, t1=27.50, clip="box", segs=[(4.5, 7.0)],
         z=(1.35, 1.50), c=((0.66, 0.55), (0.68, 0.56)), ease="inout",
         tin="cut", grade="box", dim=0.30),
    dict(t0=27.50, t1=30.00, clip="table", segs=[(6.0, 8.3)],
         z=(1.70, 1.50), c=((0.62, 0.52), (0.60, 0.52)), ease="inout",
         tin="cut", grade="table", dim=0.30),
    dict(t0=30.00, t1=32.50, clip="table", segs=[(3.0, 5.5)],
         z=(1.00, 1.10), c=((0.5, 0.5), (0.5, 0.5)), ease="inout",
         tin="glitch", grade="table", dim=0.62, blur=13),
    dict(t0=32.50, t1=35.00, clip="table", segs=[(5.5, 8.0)],
         z=(1.15, 1.00), c=((0.5, 0.5), (0.5, 0.5)), ease="inout",
         tin="punch", grade="table", dim=0.62, blur=13),
    # ---- 35-55 UNBOXING ----------------------------------------------------
    dict(t0=35.00, t1=37.50, clip="unbox", segs=[(0.0, 2.5)],
         z=(1.22, 1.02), c=((0.42, 0.50), (0.42, 0.50)), ease="out3",
         tin="zoomblur", grade="unbox", dim=0.30),
    dict(t0=37.50, t1=40.00, clip="unbox", segs=[(2.0, 7.0)],
         z=(1.02, 1.12), c=((0.55, 0.40), (0.56, 0.42)), ease="inout",
         tin="cut", grade="unbox"),
    dict(t0=40.00, t1=43.75, clip="unbox", segs=[(7.5, 15.0)],
         z=(1.15, 1.02), c=((0.62, 0.45), (0.56, 0.50)), ease="inout",
         tin="whip", grade="unbox"),
    dict(t0=43.75, t1=47.50, clip="unbox", segs=[(16.5, 21.0), (21.0, 23.8)],
         z=(1.10, 1.32), c=((0.55, 0.55), N(P_UNBOX_WOOFER)), ease="inout",
         tin="punch", grade="unbox"),
    dict(t0=47.50, t1=51.25, clip="unbox", segs=[(26.0, 33.5)],
         z=(1.02, 1.22), c=((0.55, 0.50), (0.56, 0.60)), ease="inout",
         tin="cut", grade="unbox"),
    dict(t0=51.25, t1=55.00, clip="unbox", segs=[(36.6, 39.4)],
         z=(1.45, 1.70), c=(N(P_UNBOX_TWEETER), N((478, 318))), ease="inout",
         tin="zoomblur", grade="unbox"),
    # ---- 55-57.5 CLOSE -----------------------------------------------------
    dict(t0=55.00, t1=57.50, clip="table", segs=[(4.0, 6.5)],
         z=(1.30, 1.02), c=((0.47, 0.48), (0.47, 0.50)), ease="out3",
         tin="flash", grade="table", dim=0.45),
    # ---- END CARD ----------------------------------------------------------
    dict(t0=LOGO_START, t1=TOTAL, clip="logo", segs=[(0.0, LOGO_DUR)],
         z=(1.0, 1.0), c=((0.5, 0.5), (0.5, 0.5)), ease="lin",
         tin="dip", grade=None),
]

# Beat "bumps": micro zoom-punches that ride the kick in high-energy parts.
BUMPS = [i * BEAT * 2 for i in range(0, 4)] + \
        [35.0 + i * BEAT * 2 for i in range(0, 32) if 35.0 + i * BEAT * 2 < 55.0]
# Camera shake on big hits.
SHAKES = [0.0, 5.0, 35.0, 55.0]

# Graphic cue times that should carry a UI sound.
POPS = [0.15, 0.45, 0.80, 2.60, 5.25, 5.55, 9.05, 11.10, 12.75, 16.50, 18.00,
        20.20, 30.20, 32.60, 32.90, 33.30, 35.10, 46.00, 51.55, 52.40, 55.15, 55.70, 56.20]
TICKS = [22.70, 25.20, 27.70]

# ===========================================================================
# INTRO (prepended): 7.5 s = 3 bars. Question-led "dull sound -> clarity".
# Local intro time 0..7.5; the main edit above then starts at INTRO.
# Footage is desaturated, soft and dark so it LOOKS like bad sound feels;
# the hook then snaps in sharp and full-colour. Audio mirrors it (muffled
# music that opens up on the hook).
# ===========================================================================
INTRO = 7.5
TOTAL_FULL = INTRO + TOTAL
INTRO_SHOTS = [
    dict(t0=0.00, t1=2.50, clip="box", segs=[(0.0, 2.5)],
         z=(1.35, 1.15), c=((0.50, 0.50), (0.55, 0.50)), ease="inout",
         tin="cut", grade="box", desat=0.85, blur=2.5, dim=0.40),
    dict(t0=2.50, t1=3.75, clip="table", segs=[(6.6, 7.85)],
         z=(2.30, 2.50), c=(N((470, 228)), N((480, 235))), ease="inout",
         tin="punch", grade="table", desat=0.80, blur=1.5, dim=0.35),
    dict(t0=3.75, t1=5.00, clip="box", segs=[(5.5, 6.75)],
         z=(2.00, 2.25), c=((0.68, 0.56), (0.69, 0.56)), ease="inout",
         tin="punch", grade="box", desat=0.80, blur=1.5, dim=0.35),
    dict(t0=5.00, t1=7.50, clip="table", freeze=4.0,
         z=(1.15, 1.40), c=((0.5, 0.5), (0.5, 0.48)), ease="inout",
         tin="glitch", grade="table", desat=0.90, blur=6, dim=0.55),
]
INTRO_BUMPS = [2.5, 3.125, 3.75, 4.375]
INTRO_SHAKES = [5.0]
INTRO_POPS = [0.25, 1.0, 5.4]
INTRO_ERRS = [2.6, 3.4, 4.2]   # the X marks
