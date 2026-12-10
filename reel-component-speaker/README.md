# Reel 2: Component Speaker (NH ONE)

16:9, 1920x1080, 30 fps, 66.6 s (57.5 s edit + 9.1 s NH ONE end card).
Music is original (synthesised in `audio.py`, 96 BPM), so there's nothing to license.

## Deliverables (in `output/`)
| File | Use |
|---|---|
| `NHONE_Reel2_ComponentSpeaker_16x9.mp4` | Final: picture + music + SFX + logo audio, no VO |
| `NHONE_Reel2_ComponentSpeaker_16x9_CLEAN.mp4` | Picture + logo audio only, for building your own mix |
| `music_sfx_stem.wav` | Music + SFX bed (48 kHz) to duck under your VO |

## VO timing map (cuts land on the beat, 1 bar = 2.5 s)
| Time | Script beat | On screen |
|---|---|---|
| 0:00–0:05 | Hook | "Sound quality chahiye?" then "Ye dekho" |
| 0:05–0:20 | Why you need | COMPONENT SPEAKER title, WOOFER/TWEETER callouts, angle graphic, CLARITY staging animation |
| 0:20–0:35 | Who needs this | "Ye aapke liye hai agar..." checklist, 2-WAY vs 3-WAY cards, "Apni requirement + budget se chuno" |
| 0:35–0:55 | Unboxing | UNBOXING slam, WOOFER at 0:46, TWEETER at 0:51.5, mounting tip at 0:52.4 |
| 0:55–0:57.5 | Close | "Clarity chahiye? To COMPONENT." + "Drive safe, drive smart!" |
| 0:57.5–1:06.6 | End card | NH ONE logo clip |

Mixing tip: keep the VO around -16 LUFS and duck the bed by about 6 dB under speech.
The bed is already mixed at about -19 LUFS to leave room for the VO.

## Rebuild
```bash
python3 audio.py out && python3 render.py full out
```
`edl.py` holds every cut, zoom and cue time. Change it there and both picture and sound follow.
