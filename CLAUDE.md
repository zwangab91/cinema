# Working rules for this repository

## Goal loops: a detailed record of every iteration in Google Cloud

The owner's standing rule (quoted): "REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF
EVERYTHING in every iteration to Google Cloud."

A goal loop is any repeated fix → check cycle (retakes and reviews, audit rounds, mix passes). At the end of every
iteration, before the next one starts:

1. **Write the round log** in the work folder's `notes/` (for a film, `notes/ROUNDS.md`, with the decisions in
   `notes/decisions.md`). Record:
   - what each check found, and the evidence;
   - what was fixed and how;
   - who decided what, with the owner's words quoted;
   - every verdict;
   - what was spent;
   - what is still open.
2. **Keep the old copy of every file you change.** Before changing a file, save a copy named by round (for example
   `fixes.rNpre.json`). Keep every run log.
3. **Save a new version to the bucket** (`python -m studio.store save ...`; see `docs/STORAGE.md`). Save two things:
   - The work folder: the journal (which holds every take, the rejected ones too), the notes and the renders.
   - The companion review record: the verdicts with their evidence, the old copies, the scripts, the logs, and the
     conversation record (owner's messages, replies and compaction summaries, with no tool output, addresses or keys).
4. **Check it:** run `verify --download` on both versions. Then say in the round's report which version numbers were
   saved.

Never let the container's RAM disk (`/dev/shm`) or the scratchpad be the only copy of anything a later round or a
later session would need. Run the secrets scan before every commit, and never put keys or personal addresses in a
saved record.
