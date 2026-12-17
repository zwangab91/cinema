# Motion and physics

These are faults in how things move inside a clip, and in whether a figure sits in its scene: a toast that never
moves, a one-frame pop or a second man fading in, a poet flying like Superman or striking a cartoon power pose, an arm
braced at an odd angle, immortals standing like wooden dolls, and a man lit like a studio portrait against a storm or
a soft gallery, so that he looks pasted on. In Tianmu the causes were: shots that never went through a video model (P07
was a still picture under a camera pan); prompts that named an action ("flying", the gate bursting open) without a
natural human reaction, so the models fell back on superhero and anime poses; crowds with no action of their own;
figures too small for the model to hold steady; figures lit soft and even while the scene around them was not; and an
image "edit" endpoint that quietly redraws and softens the whole frame. Prevention is taught in
`case/07-clips-and-motion.md` (routes, poses, crowds, scale, lighting the figure with the scene's light); keeping scale and
pose consistent across shots is in `case/08-continuity-and-coherence.md`; the checks are in `case/13-automated-eval.md`. Times
are UTC. Versions: "GPT kf vN" are the 14 Dec key-frame rounds; film v14 is the first full GPT Image 2.6 + Omni film,
which the owner reviewed on 16 Dec; v17, v18 and v19 are the cuts of rounds 5, 6 and 7 (v19 is the final cut). The v16
cut was never saved, so a fix made in v16 is first seen in v17.

### OWN-030 · D06b: too little motion, then too much {#own-030}

**Raised** [O045] 14 Dec 08:46; [O046] 08:48 · **Shots** D06b (the second pose of D06, the tiger playing the zither) · **Status** superseded: the "b" frames never reached the video model

**The owner's words**

> “D06b (GPT) is a good flag of too little motion, can we fix?” [O045]

> “D06 is too dramatic of a change.” [O046]

**What was wrong.** On 14 Dec some shots had a second key frame, a "b" pose, meant to drive their motion. GPT Image 2.6
had taken "paw raised a little above the strings" literally, so D06b barely differed from D06 (mean pixel difference
15.6). The first fix went too far. Claude read "too dramatic" as the jump from D06 to the new D06b.

**What was tried.**
1. GPT kf v9 (08:47): the right paw lifted high at the top of a sweeping stroke, the head turned down, a lean, the left
   paw on the strings. About 40% more change from D06 (pixel difference 21.8). $0.068.
2. GPT kf v10 (08:49): a moderate pose, `EDIT_CHANGE["D06b"]`: "The tiger has lifted its right front paw about its own
   height above the strings … Its body, its posture and its left front paw resting on the strings are unchanged."
   Pixel difference 17.2. $0.068.

**The fix.** v10 was accepted, then found to be moot. Gemini Omni animates from the first key frame and the text only;
the "b" frames fed only the local 2.5D route (Claude's note, 14 Dec 10:44). The v16 film has no "b" frames, and D06's
motion was later judged on the clip itself.

**Before and after**

<!-- media: id=own-030-a kind=stills shot=D06b before="GPT kf v8" after="GPT kf v9" caption="D06b: the paw barely raised (v8) against the big sweeping stroke (v9), which the owner found too dramatic" -->
*Media:* [Before · key frames v8 · D06b](../../media/gen/own-030-a-before.jpg) · [After · key frames v9 · D06b](../../media/gen/own-030-a-after.jpg) — D06b: the paw barely raised (v8) against the big sweeping stroke (v9), which the owner found too dramatic <!-- media-links -->
<!-- media: id=own-030-b kind=stills shot=D06b before="GPT kf v9" after="GPT kf v10" caption="D06b: the big stroke (v9) against the moderate pose that was kept (v10)" -->
*Media:* [Before · key frames v9 · D06b](../../media/gen/own-030-b-before.jpg) · [After · key frames v10 · D06b](../../media/gen/own-030-b-after.jpg) — D06b: the big stroke (v9) against the moderate pose that was kept (v10) <!-- media-links -->

**Caught by** the owner only; on 14 Dec there was no motion check. Today `motion_check.py` measures how much a clip
moves after its first second (it flagged low motion in P04, B02 and A02); how much motion is right stays a taste call
(`case/13-automated-eval.md`).

**Lesson.** Before paying for an asset, check that the next model actually uses it, and tell the owner when it doesn't.
Judge motion on the clip, not on a second still.

### OWN-205 · The toast is frozen {#own-205}

**Raised** [O119] point 5, 16 Dec 08:38 · **Shots** P07 · **Status** fixed (v16; the Omni take in v19)

**The owner's words**

> “5. 敬酒的scene是frozen的。” [O119]

<!-- media: id=own-205-p30 kind=owner-picture file=p30_cfd4a691f3dd.webp caption="The owner's screenshot of P07 +3.58 s (v14, frame 1405): friends raise their cups; Li Bai at centre, eyes closed; moon, lake and a red pavilion behind" -->
*Media:* [the owner's picture p30](../../media/owner/p30_cfd4a691f3dd.webp) — The owner's screenshot of P07 +3.58 s (v14, frame 1405): friends raise their cups; Li Bai at centre, eyes closed; moon, lake and a red pavilion behind <!-- media-links -->

**What was wrong.** P07, the friend's toast and question (太白兄，此去吴越…何日再会？), had never gone through a video
model. Gemini Omni 1.2 Flash takes no audio, and the studio refused Omni for any shot where someone on screen speaks a
recorded line ([OWN-035]). So P07, a wide shot, was made by the local renderer (`local:studio-2.5d`): a still picture
under a camera pan, with a LivePortrait face. A panned still reads as frozen. P08 and F05 were made the same way.

**What was tried.**
1. v16: a new P07 key frame in which the friend speaks, with his own face ([OWN-237]). The clip was made with Seedance
   2.5 reference-to-video, with the friend's line given as `@Audio1`. LatentSync on fal then redrew the mouth; the
   result was retimed from 25 to 24 fps and imported with a receipt (`import_synced.py`). Seedance reference spend on
   P07 and P08 was $19.20 by 16:36.
2. Round 5: the cup is set down at 1.33 s, so the clink was moved there (1.37 s after the round 7 mend).
3. Round 7: the friend's face retouched ([OWN-275]), then an Omni take in which he speaks in Omni's own voice
   ([OWN-258]).

**The fix.** P07 is a real generated clip: Seedance from v16, the Omni take r7b in v19. The owner never called it
frozen again; later notes on P07 were about the friend's face and the lip sync.

**Before and after**

<!-- media: id=own-205 kind=clip shot=P07 before="film v14" after="film v19" caption="P07: a panned still with a puppet face (v14) against a generated take in which the friend raises his cup and speaks (v19)" -->
*Media:* [clip](../../media/gen/own-205.mp4) · [still](../../media/gen/own-205.jpg) — P07: a panned still with a puppet face (v14) against a generated take in which the friend raises his cup and speaks (v19) <!-- media-links -->

**Caught by** the owner only; this was before any clip check existed. Now `studio/qc.py`'s `held` rule flags a still
picture being panned, and `motion_check.py` flags a clip that barely moves after its first second
(`case/13-automated-eval.md`).

**Lesson.** Check that every shot actually went through a video model; a still under a camera move reads as frozen.

### OWN-216 · C09 glitch {#own-216}

**Raised** [O119] point 16, 16 Dec 08:38 · **Shots** C09 · **Status** fixed (v16); superseded by round 7's reshoot ([OWN-264])

**The owner's words**

> “16. C09有glitch” [O119]

<!-- media: id=own-216-p41 kind=owner-picture file=p41_cb900bdf0afc.webp caption="The owner's screenshot of C09 +6.04 s (v14, frame 9193): huge dragon-carved stone gates with a glowing seam and debris; a tiny figure at the bottom; subtitle 洞天石扉" -->
*Media:* [the owner's picture p41](../../media/owner/p41_cb900bdf0afc.webp) — The owner's screenshot of C09 +6.04 s (v14, frame 9193): huge dragon-carved stone gates with a glowing seam and debris; a tiny figure at the bottom; subtitle 洞天石扉 <!-- media-links -->

**What was wrong.** In v14's C09 (洞天石扉, "the stone door of the grotto heaven") the clip had smeared brown dust
streaks, and the tiny figure at the foot of the gates flickered.

**What was tried.**
1. v15: a new key frame, a titanic gate "fifty times a man's height", with the man about 1/9 of the frame's height.
2. Clip round 1 (Omni): a one-frame pop at 1.54 s (frames 37 to 38). Retake.
3. Clip round 3 (Seedance 2.5): "A second, larger Li Bai fades in from nothing next to the figure from the first
   frame." Retake.
4. The next Seedance take was used: a slow push-in (scale about 1.38 by 12 s). This is v17's C09.
5. On v17 the owner asked for the earlier, larger composition, and round 7 reshot C09 ([OWN-264]).

**The fix.** A clean take with no pop, no streaks and no second figure (v16, seen in v17). The final C09 is round 7's.

**Before and after**

<!-- media: id=own-216 kind=clip shot=C09 before="film v14" after="film v17" caption="C09: smeared dust and a flickering tiny figure (v14) against the clean push-in of the v16 fix (v17); reshot again in v19, see OWN-264" -->
*Media:* [clip](../../media/gen/own-216.mp4) · [still](../../media/gen/own-216.jpg) — C09: smeared dust and a flickering tiny figure (v14) against the clean push-in of the v16 fix (v17); reshot again in v19, see OWN-264 <!-- media-links -->

**Caught by** the owner first. `studio/qc.py`, calibrated afterwards on the delivered clips, counts C09 among its hits.
On the retake clips the eye reviewers caught the one-frame pop and the second Li Bai (ROUNDS.md verdicts;
`case/13-automated-eval.md`).

**Lesson.** Keep a figure big enough for the model to hold. Tiny figures flicker, and the model may add a second one.

### OWN-244 · Does a face-only edit leave artifacts, compared with a regeneration? {#own-244}

**Raised** [O145] 16 Dec 12:08 · **Shots** D01, D03, D09 (key frames) · **Status** fixed (mitigated)

**The owner's words**

> “这个光换脸会不会有artifact，相对于regen？” [O145]

The owner then accepted Claude's recommendations, this one among them:

> “I like your recommendations, agree with all of them.” [O148]

<!-- media: id=own-244-p62 kind=owner-picture file=p62_6f0565effd77.webp caption="The owner's screenshot of the D09 comparison: 原版直接编辑 推荐 (edit the original, recommended) against 原提示词重生成 (regenerate from the original prompt)" -->
*Media:* [the owner's picture p62](../../media/owner/p62_6f0565effd77.webp) — The owner's screenshot of the D09 comparison: 原版直接编辑 推荐 (edit the original, recommended) against 原提示词重生成 (regenerate from the original prompt) <!-- media-links -->

**What was wrong.** The owner wanted the original fairyland kept and only Li Bai's face brought to the new reference
sheet ([OWN-243]). Two routes were on the table: edit the original frame, or regenerate it from the original prompt.
Checked with full-resolution crops and a pixel diff (12:08–12:17): GPT Image 2.6's edit endpoint redraws the whole
frame, not just the face.
- Every pixel changes (mean absolute difference about 10–13), bystanders included, though they stay the same people
  (D09, 0.88–0.91).
- The frame comes back 23–41% softer (Laplacian sharpness D01 117 → 69, D03 137 → 87, D09 166 → 128) and stretched
  from 756 to 768 pixels high, with a faint woven pattern on the robe.
- There are no seams, because nothing is pasted, and the likeness is good: SFace against the dream sheet D01 0.27 →
  0.54, D03 0.35 → 0.73, D09 0.39 → 0.71.
- The regenerations stay sharp (110, 95, 154) and match as well (0.64, 0.71, 0.81), but change the composition: D01
  stiff and frontal, D03 small and distant, D09 a goofy laugh.

**What was tried.**
1. The comparison above.
2. A segmentation and composite, to paste only the changed Li Bai onto the untouched original (12:10–12:12). D09's
   difference mask covered 64% of the frame, because the bystanders had been redrawn, and a clipseg mask missed the head
   and belt. The owner stopped it ("Stop, don't do segmentation please" [O147], [OWN-245]); it is kept as an unused
   trial.

**The fix.** Keep the edits, resize them back to 1344×756 and apply a light unsharp mask to the whole frame (radius 1;
25%, 15%, 0%). No compositing. These are the v15 key frames of D01, D03 and D09.

**Before and after**

<!-- media: id=own-244 kind=stills shot=D09 before="GPT kf v14" after="GPT kf v15" caption="D09 key frame: the original (v14) against the face-only edit, resized to 1344x756 and lightly sharpened (v15)" -->
*Media:* [Before · key frames v14 · D09](../../media/gen/own-244-before.jpg) · [After · key frames v15 · D09](../../media/gen/own-244-after.jpg) — D09 key frame: the original (v14) against the face-only edit, resized to 1344x756 and lightly sharpened (v15) <!-- media-links -->

**Caught by** the owner's question; Claude answered it by measurement within ten minutes. No standing check covered
still edits then. Measure size, sharpness and drift after every edit, as `detail_scan.py` now does for clips against
their key frames (`case/13-automated-eval.md`).

**Lesson.** An "edit" endpoint may redraw the whole frame. After every edit, compare size, sharpness and unchanged
regions with the original, and restore them before going on.

### OWN-259 · B03–B05: "Superman" arms {#own-259}

**Raised** [O170] 16 Dec 19:32 · **Shots** B03, B04, B05 · **Status** fixed (v19)

**The owner's words**

> “B03 - B05 手臂姿势像个superman - Can be more natural / relaxed / chill here, 需要跟梦境里李白的心境对应好。” [O170]

<!-- media: id=own-259-p69 kind=owner-picture file=p69_a3c8b1b1e69b.webp caption="The owner's screenshot of B03 +3.18 s (v17, frame 4756 of 16667): Li Bai flying flat out like Superman over the moonlit lake" -->
*Media:* [the owner's picture p69](../../media/owner/p69_a3c8b1b1e69b.webp) — The owner's screenshot of B03 +3.18 s (v17, frame 4756 of 16667): Li Bai flying flat out like Superman over the moonlit lake <!-- media-links -->

**What was wrong.** The pose prompt asked for flight: flat out, arms pressed back, legs trailing. The v16 fix for
[OWN-208] had matched all three shots to B04's near-horizontal glide. B05's text insisted "leaning far forward … he
holds that same flying pose" after its earlier takes swung upright. The models drew a horizontal superhero body, which
did not fit a dreaming man's calm (the owner: 需要跟梦境里李白的心境对应好, "it must match Li Bai's state of mind in the
dream"). The round 6 cut still had the pose.

**What was tried.** Round 7:
1. New key frames from the "dream" reference sheet (GPT Image 2.6): a relaxed, nearly upright drift (御风, riding the
   wind), arms loose, sleeves floating. Face match on the stills: B03 0.34, B04 0.53, B05 0.35.
2. B03 and B04 animated on Omni (clip medians 0.46 and 0.51); B05 on Seedance 2.5, where Omni had failed it three
   times in clip rounds 1–3.
3. B05's frame came out facing the camera, serene and upright. It was kept, and its clip text was changed to match: he
   drifts toward the camera.
4. Mended; B05 restored (face 0.31, unchanged by the restore).
5. Cost: three key frames, two Omni clips and one Seedance clip; the exact charge is unclear (round 7 spent about $68
   in all; the journal's `attempts.json` in film v19 would settle it).

**The fix.** "B03 and B04 now show a calm, upright drift over the water instead of the Superman pose" (20:55 check);
B05 drifts toward the camera. No further note from the owner.

**Before and after**

<!-- media: id=own-259-b03 kind=clip shot=B03 before="film v17" after="film v19" caption="B03: flat-out Superman flight (v17) against a calm, upright drift (v19)" -->
*Media:* [clip](../../media/gen/own-259-b03.mp4) · [still](../../media/gen/own-259-b03.jpg) — B03: flat-out Superman flight (v17) against a calm, upright drift (v19) <!-- media-links -->
<!-- media: id=own-259-b05 kind=clip shot=B05 before="film v17" after="film v19" caption="B05: the held flying pose (v17) against an upright drift toward the camera (v19)" -->
*Media:* [clip](../../media/gen/own-259-b05.mp4) · [still](../../media/gen/own-259-b05.jpg) — B05: the held flying pose (v17) against an upright drift toward the camera (v19) <!-- media-links -->

**Caught by** the owner only. The bible and the acting notes asked for this pose, so every reviewer saw a take that
matched its prompt; audit 1's reviewer r3 counted four uses of the "rapture pose", but as repetition. Body language is
the director's call; reviewer briefs should ask "does the body language fit the mood in the bible?"
(`case/13-automated-eval.md`).

**Lesson.** Tie body language to the character's state of mind. "Flying" defaults to a superhero pose; ask for a drift.

### OWN-260 · B10: the arm is awkward {#own-260}

**Raised** [O171] 16 Dec 19:33 · **Shots** B10 · **Status** fixed (v19)

**The owner's words**

> “半壁见海日的这个左手手臂是不是有点awkward呢？” [O171]

<!-- media: id=own-260-p70 kind=owner-picture file=p70_84cd3fe1183b.webp caption="The owner's screenshot of B10 +2.81 s (v17, shot frame 67): Li Bai on a cliff ledge at sunrise, one arm braced stiffly back against the rock" -->
*Media:* [the owner's picture p70](../../media/owner/p70_84cd3fe1183b.webp) — The owner's screenshot of B10 +2.81 s (v17, shot frame 67): Li Bai on a cliff ledge at sunrise, one arm braced stiffly back against the rock <!-- media-links -->

**What was wrong.** In 半壁见海日 ("halfway up the cliff I see the sun rise from the sea") Li Bai faces right, and the
arm on the left of the screen (his right arm) was stretched straight back to the cliff at shoulder height (p70). Round
6 had already fixed B10's face (reviewer g4's "different man") but not the arm. The clogs in the same frame still had
two teeth ([OWN-277]).

**What was tried.** Round 7: a new key frame with his hand resting lightly on the rock at his side, the sheet's face,
and clogs with the heel tooth only. The clip text changed from "one hand on the rock" to "arms relaxed at his sides".
Omni clip, face match 0.62, mended.

**The fix.** A relaxed arm (v19). Checked by eye (`r7_fix/ov/B10.jpg`, `r7_fix/restore/feet_check.jpg`); no further
note.

**Before and after**

<!-- media: id=own-260 kind=stills shot=B10 before="film v17 +2.81s" after="film v19 +2.81s" caption="B10: the arm braced straight back against the cliff (v17) against a hand resting on the rock at his side (v19)" -->
*Media:* [Before · film v17 · B10 +2.8 s](../../media/gen/own-260-before.jpg) · [After · film v19 · B10 +2.8 s](../../media/gen/own-260-after.jpg) — B10: the arm braced straight back against the cliff (v17) against a hand resting on the rock at his side (v19) <!-- media-links -->

**Caught by** the owner only. The round 7 audit's reviewer g4 flagged B10 for its face but not for the arm. Put
anatomy and pose in every reviewer's checklist (`case/13-automated-eval.md`).

**Lesson.** Check limbs at rest in every key frame; a braced or stretched arm reads as awkward.

### OWN-263 · C07 floats on the background; C08's motion and rain aren't real {#own-263}

**Raised** [O175] 16 Dec 19:37 · **Shots** C07, C08 · **Status** fixed (v19)

**The owner's words**

> “C07-C08 realism得加强，C07人有点飘在背景上，C08 motion得更加realistic一些，然后雨水得更真实一些。” [O175]

<!-- media: id=own-263-p73 kind=owner-picture file=p73_57cb17dbbcc0.webp caption="The owner's screenshot of C07 +2.19 s (v17, frame 8716): Li Bai shades his eyes in heavy rain on a rock, lit evenly, as if pasted onto the storm" -->
*Media:* [the owner's picture p73](../../media/owner/p73_57cb17dbbcc0.webp) — The owner's screenshot of C07 +2.19 s (v17, frame 8716): Li Bai shades his eyes in heavy rain on a rock, lit evenly, as if pasted onto the storm <!-- media-links -->
<!-- media: id=own-263-p74 kind=owner-picture file=p74_2a3eb15929a5.webp caption="The owner's screenshot of C08 +1.49 s (v17, frame 8915): a wet Li Bai beside a landslide; the rain looks fake" -->
*Media:* [the owner's picture p74](../../media/owner/p74_2a3eb15929a5.webp) — The owner's screenshot of C08 +1.49 s (v17, frame 8915): a wet Li Bai beside a landslide; the rain looks fake <!-- media-links -->

**What was wrong.** The edit adds no rain or shake to these clips (the `fx` list feeds only the local 2.5D route), so
the rain, the light on him and the motion all come from the generated clip.
- C07: he is lit soft and even while the storm is dark, with no rain landing on him and no splash at his feet, so he
  reads as pasted on. Reviewer g5 also saw a lightning bolt run to his head (frames 8821–8857).
- C08: a glossy, plastic-looking robe, soaked here but dry in C09 and C10; the landslide's motion and the rain did not
  read at real scale.

**What was tried.** Round 7, new key frames and clips for both:
1. C07: one light for man and storm (dark, rim-lit by the sky), a soaked dull robe, rain bouncing off his shoulders
   and splashing at his feet, rain between him and the camera, his feet on the ledge, and no bolt near him. Omni clip.
   The thunder was re-synced to the new take's flashes (5.25 s and 7.55 s).
2. C08: the same real rain and dull robe; slabs falling over about 4 s at the pace of their real size, with dust.
   Seedance 2.5 from a first and a last frame, then restored (face match 0.42 / 0.49 / 0.47 after the restore).

**The fix.** The figure lit by the storm's own light, with the weather on him, and a collapse at real scale (v19).
Checked by eye (`r7_fix/ov/C07.jpg`, `C08.jpg`); no further note.

**Before and after**

<!-- media: id=own-263-c07 kind=clip shot=C07 before="film v17" after="film v19" caption="C07: an evenly lit figure pasted on the storm (v17) against one light for man and storm, rain landing on him (v19)" -->
*Media:* [clip](../../media/gen/own-263-c07.mp4) · [still](../../media/gen/own-263-c07.jpg) — C07: an evenly lit figure pasted on the storm (v17) against one light for man and storm, rain landing on him (v19) <!-- media-links -->
<!-- media: id=own-263-c08 kind=clip shot=C08 before="film v17" after="film v19" caption="C08: plastic robe and unreal rain (v17) against a soaked robe, real rain and a slab fall at real scale (v19)" -->
*Media:* [clip](../../media/gen/own-263-c08.mp4) · [still](../../media/gen/own-263-c08.jpg) — C08: plastic robe and unreal rain (v17) against a soaked robe, real rain and a slab fall at real scale (v19) <!-- media-links -->

**Caught by** the owner only. Reviewer g5 flagged only the bolt in C07 and the plastic robe in C08. "Floating on the
background" and fake rain are realism judgments that no check scores. Add the question "is the subject pasted on the
background?" to every brief; a contrast-mismatch measure between figure and background does not exist yet
(`case/13-automated-eval.md`).

**Lesson.** Light the figure with the scene's own light and put the weather on him; a mismatch in light reads as a
composite.

### OWN-265 · A sudden glitch in C10 {#own-265}

**Raised** [O178] 16 Dec 19:40 · **Shots** C10 (and the C09 → C10 cut) · **Status** fixed (v19)

**The owner's words**

> “C10这里突然有个glitch” [O178]

<!-- media: id=own-265-p77 kind=owner-picture file=p77_656788292b02.webp caption="The owner's screenshot of C10 +1.14 s (v17, frame 9435): the figure stands before the dragon-carved gates, a thin seam of light between them" -->
*Media:* [the owner's picture p77](../../media/owner/p77_656788292b02.webp) — The owner's screenshot of C10 +1.14 s (v17, frame 9435): the figure stands before the dragon-carved gates, a thin seam of light between them <!-- media-links -->

**What was wrong.** The owner was watching the round 5 cut (v17); the round 6 cut was not yet in the bucket because the
storage token had expired. The record does not pin the glitch down further than the owner's frame, where Li Bai stands
before the gates much larger than the tiny figure of C09 just before ([OWN-264]). The gap analysis ties this note to
C10's "slow transparency", one of the four faults `qc.py` missed when calibrated on the delivered clips; whether the
v17 take had that same fault is unclear. Earlier C10 takes had failed because "the doors stop being the same doors"
(clip rounds 1 and 3). Round 6 had already replaced C10 (the doors burst, he shields his eyes).

**What was tried.** Round 7, together with the C09 reshoot:
1. A new C10 still in C09's new composition (wave 1, then C10b in wave 3); a new Seedance clip that opens wide on the
   dim seam, with the doors bursting at 2.17 s; restored.
2. 21:07: the new C09 → C10 cut jumped back to a wider, dimmer frame. Fixed by entering C10 at the doors' flare
   (`clip_in` 48).
3. The mend (which puts back the frame the provider drops each second, making the clip 25/24 longer) moved the flare
   from frame 52 to 55, so `clip_in` became 51, four frames before the flare. The stone boom comes 0.21 s after the
   cut. Timing edits like these don't force a new paid clip: the `ask` seconds are not part of the request
   fingerprint.

**The fix.** A clean cut from C09 at 394.25 s into the doors' burst. `r7_fix/cutcheck/c10_yavg.txt`: the brightening
starts at 394.417 s and rises for about a second; the boom lands at 394.458 s. Preview `round7_C09-C10_doors.mp4` sent;
no further note.

**Before and after**

<!-- media: id=own-265 kind=clip shot=C10 before="film v17" after="film v19" caption="The C09 to C10 cut and C10's opening: the sudden change (v17) against a cut straight into the doors' flare (v19)" -->
*Media:* [clip](../../media/gen/own-265.mp4) · [still](../../media/gen/own-265.jpg) — The C09 to C10 cut and C10's opening: the sudden change (v17) against a cut straight into the doors' flare (v19) <!-- media-links -->

**Caught by** the owner, on an older cut. Claude's own check of the new cut caught the jump back at 21:07, and the
brightness trace confirmed the fix. Save the newest cut before asking the owner to review, and label every finding with
the cut it refers to (`case/13-automated-eval.md`).

**Lesson.** Make sure the owner reviews the newest cut. Enter a shot on its strongest moment, and re-check cut points
after any step that changes a clip's timing.

### OWN-266 · "Kamehameha" motion in C10 {#own-266}

**Raised** [O179] 16 Dec 19:40 · **Shots** C10 · **Status** fixed (v18; again in v19)

**The owner's words**

> “这motion是啥，龟派气功吗？！” [O179]

<!-- media: id=own-266-p78 kind=owner-picture file=p78_25e19e3acf43.webp caption="The owner's screenshot of C10 +4.67 s (v17, frame 9520): Li Bai crouched, feet wide, arms thrust forward as the gates burst with light" -->
*Media:* [the owner's picture p78](../../media/owner/p78_25e19e3acf43.webp) — The owner's screenshot of C10 +4.67 s (v17, frame 9520): Li Bai crouched, feet wide, arms thrust forward as the gates burst with light <!-- media-links -->

**What was wrong.** A burst pose: a wide stance with both arms thrust forward as the gates fly open, like the
龟派气功 (kamehameha, the energy blast of the Dragon Ball cartoons). Nothing in the prompt gave him a natural human
reaction to a blinding light, so the "power" moment drifted into an anime pose.

**What was tried.**
1. Round 6 (v18) had already restaged C10: he shields his eyes as the doors burst (Seedance 2.5 with a first and a last
   frame, camera still). The owner was watching v17.
2. Round 7's new C10 ([OWN-265]) keeps the same reaction.

**The fix.** He shields his eyes against the light (v18, kept in v19). No further note.

**Before and after**

<!-- media: id=own-266 kind=stills shot=C10 before="film v17 +4.67s" after="film v19 +4.67s" caption="C10: the kamehameha stance (v17) against Li Bai shielding his eyes from the light (v19)" -->
*Media:* [Before · film v17 · C10 +4.7 s](../../media/gen/own-266-before.jpg) · [After · film v19 · C10 +4.7 s](../../media/gen/own-266-after.jpg) — C10: the kamehameha stance (v17) against Li Bai shielding his eyes from the light (v19) <!-- media-links -->

**Caught by** the owner only. No check in the record flagged the stance; it is a semantic and taste fault. Reviewer
briefs should ask "does the motion look like a cartoon move?" (`case/13-automated-eval.md`).

**Lesson.** Specify a natural human reaction (shielding the eyes, stepping back) for every "power" moment; otherwise
the model reaches for anime.

### OWN-268 · The immortals look like wooden figures and don't move {#own-268}

**Raised** [O181] 16 Dec 19:43 · **Shots** D08 · **Status** fixed (v19)

**The owner's words**

> “仙之人兮列如麻 - 这神仙们看着像木头人，而且一动不动的，怪瘆人” [O181]

<!-- media: id=own-268-p80 kind=owner-picture file=p80_1bda26b26d5b.webp caption="The owner's screenshot of D08 +6.76 s (v17, shot frame 162): endless ranks of immortals on cloud terraces and a golden stair, static and wooden" -->
*Media:* [the owner's picture p80](../../media/owner/p80_1bda26b26d5b.webp) — The owner's screenshot of D08 +6.76 s (v17, shot frame 162): endless ranks of immortals on cloud terraces and a golden stair, static and wooden <!-- media-links -->

**What was wrong.** 仙之人兮列如麻 ("the immortals stand in rows, as thick as hemp"): the figures stood still and only
the camera moved. Earlier, audit 1 had flagged D08 as a loop, and the clip rounds rejected two takes for a cross-fade
near the end (round 1 at about 10.4–11.3 s; round 3 at 10.21–11.2 s). Nobody had asked the crowd to do anything.

**What was tried.** Round 7:
1. D08 keeps its key frame (regenerated in v15 from the original prompt, in the original fairyland look).
2. A new Seedance 2.5 clip: the near crowd walks on toward the stair, heads and robes moving, with fewer and more
   distinct people in front. Restored.
3. The whole-frame motion measure said the new take moved less (2.12 against 5.51), because the old take's camera pull
   inflated it. So the near crowd was checked frame by frame on a full-resolution crop instead: they walk, with
   movement every third of a second.

**The fix.** A crowd with an action of its own, walking toward the stair (v19). No further note.

**Before and after**

<!-- media: id=own-268 kind=clip shot=D08 before="film v17" after="film v19" caption="D08: frozen ranks under a camera move (v17) against the near crowd walking on toward the stair (v19)" -->
*Media:* [clip](../../media/gen/own-268.mp4) · [still](../../media/gen/own-268.jpg) — D08: frozen ranks under a camera move (v17) against the near crowd walking on toward the stair (v19) <!-- media-links -->

**Caught by** the owner only. Stillness of background figures has no metric, and whole-frame motion is fooled by camera
movement. What would catch it: motion measured per region, on the figures themselves (`case/13-automated-eval.md`).

**Lesson.** Give every crowd an action. Measure motion on the figures, not the whole frame, because a camera move
inflates the number.

### OWN-282 · P04: Li Bai too contrasty, like a Photoshop paste {#own-282}

**Raised** [O195] (second screenshot), 16 Dec 20:12 · **Shots** P04 · **Status** fixed (v19)

**The owner's words**

The second half of the message; the first half, on P02, is [OWN-281]:

> “…第二个截图这李白跟背景的对比度有点太强烈，人像Photoshop到背景上去的。” [O195]

<!-- media: id=own-282-p95 kind=owner-picture file=p95_8ca145c2a88c.webp caption="The owner's screenshot of P04 +0.74 s (v18, frame 665): a servant holds out a tray of gold and silk; Li Bai in a futou at right, lit hard from the front against a softly lit gallery" -->
*Media:* [the owner's picture p95](../../media/owner/p95_8ca145c2a88c.webp) — The owner's screenshot of P04 +0.74 s (v18, frame 665): a servant holds out a tray of gold and silk; Li Bai in a futou at right, lit hard from the front against a softly lit gallery <!-- media-links -->

**What was wrong.** Li Bai was lit flat and bright from the front, with crisp edges, while the palace gallery behind
him sits in soft overcast daylight. Two lights in one frame make the figure read as pasted in.

**What was tried.** Round 7: the key frame retouched to the gallery's own soft daylight (the same shade under the eaves
as the man with the tray, softer contrast, natural depth of field), then re-animated with the same motion on Omni.
Face match on the still 0.70 → 0.66; clip 0.65.

**The fix.** One light for Li Bai and the gallery (v19). 20:55 check: "Li Bai lit softly in the gallery"; no further
note.

**Before and after**

<!-- media: id=own-282 kind=stills shot=P04 before="film v18 +0.74s" after="film v19 +0.74s" caption="P04: Li Bai lit hard against a soft gallery (v18) against the gallery's own soft daylight on him (v19)" -->
*Media:* [Before · film v18 · P04 +0.7 s](../../media/gen/own-282-before.jpg) · [After · film v19 · P04 +0.7 s](../../media/gen/own-282-after.jpg) — P04: Li Bai lit hard against a soft gallery (v18) against the gallery's own soft daylight on him (v19) <!-- media-links -->

**Caught by** the owner only. "Subject pasted on the background" was not in any checklist, although the owner had
flagged a figure floating on its background two notes earlier ([OWN-263]). Ask that question in every brief
(`case/13-automated-eval.md`).

**Lesson.** Ask for the scene's own light on the character. Flat, bright front light on a figure in a softly lit scene
makes him read as pasted on (the records give that as P04's cause: `notes/decisions.md`, owner_notes_r7 #22).
