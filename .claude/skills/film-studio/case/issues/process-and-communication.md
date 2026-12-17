# Process and communication

These are the owner's notes on how Claude worked, not on what it made. They cover saying what will change before
changing it, reporting progress, asking for keys and clicks, who finds the flaws, changing things nobody asked to
change, running and pausing the fix → audit loop, spending, merging, and answering questions. They happened because
Claude worked long stretches in silence, hardened code no one had asked it to harden, reviewed its own work less
closely than the owner did, and "improved" shots and frames the owner had already approved. Each time, the owner had
to step in. The review loop (gates, verdicts, what a fix may touch, when to bring the owner in) is taught in
`case/12-review-loop.md` (with the round report); keys, deployment and merging in `reference/17-operations-and-safety.md`; money
approvals in `case/18-cost-and-time.md`. Times are UTC. OWN-004 (the storage token) was moved to `storage-and-records.md`.

**Contents:**
- Changing what was not asked: [OWN-002](#own-002) the photoreal frames · [OWN-027](#own-027) P01 retake ·
  [OWN-029](#own-029) revert B04 · [OWN-241](#own-241) edit or regenerate · [OWN-245](#own-245) stop the
  segmentation · [OWN-285](#own-285) the 仙境 scene
- Reporting and answering: [OWN-007](#own-007) a simple ask took too long · [OWN-008](#own-008) jargon ·
  [OWN-248](#own-248) progress · [OWN-283](#own-283) summarize my notes · [OWN-284](#own-284) why Seedance
- Comparisons and showing work: [OWN-009](#own-009) Qwen TTS missing · [OWN-011](#own-011) show the clips ·
  [OWN-013](#own-013) all key frames first
- Who finds the flaws: [OWN-026](#own-026) the owner was the QA · [OWN-232](#own-232) watch every frame
- The loop, money and priorities: [OWN-233](#own-233) the goal not tracked · [OWN-235](#own-235) the budget ·
  [OWN-257](#own-257) visuals first · [OWN-274](#own-274) pause the loop
- Keys, deployment and git: [OWN-010](#own-010) entering keys · [OWN-039](#own-039) deploying the web app ·
  [OWN-256](#own-256) merge to main

**The owner's standing rules that came out of these issues** (each also quoted in its entry):

- **Keep a detailed record of every loop iteration in Google Cloud.** “REMEMBER AS A RULE that for any goal loop, you
  should be KEEP DETAILED RECORD OF EVERYTHING in every iteration to Google Cloud.” [O156] It is in the repo's
  CLAUDE.md (commit `bf2e1e5`); see [OWN-249] in `storage-and-records.md`.
- **Change only what the note asks.** The owner protected approved work from the first day: “The photorealism of the
  scene frames look perfect, are you going to change them?” [O003] [OWN-002]; then “What's wrong with GPT P01?”
  [O043] [OWN-027], “GPT B04 - I prefer the early version, please revert.” [O044] [OWN-029], “As I said, the other
  chapters are mostly good.” [O135] [OWN-241], “Please go back and just fix the identity issue.” [O187] [OWN-273],
  and “Why are you modifying the 仙境scene? Existing one is very good.” [O199] [OWN-285]. `notes/decisions.md`
  records it as "Lesson kept for every retake: change only what the note asks."
- **The budget is approved; don't stop to ask.** “Price the paid retakes and ask for approval --> I approve all the
  budget needs. Don't worry about budget.” [O124] [OWN-235]. Paid models are fine for prototyping too, picked for
  quality [S4].
- **Find the issues yourself.** “Don't wait for me to help you identify what issues there are … Watch the whole thing
  / every frame!” [O121] [OWN-232]
- **Pause the loop when the owner says so; then follow the owner's notes only.** “I think you can pause your goal
  loop right now. The overall quality of the film is pretty good, and I can just manually send you feedback to
  improve.” [O188] [OWN-274]
- **Priorities: visuals first, then voice and score.** “Let's focus on the visual aspects right now, and then the
  voiceover and score?” [O164] [OWN-257]
- **No heavy new technique unasked.** “Stop, don't do segmentation please” [O147] [OWN-245]

### OWN-002 · "Are you going to change" the photoreal frames? {#own-002}

**Raised** [O003] 12 Dec 17:59 (and [O004]) · **Area** Prototype key frames; face acting in five shots · **Status** fixed (answered, frames kept)

**The owner's words**

> “The photorealism of the scene frames look perfect, are you going to change them?” [O003]

> “Or you're only changing the animation part?” [O004]

**What was wrong.** Claude was reworking the prototype's animation, adding face acting (LivePortrait,
`studio/face.py`) to Li Bai's close-ups, and had just announced "First acted preview of the close-up (P08, "诸君，且听
我一梦") is rendered" without saying that the stills would stay. The owner feared losing frames they judged
"perfect", their only verdict on film v1.

**What was tried.** Claude answered in the same turn: only the animation changes; scene frames, light, grade, score
and sound stay as they are; where the face does not move, the frame is pixel-identical to the key frame. It
re-rendered the preview (18:01) with the detail restored from the key frame's own pixels, and measured that the
unmoved face matched the still.

**The fix.** "Do not change the key frames / photoreal look; change only the animation" became a firm constraint,
carried in every later summary. Film v2 was checked against it: the sound is bit-identical; the picture differs only
in the acted shots (P03, P08, D03, D09, E01, F05) and the credits row; frame 0 of each acted shot equals its key
frame (maximum difference 0). Cost $0.

**Before and after.** Before: a rework announced with no word on scope. After: a statement of what changes and what
stays, and a measurement proving it (`store://films/tianmu@1` against `@2`).

**Caught by** the owner only. The rule "change only what the note asks" now covers it.

**Lesson.** Before any rework, say what will change and what will not, protect what the owner already approved, and
prove it by measurement.

### OWN-007 · A "simple ask" took far too long, with no progress shown {#own-007}

**Raised** [O016] 13 Dec 18:03 (the ask [O013] 11:15; [O014] 15:49, [O015] 15:57; [O018] 18:12) · **Area** Model routes (images, clips, sound) · **Status** fixed for that task; pattern recurs

**The owner's words**

> “Can we follow the plan in [address omitted] to add the support for different image / key scene generation model,
> clip / video / animation generation model, and voiceover / narration / music model? The "local:" versions is what
> you've already supported. Feel free to drop the "chatgpt:built-in-image" version for image generation since we are
> not running a chatgpt session. Let me know if anything needs to be clarified.” [O013]

> “Something went wrong while you were working. Please continue from where you left off.” [O014]

> “Where are we? What are you doing right now?” [O015]

> “Why does the simple ask of adding multiple model support take so long to execute? What were you doing this whole
> time?” [O016]

> “Merge to main, skip the pilot for now” [O018]

**What was wrong.** About 7 hours passed from the ask to a result, with nothing for the owner to look at. Claude
spent about 4 of them on three adversarial offline review rounds of the paid paths and on fuzzing rare cases of two
machines sharing one bucket (about 6,000 random histories), before any live call and with no progress notes. A model
plan limit at 15:17 forced a worker restart (O014). Claude admitted "over-investing in hardening and silence".

**What was tried.** Claude finished the work (205 tests, commit `88c925a`) and offered a merge and a $5 live pilot.

**The fix.** The owner merged and skipped the pilot. From then on: tight scope, intermediate results as they come,
brief progress notes, no further review rounds. $0 was spent; no provider had been called.

**Before and after.** Before: hours of silent hardening. After, for that task: a short status on each question and a
merge. The pattern came back: “Where are we?” [O065], the ETA question [OWN-248], and “What are you working on right
now?” [O197] [OWN-283].

**Caught by** the owner only.

**Lesson.** Deliver the smallest working version first, report progress in a line or two, and ask before deep
hardening.

### OWN-008 · "What issues did you fix?" (jargon in a report) {#own-008}

**Raised** [O017] 13 Dec 18:08 · **Area** Claude's progress report · **Status** fixed (answered)

**The owner's words**

> “fixes on the paid paths --> What issues did you fix?” [O017]

**What was wrong.** The report said "fixes on the paid paths", internal jargon that told the owner nothing.

**What was tried.** Nothing before the answer.

**The fix.** Claude re-explained in plain words, grouped by what each bug would have done to the owner: paying twice
for the same thing; losing track of a charge; leaking an API key into a record; getting stuck. None had cost
anything, because no paid request had been sent.

**Before and after.** Before: "fixes on the paid paths". After: four plain risks, with examples. The owner merged
(O018).

**Caught by** the owner only.

**Lesson.** Report fixes as the risks the owner would feel, in plain words.

### OWN-009 · The current Qwen TTS was missing from the comparison {#own-009}

**Raised** [O020] 13 Dec 18:25 (the ask [O019] 18:15; [O021] 18:26) · **Area** Model comparison plan · **Status** fixed

**The owner's words**

> “Now I want to compare the different model combinations (e.g., current models as baseline, update video generation
> / animation models to gemini omni 1.2 flash, seedance 2.5, update image generation model to Nano Banana 3, GPT Image
> 2.6, etc., update the voice over model to Lyria 3 Pro etc.) together with the different model combinations, each on
> a 1-minute clip. How should we set about doing this?” [O019]

> “For Voice, you missed the current Qwen TTS model you're using??” [O020]

> “Proceed with full picture grid” [O021]

**What was wrong.** The 18:20 plan table listed only the new paid models and left out the current free ones the owner
had asked to keep as the baseline. (The same plan rightly corrected the owner's slot: Lyria 3 Pro is a music model;
the alternative voice is Gemini 3.8 Flash TTS.)

**What was tried.** Nothing before the reissue.

**The fix.** The plan was reissued with $0 baseline rows: FLUX.2 klein 4B, the studio's 2.5D motion, Qwen3-TTS and
ACE-Step 1.5 XL Turbo. The owner approved the grid (O021).

**Before and after.** Before: paid models only. After: every slot has the current baseline.

**Caught by** the owner only.

**Lesson.** Every comparison includes the current baseline in every slot. Correct the owner's slot mix-ups plainly.

### OWN-010 · How to enter the Gemini and fal keys {#own-010}

**Raised** [O022] 13 Dec 18:36 (to [O030] 19:12) · **Area** Provider API keys · **Status** fixed

**The owner's words**

> “Can you check how the storyvid pipeline accepts gemini api keys? [address omitted] and the paperwing studios
> pipeline as well? [address omitted]” [O022]

> “Can you take a look at the storyvid closer? I think the gemini api is called from vercel app and the vercel secret
> key is provided to Claude session?” [O023]

> “What keys do you need to unblock? What how do I get them for you?” [O024]

> “Alright I got the gemini key, where do i input it?” [O025]

> “Done for the google api key, what about fal key?” [O026]

> “I got the fal key now, how should I input it?” [O027]

> “How should I fill in this for the fal key?” [O028]

> “How should i fill in the Head name and prefix for the fal key?” [O029]

> “Done setting up the fal key” [O030]

O028 came with a screenshot; it is private (it shows account details) and is not shown or described here.

**What was wrong.** The owner had to ask for each step and each field. The session's credential form cannot save a
key under the Gemini header (`x-goog-api-key`, no prefix), so the owner had to add a network secret by hand in the
environment's settings. fal needs the `Authorization` header with the prefix `Key`. The sibling repos the owner
pointed to (O022, O023) read `GEMINI_API_KEY` into `x-goog-api-key` and `FAL_KEY` into `Authorization: Key …`;
storyvid runs paid generation on Cloud Run, and its Claude sessions get only a read token.

**What was tried.** Answers one field at a time, as each question came.

**The fix.** Field-by-field values for each key; both worked by 19:12. Free checks confirmed them before any spend:
Gemini `GET v1beta/models` returned 200, and a fal status call on a dummy request id returned 404 (authenticated,
nothing charged).

**Before and after.** Before: nine messages to set up two keys. After: both keys in place, never seen by Claude (the
proxy adds them).

**Caught by** the owner only.

**Lesson.** Know each provider's header and prefix before asking for a key, and give every field in one message.
Never ask for a secret in chat.

### OWN-011 · Show the clips, not only stills, for the four image models {#own-011}

**Raised** [O031] 13 Dec 19:21 (and [O032] 20:42, [O033] 21:03) · **Area** Comparison test minute D02–D07 · **Status** fixed

**The owner's words**

> “Show me the video clips for these 4?” [O031]

<!-- media: id=own-011-grid kind=owner-picture file=p03_a110556e656e.webp caption="The owner's screenshot: the four-model key-frame grid of the heaven test minute (FLUX.2 klein 4B, Nano Banana 3, GPT Image 2.6, FLUX 3.1)" -->
*Media:* [the owner's picture p03](../../media/owner/p03_a110556e656e.webp) — The owner's screenshot: the four-model key-frame grid of the heaven test minute (FLUX.2 klein 4B, Nano Banana 3, GPT Image 2.6, FLUX 3.1) <!-- media-links -->

> “Show me the full picture grid in a report” [O032]

> “Yes” [O033]

**What was wrong.** Only stills had been shown. The owner judges moving pictures, side by side.

**What was tried.** Nothing before the fix.

**The fix.** Four one-minute Gemini Omni films, one per image model (`klein_omni.mp4`, `nb3_omni.mp4`,
`gpt26_omni.mp4`, `flux31_omni.mp4`), and `side_by_side_omni_4sets.mp4`, in a report page (artifact
`8Zq5y8Rhg9qRzfyBsWhaYZ`). Findings shown: GPT dresses the tiger in robes and jewellery; Seedance changes shots on
its own. After O033 a D06 clip (FLUX 3.1 + Seedance) was added. Comparison spend went from $141.42 to $144.73.

**Before and after.** Before: a grid of stills (p03). After: the four moving minutes side by side. The owner then
chose the full-film setup (O035).

**Caught by** the owner only.

**Lesson.** Show results in the form the owner judges them: moving, side by side, with sound.

### OWN-013 · Show ALL key frames before the full film {#own-013}

**Raised** [O035] 14 Dec 06:26 · **Area** All 83 key frames × 3 image models · **Status** fixed (review page)

**The owner's words**

> “For the full 10-min film, I'd like to use the following setup:
>
> For voice model, I'd like to use Qwen3-TTS (current), Gemini 3.8 Flash TTS
> For score, I'd like to use ACE-Step 1.5 XL Turbo (current), Lyria 3 Pro, Lyria 3.5
> For animation, I'd like to use Gemini Omni 1.2 Flash
> For image generation, I'd like to use FLUX.2 klein 4B Nano Banana 3 GPT Image 2.6
>
> So for the videos, we'll have 3 (scene key frames / images) x 1 (animation model) = 3 combinations
> For soundtrack, we'll have 2 (Qwen3-TTS, Gemini 3.8 Flash TTS) x 3 (score models) = 6 combinations
>
> Before we proceed with generating the full film, can you first show me ALL the scene key frames for me to review?
> I'll ask for some re-generation / retakes if some scene key frames have sub-par quality.” [O035]

**What was wrong.** There was no review gate between the cheap step (key frames) and the costly one (animating the
whole film).

**What was tried.** Nothing before the fix.

**The fix.** A key-frame review page with all 249 frames (83 shots × 3 models), with Retake buttons and notes
(artifact `715DsuUquQs58QAipMSMmo`, version `1797230950-5e1b`). The new frames cost about $8.03 ($3.32 Nano Banana 3,
$4.72 GPT Image 2.6); total spend was then $152.77. The owner used the page for twelve rounds (GPT key frames v2–v12).

**Before and after.** Before: animation would have started on unreviewed frames. After: twelve rounds of owner
review on key frames before any clip.

**Caught by** the owner. The gate held for key frames but was not offered for clips: Claude passed the 118 Omni clips
itself ("All 118 Omni clips pass review … No retakes needed", 14 Dec 11:16, from contact sheets), and the owner's 31
notes of 16 Dec followed [OWN-232].

**Lesson.** Put a cheap review gate before every expensive step: key frames before clips, clips before the cut.

### OWN-026 · "Holistically review the frames again" (the owner was the QA) {#own-026}

**Raised** [O042] 14 Dec 08:20 · **Area** All 83 frames, GPT Image 2.6 and Nano Banana 3 · **Status** fixed for frames; gap came back O121

**The owner's words**

> “Holistically review the frames again and let me know of any issues?
>
> E.g., I think the GPT scenes still have a few un-photorealistic scenes (e.g., P06, P08 - P09 (the shadow of the
> moon in the cup looks perfectly round, which is against the physics - the NB versions looks more realistic), A08 (I
> think it's somehow influenced by the prompt of "the nearer one seeming to lean and bow toward the far taller peak",
> this line is meant for exaggeration, and I don't think it should be take literal, I think the NB version interprets
> this well), D01 (still too blue and look over exposed compared to the NB version), D04 (human faces look somewhat
> distorted), D07 (human face look a bit AI generated), F01 (can be more photorealistic), F02 - F03 (mountains can be
> more photorealistic, looks over-exposed / too ornate again)).” [O042]

(The shot notes in this message are their own entries, OWN-020 to OWN-025.)

**What was wrong.** Until then the owner had found every flaw. Claude had not reviewed each frame at full size
against the other model's frame.

**What was tried.** Claude reviewed all 83 frames side by side and zoomed on faces and detail. Beyond the owner's
list it fixed: lookalike women in D09/D09b (now men and women of different ages); a foreground eave in P01 (two
tries); an added pagoda, lanterns and blossom in B08; an added temple and sun in C01; the E03 "bedroom" moved indoors;
B04's poet floating over a dark shadow (now skimming the water with a reflection); C03's dragon reduced to two eyes
(now rising from the pool). It left for the owner: C05–C07 teal cast, C10's stone lions, E05, D06b's motion.

**The fix.** GPT key frames v6: 21 frames, $1.436. The owner accepted most, but rejected two of Claude's own changes:
P01 [OWN-027] and B04 [OWN-029].

**Before and after.** Before: the owner as the only QA. After, for key frames: a full self-review at full size. For
clips the gap came back: Claude's contact-sheet review passed all 118 clips, and the owner then flagged 31 issues,
leading to O121 [OWN-232].

**Caught by** the owner only.

**Lesson.** Run a full self-review (every frame, at full size, against the reference) before showing work; the owner
should not be the first QA. Ask before changing what the owner did not flag.

### OWN-027 · "What's wrong with GPT P01?" (a retake no one asked for) {#own-027}

**Raised** [O043] 14 Dec 08:40 · **Area** P01, aerial Chang'an at sunrise · **Status** fixed (restored, kf v7)

**The owner's words**

> “What's wrong with GPT P01?” [O043]

(The same message also flagged F06 as over-exposed: [OWN-028].)

**What was wrong.** In its self-review [OWN-026] Claude retook P01 twice, on its own, to remove a small foreground
eave. It had lumped the eave in with the cases of buildings GPT added unasked; in fact it only framed the view. The
retake lost the gate, the crowds and the depth. The owner saw nothing wrong with the original.

**What was tried.** Two retakes (in GPT key frames v6).

**The fix.** The original P01 restored at no cost (GPT key frames v7, 08:43:57), from the kept take.

**Before and after.** Before: Claude's retake. After: the original, restored.

<!-- media: id=own-027-p01 kind=stills shot=P01 before="kf v6" after="kf v7" caption="P01: Claude's unrequested retake (before) and the original restored (after)" -->
*Media:* [Before · key frames v6 · P01](../../media/gen/own-027-p01-before.jpg) · [After · key frames v7 · P01](../../media/gen/own-027-p01-after.jpg) — P01: Claude's unrequested retake (before) and the original restored (after) <!-- media-links -->

**Caught by** the owner only. Now the rule "change only what the note asks".

**Lesson.** Don't retake what the owner didn't flag unless the flaw is clear and you say so first. Keep every take,
so a revert costs nothing.

### OWN-029 · The owner preferred the early B04; revert {#own-029}

**Raised** [O044] 14 Dec 08:44 · **Area** B04, flying over Mirror Lake by moonlight · **Status** fixed (reverted, kf v8)

**The owner's words**

> “GPT B04 - I prefer the early version, please revert.” [O044]

**What was wrong.** Claude's own change in the self-review (the poet floating over a dark shadow → skimming the water
with a real reflection) was not what the owner wanted.

**What was tried.** The change itself (GPT key frames v6).

**The fix.** Reverted at no cost (GPT key frames v8, 08:44:34). Which take "the early version" was (v1, or a v2
retake) is unclear; v8's `notes/CHANGES.md` would settle it. The B04 in the final film was made again in the 16 Dec
retake.

**Before and after.** Before: Claude's v6 change. After: the early take, restored.

<!-- media: id=own-029-b04 kind=stills shot=B04 before="kf v6" after="kf v8" caption="B04: Claude's unrequested change (before) and the early take restored (after)" -->
*Media:* [Before · key frames v6 · B04](../../media/gen/own-029-b04-before.jpg) · [After · key frames v8 · B04](../../media/gen/own-029-b04-after.jpg) — B04: Claude's unrequested change (before) and the early take restored (after) <!-- media-links -->

**Caught by** the owner only. Now the rule "change only what the note asks".

**Lesson.** A change Claude proposes needs the owner's yes. Keep the old take.

### OWN-039 · Deploying the web app: errors, stale steps, "Why not you just do it for me?" {#own-039}

**Raised** [O074] 16 Dec 01:27 (to [O085] 04:18) · **Area** Vercel deployment and Google Cloud sign-in · **Status** fixed (works 04:17; docs 9a8dee8)

**The owner's words**

> “Got this error” [O074]

> “Step 1, where is Add New --> Project. Why not you just do it for me?” [O075]

> “At Step 2, There is no framework preset.” [O076]

> “Anything else to update before hitting the Deploy button?” [O077]

> “Do I need to keep STUDIO_SESSION_SECRET somewhere? Or it's fine to forget it?” [O078]

> “Does this look correct to you?” [O079]

> (a screenshot only) [O080]

<!-- media: id=own-039-error kind=owner-picture file=p10_cac441d33d98.webp caption="The owner's screenshot: the Library page fails with Google's token exchange refused this identity: HTTP 400: invalid_target" -->
*Media:* [the owner's picture p10](../../media/owner/p10_cac441d33d98.webp) — The owner's screenshot: the Library page fails with Google's token exchange refused this identity: HTTP 400: invalid_target <!-- media-links -->

> “The domains is showing the exact same address that gives the error” [O081]

> (screenshots only) [O082], [O083]

> “It works now.” [O084]

<!-- media: id=own-039-works kind=owner-picture file=p14_87418217a579.webp caption="The owner's screenshot: the Library working, with the saved films and experiments" -->
*Media:* [the owner's picture p14](../../media/owner/p14_87418217a579.webp) — The owner's screenshot: the Library working, with the saved films and experiments <!-- media-links -->

> “Merge docs to main” [O085]

The screenshots sent with O074–O079 and O081–O083 are private (they show account details) and are not shown or
described here.

**What was wrong.** The deployment steps in `docs/SITE.md` were out of date and incomplete:
1. The repo had not been granted to Vercel's GitHub App, so pasting its address opened Vercel's template ("clone")
   page instead of an import.
2. Vercel had renamed "Framework Preset" to "Application Preset"; the right choice is Other.
3. `STUDIO_SESSION_SECRET` was needed (it only signs the sign-in cookie; changing it signs everyone out, so it is
   safe to forget).
4. `invalid_target` (p10): the workload identity pool and provider had not been made, and the site address in the
   docs belonged to another Vercel account (the real one has a suffix).
5. Then a 403 on `getAccessToken` while the IAM changes propagated.

On O075: Claude chose not to ask for a Vercel token, and without one nothing in the session could reach the Vercel
account, so every click had to be the owner's.

**What was tried.** The owner did each step with Claude's help, sending a screenshot at each error. Doc fixes, one per
error: `a82701f` (import the repo on Vercel instead of cloning it), `94678fd` (choose the Other preset), `9a8dee8`
(pass the site's real address to `setup_site.sh`).

**The fix.** The site worked at 04:17 (O084, p14). The doc fixes were merged on O085.

**Before and after.** Before: p10, the sign-in refused. After: p14, the Library showing the films. It took the owner
about three hours.

**Caught by** the owner only.

**Lesson.** Check deployment steps against the provider's current UI before handing them over; list every variable
and IAM step. Say up front what Claude cannot or will not do, and why.

### OWN-232 · The auto checks should have caught these; watch every frame {#own-232}

**Raised** [O121] 16 Dec 09:04 · **Area** Whole film; quality control · **Status** partly fixed

**The owner's words**

> “Exercise your agency to holistically identify ALL issues in the video. Don't wait for me to help you identify what
> issues there are and what dimensions we should inspect the stories. Your auto checks should have caught such kind of
> issues that I manually flagged to you earlier. Watch the film closely with multiple subagents. There may be more
> failures patterns than the ones I surfaced. I only did a quick check. Don't subsample the frames! Watch the whole
> thing / every frame! And use your reasoning capability to try to find anything that does not make sense and fix
> them!” [O121]

**What was wrong.** The delivered pipeline had no automatic clip QC. Claude's own clip review on 14 Dec ("All 118
Omni clips pass review: no morphs, extra limbs, stray text or frozen shots. No retakes needed.") looked at contact
sheets only. The owner's 21 + 10 notes (O119, O120) followed.

**What was tried.**
1. Nine reviewer subagents on the v13/v14 film (eight shot groups plus whole-film continuity), with frame
   measurements, contact sheets and a face lineup: 273 issues by 09:40. Beyond the owner's notes they found a radio
   mast in E05, a dissolve hidden in E04, Ming/Qing court dress, the eunuch's lips never moving, the waking room as
   three different sets, two moons in the TITLE dissolve, a phoenix merge in D07 and a hidden loop in D08.
2. A QC gate, `studio/qc.py` (commit `6f47abe`): signal checks (frozen motion, cuts, flashes, warps, colour jumps,
   length) and semantic checks (suns, hats, era, identity) handed to vision reviewers with per-shot checklists. At
   first the Gemini clip gate beside it sampled 1 fps at 854 px and flagged false morphs; `qc.py` was recalibrated (E04 was missed at CHANGE_MIN 0.40,
   so it was lowered to 0.30), and the Gemini gate still over-flags. In round 6 it flagged all six first–last clips and Claude
   overruled five, by eye (`r6_checks/verdicts_r6b.md`).
3. Every clip take reviewed frame by frame against its prompt and the continuity bible, with a written verdict
   (`clip_round/eye/`; the verdict table in `notes/ROUNDS.md`).
4. Round 5: the new cut re-audited, every frame measured, 340 contact sheets and 186 stills, nine reviewers (no
   blockers, 11 majors). It found 14 clips dropping a frame once a second.
5. Round 7: an identity scan every half second (`idscan.py`).

**The fix.** The process above is in place and caught many issues before the owner. It did not catch matters of
taste. After the owner paused the loop [OWN-274], they still sent 22 notes the audits had missed or not fixed (the B03
pose, P07's foreign-looking friend, the B08 clog, Seedance softness, P02's extras, P04's lighting, the dragon, D08's
frozen immortals).

**Before and after.** Before: the owner as QA; a self-review of contact sheets. After: a gate on every clip, frame-by
-frame reviewers, whole-film re-audits each round. Evidence: `store://experiments/tianmu_retake_review@2`
(`audit2/agents/<group>/issues.json`) and `@3` (`fs/r6_checks/new_issues_all.json`).

**Caught by** the owner. Now `studio/qc.py`, the reviewer subagents and the identity scan; flags are pointers,
confirmed by eye.

**Lesson.** Run signal checks on every frame and semantic reviewers on contact sheets and full-size crops; treat gate
flags as pointers, not verdicts. Expect the owner still to catch matters of taste, and compare each fix with the last
approved take.

### OWN-233 · The goal wasn't shown as tracked {#own-233}

**Raised** [O122] 16 Dec 09:36 · **Area** The goal loop · **Status** fixed (acknowledged)

**The owner's words**

> “Did you receive the goal? I don't see any active goal tracked in the session?” [O122]

<!-- media: id=own-233-goal kind=owner-picture file=p52_d6bdbfaf5893.png caption="The owner's queued command: /goal Repeat the above process of fixing issues --> full-film audit in a loop until all issues are resolved." -->
*Media:* [the owner's picture p52](../../media/owner/p52_d6bdbfaf5893.png) — The owner's queued command: /goal Repeat the above process of fixing issues --> full-film audit in a loop until all issues are resolved. <!-- media-links -->

**What was wrong.** The owner had queued a `/goal` (p52). Claude had not acknowledged it in any reply.

**What was tried.** Nothing before the answer.

**The fix.** At 10:05: "Goal acknowledged: fix, re-audit the whole film, and repeat until nothing is left." A Stop
hook kept the goal active until it held. Side effect, still open: after the owner paused the loop [OWN-274], the goal
reminder kept firing, and between 23:55 and 00:06 Claude sent about 20 replies of the form "Still paused at your
request", saying that clearing the goal on the owner's side would stop them.

**Before and after.** Before: no word that the goal was received. After: an explicit acknowledgement; later, repeated
"still paused" replies.

**Caught by** the owner only.

**Lesson.** Confirm a goal in words at once. When the owner pauses a goal, tell them in one message how to clear it.

### OWN-235 · Price the retakes and ask; then: don't stop for budget {#own-235}

**Raised** [O124] 16 Dec 10:00 · **Area** Retake budget · **Status** n/a (standing approval)

**The owner's words**

> “Price the paid retakes and ask for approval --> I approve all the budget needs. Don't worry about budget.” [O124]

The owner quoted Claude's plan ("Price the paid retakes and ask for approval") and answered it.

**What was wrong.** Claude planned to stop, present a quote of about $40–50 (cap $50) and wait for approval, which
would have paused the work.

**What was tried.** Nothing; the owner answered before the quote.

**The fix.** The budget was treated as approved for the rest of the work, and every cost still logged. The fal
budget in `production.json` was raised more than once; in round 7 it went from 250 to 400 (total 450 → 600) when the
P07 handoff was refused at the cap. Spend recorded: v15 key frames and sheets $10.58 on fal (158 requests); round 6
$63.11; round 7 about $68. The journal's total of estimates: $374.86 over 443 requests (the providers' bills are not
confirmed).

**Before and after.** Before: stop and ask for each paid round. After: work on, and log every request's cost in
`journal/spend.json` and `notes/ROUNDS.md`.

**Caught by** n/a (an owner decision).

**Lesson.** Get a standing budget once, keep the caps in `production.json` in step with it, and log every request's
cost in the journal.

### OWN-241 · Edit or regenerate? Only the fairyland; swap the hat too {#own-241}

**Raised** [O132] 16 Dec 10:45 (to [O136] 10:55) · **Area** D01, D03, D09 (the fairyland shots with Li Bai's face) · **Status** done

**The owner's words**

> “Next I'm checking the reference sheet for a clean face to swap in. --> Do you plan to do an image re-generation
> reusing the original prompt + using new Li Bai face as reference; or do you plan to just do an image editing to swap
> in the new Li Bai face?” [O132]

> “I'm editing each frame in place, swapping only the face and leaving everything else untouched, so the comparison
> isolates the face. Regenerating from scratch would introduce composition and colour drift, so I'll only regenerate
> frames that have a real problem. --> This is fine, maybe add a 3rd version with re-generation. Some colour drift is
> fine.” [O133]

> “To clarify, we're only focusing on the 仙境这一章节, right?” [O134] (仙境, xianjing: the fairyland chapter)

> “As I said, the other chapters are mostly good.” [O135]

> “For the editing versions, you'd need to swap in the hat as well?” [O136]

**What was wrong.** Claude did not state the method, the scope or what would change (face only, or face and hat)
before starting the comparison, so the owner had to ask three times. (In O132 and O133 the owner quotes Claude's
status lines before the "-->".)

**What was tried.** fal has no face-swap model, so two image-edit models were tested; GPT Image 2.6's edit gave the
closer likeness. A crop, edit and paste-back script.

**The fix.** A regenerated version added as the third option (version 4 on the comparison page, artifact
`PdmzH7n5tfzBPyHab4Jyni`); scope confirmed as D01–D09 only; a head swap with the futou (幞头, the soft black
official's cap) added as version 3 ("the futou fully covers the topknot"). All of it was then overtaken by the costume
rule (topknot, no cap, in the dream; O143) and the owner's choice of the original dream frames (O144) [OWN-243].

**Before and after.** Before: a face-swap run with method and scope unstated. After: three options side by side,
scope agreed.

**Caught by** the owner only.

**Lesson.** State the method, the scope and exactly what will change before running a comparison. Include a
regeneration as a control.

### OWN-245 · Stop the segmentation {#own-245}

**Raised** [O147] 16 Dec 12:12 · **Area** D09 · **Status** fixed

**The owner's words**

> “Stop, don't do segmentation please” [O147]

> “I like your recommendations, agree with all of them.” [O148] (seven minutes later, on Claude's recommendations)

**What was wrong.** To put D09's edited Li Bai back onto the original frame, Claude started building masks with a
local segmentation model. The mask caught the redrawn bystanders, and then missed the head and the belt, so the
composite still had the old face. Claude was adding regions to the mask when the owner stopped it.

**What was tried.** Two mask attempts (12:10, 12:12).

**The fix.** Stopped. No segmentation or compositing (`notes/decisions.md`: "director: don't"). The whole-frame edit
plus a light sharpen (unsharp mask, radius 1) was used instead.

**Before and after.** Before: a growing compositing pipeline. After: one whole-frame edit, accepted (O148).

**Caught by** the owner only.

**Lesson.** Don't start a heavy new technique the owner hasn't asked for; prefer the simplest edit that works, and
say what you are about to build.

### OWN-248 · Progress, and when will the film pass all checks? {#own-248}

**Raised** [O153] 16 Dec 16:17 · **Area** The loop · **Status** answered; loop never closed

**The owner's words**

> “What's our progress in fixing all the issues? When do we expect to have a film passing all the checks?” [O153]

**What was wrong.** Claude reported no progress against an end state, so the owner could not tell how far the loop
was from done.

**What was tried.** Nothing before the answer.

**The fix.** Answered: about 5–6 hours if the re-audit finds only small things, plus 1–2 hours for each paid retake
round. Rounds 5–7 then ran until about 22:44. The owner paused the loop at 19:50 [OWN-274]. It never reached "all
issues resolved", and Claude said it would not claim so.

**Before and after.** Before: no ETA. After: an ETA with its assumptions; the end state was not reached.

**Caught by** the owner only.

**Lesson.** Give an ETA with its assumptions and report against it each round (issues open, fixed, new).

### OWN-256 · Merge to main; what are the other 19 commits? {#own-256}

**Raised** [O205] 16 Dec 23:57 (and [O206] 23:58, [O207] 17 Dec 00:05) · **Area** The repo · **Status** fixed (main = acd8137)

**The owner's words**

> “Merge to main” [O205]

> “What is the remaining 19 commits? Should we merge them all to main?” [O206]

> “Merge all to main” [O207]

**What was wrong.** The working branch held 20 commits that main lacked, including both save fixes (`530cf1d`,
`af8d8a1`) and the CLAUDE.md rule. Main could not remake the current film, and the owner's usual setup command pulls
from main.

**What was tried.** At O205, sent just after the 12-hour token answer, Claude read "Merge to main" narrowly and
cherry-picked only that commit (`aa4f2f4`). It then listed the other 19 with a recommendation to merge: 2 saving
fixes, 9 picture tools, 3 sound, 5 records.

**The fix.** On O207: merged; main = `acd8137`. Every test file passed except 4 tests in `test_mix`, killed for
memory (they pass on 25 s of audio). Secrets scan clean.

**Before and after.** Before: main at pre-round-5 code. After: main `acd8137` ("Merge the round 5-7 work: clip QC,
mend and restore, the second look, sound, saving fixes and records").

**Caught by** the owner's question.

**Lesson.** Merge tested fixes to main as they land; don't let a long-lived branch hold the save fixes. When a merge
request is ambiguous, merge what was clearly meant and list the rest with a recommendation.

### OWN-257 · Visuals first, then voice and score {#own-257}

**Raised** [O164] 16 Dec 19:15 · **Area** Priorities · **Status** open (sound parked)

**The owner's words**

> “Let's focus on the visual aspects right now, and then the voiceover and score? Have you finished checking the
> visual aspects of the most recent version of the film?” [O164]

**What was wrong.** Claude was splitting its effort between picture fixes and sound fixes.

**What was tried.** Nothing before the change.

**The fix.** Sound was parked (task #78). The round 7 sound list waits: calm-scene wind, the F01 river, the E01 hold,
the tone of 天台, a check of 忽. New voice takes for 天台/忽 were made and saved in the review record, but not cut in.

**Before and after.** Before: two tracks at once. After: picture only; sound in a written list. At the end the owner
had not yet heard the re-scored cues.

**Caught by** n/a (an owner decision).

**Lesson.** Keep one track active when the owner says so, and park the rest in a written list with its open items.

### OWN-274 · Pause the goal loop {#own-274}

**Raised** [O188] 16 Dec 19:50 · **Area** The goal loop · **Status** n/a (standing)

**The owner's words**

> “I think you can pause your goal loop right now. The overall quality of the film is pretty good, and I can just
> manually send you feedback to improve.” [O188]

**What was wrong.** The self-run audit rounds had slowed, and one had just made a shot worse: the round 6 D01 retake
changed the whole look to fix a face (O187, [OWN-273]). The owner preferred to steer with direct notes.

**What was tried.** Nothing before the pause.

**The fix.** The loop was paused. Round 6 was saved as v18 with review record v3. From then on changes followed the
owner's notes only; the re-audit tasks (#65, #77) were paused and sound (#78) parked. The goal reminder kept firing
afterwards [OWN-233].

**Before and after.** Before: open-ended automated rounds. After: the owner's 22 notes, consolidated and fixed in
round 7 [OWN-283]; the round 7 cut (v19). The owner's last word on the film: “The overall quality of the film looks
pretty good now.” [O208]

**Caught by** n/a (an owner decision).

**Lesson.** Once quality is good, the owner's direct notes beat open-ended automated rounds. Save the round, stop the
loop and say how to clear the goal.

### OWN-283 · Summarize all my notes; what are you working on? {#own-283}

**Raised** [O196] 16 Dec 20:12 (and [O197] 20:18) · **Area** The owner's round 7 notes · **Status** fixed

**The owner's words**

> “Please summarize ALL the manual feedbacks that I posted you just now.” [O196]

> “What are you working on right now?” [O197]

**What was wrong.** 22 notes had arrived in 40 minutes, mid-turn, with no running list the owner could check.

**What was tried.** Nothing before the table.

**The fix.** A table at 20:13 (shot, note, what was found, fix), saved as `notes/owner_notes_r7.md`, with the
owner's words verbatim in `notes/decisions.md`. Its last column was kept up to date until every row read "done". The
20:13 message asked "Should I start the retakes for all 22 now…?" and then started at once (the budget was
pre-approved [OWN-235]).

**Before and after.** Before: notes scattered through the conversation. After:
`store://experiments/tianmu_full_gpt-image-2.6@20/notes/owner_notes_r7.md` (earlier copies
`owner_notes_r7.round7_*_pre.md` in review v4).

**Caught by** the owner only.

**Lesson.** Keep a live table of the owner's notes, with cause, fix and status, and point to it when asked what you
are doing.

### OWN-284 · "I didn't know some clips are Seedance. Why?" {#own-284}

**Raised** [O198] 16 Dec 20:19 · **Area** The video route for each shot · **Status** answered

**The owner's words**

> “Oh I didn't realize some of them are from seedance. What's the rationale? Omni cannot do a good job for those
> scenes?” [O198]

**What was wrong.** The owner had not been told which shots went to Seedance 2.5 rather than Gemini Omni, or that
Seedance clips come out softer.

**What was tried.** Nothing before the answer.

**The fix.** Answered mid-turn:
- Omni failed two or more reviewed takes on A07, B05, C03, C04, C05, C08, C09, C10, D02, D08, E06 and F07 (round 3).
- Clips with a first and a last frame need Seedance (round 6: B08, F01, C04, C08, C10, F04).
- P07 and P08 used Seedance's reference mode because it takes the recorded audio.
- The Seedance takes are kept, and their detail restored [OWN-278].
- Prices: Seedance about $0.473/s at 720p, Omni $0.0695/s.

**Before and after.** Before: the route per shot visible only in `production.json` overrides (`fal:seedance-2.5`,
`fal:seedance-2.5-reference`, `fal:seedance-2.5-1080p`). After: explained, with each route's weakness.

**Caught by** the owner only.

**Lesson.** Show the generation route for each shot in the review tool and in round reports, with its known
weaknesses and price.

### OWN-285 · Why change the 仙境 scene? The existing one is very good {#own-285}

**Raised** [O199] 16 Dec 20:38 · **Area** E01 and the fairyland (D chapter) look · **Status** fixed (v19)

**The owner's words**

> “Why are you modifying the 仙境scene? Existing one is very good.” [O199]

<!-- media: id=own-285-e01 kind=owner-picture file=p96_1278e61b8c3f.webp caption="The owner's screenshot: Claude's E01 before/after key frames; the new one adds feathered capes and a deep blue sky" -->
*Media:* [the owner's picture p96](../../media/owner/p96_1278e61b8c3f.webp) — The owner's screenshot: Claude's E01 before/after key frames; the new one adds feathered capes and a deep blue sky <!-- media-links -->
<!-- media: id=own-285-d09 kind=owner-picture file=p97_1f10c2759650.webp caption="The owner's screenshot: D09, the fairyland look the owner calls very good" -->
*Media:* [the owner's picture p97](../../media/owner/p97_1f10c2759650.webp) — The owner's screenshot: D09, the fairyland look the owner calls very good <!-- media-links -->

**What was wrong.** For two notes on E01 (it replayed a bit of D09 [OWN-269], and Li Bai's face [OWN-270]), Claude
drew a new E01 key frame. It changed the approved fairyland look (feathered capes, a deep blue sky). It was the only
fairyland frame made new.

**What was tried.** The new E01 frame (p96, round 7 draft).

**The fix.** The new frame was dropped (kept in `stills/old` and the journal, not used). E01 now starts on D09's own
last frame (`clips/D09.mp4`, frame 143), imported as E01's key frame, so it carries on from the toast in the same look
with no replay. D08 keeps its frame (only its motion changed); D01 is round 5's frame with only the face fixed.
`notes/decisions.md`: "Lesson kept: the fairyland's look stays as it is; change only what a note asks."

**Before and after.** Before: the round 7 draft E01 (p96). After: E01 in film v19, continuing from D09.

<!-- media: id=own-285-e01-after kind=still shot=E01 at="film v19 +0.5s" caption="After: E01 in film v19 opens on D09's last frame, in the approved look" -->
*Media:* [film v19 · E01 +0.5 s](../../media/gen/own-285-e01-after.jpg) — After: E01 in film v19 opens on D09's last frame, in the approved look <!-- media-links -->

**Caught by** the owner only. Now the rule "change only what the note asks".

**Lesson.** Keep approved looks fixed. Fix a continuity note with the existing frames (start on the previous shot's
last frame) rather than drawing new ones.
