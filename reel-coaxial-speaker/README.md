# NH ONE: Coaxial Speaker reel

Code-driven edit: Python + OpenCV + PIL render every frame; music and SFX are synthesised in numpy (no samples).

* `edl.py`: edit decision list (shots, zooms, transitions, tracked anchors, cue times).
* `core.py`: shared engine (graded lazy decoding, camera, transitions, sprites, callouts).
* `render.py`: animated scenes (woofer+tweeter merge, door/grille/factory/installed, frequency streams,
  factory-vs-coaxial bars, side-view drives, top-down rear car), the graphics timeline and the encoder.
* `audio.py`: 96 BPM Dm–Bb–F–C music bed and SFX. Writes music/sfx/bed/mix WAVs.
* `VO_SCRIPT.md`: timed voice-over script.
* `make_vertical.py`: 9:16 Instagram reframe.

```
python3 render.py still out 9 16 54          # preview frames
python3 render.py full output                # silent video
python3 audio.py output                      # music.wav sfx.wav bed.wav mix.wav
```
