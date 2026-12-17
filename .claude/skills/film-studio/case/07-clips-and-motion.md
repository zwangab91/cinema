# 07 · Clips and motion

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you turn approved key frames into moving clips, judge a take, or decide how to retake a clip
> that moves wrongly.

**In short**:

- Make every clip image-to-video from its approved key frame. Start on Omni (`gemini:gemini-omni-1.2-flash`, about
  $0.0695/s). After two failed Omni takes, or when the shot needs a set end frame, move the shot to Seedance 2.5
  (`fal:seedance-2.5`, $0.473/s). In Tianmu, Seedance passed 10 of the 12 rerouted shots on the first take where Omni
  had failed 2–3 times (C04 and D02 failed on Seedance too).
- Review every frame of every take before you accept it. A contact sheet of first, middle and last frames passed all
  118 clips of the first films; the owner's 21 + 10 notes then found frozen shots, hidden cuts and two suns in them
  [O119] [O120].
- When a take fails, rewrite the video, motion and camera text together. Notes appended to the old prompt failed
  again and again. If the key frame invites the wrong motion (a flying pose, a beard already blowing), edit the key
  frame first.
- Many provider files (Omni's and Seedance's) drop one frame in 25. Find it with `judder.py` and put it back with `studio/mend.py`. Then
  move everything timed inside the clip (lines, effects, `clip_in`) by 25/24.
- Seedance clips are soft (Tianmu's 13 soft ones kept 0.49–0.73 of the key frame's detail; Omni mostly 0.75–1.07).
  Restore below the line in `case/13-automated-eval.md`, "Bars", with Topaz Starlight (`studio/restore.py`, $0.02/s) after
  the mend and a look at a crop, then re-check the face.
- Lip-synced dialogue shots follow `case/09-lipsync-and-dialogue.md`, not this file.

## Inputs and outputs

| In | Out |
|---|---|
| The approved key frame for each shot (from the key-frame stage), with its record in the journal | `clips/<ID>.mp4`, 1280×720, 24 fps, each take recorded in `journal/attempts.json` |
| The clip prompt per shot (`notes/clip_prompts.json` holds the first texts; the work folder's fix lists hold the later ones) | The reviewer's verdict per take: `eye/<ID>.json` (`use`, `trim` with `usable_until`, or `retake`) |
| The routes and per-shot overrides in `production.json` (`clip_model`, `overrides`, `takes`, budgets) | `clips/mended.json` (which clips were mended, from what) and `clips/restored.json` (which were restored) |
| The shot's needed length from the timeline (`timeline.json`) | The old file of every changed clip in `clips/old/<ID>.<n>.mp4` |
| The continuity bible (`notes/bible.md`, see `08`) | `clip_in` per shot in the timeline (frames to skip at the clip's start) |

The request record of each take holds `request{id, route, prompt, references, take, settings, ask}` and the answer
`asset{… effective_settings {width 1280, height 720, fps 24}}`. `ask` reads like `{seconds: 10, needed: 9.0}`: the
needed length plus 0.2 s, rounded up (`ceil(needed + HANDLE)`, `studio/plan.py`). The `ask` seconds are not part of the request's fingerprint, so a timing edit
does not make a finished clip stale.

**Warning.** `notes/clip_prompts.json` (62 entries: `seconds`, `start_frame`, `video_prompt`, `sent{prompt, state,
settings, references}`) is stale in Tianmu: it still holds the round 1 texts. B03 still says "body inclined
forward", and E01's `start_frame` is still D09. The prompt actually sent with each take is in
`journal/attempts.json`. Read that, and regenerate `clip_prompts.json` from the journal when you rebuild a film.

## Method

1. **Write the clip prompt** for each shot. Compose it in this order (from `make_retake.py`):
   - the style lead: "Live-action, cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic
     lens, film grain.";
   - the action: one plain physical action, with the body's state of mind ("drifts upright, arms loose", not "flies");
   - the bans: "Real light and real materials: no glow, no sparkles, no particles, no light ribbons, no graphics.";
   - the take rule: "A single continuous take with no cuts, no dissolves and no transitions.";
   - the motion and the camera: "Camera: Push In at slow speed." Keep the camera slow and simple;
   - the sound: "Sound: …" (Omni makes its own sound; the edit may keep or drop it).
2. **Set the length.** The studio asks for the needed length plus 0.2 s, rounded up to whole seconds. Omni takes 3–15 s. The studio sends it one start frame
   and no reference audio (`studio/models.toml`: `max_refs = 1`, "Sent as one starting picture"); it has no
   first-and-last-frame route, so a shot that needs a set end frame goes to Seedance (below).
3. **Choose the route per shot** in `production.json`. Omni is the default. Use Seedance 2.5 for:
   - a shot Omni has failed twice (Tianmu decision: the round 3 reroute);
   - a shot that needs a set end frame (`image_mode: first_last`, references `[image:C10, image:C10b]`), with the end
     frame made by editing the key frame (the `pose2` still) and a static camera;
   - a dialogue shot that must take recorded audio (`fal:seedance-2.5-reference`; see `09`).
4. **Run the requests.** `python -m studio.produce run <film> --only video:A07 video:D08 --max-new-jobs 12`. Ids are
   separated by spaces. `--max-new-jobs` defaults to 1, so set it to the number of shots. A request cut off mid-send
   is settled from the provider's own record with `produce reconcile <film> --job <attempt>`: `--ticket <job.json>`
   if the provider has the job (it is asked after from then on), `--failed` if it failed or was never started, and
   `--charged <amount>` for what was charged (`studio/produce.py`, `reconcile`); a file made outside the studio goes in with
   `produce import <film> --job <attempt> --file <f> --receipt <r>`. To use an earlier take, set
   `takes` in `production.json` (for example `video:P06=2`).
5. **Run the signal gates** on each new take, as pointers only (see Checks): `studio/qc.py`, `clipcheck.py`,
   `motion_check.py`, `judder.py`, `detail_scan.py`.
6. **Review every frame.** Give each take to a reviewer subagent with the shot's prompt, the bible's rules for that
   shot, the gate's flags and the full frame sequence. The reviewer writes `eye/<ID>.json`: verdict `use`, `trim`
   (with `usable_until` in seconds) or `retake` (with the fault, its frames and the fix it suggests). Give each
   reviewer its own temporary folder: in Tianmu one reviewer's cleanup deleted another's files.
7. **Accept on `use`**, or on `trim` when the usable part is longer than the shot needs.
8. **Retake** what failed. Change one thing at a time, in this order:
   - Rewrite the whole video, motion and camera text. Don't append a note.
   - If the fault is in the picture you start from (a pose, a beard already in the wind, a figure facing the wrong
     way), edit the key frame and re-animate it.
   - After two failed Omni takes, move the shot to Seedance.
   - For a set ending, use Seedance first and last frames.
   Write each retake in the fix list (`fixes.json`, built into `retake.json` by `make_retake.py`, now in
   `case/scripts/retake/`; a new film writes the same shot keys into `film.py` instead; the keys `video`,
   `motion`, `cam`, `video_replace`, `motion_replace`, `clip_in` and so on). Save the old fix list first as
   `fixes.rNpre.json`.
9. **Set `clip_in`** where the first frames still show the start frame's pose settling, or where the cut must land
   on an event (C10 enters 4 frames before the flare). `clip_in` counts frames at 24 fps.
10. **Mend the dropped frames** (see "The dropped frame"). Then re-sync lines, effects and `clip_in`.
11. **Restore soft clips** (see "Softness"). Run it after the mend, never before: the journal accepts a clip only through
    the chain take → mend → restore (`studio/journal.py`, `_retouched`), so a clip restored first is refused.
12. **Write the round log** (`notes/ROUNDS.md`): every take, its verdict, its cost, the route. Save a store version
    (CLAUDE.md goal-loop rule).

## Rules

- **Review every frame; a sampled sheet is not a review.** On 14 Dec the reviewer looked at first, middle and last
  frames of all 118 clips (`clipsheet.py`: "no morphs, extra limbs, stray text or frozen shots") and wrote "All 118
  Omni clips pass review ... No retakes needed". The owner's 21 + 10 notes the next morning showed frozen toasts,
  hidden cuts, two suns and a replayed shot [O119] [O120]. The owner then asked: "Don't subsample the frames! Watch
  the whole thing / every frame!" [O121] [OWN-232].
- **Rewrite, don't append.** Appended retake notes failed on C03, C05, C04 and A07. Whole rewrites of video, motion
  and camera together fixed C01 and C07 (run 8: 2 of 7 whole rewrites passed on Omni).
- **Fix motion at the key frame when the key frame causes it.** B03–B05 flew like Superman because the key frames
  and prompt asked for flight; C04's beard tore into ribbons because the key frame's beard already blew in a gale.
  New frames fixed both. A clip model continues the picture it is given.
- **Move to Seedance after two Omni failures.** Omni retakes passed about 9 of 31; the first
  Seedance takes passed on 10 of the 12 rerouted shots. Seedance costs about 6.8 times more per second, so keep Omni
  for first takes.
- **Ask for one continuous take, and check for hidden cuts and dissolves anyway.** Both models still cut or
  cross-fade inside a clip (TITLE, A04, A07, B06, C01, C09, D08, F01, F07). The prompt line lowers the rate; it does
  not stop it.
- **Give every person in a crowd their own action.** Static crowds read as wooden; identical poses read as staged
  (D08, F01) [OWN-268, OWN-271].
- **Light the figure with the scene's own light, and put the weather on him.** The edit adds no rain or shake to
  API clips; whatever rain and light the shot needs must be in the key frame and the clip text [OWN-263].
- **Leave small hero details out.** A single glassy drop in close-up looks fake; B06 asked for it twice [OWN-279].
- **Show the route per shot to the owner.** The owner learned late that some clips were Seedance: "Oh I didn't
  realize some of them are from seedance. What's the rationale?" [O198] [OWN-284].

## Checks

| Check | What it measures | Threshold | How it did in Tianmu |
|---|---|---|---|
| Eye review (`eye/<ID>.json`) | Every frame against the prompt and the bible | Binding verdict | The only check that decides. Round 1: 39 of 60 Omni takes passed |
| `studio/qc.py` | Hard cuts, hidden dissolves and changes, jumps, jolts, flashes, flicker, a held picture, the once-a-second beat, a replay of the shot before; read from each clip's first frame (it ignores `clip_in`) | 13, Bars (a stop for a cut, dissolve or replay; the rest are hints) | Run inside the `clipcheck.py` gate on every new take. Misses in `11` |
| `clipcheck.py` (Gemini gate) | Morphing, cuts, identity, knot/futou, per clip | Severities; "ordinary motion is not a problem" | At 1 fps it called everything morphing; at 6 fps and 1280 px it still missed TITLE, C09, D08, the F04 tablet and the A08 roll. Over-flags: in round 6 it flagged all six first–last clips and five were overruled by eye. Pointer only |
| `motion_check.py` | Frozen clips: mean difference between the frame at 1 s and the last used frame (`late_change`), and the share of the picture changing by more than 12 levels between them (`late_area`), at 480×270 | No floor recorded (13, Bars) | P04 5.67, B02 4.30, A02 6.06 scored low and were fine by eye. Camera moves inflate it (D08) |
| `judder.py` | The once-a-second double step | Any gap | 14 clips; the owner never noticed it, reviewers g4/g6/g8 did |
| `mend_verify.py` | Double steps left after the mend | 13, Bars | See "The dropped frame" |
| `detail_scan.py` | Fine detail of the clip against its key frame | 13, Bars | 13 Seedance clips restored; 11 Omni clips under the line left alone |
| `idscan.py` | Face match against the reference sheets every half second | 13, Bars (0.363 is SFace's same-person line, not a pass mark) | See `case/issues/identity-and-faces.md` |

<!-- media: id=clipsheet-vs-frames kind=stills shot=B06 before="film v13 frame 5618" after="film v13 frame 5622" labels="Frame 5618|Frame 5622" caption="B06 in film v13: a first/middle/last contact sheet passed the clip, but four frames apart the picture jumps — a cut hidden inside the clip at 10.67 s" -->
*Media:* [Frame 5618 · film v13 · 3:54.1](../media/gen/clipsheet-vs-frames-before.jpg) · [Frame 5622 · film v13 · 3:54.2](../media/gen/clipsheet-vs-frames-after.jpg) — B06 in film v13: a first/middle/last contact sheet passed the clip, but four frames apart the picture jumps — a cut hidden inside the clip at 10.67 s <!-- media-links -->

## Motion failures and their fixes

| Shot | Owner's words | Cause | Fix | Result |
|---|---|---|---|---|
| P07 toast | “敬酒的scene是frozen的。” [O119 #5] [OWN-205] | Made locally with 2.5D and LivePortrait, because Omni takes no audio | Seedance reference + LatentSync, later an Omni take with its own speech (see `09`) | Moves (v16; Omni take v19) |
| D02 side falls | none (reviewers) | Omni and Seedance both left the side waterfalls frozen, at 720p and at 1080p (`fal:seedance-2.5-1080p`, $16.30, 0–4% of frames streaming) | The owner chose “Edit side falls (Recommended)” (about $7): the key frame edited so the side falls become spilling cloud (detail 9.49 against 9.76), re-animated | r10 `use`, usable to 14.0 s, `clip_in` 6 |
| B03–B05 over 镜湖 (Jinghu, the Mirror Lake) | “B03 - B05 手臂姿势像个superman - Can be more natural / relaxed / chill here, 需要跟梦境里李白的心境对应好。” [O170] [OWN-259] | The pose prompt: flat out, arms pressed back, legs trailing. B05's text said "he holds that same flying pose" after earlier takes swung upright | New key frames on the dream sheet: an upright, relaxed drift (御风, riding the wind), arms loose, sleeves floating. B03/B04 on Omni, B05 on Seedance. B05's frame faced the camera and was kept, so its clip text was changed to match (`r7_notes_patch2.py`) | v19. Face match (`idstill.py`, key frames) B03 0.34, B04 0.53, B05 0.35; clip medians (`idscan.py`) B03 0.46, B04 0.51 |
| D08 immortals | “仙之人兮列如麻 - 这神仙们看着像木头人，而且一动不动的，怪瘆人” [O181] [OWN-268] | Static figures; only the camera moved | Same key frame; new video and motion text only, on Seedance: the near crowd walks on toward the stair, heads and robes moving, fewer and more distinct people in front. Restored | v19. The motion measure read 2.12 against the old take's 5.51 because the old camera pull inflated it; judged instead on a full-resolution crop (movement every third of a second) |
| C04 beard | none (reviewers) | The beard tore into ribbons in the wind on Omni rounds 1–3 and Seedance r5 and r8 | Round 4: the key frame edited so the beard hangs straight in still air; the prompt shelters him by the pine trunk (r9 `use`, `clip_in` 1). Round 6, for the face: a new key frame and a Seedance first–last clip (the end frame C04b was redone once: he looked into the lens) | Round 4's r9 in v16–v17; round 6's first–last clip, restored in round 7, in v18–v20 (no `clip_in`) |
| C10 doors | “C10这里突然有个glitch” [O178] [OWN-265]; “这motion是啥，龟派气功吗？！” [O179] [OWN-266] (龟派气功, the "kamehameha" pose) | A burst pose: wide stance, both arms thrust forward. The owner was watching v17; round 6 had already retaken C10 | Retaken with C09 in C09's earlier composition, on Seedance: he shields his eyes as the doors burst at 2.17 s. Restored. The cut enters at the flare: `clip_in` 51, 4 frames before it; the boom 0.21 s after the cut | v19. Earlier takes: rounds 1 and 3 "the doors stop being the same doors"; round 6's first pass "doors glide" |
| C07–C08 storm | “C07-C08 realism得加强，C07人有点飘在背景上，C08 motion得更加realistic一些，然后雨水得更真实一些。” [O175] [OWN-263] | C07 lit soft and even while the storm is dark, no rain on him; a bolt ran to his head. C08 a glossy robe, slabs falling too fast for their size | C07: one light for man and storm (rim-lit by the sky), rain on his shoulders and at his feet, no bolt near him, Omni. C08: real rain, a soaked dull robe, slabs falling at the slow pace of their size over about 4 s, with dust; Seedance, restored. Thunder moved to 5.25 and 7.55 s | v19. C08 face after restore 0.42 / 0.49 / 0.47 |
| B06 eave drip | “屋顶的雨水滴的有点假了” [O193] [OWN-279] | The clip text asked twice for "a drop falls from the eaves" | `video_replace`: the eaves stay still. Omni, mended | v19 |
| C03 dragon | “龙去哪了？” [O174] [OWN-262] | Rounds 1–3 grew a malformed creature from the pool, so round 4 left the dragon to the sound | A new key frame with the dragon in the pool, a `pose2` end frame, Seedance first–last, static camera, restored | v19. Two notes differ on what it shows (a hint of coils, or a head that rises and roars from about 6 s); unclear until someone views v19 C03 from 6 s |
| F01 farewell | “留别这个场景 realism可以再加强一些，包括motion的自然程度” [O184] [OWN-271] | Li Bai and seven friends all held the same cupped salute | New key frame, Seedance: each person does something different (one bows, one grips his forearms, the old man nods), wind in the willows. Restored | v19. Faces 0.67 / 0.63 / 0.57 |

<!-- media: id=b03-flight kind=clip shot=B03 before="film v17 +3.18s" after="film v19 +3.18s" caption="B03: from Superman flight to an upright drift" -->
*Media:* [clip](../media/gen/b03-flight.mp4) · [still](../media/gen/b03-flight.jpg) — B03: from Superman flight to an upright drift <!-- media-links -->
<!-- media: id=o170-superman kind=owner-picture file=p69_a3c8b1b1e69b.webp caption="The owner's note on B03: flat-out Superman flight" -->
*Media:* [the owner's picture p69](../media/owner/p69_a3c8b1b1e69b.webp) — The owner's note on B03: flat-out Superman flight <!-- media-links -->
<!-- media: id=d08-immortals kind=clip shot=D08 before="film v17 +6.76s" after="film v19 +6.76s" caption="D08: wooden immortals, then a crowd that walks" -->
*Media:* [clip](../media/gen/d08-immortals.mp4) · [still](../media/gen/d08-immortals.jpg) — D08: wooden immortals, then a crowd that walks <!-- media-links -->
<!-- media: id=c10-burst kind=clip shot=C10 before="film v17 +4.67s" after="film v19 +1.0s" caption="C10: the kamehameha pose, then shielding the eyes at the burst" -->
*Media:* [clip](../media/gen/c10-burst.mp4) · [still](../media/gen/c10-burst.jpg) — C10: the kamehameha pose, then shielding the eyes at the burst <!-- media-links -->
<!-- media: id=c07c08-storm kind=stills shot=C07 before="film v17 +2.19s" after="film v19 +2.19s" caption="C07: pasted on the storm, then lit by it" -->
*Media:* [Before · film v17 · C07 +2.2 s](../media/gen/c07c08-storm-before.jpg) · [After · film v19 · C07 +2.2 s](../media/gen/c07c08-storm-after.jpg) — C07: pasted on the storm, then lit by it <!-- media-links -->
<!-- media: id=d02-sidefalls-clip kind=clip labels="Seedance 1080p take (r9)|Final" shot=D02 before="store://experiments/tianmu_full_gpt-image-2.6@20/media/journal/media/video-D02.2fd0db0162787e56.mp4" after="film v19 D02" caption="D02: frozen side falls, then spilling cloud" -->
*Media:* [clip](../media/gen/d02-sidefalls-clip.mp4) · [still](../media/gen/d02-sidefalls-clip.jpg) — D02: frozen side falls, then spilling cloud <!-- media-links -->

**Other recurring faults** (from the verdict tables in `notes/ROUNDS.md`; watch for each in every review):

- hidden cross-fades and cuts: TITLE 9.79–10.0 s; A04 sky 7.7–8.7 s (local, kept); A07 3.62–4.38 s, a cut at
  7.46 s and another at 10.04 s; C01 2.58–3.35 s and a cut at 1.42 s; C09 a pop at frame 37→38; D08 end
  cross-fades at 10.4–11.3 s (Omni round 1) and 10.21–11.2 s (Omni's second take, whose verdict is filed in `round3/`); F07 at frames 239/240 and 247/248;
- things that rise out of nothing: C03's creature, E07's leaf, a second Li Bai in C09;
- the topknot turning into a cap mid-clip (C08 three times, C07);
- lightning that lingers for seconds (C05, C07);
- motion in the wrong direction (E06's leaves blow toward the camera);
- smoke that loops (B01);
- props that appear (a court tablet in F04).

## Rerouting from Omni to Seedance

The clip rounds of 16 Dec, in numbers:

| Run | Route | Passed |
|---|---|---|
| Round 1, 60 shots (all but P07, P08), about $48 | Omni | 39 of 60. Batches: b1 6/8, b2 6/8, B05–B12 6/8, C01–C10 2/10, D 7/9, E 4/7, F 5/7 |
| Run 3 | Omni | 2 of 4 (TITLE, A04) |
| Run 4 | Omni | 4 of 15 (B12, E01, E07, F04) |
| Run 5 | Omni | 1 of 4 (B01) |
| Run 8, whole rewrites | Omni | 2 of 7 (C01, C07) |
| E06 locked off | Omni | 0 of 1 |
| Round 3 reroute | Seedance 2.5 | 10 of 12 first takes: A07, D08, F07, C09, C10, B05, C03, C05, C08, E06 (C04 and D02 failed; below) |

Round 1 sent back 21: TITLE, A04, A07, B01, B05, B12, C01, C03, C04, C05, C07, C08, C09, C10, D02, D08, E01, E06,
E07, F04, F07. Seedance's only failures were C04 (beard, r5 and r8) and D02 (side falls, r5, r7, r8 and
the 1080p r9; its "round 3" verdict was on an Omni take). Both were fixed by editing the key frame, not by another take.

The reroute is a per-shot override in `production.json` (`fal:seedance-2.5`, `fal:seedance-2.5-reference`,
`fal:seedance-2.5-1080p`). Round 6 made the first-and-last-frame clips on Seedance for B08, F01, C04, C08, C10 and
F04.

Note the earlier comparison: in the first films (14 Dec) all 118 Omni clips "succeeded" on the first try, about one
minute each. That counts finished jobs, not good clips. Plan per key-frame model was 681 s asked, list price $47.33,
clips 7–15 s.

## `clip_in`

`clip_in` (commit `1f5a4b1`) skips frames at the start of a clip in the edit. Use it for:

- the start frame settling: image-to-video clips often hold or drift for a few frames before moving (E06 1, D02 6 in
  v20; C04 1 in v16–v17);
- landing a cut on an event (C10 51: 4 frames before the flare; the flare moved from frame 52 to 55 when the mend
  lengthened the clip, so `clip_in` moved from 48 to 51).

`clip_in` cannot remove a replay that is in the clip. In round 6, E01 skipped 30 frames and dissolved in, and still
replayed D09's toast; the dissolve made a four-eyed double image (reviewer g7). See `08`.

v20's timeline has `clip_in` on C10 (51), D02 (6) and E06 (1).

## The dropped frame and the mend

**What happens.** The providers make 25 fps internally and deliver 24 fps by dropping one frame in 25: Omni at phase
11, Seedance at 23. The picture steps twice as far once a second. `judder.py` found it in 14 clips: A04, B01, B02,
B07, B12, C02, C06, C07, D01, E05, E06, F04, P03, P05. Reviewers g4, g6 and g8 saw it first; the owner never
flagged it.

**The tool.** `studio/mend.py` puts a flow-interpolated frame (DIS optical flow, midpoint) back at each gap and keeps
the original as `clips/old/<ID>.<n>.mp4`.

- Version 1 (commit `3554643`): detector `beat()`, LIFT 1.18, STANDOUT 0.12, the median ratio per phase. Runs mend2
  (19 clips), mend3 (B10, E02), mend4 (B08, F01).
- Round 7 found that version 1 misplaced frames where the gap's phase drifts 2–4 frames within a clip: A04 5 of 12,
  B03 5 of 13, B06 5 of 12, P05 11 of 11, F07 6 of 12, E02 4 of 11 (reviewers g2, g3).
- Version 2 (commit `116a8de`): SEARCH 5, HIT 1.3, STEP 1.45. `follow()` searches ±5 frames around each expected
  gap and accepts only a clear jump; `steps()` finds lone double steps; `--redo` mends again from the original;
  `--lone` mends lone steps.

**Measure before and after** with `mend_verify.py` (double steps per clip):

- cleared: P03 7→0, A04 9→0, B02 10→0, B03 10→0, B10 10→0, B12 8→0, C02 9→0, C06 6→0, D01 10→0, E06 13→0, P06 4→0,
  D04, D07 and E03 4→0, C03 3→0;
- left: B01 1, B06 1, B07 1, B08 2, C07 3 (real lightning flashes), E02 6, F01 1, F04 1, F06 3, F07 8, P02 1. The
  residues in P05, E05, F07, TITLE and E02 are steps of 0.3–0.6 px on near-still frames, not visible.
- not mended on purpose in that pass: P04, C08, C10, D02, E04. The detector's flags on them were weak and irregularly
  spaced, judged to be motion texture (rain, water, cloud), and no reviewer had seen a step. The round 7 retakes of
  P04 and C10 were then mended (both are in v20's `clips/mended.json`).

`clips/mended.json` lists 34 mended clips in v20. The journal's `_retouched` chain records retouch → mend → restore
by checksum, so a mended or restored clip is still recognised as the accepted take.

**Every mend lengthens the clip by 25/24 (about 4%).** Move everything timed inside it:

- dialogue lines: `mendline.py` slows each line by 25/24 with rubberband and lays it at 25/24 of its onset. P07's
  friend now starts at 1.625 s (was 1.583); P08's line at 2.2917 s (was 2.2083);
- spot effects: P07 clink 1.33 → 1.37 s; C07 thunder to 5.25 and 7.55 s; B08's knock;
- `clip_in`: C10 48 → 51;
- music cues: P07 grew 0.17 s with its slower line, so P08 was shortened 9.0 → 8.8 s to keep M1's length.

<!-- media: id=mend-judder kind=clip shot=B03 before="v18 B03 (mend v1, misplaced frames)" after="v19 B03 (mend v2)" caption="The once-a-second step, and the clip after the second mend" -->
*Media:* [clip](../media/gen/mend-judder.mp4) · [still](../media/gen/mend-judder.jpg) — The once-a-second step, and the clip after the second mend <!-- media-links -->

## Softness and the restore

**Measure.** Every clip comes back at 1280×720 and is scaled to 1920×1080 in the edit. Compare each clip's fine
detail (Laplacian) with its own key frame:

- first measure: Omni median 0.28 (45 clips), Seedance 0.15, Seedance reference 0.16. Softest: C10 0.08, A07 0.09,
  D08 0.11, B08 and P08 0.12;
- `detail_scan.py` (the scale used for the rule): Seedance 2.5, 15 clips, 0.49–0.90 (13 under 0.8, all 0.49–0.73);
  Omni, 45 clips, 0.59–1.07, with 11 under 0.8 (A02, B02, B03, C06, C07, D01, D03, D07, E07, F05, F06). The restore
  line is in `case/13-automated-eval.md`, "Bars"; the ratio sees the whole frame, so depth of field or motion blur also
  lower it (13, Softness).

The owner saw it before the measure did: “这有点模糊” (A07 +1.27 s) [O192] [OWN-278]; “这里稍微有点模糊” (C04
+6.75 s) [O194] [OWN-280].

**Choose the upscaler on two hard clips.** The trial on A07 and C04 cost about $2.30. Detail scores (A07 / C04):
current 33 / 11; Topaz Proteus 100 / 20; SeedVR2 182 / 49; Topaz Starlight 635 / 198; FlashVSR 410 (deprecated).
Starlight won.

**Restore.** `studio/restore.py` (commit `fff03d5`; the lock in `6ee86cf`):

- calls `fal-ai/topaz/upscale/video`, model "Starlight Precise 2.5", upscale factor 1 (same size, more detail), about
  $0.02/s, sending the clip as a data URI;
- rejects any result whose frame count or fps differ from the input, so run it after the mend;
- moves the old clip to `clips/old` and writes notes to `clips/restored.json` under an fcntl lock, so several runs
  can go side by side;
- has `--dry-run`.

Tianmu restored the 13 Seedance clips under 0.8: A07, B05, B08, C03, C04, C05, C08, C09, C10, D08, E06, F01, F07.
$3.16, plus $0.21 for a first B08 request that was stopped. A07 rose from 3.23 to 11.25 on the eye-check scale
(about 3.5 times); framing and motion did not change. D02, F04 and the Omni clips were left alone, the 11 Omni
clips under 0.8 included; none drew a softness note.

**Re-check identity after a restore**: a generative restore can change faces. `idstill.py` on frames 40, 120 and 200
of each restored clip (against the sheets; C04 was 0.56 / 0.57 / 0.57 before): C04 0.55 / 0.56 / 0.65, F01 0.67 /
0.63 / 0.57, C08 0.42 / 0.49 / 0.47, B05 0.29 → 0.31: above SFace's same-person line (0.363) but below the identity
floor in 13, Bars; each was passed by eye.

**Plan the memory.** Restored files are about 3 times larger (A07 20 → 61 MB). The cut grew from 817 MB to 938 MB
and the mixer ran out of memory. Restoring all 62 clips (about $14) was dropped for that reason. Tianmu decision; a
bigger machine would allow it.

<!-- media: id=a07-restore kind=stills shot=A07 before="film v18 +1.27s" after="film v19 +1.27s" caption="A07: Seedance softness, then Starlight restore" -->
*Media:* [Before · film v18 · A07 +1.3 s](../media/gen/a07-restore-before.jpg) · [After · film v19 · A07 +1.3 s](../media/gen/a07-restore-after.jpg) — A07: Seedance softness, then Starlight restore <!-- media-links -->
<!-- media: id=o192-blur kind=owner-picture file=p91_f9a8991f15fe.webp caption="The owner's note: 这有点模糊 (A07)" -->
*Media:* [the owner's picture p91](../media/owner/p91_f9a8991f15fe.webp) — The owner's note: 这有点模糊 (A07) <!-- media-links -->

## What went wrong in Tianmu, and the fix

- **The first review passed everything.** Symptom: 118 clips passed; the owner found 31 faults. Cause: the review
  looked at three frames per clip. Fix: frame-by-frame reviewer subagents with binding verdicts, plus signal gates as
  pointers [OWN-232]. Result: the frame-by-frame review sent back 21 of the 60 round 1 takes.
- **Retakes that repeated the same fault.** Symptom: B05 swung upright three takes running; C04's beard tore four
  times; D02's falls stayed frozen across two models and two resolutions. Cause: the fault was in the key frame or
  in the prompt's body language, and retakes only added notes. Fix: edit the key frame, rewrite the text whole, or
  reroute. Result: all three fixed by round 4 (B05 on Seedance in round 3; C04 and D02 by key-frame edits in round 4;
  all in the v17 cut).
- **Fixes that undid themselves.** Symptom: the mend misplaced frames in six clips. Cause: version 1 assumed a fixed
  gap phase. Fix: version 2 searches around each gap and is checked by `mend_verify.py`. Result: see the counts
  above.
- **The owner reviewed an old cut.** Symptom: notes O178/O179 on C10 described round 5's C10, already replaced in
  round 6. Cause: round 6's cut was not yet in the store when the owner watched. Fix: save the cut before asking for
  review (see `11`).

## Cost and time

- Whole journal (all clip, still, voice and music requests to v20): 443 requests, $374.86. Clips: Seedance 2.5 34
  requests $193.93; Omni 115 requests $92.99; Seedance 1080p $16.30; Seedance reference 8 requests $51.60.
- Round 1 retake: 60 Omni clips, about $48. Round 6: $63.11. Round 7: about $68 charged.
- Restore: $3.16 for 13 clips (plus $0.21 stopped); upscaler trial about $2.30.
- Speed: Omni run 2 made 55 clips in 45 minutes. A first-film Omni clip took about a minute.
- Per second: Omni about $0.0695; Seedance 2.5 720p $0.473; Starlight $0.02.

## Pointers

- Code in the cinema repo: `studio/produce.py` (run, reconcile, import), `studio/mend.py`, `studio/restore.py`,
  `studio/qc.py`, `studio/timeline.py` (`clip_in`).
- Session scripts: the checks (`clipcheck.py`, `motion_check.py`, `judder.py`, `mend_verify.py`, `detail_scan.py`,
  `idscan.py`) are in `eval_utils/`, cleaned; `make_retake.py`, `mendline.py`, `r7_notes_patch.py` and
  `r7_notes_patch2.py` are in `case/scripts/retake/`, as they ran. How to run them:
  `reference/14-pipeline-architecture.md`, "Helper scripts". Some call paid services or the bucket; read before running.
- Verdicts: `store://experiments/tianmu_retake_review@5/clip_round/review/eye/` (rounds 1–4) and
  `store://experiments/tianmu_retake_review@5/rounds_5_7/review/eye/`.
- Mend evidence: `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_checks/mend_verify.json`; restore
  evidence: `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/restore/`; upscaler trials:
  `rounds_5_7/fs/r7_upscale/`.
- Round log and verdict tables: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`; the clip records:
  `store://experiments/tianmu_full_gpt-image-2.6@20/journal/attempts.json`, `clips/mended.json`,
  `clips/restored.json`.
- Commits: `1f5a4b1` (`clip_in`), `3554643` (mend v1), `116a8de` (mend v2), `fff03d5` (restore, `flip`,
  `fix_sheet`), `6ee86cf` (restore lock).
- Related files: `case/05-characters-and-identity.md`, `case/08-continuity-and-coherence.md`, `case/09-lipsync-and-dialogue.md`,
  `case/11-edit-and-finishing.md`.
