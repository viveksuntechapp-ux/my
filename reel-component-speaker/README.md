# Reel 2: Component Speaker (NH ONE)

16:9, 1920x1080, 30 fps, 74.1 s (7.5 s question intro + 57.5 s edit + 9.1 s NH ONE end card).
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
| 0:00–0:07.5 | **Intro (new)** | Grey, muffled look and sound. "Gaane sunte ho... par MAZA nahi aata?", then ✕ "Vocals dabe hue? / Bass muddy? / Detail missing?", then "To aapko kya chahiye?" with a big "?", then a flash |
| 0:07.5–0:12.5 | Hook | Full colour. "Sound quality chahiye?" then "Ye dekho" |
| 0:12.5–0:27.5 | Why you need | COMPONENT SPEAKER title, WOOFER/TWEETER callouts, angle graphic, CLARITY staging animation |
| 0:27.5–0:42.5 | Who needs this | Checklist, 2-WAY vs 3-WAY cards, "Apni requirement + budget se chuno" |
| 0:42.5–1:02.5 | Unboxing | UNBOXING slam, WOOFER at 0:53.5, TWEETER at 0:59, mounting tip at 0:59.9 |
| 1:02.5–1:05 | Close | "Clarity chahiye? To COMPONENT." + "Drive safe, drive smart!" |
| 1:05–1:14.1 | End card | NH ONE logo clip |

Add 7.5 s to every script time to get the reel time (script 0:20 = reel 0:27.5).

Mixing tip: keep the VO around -16 LUFS and duck the bed by about 6 dB under speech.
The bed is already mixed at about -19 LUFS to leave room for the VO.

## Rebuild
```bash
python3 audio.py out && python3 render.py full out
```
`edl.py` holds every cut, zoom and cue time. Change it there and both picture and sound follow.
