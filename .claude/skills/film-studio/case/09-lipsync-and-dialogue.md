# 09 · Lip sync and on-screen speech

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** a shot shows someone saying a line on camera, or when you write the shot list and have to decide
> which lines are seen spoken and which are only heard over the picture.
>
> **Contents:** Inputs and outputs · The owner's notes on lip sync · How Tianmu got here: five stages · Method for a
> new film · Which approach for which shot · Timing dialogue to the cut · Rules · Checks (the lip-sync bar) · What
> went wrong in Tianmu, and the fix · Cost and time · Unclear points · Pointers

**In short**

- Decide early, shot by shot, whether a mouth has to be seen speaking. In a poem film nearly every line is narration
  over the picture. If a shot does not need a visible speaking mouth, restage it as voice-over (Tianmu F05).
- For a visible speaking mouth, have one video model make the mouth and the voice in the same pass. Gemini Omni 1.2
  Flash ("Omni") gave the best mouths by measure and by eye. Put the exact words, the phrase timings and a voice
  description in the prompt, plus "No subtitles, no captions and no on-screen text of any kind".
- A speaker heard only in that shot keeps Omni's own voice (Tianmu P07). A speaker whose voice is heard elsewhere,
  such as the narrator, gets Omni's reading converted to their voice with speech-to-speech
  (`fal-ai/chatterbox/speech-to-speech`). This keeps Omni's timing to within 20 ms (Tianmu P08).
- Score every speaking take with `lipscore.py` (mouth opening against loudness) and watch it at full size. Never let
  Gemini watching with sound judge lip sync.
- Anything that changes a clip's length moves the line off the mouth. The mend lengthens a clip by 25/24, so re-time
  the line (`mendline.py`), then score it again on the cut.

## Inputs and outputs

| Takes | Produces |
|---|---|
| The shot's key frame (`stills/<shot>.png`) and the character's reference sheet | The speaking clip, `clips/<shot>.mp4`, imported over the studio's handoff with a receipt that names the voice line it matches (`synced_audio_hashes`) |
| The line: text, speaker and planned onset (`say`, `vo`, `vo_at` in `film.py`), and the recorded line if one exists (`voice/parts/<line>.wav`) | The line as heard: `voice/parts/<line>.wav` and its entry under `lines` in `voice/voice.json` (Tianmu: `friend` 8.06 s, `libai_intro` 2.67 s) |
| Samples of the voice the speaker must match (Tianmu: narration parts 1a, 1b, 2a, 2b) | The line's place in `timeline.json` (`vo_at`) and the shot's new length |
| The cut's timing: `timeline.json`, `clips/mended.json` | A mouth-score log for the clip alone and for the cut, and the replaced line kept in `voice/parts/old/` |

## The owner's notes on lip sync

| Id | Owner's words (verbatim) | What it led to |
|---|---|---|
| [O058] | "The face-acting step needs a rough face position in each model's P08 and F05 frames. --> Why do we need this step? I thought we just call the Gemini Omni 2.5 Flash model to generate animations / videos?" | Explained: Omni cannot be given a recording, so the studio refuses it for on-camera speech [OWN-035]. (The owner wrote "2.5"; the model was Omni 1.2 Flash.) |
| [O059] | "Three of the 62 shots (P07, P08, F05) have a character speaking on camera, so Omni won't take them: it can't be given the recorded line, and the studio refuses those shots. --> Do you mind clarifying? In what circumstances can Omni NOT be used/" | Explained: any shot where a person on screen speaks a recorded line. |
| [O119] #5 | "敬酒的scene是frozen的。" | P07 (a still with a camera move) was restaged over the friend's shoulder and animated [OWN-205]. |
| [O119] #6 | "李白说话的这个scene, the whole scene is awkward. It seems that we can't model lip sync to a high quality. 但是仙境D09那个scene李白的lip sync就很好，能看出来他在朗诵将进酒。所以理论上我们是可以做好lip sync的。" | P08 moved to Seedance 2.5 reference-to-video plus LatentSync, and later to Omni [OWN-206]. D09 looked right because Omni made its own mouth movement on a laughing-toast prompt. |
| [O120] | "F05这个排垮了，又是lip sync的问题。可以考虑换个场景吧。李白张开手臂销魂的表情空中闻天鸡那里已经用过一次了，又来吗？不要这么drama好不好。feel free to反驳我，maybe李白就是这么销魂。。。" | F05 restaged as a calm voice-over close-up: lips closed, arms down, one breath and one blink (`say=None`) [OWN-227]. |
| [O167] | "Visual flaw: The lipsync is still far from realistic" | The round 7 comparison [OWN-258]. |
| [O168] | "How did we currently handle lip sync? Here's the research I did - we should be able to do way better than current:" | The owner's research pictures p66–p68 (below). |
| [O169] | "It seems that OmniHuman from ElevenLabs is worth a try. We can have 3 versions: Gemini Omni 1.2 Flash, Seedance 2.5, OmniHuman." | Four versions compared for about $8.5. |
| [O189] | "这个友人看着有点像外国人 有点出戏" | The friend's face was retouched in P07's key frame, so P07's lip take was made again from the new frame. |
| [O200] | "What have we done to fix lipsync issues?" | Answered with the comparison, the choice of Omni and the numbers below. |
| [O201] | "Our actor reads about 30% slower than Omni did --> Why don't we just use Omni to narrate, and then feed the sound into Omni again to get lipsync, then that will take care of the pace out of sync issue?" | Omni takes no sound input, so a second pass is impossible. The same aim was reached in one step: Omni's own P08 reading was converted to Li Bai's narration voice. |

<!-- media: id=09-o119-p08 kind=owner-picture file=p31_d8bf6d904107.webp caption="O119 #6: P08 in the first GPT film, a still with a LivePortrait face (+2.60 s)" -->
*Media:* [the owner's picture p31](../media/owner/p31_d8bf6d904107.webp) — O119 #6: P08 in the first GPT film, a still with a LivePortrait face (+2.60 s) <!-- media-links -->
<!-- media: id=09-o120-f05 kind=owner-picture file=p49_2d8d13447f3f.webp caption="O120: F05's open-armed laugh with lip sync, later restaged as voice-over" -->
*Media:* [the owner's picture p49](../media/owner/p49_2d8d13447f3f.webp) — O120: F05's open-armed laugh with lip sync, later restaged as voice-over <!-- media-links -->
<!-- media: id=09-o168-research-1 kind=owner-picture file=p66_e4db090f9f3c.png caption="O168: the owner's lip-sync research, 1 of 3" -->
*Media:* [the owner's picture p66](../media/owner/p66_e4db090f9f3c.png) — O168: the owner's lip-sync research, 1 of 3 <!-- media-links -->
<!-- media: id=09-o168-research-2 kind=owner-picture file=p67_8927c06c390c.png caption="O168: the owner's lip-sync research, 2 of 3" -->
*Media:* [the owner's picture p67](../media/owner/p67_8927c06c390c.png) — O168: the owner's lip-sync research, 2 of 3 <!-- media-links -->
<!-- media: id=09-o168-research-3 kind=owner-picture file=p68_2d87346396c1.png caption="O168: the owner's lip-sync research, 3 of 3" -->
*Media:* [the owner's picture p68](../media/owner/p68_2d87346396c1.png) — O168: the owner's lip-sync research, 3 of 3 <!-- media-links -->

The owner's research (p66–p68) compared Omni (about $0.07/s) with Seedance (better for custom audio, about
$0.23–0.47/s). It also listed Kling 4.0 (about $0.157/s), Wan 3.0, MiniMax H3, OmniHuman 1.5 (about $0.12/s),
InfiniteTalk, Sync-3 / Lipsync-2-Pro and LatentSync 1.6, with a selection matrix.

## How Tianmu got here: five stages

### 1. Prototype (12 Dec): LivePortrait face acting on a still

- `studio/face.py` and `studio/lpnets.py` run LivePortrait's networks (MIT licence; weights only fetched) on CPU at
  about 2 s per frame in bf16.
- The face is found from a rough `at=(x, y, size)` per shot with LivePortrait's 203-point `landmark.onnx` and a
  multi-start fit. InsightFace was avoided for its non-commercial licence.
- Lips follow the line's loudness envelope: band-pass 120–3800 Hz, 30 ms RMS at 4× the frame rate. Blinks come every
  2.6–5.2 s, with a sum-of-sines head sway and a speech nod.
- Detail is restored in the key frame's own pixels, so an unmoved frame equals the key frame exactly (max abs diff 0).
- Five shots were acted: P03, P08 (`speak=True`), D03, D09 and F05 (`speak=True, lips=(0.10, 0.42)`). That took
  2,504 s (about 42 min) of CPU for 1,154 frames.
- The limit, reported then and never fixed on this route: the lips move with loudness syllable by syllable, not with
  real mouth shapes.
- The owner's only notes in this phase were about not changing the key frames: "The photorealism of the scene frames
  look perfect, are you going to change them?" [O003] and "Or you're only changing the animation part?" [O004].

<!-- media: id=09-proto-acting kind=clip shot=P08 before="prototype films/tianmu@1" after="prototype films/tianmu@2" caption="Prototype: picture morph (v1) against LivePortrait acting driven by the line's loudness (v2)" -->
*Media:* [clip](../media/gen/09-proto-acting.mp4) · [still](../media/gen/09-proto-acting.jpg) — Prototype: picture morph (v1) against LivePortrait acting driven by the line's loudness (v2) <!-- media-links -->

### 2. First full films (14 Dec, film v13/v14): local rendering for P07, P08 and F05

- Omni animated 59 of 62 shots. The studio refused it for P07, P08 and F05, where someone speaks a recorded line,
  because Omni "can't be given the recording to match the lips to".
- P08 and F05 got LivePortrait faces plus the 2.5D camera move. P07, a wide shot, got only the camera move.
- Each image model's frames needed their own face positions (GPT P08 `at=(0.542, 0.435, 0.224)`). F05's head tilt was
  limited (`to=0.5`) because the hair bun smeared.
- Lip motion is matched to each voice, so 2 image models × 2 voices meant four renders: about 3 h of wall time
  (10:29–13:28), including one kill at the 2-hour background limit.
- Result: the owner called P07 frozen [O119] #5, P08 awkward [O119] #6 and F05 broken [O120].

### 3. Clip rounds (16 Dec, round 5 cut, film v17; also in v18): Seedance reference plus LatentSync

1. P07 was restaged over the friend's shoulder, with Li Bai seen from behind. F05 became voice-over. P04's eunuch is
   seen from behind, so it needs no lip sync.
2. P07 and P08 were made on `fal:seedance-2.5-reference` with the timed line as `@Audio1` (offsets: P07 1.583 s,
   P08 2.208 s). The mouth followed the model's own regenerated audio and landed 1–2 s late.
3. LatentSync (`fal-ai/latentsync`, which accepts data URIs) redrew the mouth. `fal-ai/sync-lipsync/v2/pro` refused
   data URIs (HTTP 422), and uploading to fal storage was refused (401: no key is injected for that host).
4. LatentSync returns 25 fps with the same frame count, so the result was retimed by timestamp with `-vf fps=24`.
5. In P08, LatentSync opened the mouth during the silence in frames 0–2. Those frames were put back from the original
   take.
6. The clips were imported with receipts by `import_synced.py` (`synced_audio_hashes`; processing steps `lip_sync` and
   `retime`).

Mouth score: 0.213 (P07) and 0.21 (P08). Reviewer g1 also found that P07's friend kept mouthing for about 1 s after
his line (frames 1628–1650). The owner: "Visual flaw: The lipsync is still far from realistic" [O167].

### 4. Round 7 comparison (16 Dec 19:28–19:35, about $8.5)

Four versions, each with its own audio, scored by `lipscore.py`. The first figure is the correlation at the best lag;
the second is the mouth's movement in silence relative to its movement in speech (lower is better).

| Version | P07 | P08 |
|---|---|---|
| Current: Seedance reference + LatentSync | 0.213 / 1.18 | 0.21 / 0.45 |
| Seedance as made (before LatentSync) | −0.08 | 0.272 at lag −6 |
| Seedance + sync-3 (`fal-ai/sync-lipsync/v3`) | 0.086 / 1.00 | 0.21 / 0.97 |
| OmniHuman 1.5 (`fal-ai/bytedance/omnihuman/v1.5`; key frame + our line; a box mask on the friend in P07) | 0.114 / 0.855 | −0.056 / 0.15 |
| **Omni (speaks the line itself, in its own voice)** | **0.273 / 0.31** (take b) | **0.413 / 0.014** |

- By eye: Omni P07 take a burned Chinese subtitles into the picture. Take b was clean after the prompt added "No
  subtitles, no captions and no on-screen text of any kind".
- By eye: OmniHuman P08 had a pink blur entering at the left from 6 s, and he never lifted his eyes.
- Gemini heard every word of Omni's speech, in a natural voice.
- sync and OmniHuman refused audio sent as a data URI (HTTP 422). Files were hosted through fal's ffmpeg-api.
- Prices found on fal: sync-3 $8/min, lipsync-2-pro $5/min, lipsync-2 $3/min, veed $0.07/s, LatentSync $0.20 per
  video, OmniHuman 1.5 $0.16/s.

<!-- media: id=09-lipcmp kind=clip-seq shot=P08 before="store://experiments/tianmu_retake_review@3/rounds_5_7/lipcmp/sync3_P08.mp4" after="store://experiments/tianmu_retake_review@3/rounds_5_7/lipcmp/omni_P08.mp4" labels="sync-3|Omni, comparison take (not the one used)" caption="Round 7 lip-sync comparison on P08: sync-3, then Omni's comparison take (the route chosen; the film uses a later Omni take, r7b). The review record also holds the Seedance + LatentSync and OmniHuman 1.5 takes." -->
*Media:* [clip](../media/gen/09-lipcmp.mp4) · [still](../media/gen/09-lipcmp.jpg) — Round 7 lip-sync comparison on P08: sync-3, then Omni's comparison take (the route chosen; the film uses a later Omni take, r7b). The review record also holds the Seedance + LatentSync and OmniHuman 1.5 takes. <!-- media-links -->

### 5. Round 7 result (film v19): Omni's mouth, with the right voice

**Omni gave the best mouth, by measure and by eye.** Its catch: it takes only a picture and text, never a recording.
So it speaks the line in its own voice at its own pace, and our recording was 30–50% slower than any Omni take
(`decisions.md`).

1. **New Omni takes paced like our lines** (`lipomni.py`, takes r7a and r7b of each shot; 4 × about $0.76 = $3.06).
   The prompt gives each phrase a start time and length, measured on our recordings. For P07: "at about 1.6 seconds
   "太白兄，" (about one second); a pause; at about 3.5 seconds "此去吴越，" …". For P08: "诸君，" at about 2.2 s and
   "且听我一梦。" at about 3.4 s. Every speaking prompt ends with: "His lips, jaw and cheeks form every syllable
   naturally, with real teeth and tongue and small breaths between phrases; the lips close fully for the m and b
   sounds. A single continuous take with no cuts. Camera: static. Sound: only his voice, crickets and the quiet
   pavilion; no music. No subtitles, no captions and no on-screen text of any kind." The P07 prompt adds: "Only he
   speaks. Behind him the white-bearded elder and the stout man in crimson listen, silent with mouths closed". P08
   take b's phrases landed within about 60 ms of our recording. The whole P08 prompt as sent (`lipomni.py`): "Live-action,
   cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic lens, film grain. Close-up of Li
   Bai, about forty-four, holding the small celadon bowl in the lantern-lit pavilion. For the first two seconds he
   looks down into the wine, where the moon's reflection trembles; then he lifts his eyes to his friends just left of
   the camera and speaks quietly and slowly in Mandarin Chinese, in a deep, calm, slightly hoarse male voice: at
   about 2.2 seconds "诸君，" (unhurried, about half a second), a short breath, then at about 3.4 seconds, slowly and
   warmly, "且听我一梦。" taking about one and a half seconds, drawing out the last word, with a small rueful
   half-smile. Then he is silent, mouth calmly closed. He keeps exactly the face, futou, long thin goatee and drooping
   moustache of the picture in every frame." followed by the ending quoted above.
2. **P07, the friend (Tianmu decision): Omni's own voice.** The friend is heard only in P07, so his voice needs no
   continuity with anything else. Take P07r7b's own audio became the friend's line, cleaned and set to the old line's
   loudness: one take, mouth and voice made together. P07 was made from its new key frame after [O189].
3. **P08, Li Bai: first try, our line fitted to Omni's mouth** (`lipfit.py`). Phrase segmentation, then MFCC DTW, then
   ffmpeg's rubberband time-stretch (tempo 1.07–1.25, lead 0.05 s). Timing landed within 30–50 ms per syllable (诸君
   at 3.1 s, 梦 at 6.4 s), but the mouth score was only 0.146–0.148, the line sounded rushed, and Gemini heard
   "主君". `pip install pytsmod` was denied, so ffmpeg's built-in rubberband filter was used.
4. **P08, after [O201]: Omni's reading converted to Li Bai's voice.** Li Bai's voice is the narration voice in all 48
   lines, so P08 has to sound like him. `fal-ai/chatterbox/speech-to-speech` took Omni's own P08 audio as the source
   and narration parts 1a, 1b, 2a and 2b as the target voice. Checks:
   - phrase timing equals Omni's within 20 ms;
   - the transcript is 诸君，且听我一梦;
   - timbre distance to the narration 38.7, against 36–40 for the actor's own readings and 64 for Omni's voice;
     F0 114.6 Hz;
   - mouth score 0.243, the same as with Omni's own voice (0.235); both at the search window's edge, and far below the
     comparison's 0.413, which was another take (see "What the mouth score measures");
   - cost about $0.001 ($0.015/min).
   The WavLM speaker check was killed for lack of memory, so these lighter pitch and timbre measures were used. The
   rubberband-fitted line is kept as `voice/parts/old/libai_intro.r7fit.wav`.
5. **Import.** Both Omni takes went in over the studio's handoff with receipts naming the matched voice lines (P07
   `56f8f2d4…` → `3c89a8ef…`; P08 `d6a232c9…` → `07057247…` → `c8d467cc…`). The fal budget in `production.json` was
   raised from 250 to 400 when the P07 handoff was refused at the cap. LatentSync is no longer used.
6. **Mend, then re-time** (see "The mend's 25/24 moves the line" below).

| Shot | Round 6 | Clip alone, round 7 | On the cut, round 7 | Line onset in shot |
|---|---|---|---|---|
| P07 | 0.213 | 0.465 at lag −3 | 0.463 at −3 (dry line), 0.474 (voice stem) | 1.694 s |
| P08 | 0.21 | 0.236 at −8 | 0.239 at −8 | 2.396 s |

P07 is fixed. P08 is partly fixed: the 22:58 report said "P08 improved only a little and is still the weaker shot."
[OWN-206]. Its −8 is its native lag, the same as with Omni's own voice, and its 2.5 s line is too short for the number
to rank takes (`ROUNDS.md`). After
round 7 the owner raised no further lip-sync note, and wrote "The overall quality of the film looks pretty good now."
[O208].

<!-- media: id=09-p07 kind=clip shot=P07 before="film v17" after="film v19" caption="P07: Seedance reference + LatentSync (0.21) against Omni's own take and voice (0.465)" -->
*Media:* [clip](../media/gen/09-p07.mp4) · [still](../media/gen/09-p07.jpg) — P07: Seedance reference + LatentSync (0.21) against Omni's own take and voice (0.465) <!-- media-links -->
<!-- media: id=09-p08-v14 kind=clip shot=P08 before="film v14" after="film v17" caption="P08: LivePortrait on a still against Seedance reference + LatentSync" -->
*Media:* [clip](../media/gen/09-p08-v14.mp4) · [still](../media/gen/09-p08-v14.jpg) — P08: LivePortrait on a still against Seedance reference + LatentSync <!-- media-links -->
<!-- media: id=09-p08-v19 kind=clip shot=P08 before="film v17" after="film v19" caption="P08: Seedance + LatentSync against Omni's mouth with its reading converted to Li Bai's voice" -->
*Media:* [clip](../media/gen/09-p08-v19.mp4) · [still](../media/gen/09-p08-v19.jpg) — P08: Seedance + LatentSync against Omni's mouth with its reading converted to Li Bai's voice <!-- media-links -->

## Method for a new film

**As studio commands (round 13, 18 Dec; built and tested offline, not yet used on a film).** The steps below are
what Tianmu did by hand. `studio/lipsync.py` makes them one stage of the studio:

| Steps | Now |
|---|---|
| 4 (phrase timings into the Omni prompt) | `lipsync=dict(voice="own"\|"convert", phrases=…, target=…, voice_desc=…)` on the shot (in film.py or with `studio.fixes`). `python -m studio.lipsync phrases films/<slug> SHOT --write …` measures the phrases on the recorded line and keeps them. The plan then lets the shot take Omni without reference audio and asks it to say the line at those times |
| 5 (two takes) | `production.json` `takes` for the shot's clip request; `python -m studio.produce run` (the take is held for review like any speaking clip) |
| 6 (choose the voice) | `python -m studio.lipsync line films/<slug> SHOT --voice own\|convert …`: cuts the line from the accepted take, cleans it, holds the gaps 30 dB down, levels it ("own") or converts it to the target voice ("convert", booked in the ledger), writes `voice/parts/<line>.wav` (the old one kept) and `voice/lipsync.json` |
| 7, 11 (score) | `python -m studio.lipsync score films/<slug> SHOT` (`eval_utils.lipscore` and `lipcurve`; the take's own native lag) |
| 8 (import with a receipt) | not needed: the take is the plan's own request, booked on Omni |
| 9 (mend, then re-time) | `line` sets the shot's `vo_at` (in fixes.json) for the head, `clip_in` and the mend's 25/24; after a later mend, `python -m studio.lipsync remend films/<slug>` |

Steps 1–3 and 10 stay yours. `python -m studio.lipsync --help` lists every option.

1. **Mark the speaking shots when you write the shot list.** For each line, say whether a mouth is seen speaking it.
   Keep it to the few shots where the story needs it. Restage the rest as voice-over: lips closed, a breath, a blink.
2. **Stage a speaking shot so the mouth can be read.** Use a close or medium shot with the face toward the camera and
   only one speaker. Put everyone else's mouth closed in the prompt. A speaker who is not the lead still needs an
   identity check: against their own reference, and the lookalike check against the lead's sheet
   (`case/05-characters-and-identity.md`, "Round 7: the friend looked foreign").
3. **Make the narration first** ([10 · Voice, music and sound](10-voice-music-sound.md)). The narrator's lines give the
   speaking lines their pace and give the voice converter its target samples.
4. **Measure the phrase timings of the line you want** (from a TTS take or the narrator's reading; `lipfit.py`'s
   `phrases()` finds them: the speech-band loudness over 6% of its peak, gaps under 0.25 s joined, bits under
   0.08 s dropped). Write them into the
   Omni prompt as start times and lengths. Ask for a clip at least `vo_at` + the line + 1.5 s long: the shortest
   shot the timeline will cut (see "Timing dialogue to the cut").
5. **Make two Omni takes per speaking shot.** Use the prompt ending quoted in stage 5 above.
6. **Choose the voice.**
   - A one-off speaker: keep Omni's audio as the line. Clean it and match the old line's loudness. Tianmu's recipe
     (`lipparts.py`): cut the line from the clip at its place in the shot (P07: 1.583 s); ffmpeg
     `highpass=f=70,afftdn=nr=10:nf=-45`; hold the crickets and fire between phrases 30 dB down (the mix lays the
     shot's own ambience); match the speech RMS over the phrase spans to the old line's.
   - A speaker heard in several shots (untested): don't keep Omni's voice, which changes from take to take. Give the
     speaker a TTS voice first (`PRODUCTION["voices"]`) and convert every Omni take to it, as below.
   - A speaker heard elsewhere: convert Omni's audio to that voice with speech-to-speech. Give it about 15 s of the
     speaker's own voice as the target (Tianmu: narration parts 1a, 1b, 2a and 2b, 15.6 s in one file). Keep the
     converted line only if its phrase timing is within about 20 ms of Omni's, its transcript is right, and its timbre
     distance lies inside the range of the speaker's own lines. A speaker with only one short earlier line (untested):
     if the voice is a TTS voice, make two or three more sentences in the same voice and delivery, for the target and
     for the range.
7. **Score and watch each take** (see Checks) and pick one. If neither take passes:
   - Check the lag first. A lag away from the take's native lag is a placement fault: re-lay or re-time the line.
   - On a line too short for the number to rank takes, the eye decides.
   - Otherwise make one more pair of takes with the fault named in the prompt (about $1.5). Untested: Tianmu never
     made a third pair.
   - If that fails too, choose, and say why in the round report: ship the better take as the weaker shot, or restage
     the shot as voice-over (F05 passed that way and never came back [OWN-227]). Tianmu: P08 stayed under the bar,
     was accepted by eye as the best available, and was called "still the weaker shot" in the round report; the
     owner raised no further lip-sync note [O208].
8. **Import the take over the studio's handoff with a receipt** naming the voice line it matches
   (`synced_audio_hashes`). The recipe, where its attempt id comes from, and the known booking gap are in
   [14 · The pipeline as code](../reference/14-pipeline-architecture.md) (importing a take made outside the plan). The studio holds
   every speaking clip in `review` until a person has looked at it against the line.
9. **Mend, then re-time the line** to the mended clip (`mendline.py`), and lay it at its new onset. The re-timed line
   is a new voice part, so import the take again against it (a new receipt; no generation, no spend) and mend it
   again: that is why Tianmu's P07 has two imports and P08 three (14, "Importing a take made outside the plan").
10. **Rebuild the timeline and check the knock-on effects:** the shot's new length, the music cue it sits under, every
    later shot (see below).
11. **Score the line again on the cut**, with the dry line and with the voice stem. Save the curves and logs.

## Which approach for which shot

| Shot type | Do this | Tianmu evidence |
|---|---|---|
| Narration over landscape or action | No lip sync. Any clip model. Keep faces from speaking ("mouth calmly closed"). | 59 of 62 shots |
| A person on screen, but the line need not be seen spoken | Restage as voice-over (lips closed, a breath, a blink) | F05 after [O120] |
| The speaker is seen from behind or over the shoulder, face hidden | No lip sync; just place the line | P04's eunuch |
| A wide shot where a mouth is too small to read | Still animate it with a video model. A still with a camera move reads as frozen. | P07 in film v14 [O119] #5 |
| Close or medium shot, one-off speaker | Omni speaks the line; keep its voice | P07 (0.213 → 0.465) |
| Close or medium shot, speaker whose voice recurs (the narrator) | Omni speaks the line; convert its audio to the speaker's voice with speech-to-speech | P08 (0.21 → 0.236; the weaker shot) |
| A fixed recording must be used unchanged | No tested route did well. Re-timing the recording onto Omni's mouth (`lipfit.py`) gave 0.146–0.148, rushed. Seedance reference + LatentSync gave 0.21. OmniHuman 1.5 and sync-3 scored lower. Untested: Kling 4.0, MiniMax H3, InfiniteTalk, Wan 3.0 (the owner's list). Avoid this case where you can. | P07/P08, clip rounds and round 7 |
| Several people in frame, one speaks | Omni: name the speaker, and write "Only he speaks" and "silent with mouths closed" for the others. OmniHuman takes a `mask_url` box over the speaker: a grayscale PNG the size of the key frame, black, with a white (255) rectangle over the speaker (P07: 1344×756, x 42–553, y 14–756), sent as a data URI (`lipcmp.py`). | P07 |

## Timing dialogue to the cut

- **The timeline is cut to the measured voice.** A shot lasts at least `vo_at` + the line's length + 1.5 s
  (`VO_TAIL` in `studio/timeline.py`). Subtitles start 0.12 s before the line and end 1.1 s after it (`SUB_LEAD`,
  `SUB_TAIL`).
- **A speaking clip has its own line onset inside the shot** (`vo_at`). Give the model that onset: Seedance got
  `@Audio1` at P07 1.583 s and P08 2.208 s; Omni got phrase start times in the prompt.
- **After the take is in, lay the line by measurement, not by plan:** its lag must match the take's native lag (see
  Checks). In Tianmu the onsets then moved once more, for the mend (P07 1.583 → 1.625 s, P08 2.2083 → 2.2917 s).
- **The line has to stop when the mouth stops.** In the Seedance + LatentSync P07 the friend kept mouthing for about
  1 s after his line (reviewer g1).
- **A longer line lengthens the shot, and everything after it moves.** P07 grew 0.17 s with its slower line, which
  made the prologue cue M1 0.1 s too long for its take. P08 gave the time back (9.0 → 8.8 s, a shorter fade to
  black). Every shot after P08 moved one frame earlier, with its music.
- **Speaking clips carry other sounds timed to the picture.** P07's cup clink moved to 1.37 s after the mend.

### The mend's 25/24 moves the line

- Omni and Seedance often make their clips at 25 fps and hand them over at 24 by dropping one frame in 25 (`judder.py`
  found the drop in 14 clips in round 5, not in every clip). `studio/mend.py`
  puts a flow-interpolated frame back at each gap. The clip gets one frame longer for each second, and its motion about
  4% slower. [07 · Clips and motion](07-clips-and-motion.md) covers the mend itself.
- A line laid with the provider's timing therefore leads the mouth more and more. Measured on the mended clips with the
  lines unchanged, P07 moved from its native lag (−3 frames) to +3, and P08 from −7 to −4. P07's line was about 6
  frames ahead by its middle.
- Check against Omni's own voice, which is in sync by construction. Slowed by exactly 25/24, it lands back on the
  native lag in both shots (P07 −3, P08 −8).
- So `mendline.py` stretches the line by 25/24 (ffmpeg rubberband, pitch and formants kept) and lays it at 25/24 of
  its old onset. A moment t seconds into the provider's clip is shown at 25t/24 in the mended clip.

  | Line | vo_at before → after | Length before → after |
  |---|---|---|
  | friend (P07) | 1.583 → 1.625 s | 7.717 → 8.063 s |
  | libai_intro (P08) | 2.2083 → 2.2917 s | 2.552 → 2.667 s |

- Result on the mended clips: P07 0.465 at the native lag (0.38 unmended; 0.354 mended with the old line); P08 0.236.
- P07 and P08 were imported again against the new parts (no new generation, no spend) and mended again (same gaps).
  The old parts are `voice/parts/old/*.r7premend.wav`.
- The same rule holds for any retime: LatentSync's 25 fps output, an fps change, or a new `clip_in`.

## Rules

1. **Get the mouth and the voice from one generation pass.** Why: in the comparison, the routes that drove a mouth
   from our recording (Seedance reference, LatentSync, sync-3, OmniHuman) scored −0.08 to 0.27, mostly 0.21 or less.
   Omni speaking its own line scored 0.27 (P07) and 0.41 (P08), and P07 reached 0.465 in the film. The owner saw this before any measure existed: D09's
   Omni mouth "能看出来他在朗诵将进酒" [O119] #6.
2. **Change the voice, not the mouth.** When the voice must match the narrator, convert the model's reading with
   speech-to-speech instead of fitting your recording to its mouth. Why: on P08 the fitted line scored 0.146–0.148,
   sounded rushed and was heard as "主君"; the converted line scored 0.243, kept timing within 20 ms and was heard
   correctly.
3. **Prefer voice-over to a speaking mouth when the story allows.** Why: F05 broke twice with face acting; as a calm
   voice-over close-up it passed and never came back [OWN-227].
4. **Never ship a speaking shot as a still with a camera move.** Why: P07 read as frozen [O119] #5.
5. **Ban on-screen text in every speaking prompt.** Why: Omni burned Chinese subtitles into P07 take a.
6. **Score mouth against loudness, and look.** The number ranks takes; the eye catches subtitles, blur, a frozen gaze,
   mouthing after the line, and the wrong person speaking. Why: OmniHuman P08 had a pink blur and a fixed gaze; the
   Seedance P07 friend mouthed for 1 s after his line.
7. **Gemini-with-sound is not a lip-sync judge.** Why: `ears.py` gave 10/10 to every version, and its A/B answers
   flipped when the order was swapped.
8. **Any operation that changes clip length moves everything timed to it** (p6 rule 7): mend, retime, fps change,
   `clip_in`. Re-time lines, spot effects and cut points, then re-score.
9. **Redo the lip take when the speaker's face changes.** Why: after [O189] P07's key frame got a new face, and the
   lip take was made again from that frame. Change the face first, then make the lip take.
10. **Show the owner one speaking test early.** Why: the speaking shots were the strongest recurring issue, from
    [O058] (14 Dec) to [O201] (16 Dec) [OWN-035].
11. **Tianmu decision:** P07's friend speaks in Omni's own voice; P08 uses Li Bai's narration voice (Gemini TTS
    "Charon", converted).

## Checks

| Check | Tool | Stop / go | Tianmu |
|---|---|---|---|
| Mouth follows the line (**the lip-sync bar**; other files point here) | `lipscore.py` on the clip with its line; `lipcurve.py` on its saved mouth series for the full lag curve | Go: (1) the lag is within 1 frame of the take's native lag (its lag with the model's own voice); (2) on a line long enough to rank takes, correlation ≥ 0.4 at that lag; (3) silence spread well under 1 (about 1 = the mouth moves as much in the pauses as in speech). Then the eye decides. (1) is how both shots were fixed; (2) and (3) are suggested from this film's numbers, not validated. | P07: lag −3 = native, 0.465, spread 0.51–0.58: go. P08: lag −8 = native, 0.236 (a 2.5 s line, too short to rank), spread 0.05: under (2); accepted by eye as the best available, reported as the weaker shot |
| The same, on the cut | the same, on the shot cut out of the film, with the dry line and with the voice stem, never the mixed sound | Within about 0.01 of the clip alone, same lag | P07 0.463 (dry), 0.474 (stem); P08 0.239 (dry), 0.257 (stem), both at −8. With the mixed sound P08's best lag moved to +2 |
| Line onset | onset in the shot against the planned `vo_at` | where planned | P07 1.694 s, P08 2.396 s |
| What is said | Whisper or Gemini transcript of the line | every word | Omni's speech: every word. Converted P08: 诸君，且听我一梦. Fitted P08: "主君" (rejected) |
| Converted voice | phrase-onset timing against the source; timbre distance; F0 | ≤ 20 ms; distance inside the speaker's own range | 20 ms; 38.7 (actor 36–40, Omni 64); 114.6 Hz |
| Picture | full-size frames, a contact sheet of the whole clip | no burned text, no blur, eyes alive, mouth closed after the line, listeners silent, identity held | Omni P07 take a: subtitles. OmniHuman P08: pink blur, fixed gaze. Seedance P07: 1 s of extra mouthing |
| Identity | `idscan.py` (SFace against the sheet) | as for any shot | P08 0.894 in the round 6 cut |
| Closed mouth only | `studio/qc.py` `mouth()` (lip-to-rest ratio < 1.3); it needs face boxes and the line's frames, and `check_film` never calls it, so `python -m studio.qc` never reports it | hint | not run on Tianmu (only `tests/test_qc.py` calls it); would catch a mouth that never opens, not poor sync |

### What the mouth score measures, and its limits

**How it works** (`lipscore.py`):
- It tracks LivePortrait's 203-point landmarks frame to frame and takes the lips' opening.
- It takes the line's loudness, band-passed at 150–3500 Hz, per frame at 24 fps.
- It reports the correlation of opening with loudness at the best lag in −6..+6 frames (+ means the mouth is late).
  It also reports the mouth's spread in silence against its spread in speech; near 0 means a still mouth in the
  pauses. It saves the mouth series as `<clip>.lips.npy`.
- `lipcurve.py` reads that series and gives the correlation at every lag from −15 to +15. Use it whenever
  `lipscore.py`'s best lag sits at the window's edge (±6).

**Limits:**
- **Loudness is not mouth shape.** A correlation of 1.0 would mean the mouth opens exactly in step with the sound's
  loudness. Real speech does not: the lips close for m and b inside voiced syllables, and vowels of equal loudness
  differ in shape. So even a natural mouth scores well below 1; the best in the film was 0.465 (P07).
- **Short lines cannot rank takes.** P08's 2.5 s line (58 speaking frames) could not: mended with its line out of
  step by 4 frames it scored 0.336, in step 0.236 (`mendline/curves.log`). P07's 7.7 s line (179 frames) ranked
  well. Where between the two the number starts to work is unclear. On a short line, check the lag and use the eye.
- **The lag is not zero even in perfect sync.** Omni's P08, with its own voice, sits at −7 to −8 frames; P07 at −3.
  Judge a take against its own-voice lag, not against zero. `lipscore.py` searches only −6..+6, so on P08 it reported
  the window's edge (−6: 0.235 with Omni's voice, 0.243 converted); `lipcurve.py` found the real peaks (Omni's voice
  0.259 at −7, converted 0.301 at −8, before the mend), and every final P08 figure (at −8) comes from it.
- **Scores of different takes, paced differently, are not comparable.** P08's 0.413 in the comparison is another
  take: Omni at its own, faster pace (lag +3). The round 7 takes were asked to speak at our recording's pace, which
  gave the 2.5 s line above. They were made for the fitting route (`lipfit.py`), and the voice conversion then reused
  take r7b. Whether the comparison take would have scored better in the film was not tested.
- **It needs a trackable face.** It does not judge teeth, tongue, naturalness, identity, burned text, or whether the
  right person is speaking.
- **A good number can hide a bad picture.** OmniHuman P08 scored a low silence spread (0.15) with a pink blur in frame.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Lips move with loudness, not mouth shapes (prototype) | LivePortrait lip retargeting driven by an envelope | None on that route; reported as a limit | Came back as [O119] #6 |
| P07 "frozen" [O119] #5 | Wide speaking shot left as a still with a camera move, because Omni was refused | Restaged over the shoulder; animated | Not raised again |
| P08 "awkward" [O119] #6; F05 "又是lip sync的问题" [O120] | LivePortrait face on a still | F05 restaged as voice-over; P08 to Seedance reference + LatentSync | F05 fixed; P08 0.21 and [O167] |
| Seedance mouth 1–2 s late | The mouth followed the model's own regenerated audio, not `@Audio1` | LatentSync over it | 0.21 |
| LatentSync opened P08's mouth in silence (frames 0–2) | Model artefact | Frames 0–2 put back from the original take | Kept until round 7 |
| sync-lipsync v2 pro and OmniHuman refused the audio (422); fal upload 401 | Data URIs not accepted; no key for fal's storage host | LatentSync (takes data URIs); later, hosting through fal's ffmpeg-api | Worked |
| Omni P07 take a burned subtitles into the frame | The prompt had no ban | "No subtitles, no captions and no on-screen text of any kind" | Take b clean |
| Our recording 30–50% slower than Omni | Omni speaks at its own pace | Omni takes prompted with our phrase timings; then voice conversion | Timing within 20 ms |
| Fitted P08 line rushed, heard "主君" | Rubberband tempo 1.07–1.25 on a short line | Replaced by the speech-to-speech conversion after [O201] | 诸君 heard; kept as alternate `libai_intro.r7fit.wav` |
| After the mend, the mouth fell behind the line (P07 −3 → +3) | Mend lengthens the clip by 25/24 | `mendline.py`: stretch and move the line by 25/24 | Back to the native lag |
| WavLM speaker check OOM-killed | The RAM disk counts against the 13.35 GiB memory limit | Lighter pitch and timbre measures | 38.7 against 36–40 |
| `pip install pytsmod` denied | Permission system | ffmpeg's built-in rubberband filter | Worked |
| Gemini judged every version 10/10; A/B flipped with order | Gemini watching with sound is not a lip-sync judge | `lipscore.py` plus eye | — |

## Cost and time

| Item | Cost | Time |
|---|---|---|
| Prototype LivePortrait acting, 5 shots | $0 (CPU) | about 42 min |
| Local speaking shots in the first full films, 2 image models × 2 voices | $0 (CPU) | about 3 h of wall time |
| Seedance 2.5 reference clips for P07/P08 (clip rounds) | $19.20 in the journal snapshot at 16:36 | — |
| LatentSync | $0.20 per video (list); actual charge unclear | 14:05–14:23 |
| Round 7 comparison: Omni 3 clips $2.36, sync-3 2 × about $1.4, OmniHuman 21.1 s $3.37 | about $8.5 | 19:28–19:35 |
| Omni lip takes r7a and r7b, 4 × about $0.76 | $3.06 | 20:48–20:59 |
| chatterbox speech-to-speech ($0.015/min) | about $0.001 | 21:10 |
| Re-import and re-mend after `mendline.py` | $0 | 21:33 |

- Unit prices: Omni $0.0695/s at 720p (3–15 s clips); Seedance 2.5 about $0.473/s at 720p; the Seedance reference
  route was estimated at 0.6 $/s.
- The journal also books $32.40 of estimates for the five P07/P08 imports. These were not charged; the takes were
  made outside the studio.

## Unclear points

- The exact LatentSync charge: the journal's lip-sync receipts would settle it.
- The shortest line the mouth score can rank: between 2.5 s (could not) and 7.7 s (could).
- How well the speech-to-speech route holds for long lines or other voices: only one 2.5 s line was converted.

## Pointers

- Code (the cinema repo):
  - `studio/plan.py`: a speaking shot (`say` and `vo`) needs a route with `reference_audio`, and gets the clause
    `Spoken on camera, in Mandarin: "…"` (`SPEAKING`).
  - `studio/routes.py` (`reference_audio`); `studio/produce.py`: speaking clips wait in `review`; `import --job --file
    --receipt`.
  - `studio/face.py`, `studio/lpnets.py` (LivePortrait); `studio/mend.py`; `studio/timeline.py` (`VO_TAIL`,
    `SUB_LEAD`, `SUB_TAIL`).
- Scripts (not in the repo): `lipcmp.py`, `lipscore.py`, `lipomni.py`, `lipfit.py`, `lipcurve.py`, `lipparts.py`,
  `mendline.py`, `vc_try.py`; the clip round's `lipsync.py` and `import_synced.py`. Where each is saved, its command
  line and what to edit before reuse: [14 · The pipeline as code](../reference/14-pipeline-architecture.md), "Helper scripts".
  Some call paid services; read them, do not run them blindly.
- Store (review record, all in `store://experiments/tianmu_retake_review@5/rounds_5_7/`):
  - `lipcmp/`: the four-way comparison, receipts, scores.
  - `fs/r7_lip/`: Omni takes, fitted lines, the converted P08 line, `mendline/curves.log`, `mend_chk/`.
  - `fs/r7_fix/cutcheck/`: `cut_P07.mp4`, `cut_P08.mp4`, `lipscore_cut.log`, `lipcurve_cut.log`.
  - `work_extras/`: `voice/parts/old/`, `clips/P08.lips.npy`, the handoff files.
  - `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md` (round 7 lip sync) and `notes/ROUNDS.md`.
  - `store://experiments/tianmu_full_gpt-image-2.6@20/voice/voice.json` (`lines`: friend, libai_intro, eunuch).
  - Prototype acting: `store://films/tianmu@2/` (`media/clips/` holds the v1 and v2 clips of the acted shots).
- Ids: chatterbox request `01a280b1-195d-79c2-b436-22cd546f2a08`; LatentSync jobs `01a27f32-bc7a-7410-a16b-0f6cf7ebedaa`
  (P07) and `01a27f38-ff1e-7cb2-8389-61bd97b46094` (P08).
- Cuts: film v19 `renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.10e3df04.mp4`; P07 starts at about 58 s in
  film v17 (player frame 1392) and 59.3 s in film v18 (frame 1423).
- Issues: [OWN-035], [OWN-205], [OWN-206], [OWN-227], [OWN-258].
- Related files: [07 · Clips and motion](07-clips-and-motion.md) (the mend, Omni and Seedance routes);
  [10 · Voice, music and sound](10-voice-music-sound.md) (the narration voice and the mix).
