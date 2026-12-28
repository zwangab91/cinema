# Tianmu case: how the first film was made

**Revising a cut?** [V29 R12–R27](21-recut.md) covers the later edit. It pairs each round
with a practical check, from directing an action across cuts to protecting the rest of a finished
film during a local correction. The dates, running times and costs below describe the earlier production.

> **Tianmu case record.** Chapters 01–20 document one film, Li Bai's 梦游天姥吟留别 (*A Dream of
> Mount Tianmu*), made 12–17 Dec 2026: what was done at each stage, the numbers, what failed and why, the owner's
> words, and every issue they raised. It is evidence, not a procedure. The general method is the playbook
> (`SKILL.md` and `checks.md`); the studio's commands and services are in `reference/`; the check scripts are in the
> repository's `eval_utils/`. Look things up here; don't read it whole.

The skill was written from one long session (12–17 Dec 2026)
that made a photoreal film of Li Bai's poem 梦游天姥吟留别 (*A Dream of Mount Tianmu*). The session went from a $0 CPU
prototype, through a model comparison, 12 full films and a web app for review, to seven fix rounds in one day. The
owner (the director) then judged it "pretty good" and paused the loop [O188].

How to search it:
- **By stage:** the stage files below (`case/01-prototype.md` … `case/20-dead-ends.md`). Each opens with "In short".
- **By symptom:** `case/issues/INDEX.md`, then the category file. Grep `case/issues/*.md` for a shot id (`C04`), an
  issue id (`OWN-207`) or a message number (`O123`).
- **The owner's exact words:** `case/appendix/owner-voice.md` (all 208 messages and their pictures). Citations in the
  skill (`[O123]`) point there; `[S4]`-style citations are the owner's later messages about this skill, at the end of the same file.
- **The scripts Tianmu ran:** [`case/scripts/`](scripts/README.md) (round 12): reference copies of the retake builder,
  the drivers, the lip-sync and comparison scripts, as they ran, with a map to the repository's own tool for each job.

## Tianmu at a glance

| | |
|---|---|
| Film | 62 shots, 11 min 32 s (16,613 frames at 24 fps), Mandarin narration with Chinese and English subtitles |
| Final stack | GPT Image 2.6 key frames; Gemini Omni 1.2 Flash clips (45 shots); Seedance 2.5 for 15 stubborn shots; Omni's own lip takes for the 2 speaking shots; Gemini 3.8 Flash TTS voice; Lyria 3 score in period instruments; Topaz Starlight restore; local mend, mix and edit |
| The owner | 208 messages (91 typed, 117 sent while work was running), 1 question-box answer, 97 pictures; 139 distinct issues raised |
| Time | 5 days; the retake day (16 Dec) ran 7 fix rounds |
| Money | about $617 in provider charges, about $361 of it on the retake day (journal estimates; never checked against a bill) |
| Checks | 273 issues found by the first every-frame subagent audit; 117 by the round 5 re-audit |

## The stages as Tianmu ran them


The order is the order of the commands (`reference/14-pipeline-architecture.md`, "Commands, in order"; one page of it in
`reference/00-quickstart.md`). The code forces only part of it: the journal refuses a clip while shot lengths are estimates, so
the voice comes before the clips. The rest is what worked on Tianmu. Each stage has its checks and, where marked, a
point where the owner sees the work. The numbers in the Gate column
live in `case/13-automated-eval.md`, "Bars". Costs and times are Tianmu's measured figures, or estimates for the next film
where marked (`case/18-cost-and-time.md`).

| # | Stage | Read | Produces | Gate | Cost · time |
|---|---|---|---|---|---|
| 0 | Brief and spec | `reference/19-scaling-playbook.md`, `case/18-cost-and-time.md` | `BRIEF.md`: the spec for the lead, dress, look and acts, each with its reason; a cost and time estimate | Each choice has a source or a reason; the owner sees it as pictures at stages 4–5 | free · 1 h. Before film #2, also the pipeline fixes in 19, "Before film #2" (about two working days, estimate; its status table says which can wait) |
| 1 | Research and ground truth | `case/03-research-and-ground-truth.md` | `notes/costume_research.md`, `notes/bible.md`, the looks-by-shot table | Every dress, prop and building rule has a source | free · 1–2 h |
| 2 | Screenplay and shots | `case/04-screenplay-and-shots.md` | `films/<slug>/film.py`, `screenplay.md`, `shots.json`, `subtitles.srt` | Every shot shows its line; checklists written | free · 2–3 h |
| 3 | Plan and price | `case/18-cost-and-time.md`, `reference/14-pipeline-architecture.md` | `produce plan --items`: every request with a route and a price | Every request has a route and a price; set `production_approved` and the budgets for the planned work, and report the total | free |
| 4 | Characters and identity | `case/05-characters-and-identity.md` | Reference sheets per look: `REF_libai`, `REF_libai_<look>` (the lead's id is hard-coded today; `REF_<lead>` after the `CAST` change in 14) | Face matches the owner's picture; show the owner the sheet | ≈$1 · 30 min |
| 5 | Key frames | `case/06-key-frames.md` | One still per shot (two for first-last routes) | Identity and lookalike bars; key-frame reviewer passes; show the owner the contact sheet before clips | $10–15 · 2–3 h (estimate) |
| 6 | Voice | `case/10-voice-music-sound.md` | `voice/`, measured shot lengths, `timeline.json` | 0 wrong syllables. Before any clip: the journal refuses a clip while the lengths are estimates | $0.1–1.5 · ≈1 h with the score (estimate) |
| 7 | Clips and motion | `case/07-clips-and-motion.md`, `case/02-models-and-routes.md` | `clips/<id>.mp4` per shot | QC, identity, softness, dropped frames; the eye reviewer's `use` | $140–180 · 4–5 h (estimate) |
| 8 | Speaking shots | `case/09-lipsync-and-dialogue.md` | Lip-synced takes for on-camera lines | The lip-sync bar (09, "Checks"); the eye decides, and the owner judges it in the cut | ≈$5 (estimate) |
| 9 | Music, sound and mix | `case/10-voice-music-sound.md` | `score/`, effects, `mix/` | AST instrument gate; mix rides; loudness. The score can run beside stages 7–8 | score $4–7 (estimate) |
| 10 | Continuity and coherence | `case/08-continuity-and-coherence.md` | Continuity notes per scene in the bible; a check of every join | Same place, props, dress, light and screen direction across each scene | free |
| 11 | Edit and finishing | `case/11-edit-and-finishing.md` | Mended, restored, graded clips; the cut `out/<slug>.mp4` | Every frame of the used spans clean; `timeline` re-run after any grade, cue or length change | ≈$14 restore · 1.5 h |
| 12 | Automated evaluation | `case/13-automated-eval.md` | Per-clip verdicts; the full-cut audit's `issues.json` | The audit pass bar before the owner watches | free · 20–40 min per audit |
| 13 | Owner review and fix rounds | `case/12-review-loop.md`, `reference/16-review-web-app.md`, `case/issues/INDEX.md` | Round fixes, the lock list, the round report, a new cut | **Owner** notes, until they are satisfied or pause | ≈$60–70 · 2–4 h per round (estimate) |
| 14 | Records and storage | `reference/15-storage-and-records.md`, `reference/17-operations-and-safety.md` | Two bucket versions per round (`films/<slug>`, `experiments/<slug>_review`; Tianmu's: `experiments/tianmu_full_gpt-image-2.6`, `experiments/tianmu_retake_review`), verified | `verify --download` passes on both; the secrets scan before any commit | free · 15 min |

## Find it fast

Go straight to the files for the task in hand; don't read the others first.

| Task | Read |
|---|---|
| Plan a new film, or many | `reference/19-scaling-playbook.md`, `case/18-cost-and-time.md`, then `reference/00-quickstart.md` |
| The owner sent notes | `case/12-review-loop.md`, then grep `issues/*.md` for each shot id |
| A face is wrong or drifts | `case/05-characters-and-identity.md`, 13 "Bars", `case/06-key-frames.md`, `case/07-clips-and-motion.md` |
| Dress, headwear or props | `case/03-research-and-ground-truth.md`, "Looks by shot (the on/off table)"; then 05 and `case/08-continuity-and-coherence.md` |
| A shot with someone speaking | `case/09-lipsync-and-dialogue.md`; 14, "Importing a take made outside the plan"; `case/20-dead-ends.md` |
| Colour, warmth or light | `case/11-edit-and-finishing.md`, "Grade"; 13 "Bars" (look regression); `reference/16-review-web-app.md` |
| Narration, score, effects or mix | `case/10-voice-music-sound.md`; 13 "Bars" |
| Before the owner watches a cut | 13: "Per clip (as it lands)", "Per cut (every cut the owner might see)", "Bars", Template C; 08, "Whole-film continuity checklist" |
| End of a round | `reference/15-storage-and-records.md`, `reference/17-operations-and-safety.md`, 12 "The round report" |
| Run a helper script | 14, "Helper scripts" (what each does, where it is saved, its command line) |
| Prices and spend | `case/18-cost-and-time.md`; per model, `case/02-models-and-routes.md` |
| Rebuild the HTML copy, or add a picture or clip to the skill | `tools/README.md` |

**Where each fact lives.** Each of these has one home; other files give at most a reminder and point to it. If two
files seem to disagree, the home wins.

- Tianmu's gates and pass bars, with their numbers: `case/13-automated-eval.md`, "Bars" (the checks themselves, in general form: `checks.md`) (the lip-sync bar: `case/09-lipsync-and-dialogue.md`, "Checks").
- Dress and looks by shot: `case/03-research-and-ground-truth.md`, "Looks by shot (the on/off table)".
- The order of the commands: `reference/14-pipeline-architecture.md`, "Commands, in order".
- Helper scripts and their command lines: `reference/14-pipeline-architecture.md`, "Helper scripts".
- The three grades (the film's look line, a shot's grade, the site's grade) and which wins: `case/11-edit-and-finishing.md`,
  "Grade".
- The lock list and the round report: `case/12-review-loop.md`.
- Save and verify commands, names for a new film, and what counts as a round: `reference/15-storage-and-records.md`.
- The secrets scan and the never-commit list: `reference/17-operations-and-safety.md`, "The secrets scan".
- Prices, spend and who decides it: `case/18-cost-and-time.md`.

Don't read `issues/` or `case/appendix/owner-voice.md` whole: grep them for a shot id (`C04`), an issue id (`OWN-207`) or a
message number (`O123`).

## Files

| File | Read it when |
|---|---|
| `reference/00-quickstart.md` | You start a new film and want the order of work and the commands on one page |
| `case/01-prototype.md` | There is no budget yet, or you need a free animatic or a stand-in shot |
| `case/02-models-and-routes.md` | You choose or change a model for stills, clips, voice, music, lip sync or restore |
| `case/03-research-and-ground-truth.md` | You need facts about the period: dress, headwear, props, places, customs |
| `case/04-screenplay-and-shots.md` | You write `film.py`: the text, the shots, their prompts and checklists |
| `case/05-characters-and-identity.md` | You make the lead's reference sheet or fix a face that drifts |
| `case/06-key-frames.md` | You make or review the stills |
| `case/07-clips-and-motion.md` | You animate shots, retake a clip, or move a shot to another video model |
| `case/08-continuity-and-coherence.md` | You check that shots of one scene match, or the story reads across cuts |
| `case/09-lipsync-and-dialogue.md` | A shot has someone speaking on camera |
| `case/10-voice-music-sound.md` | You make the narration, the score, the effects or the mix |
| `case/11-edit-and-finishing.md` | You mend, restore, grade, cut, title and render |
| `case/12-review-loop.md` | The owner sends notes, or you plan a fix → check round |
| `case/13-automated-eval.md` | You set up the checks and the reviewer subagents |
| `reference/14-pipeline-architecture.md` | You need the code's stages, data model, routing, or its known gaps |
| `reference/15-storage-and-records.md` | You save, verify, pull, or write the round log |
| `reference/16-review-web-app.md` | You show films to the owner, take their notes, or change the studio site |
| `reference/17-operations-and-safety.md` | Keys, tokens, memory, disk, git, subagents, permissions, publishing |
| `case/18-cost-and-time.md` | You estimate cost or time, or report spend |
| `reference/19-scaling-playbook.md` | You plan the next film or many at once, or work out a film's spec |
| `case/20-dead-ends.md` | Before you try an approach: what was tried and dropped, and why |
| `case/issues/INDEX.md` | You want every issue the owner raised: by category, status and shot, with evidence, fix and before/after |
| `case/appendix/owner-voice.md` | You need the owner's exact words: all 208 messages and their pictures |

The issue catalogue has one file per category: `case/issues/identity-and-faces.md`, `case/issues/costume-props-and-period.md`,
`case/issues/look-and-image-quality.md`, `case/issues/continuity-and-edit.md`, `case/issues/motion-and-physics.md`,
`case/issues/speech-and-sound.md`, `case/issues/web-app-and-ui.md`, `case/issues/storage-and-records.md` and
`case/issues/process-and-communication.md`. Each entry gives the owner's words, their pictures, the diagnosis, what was
tried, the fix, before and after, the check that now catches it, and the lesson.

## Film versions named in these files

| Name | What it is |
|---|---|
| Prototype v1, v2 | The CPU films of 12 Dec (`case/01-prototype.md`) |
| Film v13, v14 | The first GPT Image 2.6 + Omni film (14 Dec); the "before" of the owner's 31 notes |
| Film v15, v16 | Retake key frames and round 1–4 clips (16 Dec); v16's cut was not saved |
| Film v17 | Round 5 |
| Film v18 | Round 6 |
| Film v19, v20 | Round 7: the film the owner judged "pretty good" |

The bucket line is `experiments/tianmu_full_gpt-image-2.6@N`. The review record, with the verdicts, scripts, logs and
old copies, is `experiments/tianmu_retake_review@N`.
