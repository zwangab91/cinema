---
name: film-studio
description: Make 10–15-minute photoreal films of classical Chinese poems or stories with the cinema studio (key frames, AI video clips, narration, period score, mix, edit), review them with the owner in the studio web app, and run automated quality checks and fix rounds until the film is good. Use when asked to make, retake, audit, fix, cost, store or scale such a film, or to plan many films on this pipeline. Built from the making of 梦游天姥吟留别 (Tianmu), with every issue the owner raised and how it was fixed.
---

# Film studio: making photoreal poem films, and scaling to many

This skill is the method behind the cinema repo's film pipeline. It comes from one long session (12–17 Dec 2026)
that made a photoreal film of Li Bai's poem 梦游天姥吟留别 (*A Dream of Mount Tianmu*). The session went from a $0 CPU
prototype, through a model comparison, 12 full films and a web app for review, to seven fix rounds in one day. The
owner (the director) then judged it "pretty good" and paused the loop [O188].

Read this file first. It holds the rules that apply at every stage, the stages with their gates, and a map of the
other files. Read a topic file when you reach its stage. The Tianmu film is the evidence throughout: each rule cites
the owner's words (`[O123]`, see `appendix/owner-voice.md`) or an issue (`[OWN-207]`, see `issues/INDEX.md`).

## Tianmu at a glance

| | |
|---|---|
| Film | 62 shots, 11 min 32 s (16,613 frames at 24 fps), Mandarin narration with Chinese and English subtitles |
| Final stack | GPT Image 2.6 key frames; Gemini Omni 1.2 Flash clips (45 shots); Seedance 2.5 for 15 stubborn shots; Omni's own lip takes for the 2 speaking shots; Gemini 3.8 Flash TTS voice; Lyria 3 score in period instruments; Topaz Starlight restore; local mend, mix and edit |
| The owner | 208 messages (91 typed, 117 sent while work was running), 1 question-box answer, 97 pictures; 139 distinct issues raised |
| Time | 5 days; the retake day (16 Dec) ran 7 fix rounds |
| Money | about $617 in provider charges, about $361 of it on the retake day (journal estimates; never checked against a bill) |
| Checks | 273 issues found by the first every-frame subagent audit; 117 by the round 5 re-audit |

## Rules that hold at every stage

1. **Get the brief before spending.** Settle the lead's age and mood, dress by scene, props, the look, the emotional
   range, who speaks on camera and the budget on day 1 (`19-scaling-playbook.md`). Tianmu settled most of these after
   12 full films, and every Li Bai shot was remade.
2. **Ask about money once, with a total and a cap.** After a standing approval (“I approve all the budget needs.
   Don't worry about budget.” [O124]), don't ask again, but price every round and log it. Never retry a paid request
   automatically.
3. **Research before you draw.** Settle period facts (dress, headwear, props, architecture, materials) from sources
   before writing prompts, and record them in the bible (`03-research-and-ground-truth.md`).
4. **Make the reference sheet first, then the key frames, then the clips.** Spend review time on stills: they cost
   about $0.07 each, clips $0.8–6.
5. **Gate everything before the owner sees it.** Signal QC, identity, lookalikes, softness, dropped frames, lip sync,
   sound, then an every-frame audit by subagents (`13-automated-eval.md`). The first cut had no gates, and the owner's
   first review held 31 notes [O119] [O120].
6. **Measures make hints; frames make verdicts.** Scripts and model judges point. You or a reviewer confirms each
   claim with frames before money is spent.
7. **Change only what the note names.** Keep what the owner approved. “Why are you modifying the 仙境scene? Existing
   one is very good.” [O199]; “Please go back and just fix the identity issue.” [O187]
8. **Treat a batch of notes as a sample of fault classes.** Diagnose every note, find its cause, and fix the cause
   everywhere it occurs (`12-review-loop.md`).
9. **Keep a detailed record of every iteration in Google Cloud.** The owner's rule: "REMEMBER AS A RULE that for any
   goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in every iteration to Google Cloud." [O156]. Write the
   round log, keep old copies, save the work and the review record, run `verify --download` on both, and report the
   version numbers (`15-storage-and-records.md`).
10. **Never let the RAM disk or the scratchpad be the only copy.** A container restart wiped the film's working copy
    during this session.
11. **Follow the owner's priorities and pauses.** "Let's focus on the visual aspects right now, and then the voiceover
    and score?" [O164]. Once the owner pauses the loop [O188], work from their notes only.
12. **Keep secrets out of everything.** Keys live as proxy secrets; run the secrets scan before every commit; never
    commit films, generated media or `production.json` (`17-operations-and-safety.md`).

## The stages

Each stage has an automatic gate and, where marked, an owner gate. Costs and times are Tianmu's measured figures, or
estimates for the next film where marked (`18-cost-and-time.md`).

| # | Stage | Read | Produces | Gate | Cost · time |
|---|---|---|---|---|---|
| 0 | Day-1 brief, budget | `19-scaling-playbook.md`, `18-cost-and-time.md` | `BRIEF.md`, `notes/decisions.md`, approved total and cap | **Owner** approves the brief and the total | free · 1 h |
| 1 | Research and ground truth | `03-research-and-ground-truth.md` | `notes/costume_research.md`, `notes/bible.md` | Every dress, prop and building rule has a source | free · 1–2 h |
| 2 | Screenplay and shots | `04-screenplay-and-shots.md` | `films/<slug>/film.py`, `screenplay.md`, `shots.json`, `subtitles.srt` | Every shot shows its line; checklists written | free · 2–3 h |
| 3 | Characters and identity | `05-characters-and-identity.md` | Reference sheets per look (`REF_<lead>`, `REF_<lead>_<look>`) | Face matches the owner's picture; **owner** approves the likeness | ≈$1 · 30 min |
| 4 | Key frames | `06-key-frames.md` | One still per shot (two for first-last routes) | Identity ≥ 0.70, no lookalikes ≥ 0.36, key-frame reviewer passes, **owner** approves the look | $10–15 · 2–3 h (estimate) |
| 5 | Clips and motion | `07-clips-and-motion.md`, `02-models-and-routes.md` | `clips/<id>.mp4` per shot | QC, identity, softness, dropped frames, eye reviewer's `use` | $140–180 · 4–5 h (estimate) |
| 6 | Speaking shots | `09-lipsync-and-dialogue.md` | Lip-synced takes for on-camera lines | Lip score ranks takes; **owner** signs off | ≈$5 (estimate) |
| 7 | Voice, music and sound | `10-voice-music-sound.md` | `voice/`, `score/`, effects, `mix/` | 0 wrong syllables; AST instrument gate; −16 LUFS, peak ≤ −1 dBFS | ≈$5–10 · 1 h |
| 8 | Continuity and coherence | `08-continuity-and-coherence.md` | Continuity notes per scene in the bible | Same place, props, dress, light and screen direction across each scene | free |
| 9 | Edit and finishing | `11-edit-and-finishing.md` | Mended, restored, graded clips; the cut `out/<slug>.mp4` | Every frame of the used spans clean; titles and cards right | ≈$14 restore · 1.5 h |
| 10 | Automated evaluation | `13-automated-eval.md` | Per-clip verdicts; full-cut audit `issues.json` | 0 blockers before the owner watches | free · 20–40 min per audit |
| 11 | Owner review and fix rounds | `12-review-loop.md`, `16-review-web-app.md`, `issues/INDEX.md` | Round fixes; a new cut per round | **Owner** notes, until they are satisfied or pause | ≈$60–70 · 2–4 h per round (estimate) |
| 12 | Records and storage | `15-storage-and-records.md` | Two bucket versions per round, verified | `verify --download` passes on both | free · 15 min |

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
| `18-cost-and-time.md` | You plan a budget, ask for approval, or report spend |
| `19-scaling-playbook.md` | You plan the next film or many at once, or the day-1 brief |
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
`experiments/film_studio_skill`. To fetch it next to these files, run this from the repository root:

```bash
python -m studio.store pull experiments/film_studio_skill --work .claude/skills/film-studio
```

The same version holds an HTML copy (`html/`) with every picture and clip in place, for a person to read. Open
`html/index.html` after the pull. The sources the skill was written from (the phase notes, the issue ledgers, the
whole conversation without tool output) are in `experiments/film_studio_skill_sources`.

Each picture or clip is requested in the markdown by an HTML comment that starts with `media:` and names a shot, a
`before` and an `after` (for example `before="film v17 +2.0s" after="film v19 +2.0s"`: a cut version and a time into
the shot). If a request was not rendered, pull that film version and take the frame yourself.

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
