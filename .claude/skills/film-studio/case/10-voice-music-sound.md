# 10 · Voice, music and sound

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you record the narration, score the film, lay ambience and spot effects, or mix and check the
> soundtrack. It also covers what to do when the owner says the music is "too modern" or "comes and goes".
>
> **Contents:** Inputs and outputs · The owner's notes on sound · Method (1. Narration, 2. Score, 3. Ambience, 4. Spot
> effects, 5. The mix, 6. Memory when mixing long buses) · Rules · Checks · What went wrong in Tianmu, and the fix ·
> The round 7 sound list the owner parked · Cost and time · Unclear points · Pointers

**In short**

- Record the narration with a TTS voice and check every take with Whisper against the poem. Keep a per-film list of
  special readings. The check uses toneless pinyin, so it cannot catch a wrong tone; measure tones with pitch (pyin;
  since round 12, `eval_utils.tone_pitch`).
- Write the score brief as **period solos and duos**: name two to four Tang-era instruments and nothing else. Never
  name the instruments you want to keep out, because naming them brings them in. Gate every take with the AST
  classifier before anyone judges its mood.
- Use real CC0 field recordings for ambience and spot effects, not synthesis. Check what each one *sounds like* with
  AST. Tianmu's synthesised beds sounded like "a spaceship interior". Its bells, recorded from a small gong and a
  singing bowl, sounded like a doorbell and a tuning fork, and its synthesised gate like an explosion.
- Mix to −16 LUFS, voice first. Ride the music down slowly under the recitation and hold it down through pauses of up
  to 8 s, so it does not pump. Re-time every spot effect to the final cut, frame by frame.
- Treat Gemini listening checks as hints only. Measure every claim (AST, Whisper, RMS, cue joins) before you fix
  anything. In Tianmu most of its claims were false.
- Leave memory headroom before a long mix: the RAM disk counts against the container's memory limit, and the mix was
  killed a dozen times.

## Inputs and outputs

| Stage | Takes | Produces |
|---|---|---|
| Narration | The poem split into units and parts (`film.py`: text, TTS text with homophone swaps, `DELIVERY` style per unit), the voice per speaker (`production.json` `voices`) | `voice/takes/u<NN>_t<k>.wav`, cut into `voice/parts/<id>.wav`; `voice/voice.json` (`parts`, `lines`, `report` with what Whisper heard per take) |
| Score | Cue list `CUES` in `film.py` (id, first and last shot, mood, prompt, gain, fades), `production.json` (`music_model`, `music_takes`, `overrides` per take) | `score/takes/<cue>_s<k>.wav`, the pick `score/choices.json`, the ranking `score/score.json`, the placed cue `score/<cue>.wav` |
| Ambience and effects | Per-shot `amb` and `sfx` lists (film.py, overlaid by `notes/film_patch/fixes.json` and `make_retake.py`), the recording list in `studio/samples.py` | Placed in `timeline.json` (`amb`, `sfx`), rendered into the `amb` and `sfx` stems |
| Mix | `timeline.json` (`vo`, `music`, `amb`, `sfx`), the parts, the cues | `mix/mix.wav` and the four stems; `mix/mix.json` (integrated LUFS, LRA, peak, stem levels) |

Final Tianmu values (`mix/mix.json`, v20): −16.1 LUFS, LRA 9.8, peak −1.7 dBFS; stems vo −28.3, music −34.2,
amb −37.6, sfx −39.1 dB.

## The owner's notes on sound

All quoted verbatim. "Owner unverified" means the fix shipped but the owner has not said whether it worked.

| Id | Owner's words | What it led to |
|---|---|---|
| [O001] | "…with photorealistic CGI (human, scenery, etc.), cinematic lighting, and traditional Chinese orchestral scoring." | The score brief from the first day: Chinese instruments. It was later narrowed to Tang-period instruments (see Rules). |
| [O013] | "…to add the support for different image / key scene generation model, clip / video / animation generation model, and voiceover / narration / music model?" | Voice and music became swappable routes like the picture models. |
| [O019] | "…update the voice over model to Lyria 3 Pro etc.)…" | Lyria makes music, not speech, so it was compared as a score model. |
| [O020] | "For Voice, you missed the current Qwen TTS model you're using??" [OWN-009] | Qwen3-TTS added to the comparison as the voice baseline. |
| [O034] | "How do I download the video clips together with score and narration? When I download with right click, there's only the video." [OWN-012] | The report's 12 videos had been silent copies; the page played sound from separate files. Narration and score were muxed into every file. Rule: every downloadable video carries its own sound. |
| [O035] | "For voice model, I'd like to use Qwen3-TTS (current), Gemini 3.8 Flash TTS / For score, I'd like to use ACE-Step 1.5 XL Turbo (current), Lyria 3 Pro, Lyria 3.5" and "For soundtrack, we'll have 2 (Qwen3-TTS, Gemini 3.8 Flash TTS) x 3 (score models) = 6 combinations" | Six soundtracks on one shared timeline (see Method, step 1). |
| [O067] | "…why don't we have separate pages to work on / retake the voiceover and the score?" [OWN-037] | The studio app got Sound pages for lines and cues, with retakes. |
| [O102] | "Add a thumbnail for each?" [OWN-047] | Each line and cue card shows the shot it plays under. |
| [O114] | "What is the purpose of the sound render tab? I can just listen to the sound by playing the video itself." [OWN-053] | The Sound renders panel was removed; the stems stay downloadable in Files. |
| [O119] #12 | "12. ACE版本的score M5配的是个啥，跟图像不搭，怎么突然欢快起来了。" ("What is the ACE score's M5 doing? It doesn't fit the picture; why does it suddenly turn cheerful?") [OWN-212] | The brief had said "joyful… folk dance" at 96 bpm. M5 was re-briefed as a slow ascent with wonder at 66 bpm and scored with Lyria. Owner unverified. |
| [O119] #17 | "17. M7这段音乐不好，在洞天石扉，訇然中开这里。" ("The music for M7 is bad, here at 洞天石扉，訇然中开.") [OWN-217] | One war-drum cue had run over the gate. M7 was split: war drums for the storm (C07–C08) and a new cue M7b for the gate (C09–C10). Owner unverified. |
| [O120] | "M10音乐配的不好。太现代了。" ("The music for M10 is badly matched. Too modern.") [OWN-226] | M10 re-briefed for pipa, guqin, paiban and frame drum. Owner unverified. |
| [O120] | "总体来说音乐声音忽大忽小。朗诵的时候就忽然变小了。有办法更自然的解决这个问题吗？还是说就是应该这样的？" ("Overall the music keeps getting louder and softer. It suddenly drops when the recitation starts. Is there a more natural way to solve this, or is that how it should be?") [OWN-230] | The ducking was replaced with a slow ride-under (d88f550). It was then slowed further and held through pauses (704be78). Owner unverified. |
| [O120] | "配音的时候考虑一下时代问题。别用太现代的音乐？" ("When scoring, think about the period. Don't use music that is too modern?") [OWN-231] | The Tang-instruments rule in `notes/bible.md` and the AST instrument gate. Owner unverified. |
| [O164] | "Let's focus on the visual aspects right now, and then the voiceover and score? Have you finished checking the visual aspects of the most recent version of the film?" [OWN-257] | Sound work parked. See "The round 7 sound list the owner parked". |
| [O201] | "Our actor reads about 30% slower than Omni did…" | About the speaking shot P08; see [09 · Lip sync and on-screen speech](09-lipsync-and-dialogue.md). |

洞天石扉，訇然中开 ("the stone doors of the grotto-heaven burst open with a roar") is the poem's gate line, shots C09–C10.

<!-- media: id=10-o114-sound-tab kind=owner-picture file=p25_e5685d9b5d86.png caption="O114: the Sound renders panel (amb, mix, music, sfx and vo players), removed because the video already plays the mix" -->
*Media:* [the owner's picture p25](../media/owner/p25_e5685d9b5d86.png) — O114: the Sound renders panel (amb, mix, music, sfx and vo players), removed because the video already plays the mix <!-- media-links -->
<!-- media: id=10-m5 kind=clip shot=B10 before="film v14" after="film v17" caption="O119 #12: M5 from a cheerful 96 bpm folk dance (ACE-Step) to a slow 66 bpm ascent (Lyria; dizi, guzheng and bells)" -->
*Media:* [clip](../media/gen/10-m5.mp4) · [still](../media/gen/10-m5.jpg) — O119 #12: M5 from a cheerful 96 bpm folk dance (ACE-Step) to a slow 66 bpm ascent (Lyria; dizi, guzheng and bells) <!-- media-links -->
<!-- media: id=10-m7b kind=clip shot=C10 before="film v14" after="film v17" caption="O119 #17: war drums over the gate replaced by M7b (gong, barrel drum, bronze bells, guqin), with the stone boom on the frame where the doors part" -->
*Media:* [clip](../media/gen/10-m7b.mp4) · [still](../media/gen/10-m7b.jpg) — O119 #17: war drums over the gate replaced by M7b (gong, barrel drum, bronze bells, guqin), with the stone boom on the frame where the doors part <!-- media-links -->
<!-- media: id=10-m10 kind=clip shot=F03 before="film v14" after="film v17" caption="O120: M10 from 'too modern' to pipa, guqin, clapper and frame drum" -->
*Media:* [clip](../media/gen/10-m10.mp4) · [still](../media/gen/10-m10.jpg) — O120: M10 from 'too modern' to pipa, guqin, clapper and frame drum <!-- media-links -->
<!-- media: id=10-ride kind=clip shot=A05 before="film v14 126-178s" after="film v17 126-178s" caption="O120: the score ducked about 14 dB under every line (before) and now rides down about 7 dB and holds through pauses (after)" -->
*Media:* [clip](../media/gen/10-ride.mp4) · [still](../media/gen/10-ride.jpg) — O120: the score ducked about 14 dB under every line (before) and now rides down about 7 dB and holds through pauses (after) <!-- media-links -->

## Method

### 1. Narration

1. **Split the poem into units and parts.** A unit is a couplet or a few lines read as one take; a part is the piece
   of a take that plays under one shot. Tianmu: 22 poem units cut into 45 parts (176.6 s), plus three spoken lines:
   the eunuch (5.85 s), the friend (8.06 s) and Li Bai's intro (2.67 s).
2. **Write the TTS text apart from the subtitle text.** Swap characters the TTS misreads for unambiguous homophones,
   in the TTS text only. Tianmu's Qwen swaps: 瀛→营, 姥→母, 台→胎, 倒→导, 剡→善, 渌→路, 著→灼, 屐→机 and others.
   Give each unit a short Chinese delivery instruction (`DELIVERY`). Unit 18's asks for "突然惊醒、急促而怅惘…"
   ("waking with a start, hurried and wistful…").
3. **Make two takes per unit** (`python -m studio.voice films/<film> --takes 2` for a local voice; a paid route goes
   through `studio.produce`). Tianmu's Gemini pass made 44 takes for the 22 units. Tianmu used:
   - **Prototype and v13: Qwen3-TTS** 12Hz 1.7B CustomVoice, speaker `Uncle_Fu` for Li Bai and the VoiceDesign
     checkpoint for bit parts. Local, free, 25–60 s per take. It read fast (about 2.4 characters per second), so it
     was slowed.
   - **v14 onwards: Gemini 3.8 Flash TTS** (`gemini:gemini-3.8-flash-tts`). Voices: Li Bai `Charon`, the friend
     `Fenrir` (until round 7; the final P07 uses Omni's own voice, see 09), the eunuch `Orus`. It reads slower: lines of 4.0–5.1 s where Qwen took 3.1–4.1 s; the whole narration
     191.7 s against Qwen's 160.0 s. The final retake reused v14's voices.
4. **Run the voice check** (`python -m studio.voicecheck films/<film>`):
   - Whisper turbo transcribes each take. The check compares it with the poem syllable by syllable in toneless pinyin,
     with -in/-ing and -en/-eng counted as the same.
   - It keeps the take with the fewest wrong syllables, then the slower one. A take a person names in
     `voice/choices.json` wins.
   - It slows a fast take with rubberband: tempo = clip(2.15 / rate, 0.86, 1.0), where rate is characters per second.
     It levels each part to −20 dBFS and cuts the take at its pauses into parts.
   - Its report goes into `voice.json` `report`: what Whisper heard, the wrong count, the rate and the tempo.
5. **Retake any unit with a wrong syllable or a rushed reading.** Ask for more takes of that unit only
   (`production.json` `takes`, e.g. `{"speech:u18_t0": 2, "speech:u18_t1": 2}`), then run the check again.
6. **Check what the pinyin check cannot hear.** Measure the pitch of any syllable whose tone matters with pyin, and
   listen for missing syllables that Whisper may have filled in from a homophone (see Checks). Tianmu measured 天台
   inline. Since round 12 `eval_utils.tone_pitch` does it: one syllable (`--at` or `--text`/`--line` with `--index`),
   or the film's whole list of special readings at once (`--readings notes/readings.json --film films/<slug>`; the
   file's format is in the script's header). It names the tone the contour looks like, as a hint to confirm by ear:
   on Qwen's take of line 4a it agreed on 天, gave no guess on 台 and called 四 (a 4th tone) level.
7. **Lay the parts on the timeline.** Subtitles start 0.12 s before the voice and stay 1.1 s after it; a line keeps
   1.5 s of picture after it. The mixer lays each recording whole at its start time, so a longer reading is not cut.
   When the same picture must carry two voices (Tianmu's six soundtracks), build one
   timeline from the longer reading of each part.

### 2. Score

1. **Write one cue per scene group.** Tianmu has 12 cues, M1–M11 plus M7b, each spanning a run of shots with a mood
   list (`CUES` in `film.py`). Write each cue's prompt as **a short keyword list with two to four named period
   instruments**, a tempo or feel, and the fixed tail from `briefs.py`: "ancient Chinese music, Tang dynasty, acoustic
   traditional instruments, pentatonic, instrumental".
2. **Make two takes per cue** (`music_takes` 2). Tianmu's final route was Lyria: takes `_s1` on
   `gemini:lyria-3-pro-preview`, `_s2` on `gemini:lyria-3.5`, $0.08 a song each. Ask for the cue's length in the
   prompt and check what comes back; Lyria returned takes up to 1.7 s short (M1_s2 78.7 of 80.4 s).
3. **Gate every take with AST** (`ast_tag.py`, model `MIT/ast-finetuned-audioset-10-10-0.4593`): 10 s windows with a
   5 s hop. A take fails if any window's peak on a forbidden class passes its threshold:

   | AudioSet class | Fails above |
   |---|---|
   | Bowed string instrument, string section, violin | 0.15 |
   | Cello, double bass | 0.10 |
   | Orchestra | 0.20 |
   | Brass instrument | 0.15 |
   | French horn | 0.10 |
   | Synthesizer | 0.15 |
   | Electronic music | 0.20 |
   | Choir | 0.15 |
   | Singing | 0.20 |
   | Piano | 0.20 |
   | Organ | 0.15 |

   The thresholds come from calibration on 61 labelled Chinese-instrument recordings (`ccmusic-database/instrument_timbre`
   on the HF Hub). Plucked guqin, guzheng, pipa and konghou score about 0.01 on the bowed classes; erhu scores 0.2–0.7.
   Sheng (mouth organ) reads as Clarinet and suona as Trumpet, so don't gate on those classes.
4. **If a window fails narrowly, look before you reject.** Scan that stretch finely and read its spectrogram. Tianmu's
   M4 peaked at bowed 0.155 at 195 s; the fine scan put it at 21–26 s into the cue with Harp and Pizzicato on top, and
   the spectrogram showed plucked stepped notes, a guqin slide and pipa tremolo. M4 was kept.
5. **Then judge mood and fit** by listening with Gemini (`music_check.py`: fit and modern_feel per take), never for
   instrument names. Do two neutral listens first (`take_ears.py`), with no instrument named in the question.
6. **Pick by hand and record it.** Write the pick to `score/choices.json` and run `python -m studio.score pick
   films/<film>`: it ranks the takes with CLAP but uses a person's choice first and marks it `chosen_by: person` in
   `score.json` (`score choose` places the choices without ranking). In Tianmu all 12 picks were made by hand. Only 3 of them (M1, M9, M11) were CLAP's top-ranked take; the gate and the listens
   decided the rest.
7. **Fit the cues to the cut.** Each cue has `first`/`last` shots, a `tail` past the last shot and fades (`fin`,
   `fout`). Check every join between cues (see Checks). Tianmu's final cue times in seconds (v20 `timeline.json`):

   | Cue | Start | End |
   |---|---|---|
   | M1 | 0.58 | 82.25 |
   | M2 | 79.25 | 133.8 |
   | M3 | 132.25 | 181.25 |
   | M4 | 177.25 | 252.25 |
   | M5 | 249.25 | 303.25 |
   | M6 | 300.25 | 363.25 |
   | M7 | 362.25 | 384.25 |
   | M7b | 381.25 | 408.25 |
   | M8 | 406.0 | 496.7 |
   | M9 | 504.7 | 571.2 |
   | M10 | 568.2 | 661.7 |
   | M11 | 650.2 | 692.2 |

   The gap from 496.7 to 504.7 s is E01's waking silence, on purpose.

**Before Lyria: ACE-Step 1.5 XL turbo** (prototype and the first full films, local and free). It made 1.5–1.8 s of
compute per second of music at 12–13 GB of RAM; 11 cues took about 24 min. Its takes were ranked by CLAP
(`laion/larger_clap_music_and_speech`): mean top-3 Chinese-instrument similarity + 0.5 × cue fit + 0.4 × mood −
penalties. Lessons from it: prose prompts gave new-age harp and piano; English tag lists with `[Instrumental]` and
`vocal_language="unknown"` gave zither-and-flute chamber music; any "epic orchestra" wording drifted to Hollywood or
pop. In the retake the model folders had been deleted, so a free local re-score of M5 and M7b failed and the score
moved to Lyria.

Tianmu's final picks (`score/choices.json`): M1_s1, M2_s1, old/M3_s2.1, M4_s1, M5_s2, M6_s1, old/M7_s2.2, M7b_s1,
M8_s1, M9_s1, M10_s2, M11_s2. M3 and M7 keep takes from an earlier round.

### 3. Ambience

1. **Give every shot an ambience list** (`amb=[...]` in `film.py`), one to two beds that match the place: wind, water,
   insects, birds, rain. Use only names the studio knows: `python -m studio.sounds [films/<slug>]` lists every
   ambience and effect as "recording", "recording not on disk" (run `studio.fetch samples`) or "synthesis only".
   Since round 12 an unknown name stops `studio.cli export`, `studio.timeline` and the plan at once, and `mix/mix.json`
   lists under `synthesized` every bed and effect that was synthesized rather than taken from a recording.
2. **Use CC0 field recordings.** Tianmu took 35 recordings from FSD50K on the HF Hub (`Fhrozen/FSD50k`; 19,873 of its
   51,197 clips are CC0), checked with CLAP when picked. `studio/samples.py` lists each bed's source clips and cut
   points; the bed is built from random 9 s grains with decorrelated stereo. `_level()` normalises to the 95th
   percentile of short-term loudness with a soft tanh limit. `_tame()` removes raindrops hitting the microphone.
3. **Trim each bed's level by kind** (`AMB_TRIM` in `studio/mix.py`: default −10 dB, `wind_high` −9, `wind_strong` −6,
   `rain_heavy` −5, `waterfall_near` −5).
4. **Listen to the ambience stem alone** (`stem_check.py`, neutral listening), then confirm any claim with AST.
5. **Credit the recordings.** Tianmu's credits state "CC0 1.0 for all 35 recordings", per FSD50K's metadata.

### 4. Spot effects

1. **Place each effect on the picture event, in the final cut.** Each `sfx` entry is (name, seconds into the shot,
   gain). Time it to the frame where the thing happens: the cup touches the table, the doors part, the beak opens.
2. **Use recordings, and pitch or reverb them to fit.** To add one: put it in `SOURCES` in `studio/samples.py`
   (key: Freesound id, FSD50K split, title, uploader; `samples.fetch()` downloads only FSD50K clips, so pick a CC0
   one there), add the effect to `SFX` as variants of (source, start s, end s, options: `rate`, `hp`, `lp`,
   `verb=(space, wet)`, `fin`, `fout`, `anchor`), and name it in the shot's `sfx` list; `samples.credits()` makes the
   credits table. Try candidates first with `sfx_try.py <specs.json> [out dir]`, whose specs are
   `[[label, wav, t0, t1, {rate, hp, lp, fin, fout, verb: [space, wet]}], …]`; it prints AST's top five labels for
   each (the AST model's folder is written into the script: edit it first). For a new film, sound fixes go into its
   `film.py` (per-shot `amb` and `sfx`); Tianmu's went into `fixes.json` only because its retake ran on a patched copy
   (14, "The fix lists, the retake lists and the film patch"). A sound-only change leaves every frame as it was: check
   that the shots and their lengths in `timeline.json` are unchanged, then run the sound checks (13, "Per sound
   element") on the changed spans and the loudness of the whole mix; the frame audit is not needed.
   Tianmu's replacements (`studio/samples.py`):
   - `bell_funeral`, Freesound 329324, CC0. `bell_temple` = its 21.75–28.9 s at rate 0.7 with valley reverb.
     `bell_bronze` = its 14.7–21.6 s at rates 0.8, 0.7 and 0.9 with hall reverb.
   - `door_heavy`, Freesound 367221 (402465 also scored Door .12–.35). `gate_boom` = door_heavy at rate 0.9, low-pass
     5,000 Hz, anchor 0.8 s.
3. **Drop an effect that has no convincing recording.** Tianmu dropped the stone chime (`chime_stone`) from P02, P04
   and E07 through `SFX_DROP` in `make_retake.py`: FSD50K has no CC0 stone chime, and the stand-in recording (Freesound
   185822, "Single chime") read as a bicycle bell.
4. **Re-time every effect after any re-cut, retake or mend.** Measure the onsets on the new effects stem (10 dB over
   the floor) and compare with the picture event. Tianmu measured them inline (no script was saved). Since round 12
   `eval_utils.onsets --work work/<slug> --sfx` measures each effect in the timeline and gives its offset and the
   frame it lands on in the clip, as the clip sheets number them. Tianmu's round 5 re-sync (`SFX_SET` in `make_retake.py`):

   | Shot | Problem | Fix |
   |---|---|---|
   | P05 | gate boom at 42.5 s, but the gate stays open | dropped |
   | P07 | cup clink while the cup is still in the air | moved to 1.33 s (round 7: 1.37 s) |
   | B08 | two knocks after the clog tooth was down | one knock at 4.45 s |
   | B11 | crow before the beak opens | 2.45 s |
   | C03 | roar 2 s before the jaws open | 2.6 s |
   | C10 | stone-gate boom at 0.17 s; the doors part at 2.21 s | boom and rumble at 2.21 s |
   | D06 | second pluck with the paw high in the air | plucks at 1.1 and 3.9 s |

   Later rounds moved C07's thunder onto the lightning flashes (5.25 and 7.55 s in round 7), lowered A05's drum by
   3 dB, put B11's crow 3 dB under the line and gave M3 a 0.6 s fade-in.

<!-- media: id=10-gate kind=clip shot=P05 before="film v14" after="film v17" caption="The gate boom: heard as an explosion (AST Explosion .16), then dropped because the gate never closes" -->
*Media:* [clip](../media/gen/10-gate.mp4) · [still](../media/gen/10-gate.jpg) — The gate boom: heard as an explosion (AST Explosion .16), then dropped because the gate never closes <!-- media-links -->
<!-- media: id=10-bell kind=clip shot=C10 before="film v14" after="film v17" caption="The bronze bell: AST Doorbell up to .87 before, Church bell .66-.78 after (a pitched-down funeral bell)" -->
*Media:* [clip](../media/gen/10-bell.mp4) · [still](../media/gen/10-bell.jpg) — The bronze bell: AST Doorbell up to .87 before, Church bell .66-.78 after (a pitched-down funeral bell) <!-- media-links -->

### 5. The mix

`python -m studio.mix films/<film>` (`studio/mix.py`) builds four buses (voice, music, ambience, effects) and a master.

1. **Set each bus's level.** Voice parts at −20 dBFS. Music at `MUSIC_RMS` −30 dBFS per cue before the cue's own
   gain, about 2 dB under the recitation. Effects trimmed by `SFX_TRIM` −6 dB, ambience by `AMB_TRIM`.
   - **Music has one level per cue, not per shot.** A cue's gain is `gain` in `CUES`, or `cue_gain` in
     `production.json` (dB; the site's Sound page sets it, −24 to +12), and the only other movement is the automatic
     ride under spoken lines (step 3). To lower the music under one shot inside a cue (Tianmu: D07 sits under M8, which
     spans D01–D09 at +1.5 dB), change the whole cue; or split the cue in `CUES` at that shot (new takes and a new join
     to check; Tianmu split M7 this way, giving C09–C10 their own cue M7b [OWN-217]); or add a per-shot music gain to
     `studio/timeline.py` and `studio/mix.py` (not built).
2. **Put the voice in its room.** `VERB`: the recitation in a hall at −15 dB, the eunuch in a hall at −9, the friend
   and Li Bai's intro in a room at −11.
3. **Ride the beds under the voice** instead of ducking them hard:
   - per line: music −4 dB, ambience −5, effects −10 (`DUCK_MUSIC`, `DUCK_AMB`, `DUCK_SFX`);
   - timing: start 2 s before the line, go down over 2 s, come back over 4 s, and hold down through pauses of up to
     8 s (`RIDE_LEAD, RIDE_DOWN, RIDE_UP, RIDE_HOLD = 2.0, 2.0, 4.0, 8.0`);
   - a local voice margin: if the beds come within 7 dB of the voice, cut them, by at most 8 dB, smoothed over 3 s
     (`VOICE_MARGIN`, `MARGIN_MAX_CUT`, `MARGIN_SMOOTH`). No script reports the margin after the mix (`duck_stats.py`
     says so in its code), so it has no bar: open;
   - the ride is one setting for the whole film: there is no per-scene ride. A cue raised with `cue_gain` is ridden a
     little further down (`DUCK_MUSIC − 0.5 × gain`, `studio/mix.py`). To try other settings without editing the
     code, `duck_curves.py` reads `LEAD`, `DOWN`, `UP`, `HOLD`, `SMOOTH` and `DUCKM` from the environment.
   - **If the bars pass but the owner still hears pumping:** a dip under each line is by design (the ride; median
     about −7.4 dB in Tianmu). Ask for the times. `duck_stats.py` covers the whole film and has no span option: slice
     its arrays (one block per 10 ms, so `t × 100`) to read the ride there, and listen to the music stem alone over the
     same span. The causes seen so far: returns in pauses longer than the hold, a cue join (380 s) and a hole (652 s);
     see "What went wrong".
4. **Master to −16 LUFS integrated** with a limiter (`limiter()`, ceiling −1.5 dBFS). Record LUFS, LRA, peak and
   the stem levels in `mix/mix.json`.
5. **Mux the mix into every video you hand over**, the comparison clips included [O034].

### 6. Memory when mixing long buses

The container's memory limit is 13,674 MiB, and the `/dev/shm` RAM disk counts against it. MemAvailable does not show
this. The mix of a 692 s film needs 3 GB or more, and it was killed for memory (exit code 137) more than a dozen times:
four times in round 5's drafts, then mix9–mix11, mix13–mix14 and mix16–mix21. Other kills in the same rounds: the
WavLM speaker model, the mend encoder, grade matching, Whisper loading, the full test run and four `test_mix` tests.

1. Check headroom before a mix: `awk '/Shmem:/{print 13674 - $2/1024}' /proc/meminfo`.
2. Use the current code. `mix.py` frees its four buses before building the master (530cf1d) and mixes piecewise,
   summing the master in place with bit-identical output (6ee86cf). `score.py` writes by renaming, so a killed run
   leaves no half-written cue.
3. Free RAM without losing bytes: hard-link identical files (1,093 MiB freed in round 6, about 350 MB in round 7);
   FLAC-pack stems and score WAVs (`flacpack.py`; all 30 round-trip byte for byte); move old takes and old cuts to
   disk; delete a verified WAV only after logging its sha.
4. Run the tests file by file. `test_mix` passes on 25 s of audio when 125 s does not fit.

## Rules

1. **Name only the instruments you want.** Lyria has no negative prompt, and a list of excluded instruments brings
   them in. Evidence: round 2's EXCLUDE lists made things worse; M2_s1 came back with erhu and synth pads and M2_s2
   with piano and concert flute.
2. **Write cues as solos and duos.** The model's "ensemble" turned into a Western string section. Tianmu's passing
   prompts: M5 dizi + guzheng + bells; M6 guqin + tanggu (barrel drum) + gong; M7b gong, tanggu, bianzhong (bronze
   bell set) and guqin; M8 bianzhong + guqin + bianqing (stone chime set); M10 pipa + guqin + paiban (wooden clapper) +
   frame drum.
3. **Keep to the period's instruments. Tianmu decision** (from [O120], in `notes/bible.md`): "Tang instruments only:
   guqin, zheng, pipa, konghou harp, sheng, xiao, dizi, bili, paixiao, bianzhong, bianqing, paiban, jiegu and barrel
   drums, gongs. No erhu, yangqin or suona (later centuries), no modern Chinese orchestra, no strings section, piano,
   synth, choir or 'epic film score'." For another dynasty, write the same kind of list before the first cue.
4. **Gate instruments with a classifier, not a listening model.** Gemini called plucked music "erhu" and sheng
   "cello". Before the gate, it rejected 19 of 23 Lyria takes. AST, calibrated on real recordings, was right where the
   spectrogram could be checked.
5. **Never prime a listening model with what you fear.** Ask neutral questions first; ask about mood only after the
   gate.
6. **Match each cue to the scene's emotion, not the poem's surface.** M5's brief said "joyful… folk dance" for the
   climb up the mountain; the owner heard it as "突然欢快起来了" ("suddenly cheerful") [O119]. A turn in the story
   (the gate opening) gets its own cue, not the end of the storm cue [O119].
7. **Ride the music; don't duck it.** Hard ducking (about 13.7 dB median) made the music jump at every line [O120].
   The rides now dip a median 7.4 dB and return at most 4.7 dB/s, only between passages.
8. **Use recordings for anything the audience can name, at the right size.** Synthesised beds and the synthesised gate
   were heard as something else; so were recordings of the wrong size (a small gong and a singing bowl for temple
   bells, a small chime for a stone chime; 704be78). Keep synthesis only for sounds that are far, quiet and short (Tianmu's distant gibbon, the D06
   zither pluck).
9. **Re-time sound after every picture change.** Retakes, the mend (25/24 longer clips) and re-cuts all move events.
   The speaking lines move too; see [09 · Lip sync and on-screen speech](09-lipsync-and-dialogue.md).
10. **Measure before you fix.** Every listening claim gets a measurement first: AST for instruments and effects,
    Whisper for words, RMS for holes and cuts, the timeline for joins.
11. **When the owner says to focus elsewhere, park the sound list in writing** (ROUNDS.md "Still to do") and don't cut
    in half-checked sound changes [O164].

## Checks

| Element | Check | Go | Tianmu result |
|---|---|---|---|
| Recitation take | Whisper + toneless pinyin (`voicecheck.py`), with the film's special-readings list | 0 wrong, or a person's pick | 20 of 22 units 0 wrong; u17 1/14 (鸾 luán heard as 轮 lún, judged a Whisper bias); u18 2/12 |
| Tone of a key syllable | pyin pitch track on the syllable (now `eval_utils.tone_pitch`) | the contour fits the tone | 天台 (Mount Tiantai, read tiān tāi): 台 rises +2.8 semitones in the cut take, so it sounds like tái. New take `u04_r7note_0` holds it level; not cut in |
| Score take | AST over 10 s windows (thresholds above), then Gemini for mood and fit only | every forbidden class under its threshold | whole music stem: piano .153, choir .001, synth .006, bowed .155 (M4, accepted after a fine scan) |
| Effect | AST label against the intended class; onset against the picture event (now `eval_utils.onsets --sfx`) | the sound-effect bar (`case/13-automated-eval.md`, "Bars") | see "What went wrong" |
| Mix rides | `duck_curves.py` rebuilds the fader rides per 10 ms; `duck_stats.py` counts returns to full level and their speed | no return faster than about 5 dB/s; holds through pauses under 8 s | 45 → 15 returns, fastest 8.7 → 4.7 dB/s |
| Loudness | integrated LUFS, LRA, peak of the mix and of each stem | the loudness bar (`case/13-automated-eval.md`, "Bars") | −16.1 LUFS, LRA 9.8, peak −1.7 dBFS |
| Cue joins | the music stem's RMS across every join, and the cue fades in the timeline | the cue-join bar (`case/13-automated-eval.md`, "Bars") | 380 s fixed; 498 s intended; 652 s raised from −50 to −35 dB |
| Whole-mix listen | `mix_check.py`: Gemini hears 62 s pieces every 58 s, with the shots, captions, cues and effects described | hints only; measure each | most claims false (see below) |

**What the pinyin check misses.** It drops tones (pypinyin `Style.NORMAL`) and merges -in/-ing and -en/-eng, so a
wrong tone always passes. It also counts a homophone as right. Unit 18 is the case: the line is 忽魂悸以魄动，恍惊起而长嗟
("suddenly my soul trembles and my spirit stirs; I wake with a start and sigh long"). Whisper heard
"护魂记已破冻,黄金血而长浅". The check counts 护 hù as 忽 hū, so its 2 wrong syllables are 起 and 嗟. A listener said
忽 was "missing at 498.4 s", and the round 7 notes say 忽 is missing in the raw take `u18_t1`. Listen to every
line's first syllable yourself, or align the take with forced alignment, when a homophone could cover a gap.

**Mix listening claims in Tianmu, with the measurement that settled each:**

- "Cut word at 407.4 s": false. It was the check's own cut point, inside line 15a (407.5–412.5 s). `mix_check.py` now
  never ends a piece inside a line.
- "Synth / piano / choir / Western strings" in every minute: false (AST).
- "Music cut at 48 s": the ambience stops for the black card, on purpose.
- "Hole at 176 s": false (M3 and M4 overlap at −37 to −39 dB).
- "M9 cut mid-line at 574 s": false (a 3 s crossfade at 570.5–573.5 s ending where line 21a starts).
- "吴越 omitted": false (Whisper heard it, as 无悦). 倚石 read yǐ and 天姥 read mǔ were correct.
- Real: the pumping; the cue join at 380 s; the hole at 652 s; "gate boom missing" at 42.5 s; "clog knocks like
  walking" at 253.6 s.
- "Storm cut off at 380 s": true, and kept on purpose. The storm's ambience drops 13 dB at the flash cut to C09 while
  the music carries on.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Downloaded comparison clips were silent [O034] | The page played narration and score from separate files | Muxed into all 12 files | Every video carries its sound |
| Qwen read too fast (about 2.4 characters/s) and misread rare characters | TTS defaults | Rubberband tempo 0.86–0.95; homophone swaps in the TTS text | Readings correct; u17 鸾→轮 judged a Whisper bias |
| Gemini TTS unit 18 rushed and missing 忽 (3/12 wrong) | The delivery asked for "急促" (hurried) | Two more takes of each (about $0.06); u18_t1 picked (5.01 s, 2/12) | Still rate 3.31, slowed to the 0.86 floor; 忽 still in doubt |
| M5 "suddenly cheerful" [O119] | Brief said "joyful… folk dance", 96 bpm | Re-brief: slow ascent with wonder, 66 bpm; dizi + guzheng + bells on Lyria | M5_s2 picked; owner unverified |
| Music over the gate wrong [O119] | One war-drum cue ran over C09–C10 | M7 split; new M7b for the gate | Owner unverified |
| M10 "too modern", whole score not of the period [O120] | Prompts named erhu, yangqin and "epic orchestra"; ensembles came back as Western strings | Tang-only solo/duo prompts; AST gate | Whole stem under the gate except one bowed window in M4 (.155), kept after a fine scan |
| Lyria takes rejected again and again | EXCLUDE lists primed the excluded instruments | Plain keyword prompts naming only what is wanted | M8 passed on its 5th prompt; then solo/duo prompts |
| Lyria refused a prompt (HTTP 400) | "immortals descending from the clouds" tripped its copyright/recitation filter | Prompt rewritten | Take made |
| `score pick` crashed (KeyError 'score') | A hand-picked take had no ranking | `r.get(k)` (1f5a4b1) | Picks work for unranked takes |
| Music "忽大忽小" ("louder and softer by turns") [O120] | Ducking about 13.7 dB under each line | Ride-under (d88f550): median dip 7.9 dB, 90th percentile 16.0 → 10.3 | Better, but still pumped in pauses |
| Music swelled back in every pause | The ride bridged pauses only up to 4.5 s; pauses inside a passage run 4.5–8 s | Hold 8 s, return over 4 s, lead 2 s (704be78) | 45 → 15 returns, 8.7 → 4.7 dB/s; median ride −7.4 dB |
| Ambience "like a spaceship interior" | Synthesised beds (room_hall, room_warm, rumble_bed, air_celestial, room_cold) | FSD50K field recordings per scene; `wind_soft` for the court (P02–P04) | Not raised again |
| `wind_high` heard as a "siren" (round 6) | The bed's howl layer | Calm-scene wind drafted (round 7) | Parked; see below |
| Bells misheard (AST: the bronze bell as a doorbell, the temple bell as a tuning fork, the stone chime as a bicycle bell, later dropped); the gate as an explosion | Synthesised and small-bell sounds | Pitched-down funeral bell; heavy wooden door (704be78); stone chime dropped (`SFX_DROP` in `make_retake.py`) | Church bell .54–.78; gate Bang .09 / Door .06 |
| Effects off their events (7 shots) | Timed to the first clips, not the retakes | Re-sync by measured onsets (`SFX_SET`) | Onsets on the events, e.g. C10 boom 394.20 s |
| Cue join at 380 s heard as a chop | M7, the loudest cue, cut from full level in 1.5 s | 3 s crossfade: M7 out over 3 s, M7b in over 2.5 s | Join smooth |
| 3 s hole at about −50 dB at 658–660.5 s | M10 faded out under the poem card and lost its own close | M10 plays its composed close (tail 9.5 s, fade 3 s) over M11's opening | Deepest point −35 dB for about 1 s |
| Four clicks in the storm (345.0, 355.4, 358.7, 373.7 s) | Raindrops hitting the microphone in CC0 rain recordings (peak/RMS 59) | `_tame()` | Peak/RMS 15–16 |
| Recitation only 3.9 dB over the bed in the storm (prototype) | Music level and shallow ducking | Music −24 dBFS, deeper ducking, earlier ramps, C08's line at 3.0 s, then a 7 dB voice margin | Minimum 7.6 dB |
| P07's music cue 0.1 s too long for its take | P07 grew 0.17 s with its slower line | P08 shortened 9.0 → 8.8 s; every later shot one frame earlier | Cue fits |
| Mix killed for memory a dozen times | RAM disk plus mix buses over the 13,674 MiB limit | Free buses (530cf1d), piecewise mix (6ee86cf), dedup and FLAC-pack | mix22 ran |

## The round 7 sound list the owner parked

At 19:05–19:10 on 16 Dec, Claude drafted sound fixes from the round 6 listening. Minutes later (19:15) the owner wrote
"Let's focus on the visual aspects right now, and then the voiceover and score?" [O164]. The list went into
ROUNDS.md "Still to do": calm-scene wind, F01 river, E01 hold, 天台 tone, 忽 check. Why it was parked: Claude was
splitting effort between visual and sound fixes, and the owner wanted the visuals done first [OWN-257]. Status of each:

- **Calm-scene wind.** Swap the `wind_high` bed (heard as a siren) for `wind_soft` in calm shots. **Unclear whether
  it is in the cut.** ROUNDS.md says it waits, but the saved v20 `timeline.json` already has `wind_soft` over B09–B12
  and F02–F07, where `film.py` still says `wind_high`. Diff `timeline.json` between @18 and @19, or listen to v19 at
  258–300 s, to settle it.
- **F01 river.** Run the river bed on under F01. Same doubt: v20's `river` bed runs 535.2–580.2 s, into F01; the older
  timelines ended it at E07.
- **E01 hold.** Start E01's clip 25 frames in instead of 30. Superseded: E01 now opens on D09's own last frame with a
  straight cut.
- **天台 tone.** Take `u04_r7note_0` holds 台 level; the cut still uses `u04_t0`. Not cut in.
- **忽 check.** The cut still uses `u18_t1`. Twelve Gemini TTS re-voice takes for 天台 and 忽 (about $0.02) are saved
  in the review record (`rounds_5_7/revoice/`) and not cut in.

When the owner returns to sound, start from this list.

## Cost and time

| Item | Cost | Time |
|---|---|---|
| Qwen3-TTS (local) | $0 | 25–60 s per take |
| Gemini 3.8 Flash TTS | $0.50 per M tokens in, $9 per M out until 31 Dec 2026; $1 / $18 from 1 Jan 2027. 6 test takes $0.013; unit 18 retakes about $0.06; 12 re-voice takes about $0.02 | 44 takes in about 3 min |
| Whisper voice check (local) | $0 | a few minutes per pass |
| ACE-Step 1.5 XL turbo (local) | $0 | 1.5–1.8 s per s of music; 11 cues about 24 min; 12–13 GB RAM |
| Lyria 3 Pro preview / Lyria 3.5 | $0.08 a song each | 2 × 11 cues in about 12 min |
| Lyria in the retake (journal) | 82 requests, $6.40 | over three score rounds |
| Lyria 3 clip | $0.04, but 30 s only | could not score this film: every cue is longer |
| AST gate, CLAP, field recordings | $0 (local; CC0) | minutes |
| One mix | $0 | about 1 min (prototype); six mixes about 3 min |

## Unclear points

- Whether the calm-scene wind and F01 river drafts are in the v19 cut (see the parked list). A diff of `timeline.json`
  between `@18` and `@19` would settle it.
- Whether 忽 is missing in `u18_t1` or read as 护. Forced alignment or a careful listen at about 498 s in v19 would
  settle it.
- Why the retake kept v14's Gemini TTS voice rather than v13's Qwen voice. The record says only that v14 was the cut
  the owner reviewed; it does not record a choice between voices.
- Whether the owner heard the mix A/B (`own/review_gpt/ab/mix_old_126-178s.mp4` vs `mix_new_126-178s.mp4`). No
  verdict is recorded.

## Pointers

- **Code (the cinema repo):**
  - `studio/voice.py` (TTS takes);
  - `studio/voicecheck.py` (Whisper check, tempo, level, parts);
  - `studio/score.py` (cues, takes, CLAP rank, `score pick`);
  - `studio/samples.py` (recordings, beds, effects);
  - `studio/foley.py` (synthesised fallbacks);
  - `studio/timeline.py`;
  - `studio/mix.py` (constants at the top);
  - `films/tianmu/film.py` (`DELIVERY`, `CUES`, per-shot `amb` and `sfx`).
- **Commits:** d88f550 (ride-under), 704be78 (bell, door, ride holds; 355 tests), 1f5a4b1 (`score pick` on unranked
  takes), 530cf1d (mix frees its buses), 6ee86cf (piecewise mix, atomic score).
- **Scripts (not in the repo):** `ast_tag.py`, `ast_events.py`, `sfx_try.py`, `duck_curves.py`, `duck_stats.py`,
  `mix_check.py`, `music_check.py`, `take_ears.py`, `cue_ears.py`, `stem_check.py`, `tone_check.py`, `flacpack.py`,
  `briefs.py`. Where each is saved and how to run it: [14](../reference/14-pipeline-architecture.md), "Helper scripts".
- **Store:**
  - `store://experiments/tianmu_full_gpt-image-2.6@20/voice/voice.json`
  - `store://experiments/tianmu_full_gpt-image-2.6@20/score/choices.json` and `score/score.json`
  - `store://experiments/tianmu_full_gpt-image-2.6@20/mix/mix.json`
  - `store://experiments/tianmu_full_gpt-image-2.6@20/timeline.json`
  - `store://experiments/tianmu_full_gpt-image-2.6@20/production.json`
  - `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`, `notes/decisions.md`, `notes/bible.md`
    (Music section)
  - `store://experiments/tianmu_full_gpt-image-2.6@20/notes/film_patch/make_retake.py` (`SFX_SET`, `SFX_DROP`) and
    `fixes.json` (per-shot `amb`)
  - `store://experiments/tianmu_retake_review@5/clip_round/sfx_trials/`
  - `store://experiments/tianmu_retake_review@5/rounds_5_7/revoice/`
  - `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/logs/`
  - The first full films' Gemini voice and Lyria takes: `store://experiments/tianmu_full_sound_gemini-tts_lyria@1`
- **Issues:** OWN-009, OWN-012, OWN-037, OWN-047, OWN-053, OWN-212, OWN-217, OWN-226, OWN-230, OWN-231, OWN-257.
- **Related:** [09 · Lip sync and on-screen speech](09-lipsync-and-dialogue.md) for spoken lines on camera;
  [12 · The review loop](12-review-loop.md) for how owner notes become rounds.
