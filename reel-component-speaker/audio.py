"""Original music + sound design for the reel, synthesised from scratch (no
samples, no licensing issues). 96 BPM, A minor, Am-F-C-G.

Outputs (48 kHz stereo WAV) into OUT dir:
  music.wav   - music bed only
  sfx.wav     - transitions / impacts / UI pops only
  bed.wav     - music + sfx (no logo audio), full reel length
  mix.wav     - bed + the logo clip's own audio from 57.5 s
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
CHORDS = [  # (bass root freq, pad voicing midi, arp midi)
    (mtof(33), [57, 60, 64], [69, 72, 76, 81]),  # Am
    (mtof(29), [53, 57, 60], [65, 69, 72, 77]),  # F
    (mtof(36), [55, 60, 64], [67, 72, 76, 79]),  # C
    (mtof(31), [55, 59, 62], [67, 71, 74, 79]),  # G
]
LEAD = [
    [(0, 76), (3, 74), (6, 72), (8, 69), (11, 72), (14, 74)],
    [(0, 72), (3, 74), (6, 77), (8, 76), (11, 74), (14, 72)],
    [(0, 79), (3, 76), (6, 72), (8, 74), (11, 76), (14, 79)],
    [(0, 74), (3, 71), (6, 67), (8, 71), (11, 74), (14, 74)],
]
ARP = [0, 1, 2, 3, 2, 1, 0, 2]


def section(b):
    t = b * BAR
    if t < 5: return "hook"
    if t < 20: return "why"
    if t < 35: return "who"
    if t < 55: return "drop"
    return "outro"


def build_music():
    drums = np.zeros((LEN, 2)); bass = np.zeros((LEN, 2))
    pads = np.zeros((LEN, 2)); mel = np.zeros((LEN, 2)); fx = np.zeros((LEN, 2))
    K, C, HC, HO = kick(), clap(), hat(), hat(True)
    kick_times = []
    nbars = int(LOGO_START / BAR)  # 23 bars -> 57.5 s
    for b in range(nbars):
        s = section(b)
        t0 = b * BAR
        root, voicing, arp = CHORDS[b % 4]
        last_build = (b == 13)
        # --- drums
        if s == "outro":
            kp = [0]
        elif s == "drop":
            kp = [0, 3, 8, 10] if b % 2 else [0, 8, 10]
        elif s == "hook":
            kp = [0, 6, 8]
        else:
            kp = [0, 8, 10] if b % 2 else [0, 8]
        if last_build:
            kp = [0, 8]
        for st in kp:
            tk = t0 + st * STEP
            place(drums, K, tk, 1.0)
            kick_times.append(tk)
        if s != "outro":
            for st in (4, 12):
                if last_build and st == 12:
                    continue
                place(drums, C, t0 + st * STEP, 0.55)
        # hats
        if s in ("hook", "why"):
            hs = range(0, 16, 2)
        elif s == "outro":
            hs = []
        else:
            hs = range(16)
        for st in hs:
            v = 0.55 if st % 4 == 0 else (0.35 if st % 2 == 0 else 0.22)
            place(drums, HC, t0 + st * STEP, v, pan=0.25)
        if s == "drop" and b % 2 == 1:  # 32nd roll at end of every 2nd bar
            for k in range(8):
                place(drums, HC, t0 + 14 * STEP + k * STEP / 4, 0.18 + 0.03 * k, pan=0.25)
        if s in ("who", "drop") and b % 4 == 3:
            place(drums, HO, t0 + 14 * STEP, 0.35, pan=-0.2)
        # snare fills into sections
        if b in (1, 7):
            for k in range(8):
                place(drums, C, t0 + (8 + k) * STEP, 0.2 + 0.05 * k)
        if last_build:
            n = 24
            for k in range(n):
                place(drums, C, t0 + 4 * STEP + k * (12 * STEP / n), 0.12 + 0.4 * k / n)
        # --- bass (808)
        if s != "outro" and not last_build:
            for st, ln in ((0, 6), (8, 2), (10, 6)):
                place(bass, bass808(root * (2 if (s == "drop" and st == 10 and b % 2) else 1),
                                    ln * STEP), t0 + st * STEP, 0.75)
        elif last_build:
            place(bass, bass808(root, 8 * STEP), t0, 0.7)
        # --- pad
        pv = {"hook": 0.5, "why": 0.45, "who": 0.5, "drop": 0.55, "outro": 0.75}[s]
        pd = pad([mtof(m) for m in voicing], BAR + (2.5 if s == "outro" else 0.3))
        place(pads, pd, t0, pv)
        # --- arp pluck
        av = {"hook": 0.28, "why": 0.18, "who": 0.24, "drop": 0.22, "outro": 0.3}[s]
        for k, st in enumerate(range(0, 16, 2)):
            if s == "why" and st % 4:  # thinner under the VO-heavy part
                continue
            m = arp[ARP[k % 8]]
            place(mel, pluck(mtof(m), 0.45, bright=1.4 if s == "drop" else 0.9), t0 + st * STEP,
                  av, pan=(-0.35 if k % 2 else 0.35))
        # --- lead hook in the drop
        if s == "drop":
            for st, m in LEAD[b % 4]:
                place(mel, pluck(mtof(m), 0.6, 1.6), t0 + st * STEP, 0.30)
                place(mel, pluck(mtof(m + 12), 0.4, 1.0), t0 + st * STEP, 0.08)
    # riser + reverse swell into the drop and into section 2/3
    place(fx, riser(BAR), 32.5, 0.5)
    place(fx, riser(BAR * 0.5), 18.75, 0.28)
    # final hit on the logo
    place(fx, impact(1.6), LOGO_START, 0.9)

    # sidechain pump from kicks onto bass/pads/melody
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
    music = drums * 0.9 + bass * 0.8 + pads + mel + wet * 0.35 + fx
    # fade out under the logo clip (logo has its own sound)
    t = np.arange(LEN) / SR
    music *= np.clip(1 - (t - (LOGO_START + 0.4)) / 2.8, 0, 1)[:, None]
    return music


def build_sfx():
    sfx = np.zeros((LEN, 2))
    prev = None
    for sh in SHOTS:
        T, tin = sh["t0"], sh["tin"]
        if tin in ("whip",):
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
        if T < LOGO_START:
            place(sfx, impact(1.0 if T in (0.0, 35.0) else 0.7), T, 0.6 if T in (0.0, 35.0) else 0.4)
    for T in POPS:
        place(sfx, pop(), T, 0.32, pan=rng.uniform(-0.3, 0.3))
    for T in TICKS:
        place(sfx, tick(), T, 0.4)
        place(sfx, whoosh(0.3), T - 0.2, 0.18)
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


def error_buzz():
    """Two short low 'nope' buzzes for the X marks."""
    t = tt(0.26)
    f = 190 - 70 * t / 0.26
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR))
    gate = ((t < 0.09) | ((t > 0.12) & (t < 0.22))).astype(float)
    return band(x * gate, 80, 2500) * np.exp(-t / 0.2) * 0.45


def build_intro():
    """3 bars of muffled music (like cheap stock speakers) + intro SFX."""
    n = int(SR * (INTRO + 3.0))
    mus = np.zeros((n, 2)); sfx = np.zeros((n, 2))
    K, C = kick(), clap()
    prog_ = [CHORDS[0], CHORDS[1], CHORDS[3]]          # Am F G -> resolves to Am on the hook
    for b, (root, voicing, arp) in enumerate(prog_):
        t0 = b * BAR
        place(mus, pad([mtof(m) for m in voicing], BAR + 0.3), t0, 0.7)
        for k, st in enumerate(range(0, 16, 2)):
            place(mus, pluck(mtof(arp[ARP[k % 8]]), 0.45, 0.9), t0 + st * STEP, 0.28,
                  pan=(-0.35 if k % 2 else 0.35))
        if b >= 1:
            for st in (0, 8):
                place(mus, K, t0 + st * STEP, 0.9)
            place(mus, bass808(root, 6 * STEP), t0, 0.7)
            place(mus, bass808(root, 6 * STEP), t0 + 8 * STEP, 0.7)
        if b == 1:
            place(mus, C, t0 + 12 * STEP, 0.5)
        if b == 2:
            for k in range(12):
                place(mus, C, t0 + 4 * STEP + k * STEP * 0.85, 0.15 + 0.04 * k)
    # the "muffled" treatment: cheap-speaker band-limit
    mus = np.stack([band(mus[:, c], 90, 650) for c in range(2)], 1) * 1.6
    mus += reverb(mus * 0.5, dur=1.2) * 0.3
    # riser opens up (unfiltered) through the last bar
    place(mus, riser(BAR), INTRO - BAR, 0.45)
    # a breath of silence right before the hook hits
    t = np.arange(n) / SR
    gate = np.clip(np.abs(t - (INTRO - 0.09)) / 0.06, 0, 1)
    gate[t > INTRO] = 0
    mus *= gate[:, None]
    # ---- SFX
    for sh in INTRO_SHOTS:
        if sh["tin"] == "punch":
            place(sfx, thump(), sh["t0"], 0.45); place(sfx, whoosh(0.25), sh["t0"] - 0.12, 0.25)
        elif sh["tin"] == "glitch":
            place(sfx, glitch_sfx(), sh["t0"] - 0.03, 0.55)
    for T in INTRO_POPS:
        place(sfx, pop(), T, 0.32)
    for T in INTRO_ERRS:
        place(sfx, error_buzz(), T, 0.5)
    place(sfx, impact(0.6), 5.0, 0.35)                 # the big "?"
    place(sfx, whoosh(0.7), INTRO - 0.62, 0.55)        # rush into the flash
    return mus, sfx


if __name__ == "__main__":
    music = build_music()
    sfx = build_sfx()
    imus, isfx = build_intro()
    # level: music bed sits ~-20 dBFS RMS so a voice-over will sit on top
    act = music[: int(LOGO_START * SR)]
    g = 10 ** ((-20.0 - rms_db(act)) / 20)
    music *= g; sfx *= g; imus *= g; isfx *= g
    # assemble: intro (0..INTRO) then the main edit
    N_ = int(SR * (TOTAL_FULL + 0.5))
    M = np.zeros((N_, 2)); X = np.zeros((N_, 2))
    place(M, imus, 0); place(M, music, INTRO)
    place(X, isfx, 0); place(X, sfx, INTRO)
    music, sfx = M, X
    logo = read_logo_audio()
    bed = music + sfx * 0.5
    # gentle bus limiter (soft clip)
    bed = np.tanh(bed * 1.15) / 1.15
    mix = bed.copy()
    place(mix, logo * 0.75, INTRO + LOGO_START)
    mix = np.tanh(mix * 1.1) / 1.1
    n = int(TOTAL_FULL * SR)
    write(os.path.join(OUT, "music.wav"), music[:n])
    write(os.path.join(OUT, "sfx.wav"), sfx[:n])
    write(os.path.join(OUT, "bed.wav"), bed[:n])
    write(os.path.join(OUT, "mix.wav"), mix[:n])
    print("music rms", rms_db(music[:n]), "mix peak", np.abs(mix).max())
