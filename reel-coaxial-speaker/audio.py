"""Original music + sound design for the reel, synthesised from scratch (no
samples, no licensing issues). 96 BPM, D minor, Dm-Bb-F-C.

Outputs (48 kHz stereo WAV) into OUT dir:
  music.wav   - music bed only
  sfx.wav     - transitions / impacts / UI pops only
  bed.wav     - music + sfx (no logo audio), full reel length
  mix.wav     - bed + the logo clip's own audio from 65 s
"""
import os, subprocess, sys, wave
import numpy as np
from edl import *

SR = 48000
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
LEN = int(SR * (TOTAL + 0.5))
STEP = BEAT / 4  # sixteenth


def tt(d):
    return np.arange(int(SR * d)) / SR


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def band(x, lo=0, hi=None, soft=0.15):
    """Zero-phase FFT band-pass with soft (cosine) edges."""
    n = len(x)
    nf = 1 << int(np.ceil(np.log2(max(n, 2))))
    X = np.fft.rfft(x, nf)
    f = np.fft.rfftfreq(nf, 1 / SR)
    g = np.ones_like(f)
    if lo:
        w = lo * soft * 2
        g *= np.clip((f - (lo - w)) / (2 * w), 0, 1)
    if hi:
        w = hi * soft
        g *= np.clip(((hi + w) - f) / (2 * w), 0, 1)
    return np.fft.irfft(X * g, nf)[:n]


def place(buf, x, t, gain=1.0, pan=0.0):
    """Mix mono/stereo x into stereo buf at time t."""
    i = int(round(t * SR))
    if i >= len(buf):
        return
    if x.ndim == 1:
        l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
        x = np.stack([x * l * 1.414, x * r * 1.414], 1)
    if i < 0:
        x = x[-i:]; i = 0
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n] * gain


def reverb(x, dur=1.6, mix=1.0, pre=0.012, bright=6000):
    """Stereo FFT convolution reverb with a decorrelated noise IR."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    irs = []
    for s in range(2):
        noise = rng.standard_normal(n)
        noise = band(noise, 120, bright)
        ir = noise * np.exp(-t / (dur / 6.9))
        ir = np.concatenate([np.zeros(int(pre * SR)), ir])
        irs.append(ir / np.sqrt(np.sum(ir ** 2)))
    out = np.zeros((len(x) + len(irs[0]) - 1, 2))
    for c in range(2):
        src = x[:, c] if x.ndim == 2 else x
        m = len(src) + len(irs[c]) - 1
        nf = 1 << int(np.ceil(np.log2(m)))
        out[:, c] = np.fft.irfft(np.fft.rfft(src, nf) * np.fft.rfft(irs[c], nf), nf)[:m]
    return out[:len(x)] * mix


# ---------------------------------------------------------------- instruments
def kick(punch=1.0):
    t = tt(0.5)
    f = 46 + 120 * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.20)
    click = band(rng.standard_normal(len(t)), 1500, 9000) * np.exp(-t / 0.004) * 0.35
    return np.tanh((body + click) * 1.6 * punch) * 0.9


def clap():
    t = tt(0.45)
    n = rng.standard_normal(len(t))
    env = np.zeros_like(t)
    for k, d in enumerate([0.0, 0.011, 0.022]):
        e = np.where(t >= d, np.exp(-(t - d) / 0.010), 0)
        env += e * (0.6 if k < 2 else 0)
    env += np.where(t >= 0.022, np.exp(-(t - 0.022) / 0.13), 0)
    x = band(n * env, 900, 7000) * 0.9
    x += np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05) * 0.35
    return x


def hat(open_=False):
    t = tt(0.35 if open_ else 0.08)
    x = band(rng.standard_normal(len(t)), 7500, 16000)
    return x * np.exp(-t / (0.12 if open_ else 0.018)) * 0.5


def bass808(freq, dur):
    t = tt(dur + 0.08)
    f = freq * (1 + 0.6 * np.exp(-t / 0.018))
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(t / 0.004, 1) * np.exp(-t / 0.9)
    rel = np.clip((dur + 0.08 - t) / 0.08, 0, 1)
    x = np.sin(ph) + 0.15 * np.sin(2 * ph)
    return np.tanh(x * env * rel * 1.8) / np.tanh(1.8)


def pluck(freq, dur=0.55, bright=1.0):
    t = tt(dur)
    x = np.zeros_like(t)
    for k in range(1, 18):
        if freq * k > 15000:
            break
        x += np.sin(2 * np.pi * freq * k * t + rng.uniform(0, 0.3)) / k * \
            np.exp(-t * (5 + k * 2.2 / bright))
    return x * np.minimum(t / 0.002, 1) * 0.5


def pad(freqs, dur):
    t = tt(dur)
    x = np.zeros_like(t)
    for f in freqs:
        for det in (-0.006, 0.0, 0.0065):
            ff = f * (1 + det)
            x += 2 * ((t * ff + rng.uniform()) % 1.0) - 1
    x = band(x, 120, 2200)
    env = np.minimum(t / 0.35, 1) * np.clip((dur - t) / 0.35, 0, 1)
    return x * env / (len(freqs) * 3) * 0.9


def riser(dur):
    t = tt(dur)
    p = t / dur
    n = rng.standard_normal(len(t))
    x = stft_sweep(n, lambda q: 300 + 9000 * q ** 2, width=0.6)
    tone = np.sin(2 * np.pi * np.cumsum(200 + 1400 * p ** 2) / SR) * 0.25
    return (x * 0.8 + tone) * p ** 2.2


def stft_sweep(x, fc_of_p, width=0.5):
    """Time-varying band-pass via overlap-add STFT. fc_of_p(p in 0..1)->Hz."""
    nf, hop = 1024, 256
    win = np.hanning(nf)
    out = np.zeros(len(x) + nf)
    freqs = np.fft.rfftfreq(nf, 1 / SR)
    lf = np.log(freqs + 1)
    for i in range(0, len(x), hop):
        seg = x[i:i + nf]
        if len(seg) < nf:
            seg = np.pad(seg, (0, nf - len(seg)))
        fc = fc_of_p(min(i / max(len(x), 1), 1))
        g = np.exp(-0.5 * ((lf - np.log(fc + 1)) / width) ** 2)
        out[i:i + nf] += np.fft.irfft(np.fft.rfft(seg * win) * g) * win
    return out[:len(x)] / 1.5


def whoosh(dur=0.55, up=True):
    t = tt(dur)
    p = t / dur
    n = rng.standard_normal(len(t))
    fc = (lambda q: 250 + 5000 * np.sin(np.pi * q) ** 2) if up else (lambda q: 4000 - 3600 * q)
    x = stft_sweep(n, fc, width=0.45)
    env = np.sin(np.pi * p) ** 2
    x = x * env
    # pan sweep left -> right
    pan = -0.8 + 1.6 * p
    l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([x * l, x * r], 1) * 1.6


def impact(big=1.0):
    t = tt(2.2)
    f = 30 + 45 * np.exp(-t / 0.08)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.55 * big))
    crack = band(rng.standard_normal(len(t)), 80, 3500) * np.exp(-t / 0.09) * 0.7
    x = np.tanh((sub * 1.2 + crack) * 1.5)
    st = np.stack([x, x], 1)
    return st * 0.85 + reverb(st * 0.5, dur=2.0, bright=4500) * 0.6


def thump():
    t = tt(0.22)
    f = 80 + 160 * np.exp(-t / 0.02)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.07) * 0.8


def pop():
    t = tt(0.09)
    f = 650 + 900 * (t / 0.09)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.025)
    return x * 0.5 + band(rng.standard_normal(len(t)), 2000, 9000) * np.exp(-t / 0.003) * 0.15


def tick():
    t = tt(0.12)
    x = np.sin(2 * np.pi * 1760 * t) * np.exp(-t / 0.03) + \
        np.sin(2 * np.pi * 2640 * t) * np.exp(-t / 0.02) * 0.5
    return x * 0.45


def glitch_sfx(dur=0.22):
    t = tt(dur)
    gate = (np.floor(t * 38) % 2 == 0).astype(float)
    tone = np.sign(np.sin(2 * np.pi * (300 + 500 * rng.random()) * t))
    x = (band(rng.standard_normal(len(t)), 600, 8000) * 0.6 + tone * 0.25) * gate
    x = np.round(x * 6) / 6  # bitcrush
    return x * np.exp(-t / 0.12) * 0.6


# ---------------------------------------------------------------- music
def error_buzz():
    """Two short low 'nope' buzzes for the mute X marks."""
    t = tt(0.26)
    f = 190 - 70 * t / 0.26
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR))
    gate = ((t < 0.09) | ((t > 0.12) & (t < 0.22))).astype(float)
    return band(x * gate, 80, 2500) * np.exp(-t / 0.2) * 0.45


def stft_lowpass(x, fc_of_p):
    """Time-varying low-pass (overlap-add STFT), fc_of_p(p in 0..1) -> Hz."""
    nf, hop = 2048, 512
    win = np.hanning(nf)
    out = np.zeros(len(x) + nf)
    freqs = np.fft.rfftfreq(nf, 1 / SR)
    for i in range(0, len(x), hop):
        seg = x[i:i + nf]
        if len(seg) < nf:
            seg = np.pad(seg, (0, nf - len(seg)))
        fc = fc_of_p(min(i / max(len(x), 1), 1))
        g = 1 / np.sqrt(1 + (freqs / fc) ** 8)
        out[i:i + nf] += np.fft.irfft(np.fft.rfft(seg * win) * g) * win
    return out[:len(x)] / 1.5


CHORDS = [  # (808 root Hz, pad voicing midi, arp midi)
    (mtof(38), [57, 62, 65], [62, 65, 69, 74]),  # Dm
    (mtof(34), [58, 62, 65], [62, 65, 70, 74]),  # Bb
    (mtof(29), [57, 60, 65], [60, 65, 69, 72]),  # F
    (mtof(36), [55, 60, 64], [60, 64, 67, 72]),  # C
]
LEAD = [
    [(0, 74), (3, 72), (6, 69), (8, 72), (11, 74), (14, 77)],
    [(0, 74), (3, 70), (6, 65), (8, 70), (11, 74), (14, 72)],
    [(0, 72), (3, 69), (6, 65), (8, 69), (11, 72), (14, 77)],
    [(0, 76), (3, 72), (6, 67), (8, 72), (11, 76), (14, 79)],
]
ARP = [0, 1, 2, 3, 2, 1, 0, 2]
NBARS = int(round(LOGO_START / BAR))   # 26 bars


def section(b):
    t = b * BAR
    if t < 7.5: return "intro"
    if t < 15: return "hook"
    if t < 27.5: return "why"
    if t < 42.5: return "who"
    if t < 60: return "drop"
    return "outro"


def build_music():
    drums = np.zeros((LEN, 2)); bass = np.zeros((LEN, 2))
    pads = np.zeros((LEN, 2)); mel = np.zeros((LEN, 2)); fx = np.zeros((LEN, 2))
    K, C, HC, HO = kick(), clap(), hat(), hat(True)
    kick_times = []
    for b in range(NBARS):
        s = section(b)
        t0 = b * BAR
        root, voicing, arp = CHORDS[b % 4]
        build = (t0 == 40.0)                    # last bar before the unboxing drop
        # --- drums
        if s == "intro":
            kp = [] if b == 0 else ([0, 8] if b == 1 else [0, 4, 8, 12])
        elif s == "outro":
            kp = [0]
        elif s == "drop":
            kp = [0, 3, 8, 10] if b % 2 else [0, 8, 10]
        elif s == "hook":
            kp = [0, 6, 8, 11]
        else:
            kp = [0, 8, 10] if b % 2 else [0, 8]
        if build:
            kp = [0, 8]
        for st in kp:
            tk = t0 + st * STEP
            place(drums, K, tk, 1.0)
            kick_times.append(tk)
        if s not in ("outro", "intro"):
            for st in (4, 12):
                if build and st == 12:
                    continue
                place(drums, C, t0 + st * STEP, 0.55)
        if s == "intro" and b == 2:             # snare roll into the hook
            for k in range(16):
                place(drums, C, t0 + 4 * STEP + k * STEP * 0.72, 0.1 + 0.035 * k)
        if s in ("hook", "why"):
            hs = range(0, 16, 2)
        elif s in ("outro", "intro"):
            hs = range(0, 16, 4) if (s == "intro" and b == 1) else []
        else:
            hs = range(16)
        for st in hs:
            v = 0.55 if st % 4 == 0 else (0.35 if st % 2 == 0 else 0.22)
            place(drums, HC, t0 + st * STEP, v, pan=0.25)
        if s == "drop" and b % 2 == 1:
            for k in range(8):
                place(drums, HC, t0 + 14 * STEP + k * STEP / 4, 0.18 + 0.03 * k, pan=0.25)
        if s in ("who", "drop") and b % 4 == 3:
            place(drums, HO, t0 + 14 * STEP, 0.35, pan=-0.2)
        if t0 in (12.5, 25.0):                  # small fills into sections
            for k in range(8):
                place(drums, C, t0 + (8 + k) * STEP, 0.2 + 0.05 * k)
        if build:
            n = 24
            for k in range(n):
                place(drums, C, t0 + 4 * STEP + k * (12 * STEP / n), 0.12 + 0.4 * k / n)
        # --- 808
        if s == "intro" and b == 0:
            pass
        elif s not in ("outro",) and not build:
            for st, ln in ((0, 6), (8, 2), (10, 6)):
                place(bass, bass808(root * (2 if (s == "drop" and st == 10 and b % 2) else 1),
                                    ln * STEP), t0 + st * STEP, 0.75)
        elif build:
            place(bass, bass808(root, 8 * STEP), t0, 0.7)
        # --- pad
        pv = {"intro": 0.7, "hook": 0.5, "why": 0.45, "who": 0.5, "drop": 0.55, "outro": 0.75}[s]
        pd = pad([mtof(m) for m in voicing], BAR + (2.5 if s == "outro" else 0.3))
        place(pads, pd, t0, pv)
        # --- arp pluck
        av = {"intro": 0.3, "hook": 0.28, "why": 0.18, "who": 0.24, "drop": 0.22, "outro": 0.3}[s]
        for k, st in enumerate(range(0, 16, 2)):
            if s == "why" and st % 4:
                continue
            m = arp[ARP[k % 8]]
            place(mel, pluck(mtof(m), 0.45, bright=1.4 if s == "drop" else 0.9), t0 + st * STEP,
                  av, pan=(-0.35 if k % 2 else 0.35))
        if s in ("drop", "hook"):
            for st, m in LEAD[b % 4]:
                place(mel, pluck(mtof(m), 0.6, 1.6), t0 + st * STEP, 0.30 if s == "drop" else 0.2)
                place(mel, pluck(mtof(m + 12), 0.4, 1.0), t0 + st * STEP, 0.08)
    place(fx, riser(BAR), 40.0, 0.5)            # into the unboxing drop
    place(fx, riser(BAR * 0.5), 26.25, 0.25)     # into "who needs this"
    place(fx, riser(BAR * 0.5), 12.5, 0.3)       # out of the factory-speaker gloom
    place(fx, impact(1.6), LOGO_START, 0.9)      # final hit on the logo

    sc = np.ones(LEN)
    tl = np.arange(int(SR * 0.3)) / SR
    duck = 1 - 0.55 * np.exp(-tl / 0.09)
    for tk in kick_times:
        i = int(tk * SR)
        n = min(len(duck), LEN - i)
        sc[i:i + n] = np.minimum(sc[i:i + n], duck[:n])
    sc2 = sc[:, None]
    bass *= np.sqrt(sc2); pads *= sc2; mel *= np.sqrt(sc2)

    wet = reverb(pads * 0.6 + mel * 0.8 + drums * 0.08, dur=1.8)
    music = drums * 0.9 + bass * 0.8 + pads + mel + wet * 0.35

    # intro: "front-only, muffled" sound that opens up into the hook
    INTRO = 7.5
    n = int(INTRO * SR)
    seg = music[:n].copy()
    fc = lambda p: 420 if p < 0.62 else 420 * (9000 / 420) ** (((p - 0.62) / 0.38) ** 1.6)
    seg = np.stack([stft_lowpass(seg[:, c], fc) for c in range(2)], 1) * 1.0
    seg[:, 1] *= np.clip(np.arange(n) / SR / 2.5 - 0.0, 0.55, 1)[:]   # slightly lopsided at first
    music[:n] = seg
    place(music, riser(BAR), INTRO - BAR, 0.45)
    t = np.arange(LEN) / SR
    gate = np.clip(np.abs(t - (INTRO - 0.08)) / 0.05, 0, 1)
    gate[t > INTRO] = 1
    gate[t < INTRO - 0.2] = 1
    music *= gate[:, None]
    # factory-speaker close-up: the music goes small and boxy, then opens on "first upgrade"
    a0, a1 = int(11.25 * SR), int(13.75 * SR)
    seg = music[a0:a1].copy()
    boxy = np.stack([band(seg[:, c], 250, 1800) for c in range(2)], 1) * 0.9
    xf = np.clip(np.minimum(np.arange(a1 - a0) / (0.08 * SR), (a1 - a0 - np.arange(a1 - a0)) / (0.04 * SR)), 0, 1)
    music[a0:a1] = seg * (1 - xf[:, None]) + boxy * xf[:, None]
    music += fx
    music *= np.clip(1 - (t - (LOGO_START + 0.4)) / 2.8, 0, 1)[:, None]
    return music


def build_sfx():
    sfx = np.zeros((LEN, 2))
    for sh in SHOTS:
        T, tin = sh["t0"], sh["tin"]
        if T == 0:
            continue
        if tin == "whip":
            place(sfx, whoosh(0.5), T - 0.25, 0.55)
        elif tin == "zoomblur":
            place(sfx, whoosh(0.7), T - 0.45, 0.6)
        elif tin == "flash":
            place(sfx, whoosh(0.6), T - 0.35, 0.45)
        elif tin == "glitch":
            place(sfx, glitch_sfx(), T - 0.03, 0.55)
        elif tin == "punch":
            place(sfx, thump(), T, 0.45)
            place(sfx, whoosh(0.25), T - 0.12, 0.25)
        elif tin == "dip":
            place(sfx, whoosh(0.9, up=False), T - 0.6, 0.35)
    for T in SHAKES:
        place(sfx, impact(1.0 if T in (7.5, 42.5) else 0.7), T, 0.6 if T in (7.5, 42.5) else 0.4)
    for T in STAMPS:
        place(sfx, impact(0.6), T, 0.35)
        place(sfx, thump(), T, 0.5)
    for T in POPS:
        place(sfx, pop(), T, 0.32, pan=rng.uniform(-0.3, 0.3))
    for T in TICKS:
        place(sfx, tick(), T, 0.4)
        place(sfx, whoosh(0.3), T - 0.2, 0.18)
    for T in (11.5, 12.2):                        # problem pills
        place(sfx, error_buzz(), T, 0.45)
    place(sfx, whoosh(0.7), 7.5 - 0.62, 0.55)     # rush into the hook flash
    place(sfx, whoosh(0.5, up=False), 3.3, 0.4)   # woofer + tweeter slide together
    place(sfx, impact(0.5), 3.85, 0.35)           # ...and merge
    place(sfx, thump(), GRILLE_POP, 0.6)          # grille pops off
    place(sfx, glitch_sfx(0.08), GRILLE_POP, 0.35)
    place(sfx, whoosh(0.45), GRILLE_POP + 0.02, 0.45)
    return sfx


def read_logo_audio():
    cmd = ["ffmpeg", "-v", "error", "-i", CLIPS["logo"], "-map", "0:a:0", "-ac", "2",
           "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def write(path, x):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


if __name__ == "__main__":
    music = build_music()
    sfx = build_sfx()
    act = music[: int(LOGO_START * SR)]
    g = 10 ** ((-20.0 - rms_db(act)) / 20)
    music *= g; sfx *= g
    logo = read_logo_audio()
    bed = music + sfx * 0.5
    bed = np.tanh(bed * 1.15) / 1.15
    mix = bed.copy()
    place(mix, logo * 0.75, LOGO_START)
    mix = np.tanh(mix * 1.1) / 1.1
    n = int(TOTAL * SR)
    write(os.path.join(OUT, "music.wav"), music[:n])
    write(os.path.join(OUT, "sfx.wav"), sfx[:n])
    write(os.path.join(OUT, "bed.wav"), bed[:n])
    write(os.path.join(OUT, "mix.wav"), mix[:n])
    print("music rms", rms_db(music[:n]), "mix peak", np.abs(mix).max())
