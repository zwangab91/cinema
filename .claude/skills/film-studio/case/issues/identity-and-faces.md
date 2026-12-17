# Identity and faces

An identity issue is any shot where the viewer cannot trust who they are looking at. The lead's face, age or build
changes from one shot to the next, or inside one shot as he turns. Another man ends up wearing the lead's face. A crowd
repeats one face, or an extra does not look like a person of the time and place. In Tianmu these were the largest group
of the owner's notes on the film: O119 points 2, 9, 13, 15, 18 and 21, the E05 note in O120, and C01, D01, E01, F03 and
the friend in round 7. The common causes were these:

- **No reference picture on most Li Bai shots.** In the delivered film only P03, P08, B01, B12, D03, D09, E02 and F05
  (and a few others) carried the reference portrait; the rest said only "a poet in white robes".
- **The reference text itself was wrong.** It described "a lean 45-year-old … with high cheekbones and bright, lively
  eyes", so the model drew a younger, surer man.
- **The video model takes only the start frame.** Gemini Omni 1.2 Flash animates the key frame and the text, so a face
  that turns, or is small, is reinvented.
- **The reference went to the wrong man.** The lead text "The man in this scene is the same man as in the reference
  image" gave Li Bai's face to whoever faced the camera when Li Bai was seen from behind.
- **Retakes and edits for other reasons drifted the face** (a new look, a calmer beard, a restore), and the face scan
  was not a gate: `idscan.py` skipped faces narrower than 70 px and its low scores were noted, not enforced.

Prevention is taught in `case/05-characters-and-identity.md`: one canonical picture agreed with the owner, one reference
sheet per look, a per-shot `ref_lead`, and staging that hides a face that cannot be held. The checks (`idstill.py`,
`idscan.py`, the lookalike rule, escalation to an eye review) and every identity bar are in `case/13-automated-eval.md`,
"Bars". Scores below are against the sheets unless marked "against the film's mean face" (the mean of the nine best
shots, used only by the round 5 grid and the round 6 stills; good shots score 0.84–0.90 there and 0.71–0.89 against the
sheets). Times are UTC. "film vN" is a saved cut (v13/v14 the first GPT Image 2.6 film, v17 round 5, v18 round 6, v19
round 7); "kf vN" is a 14 Dec key-frame set.

**Contents:** [OWN-016](#own-016) D04 deities · [OWN-202](#own-202) P03 → P04 · [OWN-207](#own-207) too young and sure
· [OWN-209](#own-209) B06 turn · [OWN-213](#own-213) C04 · [OWN-215](#own-215) C08 · [OWN-218](#own-218) D01 ·
[OWN-221](#own-221) E02 · [OWN-223](#own-223) E05 · [OWN-237](#own-237) P07 lookalike · [OWN-238](#own-238) fairyland
emotion · [OWN-261](#own-261) C01 · [OWN-267](#own-267) D01 laugh · [OWN-270](#own-270) E01 · [OWN-272](#own-272) F03
· [OWN-275](#own-275) P07 friend

Terms used below: 幞头 (futou, the soft black cap Tang men wore in public); 发髻 (the topknot); 仙境 (the fairyland,
chapter D).

### OWN-016 · D04: one face on every deity, then distorted faces {#own-016}

**Raised** [O039] 14 Dec 07:46 and [O042] 08:20 · **Shots** D04 (GPT key frame) · **Status** fixed (kf v6); later edit
in round 6

**The owner's words**

> “For GPT D04, the retake version has identical human face which is absurd and is a bit too plain and not as aesthetic as the previous version.” [O039]
>
> “D04 (human faces look somewhat distorted)” [O042]

**What was wrong.** D04 shows the lords of the clouds riding the wind. The heaven tone-down in kf v2 ([OWN-015]) made
the frame plain, and GPT Image 2.6 drew the same face on every deity: the prompt named a group but gave no one an age,
sex or look, and in kf v2 "D04's cloud deities all came out as men". The owner had liked the first take, which the retake
threw away.

**What was tried.**
1. kf v3 (07:48): an extra line asking for distinct ages and faces, with the glow and the translucent rainbow silk back
   but no glitter or palace; $0.12 together with D01. It gave a young woman with flowers, a white-bearded elder,
   middle-aged men and another woman, but the owner then read the faces as distorted [O042].

**The fix.** kf v6 (08:33): "Four or five deities played by real Chinese actors of different ages … each with a
distinct, natural, well-proportioned face", rainbow silk kept; part of the 21-frame holistic round ($1.436). Not raised
again; the film's D04 is this frame. Two days
later the round 5 re-audit (reviewer g6) found that the bearded man behind the lead woman lost his beard mid-shot, and he
also read as Li Bai. In round 6 that one man was edited (GPT Image 2.6 edit of the same frame) into a clean-shaven man
under a gold crown, and the clip was remade (film v18).

**Before and after**

<!-- media: id=own-016 kind=stills shot=D04 before="kf v2" after="kf v3" caption="D04: one face on every deity (kf v2) → distinct ages and faces (kf v3)" -->
*Media:* [Before · key frames v2 · D04](../../media/gen/own-016-before.jpg) · [After · key frames v3 · D04](../../media/gen/own-016-after.jpg) — D04: one face on every deity (kf v2) → distinct ages and faces (kf v3) <!-- media-links -->
<!-- media: id=own-016-b kind=stills shot=D04 before="kf v5" after="kf v6" caption="D04: faces the owner read as distorted (kf v5, the v3 take) → real actors with natural faces (kf v6)" -->
*Media:* [Before · key frames v5 · D04](../../media/gen/own-016-b-before.jpg) · [After · key frames v6 · D04](../../media/gen/own-016-b-after.jpg) — D04: faces the owner read as distorted (kf v5, the v3 take) → real actors with natural faces (kf v6) <!-- media-links -->
<!-- media: id=own-016-c kind=stills shot=D04 before="film v17" after="film v18" caption="D04: the bearded man behind the lead woman, who read as Li Bai (round 5), edited clean-shaven under a gold crown (round 6)" -->
*Media:* [Before · film v17 · D04 +6.0 s](../../media/gen/own-016-c-before.jpg) · [After · film v18 · D04 +6.0 s](../../media/gen/own-016-c-after.jpg) — D04: the bearded man behind the lead woman, who read as Li Bai (round 5), edited clean-shaven under a gold crown (round 6) <!-- media-links -->

**Caught by** the owner, on the key-frame review page; no check looked at key frames on 14 Dec. The round 6 lookalike
was found first by the round 5 reviewer g6. Now: the key-frame reviewers' checklist (`KF_BRIEF.md`) and the proposed
lookalike check on every face other than the lead's, in `case/13-automated-eval.md`, "Bars".

**Lesson.** Give every person in a group an age, sex and look of their own. A retake must keep what the owner liked
about the take it replaces.

### OWN-202 · P03 → P04: a different person in the next shot {#own-202}

**Raised** [O119] point 2, 16 Dec 08:38 · **Shots** P03 → P04, and every Li Bai shot · **Status** fixed

**The owner's words**

> “2. Yet in the immediate next scene, it looks like a different person.” [O119]

<!-- media: id=own-202-p27 kind=owner-picture file=p27_0e37b80959d5.webp caption="The owner's screenshot: P03 +1.05 s (film v14, frame 457), a younger, grinning Li Bai" -->
*Media:* [the owner's picture p27](../../media/owner/p27_0e37b80959d5.webp) — The owner's screenshot: P03 +1.05 s (film v14, frame 457), a younger, grinning Li Bai <!-- media-links -->
<!-- media: id=own-202-p28 kind=owner-picture file=p28_76ec8e68fb52.webp caption="The owner's screenshot: P04 +2.81 s (frame 715), the man behind the eunuch has a different face" -->
*Media:* [the owner's picture p28](../../media/owner/p28_76ec8e68fb52.webp) — The owner's screenshot: P04 +2.81 s (frame 715), the man behind the eunuch has a different face <!-- media-links -->

**What was wrong.** In film v13/v14 most Li Bai shots had no reference picture: P02, P04, P05, P07, B03–B06, B10, C02,
C04, C07–C10, D01, D04, E04, E05, F01, F03, F04, F06 and F07 said only "a poet in white robes". The reference text
described "a lean 45-year-old … bright, lively eyes". Omni animates from the start frame only, so each key frame's face
became the shot's face. The face lineup of the first full-film audit (16 Dec 09:17) showed the drift plainly across
B12, C02, C04, C08, D01, E02 and F01. Which pair the owner meant is not certain (the screenshots are P03 and P04; the
phase notes say P02–P04).

**What was tried.**
1. 08:47 diagnosis, then a full retake: a new Li Bai reference sheet from the classic portrait ([OWN-207]) and a full
   identity and costume sentence in every Li Bai prompt. 60 key frames regenerated with GPT Image 2.6 (10:10–10:14,
   $4.11 with the sheet's two takes), each face judged against the sheet by key-frame reviewer subagents; then about
   $48 of Omni clips from 12:22.
2. Face checks with SFace: the round 5 identity grid (`fs/r6_checks/identity_grid.jpg`), round 6
   `identity_stills_r6.txt`, and round 7 `idscan.py` on every half second of the round 6 cut against the two sheets:
   P08 0.89 and P03 0.81 at best (SFace's own same-person line is 0.363; the floors are in 13, "Bars").
3. Round 7: P04's key frame re-lit, because flat, bright front light on him against the gallery's soft daylight made
   him look pasted in ([OWN-282]).

**The fix.** The reference sheet passed to every Li Bai still and clip, the identity sentence in every prompt, and a
per-shot `ref_lead` so other men stop getting his face ([OWN-237]). Round 5 found identity holding in P03 and P08; the
owner's later identity notes were all on other shots (C01, D01, E01, F03), each handled shot by shot below.

**Before and after**

<!-- media: id=own-202 kind=stills shot=P04 before="film v14 +2.81s" after="film v19 +2.81s" caption="P04: a different man behind the eunuch (v14) → the reference sheet's face, re-lit in the gallery's daylight (v19)" -->
*Media:* [Before · film v14 · P04 +2.8 s](../../media/gen/own-202-before.jpg) · [After · film v19 · P04 +2.8 s](../../media/gen/own-202-after.jpg) — P04: a different man behind the eunuch (v14) → the reference sheet's face, re-lit in the gallery's daylight (v19) <!-- media-links -->

**Caught by** the owner. The first full-film audit (O121) then confirmed it on its face lineup. Now `idstill.py` scores
every key frame and `idscan.py` every clip and cut against the sheets; the proposed floors are in
`case/13-automated-eval.md`, "Bars".

**Lesson.** Score identity per shot with a face-embedding check against the reference sheet. A prompt alone does not
hold a face.

### OWN-207 · Li Bai looks too young and too sure of himself {#own-207}

**Raised** [O119] point 7, 16 Dec 08:38 · **Shots** all Li Bai shots · **Status** fixed (v15 frames, v16 clips)

**The owner's words**

> “7. 另外李白写梦游天姥吟留别的时候43-44岁了。结合创作背景：李白于天宝元年（742年）受唐玄宗赏识令供奉翰林，怀抱济世抱负却因不肯趋附权贵遭谗言，仅一年多便被赐金放还，从政理想彻底破灭。不要把他画的这么踌躇满志好不好。李白的形象可不可以多参考一下这张经典画像，就照着这个形象变成真人吧。” [O119]

The owner's point: Li Bai was 43–44 when he wrote the poem, a year after being dismissed from court with a gift of gold
(赐金放还) and with his hopes of office broken, so he should not look 踌躇满志 (full of confident ambition); make the
classic portrait into a real man. The discussion went on in a side chat that the owner asked to have recorded
([O123], [OWN-234]).

<!-- media: id=own-207-note kind=owner-picture file=p32_15c565afe84d.webp caption="The owner's reference: the classic portrait of Li Bai (black futou, white round-collared robe, long drooping moustache, thin goatee)" -->
*Media:* [the owner's picture p32](../../media/owner/p32_15c565afe84d.webp) — The owner's reference: the classic portrait of Li Bai (black futou, white round-collared robe, long drooping moustache, thin goatee) <!-- media-links -->
<!-- media: id=own-207-p53 kind=owner-picture file=p53_f636664e274f.webp caption="The side chat on Li Bai's image: age 44–45, weary and inward, the portrait as the canonical look" -->
*Media:* [the owner's picture p53](../../media/owner/p53_f636664e274f.webp) — The side chat on Li Bai's image: age 44–45, weary and inward, the portrait as the canonical look <!-- media-links -->
<!-- media: id=own-207-p54 kind=owner-picture file=p54_806355b48a1a.png caption="The side chat, continued: the owner agrees to keep the compression and add a title card" -->
*Media:* [the owner's picture p54](../../media/owner/p54_806355b48a1a.png) — The side chat, continued: the owner agrees to keep the compression and add a title card <!-- media-links -->

**What was wrong.** The film's prompts asked for a young, confident man. The reference text read "a lean
45-year-old Chinese man of the Tang dynasty with high cheekbones and bright, lively eyes" (the v14 prompts of P03, B01,
B12 and others); F05 asked for a "proud defiant radiant face … laughing", and B12 had him laughing with his arms open.

**What was tried.**
1. Side chat, agreed with the owner (recorded first in `notes/decisions.md`): about 44; 失意而不失傲骨 (disappointed but
   still proud), weary and inward with a little self-mockery; the one big emotion is B12, in the dream; F05
   (使我不得开心颜) calm, in voice-over, no arms spread, no laughter; the look is the portrait made real.
2. REF_libai, a turnaround sheet made from the portrait with GPT Image 2.6 (a studio feature added for it: a reference
   sheet from a picture, `LIBAI_PICTURE` and `REF_PROMPT`, commit `6f47abe`). **Take 1 came out gaunt and older**,
   because the word "lean" was still in the description; it was dropped.
3. Take 2 keeps the portrait's full, rounded face and became the reference. "Lean" was purged from the shot texts, and
   the prompt writers' brief banned "bright lively eyes, proud defiant radiant face, laughing, grinning, beaming,
   triumphant, ecstatic".

**The fix.** REF_libai (take 2): a realistic actor of about 44; a black soft futou with two tails; an off-white
round-collared robe; black belt and boots; a long drooping moustache; a thin goatee to mid-chest with a few grey
strands; fine lines at the eyes; grey at the temples. A second sheet for the dream, REF_libai_dream, is an edit of the
first, so the face is identical ([OWN-201]). Both are in `store://experiments/tianmu_full_gpt-image-2.6@15/stills/`
(`REF_libai.png`, `REF_libai_dream.png`; `reference_sheets.jpg`). The sheets and key frames cost part of the v15 fal
spend ($10.58, 158 requests). The owner on the updated key frames: “Otherwise, they look really good.” [O130]. The
portrait itself became `cast/libai.png`, which no save included until film v19 ([OWN-254]). Tianmu decision: the dream
is allowed a freer Li Bai ([OWN-238]).

**Before and after**

<!-- media: id=own-207 kind=stills shot=P03 before="film v14 +1.05s" after="film v19 +1.05s" caption="P03: a young, grinning man with a topknot and gold pin (v14) → the portrait made real: about 44, futou, weary (v19)" -->
*Media:* [Before · film v14 · P03 +1.1 s](../../media/gen/own-207-before.jpg) · [After · film v19 · P03 +1.1 s](../../media/gen/own-207-after.jpg) — P03: a young, grinning man with a topknot and gold pin (v14) → the portrait made real: about 44, futou, weary (v19) <!-- media-links -->

**Caught by** the owner only. Age, mood and the canonical look are brief decisions no check can make. They are now
settled with the owner before any frame is made (`case/05-characters-and-identity.md`), and the banned words are checked by
the prompt writers and key-frame reviewers.

**Lesson.** Fix the lead's age, mood and look from one canonical picture, agreed with the owner, before any frame. Then
remove every word from the shot texts that contradicts it.

### OWN-209 · B06: his face changes when he turns {#own-209}

**Raised** [O119] point 9, 16 Dec 08:38 · **Shots** B06 · **Status** fixed (v16)

**The owner's words**

> “9. 谢公宿处今尚在 李白转过身来脸换了一个人的脸，又有identity的问题。” [O119]

(谢公宿处今尚在: "Lord Xie's lodging still stands"; when Li Bai turns round, his face becomes another man's.)

<!-- media: id=own-209-p36 kind=owner-picture file=p36_cf785e84cbb9.webp caption="The owner's screenshot: B06 +7.01 s (film v14, frame 5544), Li Bai turns to the camera with a different, chubby face" -->
*Media:* [the owner's picture p36](../../media/owner/p36_cf785e84cbb9.webp) — The owner's screenshot: B06 +7.01 s (film v14, frame 5544), Li Bai turns to the camera with a different, chubby face <!-- media-links -->

**What was wrong.** B06 had no reference picture, and it was staged with a turn to the camera. The key frame showed his
back, so the face that appeared during the turn was invented by the video model. The same clip also hid a cut at
10.67 s ([OWN-210]).

**What was tried.** The plan offered two ways: establish the face from the sheet, or never turn. The second was chosen.

**The fix.** The new B06 is seen from behind: he "stays facing the lodge with his back to the camera and never turns
his head". The kept frame got a hair-only topknot edit (`B06_fix`), and the clip was made on Omni (verdict use, no
problem noted). Round 7 re-animated it from the same key frame without the eave drip ([OWN-279]).

**Before and after**

<!-- media: id=own-209 kind=stills shot=B06 before="film v14 +7.01s" after="film v19 +7.01s" caption="B06: the turn that gives him another man's face (v14) → seen from behind, never turning (v19)" -->
*Media:* [Before · film v14 · B06 +7.0 s](../../media/gen/own-209-before.jpg) · [After · film v19 · B06 +7.0 s](../../media/gen/own-209-after.jpg) — B06: the turn that gives him another man's face (v14) → seen from behind, never turning (v19) <!-- media-links -->
<!-- media: id=own-209-clip kind=clip shot=B06 before="film v14" after="film v19" caption="B06 in motion: the face swap happens during the turn (v14); the new shot holds his back to the camera (v19)" -->
*Media:* [clip](../../media/gen/own-209-clip.mp4) · [still](../../media/gen/own-209-clip.jpg) — B06 in motion: the face swap happens during the turn (v14); the new shot holds his back to the camera (v19) <!-- media-links -->

**Caught by** the owner. A back view cannot be scored by the face scan, so the fix removes the risk rather than
measuring it (`case/05-characters-and-identity.md`).

**Lesson.** If the face cannot be held through a turn, stage the shot so that the character does not turn.

### OWN-213 · C04: a different man again {#own-213}

**Raised** [O119] point 13, 16 Dec 08:38 · **Shots** C04 · **Status** fixed (v18; restored v19)

**The owner's words**

> “13. C04人又变了” [O119]

<!-- media: id=own-213-p38 kind=owner-picture file=p38_810202cee4a3.webp caption="The owner's screenshot: C04 +5.93 s (film v14, frame 8014), a frightened Li Bai with a different face and a patterned crossed collar" -->
*Media:* [the owner's picture p38](../../media/owner/p38_810202cee4a3.webp) — The owner's screenshot: C04 +5.93 s (film v14, frame 8014), a frightened Li Bai with a different face and a patterned crossed collar <!-- media-links -->

**What was wrong.** C04 (Li Bai by a pine in the storm) had no reference picture. Once it did, a second problem kept
undoing the face: every clip take blew his goatee and the strands at his temples into ribbons.

**What was tried.**
1. v15: the key frame redrawn with the dream sheet ("face back to the sheet").
2. Omni clips, rounds 1–3: a beard strand stretches into a smoke-like ribbon 2–3 times the beard's length (round 1, at
   0.83–1.25 s), and again in rounds 2 and 3; then Seedance 2.5, where the beard still lost its shape (round 4, take
   r8).
3. Round 4: the key still was edited instead (GPT Image 2.6 edit: the beard hangs straight down in still air,
   everything else kept), and the clip shelters him by the trunk while the branches above toss. Take r9 was used, with
   `clip_in` 1 to skip a one-frame start step; it was C04 in film v16–v17.
4. Round 5 re-audit: C04's face did not match C08's (a major). Round 6: a new key frame (0.73 against the film's mean
   face, where good shots score 0.84–0.90; 0.63 against the sheet) and a Seedance clip. The first Seedance take lost the goatee, so the shot
   got an end frame as well and went to Seedance with both frames; the end frame C04b was redone once because he
   looked into the lens.
5. Round 7: restored with Topaz Starlight for softness ([OWN-280]).

**The fix.** The round 6 key frame (still air by the trunk) and the Seedance 2.5 first–last clip (journal attempt
`6a983e622b63…`, accepted 16 Dec 18:23), restored in round 7; it is C04 in film v18–v20, with no `clip_in`. Round 7
`idscan.py` on the round 6 cut gave C04 0.58; after the restore its three face checks (`idstill.py` on frames 40, 120 and 200 of the clip; 0.56 / 0.57 / 0.57
before) were 0.55 / 0.56 / 0.65, above
the same-person line of 0.363 but below the floor in 13, "Bars", and passed by eye. The owner's later C04 note ([O194]) was about softness only.

**Before and after**

<!-- media: id=own-213 kind=stills shot=C04 before="film v14 +5.93s" after="film v19 +5.93s" caption="C04: another man in the storm (v14) → the sheet's face, beard hanging still (v19, restored)" -->
*Media:* [Before · film v14 · C04 +5.9 s](../../media/gen/own-213-before.jpg) · [After · film v19 · C04 +5.9 s](../../media/gen/own-213-after.jpg) — C04: another man in the storm (v14) → the sheet's face, beard hanging still (v19, restored) <!-- media-links -->

**Caught by** the owner; the first audit's face lineup named C04 as a drift too. Now `idscan.py` on every clip, and a
face re-check after any restore (`case/13-automated-eval.md`).

**Lesson.** When the video model keeps exaggerating hair, edit the key still to calm it rather than re-rolling the
clip, and re-check the face after every retake and restore.

### OWN-215 · C08: a different, older man {#own-215}

**Raised** [O119] point 15, 16 Dec 08:38 · **Shots** C08 · **Status** fixed by measure (v19)

**The owner's words**

> “15. C08又换了个人。李白咋突然变老了。” [O119]

<!-- media: id=own-215-p40 kind=owner-picture file=p40_08699ac744bb.webp caption="The owner's screenshot: C08 +3.66 s (film v14, frame 8895), an older-looking Li Bai, muddy robe, mouth open, a landslide" -->
*Media:* [the owner's picture p40](../../media/owner/p40_08699ac744bb.webp) — The owner's screenshot: C08 +3.66 s (film v14, frame 8895), an older-looking Li Bai, muddy robe, mouth open, a landslide <!-- media-links -->

**What was wrong.** No reference picture; he came out older and heavier. Later retakes for other reasons kept moving the
face and the headwear.

**What was tried.**
1. v15: redrawn with the dream sheet and a new pose, a crooked forearm shielding his brow while the cliff splits. Three
   takes had drawn a flat-hand salute, so that wording was dropped.
2. Omni clips changed his headwear in rounds 1, 2 and 3, so the shot went to Seedance 2.5 (verdict use; "the collapse
   is slow").
3. Round 5 identity grid: C08 departs from his face (0.72 against the film's mean face; good shots 0.84–0.90).
4. Round 6: a new key frame (0.58) and a Seedance clip; the first take melted the rocks, so it was redone with a first
   and last frame.
5. Round 7: a new frame and clip for the owner's realism note ([O175], OWN-263 in `motion-and-physics.md`: one light,
   real rain, a collapse at real scale), then restored.

**The fix.** The round 7 frame and clip. Face checks after the restore were 0.42 / 0.49 / 0.47, all above the
same-person line of 0.363 but below the proposed floor (13, "Bars"), so the status is "fixed by measure". The owner's later C08
note was about realism, not his face.

**Before and after**

<!-- media: id=own-215 kind=stills shot=C08 before="film v14 +3.66s" after="film v19 +3.66s" caption="C08: an older, heavier man (v14) → the sheet's face under real rain (v19)" -->
*Media:* [Before · film v14 · C08 +3.7 s](../../media/gen/own-215-before.jpg) · [After · film v19 · C08 +3.7 s](../../media/gen/own-215-after.jpg) — C08: an older, heavier man (v14) → the sheet's face under real rain (v19) <!-- media-links -->

**Caught by** the owner; the first audit's face lineup and the round 5 grid flagged C08 too. Now `idscan.py` after every
retake (`case/13-automated-eval.md`).

**Lesson.** Re-check identity after every retake. A retake for motion or weather can lose the face.

### OWN-218 · D01: a different man again {#own-218}

**Raised** [O119] point 18, 16 Dec 08:38 · **Shots** D01 · **Status** fixed (v19)

**The owner's words**

> “18. D01这又换了个人。。。” [O119]
>
> Later, on the round 5 cut: “D01李白大笑这个挺好的，就是开着不太像李白，又有identity issue” [O180] ([OWN-267])
>
> On the round 6 retake: “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.” [O187] ([OWN-273])

<!-- media: id=own-218-p42 kind=owner-picture file=p42_13e3ede623e9.webp caption="The owner's screenshot: D01 +2.34 s (film v14), Li Bai in profile on a cliff above the clouds, topknot with a pin; title 四·仙境" -->
*Media:* [the owner's picture p42](../../media/owner/p42_13e3ede623e9.webp) — The owner's screenshot: D01 +2.34 s (film v14), Li Bai in profile on a cliff above the clouds, topknot with a pin; title 四·仙境 <!-- media-links -->

**What was wrong.** The original fairyland had no reference picture. Each later fix of the face also had to keep a look
the owner loved, and two of them did not.

**What was tried.**
1. v15 round 1–2: D01 redrawn "real but wondrous"; it came out over-saturated and was dropped ([OWN-240]).
2. v15 pick: the original v14 frame edited with GPT Image 2.6 and the dream sheet, so only Li Bai changes, then resized
   back to 1344×756 with a light sharpen (SFace 0.54; [OWN-243]).
3. Round 5 re-audit: the reviewers flagged D01's face (lean, upturned moustache; grid 0.69 against the film's mean
   face); reviewer g6 gave a face match of 0.50. On that take SFace gave the key frame 0.59 and the clip 0.27–0.57,
   lowest while he throws his head back.
4. Round 6: a new key frame (0.76 against the film's mean face; 0.74 against the sheet) and an Omni clip. The face
   improved but the whole look changed (the round 6 re-audit's g6 now read him as about 50 to 55); the owner rejected
   it [O187].
5. Round 7: round 5's take with only the face corrected ([OWN-267]).

**The fix.** Round 5's frame, look and motion (its prompts pinned in `production.json`), with a face-only retouch that
carries the dream sheet: idstill 0.61 → 0.68, the new Omni clip 0.55. Checked by eye; no further note.

**Before and after**

<!-- media: id=own-218 kind=stills shot=D01 before="film v14 +2.34s" after="film v19 +2.34s" caption="D01: a different man on the cliff (v14) → the sheet's face in round 5's look (v19)" -->
*Media:* [Before · film v14 · D01 +2.3 s](../../media/gen/own-218-before.jpg) · [After · film v19 · D01 +2.3 s](../../media/gen/own-218-after.jpg) — D01: a different man on the cliff (v14) → the sheet's face in round 5's look (v19) <!-- media-links -->

**Caught by** the owner. `idscan.py` later measured D01 low (0.59, low 0.46) but the take stayed in the cut; the
proposed floor makes a low score a stop until a reviewer passes the shot (`case/13-automated-eval.md`, "Bars").

**Lesson.** Fix only the face, on the approved take, with the reference sheet in the edit (see [OWN-267] and
[OWN-273]).

### OWN-221 · E02: suddenly older, a different man {#own-221}

**Raised** [O119] point 21, 16 Dec 08:38 · **Shots** E02 · **Status** fixed (v18)

**The owner's words**

> “21. E02李白突然又变老了 感觉换了个人” [O119]

<!-- media: id=own-221-p44 kind=owner-picture file=p44_da5115df8a07.webp caption="The owner's screenshot: E02 +9.78 s (film v14, frame 12284), Li Bai sitting up in bed with an older face" -->
*Media:* [the owner's picture p44](../../media/owner/p44_da5115df8a07.webp) — The owner's screenshot: E02 +9.78 s (film v14, frame 12284), Li Bai sitting up in bed with an older face <!-- media-links -->

**What was wrong.** No reference picture. The first audit (reviewer r7) also found that E02, E03 and E04 showed three
different sets for the same waking room.

**What was tried.**
1. v15: regenerated with the dream sheet in B01's room: hair loosened from sleep, robe unbelted, the futou and belt on
   the table, the same burnt-down candle as in E03.
2. Round 5 identity grid: E02 still departed (a shorter goatee, a leaner face).

**The fix.** Round 6: a new key frame seen from behind and the side (0.33 against the film's mean face, where earlier
takes scored about 0.17), an Omni clip, mended for the provider's dropped frame. Round 7 `idscan.py` on the round 6 cut:
E02 0.58, above SFace's 0.363 line but below the floor in 13, "Bars". Not raised again.

**Before and after**

<!-- media: id=own-221 kind=stills shot=E02 before="film v14 +9.78s" after="film v19 +9.78s" caption="E02: an older stranger waking (v14) → Li Bai from behind and the side, hair loosened, futou on the table (v19)" -->
*Media:* [Before · film v14 · E02 +9.8 s](../../media/gen/own-221-before.jpg) · [After · film v19 · E02 +9.8 s](../../media/gen/own-221-after.jpg) — E02: an older stranger waking (v14) → Li Bai from behind and the side, hair loosened, futou on the table (v19) <!-- media-links -->

**Caught by** the owner; the first audit's face lineup named E02 too. Now `idscan.py` (`case/13-automated-eval.md`).

**Lesson.** Same as [OWN-202]. Where the face keeps failing, a view from behind and the side holds identity better than
a frontal close-up.

### OWN-223 · E05: a different person again {#own-223}

**Raised** [O120] bullet 2, 16 Dec 08:47 · **Shots** E05 · **Status** fixed (v16)

**The owner's words**

> “世间行乐亦如此这里李白又换了个人。” [O120]

(世间行乐亦如此: "the pleasures of this world are just the same".)

<!-- media: id=own-223-p46 kind=owner-picture file=p46_03abb9171599.webp caption="The owner's screenshot: E05 +4.01 s (film v14, frame 12914), Li Bai in a futou by the reeds at dawn, with a different face" -->
*Media:* [the owner's picture p46](../../media/owner/p46_03abb9171599.webp) — The owner's screenshot: E05 +4.01 s (film v14, frame 12914), Li Bai in a futou by the reeds at dawn, with a different face <!-- media-links -->

**What was wrong.** No reference picture. The first audit (reviewer r7) also found a modern radio mast on the hill
from frame 13022 to the end of the shot, and a futou that morphs.

**What was tried.** Nothing else; the first new take worked.

**The fix.** E05 now shows him walking away from the camera, his back to us, in the futou (the real-world sheet as
reference), as one continuous take; Omni clip, verdict use. Mended for dropped frames in round 7. Not raised again.

**Before and after**

<!-- media: id=own-223 kind=stills shot=E05 before="film v14 +4.01s" after="film v19 +4.01s" caption="E05: a stranger's face by the reeds (v14) → Li Bai walking away in his futou (v19)" -->
*Media:* [Before · film v14 · E05 +4.0 s](../../media/gen/own-223-before.jpg) · [After · film v19 · E05 +4.0 s](../../media/gen/own-223-after.jpg) — E05: a stranger's face by the reeds (v14) → Li Bai walking away in his futou (v19) <!-- media-links -->

**Caught by** the owner; the audit confirmed it and found the radio mast, which the owner had not flagged.

**Lesson.** Turning the character away is a valid identity fix for a passing shot.

### OWN-237 · P07: the toasting friend has Li Bai's face {#own-237}

**Raised** [O127], 16 Dec 10:30 · **Shots** P07 (retake key frame, round 1) · **Status** fixed (v15)

**The owner's words**

> “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127]

(Is the man toasting the friend? He has Li Bai's face.)

<!-- media: id=own-237-p57 kind=owner-picture file=p57_a97e82502e88.webp caption="The owner's screenshot: the new P07 key frame, the friend in a dark robe toasting with Li Bai's face" -->
*Media:* [the owner's picture p57](../../media/owner/p57_a97e82502e88.webp) — The owner's screenshot: the new P07 key frame, the friend in a dark robe toasting with Li Bai's face <!-- media-links -->

**What was wrong.** The studio puts a lead sentence before every reference picture: "The man in this scene is the same
man as in the reference image". The new P07 is staged over the shoulder of the speaking friend, with Li Bai seen from
behind, so the model gave the reference face to the man facing the camera. The key-frame reviewers missed it: they were
asked whether Li Bai looks like Li Bai, not whether anyone else does. A face scan would also score this frame *high*.

**What was tried.**
1. A per-shot `ref_lead` in the studio, so a shot says which figure the reference picture is for (pushed 10:59, 350
   tests; most likely commit `d7cc9f7`).
2. The friend written as clearly different: thin, long-faced, about fifty, a short, square-cut black-and-grey beard;
   the friend in dark blue in F01 matches him.
3. Reviewer r2a (10:49) then found that the man in crimson behind them looked like Li Bai; `P07_fix` made him young and
   clean-shaven (11:52).
4. The same fault elsewhere: reviewer r2c found two near-doubles of Li Bai in D08 (the sentence "every other man …
   looks nothing like him" was ignored), and they went when Li Bai was taken out of the shot: the D08
   used is the original crowd prompt, word for word, with no reference picture (12:21). Naming who may be there instead
   (beardless young men or white-bearded elders, gauze caps, no black futou but his) was r2c's proposal, never tried;
   and the D04 immortal in round 6 ([OWN-016]).

**The fix.** The per-shot `ref_lead`, a positively described friend, and the retouch of the man behind. The lookalike
rule went into `KF_BRIEF.md` and the bible. The friend's new face later read as foreign ([O189], [OWN-275]).

**Before and after**

No picture: the lookalike existed only in a round 1 key frame of the retake (the owner's p57) and was fixed before any
clip was made, so no saved cut shows it. The fixed friend is in film v17 P07; [OWN-275] shows v17 → v19.

**Caught by** the owner only; the key-frame reviewers missed it. Now the lookalike rule in the reviewers' brief, and the
proposed SFace lookalike check on every face other than the lead's (`case/13-automated-eval.md`, "Bars").

**Lesson.** When the lead faces away, tell the model which figure the reference picture is for, and check that no
other face matches the sheet. Describe the other men by who they are, not only "not like him".

### OWN-238 · The fairyland's emotion is too restrained {#own-238}

**Raised** [O128], 16 Dec 10:32 · **Shots** D01, D03, D08, D09 · **Status** fixed (v16)

**The owner's words**

> “现在这版的仙境那一个章节的人物感情太收敛了，放开一点好吧 - 这是“五花马，千金裘，呼儿将出换美酒，与尔同消万古愁”的李白” [O128]

(The fairyland chapter's emotion is too restrained; this is the Li Bai of 将进酒, "Bring in the Wine": "my dappled
horse, my thousand-gold furs: call the boy to trade them for fine wine, and with you drown the sorrows of ten thousand
ages".)

**What was wrong.** The new character brief (about 44, weary and inward; [OWN-207]) had been applied to the dream as
well as to waking life, so the retake's fairyland frames and clip texts were subdued.

**What was tried.** Nothing else.

**The fix.** D01, D03, D08 and D09 got laughter, striding and a drained toast. Claude kept the arms-wide pose out: it
belongs to B12, and the owner had objected to it being repeated in F05 ([O120], OWN-227). The final clip texts (v16),
as `CHANGES.md` records them: "he laughs freely in D01, D03 and D09". The owner on the result: “D01李白大笑这个挺好的”
[O180] (the laugh is good; the face was not, [OWN-267]). Tianmu decision: weary in reality, free in the dream, and the
one big open-armed gesture only in B12.

**Before and after**

No picture: the restrained version existed only as retake key frames and clip texts (v15) and never reached a cut. The
laugh as fixed is in film v17 D01 at +6.17 s, the owner's own screenshot p79 under [OWN-267].

**Caught by** the owner only. How much feeling a scene carries is a taste call for the director
(`case/13-automated-eval.md`, "when to bring in a human").

**Lesson.** A character's brief can differ by sequence (reality and dream). Write it per sequence, not once for the
whole film.

### OWN-261 · C01 doesn't look like Li Bai {#own-261}

**Raised** [O172] and [O173], 16 Dec 19:33 · **Shots** C01 · **Status** fixed (v19)

**The owner's words**

> “C0” [O172] (sent early, cut off)
>
> “C01看着不像李白” [O173]

<!-- media: id=own-261-p71 kind=owner-picture file=p71_0e3ca9c5da63.webp caption="The owner's screenshot: C01 +2.87 s (film v17, frame 7244), Li Bai small on a mountain path with a younger face and a short beard" -->
*Media:* [the owner's picture p71](../../media/owner/p71_0e3ca9c5da63.webp) — The owner's screenshot: C01 +2.87 s (film v17, frame 7244), Li Bai small on a mountain path with a younger face and a short beard <!-- media-links -->

**What was wrong.** A younger face with a short beard. The face is small in the frame, and `idscan.py` skips faces
narrower than 70 px, so no check scored it. He also wore two-tooth clogs after B08 had pulled one ([OWN-277]).

**What was tried.**
1. Key-frame retouch of the face only, with `fix_sheet` "dream" (the dream sheet handed to the retouch), plus the
   clogs: idstill 0.37 → 0.55.
2. Clip take 1 (Omni): median face match 0.34, 16 of 22 sampled frames under the 0.363 line; the beard thinned to a
   short tuft. Rejected.

**The fix.** Clip take 2, with a clip note about keeping the long drooping moustache and thin goatee: median 0.58, 3 of
24 frames under the line; about $0.85. Used; no further note. The clogs are right on the key frame but too small to read
in the clip.

**Before and after**

<!-- media: id=own-261 kind=stills shot=C01 before="film v17 +2.87s" after="film v19 +2.87s" caption="C01: a younger man with a short beard (v17) → the sheet's face and long thin goatee (v19, take 2)" -->
*Media:* [Before · film v17 · C01 +2.9 s](../../media/gen/own-261-before.jpg) · [After · film v19 · C01 +2.9 s](../../media/gen/own-261-after.jpg) — C01: a younger man with a short beard (v17) → the sheet's face and long thin goatee (v19, take 2) <!-- media-links -->

**Caught by** the owner only: the face scan skipped the small face. Now a shot with no measurable face goes to an eye
review against the sheet (`case/13-automated-eval.md`).

**Lesson.** Score face match per take and retake below the line. Name the beard in the clip text too: the video model
thins it.

### OWN-267 · D01: the laugh is good, but it isn't Li Bai {#own-267}

**Raised** [O180], 16 Dec 19:41 · **Shots** D01 · **Status** fixed (v19)

**The owner's words**

> “D01李白大笑这个挺好的，就是开着不太像李白，又有identity issue” [O180]
>
> Eight minutes later, on the round 6 retake: “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.” [O187] ([OWN-273])

<!-- media: id=own-267-p79 kind=owner-picture file=p79_1a04f772c40c.webp caption="The owner's screenshot: D01 +6.17 s (film v17), Li Bai laughing with his head thrown back; the face isn't his" -->
*Media:* [the owner's picture p79](../../media/owner/p79_1a04f772c40c.webp) — The owner's screenshot: D01 +6.17 s (film v17), Li Bai laughing with his head thrown back; the face isn't his <!-- media-links -->

**What was wrong.** The note was on the round 5 take (film v17). SFace gave its key frame 0.59 and its clip 0.27–0.57,
lowest while he throws his head back laughing; reviewer g6 had found a lean, long face (face match 0.50). Round 7
`idscan.py` on the round 6 cut: D01 0.59, low 0.46.

**What was tried.**
1. Round 6 (already made when the note came): a new key frame (0.76 against the film's mean face) and an Omni clip. The
   face was closer, but the whole look changed, and the owner rejected it [O187] ([OWN-273]).

**The fix.** Round 7: round 5's prompts pinned in `production.json` (image attempt `f9822af5ad59…`, video attempt
`8c1dcb683898…`), so its frame, look and motion stay; a face-only retouch with `fix_sheet` "dream", which hands the
reference sheet to the edit (commit `fff03d5`): idstill 0.61 → 0.68. A new Omni clip (face match 0.55), mended.
Checked by eye; no further note.

**Before and after**

<!-- media: id=own-267 kind=stills shot=D01 before="film v17 +6.17s" after="film v19 +6.17s" caption="D01: the laugh with the wrong face (round 5) → the same laugh and look with the sheet's face (round 7)" -->
*Media:* [Before · film v17 · D01 +6.2 s](../../media/gen/own-267-before.jpg) · [After · film v19 · D01 +6.2 s](../../media/gen/own-267-after.jpg) — D01: the laugh with the wrong face (round 5) → the same laugh and look with the sheet's face (round 7) <!-- media-links -->

**Caught by** the owner. `idscan.py` measured D01 low, but low scores were notes, not a stop; the proposed floor makes
them a stop (`case/13-automated-eval.md`, "Bars").

**Lesson.** A face correction must carry the reference sheet and touch only the face; an edit without the sheet drifts
the face.

### OWN-270 · E01 could look more like Li Bai {#own-270}

**Raised** [O183], 16 Dec 19:45 · **Shots** E01 · **Status** fixed (v19, by eye)

**The owner's words**

> “这看着可以更像李白一点，现在有点不像” [O183]

<!-- media: id=own-270-p82 kind=owner-picture file=p82_581e32a6ee97.webp caption="The owner's screenshot: E01 +4.49 s (film v17, frame 12047), a shocked Li Bai in the mist with a gaunt, long face" -->
*Media:* [the owner's picture p82](../../media/owner/p82_581e32a6ee97.webp) — The owner's screenshot: E01 +4.49 s (film v17, frame 12047), a shocked Li Bai in the mist with a gaunt, long face <!-- media-links -->

**What was wrong.** A gaunt, long face in the alarmed close-up as he wakes. `idscan.py` on the round 6 cut gave E01 0.47,
the lowest of any shot showing his face (only shots of other people scored lower), and the round 7 film reviewer
flagged the same frames (11905–12077). Both were recorded; neither stopped the shot.

**What was tried.**
1. A new E01 key frame (idstill 0.85). It brought feathered capes and a deep blue sky into the fairyland, and the owner
   objected: “Why are you modifying the 仙境scene? Existing one is very good.” [O199] (OWN-285 in
   `process-and-communication.md`). It was dropped (kept in `stills/old` and the journal).

**The fix.** E01's key frame is now D09's own last frame (frame 143 of `clips/D09.mp4`, imported as
`stills/imported/D09_f143.png`), so D09's full face carries into the waking, with a plain cut and no replay
([OWN-269]). The clip text asks him to keep his face's full, rounded shape; Omni clip. Checked by eye; the session's
clip scan gave E01 a median of 0.54 with no sampled frame under the 0.363 line. Running `idscan.py` on film v19's E01
would confirm it on the cut.

**Before and after**

<!-- media: id=own-270 kind=stills shot=E01 before="film v17 +4.49s" after="film v19 +4.49s" caption="E01: a gaunt stranger waking (v17) → D09's face carried into the waking (v19)" -->
*Media:* [Before · film v17 · E01 +4.5 s](../../media/gen/own-270-before.jpg) · [After · film v19 · E01 +4.5 s](../../media/gen/own-270-after.jpg) — E01: a gaunt stranger waking (v17) → D09's face carried into the waking (v19) <!-- media-links -->

**Caught by** the owner, and also by `idscan.py` and the round 7 film reviewer, whose findings were not enforced. Now
the proposed identity floor stops the shot (`case/13-automated-eval.md`, "Bars").

**Lesson.** Starting a clip from a frame with a good face carries that face through the clip. A low identity score must
stop a shot, not just be logged.

### OWN-272 · F03 doesn't look like Li Bai {#own-272}

**Raised** [O185], 16 Dec 19:47 · **Shots** F03 · **Status** fixed (v19)

**The owner's words**

> “这个scene有点不像李白” [O185]

<!-- media: id=own-272-p84 kind=owner-picture file=p84_f26c3a6179b2.webp caption="The owner's screenshot: F03 +3.34 s (film v17), a young rider on a small white deer; subtitle 须行即骑访名山" -->
*Media:* [the owner's picture p84](../../media/owner/p84_f26c3a6179b2.webp) — The owner's screenshot: F03 +3.34 s (film v17), a young rider on a small white deer; subtitle 须行即骑访名山 <!-- media-links -->

**What was wrong.** A young, lean face with a short beard, seen from behind-left. The deer was too small for a grown
rider (his feet near its knees), and reviewer g8 noted the futou touching the top of the frame. The face was too small
or turned for `idscan.py`.

**What was tried.** Nothing before the fix below.

**The fix.** A face retouch with `fix_sheet` True (the real-world sheet; he wears the futou on the road), and a stag big
enough to ride: shoulder at a man's chest, his feet well above its knees; futou and sword. idstill: no face found
before → 0.64; Omni clip 0.49. Checked by eye; the face is seen only in profile.

**Before and after**

<!-- media: id=own-272 kind=stills shot=F03 before="film v17 +3.34s" after="film v19 +3.34s" caption="F03: a young rider on a small deer (v17) → Li Bai's face on a stag big enough to ride (v19)" -->
*Media:* [Before · film v17 · F03 +3.3 s](../../media/gen/own-272-before.jpg) · [After · film v19 · F03 +3.3 s](../../media/gen/own-272-after.jpg) — F03: a young rider on a small deer (v17) → Li Bai's face on a stag big enough to ride (v19) <!-- media-links -->

**Caught by** the owner only: the scan skipped the face. Now an eye review against the sheet for every shot with no
measurable face (`case/13-automated-eval.md`).

**Lesson.** When no face can be measured, a person must judge it against the sheet. State animal-to-rider scale in the
prompt.

### OWN-275 · P07: the friend looks foreign {#own-275}

**Raised** [O189], 16 Dec 19:53 · **Shots** P07 (and F01, which takes P07 as its reference) · **Status** fixed (v19)

**The owner's words**

> “这个友人看着有点像外国人 有点出戏” [O189]

(The friend looks a bit foreign; it breaks the spell.)

<!-- media: id=own-275-p87 kind=owner-picture file=p87_91239a75bb1c.webp caption="The owner's screenshot: P07 +0.01 s (film v17, frame 1392), the friend in a dark robe and futou raises his cup; his face does not read as Chinese" -->
*Media:* [the owner's picture p87](../../media/owner/p87_91239a75bb1c.webp) — The owner's screenshot: P07 +0.01 s (film v17, frame 1392), the friend in a dark robe and futou raises his cup; his face does not read as Chinese <!-- media-links -->

**What was wrong.** Deep-set eyes and a high, narrow nose bridge. The lookalike fix ([OWN-237]) had described the friend
as "a thin, long-faced man … bushy greying eyebrows", with no line on his ethnicity or period look, and no check asked
whether everyone looks Tang Chinese.

**What was tried.** Nothing before the fix below.

**The fix.** P07's key frame retouched: a clearly Han Chinese scholar of about 50, with the same robe, futou, pose and
lighting. P07's lip sync was then redone from that frame (the Omni take r7b; OWN-258 in `speech-and-sound.md`), and
F01, which uses P07 as its reference for the friends, follows. Checked by eye; a preview of P06–P08 was sent; no
further note.

**Before and after**

<!-- media: id=own-275 kind=stills shot=P07 before="film v17 +0.01s" after="film v19 +0.01s" caption="P07: the friend reads as foreign (v17) → a Han Chinese scholar of about 50, same robe and pose (v19)" -->
*Media:* [Before · film v17 · P07 +0.0 s](../../media/gen/own-275-before.jpg) · [After · film v19 · P07 +0.0 s](../../media/gen/own-275-after.jpg) — P07: the friend reads as foreign (v17) → a Han Chinese scholar of about 50, same robe and pose (v19) <!-- media-links -->

**Caught by** the owner only. Proposed: "everyone looks Tang Chinese" in the reviewers' checklist
(`case/13-automated-eval.md`).

**Lesson.** Specify ethnicity and regional features for every speaking extra, not just the lead.
