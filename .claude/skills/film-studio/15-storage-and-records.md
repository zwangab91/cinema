# 15 · Storage and records: the bucket, versions and the record rule

> **Read this when** you finish a round of any fix → check loop, save or load a film, answer a question about what
> is stored, or start a new session that must pick up earlier work.

**In short**

- **The container is temporary.** The RAM disk (`/dev/shm`) and the scratchpad can vanish at any time; on 17 Dec
  the container restarted at about 00:19 and the RAM disk was wiped. The cinema bucket is the only lasting copy.
- **End every loop iteration with the record:** round log, old copies of changed files, two saves (the work folder
  and the companion review record), then `verify --download` on both. Name the saved version numbers in your report.
  This is the owner's standing rule [O156].
- **A version is an immutable snapshot.** Nothing is ever deleted or overwritten outside `renders/`; media are
  content-named. A wrong version cannot be patched: the next version carries the fix.
- **Saving needs a one-hour token the owner mints.** Start a waiting saver at once when the token is dead, rehearse
  big saves against the fake bucket, and tell the owner which version the studio shows.
- **Check what a save left out.** `save` lists every file it passes over; read that list and `show --files`. Two
  store bugs dropped files silently in Tianmu (the cut of v16; seven kinds of record in v16–v18).

## The rule, verbatim

The owner [O156]: “REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in
every iteration to Google Cloud.”

It is in the cinema repo's `CLAUDE.md` (commit `bf2e1e5`, 16 Dec 16:23). The section, word for word:

> ## Goal loops: a detailed record of every iteration in Google Cloud
>
> The owner's standing rule (quoted): "REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF
> EVERYTHING in every iteration to Google Cloud."
>
> A goal loop is any repeated fix → check cycle (retakes and reviews, audit rounds, mix passes). At the end of every
> iteration, before the next one starts:
>
> 1. **Write the round log** in the work folder's `notes/` (for a film, `notes/ROUNDS.md`, with the decisions in
>    `notes/decisions.md`). Record:
>    - what each check found, and the evidence;
>    - what was fixed and how;
>    - who decided what, with the owner's words quoted;
>    - every verdict;
>    - what was spent;
>    - what is still open.
> 2. **Keep the old copy of every file you change.** Before changing a file, save a copy named by round (for example
>    `fixes.rNpre.json`). Keep every run log.
> 3. **Save a new version to the bucket** (`python -m studio.store save ...`; see `docs/STORAGE.md`). Save two things:
>    - The work folder: the journal (which holds every take, the rejected ones too), the notes and the renders.
>    - The companion review record: the verdicts with their evidence, the old copies, the scripts, the logs, and the
>      conversation record (owner's messages, replies and compaction summaries, with no tool output, addresses or keys).
> 4. **Check it:** run `verify --download` on both versions. Then say in the round's report which version numbers were
>    saved.
>
> Never let the container's RAM disk (`/dev/shm`) or the scratchpad be the only copy of anything a later round or a
> later session would need. Run the secrets scan before every commit, and never put keys or personal addresses in a
> saved record.

The rule grew from earlier requests: “I also want our complete edit histories saved as previous separate versions in
Google Cloud with proper folder structure and names, together with the rationale of the edits.” [O050]; “Don't forget
about the exact prompt used for each image, and the prompt editing/ modifications we did, together with rationales.”
[O051]; “Before clip generation, Please remember to save our new scene keyframes, new prompts, etc. (and everything
else) to a new version in the bucket.” [O149]; “Have you regularly documented your findings in each round and the fix
we did and the artifacts to the Google Cloud? Otherwise the record will be lost after compatifying.” [O154].

## Inputs and outputs

**In:** the work folder (`$CINEMA_WORK/<id>`, in Tianmu `/dev/shm/rt/work`), the film's folder in the repo
(`films/<id>/`: `film.py` and its exports), the review folder you staged, and a working storage token.

**Out:** two new versions in the cinema bucket, for example `experiments/tianmu_full_gpt-image-2.6@20` and
`experiments/tianmu_retake_review@5`, each checked byte for byte, and their numbers in the round report.

## The store

Code: `studio/gcs.py` (the bucket over Cloud Storage's JSON API), `studio/store.py` (what is kept, versions, save,
pull, verify), settings in `studio/store.json`, tests in `tests/test_store.py` against `tests/gcs_fake.py`.

| Command (`python -m studio.store …`) | What it does |
|---|---|
| `plan films/<id> [--manifest FILE]` | What a save would hold and leave out. No bucket access needed |
| `save films/<id> --what "…" [--render REL …]` | Save the work folder as the next version, if anything changed |
| `save experiments/<id> --folder DIR --from films/<id>@N` | Save a plain folder (the review record) as an experiment's next version |
| `films [--area experiments]` | List films with their latest version |
| `history films/<id>` | Every version: time, who, what |
| `show films/<id>[@N] [--files]` | One version's record; `--files` lists every file and render |
| `pull films/<id>[@N] [--renders] [--no-media] [--work] [--film-dir]` | Write a version back into a work folder |
| `verify films/<id>[@N] [--download] [--local]` | Size and MD5 of every object; `--download` reads every byte and checks SHA-256; `--local` compares with disk |
| `readable films/<id>[@N]` | Write a version's records as plain files beside it, if missing |
| `bucket` | The bucket's settings and contents; a check that access works |

`save` also takes `--note`, `--by`, `--commit` (default HEAD), `--link`, `--session`, `--keep-renders`, `--force`
(save even if nothing changed), `--dry-run` (read the bucket, write nothing), `--work`, `--film-dir` and `--folder`.
Upload workers: `CINEMA_STORE_WORKERS` (default 6).

**Layout:**

```text
<area>/<id>/versions/000001.json        one record per save: the film on paper, the small JSON records, a map of every file
<area>/<id>/versions/000001/<record>    the same records as plain files, to read in the console
<area>/<id>/media/<path>/<stem>.<hash8><ext>   what the models made, content-named, never overwritten
renders/<area>/<id>/<path>              the cut, the mix and stems: latest only
renders/<area>/<id>/<path>/<stem>.<hash8><ext> an earlier cut kept beside it (save --keep-renders)
```

`<area>` is `films` or `experiments`. The cut is the edit's `out/<SLUG>.mp4`, SLUG from the film's `film.py`, whatever
id the film is saved under.

**What is kept:**

| Kind | Examples | Kept |
|---|---|---|
| Records | `film.py`, `screenplay.md`, `shots.json`, `subtitles.srt`, `timeline.json`, `stills/prompts.json`, `voice/voice.json`, `score/score.json`, `mix/mix.json`, `production.json`, `journal/attempts.json`, `spend.json`, `accepted.json`, `clips/mended.json`, `clips/restored.json`, the text of `notes/` | every version, as text and as plain files |
| Media | key frames and old takes, every voice and score take, clips, handoffs and receipts, `voice/parts/old/`, `stills/imported/`, `cast/`, `clips/*.npy`, the notes' pictures | every take, forever |
| Renders | the cut, delivery copies, the mix and stems | latest only; earlier cuts with `--keep-renders` |
| Scratch | embedding caches, previews, check images, rough cuts, the edit's parts, model downloads, `journal/hashes.json`, `journal/requests.json` | never saved; `save` names each file it passes over |

**How a save works:** files first, then renders, the version record last, so no version points at a missing file.
Writes are create-only (a version number is taken only if free). Big files go up in resumable pieces (4 MiB and 16
MiB chunks) with MD5 checked by Cloud Storage and SHA-256 in the metadata. A save cut short by a dropped connection
or an expired token carries on from what reached the bucket when run again. The save reads the journal under its
lock, so it stops while a `studio.produce` command is running; run it again afterwards.

**How a pull works:** it checks every file's SHA-256. It merges the journal (a request sent from this folder since
the version stays on record, so you cannot pay twice for it) and keeps an existing `production.json` (it holds the
budgets given on this machine).

**Retention:** Autoclass down to Archive, 30-day soft delete, no deletion rule. The code has no delete, and the
service account could not delete or overwrite outside `renders/`.

## Method: what to save after every round

1. **Back up before you change.** Copy each file under a new, unique, round-named name: `fixes.r7pre.json`,
   `production.r6paidpre.json`, `decisions.round7_token_pre.md`, `store.r7keeppre.py`. Never reuse a name. Write
   changes to a temp file and rename it, because a deduplicated file may be a hard link (rule 6).
2. **Write the round log** in `notes/ROUNDS.md`: one section per round with what each check found and where the
   evidence is, the free fixes, the paid retakes with their prompts and cost, every verdict, the spend table, and
   "Still to do". Write decisions in `notes/decisions.md`, dated, marked "(director)" or "(my calls, within the
   director's brief)", with the owner's words quoted.
3. **Keep every cut.** Save renders with `--keep-renders`, so each cut is content-named and kept.
4. **Stage the companion review record** as a plain folder: verdicts with evidence (`eye/`, reviewers' `issues.json`,
   crops), every `*pre*` copy, every run log, the scripts as they are now, the briefs, comparison takes made outside
   the journal, and the conversation record (step 5). Add a `README.md` that says what each folder holds and what
   this version added.
5. **Regenerate the conversation record** with `session_log.py`: `session_log.md` (owner's messages and replies),
   `session_summaries.md` (every compaction summary; 63 by 16 Dec 16:24), `session_subagent_reports.md`. No tool
   output; emails, keys and addresses scrubbed. Never upload the raw transcript (it holds the email address and
   environment internals). Copy the owner's pasted pictures, leaving out any that show account details (34 of 39
   went in; 5 were left out).
6. **Scan for secrets** before uploading anything with text in it (see 17 for the pattern). Stop on any hit.
7. **Rehearse a big or new kind of save** against the fake bucket: save, pull back, compare file by file
   (`tests/gcs_fake.py`; Tianmu's rehearsals all ended with 0 differences, one at 2.77 GB).
8. **Save both versions:**

   ```bash
   python -m studio.store save experiments/<film-run> --work <work> --film-dir films/<id> --keep-renders \
     --what "Round N: …" --note "Asked: … (owner, quoted)" --link "<review page>" \
     --by "Claude Code (cloud session)" --commit HEAD --session <session id>
   python -m studio.store save experiments/<review-record> --folder <review_save> --what "…" --link "…"
   ```

9. **Verify both:** `python -m studio.store verify experiments/<film-run>@N --download` and the same for the review
   record. Wait until each save has finished: a verify that runs during a save reports missing objects (v17's first
   verify reported 10).
10. **Read what the save skipped,** and check that the cut is listed (`show …@N --files`).
11. **Report** the version numbers and the verify line, e.g. "VERIFY: 2 versions, 0 with problems". Add the rows to
    `docs/STORAGE.md` (commit separately, after the secrets scan).

## The two records

| Record | Area/id in Tianmu | Holds |
|---|---|---|
| The work folder | `experiments/tianmu_full_gpt-image-2.6` (v15–v20 for the retake) | the film on paper, the journal (every take, rejected ones too), the notes (`ROUNDS.md`, `decisions.md`, `bible.md`, `costume_research.md`, `owner_notes_r7.md`, `CHANGES.md`, `clip_prompts.json`, `frame_prompts.json`, `film_patch/`), media, renders |
| The companion review record | `experiments/tianmu_retake_review` (v1–v5) | everything that is not the film: verdicts and evidence, `*pre*` copies, logs, scripts, comparisons, the session record |

What each review version added:
- **v1** (with film v15): `pages/`, `review_gpt/`, `audit/` (the frame-by-frame audit of v14), `comparisons/` (the
  stopped segmentation trial in `comp/`), `scripts/`, `logs/`. 5,035 files, 1,674 MB.
- **v2** (with v16): `clip_round/` (`review/`, `backups_and_logs/`, `audit2/`, `scripts/`, `sfx_trials/`) and
  `session/`. 2,482 new files, 753 MB.
- **v3** (with v18): `rounds_5_7/` (`audit2/`, `audit3/`, `review/`, `fs/`, `lipcmp/`, `d01_check/`, `revoice/`,
  `scripts/`). 8,165 files, 5,098 new, 1,565 MB.
- **v4** (with v19): `rounds_5_7/fs/r7_fix/` (with `restore/`, `cutcheck/`, `logs/`), `r7_lip/`, `r7_upscale/`,
  `work_extras/` (36 work files the store had skipped), `session/owner_images/`. 8,989 files, 830 new, 1,374 MB.
- **v5** (with v20): `save19.log`, the `*pre*` copies from before the token change, `setup_storage_check/`. 9,003
  files, 18 new, 19 MB.

## Tokens and access

1. A cloud session cannot sign in to Google Cloud. The owner runs `scripts/setup_storage.sh` in Cloud Shell:
   `bash <(curl -fsSL https://raw.githubusercontent.com/<owner>/cinema/main/scripts/setup_storage.sh)`. It creates
   what is missing (bucket, service account, the owner's right to act as it) and prints a **one-hour** token.
2. The owner pastes the token into the secure form for `storage.googleapis.com`, or adds it as a network secret for
   that host (type bearer) in the environment's settings. The proxy adds it to requests; code and chat never see it.
   The studio sends the placeholder `added-by-the-session-proxy`. Outside a session, `CINEMA_GCS_TOKEN` holds it.
3. The token can read and add files in this one bucket and replace files under `renders/` (object viewer and creator,
   legacy bucket reader, and object user on `renders/` only).
4. If the paste fails with 401 "Invalid Credentials": paste only the token string, no "Bearer ", no line breaks,
   then save.
5. Remove an expired token from the environment: a dead token makes the proxy refuse every request to that host.
6. **Longer tokens:** `HOURS=12 bash <(curl …)` asks for 12 hours (Google's limit, 43,200 s), which needs the
   organization policy `constraints/iam.allowServiceAccountCredentialLifetimeExtension` to name the store's account.
   Otherwise the script shows Google's reason and prints a one-hour token. A newly named account can take about 15
   minutes. Commit `ad9a5ce` (on main as `aa4f2f4`). **Unclear whether it works on this project:** it was tested only
   against a stand-in gcloud, and a project with no organization above it usually cannot set the policy. The owner's
   first `HOURS=12` run settles it.
7. **A token is needed only for a save.** When it is dead, start a waiting saver and keep working. Tianmu's
   `save_when_token*.sh` probed every 30 s (up to 225 tries) by asking the bucket for the latest version number; when
   the token worked it rebuilt the session record, scanned it for secrets (exit 5 on a hit), saved both versions and
   verified them.
8. `request_credential` was refused twice with "session too long" [O151]; the owner then edited the network secret in
   the environment's settings by hand.

Token expiries seen: 14 Dec before 09:40 and about 13:54; 15 Dec before 00:17; 16 Dec by 04:56 (no save in the
morning's key-frame work), about 12:23, 16:23, 17:27 and 21:12. Refreshes: [O152] 12:32, [O159] 16:27, [O186] 19:48,
[O203] 23:35. The owner asked: “How do I increase the retention of the secret so that I don't have to refresh the
token too often?” [O204]

## Rules

1. **Never let the RAM disk or scratchpad hold the only copy.** Why: they vanish. Evidence: the 17 Dec restart (about
   00:19) wiped `/dev/shm`; the notes were pulled back from the bucket at 00:29–00:30. It was harmless only because
   v19, v20 and review v4, v5 were saved and verified by 23:55. `cast/libai.png` (the Li Bai picture made from the
   owner's portrait) lived only on the RAM disk until v19.
2. **Save at the end of every round, not later.** Evidence: the 14 Dec key-frame rounds were rebuilt afterwards from
   the journal (`installs.py`, `rounds.py`, `build_history.py`; 28 saves). After v15 at 12:34 on 16 Dec, the round
   notes existed only on the RAM disk until the owner asked [O154] at 16:18.
3. **Save both records every round.** Evidence: round 5 saved v17 with no companion review version; its evidence went
   into review v3, a round later.
4. **Check the save's file list, not only its bytes.** Evidence: v16 passed `verify --download` but held no cut.
5. **Every new kind of record goes into the keep-list the day it is introduced.** Evidence: mend notes, restore notes,
   the cast picture, handoffs, old voice lines, imported frames and mouth curves were skipped in v16–v18.
6. **Never write in place to a file that may be hard-linked; back up under a new name.** Evidence: `fixes.r7pre.json`
   was overwritten through a hard link after a dedup and had to be restored from the bucket.
7. **Lock files that parallel runs write.** Evidence: concurrent writers clobbered `receipts.json`; it was rebuilt
   from logs, and the restore step now takes an fcntl lock.
8. **Answer storage questions from the bucket.** Evidence: the O161 answer ("edit5 is in v16") was wrong.
9. **Tell the owner which version the studio shows** when a save waits for a token. Evidence: the owner reviewed v17
   while v18 waited (12).
10. **Keep readable copies.** The owner reads records in the console: “Which files are the stories and prompts?”
    [O011]. Records are written as plain files under `versions/<n>/`.

## Checks

- `verify --download` on both versions: "0 with problems". In Tianmu every save since 13 Dec ended this way
  ("VERIFY: 28 versions, 0 with problems" on 14 Dec; "VERIFY: 2 versions, 0 with problems" at 23:45 on 16 Dec).
- `show <ref>@N --files` lists the cut (`renders/…/out/<SLUG>.<hash8>.mp4`) and every new kind of record.
- The `save` output's skipped list holds only scratch.
- Before a save: the secrets scan of the session record and notes is clean.
- After a save: the version's row is in `docs/STORAGE.md`.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| v16 (1,125 files, 5,902 MB) holds no cut; the site shows its animatic [O162, O163] | The store looked for `out/tianmu_full_gpt-image-2.6.mp4` (the bucket id) instead of `out/tianmu.mp4` (the film's SLUG) and passed over the 817 MB cut without a word | `film_slug()` (commit `530cf1d`), test `test_a_film_saved_under_another_id_keeps_its_cut`; v17 carries its cut | v16's exact cut is gone. A rebuild from v16's files would be v17's picture with an earlier D02 take and an older mix; left to the owner [OWN-253] |
| Claude told the owner "edit5 is in v16" [O161] | Answered from memory | Corrected about 30 minutes later | Rule 8 |
| Seven kinds of record missing from v16–v18 [O202] | The keep-list predated mend, restore, cast and handoff records | Commit `af8d8a1`: new `WORK_RECORDS` and `MEDIA` patterns, a folder glob, `save` prints every file it passes over (37 store tests) | v19 is the first complete version; review v4 `work_extras/` holds copies |
| Intermediate cuts edit1–edit5 lost; edit6 (`film_r5.mp4`, the cut audit2 watched) gone | Renders were kept "latest only" at one path | `--keep-renders` (content-named renders) | Every cut since v17 is kept |
| v17 had no companion review record | The round ended without the second save | Review v3 carried round 5's evidence | Rule 3 |
| No save during the 16 Dec morning | The token had expired by 04:56 | v15 and review v1 at 12:34–12:38, after O149 | Rule 2 |
| v17's first verify reported 10 missing objects | It ran while the save was still writing | Re-verified clean | Method step 9 |
| v18 and v19 waited hours to be saved | One-hour token; expired at 17:27 and 21:12 | Waiting saver; `HOURS=12` option | Saved within minutes of each refresh |
| RAM disk wiped on 17 Dec | Container restart | Nothing lost: pulled from the bucket | Rule 1 |

## Cost and time

- **Storage:** about 12 cents a month for about 6 GB at Standard prices, less as files go cold. The bucket held 6.04
  GB (461 objects) on 13 Dec, 23.43 GB (3,569) on 14 Dec, and 26.16 GB (9,192) on 16 Dec.
- **Upload speed:** about 19–80 MB/s (up to about 100 MB/s on 13 Dec). Five full-film saves took about 3 minutes for
  about 8.7 GB. Every save had to fit inside one token's hour; a re-run does not resend what arrived.
- **Sizes per round:** v15 611 files, 1,092 MB; v16 1,125 files, 5,902 MB; v17 1,552 MB uploaded (cut 817,205,748 B);
  v18 209 files uploaded, 3,668 MB; v19 269 files uploaded, 3,770 MB; v20 nothing new.
- **Time per round's record:** about 10–20 minutes for log, staging, two saves and two verifies once a token works
  (v18 and review v3: token at 19:48, both clean by 20:06; v19 and review v4: token at 23:35, verified at 23:45).

## The Tianmu versions

| Version | What | Cut |
|---|---|---|
| `films/tianmu` v1–v3 | The $0 local prototype (saved 13–14 Dec) | v1's master `tianmu.02ceec20.mp4`; v2's cut as the latest render |
| `experiments/tianmu_full_gpt-image-2.6` v1–v12 | GPT Image 2.6 key frames, one version per review round (14 Dec) | none (animatic) |
| v13, v14 | The first GPT film (Omni 1.2 Flash), three scores each | three films each |
| v15 | Retake key frames and prompts, P01–P05 clips | none |
| v16 | All clips reviewed; no cut (slug bug) | none |
| v17 | Round 5 cut, 694.5 s, 16,667 frames | `tianmu.b6b0e8ee.mp4` (817 MB) |
| v18 | Round 6 cut, 692.25 s, 16,614 frames (the owner's player showed 16,613) | `tianmu.6adffa40.mp4` (812 MB) |
| v19 | Round 7 cut, 692.2 s, 16,613 frames; first complete version | `tianmu.10e3df04.mp4` (896 MiB) |
| v20 | v19 plus the notes written after its save | v19's cut |
| `experiments/tianmu_retake_review` v1–v5 | Companions of v15, v16, v18, v19, v20 | — |

Cuts live under `renders/experiments/tianmu_full_gpt-image-2.6/out/`, not in the version folders. Unclear: whether
the 16,614 vs 16,613 gap is the player dropping a frame; a frame count of `tianmu.6adffa40.mp4` would settle it.

## Pointers

- Docs and code: `docs/STORAGE.md`, `studio/store.py`, `studio/gcs.py`, `studio/store.json`,
  `scripts/setup_storage.sh`, `tests/test_store.py`, `tests/gcs_fake.py`.
- Commits: `779f645` (notes kept as records), `530cf1d` (slug fix), `af8d8a1` (keep-list fix), `bf2e1e5` (the rule in
  CLAUDE.md), `ad9a5ce` / `aa4f2f4` (`HOURS=12`).
- Round log and decisions: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`,
  `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md`.
- The review record's map: `store://experiments/tianmu_retake_review@5/README.md`.
- The save log: `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/logs/save19.log`.
- The session record: `store://experiments/tianmu_retake_review@5/session/`.
- The pre-fix store, for comparison: `store://experiments/tianmu_retake_review@4/rounds_5_7/scripts/repo_pre/store.r7keeppre.py`.
- Related: 12 (the review loop), 17 (tokens, secrets and the container).
