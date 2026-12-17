# 13 · Automated evaluation: script checks and reviewer subagents

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you set up the checks for a film: before paying for clips, as each clip lands, on every cut, and
> before the owner watches anything.

**Contents:** In short · Inputs and outputs · Bars · Method: where each check runs · Catalogue of checks · The
subagent audits · Gap analysis · Recommended design for mass production · Brief templates · Rules · What went wrong
in Tianmu, and the fix · Cost and time · Pointers

**In short**

- **Gate before delivery.** Run signal QC, identity, softness, dropped-frame, lip-sync and sound checks on every
  clip before the owner sees a cut. Tianmu's first film had no automatic clip QC, and the owner's first 31 notes
  were the result. Every gate and pass bar, with its number, is in **Bars** below; other files point there.
- **Measures make hints; frames make verdicts.** Scripts, Gemini watches and Gemini listening only point. A reviewer
  subagent confirms or dismisses each claim with frames it pulls itself, or a measurement settles a sound claim
  (AST, Whisper, RMS), before any money is spent.
- **Audit every frame of every cut** with one shot-group reviewer per about 8 shots plus 1 continuity reviewer
  (Tianmu: 8 + 1), on 8×6 contact sheets. In Tianmu this found 273 issues in about 30 minutes; the round 5 re-audit
  found 117.
- **Compare with the last approved take, not only with the prompt,** and make every threshold escalate: a face too
  small to measure goes to a reviewer; a low identity score keeps the take out of the cut until a reviewer passes it.
- **Ask about taste and realism in every brief** (fake extras, pasted-on subjects, wooden figures, cartoon moves,
  oversaturation). Reviewers rate defects; they rate "looks fake" only when asked.

## Inputs and outputs

**In:** the clips (`clips/<id>.mp4`), their key frames and prompts, the per-shot checklists (`key_frame_checks`,
`clip_checks`), the reference sheets (`REF_libai.png`, `REF_libai_dream.png` in Tianmu), the bible, the timeline
(used span = head + dur + tail), the cut, the stems and the mix.

**Out:**
- per clip: `qc` faults with times, `motion.json`, `clipcheck*/ID.json` (Gemini hints), `eye/<ID>.json` (the
  binding verdict `use | trim | retake` with `usable_until`);
- per key frame: `kf_<group>_verdict.json` (`pass | minor | retake` with replacement prompt sentences);
- per cut: `frames.npz`, `flags.json`, the face lineup, contact sheets, and each reviewer's `issues.json`, merged
  into one issue list (`new_issues_*.json`);
- per sound element: AST scores, Whisper/pinyin suspects, ducking statistics, loudness.

## Bars

The one home of every gate and pass bar. Other files give at most a reminder and point here; change a number here
only. Most bars were set after the film from its own numbers and were never enforced while it was made: the last
column says how far Tianmu tested each. Gemini watches and listens have no bar: they are hints only.

| Check | Scorer | Go | Below the bar | Tested in Tianmu |
|---|---|---|---|---|
| Signal faults | `studio/qc.py` over head + dur + tail, counted from the clip's first frame: `check_film` ignores the shot's `clip_in`, so on a shot with one (v20: C10 51, D02 6, E06 1 frames) the span it checks is not the span the cut shows (C10: the last 2.1 s of the used span is not checked, the last 1.1 s not even read) | no `cut`, `dissolve` or `replay` inside the used span | a stop: retake, or trim to `usable_until`. Its other kinds (`change`, `jump`, `jolt`, `flicker`, `held`, `beat`) are hints for the eye reviewer, although `qc` exits 1 on any of them (`mouth` is a function `check_film` never calls) | 17 of 22 known timing faults (18 with the replay); 4 misses and many false alarms (see Signal QC) |
| Frozen clip | `motion_check.py` (`late_change`, `late_area`) | **no floor was recorded**; values were judged by eye | suggested, untested: `late_area` under 5% → eye review | fine clips scored low (P04 5.67, B02 4.30, A02 6.06); a camera move inflates it (D08) |
| Dropped frames, after the mend | `mend_verify.py` | 0 double steps and 0 half steps | mend again (`--redo`, `--lone`). Real flashes, and steps of 0.3–0.6 px on near-still frames, pass (the residues Tianmu kept are in 07) | the owner never saw the beat; reviewers g4, g6 and g8 did; audit3 caught the first mend 4 frames off |
| Softness | `detail_scan.py`: mean \|Laplacian\| of clip frames 12 and 48 against the key frame, whole frame, both at 1920×1080 | ratio ≥ 0.8 | look at a crop first (see Softness, "What the ratio cannot tell"); then restore with Topaz Starlight, frame count unchanged; re-measure and re-check the face | set from two owner notes on clips with detail ratios A07 0.49 and C04 0.73 (C04's 0.73 here is softness; its identity scores are under Identity). Only the 13 Seedance clips under 0.8 were restored; 11 Omni clips under 0.8 (lowest B03 0.59) were left and drew no note |
| Lead identity, key frame | `idstill.py`: the best SFace cosine of any face in the frame against both sheets | ≥ 0.70 | 0.50–0.70: a stop until a reviewer compares the face with the sheet and passes it in writing. Under 0.50: retake (a `FACE` retouch with the sheet first). No face found: a reviewer judges it against the sheet | proposed after the film. Final frames passed by eye in the review band: D01 0.68, F03 0.64, C01 0.55. B03 (0.34) and B05 (0.35) were kept under 0.50, by eye |
| Lead identity, clip or cut | `idscan.py` on the used span, a frame every 12 | median ≥ 0.70 and low ≥ 0.50 | a stop: the take stays out of the cut until a reviewer passes it against the sheet in writing, or it is retaken. No retake line below the floor was tested | proposed after the film. The owner called out E01 (0.47) and D01 (0.59) (`idscan.py` medians, round 6 cut). Shipped under the floor after an eye check (round 7 `idstill.py` on sampled clip frames: medians, and for C08 and C04 three frames after the restore): C08 0.42–0.49, F03 0.49, B03 0.46, D01 0.55, E01 0.54, C01 0.58, C04 0.55–0.65. C01's take 1 (median 0.34) was retaken |
| Faces under 70 px | `idscan.py` skips them | — | a shot with the lead and no measurable face goes to an eye review against the sheet; never a silent pass | C01 and F03 were skipped; the owner caught both |
| Lookalikes | SFace of every face other than the lead's against the sheets. Tianmu had no script (`idscan.py` keeps only the face closest to the sheet); since round 11 it is `eval_utils/lookalikes.py` (`--line`, default 0.36) | every other face < 0.36 (SFace's same-person line). Untested as a stop: it would have stopped two shots that passed by eye | retake: describe the other person by who they are, and set the shot's `ref_lead` | never run as a check. The round 6 `idscan.py` scan measured two non-lead faces where they were the closest to the sheet: P07's friend (after the O127 fix) median 0.411, low 0.377; D04's immortals 0.391. Both are over 0.36, and both shots passed: a reviewer's eye decided, not the line. P07's friend [O127] and D08's two doubles were caught by eye |
| Look regression | Tianmu had no script; since round 11 it is `eval_utils/look_regression.py`. Per shot, mean and 95th-percentile HSV saturation and mean luminance of the frames the cut shows, against the last approved take of the same shot and the film's look reference (`frames.py` already stores each frame's mean saturation and luminance) | each within +25% (a fall of 25% is a change too; Tianmu tested only a rise) | a flag, not a gate (the line is untested): compare the two side by side by eye. A change no note asked for goes back to the approved look (hard limit 3); a change a note asked for goes to the owner side by side in the round report | not run. The one tested point: the owner rejected 32–61 → 69–106, about +80% [O131]. The 25% line is a guess |
| Lip sync | `lipscore.py` | the bar is in `case/09-lipsync-and-dialogue.md`, "Checks" (it is relative to the take's own lag) | a person signs off | see 09 |
| Recitation | Whisper + pinyin (`studio/voicecheck.py`) | 0 wrong syllables | a person's pick in `voice/choices.json` | blind to tones and homophones (see 10) |
| Score instruments | AST, 10 s windows | every forbidden class under its threshold (Music instruments, below) | reject the take | calibrated on 61 real instruments |
| Mix rides | `duck_curves.py`, `duck_stats.py` | no return to full level faster than about 5 dB/s; held through pauses under 8 s | change the ride settings in `studio/mix.py` | 45 → 15 returns, fastest 8.7 → 4.7 dB/s |
| Sound effects | AST event tags on the effects stem (`ast_events.py`); onsets measured on the stem, 10 dB over the floor | the top label in the intended family (a bell reads as a bell); the onset on the event frame. **No numeric pass mark was set** | replace the recording, then re-time it (10, "4. Spot effects") | after the fix: the bells Church bell .54–.78; the gate Bang .09 / Door .06 (was Bang .31 / Explosion .16) |
| Cue joins | the music stem's RMS across every join, and the cue fades in the timeline | no cut from full level; no hole under about −40 dB unless intended | a longer crossfade, or raise the hole | 380 s fixed with a 3 s crossfade; 498 s intended; 652 s raised from −50 to −35 dB |
| Loudness | `studio/mix.py` `lufs()` (ffmpeg `ebur128=peak=true`), written to `mix/mix.json`; the method is in 10 | −16 ±1 LUFS integrated; true peak ≤ −1 dBFS | master again | every Tianmu mix met it (v20 −16.1 LUFS, peak −1.7 dBFS); never pushed |
| Binding clip verdict | eye reviewer (Template B) | `use`, or `trim` with `usable_until` past the shot's span | retake | the only check that decides; round 1: 39 of 60 Omni takes |

**SFace's own line, 0.363, is not a pass mark.** It is the model's same-person threshold (cosine): above it, two faces
are probably the same person. A younger man with a short beard can clear it. Use it only as the lookalike line (0.36)
and as a sign that a face is him at all. Two references appear in the record: against the sheets (`idstill.py`,
`idscan.py`; the bars above) the nine best shots scored 0.71–0.89; against the mean face of those nine shots (the
round 5 grid and the round 6 stills only) they scored 0.84–0.90. Don't compare numbers across the two.

**Audit pass bars** (the full-cut audit, Template C):

- **Before the owner watches a cut:** the latest every-frame audit of that cut has 0 blockers, each checked with
  frames; every major is checked and either fixed or shown to the owner with stills; the cut is saved
  (`reference/15-storage-and-records.md`). Tianmu did not meet it: the owner watched round 5's cut (v17), whose audit had 0
  blockers and 11 majors, while round 6's fixes sat unsaved (the storage token had expired).
- **To end a goal loop:** an audit with no blocker and no major, and the owner's sign-off; or the owner pauses the
  loop. Tianmu's goal, "until all issues are resolved", could not end that way: minors never reached zero (106 of
  the round 5 audit's 117). The owner paused it after round 7's audit [O188]; rounds after a pause follow
  `case/12-review-loop.md`.

## Method: where each check runs

Tianmu's order during the retake (16 Dec):

1. **Key-frame reviewers** (subagents) read every new key frame against the key-frame brief, the bible and the
   shot's `key_frame_checks`.
2. **Signal gate on each clip:** `studio/qc.py`, plus `motion_check.py` for frozen clips.
3. **Gemini watch of each clip** (`clipcheck.py`, started by `gate_loop.sh` as clips arrive).
4. **Eye reviewers** (subagents, about 8 clips each) give the binding verdict per clip. Steps 2 and 3 reach them only
   as hints to check.
5. **Sound checks:** AST instrument gate on score takes; Gemini listening for mood and fit; AST on sound effects;
   Whisper with pinyin on the recitation; ducking curves; loudness (LUFS, LRA); Gemini listening to the whole mix in
   one-minute pieces, with every claim measured.
6. **Full-film audit of every frame** by 9 reviewer subagents (8 shot groups plus 1 continuity), on contact sheets,
   with machine flags as hints (`frames.py`, `flags.py`, `check2.py` (later dropped), `lineup.py`, `audio.py`). Run three times:
   audit (BRIEF.md), audit2 (BRIEF2/BRIEF3), audit3 (BRIEF4).
7. **Targeted scripts added after misses:** `idscan.py` (identity), `detail_scan.py` (softness), `judder.py` +
   `mend.py` + `mend_verify.py` (dropped frames), `lipscore.py` (lip sync), `grade_match.py` (colour).
8. **The owner watches.** Their notes go back into the loop (see 12).

The key fact: before the owner's 21 + 10 notes [O119, O120], the delivered pipeline had no automatic clip QC at all.
`studio/qc.py` was written afterwards and calibrated on the faults the reviewers found.

## Catalogue of checks

### Signal QC: `studio/qc.py` (the "QC gate")

| Kind | Meaning | Fault? |
|---|---|---|
| `cut` | a hard cut inside a clip | yes |
| `change` | the picture turns into another within about 1/3 s once the camera move is removed | yes |
| `dissolve` | middle frames are a mix of the two ends | yes |
| `jump` | one frame changes several times as much as its neighbours | yes |
| `jolt` | a burst of motion | yes |
| `flash` | lightning and the like | no (`NOT_FAULTS={"flash"}`), listed so an unwanted one is seen |
| `flicker` | brightness jumps and comes back within 3 frames | yes |
| `held` | a still picture being panned (2.5D fake motion) | yes |
| `replay` | the shot opens on an earlier picture of the shot before | yes |
| `mouth` | the mouth hardly moves while the line is heard | yes, but only as the function `qc.mouth()` (tested in `tests/test_qc.py`): `check_film` never calls it, so `python -m studio.qc` never reports it |
| `beat` | the once-a-second dropped frame | yes |

Its docstring draws the line: "What has to be understood (two suns, a hat, a face that is another man's, the
period) is judged by eye against the shot's checklist."

- **How:** frames scaled to 160x90, window K=8. Camera motion removed by phaseCorrelate, then ECC affine alignment.
  Farneback optical flow for motion; HSV-histogram Bhattacharyya distance for picture change; a z-scored RMS change
  over ±K and ±2K frames; a mix residual for dissolves. `check_film` reads `clips/<id>.mp4` over head+dur+tail+1 s from its first frame (it ignores `clip_in`).
- **Thresholds:**
  - cut: `CUT_MAD=22.0` or `CUT_HIST=0.30` (either one over its line makes a cut, unless it is a flash; `qc.findings`);
  - change: `CHANGE_RATIO=2.4`, `CHANGE_MIN=0.30` (was 0.40, which missed E04's hidden dissolve);
  - dissolve: `MIX=0.5`;
  - held: `HELD=0.45` (median residual after removing the camera move);
  - replay: correlation > `REPLAY_CORR=0.8`, best − last > `REPLAY_GAIN=0.2`, and not in the last second;
  - jump: `JUMP_MIN=3.0`, `JUMP_RATIO=3.2`, and |Δlum| < 1.5 (added because storms made it noisy);
  - flash: a rise above 12 that falls back below 0.35×rise within fps frames (added because lightning read as cuts);
  - jolt: flow > median + 12·MAD + 0.6;
  - flicker: |Δlum| > 5 and back within 2 frames;
  - mouth: lip-to-rest ratio < 1.3.
- **Run:** `python -m studio.qc films/<id> [--only ...] [--out ...]`. Exit 1 if any fault (any kind but `flash`)
  falls inside the clip's first head+dur+tail (the used span only on a shot without `clip_in`); only `cut`, `dissolve` and `replay` are stops (Bars).
- **Tests:** `tests/test_qc.py` (100 lines), on a synthetic 260x700 σ=4 blurred texture panned at 0.25 px/frame with a
  0.6 px sway: clean take, hidden cut, hidden dissolve, lightning, the 1-in-25 beat, a held still, a fault outside
  the cut, a replay, a mouth.
- **Record:** recall **17/22** timing faults on the delivered clips, **18/22** counting the replay. Hits: A06, A07,
  B02, B06, C01, C02, C05, C09, D01, D02, D05, E03, E04, E05, F01, B10, E06, and E01 (replay: E01 opened on D09's
  first frame at correlation 0.87, against 0.50 for D09's last frame). Later it located A07's cross-fade (10.17 s;
  the reviewer measured the start at frame 241 = 10.04 s) and the start step from key frame to model picture, which
  led to the `clip_in` field (commit `1f5a4b1`: C04 1, E06 1, D02 6, later E01 30; v20 keeps C10 51, D02 6, E06 1).
- **Misses (4 of 22):** B08 whip (flow 1.30 under the 2.61 threshold); C10 slow transparency (slower than any
  window); D08 end dissolve (ratio 1.8 under 2.4); E02 snap at the very start of the clip.
- **False positives:** lightning as cuts (before the flash rule); storm noise as `jump` (before the Δlum rule); in
  audit3, 39 "cut or jump" flags were mostly fades and flashes, and 5 frozen spans were the slate and the credits.
- **Cost:** local CPU, no paid calls. Per-clip runtime not recorded (unclear; time one clip to settle it). The
  whole-film `frames.py` it grew out of took 513 s.
- **Use:** on every clip, as a hint generator and a **hard stop for `cut`, `dissolve` and `replay` inside the used
  span**. Recalibrate per model; keep the synthetic tests.

### Frozen clips: `motion_check.py`

- **How:** 480x270 grey frames, 5x5 blur. `late_change` = mean |frame[end] − frame[1 s]|; `late_area` = share of
  pixels changing by more than 12 levels; per-second steps printed. Output `motion.json`. Seconds per clip.
- **Record:** low motion in P04 (5.67), B02 (4.30), A02 (6.06). It did not confirm the Gemini gate's "P04 is frozen": the lead reviewer passed P04 by eye (a static camera and the
  slow acting the prompt asked for; `eye/P04.json`). The
  frozen toast in the delivered film (P07 [O119]) predates it. No fixed pass threshold was recorded; values were
  judged by eye.
- **Use:** a cheap pointer on every clip; set a floor per route before trusting it (Bars).

### Gemini watching each clip: `clipcheck.py` + `ears.py` (the "Gemini gate")

- **How:** `ears.ask(path, question, model="gemini-pro-latest", want_json=True, fps=None, width=854)` sends the clip
  inline to `generateContent`; clips over 18 MB are re-encoded at `width`, crf 26; temperature 0.2; JSON answer.
  `clipcheck.py` runs `qc` on the listed clips, then asks with `clip_q.md` filled with the clip prompt, its used length and its
  `clip_checks`, six clips in parallel; it prints `gemini=<verdict> <usable_until> qc=[...]`. Per-shot CHECKS lines
  were hard-coded for D01–D09 and the round 6 shots, e.g. `NO_CUT` = "No cut, dissolve, crossfade or transition
  inside the clip". `gate_loop.sh` checks each clip once it has sat unchanged for 30 s.
- **Round 1 used Gemini's default 1 fps and 854 px** and "flags almost every clip as 'morphing'". The `ears.py`
  comment: "Gemini's default is 1 fps, too few to tell motion from morphing". Round 2: `fps=6, width=1280`, a
  calibrated severity scale (blocker/major/minor) and "ordinary motion is not a problem".
- **True catches:** at 6 fps, not P04 "frozen" or P05's doors closing: measured and checked by eye, both were false
  (`eye/P04.json`; P05 "the gate stays open"), though 1 fps tiles "would have missed" them.
  In round 6 it flagged all six first-pass failures (B08, F01, C04, C08, C10, F04), with real faults: B08's board
  warps after 3.5 s; F01's friend grows a beard, hands melt (the bundle becoming a scarf was found by eye); C04's goatee vanishes; C10's
  doors glide open slowly; F04 a tablet appears at 7.2 s (the gate's only F04 finding; the glance at the lens at
  1–2.5 s and the beard lost in profile were found by eye; `r6_checks/gate_*.txt`).
- **False positives:** at 1 fps nearly everything; at 6 fps A05/A06 "melting" (parallax), B02 "reeds melting", B03
  "sash multiplying" and "dark rigid object", P03 "mouth opens/steam", F01 "friends' faces morph", F02 "antlers
  morph", F03 "legs melt", P06 "futou turns to a bare head at 4 s" (not in the frames), B10's "black band" (his hair
  tie). Round 6, second pass (the six retaken with Seedance first and last frame): "The gate flagged all six; by eye five
  are good and one is not." (`verdicts_r6b.md`: overruled 5 of 6; F04's real fault, a look into the lens, it named as a freeze).
- **Misses:** TITLE "use" despite a ridge cross-fade at 9.79–10.0 s; C09 "use" wrong; D08 "no dissolve" wrong; F04
  "holds no tablet" wrong; A08 "no roll" wrong (the frame rolls about 16°); A07's cross-fade put at 9.5 s, really
  10.04 s.
- **Verdict in the record:** "Gemini judgments of lip sync and the clipcheck gate are unreliable." "At 6 fps it still
  both over- and under-flags."
- **Cost:** Gemini Pro video tokens; per-clip cost not summarised (unclear; the saved `usage` field would settle it).
  A few clips a minute at six in parallel.
- **Use:** hints only, never a verdict. Always ≥6 fps and ≥1280 px, with the shot's checklist.

### Identity: `idscan.py`, `idstill.py`, the face lineup

- **How:** one pass over the cut, a frame every `step` frames (default 12, every half second). YuNet
  (`face_detection_yunet_2023mar.onnx`, score 0.8) finds faces; SFace (`face_recognition_sface_2021dec.onnx`) embeds
  them. Its `shots.json` is the audit's (from `shots.py`: id and frames), not the film's export. Per frame it keeps the
  face closest to either sheet, so a crowd does not hide the lead. **Faces narrower than 70 px are skipped.** Per shot:
  median, low, frame of the low. SFace's same-person threshold is 0.363 (cosine). `idstill.py` scores stills: the best
  face in the frame against both sheets, with no size limit. The earlier `lineup.py` wrote `face_lineup.jpg` (24 faces;
  23 in audit3) for reviewers.
- **Record:** audit 1 lineup: "the identity drift shows plainly across B12, C02, C04, C08, D01, E02 and F01". Round 5
  grid and round 6 stills, **against the mean face of the nine best shots, not the sheet**
  (`identity_stills_r6.txt`): C08 0.72, D01 0.69 (round 5); B10 0.64, C04 0.73, C08 0.58, D01 0.76, F01 0.61, E02 0.33
  (round 6; the same stills against the sheets: 0.73, 0.63, 0.55, 0.74, 0.74, 0.42). Good shots score 0.84–0.90 on
  that mean, 0.71–0.89 against the sheets. Round 7 scan of the round 6 cut, against the sheets: good P08 0.89, P03
  0.81; low E01 0.47, D01 0.59 (low 0.46), E02 0.58, C04 0.58, B10 0.64, D03 0.72 (low 0.52). D01's round 5 take: key
  frame 0.59, clip 0.27–0.57. C01 take 2 0.58 (take 1 0.34). F01 face 0.37 in audit 1.
- **Misses:** C01 and F03 were "too small or turned for the scan", and the owner flagged exactly these (“C01看着不像
  李白” [O173]; “这个scene有点不像李白” [O185]). SFace is weakly discriminative: P04 and F01 read low because of other
  faces. It cannot see a lookalike: P07's friend with Li Bai's face [O127] would score *high*.
- **Use:** on every clip and every cut, with three additions, all in Bars: an eye review when no face is measurable;
  a lookalike check on every other face; a per-shot floor that stops the take until a reviewer passes it.

### Softness: `detail_scan.py` and `studio/restore.py`

- **How:** frames 12 and 48 at 1920x1080 against the key still resized to 1920x1080; score = ratio of mean
  |Laplacian| energy. Output `detail_scan.json`. Seconds per clip.
- **Record** (`r7_fix/detail_scan.json`): Seedance 2.5, 15 clips, 0.49–0.90; **all 13 under 0.8 (0.49–0.73) were
  restored** with Topaz (`fal-ai/topaz/upscale/video`, "Starlight Precise 2.5", upscale_factor 1, $0.02/s; refused
  unless frame count and fps are unchanged) for **$3.16**. Omni, 45 clips, 0.59–1.07; **11 were under 0.8 (A02, B02,
  B03, C06, C07, D01, D03, D07, E07, F05, F06) and none was restored**: the session chose to "restore only the soft
  clips (Seedance-route clips with low ratios…)". A07 sharpness 3.2 → 11.3 (about 3.5x). C04's face after the restore:
  0.55 / 0.56 / 0.65. `restore.py`: "a Seedance 2.5 clip keeps about half of what a Gemini Omni clip keeps".
- **What the ratio cannot tell.** It compares the whole frame. Shallow depth of field, motion blur, rain or mist, a
  push-in that changes the framing, or a subject that turns away all lower it, just as model softness does. So a low
  ratio is a pointer, not a verdict: before paying for a restore, compare the same full-resolution crop of the subject
  in the key frame and the clip. A measure inside the face box was never written (unclear whether it would separate
  the two).
- **Gap:** built after the owner's notes “这有点模糊” [O192] (A07) and “这里稍微有点模糊” [O194] (C04).
- **Use:** every clip; the restore line is in Bars.

### Dropped frames: `judder.py`, `mend.py`, `mend_verify.py`

- **What:** providers convert 25 fps to 24 by dropping 1 frame in 25 in many files (14 clips in round 5's scan, not
  all), so motion jumps two frames' worth once a second (seen in Omni's and Seedance's own files); lone double steps; misplaced mends.
- **How:** `judder.py`: grey 192x108 differences, ratio to a 9-frame local mean, spikes at r > 1.45, a search over
  periods 23–26 and every phase. `mend.py`: W,H=192,108; `LIFT=1.18`, `STANDOUT=0.12`, `SEARCH=5`, `HIT=1.3`,
  `STEP=1.45`; `beat` takes the median ratio at each of 24 phases; `follow` tracks the gap ±5 frames second to
  second (added in round 7 because the gap drifts); `steps` finds lone double steps; `between` builds the missing
  frame by DIS optical flow both ways; originals kept as `clips/old/<id>.<n>.mp4` and listed in `clips/mended.json`;
  options `--redo`, `--lone`, `--dry-run`. `mend_verify.py` counts double steps (r ≥ 1.45 with both neighbours
  < 1.18) and half steps (two neighbours both between 0.3 and 0.68: a frame inserted where none was missing).
- **Record:** round 5: `judder.py` found **14 clips** with the drop (audit2 reviewer g8 saw it by eye first, then g4
  and g6). Round 6 mend (`3554643`): 19 clips, then B10/E02 and B08/F01. Audit3 found the mend misplaced: g3 B03, B06,
  B01 (major); g2 A04 still stutters, inserted frames 4 frames off; g6 D01, D04, D07 not mended; g1 P06, P02 not
  mended; g7 E03. After `follow ±5`, `--redo` and `--lone`: P03 7→0, A04 9→0, B02 10→0, B03 10→0, B10 10→0, B12 8→0,
  C02 9→0, C06 6→0, D01 10→0, E06 13→0, P06 4→0, D04/D07/E03 4→0, C03 3→0; residuals B01 1, B06 1, B07 1, B08 2, C07 3
  (real flashes), E02 6, F01 1, F04 1, F06 3, F07 8, P02 1.
- **The owner never flagged stutter.** The automation caught it first.
- **Use:** every provider clip: detect, mend, verify. A mend is done only when `mend_verify` passes (Bars).

### Lip sync: `lipscore.py` (with `lipcmp.py`, `lipcurve.py`, `lipfit.py`)

- **How:** LivePortrait's 203-point landmark model tracks the mouth's opening; the line's loudness, band-passed at
  150–3500 Hz, is taken per frame. The score is their correlation at the best lag, plus the mouth's spread in silence
  against its spread in speech. `lipcurve.py` gives the full lag curve.
- **Context:** built after “Visual flaw: The lipsync is still far from realistic” [O167] and the three-way comparison
  the owner asked for [O169]. The `qc` `mouth` rule would only catch a closed mouth, and `check_film` never runs it. Gemini's lip-sync judgments were
  recorded as unreliable.
- **Use:** every speaking shot, on the clip and again on the cut. The bar, the Tianmu scores and what the score
  cannot tell are in `case/09-lipsync-and-dialogue.md`, "Checks"; a person signs off.

### Colour: `grade_match.py`, and the missing saturation check

- Round 6's `grade_match.py` pulled 15 shots toward their neighbours with an ASC CDL. **Nothing checked a take against
  the approved look.**
- Misses: “Color is too saturated, and the scenes are not as aesthetically pleasing.” [O131] (saturation measured
  afterwards: **69–106 against the original's 32–61**, caused by the new "celestial" grade wording plus GPT Image's
  own saturation); and again “It's so ornated and saturated.” [O187].
- **Add:** the look-regression check in Bars (no script at the time; round 11 added `eval_utils/look_regression.py`; `frames.py` already stores each frame's mean saturation
  and luminance). The 32–61 → 69–106 figures were measured by hand after the owner's note.

### Recitation: Whisper with pinyin (`studio/voicecheck.py`, `audio.py`, `pinyin_check.py`)

- **How:** Whisper (`models/whisper-turbo`, about 1.6 GB on disk; `studio/voicecheck.py` loads it at float32) transcribes each TTS take; the text is compared
  "syllable by syllable, in pinyin, so homophones count as correct"; the take with the fewest wrong syllables wins
  and is split at pauses; a person's pick in `voice/choices.json` overrides.
- **Suspects found:** 6b 剡 shàn→shān; 11b 巅; 12a 雨 possibly missing; 18b 嗟→"浅"; 11a 殷; 13a 缺 quē→qū; 17a 鸾
  luán→lún; 18a 魄 pò→pū.
- **False alarms:** 天姥 heard as 天母 and 著 as zhuó are correct readings (pypinyin). It dismissed Gemini's "吴越
  omitted" and the 姥/倚石 claims.
- **Use:** every voice take, with a per-film list of special readings (polyphones, archaic readings).

### Music instruments: AST (`ast_tag.py`); CLAP abandoned

- **How:** AST AudioSet classifier (`MIT/ast-finetuned-audioset-10-10-0.4593`), 10 s windows, 5 s hop. BAD
  thresholds: bowed/section/violin .15; cello/double bass .10; orchestra .20; brass .15; horn .10; synth .15;
  electronic .20; choir .15; singing .20; piano .20; organ .15.
- **Calibrated on 61 labelled real instruments** (ccmusic-database/instrument_timbre): guqin, guzheng, pipa and
  konghou score about 0.01 on bowed classes; erhu/huqin score Violin 0.2–0.7; sheng reads as Clarinet; suona/guan as
  Trumpet/Brass.
- **Record:** whole music stem: piano .153, choir .001, synth .006, bowed .155 at 195 s. M4 peaked at bowed .141 and
  was accepted after a spectrogram. In the first retake score round, Gemini listening rejected **19 of 23 Lyria
  takes**; AST then became the gate. Rule: "AST is the instrument gate … `music_check.py` (Gemini, primed) is for
  mood and fit only."
- **CLAP** (`laion/larger_clap_music_and_speech`) "labels nearly everything 'erhu solo'"; it also crashed (`.norm`,
  fixed with `pooler_output`). **Gemini as an instrument namer** "says 'erhu' on plucked music and calls sheng
  'cello'/'synth'".
- **Use:** AST on every music take and the final stem. Not CLAP. Never Gemini for instruments.

### Sound effects: AST event tags (`ast_events.py`, `ast_tag.py`, `stem_check.py`)

| Effect | AST before | Replacement | AST after |
|---|---|---|---|
| chime_stone | "Ding / Bicycle bell" .40–.59 | dropped: no CC0 recording of a stone chime was found | — |
| bell_bronze | "Ding / Clang / Doorbell" .61–.87 | Freesound 329324 (a CC0 funeral bell), its 14.7–21.6 s at rates 0.8, 0.7 and 0.9 with hall reverb | Church bell .66–.78 |
| bell_temple | "Tuning fork / Sine wave" .48 | Freesound 329324, its 21.75–28.9 s at rate 0.7 with valley reverb (the pitched-down bell alone scored Church bell .70–.81) | Church bell .54 / Bell .30 |
| gate_boom | "Bang .31 / Explosion .16" | Freesound 367221 / 402465 (Door) | Bang .09 / Door .06 / Slam .06 |

Committed as `704be78`. Round 5 re-timed effects to the frame: P05 boom dropped; P07 clink 1.33 s; B08 knock 4.45 s;
B11 crow 2.45 s; C03 roar 2.6 s; C10 boom at the doors' parting 2.21 s; D06 plucks 1.1 s and 3.9 s. Ambience beds
became CC0 FSD50K field recordings. **Use:** check every library effect's AST label against its intended class, and
time it to the picture event.

### Ducking and pumping: `duck_curves.py`, `duck_stats.py`

- **How:** rebuilds the mixer's fader rides per 10 ms block from `studio/mix.py`; counts returns to full level and
  their speed.
- **Record:** before, **45 returns**, fastest **8.7 dB/s**. Fix `RIDE_HOLD 8`, `RIDE_UP 4`. After, **15 returns**,
  fastest 4.7 dB/s, median ride −7.4 dB. Test `test_a_breath_between_lines_of_a_passage_is_held`; 355 tests pass.
  Earlier (phase 4), the ride-under cut the median dip from 13.7 to 7.9 dB.
- **Use:** every mix; the bar is in Bars.

### Loudness

- Integrated LUFS, LRA and true peak of the mix and each stem, by `studio/mix.py` `lufs()` (ffmpeg
  `ebur128=peak=true`), written to `mix/mix.json`. mix8: −16.2 LUFS, LRA 9.9, peak −1.7 dBFS; stems vo −28.2, music
  −34.1, amb −37.3, sfx −37.3. mix12: −16.1 LUFS. The bar is in Bars; the method and the final values are in
  `case/10-voice-music-sound.md`.
- Limit, from the audit2 film reviewer: "Audio statuses come from a loudness measurement only. I did not listen".

### Gemini listening: `mix_check.py`, `music_check.py`, `take_ears.py`, `cue_ears.py`, `stem_check.py`

- **`mix_check.py`:** the whole mix in **62 s pieces every 58 s**; the prompt gives the shots on screen, caption
  times and texts, cues with allowed and forbidden instruments, effects with times. It asks for problems of kind
  pumping, intelligibility, recitation, music_era, music_fit, edit, level, sfx or other, each with a severity:
  "blocker = clearly heard by anyone on one viewing; major = a careful listener would notice; minor = barely
  noticeable." Instruction: "Be concrete and sceptical; do not praise." After a false "cut word" at 407.4 s (its own
  piece boundary), a piece never ends inside a line.
- **`music_check.py`:** scores fit and modern_feel per take (M1_s1: fit 10, modern_feel 1–2).
- **Neutral listening:** `take_ears.py` and `cue_ears.py` listen twice per take with no instrument named; a take
  passes only if neither names a bowed, keyboard, electronic or sung source (the `BAD` regex excludes sheng and mouth
  organ). `stem_check.py` listens to one stem neutrally.
- **Record (every claim measured first):** dismissed: synth/choir (AST), "吴越 omitted" (Whisper), 姥/倚石, "Music
  cut at 48 s", "Hole at 176 s", "M9 cut at 574 s", the cue join at 498 s, the D06 zither (AST "Harpsichord .15").
  Real: pumping; the cue join at 380 s (3 s crossfade); a −50 dB hole at 652 s (raised to −35 dB); "Gate boom
  missing" at 42.5 s; "clog knocks" at 253.6 s. "Storm cut off at 380 s" was kept. Of about 15 claims on mix8, three
  were real.
- **Use:** hints only; measure each claim (AST, Whisper, RMS holes, cue joins); never let it name instruments.

### Whole-film flags for the audit: `frames.py`, `flags.py`, `check2.py`, contact sheets

- **`frames.py`:** every frame's MAD, histogram distance, Farneback flow, luminance, saturation, phash, YuNet/SFace
  faces → `frames.npz`. **513 s** for the film.
- **`flags.py`** (audit 1): hidden cuts B06 @5620, C01 @7344, F01 @13838, C08 @8847 (lightning), E02 @12054–55, F07
  @15617–21; motion B02 @4416, E06 @13290; repeat E07 = E06 (13418 ≈ 13106).
- **`check2.py`:** camera-only residual and loose repeat correlation, about 1 GB of RAM; "not discriminative (P07 not
  flagged)". The D09→E01 replay was not caught by the hash; the later `qc` replay rule caught it.
- **Contact sheets** (`sheet_one.sh`, later `sheets.sh`): 8×6 = 48 labelled frames per sheet; 360 sheets plus 189
  stills (audit 1, on the v13/v14 cut of 16586 frames; it is not the longer cut, so why it took more sheets is not
  recorded), 340 sheets and 186 stills (audit2, 16668 frames). A bug made one sheet per frame (`-frames:v` limited the
  output, not the input); fixed with `-t` and trim, and all 360 sheets verified. `clipsheets.py` makes per-clip
  sheets: every frame of the used span + 1 s at 240×135, spare frames marked red.
- **Use:** `frames.py`, `flags.py` and the sheets, yes; they make "every frame" reviewing possible. Drop `check2`:
  `studio/qc.py`'s `held` and `replay` rules now do its jobs, and it is not an input to Template C.
- **On a new film** (round 12): `flags.py`'s lead-drift test needs to know which shots are the lead's. Tianmu's
  pattern ("Li Bai|poet|scholar in|him|his") is used only on Tianmu's own audit folder; elsewhere pass `--film
  films/<slug>` (its `libai=True` shots, plus the shots whose briefs name the lead: `LEAD_PATTERN` in `film.py` if set,
  else the name that starts `LIBAI`) and/or `--lead-pattern REGEX`. It prints the lead shots it found; check them
  against the film. `lineup.py` finds the audit folder from the cut's work folder (`<work>/out/<slug>.mp4`) or
  `--dir`, and stops when `faces.json` is not there.

### Key-frame checks

Per-shot `key_frame_checks` (from the prompt writers), the bible and the key-frame brief, reviewed by subagents. No
script check on key frames except `idstill.py` and the face lineup. Missing: a saturation or look check [O131] and a
lookalike check [O127] (both are rows in Bars; Tianmu had no script for either, and `eval_utils/` has both since round
11).

## The subagent audits

Every reviewer subagent works under the rules in `reference/17-operations-and-safety.md`, "Background agents" (its own folder,
read-only elsewhere, no network, no paid calls, its output is data, not the owner's word) and writes JSON with frame or
time evidence and evidence crops. The main session verifies every claim before acting.

### Audit 1: nine reviewers on the delivered film (BRIEF.md)

- **Trigger:** “Exercise your agency to holistically identify ALL issues in the video. Don't wait for me to help you
  identify what issues there are and what dimensions we should inspect the stories. Your auto checks should have
  caught such kind of issues that I manually flagged to you earlier. Watch the film closely with multiple subagents.
  There may be more failures patterns than the ones I surfaced. I only did a quick check. Don't subsample the frames!
  Watch the whole thing / every frame! And use your reasoning capability to try to find anything that does not make
  sense and fix them!” [O121] (09:04 UTC).
- **Brief** (`audit/BRIEF.md`, 8.7 KB, one for all nine): the film and its scenes in a few lines each; the lead's
  intended look from the bible, with "flag every place where the poet differs from himself in other shots"; the
  material (contact sheets of every frame, three stills per shot, `face_lineup.jpg`, `flags.json` and `check2.json`,
  `known.md`, and the film itself, to "crop or enlarge … whenever a thumbnail is ambiguous"). The stance: "find ALL
  problems in your part, including those of kinds nobody has named yet. Be sceptical and concrete. Do not praise."
  It named twelve dimensions, each checked in every shot. The count after each is how many of the 273 issues
  reviewers filed under it:

    1. **Identity** (19): the same man as in his other shots (`face_lineup.jpg`); a face that changes within the shot
       (turning, occlusion, blur, morph); the same for recurring secondary characters.
    2. **Wardrobe, hair and props continuity** (29): headwear, hairpin, beard, robe colour and collar, belt and props;
       counts of objects (two gourds, two suns, two moons, extra limbs, duplicate people).
    3. **Physics and plausibility** (23): things floating or flying wrongly, wrong liquids, sliding people, scale or
       perspective jumps, impossible camera moves, light direction that changes, shadows missing or wrong.
    4. **AI artefacts** (32): hands and fingers, melting faces (small and background faces most of all), malformed
       small figures, architecture that bends or merges, garbled text or seals, repeated textures, smears, morphing,
       objects popping in or out, glowing ribbons or particles that look fake.
    5. **Temporal glitches** (22): hidden cuts, jumps, flicker, freezes, loops, replays, sudden zooms, an action played
       twice, a clip end that degrades.
    6. **Transitions** (26): abrupt or illogical cuts and dissolves; action repeated across a cut; time of day,
       weather, light, grade or screen direction that do not match the neighbouring shot; dissolves through odd frames.
    7. **Realism and style** (12): anime, illustration, video-game or plastic-skin look; oversaturation; a grade that
       differs from its neighbours.
    8. **Era and culture** (31): anachronisms (glass, modern materials, Ming or Qing dress, a queue, Japanese or Korean
       elements, wrong architecture); errors in court dress or ritual.
    9. **Story sense** (51): the picture fits the line on screen and that moment of the poem, with the emotion each part
       needs (a weary, disillusioned lead; the wonder of the dream; the dread of the storm; awe; desolation on waking;
       quiet defiance); nothing senseless, out of place or over-dramatic; no staging repeated from elsewhere.
    10. **Speaking shots** (10): the mouth moves, plausibly in sync, with natural acting; no frozen faces or bodies.
    11. **On-screen text** (17): captions and cards readable, not over faces, no overlaps or typos, facts right.
    12. **Framing** (1): important things cut off, awkward composition, soft upscaling, black bars appearing or
       changing.

    Sound was not one of the twelve. Its findings (the music dropping about 10 dB before each prologue line, for
    example) were filed under Speaking shots, Story sense or Transitions, with `audit/audio.log` (the output of
    `audio.py`) or the reviewers' own RMS measurements as evidence. Severity: "blocker = a viewer would immediately see
    it is broken or AI-made; major = clearly wrong on a normal viewing; minor = noticed by a careful viewer." Output: a
    JSON list of `{shot, frames, category (one of the 12), severity, what, why, evidence, known, fix, fix_detail}`,
    where `fix` is one of re-edit, retime, new key frame, new clip, new key frame + new clip, caption or other. Then a
    reply under 250 words: how much was reviewed, counts by severity, and the five most important new findings.
    `known.md` held the owner's notes in 14 bullets, so reviewers confirmed them with frames and looked beyond. The 273
    issues came back with 40 spellings of the twelve names ("9. Story sense", "9 story sense", "9"), and the merged
    `issues_all.json` kept them as written, so counting by dimension needs a mapping first. Template C names its
    dimensions and asks for them spelt exactly.

- **Roles:** r1 P01–P08 + TITLE; r2 A01–A07; r3 A08–B07; r4 B08–C03; r5 C04–C10; r6 D01–D08; r7 D09–E07; r8 F01–F07 +
  credits; r9 continuity across the film.
- **Splitting and launching (all three audits):** contiguous runs of whole scenes of about 7–9 shots, one reviewer
  each, plus one continuity reviewer for the whole film. Start them with the Agent tool, all in one message and in the
  background (nine at once in Tianmu; nothing heavy fits beside them, 17); give each its filled Template C and its own
  output folder `<OUT>/<NAME>/`. Audit 1 took about 30 minutes; tokens were not recorded ("Cost and time"). The
  issues were merged into one list (`issues_all.json` in audit 1, `new_issues_*.json` later); no merge script is among
  the saved scripts, so merge on Template C's schema. The real briefs: audit 1's `BRIEF.md` and `known.md` are in
  `store://experiments/tianmu_retake_review@1/audit/`; the later ones are listed under "Pointers".
- **Inputs:** every frame on contact sheets for their shots plus the sheets at each cut; shot stills; `flags.json` /
  `check2.json` hints; `face_lineup.jpg`; `audio.json` transcripts; full-resolution frames they pull. Example: r7
  covered 1,968 frames (11642–13609) on all 43 of its sheets, read 24 stills and pulled about 160 frames.
- **Findings: 273 issues: 14 blocker, 140 major, 119 minor.**

  | Reviewer | Issues (blocker/major/minor) | Notable |
  |---|---|---|
  | r1 | 30 (1/16/13), 23 new | |
  | r2 | 25 (0/8/17) | A06 hidden scene change; two moons (TITLE→A01) |
  | r3 | 25 (2/14/9) | B04 fake water; the rapture pose ×4 |
  | r4 | 35 (1/20/14) | C01 hidden cut at 7344; a B08 whip the scripts missed |
  | r5 | 29 (0/21/8) | the C09→C10 gate change |
  | r6 | 29 (2/11/16) | D07 phoenix merge |
  | r7 | 32 (2/17/13), 24 new | E04 hidden dissolve 12757–12777 (blocker, "the automated flags missed it"); E05 radio mast from 13022; E04 picture contradicts the line; E01 cup morphs into a jar; E02–E04 three different rooms |
  | r8 | 30 (5/11/14) | F06 two suns; F01 face 0.37 |
  | r9 | 38 (1/22/15) | the costume blocker |

- **Verification:** hints confirmed or dismissed with frames (E07's first frame 13418 equals E06's 13106); the main
  session then checked the identity grid, `judder.py` and P06's bare head itself. All the owner's known items were
  confirmed. **Time:** reports at 09:33–09:40, about 30 minutes after O121. Token cost not recorded (unclear).

### Prompt writers g1–g4

Not evaluators, but they write the checklists every later check uses. Brief: "A single continuous take with no cuts,
no dissolves and no transitions." Schema `id, libai, still, video, motion, cam, sound, trans, card, gloss, addresses,
residual[{n, why, other_fix}], key_frame_checks, clip_checks, notes`. Banned words from the bible: "bright lively
eyes, proud defiant radiant face, laughing, grinning, beaming, triumphant, ecstatic".

| Writer | Issues | Fixed | Residual |
|---|---|---|---|
| g1 | 77 | 66 | 11 |
| g2 | 79 | 70 | 9 |
| g3 | 77 | 69 | 8 |
| g4 | 75 | 70 | 5 |

Reports at 09:58–10:01. A wrong checklist line spreads into every later check (old "lean face" checks contradicted
the bible; reviewers followed the bible).

### Key-frame reviewers (KF_BRIEF.md)

- **Inputs:** `kf_<group>.json` (id, libai, `still_prompt`, `clip_prompt`, `key_frame_checks`, `clip_checks`,
  `what_changed_this_round`, neighbours), the frames, the reference sheet and the bible. **Output:**
  `kf_<g>_verdict.json` `{id, verdict pass|minor|retake, failures, fix}`; r2c added wonder and realism scores and
  `superseded_checks`; round 3 added tension and realism.

  | Reviewer | Frames | Pass | Minor | Retake | Notes |
  |---|---|---|---|---|---|
  | k1 | 16 | 6 | 5 | 5 | retake P04, P06, P07, P08, A02 |
  | k2 | 15 | 6 | 4 | 5 | |
  | k3 | 16 | 3 | 6 | 7 | |
  | k4 | 15 | 7 | 4 | 4 | retake F01, F03, F04, F06 |
  | r2a | 10 | 4 | 3 | 3 | |
  | r2b | 12 | 3 | 5 | 4 | |
  | r2c | 9 (fairyland) | 1 | 4 | 4 | |
  | round 3 | 15 | 8 | 4 | 3 | retake C08, C09, F06 |

- **Misses:** the P07 lookalike [O127] (cause: the default `REF_LEAD` line on a shot where Li Bai is seen from
  behind; fix: a per-shot `ref_lead`, with a test, and the rule in KF_BRIEF and the bible); the fairyland saturation
  [O131], which reviewers and the main session ("D chapter magnificent") had approved.

### Clip eye reviewers (eye/BRIEF.md)

- **Brief:** clips, stills, `notes/clip_prompts.json`, used span, reference sheets, hints (qc and Gemini). Method:
  ffmpeg crops, writing only under `eye/tmp/<ID>`. Output `eye/<ID>.json` with `verdict use|trim|retake,
  usable_until, problems, hints_checked, retake_note`. Batches of about 8 clips, run as background subagents; one was
  resumed by message for re-reviews.
- **How they verified:** "the A07 cross-fade starts at frame 241 = 10.04 s. Frame 240 (10.00 s) is the last clean
  frame. Gemini's 9.5 s is too early; the signal check's 10.17 s is where it becomes obvious"; D02 column streaming
  measured against an A07 control at 100%; an encoder keyframe pulse at f250 (10.42 s).
- **Results:** batch 1 (P01, P03, P06, TITLE, A01–A04) 6 use, 2 retake (TITLE's hidden ridge cross-fade at 9.79–10.0
  s; A04's cloud forming from clear air at 1.1 s and a cross-fade at 7.3–8.2 s): "Most of the automatic hints were
  false again, but each clip that fails has a real problem the automatic reviewer either missed or put at the wrong
  moment." Batch 2 (A05–B04): 6 use, A07 and B01 retake. F batch: F04 and F07 retake (F07 hidden jump between frames
  247 and 248, 10.33 s). Re-review of six retakes: E01, E07, F04 used; C10 and E06 failed with the old problem back;
  C09 had a new blocker.
- **Pass rates seen:** Omni first pass 39/60 (65%); Omni retakes about 9/31 (about 29%); Seedance first takes on
  rerouted shots 10 of 12 (16 Dec 14:31–15:07, journal `attempts.json`; C04 and D02 passed only after key-frame edits).
- **Problems:** one reviewer's cleanup deleted other reviewers' `tmp/*/r2` folders; the root disk filled up.

### Re-audits: audit2 and audit3

- **audit2** (round 5, `film_r5.mp4` = v17, 17:05–17:14): BRIEF2 holds the film description and continuity bible
  (reality vs dream dress, props, court, the friend's look, D02 sun+moon intended, "original fairyland frames are the
  director's choice"), known minors and 12 categories; BRIEF3 is BRIEF2 on the new cut. Output `{"old":[{n, status
  fixed|still|changed|n/a, frames, note}], "new":[...]}`, each group re-checking its earlier issues. Reviewers g1–g8 +
  "film". **New issues (major/minor): g1 0/13, g2 0/8, g3 0/14, g4 2/12, g5 4/12, g6 2/5, g7 1/11, g8 0/15, film 2/16 —
  117 in all, 0 blockers, 11 majors.** Film reviewer: of 79 old issues, 55 fixed, 16 changed, 5 still. g8 found the
  1-in-24 dropped frames.
- **audit3** (round 7, `film_r6.mp4` = v18, 692.25 s, 19:14–19:25): BRIEF4 = BRIEF3 + round 6 changes + "the exact
  mended list `TITLE P03 P05 A04 B01 B02 B03 B06 B07 B08 B10 B12 C02 C06 C07 E02 E05 E06 F01 F06 F07`". Findings: g3
  misplaced mend in B03, B06, B01 (major); g2 A04 stutter, frames 4 off; g6 D01, D04, D07 not mended; g1 P06, P02 not
  mended; g4 **the B08 tooth (blocker)** and B10 identity (major); g5 the C07 bolt to his head (major); g7 E03 dropped
  frames; g8 4 minors; film 5 minors, including the C09→C10 jump cut and **P06→P07 crossing the line**. Merged into
  `new_issues_r7.json`.

## Gap analysis

### What the owner caught that the checks missed, and why

| Owner note | Shot | Why missed | Check that would catch it |
|---|---|---|---|
| O119 #1–#21, O120 (08:38/08:47) | delivered film | no clip QC existed | all of the above; `qc.py` later caught 18/22 timing faults |
| “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127] | P07 key frame | checks asked "is it him?", not "does anyone else look like him?" | lookalike check (Bars) |
| “Color is too saturated…” [O131] | D01–D06 round 2; 69–106 vs 32–61 | no look metric; reviewers judged wonder and realism | look regression (Bars) |
| “Visual flaw: The lipsync is still far from realistic” [O167] | P07/P08 | `mouth` would find only a closed mouth (and `check_film` never runs it); Gemini unreliable | lip-sync bar (09, Checks) + human sign-off |
| “手臂姿势像个superman” [O170] | B03–B05 | the pose was in the prompt (r3 flagged the pose ×4, but as repetition) | "does the body fit the mood in the bible?" |
| “左手手臂是不是有点awkward” [O171] | B10 | audit3 g4 flagged B10 only for identity | anatomy and pose in the checklist |
| “C01看着不像李白” [O173] | C01 | idscan skips faces < 70 px; take 2 scored 0.58 | escalate unmeasurable faces to an eye review |
| “龙去哪了？” [O174] | C03 | the checklist did not require the dragon of 熊咆龙吟 | "does the picture show what the line says?" |
| “C07人有点飘在背景上 … 雨水得更真实一些” [O175] | C07, C08 | compositing and fake rain have no score | compositing/contrast check; realism score |
| “人得大一些，原来这个比例就挺好” [O176, O177] | C09 | the scale came from Claude's own dream-scale rewrite (figure about a sixth of the frame) | regression check against the approved take |
| “C10这里突然有个glitch” / “龟派气功吗？！” [O178, O179] | C10 | one of `qc`'s 4 misses (slow transparency); the gesture is taste | slow-dissolve detector; "cartoon move?" question |
| “又有identity issue” [O180] | D01 | idscan measured 0.59 (low 0.46) but the take stayed | identity floor as a stop (Bars) |
| “神仙们看着像木头人” [O181] | D08 | stillness of background figures has no metric | per-region motion |
| “开头又播放了D09的一小段片段” [O182] | E01 | `replay` caught it on clips (0.87), not on the final cut: the fix started E01 30 frames in under a dissolve, and the rule ignores `clip_in` and runs only on cuts | replay as a stop on the cut (Bars) |
| “有点不像” [O183, O185] | E01, F03 | E01 at 0.47 stayed; F03 too small for the scan | as for O173 and O180 |
| “realism可以再加强一些” [O184] | F01 | realism and natural motion have no score | realism question in the brief |
| “way worse than round 5's D01” [O187] | D01 | the fix rewrote the shot; no comparison with the approved take | smallest-change rule + look regression |
| “有点像外国人” [O189] | P07 friend | the lookalike fix pushed the friend to "a thin, long-faced man … bushy greying eyebrows"; no ethnicity or period-look check | "everyone looks of the period and place" |
| “P06和P07这是同一个亭子吗？” [O190] | P06/P07 | partly caught: audit3 flagged "crossing the line", not the different set | set continuity by the continuity reviewer |
| “谢公屐这里抽掉了一根木板…” [O191] | B08 | not caught: audit3 g4's blocker on B08 was the tooth changing shape inside the shot (frames 6060–6165), not the two-toothed clogs still in B09, B10 and C01; nothing tracked a prop's state from shot to shot | — |
| “这有点模糊” / “这里稍微有点模糊” [O192, O194] | A07, C04 | no softness metric until after these notes | `detail_scan` on every clip |
| “屋顶的雨水滴的有点假了” [O193] | B06 | audit3 g3 rated the drip minor | "looks fake" = major |
| “背景人物有点假 … 人像Photoshop到背景上去的” [O195] | P02, P04 | not in any checklist, though O119 #3 had flagged AI-looking extras | extras and pasted-on questions in every brief |
| “Why are you modifying the 仙境scene?” [O199] | D chapter | approved shots were reworked unasked | the lock list (12, "The lock list") |
| “D06b (GPT) is a good flag of too little motion” [O045] | D06b (14 Dec) | no motion check then | `motion_check` |

### What the checks caught before the owner

Audit 1 (never raised by the owner): the E05 radio mast; the E04 hidden dissolve at 12757–12777; the A06 hidden scene
change; two moons at TITLE→A01; the F06 second sun; B04 fake water; the D07 phoenix merge; the D08 loop; P05 walking
backwards; Ming/Qing dress and furniture (E02–E04 rooms, E07 palace); E04's picture contradicting the line; the E01
cup morphing; the C01 hidden cut at 7344; the B08 whip. Later checks: the 1-in-24/25 dropped-frame beat (audit2 g8,
`judder.py` on 14 clips) and the misplaced mend (audit3); the SFX identities (AST), the hole at 652 s, the 380 s join,
the missing gate boom (42.5 s), the clog knocks (253.6 s), the SFX timings, the pronunciation suspects; B08's
tooth changing shape as it is pulled (audit3 g4, blocker, frames 6060–6165, about 40 minutes before O191; the
two-toothed clogs in B09, B10 and C01 that O191 raised, no reviewer flagged).

### Why the misses happened

1. No gate existed when the film was delivered.
2. Checks answer the question they are asked: an identity check cannot see a second man with the lead's face; a
   prompt-adherence reviewer accepts a pose the prompt asked for.
3. Thresholds without escalation: faces under 70 px skipped silently (C01, F03); low scores noted, not enforced
   (D01 0.59, E01 0.47).
4. No regression check against approved work (O131, O187, O199).
5. Taste and realism were missing from the briefs.
6. Severity under-rated (B06 drip "minor").
7. Gemini as a judge: mostly false alarms at 1 fps; still missed cross-fades at 6 fps (TITLE, C09, D08).
8. Fixed but not shipped: a caught fault was still in the cut the owner watched (E01's replay [O182], caught on the
   clips). B08 is not such a case: the audit caught the tooth changing shape inside the shot, while the owner's note
   [O191], the two-toothed clogs in B09, B10 and C01, was a different fault that no check caught.

## Recommended design for mass production

Run these in order at each stage. Every go and stop line is in Bars; the scripts and how to run them are in
`reference/14-pipeline-architecture.md`, "Helper scripts".

### Per key frame (before paying for clips)

1. Lead identity: `idstill.py` against the sheets; no face ≥ 70 px → a reviewer judges against the sheet.
2. Lookalikes: every other face against the sheets.
3. Look regression against the look reference and the last approved frame.
4. The checklist: key-frame reviewer (Template A): pass, minor or retake.
5. The lock list (`case/12-review-loop.md`, "The lock list"; `notes/locks.md`): changing a locked shot needs the owner's
   yes.

### Per clip (as it lands)

1. `studio.qc` on the used span (as written it counts from the clip's first frame, not from `clip_in`): a `cut`, `dissolve` or `replay` is a stop (retake, or trim to `usable_until`); its
   other kinds are hints for the reviewer.
2. Frozen clips: `motion_check.py` (a hint until a floor is set per route).
3. Dropped-frame beat: `judder.py` / `mend.py`, then `mend_verify.py`.
4. Softness: `detail_scan.py`; restore after a look at a crop, then re-measure.
5. Identity: `idscan.py` on the used span; no measurable face → review.
6. Lip sync on speaking shots, per `case/09-lipsync-and-dialogue.md`, "Checks".
7. Gemini at ≥ 6 fps and ≥ 1280 px with the shot's `clip_checks`: hints only.
8. The binding verdict: eye reviewer (Template B): use, trim or retake, with `usable_until`.

### Per sound element

1. Recitation take: Whisper + pinyin, with the film's special-readings list, or a person's pick.
2. Score take: AST over 10 s windows; then Gemini for mood and fit only.
3. SFX: the AST label against the intended class; timed to the picture event.
4. Mix: `duck_curves` / `duck_stats`; loudness (LUFS, LRA, peak).
5. Mix listening: `mix_check.py`, 62 s pieces never ending inside a line; hints, and measure every claim.

### Per cut (every cut the owner might see)

1. Run `frames.py`, `flags.py` (`--film films/<slug>` on a new film), the replay rule across cuts (`python -m studio.qc films/<slug>` over the whole film: it
   compares each clip's head with the shot before's clip, only where the two are joined by a cut and from the clip's
   first frame, not `clip_in`: so it would skip v18's E01, 30 frames in under a dissolve), `idscan.py` on the cut, the
   **look regression** per shot against the last approved cut (`eval_utils/look_regression.py`, written in round 11;
   Bars), `sheets.sh` (every frame, 8×6), the face lineup and `audio.py` (the transcripts, `audio.json`, that Template C
   reads). Lip sync on the cut (09).
2. Run the audit: one shot-group reviewer per about 8 shots plus 1 continuity reviewer (Template C), each given the
   previous round's issues to re-check and the film's `known.md` (below Template C).
3. Verify each blocker and major yourself with frames or measurements before fixing.
4. Label each finding with the cut version and frame (for example "v18 frame 12757").
5. Apply the audit pass bars in Bars before the owner watches.
6. A fix makes a new cut, and the new cut needs its own audit before the owner watches it. Once the owner has paused
   the loop, audit the changed shots and the cuts into and out of them, unless the owner asks for a full audit.

### When to bring in the director

- Every taste call: the mood of a pose, the scale of a dream scene, colour and look, "does it look like him", the
  realism of extras.
- Any change to an approved shot: show before and after.
- After each audit: a short list of blockers and majors with stills, in the round report. It informs; it is not a stop
  before paying for retakes [O124] [S4].
- Lip sync: the person signs off; metrics only rank versions.
- When reviewers and the director's earlier notes disagree: the bible wins over old checks; the director wins over
  the bible.

## Brief templates

**Template A: key-frame reviewer**

```
You review key frames for <FILM>, a live-action period film (<ERA>). You are read-only except <OUT_DIR>/<NAME>/.
No network, no paid calls. Inputs: <kf_group.json> (id, still_prompt, clip_prompt, key_frame_checks, clip_checks,
what_changed_this_round, neighbours), the frames, the reference sheet(s) <REF>, the bible <BIBLE>, and for each shot
its last APPROVED frame <APPROVED/ID>.
For every frame, check and report each of these, with crops as evidence:
 1. Identity: is <LEAD> the man on the sheet (face shape, beard, age, headwear)?
 2. Lookalikes: does ANY other person resemble <LEAD>? Any other person must look clearly different.
 3. Every person looks right for <ERA/PLACE>: faces, dress, hair. Background figures are real people with faces, not
    mannequins or blurs.
 4. Period: no object, building, material or technique from a later age (glass, Ming/Qing furniture, masts, wires).
 5. The picture shows what the line says (<POEM LINE>), with nothing extra that the prompt did not ask for.
 6. Look: colour and saturation against the APPROVED frame and the film's look reference. Say if it is more saturated,
    more ornate or less harmonious.
 7. Realism: is the subject lit like the background, or does it look pasted on? Does anything look CGI?
 8. Composition: headroom, caption band free (feet above 85% of height), scale as approved.
 9. Each key_frame_check, pass/fail. Where a check contradicts the bible, follow the bible and list it as superseded.
Verdict: pass | minor | retake. For a retake, give the exact sentences to replace or add in the prompt, and say why
the smallest change is enough. Never propose changing a shot marked LOCKED.
Write <OUT>/kf_<NAME>_verdict.json: [{id, verdict, failures:[{check, what, evidence}], fix, superseded_checks}].
```

**Template B: clip eye reviewer**

```
You give the binding verdict on video clips for <FILM>. Read-only except <EYE>/<ID>.json and <EYE>/tmp/<ID>/ (never
delete anything outside your own tmp/<ID>). No network, no paid calls.
For each clip: the clip, its key frame, the prompt, its clip_checks, the used span (head+dur+tail, seconds), the
reference sheet(s), and HINTS from the signal check and from a Gemini watch. Hints are often false. Confirm or dismiss
every hint with frames you pull yourself (ffmpeg crops, frame by frame at the moment named, at full resolution).
Check every frame of the used span (use the contact sheets) for: hidden cuts, cross-fades and dissolves (look for a
second outline showing through); things that appear, vanish, merge or morph; identity and headwear; hands, limbs and
anatomy; physics (falling things fall); a stutter once a second; replays of the previous shot; the mouth against the
line; the picture against the line; anything fake-looking (rain, water, figures that do not move, cartoon moves).
Severity: blocker = anyone sees it on one viewing; major = a careful viewer notices; minor = only frame by frame.
Something that "looks fake" is at least major.
Verdict: use | trim | retake. usable_until = the last clean time (seconds), measured to the frame.
Write <EYE>/<ID>.json: {verdict, usable_until, problems:[{at, frames, severity, what, evidence_file}],
hints_checked:[{hint, true|false, why}], retake_note}.
```

**Template C: full-cut auditor (shot group or continuity)**

```
You audit cut <VERSION> (<FILE>, <N> frames) of <FILM>. Your shots: <IDS> (frames <a>-<b>), plus the sheets at each
cut into and out of them. [Continuity reviewer: the whole film, across shots and scenes.]
Watch EVERY frame: all <k> contact sheets (8x6, labelled with frame numbers), the stills, and full-resolution frames
you pull for anything doubtful. Machine flags (flags.json, the qc report, idscan.json, face_lineup.jpg, transcripts) are
hints: confirm or dismiss each with frames.
Re-check each earlier issue in <old_issues.json>: fixed | still | changed | n/a, with frames.
Find new issues in every shot, in each of these dimensions. Write the name before the colon in "dimension",
spelt exactly as here:
 identity: the lead and the recurring characters are the same people in every shot; no face changes within a shot
   (turning, blur, morph); nobody else resembles the lead.
 costume: headwear, hair, beard, robe, belt and props as the bible says; counts of objects (two suns, two gourds,
   extra limbs, duplicate people).
 period: no object, material, dress or building from a later age or another country.
 cuts: hidden cuts, dissolves and replays; loops, freezes, sudden zooms; an action played twice; a clip end that
   degrades.
 stutter: dropped frames and stutter, including inserted frames that are off.
 physics: morphing; things floating, flying or sliding wrongly; scale or perspective jumps; light direction; shadows.
 artefacts: AI-looking hands, small or background faces, figures, architecture that bends, garbled text or seals,
   objects popping in or out, fake glowing particles.
 continuity: set, light, props, time of day, weather and grade across the shots of one scene and at each cut (is it
   the same place? the same number of props?); screen direction (crossing the line).
 story: the picture against the line on screen; the emotion the moment needs; nothing senseless or over-dramatic;
   no staging repeated from elsewhere in the film.
 speech: lip sync and acting on speaking shots; no frozen faces or bodies when someone speaks.
 captions: readable, clear of faces, no overlaps or typos, facts right.
 realism: fake extras, pasted-on subjects, cartoon moves, wooden figures, anime or plastic skin, oversaturation.
 framing: important things cut off, awkward composition, soft upscaling, black bars.
 sound: you cannot listen: judge it from the transcripts and measurements you are given, and say that you only
   measured; listening is Gemini's and the owner's.
Severity: blocker = anyone sees it on one viewing; major = a careful viewer notices; minor = only frame by frame.
Something that "looks fake" is at least major.
Read <known.md> first: confirm what is already flagged, and never count a decided choice as an error.
Write <OUT>/<NAME>/issues.json: {"old":[{n, status, frames, note}], "new":[{id, shot, frames, seconds, severity
blocker|major|minor, dimension (a name from the list above), what, evidence, fix}]}. Report the five most important
findings first.
```

**`known.md` for Template C.** One file per audit, written by the lead before the reviewers start. Audit 1's version
held only the owner's notes; audits 2 and 3 put the other two parts in the brief itself (BRIEF4: "Director's choices
you may note but must not count as errors").

```
# Known before audit <N> of cut <VERSION>
## Already flagged (confirm with exact frames and rate them, but spend your effort on what is NOT on this list)
- <shot> <frames>: <the owner's note or an earlier audit's issue, quoted>
## Decided (you may note these, but never count them as errors)
- <shot>: <the choice> (e.g. D02's sun and moon together are intended; the fairyland keeps its original frames)
- Locked shots: <ids from notes/locks.md>
## Known from this round's own checks
- <shot>: <what the scripts found, with the numbers and frames>
```

**Template D: listening check (hint generator).** Model it on `mix_check.py`'s prompt: give the scene, lines, cues,
allowed and forbidden instruments, and SFX times; ask for JSON with `at`, `kind` and severity; say "Be concrete and
sceptical; do not praise". Add: "Your claims will be measured; do not name instruments you are unsure of." Never end
a piece inside a line.

## Rules

1. **Gate before delivery** (signal QC, identity, softness, dropped frames, lip sync, sound on every clip). The first
   31 owner notes came from a film with none.
2. **Measures make hints; frames make verdicts.** Confirm every claim with frames or a sound measurement before
   spending.
3. **Never run a video judge at 1 fps.** Use ≥6 fps and ≥1280 px; even then distrust it on cross-fades and lip sync.
4. **Never let Gemini name instruments.** AST, calibrated on real instruments, is the gate. CLAP is not evidence.
5. **Every threshold escalates.** No measurable face → a reviewer or a person (C01, F03).
6. **Low scores are stops, not notes.** Below a bar the take stays out of the cut until a reviewer passes it or it
   is retaken (D01 0.59, E01 0.47 should not have entered the cut).
7. **Check for lookalikes as well as for the lead** (P07).
8. **Compare with the last approved version, not only with the prompt** (O131, O187, O199). Lock approved shots (12, "The lock list").
9. **Make the smallest change that fixes the fault** (“Please go back and just fix the identity issue.” [O187]).
10. **Ask about realism and taste in every brief;** "looks fake" is at least major.
11. **The picture must show the line** (dragon, rose clouds, sun count).
12. **Audit every frame, in groups, with a continuity reviewer;** carry old issues forward as fixed, still, changed
    or n/a.
13. **Verify a mend before trusting it** (the first mend was 4 frames off).
14. **Measure softness on every provider clip;** below the Bars line, look at a crop, then restore with the frame
    count unchanged.
15. **Label every finding with the cut version and frame or time.**
16. **Isolate reviewer workspaces:** one folder per agent, no deletes outside it, watch the disk.
17. **The checklist is code:** review the writers' `key_frame_checks` and `clip_checks` against the bible; record
    superseded checks.
18. **Listening checks never cut inside a line,** and a reviewer who did not listen says so.
19. **Give every reviewer the whole dimension list (Template C), and have each finding name one, spelt exactly.**
    Audit 1 named twelve; its 273 findings came back with 40 spellings of them.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| 31 owner notes on the delivered film | no clip QC | `qc.py`, eye reviewers, every-frame audit | 18/22 known timing faults caught by `qc` |
| The gate called almost every clip "morphing" | Gemini default 1 fps, 854 px | 6 fps, 1280 px, calibrated severities | still unreliable; reviewers decide |
| P07's friend wore Li Bai's face | default `REF_LEAD` on a shot with Li Bai from behind | per-shot `ref_lead`; lookalike rule | fixed; then the friend looked foreign [O189] |
| Fairyland oversaturated | new grade wording; no look check | back to the original frames | look-regression check (Bars) |
| Stutter once a second in 14 clips | providers drop 1 frame in 25 | `mend.py`, then `follow ±5` and `mend_verify` | most clips 0 double steps |
| Soft Seedance clips | Seedance keeps about half the detail | Topaz restore of 13 clips, $3.16 | A07 3.2 → 11.3 |
| Reviewers deleted each other's files | shared tmp cleanup | one folder per agent | rule 16 |
| 19 of 23 Lyria takes rejected | Gemini primed with feared instruments | AST gate, neutral listens | instrument gate reliable |

## Cost and time

- Script checks: local CPU, no paid calls. `frames.py` 513 s for the film; other runtimes not recorded (unclear).
- Gemini watches and listens: video and audio tokens; per-clip cost not summarised (unclear).
- Restore: $0.02/s; 13 clips for $3.16.
- Reviewer subagents: tokens only. Audit 1: about 30 minutes for 273 issues (09:04 → 09:33–09:40). Audit2: 17:05–17:14
  for 117 issues. Audit3: 19:14–19:25. Prompt writers: 09:58–10:01.

## Pointers

- Code: `studio/qc.py`, `studio/mend.py`, `studio/restore.py`, `studio/voicecheck.py`, `studio/score.py`,
  `tests/test_qc.py`.
- Briefs, verdicts and evidence: audit 1 is only in `store://experiments/tianmu_retake_review@1/audit/` (BRIEF.md,
  known.md, issues_all.json, audio.json, groups.json, agents r1–r9). Read one object with the store's own client,
  which has the session's credentials (`gsutil` has none): `open_store()` in `studio/store.py`, then its bucket's
  `read(<object name from "store show … --files">)`. Everything else is in version 5:
  `store://experiments/tianmu_retake_review@5/clip_round/review/` (eye/, kf_*, clipcheck*), `…@5/rounds_5_7/audit2/`
  and `audit3/`, and the checks in `…@5/rounds_5_7/fs/r6_checks/`, `r7_checks/` and `r7_fix/` (detail_scan.json,
  cutcheck, the restore logs).
- Scripts, with how to run them: `reference/14-pipeline-architecture.md`, "Helper scripts".
- Round logs: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`.
- Commits: `1f5a4b1` (clip_in), `3554643` and `116a8de` (mend), `fff03d5` (restore), `704be78` (bells, doors, ride
  holds), `d7cc9f7` (which man is Li Bai from behind), `6f47abe` (automatic clip check).
