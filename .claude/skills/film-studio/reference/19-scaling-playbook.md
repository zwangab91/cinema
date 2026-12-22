# 19 · Scaling playbook: from one film to many

> **Reference: the studio's tools.** How the cinema studio's commands, files and services worked after Tianmu (Dec 2026), with Tianmu's experience of them. The code is the authority: where this page and the code disagree, trust the code and correct the page.

> **Read this when** you plan the second film on this pipeline, or several films at once, or you need to decide what
> to fix in the pipeline before doing so.

**In short**:
- **Generalize the pipeline before film #2.** Tianmu's real review loop ran from scratchpad scripts with absolute
  paths, the lead was hard-coded as `libai`, and the film's patch was never saved as a film record. Fix the six items
  in "Before film #2" first; each one cost Tianmu hours or a broken saved version. Round 13 (18 Dec) built items 1,
  3 and 4, the site's half of 5 and the docs; 2 and 6 wait, and none of it has met a real film yet.
- **Work out the spec before any key frame, and show it as pictures.** Most of Tianmu's 139 owner-raised issues
  trace back to about ten choices that were made late: the lead's age and mood, headwear by scene, props, the
  saturation ceiling, the emotional range of each act, and who speaks on camera. Research and reason them out
  yourself, write them in the brief, and show them early on the reference sheet and a few key frames: the owner
  judges pictures, and "asking my decisions is mostly useless" [S4].
- **Run every film through the same gates.** The owner sees only a cut that passed signal QC, identity, softness,
  dropped-frame, lip-sync and sound checks, and a full every-frame audit. Tianmu's first cut skipped these, and the
  owner's first two messages about it held 31 notes [O119] [O120].
- **Plan about $190–220 and one working day to a first complete cut, then $60–70 and 2–4 hours per round of owner
  notes** (estimates from Tianmu's measured unit prices; see `case/18-cost-and-time.md`).
- **The owner's attention is the scarce resource.** Send one cut per round, labelled with its version. Report spend in the
  round report rather than asking about it [O124] [S4]. Never show a cut that a newer one has replaced.
- **Run films in parallel only within memory and disk.** A 16 GB container held one film's mix or render at a time.
  The RAM disk counts against memory and is wiped when the container restarts, so save to the bucket after every
  stage.

## Before film #2: make the pipeline general

Each row names the Tianmu evidence; the status table below says which can wait. Architecture details are in
`reference/14-pipeline-architecture.md`.

| # | Change | Why (Tianmu evidence) | Done when |
|---|---|---|---|
| 1 | Move the review gates and the retake builder into the repository as studio steps with the film as an argument (`studio.review`, `studio.retake`): `clipcheck.py`, `motion_check.py`, `idscan.py`, `detail_scan.py`, `mix_check.py`, `music_check.py`, `ears.py`, the AST scripts, `make_retake.py`, `round_log.py` | They lived in an ephemeral folder with absolute paths. Their only copies are in the review record (`rounds_5_7/scripts/`) | `python -m studio.review films/<slug> --only <ids>` runs on a fresh clone, with tests |
| 2 | Replace the hard-coded lead with a `CAST` table `{id: {description, picture, sheets}}` and a shot field `cast=[…]` | `LIBAI`, `LIBAI_PICTURE`, `REF_libai`, `libai=True` appear in `stills.py`, `plan.py`, `webapp/stages.py`, `webapp/apply.py`, `voice.py`, `mix.py`, `motion.py`, `cli.py`, `films.py` | A two-lead test film builds sheets and key frames for both |
| 3 | Make the film patch part of the film: fold `retake.json` and `fixes.json` into `film.py` (or add them to `FILM_RECORDS`), and re-export `shots.json`, `screenplay.md` and `subtitles.srt` before every save | Film v20's saved exports are the old klein-era files. Its `film.py` reads a `retake.json` beside it, which the store does not save there (a copy is in `notes/film_patch/`), so a `pull` of v20 cannot rebuild itself | `pull` of the latest version, then `studio.cli export`, gives byte-identical exports |
| 4 | Book every charge in the journal: Gemini review and listening calls, restores, lip-sync trials, imports at $0 with the real cost where it arose | ≈$19.3 of the retake day's spend was outside the journal, $32.40 was booked for imports that cost nothing, and no bill was ever reconciled | `produce reconcile --charged` matches the provider bills within 3% |
| 5 | Make storage access last a working day: a 12-hour token (`HOURS=12` in `scripts/setup_storage.sh`) or a long-lived secret; deploy the Cloud Run runner if the web app must start retakes | The one-hour token expired at least four times on 16 Dec. Round 7's save waited 2 h 23 min for a new one. The hosted site cannot run asks because Cloud Run was never deployed | A save at hour 8 of a session succeeds without the owner's help |
| 6 | Move the remaining film-specific strings into the film: language (`SPEAKING` "in Mandarin"), the local narrator preset, reverb per speaker, screenplay labels, fonts, the default look line ("historical epic set in Tang dynasty China") | See the table in `reference/14-pipeline-architecture.md` ("Tianmu-specific code to change before scaling") | A film in another era and language builds with no code change |

Also fix the stale documents that still say no request was sent to a live provider (`docs/MODELS.md`, `README.md`,
`studio/providers.py`), so that a new agent is not misled.

**Status on 18 Dec, after round 13** (checked in the code; built and tested offline, not yet used on a real film),
with a time for what is left (an estimate) and what to do without it:

| # | Status | Time left (estimate) | Without it |
|---|---|---|---|
| 1 | Built (round 13): `studio.review` (checks as data, gate, verdicts, the site's verdicts, summary), `studio.fixes` in place of `studio.retake`, `studio.produce drive`, `studio.rounds` (log, scan, the two saves and their checks), `studio.lipsync`; the other gate scripts stay in `eval_utils/` (`checks.md`) | — | — |
| 2 | Open: `libai` / `LIBAI` in 10 `studio/` modules (64 lines; 192 with the tests) | ≈4 h | Write the lead into the `LIBAI` fields and ask for `image:REF_libai`; other characters get sheets from `production.json` `cast` |
| 3 | Built (round 13): `fixes.json` as data, every top-level text file of the film's folder saved, a save refused when the film cannot load from its records alone, the exports made again before each save | — | — |
| 4 | Built (round 13): `studio.ledger` (`show`, `adopt`, `reconcile --bill`), restores and the review's model watch and voice conversion booked, imports booked on their maker. No bill has been reconciled yet | the owner's bill export, then `ledger reconcile` | — |
| 5 | Storage declined: the owner keeps one-hour tokens (17 Dec, OWN-255); `HOURS=12` needs a project inside an organization, which the store's almost certainly is not (15, "Tokens and access"); Cloud Run is not deployed (`docs/CLOUD_RUN.md`, "Status") | None for storage (declined); 1–2 h for Cloud Run | A waiting saver; start retakes from the session, not the site |
| 6 | Partly (rounds 12–13): the screenplay's intro and labels, the credits' rows, the poem page's byline, the lead's sheet sentences and the lip-sync language (`LANGUAGE`) come from the film. Open: `SPEAKING` still says "in Mandarin" (`plan.py`, the reference-audio path); the local Qwen route's narrator preset is `Uncle_Fu` (`voice.py`) | 2–3 h | Nothing breaks for a Mandarin film set in the Tang; otherwise fix it first |
| Docs | Done (round 13), with `tests/test_docs.py` | — | — |

For a film like Tianmu (one lead, Mandarin, the Tang), items 2 and 6 can wait; nothing else blocks it. Stage 0's
"1 h" in `SKILL.md` does not include fixing 2 or 6.

**A different kind of text or lead.** A prose text, a lead who is not the author, and a lead with no portrait are
covered (untested) in `case/04-screenplay-and-shots.md` and `case/05-characters-and-identity.md`.

## The spec to work out before any key frame

Work these out by research and reasoning, write each in `BRIEF.md` with its reason (and the lasting ones in the
bible, `notes/bible.md`), and show them to the owner as pictures, on the reference sheet and a few key frames, before
the clips. The owner: "It's hard to settle this upfront. We need to rely agent to perform deep research and synthesis
/ reasoning to come up with a reasonable spec. I won't be able to know myself, so asking my decisions is mostly
useless." [S4]. Each row shows what Tianmu learnt late and what it cost; most were settled when the owner saw
frames.

| Decision | Tianmu answer | When it was settled | Cost of settling it late |
|---|---|---|---|
| The lead's age, build, mood and reference portrait | Li Bai at about 44, "失意而不失傲骨" (out of favour but unbowed), drawn from the classic portrait the owner supplied | After 12 full films: wrong age and mood (“不要把他画的这么踌躇满志好不好”) [O119] [OWN-207], and the side chat [O123] [OWN-234] | Every Li Bai frame and clip was remade (film v15 frames, v16 clips) |
| Dress and headwear by scene | “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻” [O143]: the 幞头 (futou, soft black official's cap) in the real world, a bare topknot in the dream | Day 5, after questions about whether the futou was right for the Tang [OWN-242] | Hat on in one shot and off in the next [OWN-201]; P06 retaken in round 6 |
| Props and their continuity | A sword, no wine gourd; one clog tooth from B09 on, after B08 pulls it out | Gourds: [OWN-229]; clogs: [O191] [OWN-277] | Retakes of F07, B09, B10 and C01 |
| The look: a reference frame and a saturation ceiling | The original fairyland look; "Color is too saturated" [O131]; "so ornated and saturated. Please go back and just fix the identity issue." [O187] | Twice, on 16 Dec | Two fairyland rounds reverted [OWN-240] [OWN-273] |
| The emotional range of each act | Reality restrained; the fairyland unrestrained (“放开一点好吧” [O128]); B12 the only big gesture; F05 a calm voice-over | 16 Dec [O126] [O128] [OWN-227] | D chapter regenerated; F05 restaged |
| Who speaks on camera, and the bar for lip sync | P07 (the friend) and P08 (Li Bai); the rest is voice-over | Lip sync was flagged in [O119] (#6), again in [O167], and was still partly open at the end [OWN-258] | About $31 of trials; P08 still partly fixed |
| Everyone else must look clearly unlike the lead | The P07 friend: “P07这个敬酒的是友人吗？跟李白撞脸了？” [O127]; later “这个友人看着有点像外国人” ("looks a bit foreign") [O189] | 16 Dec | P07 retaken twice |
| Period-accuracy rules and sources | No glass in the Tang [OWN-220]; no sudden palace on the river [OWN-224]; costume research by scene (`case/03-research-and-ground-truth.md`) | 16 Dec | E01 and E07 remade |
| Story timeline and title cards | The black card "两年后　东鲁" between P05 and P06; P06–P08 one autumn-night pavilion [O123] [O190] | 16 Dec | Card added; P06/P07 made to match [OWN-276] |
| Budget, priorities, loop rules, records | “I approve all the budget needs. Don't worry about budget.” [O124]; “Let's focus on the visual aspects right now, and then the voiceover and score?” [O164]; pause the loop when asked [O188]; record every round to Google Cloud [O156] | 16 Dec | Rounds paused to ask; records rebuilt for earlier rounds |

A brief template to copy into `films/<slug>/BRIEF.md`:

```markdown
# <Title> · brief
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
Cost and time: the estimate and its basis; priorities: <visuals / sound order>
Review: where the owner watches (web app), how notes arrive, how often a cut is shown
```

## The pipeline for every film

The stage table in `SKILL.md` lists the stages, the file to read for each and its gates. For many films, run them
the same way every time:

1. **Research and spec.** Research the period and costume questions with sources
   (`case/03-research-and-ground-truth.md`), and write the spec in the brief and the bible.
2. **Script and plan.** Write `film.py` (`case/04-screenplay-and-shots.md`), export, run `produce plan`, then set
   `production_approved: true` and the budgets for the work you are about to run (`case/18-cost-and-time.md`, "Who
   decides spending").
3. **Cast sheets and key frames.** Make the reference sheet first, then the key frames
   (`case/05-characters-and-identity.md`, `case/06-key-frames.md`). Gate: the identity and lookalike bars
   (`case/13-automated-eval.md`, "Bars"), and the key-frame reviewer's verdict. Show the owner the contact sheet
   before clips: a note costs least here. Save a version per review round.
4. **Voice.** Make, check and measure the narration before any clip: each clip's length comes from it, and the
   journal refuses a clip while the lengths are estimates (`case/10-voice-music-sound.md`). Gate: 0 wrong syllables.
5. **Clips, with the score alongside.** Use Omni first, rewrite the whole prompt on a failure, and move to Seedance
   after two failures (`case/07-clips-and-motion.md`). Gate each clip as it lands (`case/13-automated-eval.md`, "Per clip").
   Speaking shots follow `case/09-lipsync-and-dialogue.md`. The score's gate is the AST instrument check.
6. **Finish and cut.** Mend dropped frames, restore soft clips, grade, mix and render (`case/11-edit-and-finishing.md`).
7. **Audit the cut.** Run the every-frame audit with reviewer subagents (`case/08-continuity-and-coherence.md`;
   `case/13-automated-eval.md`, "Per cut"). Verify each blocker and major with frames before paying for a fix.
8. **Show the owner.** Show the cut in the web app (`reference/16-review-web-app.md`) with a short list of what changed. Run
   the note loop (`case/12-review-loop.md`) until the owner is satisfied or pauses it.
9. **Record every round.** Write the round log, keep old copies, save two bucket versions and run `verify --download`
   (`reference/15-storage-and-records.md`).

## Running several films at once

**Names and folders.** One slug per film. Use `films/<slug>/` in the repository, a work folder per film, and two
bucket refs per film: `films/<slug>` for the work and `experiments/<slug>_review` for the review record (the naming
rule and why Tianmu's differ: `reference/15-storage-and-records.md`, "Names for a new film"). Keep one `notes/ROUNDS.md` per
film, never a shared one.

**Memory and disk (16 GB container, 4 CPU, as measured).**
- The memory limit (about 13.35 GiB) counts the RAM disk (`/dev/shm`). The mix needs about 3 GB of headroom; round 7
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
- Each Tianmu full-cut audit used 9 reviewers (8 shot groups and 1 for continuity; the rule is in 13), and each
  batch took 15–25 minutes.
- Give each agent its own folder, with no deletes outside it.
- Keep the number running at once under about 10, and watch the disk.
- Never let a reviewer's report stand for a fix: the main session checks the frames itself.

**The owner.**
- Batch the owner's review per film. One web-app library can show every film.
- Label every finding with the cut version and the frame. The frame total on a Watch screenshot tells you which cut
  the owner watched: in Tianmu, /16667 was v17, and /16613 was v18 (the player shows the last frame's index, one less
  than the frame count: `studio/ui/src/work/player.tsx`; v19 would show /16612).
- Keep a lock list of approved shots for each film (`notes/locks.md`; `case/12-review-loop.md`, "The lock list").
  Changing a locked shot needs the owner's yes.

## Metrics to track per film

Record these in each film's round log, so that films can be compared and the pipeline's gains measured.

| Metric | Tianmu (baseline) | Aim for the next film |
|---|---|---|
| Owner notes on the first cut they watch | 31 (21 in [O119], 10 in [O120]) | under 10 |
| Owner-raised issues over the whole film | 139 (OWN-001…054 and OWN-201…285) | under 50 |
| Clips failing review on the first pass | 21 of 60 (35%) | under 20% with per-model prompts from the start |
| Shots moved from Omni to Seedance | 15 of 62 | as few as the agreed look allows, decided after two failures each |
| Issues found by the first every-frame audit | 273; 117 in the round 5 re-audit | falling every round; the audit pass bar (13, "Bars") met before the owner watches |
| Fix rounds on the retake day | 7 (16 Dec), after 12 full films on 14 Dec | 2–3 |
| Provider spend | ≈$617 in all; ≈$361 on the retake day | ≈$190–220 to the first complete cut, ≈$60–70 per round (estimate) |
| Time to a first complete cut | CPU prototype the same day (12 Dec, about 10 h); first API film on day 3 (14 Dec), after the model comparison | about one working day on the chosen stack |
| Time lost waiting for storage access | about 2.5 h on 16 Dec | none |

## What not to repeat

The full list with evidence is in `case/20-dead-ends.md`. The ones that matter most for scale are listed here.

- **Frame-level compositing or segmentation** to fix one face. The owner stopped it: "Stop, don't do segmentation
  please" [O147].
- **Changing approved work while fixing something else.** “Why are you modifying the 仙境scene? Existing one is very
  good.” [O199]. Change only what the note names.
- **A 1 fps video judge.** It calls all motion "morphing". Use at least 6 fps and 1280 px, and treat its findings as
  hints.
- **Letting Gemini name instruments.** Use AST, which was calibrated on real instruments.
- **Retrying at 1080p to fix softness.** Restore the clip instead, and check that the frame count is unchanged.
- **Comparing models again for every film.** Reuse the stack chosen in `case/02-models-and-routes.md`, unless the routes
  change. Tianmu's comparison cost $144.73. One exception to weigh: the owner twice found Nano Banana 3's landscapes
  more real than GPT's: for a landscape-heavy text, see `case/02-models-and-routes.md`, "A landscape-heavy film: test
  before you commit".

## Pointers

- Gaps and debts to fix: `reference/14-pipeline-architecture.md`, "Known gaps and debt"; the source notes are saved in
  `store://experiments/film_studio_skill_sources` (latest version), `extract/architecture.md` §6.3 and §8.
- Recommended evaluation design and reviewer briefs: `case/13-automated-eval.md`; the same record's
  `extract/eval_automation.md` §4.
- Cost model: `case/18-cost-and-time.md`.
- Every owner issue, with evidence and fix: `case/issues/INDEX.md`.
- The owner's messages in full: `case/appendix/owner-voice.md`.
