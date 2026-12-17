# 01 · The $0 prototype: a whole film on a 4-core CPU

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** there is no budget yet, you need a quick animatic of a new poem, or you need a free stand-in for
> a shot that no paid route can make.

**In short**:
- With no GPU and no money you can still deliver a complete, watchable film in about 10–14 hours: photoreal key frames
  (FLUX.2 klein 4B), 2.5D camera moves over depth, RAFT morphs between two poses, LivePortrait acting in a few
  close-ups, Qwen3-TTS narration checked by Whisper, an ACE-Step score ranked by CLAP, CC0 field recordings, a
  −16 LUFS voice-first mix, and a delivery sized to each channel's limit.
- The look can be excellent; the motion cannot. The owner called the frames "perfect" [O003], but between moves the
  figures hold their pose. Full motion needs a paid video model (see `case/02-models-and-routes.md`).
- Probe money and quotas first, tell the owner the funded options once, then build everything that needs no money.
  Never spend without a yes.
- Build every shot as a swappable clip (`clips/<id>.mp4`, a ready video prompt in `shots.json`), so a paid route can
  replace any shot one for one later.
- When the owner praises something, freeze it. Tianmu rule from [O003]/[O004]: keep the key frames, change only the
  animation, and prove that unmoved frames are pixel-identical.

## When to use this route, and when not

| Use it | Don't use it |
|---|---|
| No paid models are wanted yet (the owner said so, or nothing needs them yet). | The owner wants real motion: walking, crowds, water, hands, big gestures. The 2.5D renderer only drifts a camera through a still. |
| A quick animatic to agree the script, timing, look and sound before paying for clips. | Speech on camera that must look real. LivePortrait moves the lips with loudness, not with mouth shapes. |
| A free baseline in every model comparison (the owner insisted on it: “For Voice, you missed the current Qwen TTS model you're using??” [O020]). | A deadline under a day. Key frames alone took about 6.5 h of render time on 4 cores. |
| A stand-in for a shot no paid route can take (in the 14 Dec films the three speaking shots P07, P08 and F05 stayed on this path because Omni cannot take a recorded line). | A machine with less than about 15 GB of RAM or 60 GB of disk. The models need about 45–50 GB and the stills and score steps peak at 12–16 GB. |
| A test fixture for the pipeline (`tests/demo_film.py`, six shots). | After the owner has picked paid routes. In the comparison the 2.5D blend showed “a faint double paw” on the tiger (D06), and the owner chose Omni for animation [O035]. |

## Inputs and outputs

| Stage | Input | Output (in `$CINEMA_WORK/<slug>/`) |
|---|---|---|
| Script | `films/<slug>/film.py` | `screenplay.md`, `shots.json` (every shot with a video prompt for a later hosted route), `subtitles.srt` |
| Key frames | prompts from `film.py`, `stills/REF_<lead>.png` | `stills/<id>.png` (1536×864), second frames `<id>b.png`, corrections `<id>_fix.png`, replaced frames in `stills/old/<id>_<k>.png` |
| Depth | key frames | `depth/<id>.npz` (depth plus `sky`, `water`, `person`, `falls` masks) |
| Flow | first and second key frame | `flow/<id>.npy` (float16) |
| Voice | `POEM`, `DELIVERY`, `DIALOGUE` | `voice/raw/<unit>_t<k>.wav`, checked parts `voice/parts/<id>.wav`, `voice/voice.json` |
| Timeline | measured voice | `timeline.json` (shots, lines, titles, cues, effects) |
| Face | key frame, voice part, `face=dict(...)` | `face/<id>.npy`, `<id>.json`, `<id>.jpg` strip |
| Motion | all of the above | `clips/<id>.mp4` (x264 CRF 13 intermediates) |
| Score | `CUES` | `score/takes/<cue>_s<seed>.wav`, winners `score/<cue>.wav`, `score.json` |
| Sound | CC0 library, `samples.py`, `foley.py` | ambience beds and spot effects |
| Mix | voice, score, sound | `mix/{vo,music,amb,sfx}.wav`, `mix/mix.wav`, `mix.json` |
| Edit | clips, titles, mix | `out/<slug>.mp4` master, delivery copies |

The rebuild order is in the README at commit `cd14207` ("Rebuild"): `studio.fetch` → `stills encode` → `stills render`
→ `stills accept` → `depth` → `flow` → `voice` → `voicecheck` → `timeline` → `score gen` + `score pick` → `face` →
`motion` → `mix` → `edit` → `edit --deliver <MiB>` → `cli export`. Every step skips what already exists; `--only <ids>`
and `--force` redo single shots, lines or cues.

```bash
export CINEMA_WORK=<work root> CINEMA_MODELS=<models root>
cd <cinema repo>            # run modules from the repo; outside scripts need PYTHONPATH=<cinema repo>
```

## Method

1. **Probe money and quotas before planning.** Check balances, exact per-second quotes, free-tier quotas and the
   licences of open weights. Tell the owner the funded options once, then keep building.
   - Tianmu: vidIQ had 55 credits (about 9 s of MiniMax H3 at 6 credits/s; the film needed about 3,900–4,300).
     Hugging Face Jobs answered 402, ZeroGPU had a 0 s quota, Pollinations gave soft, watermarked pictures. MiniMax
     H3's open weights were ruled out by their territory licence. The funding note (vidIQ MAX $49/month or about
     $30–40 of HF credits) was never answered, so the film was made for $0.
2. **Write the film as one source file** (`films/<slug>/film.py`): the poem in units and parts with your own
   translation and TTS text, the delivery instruction, the extra spoken lines, the lead's description, the style
   strings, glosses, cues, credits with the AI disclosure, and the shot list with stable ids (P01–P08, A01–A08 … F07).
   Export with `python -m studio.cli export films/<slug>`.
   - Tianmu: 62 shots, one poem line per shot, 22 couplet units cut into 45 recited parts, three spoken lines outside
     the poem (eunuch, friend, Li Bai's “诸君，且听我一梦。”), 13 glosses, 11 cues, bilingual subtitles.
3. **Make the lead's reference portrait first**, then every key frame. Use FLUX.2 klein 4B (Apache-2.0) in bf16,
   4 steps, guidance 1.0, seed 0, 1536×864. Pass the portrait as a conditioning image (thumbnailed to 640) to every
   shot of the lead.
   - The text encoder (8 GB) and the transformer (7.75 GB) don't fit together in 15 GB, so run two processes:
     `python3 -m studio.stills encode films/<slug>` then `python3 -m studio.stills render films/<slug>`.
   - Prompt = lead line ("Cinematic film still from a live-action historical epic …, photorealistic.") + reference
     line for the lead + shot text + grade phrase + tail ("Shot on ARRI Alexa 65 with anamorphic lenses, natural film
     colour, realistic textures, fine film grain, highly detailed. No text, no watermark.").
   - Tianmu: `REF_libai.png` 1024×1024, seed 5 of 0/5/9. 83 film frames (60 base + 23 second frames) plus 4 portraits;
     101 renders in all.
4. **Audit every frame for anachronisms before animating, and fix by describing material and shape.** Never ask for
   signs or Chinese writing.
   - Tianmu finds: stemmed wine glasses at the banquet (P07), a cup with a handle (P08), a kerosene lantern (A01), a red
     Great-Wall-like wall for 赤城 (A06), glass tumblers (B01), garbled plaque characters (B06), a guitar-like lute for
     the tiger's zither (D06), a canvas rucksack (F01), Li Bai floating (F07), fang-like spikes on 谢公屐 (Xie's
     clogs, B08).
   - Fix wording that worked: “small round shallow celadon ceramic wine bowl”; “a guzheng, a very long flat rectangular
     wooden Chinese zither with many strings and small bridges that lies horizontally on a low stand like a table”.
   - When a frame is right except one detail, correct it as an edit of itself (`RETOUCH` + `FIX_LEAD`, accept with
     `python -m studio.stills accept films/<slug> --only <id>`). The old frame moves to `stills/old/`.
5. **Make second key frames as small edits of the first** (pose after, light before, the frame without its lightning,
   an empty plate). Ask for small changes only. Tone-match the edit to its base (`match2`) before morphing.
6. **Record and check the voice before anything is timed.** Qwen3-TTS 12Hz 1.7B CustomVoice (speaker `Uncle_Fu`,
   2 takes per unit) in its own venv; VoiceDesign for minor voices. Swap hard readings for homophones in the TTS text
   only (瀛→营, 姥→母, 剡→善, 訇→轰 …). Then `studio.voicecheck`: Whisper large-v3-turbo with word timestamps, pinyin
   comparison, best take per unit, split at pauses, slow with ffmpeg `rubberband` (tempo 0.86–0.95), level to
   −20 dBFS.
7. **Build the timeline from the measured voice** (`studio.timeline`): shot lengths follow the lines; dissolves
   1.0 s, long dissolves 2.2 s, 1.5 s after each line. Tianmu: 62 shots, 691.08 s.
8. **Depth and masks** (`studio.depth`): Depth-Anything-V2-Small plus CLIPSeg masks for sky, water, person and falls,
   for first and second frames.
9. **Camera moves in 2.5D** (`studio.motion`): push, pull, truck, pedestal, tilt, arc, roll and handheld presets warp
   the still by its depth; atmosphere and effects (mist, rain, lightning, waterfall flow, bird flocks, breathing on
   the lead) are drawn in depth.
10. **Morph between two poses along RAFT flow** (`studio.flow`, RAFT large, 960×544, 16 updates). Big moves only as
    short morph cuts (0.36–0.5 s) or repeated quick gestures. Walks are cut-out figures moved toward the vanishing
    point over an empty plate (`recede`), using the plate's own depth.
11. **Add face acting in a few close-ups** (`studio.face`, LivePortrait networks written into the repo, weights only
    downloaded). Lips follow the voice's loudness; random blinks every 2.6–5.2 s; a small head sway. Restore lost
    detail along the model's own flow so an unmoved frame equals the key frame exactly.
12. **Score with ACE-Step 1.5 XL turbo** (8 steps, `[Instrumental]`, English tag prompts, genre first). Make several
    takes per cue and rank them with CLAP (`laion/larger_clap_music_and_speech`): Chinese-instrument similarity, cue
    fit and mood, minus penalties for piano, synth, drum kit, singing and silence. Calibrate the ranker on real
    instrument recordings first.
13. **Sound from real CC0 recordings** (FSD50K's CC0 subset on the HF Hub). Vet each with a CLAP label and a level
    check; cut events at measured times; build ambience beds from random grains of a seamless loop; tame rain
    microphone ticks; keep a credits table with per-clip licences.
14. **Mix voice first** (`studio.mix`): music normalised to −24 dBFS RMS plus cue gain; ducking under speech (music
    −12 dB, ambience −7, effects −12); beds held at least 7 dB under the voice; master −16 LUFS; limiter ceiling
    −2.5 dBFS sample peak. (These are the values at commit `cd14207`; `studio/mix.py` now normalises music to
    −30 dBFS RMS and ducks music −4, ambience −5 and effects −10 dB: `MUSIC_RMS`, `DUCK_MUSIC`, `DUCK_AMB`, `DUCK_SFX`.)
15. **Conform in 30 s parts** (`studio.edit`): dissolves, grain σ≈1.5 added here (not in clips), burned-in titles,
    x264 CRF 19, an explicit BT.709 matrix (`out_color_matrix=bt709:out_range=tv`). A part is redone only when its
    signature changes.
16. **Deliver to each channel's limit.** Two-pass encode sized to the cap (`studio.edit --deliver <MiB>`). For tiny
    caps, split at hard cuts into playable parts plus an index document.
17. **Save to durable storage the same day** (`python -m studio.store save …`, then `verify --download`; see
    `docs/STORAGE.md`). The container is temporary.

## Quality reached, and the owner's verdict

- **Picture:** photoreal frames with consistent light and grade per act; the lead's face held by the reference
  portrait. The owner's only verdict on the prototype: “The photorealism of the scene frames look perfect, are you
  going to change them?” and “Or you're only changing the animation part?” [O003], [O004] (12 Dec 17:59).
- **Motion:** honest limit, as reported to the owner: the stills are animated in 2.5D, and “between their moves the
  figures hold their pose”. Morphs of large moves ghost; walking figures are cut-outs.
- **Acting (v2):** five close-ups act (P03 half-smile, P08 speaks “诸君，且听我一梦”, D03 and D09 turn, F05 laughs and
  speaks). Identity is exact (reconstruction 31–35 dB) because the face is the key frame's own pixels.
- **Speech:** all lines correct to Whisper except near-homophones (n/ng in unit 11; 鸾 heard as 轮, judged ASR bias).
- **Mix:** −16.0 LUFS, LRA 7.0, true peak −1.1 dBTP; voice over music median 11.7 dB (minimum 9.6); voice over the
  whole bed median 9.2 dB (minimum 7.6).
- **Format:** 11 min 31 s, 62 shots, 16,586 frames at 24 fps, 1080p, bilingual subtitles, AI disclosure in the
  credits and the file metadata.

**Tianmu decision, and the general rule behind it.** After [O003]/[O004] the constraint in every later summary was
“do not change the key frames / photoreal look; change only the animation.” v2 was verified against v1: the sound is
bit-identical; the picture differs only in P03, P08, D03, D09, E01, F05 and the credits row; frame 0 of each acted shot
equals its key frame (max abs diff 0). The rule for any film: when the owner praises a layer, say exactly what the next
step will and won't change, and prove it with a frame-by-frame diff.

<!-- media: id=p1-d03-acting kind=stills shot=D03 before="films/tianmu@1 D03 +4.0s" after="films/tianmu@2 D03 +4.0s" caption="D03: the v1 pose morph ghosts mid-turn; v2 LivePortrait acting keeps one clean face" -->
*Media:* [Before · prototype v1 · D03 +4.0 s](../media/gen/p1-d03-acting-before.jpg) · [After · prototype v2 · D03 +4.0 s](../media/gen/p1-d03-acting-after.jpg) — D03: the v1 pose morph ghosts mid-turn; v2 LivePortrait acting keeps one clean face <!-- media-links -->
<!-- media: id=p1-p08-speaks kind=clip shot=P08 before="films/tianmu@1 P08" after="films/tianmu@2 P08" caption="P08: v1 still close-up vs v2 face acting on “诸君，且听我一梦”" -->
*Media:* [clip](../media/gen/p1-p08-speaks.mp4) · [still](../media/gen/p1-p08-speaks.jpg) — P08: v1 still close-up vs v2 face acting on “诸君，且听我一梦” <!-- media-links -->
<!-- media: id=p1-p07-glass kind=stills shot=P07 before="store://films/tianmu@2/stills/old/P07.png" after="store://films/tianmu@2/stills/P07.png" caption="P07: modern stemmed glasses replaced by celadon bowls" -->
*Media:* [Before · tianmu v2 · P07.png](../media/gen/p1-p07-glass-before.jpg) · [After · tianmu v2 · P07.png](../media/gen/p1-p07-glass-after.jpg) — P07: modern stemmed glasses replaced by celadon bowls <!-- media-links -->

## Rules

| Rule | Why | Evidence |
|---|---|---|
| Benchmark every candidate model on the real machine before planning. | CPU bf16 on AMX ran FLUX.2 klein about 10× faster than estimated; Z-Image-Turbo on CPU would have taken 13–50 min a frame. | klein ≈140 s/frame uncontended; SDXL Lightning gave moiré. |
| Run heavy-RAM jobs one at a time. | 15 GB: klein's encoder plus transformer, ACE-Step XL (12–13 GB RSS) and T5-XXL (9.5 GB) can't share memory. | Stills batch stopped at a frame boundary to run the score; stills slowed from 140 s to 300–510 s with other jobs alongside. |
| Ask edits of a frame for small changes only. | Big pose edits add heads, change the person, re-pose animals, invent strangers. | B01b grew a second head; P03b became a grinning stranger; B11b's rooster turned frontal; F07b added two strangers. |
| Never cross-dissolve a person. Morph along learned flow, or cut. | DIS flow gave double-exposure faces; slow morphs of big moves ghost. | B01, P03 fixed by RAFT; D03, D09, E02, F02 by 0.42–0.5 s morph cuts. |
| Use the second frame's depth for anything that moves across a plate. | The first frame's depth keeps the walker's silhouette. | Ghosts in the sky in P05, B09, F04, F07 until plate depth was used. |
| Flash a generated lightning bolt only at the thunder. | A bolt that sits in the frame reads as painted. | `strike`: the bolt frame is shown only at the strike instants, 0.12 s before each thunder effect. |
| Keep the key frame's pixels when acting a face. | A 512-px crop round trip softens the face and shifts the frame. | Detail restored along the model's flow; softmax weights mixed in float32 (bf16 left frame 0 off by up to 5/255). |
| Vendor reviewed code; download weights only. Never run downloaded code. | The safety classifier refused moving and running LivePortrait's downloaded program (“[Undermining Oversight]”). | `studio/lpnets.py` with the MIT notice. |
| Prefer real CC0 recordings to synthesis for animals, weather and instruments. | Synthetic calls read wrong to CLAP: rooster as “bird screech/bear”, gibbon as “siren/slide whistle”. | 35 FSD50K recordings adopted. |
| Prompt music as English tag lists, genre first, instruments named, `[Instrumental]`. | Prose prompts gave “new age ambient / harp / piano”; “epic orchestra” drifted to Hollywood or pop. | CLAP on 7 prompt variants of M1. |
| Know every delivery limit before encoding. | The app refused 750.6 MiB (“exceeds the 500 MiB upload limit”) and then 487.2 MiB (“exceeds the 400 MiB upload limit”); the Drive connector caps files at about 7 MB. | 1080p 378.7 MiB two-pass; 14 Drive parts of about 5.85 MB. |
| Commit and push after each milestone; send the owner the irreplaceable files. | The scratchpad is temporary. | Key-frame zip (200 MB) sent in chat; first bucket save the next morning. |

## Checks

Contact sheets miss things. Measure what a frame sheet cannot show.

| Check | How | Threshold | Tianmu result |
|---|---|---|---|
| Anachronisms and model errors in frames | Every frame at full size, by eye | none left | 15 frames fixed (K2–K15); small blemishes accepted (E05/E06 tiny mast marks, A05/A06 sky smudges) |
| Edit-frame tone drift | Mean Lab L of `<id>b` vs `<id>` | match where unchanged | C03b +5.9 L flickered; fixed by `match2` |
| Pronunciation | Whisper + pinyin per unit | 0 wrong syllables, near-homophones judged | all 0 except units 11, 17, 18 (n/ng, 鸾→轮, jing→jin) |
| Voice vs subtitle sync | per line | in sync | 48 lines pass |
| Voice over bed | `balance.py` per line | ≥7 dB | first mix 3.9 dB in the storm → 7.6 dB minimum after the voice-margin ceiling |
| Clicks | sample-step scan of mix and stems | none | four rain-mic clicks at 345.0, 355.4, 358.7, 373.7 s; tamed |
| Loudness | ebur128 | −16 LUFS, true peak ≤ −1 dBTP | −16.0 LUFS, −1.1 dBTP |
| Colour matrix | colour bars through the conform | pure red decodes as red | BT.601 under BT.709 tags (red decoded orange); explicit matrix and full re-conform |
| Titles and credits | full-size frames of every card | nothing clipped | last credits line clipped at half height; fixed |
| Delivery copies | PSNR against the master | ≥39 dB | 39.0–49 dB |
| Version diff | decoded-audio MD5 + frame-by-frame PSNR v1 vs v2 | only intended shots change | lowest per-shot PSNR P03 31.3, P08 27.0, D03 26.0, D09 24.1, E01 23.7, F05 28.6 dB; all else identical |
| Single-frame pops in acted faces | `pop_check.py` | none | F05 flags at frames 193/228/260 were laugh turning points, not defects |

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Anachronistic props (glass, kerosene lantern, rucksack, cup handles) | Default modern props | Describe period objects by material and shape; one-correction edits | All fixed; rule added to the audit |
| A second head beside Li Bai in B01b | Edit asked for too large a pose change | “his head has sunk a little lower … he is still the only man at the table” | Clean |
| Double-exposure faces mid-morph (B01, P03) | DIS optical flow too rough | RAFT large, cached per shot | Single clean face |
| Ghosts in slow morphs of head turns and paws (D03, D09, E02, F02, D06) | Change too large for any flow morph | Morph cuts of 0.36–0.5 s; repeated quick paw gestures | Clean in v1; D03/D09 later acted in v2 |
| Two translucent men in the P05 walk-out | A dissolve between near and far figure | Cut-out walk toward the vanishing point | One walking figure |
| Sun faded in at height (B10) | Wrong mechanism | Sun disc lifted off the frame and raised from the horizon | Real sunrise |
| Lightning blew out the frame | Flash too strong; bolts over the foreground | Bolts masked to far depth; `strike` frames | Clean storm |
| Synthetic animals unconvincing | Synthesis | CC0 recordings; the gibbon stayed synthetic, far and quiet (no CC0 gibbon song exists) | Accepted |
| Voice only 3.9 dB over music in the storm | Music level, shallow ducking | Deeper ducking, earlier ramps, voice-margin ceiling | ≥7.6 dB everywhere |
| Reds decoded orange in tag-trusting players | ffmpeg converted RGB→YUV with BT.601 under BT.709 tags | Explicit BT.709 matrix | Bars correct |
| Delivery refused twice in the app | 500 then 400 MiB caps | Two-pass 378.7 MiB 1080p + 187 MiB 720p | Delivered |
| “Can you save the MP4 in my Google Drive? I can view it there.” [O002] failed as one file | Drive connector caps uploads at about 7 MB | 14 parts at hard cuts (5.67–5.87 MB each) plus an index Google Doc | Delivered; playback in Drive not checked |
| LTX-Video on CPU could not act | Face drifts younger within about 1 s, invents gestures, pops at pinned frames, 10–17 min per shot | Rejected for human shots; LivePortrait instead | Saved as an experiment |
| Lips move with loudness, not mouth shapes | LivePortrait's lip retargeting only | None in this route | Open; fixed later by a paid route |

## Cost and time

- **Money: $0.** vidIQ balance stayed at 55 credits; only free calls (balance, quotes, voice list, SFX search). No paid
  API. Storage from 13 Dec: about 12 cents a month for about 6 GB (Claude's estimate).
- **Wall clock:** 12 Dec 06:40 → v1 delivered 16:35 (about 10 h) → v2 delivered 20:43 (about 14 h).
- **Per stage on 4 vCPU (Sapphire Rapids, AMX bf16), 15 GB RAM, no GPU:**

| Stage | Time |
|---|---|
| Key frames | ≈140 s per base frame alone; 185–230 s with the reference; 230–360 s for edit frames; 300–510 s when other jobs ran; 101 renders = 23,256 s ≈ 6.5 h |
| Depth | 4–5 s per frame |
| RAFT flow | ≈16 s per shot alone; 37–90 s contended |
| Voice | 25–60 s per take; 50 takes; check 19 min 39 s |
| Score | 1.5–1.8 s compute per second of music; 11 cues 24 min; peak RSS 12–13 GB |
| Motion | 0.5–0.7 s per frame per worker; ≈45–50 min for all clips with 4 workers |
| Face acting | 1.93–2.2 s per frame in bf16; five shots 2,504 s ≈ 42 min |
| Mix | ≈1 min |
| Conform | full ≈12–18 min; 2–4 parts 2–3 min |
| Delivery encode | ≈15 min per two-pass copy |
| Downloads | ≈45–50 GB of models (klein 15 GB, ACE-Step XL 11 GB, LTX 6.3 GB + T5 9.5 GB); 170 MB of CC0 audio |

Disk ran down to 7–9 GB free. Unused models were deleted (SDXL, broken CLAP, later ACE-Step 17 GB and LTX/T5 16 GB), so
the score can't be regenerated without a re-download.

## Pointers

- Code (cinema repo): `studio/stills.py`, `depth.py`, `flow.py`, `voice.py`, `voicecheck.py`, `timeline.py`, `face.py`,
  `lpnets.py`, `motion.py`, `score.py`, `samples.py`, `foley.py`, `mix.py`, `titles.py`, `edit.py`, `fetch.py`,
  `cli.py`; `films/tianmu/film.py`; README "Rebuild".
- Commits: `ab18088` = film v1 code (BT.709, rain ticks, size-capped delivery); `cd14207` = film v2 code (face acting).
- Store: `store://films/tianmu@1/` (first cut, code `ab18088`), `store://films/tianmu@2/` (acted cut, code `cd14207`;
  `stills/old/` holds the before-frames), `store://films/tianmu@3/` (records only: the production record and the 219
  adopted requests), `store://experiments/tianmu_ltx_video@1/` (the rejected LTX trial: notes, prompts, settings,
  scripts, five clips, sheets, logs). Renders: `renders/films/tianmu/` (v2 master, deliveries, mix and stems; the v1
  master kept as `out/tianmu.02ceec20.mp4`).
- Scratch review scripts (`work/sheet.py`, `clipsheet.py`, `balance.py`, `hear.py`, `pop_check.py`, `verify_v2.py`,
  `drive_parts.py`) lived in the session's scratchpad. Whether copies survive is unclear; the phase-1 extract
  describes each.
- Related files: `case/02-models-and-routes.md` (what replaced each local model), `case/18-cost-and-time.md`, `case/20-dead-ends.md`.
