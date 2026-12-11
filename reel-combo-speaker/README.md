# NH ONE: Combo Speaker reel (Front Component + Rear Coaxial)

Code-driven edit: Python + OpenCV + PIL render every frame; music and SFX are synthesised in numpy (no samples).

* `edl.py`: edit decision list (shots, zooms, transitions, cue times). It is the single source of truth.
* `core.py`: engine: lazy graded source decoding, camera (zoom/centre/beat bumps/shake), transitions
  (whip, zoom-blur, flash, glitch, punch, dip), sprites, callouts, checklist.
* `render.py`: animated car graphic, split screen, the graphics timeline and the encoder.
* `audio.py`: 96 BPM Em–C–G–D music bed and SFX. Writes music/sfx/bed/mix WAVs.
* `SCRIPT.md`: timed script with the VO map.

```
python3 render.py still out 15 41 57.5      # preview frames
python3 render.py full output               # silent video
python3 audio.py output                     # music.wav sfx.wav bed.wav mix.wav
```
