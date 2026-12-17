---
name: film-studio
description: Make 10–15-minute photoreal films of classical Chinese poems or stories with the cinema studio (key frames, AI video clips, narration, period score, mix, edit), review them with the owner in the studio web app, and run automated quality checks and fix rounds until the film is good. Use when asked to make, retake, audit, fix, cost, store or scale such a film, or to plan many films on this pipeline. Built from the making of 梦游天姥吟留别 (Tianmu), with every issue the owner raised and how it was fixed.
---

# Film studio: making photoreal poem films, and scaling to many

This skill is the method behind the cinema repo's film pipeline. It comes from one long session (12–17 Dec 2026)
that made a photoreal film of Li Bai's poem 梦游天姥吟留别 (*A Dream of Mount Tianmu*). The session went from a $0 CPU
prototype, through a model comparison, 12 full films and a web app for review, to seven fix rounds in one day. The
owner (the director) then judged it "pretty good" and paused the loop [O188].

Read this file first. It holds how to use the skill, the few hard limits, the main lessons, the usual stages and a map
of the other files. Read a topic file when you reach its stage. The Tianmu film is the evidence throughout: each
lesson cites the owner's words (`[O123]`, see `appendix/owner-voice.md`) or an issue (`[OWN-207]`, see
`issues/INDEX.md`).

## Tianmu at a glance

| | |
|---|---|
| Film | 62 shots, 11 min 32 s (16,613 frames at 24 fps), Mandarin narration with Chinese and English subtitles |
| Final stack | GPT Image 2.6 key frames; Gemini Omni 1.2 Flash clips (45 shots); Seedance 2.5 for 15 stubborn shots; Omni's own lip takes for the 2 speaking shots; Gemini 3.8 Flash TTS voice; Lyria 3 score in period instruments; Topaz Starlight restore; local mend, mix and edit |
| The owner | 208 messages (91 typed, 117 sent while work was running), 1 question-box answer, 97 pictures; 139 distinct issues raised |
| Time | 5 days; the retake day (16 Dec) ran 7 fix rounds |
| Money | about $617 in provider charges, about $361 of it on the retake day (journal estimates; never checked against a bill) |
| Checks | 273 issues found by the first every-frame subagent audit; 117 by the round 5 re-audit |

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
   version numbers (`15-storage-and-records.md`).
2. **Never let the RAM disk or the scratchpad be the only copy.** A container restart wiped the film's working copy
   during this session.
3. **Keep what the owner approved; change only what the note names.** “Why are you modifying the 仙境scene? Existing
   one is very good.” [O199]; “Please go back and just fix the identity issue.” [O187]. While a goal loop runs, a
   note's cause may be fixed wherever it occurs (lesson 7).
4. **Keep secrets out of everything.** Keys live as proxy secrets. Run the secrets scan before every commit, and
   commit nothing on the never-commit list; both are in `17-operations-and-safety.md`, "The secrets scan".
5. **Never delete or overwrite anything in the bucket** (a version is an immutable snapshot,
   `15-storage-and-records.md`), **and merge to main only on the owner's word, and only what was approved** [O205]
   (`17-operations-and-safety.md`).

## Lessons (advice, with the reason)

1. **Work out the look yourself, then show it.** Research the text and the period, and reason out a spec for the lead
   (age, build, mood), dress by scene, props, the look and the emotional range of each act (`19-scaling-playbook.md`,
   "The spec to work out before any key frame"). Show it to the owner early as pictures, a reference sheet and a few
   key frames, rather than asking them to decide in the abstract: "It's hard to settle this upfront. We need to rely
   agent to perform deep research and synthesis / reasoning to come up with a reasonable spec. I won't be able to
   know myself, so asking my decisions is mostly useless." [S4]. Tianmu got the lead's age and mood right only after
   12 full films, when the owner saw them [O119], and every Li Bai shot was remade.
2. **Spend for quality, and report what you spend.** Pick the model the result needs, paid ones included while
   prototyping: "If the goal loop specifies certain quality target, and only paid model can achieve, an agent should
   exercise the agency to pick the model. Ultimately, it's the quality that makes the most importance." [S4]; “I
   approve all the budget needs. Don't worry about budget.” [O124]. Price each round and log it
   (`18-cost-and-time.md`, "Who decides spending"). The code sends nothing until `production.json` has
   `production_approved: true` and a budget per unit, and it never retries a paid request by itself (14, "Gates").
3. **Research before you draw.** Settle period facts (dress, headwear, props, architecture, materials) from sources
   before writing prompts, and record them in the bible (`03-research-and-ground-truth.md`).
4. **Settle the look on stills before clips.** Stills cost about $0.07 each and clips $0.8–6, so make the reference
   sheet and the key frames, and spend review time there, before animating.
5. **Check every cut before the owner sees it.** Signal QC, identity, lookalikes, softness, dropped frames, lip sync,
   sound, then an every-frame audit by subagents. Every bar and pass mark has one home, `13-automated-eval.md`,
   "Bars"; other files only point there. The first cut had no checks, and the owner's first review held 31 notes
   [O119] [O120].
6. **Measures make hints; frames make verdicts.** Scripts and model judges point. You or a reviewer confirms each
   claim with frames before money is spent.
7. **Treat a batch of notes as a sample of fault classes.** Diagnose every note and find its cause. While a goal loop
   runs, fix the cause everywhere it occurs. Once the owner has paused the loop, fix what the note names and list the
   other places under "Noticed, not changed" in the round report (`12-review-loop.md`).
8. **Follow the owner's priorities and pauses.** "Let's focus on the visual aspects right now, and then the voiceover
   and score?" [O164]. Once the owner pauses the loop [O188], work from their notes only.

## The stages

The order is the order of the commands (`14-pipeline-architecture.md`, "Commands, in order"; one page of it in
`00-quickstart.md`). The code forces only part of it: the journal refuses a clip while shot lengths are estimates, so
the voice comes before the clips. The rest is what worked on Tianmu. Each stage has its checks and, where marked, a
point where the owner sees the work. The numbers in the Gate column
live in `13-automated-eval.md`, "Bars". Costs and times are Tianmu's measured figures, or estimates for the next film
where marked (`18-cost-and-time.md`).

| # | Stage | Read | Produces | Gate | Cost · time |
|---|---|---|---|---|---|
| 0 | Brief and spec | `19-scaling-playbook.md`, `18-cost-and-time.md` | `BRIEF.md`: the spec for the lead, dress, look and acts, each with its reason; a cost and time estimate | Each choice has a source or a reason; the owner sees it as pictures at stages 4–5 | free · 1 h. Before film #2, also the pipeline fixes in 19, "Before film #2" (about two working days, estimate; its status table says which can wait) |
| 1 | Research and ground truth | `03-research-and-ground-truth.md` | `notes/costume_research.md`, `notes/bible.md`, the looks-by-shot table | Every dress, prop and building rule has a source | free · 1–2 h |
| 2 | Screenplay and shots | `04-screenplay-and-shots.md` | `films/<slug>/film.py`, `screenplay.md`, `shots.json`, `subtitles.srt` | Every shot shows its line; checklists written | free · 2–3 h |
| 3 | Plan and price | `18-cost-and-time.md`, `14-pipeline-architecture.md` | `produce plan --items`: every request with a route and a price | Every request has a route and a price; set `production_approved` and the budgets for the planned work, and report the total | free |
| 4 | Characters and identity | `05-characters-and-identity.md` | Reference sheets per look: `REF_libai`, `REF_libai_<look>` (the lead's id is hard-coded today; `REF_<lead>` after the `CAST` change in 14) | Face matches the owner's picture; show the owner the sheet | ≈$1 · 30 min |
| 5 | Key frames | `06-key-frames.md` | One still per shot (two for first-last routes) | Identity and lookalike bars; key-frame reviewer passes; show the owner the contact sheet before clips | $10–15 · 2–3 h (estimate) |
| 6 | Voice | `10-voice-music-sound.md` | `voice/`, measured shot lengths, `timeline.json` | 0 wrong syllables. Before any clip: the journal refuses a clip while the lengths are estimates | $0.1–1.5 · ≈1 h with the score (estimate) |
| 7 | Clips and motion | `07-clips-and-motion.md`, `02-models-and-routes.md` | `clips/<id>.mp4` per shot | QC, identity, softness, dropped frames; the eye reviewer's `use` | $140–180 · 4–5 h (estimate) |
| 8 | Speaking shots | `09-lipsync-and-dialogue.md` | Lip-synced takes for on-camera lines | The lip-sync bar (09, "Checks"); the eye decides, and the owner judges it in the cut | ≈$5 (estimate) |
| 9 | Music, sound and mix | `10-voice-music-sound.md` | `score/`, effects, `mix/` | AST instrument gate; mix rides; loudness. The score can run beside stages 7–8 | score $4–7 (estimate) |
| 10 | Continuity and coherence | `08-continuity-and-coherence.md` | Continuity notes per scene in the bible; a check of every join | Same place, props, dress, light and screen direction across each scene | free |
| 11 | Edit and finishing | `11-edit-and-finishing.md` | Mended, restored, graded clips; the cut `out/<slug>.mp4` | Every frame of the used spans clean; `timeline` re-run after any grade, cue or length change | ≈$14 restore · 1.5 h |
| 12 | Automated evaluation | `13-automated-eval.md` | Per-clip verdicts; the full-cut audit's `issues.json` | The audit pass bar before the owner watches | free · 20–40 min per audit |
| 13 | Owner review and fix rounds | `12-review-loop.md`, `16-review-web-app.md`, `issues/INDEX.md` | Round fixes, the lock list, the round report, a new cut | **Owner** notes, until they are satisfied or pause | ≈$60–70 · 2–4 h per round (estimate) |
| 14 | Records and storage | `15-storage-and-records.md`, `17-operations-and-safety.md` | Two bucket versions per round (`films/<slug>`, `experiments/<slug>_review`; Tianmu's: `experiments/tianmu_full_gpt-image-2.6`, `experiments/tianmu_retake_review`), verified | `verify --download` passes on both; the secrets scan before any commit | free · 15 min |

## Find it fast

Go straight to the files for the task in hand; don't read the others first.

| Task | Read |
|---|---|
| Plan a new film, or many | `19-scaling-playbook.md`, `18-cost-and-time.md`, then `00-quickstart.md` |
| The owner sent notes | `12-review-loop.md`, then grep `issues/*.md` for each shot id |
| A face is wrong or drifts | `05-characters-and-identity.md`, 13 "Bars", `06-key-frames.md`, `07-clips-and-motion.md` |
| Dress, headwear or props | `03-research-and-ground-truth.md`, "Looks by shot (the on/off table)"; then 05 and `08-continuity-and-coherence.md` |
| A shot with someone speaking | `09-lipsync-and-dialogue.md`; 14, "Importing a take made outside the plan"; `20-dead-ends.md` |
| Colour, warmth or light | `11-edit-and-finishing.md`, "Grade"; 13 "Bars" (look regression); `16-review-web-app.md` |
| Narration, score, effects or mix | `10-voice-music-sound.md`; 13 "Bars" |
| Before the owner watches a cut | 13: "Per clip (as it lands)", "Per cut (every cut the owner might see)", "Bars", Template C; 08, "Whole-film continuity checklist" |
| End of a round | `15-storage-and-records.md`, `17-operations-and-safety.md`, 12 "The round report" |
| Run a helper script | 14, "Helper scripts" (what each does, where it is saved, its command line) |
| Prices and spend | `18-cost-and-time.md`; per model, `02-models-and-routes.md` |
| Rebuild the HTML copy, or add a picture or clip to the skill | This file, "Pictures, clips and the HTML copy"; `tools/` |

**Where each fact lives.** Each of these has one home; other files give at most a reminder and point to it. If two
files seem to disagree, the home wins.

- Every gate and pass bar: `13-automated-eval.md`, "Bars" (the lip-sync bar: `09-lipsync-and-dialogue.md`, "Checks").
- Dress and looks by shot: `03-research-and-ground-truth.md`, "Looks by shot (the on/off table)".
- The order of the commands: `14-pipeline-architecture.md`, "Commands, in order".
- Helper scripts and their command lines: `14-pipeline-architecture.md`, "Helper scripts".
- The three grades (the film's look line, a shot's grade, the site's grade) and which wins: `11-edit-and-finishing.md`,
  "Grade".
- The lock list and the round report: `12-review-loop.md`.
- Save and verify commands, names for a new film, and what counts as a round: `15-storage-and-records.md`.
- The secrets scan and the never-commit list: `17-operations-and-safety.md`, "The secrets scan".
- Prices, spend and who decides it: `18-cost-and-time.md`.

Don't read `issues/` or `appendix/owner-voice.md` whole: grep them for a shot id (`C04`), an issue id (`OWN-207`) or a
message number (`O123`).

## Files

| File | Read it when |
|---|---|
| `00-quickstart.md` | You start a new film and want the order of work and the commands on one page |
| `01-prototype.md` | There is no budget yet, or you need a free animatic or a stand-in shot |
| `02-models-and-routes.md` | You choose or change a model for stills, clips, voice, music, lip sync or restore |
| `03-research-and-ground-truth.md` | You need facts about the period: dress, headwear, props, places, customs |
| `04-screenplay-and-shots.md` | You write `film.py`: the text, the shots, their prompts and checklists |
| `05-characters-and-identity.md` | You make the lead's reference sheet or fix a face that drifts |
| `06-key-frames.md` | You make or review the stills |
| `07-clips-and-motion.md` | You animate shots, retake a clip, or move a shot to another video model |
| `08-continuity-and-coherence.md` | You check that shots of one scene match, or the story reads across cuts |
| `09-lipsync-and-dialogue.md` | A shot has someone speaking on camera |
| `10-voice-music-sound.md` | You make the narration, the score, the effects or the mix |
| `11-edit-and-finishing.md` | You mend, restore, grade, cut, title and render |
| `12-review-loop.md` | The owner sends notes, or you plan a fix → check round |
| `13-automated-eval.md` | You set up the checks and the reviewer subagents |
| `14-pipeline-architecture.md` | You need the code's stages, data model, routing, or its known gaps |
| `15-storage-and-records.md` | You save, verify, pull, or write the round log |
| `16-review-web-app.md` | You show films to the owner, take their notes, or change the studio site |
| `17-operations-and-safety.md` | Keys, tokens, memory, disk, git, subagents, permissions, publishing |
| `18-cost-and-time.md` | You estimate cost or time, or report spend |
| `19-scaling-playbook.md` | You plan the next film or many at once, or work out a film's spec |
| `20-dead-ends.md` | Before you try an approach: what was tried and dropped, and why |
| `issues/INDEX.md` | You want every issue the owner raised: by category, status and shot, with evidence, fix and before/after |
| `appendix/owner-voice.md` | You need the owner's exact words: all 208 messages and their pictures |

The issue catalogue has one file per category: `issues/identity-and-faces.md`, `issues/costume-props-and-period.md`,
`issues/look-and-image-quality.md`, `issues/continuity-and-edit.md`, `issues/motion-and-physics.md`,
`issues/speech-and-sound.md`, `issues/web-app-and-ui.md`, `issues/storage-and-records.md` and
`issues/process-and-communication.md`. Each entry gives the owner's words, their pictures, the diagnosis, what was
tried, the fix, before and after, the check that now catches it, and the lesson.

## Pictures, clips and the HTML copy

The markdown files point to pictures and clips under `media/` (for example `media/gen/p06-futou-after.jpg` and
`media/owner/p26_….png`). The media is not in git. It is kept with this skill in the cinema bucket, as
`experiments/film_studio_skill`, with an HTML copy (`html/`) that shows every picture and clip in place for a person
to read. The sources the skill was written from (the phase notes, the issue ledgers, the whole conversation without
tool output) are in `experiments/film_studio_skill_sources`.

Each picture or clip is requested in the markdown by an HTML comment that starts with `media:` and names a shot, a
`before` and an `after` (for example `before="film v17 +2.0s" after="film v19 +2.0s"`: a cut version and a time into
the shot). `tools/` holds the scripts that build both from these requests; each file's first lines give its usage.

**Rebuild the HTML after editing the markdown** (from the repository root; needs the storage token for the pull,
and `pip install markdown`). Pull into a separate folder and copy only `media/` across: a pull also writes the
bucket's older markdown, which must not overwrite the repository's.

```bash
python -m studio.store pull experiments/film_studio_skill --work <scratch>/skill_pull
cp -r <scratch>/skill_pull/media .claude/skills/film-studio/
python3 .claude/skills/film-studio/tools/make_html.py .claude/skills/film-studio .claude/skills/film-studio/html
```

**Add or change a picture or clip.** Write or edit its `media:` comment, then render it and link it. `fetch_sources.py`
downloads the cuts and stored files every request names (several GB for all of them) and writes `sources.json`;
`make_media.py` renders with ffmpeg (DejaVu Sans for the labels); `link_media.py` writes the `*Media:*` line under
each request; `make_index.py` rebuilds `issues/INDEX.md` after an issue file changes. Sides are parsed by
`tools/mediaspec.py`, which maps "film vN" to Tianmu's saved cuts (`experiments/tianmu_full_gpt-image-2.6@N`).

```bash
PYTHONPATH=. python3 .claude/skills/film-studio/tools/fetch_sources.py .claude/skills/film-studio <scratch>/cache
python3 .claude/skills/film-studio/tools/make_media.py .claude/skills/film-studio <scratch>/cache/sources.json --only <id>
python3 .claude/skills/film-studio/tools/link_media.py .claude/skills/film-studio
```

Then rebuild the HTML as above, and save the skill as the next version of `experiments/film_studio_skill`
(`python -m studio.store save experiments/film_studio_skill --folder <a folder holding the markdown, media/ and
html/> --what "…"`; `15-storage-and-records.md`). `media/` and `html/` stay out of git (`.gitignore`).

## Film versions named in these files

| Name | What it is |
|---|---|
| Prototype v1, v2 | The CPU films of 12 Dec (`01-prototype.md`) |
| Film v13, v14 | The first GPT Image 2.6 + Omni film (14 Dec); the "before" of the owner's 31 notes |
| Film v15, v16 | Retake key frames and round 1–4 clips (16 Dec); v16's cut was not saved |
| Film v17 | Round 5 |
| Film v18 | Round 6 |
| Film v19, v20 | Round 7: the film the owner judged "pretty good" |

The bucket line is `experiments/tianmu_full_gpt-image-2.6@N`. The review record, with the verdicts, scripts, logs and
old copies, is `experiments/tianmu_retake_review@N`.
