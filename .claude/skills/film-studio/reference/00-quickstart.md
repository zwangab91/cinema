# 00 · Quick start: a new film in one page

> **Reference: the studio's tools.** How the cinema studio's commands, files and services worked after Tianmu (Dec 2026), with Tianmu's experience of them. The code is the authority: where this page and the code disagree, trust the code and correct the page.

> **Read this when** you start a new film and want the order of work and the commands before reading the topic files.

For an existing film, start with [the recut workflow](../case/21-recut.md). In Codex Cloud,
follow `docs/CLOUD_EDIT.md` in the repository for the attached identity, the private working
directories and the two authorized save destinations. The example paths below are for a new film.

**In short**:
- Work out the film's spec yourself, by research and reasoning, and show it to the owner early as pictures
  (`reference/19-scaling-playbook.md`). Choose models for quality, paid ones included, and report what you spend.
- The usual order: spec and estimate → research → script → cost → cast sheet → key frames → voice → clips
  (the score alongside) → finish → mix and cut → audit → owner → record. The voice comes before the clips because
  each clip's length comes from the measured narration: the journal refuses a clip while the lengths are estimates.
- Confirm the current task's budget and permitted services before any paid test. Check prior charges
  and pending reservations on resume. Prior examples grant no spending authority.
- Every stage has a gate. Nothing moves on until its gate passes, and the owner never sees a cut that skipped one.
  The numbers of the gates are in `case/13-automated-eval.md`, "Bars".
- Save to the bucket after every stage and every round, and check each save. The container's RAM disk can be wiped
  at any time.

## Before you start

- **The repository.** The cinema repo, `studio/` package. Read `CLAUDE.md` (the records rule) and `docs/STORAGE.md`.
- **The pipeline is still partly Tianmu-shaped.** Of the six changes planned before film #2, round 13 built the
  review loop, the film's fixes as data and the spend ledger; the lead is still the `LIBAI` fields and the
  reference-audio prompt still says Mandarin. Status and what breaks without each: `reference/19-scaling-playbook.md`,
  "Before film #2". The loop's commands are in `reference/14-pipeline-architecture.md`, "The retake loop as studio
  commands".
- **The environment.**
  - Set the work root and models: `export CINEMA_WORK=<work root> CINEMA_MODELS=<models>`.
  - Keys go in as proxy network secrets. Put placeholders only in `GEMINI_API_KEY` and `FAL_KEY`; never put a real
    key in a variable, a script or a commit.
  - In Codex Cloud use the scoped OIDC connection. For the older token-based setup only, see
    [storage and records](15-storage-and-records.md).
- **Local models** for the checks: `python -m studio.fetch opencv fonts samples whisper-turbo clap-music` (`opencv`
  is the two face models every identity check needs; `--help` lists every name).
- **Memory.** About 13.35 GiB (13,674 MiB), and the RAM disk counts against it. Keep about 3 GB free for the mix and the
  render.

## The steps

1. **Research and spec.** Research the period, costume and places with sources
   (`case/03-research-and-ground-truth.md`), and write the spec in `BRIEF.md` and `notes/bible.md`, each choice with its
   reason (`reference/19-scaling-playbook.md`). The owner judges it on the reference sheet and the first key frames.
2. **Script.** Write `films/<slug>/film.py` (`case/04-screenplay-and-shots.md`). Export it:

   ```bash
   python -m studio.cli export films/<slug>
   ```

   Check that `screenplay.md` reads as the story and that every shot has a still prompt, a video prompt and its
   checklists.
3. **Cost.** Plan the requests and their prices:

   ```bash
   python -m studio.produce plan films/<slug> --items
   ```

   Shot lengths are estimates until the voice is measured (step 6). If most shots are landscapes with no people, run
   the small landscape test now, before the routes are fixed (`case/02-models-and-routes.md`, "A landscape-heavy film",
   under $1), and price the plan with its pick. Then set `production_approved: true` and the budgets in
   `production.json` for the work you are about to run, and report the total (`case/18-cost-and-time.md`).
4. **Cast sheet first.** Make the lead's reference sheet before any key frame (`case/05-characters-and-identity.md`).
   Today the lead's request is always `REF_libai`, whatever the lead is called (the lead is written into the
   `LIBAI` fields of `film.py`); a `REF_<lead>` id needs the `CAST` change in `reference/19-scaling-playbook.md`:

   ```bash
   python -m studio.produce run films/<slug> --only image:REF_libai
   ```

   Gate: the face matches the owner's reference picture and the bible. Save a version.
5. **Key frames.** Make them in batches (`case/06-key-frames.md`):

   ```bash
   python -m studio.produce run films/<slug> --only image --max-new-jobs 20
   ```

   Gate: the identity and lookalike bars against the sheet and the key-frame reviewer's verdict. Show the owner the
   contact sheet before clips: a note costs least here. Save a version per review round.
6. **Voice.** Make the narration, check it and measure it, so that every shot gets its real length
   (`case/10-voice-music-sound.md`):

   ```bash
   python -m studio.produce run films/<slug> --only speech --max-new-jobs 10
   ```

   ```bash
   python -m studio.voicecheck films/<slug> && python -m studio.timeline films/<slug>
   ```

   Gate: Whisper with pinyin finds 0 wrong syllables. Run `produce plan` again: the clip prices are now exact.
7. **Clips.** Run Omni first (`case/07-clips-and-motion.md`). Make the score (`--only music`) alongside; its gate is the
   AST instrument check (`case/10-voice-music-sound.md`).

   ```bash
   python -m studio.produce drive films/<slug> --only video --max-new-jobs 10 --gate 1
   ```

   - Each clip is gated as it lands (`studio.review gate`: `studio.qc` on the part used; add `--look` to have a model
     watch it against the shot's checks). Then identity, softness and dropped frames, then the eye reviewer's
     verdict, recorded with `python -m studio.review verdict films/<slug> <SHOT> --round N --by <who> --verdict
     use|trim|fix|retake …` (`case/13-automated-eval.md`). `python -m studio.review summary films/<slug> --round N`
     lists what is left.
   - When a clip fails, rewrite its whole prompt with `python -m studio.fixes shot films/<slug> <SHOT> --round N --by
     <who> --note "…" --set video="…"`. After two failures, move the shot to Seedance.
   - For speaking shots, put `lipsync=dict(...)` on the shot and use `studio.lipsync` (`case/09-lipsync-and-dialogue.md`).
8. **Finish, mix and cut.** Mend, restore, grade, mix and cut (`case/11-edit-and-finishing.md`):

   ```bash
   python -m studio.mend films/<slug>
   ```

   ```bash
   python -m studio.timeline films/<slug> && python -m studio.mix films/<slug>
   ```

   ```bash
   python -m studio.edit films/<slug> && python -m studio.qc films/<slug>
   ```

   `studio.qc` checks the clips, not the finished file. Check the file itself: its frame count against the
   timeline, a full decode, the loudness of the encode (`case/11-edit-and-finishing.md`, "Checks"), and titles,
   subtitles and cards on screen. Gate: the loudness bar (`case/13-automated-eval.md`, "Bars").
   Re-run `studio.timeline` after any change to a shot grade, a cue or a shot's length, before `mix` and `edit`:
   `edit` reads grades and lengths only from `timeline.json` (`reference/14-pipeline-architecture.md`).
9. **Audit.** Before the owner watches, run the every-frame audit with reviewer subagents
   (`case/08-continuity-and-coherence.md`; `case/13-automated-eval.md`, "Per cut"). Check each blocker and major with frames
   yourself, then fix them.
10. **Owner.** Show the cut in the web app (`reference/16-review-web-app.md`). Treat each batch of notes as a sample of fault
    classes, fix the causes, and change only what the notes name (`case/12-review-loop.md`). The issue catalogue
    (`case/issues/INDEX.md`) lists every fault class the Tianmu owner found.
11. **Record.** At the end of every stage and every round, write the round's head (`python -m studio.rounds start
    films/<slug> --round N`, then the owner's words and decisions in `notes/rounds/rN.md`) and keep old copies of
    changed files. Then one command makes `notes/ROUNDS.md` again, scans for secrets, saves the work folder and the
    review record and verifies both (rehearse it first with `--rehearse`):

    ```bash
    python -m studio.rounds save films/<slug> --round N --ref films/<slug> --review-folder <review folder> \
        --review-ref experiments/<slug>_review --keep-renders --what "R<N> <what changed>" --transcript <session>.jsonl
    python -m studio.ledger show films/<slug>      # the round's spend, for the report
    ```

    Substitute the round number for N in the label. Report both verified version numbers.
    Standalone storage commands below illustrate individual operations outside the scoped cloud edit.

    ```bash
    python -m studio.store save films/<slug> --keep-renders --what "Round N: <what changed>" --note "<the owner's words>"
    python -m studio.store save experiments/<slug>_review --folder <review folder> --what "Round N: <what it adds>"
    ```

    ```bash
    python -m studio.store verify films/<slug>@<N> --download
    python -m studio.store verify experiments/<slug>_review@<M> --download
    ```

## Never

- Never spend without a plan and a price, and report what you spent [O124] [S4]. Never retry a paid request
  automatically; settle an unknown outcome with `produce reconcile`.
- Never change a shot the owner approved while fixing another. Show before and after when you have to.
- Never trust a model's review alone. Scripts and Gemini give hints; frames give verdicts.
- Never let the RAM disk or the scratchpad be the only copy of anything.
- Never commit what the list in `reference/17-operations-and-safety.md` ("The secrets scan") names, and run that scan before
  every commit and every save.
