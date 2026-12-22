# eval_utils: the film's quality checks

These are the scripts that measured or judged the Tianmu film (梦游天姥吟留别): frames, clips, faces, sound and the mix.
Each one names the fault it catches, its inputs and outputs, one way to run it, and how it was used on Tianmu. Read the
header of a script before you trust its number.

- **What passes:** the playbook, `.claude/skills/film-studio/checks.md`. This folder has no pass bars of its own.
- **Tianmu's numbers:** the case file `.claude/skills/film-studio/case/13-automated-eval.md`, section "Bars".
- **How to run:** from the repository root, `PYTHONPATH=. python -m eval_utils.<name> --help`. The one shell script
  runs as `bash eval_utils/sheets.sh -h`.
- **Where outputs go:** every output can be named on the command line. The default is inside the film's work folder,
  under `<work>/checks/`. A save of the work folder does **not** keep it: `studio.store` treats `checks/` and `qc.json`
  as scratch (it names each file it passes over). To keep a check's output as evidence, copy it into the review record,
  the companion `experiments/<slug>_review` save (CLAUDE.md, step 3).
- **A new film:** pass `--work work/<slug>` (and `--film films/<slug>` where a script reads the film); without it the
  work folder is Tianmu's. The defaults that are Tianmu's are named in each script's header. The face checks take the
  lead's sheet from `<work>/stills/` and stop when there is none; `flags` stops rather than use Tianmu's lead pattern
  outside Tianmu's folder; `lineup` reads the audit folder of the work folder the cut is in.

Status words: **used** (used during the film), **new** (written after it), **hint** (a model's opinion; measure
before you act on it), **dropped** and **abandoned** (kept as a record; not for a gate).

## The checks

### Picture

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `detail_scan.py` | A soft clip: it keeps much less fine detail than its key frame | `python -m eval_utils.detail_scan --work work/tianmu A07 C04` | clips (frames 12 and 48 from the shot's `clip_in`), key frames, timeline, journal → `checks/detail_scan.json`, one line per clip | used (round 7; 13 soft clips sent to restore) |
| `grade_match.py` | Shots of one scene that do not match in light and colour; writes a CDL per shot | `python -m eval_utils.grade_match --work work/tianmu --dry-run` | timeline, clips, `--groups` JSON (Tianmu's groups built in) → `production.json` grades (not with `--dry-run`), `checks/grade_match.json` | used (rounds 6 and 7). Nothing checked the result against the approved look |
| `look_regression.py` | A retake or re-grade that drifts from the approved look: saturation, its bright end, light level | `python -m eval_utils.look_regression --approved old/D0?.jpg --new now/D0?.jpg` | stills or clips paired by shot id, optional `--reference` → table, ratios, flags; `--out` JSON | **new** (see "The two new checks") |
| `clipsheets.py` | Nothing by itself: 8×6 sheets of every frame of a clip's used span, for the eye reviewer | `python -m eval_utils.clipsheets --work work/tianmu B08 F01` | clips, timeline (the used span starts at the shot's `clip_in`; frames are labelled by their number in the clip) → `checks/clips/<ID>_NN.jpg`, JSON on stdout | used (the eye reviewer's verdict was the only binding clip check) |
| `clipcheck.py` | A clip that breaks its shot's checklist; also runs `studio.qc` on it | `python -m eval_utils.clipcheck --work work/tianmu --film films/tianmu --tianmu-checks D04` | clip, checklist, question template → `checks/clipcheck/<ID>.json` | used; **hint** (true catches and many false alarms). Calls Gemini |

### Motion

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `motion_check.py` | A frozen clip: little change after the first second | `python -m eval_utils.motion_check --work work/tianmu P04 B02` | clips (the used span, from the shot's `clip_in`), timeline → `checks/motion.json`, one line per clip | used (round 2 gate); **hint**: no floor was set |
| `judder.py` | A once-a-second stutter: a frame dropped every 25 | `python -m eval_utils.judder work/tianmu/clips/P03.mp4` | clip files → one line per clip | used (found 14 clips in round 5) |
| `mend_verify.py` | A mend (`studio.mend`) that missed a dropped frame or added one where none was missing | `python -m eval_utils.mend_verify work/tianmu P03 A04` | mended clips, `clips/mended.json` → `checks/mend_verify.json` | used (round 7) |

### Face

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `idstill.py` | A key frame whose lead does not look like the sheet | `python -m eval_utils.idstill --sheet work/<slug>/stills/REF_libai.png work/<slug>/stills/D01.png` | stills, the lead's sheets → one line per still; `--out` JSON | used (round 7) |
| `idscan.py` | The lead's face drifting from the sheet across a cut, or across one clip as it lands | `python -m eval_utils.idscan cut.mp4 - checks/idscan.json --timeline work/<slug>/timeline.json --sheet work/<slug>/stills/REF_libai.png`; one clip: `python -m eval_utils.idscan clips/A03.mp4 - checks/idscan_A03.json --one A03 --clip-in 48 --dur 8 --sheet stills/REF_libai.png` | cut (or one clip and its used span: `--clip-in` in frames, as the timeline's `clip_in`; `--dur` in seconds), shot table, sheets → per shot median, low, high; a shot with no face of 70 px or more is reported, for an eye review | used (round 7, on the round 6 cut); one-clip mode **new** (round 12) |
| `lookalikes.py` | Someone other than the lead wearing the lead's face | `python -m eval_utils.lookalikes --work work/<slug> --sheet work/<slug>/stills/REF_libai.png --clips P07,D08 --lead-absent P07` | stills, clips (from `clip_in`) or a cut, sheets → per shot the highest non-lead score and its box; `--out` JSON | **new** (see "The two new checks") |

The sheets default to `<work>/stills/REF_libai.png`, and `REF_libai_dream.png` when it is there (Tianmu's two looks);
with no lead sheet the face checks stop and say so. A lead with other looks passes each sheet with `--sheet`.

### Lip sync

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `lipscore.py` | A mouth that is late, early, or moves in the pauses | `python -m eval_utils.lipscore clips/P08.mp4 voice.wav 0.45,0.30,0.12 P08` | clip, sound timed to it, face position → JSON line; `<clip>.lips.npy` | used (round 7, P07 and P08) |
| `lipcurve.py` | The same, over a range of lags: where the best sync sits | `python -m eval_utils.lipcurve clips/P08.lips.npy voice.wav P08` | the `.lips.npy`, a sound → JSON line with the curve | used (round 7) |

### Speech

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `audio.py` | A misread line (Whisper transcript against the script); captions that start late or end early | `python -m eval_utils.audio --film films/tianmu --work work/tianmu` | film, timeline, voice parts, Whisper → `checks/audit/audio.json` | used (audit 1) |
| `pinyin_check.py` | A wrong syllable or tone in what Whisper heard (homophones pass) | `python -m eval_utils.pinyin_check checks/audit/audio.json` | `audio.json` → one line per line that differs | used (audit 1) |
| `tone_check.py` | A suspect syllable's tone, asked of a listener model | `python -m eval_utils.tone_check --work work/tianmu 13a 17a` | voice parts or files → answers on stdout | used (round 7); **hint**. Calls Gemini |
| `tone_pitch.py` | A syllable read in the wrong tone (toneless pinyin passes 胜 shēng and shèng alike), by its pitch (pyin), offline | `python -m eval_utils.tone_pitch --readings work/<slug>/notes/readings.json --film films/<slug> --voice-dir work/<slug>/voice/parts` | voice parts, the readings file (below); or one file with `--at START END`, or `--text`/`--line` and `--index` → per syllable the contour's numbers and a tone guess against the reading; `--out` JSON, `--plot-dir` PNGs | **new** (round 12); **hint**: confirm by ear |

**The readings file** (a film's special readings: polyphones, archaic readings), `work/<slug>/notes/readings.json`
(the store keeps the text of `notes/` with every version). A JSON list, or `{"readings": [...]}`, of
`{"line": "4b", "char": "胜", "index": 3, "pinyin": "shēng", "at": [1.62, 1.95], "note": "胜 = bear"}`: `line` is the
part or dialogue id (its file is `<voice-dir>/<line>.wav`); `index` counts the line's characters from 0, punctuation
not counted (checked against `char` when the text is known, from `--film` or a `"text"` field); `pinyin` is the reading
as it should be heard after sandhi, with tone marks or a number (`sheng1`); `at` (optional) is the syllable's span in
seconds, used instead of splitting the line by syllable. `studio/voicecheck.py` checks the syllables without tones;
`tone_pitch.py` is the tone part.

### Music

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `ast_tag.py` | Instruments of the wrong era in a score take (bowed strings, piano, synth) | `python -m eval_utils.ast_tag score/takes/M4_s1.wav --work work/tianmu` | wav files, AST → per window classes, `checks/ast/` | used (the instrument gate) |
| `take_ears.py` | The same, asked of a listener model | `python -m eval_utils.take_ears score/takes/M4_s1.wav --work work/tianmu` | wav files → `checks/audio/ears/` | used; **hint**. Calls Gemini |
| `cue_ears.py` | A score cue that does not fit its scene | `python -m eval_utils.cue_ears --work work/tianmu` | `score/M*.wav` → `checks/audio/` | used; **hint**. Calls Gemini |
| `music_check.py` | A score take that sounds modern or does not fit its brief | `python -m eval_utils.music_check --work work/tianmu --film films/tianmu M1_s1.wav` | takes, briefs, question template → `checks/music/` | used (rejected 19 of 23 Lyria takes); **hint**. Calls Gemini |
| `music_era.py` | Music era by CLAP labels | `python -m eval_utils.music_era work/tianmu/score/M4.wav` | wav files, CLAP → `checks/audit/music_era.json` | **abandoned**: CLAP "labels nearly everything 'erhu solo'"; AST is the instrument gate |

### Sound

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `ast_events.py` | An effect that reads as the wrong thing (a gate as an explosion, a bell as a doorbell) | `python -m eval_utils.ast_events mix/sfx.wav 2.0 42.5 253.6` | effects stem, onset times → classes per onset | used |
| `ast_fine.py` | The same, over a stretch in small steps | `python -m eval_utils.ast_fine mix/music.wav 180 210 5 1` | a wav, start, end, window, hop → classes per step | used (a helper beside `ast_tag.py`) |
| `stem_check.py` | A fault in one stem (music, ambience or effects), asked of a listener model | `python -m eval_utils.stem_check sfx 40 10 --work work/tianmu` | `mix/<stem>.wav` → `checks/audio/stem_*.json` | used; **hint**. Calls Gemini |
| `onsets.py` | An effect whose hit is off its picture event after a re-cut, retake or mend; the hit (anchor) of a new recording | `python -m eval_utils.onsets --work work/<slug> --sfx`; a file or a span: `python -m eval_utils.onsets work/<slug>/mix/sfx.wav --span 40 50` | timeline `sfx` and `mix/sfx.wav`, or any sound file → per effect the hit's offset from where it was placed, its cut frame and its frame in the clip; per onset its time, frame, strength, level; `--out` JSON | **new** (round 12) |

### Mix

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `duck_curves.py` | Music that pumps under the voice: writes the ride curves | `CINEMA_WORK=work python -m eval_utils.duck_curves films/tianmu duck.npz` | film, timeline, voice, score → `.npz` | used (measured the pumping fix) |
| `duck_stats.py` | The numbers from those curves: returns, fastest return, median ride | `python -m eval_utils.duck_stats duck.npz` | `.npz` → one line | used (after the fix: 15 returns, fastest 4.7 dB/s) |
| `pump.py` | Dips just before a line, holes under −45 dBFS for 1.5 s or more, jumps over 12 dB | `python -m eval_utils.pump --work work/tianmu` | `mix/music.wav`, `mix.wav`, `vo.wav`, timeline → `checks/audio/pump.json` | used (audit 2, on the round 5 mix) |
| `mix_check.py` | Faults a listener hears in the full mix (pumping, a cut-off cue, a hole) | `python -m eval_utils.mix_check --work work/tianmu 0 1 2` | `mix/mix.wav` in chunks → `checks/audio/mix_NN.json` | used; **hint**. Calls Gemini |

### Whole-cut audit

Run in this order: `shots`, `frames`, then `flags`, `lineup` and `sheets.sh`. The reviewers read the sheets with the
flags beside them.

| Script | What it catches | How to run | Inputs → outputs | On Tianmu |
|---|---|---|---|---|
| `shots.py` | Nothing by itself: the shot table every audit tool reads | `python -m eval_utils.shots --film films/tianmu --work work/tianmu` | film, timeline, journal → `checks/audit/shots.json` | used (all three audits) |
| `frames.py` | Per-frame measures of the whole cut, and every face | `python -m eval_utils.frames cut.mp4 --out-dir checks/audit` | cut → `frames.npz`, `faces.json` | used (all three audits) |
| `flags.py` | Hidden cuts, jumps, flashes, repeats, frozen stretches; the lead's identity per shot | `python -m eval_utils.flags --dir work/<slug>/checks/audit --film films/<slug> --lead-pattern "Du Fu"` | `frames.npz`, `faces.json`, `shots.json`; the lead's shots from `--lead-pattern` (a regex on the shots' briefs) and/or `--film` (its `libai=True` shots and the lead's name in `LIBAI`); Tianmu's pattern only in Tianmu's folder → `flags.json` | used (all three audits) |
| `check2.py` | A panned still; a shot that repeats another | `python -m eval_utils.check2 cut.mp4 --out-dir checks/audit` | cut, `shots.json` → `check2.json` | **dropped**: "not discriminative" |
| `lineup.py` | Nothing by itself: one face crop per shot, side by side, for an eye check of identity | `python -m eval_utils.lineup work/<slug>/out/<slug>.mp4 --dir work/<slug>/checks/audit` | cut, `faces.json`, `shots.json` (in `--dir`; without it, the audit folder of `--work` or of the work folder the cut is in) → `face_lineup.jpg`, `faces/` (in `--out-dir`, default `--dir`) | used (all three audits) |
| `sheets.sh` | Nothing by itself: 8×6 sheets of every frame of the cut, and three stills per shot | `bash eval_utils/sheets.sh cut.mp4 checks/audit/shots.json checks/audit [B03 C01]` | cut, `shots.json` → `sheets/`, `stills/` | used (all three audits) |

### Helpers

- `_common.py` holds the defaults: the work folder, the models and the output folder. It measures nothing.
- `ears.py` sends a file and a question to Gemini through `studio.providers` and returns the answer. Every Gemini
  check uses it. On its own: `python -m eval_utils.ears mix/music.wav "Which instruments do you hear?" --text`.
- `questions/` holds Tianmu's question templates: `clip_q2.md` (for `clipcheck.py`) and `music_q.md` (for
  `music_check.py`). Pass your own with `--question`.

## The four checks in `studio/`

These are part of the same toolkit. They stay in `studio/` because the pipeline calls them.

| Module | What it does | How to run |
|---|---|---|
| `studio/qc.py` | Signal faults in each clip's used span: hidden cuts, dissolves, replays, jumps, flicker, held frames, a once-a-second skip (`beat`) and a 30 → 24 fps clip's 4-step cadence (`cadence`) | `python -m studio.qc films/<slug> [--only B06 C01] [--out qc.json]` |
| `studio/restore.py` | Restores a soft clip's detail with a restoration model (a paid call) | `python -m studio.restore films/<slug> --only A07 C04 [--dry-run]` |
| `studio/mend.py` | Finds the once-a-second dropped frame and puts a frame back at each gap | `python -m studio.mend films/<slug> [--only F04] [--dry-run] [--redo] [--lone] [--frames N ...]` |
| `studio/voicecheck.py` | Transcribes each recitation take, compares it in pinyin, keeps the best and cuts it into lines | `python -m studio.voicecheck films/<slug>` |

## The two new checks

Both were checked against Tianmu's own pictures and recorded numbers.

**`look_regression.py`.** The nine dream frames from the saturation page, approved (`D0x_orig`) against the retakes
the owner called over-saturated (`D0x_now`):

- Mean saturation went from 32.6–61.2 to 69.1–105.9. The record says 32–61 to 69–106.
- The 95th percentile went from 62–139 to 133–195.
- The ratio is 1.82 overall (median per shot 1.71). The record says about 1.8×.
- All nine shots were flagged at the default limit (±25 %).
- The toned-down versions (`D0x_toned`) came back at 0.94 overall. One was flagged: D06's 95th percentile, at 0.68.

**`lookalikes.py`.** Key frames and film frames, scored against the retake's two sheets of Li Bai. The line is 0.36:

| Frame | Highest non-lead face | What the record says |
|---|---|---|
| P07, retake round 1 key frame (the owner's picture [O127]) | 0.616, the friend: flagged | "P07 0.60 (the friend, so the wrong face)" in the round 5 grid; the owner caught it |
| P07, the same frame from the key-frame page | 0.610, the friend: flagged | as above |
| P07, after the friend was rewritten | 0.432, the man in crimson behind: flagged | reviewer r2a found that he looked like Li Bai |
| P07, final (the man behind made young) | 0.409, the friend: an eye review | passed by eye |
| D08, retake key frame | 0.422 and 0.384, two men in the crowd: flagged | reviewer r2c found "two near-doubles of Li Bai" |
| D04, key frames v6 (the film's D04 frame) | 0.399, the bearded deity: an eye review | passed at the time; in round 5 he "also read as Li Bai" |
| D04, film v17 at 6.0 s | 0.454, the same man: flagged | reviewer g6 (round 5): he lost his beard and read as Li Bai |
| D04, film v18 at 6.0 s (that man edited clean-shaven) | 0.371, the old deity; the edited man 0.366: an eye review | kept in the film |
| D04, retake round 1 (flying immortals) | 0.430, an old immortal: flagged | not recorded as a lookalike |
| D04, final retake (three riders) | 0.272: passes | — |

So the check finds every lookalike that the reviewers and the owner found by eye. Three cautions:

- Faces that were passed by eye also sit just above the line (P07's final friend 0.41, D04's frames 0.37–0.40). The
  line sends a face to an eye review. It is not a verdict.
- The same frame at another size or compression moves by about 0.02 (D04 key frames v6: 0.399 at 1280×720 and 0.421
  at 1344×756).
- The round 5 grid's "D04 0.38 (a woman)" was not reproduced: its frame and its reference were not found.

## Where each script came from

| Source | Scripts |
|---|---|
| The retake's own scripts (`own/retake/` in the session scratch folder; the same bytes as `rounds_5_7/scripts/` in the bucket's review record `experiments/tianmu_retake_review`) | `motion_check`, `clipcheck`, `ears`, `idscan`, `idstill`, `detail_scan`, `judder`, `mend_verify`, `lipscore`, `lipcurve`, `grade_match` (from `grade_match_r7.py`, the later version), `ast_tag`, `ast_events`, `ast_fine`, `stem_check`, `duck_curves`, `duck_stats`, `mix_check`, `music_check`, `take_ears`, `cue_ears`, `clipsheets`, `tone_check` (with `tone_check2.py` merged in) |
| Audit 3, the latest whole-cut audit (review record, `rounds_5_7/audit3/`) | `shots`, `frames`, `flags`, `check2`, `lineup`, `sheets.sh` |
| Audit 1 (review record version 1, `audit/`; there is no later version) | `audio`, `pinyin_check`, `music_era` |
| Audit 2's audio pass (review record, `clip_round/audit2/audio/`) | `pump` |
| Written for this folder | `lookalikes`, `look_regression`, `_common`; in round 12, after a walk of a second film (春望): `tone_pitch`, `onsets` |

The moves kept the measuring code and every number. They changed only these things:

- Hard-coded paths became arguments or environment variables with defaults.
- Tianmu's own settings moved into blocks marked `TIANMU_...`.
- Imports between scripts now go through `eval_utils.*`.
- Gemini calls now go through `studio.providers`.

The moved scripts were run next to the originals on the same input. Their outputs were identical for `motion_check`,
`detail_scan`, `judder`, `clipsheets`, `grade_match --dry-run`, `idscan`, `idstill`, `mend_verify`, `lipscore`,
`lipcurve`, `duck_curves`, `duck_stats`, `frames`, `flags`, `check2` and `lineup` (on real Tianmu clips, a three-shot
cut and the round 7 sound) and for `pinyin_check` (on a made-up `audio.json`). The Gemini checks were run with Gemini
replaced by a canned answer, so everything but the call itself ran.

**Not moved, on purpose:**

- `lipcmp.py` makes paid lip-sync takes (a generator, not a check).
- `lipfit.py` re-times audio (a fix).
- Audit 1's `sheet_one.sh` is now the shot ids option of `sheets.sh`.
- Audit 2's `clap_cues.py` is another CLAP variant. `music_era.py` records why CLAP was abandoned.
- `repro/frames.py` counts stills and clips in the store records. It is not the audit's `frames.py`.

## What it needs

- **Always needed:** Python with `opencv-python` (YuNet and SFace), `numpy`, `scipy`, `soundfile` and `ffmpeg`.
- **Models** come from `$CINEMA_MODELS` (default `<repo>/models`). Get them with `python -m studio.fetch opencv liveportrait
  whisper-turbo clap-music fonts` (`--help` lists the names); `opencv` fetches the two face models below from their
  Hugging Face mirrors:
  - `opencv/face_detection_yunet_2023mar.onnx` and `opencv/face_recognition_sface_2021dec.onnx`, for the face checks
    and `frames.py`;
  - `liveportrait/liveportrait/landmark.onnx`, for `lipscore.py`;
  - `clap-music/`, for `music_era.py`;
  - `whisper-turbo/` (about 1.6 GB), for `audio.py`;
  - `fonts/EBGaramond-Medium.ttf`, for the labels in `sheets.sh` (or set `$FONT`).
- **AST** (`ast_tag`, `ast_events`, `ast_fine`) loads `$AST_MODEL`, else `<models>/ast`, else
  `MIT/ast-finetuned-audioset-10-10-0.4593` from Hugging Face (about 350 MB, fetched on first use). It was not
  downloaded when this folder was made, so the AST checks were run with `--help` only.
- **`librosa`** (1.0.1 here), for `tone_pitch.py` (pyin) and `onsets.py`; both run offline.
- **`pypinyin`**, for `pinyin_check.py`. `audio.py` uses `opencc` to fold traditional characters when it is installed,
  and goes on without it.
- **Gemini checks** (`clipcheck`, `ears`, `tone_check`, `take_ears`, `cue_ears`, `music_check`, `stem_check`,
  `mix_check`) call Gemini through `studio.providers`. The key is never in a file. These were checked with `--help`
  only, because they are paid calls.
- **Work folder:** `--work`, else `$EVAL_WORK`, else `$CINEMA_WORK/tianmu`, else `<repo>/work/tianmu`. Pass `--work`
  for a new film.
