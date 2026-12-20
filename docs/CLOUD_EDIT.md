# Running an edit in Codex Cloud

Use a dedicated cloud checkout of the requested branch. A fresh task can have a different filesystem. Git holds reusable tooling. Private storage holds the production state. Preserve changes before a machine reset.

## Bootstrap

Place the owner's private Markdown brief in the ignored `work/brief.md` path inside the cloud checkout. It contains one JSON settings block. It must never contain credentials. Use scoped runtime authentication for the storage host. Confirm that the setup is running in the intended cloud environment before installing anything.

```sh
bash scripts/setup_edit_cloud.sh
source .venv-edit/bin/activate
python -m studio.edit_session doctor
python -m unittest discover -s tests -p 'test_edit_session.py'
```

The bootstrap uses Python 3.11 or newer, FFmpeg and FFprobe. It installs the editing dependencies into a cloud virtual environment. It does not fetch assets, download generation models or contact providers. Re-activate the environment after a shell change.

The doctor checks branch, base ancestry and ignored paths offline. For detached or shallow checkouts, fetch the selected branch and sufficient history without disturbing other work. Verify the push destination before starting a long edit.

## Continue the right workspace

1. If `work/edit/live` exists, inspect its handoff and continue in place.
2. To recover on a fresh machine, confirm the most recent pair of verified private versions. Run `python -m studio.edit_session restore --resume FILM_NUMBER REVIEW_NUMBER` using those integers.
3. For a first edit from the pinned source, run `python -m studio.edit_session restore`. The staging directory is reusable after an interrupted transfer. No existing live tree is replaced.

Review the restored script before executing it. The working root is `$PWD/work/edit/live`. Export that cloud path as `CINEMA_WORK` in each new shell. The `film` directory contains the restored script. Use the work directory matching the slug in the brief. Do not substitute an example script or estimated timeline for the approved source.

## Timed text and delivery

Run `python -m studio.edit_session tracks INPUT_TIMELINE OUTPUT_DIRECTORY` with the measured timeline and a new directory under `work/`. This emits candidate overlay lists and Chinese, English and bilingual tracks in ASS and SRT. The original timeline stays intact. Conform titles, end timing, captions, sound and credits for each edition. Check actual playback. The command does not render or mux video.

Store each production round and the companion review with the project's verified save workflow. Keep the private receipt and the next action with the handoff. Verify the remote Git head separately. Never pass off an offline test or a local draft inside a temporary cloud task as a verified production checkpoint.
