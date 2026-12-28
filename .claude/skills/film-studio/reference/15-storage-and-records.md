# 15 · Storage and records: the bucket, versions and the record rule

> **Reference: the studio's tools.** How the cinema studio's commands, files and services worked after Tianmu (Dec 2026), with Tianmu's experience of them. The code is the authority: where this page and the code disagree, trust the code and correct the page.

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
- **Use the configured identity.** Codex Cloud uses an attached OIDC identity. Follow
  `docs/CLOUD_EDIT.md` for that environment. The manual token instructions below belong
  to the older setup.
- **Check what a save left out.** `save` lists the scratch files it passes over (not the edit's and the mix's
  intermediates, nor hidden and temp files); read that list and `show --files`. Two
  store bugs dropped files silently in Tianmu (the cut of v16; seven kinds of record in v16–v18).
- **Since round 13 (18 Dec 2026) one command ends a round:** `python -m studio.rounds save films/<slug> --round N …`
  makes the log again, re-exports the film, scans both saves for secrets, saves the work folder and the review
  folder, and runs `verify --download` on both ("Method", below). A save of a film is refused when the film cannot
  load from its saved records alone.

## The rule, verbatim

The owner [O156]: “REMEMBER AS A RULE that for any goal loop, you should be KEEP DETAILED RECORD OF EVERYTHING in
every iteration to Google Cloud.”

It is in the cinema repo's `CLAUDE.md` (commit `bf2e1e5`, 16 Dec 16:23), which every session in the repo loads:
at the end of every iteration of any goal loop, write the round log, keep the old copy of every changed file, save
two versions (the work folder, and the companion review record with the conversation record), run
`verify --download` on both, and name the version numbers in the round's report. "Method" below is how.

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
| `save films/<id> --what "…" [--keep-renders] [--render REL …]` | Save the work folder as the next version, if anything changed |
| `save experiments/<id> --folder DIR --what "…"` | Save a plain folder (the review record) as its next version. The version is a snapshot of DIR: a file not in DIR is not in the new version (earlier versions keep it). Keep one staging folder and add to it, or rebuild it first with `pull experiments/<id> --work DIR` |
| `films [--area experiments]` | List films with their latest version |
| `history films/<id>` | Every version: time, who, what |
| `show films/<id>[@N] [--files]` | One version's record; `--files` lists every file and render |
| `pull films/<id>[@N] [--work DIR] [--film-dir DIR] [--renders] [--no-media]` | Write a version back into a work folder; for a folder record (`experiments/<id>`), write the folder into `--work` |
| `verify films/<id>[@N] [--download] [--local]` | Size and MD5 of every object; `--download` reads every byte and checks SHA-256; `--local` compares with disk |
| `readable films/<id>[@N]` | Write a version's records as plain files beside it, if missing |
| `bucket` | The bucket's settings and contents; a check that access works |

`save` also takes `--note`, `--by` (default `$CINEMA_BY`, else "local"), `--commit` (default HEAD: commit your code changes before the save, so that the version names the code that made it), `--link`,
`--session`, `--force` (save even if nothing changed), `--dry-run` (read the bucket, write nothing), and `--work` /
`--film-dir` (only when the folders are not at their defaults, `$CINEMA_WORK/<id>` and `films/<id>`). Upload
workers: `CINEMA_STORE_WORKERS` (default 6).

- **The new version number:** `save` prints `[store] saved <area>/<id>@N: <what>` and exits 0. It exits 3 with
  "nothing new since version N" when nothing changed, and 2 on a store error (an expired token gives HTTP 401).
  `history <area>/<id>` lists every version, the latest last.
- **`--from REF@N`** matters only for a ref's first version: that version starts from another saved version, keeps
  its unchanged files' objects and names it as its parent (Tianmu's 14 Dec experiments used `--from films/tianmu@2`).
  Later saves ignore it. The review record never used it.

**Names for a new film.** One slug per film: the folder `films/<slug>/` and `SLUG` in its `film.py`.

| What | Ref |
|---|---|
| The film's work folder | `films/<slug>` |
| Its companion review record (a plain folder) | `experiments/<slug>_review` |
| A trial that is not the film (a model comparison, another model's whole film) | `experiments/<slug>_<trial>` |

Tianmu's final film is `experiments/tianmu_full_gpt-image-2.6` only because it began on 14 Dec as one of two model
trials and kept that id (`films/tianmu` holds the CPU prototype). Its id differs from its folders, so every save
named `--work` and `--film-dir`: `--work /dev/shm/rt/work/tianmu --film-dir /dev/shm/rt/film/tianmu` (the patched
copy of `films/tianmu`; the studio commands took that folder as `<film>`, with `CINEMA_WORK=/dev/shm/rt/work`). After
a pull into a new container, use your own folders on the main disk (17, "Container restarts").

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
| Records | the film's folder: `film.py`, `fixes.json` and every other top-level text file (`.py .json .md .txt .srt`; since round 13), with `screenplay.md`, `shots.json`, `subtitles.srt` made again from the film as loaded before each save. The work folder: `timeline.json`, `stills/prompts.json`, `stills/accepted.json`, `voice/voice.json`, `voice/lipsync.json`, `score/score.json`, `mix/mix.json`, `production.json`, `journal/attempts.json`, `spend.json`, `accepted.json`, `services.json`, `clips/mended.json`, `clips/restored.json`, the text of `notes/` (with `notes/review/`, `notes/rounds/`, `notes/old/`, `notes/logs/`) | every version, as text and as plain files |
| Media | key frames and old takes, every voice and score take, clips, handoffs and receipts, `voice/parts/old/`, `stills/imported/`, `cast/`, `clips/*.npy`, the notes' pictures | every take, forever |
| Renders | the cut (`out/<slug>.mp4`), the mix and stems (`mix/*.wav`); a delivery copy (`edit --deliver` writes `out/<slug>_<N>mib.mp4`) only when named with `--render out/<slug>_<N>mib.mp4` | latest only; earlier cuts with `--keep-renders`. A save names each delivery copy it leaves out |
| Scratch | embedding caches, previews, check images, rough cuts, the edit's parts, model downloads, `journal/hashes.json`, `journal/requests.json` | never saved; `save` names each file it passes over, except the edit's and the mix's intermediates (`mix/premaster.wav`, `*_picture.mp4`, `*_picture_parts/`) and hidden, temp and backup files (`studio/store.py`, `main`, `skipped`) |

**How a save works:** files first, then renders, the version record last, so no version points at a missing file.
Writes are create-only (a version number is taken only if free). Files over 4 MiB go up in resumable 16 MiB pieces
(`studio/gcs.py`, `SMALL`, `CHUNK`) with MD5 checked by Cloud Storage and SHA-256 in the metadata. A save cut short by a dropped connection
or an expired token carries on from what reached the bucket when run again. The save reads the journal under its
lock, so it stops while a `studio.produce` command is running; run it again afterwards.

**How a pull works:** it checks every file's SHA-256. It merges the journal (a request sent from this folder since
the version stays on record, so you cannot pay twice for it) and `journal/services.json` (a booking is kept by its id;
a settled one beats an open one, a confirmed figure beats an estimate), and keeps an existing `production.json` (it
holds the budgets given on this machine).

**Before a save of a film** (since round 13; `store.refresh_film`): the film's records are copied to an empty folder
and loaded there; if that fails the save stops with HTTP 409 ("does not load from its own records alone"), which is
what Tianmu v20 would have met (its film.py reads a `retake.json` that was never saved). Then the three exports are
made again from the film as loaded and written where they differ (`save` logs each; `plan` only reports them;
`save --no-refresh` keeps them as they are, the load check still runs).

**Retention:** Autoclass down to Archive, 30-day soft delete, no deletion rule. The code has no delete, and the
service account could not delete or overwrite outside `renders/`.

## Method: what to save after every round

**Since round 13 the steps below are commands** ([14](14-pipeline-architecture.md), "The retake loop as studio
commands"): step 1 for fixes is automatic (`studio.fixes` keeps `notes/old/fixes.rNpre.json`; `rounds log` keeps
`notes/old/ROUNDS.rNpre.md`); step 2 is `rounds start` (write `notes/rounds/rN.md` by hand) then `rounds log`; steps 5,
6, 8 and 9 are `rounds save … --transcript FILE.jsonl` (`--rehearse` does step 7 on the fake bucket first; it writes
`notes/rounds/rN.saved.json` with both version numbers); `rounds check` is the end-of-round list. Steps 3, 4, 10 and 11
stay yours: what goes in the review folder, `--keep-renders`, reading what the save skipped, and the report. None of
these commands has saved a real film yet; Tianmu's rounds were saved as the steps below describe.

**What counts as a round.** The rule covers any fix → check cycle (`CLAUDE.md`). So a change to the film that you
make and check is a round and ends with the full record, even when one owner note caused it. Notes that arrive
together are one round: Tianmu's round 7 worked the owner's notes O167–O195 and ended with one pair of saves (film
v19, review v4). A change to the notes alone still got its own pair (v20 and review v5, the token decision). A note
you only answer, changing nothing, goes into `owner_notes_rN.md` and is saved with the next round. The quickstart
applies the rule to every production stage too (00, step 11): a stage you make and check ends with the same record.
**Numbering:** keep counting across a pause. Tianmu's round 7 began as a re-audit, was paused by the owner, and went
on as the round of the owner's notes; v20 (the token decision) was saved inside round 7, not as a round 8.

1. **Back up before you change.** Copy each file under a new, unique, round-named name: `fixes.r7pre.json`,
   `production.r6paidpre.json`, `decisions.round7_token_pre.md`, `store.r7keeppre.py`. Never reuse a name. Write
   changes to a temp file and rename it, because a deduplicated file may be a hard link (rule 6).
2. **Write the round log** in `notes/ROUNDS.md`: one section per round with what each check found and where the
   evidence is, the free fixes, the paid retakes with their prompts and cost, every verdict, the spend table, and
   "Still to do" (a section template follows this list). Write decisions in `notes/decisions.md`, dated, marked "(director)" or "(my calls, within the
   director's brief)", with the owner's words quoted. Tianmu wrote the narrative by hand in `rounds_head.md` (with an
   `rNpre` copy before each change) and built `ROUNDS.md` from it with `round_log.py`, which appends every clip
   verdict per shot and round and the journal's spend by route (see 14, "Helper scripts"). Do the same, or write the
   two tables by hand.
3. **Keep every cut.** Save renders with `--keep-renders`, so each cut is content-named and kept. Without it the
   new cut is uploaded under the same name as the last one and replaces it, so the earlier version loses its cut
   (`studio/store.py`, `snapshot`).
4. **Stage the companion review record** as a plain folder: verdicts with evidence (`eye/`, reviewers' `issues.json`,
   crops, and the check outputs: the work folder's `checks/` and `qc.json`, which a save of the work folder passes
   over as scratch), every `*pre*` copy, every run log, the scripts as they are now, the briefs, comparison takes made outside
   the journal, and the conversation record (step 5). Add a `README.md` that says what each folder holds and what
   this version added. The record is cumulative: start from the last version (keep the same staging folder, or pull
   it with `pull experiments/<slug>_review --work DIR`) and add this round's files, because a folder save is a
   snapshot and a file left out drops out of the new version.
5. **Regenerate the conversation record** with `session_log.py` (`case/scripts/retake/`; see 14, "Helper
   scripts"): `session_log.md` (owner's messages and replies), `session_summaries.md` (every compaction summary; 63 by 16 Dec 16:24),
   `session_subagent_reports.md`. It reads the session transcript, `$HOME/.claude/projects/<project dir>/<session id>.jsonl`
   (the path is written into the script: edit it first). No tool output; emails, keys and addresses scrubbed. Never upload the raw
   transcript (it holds the email address and environment internals). Copy the owner's pasted pictures, leaving out
   any that show account details (34 of 39 went in; 5 were left out).
6. **Scan the staged folder for secrets** with the record scan in 17 ("The secrets scan"). Stop on any hit.
7. **Rehearse a new kind of save** against the fake bucket (`tests/gcs_fake.py`): save, pull back, compare file by
   file. Since round 12 the command line can do it: start `python tests/gcs_fake_serve.py` (it prints the line to
   export), `export CINEMA_GCS_FAKE=http://127.0.0.1:<port>`, then run `python -m studio.store save/verify/pull` (and
   `studio.webapp notes/apply`) as usual. The store says "[store] rehearsal: the stand-in bucket …" and never touches
   the real one; unset the variable afterwards. Tianmu rehearsed the first saves on 13 Dec (a new store, a bucket with no delete), each batch of versions on
   14 Dec (28 saves) and the retake's first pair on 16 Dec (v15 and the new review record, 2.77 GB); all ended
   with 0 differences. A routine round needs only `save … --dry-run` against the real bucket, which checks the token
   and says what will upload (v18 and review v3: 209 files, 3.7 GB, and 5,098 files, 1.6 GB). Tianmu's save driver
   (`retake_saves*.py fake|dry|real|verify`, see 14, "Helper scripts") did all four.
8. **Save both versions** (add `--link "<review page>"`, `--by "Claude Code (cloud session)"` and
   `--session <session id>` as Tianmu did):

   ```bash
   python -m studio.store save films/<slug> --keep-renders --what "Round N: <what changed>" --note "<the owner's words>"
   python -m studio.store save experiments/<slug>_review --folder <review folder> --what "Round N: <what it adds>"
   # optional on both: --by "Claude Code (cloud session)" --session <session id> --link "<review page>"
   ```

   A section of `notes/ROUNDS.md` (the headings Tianmu's log used, with the items `CLAUDE.md` asks for):

   ```markdown
   ## Round N: <what the round was for> (<date>)
   - Asked by: <the owner's words, quoted, with [Oxxx]>, or the check that started it
   - Checks and what each found: <check>: <finding>; evidence <file, frames or number>
   - Fixed, and how: free fixes; paid retakes with route, prompt change and cost
   - Verdicts: <take or issue>: use | trim | retake; fixed | still | changed
   - Decisions: <who decided what>, the owner's words quoted (also in decisions.md)
   - Spend: this round's journal estimates by route; bills if known
   - Saved: film vN, review record vM, verify --download clean
   - Still to do: <open items>
   ```

9. **Verify both,** with the numbers each save printed:

   ```bash
   python -m studio.store verify films/<slug>@<N> --download
   python -m studio.store verify experiments/<slug>_review@<M> --download
   ```

   Each should end "every object is in the bucket as recorded, byte for byte" and exit 0. Wait until each save has
   finished: a verify that runs during a save reports missing objects (v17's first verify reported 10).
10. **Read what the save skipped,** and check that the cut is listed (`show …@N --files`).
11. **Report** both version numbers and the verify results in the round report (`case/12-review-loop.md`, "The round
    report"). Keep the actual version pair, private links and verification results with the private handoff.

## The two records

| Record | Area/id in Tianmu | Holds |
|---|---|---|
| The work folder | `experiments/tianmu_full_gpt-image-2.6` (v15–v20 for the retake) | the film on paper, the journal (every take, rejected ones too), the notes (`ROUNDS.md`, `decisions.md`, `locks.md` in a new film, `bible.md`, `costume_research.md`, `owner_notes_r7.md`, `CHANGES.md`, `clip_prompts.json`, `frame_prompts.json`, `film_patch/`), media, renders |
| The companion review record | `experiments/tianmu_retake_review` (v1–v5) | everything that is not the film: verdicts and evidence, `*pre*` copies, logs, scripts, comparisons, the session record |

What each review version added:
- **v1** (with film v15): `pages/`, `review_gpt/`, `audit/` (the frame-by-frame audit of v14), `comparisons/` (the
  stopped segmentation trial in `comp/`), `scripts/`, `logs/`. 5,035 files, 1,674 MB.
- **v2** (with v16): `clip_round/` (`review/`, `backups_and_logs/`, `audit2/`, `scripts/`, `sfx_trials/`) and
  `session/`. 2,482 new files, 753 MB (3,086 files in all, 931 MB: only about 600 of v1's files went along).
- **v3** (with v18): `rounds_5_7/` (`audit2/`, `audit3/`, `review/`, `fs/`, `lipcmp/`, `d01_check/`, `revoice/`,
  `scripts/`). 8,165 files, 5,098 new, 1,565 MB.
- **v4** (with v19): `rounds_5_7/fs/r7_fix/` (with `restore/`, `cutcheck/`, `logs/`), `r7_lip/`, `r7_upscale/`,
  `work_extras/` (36 work files the store had skipped), `session/owner_images/`. 8,989 files, 830 new, 1,374 MB.
- **v5** (with v20): `save19.log`, the `*pre*` copies from before the token change, `setup_storage_check/`. 9,003
  files, 18 new, 19 MB.

## Trace a delivery

Use **History → Open** on the project card. The companion folder can contain evidence without
any shots. Read the round label, each archive's version number and the full Git commit separately.
New archives start their own counts. Several rounds can use one tool commit. A later push leaves
the commit stored in a previous snapshot unchanged.

For a [recut](../case/21-recut.md), keep a private record linking each appearance to the source
digest, used frame range, edits, request ID and outcome. For a studio take, join `attempt_id` in
`journal/accepted.json` to `journal/attempts.json`. For work outside that plan follow the service
entry to the saved request and receipt in the paired review record. A cost entry or prompt list
alone cannot establish what was sent. See the repository's `docs/STORAGE.md` for older layouts.

With a version-record brief, use the same round label on both sides, beginning with R, the number
and a space. Preserve the verification receipt separately. It is created after both saves. Use
`studio.edit_copy` with `--plan` to check the pair and size before retrieving a delivery or selected
inputs. Planning alone does not download or verify media. For continued editing, follow the full
restore workflow in `docs/CLOUD_EDIT.md`.

## Tokens and access

This historical section covers manual tokens. In Codex Cloud use the attached identity as above.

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
   minutes. Commit `ad9a5ce` (on main as `aa4f2f4`). **Unconfirmed on this project.** It was tested only against a
   stand-in gcloud, and a project with no organization above it usually cannot set the policy. On 17 Dec Claude asked
   for a token with `HOURS=12`; the owner refreshed it at 00:56 [S3], and the bucket refused it (401) at 03:41, under
   three hours later. The script's output was not seen, so whether the long pass was refused is unknown. Ask for
   `HOURS=12`, and plan for one hour: keep a waiting saver ready.
7. **Every bucket command needs a token, reads too;** only `plan` works without one. With a dead token `history`,
   `show`, `pull` and `verify` were refused (401) on 16–17 Dec, and so are `films` and `bucket` (`studio/gcs.py`,
   `_call`). (Once, on 17 Dec, a waiter's `history` probe passed and the `verify` right after it was still refused:
   read the result of the step itself.)
   When it is dead, start a waiting saver and keep working. Tianmu's
   `save_when_token*.sh` (see 14, "Helper scripts") probed every 30 s (up to 225 tries; 360 in the first) by asking the bucket for the
   latest version number; when the token worked it rebuilt the session record, scanned it for secrets (exit 5 on a
   hit; not in the first), saved both versions and verified them.
8. `request_credential` was refused twice with "session too long" [O151]; the owner then edited the network secret in
   the environment's settings by hand.

Token expiries seen: 14 Dec before 09:40 and about 13:54; 15 Dec before 00:17; 16 Dec by 04:56 (no save in the
morning's key-frame work), about 12:23, 16:23, 17:27 and 21:12; 17 Dec by 03:41. Refreshes: [O152] 12:32, [O159]
16:27, [O186] 19:48, [O203] 23:35, [S3] 00:56 on 17 Dec. The owner asked: “How do I increase the retention of the
secret so that I don't have to refresh the token too often?” [O204]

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

- `verify --download` on both versions: no problems (exit 0). In Tianmu every save since 13 Dec ended this way (the
  save driver's summary: "VERIFY: 28 versions, 0 with problems" on 14 Dec; "VERIFY: 2 versions, 0 with problems" at
  23:45 on 16 Dec).
- `show <ref>@N --files` lists the cut (`renders/…/out/<SLUG>.<hash8>.mp4`) and every new kind of record.
- The `save` output's skipped list holds only scratch.
- Before a save: the secrets scan of the session record and notes is clean.
- After a save, the private receipt identifies the two verified archive versions and the build commit.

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
- **Upload speed:** about 8–80 MB/s: about 8 MB/s for the review record's many small files (review v1 and v3), 44–80
  MB/s for the film's (up to about 100 MB/s on 13 Dec). Five full-film saves took about 3 minutes for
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
| v19 | Round 7 cut, 692.2 s, 16,613 frames; first complete version | `tianmu.10e3df04.mp4` (938 MB) |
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
- The pre-fix store, for comparison: `rounds_5_7/scripts/repo_pre/store.r7keeppre.py` in the same review record.
- The save, scan and log scripts (`retake_saves*.py`, `save_when_token*.sh`, `session_log.py`, `round_log.py`): 14,
  "Helper scripts".
- Related: 12 (the review loop, the round report), 17 (tokens, the secrets scan, what never goes into git).
