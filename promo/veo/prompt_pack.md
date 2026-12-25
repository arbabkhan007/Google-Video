# Veo / Flow prompt pack — The Educators Abdali Campus Inter-House Cricket Tournament 2026

Use this pack to regenerate the promo as native AI video (Veo 3.1) at the highest
resolution Flow serves, then finish it in an editor with the same text overlays,
music and voice-over that ship in this folder.

Everything here is written so the **generated clips contain no text at all** —
names, grades, dates and the school name are added as overlays in the edit. That
keeps every letter exact and avoids AI-garbled typography.

---

## Global settings

| Setting | Value |
| --- | --- |
| Model | `veo-quality` (Veo 3.1 Quality) — fall back to `veo-fast` for drafts |
| Aspect | `16:9` |
| Duration per clip | 8 s (6 s for the two short beats, see manifest) |
| Total | 60 s after edit (trim handles inside the editor) |
| Look | photoreal broadcast sports film, anamorphic 2x squeeze feel, teal-gold night grade, heavy volumetric floodlight haze, 24 fps motion cadence |
| Camera language | drone establishing, slow-motion 120 fps action, whip-pan wipes, crash zooms, low-angle hero shots |
| Audio | generate silent/ambient only — final mix comes from `build/mix.wav` |

**Negative prompt (add to every clip):**
`text, letters, numbers, captions, subtitles, watermark, logo, brand marks, crowd
holding signs, deformed hands, extra fingers, extra limbs, distorted faces,
duplicate players, wrong team kit colours, cartoon, anime, illustration, low
resolution, jpeg artefacts, flicker`

**Continuity rules (non-negotiable):**

- Falcon Strikers = **yellow and black** only.
- Lion Kings = **red and black** only.
- Dolphin Warriors = **green and blue** only.
- Never mix the three palettes inside one shot except in the wide crowd shots.
- No invented sponsors, banners, logos or shirt branding anywhere.
- No text of any kind inside the frame.

---

## Scene-by-scene prompts

Each prompt is written for a single 8 s generation. If you animate from a still,
pass the matching file in `assets/` as `--initial-frame` and use only the motion
paragraph.

### 1 · Grand opening — night stadium (0:00–0:07)

> Cinematic drone shot rising over a packed floodlit cricket stadium at night,
> four tower floodlights blazing through light haze, lush green outfield in a
> perfect circle, 60,000 spectators as a shimmering wall of phone lights. A red
> cricket ball spins slowly toward the lens in extreme slow motion, stitching
> clearly visible, catching a golden rim light as it flies. Camera pushes in and
> tilts down across the stands; volumetric light shafts sweep the crowd. Rich
> teal-and-gold night grade, subtle lens flare, film grain, epic scale.

`--initial-frame promo/assets/scene1_stadium_night.jpg` · duration 8 s

### 2 · Tournament announcement — slow-motion action (0:07–0:14)

> Extreme slow-motion night cricket action, 120 fps look: a batsman in a white
> kit and navy helmet middles a red ball, dust and turf exploding off the pitch,
> the bat blurred with motion, a bowler following through in the background, a
> wall of blurred floodlit crowd behind. Camera arcs from a low hero angle to a
> tight side-on follow, shallow depth of field, warm rim light, cool shadows,
> crisp sweat and dust particles drifting through the light. Shot on 85 mm at
> T1.4, cinematic contrast.

`--initial-frame promo/assets/scene2_batsman_bowler.jpg` · duration 6 s

### 3 · Falcon Strikers — yellow and black (0:14–0:24)

> A peregrine falcon dives out of a storm-lit night sky into a floodlit cricket
> stadium, wings swept back, feathers rimmed with electric yellow light, bolts of
> yellow lightning cracking around it, the crowd a dark blur of black and yellow.
> Camera tracks the bird in a fast descending arc, then whips to a low-angle
> hero shot as it flares its wings over the pitch. High-energy, sparks and
> embers flying, deep blacks, saturated yellow accents only.

`--initial-frame promo/assets/scene3_falcon.jpg` · duration 8 s

### 4 · Lion Kings — red and black (0:24–0:34)

> A colossal male lion stands on the outfield of a floodlit night cricket
> stadium and roars, mane backlit by red stadium light, breath and dust blasting
> forward in slow motion, embers and red smoke curling through the stands,
> black-and-red crowd silhouettes. Camera pushes in low and tight, slight shake
> on the roar, then a slow orbit. Deep blacks, blood-red key light, dramatic
> contrast.

`--initial-frame promo/assets/scene4_lion.jpg` · duration 8 s

### 5 · Dolphin Warriors — green and blue (0:34–0:44)

> A bottlenose dolphin leaps out of a cresting wave that breaks inside a
> floodlit cricket stadium at night, water arcing behind it in slow motion,
> droplets suspended and catching emerald light, turquoise and green stadium
> wash, crowd a shimmering green-blue blur. Camera tracks alongside the leap,
> then tilts down as the water crashes onto the outfield. Cool cyan-green grade,
> bright highlights, high shutter-speed droplets.

`--initial-frame promo/assets/scene5_dolphin.jpg` · duration 8 s

### 6 · The ultimate battle — cricket montage (0:44–0:53)

> Rapid-fire night cricket montage in slow motion: a six smashed off the bat with
> the red ball streaking toward the lens, stumps exploding out of the ground with
> bails flying, a diving catch in the outfield, turf and chalk dust bursting into
> floodlight beams. Whip-pan cuts, crash zooms, sparks, motion blur, handheld
> energy, high contrast night grade, 120 fps slow motion with a few real-time
> bursts.

`--initial-frame promo/assets/scene6_battle.jpg` · duration 8 s

### 7 · Trophy close-up (0:53–0:56)

> A gleaming golden cricket trophy on a plinth at the centre of a floodlit night
> stadium, confetti drifting down through the light beams, fireworks blooming
> out of focus in the sky, camera glides in a slow arc closer to the cup, gold
> reflections sliding across its surface. Shallow depth of field, warm gold key
> light, gentle lens flare.

`--initial-frame promo/assets/scene6_trophy_close.jpg` · duration 8 s

### 8 · Grand finale — trophy under fireworks (0:56–1:00)

> Wide low-angle hero shot of the golden trophy on the pitch, fireworks
> exploding over the stadium roof, confetti storm in the foreground, floodlights
> flaring, crowd silhouettes cheering. Camera pushes in slowly and settles as
> the sky fills with gold and white bursts. Epic, triumphant, high dynamic
> range.

`--initial-frame promo/assets/scene7_trophy.jpg` · duration 6 s

---

## Flow commands

Render the whole thing as one continuous chain (8 links ≈ 60 s):

```bash
export GFLOW_CLI_MAX_CREDITS=200        # hard cap, adjust to your plan
gflow video chain promo/veo/chain.jsonl --dry-run
gflow video chain promo/veo/chain.jsonl --model veo-quality --aspect 16:9 \
      --out-file promo/build/veo/clip.mp4 -y
gflow scene promo/build/veo/clip_*.mp4 --out-file promo/build/veo/chain.mp4
```

Or animate the supplied stills individually (best subject control):

```bash
for i in 1 2 3 4 5 6 7; do
  gflow video i2v --initial-frame promo/assets/scene${i}_*.jpg \
        "slow cinematic camera move, photoreal night cricket stadium, no text" \
        --aspect 16:9 --out-dir promo/build/veo
done
```

---

## Overlay script (retype these exactly in your editor)

| In | Out | Text | Style |
| --- | --- | --- | --- |
| 0:00.6 | 0:06.6 | THE EDUCATORS | Bebas Neue, wide tracking, white |
| 0:00.9 | 0:06.6 | ABDALI CAMPUS | Bebas Neue, metallic gold |
| 0:01.8 | 0:06.6 | INTER-HOUSE CRICKET | Anton, white |
| 0:02.2 | 0:06.6 | TOURNAMENT 2026 | Anton, metallic gold |
| 0:03.3 | 0:06.6 | WEDNESDAY · 30 DECEMBER 2026 · SAEED SPORTS CITY | Bebas Neue |
| 0:07.4 | 0:10.6 | ONE GROUND. / THREE TEAMS. / ONE CHAMPION. | Anton, kinetic, gold on the last line |
| 0:11.0 | 0:13.9 | 30 DECEMBER 2026 | Anton, gold |
| 0:11.4 | 0:13.9 | SAEED SPORTS CITY · THE EDUCATORS ABDALI CAMPUS | Bebas Neue |
| 0:14.6 | 0:17.8 | REPRESENTING GRADE 8 | Bebas Neue |
| 0:16.3 | 0:17.8 | CAPTAIN / MUHAMMAD ARBAB KHAN | Bebas Neue + Anton |
| 0:17.9 | 0:21.4 | FALCON STRIKERS | Anton, yellow gradient |
| 0:19.3 | 0:24.0 | FAST. FOCUSED. FEARLESS. | Bebas Neue |
| 0:24.6 | 0:27.7 | REPRESENTING GRADES 9 & 10 | Bebas Neue |
| 0:26.4 | 0:27.7 | CAPTAIN / AMER RASHEED | Bebas Neue + Anton |
| 0:27.8 | 0:31.6 | LION KINGS | Anton, red gradient |
| 0:29.4 | 0:34.0 | COURAGE. STRENGTH. CONQUEST. | Bebas Neue |
| 0:34.6 | 0:37.7 | REPRESENTING GRADE 7 | Bebas Neue |
| 0:36.2 | 0:37.7 | CAPTAIN / RASHID ASHIQ | Bebas Neue + Anton |
| 0:37.8 | 0:41.6 | DOLPHIN WARRIORS | Anton, green-to-blue gradient |
| 0:39.4 | 0:44.0 | UNITED IN SPIRIT. POWERFUL IN ACTION. | Bebas Neue |
| 0:44.6 | 0:46.2 | EVERY RUN MATTERS. | Anton |
| 0:46.3 | 0:48.1 | EVERY WICKET COUNTS. | Anton |
| 0:48.2 | 0:49.9 | GLORY AWAITS. | Anton, gold |
| 0:50.1 | 0:53.0 | WHO WILL RULE THE PITCH? | Anton, gold, slam |
| 0:53.6 | 1:00.0 | THE EDUCATORS ABDALI CAMPUS | Bebas Neue |
| 0:54.2 | 1:00.0 | INTER-HOUSE CRICKET TOURNAMENT 2026 | Bebas Neue, gold |
| 0:55.2 | 1:00.0 | WEDNESDAY, 30 DECEMBER 2026 · SAEED SPORTS CITY | Bebas Neue |
| 0:57.1 | 1:00.0 | LET THE GAME BEGIN! | Anton, gold, slam |

Typography: Anton for headlines, Bebas Neue for supporting lines, both free on
Google Fonts. Gold gradient runs `#FFFDF0 → #FFDB78 → #ECB02A → #FFF4C4 →
#DE9E1C → #B0680C`, with a 6–10 px near-black stroke and a warm glow.

## Voice-over (same takes ship in `assets/vo_processed/`)

| In | Line |
| --- | --- |
| 0:00.3 | Get ready for the ultimate battle of talent, passion and determination! |
| 0:04.1 | The Educators Abdali Campus proudly presents the Inter-House Cricket Tournament 2026! |
| 0:09.8 | Three powerful teams. Three fearless captains. One ground where champions will rise! |
| 0:14.4 | Representing Grade Eight! Led by Muhammad Arbab Khan, introducing the fearless Falcon Strikers! Fast, focused and ready to dominate! |
| 0:24.4 | Representing Grades Nine and Ten! Led by Amer Rasheed, here come the mighty Lion Kings! Courage, strength and the hunger to conquer! |
| 0:34.4 | Representing Grade Seven! Led by Rashid Ashiq, introducing the unstoppable Dolphin Warriors! United in spirit, powerful in action! |
| 0:44.4 | Every run matters! Every wicket counts! Every moment brings us closer to glory! Who will rise and claim the crown? |
| 0:53.4 | Thirty December, Wednesday! Saeed Sports City! The Educators Abdali Campus. Let the battle begin! |
