# 08 · Continuity and coherence

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you plan the shots of a scene, write key-frame or clip prompts, review a cut, or answer an owner
> note that says two shots "don't match" or a sequence "doesn't hold together".

**In short**:

- Write a continuity bible (`notes/bible.md`) before the first key frame: the lead's look per scene, every prop and
  its state, the sets, the time of day, the sky, the story's jumps. Every prompt is built from it; every review
  checks against it.
- Draw every shot of one place from the same master frame (pass it as a reference image). A shot made on its own
  reinvents the set: lanterns, seating, gates and stone lions change between cuts.
- Track props and costume as states that change at a known shot (the clog loses a tooth in B08; the cap comes off in
  B01) and write the state into every later shot's prompt.
- Start a continuing shot on the previous clip's last frame, never on the previous shot's key frame. A clip made
  from the same key frame replays the shot before.
- Ask for "exactly one" sun and moon, or keep them out of frame. Models add a second one.
- Fix continuity with the frames the owner already approved; change only what the note names. “Why are you modifying
  the 仙境scene? Existing one is very good.” [O199]

## Inputs and outputs

| In | Out |
|---|---|
| The screenplay and shot list (`film/screenplay.md`, `film/shots.json`) | `notes/bible.md`, the continuity bible |
| The owner's decisions (`notes/decisions.md`, with their words quoted) | Per-shot prompt clauses: the character sheet (`sheet`), the reference set (`REFS`), the state clauses (ONE_TOOTH and others) |
| Costume research (`notes/costume_research.md`) | A continuity checklist per cut, run by a reviewer over every join |
| The reference sheets for each look of the lead (`REF_libai`, `REF_libai_dream`; see `case/05-characters-and-identity.md`) | Fixes recorded in `notes/ROUNDS.md` and the fix lists |

## Method

1. **Write the bible** before key frames. Give it these parts, each with the shots it covers:
   - the lead: age, face, beard, mood, banned words, and the look per scene (headwear, hair, robe, belt, shoes);
   - props: what he carries in which shots, and every change of state with the shot where it happens;
   - other people: how each differs from the lead (face, age, beard), and how many there are;
   - places: one entry per set, with its master shot;
   - time, light, weather and season per scene; the sky (how many suns and moons);
   - the story's jumps in time and place, and how the film tells the viewer (a card, a caption);
   - clip rules: one continuous take; a continuing clip starts on the previous clip's last frame.
2. **Pick a master frame for every set** (the widest or the first approved shot) and list which shots take it as a
   reference. In Tianmu this is the `REFS` map in `make_retake.py`:
   - A04, A06, A08 ← A05 (the same mountain);
   - C10 ← C09 (the same gate);
   - F04 ← P02 (the same hall);
   - E02, E03, E04 ← B01 (the same room);
   - F01 ← P07 (the same friends);
   - F03, F06, F07 ← F02 (the same deer);
   - P06 ← P07, P08 (the same pavilion; added in round 7).
3. **Build every prompt from the bible**, not by hand. `make_retake.py` holds the pieces: `LIBAI` (the identity
   line), `REF_PROMPT`, `STILL_LEAD`/`STILL_TAIL`, `GRADE_LINES` and `LIBAI_SHEETS` (`"dream"` for the bareheaded
   look). Per shot, the fix list can set `sheet` (which look), `ref_lead` (what the reference is for; commit
   `d7cc9f7`), `fix_sheet` (a face fix that carries the sheet), `flip`, `libai`, `reuse` and the replace keys.
4. **Write each state change into every later shot.** After B08 the clogs keep only the heel tooth: the ONE_TOOTH
   clause went into B09, B10 and C01 (`r7_notes_patch.py`). After B01 the cap is on the table: every shot from falling
   asleep to waking has the topknot, from the dream sheet or from a hair-only retouch of a kept frame (which shots:
   `case/03-research-and-ground-truth.md`, "Looks by shot").
5. **Check screen direction** on every cut inside a scene: who is on which side, facing which way. Draw the next
   shot to keep the line, or cut away before crossing it.
6. **Make continuing shots from the previous clip.** Export the last usable frame of the shot before (for E01:
   `clips/D09.mp4` frame 143, saved as `stills/imported/D09_f143.png`) and use it as the start frame. Cut plainly.
7. **Review every join** in the cut (see the checklist at the end): two frames either side of each cut, and a
   strip through each clip for hidden cuts and dissolves.
8. **Record** each continuity decision with the owner's words in `notes/decisions.md`, and each fix in
   `notes/ROUNDS.md`.

## Rules

- **One place, one look.** Draw all shots of a place with its master frame as a reference. Evidence: P06 and P07
  were one scene in the bible but two pavilions on screen [O190]; C10's gate grew stone lions that C09 did not have
  [O047].
- **Props and costume are states.** Write when each changes and carry it forward in the prompt. Evidence: the clogs
  [O191], the hat [O119 #1], the hairpin [O119 #4], the gourd [O120].
- **Costume follows the scene, and the owner's rule.** Tianmu decision: “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里
  （从入睡到醒来）露出发髻，就像原版仙境那样，正好是“不为礼法所拘”的李白。Otherwise (e.g., the Li Bai's clothes etc.)
  already looks good.” [O143] [OWN-242]. That is: the 幞头 (futou, the soft black official's cap) in the real world
  (court, the Donglu pavilion, the farewell); in the dream, from falling asleep to waking, the bare 发髻 (faji, the
  topknot), the Li Bai "not bound by rites".
- **Keep screen direction across a cut.** P06 had Li Bai at left facing right; P07 had his back at right facing
  left. Reviewer g1 flagged the direction in a re-audit; the owner then asked whether it was the same pavilion [O190].
- **A continuing shot starts on the last frame of the shot before.** The bible: "A clip that follows on from another
  (E01 after D09) starts from the last frame of the shot before and moves the action forward; it never restarts the
  same pose."
- **Exactly one sun, one moon.** Models add a second. Write "exactly one sun", or keep the sun behind the camera.
  Dissolves between two skies make two moons; use a dip to black instead (see `11`).
- **Weather and light carry over.** If he is soaked in C08, he is damp in C09. If the dismissal is in spring, P01
  has no snow.
- **Other men never look like the lead.** The bible gives each speaking extra a different face, age and beard
  [O127] [OWN-237].
- **Picture and words agree.** If the line names a dragon, show a dragon [O174]; if the line says lightning, the
  lightning comes with the line, not after.
- **Change only what the note asks.** A round 6 retake regenerated D01's whole frame to fix the face and changed the
  look: “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go
  back and just fix the identity issue.” [O187] [OWN-273].

## Checks

| Check | How | Tianmu result |
|---|---|---|
| Hidden cuts inside clips | ffmpeg scene detection at 0.18 over each clip; `studio/qc.py` | Found B06 @ clip 10.67 s, C01 10.5 s, F01 10.0 s in v13/v14 |
| Replays across a cut | Correlate a clip's first frames with the shot before's first and last frames | E01 opened on D09's first frame (0.87) rather than its last (0.50) |
| Slow and local dissolves | Eye review of a strip through every clip; flags miss them | E04's dissolve (frames 12757–12777, about 531.5 s) was missed by the flags; D08's end dissolve and C10's slow transparency missed by `qc.py` |
| Headwear, hairpin, knot | `clipcheck.py`'s per-shot Gemini questions `KNOT` and `FUTOU` (hints only; 13, "Gemini watching each clip"); the decision by eye against the bible's shot list | Caught the topknot turning into a cap in C08 three times and in C07 |
| Identity | `idscan.py` every half second; see `case/05-characters-and-identity.md` | — |
| Props | A per-shot prop list from the bible; full-resolution crops of hands and feet | Clogs checked on `feet_check.jpg`; in C01 the feet are too small to read in the clip, the key frame is right |
| Whole cut | A continuity reviewer over the whole film (Template C, the full-cut auditor, in `case/13-automated-eval.md`) | The first full audit (nine reviewers on v13/v14) found the three waking rooms and the two moons in the TITLE dissolve. A later re-audit (reviewer g1) flagged the P06→P07 line cross but not the different set |

## What went wrong in Tianmu, and the fix

### The hat on, then off (P02 → P03)

- **Owner:** “1. Li Bai is wearing a hat, and immediately next scene, he's not wearing a hat.” [O119 #1] [OWN-201]
- **Cause:** the prompts never said what he wore on his head; GPT Image added a futou in some shots and not others.
- **Fix:** the owner's headwear rule [O143]; two reference sheets, one per look (`REF_libai`, `REF_libai_dream`;
  commit `61fef75`); nine dream frames edited hair-only; P06 got its futou in round 6.
- **Result:** fixed (v16; P06 in v18).

<!-- media: id=p02p03-hat kind=stills shot=P03 before="film v13 P02 end / P03 +1.05s" after="film v19 P02 end / P03 +1.05s" caption="P02 to P03: futou on, then off; after: the futou kept through the real world" -->
*Media:* [Before · film v13 · P02→P03](../media/gen/p02p03-hat-before.jpg) · [After · film v19 · P02→P03](../media/gen/p02p03-hat-after.jpg) — P02 to P03: futou on, then off; after: the futou kept through the real world <!-- media-links -->
<!-- media: id=o119-hat kind=owner-picture file=p27_0e37b80959d5.webp caption="The owner's note 1: P03 bareheaded right after P02's futou" -->
*Media:* [the owner's picture p27](../media/owner/p27_0e37b80959d5.webp) — The owner's note 1: P03 bareheaded right after P02's futou <!-- media-links -->

### The hairpin

- **Owner:** “4. 发簪 on Li Bai's head is not consistently shown. In some scenes, the 发簪 is gone, or only half of it
  is shown.” [O119 #4] [OWN-204] (发簪, fazan, the hairpin)
- **Cause:** one frame had a gold crown pin, another a ribbon; nothing named it.
- **Fix:** the dream sheet names one plain wooden hairpin; the bible repeats it.
- **Result:** fixed (v16).

### The Mirror Lake sequence (B03–B05)

- **Owner:** “8. 一夜飞渡镜湖月这里scene之间不够coherent，李白飞来飞去的，一下戴帽子，一下不戴帽子。能不能拍的更写实一点。
  第三个送我至剡溪拍的像鬼一样。湖月照我影这个排得还挺好的。不过我不确定要不要戴着帽子。你自己想一下。要带的话前后两个scene都得带吧。
  总之要consitent / coherent。” [O119 #8] [OWN-208]
- **Cause:** the hat was not specified (GPT added a futou in B04); B05 asked for "a small white-robed figure drifting
  above the water", which read as a ghost.
- **Fix:** the topknot through the whole dream (O143); B03/B05 hair-only edits, B04 redrawn; B05 made real like B04
  (Seedance after three failed Omni takes). The later "Superman" pose note [O170] led to the round 7 drift (see
  `07`).
- **Result:** hat and ghost fixed (v16); pose fixed (v19). Before: v13/v14 B03 194.3 s, B04 204.0 s, B05 214.0 s.

<!-- media: id=b03b05-lake kind=clip shot=B03 before="film v14 194.3s-224s" after="film v19 196.25-228.25 s" caption="The Mirror Lake: hat on and off and a ghost, then one look and a calm drift" -->
*Media:* [clip](../media/gen/b03b05-lake.mp4) · [still](../media/gen/b03b05-lake.jpg) — The Mirror Lake: hat on and off and a ghost, then one look and a calm drift <!-- media-links -->

### The glitch at the B06 → B07 join

- **Owner:** “10. B06结尾和B07衔接的时候有glitch/突然的scene的abrupt change。” [O119 #10] [OWN-210]
- **Cause:** a cut hidden inside B06's clip at 10.67 s (about 234.2 s, frame 5620), just before B07 at 235 s.
  ffmpeg scene detection at 0.18 found it.
- **Fix:** B06 retaken; every clip prompt now ends "A single continuous take with no cuts, no dissolves and no
  transitions"; `qc.py` checks every clip for cuts.
- **Result:** fixed (v16).

<!-- media: id=b06-hiddencut kind=stills shot=B06 before="film v14 frames 5618-5622" after="film v19 B06 +10.60 s" caption="B06: a cut hidden inside the clip just before B07" -->
*Media:* [Before · film v14 · 3:54.2](../media/gen/b06-hiddencut-before.jpg) · [After · film v19 · B06 +10.6 s](../media/gen/b06-hiddencut-after.jpg) — B06: a cut hidden inside the clip just before B07 <!-- media-links -->

### Impossible skies

- **Two suns in B12:** “11. B12出来两个太阳。” [O119 #11] [OWN-211]. Cause: nothing limited the suns. Fix: the sun
  kept behind the camera ("no sun disc in the sky"). The same audit found a second sun in F06; fix: "exactly one
  sun".
- **Two moons** in the TITLE dissolve (found by the first full audit): each shot had its moon, and the dissolve
  showed both.
  Fix: dips to black instead of dissolves (commit `6f47abe`; see `11`).
- **A moon reflection too round** in P08's cup [OWN-021]: fixed in an early key-frame round and kept.
- **Intended:** D02 shows the sun and a pale moon in one sky on purpose (日月照耀, "sun and moon shine"). Write such
  exceptions into the bible so a reviewer does not "fix" them.

<!-- media: id=b12-twosuns kind=owner-picture file=p37_6842362f9ded.webp caption="The owner's note 11: two suns in B12" -->
*Media:* [the owner's picture p37](../media/owner/p37_6842362f9ded.webp) — The owner's note 11: two suns in B12 <!-- media-links -->
<!-- media: id=b12-onesun kind=stills shot=B12 before="film v14 B12 +7.5s" after="film v19 B12 +7.5s" caption="B12: two suns, then the sun behind the camera" -->
*Media:* [Before · film v14 · B12 +7.5 s](../media/gen/b12-onesun-before.jpg) · [After · film v19 · B12 +7.5 s](../media/gen/b12-onesun-after.jpg) — B12: two suns, then the sun behind the camera <!-- media-links -->

### E01 replays D09

- **Owner:** “19. D09和E01过度这里不自然，感觉又返回去播放了一小段D09。” [O119 #19] [OWN-219]; again on v17:
  “E01忽魂悸以魄动这里开头又播放了D09的一小段片段，影响continuity了” [O182] [OWN-269].
- **Cause:** E01's clip was made from D09's key frame, so its first seconds repeat D09's raised cup. Measured: E01
  opens on D09's first frame (correlation 0.87), not its last (0.50).
- **Fixes that failed:**
  - v15 reused D09's frame again, with mist.
  - Round 6 skipped 30 frames (`clip_in` 30) and dissolved in. The toast still showed, and the dissolve made a
    four-eyed double image (reviewer g7).
  - Round 7 drew a new E01 frame. The owner stopped it: “Why are you modifying the 仙境scene? Existing one is very
    good.” [O199] [OWN-285]. (仙境, xianjing, the fairyland.)
- **Fix that worked:** E01 starts on D09's own last frame (`clips/D09.mp4` frame 143, imported as
  `stills/imported/D09_f143.png`), with a plain cut. D09 ends at 6.0 s. The round 7 notes give the new Omni clip a
  face match of 0.54, but the issue ledger says no score of the finished clip was recorded: unclear until `idscan.py`
  is run on v19 E01.
- **Result:** fixed (v19). Before: v13/v14 E01 at 494.05 s; v17 E01 +0.81 s.

<!-- media: id=d09e01-replay kind=clip shot=E01 before="film v14 492s-498s" after="film v19 D09 end to E01 +3s" caption="D09 to E01: the toast replayed, then a clean continuation from D09's last frame" -->
*Media:* [clip](../media/gen/d09e01-replay.mp4) · [still](../media/gen/d09e01-replay.jpg) — D09 to E01: the toast replayed, then a clean continuation from D09's last frame <!-- media-links -->
<!-- media: id=o182-replay kind=owner-picture file=p81_23013b85287d.webp caption="The owner's note on v17: E01 opens on D09's toast again" -->
*Media:* [the owner's picture p81](../media/owner/p81_23013b85287d.webp) — The owner's note on v17: E01 opens on D09's toast again <!-- media-links -->

### The pavilion (P06 → P07)

- **Owner:** “P06和P07这是同一个亭子吗？” [O190] [OWN-276]. Earlier, on the same set: “3. Visual flaws with the small
  persons in the 亭子, making it obvious that the film is AI generated.” [O119 #3] [OWN-203]
- **Cause:** P06 was drawn alone. P06 had small cylindrical lanterns in a row, guests in pairs at tables, a wooded
  hill behind and the lake in front. P07 had one large globe lantern, people seated on the floor, open lake behind.
  And the cut crossed the line (P06 Li Bai at left facing right; P07 his back at right facing left).
- **Fix:** a horizontal flip of P06 (the `flip` option, commit `fff03d5`) was tried and rejected: it fixes the
  direction but keeps the wrong set. Instead, a new P06 frame drawn with P07 and P08 as references: dark posts,
  globe lanterns, ginkgo and maple, floor seating, the lake behind the friend, Li Bai's back at right. New clip.
  P08's grade re-matched to P06's light (`grade_match_r7.py`). Face 0.45.
- **Result:** fixed (v19). v20's timeline has no flip on P06.
- **Before/after:** v18 P06 frame 1290 (53.75 s), P07 frame 1423 (59.3 s).

<!-- media: id=p06p07-pavilion kind="clip" shot=P06 before="film v18 P06/P07" after="film v19 P06/P07" caption="P06 and P07: two pavilions and a crossed line, then one pavilion" -->
*Media:* [clip](../media/gen/p06p07-pavilion.mp4) · [still](../media/gen/p06p07-pavilion.jpg) — P06 and P07: two pavilions and a crossed line, then one pavilion <!-- media-links -->
<!-- media: id=o190-pavilion-a kind=owner-picture file=p88_41b191caf536.webp caption="The owner's question: is this the same pavilion? (P06)" -->
*Media:* [the owner's picture p88](../media/owner/p88_41b191caf536.webp) — The owner's question: is this the same pavilion? (P06) <!-- media-links -->
<!-- media: id=o190-pavilion-b kind=owner-picture file=p89_1d77cdc3fd06.webp caption="P07, the shot after" -->
*Media:* [the owner's picture p89](../media/owner/p89_1d77cdc3fd06.webp) — P07, the shot after <!-- media-links -->

### The clogs (one tooth after B08)

- **Owner:** “谢公屐这里抽掉了一根木板，后面的scene就应该只有一个木板对吧？” [O191] [OWN-277] (谢公屐, Xie Gong ji, the
  climbing clogs of the poet Xie Lingyun)
- **Cause:** the source says 上山则去前齿，下山去其后齿 ("going uphill he took out the front tooth, downhill the back
  one", 《宋书·谢灵运传》, where the clog is 木履; 《南史》 writes 屐; see `case/03-research-and-ground-truth.md`). B08 pulls the front tooth for the climb, but B09, B10 and C01 still showed two teeth.
  Earlier: reviewer g4 found B08's tooth changing shape at frames 6060–6165; round 5 found it not fitting its slot.
- **Fix:** a ONE_TOOTH clause (heel tooth only, both feet) added to B09, B10 and C01 (`r7_notes_patch.py`). B09's
  frame edited and re-animated; B10 and C01 retaken for their own notes with the clogs changed. B08 itself remade as
  a Seedance first–last clip (its end frame B08b redone once).
- **Result:** fixed (v19). Checked at full resolution on B09 and B10 (`r7_fix/restore/feet_check.jpg`); C01's feet
  are too small to read in the clip, but its key frame is right.

<!-- media: id=b08-clogs kind=stills shot=B09 before="film v18 B09" after="film v19 B09" caption="B09: two clog teeth after B08 pulled one, then the heel tooth only" -->
*Media:* [Before · film v18 · B09 +6.0 s](../media/gen/b08-clogs-before.jpg) · [After · film v19 · B09 +6.0 s](../media/gen/b08-clogs-after.jpg) — B09: two clog teeth after B08 pulled one, then the heel tooth only <!-- media-links -->
<!-- media: id=o191-clog kind=owner-picture file=p90_148208ee6411.webp caption="The owner's note: the tooth is pulled in B08" -->
*Media:* [the owner's picture p90](../media/owner/p90_148208ee6411.webp) — The owner's note: the tooth is pulled in B08 <!-- media-links -->

### Gourds, swords and the tablet

- **Owner:** “F07咋有两个酒壶。扔酒壶的时候酒壶跟会飞一样飘走了。” [O120] [OWN-229]
- **Cause:** nothing fixed the number of gourds; the model made two and let one float away.
- **Fix (Tianmu decision, agreed by the owner):** a sword in place of the gourd. On the road (F01, F03, F06, F07) a
  plain Tang straight sword in a dark scabbard at the left hip, the same cloth bundle on his back; no gourd; no sword
  in the dream. F06's sword was moved to the left hip with Nano Banana 3 after two GPT Image edits failed. A court
  tablet that appeared in F04 was removed (the bible: 卿是布衣, "you are a commoner": he holds no tablet).
- **Result:** fixed (v16).

### Scale jumps

- **F06:** “F06李白突然就变大了” [O120] [OWN-228]. Fix: one continuous pull-back in place of the jump. Fixed (v16).
- **C09:** “洞天石扉，轰然中开 - 这个得重新拍 C07人得大一些，原来这个比例就挺好” [O176], “说错了是C09” [O177]
  [OWN-264]. Cause: a v15 redraw made the gate taller and the man tiny. Fix: C09 pinned back to the earlier frame
  (`image-C09.c92b91abf7592343.png`) with a topknot retouch; C10 made from C09. Fixed (v19).

### The gate that changed (C09 → C10)

- **Owner:** “C09b and C10 should be consistent? One is no stone lion, but in C10 it suddenly appears?” [O047];
  “I still like the previous version better. Can you revert and just remove the stone lions?” [O049] [OWN-031]
- **Cause:** C10 was made as a separate picture, so each model reinvented the gate.
- **Fix:** the owner's earlier C10 kept, with only the lions removed by a local edit ("everything else is exactly as
  it is", $0.068). Later rounds made C10 from C09 (the `REFS` map). Fixed.

### Light, weather and season

- **P01** was snowy in the first GPT film (v13/v14), though the dismissal was in spring (audit). Final film: no snow.
  P01's prompt says "No snow or frost"; P02, P04 and P05 say "no snow" (the decision is in
  `case/03-research-and-ground-truth.md`, "What else the report settled", Season).
- **C08 → C09/C10:** his robe was drenched in C08 and dry at the gate (reviewer g5). C09's replace clause now reads
  "still damp from the storm".
- **B10:** a rainbow facing the sun (audit). How it was fixed is unclear; viewing v19 B10 and its fix entry in
  `fixes.json` would settle it.
- **E02–E04:** the waking room was three different sets (first full audit). Fix: all three drawn with B01 (the room he
  fell asleep in) as the reference.
- **C07:** one light for the man and the storm (see `07`). **P04:** Li Bai re-lit in the gallery's own soft daylight
  [O195] [OWN-282].
- **Grade jumps at cuts:** fixed by pulling each shot halfway to its neighbours (`grade_match.py`; see `11`).
- **Wardrobe drift** (round 5 audit): robe damask, belts, clogs and the bundle varied; F05 and P03 cropped the
  futou; E02 had a plain robe, E03 a damask one. Fix: the bible's costume lines in every prompt.

### Hidden and slow dissolves

- **E04:** a dissolve inside the clip at frames 12757–12777 (about 531.5 s), a blocker. The flags missed it; a
  reviewer found it.
- **C10:** a slow transparency, slower than any window `qc.py` uses.
- **D08:** an end dissolve (ratio 1.8, under `qc.py`'s 2.4). It came back in Omni round 1 (10.4–11.3 s) and
  in Omni's second take (10.21–11.2 s; its verdict is filed in `round3/`, before the Seedance takes).
- **A04:** a local sky cross-fade at 7.7–8.7 s; judged invisible and kept.
- Rule: review a strip of every clip for these by eye. The signal checks catch fast cuts, not slow fades.

<!-- media: id=e04-dissolve kind=stills shot=E04 before="film v14 frames 12755-12779" after="film v19 E04" caption="E04: a dissolve hidden inside the clip" -->
*Media:* [Before · film v14 · 8:52.0](../media/gen/e04-dissolve-before.jpg) · [After · film v19 · E04 +5.5 s](../media/gen/e04-dissolve-after.jpg) — E04: a dissolve hidden inside the clip <!-- media-links -->

### Story coherence

- **The jump from Chang'an to Donglu.** The original went from the decree straight to a farewell with no change of
  place. In the side chat the owner agreed to keep the dramatic compression and add a card; decisions.md records
  their answers “可以的” and “赞同” [O123] [OWN-234]. The card "两年后　东鲁" ("two years later, Donglu") replaced the
  P05 → P06 dissolve, which had left the door studs hanging as orbs. It was first readable for only about 1.4 s;
  round 6 made it a centred slate on black, 4.3 s.
- **Picture against words:** C03 showed a bear and no dragon for 熊咆龙吟 [O174]; E04's picture contradicted its line;
  C07's lightning came after 列缺霹雳 (a major in round 5); E07 showed a palace on the river for 古来万事东流水
  (“古来万事东流水这里突然出现宫廷景象有点违和。” [O120] [OWN-224]; now ruins); F04's picture inverted its line
  (audit).
- **The Mirror Lake** (above).

### Identity

Identity is its own topic: see `case/05-characters-and-identity.md`. Two continuity points belong here:
- other men must not look like the lead: “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127] [OWN-237]; a bearded man in D04
  was edited clean-shaven;
- extras must fit the place: “这个友人看着有点像外国人 有点出戏” [O189] [OWN-275].

## Cost and time

Most continuity fixes are cheap when caught at the key-frame stage: one local edit (the C10 lions cost $0.068).
Caught after the clip, each costs a new key frame plus a new clip, which costs many times more (unit prices:
`case/06-key-frames.md` and `case/07-clips-and-motion.md`, "Cost and time"). The P06 pavilion, the clogs and E01 were all round 7 fixes, inside round 7's about $68.

## Pointers

- The bible: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/bible.md`; decisions with the owner's words:
  `notes/decisions.md`; costume sources: `notes/costume_research.md`.
- Prompt builder: `make_retake.py` (`REFS`, `LIBAI`, `LIBAI_SHEETS`, `apply_fix`) and the round 7 patches
  `r7_notes_patch.py` (ONE_TOOTH), `r7_notes_patch2.py`. Where they are and how to run them:
  `reference/14-pipeline-architecture.md`, "Helper scripts".
- Evidence: `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/` (`pavilion.jpg`, `e01/`,
  `restore/feet_check.jpg`, `c09_*`, `why_c09c10.txt`).
- Audits: the first full audit (`issues_all.json`) is in review record version 1, rounds 5 and 7 (`audit2/`,
  `audit3/`) in version 5; the paths are in `case/13-automated-eval.md`, "Pointers".
- Commits: `61fef75` (two sheets), `d7cc9f7` (`ref_lead`), `fff03d5` (`flip`, `fix_sheet`), `6f47abe` (`qc.py`,
  dips to black).
- Related files: `case/05-characters-and-identity.md`, `case/07-clips-and-motion.md`, `case/11-edit-and-finishing.md`,
  `case/13-automated-eval.md` (Template C, the full-cut auditor).

## Whole-film continuity checklist

Run it on every cut, with a reviewer who watches every frame. Record each finding with the shot, the frame and the
time in the cut.

**Per join (every cut and dissolve):**
- [ ] The two frames either side: same place reads as the same place (architecture, lanterns, furniture, trees,
      water, mountains).
- [ ] Screen direction kept: who is left, who is right, which way each faces and moves.
- [ ] Scale kept: the lead is not suddenly larger or smaller without a reason in the camera move.
- [ ] Light kept: time of day, direction of light, colour; no grade jump.
- [ ] Weather and wetness carried over.
- [ ] No replay: the next shot does not repeat the last shot's action (compare its first frames with the previous
      clip's first and last frames).
- [ ] A dissolve does not stack two suns, two moons or four eyes; prefer a cut or a dip to black.

**Per clip:**
- [ ] No hidden cut, cross-fade or slow transparency anywhere in the used part.
- [ ] Headwear right for the scene (Tianmu: futou awake, topknot and wooden pin in the dream), and it stays the same
      for the whole clip.
- [ ] Beard, robe, belt and shoes as the bible says.
- [ ] Props in their current state (count them: one gourd or none, one sword on the left hip, one tooth after B08,
      no tablet).
- [ ] Exactly one sun and one moon, unless the bible names the exception (D02).
- [ ] No man other than the lead has the lead's face; extras fit the time and place.
- [ ] The picture shows what the line says.

**Whole film:**
- [ ] Every set's shots were drawn from its master frame.
- [ ] Every jump in time or place has a card or caption, readable for at least 3 s.
- [ ] The look of approved sequences is unchanged by later fixes (compare against the approved version's frames).
- [ ] Every owner note's fix is visible in this cut (keep a table: note, shot, fix, verified where).

<!-- media: id=checklist-joins kind=stills shot=P06 before="film v18 join P06/P07" after="film v19 join P06/P07" caption="One join, checked: same set, same side, same light" -->
*Media:* [Before · film v18 · P06→P07](../media/gen/checklist-joins-before.jpg) · [After · film v19 · P06→P07](../media/gen/checklist-joins-after.jpg) — One join, checked: same set, same side, same light <!-- media-links -->
