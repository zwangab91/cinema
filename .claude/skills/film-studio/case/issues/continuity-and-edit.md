# Continuity and edit

These are breaks between what one shot sets up and what the next one shows, or between the picture and the words: a
cap on, then off; one pavilion that becomes two; a gate that grows stone lions; a man who changes size; a prop whose
state resets; a join that glitches or plays part of the shot before again; a line that names a dragon the picture
leaves out. In Tianmu they had four common causes. Each key frame was drawn alone from its own prompt, with no
reference to the shot before it (C10, B03–B05, P06/P07). A clip was animated from another shot's key frame (E01 from
D09's), so the replay was baked into the clip and no trim in the edit could remove it. Generated clips hid cuts inside
what should have been one take (B06, F01). And fixes were checked against their own prompt, never against the cut, the
poem's line or the version the owner had approved (C03, C09, E01). Prevention is taught in
`case/08-continuity-and-coherence.md` (costume, props, sets, scale, screen direction, picture against text) and
`case/11-edit-and-finishing.md` (joins, `clip_in`, cards); the checks are in `case/13-automated-eval.md`. Times are UTC.
Versions: "GPT kf vN" are the 14 Dec key-frame rounds; film v14 is the first full GPT Image 2.6 + Omni film, which
the owner reviewed on 16 Dec; v17, v18 and v19 are the cuts of rounds 5, 6 and 7 (v19 is the final cut). The v16 cut
was never saved, so a fix made in v16 is first seen in v17.

**Contents:** [OWN-031](#own-031) stone lions in C10 · [OWN-208](#own-208) the 镜湖 shots; B05 a ghost ·
[OWN-210](#own-210) the B06 → B07 glitch · [OWN-219](#own-219) E01 replays D09 · [OWN-225](#own-225) F01 glitch and
scene change · [OWN-228](#own-228) F06 suddenly bigger · [OWN-234](#own-234) the side chat on image, age and timeline ·
[OWN-262](#own-262) where is the dragon · [OWN-264](#own-264) 洞天石扉 with Li Bai bigger · [OWN-269](#own-269) E01
opens on D09 again · [OWN-276](#own-276) one pavilion or two · [OWN-277](#own-277) one clog tooth after B08

### OWN-031 · Stone lions appear in C10 but not in C09b {#own-031}

**Raised** [O047] 14 Dec 08:49; [O049] 08:55 · **Shots** C09b → C10 (key frames) · **Status** fixed (GPT kf v12); the C09/C10 pair came back in the film

**The owner's words**

> “C09b and C10 should be consistent? One is no stone lion, but in C10 it suddenly appears?” [O047]

> “I still like the previous version better. Can you revert and just remove the stone lions?” [O049]

**What was wrong.** C09b is the second pose of C09, the storm-lit stone gate of the grotto (洞天石扉, "the stone door
of the grotto heaven"); C10 is the same gate swung open. C10 had been drawn as a separate picture from its own prompt,
so each image model reinvented the gate. GPT Image 2.6 added two stone lions on plinths. Nano Banana 3 (NB3) added a
carved door frame and turned the poet's robe dark. Nothing tied C10 to the frame before it.

**What was tried.**
1. GPT kf v11 and NB3 kf v3 (14 Dec 08:55): C10 made as an edit of C09b (patch value
   `{"prompt": C10_EDIT, "edit_of": "C09b"}`), asking for the same doors and cliff swung wide open, the same tiny man in
   white, and no statues, stone lions, pillars or door frames. GPT's first try turned the whole sky gold; the second
   was kept. NB3 was right first time. Cost: GPT $0.40 (together with the B11–B12b retakes), NB3 $0.05.
2. The owner preferred the original GPT C10 and asked for only the lions to go [O049].

**The fix.** GPT kf v12 (09:01). The original C10 came back from the cache, byte for byte and at no cost. A local
retouch (`C10_fix` in `retouch.json`, routed to GPT Image 2.6) then removed the two lions and their plinths, with
"everything else is exactly as it is" ($0.068). Bare wet rock with thin waterfalls now stands where the lions were;
doors, carvings, light, figure and framing are unchanged. NB3 kept its edit of C09b.

**Before and after**

<!-- media: id=own-031 kind=stills shot=C10 before="GPT kf v10" after="GPT kf v12" caption="C10 key frame: the stone lions (v10) removed by a local retouch of the same picture (v12)" -->
*Media:* [Before · key frames v10 · C10](../../media/gen/own-031-before.jpg) · [After · key frames v12 · C10](../../media/gen/own-031-after.jpg) — C10 key frame: the stone lions (v10) removed by a local retouch of the same picture (v12) <!-- media-links -->

**Caught by** the owner only; on 14 Dec no check compared consecutive key frames. The same gate pair failed again in
the film ([OWN-216], [OWN-264], [OWN-265]). Today the full-film audit has a continuity reviewer for every cut (see
`case/13-automated-eval.md`); in audit 1 on 16 Dec, reviewer r5 flagged "the C09→C10 gate change".

**Lesson.** Draw the next shot of the same place as an edit of, or with a reference to, the shot before it. Fix a small
flaw with a local retouch of the approved picture rather than a new picture.

### OWN-208 · The 镜湖 shots don't hang together; B05 looks like a ghost {#own-208}

**Raised** [O119] point 8, 16 Dec 08:38 · **Shots** B03–B05 · **Status** fixed (v16: hat and ghost look); the flight pose was superseded in round 7 ([OWN-259])

**The owner's words**

> “8. 一夜飞渡镜湖月这里scene之间不够coherent，李白飞来飞去的，一下戴帽子，一下不戴帽子。能不能拍的更写实一点。第三个送我至剡溪拍的像鬼一样。湖月照我影这个排得还挺好的。不过我不确定要不要戴着帽子。你自己想一下。要带的话前后两个scene都得带吧。总之要consitent / coherent。” [O119]

<!-- media: id=own-208-p33 kind=owner-picture file=p33_56d4992084a8.webp caption="The owner's screenshot of B03 +2.35 s (v14): flying, arms spread, seen from behind, a topknot with a ribbon, a giant moon over the lake" -->
*Media:* [the owner's picture p33](../../media/owner/p33_56d4992084a8.webp) — The owner's screenshot of B03 +2.35 s (v14): flying, arms spread, seen from behind, a topknot with a ribbon, a giant moon over the lake <!-- media-links -->
<!-- media: id=own-208-p34 kind=owner-picture file=p34_570ed2420091.webp caption="The owner's screenshot of B04 +0.01 s (v14): now in a futou, flying low over the water" -->
*Media:* [the owner's picture p34](../../media/owner/p34_570ed2420091.webp) — The owner's screenshot of B04 +0.01 s (v14): now in a futou, flying low over the water <!-- media-links -->
<!-- media: id=own-208-p35 kind=owner-picture file=p35_bcd4aa8986b7.webp caption="The owner's screenshot of B05 +0.00 s (v14): a ghostly white figure floating over a misty river" -->
*Media:* [the owner's picture p35](../../media/owner/p35_bcd4aa8986b7.webp) — The owner's screenshot of B05 +0.00 s (v14): a ghostly white figure floating over a misty river <!-- media-links -->

**What was wrong.** The three shots of the line 一夜飞渡镜湖月 (flying over Mirror Lake, 镜湖, in one night) were drawn
from separate prompts with no reference image, and Li Bai's hat was never specified. So B03 shows a bare topknot with a
ribbon, GPT added a 幞头 (futou, the soft black official's cap) in B04, and B05's prompt asked for "a small white-robed
figure drifting above the water", which came out as a ghost. Pose and lighting also differed from shot to shot. The
reviewers later found fake water and a different man in B04.

**What was tried.**
1. Hat: Claude first ruled "futou in every shot" (the bible), so no hairpin would show. After the owner's dress rule
   (“现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻” [O143]: futou in the real world, the bare
   topknot from falling asleep to waking), the dream shots got the topknot: hair-only edits of B03 and B05 (`B03_fix`,
   `B05_fix`), and B04 redrawn without its white scarf (v15).
2. Pose: one flight pose for all three, matched to B04's near-horizontal glide, the shot the owner had praised
   (湖月照我影), rim-lit by the moon ahead.
3. B05 made a real man in flight. On Gemini Omni 1.2 Flash it failed three takes: from about 1 s his body swings
   upright, then he stands and walks (ROUNDS.md, rounds 1–3). Round 3 moved it to Seedance 2.5; that take was used,
   with a note on gauzy, see-through hem panels.
4. The round 5 cut (v17) had one look and a solid man, but the shared pose read as "Superman" to the owner [O170], and
   round 7 replaced it ([OWN-259]).

**The fix.** One costume across the sequence (bare topknot and pin in all three dream shots; the futou only in the real
world) and a real man in B05 instead of a ghost: v16 key frames and clips, first seen in v17. The calm, upright drift
that replaced the pose is in v19.

**Before and after**

<!-- media: id=own-208-b03 kind=clip shot=B03 before="film v14" after="film v17" caption="B03: the v16 fix, one look for the sequence (the pose was changed again in v19, OWN-259)" -->
*Media:* [clip](../../media/gen/own-208-b03.mp4) · [still](../../media/gen/own-208-b03.jpg) — B03: the v16 fix, one look for the sequence (the pose was changed again in v19, OWN-259) <!-- media-links -->
<!-- media: id=own-208-b04 kind=stills shot=B04 before="film v14 +0.0s" after="film v17 +0.0s" caption="B04: the futou GPT added (v14) against the dream topknot shared by B03–B05 (v17)" -->
*Media:* [Before · film v14 · B04 +0.0 s](../../media/gen/own-208-b04-before.jpg) · [After · film v17 · B04 +0.0 s](../../media/gen/own-208-b04-after.jpg) — B04: the futou GPT added (v14) against the dream topknot shared by B03–B05 (v17) <!-- media-links -->
<!-- media: id=own-208-b05 kind=clip shot=B05 before="film v14" after="film v17" caption="B05: from a ghostly white shape to a real man drifting over the water (Seedance 2.5)" -->
*Media:* [clip](../../media/gen/own-208-b05.mp4) · [still](../../media/gen/own-208-b05.jpg) — B05: from a ghostly white shape to a real man drifting over the water (Seedance 2.5) <!-- media-links -->

**Caught by** the owner only: the delivered pipeline had no clip check at all. Audit 1, run after this note, confirmed
the headwear items with frames and found B04's fake water (reviewer r3). Headwear and costume are now audit check
dimensions, and the continuity reviewer looks at every cut (`case/13-automated-eval.md`). The pose is a taste call; see
[OWN-259].

**Lesson.** Decide the costume for a whole sequence before drawing any of it, write it in the bible, and give every
shot of the sequence the reference sheet. A shot the owner praised is the model for its neighbours.

### OWN-210 · A glitch at the B06 → B07 join {#own-210}

**Raised** [O119] point 10, 16 Dec 08:38 · **Shots** B06 → B07 · **Status** fixed (v16)

**The owner's words**

> “10. B06结尾和B07衔接的时候有glitch/突然的scene的abrupt change。” [O119]

**What was wrong.** ffmpeg scene detection (threshold 0.18) found a hard cut hidden inside B06's own clip at 10.67 s
(film frame 5620, about 234.2 s in v14), just before the edit's cut to B07 at about 235 s. The video model had put a
second camera set-up into what should have been one take, so the viewer saw two cuts in a second. The same scan found
hidden cuts in C01 (10.5 s) and F01 (10.0 s; [OWN-225]). Nothing in the delivered pipeline looked inside a clip.

**What was tried.**
1. 16 Dec morning: B06 joined the retake anyway (its face also changed when he turned, [OWN-209]); the new B06 keeps
   his back to the camera. Prompt writer g2 made B06's transition a plain cut.
2. Every clip prompt now ends "A single continuous take with no cuts, no dissolves and no transitions", and asks for
   1 s more than the edit needs.
3. A signal check, `studio/qc.py`, now scans every clip for cuts, dissolves and sudden changes.
4. Round 7 re-animated B06 once more, for the fake eave drip ([OWN-279]); still one take.

**The fix.** A new B06 clip made as one continuous take (v16 Omni clip, verdict use), gated by `qc.py`, and the
"single continuous take" sentence in every clip prompt.

**Before and after**

<!-- media: id=own-210 kind=clip shot=B06 before="film v14 +10.0s" after="film v19 +10.0s" caption="The last second of B06 into B07: in v14 a cut hidden at B06 +10.67 s, then the real cut; in v19 one take, then B07" -->
*Media:* [clip](../../media/gen/own-210.mp4) · [still](../../media/gen/own-210.jpg) — The last second of B06 into B07: in v14 a cut hidden at B06 +10.67 s, then the real cut; in v19 one take, then B07 <!-- media-links -->

**Caught by** the owner first. Now `studio/qc.py`'s `cut` rule (`CUT_MAD` 22, `CUT_HIST` 0.30), a hard stop inside
the used part of a clip. Calibrated on the delivered clips, it found 17 of the 22 timing faults the reviewers had
found, B06, C01 and F01 among them (`case/13-automated-eval.md`).

**Lesson.** Scan inside every generated clip for cuts and dissolves before it goes into the edit, and ask for one
continuous take in every clip prompt.

### OWN-219 · E01 replays a bit of D09 {#own-219}

**Raised** [O119] point 19, 16 Dec 08:38 · **Shots** D09 → E01 · **Status** fixed (v19)

**The owner's words**

> “19. D09和E01过度这里不自然，感觉又返回去播放了一小段D09。” [O119]

The same fault on the round 5 cut, three rounds later ([OWN-269]):

> “E01忽魂悸以魄动这里开头又播放了D09的一小段片段，影响continuity了” [O182]

And on the round 7 attempt, which drew E01 a new key frame:

> “Why are you modifying the 仙境scene? Existing one is very good.” [O199]

<!-- media: id=own-219-p43 kind=owner-picture file=p43_72284d9e4096.webp caption="The owner's screenshot of E01 +3.99 s (v14, frame 11953): a shattering-glass effect over a shocked Li Bai, the jade cup flying, petals and immortals; the app shows 62 shots, 11:31.1" -->
*Media:* [the owner's picture p43](../../media/owner/p43_72284d9e4096.webp) — The owner's screenshot of E01 +3.99 s (v14, frame 11953): a shattering-glass effect over a shocked Li Bai, the jade cup flying, petals and immortals; the app shows 62 shots, 11:31.1 <!-- media-links -->

**What was wrong.** E01 (忽魂悸以魄动, "suddenly my soul shudders", the waking) had no key frame of its own: its clip was
animated from D09's frame (D09b in the 14 Dec setup), so its first 2.5 s or so repeat D09's raised cup and the film
seems to jump back. Measured at 09:45: E01 opens on D09's **first** frame (correlation 0.87), not its last (0.50).

**What was tried.**
1. Plan (16 Dec morning): start E01 from D09's last frame and carry the action on.
2. v15: the owner asked to keep the original fairyland ([OWN-243]), and E01 again reused D09's frame, as in the
   original, now with mist (decisions.md). A separately drawn E01 had come out saturated gold and was dropped.
3. Round 5: the reviewers (g7 and the whole-film reviewer) made the replay a major finding.
4. Round 6 (v18): the edit starts E01's clip 30 frames in (`clip_in` 30) under a dissolve, and D09 ends at 6.0 s,
   before the cup leaves the frame.
5. The owner then found the replay on the round 5 cut [O182]. Checked against round 6: it still shows, even 30 frames
   in (`lipcmp/e01_r6_sheet.jpg`), and reviewer g7 found a four-eyed double image in the dissolve.
6. Round 7: a new E01 key frame (face match 0.85, `idstill.py` against the sheets), with feathered capes and a deep blue sky. The owner objected to any
   change to the fairyland [O199] ([OWN-285]), and the frame was dropped.

**The fix.** v19: E01's key frame is D09's own last frame as the cut leaves it (`clips/D09.mp4` frame 143, imported
as `stills/imported/D09_f143.png`), joined by a plain cut, so there is no replay and no double image. The clip text
keeps his full, rounded face through the waking. Omni clip, face match 0.54. Checked by eye; no further note.

**Before and after**

<!-- media: id=own-219 kind=clip shot=E01 before="film v14" after="film v19" caption="D09 into E01: v14 jumps back to D09's raised cup; v19 carries on from D09's last frame" -->
*Media:* [clip](../../media/gen/own-219.mp4) · [still](../../media/gen/own-219.jpg) — D09 into E01: v14 jumps back to D09's raised cup; v19 carries on from D09's last frame <!-- media-links -->

**Caught by** the owner first. `studio/qc.py`'s `replay` rule (the clip opens on an earlier picture of the shot
before: correlation above 0.8, and at least 0.2 better than its match with that shot's last frame), written after this
note, caught it on the clip, but the round 6 fix lived in
the edit and was never measured on the cut, so it came back ([OWN-269]). Run the replay rule on every cut, not only on
clips (`case/13-automated-eval.md`).

**Lesson.** Never animate a shot from another shot's key frame. Start a continuing shot on the previous clip's last
frame as used in the cut.

### OWN-225 · F01: a glitch and a stiff change of scene {#own-225}

**Raised** [O120] bullet 4, 16 Dec 08:47 · **Shots** F01 (and the E07 → F01 join) · **Status** fixed (v16); F01 was reshot in round 7 for realism ([OWN-271])

**The owner's words**

> “F01有glitch，场景转换生硬。” [O120]

<!-- media: id=own-225-p48 kind=owner-picture file=p48_869b0ba58449.webp caption="The owner's screenshot of F01 +10.03 s (v14, frame 13850): three friends in futou; Li Bai from behind with a bundle and a stick, by a lake" -->
*Media:* [the owner's picture p48](../../media/owner/p48_869b0ba58449.webp) — The owner's screenshot of F01 +10.03 s (v14, frame 13850): three friends in futou; Li Bai from behind with a bundle and a stick, by a lake <!-- media-links -->

**What was wrong.** A hard cut hidden inside F01's clip at 10.0 s (film frame 13838), the moment of the owner's
screenshot. E07's golden swoosh also carried into F01, so the change of scene felt stiff. The audit found a different
man in F01 too (face match 0.37, reviewer r8).

**What was tried.**
1. v15: a new key frame with Li Bai from the reference sheet, a sword in place of the wine gourd, and the friends drawn
   with P07 as their reference; F01 enters on a plain cut. E07 was redrawn without its palace and gold
   ([OWN-224]). v16: Omni clip, first seen in v17.
2. Round 6 (v18): an Omni retake failed (the crimson friend grows a beard, hands melt), so F01 went to Seedance 2.5
   with both a first and a last frame, camera still.
3. Round 7 (v19): the owner asked for a more realistic farewell (“留别这个场景 realism可以再加强一些，包括motion的自然程度”
   [O184], [OWN-271]); an unposed Seedance farewell, restored.

**The fix.** For this note: a new F01 made as one take with no hidden cut, entered on a plain cut (v16, seen in v17).
The final F01 is round 7's.

**Before and after**

<!-- media: id=own-225 kind=clip shot=F01 before="film v14 +10.0s" after="film v17 +10.0s" caption="F01 +10.0 s: the hidden cut in v14; one take in v17 (F01 was reshot again in round 7, see OWN-271)" -->
*Media:* [clip](../../media/gen/own-225.mp4) · [still](../../media/gen/own-225.jpg) — F01 +10.0 s: the hidden cut in v14; one take in v17 (F01 was reshot again in round 7, see OWN-271) <!-- media-links -->

**Caught by** the owner first. `studio/qc.py`'s `cut` rule now finds it: F01 is among its hits on the delivered clips
(`case/13-automated-eval.md`).

**Lesson.** Scan every clip for hidden cuts and trim or retake before the edit; a hidden cut next to a real one reads
as a glitch at the join.

### OWN-228 · F06: Li Bai suddenly bigger {#own-228}

**Raised** [O120] bullet 7, 16 Dec 08:47 · **Shots** F06 · **Status** fixed (v16)

**The owner's words**

> “F06李白突然就变大了” [O120]

<!-- media: id=own-228-p50 kind=owner-picture file=p50_2700759d3193.webp caption="The owner's screenshot of F06 +1.68 s (v14, frame 15066): Li Bai on a peak with a white deer; he reads large" -->
*Media:* [the owner's picture p50](../../media/owner/p50_2700759d3193.webp) — The owner's screenshot of F06 +1.68 s (v14, frame 15066): Li Bai on a peak with a white deer; he reads large <!-- media-links -->

**What was wrong.** The old prompt asked for "a tiny poet … camera pulls back with large amplitude". The clip instead
pushed in and then jump-cut to a wide (16 Dec diagnosis), so the man changed size from one moment to the next. The
audit also found a second sun in F06.

**What was tried.**
1. A new key frame: one continuous slow pull-back in which man and deer keep their size relative to each other;
   "exactly one sun"; the deer's shoulder at a man's chest, on his left, with the same build as in F03 and F07.
2. The sword had to sit on his left hip. GPT Image 2.6's edit failed to move it twice; Nano Banana 3 moved it with
   plainer, picture-side wording (11:47).
3. Omni clip, verdict use (14 s).

**The fix.** One slow pull-back with fixed relative sizes, a single sun and the sword on the left hip (v16).

**Before and after**

<!-- media: id=own-228 kind=clip shot=F06 before="film v14" after="film v19" caption="F06: a push-in and a jump to a wide (v14) against one slow pull-back with man and deer at fixed sizes (v19)" -->
*Media:* [clip](../../media/gen/own-228.mp4) · [still](../../media/gen/own-228.jpg) — F06: a push-in and a jump to a wide (v14) against one slow pull-back with man and deer at fixed sizes (v19) <!-- media-links -->

**Caught by** the owner only. No automatic check measures a figure's size through a camera move; `qc.py` looks for
cuts, and audit 1 (reviewer r8) caught F06's second sun but not the scale. Write the relative size into the shot's
`clip_checks`, so the eye reviewer looks for it (`case/13-automated-eval.md`).

**Lesson.** State relative sizes and one slow camera move in the prompt. When one edit model won't move an object, try
another model before redrawing the frame.

### OWN-234 · Record the side chat on Li Bai's image, age and timeline {#own-234}

**Raised** [O123] 16 Dec 09:38 · **Shots** P05 → P06, P06–P07, and Li Bai's brief · **Status** fixed (record v15; card v16; centred slate v18; one pavilion v19)

**The owner's words**

> “一个关于李白形象改动的discussion in the side chat, 你也记录下来哈” [O123]

The owner's reply in that side chat (screenshot p54) answers Claude's lines inline after each "-->":

> “可以保留这种戏剧性的压缩 --> 可以的。我倾向于加字幕卡，几乎零成本。 --> 赞同” [O123]

<!-- media: id=own-234-p53 kind=owner-picture file=p53_f636664e274f.webp caption="The side chat: the owner re-sends point 7 (Li Bai was 43–44, disappointed, use the classic portrait); Claude agrees and raises the timeline problem" -->
*Media:* [the owner's picture p53](../../media/owner/p53_f636664e274f.webp) — The side chat: the owner re-sends point 7 (Li Bai was 43–44, disappointed, use the classic portrait); Claude agrees and raises the timeline problem <!-- media-links -->
<!-- media: id=own-234-p54 kind=owner-picture file=p54_806355b48a1a.png caption="The side chat: the owner agrees to keep the compression and add a title card; Claude's plan for the card 两年后　东鲁 and one Donglu pavilion scene" -->
*Media:* [the owner's picture p54](../../media/owner/p54_806355b48a1a.png) — The side chat: the owner agrees to keep the compression and add a title card; Claude's plan for the card 两年后　东鲁 and one Donglu pavilion scene <!-- media-links -->

**What was wrong.** Two things. First, decisions made in a side chat existed only there; the next session would not
see them. Second, the story's timeline. The poem is a farewell (留别) to friends in Donglu (东鲁), written about two
years after Li Bai was sent away from Chang'an (745–746). The prologue compressed the two: P05 (Li Bai leaving the
palace gate) dissolved straight into the farewell banquet, and the dissolve left a ghost of the gate's studs (Claude's
reply, p54). P06 carried the caption 次年秋　东鲁 ("the following autumn, Donglu"; seen in the owner's screenshot p29,
sent for another point), but the pictures kept Chang'an's red buildings, spring willow catkins and court ladies among
the guests, and the audit had found that P06 and P07 did not agree on place or season (p54).

**What was tried.**
1. Recorded the same hour as the first section of `notes/decisions.md`, with the owner's words ("可以的" / "赞同"):
   Li Bai about 44, weary and inward but still proud; the classic portrait as his look; B12 keeps the one big emotion;
   使我不得开心颜 (F05) played as calm resolve in voice-over ([OWN-227]).
2. The card: Claude proposed "两年后　东鲁" rather than "天宝五载　东鲁", because scholars disagree whether the poem
   dates from 745 or 746 and "two years later" takes no side (p54). Black, about 3 s, in the opening card's style,
   made locally at no cost, with cue M1 carrying on (v16).
3. The P05 caption drops the repeated 赐金放还 ("a gift of gold, and leave to go home"); P06 keeps only the farewell.
4. Round 6 (v18) made the card a centred slate on 4.3 s of black, so M1's 81.8 s take still covers the cut.
5. P06 and P07 were to become one autumn-night pavilion outside town with seven male friends. They did not read as one
   until round 7, after the owner asked whether they were the same pavilion ([OWN-276]).

**The fix.** The decisions are in `notes/decisions.md` and the bible; the cut has the slate 两年后　东鲁 between P05
and P06, and from v19 P06–P08 are one pavilion.

**Before and after**

<!-- media: id=own-234 kind=clip shot=P06 before="film v14" after="film v19" caption="The P05 to P06 join: v14 dissolves from the palace gate into the banquet under 次年秋　东鲁; v19 goes to black, shows the slate 两年后　东鲁 for 4.3 s and fades into the Donglu pavilion" -->
*Media:* [clip](../../media/gen/own-234.mp4) · [still](../../media/gen/own-234.jpg) — The P05 to P06 join: v14 dissolves from the palace gate into the banquet under 次年秋　东鲁; v19 goes to black, shows the slate 两年后　东鲁 for 4.3 s and fades into the Donglu pavilion <!-- media-links -->

**Caught by** the owner, as a request to record. Nothing automatic checks that a side-channel decision reaches the
record. The timeline fault was raised by Claude in the side chat, and the place-and-season mismatch by the audit.

**Lesson.** Write any decision made outside the main thread into `decisions.md`, with the owner's words, within the
hour. When the poem's occasion moves in time or place, mark the move with a card rather than a dissolve.

### OWN-262 · Where is the dragon? {#own-262}

**Raised** [O174] 16 Dec 19:34 · **Shots** C03 · **Status** fixed (v19)

**The owner's words**

> “龙去哪了？” [O174]

<!-- media: id=own-262-p72 kind=owner-picture file=p72_2ff9695a3c75.webp caption="The owner's screenshot of C03 +3.40 s (v17, frame 7785): a black bear roars at a waterfall; no dragon; subtitle 熊咆龙吟殷岩泉" -->
*Media:* [the owner's picture p72](../../media/owner/p72_2ff9695a3c75.webp) — The owner's screenshot of C03 +3.40 s (v17, frame 7785): a black bear roars at a waterfall; no dragon; subtitle 熊咆龙吟殷岩泉 <!-- media-links -->

**What was wrong.** The line 熊咆龙吟殷岩泉 ("bears roar and dragons chant, and the rocks and springs shake") names a
dragon, but v17's C03 showed only the bear. The first C03 had asked for the dragon's coils with glowing eyes under
the pool. In clip rounds 1–3 every take grew a malformed creature out of the water (ROUNDS.md verdicts: "Something
rises out of the pool, which the prompt forbids", "The creature is back, and it is worse"). So round 4 kept the pool
empty and left the dragon to the sound (a dragon moan at 5.8 s). The picture stopped showing what the line says.

**What was tried.**
1. Clip rounds 1–3 (16 Dec): coils under the surface; three retakes, each with a creature breaking the surface.
2. Round 4: pool empty; dragon in sound only. Round 5 moved the bear's roar to 2.6 s, where its jaws open.
3. Round 7: the key frame retouched with the dragon in the pool (an eye, antlers, coils under the surface), plus an end
   frame (`pose2`) at 5.0 s with the head breaking the surface, roaring. Animated on Seedance 2.5 from first and last
   frame with a still camera, then restored (Topaz Starlight), as one of the 13 soft Seedance clips. The cut uses
   0–10 s.

**The fix.** A dragon in the picture again, controlled by fixing both ends of the clip. Unclear: the plan in
decisions.md was a hint only (dark coils and one glowing eye, turning slowly), while `notes/owner_notes_r7.md`
describes the result as "dragon's head rises from the pool and roars from about 6 s". Viewing v19 C03 from about +6 s
would settle it.

**Before and after**

<!-- media: id=own-262 kind=clip shot=C03 before="film v17" after="film v19" caption="C03: the bear alone (v17) against the dragon back in the pool from about +6 s (v19)" -->
*Media:* [clip](../../media/gen/own-262.mp4) · [still](../../media/gen/own-262.jpg) — C03: the bear alone (v17) against the dragon back in the pool from about +6 s (v19) <!-- media-links -->

**Caught by** the owner only. The reviewers checked each take against its prompt, and the round 4 prompt no longer
asked for a dragon; no checklist asked "does the picture show what the line says?". (Audit 1 did catch one such
contradiction, E04's clouds.) Put that question in every shot's checklist (`case/13-automated-eval.md`).

**Lesson.** Don't drop a subject the text names because the model struggles with it. Reduce it to a hint the model can
hold, and pin it with first and last frames.

### OWN-264 · Reshoot 洞天石扉 with Li Bai bigger, as before {#own-264}

**Raised** [O176] 16 Dec 19:39; [O177] 19:40 · **Shots** C09 (and C10, which shares its doors) · **Status** fixed (v19)

**The owner's words**

> “洞天石扉，轰然中开 - 这个得重新拍 C07人得大一些，原来这个比例就挺好” [O176]

> “说错了是C09” [O177]

<!-- media: id=own-264-p75 kind=owner-picture file=p75_6e128e807603.webp caption="The owner's screenshot of C09 +10.12 s (v17, frame 9362): a tiny figure before giant gates with a glowing seam" -->
*Media:* [the owner's picture p75](../../media/owner/p75_6e128e807603.webp) — The owner's screenshot of C09 +10.12 s (v17, frame 9362): a tiny figure before giant gates with a glowing seam <!-- media-links -->
<!-- media: id=own-264-p76 kind=owner-picture file=p76_ffd04691f1d1.png caption="The owner's screenshot of an earlier C09 key frame: the doors set back in the cliff's arch, the figure much larger" -->
*Media:* [the owner's picture p76](../../media/owner/p76_ffd04691f1d1.png) — The owner's screenshot of an earlier C09 key frame: the doors set back in the cliff's arch, the figure much larger <!-- media-links -->

**What was wrong.** A composition that had drifted from one the owner liked. In v17's take the doors fill the frame wall
to wall and Li Bai is tiny at the lower left. In the earlier version the doors sit back in the cliff's arch and he is
about a quarter to a third of the frame's height. The tiny figure came from the v15 redraw made for the C09 glitch
([OWN-216]): a titanic gate "fifty times a man's height", the man about 1/9 of the frame. Every later check compared
the take with that prompt, never with the earlier version the owner had liked.

**What was tried.**
1. The earlier attempt (`image-C09.c92b91abf7592343.png`, in which he still wore the futou) was pinned as C09's frame
   through `production.json`, then retouched to the dream topknot with the "dream" reference sheet.
2. A new Seedance 2.5 clip pushes in until Li Bai is large beside the warm seam of light; C09 runs its full 13.0 s.
   Restored.
3. C10 got a new still in the same composition ([OWN-265]), and the C09 → C10 cut lands on the hit of cue M7b
   (12.75–13.0 s).
4. Preview `round7_C09-C10_doors.mp4` (18 s) sent to the owner.

**The fix.** C09 back in the composition the owner liked, with the topknot, and a push-in to a large Li Bai (v19).

**Before and after**

<!-- media: id=own-264 kind=clip shot=C09 before="film v17" after="film v19" caption="C09: a tiny figure under wall-to-wall doors (v17) against the earlier composition, pushing in to a large Li Bai at the seam (v19)" -->
*Media:* [clip](../../media/gen/own-264.mp4) · [still](../../media/gen/own-264.jpg) — C09: a tiny figure under wall-to-wall doors (v17) against the earlier composition, pushing in to a large Li Bai at the seam (v19) <!-- media-links -->

**Caught by** the owner only. The scale came from Claude's own dream-scale rewrite, so every reviewer saw a take that
matched its prompt. What would catch it: a regression check against the previously approved take, and a lock list of
approved shots (`case/13-automated-eval.md`).

**Lesson.** Keep a frame the owner liked as a pinned reference. A "make it grander" rewrite can lose the human scale.

### OWN-269 · E01 opens on a bit of D09 again {#own-269}

**Raised** [O182] 16 Dec 19:45 · **Shots** D09 → E01 · **Status** fixed (v19)

**The owner's words**

> “E01忽魂悸以魄动这里开头又播放了D09的一小段片段，影响continuity了” [O182]

<!-- media: id=own-269-p81 kind=owner-picture file=p81_23013b85287d.webp caption="The owner's screenshot of E01 +0.81 s (v17, shot frame 19): Li Bai toasting with laughing immortals, which is D09's picture" -->
*Media:* [the owner's picture p81](../../media/owner/p81_23013b85287d.webp) — The owner's screenshot of E01 +0.81 s (v17, shot frame 19): Li Bai toasting with laughing immortals, which is D09's picture <!-- media-links -->

**What was wrong.** The same fault as [OWN-219], three rounds on. E01's clip was still animated from D09's key frame,
so the toast was baked into it. The owner was watching the round 5 cut (v17). Round 6's fix (start the clip 30 frames
in, under a dissolve) lived only in the edit, and checked against the clip it still showed the toast
(`lipcmp/e01_r6_sheet.jpg`); reviewer g7 also flagged a four-eyed double image in that dissolve.

**What was tried.**
1. Round 6 (v18): `clip_in` 30 and a dissolve; D09 ends at 6.0 s. Not enough.
2. Round 7: a new E01 key frame, dropped after the owner's objection to changing the fairyland [O199] ([OWN-285]).

**The fix.** v19: E01 starts on D09's own last frame (frame 143 of `clips/D09.mp4`, imported as E01's key frame) with a
plain cut. An earlier trim made with the round 7 sound fixes (`clip_in` 30 → 25, for a 5-frame hold) was superseded. Full history in [OWN-219]. Checked by eye;
no further note.

**Before and after**

<!-- media: id=own-269 kind=clip shot=E01 before="film v17" after="film v19" caption="E01: the toast replays at the start (v17); E01 carries on from D09's last frame (v19)" -->
*Media:* [clip](../../media/gen/own-269.mp4) · [still](../../media/gen/own-269.jpg) — E01: the toast replays at the start (v17); E01 carries on from D09's last frame (v19) <!-- media-links -->
<!-- media: id=own-269-r6 kind=clip shot=E01 before="film v18" after="film v19" caption="E01: round 6's fix in the edit (30 frames in, dissolve) still shows the toast and a double image (v18)" -->
*Media:* [clip](../../media/gen/own-269-r6.mp4) · [still](../../media/gen/own-269-r6.jpg) — E01: round 6's fix in the edit (30 frames in, dissolve) still shows the toast and a double image (v18) <!-- media-links -->

**Caught by** `studio/qc.py`'s `replay` rule on v14's clip when the rule was written on 16 Dec (correlation 0.87), and the round 5 reviewers made
it a major finding; but the fix was made in the edit and never measured on the cut, and the owner was watching an
older cut. Run the replay rule as a hard stop on every cut, and label each finding with the cut it refers to
(`case/13-automated-eval.md`).

**Lesson.** A fix in the edit can't remove a replay that is baked into the clip; change the clip's start frame.

### OWN-276 · Are P06 and P07 the same pavilion? {#own-276}

**Raised** [O190] 16 Dec 20:02 · **Shots** P06, P07 (and P08) · **Status** fixed (v19)

**The owner's words**

> “P06和P07这是同一个亭子吗？” [O190]

<!-- media: id=own-276-p88 kind=owner-picture file=p88_41b191caf536.webp caption="The owner's screenshot of P06 +3.47 s (v18, frame 1290): a long lakeside pavilion with a row of lanterns, a moon and a hill behind, friends at separate tables" -->
*Media:* [the owner's picture p88](../../media/owner/p88_41b191caf536.webp) — The owner's screenshot of P06 +3.47 s (v18, frame 1290): a long lakeside pavilion with a row of lanterns, a moon and a hill behind, friends at separate tables <!-- media-links -->
<!-- media: id=own-276-p89 kind=owner-picture file=p89_1d77cdc3fd06.webp caption="The owner's screenshot of P07 +0.01 s (v18, frame 1423): a close banquet with one large globe lantern and open lake behind" -->
*Media:* [the owner's picture p89](../../media/owner/p89_1d77cdc3fd06.webp) — The owner's screenshot of P07 +0.01 s (v18, frame 1423): a close banquet with one large globe lantern and open lake behind <!-- media-links -->

**What was wrong.** P06 and P07 are meant to be one scene, the farewell in Donglu ([OWN-234]), but they were drawn
separately and differ:
- P06 has small cylindrical lanterns in a row, guests in pairs at separate tables, a wooded hill behind and the lake in
  front.
- P07 has one large globe lantern, people sitting on the floor behind the friend, and open lake behind him.
- The cut crosses the line: in P06 Li Bai is at left facing right; in P07 his back is at right, facing left.

The ginkgo, dark pillars, robes and the friend in dark blue did match.

**What was tried.**
1. Plan: mirror P06 (a new `flip` option, commit `fff03d5`). Dropped: a mirrored frame keeps P06's own set.
2. A new P06 key frame drawn with P07 and P08 as reference images ("The second and third reference images show this
   banquet closer…"): the same pavilion (dark posts, globe lanterns, ginkgo and maple, the lake behind the friend),
   floor seating, and Li Bai's back at right as in P07. Face match 0.45. Omni clip.
3. P07 and P08 graded to sit under P06's light (`grade_match_r7.py`).
4. Preview `round7_P06-P08_pavilion.mp4` (28.96 s) sent.

**The fix.** P06 redrawn from P07 and P08, so the three shots share one set, one seating plan and one screen direction
(v19).

**Before and after**

<!-- media: id=own-276-p06 kind=stills shot=P06 before="film v18 +3.47s" after="film v19 +3.47s" caption="P06: a different pavilion (v18) against the pavilion of P07, with floor seating and Li Bai at right (v19)" -->
*Media:* [Before · film v18 · P06 +3.5 s](../../media/gen/own-276-p06-before.jpg) · [After · film v19 · P06 +3.5 s](../../media/gen/own-276-p06-after.jpg) — P06: a different pavilion (v18) against the pavilion of P07, with floor seating and Li Bai at right (v19) <!-- media-links -->
<!-- media: id=own-276-cut kind=clip shot=P07 before="film v18" after="film v19" caption="The P06 to P07 cut: two sets and a crossed line (v18); one pavilion, one screen direction (v19)" -->
*Media:* [clip](../../media/gen/own-276-cut.mp4) · [still](../../media/gen/own-276-cut.jpg) — The P06 to P07 cut: two sets and a crossed line (v18); one pavilion, one screen direction (v19) <!-- media-links -->

**Caught by** the round 7 audit, only in part: reviewer g1 and the whole-film reviewer flagged the cut crossing the
line (minor) shortly before the owner's note, but nobody noticed that the set differed. The continuity reviewer must
check set, light and screen direction across every shot of a scene (`case/13-automated-eval.md`).

**Lesson.** Draw every shot of one scene with the scene's master frame as a reference, and keep screen direction across
cuts. Don't mirror a frame to fix direction when the set itself differs.

### OWN-277 · After one clog tooth is pulled, later shots must show one {#own-277}

**Raised** [O191] 16 Dec 20:04 · **Shots** B08 → B09, B10, C01 · **Status** fixed (v19); C01 can't be checked in the clip

**The owner's words**

> “谢公屐这里抽掉了一根木板，后面的scene就应该只有一个木板对吧？” [O191]

<!-- media: id=own-277-p90 kind=owner-picture file=p90_148208ee6411.webp caption="The owner's screenshot of B08 +0.63 s (v18, frame 5998): a hand pulls one tooth from a clog; the app shows 62 shots, 11:32.3" -->
*Media:* [the owner's picture p90](../../media/owner/p90_148208ee6411.webp) — The owner's screenshot of B08 +0.63 s (v18, frame 5998): a hand pulls one tooth from a clog; the app shows 62 shots, 11:32.3 <!-- media-links -->

**What was wrong.** The owner was right. 谢公屐 (Xie's clogs, the mountain clogs of the poet Xie Lingyun, 谢灵运) had
removable teeth: “上山则去前齿，下山去其后齿” (《宋书·谢灵运传》, where the clog is 木履; 《南史》 writes 屐: uphill, take off the front tooth; downhill, the back).
B08 shows the front tooth pulled for the climb, but B09 (the stairs), B10 (the ledge, both clogs plainly two-toothed)
and C01 (the cliff path) still showed two teeth. Nothing tracked a prop's state from shot to shot.

**What was tried.**
1. A `ONE_TOOTH` clause (heel tooth only, both feet) added to the key frames of B09, B10 and C01.
2. B09's key frame edited and re-animated (Omni). B10 and C01 were being retaken for their own notes ([OWN-260],
   [OWN-261]) and got the clogs at the same time.

**The fix.** Heel-tooth clogs on both feet from B09 on (v19). Checked at full resolution in B09 and B10
(`r7_fix/restore/feet_check.jpg`). In C01 the feet are too small to read in the clip; its key frame is right.

**Before and after**

<!-- media: id=own-277-b09 kind=clip shot=B09 before="film v18" after="film v19" caption="B09, the stairs: two-toothed clogs (v18) against the heel tooth only (v19)" -->
*Media:* [clip](../../media/gen/own-277-b09.mp4) · [still](../../media/gen/own-277-b09.jpg) — B09, the stairs: two-toothed clogs (v18) against the heel tooth only (v19) <!-- media-links -->
<!-- media: id=own-277-b10 kind=clip shot=B10 before="film v18" after="film v19" caption="B10, the ledge: two teeth on both clogs (v18) against the heel tooth only (v19)" -->
*Media:* [clip](../../media/gen/own-277-b10.mp4) · [still](../../media/gen/own-277-b10.jpg) — B10, the ledge: two teeth on both clogs (v18) against the heel tooth only (v19) <!-- media-links -->

**Caught by** the owner first. The round 7 audit's reviewer g4 flagged the B08 clog tooth as a blocker at 19:14–19:25, about 40
minutes before the owner's note, but for the tooth changing shape in B08 frames 6060–6165; no reviewer flagged the two
teeth in B09, B10 or C01. (The gap analysis calls it the one-tooth logic.) It was not fixed in the cut the owner watched. A continuity list of prop
states would catch it before any picture is made (`case/13-automated-eval.md`).

**Lesson.** Keep a continuity list of prop states across shots (here: one tooth from B08 on) and check every later key
frame against it.
