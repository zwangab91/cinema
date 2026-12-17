# 19 · Scaling playbook: from one film to many

> **Read this when** you plan the second film on this pipeline, or several films at once, or you need to decide what
> to fix in the pipeline before doing so.

**In short**:
- **Generalize the pipeline before film #2.** Tianmu's real review loop ran from scratchpad scripts with absolute
  paths, the lead was hard-coded as `libai`, and the film's patch was never saved as a film record. Fix the six items
  in "Before film #2" first; each one cost Tianmu hours or a broken saved version.
- **Get the day-1 brief from the owner before any key frame.** Most of Tianmu's 139 owner-raised issues trace back to
  about ten choices that were made late: the lead's age and mood, headwear by scene, props, the saturation ceiling,
  the emotional range of each act, and who speaks on camera. The brief below asks for all of them up front.
- **Run every film through the same gates.** The owner sees only a cut that passed signal QC, identity, softness,
  dropped-frame, lip-sync and sound checks, and a full every-frame audit. Tianmu's first cut skipped these, and the
  owner's first two messages about it held 31 notes [O119] [O120].
- **Plan about $190–220 and one working day to a first complete cut, then $60–70 and 2–4 hours per round of owner
  notes** (estimates from Tianmu's measured unit prices; see `18-cost-and-time.md`).
- **The owner's attention is the scarce resource.** Send one cut per round, labelled with its version. Put each money
  question in one message with a total and a cap. Never show a cut that a newer one has replaced.
- **Run films in parallel only within memory and disk.** A 16 GB container held one film's mix or render at a time.
  The RAM disk counts against memory and is wiped when the container restarts, so save to the bucket after every
  stage.

## Before film #2: make the pipeline general

Do these in order. Each row names the Tianmu evidence. Architecture details are in `14-pipeline-architecture.md`.

| # | Change | Why (Tianmu evidence) | Done when |
|---|---|---|---|
| 1 | Move the review gates and the retake builder into the repository as studio steps with the film as an argument (`studio.review`, `studio.retake`): `clipcheck.py`, `motion_check.py`, `idscan.py`, `detail_scan.py`, `mix_check.py`, `music_check.py`, `ears.py`, the AST scripts, `make_retake.py`, `round_log.py` | They lived in an ephemeral folder with absolute paths. Their only copies are in the review record (`rounds_5_7/scripts/`) | `python -m studio.review films/<slug> --only <ids>` runs on a fresh clone, with tests |
| 2 | Replace the hard-coded lead with a `CAST` table `{id: {description, picture, sheets}}` and a shot field `cast=[…]` | `LIBAI`, `LIBAI_PICTURE`, `REF_libai`, `libai=True` appear in `stills.py`, `plan.py`, `webapp/stages.py`, `webapp/apply.py`, `voice.py`, `mix.py`, `motion.py`, `cli.py`, `films.py` | A two-lead test film builds sheets and key frames for both |
| 3 | Make the film patch part of the film: fold `retake.json` and `fixes.json` into `film.py` (or add them to `FILM_RECORDS`), and re-export `shots.json`, `screenplay.md` and `subtitles.srt` before every save | Film v20's saved exports are the old klein-era files. Its `film.py` reads a `retake.json` that was never saved, so a `pull` of v20 cannot rebuild itself | `pull` of the latest version, then `studio.cli export`, gives byte-identical exports |
| 4 | Book every charge in the journal: Gemini review and listening calls, restores, lip-sync trials, imports at $0 with the real cost where it arose | ≈$19.3 of the retake day's spend was outside the journal, $32.40 was booked for imports that cost nothing, and no bill was ever reconciled | `produce reconcile --charged` matches the provider bills within 3% |
| 5 | Make storage access last a working day: a 12-hour token (`HOURS=12` in `scripts/setup_storage.sh`) or a long-lived secret; deploy the Cloud Run runner if the web app must start retakes | The one-hour token expired at least four times on 16 Dec. Round 7's save waited 2 h 23 min for a new one. The hosted site cannot run asks because Cloud Run was never deployed | A save at hour 8 of a session succeeds without the owner's help |
| 6 | Move the remaining film-specific strings into the film: language (`SPEAKING` "in Mandarin"), the local narrator preset, reverb per speaker, screenplay labels, fonts, the default look line ("historical epic set in Tang dynasty China") | See the table in `14-pipeline-architecture.md` ("What is still specific to Tianmu") | A film in another era and language builds with no code change |

Also fix the stale documents that still say no request was sent to a live provider (`docs/MODELS.md`, `README.md`,
`studio/providers.py`), so that a new agent is not misled.

## The day-1 brief: decisions to get before any key frame

Ask these in one message and record the answers, quoted, in `notes/decisions.md` and the bible (`notes/bible.md`).
Each row shows what Tianmu learnt late and what it cost.

| Decision | Tianmu answer | When it was settled | Cost of settling it late |
|---|---|---|---|
| The lead's age, build, mood and reference portrait | Li Bai at about 44, "失意而不失傲骨" (out of favour but unbowed), drawn from the classic portrait the owner supplied | After 12 full films: "Wrong age and mood (too 踌躇满志)" [O119] [OWN-207], and the side chat [O123] [OWN-234] | Every Li Bai frame and clip was remade (film v15 frames, v16 clips) |
| Dress and headwear by scene | “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻” [O143]: the 幞头 (futou, soft black official's cap) in the real world, a bare topknot in the dream | Day 5, after questions about whether the futou was right for the Tang [OWN-242] | Hat on in one shot and off in the next [OWN-201]; P06 retaken in round 6 |
| Props and their continuity | A sword, no wine gourd; one clog tooth from B09 on, after B08 pulls it out | Gourds: [OWN-229]; clogs: [O191] [OWN-277] | Retakes of F07, B09, B10 and C01 |
| The look: a reference frame and a saturation ceiling | The original fairyland look; "Color is too saturated" [O131]; "so ornated and saturated. Please go back and just fix the identity issue." [O187] | Twice, on 16 Dec | Two fairyland rounds reverted [OWN-240] [OWN-273] |
| The emotional range of each act | Reality restrained; the fairyland unrestrained (“放开一点好吧” [O128]); B12 the only big gesture; F05 a calm voice-over | 16 Dec [O126] [O128] [OWN-227] | D chapter regenerated; F05 restaged |
| Who speaks on camera, and the bar for lip sync | P07 (the friend) and P08 (Li Bai); the rest is voice-over | Lip sync was flagged in [O119] (#6), again in [O167], and was still partly open at the end [OWN-258] | About $31 of trials; P08 still partly fixed |
| Everyone else must look clearly unlike the lead | The P07 friend: “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127]; later "looks foreign" [O189] | 16 Dec | P07 retaken twice |
| Period-accuracy rules and sources | No glass in the Tang [OWN-220]; no sudden palace on the river [OWN-224]; costume research by scene (`03-research-and-ground-truth.md`) | 16 Dec | E01 and E07 remade |
| Story timeline and title cards | The black card "两年后　东鲁" between P05 and P06; P06–P08 one autumn-night pavilion [O123] [O190] | 16 Dec | Card added; P06/P07 made to match [OWN-276] |
| Budget, priorities, loop rules, records | “I approve all the budget needs. Don't worry about budget.” [O124]; "visuals first, then voiceover and score" [O164]; pause the loop when asked [O188]; record every round to Google Cloud [O156] | 16 Dec | Rounds paused to ask; records rebuilt for earlier rounds |

A brief template to copy into `films/<slug>/BRIEF.md`:

```markdown
# <Title> · day-1 brief
Text: <the poem or story, with its units and the parts each shot covers>
Length: <minutes>; language(s): <spoken>, <subtitles>; narrator: <voice, pace>
Lead: <name>, age <n>, build, mood in one phrase, reference picture <cast/<id>.png>
Other characters: <each, and how each must differ from the lead>
Dress by scene: <scene → costume, headwear, hair>; props: <kept, banned, state changes>
Look: <reference frame>, saturation ceiling, realism bar (photoreal / stylized), lighting
Acts: <act → emotional range, scale of gestures, the one big moment>
Speaking on camera: <shots and lines>; acceptable fallback: <voice-over / off-screen>
Period rules and sources: <what must not appear>; research to do: <questions>
Cards and timeline: <black cards, time jumps, places>
Money: total <USD>, cap <USD>, what the cap covers; priorities: <visuals / sound order>
Review: where the owner watches (web app), how notes arrive, how often a cut is shown
```

## The pipeline for every film

The stage table in `SKILL.md` lists the stages, the file to read for each and its gates. For many films, run them
the same way every time:

1. **Brief and research.** Get the day-1 brief, then research the period and costume questions with sources
   (`03-research-and-ground-truth.md`). Write the bible.
2. **Script and plan.** Write `film.py` (`04-screenplay-and-shots.md`), export, run `produce plan`, and get the
   owner's yes on the total. Set `production_approved: true` only after that.
3. **Cast sheets and key frames.** Make the reference sheet first, then the key frames
   (`05-characters-and-identity.md`, `06-key-frames.md`). Gate: identity ≥ 0.70 on the sheet, no lookalikes, the
   key-frame reviewer's verdict, and the owner's look approval on a contact sheet. Save a version per review round.
4. **Voice and score.** Generate and check them while the clips run (`10-voice-music-sound.md`). Gate: 0 wrong
   syllables; the AST instrument gate.
5. **Clips.** Use Omni first, rewrite the whole prompt on a failure, and move to Seedance after two failures
   (`07-clips-and-motion.md`). Gate each clip as it lands (`13-automated-eval.md` §4.2). Speaking shots follow
   `09-lipsync-and-dialogue.md`.
6. **Finish and cut.** Mend dropped frames, restore soft clips, grade, mix and render (`11-edit-and-finishing.md`).
7. **Audit the cut.** Run about 8 shot-group reviewers plus 1 continuity reviewer on every frame
   (`08-continuity-and-coherence.md`, `13-automated-eval.md`). Verify each blocker and major with frames before
   paying for a fix.
8. **Show the owner.** Show the cut in the web app (`16-review-web-app.md`) with a short list of what changed. Run
   the note loop (`12-review-loop.md`) until the owner is satisfied or pauses it.
9. **Record every round.** Write the round log, keep old copies, save two bucket versions and run `verify --download`
   (`15-storage-and-records.md`).

## Running several films at once

**Names and folders.** One slug per film. Use `films/<slug>/` in the repository, a work folder per film, and two
bucket lines per film: `experiments/<slug>_full_<image-model>@N` for the work and `experiments/<slug>_review@N` for
the review record. Keep one `notes/ROUNDS.md` per film, never a shared one.

**Memory and disk (16 GB container, 4 CPU, as measured).**
- The memory limit (about 13.6 GB) counts the RAM disk (`/dev/shm`). The mix needs about 3 GB of headroom; round 7
  lost 16 minutes to five memory kills of the mix.
- Run one mix, one render and one restore batch at a time per container. Clip requests are network-bound and can run
  for several films at once.
- The root disk filled up in this session (about 50 MB free at the end). Keep big files on the RAM disk only as long
  as a stage needs them.
- A container restart wiped the RAM disk and the film's working copy. Save after every stage, so that the bucket can
  always restore the latest state.

**Providers.**
- Omni made 55 clips in 45 minutes. 118 clips from two image sets ran at once in about 55 minutes.
- A Seedance clip takes about 3 minutes.
- Keep a budget per unit and per film in each film's `production.json`, and raise them together. In Tianmu, runs
  stalled without notice when one unit's budget was full.

**Subagents.**
- Each full-cut audit uses about 9 reviewers (8 shot groups and 1 for continuity), and each batch takes 15–25
  minutes.
- Give each agent its own folder, with no deletes outside it.
- Keep the number running at once under about 10, and watch the disk.
- Never let a reviewer's report stand for a fix: the main session checks the frames itself.

**The owner.**
- Batch the owner's review per film. One web-app library can show every film.
- Label every finding with the cut version and the frame. The frame total on a Watch screenshot tells you which cut
  the owner watched: in Tianmu, /16667 was v17, and /16613 was v18 or v19.
- Keep a lock list of approved shots for each film. Changing a locked shot needs the owner's yes.

## Metrics to track per film

Record these in each film's round log, so that films can be compared and the pipeline's gains measured.

| Metric | Tianmu (baseline) | Aim for the next film |
|---|---|---|
| Owner notes on the first cut they watch | 31 (21 in [O119], 10 in [O120]) | under 10 |
| Owner-raised issues over the whole film | 139 (OWN-001…054 and OWN-201…285) | under 50 |
| Clips failing review on the first pass | 21 of 60 (35%) | under 20% with per-model prompts from the start |
| Shots moved from Omni to Seedance | 15 of 62 | as few as the day-1 look allows, decided after two failures each |
| Issues found by the first every-frame audit | 273; 117 in the round 5 re-audit | falling every round; 0 blockers before the owner watches |
| Fix rounds on the retake day | 7 (16 Dec), after 12 full films on 14 Dec | 2–3 |
| Provider spend | ≈$617 in all; ≈$361 on the retake day | ≈$190–220 to the first complete cut, ≈$60–70 per round (estimate) |
| Time to a first complete cut | CPU prototype the same day (12 Dec, about 10 h); first API film on day 3 (14 Dec), after the model comparison | about one working day on the chosen stack |
| Time lost waiting for storage access | about 2.5 h on 16 Dec | none |

## What not to repeat

The full list with evidence is in `20-dead-ends.md`. The ones that matter most for scale are listed here.

- **Frame-level compositing or segmentation** to fix one face. The owner stopped it: "Stop, don't do segmentation
  please" [O147].
- **Changing approved work while fixing something else.** “Why are you modifying the 仙境scene? Existing one is very
  good.” [O199]. Change only what the note names.
- **A 1 fps video judge.** It calls all motion "morphing". Use at least 6 fps and 1280 px, and treat its findings as
  hints.
- **Letting Gemini name instruments.** Use AST, which was calibrated on real instruments.
- **Retrying at 1080p to fix softness.** Restore the clip instead, and check that the frame count is unchanged.
- **Comparing models again for every film.** Reuse the stack chosen in `02-models-and-routes.md`, unless the routes
  change. Tianmu's comparison cost $144.73.

## Pointers

- Gaps and debts to fix: `14-pipeline-architecture.md`, "Known gaps"; the source notes are saved in
  `store://experiments/film_studio_skill_sources@1/extract/architecture.md` §6.3 and §8.
- Recommended evaluation design and reviewer briefs: `13-automated-eval.md`;
  `store://experiments/film_studio_skill_sources@1/extract/eval_automation.md` §4.
- Cost model: `18-cost-and-time.md`.
- Every owner issue, with evidence and fix: `issues/INDEX.md`.
- The owner's messages in full: `appendix/owner-voice.md`.
