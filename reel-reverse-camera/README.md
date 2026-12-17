# Blaupunkt Front / Reverse View Camera (BC DH 3.1 AHD): NH ONE YouTube video

16:9, 74.1 s (65 s content + 9.1 s NH ONE end logo). Music + SFX only, **no voice-over** (see `VO_SCRIPT.md`).

| File | What |
|---|---|
| `edl.py` | timeline: shots, tracks, sound cues (single source of truth) |
| `core.py` | shared engine: decoding, grading, camera moves, transitions, sprites |
| `render.py` | graphic scenes (parking / blind spots / 170° / thermometer) + text timeline |
| `audio.py` | synthesised music + SFX (96 BPM, E minor) |
| `make_vertical.py` | 9:16 Instagram reframe |
| `VO_SCRIPT.md` | timed Hinglish VO script |

```bash
python3 audio.py output
python3 render.py full output            # or: still OUT t1 t2 ...
ffmpeg -i output/video_noaudio.mp4 -i output/mix.wav -map 0:v -map 1:a -c:v libx264 -crf 19 -c:a aac -b:a 256k -shortest -movflags +faststart output/NHONE_Reverse_Camera_16x9.mp4
python3 make_vertical.py output/NHONE_Reverse_Camera_16x9.mp4 output/NHONE_Reverse_Camera_9x16_Instagram.mp4 65.0
```
