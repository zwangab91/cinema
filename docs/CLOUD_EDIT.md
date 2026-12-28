# Running an edit in Codex Cloud

Use a dedicated cloud checkout of the requested branch. A fresh task can have a different filesystem. Git holds reusable tooling. Private storage holds the production state. Preserve changes before a machine reset.

## Configure the private cloud environment

Choose the production branch specified in the private brief. Check the revision before running the installer. A prepared filesystem can still point at the default branch. For a detached or shallow checkout, fetch the selected branch and its history. Preserve uncommitted work and check the push destination.

- Attach the dedicated Google Cloud OIDC connection and save the environment. Use a new cloud task for the first live check. Configure the provider to accept only the connection's issuer, audience and subject. Grant Workload Identity User to the exact subject on the editing service account.
- Scope object reads to the source and edit paths. The checkpoint store needs bucket-level listing. Limit Object Creator to new cut and review objects, including their render paths. Use `--keep-renders` on every save. The editing identity needs no delete, signing or project administration privileges.
- Allow the package registries and `storage.googleapis.com`, `sts.googleapis.com` and `iamcredentials.googleapis.com`. Keep Git access limited to the selected repository. Leave unrestricted networking and SSH off unless separately required.
- For authorized generation, place `GEMINI_API_KEY` and `FAL_KEY` in HTTP secrets scoped respectively to `generativelanguage.googleapis.com` and `queue.fal.run`. Allow any required media download hosts separately, without credentials. No provider keys are needed for editing, setup or storage checks.

## Install and verify

Run from the selected Linux cloud repository. The installer runs offline unit tests after installing dependencies. It uses Python 3.11 or newer, Git, FFmpeg, FFprobe and the Google Cloud CLI. If missing, it can install FFmpeg on a root Debian-based cloud image. It installs a checksum-verified [Google CLI archive](https://cloud.google.com/sdk/docs/downloads-versioned-archives) under the ignored virtual environment when the image has no CLI. It does not sign in, retrieve film assets or call generation APIs.

```bash
bash scripts/setup_edit_cloud.sh
source scripts/activate_edit_cloud.sh
python -m studio.edit_session check-identity
```

Source the activation script in each new Bash shell. It selects `CINEMA_GCS_AUTH=codex-oidc`. The client uses the cloud task's gcloud identity, briefly caches the result in memory and refreshes once on a 401, including during resumable uploads. Do not configure a static storage token, a second store, personal login or JSON key. Keep all credentials out of logs and version control. The other studio deployments retain their existing authentication when this mode is unset.

The identity check lists archive prefixes and looks for an existing first-version record. It requires a 403 when requesting metadata for a listed record. A missing object can return 404 even with restricted access, so a 404 cannot confirm the restriction. Without a brief, the check allows for up to three readable archives while looking for a denial. If it cannot confirm a denial, check the bucket contents, the attached identity and IAM scope before restoring the film.

Place the owner's private Markdown brief in the ignored `work/brief.md` path in the cloud checkout. It contains one JSON settings block and no credentials.

The branch and base commit identify the tools. The source archive and its exact positive version identify the film. Updating a branch never advances the requested cut. For a source still uploading, set `source_lock` to `version-record` in the private brief and omit `master_prefix` and `seconds`. This mode takes the full master digest and duration from that one archive record. The record must identify the expected archive and include a measured timeline, script, master and four stems with sizes, generations and SHA-256 digests. A missing record stops the first restore before any media download. Retry after the owner finishes the upload. Never substitute a nearby version. Existing briefs with a known checksum prefix and runtime keep their original checks.

```bash
python -m studio.edit_session doctor
python -m studio.edit_session check-storage
```

The doctor checks branch, base ancestry and ignored paths offline. With the brief, `check-storage` excludes the three permitted paths and tests one unrelated first-version record in each storage area where one is available. It requires at least one denial and fails if any sampled record is readable. This spot check cannot verify every IAM grant.

The read-only storage check also validates the pinned record, the master and four stem metadata entries and both destination histories. It does not download the media. For an explicit write check use `check-storage --verify-write`. This creates one fixed marker in each destination's checks folder and reads both back. It never replaces a marker or creates a film version. An existing marker proves readback only.

## Continue the right workspace

1. If `work/edit/live` exists, inspect its handoff and continue in place.
2. To recover on a fresh machine, confirm the most recent pair of verified private versions. Run `python -m studio.edit_session restore --resume FILM_NUMBER REVIEW_NUMBER` using those integers.
3. For a first edit from the pinned source, run `python -m studio.edit_session restore`. The staging directory is reusable after an interrupted transfer. No existing live tree is replaced.

In version-record mode, the first restore checks the current object metadata, verifies the downloaded master and records its origin in both the film notes and the review directory. Preserve both copies of `edit-origin.json` for recovery. The doctor rejects a live workspace from another edit. Recovery checks the two origins before pulling media. Independently match the round and commit in the handoff, since several rounds can share an origin.

For OIDC round saves use the live film, work and review directories and the exact pair of output destinations from the brief. The save command checks these before updating the log and applies `--keep-renders` to both destinations. Keep a new edit on its own remote branch. Always check the remote and push only the named branch explicitly.

Review the restored script before executing it. The working root is `$PWD/work/edit/live`. Export that cloud path as `CINEMA_WORK` in each new shell. The `film` directory contains the restored script. Use the work directory matching the slug in the brief. Do not substitute an example script or estimated timeline for the approved source.

### Large cloud recoveries

With a version-record brief you can add `--link-media` to a paired `restore --resume` on a fresh machine. Identical camera originals in the clip and rushes directories can then share storage. Both names refer to the same file, including its timestamps. Keep both read-only and use atomic replacement for future edits. Matching requires the same size and full SHA-256. A failed link falls back to the usual download, so allow disk space for that case.

In Codex OIDC mode, `CINEMA_GCS_ATTEMPTS` sets the number of attempts for transient storage errors. It accepts 1 to 60 and defaults to 6. Larger values allow retries over a longer period during a storage outage. This applies only to storage. It has no effect on content generation or billing.

## Review a cut and preserve its timing

Use a private copy of the exact master under review. Verify the digest against the selected version's
render entry before relying on the file name or duration. Write down the edition and time base, the
requested changes and which ranges of picture, sound and text must be preserved. Keep the old files.

For a timeline with shot starts and durations in seconds and timed voice events (`id`, `t`, `dur`),
create a fresh report under ignored `work/`. Set `TIMELINE` and `MOVIE` to the matching files.

```bash
python -m studio.continuity "$TIMELINE" work/review/joins.json --movie "$MOVIE"
# Review the moving excerpts with sound and fill in the report before checking it.
python -m studio.continuity "$TIMELINE" work/review/joins.json --check
```

The preview command checks duration and the presence of audio and video. Equal durations can hide
different edits. The check validates the recorded decisions and boundaries. Watch each sequence at
normal speed to judge the performance. See the [retake workflow](../.claude/skills/film-studio/case/21-recut.md).

| Python API | Input and result |
|---|---|
| [`studio.splice.probe`](../studio/splice.py) and `assemble` | Check decoded timestamps and dimensions first. Assemble zero-based `[first, stop)` ranges using the checked lengths. Give each use of a repeated source a unique `key`. A centred dissolve uses an even overlap on the incoming range. |
| [`studio.voice_sync.measure`](../studio/voice_sync.py) | Use dry references trimmed to the first phoneme and decoded audio at the same rate. Map each cue to a distinct shot key per call. Measured voice offsets are in samples relative to the cut, caption offsets in frames. For a split cue the first caption counts. |
| [`studio.printmaster.print_master`](../studio/printmaster.py) | Supply equal-length 48 kHz stereo float arrays of at least one second for `vo`, `music`, `amb` and `sfx` and a fresh output directory. Verify the four PCM stems sum exactly to the master. Measure the lossy encode separately. |

At 24 fps and 48 kHz, a frame spans 2,000 samples per channel. For other rates, convert each absolute
frame index using the rate ratio before rounding. Repeatedly rounding the length of one frame accumulates drift.

## Timed text and delivery

Choose the export that matches the timeline.

- **Source with one subtitle per recorded phrase.** Run
  `python -m studio.edit_session tracks INPUT_TIMELINE OUTPUT_DIRECTORY` with a new directory under
  `work/`. It checks the source titles against the brief's spoken order and emits candidate overlays
  and Chinese, English and bilingual ASS and SRT tracks. It leaves the original timeline intact.
- **Measured recut.** In the private film module, set `MEASURED_EDIT` to the SHA-256 of the exact
  `timeline.json` bytes under `$CINEMA_WORK/<slug>/`. Use measured voice timing (`voice_estimated: false`),
  ordered non-overlapping `captions` with integer `at` and exclusive `out` frames, and `zh` and `en` text
  by default. Set `caption_languages` to `["zh"]` for Chinese-only text. Captions can cross cuts or
  split a line. After preserving the previous exports, run `python -m studio.cli export "$CINEMA_WORK/film"`.
  This writes `screenplay.md`, `shots.json` and `subtitles.srt` beside the private script. Investigate a
  digest mismatch before changing the pin. See [validation and export](../studio/conformed.py).

Both commands produce text. Check the visible titles, permanent captions, selectable streams and study
annotations independently on each rendered edition. For a fast-start MP4 with optional `mov_text` tracks,
[`studio.optional_text.optional_copy`](../studio/optional_text.py) creates a new copy with those tracks
initially off. Forced tracks stay intact. Check default playback, toggling and seeking in the intended player.

## Save and verify a round

Record each take, including rejected and pending attempts. See [how to trace a shot](STORAGE.md#trace-a-shot-to-a-request).
Use the brief's two destinations, the same `R<number> <description>` label for both and
`studio.rounds save` with `--keep-renders`. Include alternate outputs with `--render`. Inspect the
planned files, including skipped inputs. A dry run can regenerate local notes. It cannot verify a remote save.

Check both histories after an interruption. The saves are sequential and an unchanged side can reuse a
version. Confirm the two recorded version numbers, matching origin, label and full tool commit, and both
download checks. The local `notes/rounds/r<N>.saved.json` is written **after** verification. Preserve a
separate private receipt with the handoff, including the render digests and recovery commands. The next
project save can include the previous receipt. A later documentation commit can move the branch head
while the recorded build commit stays fixed.

### Retrieve a private delivery or a smaller set of inputs

If the full edit will not fit and the two version numbers have been independently verified, use
`python -m studio.edit_copy FILM_NUMBER REVIEW_NUMBER --plan`. Check the reported round, commit and
byte count against the saved receipt. Omit `--plan` to fetch the film's stored `out/` and `mix/`
renders into an isolated folder under `work/edit/`. Both records must have the same origin, full
commit and round label starting with the letter R, a positive number and a space. This requires
a version-record brief and content-named objects. Files are checked by generation, size and
SHA-256. An interrupted download can reuse completed files. A changed file stops the copy.

For a separately documented, reproducible build, the editor can save `notes/rebuild.json`
in the work archive. Add `--inputs` to both commands to select this smaller set. The JSON object
has two keys, `cuts` and `reviews`, each mapping one or more of `records`, `files` and `renders`
to lists of exact version-record keys. Include both origin records. Do not include
`production.json`. The generated paths follow the full pull layout. Check the scripts and
dependencies in this set before running any offline build. These copies cannot replace the
live workspace for production or a new round save. Retain both full verified archives.

### Keeping older review media on a small disk

When an editor has already verified an archived review file by downloading it, a local
cache of that file can be left offline. For this case, pass `--retain-review pins.json`
to `studio.rounds save` in the live workspace. The JSON must contain the latest integer
`version` of the review folder and a `files` object mapping **every** missing nested file
path to its full lowercase SHA-256. Make the list from a verified receipt before moving
any cache. Preserve the list and recovery instructions in the review material.

This option never moves or removes a local file. Each listed file must be absent locally
and have its own immutable object in the same review archive. The save checks the current
version, path, digest, object generation, size and MD5. Verification downloads the retained
files too. A full pull restores them in their usual locations. Omit the option on a complete
working copy. Top-level records, renders and all files of the main project still come from disk.

### Saving new media from a temporary volume

If the working disk cannot hold a second set of renders, keep the earlier files in place.
Use `studio.rounds save` with `--keep-renders --staged-media PATH` to read selected media
from another volume in the same cloud workspace. Run with `--dry-run` first. Keep that
volume available until both download checks finish. Staging does not update the live media
files. Record that difference in the handoff and use a fresh pull for the next edit.

The manifest is a nonempty JSON array. Each entry has a `group`, a relative archive `key`
and a full lowercase `sha256`. Place each regular file under `<group>/<key>` next to the
manifest. Symlinks, duplicate keys in the same plan and hidden paths are rejected.

| Group | Files | Additional field |
| --- | --- | --- |
| `clip` | A new `media/clips/*.mp4` | None |
| `review` | A new nested review file ending in `.mp4`, `.m4a`, `.wav` or `.zip` | None |
| `render` | An existing MP4 or WAV in the render plan, including files selected with `--render` | `previous`, the full SHA-256 of the live file |

The save checks both plans before the first upload and checks the staged digests again
when hashing each snapshot. A normal pull with renders restores the new files at their
usual paths. Keep an independent verified copy of any temporary files until the save succeeds.
