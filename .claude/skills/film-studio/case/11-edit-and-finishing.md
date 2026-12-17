# 11 · Edit and finishing

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you assemble accepted clips into a cut, place cards and subtitles, grade, render, check the
> finished file, deliver it, or save a cut to the store.

**In short**:

- Never place anything by hand. `python -m studio.timeline <film>` builds `timeline.json` from `film/film.py` and the
  measured narration; subtitles, cards, glosses, sound and music are placed relative to the shots. Change the film
  script or the shot's fields, then rebuild.
- Cut by default. Change time or place with a dip to black or white, not a dissolve: a dissolve between two skies or
  two faces makes two moons and ghost faces. Tianmu v20 has 51 cuts and one dissolve.
- Render with `python -m studio.edit <film>`: 1920×1080, 24 fps, x264 CRF 19, film grain 1.5. Check that the frame
  count equals the timeline's.
- Check the finished file, not only the clips: frame count, loudness, the dropped-frame scan, a glitch scan inside
  every clip and at every join, and a frame-by-frame review; the bars are in `case/13-automated-eval.md`, "Bars".
  `studio/qc.py` caught 17 of 22 known timing faults; know its blind spots (a whip pan, slow fades, end dissolves, a
  snap at a clip's first frame).
- Know which grade you mean: the **look line** (in the key-frame prompt; changing it redraws the frame), the **shot
  grade** (`production.json grade`, a free per-shot CDL) or the **site grade** (the Shot page sliders, which write the
  shot grade). Grade toward the neighbours, and check the look against the approved take (13, Bars).
- Save every cut to the store under the film's slug and verify the download. A slug bug lost v16's cut without a
  word.

## Inputs and outputs

| In | Out |
|---|---|
| `film/film.py` (shots, nominal lengths, transitions, act marks, cards, glosses) and `film/shots.json` | `timeline.json`: shots, lines, titles, effects, ambience, music, credits, total length |
| Measured narration (`voice/`), its pause points | Picture parts in `work/<slug>/` and the joined picture |
| Accepted clips `clips/<ID>.mp4` (mended and restored; see `07`) | `work/<slug>/out/<slug>.mp4`: picture + mix, AAC 256k, faststart |
| The mix (`mix/mix.wav`, see the sound files) | A size-limited copy (`--deliver MIB`) when a platform caps the file |
| Shot grades (`production.json grade`: an ASC CDL per shot: slope, offset, power, sat) | A contact sheet of the film (`--sheet`) |
| Fonts (Noto Serif SC, EB Garamond Medium, Ma Shan Zheng) | A subtitle file exported from the same timeline |

## Method

1. **Build the timeline.** `python -m studio.timeline <film>` writes `work/<slug>/timeline.json`. Shot lengths start
   from the nominal `dur` in `film.py` and stretch where a line needs room.
2. **Read the timeline** before rendering: the list of transitions, where each card, act mark and subtitle falls, and
   any shot whose `head`/`tail` runs past the clip's usable part (`usable_until` in the clip verdict).
3. **Match the shot grade** of changed shots to their neighbours (`grade_match.py`), then check the look against the
   approved take (see Grade).
4. **Render the joins you changed** first, as short sections: `python -m studio.edit <film> --range 390 400`. Look at
   them frame by frame.
5. **Render the film**: `python -m studio.edit <film>`. It conforms in 30 s parts, three at a time, and joins them
   without re-encoding; only parts whose clips, titles or settings changed are rendered again (`--fresh` renders
   all). On a small machine use `--jobs 1` (one pass): Tianmu rounds 6 and 7 needed it because three parts at once
   ran out of memory.
6. **Run the final-file checks** (see Checks). Write the results into `notes/ROUNDS.md`.
7. **Make a delivery copy** if the platform limits size: `python -m studio.edit <film> --deliver 400` (two-pass, slow
   preset; the bitrate is worked out from the size). If the file is just over the limit, lower the audio bitrate
   instead of re-encoding the picture.
8. **Export the subtitles** from the same timeline that made the cut: `python -m studio.cli export films/<slug>`
   writes `films/<slug>/subtitles.srt`. It rebuilds the timeline from `film.py` and the measured voice
   (`timeline.build`) rather than reading `timeline.json`, so run it after the last `studio.timeline`. The SRT holds
   the cards and the subtitle lines only; act marks, glosses and the other on-screen titles are drawn into the picture
   by the edit and are not in it.
9. **Save the cut** with the work folder to the store (`python -m studio.store save …`), run `verify --download`, and
   confirm the version lists `out/<slug>.mp4`. Then send it for review. Never ask the owner to review a cut that is
   not saved.

## The timeline

`timeline.json` keys: `fps`, `size`, `shots`, `vo`, `titles`, `sfx`, `amb`, `music`, `voice_estimated`, `credits`,
`duration`. Tianmu
v20: 24 fps, 1920×1080, 62 shots, 48 lines, 74 titles (48 subtitles, 12 glosses, 6 act marks, 3 cards, 1 slate, 1
title, 1 poem, 1 credits, 1 end), 55 effects, 45 ambience beds, 12 music cues, credits at 652.21 s for 40 s, total
692.21 s.

**Shot fields:** `id`, `act`, `start`, `dur`, `trans`, `xfade`, `head`, `tail`, `fade`, `out_fade`; optional
`grade` (the shot grade, from `production.json`; see Grade), `clip_in` (frames skipped at the clip's start), `flip`
(mirror, to keep screen direction). Two more are set on the film's shot in `film.py` and act through the timeline
without being copied into it: `sub_top` (the shot's subtitle gets `top`, when the action is at the bottom),
`cut_on_pause` (cut on the narrator's pause; D06).

**Transitions** (`studio/timeline.py`):

| `trans` | What happens | Length |
|---|---|---|
| `cut` | a straight cut | 0 |
| `dissolve`, `dissolve_long` | a cross-fade | 1.0 s, 2.2 s |
| `fade_in` | fade up from black; the shot before dips to black | 2.4 s in; 1.0 s out |
| `fade_in_fast` | the same, faster | 0.9 s in; 0.5 s out |
| `white_in` | fade up from white; the shot before dips to white | 2.0 s in; 1.0 s out |
| `flash` | a white flash (lightning) | 0.4 s |
| (a shot that opens on black) | the shot before fades to black | `BLACK_OUT` 1.2 s |

Tianmu v20 uses: cut 51, fade_in 4, fade_in_fast 2, white_in 2, flash 2, dissolve 1 (A03 only).

**The dip rule** (commit `6f47abe`): a shot that fades in from black or white makes the shot before fade out to the
same colour. It replaced the dissolves that made ghost faces (P08 → TITLE) and two moons (TITLE → A01).

**Text timing:**

- Subtitle: on at line start − 0.12 s (`SUB_LEAD`), off at the later of line end + 1.1 s (`SUB_TAIL`) and line
  start + 2.8 s; fade in 0.35 s, out 0.6 s; two lines, `[zh, en]`.
- Picture held after a line ends: 1.5 s (`VO_TAIL`).
- Gloss (a note on a place or name): from the shot's line start + 0.4 s, up to 6.5 s (and off 0.3 s before the
  shot ends).
- Card: from shot start + 1.6 s, up to 6.2 s.
- Black slate: from its start + 0.4 s until 0.1 s before the black ends.
- Act mark: from shot start + 0.7 s until before the shot's first line, at least 2.6 s. The first line waits for it
  (Tianmu: 4.6 s into A01, B01, C01, D01 and F01; 4.0 s in E01; 4.9 s in C07; 1.5 s in B11).
- End: the last shot fades to black over 3.0 s; the poem plays at credits start + 1 to + 19 s, the credits at + 20 to
  + 33.5 s, the end card at + 34.5 s.

## Cuts against dissolves

- **Cut** inside a scene and on action. Generated clips already move; a cut keeps both pictures clean.
- **Dip** (to black or white) for a change of time or place, and into and out of the dream (Tianmu used `white_in`
  into the fairyland).
- **Dissolve** only between two pictures that hold no sky, no faces and no bright points. Tianmu decision: one
  dissolve left (A03).
- **Continuing action** (E01 after D09): start the clip on the last frame of the shot before and cut (see `08`).
  `clip_in` plus a dissolve made a four-eyed double image.
- **Cut on the event.** C10 enters 4 frames before the doors' flare (`clip_in` 51), the cut lands on the music hit
  (M7b at 12.75–13.0 s), and the boom comes 0.21 s after the cut. C09 plays 13 s, C10 11 s.

<!-- media: id=dip-vs-dissolve kind=stills shot=TITLE before="film v14 TITLE→A01 dissolve" after="film v19 TITLE→A01 dip" caption="Two moons in a dissolve; a dip to black instead" -->
*Media:* [Before · film v14 · TITLE→A01](../media/gen/dip-vs-dissolve-before.jpg) · [After · film v19 · TITLE→A01](../media/gen/dip-vs-dissolve-after.jpg) — Two moons in a dissolve; a dip to black instead <!-- media-links -->
<!-- media: id=c09c10-cut kind=clip shot=C10 before="film v17 C09→C10" after="film v19 C09→C10 (393s-397s)" caption="C09 to C10: a jump back to a wider, dimmer frame, then a cut on the flare" -->
*Media:* [clip](../media/gen/c09c10-cut.mp4) · [still](../media/gen/c09c10-cut.jpg) — C09 to C10: a jump back to a wider, dimmer frame, then a cut on the flare <!-- media-links -->

## Cards, titles and credits

- **Fonts:** Noto Serif SC for Chinese text, EB Garamond Medium (38) for English, Ma Shan Zheng for the film's title
  with a red seal. Check every glyph is in the font (fontTools) before rendering. The first audit found the 李白 seal
  set in a printed font; how it was fixed is unclear (look at the title in v19).
- **Cards** set the time and place. Tianmu: “唐 · 天宝三载　长安” (Chang'an, 744) at the start; two story cards; the
  slate “两年后　东鲁” ("Two years later — Donglu") between P05 and P06. The slate was first readable for only about
  1.4 s; round 6 made it a centred slate on black, 4.3 s long, its text on screen for 3.8 s (Tianmu decision, from the
  side chat [O123] [OWN-234]).
- **Glosses** explain names and places (镜湖, 剡溪, 谢公屐, 洞天…), in both languages.
- **Act marks** (“一 · 传说 / I — The Legend” and five more) must not overlap a subtitle: B01's act mark sat on a
  line and F01's title sat over the friends' caps until act marks were made to leave before the first line.
- **Credits** come from `timeline.credit_rows(film)`, which names the models the film actually used
  (`studio/models.toml`). The first films' credits named the prototype's tools, because the timeline came from the
  earlier film; they were spliced (below). Keep the disclosure “本片画面、朗诵与配乐均由人工智能生成” ("the picture,
  recitation and score of this film were made by AI"). Check every licence claim: round 6 corrected the credits'
  sound licence to "CC0 1.0, all 35 recordings".

## Subtitles

- Two languages per line, Chinese above English, placed by the timeline (above).
- Move a subtitle to the top (`sub_top`) when the bottom of the frame is taken by the action or a gloss card: B08 and
  E03 (round 6, clear of the gloss card).
- Read every subtitle in the cut once for collisions with cards, act marks and faces.
- **Export the SRT from the same timeline that made the cut.** In Tianmu v20, `film/subtitles.srt` is the original
  film's export (it still has “次年秋　东鲁” and an old card “赐金放还 —— 他离开了长安。”). It differs from the cut's
  burned-in titles in 49 of 52 entries (text or time). The burned-in titles are right; the SRT is stale.

## Grade

"Grade" means three things in this studio. Say which one you mean.

| Name | Where it lives | What it does | Cost |
|---|---|---|---|
| **Look line** | `film.py`: `S(..., grade="cold_gold")`; `stills.py` looks the name up in `GRADES` or the film's `GRADE_LINES` | Words about colour and light sent with the key-frame prompt | Changing it redraws the key frame (and so the clip) |
| **Shot grade** | `work/<slug>/production.json` `grade`: `{shot: {slope, offset, power, sat}}`, an ASC CDL | `studio.timeline` puts it on the shot; `studio.edit` applies slope, offset and power per channel as frames are read, then saturation about Rec. 709 luma | Free: a re-render of the parts it touches |
| **Site grade** | Site edits: the Shot page's Grade panel (`studio/ui/src/work/Grade.tsx`): exposure, warmth (−3 to +3), tint, midtones, blacks, sat, "Match to" | A front end on the shot grade: `studio/webapp/apply.py` writes the result into the same `production.json grade`. When a script and the site both set a shot, the later write wins | Free |

The shot grade has two uses:

- **Match a shot to its neighbours.** `grade_match.py` pulls each listed shot halfway (K = 0.5) toward the mean of its
  neighbours, with slope clamped to [0.8, 1.25] and saturation to [0.8, 1.2]. Round 6 matched 15 shots; round 7 ran
  `grade_match_r7.py` again after the restore (P08 to P06's light, among others). Its cleaned copy is
  `eval_utils/grade_match.py`.
- **A creative change on one shot**, such as "make this shot a little warmer". No owner asked for one in Tianmu; the
  worked example below uses P08's real grade to show the numbers.

**Worked example: one shot warmer.** P08's grade in v20 (from the match toward P06) is slope [0.9933, 0.9409,
0.8575], offset 0, power 1, sat 1.0392. The site's warmth slider reads (r − b) / (r + b) × 10 from the slope, so
this is warmth ≈ +0.7. Setting warmth w on the site gives slope [k(1 + w/10), k(1 + tint/10), k(1 − w/10)], with
k = 2^exposure. On an ungraded shot, +0.5 is slope [1.05, 1.00, 0.95] and +1 is [1.10, 1.00, 0.90]. Moving any slider rewrites
the whole grade from the six slider values (`studio/ui/src/cdl.ts`, `fromSimple`): a per-channel power or offset
becomes the mean of the three. P08's (power 1, offset 0) is unchanged by that. By hand:

1. Keep the old copy (`production.rNpre.json`), as for any file you change.
2. Render the shot as it is: `python -m studio.edit <film> --range <start> <end> --name <ID>_before`. For P08 the
   range is 70.46 to 79.25 s (`timeline.json` start and dur). The file lands in `out/<name>.mp4`.
3. Set the shot's `grade` in `production.json` (or move the site's warmth slider, which writes the same field).
4. Rebuild the timeline (`python -m studio.timeline <film>`) and render the same range with `--name <ID>_warm1`.
5. On the same frame of both renders, compare the R/B ratio (it should move the way you meant) and the
   look-regression measures in `case/13-automated-eval.md`, "Bars". Warming raises saturation too; if it climbs past the
   bar, lower `sat` a little.
6. Show the owner two strengths side by side (for example +0.5 and +1) on the same frame. Until the owner picks,
   put the shot's old grade back in `production.json` (from the `rNpre` copy), so no full cut carries a strength
   nobody chose (a rule for the next film: Tianmu had no such note).
7. If the note names one shot, change that shot only, even if it then stands apart from its scene; list the
   neighbours under "noticed, not changed" with the option of grading the scene (`case/12-review-loop.md`, rule 3).
   Leave the shot out of any later `grade_match.py` run, which would pull it back toward its neighbours.

- **Oversaturation is the common failure.** “Color is too saturated, and the scenes are not as aesthetically
  pleasing. Can we compare the version before the fix vs. the original version (before we initiate the auditing) +
  just swap in Li Bai's face?” [O131] [OWN-240]. Measured: saturation 69–106 against the original's 32–61, from a new
  `celestial` look line in the key-frame prompts plus GPT Image's own colour. That was the look line, not a shot
  grade. Again for D01: “It's so ornated and saturated.” [O187] [OWN-273].
- **Check:** the look-regression check in `case/13-automated-eval.md`, "Bars". It was not run in Tianmu.
- **Caution in v20:** D01, E04 and E05 carry `sat 1.2`, the clamp's limit, and D01 is the shot the owner called
  saturated. Whether this is visible is unclear; compare v19 D01 with round 5's D01 (p86) on the saturation measure.

<!-- media: id=d01-saturation kind=stills shot=D01 before="film v18 D01 +6.17s" after="film v19 D01 +6.17s" caption="D01: ornate and saturated (round 6), then round 5's look with only the face fixed" -->
*Media:* [Before · film v18 · D01 +6.2 s](../media/gen/d01-saturation-before.jpg) · [After · film v19 · D01 +6.2 s](../media/gen/d01-saturation-after.jpg) — D01: ornate and saturated (round 6), then round 5's look with only the face fixed <!-- media-links -->
<!-- media: id=o187-d01 kind=owner-picture file=p85_5497c93701ed.webp caption="The owner's grid of the round 6 D01" -->
*Media:* [the owner's picture p85](../media/owner/p85_5497c93701ed.webp) — The owner's grid of the round 6 D01 <!-- media-links -->

## Trims

- Every clip is asked for the needed length + 0.2 s, rounded up (see `07`); the edit uses `head` + `dur` + `tail` of it. A clip's
  verdict may limit it (`usable_until`): the timeline must not reach past that.
- Trim to end a shot before something goes wrong in it: D09 ends at 6.0 s, before the cup leaves the frame; E05 was
  to end at frame 13021, before a modern radio mast appeared (it was retaken instead).
- Skip a clip's settling frames with `clip_in` (v20: E06 1, D02 6; C04 1 in v16–v17) or enter on an event (C10 51).
- Trimming cannot remove a fault in the used part. A replay, a hidden dissolve or a wrong prop needs a retake.

## Render settings

- `studio/edit.py` defaults: libx264, CRF 19, preset medium, `-tune film`, yuv420p, high profile, GOP 48 (2 s),
  BT.709 tags, lanczos scaling from the clips' 1280×720 to 1920×1080, film grain 1.5. Audio AAC 256k, `+faststart`.
- The edit asserts the joined picture's frame count: "joined picture has {n} frames, the timeline {total}". Never
  bypass it.
- `--deliver MIB` makes a two-pass copy (preset slow, aq-mode 3) at kbps = (MiB × 2^20 × 8 × 0.975 / duration −
  audio) / 1000.
- **Tianmu's first films** (14 Dec): a 30 s test gave 44.4 MB at CRF 19 and 21 MB at CRF 23. CRF 23 was used with no
  separate delivery encode, saving about 1.5 hours. Result: 16,586 frames, 691.083 s, about 4.46 Mb/s, 389 MB (GPT).
  The Nano Banana 3 films came out at 404.6 MiB, over the chat's 400 MiB file-card limit; the audio was re-muxed at
  AAC 192k (picture copied) to 399.4 MiB.
- Round cuts (v17–v19) used the default CRF 19. Restored clips are about 3 times larger, so the cut grew from 817 MB
  (v17) to 938 MB (v19).
- One picture, several soundtracks: render the picture once, then mux each mix with `-c:v copy` (the first films
  muxed three scores onto each picture).

## The credits splice

When only the credits change, replace that part instead of re-rendering the film (`credits_splice.py`, 14 Dec):

1. Conform the 660–690 s part again (CRF 23, medium, grain 1.5) and assert 720 frames.
2. Cut the delivered file at frames with `-segment_frames 15840,16560`; assert the parts are [15840, 720, 26] frames.
3. Join part 0 + the new part + part 2, mux the original audio with `-c copy`, and assert 16,586 frames.
4. Check: a full decode, a contact sheet of the film, and spot frames at the splice (658, 662, 678, 690.9 s).

The first try overflowed the page with one long row; the row was split in two.

## Checks

| Check | How | Pass | Tianmu |
|---|---|---|---|
| Frame count | `ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 out/<slug>.mp4` against the timeline's `duration × 24` | Equal | v17 16,668; v19 16,613 |
| Full decode | `ffmpeg -v error -i cut.mp4 -f null -` | No errors | Run on each of the first films' delivered files |
| Loudness | integrated LUFS, LRA, true peak of the mix and each stem (`studio/mix.py` `lufs()`, written to `mix/mix.json`); of the encode, `ffmpeg -i out/<slug>.mp4 -af ebur128=peak=true -f null -` | 13, Bars | v20 −16.1 LUFS, LRA 9.8, peak −1.7; stems vo −28.3, music −34.2, ambience −37.6, effects −39.1 |
| Dropped frames | `judder.py` and `mend_verify.py` on the cut's shots | No visible double step | See `07` |
| Glitches inside clips and at joins | `frames.py` (every frame: difference, histogram, flow, luminance, saturation, hash, faces; 513 s for the film), `flags.py` (hidden cuts, bursts, repeats), `qc.py` replay rule across cuts | Every flag checked by eye | `flags.py` found hidden cuts in B06 @5620, C01 @7344, F01 @13838, E02 @12054–55, F07 @15617–21; C08 @8847 was lightning; a repeat E07 = E06 (13418 ≈ 13106) |
| Every frame by eye | Contact sheets 8×6 of every frame (`sheets.sh`), shot-group reviewers plus one continuity reviewer | The audit pass bars in 13, Bars | 340–360 sheets per audit; the `-frames:v` bug made one sheet per frame until fixed with `-t` |
| Changed shots in place | A sheet of every changed shot as it plays in the cut | Each fix visible | `cutcheck/changed_shots_in_cut.jpg` (24 shots) |
| Lip sync in the cut | Mouth curve against the voice stem | See `09` | P07 0.463 at −3 frames; P08 0.239 at −8 |
| Event timing | Brightness curve at a timed event | Effect within a frame or two | C10: cut at 394.25 s, brightening from 394.417 s, boom at 394.458 s |
| Look regression | Per shot, against the approved take | 13, Bars | Not run in Tianmu (the gap) |

**How good the automatic glitch checks were.** `studio/qc.py` found 17 of 22 timing faults the reviewers had found
in the delivered v13/v14 clips (18 of 22 counting E01's replay). Hits: A06, A07, B02, B06, C01, C02, C05, C09, D01,
D02, D05, E03, E04, E05, F01, B10, E06. Misses:

- **B08 whip:** a fast camera whip; flow 1.30, under the 2.61 threshold;
- **C10 slow transparency:** slower than any window the gate uses;
- **D08 end dissolve:** change ratio 1.8, under 2.4;
- **E02 snap:** at the clip's very first frame;
- **E01 replay:** not computed in the tuning run; `check_film`'s replay rule caught it (correlation 0.87 with D09's
  first frame against 0.50 with its last). The earlier hash-based repeat check did not.

So: run the gate on every clip as a pointer and a hard stop for `cut`, `dissolve` and `replay`; then look at every
frame anyway. All five misses were later re-made in the retake.

## What went wrong in Tianmu, and the fix

| Fault | Where | Cause | Fix | Result |
|---|---|---|---|---|
| A whip pan | B08 (v13/v14) | Camera whip in the clip; under the gate's flow line | Found by reviewer r4; B08 retaken, later a Seedance first–last clip | Fixed |
| Slow fade | C10 | A slow transparency inside the clip | Retaken; the cut enters at the flare | Fixed (v19) |
| End dissolve | D08 | The model's own cross-fade at 10.4–11.3 s (Omni), 10.21–11.2 s (Omni's second take) | Retaken; the edit ends before it | Fixed (v19) |
| Start snap | E02 | A jump at the clip's first frame | Retaken (E02 also needed a new face [OWN-221]) | Re-made in the retake |
| Internal cut | F01 @ clip 10.0 s (about 576.6 s, frame 13838) | A cut inside the clip; the owner saw it: “F01有glitch，场景转换生硬。” [O120] [OWN-225] | Retaken; round 7 remade the shot on Seedance | Fixed (v16; v19) |
| Radio mast | E05 from frame 13022 (about 542.6 s) to the shot's end | An anachronism in the clip | Plan: end E05 at frame 13021. Then E05 was retaken (walking away, in the futou) | Fixed (v16) |
| Ghost dissolves | P08 → TITLE (faces), TITLE → A01 (two moons) | Dissolves between faces and skies | The dip rule (`6f47abe`) | Fixed |
| Door studs as orbs | P05 → P06 | A dissolve | The slate “两年后　东鲁” | Fixed (v16; slate v18) |
| Golden swoosh | E07 → F01 | A CGI light effect carried across the cut | E07 re-made as ruins with "no palace, no figures, no reflection or vision"; F01 re-made [OWN-224, OWN-225] | Fixed (v16) |
| Jump back | C09 → C10 | C10 opened on a wider, dimmer frame than C09's end | Enter C10 at the flare (`clip_in` 51), cut on the music hit | Fixed (v19) |
| Replay | D09 → E01 | E01 made from D09's key frame | E01 from D09's last frame, a plain cut; D09 ends at 6.0 s | Fixed (v19) |
| Rolling horizon | A08 | A 16° camera roll | A level push-in | Fixed |
| Text collisions | B01 (act mark over a line), F01 (title over the caps), B08, E03 | Fixed placement | Act marks leave before the line; `sub_top` on B08, E03 | Fixed |
| Effects off the picture | P05 boom, P07 clink, B08 knock, C03 roar, C10 boom, D06 plucks, C07 thunder | Retakes and the 25/24 mend moved the events | Re-synced: P05 boom dropped; P07 clink 1.33 s (1.37 s after the mend); B08 knocks 5.38/8.12 s; C03 roar 2.6 s; C10 boom 2.21 s; D06 plucks 1.1/3.9 s; C07 thunder 5.25/7.55 s | Fixed |
| Level steps | A04 → A05 drum; B11 crow; M3 entry; the cue join at 380 s | A 13/16 dB step at A05; a crow over a line | A05 drum −3 dB; B11 crow at 2.45 s, 3 dB under the line; M3 fade-in 0.6 s; a 3 s crossfade at the 380 s join; M10 given its own close | Fixed |
| Saturated look | D01 (round 6) | A key-frame redraw changed the look | Back to round 5's take with only the face fixed | Fixed (v19) |

<!-- media: id=f01-cut kind=stills shot=F01 before="film v14 frames 13836-13840" after="film v19 F01" caption="F01: a cut hidden inside the clip" -->
*Media:* [Before · film v14 · 9:36.6](../media/gen/f01-cut-before.jpg) · [After · film v19 · F01 +6.0 s](../media/gen/f01-cut-after.jpg) — F01: a cut hidden inside the clip <!-- media-links -->
<!-- media: id=e05-mast kind=stills shot=E05 before="film v14 frame 13022" after="film v19 E05" caption="E05: a radio mast in a Tang landscape" -->
*Media:* [Before · film v14 · 9:02.6](../media/gen/e05-mast-before.jpg) · [After · film v19 · E05 +6.0 s](../media/gen/e05-mast-after.jpg) — E05: a radio mast in a Tang landscape <!-- media-links -->
<!-- media: id=b08-whip kind=clip shot=B08 before="film v14 B08" after="film v19 B08" caption="B08: a whip pan the gate missed" -->
*Media:* [clip](../media/gen/b08-whip.mp4) · [still](../media/gen/b08-whip.jpg) — B08: a whip pan the gate missed <!-- media-links -->

## Each saved version carries its own cut

**The bug.** The store looked for the cut under the store's own id for the film (`out/<store id>.mp4`) instead of
the film's slug (`out/tianmu.mp4`), so version 16's cut (816 MB) was skipped without a word. Before that,
intermediate cuts (edit1 to edit5) overwrote each other in the work folder, and the answer to the owner's question
about them [O161] [OWN-251] wrongly said edit5 was in v16.

**The owner:** “Why is there no rendering of each version of the film?” [O162] [OWN-252]; later, “The bug also
applies to the previous versions as well?! I don't see film rendering?” [O202] [OWN-254].

**The fix:**
- `film_slug()` (commit `530cf1d`) finds the cut by the film's slug; the test
  `test_a_film_saved_under_another_id_keeps_its_cut` guards it.
- `--keep-renders` keeps each earlier cut as `renders/<area>/<film>/<path>/<stem>.<hash8>.<ext>`.
- The keep-list fix (`af8d8a1`) also keeps `clips/mended.json`, `clips/restored.json`, `cast/libai.png`, handoff
  files, `stills/imported`, `voice/parts/old` and `clips/*.npy`. `save` now names every file it passes over.
- Versions are immutable, so v16 has no cut. Rebuilding it was advised against and left to the owner [OWN-253].

**The cuts saved** (all under `renders/experiments/tianmu_full_gpt-image-2.6/out/`):

| Version | File | Size | Length | Frames |
|---|---|---|---|---|
| v17 (round 5) | `tianmu.b6b0e8ee.mp4` | 817,205,748 B | 694.5 s | 16,668 (the owner's player showed the last frame's index, 16,667) |
| v18 (round 6) | `tianmu.6adffa40.mp4` | 811.7 MB | 692.25 s | 16,614 by the notes and the audit's frame scan (frames 0–16,613); the owner's player showed the last frame's index, 16,613 |
| v19 (round 7) | `tianmu.10e3df04.mp4` | 938,481,445 B | 692.208 s | 16,613 |

In v19 every shot after P08 sits one frame earlier than in v18.

**Rules:**
- Save every cut you show the owner, under the film's slug, before you ask for review [OWN-265: the owner reviewed
  v17's C10 after round 6 had replaced it].
- After saving, run `verify --download` and check that the version lists its cut.
- Check a step's exit code, not that its output exists: a test `[ -s mix.wav ]` passed on an old file once.

## Delivery

- Chat file cards: 400 MiB per file. Use `--deliver 400` or lower the audio bitrate.
- Larger files: split at hard cuts into parts (Tianmu used 14 parts for a cloud drive).
- Label each delivered file with its picture model, voice and score, and the store version it came from.

## Cost and time

- No paid calls in the edit. Time is the cost:
  - first films: the GPT picture took 1,392 s; a second voice re-rendered only the 3 of 24 parts that changed
    (195 s);
  - CRF 23 with no separate delivery encode saved about 1.5 hours;
  - `frames.py` over the film: 513 s;
  - rounds 6–7: one-pass renders (`--jobs 1`) because of memory; the round 7 edit's first try stopped for memory.
- Memory: the restored clips (about 3 times larger) and the 12-minute mix ran out of RAM; `studio/mix.py` was changed
  to work in pieces.

## Pointers

- Code in the cinema repo: `studio/timeline.py` (transitions, text timing, credits), `studio/edit.py` (conform,
  grade, grain, parts, `--deliver`, `--sheet`), `studio/titles.py`, `studio/qc.py`, `studio/store.py`
  (`film_slug()`, keep-list).
- Session scripts: `grade_match_r7.py`, `judder.py` and the audit tools `frames.py`, `flags.py`, `lineup.py` are
  in `eval_utils/` (cleaned; `grade_match_r7.py` is `eval_utils/grade_match.py`); `mendline.py` is in
  `case/scripts/retake/`. Command lines: `reference/14-pipeline-architecture.md`, "Helper scripts".
- The site grade: `studio/ui/src/work/Grade.tsx`, `studio/ui/src/cdl.ts` (`fromSimple`, `toSimple`),
  `studio/webapp/apply.py`.
- Final-cut checks: `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/cutcheck/`
  (`changed_shots_in_cut.jpg`, `c10_yavg.txt`, `lipscore_cut.log`).
- Timeline and notes: `store://experiments/tianmu_full_gpt-image-2.6@20/timeline.json`,
  `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`.
- Commits: `6f47abe` (dip rule, `qc.py`), `1f5a4b1` (`clip_in`), `fff03d5` (`flip`), `530cf1d` (store slug),
  `af8d8a1` (keep-list).
- The first films' render and splice were scratch scripts (`render_full.sh`, `credits_splice.py`); whether they were
  saved to the store is unclear.
- Related files: `case/07-clips-and-motion.md`, `case/08-continuity-and-coherence.md`, `case/09-lipsync-and-dialogue.md`,
  `case/13-automated-eval.md` (the gate, the whole-film flags, the per-cut audit), `reference/15-storage-and-records.md` (saving
  and verifying versions).
