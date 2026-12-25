# The Educators Abdali Campus — Inter-House Cricket Tournament 2026

A 60-second, 16:9, 1080p30 cinematic sports promo (IPL-style) for the
Inter-House Cricket Tournament 2026.

**Deliverable:** [`The_Educators_Abdali_Campus_Cricket_2026_Promo.mp4`](The_Educators_Abdali_Campus_Cricket_2026_Promo.mp4)
— H.264 High, 1920×1080, 30 fps, AAC 320 kb/s 48 kHz stereo, exactly 60.000 s, 43 MB.

> The master, poster, source stills and voice-over takes are force-added past the
> root repo's `*.mp4` / `*.jpg` ignore rules so the finished spot travels with the
> branch. Only `build/` is scratch and can be regenerated with `tools/build_all.sh`.

![poster](poster.jpg)

## What is on screen

| Time | Scene | On-screen text | Voice-over |
| --- | --- | --- | --- |
| 0:00–0:07 | Grand opening — floodlit stadium, red ball to camera | THE EDUCATORS / ABDALI CAMPUS / INTER-HOUSE CRICKET / TOURNAMENT 2026 / WEDNESDAY · 30 DECEMBER 2026 · SAEED SPORTS CITY | Get ready for the ultimate battle of talent, passion and determination! The Educators Abdali Campus proudly presents the Inter-House Cricket Tournament 2026! |
| 0:07–0:14 | Tournament announcement — slow-motion bat on ball | ONE GROUND. / THREE TEAMS. / ONE CHAMPION. / 30 DECEMBER 2026 / SAEED SPORTS CITY · THE EDUCATORS ABDALI CAMPUS | Three powerful teams. Three fearless captains. One ground where champions will rise! |
| 0:14–0:24 | **Falcon Strikers** — yellow & black | REPRESENTING GRADE 8 / CAPTAIN · MUHAMMAD ARBAB KHAN / FALCON STRIKERS / FAST. FOCUSED. FEARLESS. | Representing Grade Eight! Led by Muhammad Arbab Khan, introducing the fearless Falcon Strikers! Fast, focused and ready to dominate! |
| 0:24–0:34 | **Lion Kings** — red & black | REPRESENTING GRADES 9 & 10 / CAPTAIN · AMER RASHEED / LION KINGS / COURAGE. STRENGTH. CONQUEST. | Representing Grades Nine and Ten! Led by Amer Rasheed, here come the mighty Lion Kings! Courage, strength and the hunger to conquer! |
| 0:34–0:44 | **Dolphin Warriors** — green & blue | REPRESENTING GRADE 7 / CAPTAIN · RASHID ASHIQ / DOLPHIN WARRIORS / UNITED IN SPIRIT. POWERFUL IN ACTION. | Representing Grade Seven! Led by Rashid Ashiq, introducing the unstoppable Dolphin Warriors! United in spirit, powerful in action! |
| 0:44–0:53 | The ultimate battle — six, stumps, catch montage | EVERY RUN MATTERS. / EVERY WICKET COUNTS. / GLORY AWAITS. / WHO WILL RULE THE PITCH? | Every run matters! Every wicket counts! Every moment brings us closer to glory! Who will rise and claim the crown? |
| 0:53–1:00 | Grand finale — trophy, fireworks, confetti | THE EDUCATORS ABDALI CAMPUS / INTER-HOUSE CRICKET TOURNAMENT 2026 / WEDNESDAY, 30 DECEMBER 2026 · SAEED SPORTS CITY / LET THE GAME BEGIN! | Thirty December, Wednesday! Saeed Sports City! The Educators Abdali Campus. Let the battle begin! |

Team identities are locked for the whole spot: **Falcon Strikers yellow & black**,
**Lion Kings red & black**, **Dolphin Warriors green & blue**. No sponsors, extra
teams, invented players or school logo appear anywhere — the only branding is the
school name set in type.

## Contents

```
promo/
├── The_Educators_Abdali_Campus_Cricket_2026_Promo.mp4   final master (60 s)
├── poster.jpg                                           thumbnail / LED still
├── assets/
│   ├── scene1_stadium_night.jpg … scene7_trophy.jpg     AI key art (8 stills)
│   ├── vo_scene1..7.mp3                                 raw voice-over takes
│   ├── vo_processed/                                    trimmed, shaped, levelled VO
│   └── fonts/                                           Anton, Bebas Neue, Barlow Condensed
├── tools/
│   ├── prep_vo.py        pause-trim + broadcast tone shaping of the VO
│   ├── render_video.py   frame renderer (Ken Burns, grade, typography, particles)
│   ├── make_audio.py     original score, cricket foley, crowd, VO mix, mastering
│   └── build_all.sh      one-shot rebuild
└── veo/                  Veo 3.1 / Flow prompt pack for a native-AI 4K remake
```

## How it was made

- **Visuals** — 8 AI-generated 2720×1530 cinematic stills are animated with
  eased Ken Burns moves across 19 shots (punch-ins, whip cuts, shoulder-held
  drift), then graded (contrast, saturation, per-scene tint, filmic shadow lift,
  vignette, grain), with light sweeps, flash-plus-blur cut transitions,
  confetti/FX particles and metallic-gradient typography drawn at 1920×1080.
- **Typography** — Anton (headlines), Bebas Neue (support lines) and Barlow
  Condensed (details), all SIL Open Font License. Every character is rendered as
  vector-crisp type in Pillow — nothing is baked into the AI images — so the
  spelling of every name, grade, date and venue is exact.
- **Music** — an original 120 BPM D-minor cinematic sports score synthesised from
  scratch in NumPy/SciPy: sub bass, string pads, brass stabs, taiko/kick/snare
  kit, risers, impacts, choir in the finale, plus an energy curve that follows the
  seven scenes. No third-party samples, so it is safe for YouTube/Facebook.
- **Sound design** — bat crack, stumps clatter, ball whooshes, crowd beds and
  cheers, fireworks, all synthesised; sidechain-style ducking keeps the
  voice-over 4–9 dB above the bed; mastered to −14.8 dB RMS with a −0.7 dB peak.
- **Voice-over** — one consistent masculine advertising voice, pause-trimmed and
  shaped for broadcast, timed to the scene cuts (see the table above).

## Rebuild

```bash
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install pillow numpy scipy imageio-ffmpeg
/tmp/venv/bin/python promo/tools/prep_vo.py          # VO cleaning + manifest
/tmp/venv/bin/python promo/tools/make_audio.py       # -> promo/build/mix.wav + report
/tmp/venv/bin/python promo/tools/render_video.py --preview 4,16,58   # spot-check stills
/tmp/venv/bin/python promo/tools/render_video.py --full --video promo/build/video_silent.mp4
# ...or just run the whole thing (two parallel halves, concat, mix, mux):
promo/tools/build_all.sh
```

`promo/build/` is scratch space and is git-ignored.

## Want native AI motion instead of stills?

`veo/` contains a ready-to-run Flow pack: eight 6–8 s Veo 3.1 prompts that add up
to 60 s (`chain.jsonl`), a detailed prompt sheet, the exact overlay timings and the
`gflow video chain` commands. Generate the clips, drop them on this timeline and
reuse the same typography, music and VO.
