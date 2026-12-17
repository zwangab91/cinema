# 00 · Quick start: a new film in one page

> **Read this when** you start a new film and want the order of work and the commands before reading the topic files.

**In short**:
- Get the day-1 brief and the budget first (`19-scaling-playbook.md`). Don't spend before the owner says yes.
- Do the work in this order: research → script → cost → cast sheet → key frames → voice and score → clips → finish
  → cut → audit → owner → record.
- Every stage has a gate. Nothing moves on until its gate passes, and the owner never sees a cut that skipped one.
- Save to the bucket after every stage and every round, and check each save. The container's RAM disk can be wiped
  at any time.

## Before you start

- **The repository.** The cinema repo, `studio/` package. Read `CLAUDE.md` (the records rule) and `docs/STORAGE.md`.
- **The environment.**
  - Set the work root and models: `export CINEMA_WORK=<work root> CINEMA_MODELS=<models>`.
  - Keys go in as proxy network secrets. Put placeholders only in `GEMINI_API_KEY` and `FAL_KEY`; never put a real
    key in a variable, a script or a commit.
  - Storage needs a token (or the proxy secret for the storage host). Ask for one that lasts a working day
    (`HOURS=12` in `scripts/setup_storage.sh`).
- **Local models** for the checks: `python -m studio.fetch fonts samples whisper-turbo clap-music`.
- **Memory.** About 13.6 GB, and the RAM disk counts against it. Keep about 3 GB free for the mix and the render.

## The steps

1. **Brief and research.** Fill in the day-1 brief with the owner (`19-scaling-playbook.md`). Research the period,
   costume and places with sources (`03-research-and-ground-truth.md`). Write `notes/bible.md` and
   `notes/decisions.md`.
2. **Script.** Write `films/<slug>/film.py` (`04-screenplay-and-shots.md`). Export it:

   ```bash
   python -m studio.cli export films/<slug>
   ```

   Check that `screenplay.md` reads as the story and that every shot has a still prompt, a video prompt and its
   checklists.
3. **Cost.** Plan the requests and their prices:

   ```bash
   python -m studio.produce plan films/<slug> --items
   ```

   Show the owner the total and a cap, and wait for a yes. Then set `production_approved: true` in
   `production.json` (`18-cost-and-time.md`).
4. **Cast sheet first.** Make the lead's reference sheet before any key frame (`05-characters-and-identity.md`):

   ```bash
   python -m studio.produce run films/<slug> --only image:REF_<lead>
   ```

   Gate: the face matches the owner's reference picture and the bible. Save a version.
5. **Key frames.** Make them in batches (`06-key-frames.md`):

   ```bash
   python -m studio.produce run films/<slug> --only image --max-new-jobs 20
   ```

   Gate: identity ≥ 0.70 against the sheet, no other face that scores as the lead, the key-frame reviewer's verdict,
   and the owner's approval of the look. Save a version per review round.
6. **Voice and score.** Run them while the clips run (`10-voice-music-sound.md`). Gate: Whisper with pinyin finds 0
   wrong syllables, and the AST instrument gate passes for every cue.
7. **Clips.** Run Omni first (`07-clips-and-motion.md`):

   ```bash
   python -m studio.produce run films/<slug> --only video --max-new-jobs 10
   ```

   - Gate each clip as it lands: `python -m studio.qc films/<slug> --only <id>`, then identity, softness and
     dropped frames, then the eye reviewer's verdict (`13-automated-eval.md`).
   - When a clip fails, rewrite its whole prompt. After two failures, move the shot to Seedance.
   - For speaking shots, follow `09-lipsync-and-dialogue.md`.
8. **Finish.** Mend, restore, grade, mix and cut (`11-edit-and-finishing.md`):

   ```bash
   python -m studio.mend films/<slug>
   ```

   ```bash
   python -m studio.timeline films/<slug> && python -m studio.mix films/<slug>
   ```

   ```bash
   python -m studio.edit films/<slug> && python -m studio.qc films/<slug>
   ```

   Gate: about −16 LUFS integrated and a peak of at most −1 dBFS; titles, subtitles and cards are right.
9. **Audit.** Before the owner watches, run about 8 shot-group reviewers plus 1 continuity reviewer on every frame of
   the cut (`08-continuity-and-coherence.md`, `13-automated-eval.md`). Check each blocker and major with frames
   yourself, then fix them.
10. **Owner.** Show the cut in the web app (`16-review-web-app.md`). Treat each batch of notes as a sample of fault
    classes, fix the causes, and change only what the notes name (`12-review-loop.md`). The issue catalogue
    (`issues/INDEX.md`) lists every fault class the Tianmu owner found.
11. **Record.** At the end of every stage and every round, write `notes/ROUNDS.md` and keep old copies of changed
    files. Then save the work folder and the review record, and check both saves (`15-storage-and-records.md`):

    ```bash
    python -m studio.store save films/<slug> --what "<what changed>" --keep-renders
    ```

    ```bash
    python -m studio.store verify <ref>@<N> --download
    ```

    Report the version numbers to the owner.

## Never

- Never spend before the owner approves a total. Never retry a paid request automatically; settle an unknown
  outcome with `produce reconcile`.
- Never change a shot the owner approved while fixing another. Show before and after when you have to.
- Never trust a model's review alone. Scripts and Gemini give hints; frames give verdicts.
- Never let the RAM disk or the scratchpad be the only copy of anything.
- Never commit films, generated media, `production.json` or keys. Run the secrets scan before every commit
  (`17-operations-and-safety.md`).
