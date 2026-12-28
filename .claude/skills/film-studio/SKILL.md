---
name: film-studio
description: Make, recut, audit and archive photoreal films of classical Chinese poems or stories with the cinema studio. Use for production planning, shot retakes, identity and motion continuity, narration, subtitle design, mix, review, prompt tracing and recovery. Includes the original Tianmu case and lessons from revising a finished cut in V29 R12–R27.
---

# Film studio: making photoreal poem films

> **Playbook, part 1.** Read this file and `checks.md` in full before you start. Together they hold the general
> method. Everything else is looked up when you need it.

**Starting from an existing cut?** Go to [Revising a finished poem film](case/21-recut.md).
Match the exact edition, record the requested changes and protect everything else. Watch the
passage at speed before choosing between a trim, a sound edit, a different take and a reshoot.
For a cloud edit, use the repository's `docs/CLOUD_EDIT.md` for setup, saves and recovery.

## How this skill is organised

| Layer | Where | What it holds | How to read it |
|---|---|---|---|
| Playbook | `SKILL.md` (this file) and `checks.md` | The method: the stages, what to decide, make and check at each, the hard limits and the lessons; every check, how to measure it and how to set its pass line | In full, first |
| Tools | `reference/`, and `eval_utils/` in the repository | How the studio's commands, storage, review web app and operations work (`reference/00-quickstart.md` has the commands in order); the check scripts and how to run them | The page for the step you are on |
| Case | `case/` | The original Tianmu production and a separate guide to its later recut | Start at [the case index](case/README.md) and read the relevant section |

Details in the case belong to Tianmu: its lead, its models, its prices, its scores. Take one when the reason it held
on Tianmu holds on your film. Models and prices are as of December 2026 and will change; check them again before you
plan.

## How to use this skill

Use it as a reference, not a procedure. It records what one film taught: what the code does, what each model can and
cannot do, what things cost and how long they took, what failed and why, and what the owner liked and disliked. The
aim is the film's quality; the route is yours. Where you have a better reason than the one given here, take your
route and say why in the round log. The owner, on answer keys built from an earlier, rule-shaped version of this
skill: "Maybe we should just use the skills as references for future implementation rather than hard requirement,
which may severely constraint an agent's capability / agency." [S4]

Only the hard limits are fixed: the owner's standing rules, and actions that cannot be undone or that leak secrets.

## Hard limits

1. **Keep a detailed record of every iteration in Google Cloud.** The owner's rule: "REMEMBER AS A RULE that for any
   goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in every iteration to Google Cloud." [O156]. Write the
   round log, keep old copies, save the work and the review record, run `verify --download` on both, and report the
   version numbers (`reference/15-storage-and-records.md`).
2. **Never let the RAM disk or the scratchpad be the only copy.** A container restart wiped Tianmu's working copy
   after round 7 was saved (17 Dec, about 00:19), and three more wiped this skill's working copy while it was written
   (`reference/17-operations-and-safety.md`, "Container restarts").
3. **Protect the approved cut.** Follow the current scope even during a wider review. A request to
   check all similar joins permits inspection. Change only what the owner authorized (lesson 7).
4. **Keep secrets out of everything.** Keys live as proxy secrets. Run the secrets scan before every commit, and
   commit nothing on the never-commit list; both are in `reference/17-operations-and-safety.md`, "The secrets scan".
5. **Never delete or overwrite anything in the bucket** (a version is an immutable snapshot,
   `reference/15-storage-and-records.md`), **and merge to main only on the owner's word, and only what was approved**
   [O205] (`reference/17-operations-and-safety.md`).

## The stages

The usual order, as the studio's commands run it. The code forces only part of it: the journal refuses a clip while
shot lengths are estimates, so the voice comes before the clips. The rest is what worked. For each stage: what to
decide, what to make, what to check (the checks themselves are in `checks.md`), what tends to go wrong, and where the
detail is. The commands are in `reference/00-quickstart.md`; Tianmu's cost and time per stage are in
`case/README.md`, "The stages as Tianmu ran them".

**0. Brief and spec.** Decide what the film must do, its length, and a spec for the lead (age, build, mood), dress by
scene, props, the look of each act and its emotional range, each with a reason drawn from research. Make `BRIEF.md`
and an estimate of cost and time. Check that every choice has a source or a reason. The owner judges the spec as
pictures at stages 4 and 5, not as questions (lesson 1). Detail: `reference/19-scaling-playbook.md`, "The spec to
work out before any key frame"; `case/18-cost-and-time.md`.

**1. Research and ground truth.** List the questions for each group of scenes: headwear, hair, robe, colour, belt,
shoes, hand props, age, mood, buildings, vessels, lights. Answer each from sources, ranked: primary texts quoted in
the original; dated objects and paintings; scholarship; encyclopedias only as leads. Never take another AI's answer
or a costume drama as evidence. Label each finding as documented, inferred from period rules, or a creative choice.
Make the research notes, the continuity bible, fixed prompt sentences for each scene group, and an on/off table for
anything that changes (a cap, a sword). Treat the owner's own idea as a hypothesis to test. Detail:
`case/03-research-and-ground-truth.md`.

**2. Script and shots.** Map the text in order, then plan the actions, viewpoints and sound that
connect it. A voice can cross a cut and a shot can hold several phrases. Mark changes in time and
place. For a new film, write `film.py`, export the readable copies and keep a still prompt, a motion
plan and visible checks for each planned shot. For a recut, preserve the earlier script and timeline.
Give each appearance of a source its own key and record the frames actually used. See
[script planning](case/04-screenplay-and-shots.md) and [the recut](case/21-recut.md).

**3. Plan and price.** Check current authorization, actual charges and outstanding reservations before
selecting paid routes. Price the plan and report the total. Start from the routes Tianmu chose, testing
what this film does differently (a landscape-heavy text, a new kind of shot, a new model), on a few shots, since a full
comparison for every film is a dead end. Never retry a paid request automatically. Detail:
`case/02-models-and-routes.md`, `case/18-cost-and-time.md`, `reference/14-pipeline-architecture.md` ("Gates").

**4. The lead's reference sheet.** Choose the likeness from the research; when the owner points to a portrait, use
it. Make a photographic turnaround sheet (four views, plain background), and make every other look of the lead (a
dream look, an older look) as an edit of that sheet, so the face stays the same. Write one identity text in plain
physical words and use it everywhere; one stray word can skew a whole sheet. Describe every other person by who they
are, never as "unlike the lead". The owner sees the sheet. Detail: `case/05-characters-and-identity.md`.

**5. Key frames.** Build every prompt the same way: the kind of picture, the shot's scene, the act's look, then the
camera, realism and "no text". Put the bible into the prompt as words and pass the sheet as an image; never rely on
the model to remember. Make the frames through the studio so the journal records every take. Try any change to a
part every prompt shares on the frames most likely to break before running it on all. Fix by the smallest step:
revert, then edit one thing, then draw again. Run the key-frame checks, then show the owner the contact sheet before
any clip: a note costs least here. Unless the owner asked to approve frames first, the clips do not wait for a reply;
a later note is fixed like any other. Detail: `case/06-key-frames.md`, `case/08-continuity-and-coherence.md`.

**6. Voice.** Make the narration, check every take against the text, keep a per-film list of special readings
(`notes/readings.json`; `eval_utils.tone_pitch --readings` checks each one's tone, as a hint to confirm by ear), and
measure each line so every shot gets its real length. Detail: `case/10-voice-music-sound.md`.

**7. Clips.** Animate each shot from its approved key frame; start a continuing shot on the previous clip's last frame,
not on its key frame (export that frame and import it as the shot's key frame: `reference/14-pipeline-architecture.md`,
"Importing a take made outside the plan"). When a take fails, rewrite the video, motion and camera text together; notes
added to the end of a prompt get ignored. If the key frame invites the wrong motion, edit the frame first. Plan a
fallback route for shots that keep failing. Video models drop frames and some are soft: plan the mend and the restore.
Run the clip checks; the eye reviewer decides. An arriving take replaces the shot's clip at once, so don't cut while a
verdict is open, or put the earlier take back (`checks.md`, principle 4). Detail: `case/07-clips-and-motion.md`,
`case/02-models-and-routes.md`.

**8. Speaking shots.** Decide shot by shot whether a mouth must be seen speaking; most lines in a poem film can be
voice-over. Where it must, have one model make the mouth and the voice together, and convert the voice when the
speaker is heard elsewhere. Since round 13 the plan can ask for that itself: put `lipsync=dict(...)` on the shot and
Omni is asked to say the line phrase by phrase at its times; `python -m studio.lipsync line` then cuts the line from
the take (and converts its voice), puts it in place and re-times it after a mend (`reference/14-pipeline-architecture.md`,
"The retake loop as studio commands"). Tianmu made these takes outside the plan and imported them
("Importing a take made outside the plan"). Run the lip-sync checks; the owner signs off. Detail:
`case/09-lipsync-and-dialogue.md`.

**9. Music, sound and mix.** Brief the score as a few named period instruments and nothing else; naming an
unwanted instrument brings it in. Use real recordings for ambience and effects, and check what each one sounds
like. Mix voice first, ride the music slowly, and re-time every effect to the final cut. Leave memory headroom for
the mix. Run the sound checks. Detail: `case/10-voice-music-sound.md`.

**10. Continuity.** Draw every shot of one place from one master frame. Track props and costume as states that
change at a known shot, and write the state into every later prompt. Ask for exactly one sun or moon. The
continuity reviewer checks every join. Detail: `case/08-continuity-and-coherence.md`.

**11. Edit and finishing.** Start with measured voice timing. For a recut, use explicit source ranges
and picture cut frames (`studio.splice`). Check for hidden dissolves in the source, repeated actions and
colour jumps. Mark speech, effects and captions separately. Pin the measured timeline before exporting
text (`studio.conformed`). Review the encoded picture and audio in each edition, including the first
frame and end titles. See [finishing](case/11-edit-and-finishing.md) and [checks](checks.md).

**12. Audit.** Before the owner watches, run the every-frame audit and verify each blocker and major with frames
(`checks.md`, "The whole cut"). Detail: `case/13-automated-eval.md`.

**13. Owner review and fix rounds.** Show the cut in the web app. Treat a batch of notes as a sample of fault
classes: diagnose each against the frames, the clip, the prompts and the edit, and fix the causes. Change only what
the note names, and show before and after for any approved shot. Record supported shot changes with
`studio.fixes` and verdicts with `studio.review`. Preserve editorial changes as timeline ranges, source
digests and reproducible instructions in the private round record. Write a round report with the spend
(`studio.ledger show`). Detail: `case/12-review-loop.md`, `reference/16-review-web-app.md`, `case/issues/INDEX.md`.

**14. Records.** End every round with the round log, old copies, two bucket versions verified with
`verify --download`, and the version numbers in the report. `python -m studio.rounds save` does the log, the secrets
scan, both saves and both verifies in one command (round 13). Detail: `reference/15-storage-and-records.md`,
`reference/17-operations-and-safety.md`.

## Lessons (advice, with the reason)

1. **Work out the look yourself, then show it.** Research the text and the period, and reason out a spec for the lead
   (age, build, mood), dress by scene, props, the look and the emotional range of each act
   (`reference/19-scaling-playbook.md`, "The spec to work out before any key frame"). Show it to the owner early as
   pictures, a reference sheet and a few key frames, rather than asking them to decide in the abstract: "It's hard to
   settle this upfront. We need to rely agent to perform deep research and synthesis / reasoning to come up with a
   reasonable spec. I won't be able to know myself, so asking my decisions is mostly useless." [S4]. Tianmu got the
   lead's age and mood right only after 12 full films, when the owner saw them [O119], and every Li Bai shot was
   remade.
2. **Carry the ledger across sessions.** Spending permission is specific to the current task.
   Include tests, discarded takes, fees and pending jobs. Reserve the maximum before sending a batch
   and reconcile uncertain results before retrying. Separate provider completion, retrieval and actual
   use in the edit. See [costs](case/18-cost-and-time.md) and [the pipeline](reference/14-pipeline-architecture.md).
3. **Research before you draw.** Settle period facts (dress, headwear, props, architecture, materials) from sources
   before writing prompts, and record them in the bible (`case/03-research-and-ground-truth.md`).
4. **Settle the look on stills before clips.** On Tianmu a still cost about $0.07 and a clip $0.8–6, so make the
   reference sheet and the key frames, and spend review time there, before animating.
5. **Check every cut before the owner sees it.** Signal QC, identity, lookalikes, softness, dropped frames, lip sync,
   sound, then an every-frame audit by subagents (`checks.md`). Tianmu's pass lines and the scores behind them have
   one home, `case/13-automated-eval.md`, "Bars"; other case files only point there. The first cut had no checks,
   and the owner's first review held 31 notes [O119] [O120].
6. **Measures make hints; frames make verdicts.** Scripts and model judges point. You or a reviewer confirms each
   claim with frames before money is spent.
7. **Separate the scope of review from the scope of change.** Check for the same fault across the film.
   An explicit request to change only named details takes precedence, even during a loop. List other
   findings separately. When a wider correction is authorized, verify every affected occurrence.
8. **Follow the owner's priorities and pauses.** "Let's focus on the visual aspects right now, and then the voiceover
   and score?" [O164]. Once the owner pauses the loop [O188], work from their notes only.
9. **Write prompts as complete, positive descriptions.** Models ignore "looks nothing like him" and notes added to
   the end of a prompt, and naming what you want kept out brings it in. Say what should be there, and rewrite the
   whole prompt when it changes (`case/05-characters-and-identity.md`, `case/07-clips-and-motion.md`,
   `case/10-voice-music-sound.md`).
10. **Plan for the platform's limits.** The RAM disk can be wiped, credentials expire, memory runs out
    during long mixes and connectors cap file sizes. Save after every stage and check each save
    (`reference/17-operations-and-safety.md`; `case/20-dead-ends.md` lists what these limits broke).

## Where to look

| Task | Playbook | Then |
|---|---|---|
| A finished cut needs targeted corrections | Stages 11–14 | [V29 R12–R27](case/21-recut.md) and [recut checks](checks.md#revisions-to-a-finished-cut) |
| Find the request behind a frame or explain a version number | Stage 14 | [Trace a delivery](reference/15-storage-and-records.md#trace-a-delivery) |
| Plan a new film, or many | The stages, 0–3 | `reference/19-scaling-playbook.md`, `case/18-cost-and-time.md`, `reference/00-quickstart.md` |
| The owner sent notes | Stage 13; lesson 7 | `case/12-review-loop.md`; grep `case/issues/*.md` for each shot id |
| A face is wrong or drifts | Stage 4; `checks.md`, "The picture" | `case/05-characters-and-identity.md`, `case/13-automated-eval.md` ("Bars") |
| Dress, headwear or props | Stage 1 | `case/03-research-and-ground-truth.md`, "Looks by shot (the on/off table)"; `case/08-continuity-and-coherence.md` |
| A shot with someone speaking | Stage 8; `checks.md`, "Speaking shots" | `case/09-lipsync-and-dialogue.md` |
| Colour, warmth or light | `checks.md`, "Look against the approved take" | `case/11-edit-and-finishing.md`, "Grade" |
| Narration, score, effects or mix | Stage 9; `checks.md`, "Sound" | `case/10-voice-music-sound.md` |
| Before the owner watches a cut | `checks.md`, "The whole cut" | `case/13-automated-eval.md`, "Brief templates" |
| Run a check | `checks.md` | `eval_utils/README.md` in the repository |
| End of a round | Stage 14; hard limit 1 | `reference/15-storage-and-records.md`, `reference/17-operations-and-safety.md` |
| Before you try an approach | — | `case/20-dead-ends.md`: what was tried and dropped, and why |
| Rebuild the HTML copy, or add a picture to the skill | — | `tools/README.md` |
