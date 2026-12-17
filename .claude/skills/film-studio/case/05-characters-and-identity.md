# 05 · Characters and identity

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you cast the lead and the other people in a film, make their reference sheets, and keep each face the same from shot to shot. Also read it when a face drifts, or when someone else starts to look like the lead.

**In short**
- Make a photographic turnaround sheet of the lead before any shot: four views, plain grey background, from the owner's chosen likeness. Make every other look (dream, older, in armour) as an **edit of that sheet**, so the face stays identical. Pass the right sheet with every shot the lead is in.
- Write one identity text for the lead in plain physical words (age, face shape, nose, eyes, beard, headwear rule, robe, mood) and use it everywhere. Ban the words that pull him the wrong way. One stray word ("lean") made a whole sheet wrong.
- Say who in the frame is the lead in each shot (`ref_lead`), and describe every other person **positively**: who they are, their face and beard. "Looks nothing like him" is ignored. Every other person must also look like the period's own people.
- Measure identity on every key frame and every clip: SFace against the sheets (`idstill.py`, `idscan.py`); the pass bars are in `case/13-automated-eval.md`, "Bars". When no face is measurable (too small or turned away), send the shot to an eye review. Never pass it silently.
- Fix a kept frame with a narrow edit of the head, giving it the sheet as a second reference. Regenerate only when the picture itself is wrong. Do not crop, swap or composite faces.

## Inputs and outputs

| In | Out |
|---|---|
| The owner's likeness (Tianmu: the classic portrait, p32) and the research's age, mood and dress (`case/03-research-and-ground-truth.md`) | `cast/libai.png` (the picture, `LIBAI_PICTURE`), `stills/REF_libai.png` (the real-world sheet), `stills/REF_libai_dream.png` (the dream sheet) |
| The bible's identity section | `LIBAI` (the identity text), `REF_PROMPT`, `LIBAI_SHEETS` and `FACE` in `retake.json` |
| The shot list | Each shot's `libai`, `sheet`, `ref_lead` and `fix_sheet` |
| Key frames and the cut | `identity_stills_r6.txt` (idstill), idscan results for each shot, `face_lineup.jpg` |

## Method

1. **Choose the likeness; when the owner points to a portrait, use it.** Tianmu: “李白的形象可不可以多参考一下这张经典画像，就照着这个形象变成真人吧。” [O119 #7]. The portrait is a later painter's idea of him; no reliable likeness survives. Say so in the bible, and use it as the accepted face.
2. **Write the identity text.** Use physical words only, and match the picture. Tianmu's `LIBAI`, in full:
   > "Li Bai, the Tang dynasty poet, as a real Chinese actor of about 44, with the face of the portrait: a full, rounded face with a broad nose, narrow almond-shaped eyes with lifted outer corners under level brows, healthy but not young, fine lines at the corners of the eyes and a little grey at the temples, a long drooping black moustache that hangs from the corners of his mouth down past his chin and a thin wispy black goatee to mid-chest with a few grey strands; he wears a black soft gauze futou with two long soft tails hanging behind, a plain off-white round-collared Tang robe with a narrow black leather belt, and plain black boots; his expression calm, tired and inward, quietly proud"

   This is the real-world look only. In the final film `LIBAI` went into the real-world sheet (`REF_PROMPT`'s `{who}`); the shot texts named the look in their own words, which must agree with the sheet the shot is given. When you paste `LIBAI` into a shot of another look, change these words (each look's exact words and shots: `case/03-research-and-ground-truth.md`, "Looks by shot" and "The costume sentences the final prompts used"):
   - **Dream:** swap "he wears a black soft gauze futou with two long soft tails hanging behind" for "he is bareheaded, his own black hair combed up and tied in a compact topknot on the crown of his head, held by a plain wooden hairpin pushed through it sideways, with a few loose strands at the temples" (the D03 and D09 key-frame texts do exactly this). Keep the robe and belt, and the boots up to B06 (the dream sheet keeps them); from B08 the clogs replace the boots
     (next bullet).
   - **The clogs (B08 to C01):** drop "and plain black boots"; name the socks, straps and clogs, and after B08 the one heel tooth.
   - **Waking (E02–E04):** drop "with a narrow black leather belt" and the futou; write "unbelted", with the futou and the belt on the table.
   - **The road:** add the sword and the bundle; no gourd.
3. **List the banned words** in the bible. Tianmu banned bright lively eyes, proud defiant radiant face, laughing, grinning, beaming, triumphant and ecstatic. These were in P03, P08, B12, F05 and the old character text, and they made him triumphant. The dream chapter later got its laugh back by an owner note [O128] (see below).
4. **Make the sheet from the picture.** Use GPT Image 2.6 with the portrait as the reference and `REF_PROMPT`, at 1:1. The studio feature is "reference sheet from a picture" (`LIBAI_PICTURE`, `REF_PROMPT`; commit `6f47abe`). The prompt asks for “…Not gaunt, not thin-faced. {who}. Four views… front head-and-shoulders, three-quarter, profile, full-length… plain warm grey studio background… A photograph, not a painting or an illustration. No text, no labels, no borders.” Make two takes and pick by eye against the portrait.
5. **Make each other look as an edit of the sheet.** Use `SHEET_LEAD` + the change + `SHEET_TAIL`. Tianmu's dream change (`LIBAI_SHEETS["dream"]`), in full: “he wears no futou and no cap: the black futou and its two hanging tails are gone in every view, and his own black hair, a little grey at the temples, is combed up neatly and tied in a compact topknot on the crown of his head, held by a plain wooden hairpin pushed through it sideways, with a few loose strands at the temples, drawn correctly from each angle”. The rest of the sheet (face, beard, robe, belt, boots) is unchanged. Make two takes; Tianmu chose take 1 for its "more natural hair". The shot key `sheet: "dream"` picks it (`sheet_of(shot)` returns `REF_libai_<sheet>`; commit `61fef75`).
6. **Cast everyone else on paper.** Give each recurring person an age, a face shape, a beard or none, a cap and a robe colour that clearly differ from the lead's. Name who may be in a crowd (reviewer r2c's proposal for Tianmu D08: beardless young men or white-bearded elders, in gauze caps or lotus crowns, no black futou but his; never generated: D08's doubles went when Li Bai was taken out of the shot).
7. **Set each shot's reference keys.** Set `libai=True` on every shot he is in, and `sheet` on dream shots (or, for a kept frame given a hair or face retouch, `fix_sheet`). Set `ref_lead` wherever he is seen from behind or small, or wherever another face is prominent (see "Per-shot reference text").
8. **Stage turns and far shots so the face is set in the first frame.** The clip model gets only the start frame. A face it has to invent mid-turn will be a new face.
9. **Measure every key frame and clip** (see "Checks"). Fix low ones by a narrow head edit with the sheet, then measure again.

<!-- media: id=ref-sheets kind=stills shot=REF before="store://experiments/tianmu_full_gpt-image-2.6@20/media/stills/REF_libai.png" after="store://experiments/tianmu_full_gpt-image-2.6@20/media/stills/REF_libai_dream.png" labels="Real world|Dream" caption="REF_libai (real world, futou) and REF_libai_dream (topknot), from store reference_sheets.jpg" -->
*Media:* [Real world · film v20 · REF_libai.png](../media/gen/ref-sheets-before.jpg) · [Dream · film v20 · REF_libai_dream.png](../media/gen/ref-sheets-after.jpg) — REF_libai (real world, futou) and REF_libai_dream (topknot), from store reference_sheets.jpg <!-- media-links -->
<!-- media: id=o119-portrait kind=owner-picture file=p32_15c565afe84d.webp caption="The classic portrait the owner chose [O119 #7]" -->
*Media:* [the owner's picture p32](../media/owner/p32_15c565afe84d.webp) — The classic portrait the owner chose [O119 #7] <!-- media-links -->

## The cast in Tianmu

| Person | Shots | How they were described | Notes |
|---|---|---|---|
| Li Bai, real world | Every shot by look: `case/03-research-and-ground-truth.md`, "Looks by shot" | `LIBAI` + REF_libai | About 44, weary, quietly proud (Tianmu decision) |
| Li Bai, dream and waking | As above | The dream change + REF_libai_dream, or a hair-only retouch of a kept frame | In D01–D09 he is the Li Bai of 将进酒 (Bring in the Wine): laughing, striding, a drained toast; arms open only in B12 |
| The Donglu friend who speaks | P07, and F01 (which uses P07 as a reference) | Round 5: “a thin, long-faced man of about fifty with hollow cheeks, bushy greying eyebrows and a short, full, square-cut black-and-grey beard… no long drooping moustache and no wispy goatee; he looks nothing like Li Bai; black futou and dark blue round-collared robe”. Round 7: a clearly Han Chinese face (below) | First draft: "a lean man of about forty with a short black beard". That gave him Li Bai's face [O127] |
| The other six friends | P06–P08 | Scholars in futou and round-collared robes | Silhouettes behind blinds in P06 |
| The eunuch | P04 | An old palace eunuch in dark green silk | The audit found a Ming cap and a moustache |
| The emperor | P02 | Round 7: readable, about 60, grey beard, on the dais | Round 6: tiny and faceless [O195] |
| Immortals | D01–D09 | Varied ages; D04 a lead woman | D04's identical faces were fixed in phase 3; in round 6 a bearded man behind her was edited clean-shaven under a gold crown |

## A lead with no portrait, and crowds (untested)

Tianmu had a portrait the owner chose. Neither part of this section was tried as written; it follows from what went
wrong in Tianmu.

**A lead with no portrait** (a farmer, a fisherman, a woman no painter drew):

1. Design the face in words from the research: age, sex, build, face shape, nose, eyes, brows, beard or none, hair, skin,
   mood, and the period's dress (`case/03-research-and-ground-truth.md`). Use physical words only, and ban the words that
   would pull the face wrong (Method step 3).
2. Make the sheet from the text alone: set no `LIBAI_PICTURE`, and give the film its own `REF_PROMPT` built like
   Tianmu's four-view sheet (Method step 4), with nothing in it about a picture. Without one, the studio's default is
   a single head-and-shoulders portrait that asks for a "proud, slightly amused" face (`studio/stills.py`). Make three
   or four takes.
3. Pick the take that best fits the text and the research, and show the owner all the takes side by side with your
   pick; a note from them overrides it. Write the pick, and their words if any, into the bible. That take
   is now the likeness; from here, work as in Method step 5 (every other look is an edit of that sheet).

**Crowds and many faces:**

- Give each person who can be seen an age, a sex and a look. A group named only as a group ("the deities") came out
  with one face on every deity in D04 [OWN-016](issues/identity-and-faces.md#own-016); the fix was "Four or five
  deities played by real Chinese actors of different ages … each with a distinct, natural, well-proportioned face"
  (kf v6).
- Name who may be in the crowd (Method step 6; proposed for D08, never tried there). A negative clause alone ("nobody looks like him") is ignored.
- The lookalike check applies to every face, not only the lead's: no other face may come near the lead's sheet. The
  bar is in `case/13-automated-eval.md`, "Bars".
- Keep small figures few and large enough to be drawn properly, or soft silhouettes (the bible). A tiny face is
  unmeasurable and often wrong: in round 6 the emperor in P02 was tiny and faceless [O195].

## Per-shot reference text (`ref_lead`)

The default lead line, sent with the sheet, is “The man in this scene is the same man as in the reference image, with the same face, hair, beard and robe.” In P07 that line gave the sheet's face to the friend facing the camera, because Li Bai was a blurred back. The owner caught it: “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127] [OWN-237].

The fix was a per-shot `ref_lead` (commit `d7cc9f7`). P07's reads:

> “Li Bai, seen from behind, is the man in the reference image, with the same futou, hair and robe. Every other man in the scene is a different person who looks nothing like him: a different face shape, age and beard.”

The friend got a positive description at the same time. In P07, a crimson-robed man in the background who also resembled Li Bai (found by reviewer r2a) became “a young clean-shaven man about 30”.

**The negative clause alone did not work.** In D08, reviewer r2c found two near-doubles of Li Bai among the immortals. "Every other man looks nothing like him" had been ignored. r2c proposed naming who else was there (Method step 6), but no D08 take carried that text: the frame went back to its original prompt, with no Li Bai and no sheet, and the doubles went with him (`decisions.md`; journal `image:D08`).

**Round 7: the friend looked foreign.** The owner: “这个友人看着有点像外国人 有点出戏” [O189] [OWN-275]. The lookalike fix had pushed him to a long, hollow face, and nothing checked the period look. P07 was retouched to:

> “a clearly Han Chinese face: a man of about fifty from northern China with a broad, flat face, high flat cheekbones, a low, broad nose bridge and a rounded nose tip, narrow single-lidded dark eyes set shallow under a smooth brow, warm light-olive skin…”

The lip sync was then redone, and F01 followed, since it uses P07 as a reference.

<!-- media: id=o127-lookalike kind=owner-picture file=p57_a97e82502e88.webp caption="O127: the toasting friend has Li Bai's face" -->
*Media:* [the owner's picture p57](../media/owner/p57_a97e82502e88.webp) — O127: the toasting friend has Li Bai's face <!-- media-links -->
<!-- media: id=o189-friend kind=owner-picture file=p87_91239a75bb1c.webp caption="O189: the friend looks foreign" -->
*Media:* [the owner's picture p87](../media/owner/p87_91239a75bb1c.webp) — O189: the friend looks foreign <!-- media-links -->
<!-- media: id=p07-friend kind=stills shot=P07 before="film v18 +3.0s" after="film v19 +3.0s" caption="P07: the friend retouched to a Han Chinese face" -->
*Media:* [Before · film v18 · P07 +3.0 s](../media/gen/p07-friend-before.jpg) · [After · film v19 · P07 +3.0 s](../media/gen/p07-friend-after.jpg) — P07: the friend retouched to a Han Chinese face <!-- media-links -->

## Identity drift: where and why

The owner flagged a changed face again and again:
- B06: “谢公宿处今尚在 李白转过身来脸换了一个人的脸，又有identity的问题。” [O119 #9]
- C04: “C04人又变了” [O119 #13]
- C08: “C08又换了个人。李白咋突然变老了。” [O119 #15]
- D01: “D01这又换了个人。。。” [O119 #18]
- E02: “E02李白突然又变老了 感觉换了个人” [O119 #21]
- E05: “世间行乐亦如此这里李白又换了个人。” [O120]
- Then in round 7:
  - C01: “C01看着不像李白” [O173]
  - D01: “D01李白大笑这个挺好的，就是开着不太像李白，又有identity issue” [O180]
  - E01: “这看着可以更像李白一点，现在有点不像” [O183]
  - F03: “这个scene有点不像李白” [O185]

**Causes found:**
- **No reference image on most shots.** In the first GPT film only a few shots had `libai=True` (P03, P08, B01, B12, D03, D09, E02, F05 and a few others). The rest said "a poet in white robes".
- **Omni sees only the start frame.** When he turns, or the camera moves round him, the model invents the face it cannot see. B06 turned him round, and the face changed (p36, frame 5544).
- **Small and turned faces** (C01, F03) drift most and are not measured (see "Checks").
- **The dream sheet is a different look,** and a regenerated frame drifts toward a generic face unless the sheet is passed.
- **Strong emotion distorts the face.** D01's laugh read as a different man.

**Fixes:**
- **Every shot with him gets the sheet** (v15 onward). The bible rule: “When he turns or moves away from the camera, the shot is written so that his face is established in the first frame.”
- **B06 was restaged** so he never turns [OWN-209].
- **Round 7 added a face retouch (`FACE`)** that passes the sheet as a second reference (`fix_sheet`: "dream", or True for the real-world sheet; `plan.py` passes it to the `_fix` edit):
  > “Li Bai's face is the face of the man in the second reference image (the character sheet), seen from this angle: a man of about 44 with a full, rounded face, broad soft cheeks, a broad nose and narrow almond eyes, fine lines at the eyes and a little grey at the temples, a long, thin drooping moustache whose two ends hang below his chin, and a thin, sparse, wispy goatee of long straight hairs hanging to mid-chest”
- **An end frame has no retouch of its own.** `RETOUCH` and `FACE` make `<ID>_fix` from the first frame only
  (`studio/stills.py`). An end frame drawn as an edit of the first (`pose2`, `pre2`, `strike`) follows it: accept the
  retouched first frame, then ask for a new take of `image:<ID>b` (`takes` in `production.json`, or Retake… on the
  site). An end frame with its own text (`still2`) is redrawn with the face written into that text. Untested in
  Tianmu.

| Shot | Before (idstill or scan) | Fix | After |
|---|---|---|---|
| C01 [O173] | idstill 0.37 | `FACE` retouch | idstill 0.55. Clip take 1 median 0.34 (16 of 22 frames below the line): rejected. Take 2, with a beard note: 0.58 (3 of 24 below), about $0.85 [OWN-261] |
| D01 [O180] | scan 0.59, low 0.46 | Back to round 5's pinned prompts (the image and video attempts), plus `FACE` only | idstill 0.61 → 0.68; clip 0.55 [OWN-267] |
| E01 [O183] | scan 0.47 | Starts on D09's last frame | clip 0.54; passed by eye [OWN-270] |
| F03 [O185] | no face found | `FACE` retouch | idstill 0.64; clip 0.49 [OWN-272] |
| B03–B05 | — | Relaxed pose retakes | idstill 0.34 / 0.53 / 0.35 |
| P04 | idstill 0.70 | Re-lit retouch | 0.66; clip 0.65 |
| F01, F01b | — | New frames; clip restored | idstill 0.70 and 0.54; three checks after the restore 0.67 / 0.63 / 0.57 |
| C04 | round 6 still 0.73 against the good-shot mean (0.63 against the sheets). Not the clip's softness ratio, which was also 0.73 (`case/13-automated-eval.md`, "Bars") | The soft Seedance clip restored (round 7) | Three face checks after the restore: 0.55 / 0.56 / 0.65 |
| C08 | round 6 still 0.58 against the good-shot mean (0.55 against the sheets) | New frame, Seedance clip, restored | Three checks after the restore: 0.42 / 0.49 / 0.47; passed by eye [OWN-215] |
| B10 | 0.64 | Round 6 retake, round 7 arm fix | — |

Several of these finished below the recommended bar (`case/13-automated-eval.md`, "Bars") and were passed by eye. The scores rank shots well; they do not replace looking.

<!-- media: id=b06-turn kind=owner-picture file=p36_cf785e84cbb9.webp caption="O119 #9: B06, the face changes when he turns" -->
*Media:* [the owner's picture p36](../media/owner/p36_cf785e84cbb9.webp) — O119 #9: B06, the face changes when he turns <!-- media-links -->
<!-- media: id=c01-face kind=stills shot=C01 before="film v18 +2.87s" after="film v19 +2.87s" caption="C01: a young face with a short beard, then Li Bai" -->
*Media:* [Before · film v18 · C01 +2.9 s](../media/gen/c01-face-before.jpg) · [After · film v19 · C01 +2.9 s](../media/gen/c01-face-after.jpg) — C01: a young face with a short beard, then Li Bai <!-- media-links -->
<!-- media: id=d01-laugh kind=stills shot=D01 before="film v18 +3.0s" after="film v19 +3.0s" caption="D01: the laugh kept, the face brought back to the sheet" -->
*Media:* [Before · film v18 · D01 +3.0 s](../media/gen/d01-laugh-before.jpg) · [After · film v19 · D01 +3.0 s](../media/gen/d01-laugh-after.jpg) — D01: the laugh kept, the face brought back to the sheet <!-- media-links -->

## Checks

**The face check, `idscan.py` (on cuts and clips) and `idstill.py` (on key frames):**
- YuNet (score 0.8) finds faces; SFace embeds them. It looks at one frame in every 12, half a second at 24 fps.
- In each frame it keeps the face closest to either sheet, so a crowd does not hide him. It records each shot's median, its low and the frame of the low.
- Faces narrower than 70 px are skipped (the scan's own limit). It compares cosines with SFace's same-person line; that number, and every pass bar, is in `case/13-automated-eval.md`, "Bars".

**What it showed in Tianmu** (the history; not bars):
- The round 6 cut, scanned against the sheets: P08 0.89 and P03 0.81, the shots no one questioned. The shots the owner complained about: E01 0.47, D01 0.59 (low 0.46), E02 0.58, C04 0.58, B10 0.64, D03 0.72 (low 0.52).
- The round 6 stills (`identity_stills_r6.txt`) were scored two ways. Against the mean of nine good shots: good shots 0.84–0.90; B10 0.64, C04 0.73, C08 0.58, D01 0.76, F01 0.61, E02 0.33. Against the sheets: B10 0.73, C04 0.63, C08 0.55, D01 0.74, F01 0.74, E02 0.42. Say which reference a number used whenever you quote one. Round 7's `idstill.py` numbers (the table above) are against the sheets.
- The round 5 grid: C08 0.72, D01 0.69, P07 0.60 (the friend, so the wrong face), D04 0.38 (a woman), others 0.78–0.89. The first grid was mis-scaled: boxes were found at 960×540 and had to be doubled.
- Frames the owner approved scored 0.55–0.84. The score is a guide, not a verdict.

**What it missed:**
- **C01 and F03 were too small or turned to measure.** These were exactly the shots the owner flagged [O173, O185].
- **It cannot see a lookalike.** P07's friend wearing Li Bai's face would score *high*.
- It reads low when other faces crowd the frame (P04, F01).
- D01 was measured low (0.59, low 0.46) but stayed in the cut, because the score was a note, not a stop.

**Gates for a new film** (recommended; none ran as a gate in Tianmu): the lead on every key frame and on the used span of every clip; every other face against the lead's sheet (the lookalike check); any shot with no measurable face goes to a reviewer, who judges it against the sheet; and a reviewer asks whether everyone in frame looks like the period's own people. The numbers: `case/13-automated-eval.md`, "Bars".

**By eye:**
- A face lineup: `lineup.py` crops every lead face in the cut into one sheet, 24 faces. In audit 1 it showed drift in B12, C02, C04, C08, D01, E02 and F01.
- A head zoom on every edited frame, against the sheet.
- The reviewers' brief asks two questions: “is this the lead?” and “does ANY other person resemble the lead?”.

## Face swaps: tried, then stopped

On 16 Dec, from 10:45 to 11:02, Claude tried swapping the new face into the original dream frames. The owner had asked to compare the original with “just swap in Li Bai's face” [O131].
- `faceswap.py` cropped the head and edited it with GPT Image 2.6 or NB3. It then colour-matched the result in Lab space and pasted it back with a difference mask inside an ellipse. D01 showed the old hair bun until the ellipse was widened. There was also a recompose mode.
- The fal face-swap endpoints were unavailable or refused (401/404), and fal had no face-swap model to use. GPT Image 2.6 gave the best likeness.
- A seven-version page set out, per shot:
  1. the original;
  2. the face swapped, topknot kept;
  3. the face swapped plus the futou, after the owner asked “For the editing versions, you'd need to swap in the hat as well?” [O136];
  4. a regeneration, after the owner asked “maybe add a 3rd version with re-generation. Some colour drift is fine.” [O133];
  5. round 1;
  6. the current frame;
  7. the current frame toned.
  Versions 2–4 exist only for D01, D03 and D09.
- The owner did not pick per shot. They asked instead to regenerate the original dream and to edit it whole: “我还是喜欢原版的梦境，你要不用原版梦境的prompt再generate一遍？然后再试一版直接在原版梦境上做editing” [O144].
- At 12:10 Claude began a segmentation composite of D09, pasting only the changed region back. The difference mask covered 64 % of the frame, because the bystanders had been redrawn, and the clipseg mask missed the head and belt. The owner stopped it: “Stop, don't do segmentation please” [O147] [OWN-245]. No reason was given; unclear why. The work was growing complex and failing, and it went beyond the owner's question.

Session rule after that (Claude's reading of O147, not the owner's words): **no segmentation and no compositing in the film. A plain box mask as a model input is fine. Face swapping counts as compositing.**

## Edit or regenerate

The owner asked the question directly: “Do you plan to do an image re-generation reusing the original prompt + using new Li Bai face as reference; or do you plan to just do an image editing to swap in the new Li Bai face?” [O132], and “这个光换脸会不会有artifact，相对于regen？” [O145].

Measured on the dream frames, SFace likeness to the dream sheet and Laplacian sharpness:

| Shot | Likeness: original / edit / regen | Sharpness: original → edit vs regen | Pick |
|---|---|---|---|
| D01 | 0.27 / 0.54 / 0.64 | 117 → 69 vs 110 | Edit |
| D03 | 0.35 / 0.73 / 0.71 | 137 → 87 vs 95 | Edit |
| D09 | 0.39 / 0.71 / 0.81 (bystanders 0.88–0.91) | 166 → 128 vs 154 | Edit |

- **The whole-frame edit** (GPT Image 2.6, with the dream sheet as reference) redraws the whole frame: the mean absolute difference was about 10–13. It comes back 768 px tall instead of 756, slightly soft, with a faint woven pattern added to the robe. It leaves no seams. The fix was to resize to 1344×756 and apply an unsharp mask (radius 1; 25 %, 15 % and 0 %).
- **The regenerations were weaker as pictures.** D07's phoenixes came out like pheasants or roosters, and D01 was stiff. For frames without Li Bai the owner said “无李白的这几张就根据quality挑选更好的一张吧” [O146]. Sharpness, original vs regen: D02 126/217, D04 250/230, D05 445/221, D06 375/348, D07 332/435, D08 645/946. The originals were kept for D02 and D04–D07; D08 was regenerated.
- The owner accepted the picks: “I like your recommendations, agree with all of them.” [O148]

**Rule:** if the picture is right and only the person is wrong, edit it narrowly (head, hair or one prop) with the sheet as a reference, then check it at head zoom. Regenerate when the composition, scale or light is wrong. Expect a regeneration to change more than you asked.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Li Bai triumphant and young [O119 #7] | Banned words; no likeness | Portrait sheet, about 44, words banned | Fixed in v15–v16 [OWN-207] |
| The first sheet was gaunt and older | The word "lean" left in the text | Removed "lean" everywhere (`FACE` swaps "lean" for "full, rounded face"); overruled old checks that asked for it | Take 2 used |
| Face changes between shots | No reference on most shots | Sheet on every shot with him | Mostly fixed; round 7 found four more |
| Face changes when he turns (B06) | The clip invents the unseen face | Restaged; face set in frame 1 | Fixed in v16 [OWN-209] |
| The friend has Li Bai's face (P07) [O127] | The lead line gave the sheet's face to the visible man | `ref_lead`; the friend described positively | Fixed in v15 [OWN-237] |
| Doubles among the immortals (D08) | A negative clause was ignored | Li Bai taken out of the shot (the original prompt, no sheet); naming the crowd (r2c's proposal) was never tried | Fixed when the fairyland went back to its original frames (16 Dec) |
| The friend looks foreign [O189] | Over-correction; no period-look check | A Han Chinese face, described in detail | Fixed in v19 [OWN-275] |
| C01 and F03 drift unflagged [O173, O185] | Faces under 70 px skipped silently | `FACE` retouch; escalate unmeasured faces to the eye | Fixed in v19 |
| D01 measured low but kept | The score was a note, not a stop | Pinned round 5 prompts + `FACE` | Fixed in v19 [OWN-267] |

## Cost and time

- **Sheets:** two takes of each sheet with GPT Image 2.6. The whole 60-frame round they belonged to cost $4.11.
- **Face retouches:** one key-frame edit each in round 7 (unit prices: `case/06-key-frames.md`, "Cost and time"). A clip retake to fix identity cost about $0.85 for C01 ($0.849 in `journal/spend.json`).
- **Face checks:** local CPU, no cost. Runtime is not recorded (unclear).
- **The face-swap trial** (10:45–11:02) and **the segmentation trial** (12:10–12:12) were not used. The edit-or-regenerate comparison in between (11:56–12:19) settled the dream frames.

## Pointers

- `store://experiments/tianmu_full_gpt-image-2.6@20/media/stills/REF_libai.png`, `media/stills/REF_libai_dream.png` and `media/notes/reference_sheets.jpg` (the sheets as shipped).
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/film_patch/retake.json`: `LIBAI`, `REF_PROMPT`, `LIBAI_PICTURE`, `LIBAI_SHEETS`, `RETOUCH`, and each shot's `ref_lead` and `sheet`. This copy is from before round 6: no `fix_sheet`, no round 7 `FACE` retouches, and its P07 retouch is the older clean-shaven text, not the round 7 Han face; the final `fixes.json` and `make_retake.py` are in the review record (`reference/14-pipeline-architecture.md`, "Helper scripts").
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/bible.md`: "Li Bai, every shot he is in"; "Other men never look like Li Bai"; "In the dream he is the Li Bai of 将进酒".
- `store://experiments/tianmu_retake_review@5/`: `comparisons/` (gpt, gpth, nb3, nb3h, regen, toned, comp, the stopped segmentation); `rounds_5_7/fs/r7_fix/` (the `FACE` retouches); the audit lineups.
- Scripts: `idscan.py`, `idstill.py`, `lineup.py`, `faceswap.py` (not to be used in a film), `dream_versions.py`, `regen.py`, `r7_notes_patch.py` (`FACE`, `ONE_TOOTH`, the P07 Han face). Where they are and how to run them: `reference/14-pipeline-architecture.md`, "Helper scripts".
- Commits: `6f47abe` (sheet from a picture), `d7cc9f7` (`ref_lead`), `61fef75` (sheets for each look).
- Issues: OWN-202, OWN-207, OWN-209, OWN-213, OWN-215, OWN-218, OWN-221, OWN-223, OWN-237, OWN-241, OWN-244, OWN-245, OWN-261, OWN-267, OWN-270, OWN-272, OWN-275.
