# Tianmu's helper scripts, as they ran

These are reference copies of the scripts Tianmu's retake rounds, comparison and prototype ran from the session
scratchpad. Each one is the last copy the session used (17 Dec). They were brought into the repository in round 12, so
an agent can read them without a storage token. They are not studio tools:

- Each one hard-codes Tianmu's paths (`/dev/shm/rt/...`, the session scratchpad), its film id and its shot ids.
- Some call a provider directly, outside the journal ("Paid" in the tables): read a script before you run it.
- `compare/keys.sh` holds placeholders only. In a cloud session the real keys are network secrets that the proxy adds
  to each request.

**Use them for the method, not as commands.** For a new film, the repository's own tools do these jobs. Since round
13 (18 Dec) most of them are studio commands that take the film as an argument (`reference/14-pipeline-architecture.md`,
"The retake loop as studio commands"):

| The Tianmu script | What a new film uses |
|---|---|
| `retake/make_retake.py` (the film patch: `PATCH`, `retake.json`, `fixes.json`) | `python -m studio.fixes shot\|value\|cue films/<slug> …`: the fixes as data in `films/<slug>/fixes.json`, laid over film.py at every load, with the old copy and a log by round. Routes, prompts and takes stay in `production.json` |
| `retake/rt.sh` (the wrapper) | From the repo root, set `GEMINI_API_KEY` and `FAL_KEY` (placeholders when the proxy adds the keys), `CINEMA_WORK` and `CINEMA_MODELS`, then run `python -m studio.<module> films/<slug> ...` on the film itself, not a copy |
| `retake/drive.sh`, `retake/gate_loop.sh` | `python -m studio.produce drive films/<slug> --only video --gate N [--look]` |
| `clipcheck.py` (qc plus the model watching the clip) and the eye reviewers' `review/eye/<shot>.json` | `python -m studio.review gate` and `verdict` (records in `notes/review/rN/`); `summary` for what is left |
| the other checks (`idscan.py`, `motion_check.py`, `detail_scan.py` and the rest) | `eval_utils/`, the cleaned copies (`eval_utils/README.md`) |
| `grade_match_r7.py` | `python -m eval_utils.grade_match` |
| `lipomni.py`, `vc_try.py`, `mendline.py`, `lipparts.py`, `import_synced.py` | `lipsync=dict(...)` on the shot, the take through `produce`, then `python -m studio.lipsync phrases\|line\|remend\|score` (`case/09-lipsync-and-dialogue.md`) |
| `round_log.py`, `session_log.py` | `python -m studio.rounds log` and `session` |
| `retake_saves20.py`, `save_when_token20.sh`, the secrets scan by hand | `python -m studio.rounds save … [--rehearse]` (scan, both saves, `verify --download` on both), then `rounds check` |
| `spend.py`, the restores and reviews booked nowhere | `python -m studio.ledger show\|adopt\|reconcile` |

## What is where

- **`retake/`**: the retake rounds of 16–17 Dec (session folder `own/retake/`).
  - Retake building and driving: `make_retake.py`, `rt.sh`, `drive.sh`, `gate_loop.sh`, `r7_notes_patch*.py`,
    `kf_inputs.py`.
  - Paid picture and voice tools: `regen.py`, `dream_versions.py`, `still_edit.py`, `upscale.py`, `revoice.py`.
  - The dead end: `faceswap.py`.
  - Lip sync: `lipcmp.py`, `lipomni.py`, `lipfit.py`, `lipparts.py`, `vc_try.py`, `mendline.py`, `lipsync.py`
    (dropped), `import_synced.py`.
  - Sound: `sfx_try.py`.
  - Records, saves and memory: `round_log.py`, `session_log.py`, `save_notes.py`, `retake_saves20.py`,
    `save_when_token19.sh` and `save_when_token20.sh`, `flacpack.py`, `shm_owners.py`, `shm_dups.py`,
    `shm_link_dups.py`, `dedup_link.py`, `storage_rows19.py`.
  - Review pages and sheets: `kf_page_data.py`, `grade_preview.py`, `overview.py`, `motion_curve.py`.
- **`compare/`**: the 13 Dec model comparison and the first full films (session folder `own/compare/`).
  - Sets and runs: `setup_sets.py` (one scratch work folder per set), `make_patch.py` (each set's
    `prompt_patch.json`), `st.sh` and `studiox.py` (a studio module run for one set), `drive.sh`, `omni_run.sh`,
    `speaking.sh`, `spend.py`, `keys.sh`.
  - Minutes, mixes and pages: `render_minute.sh`, `mix_variant.sh`, `sheets.py`, `beforeafter.py`, `build_review.py`,
    `review_imgs.py`, `review_template.html`, `show.py`, `voicecheck_minute.py`.
  - The first full films: `setup_full.py`, `render_full.sh`, `mix_full.sh`, `assemble.py`, `both_timeline.py`,
    `credits_splice.py`, `full_notes.py`, the local passes (`finish_local.sh`, `local_chain.sh`, `local_pass.sh`,
    `fs.sh`) and `clipsheet.py`.
- **`history/`**: the 14 Dec key-frame rounds rebuilt as versions: `build_history.py`, `installs.py`, `rounds.py`.
- **`review/briefs.py`**: the Tang-instrument cue briefs, imported by the music checks.
- **`work/`**: the prototype's tools: `sheet.py`, `clipsheet.py`, `balance.py`, `hear.py`, `pop_check.py`,
  `verify_v2.py`, `drive_parts.py`, and the dead ends `face_track.py` and `fit_recede.py`.

What each one does, its command line and what to edit before reuse: `reference/14-pipeline-architecture.md`, "Helper
scripts". The scripts it does not list are described by their own first lines.

**Two copies of `drive.sh`.** `retake/drive.sh` is the retake's: it is the one the "Helper scripts" table describes.
`compare/drive.sh` is the comparison's, and runs through `st.sh`.

**Older copies** (`make_retake.r7pre.py`, `lipfit.v1.py`, `clipcheck.r1.py` and the rest) stay in the bucket, at
`store://experiments/tianmu_retake_review@5/rounds_5_7/scripts/`. The comparison's older copies (`make_patch.r11.py`,
`studiox.r9.py`, ...) are in `store://experiments/tianmu_compare_overview@1/tools/`. Round 12's sources save keeps this
whole folder.
