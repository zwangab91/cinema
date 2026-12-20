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

The identity check lists a reserved, unused prefix and expects a 403 for an object read outside the permitted paths. If either check fails, verify the published connection, the active cloud identity, network access and IAM scope. Resolve the cause before restoring the film.

Place the owner's private Markdown brief in the ignored `work/brief.md` path in the cloud checkout. It contains one JSON settings block and no credentials.

```bash
python -m studio.edit_session doctor
python -m studio.edit_session check-storage
```

The doctor checks branch, base ancestry and ignored paths offline. The read-only storage check also validates the pinned record, the master and four stem metadata entries and both destination histories. It does not download the media. For an explicit write check use `check-storage --verify-write`. This creates one fixed marker in each destination's checks folder and reads both back. It never replaces a marker or creates a film version. An existing marker proves readback only.

## Continue the right workspace

1. If `work/edit/live` exists, inspect its handoff and continue in place.
2. To recover on a fresh machine, confirm the most recent pair of verified private versions. Run `python -m studio.edit_session restore --resume FILM_NUMBER REVIEW_NUMBER` using those integers.
3. For a first edit from the pinned source, run `python -m studio.edit_session restore`. The staging directory is reusable after an interrupted transfer. No existing live tree is replaced.

Review the restored script before executing it. The working root is `$PWD/work/edit/live`. Export that cloud path as `CINEMA_WORK` in each new shell. The `film` directory contains the restored script. Use the work directory matching the slug in the brief. Do not substitute an example script or estimated timeline for the approved source.

## Timed text and delivery

Run `python -m studio.edit_session tracks INPUT_TIMELINE OUTPUT_DIRECTORY` with the measured timeline and a new directory under `work/`. This emits candidate overlay lists and Chinese, English and bilingual tracks in ASS and SRT. The original timeline stays intact. Conform titles, end timing, captions, sound and credits for each edition. Check actual playback. The command does not render or mux video.

Store each production round and the companion review with the project's verified save workflow. Keep the private receipt and the next action with the handoff. Verify the remote Git head separately. Never pass off an offline test or a local draft inside a temporary cloud task as a verified production checkpoint.
