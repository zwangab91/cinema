# 12 · The review loop: working with the owner

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** the owner (the director) sends notes on a cut, a set of key frames or the studio tool, or when
> you plan or run a fix → check loop.
>
> **Contents:** Inputs and outputs · How the owner reviews · Method · The goal loop · The lock list · The round report
> · Rules · Checks · What went wrong in Tianmu, and the fix · Cost and time · Owner preference catalogue · Pointers

**In short**

- Treat a batch of owner notes as a **sample of fault classes, not the full list**. Diagnose every note against the
  frames, the clip, the prompts and the edit, name its cause, and fix the causes. In Tianmu, 31 notes came down to
  about 8 causes, and the every-frame audit that followed found 273 issues.
- **Change only what the note names.** Keep everything the owner approved. If your fix makes the shot worse, go back
  to the approved take and change only the named flaw ("Please go back and just fix the identity issue" [O187]).
- **Price paid work and report it; don't make it a question.** “I approve all the budget needs. Don't worry about
  budget.” [O124]; the model is picked for quality [S4]. Log every request's cost.
- **Answer quick questions at once,** even mid-task. **Correct a wrong claim the moment you find it,** and check
  storage claims against the bucket before you make them.
- **Every loop iteration ends with the record:** round log, old copies, two bucket versions, `verify --download`
  (see 15). Follow the owner's priorities and pauses: once the loop is paused, work from the owner's notes only.

## Inputs and outputs

**In:**
- The owner's notes in chat: short, Chinese and English mixed, mostly sent while you are working ("mid-turn").
  Examples: “龙去哪了？” [O174]; “C10这里突然有个glitch” [O178]. A correction can follow: “说错了是C09” [O177].
- Screenshots from the studio site's Watch page (06 Watch in its rail; `reference/16-review-web-app.md`). Each one shows the shot, the time into the shot and the
  frame of the cut, for example "B03 +3.18 s, frame 4756/16667" [OWN-259]. The frame total tells you which cut the
  owner watched (in Tianmu, /16667 = film v17, /16613 = v18; the player shows the last frame's index, one less than
  the frame count, `studio/ui/src/work/player.tsx`, so v19's 16613 frames would show /16612).
- Decisions made elsewhere that the owner asks you to record, such as a side chat: “一个关于李白形象改动的discussion in
  the side chat, 你也记录下来哈” [O123].
- Comparison pages you publish (before/after flips) and the owner's picks on them.

**Out:**
- `notes/owner_notes_rN.md`: one row per note, with the shot, the note word for word, the cut and frame, the finding,
  the fix and the status.
- `notes/decisions.md`: who decided what, with the owner's words quoted.
- `notes/ROUNDS.md`: one section per round (see 15).
- Comparison pages, the fixed cut, and two saved and verified bucket versions per round.

## How the owner reviews

- **Batches after a full watch.** On 16 Dec at 08:38 the owner sent 21 numbered points with 19 screenshots
  (p26–p44) on the first GPT film (v14) [O119]. Nine minutes later came 10 more bullets with 7 screenshots
  (p45–p51) [O120]. In round 7 they sent 26 one-line notes in 40 minutes (O167–O195, 19:23–20:12), most with one
  screenshot.
- **A quick check, not an audit.** The owner said so: “I only did a quick check. Don't subsample the frames! Watch
  the whole thing / every frame!” [O121].
- **Key frames on comparison pages.** The owner flips 改前/改后 (before/after) and picks. They asked to see all key
  frames before any full film was made [O035].
- **They also review the tool.** The UI notes are in the catalogue below.

<!-- media: id=o119-first-note kind=owner-picture file=p26_5c4385f80086.webp caption="O119 note 1: P02, Li Bai in a cap; the next shot drops it" -->
*Media:* [the owner's picture p26](../media/owner/p26_5c4385f80086.webp) — O119 note 1: P02, Li Bai in a cap; the next shot drops it <!-- media-links -->

## Method

1. **Log every note at once.** Copy it word for word into `owner_notes_rN.md` with the shot, the picture id, the cut
   version and the frame. When the owner asks “Please summarize ALL the manual feedbacks that I posted you just
   now.” [O196], this table is the answer (Tianmu: 22 rows, `notes/owner_notes_r7.md`).
2. **Find the cut the owner watched.** Read the frame total off the screenshot. In Tianmu, O170–O189 were made on
   v17 while v18 already existed but could not be saved (expired token), so several notes were already fixed. A note
   with no screenshot or time: take the newest version saved before the note (the site plays saved versions only),
   look at the whole shot there, and also in the version before if that shot changed between them. Say which version
   you looked at; ask only if the two differ and the note could mean either.
3. **Diagnose before you fix.** For each note, pull the frames at the given time, then read the clip, its key frame,
   the still prompt, the clip prompt, the edit (in and out points, `clip_in`, transitions) and the mix. Name the
   cause. Group the notes by cause.
4. **Look for the same fault everywhere.** Run the automatic checks and, for a full cut, the every-frame audit
   (see 13). The owner expects this: “Your auto checks should have caught such kind of issues that I manually
   flagged to you earlier.” [O121]
5. **Split the fixes into free and paid.** Free: trims, `clip_in`, cuts, mix, the shot grade, edits of the timeline.
   Paid: new key frames and clips. Free is not the same as asked: fix only what a note names (rule 3), and list
   anything else under "noticed, not changed" in the round report. Price the paid fixes per shot from the unit
   prices: 02 ("The final stack, and why"), 18 ("Per model / route") and 07 ("Cost and time").
6. **Price it and start.** Say what you started and what it costs; don't wait on a money question [O124] [S4].
7. **Make the smallest fix.** Pin the approved take in `production.json` so nothing else is redrawn (how: 14,
   "`production.json` (work folder)"; Tianmu pinned round 5's D01 and C09 prompts under `prompts`), then change only
   the named flaw (a face retouch, a trim, a cut).
8. **Show a changed look side by side,** on the same frame, with numbers: mean saturation, sharpness (Laplacian),
   identity (SFace). Let the owner pick.
9. **Check, build the cut, record and save** (see 13 and 15). Name the saved version numbers in your report.
10. **Report** in the form of "The round report" below.

## The goal loop

- **What it is.** A goal loop repeats fix → full check until a stated end. Tianmu's goal: `/goal Repeat the above
  process of fixing issues --> full-film audit in a loop until all issues are resolved.` It was queued mid-turn
  (p52), and the owner asked “Did you receive the goal? I don't see any active goal tracked in the session?”
  [O122]. It took effect after the owner interrupted at 10:05 [O125]. A Stop hook then kept the session working
  until the goal held. Confirm a goal in words the moment it arrives.
- **What the loop did.** Round 1–4: every clip made and reviewed. Round 5: a nine-reviewer re-audit of the new cut
  (117 new issues, 0 blockers, 11 majors). Round 6: 12 paid retakes ($63.11) and free fixes. Round 7: a third audit,
  then the owner's notes.
- **Set an end you can reach.** “What's our progress in fixing all the issues? When do we expect to have a film
  passing all the checks?” [O153] got "about 5–6 h if the re-audit finds only small things, plus 1–2 h per paid
  round". The loop never reached "all issues resolved" [OWN-248]. Define the end as the pass bar in 13, "Bars",
  plus the owner's sign-off, and report against it. Whether one owner note is a round to record: see 15.
- **The owner can pause it.** “I think you can pause your goal loop right now. The overall quality of the film is
  pretty good, and I can just manually send you feedback to improve.” [O188] After that, run no self-started
  re-audit, and change only what the owner's notes name. The self-run rounds had slowed down and sometimes made
  shots worse (D01, the fairyland).
- **The Stop hook outlives the pause.** It kept firing, and Claude sent about 20 "Still paused at your request"
  replies between 23:55 and 00:06 [OWN-233]. Unclear how to switch it off from the session; the hook settings would
  settle it. Tell the owner that clearing the goal on their side stops the reminders.
- **Record every iteration** (the owner's rule [O156]; see 15). Tianmu's rounds before 16:18 had to be rebuilt
  from the journal afterwards.

<!-- media: id=goal-queued kind=owner-picture file=p52_d6bdbfaf5893.png caption="O122: the owner's /goal line, still queued" -->
*Media:* [the owner's picture p52](../media/owner/p52_d6bdbfaf5893.png) — O122: the owner's /goal line, still queued <!-- media-links -->

## The lock list

The owner's approvals, written down so that no fix undoes them. 13 and 19 point here.

- **File:** `notes/locks.md` in the work folder, saved with every round. One row per lock, for example (written
  after the fact; Tianmu kept no such file):

  | Shot | What is locked | Approved take | The owner's words | Date |
  |---|---|---|---|---|
  | D01 | key frame and clip, look; only the face may change | round 5 (film v17): `image-D01.21e3e805dec90691.png`, `video-D01.c9c5736e9846f2d4.mp4` | “D01李白大笑这个挺好的” [O180]; “Please go back and just fix the identity issue.” [O187] | 16 Dec |

- **Name the take** by version and file (or journal attempt), so a later round can pin it (Method step 7).
- **Add a row** when the owner approves a shot or a group in words, picks a version on a comparison page, or asks to
  go back to one. **Before any fix,** check the shots it touches; a locked shot changes only on the owner's yes, and
  only in what the note names.
- Not the site's "Lock as Golden Master" (16), which freezes a whole version against edits.
- **Tianmu's effective locks**, from the owner's words: the fairyland D01–D09 (back to the original frames [O144],
  picks agreed [O148], then “Existing one is very good.” [O199]); the other chapters while the dream was reworked
  (“As I said, the other chapters are mostly good.” [O135]); D01's laugh [O180]; C09's earlier scale (“原来这个比例就
  挺好” [O176, O177]); the reverted key frames B04 [O044] and C10 [O049]. Both regressions the owner caught touched
  the fairyland: round 6 redrew D01's whole frame [O187], and round 7 drew a new E01 frame in a new look [O199].

## The round report

One message to the owner per round, short, in this order. Tianmu's round 7 report (16 Dec 22:58) had most of it.
Write in English and quote the owner's Chinese as written. In Tianmu the owner wrote Chinese, English or both in one
note; Claude replied in English throughout, and the owner never asked for another language.

1. **What to watch:** the version and the render (for example "film v19, 692.2 s, 16,613 frames"), and any previews.
2. **Per note:** the note in a few words; what you found (the cause); what you changed; where to see it (version, shot,
   time into the shot). Mark what the owner has not yet seen or heard as "fixed; not verified by you" (Tianmu: five
   sound items [OWN-212]).
3. **Per retake:** the route that made it and its known weakness (rule 12).
4. **Noticed, not changed:** what you saw that no note asked for, each with options and a price. None of it is done
   without a yes.
5. **Spend:** the round's total from the journal (estimates unless reconciled), against the cap.
6. **Saved:** both version numbers and each verify's last line ("every object is in the bucket as recorded, byte for
   byte"; Tianmu's save driver printed its own "VERIFY: 2 versions, 0 with problems"); if not yet saved, why,
   and what you need from the owner (Tianmu: a fresh storage token).
7. **Still open:** what is left, the items the owner parked, and any question for the owner, one line each.

## Rules

1. **Diagnose every note before fixing it, and fix causes.**
   - Why: one cause usually explains several notes, and a shot fixed without its cause comes back.
   - Evidence: the 31 notes of O119/O120 traced to about 8 causes: no reference image on most Li Bai shots; the cap
     never specified; a youthful reference text; P07, P08 and F05 made by the local 2.5D renderer with LivePortrait,
     not Omni; cuts hidden inside clips (B06 at 10.67 s, frame 5620; C01 at 10.5 s, frame 7344; F01 at 10.0 s,
     frame 13838); music briefs that fought the picture (M5 "joyful… folk dance" at 96 bpm; M7 war drums at 132 bpm);
     music ducked about 13.7 dB under every line.
2. **The owner's notes are a sample.** Build checks that catch each class without them.
   - Evidence: O121 led to the every-frame audit (273 issues: 14 blocker, 140 major, 119 minor) and to
     `studio/qc.py`. See 13.
3. **Change only what the note names. Protect approved work.**
   - Why: a broad fix changes things the owner liked, and the owner has to fight to get them back.
   - Evidence: “As I said, the other chapters are mostly good.” [O135]; “This is your most recent D01? This is way
     worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.”
     [O187]; “Why are you modifying the 仙境scene? Existing one is very good.” [O199]. 仙境 (xianjing) is the dream
     fairyland chapter, D01–D09.
   - Fix used: D01 went back to round 5's image and video attempts, pinned in `production.json`, with only the face
     retouched. The new E01 frame was dropped; E01 now starts on D09's own last frame with a hard cut.
   - Keep a lock list of approved shots (see "The lock list"). Changing a locked shot needs the owner's yes.
4. **"Meet the earlier version halfway" is not licence to rewrite the look.**
   - Evidence: the owner asked for a freer, more wondrous dream (“可以更加瑰丽雄奇” [O126], 瑰丽雄奇 = magnificent and
     awe-inspiring; [O128], [O129]), each time “跟之前那个版本中和一下” (meet the earlier version halfway). Claude
     rewrote the chapter's look line ("celestial"). Mean saturation rose about 1.8× (D02 32→89, D07 45→106). The owner:
     “Color is too saturated, and the scenes are not as aesthetically pleasing.” [O131]
   - Fix: measure the side effects (saturation, sharpness, identity) before showing anything.
5. **When the owner prefers an earlier version, go back to it.**
   - Evidence: “GPT B04 - I prefer the early version, please revert.” [O044]; “I still like the previous version
     better. Can you revert and just remove the stone lions?” [O049]; “我还是喜欢原版的梦境” (I still prefer the
     original dream) [O144]. The fairyland went back to the v14 frames: D01/D03/D09 edited (Li Bai only) and
     sharpened, D02 and D04–D07 the originals, D08 regenerated. The owner: “I like your recommendations, agree with
     all of them.” [O148]
6. **Price it, start it, report it.**
   - Evidence: a budget question with three options (up to $100, up to $60, free fixes only) went unanswered. The
     owner then wrote “Price the paid retakes and ask for approval --> I approve all the budget needs. Don't worry
     about budget.” [O124]. Under it, budget caps were raised (16:08: total $350 → $450; round 7: fal $250 → $400,
     total $450 → $600), and the round 7 fixes started at 20:13 without waiting for the answer to "start now?".
   - Still log every request's cost in the journal and the round log.
7. **Answer quick questions at once.**
   - Evidence: O165 and O166 (19:22–19:23: are v16's clips saved? can the film be rebuilt?) got a holding reply and
     were answered at 23:09, about 3.75 h later. Earlier: “Why does the simple ask of adding multiple model support
     take so long to execute? What were you doing this whole time?” [O016]
   - Keep an open-questions list and clear it before you go back to long work.
8. **Correct a wrong claim at once, and check before claiming.**
   - Evidence: asked “What is the the intermediate full cuts?” [O161], Claude said the edit5 cut was in v16. At 17:02,
     checking the owner's next question [O162], it found v16 held no cut at all (the store's slug bug), and corrected
     itself at 17:11, about 40 minutes after the wrong claim (16:31).
   - Answer storage questions from `python -m studio.store show <area>/<id>@N --files`, not from memory.
9. **Follow the owner's order of work.**
   - Evidence: “Let's focus on the visual aspects right now, and then the voiceover and score?” [O164]. Sound was
     parked; its open items stayed in ROUNDS.md "Still to do".
10. **Push back with reasons when it helps the film; then accept the answer.**
    - Evidence: on F05 the owner invited it (“feel free to反驳我，maybe李白就是这么销魂。。。” [O120]); Claude agreed in
      part (calm voice-over close-up; B12 keeps the one big gesture). On rewriting stored data, Claude advised
      against it and the owner said “Keep as is” [O090].
11. **Don't add steps the owner did not ask for.**
    - Evidence: asked only whether a face edit leaves artifacts [O145], Claude started a segmentation composite. The
      owner: “Stop, don't do segmentation please” [O147]. After “I see, let's ignore the issue. Don't implement any
      fixes.” [O093], revert the branch so nothing slips into a later merge.
12. **Tell the owner what made each shot.**
    - Evidence: “Oh I didn't realize some of them are from seedance. What's the rationale? Omni cannot do a good job
      for those scenes?” [O198]. Show the route per shot, and its known weakness (Seedance keeps about half the
      detail Omni keeps), in the review tool and the round report.
13. **Read "Merge to main" narrowly when only part was approved.**
    - Evidence: “Merge to main” [O205] came after approval of the 12-hour token change only, so only that commit was
      cherry-picked. The other 19 commits were listed with a recommendation [O206], and merged on “Merge all to
      main” [O207].
14. **Know which cut the owner is watching, and save each cut at once.** A finding fixed in an unsaved cut is not
    fixed for the owner (the B08 tooth was found by the audit about 40 minutes before the owner flagged it [O191]).
15. **Write side-channel decisions down the same hour,** with the owner's words, in `decisions.md` [O123].

## Checks

On the loop itself:
- Every note has a row, a cause, a fix and a status, and names the cut where the fix can be seen.
- Before you show a fix, compare it with the last approved take: mean and 95th-percentile saturation, sharpness,
  SFace identity. Over the look-regression line in 13, "Bars": stop and show both.
- Before you say "saved", quote the `verify --download` line (for example "VERIFY: 2 versions, 0 with problems").
- At the end of each turn, the open-questions list is empty or each item has a reply.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| 31 owner notes on the first delivered film [O119, O120] | No automatic clip checks; no reference image on most Li Bai shots | Every-frame audit (9 reviewers), `studio/qc.py`, reference sheets | 273 issues found; key frames redrawn (87 images accepted) |
| The fairyland became oversaturated [O131] | Claude's new "celestial" look line, written for “瑰丽雄奇” | Seven-version comparison page, then back to the original frames [O144] | Picks agreed [O148] |
| Round 6 D01 "way worse than round 5's" [O187] | The face fix regenerated the whole key frame | Round 5's attempts pinned; face-only retouch | Fixed in v19; no further note |
| A new E01 frame changed the fairyland look [O199] | The continuity fix drew a new frame instead of using existing ones | Frame dropped; E01 starts on D09's last frame, hard cut | Fixed in v19 |
| P07's friend had Li Bai's face [O127] | The default "same man as the reference" line was sent on a shot where Li Bai is seen from behind | Per-shot `ref_lead`; lookalike rule in the key-frame brief | Then “有点像外国人” [O189]; fixed in v19 |
| O165/O166 waited about 3.75 h | Lost under the lip-sync work | Answered at 23:09, in the reply to O202 | Rule 7 |
| "edit5 is in v16" was wrong [O161] | Answered from memory; the store had skipped the cut (slug bug) | Corrected; store fixed (`530cf1d`); v17 carries its cut | Rule 8 |
| The owner reviewed v17 while v18 existed | The storage token had expired, so v18 could not be saved | Saved v18 at once when the token came [O186] | Rule 14 |
| Segmentation started unasked [O147] | An extra technique beyond the question | Stopped; a whole-frame resize and light sharpen instead | No compositing anywhere |
| The goal looked untracked [O122] | No acknowledgement in words | Acknowledged at 10:05 | The Stop hook outlived the pause (open) |

<!-- media: id=d01-back-to-r5 kind=stills shot=D01 before="film v18 +6.17s" after="film v19 +6.17s" caption="D01: round 6's ornate redraw, then round 5's take with only the face fixed" -->
*Media:* [Before · film v18 · D01 +6.2 s](../media/gen/d01-back-to-r5-before.jpg) · [After · film v19 · D01 +6.2 s](../media/gen/d01-back-to-r5-after.jpg) — D01: round 6's ornate redraw, then round 5's take with only the face fixed <!-- media-links -->
<!-- media: id=o187-d01 kind=owner-picture file=p85_5497c93701ed.webp caption="O187: the round 6 D01 the owner called ornate and saturated" -->
*Media:* [the owner's picture p85](../media/owner/p85_5497c93701ed.webp) — O187: the round 6 D01 the owner called ornate and saturated <!-- media-links -->
<!-- media: id=o199-e01 kind=owner-picture file=p96_1278e61b8c3f.webp caption="O199: the redrawn E01 frame (dropped)" -->
*Media:* [the owner's picture p96](../media/owner/p96_1278e61b8c3f.webp) — O199: the redrawn E01 frame (dropped) <!-- media-links -->

## Cost and time

- **Owner time per batch:** 21 + 10 notes in 9 minutes (08:38–08:47); 26 notes in 40 minutes (19:23–20:12).
- **Diagnosis:** 08:39–08:57 for the 31 notes. The audit reported at 09:33–09:40, about 30 minutes after O121.
- **From notes to a saved cut:** round 7's notes arrived 19:23–20:12, fixes started 20:13, the cut was ready by
  about 22:44, and v19 was saved at 23:37 once the token was refreshed.
- **Money (journal estimates; providers' bills not confirmed):** v15 key frames and sheets $10.58 on fal (158
  requests); snapshot at 16:36: $226.19 (fal $145.54, Gemini $80.65); round 6 $63.11; round 7 about $68 charged;
  all rounds $374.86 over 443 requests.

## Owner preference catalogue

Every taste call and standing rule the owner gave, word for word. Apply the first group to any film. The second
group are Tianmu decisions: apply them only where a film raises the same question.

### Rules for any film

**Look and realism**
- “photorealistic CGI (human, scenery, etc.), cinematic lighting, and traditional Chinese orchestral scoring”
  [O001]
- “some of the GPT-2.6 images seems TOO ornament / flamboyant.” [O036]
- “GPT B10 - B12b looks too ornate / over-exposed again, and I actually preferred the NB 3 visual effect.” [O040]
- “For GPT A04 - A08, I think the scenes, mountains are less photorealistic than the NB counterpart.” [O041]
- “the shadow of the moon in the cup looks perfectly round, which is against the physics” [O042]
- “Color is too saturated, and the scenes are not as aesthetically pleasing.” [O131]
- “It's so ornated and saturated.” [O187]
- “Some colour drift is fine.” [O133] (said of a regeneration offered as a third version)
- “C07这个人有点动漫感，得画的更写实。” (looks like anime; draw it more real) [O119]
- “这个烟霞一眼就是AI generated。写实一点。” (this rosy mist looks AI-made at a glance) [O120]
- “C07人有点飘在背景上 … 雨水得更真实一些。” (he floats on the background; the rain must look real) [O175]
- “屋顶的雨水滴的有点假了” (the eave drip looks fake) [O193]
- “背景人物有点假，远处的皇帝是无脸人？… 人像Photoshop到背景上去的。” (fake extras, a faceless emperor, a figure
  pasted on the background) [O195]
- “这有点模糊” (this is a bit blurry) [O192]

**Extras and other people**
- “Visual flaws with the small persons in the 亭子, making it obvious that the film is AI generated.” [O119]
  (亭子, tingzi, the pavilion)
- “the retake version has identical human face which is absurd” [O039]
- “D07 (human face look a bit AI generated)” [O042]
- “这神仙们看着像木头人，而且一动不动的，怪瘆人” (the immortals look like wooden dolls and don't move; creepy) [O181]
- “这个友人看着有点像外国人 有点出戏” (the friend looks foreign; it breaks the spell) [O189]

**The picture must follow the text, and the period**
- “some of them don't follow the prompt (e.g., prompt does not contain human but generated images do...)” [O036]
- “this line is meant for exaggeration, and I don't think it should be take literal” [O042]
- “龙去哪了？” (where is the dragon?) [O174]
- “唐代有玻璃吗？怎么能用玻璃碎展示呢。” (did the Tang have glass?) [O119]
- “古来万事东流水这里突然出现宫廷景象有点违和。” (a palace suddenly appears; it jars) [O120]
- “B12出来两个太阳。” (two suns) [O119]

**Characters: one face, one costume, the right mood**
- “Yet in the immediate next scene, it looks like a different person.” [O119], and the same for C04, C08, D01, E02,
  E05, C01, F03 [O119, O120, O173, O185]
- “P07这个敬酒的是友人吗？跟李白撞脸了？” (is the toasting man the friend? he has Li Bai's face) [O127]
- “Li Bai is wearing a hat, and immediately next scene, he's not wearing a hat.” [O119]
- “要带的话前后两个scene都得带吧。总之要consitent / coherent。” (if he wears it, both scenes must) [O119]
- “需要跟梦境里李白的心境对应好。” (the pose must match his state of mind in the dream) [O170]
- “不要这么drama好不好。” (less drama, please) [O120]
- Research costume by axes: “符合时代特征，李白当时的处境，和现实vs.梦境，在不同场合(朝堂 vs. 和友人相聚 vs. 别的场景)”
  (the period, his situation, reality vs dream, the occasion) [O141]

**Continuity and the edit**
- “B06结尾和B07衔接的时候有glitch/突然的scene的abrupt change。” [O119]
- “D09和E01过度这里不自然，感觉又返回去播放了一小段D09。” (the cut replays part of D09) [O119]
- “F06李白突然就变大了” (he suddenly gets bigger) [O120]
- “F07咋有两个酒壶。” (why two wine gourds?) [O120]
- “C09b and C10 should be consistent? One is no stone lion, but in C10 it suddenly appears?” [O047]
- “P06和P07这是同一个亭子吗？” (is this the same pavilion?) [O190]
- “谢公屐这里抽掉了一根木板，后面的scene就应该只有一个木板对吧？” (after one clog tooth is pulled, later shots show
  one) [O191]

**Motion and lip sync**
- “敬酒的scene是frozen的。” (the toast is frozen) [O119]
- “D06b (GPT) is a good flag of too little motion, can we fix?” [O045]
- “D06 is too dramatic of a change.” [O046]
- “这motion是啥，龟派气功吗？！” (what is this move, a Kamehameha?) [O179]
- “留别这个场景 realism可以再加强一些，包括motion的自然程度” (more realism, including natural motion) [O184]
- “Visual flaw: The lipsync is still far from realistic” [O167]; the owner knows good sync is possible: “但是仙境D09
  那个scene李白的lip sync就很好 … 所以理论上我们是可以做好lip sync的。” [O119]

**Sound**
- “怎么突然欢快起来了。” (why does the score suddenly turn cheerful?) [O119]
- “别用太现代的音乐？” (no music that sounds too modern) [O120]; “M10音乐配的不好。太现代了。” [O120]
- “总体来说音乐声音忽大忽小。朗诵的时候就忽然变小了。有办法更自然的解决这个问题吗？” (the music jumps in level and
  drops under the recitation) [O120]

**Process and communication**
- Review key frames before the film: “can you first show me ALL the scene key frames for me to review?” [O035]
- Find the issues yourself: [O121] (quoted in 13).
- Budget: [O124] (rule 6).
- Scope: [O135], [O187], [O199] (rule 3).
- Pick by quality where no face is involved: “无李白的这几张就根据quality挑选更好的一张吧” [O146]
- Offer the alternatives: “maybe add a 3rd version with re-generation.” [O133]; “We can have 3 versions: Gemini
  Omni 1.2 Flash, Seedance 2.5, OmniHuman.” [O169]
- Prefer the simpler route: “Why don't we just use Omni to narrate, and then feed the sound into Omni again to get
  lipsync” [O201]
- Visuals first: [O164]. Pause: [O188]. No unasked fixes: [O093], [O147].
- Speed and status: [O016]; “What are you working on right now?” [O197]
- Merging: “Merge to main” is the owner's call each time [O005, O018, O066, O085, O106, O116, O118, O205, O207].

**Records** (see 15)
- “I also want our complete edit histories saved as previous separate versions in Google Cloud with proper folder
  structure and names, together with the rationale of the edits.” [O050]
- “Don't forget about the exact prompt used for each image, and the prompt editing/ modifications we did, together
  with rationales.” [O051]
- “Before clip generation, Please remember to save our new scene keyframes, new prompts, etc. (and everything else)
  to a new version in the bucket. Basically a complete record / backup of what we've worked on so far in Google
  Cloud.” [O149]
- “Have you regularly documented your findings in each round and the fix we did and the artifacts to the Google
  Cloud? Otherwise the record will be lost after compatifying.” [O154]
- “Are you able to retrieve and save all the previous rounds of checkpoints, round notes, fix log, verdicts, and new
  clips to Google Cloud as well?” [O155]
- “REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in every iteration to
  Google Cloud.” [O156]
- “Why is there no rendering of each version of the film?” [O162]
- Readable story and prompts beside the machine records: “Which files are the stories and prompts?” [O011] → “Yes”
  [O012]

**The studio tool: minimal and professional**
- “Think about what a real film studio does. We should build an "AI native web app" of whatever softwares, tools,
  IDEs, UIs, visualizations they use in their flow.” [O069]; “I'm talking about professional Hollywood grade film
  studios.” [O070]
- “Make sure to balance simplicity / minimalism, don't make the tool overcomplicate / too steep of a learning curve
  / not useable.” [O072]
- Follow the pipeline's order (story, character sheets, key frames and prompts, clips, the full film), and make
  clear what each text file is for [O094].
- “anything that can be simplified / reorganized with no loss of information?” [O099]
- “Imagine you're Steven Spielberg using the tool and review critically the experiences of using the product /
  interface.” [O100]
- “It'd be great if here we have a 卷轴一样的 image preview，这样我知道我navigate到的是哪个scene。” (a handscroll-like
  strip of thumbnails, so I know which scene I'm on) [O103]
- “The bottom review pannel is duplicate to the Verdict pannel?” [O104]
- “don't complicate the UI if their function can already be achieved without them.” [O105]
- “Use your aesthetic judgement” [O109]
- “This is even worse NVM revert 2 versions back, before i ask about the transparent scroll bar.” [O111]
- “Automatically show either the Render tab or the Animatic tab based on the existence of the clip.” [O113]
- “What is the purpose of the sound render tab? I can just listen to the sound by playing the video itself.” [O114]
- Remove the frame marks; a larger screen helps review [O115].
- “Hmm I still prefer the review bar to the right of the screen” [O117]

### Tianmu decisions

- **Li Bai's age and mood:** “李白写梦游天姥吟留别的时候43-44岁了。… 不要把他画的这么踌躇满志好不好。李白的形象可不可以
  多参考一下这张经典画像，就照着这个形象变成真人吧。” (he was 43–44; don't draw him so full of ambition; make the classic
  portrait real) [O119]. The side chat agreed: about 44, 失意而不失傲骨 (disappointed but still proud) [O123].
- **The cap rule:** “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻，就像原版仙境那样，正好是“不为礼法所拘”的李白。”
  (in real scenes, court, the Donglu pavilion and the farewell, he wears the 幞头, futou, the soft black official's
  cap; in the dream, from sleep to waking, his 发髻, topknot, shows) [O143]. Research agreed.
- **The fairyland:** first “可以更加瑰丽雄奇” [O126] and “这是“五花马，千金裘，呼儿将出换美酒，与尔同消万古愁”的李白” (this is
  the Li Bai of 将进酒, Bring in the Wine) [O128]; dream scenes “可以夸张一些的 … 不用完全写实” (may be exaggerated,
  need not be fully real) [O129]. Then back to the original frames [O144], and finally “Existing one is very good.”
  [O199].
- **The edits:** swap the cap too when editing [O136]; pick by quality where Li Bai is absent [O146].
- **One scene in Donglu:** a title card “两年后　东鲁” (two years later, Donglu) before P06; P06 and P07 one autumn
  pavilion scene with seven friends [O123].
- **F05:** not drama; B12 keeps the one big gesture [O120, O123].
- **D01:** “D01李白大笑这个挺好的” (the laugh is good), but fix the identity [O180].
- **C09:** reshoot with Li Bai larger, “原来这个比例就挺好” (the earlier scale was good) [O176, O177].
- **B03–B05:** a relaxed drift, not a Superman flight [O170].
- **Earlier GPT key-frame rounds:** D04's identical faces and D01's over-exposure [O039]; revert B04 [O044]; revert
  C10 and remove the stone lions [O049].
- **Lip sync:** compare Omni, Seedance 2.5 and OmniHuman [O169]; Omni was chosen.

## Pointers

- Round logs and decisions: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`,
  `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md`,
  `store://experiments/tianmu_full_gpt-image-2.6@20/notes/owner_notes_r7.md`.
- The owner's messages: `case/appendix/owner-voice.md`. The issue ledger: OWN-201 to OWN-285.
- The comparison pages and the review evidence: `store://experiments/tianmu_retake_review@5/README.md`.
- Related files: 13 (automatic checks and audits), 15 (storage and records), 17 (operations).
