# 14 · The pipeline as code: stages, records, routes and the retake loop

> **Reference: the studio's tools.** How the cinema studio's commands, files and services worked after Tianmu (Dec 2026), with Tianmu's experience of them. The code is the authority: where this page and the code disagree, trust the code and correct the page.

> **Read this when** you run the studio on a new poem, add a step or a model route, or need to know which file feeds
> which step and where each result is recorded.

**Contents:** The pipeline at a glance · Stages: the local CPU path · Stages: the API path · Clip finishing · The data
model · Model routing · The retake loop as studio commands · The retake loop as actually run · Helper scripts · How to
start a new film · Tests · Known gaps and debt · Pointers

**In short**:
- One hand-written file drives a film: `films/<slug>/film.py`, with the review's changes beside it as data in
  `films/<slug>/fixes.json` (`studio.fixes`, since round 13), laid over film.py every time the film loads. Every
  other text file is an export of the two, a model's output or a record of what was sent. Every save re-exports
  (`store.refresh_film`), and refuses a film that cannot load from its saved records alone.
- Each job (key frames, clips, voice, music) runs either on the local CPU steps or on a paid route through
  `python -m studio.produce`, which records every request in the work folder's journal. It never sends twice, never
  retries and never falls back to another route. It sends nothing without `production_approved`, a known price and a
  budget. Choose routes per job and per request in `production.json`.
- API clips need finishing before the cut: `studio.mend` (the 1 Hz dropped frame, and the 4-step cadence of a
  30 → 24 fps clip, retimed), `studio.restore` (Topaz, for soft clips), an ASC CDL grade per shot, `clip_in` to skip a model's opening frames, then `studio.qc`.
- Tianmu's real retake loop ran from scratchpad scripts (`make_retake.py`, `rt.sh`, `drive.sh`, `gate_loop.sh`,
  `round_log.py`) over a patched copy of the film in `/dev/shm`, and its patch was never saved as a film record.
  Since round 13 (18 Dec 2026) the loop is studio commands that take the film as an argument: `studio.fixes`,
  `studio.produce drive`, `studio.review`, `studio.lipsync`, `studio.ledger` and `studio.rounds` ("The retake loop as
  studio commands"). The scripts' reference copies in `case/scripts/` and "Helper scripts" below are the record of
  how Tianmu ran, not the way to run the next film.
- Run the tests one file at a time, and keep about 3 GB of RAM free for `mix` and `edit`. The container's memory limit
  (13,674 MiB) counts `/dev/shm`.
- Every iteration of a loop ends with the round log, two saves and `verify --download` on both (the repo's CLAUDE.md,
  from the owner's rule [O156]).

## The pipeline at a glance

```
 film.py (poem, shots, cues, look) ──studio.cli export──▶ screenplay.md · shots.json · subtitles.srt  (views only)
     │
     │  production.json (go-ahead, routes, budgets, overrides, takes, prompts, grade) ◀── site asks (studio.webapp apply)
     ▼
 PICTURES                                        SOUND
 key frames image:<name>                         voice speech:<line>_t<k> → voice/raw/
   local: studio.stills (FLUX.2 klein)             local: studio.voice (Qwen3-TTS)
   api:   produce run (GPT Image 2.6 …)            api:   produce run (Gemini TTS)
   + stills accept (RETOUCH, <id>_fix)           voicecheck → voice/parts + voice.json
 clips video:<shot> → clips/                     timeline → timeline.json (needs the voice parts)
   local: depth → flow → face → motion (2.5D)    score music:<cue>_s<k> → score/takes/
   api:   produce run (Omni, Seedance …)           local: score gen (ACE-Step) · api: produce run (Lyria)
 mend → restore → grade (CDL)                      score pick | choose → score/<cue>.wav
                                                 mix → stems + mix.wav (−16 LUFS)
                 └──────────── studio.timeline ────────────┘
                                   ▼
                 studio.edit → out/<slug>.mp4 (1080p H.264 + AAC) [--deliver MiB]
                                   ▼
                 studio.qc + reviewers → notes/ROUNDS.md
                                   ▼
                 studio.store save (work folder + review record) → verify --download
                                   ▼
                 studio site (Vercel) reads the bucket: watch, note, ask for retakes (see 16-review-web-app.md)
```

Order the code enforces or assumes (read off `plan.py`, `timeline.py`, `mix.py`, `edit.py`); run the commands in this
order:

1. **Cast sheet** (`image:REF_libai`, then each `REF_libai_<look>`): every key frame with the lead uses it as a
   reference, so a new sheet changes those frames' fingerprints.
2. **Key frames** (`image:<shot>`; `<shot>b` stays `blocked` until its first frame is done).
3. **Voice → `voicecheck` → `timeline`.** The measured voice parts set the shot lengths. Until then the plan says
   "shot lengths are estimates" and `timeline.json` records `voice_estimated`.
4. **Clips** (`video:<shot>`): each needs its key frame accepted (`image:<shot>`, and `<shot>b` on a first-last route)
   and asks for the timeline's length. A speaking shot also takes its voice part (`part:<line>`) into its fingerprint,
   so the line comes first; a changed part makes the clip `missing` again. A shot with `lipsync=dict(...)` on a route
   that says the line itself (Omni) takes no part: it asks for the line's phrases at their times instead.
5. **Music** (`music:<cue>_s<k>`, then `score pick` or `choose`): needs only the timeline (cue lengths). It can run
   beside the clips.
6. **Clip finishing:** `mend` (which also retimes a 30 → 24 fps clip), then `restore` (it sends the clip in place),
   then re-time any line synced to a mended clip (or to one whose mend a retime replaced), then the shot grade.
7. **`timeline` again**, then `mix`, then `edit`, then `qc`. `mix` and `edit` take shot grades, cue levels, line
   lengths, `clip_in` and `flip` only from `timeline.json`, which `timeline` builds from film.py, `voice/voice.json`
   and `production.json` (`grade`, `cue_gain`). Re-run `timeline` after any change to those, or the cut won't show it.

A film picks a path per job, so the paths mix. Tianmu's GPT film used the API path for key frames, clips, voice and
music, and the studio's own steps for everything after: mend, restore, timeline, foley, mix, edit and qc.

Environment for every command: `CINEMA_WORK` (the work root; the work folder is `$CINEMA_WORK/<slug>`, else
`<repo>/work/<slug>`) and `CINEMA_MODELS` (the local models, about 45 GB). Run modules from the repo root.

## Stages: the local CPU path

The README's "Rebuild" path. It runs on 4 vCPU and 16 GB RAM with no GPU. Every step skips what exists; `--only <ids>`
and `--force` redo single items. Outputs are under `work/<slug>/` unless noted.

| # | Stage | Command (real flags) | Reads | Writes |
|---|---|---|---|---|
| 0 | Fetch models | `python -m studio.fetch [names…]` (`--help` lists them: `opencv` (YuNet and SFace, for the face checks) `klein4b depth-small clipseg qwen-tts-custom qwen-tts-design acestep-xl-turbo acestep-turbo whisper-turbo clap-music liveportrait raft fonts samples`) | network | `$CINEMA_MODELS/…` |
| 1 | Key frames | `python -m studio.stills encode films/<slug>`, then `render films/<slug> [--only ID…] [--size 1536x864] [--steps 4] [--seed 0] [--tag T] [--force]`; `list`; `accept films/<slug> --only ID` | film.py, the cast picture | `stills/<name>.png`, `stills/prompts.json`, `stills/accepted.json`, `stills/old/` |
| 2 | Depth + masks | `python -m studio.depth films/<slug>` | key frames | `depth/<stem>.npz` |
| 3 | Flow | `python -m studio.flow films/<slug>` | first and second key frame of a `pose2`/`pre2` shot | `flow/<shot>.npy` |
| 4 | Voice takes | `venv_tts/bin/python -m studio.voice films/<slug> [--takes 3]` (own venv: qwen-tts pins an older transformers) | `POEM`, `DELIVERY`, `DIALOGUE` | `voice/raw/<name>_t<k>.wav` |
| 5 | Voice check | `python -m studio.voicecheck films/<slug> [--threads 2]` | `voice/raw/*`, `voice/choices.json` (a person's pick wins) | `voice/parts/<id>.wav`, `voice/voice.json` |
| 6 | Timeline | `python -m studio.timeline films/<slug>` | film.py, `voice/voice.json`, `production.json` `cue_gain` and `grade` | `timeline.json` |
| 7 | Score | `python -m studio.score gen films/<slug> [--seeds 1 2] [--only M3 …]`; `score pick`; `score choose` | `CUES`, `timeline.json`, `score/choices.json` | `score/takes/<cue>_s<seed>.wav`, `score/<cue>.wav`, `score/score.json` |
| 8 | Face acting | `python -m studio.face films/<slug> [--only P08 …]` | shots with `face=dict(at=…)`, the voice part | `face/<shot>.npy`, `.json` |
| 9 | Motion (2.5D) | `python -m studio.motion films/<slug> [--workers 4]` | still, depth, flow, face, `cam`, `fx` | `clips/<id>.mp4` (1920×1080, 24 fps) |
| 10 | Foley | library only (`studio/foley.py`, `studio/samples.py`) | shots' `amb`/`sfx` | used by `mix` |
| 11 | Mix | `python -m studio.mix films/<slug>` | timeline, voice parts, `score/<cue>.wav`, foley | `mix/{vo,music,amb,sfx,mix}.wav` (48 kHz, −16 LUFS), `mix/mix.json` |
| 12 | Edit | `python -m studio.edit films/<slug> [--range T0 T1] [--crf 19] [--jobs 3] [--fresh] [--deliver MiB]` | clips, `timeline.json` (with each shot's grade, `clip_in`, `flip`), titles, `mix/mix.wav` | `out/<slug>.mp4`; 30 s parts in `out/<slug>_parts/`, re-rendered only when stale |

Settings worth knowing: the timeline's fades (`FADE_FROM`: `fade_in` 2.4 s black, `fade_in_fast` 0.9 s, `white_in`
2.0 s, `flash` 0.4 s; `DIP_OUT` fades the shot before), and a shot's `black` (seconds of black before it, with its
card on the black: P06 has 4.3 s in film v20). The mix rides the music under speech (`MUSIC_RMS −30`,
`VOICE_MARGIN 7`) with a reverb per speaker key.

## Stages: the API path (`studio.produce` and the journal)

```bash
python -m studio.produce routes                                  # every route, limits, price evidence (no network)
python -m studio.produce plan films/<slug> [--items]             # requests and expected cost (no network)
python -m studio.produce status films/<slug> [--only …] [--all]
python -m studio.produce adopt films/<slug> [--only …] [--force] # take files the local steps wrote as answers
python -m studio.produce prepare films/<slug>                    # open requests → journal/requests.json
python -m studio.produce run films/<slug> --only video:A05 [--max-new-jobs N] [--handoff]
python -m studio.produce resume films/<slug> --job ATTEMPT
python -m studio.produce import films/<slug> --job ATTEMPT --file FILE [--receipt FILE]
python -m studio.produce reconcile films/<slug> --job ATTEMPT [--ticket FILE | --failed] [--charged AMOUNT]
python -m studio.produce install films/<slug> --job ATTEMPT
```

- `--only` takes request ids (`video:A05`), a line's or cue's takes (`speech:u05`, `music:M3`) or a whole job (`image`,
  `video`, `speech`, `music`).
- `run` asks after known jobs first, then starts at most `--max-new-jobs` new requests (default 1). Call it in a loop.
- Exit codes: 0 done; 1 ran, but some rows could not move on (each row says why under `error`); 2 refused (changes
  nothing); 3 a fault in the studio.

| Request | File it fills | Made from |
|---|---|---|
| `image:<name>` | `stills/<name>.png` | the key-frame prompt; `REF_libai` (or `REF_libai_<look>`) as a reference when the lead is in the shot; `<shot>b` (second key frame) and `<shot>_fix` (a correction) edit their frame |
| `speech:<line>_t<k>` | `voice/raw/<line>_t<k>.wav` | the line's TTS text, its delivery, the provider voice |
| `music:<cue>_s<k>` | `score/takes/<cue>_s<k>.wav` | the cue prompt + "Tempo N BPM, in KEY." + the route's `prompt_tail` |
| `video:<shot>` | `clips/<shot>.mp4` | `cli.video_prompt`; the key frame as start frame, first-last pair or reference; a shot spoken on camera adds `Spoken on camera, in Mandarin: "…"` and, on routes that take audio, the chosen recording |

**Gates.** Nothing is sent unless `production.json` says `production_approved: true`, the route has a known price, and
the route's unit has a budget that the estimate fits, along with the overall `budget_usd`. Both caps must be raised
together; in the key-frame rounds the fal cap went 6.2 → 10.4 in small steps.

**Rules the journal keeps.** A request's fingerprint is route + prompt + settings + the SHA-256 of its inputs, under
`PROFILE "cinema-studio/1"` (length and price are not in it). So:

- A changed prompt is a new fingerprint: the row shows `missing` and is remade on the next `run`.
- A reverted prompt brings back the earlier take for free: the row goes `made` → `cached` and the old file is
  installed again.
- A second key frame (`<id>b`) is `blocked` until its first frame is done.
- `MAX_TAKE 9` takes per request; `HANDLE 0.2 s` asked beyond what the cut needs (rounded up); video at `720p`.

States: `submitting → running → succeeded`; `outcome_unknown` (reconcile it, never resend); `rejected` (never
started, may be resent); `waiting_for_asset` (handoff); `failed`.

**Where results go.** `journal/media/<request>.<hash16><ext>` keeps the provider's file as it came. The place
(`clips/C10.mp4`) holds the take the film uses, in the studio's form (PNG; 24 kHz WAV; a silent clip at the film's size
and fps). A file already in the place moves to `old/<name>.<k>.<ext>`; nothing is deleted.

**Handoffs.** `run --handoff` (and every `agent` route, e.g. `runway:`) writes `journal/handoffs/<attempt>.json` for a
connected tool or a person; the file comes back with `import --job … --file …`.

### Importing a take made outside the plan

Tianmu imported 18 such files (the `agent` attempts in v20's journal): the dream sheet and the D01–D09 frames, two still
edits (C04, D02), E01's frame taken from D09's clip, and five Omni lip-sync takes of P07/P08. The route is always: open
an attempt with a handoff, then import the file into it with a receipt.

1. **Put its inputs in place first.** The attempt's fingerprint holds the hashes of its inputs. For a speaking shot,
   that means the voice part the take matches (`voice/parts/<line>.wav`; Tianmu: `lipparts.py`), then `timeline`. If
   an input changes after the handoff, `import` refuses ("the attempt's record no longer matches"). Then you need a new
   handoff: that is why P07 has two imports and P08 three.
2. **Open the attempt:** `python -m studio.produce run films/<slug> --only video:<shot> --handoff`. Its row in `run`'s
   JSON gives `attempt_id` and `handoff`. The handoff file holds the request, a receipt template and the exact `import`
   command. The handoff reserves the route's estimate against its budget (the P07 handoff was refused at the fal cap
   of 250; the cap went to 400).
3. **Write the receipt** (only `reported_model`, `reported_revision`, `source_job_id`, `amount`, `confirmed`,
   `synced_audio_hashes`, `processing`). For a speaking clip, `synced_audio_hashes` must equal
   `{"part:<line>": "<sha256 of voice/parts/<line>.wav>"}` exactly; anything else is refused. Put the real charge in
   `amount`. Set `"confirmed": true` only if the figure is read off the provider's record. E01's import went in at
   `"amount": 0, "confirmed": true`.
4. **Import:** `python -m studio.produce import films/<slug> --job <attempt_id> --file <take> --receipt <receipt.json>`.
   Settle a figure later with `reconcile --job <attempt_id> --charged AMOUNT`.

**A continuing shot** (it starts on the previous clip's last frame, as Tianmu's E01 started on D09's frame 143) uses
the same route for its key frame. Round 12's walk ran it offline, at no cost, on a test film:

```bash
python -m studio.produce run films/<slug> --only image:A04 --handoff         # row: waiting_for_asset
ffmpeg -sseof -0.1 -i $CINEMA_WORK/<slug>/clips/A03.mp4 -frames:v 1 A03_last.png
python -m studio.produce import films/<slug> --job <attempt_id> --file A03_last.png --receipt r.json
```

The receipt is `{"amount": 0, "confirmed": true}` plus the template's other fields. The import replaces
`stills/A04.png` and keeps the old frame in `stills/old/`. Take the frame the cut really ends on: if the previous shot
is trimmed, use its last used frame, not the file's last frame. The request still carries A04's own still prompt, so
the record says the frame was imported, not drawn. Tianmu's note names `stills/imported/D09_f143.png`; no studio code
uses that folder.

**An Omni take on a speaking shot (a gap in Tianmu; closed in round 13).** Omni has no reference audio, so the plan
refused it for a speaking shot (`cannot be made to follow a selected voice recording`). Tianmu therefore kept P07/P08 on
`fal:seedance-2.5-reference` and imported the Omni takes into handoffs of that route. Those takes were made by
`lipomni.py` straight on Gemini, about $0.76 each, outside the journal. The receipts gave no `amount`, so the journal
booked $32.40 of Seedance-reference estimates, and the attempts say `requested_route fal:seedance-2.5-reference`,
`reported_model gemini-omni-1.2-flash`. **Since round 13:** put `lipsync=dict(...)` on the shot. The plan then lets it
take Omni: the request asks Omni to say the line phrase by phrase (settings `speaks_itself`, `phrases`, `language`),
sends no recording, and is made, booked on Omni and held for review through the journal like any clip. Then
`python -m studio.lipsync line` cuts the line from the take ("The retake loop as studio commands", the lip sync row;
case/09). Not yet used on a real film.

## Clip finishing

Run these after the clips land and before the cut. The journal records the chain on each file under `processing`
(retouch → mend or retime → restore; a retime made after a restore is followed too).

| Stage | Command | What it does | Record |
|---|---|---|---|
| Mend | `python -m studio.mend films/<slug> [--only F04 B12] [--dry-run] [--redo] [--lone] [--frames N ...]` | Looks first for the 4-step cadence (`cadence`: a clip made at 30 fps and handed over at 24 by dropping every 5th frame, so every 4th step is about twice as long; Tianmu's F01, round 10) in the clip as its provider made it (the original kept, for a clip mended before), and retimes it: an even step of 1.25 source frames, as many frames as before, the in-between frames made by DIS flow, libx264 crf 12. Otherwise finds the 1 Hz dropped-frame pattern (25 → 24 fps by dropping 1 frame in 25, seen in both Omni and Seedance files) and puts a flow-interpolated frame back at each gap. A mended clip gets 25/24 longer, so re-time anything synced to it (Tianmu re-timed the dialogue lines with `mendline.py` and B08's knocks to 5.38 s and 8.12 s); a retimed clip keeps its timing. `--frames` (one shot in `--only`) makes a flicker frame again from its two neighbours, adding no frame (Tianmu's C10 from Omni 1080p had one frame 5 % darker in a still moment) | `clips/mended.json` (a retime: `gaps: []` and `retimed: {cadence, double_steps, phase, source_steps, step, made_between, fold, control, fold_after, speed}`, a mend it replaced under `superseded`); originals in `clips/old/<id>.<n>.mp4` |
| Restore | `python -m studio.restore films/<slug> --only A07 C04 [--model "Starlight Precise 2.5"] [--dry-run]` | Sends the clip in place to fal's Topaz video upscaler at factor 1 and keeps the result only if it is frame for frame the same shot. `PRICE_PER_SECOND 0.02` | `clips/restored.json` (not in the journal) |
| Grade (the shot grade) | the site grade (`studio.webapp apply`), or `python -m eval_utils.grade_match` (Tianmu's `grade_match_r7.py`, cleaned), writing `production.json` `grade` | ASC CDL `slope/offset/power/sat` per shot. `studio.timeline` copies it into `timeline.json` and `studio.edit` applies it as it conforms, so re-run `timeline` after a change. Same arithmetic as the site's preview (`studio/ui/src/cdl.ts`). Free | `production.json` |
| Trim, mirror | shot fields `clip_in` (frames to skip at the clip's start) and `flip` | `clip_in` skips the step where an image-to-video take leaves the key frame for the model's own picture. Film v20: C10 51, D02 6, E06 1 | `timeline.json` shots |
| QC | `python -m studio.qc films/<slug> [--only B06 C01] [--out qc.json]` | Measures `cut, change, dissolve, jump, jolt, flash, flicker, held, replay, beat, cadence` on each clip read from its first frame for the shot's length plus 1 s (`check_film` ignores `clip_in`, so a trimmed clip's end goes unchecked, and never calls `mouth()`); exit 1 on a fault in the cut | `work/<slug>/qc.json` |

Mend: the first detector put frames in the wrong place; reviewers found it and it was rewritten (local follow,
`--redo`, `--lone`) before mend5. The x264 encoder was once killed for memory mid-mend; free memory and re-run.
The once-a-second detector also reads a 30 → 24 fps clip as a skip (a long step stands out near every place in the
second), and a frame put back each second slows that clip further: `beat` now leaves a 4-step cadence alone, and
`cadence` is looked for first. Its numbers: F01 folded to [0.83, 0.81, 0.82, 1.44] (84 double steps in 336, all at
k ≡ 3 mod 4) and, retimed, to [1.01, 0.99, 1.0, 0.97] at 0.995 of its speed; a clean clip folds to about
[1, 1, 1, 1]; under about 0.3 px a frame (D02, 0.15 px) the fold is noise and nothing is flagged.

<!-- media: id=p03-mend kind=clip shot=P03 before="store://experiments/tianmu_full_gpt-image-2.6@19/clips/old/P03.1.mp4" after="store://experiments/tianmu_full_gpt-image-2.6@19/clips/P03.mp4" caption="P03: the Omni clip with its once-a-second dropped frame, and the mended clip" -->
*Media:* [clip](../media/gen/p03-mend.mp4) · [still](../media/gen/p03-mend.jpg) — P03: the Omni clip with its once-a-second dropped frame, and the mended clip <!-- media-links -->

Restore: Tianmu restored 13 of its 15 Seedance clips (softer than Omni's) in round 7 for $3.16: A07, B05, B08,
C03, C04, C05, C08, C09, C10, D08, E06, F01, F07. Check the result's detail against the key frame (`detail_scan.py`,
a Laplacian measure) and the face against the sheets (`idscan.py`) before you keep it (both in Helper scripts; the
bars in [13 · Automated evaluation](../case/13-automated-eval.md), "Bars").

<!-- media: id=a07-restore kind=stills shot=A07 before="film v18 A07 +2.0s" after="film v19 A07 +2.0s" caption="A07: the Seedance clip before and after the Topaz restore at factor 1" -->
*Media:* [Before · film v18 · A07 +1.3 s](../media/gen/a07-restore-before.jpg) · [After · film v19 · A07 +1.3 s](../media/gen/a07-restore-after.jpg) — A07: the Seedance clip before and after the Topaz restore at factor 1 <!-- media-links -->

## The data model

### `film.py`: the single source

Start from `tests/demo_film.py` (6 shots, 320×180, every kind of shot the plan tells apart) and
`films/tianmu/film.py` (the full set).

| Name | Shape | Notes |
|---|---|---|
| `TITLE_ZH, TITLE_EN, SUBTITLE_EN, AUTHOR_ZH, AUTHOR_EN` | str | title card, credits, export |
| `SLUG` | str | the work folder's name; the store reads it with `ast` (`store.film_slug`) |
| `FPS`, `SIZE` | 24, (1920, 1080) | |
| `POEM` | `[(unit, [(part_id, zh, en, tts_text), …]), …]` | Tianmu: 22 units, 45 parts (`"5b"`). `tts_text` swaps rare characters for homophones |
| `DELIVERY` | `{"default": str, unit: str}` | how each unit is read (instructions in Chinese) |
| `DIALOGUE` | `{key: dict(text, en, voice, style)}` | Tianmu: `eunuch`, `friend`, `libai_intro` |
| `LIBAI` (+ `LIBAI_FAR`) | str | the lead's description; the name is Tianmu-specific |
| `STYLE_STILL`, `STYLE_VIDEO`, `NEGATIVE` | str | `STYLE_VIDEO` leads every clip prompt; `STYLE_STILL`, `LIBAI_FAR` and `NEGATIVE` are never sent |
| `GLOSS`, `KEY` | dict, str | on-screen glosses; the default cue key ("D minor") |
| `CUES` | list of dicts | `id, first, last (shot id or "END"), bpm, key?, gain, at, fin, tail, fout, mood, prompt` |
| `ACTS`, `SHOTS` | `[(act_id, zh, en)]`, `{act_id: [S(...)…]}` | Tianmu: 7 acts, 62 shots (P01–P08, TITLE, A01–A08, B01–B12, C01–C10, D01–D09, E01–E07, F01–F07) |
| `RETOUCH` | `{shot: correction}` | `stills accept` edits the frame with it |
| `CREDITS` | `dict(dur, disclosure=(zh, en), poem?, sound?, poem_by?, card?)` | Tianmu: 40 s, with an AI disclosure; since round 10 `card=False` and 25.5 s (the owner: "这一页就不用show了吧"), which drops the credits page and puts the end card 20 s after the credits start (`timeline.py` raises if that leaves the end card under 2 s). Since round 12 the credits' poem row is `poem` (default `AUTHOR_ZH《TITLE_ZH》`), the sound row `sound` (default `timeline.SOUND_CREDIT`, the line for the studio's own Freesound CC0 recordings and synthesis; set your own if the film adds other sound), and the poem page's byline `poem_by` (default "唐 · " + `AUTHOR_ZH`). Tianmu's `lines_zh` is read by nothing |
| `SCREENPLAY` | `dict(intro=str, speakers={DIALOGUE key: label})` | round 12: the screenplay's opening paragraph and the speaker labels (`宦官 Eunuch`); unset, no paragraph and no labels |
| `PRODUCTION` | dict | default routes, voices, takes; `production.json` overrides it |
| `all_shots()`, `poem_parts()`, `poem_text()` | functions | |
| optional `STILL_LEAD, STILL_TAIL, GRADE_LINES, REF_PROMPT, LIBAI_PICTURE, LIBAI_SHEETS` | | read with `getattr` by `stills.py` and `plan.py`; they replace the look and the cast sheet |
| optional `POSE_LEAD, SHEET_LEAD, REF_LEAD` | str, in the form of the studio's own (`stills.py`): each ends with a space, `SHEET_LEAD` with "Only this is different: " | round 12: the lead's sentences for the second pose, a sheet look and the sheet reference. The studio's say "man/his/beard": a film whose lead is not a bearded man sets its own. A shot's `ref_lead` still wins |
| optional `LEAD_PATTERN` | regex | round 12, read only by `eval_utils/flags.py --film`: matched (case-blind) on each shot's still and motion briefs to find the lead's shots for the lead-drift test, with the `libai=True` shots. Without it, the name that starts `LIBAI` ("Du Fu, …") is used |

Shot fields of `S(id, dur, still, video, …)` (film.py line 214): `cam` (camera preset), `fx` (2.5D atmosphere), `grade`
(the look line: a name whose sentence from `GRADES`/`GRADE_LINES` goes into the key-frame prompt, so changing it redraws
the frame; not the shot grade in `production.json`, see [11](../case/11-edit-and-finishing.md), "Grade"), `amb`/`sfx` (beds;
effects `(name, at_s, gain_db)`), `vo`/`vo_at` (part or dialogue key; its start), `card`, `gloss`, `trans` (cut,
dissolve, fade_in, white_in, flash …), `libai` (the lead is in frame, so his sheet goes with the request), `say` (an
on-camera line), `reuse` (another shot's key frame), `still2/pose2/pre2/strike/ recede/sun/match2` (2.5D tricks and the
second key frame), `face`, `cut_on_pause`. Added for the retake and read by the repo's code: `sheet` (a `LIBAI_SHEETS`
look), `fix_sheet`, `refs` (cross-shot reference frames, e.g. P06 ← P07, P08), `ref_lead` (the shot's own words for the
lead, e.g. when he is seen from behind), `clip_in`, `flip`, `sub_top`, `black`. Added in round 12: `still_lead` (this
shot's own first sentence in place of `STILL_LEAD`, for its key frame and its second frame; `""` for none; a pinned
prompt that already starts with it is sent as written), `key_frame_checks` and `clip_checks` (lists of strings: the
shot's own acceptance checklist, written into `shots.json` when set). Tianmu's `S()` passes any other keyword through
(`**more`), so a misspelled field is not caught; read its docstring for the list.

### Exports: `shots.json`, `screenplay.md`, `subtitles.srt`

`python -m studio.cli export films/<slug>` writes them beside film.py. They are views: no step reads them back, and
the plan builds the clip prompt with the same function (`cli.video_prompt`). Since round 13 they are made again from
the film as loaded (film.py with its fixes, and the work folder's voice) before every `studio.store save`, by the
site's runner before it saves, and by `rounds save` (`store.refresh_film`); `studio.store plan` says which would
change. `save --no-refresh` keeps them as they are. One shot of `shots.json` (film v20, cut):

```json
{"id": "P04", "act": "prologue", "start": 27.0, "seconds": 9.0, "transition": "cut",
 "line_zh": "圣上有旨——赐金，放还。", "line_en": "By imperial decree: a gift of gold — and leave to go home.",
 "line_at": 1.2, "spoken_on_camera": null, "still_prompt": "close-up of a red lacquer tray heaped with gold ingots…",
 "video_prompt": "Live-action, cinematic, photorealistic historical epic … Close-up of a red lacquer tray…",
 "camera": "push_slow", "atmosphere": ["haze"], "ambience": ["room_hall"], "effects": [["chime_stone", 0.3, -12]]}
```

### `production.json` (work folder)

Laid over `film.PRODUCTION` key by key; `pull` keeps the local copy. Film v20, cut:

```json
{"production_approved": true,
 "image_model": "fal:gpt-image-2.6", "clip_model": "gemini:gemini-omni-1.2-flash",
 "speech_model": "gemini:gemini-3.8-flash-tts", "music_model": "gemini:lyria-3-pro-preview",
 "speech_takes": 1, "music_takes": 2,
 "budgets": {"gemini_usd": 200.0, "fal_usd": 400.0}, "budget_usd": 600.0,
 "voices": {"libai": "Charon", "friend": "Fenrir", "eunuch": "Orus"},
 "prices": {"fal:seedance-2.5-reference": {"per_second": 0.6, "source": "estimate …", "checked_at": "2026-12-16"}},
 "overrides": {"video:P07": "fal:seedance-2.5-reference", "video:A07": "fal:seedance-2.5", "…": "…"},
 "takes": {"video:P06": 2, "music:M5_s1": 3},
 "grade": {"B04": {"slope": [0.9344, 0.9164, 0.9192], "offset": [0, 0, 0], "power": [1, 1, 1], "sat": 0.9919}},
 "prompts": {"image:C09": "Photorealistic film still …", "image:D01": "Photorealistic film still …",
             "video:D01": "Live-action, cinematic, …"}}
```

**Keeping an approved take (pinning).** `production.json` holds no attempt ids. The file in place is the one whose
fingerprint matches what the film asks now: route, prompt as sent, settings, take number and input hashes. So, to keep
a take while other things change:

- Pin its text in `prompts`. A prompt kept as sent is taken as it is, not wrapped again (`plan._still_wrap`).
  Tianmu round 7 pinned round 5's prompts for `image:C09`, `image:D01` and `video:D01`. Round 5's frames stayed, and
  only the face (D01) and the topknot (C09) were changed on them (`notes/decisions.md`).
- Leave its route (`overrides`), its take number (`takes`, e.g. `video:P06: 2` asks for take 2) and its inputs
  (key frame, sheet, voice part) unchanged.

If something changed by mistake, put it back: the row goes `cached` and the old file returns for free.
`install --job ATTEMPT` does the same for one attempt, but only while the film asks for exactly that request.
`journal/accepted.json` records which attempt each request uses (`attempt_id`).

The site's asks also write `deliveries` `{line: how}`, `cast` `{"friend": {"prompt", "shots"}}` (makes
`image:REF_friend` at 1:1) and `cue_gain` `{cue: dB}` (−24..12). Tianmu decision: 15 clips overridden to
`fal:seedance-2.5` (A07, B05, B08, C03, C04, C05, C08, C09, C10, D02, D08, E06, F01, F04, F07), P07/P08 to
`-reference`, 17 shots with a shot grade.

### The continuity bible and the decisions

`notes/bible.md` is prose: the lead's face, age, mood, words banned from his prompts and headwear by scene; story and
timeline; look; clips; music; "Other men never look like Li Bai"; the fairyland's realism. It quotes the owner, e.g.
"现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻" [O143] (Tianmu decision: the 幞头, futou, the
soft black official's cap, in the real world; a bare topknot in the dream). No code checks prompts against the bible;
its rules reached the prompts by hand. `notes/decisions.md` holds dated sections with the owner's words quoted.

### The journal: `journal/attempts.json`, `spend.json`, `accepted.json`

`attempts.json` is keyed by attempt id (the fingerprint). Film v20 holds 443: 436 succeeded, 5 failed, 2 rejected; 425
`api`, 18 `agent`. One attempt (video:B03 on Omni; ticket left out):

```json
{"id": "a1529c5e…", "state": "succeeded",
 "request": {"id": "video:B03", "route": "gemini:gemini-omni-1.2-flash", "prompt": "Live-action, cinematic, …",
             "references": ["image:B03"], "take": 1,
             "settings": {"aspect_ratio": "16:9", "speech": [], "image_mode": "start_frame", "resolution": "720p"},
             "ask": {"seconds": 13, "needed": 12.0}},
 "asset": {"path": "journal/media/video-B03.144c14881c431d07.mp4", "requested_route": "gemini:gemini-omni-1.2-flash",
           "reported_model": "gemini-omni-1.2-flash", "effective_settings": {"width": 1280, "height": 720, "fps": 24.0}},
 "inputs": {"image:B03": {"path": "stills/B03.png", "replaced": "stills/old/B03.1.png",
            "processing": [{"operation": "retouch", "tool": "studio.stills accept", "retouch": "Li Bai wears no futou …"}]}},
 "execution": "api"}
```

`spend.json` has one record per attempt:

```json
{"attempt_id": "a1529c5e…", "route": "gemini:gemini-omni-1.2-flash", "request_id": "video:B03", "unit": "gemini_usd",
 "amount": 0.909786, "state": "accepted", "price_is_estimate": true, "evidence_date": "2026-12-13", "confirmed": false}
```

`accepted.json` maps each request to the file in use (179 entries in v20): path, SHA-256, fingerprint, source attempt,
original, how it was written, what it replaced, and `processing` (for `video:C10`: a mend with 12 gaps). Also kept:
`receipts/`, `answers/`, `handoffs/`, `media/`, and `conditioning/` (the timed voice guide of a speaking clip).
`attempts.json` is written before `spend.json`, the journal repairs itself on load, and `pull` merges it rather than
overwriting it.

### `timeline.json`

Keys: `fps, size, shots, vo, titles, sfx, amb, music, voice_estimated, credits, duration`. Film v20: 62 shots, 48 vo,
74 titles, 55 sfx, 45 amb, 12 music; duration 692.21 s. One entry of each kind:

```json
"shots":  {"id": "A04", "act": "act1", "start": 121.25, "dur": 11.0, "trans": "cut", "xfade": 0.0, "fade": null}
"vo":     {"id": "5b", "file": "voice/parts/5b.wav", "t": 199.25, "dur": 4.3, "shot": "B03"}
"titles": {"kind": "sub", "t0": 113.63, "t1": 118.05, "args": ["越人语天姥，", "But men of Yue tell of Tianmu:"]}
"sfx":    {"name": "wood_knock", "t": 254.625, "gain": -15, "shot": "B08"}
"music":  {"id": "M11", "t0": 650.21, "t1": 692.21, "fin": 4.0, "fout": 6.0, "gain": -1.0, "length": 45}
```

Shot starts in film v20, for before/after pointers (seconds into the cut): P06 50.29, P07 59.29, P08 70.46, B03
196.25, C04 332.25, C09 381.25, C10 394.25, D01 405.25, E01 495.75, F01 568.21, F05 615.21, F07 641.21.

### Voice, score and mix records

- `voice/voice.json`: `parts` (file, dur, unit), `lines` (dialogue), and a `report` per unit from the transcription
  (wrong syllables, what was heard, rate). `voice/choices.json` `{"u05": "u05_tp1.wav"}` beats the transcription.
- `score/score.json`: per cue, the takes with the measures behind the choice and `chosen_by`;
  `score/choices.json` `{"M3": "old/M3_s2.1.wav", …}` holds a person's picks.
- `mix/mix.json` (v20): `{"integrated_lufs": -16.1, "loudness_range": 9.8, "peak_dbfs": -1.7, "stems": {"vo": -28.3,
  "music": -34.2, "amb": -37.6, "sfx": -39.1}}`.

### Mended, restored and retouched records

```json
// clips/mended.json (34 clips in v20); P03 was mended twice, the earlier mend kept under "superseded"
{"replaced": "clips/old/P03.1.mp4", "sha256": "a597…", "gaps": [35, 59, 83, "…"], "frames": 248,
 "superseded": {"gaps": [11, 35, 59, "…"], "frames": 250, "kept_as": "clips/old/P03.2.mp4"}}
// a retimed clip (a 30 → 24 fps clip, studio.mend's cadence): no gaps, and how it was retimed. The form studio.mend
// writes, with F01's counts (337 frames, 336 steps); F01 itself was retimed by a one-off script in round 10
{"replaced": "clips/old/F01.<n>.mp4", "sha256": "…", "gaps": [], "frames": 337,
 "retimed": {"cadence": 4, "double_steps": 84, "phase": 3, "source_steps": 336, "step": 1.25, "made_between": 252,
             "fold": [0.83, 0.81, 0.82, 1.44], "fold_after": ["…"], "speed": "…"}}
// clips/restored.json (13 clips, $3.16): replaced, sha256, endpoint, model "Starlight Precise 2.5",
//   upscale_factor 1, request_id, frames, seconds, price_usd
// stills/accepted.json (22 retouched frames): {"retouch": "Li Bai has taken off his black futou for the night: …",
//   "sha256": "9147…", "replaced": "stills/old/B01_1.png"}
```

### `fixes.json`: the review's changes as data (since round 13)

`films/<slug>/fixes.json`, written by `python -m studio.fixes` (never by hand: it checks each change against the film
before it writes). Format 1: `globals` (a film-wide UPPERCASE name replaced, such as `LIBAI` or `STILL_LEAD`),
`merge` (entries of a film-wide dict, such as `RETOUCH` or `PRODUCTION`), `shots` (`{id: {set, append, replace}}`,
applied in that order; `replace` lists `[old, new]` and the old words must still be there), `cues` (`{id: {set}}`),
`new_cues` (`[{after, cue}]`) and `log` (one entry per change: round, time, by, target, before/after, note).
`studio.load_film` lays it over film.py every time (`load_film(path, fixes=False)` gives film.py as written), and a
fix that no longer fits stops the load with the reason. It is a film record: saved with film.py, and the site shows
a version with its own fixes.json (`webapp/films.py`, `film_fixes`). It does everything `PATCH` did, Tianmu's four
cue edits included, as data.

### The fix lists, the retake lists and the film patch (`notes/film_patch/`), Tianmu

These were the retake overlay's inputs, kept in the scratchpad and copied into the versions' notes. The copy in the
work folder stopped being refreshed after round 5: v20's `notes/film_patch/fixes.json` is byte for byte the review
record's `fixes.round6pre.json`. The final inputs are in the review record (v5), `rounds_5_7/scripts/`. In a new
film, copy them into `notes/` every round.

- **`fixes.json`** `{shot: fix}`: 53 shots in the final copy (review record v5, `rounds_5_7/scripts/fixes.json`). Keys
  used, most first: `amb` 31, `video` 30, `motion` 24, `still` 23, `add` 21, `retouch` 19, `cam` 18, `sheet` 15,
  `replace` 14, `video_replace` 12, `vo_at` 11, `sound` 10, `libai` 9, `pose2` 7, `dur` 5, `fix_sheet` 4 (C01, C09
  and D01 `"dream"`, F03 `true`: the retouch is a face fix and gets that sheet with the frame; read by
  `studio/plan.py`), `clip_in` 3, `motion_replace` 3, `sub_top` 2, then `grade`, `ref_lead`, `reuse`, `trans`. `make_retake.apply_fix()` applies whole texts
  (`still, video, motion, sound`), then `add`, then the `[old, new]` replacements (each asserts that `old` is
  present), then the scalar fields, then `retouch` into `RETOUCH`, and last the shot's `clip_retakes.json` note onto
  `video`. Example (B03, cut):

  ```json
  {"replace": [["glides low over the calm water, about a man's height above it,",
                "glides over the calm water, a full man's height of open air (about two metres) between his boots and the water,"]]}
  ```
- **`clip_retakes.json`** `{_why, shot: what the new take must avoid}`, e.g. TITLE: "The cloud sea is fully formed from
  the first frame … no part of the picture fades, brightens or cross-fades at any time, to the very last frame."
- **`music_fix.json`** `{_why, EXCLUDE, cues, PLAIN}`. `EXCLUDE` starts "Only these acoustic instruments. No bowed
  instruments of any kind …", because Lyria turned round 1's briefs into a modern Chinese orchestra.
- **`retake.json`** is the overlay: `LIBAI, REF_PROMPT, LIBAI_PICTURE, STILL_LEAD, STILL_TAIL, GRADE_LINES, gloss,
  shots` (62 full shot dicts), `cues`, `LIBAI_SHEETS`, `RETOUCH`.
- **`PATCH`**, appended to film.py, loads `retake.json` from the file's own folder, replaces the look and cast names,
  updates every shot, merges `CUES`, and hard-codes four cue edits (M7 ends at C08; a new M7b over C09–C10; M10 tail
  9.5 s; M3 fade-in 0.6 s).
- Old copies are named by round (`fixes.r8pre.json` … `r17pre.json`, `make_retake.r18pre.py`). The bucket's names and
  the scratchpad's differ (`r2pre`, `round6pre`, `r6paidpre`, `r7c10pre`…); only the SHA-256 maps one to the other.

### The site's record: `site/edits.json`

Format 2: notes, verdicts (keep / fix / retake), picks, grades, marks, and asks `{id, kind, target, route, prompt?,
delivery?, takes 1–4, note?, added, done?}`. `python -m studio.webapp notes <ref> [--draft]` prints a version's notes
for an agent to act on. See `reference/16-review-web-app.md`.

## Model routing

### The catalog: `studio/models.toml`, 21 routes

A route is `provider:model` with `capability`, `execution` (`local` = a studio step, `api` = sent by
`studio.produce`, `agent` = a handoff), `unit` (the budget it counts against), `max_refs`, `min_seconds/max_seconds`,
`reference_audio`, prices (`base`, `per_second`, `per_reference`, `token_prices`), `credit`, price evidence and
`transport`. `python -m studio.produce routes` prints them.

| Job | Routes (catalog price) |
|---|---|
| image | `local:flux-2-klein-4b`; `gemini:gemini-nano-banana-2.1` ($0.05); `gemini:gemini-nano-banana-3` ($0.05); `fal:gpt-image-2.6` ($0.06 + $0.008/ref, 16 refs, 1344×768); `fal:flux-3.1` ($0.03) |
| video | `local:studio-2.5d` (takes reference audio); `gemini:gemini-omni-1.2-flash` ($0.069504/s, start frame only, 3–15 s, no audio); `fal:seedance-2.5` ($0.473/s, first + last, 4–30 s); `fal:seedance-2.5-1080p` ($1.164/s); `fal:seedance-2.5-reference` (30 refs, reference audio, **no catalog price**); `runway:seedance-2.5` (agent) |
| speech | `local:qwen3-tts-customvoice`; `gemini:gemini-3.8-flash-tts` ($0.03/line); `runway:gemini-3.8-flash-tts` (agent) |
| music | `local:ace-step-1.5-xl-turbo`, `local:ace-step-1.5-turbo`; `gemini:lyria-3-clip-preview` ($0.04, 30 s only); `gemini:lyria-3-pro-preview` and `gemini:lyria-3.5` ($0.08/song, length in the prompt); `runway:lyria-3-clip`, `runway:lyria-3-pro` (agent) |

Every music route appends "Instrumental only, no vocals." A job a film leaves unset runs on its `local:` default
(`studio/routes.py` `DEFAULTS`).

### How a request gets its route (later layers win)

1. `film.PRODUCTION`: `image_model`, `clip_model`, `speech_model`, `music_model`, `voices`, `speech_takes`,
   `music_takes`, `takes`, `overrides`.
2. `work/<slug>/production.json`, key by key.
3. `overrides`: one request (`video:P08`) or one line's or cue's takes (`music:M1_s2`) on another route.
4. `takes`: make a request again; the earlier file goes to `old/` and the fingerprint changes with the take number.
5. `prices`: a price for a route the catalog has none for (Tianmu priced Seedance-reference at $0.6/s this way).

The plan refuses a route that cannot do the job: too many references, a length outside its range, or a speaking shot
on a route without reference audio (unless the shot has `lipsync=dict(...)` and the route makes sound: round 13). That
last rule is why Omni "won't take" P07, P08 and F05 [O059]. Tianmu decision:
F05 became voice-over and went to Omni; P07/P08 went to Seedance-reference, and their final takes were Omni lip-sync
takes made outside the journal after the owner asked "Why don't we just use Omni to narrate…" [O201]. Routes were mixed
because Omni failed some shots repeatedly; the owner asked the rationale [O198].

### Prompt layers (what leaves the machine)

- **Key frame** (`studio/stills.py`): `LEAD` + the shot's `still` + the look line (`GRADES[grade]`) + `TAIL`. A film
  replaces the wrapping with `STILL_LEAD`/`STILL_TAIL`/`GRADE_LINES`. Lead-ins per frame type: `REF_PROMPT`,
  `REF_LEAD`, `POSE_LEAD`, `EDIT_LEAD`, `FIX_LEAD`, `SHEET_LEAD`. The lead's sheet is `REF_libai_<sheet>` when the shot
  names a `sheet`, else `REF_libai`.
- **Clip**: `STYLE_VIDEO` + `video` + `motion` + the camera phrase + `sound` (`cli.video_prompt`), plus `SPEAKING` for
  an on-camera line.
- **Music**: the cue prompt + "Tempo {bpm} BPM, in {key}." + the route's `prompt_tail`.
- **Site asks**: `production.json` `prompts` replaces the *written* text; the plan still wraps it. It is part of the
  fingerprint.
- **Overlays used in Tianmu** (scratchpad only): in the model comparison, `prompt_patch.json` per work folder,
  applied by monkey-patching (`compare/studiox.py`); in the retake, `retake.json` (above).

### Costs

- `produce plan` multiplies catalog prices by the request: base, per second × asked seconds, per reference. It covers
  no finishing pass, review call or storage.
- Budgets are per unit (`gemini_usd`, `fal_usd`, `runway_credits`) and never added across units; `budget_usd` caps
  the two dollar units together. An estimate is reserved before sending; only `reconcile --charged` is `confirmed`.
- Film v20's journal: $374.86, every record an estimate. By route: GPT Image 2.6 202 requests $13.59; Seedance 34
  $193.93; Seedance 1080p 1 $16.30; Seedance-reference 8 $51.60; Omni 115 $92.99; Lyria 3 Pro 41 $3.20; Lyria 3.5 41
  $3.20; Nano Banana 3 1 $0.05. The owner lifted the cap: "I approve all the budget needs. Don't worry about budget."
  [O124]; fal went 60 → 400 and `budget_usd` 260 → 600.

### Keys

`api` routes read `GEMINI_API_KEY` and `FAL_KEY`. A key goes only to its own provider's host, in a header.
`providers.scrub()` replaces any run of 8 characters of a key with `[key]` in every message, answer and receipt. In a
cloud session the real keys were network secrets on the session proxy, and the variables held placeholders that share
no 8 characters with the provider's addresses. Never put a key in `production.json`, a log or a saved record.

## The retake loop as studio commands (since round 13, 18 Dec 2026)

Each command takes the film (`films/<slug>`) and finds its work folder from `SLUG` (or `--work`). What each writes is
a text file of the film's folder or the work folder's notes, so it goes up with every save. None of these has run on a
real film yet: they were built and tested offline after Tianmu, from its scripts ("Known gaps", which each closes).
The first real use is the second film ([19 · Scaling playbook](19-scaling-playbook.md), "Before film #2").

| Step of a round | Command (one line each; `--help` lists the rest) | Writes | Replaces |
|---|---|---|---|
| open the round | `python -m studio.rounds start films/x --round N --title "…"`, then write the owner's words and the decisions into `notes/rounds/rN.md` | `notes/rounds/rN.json`, `rN.md` | `rounds_head.md` |
| change the film | `python -m studio.fixes shot films/x P07 --round N --by owner --note "…" --replace video "old words" "new words"` (also `--set F=V`, `--unset F`, `--append F TEXT`; `value` for a film-wide name such as `LIBAI`; `cue` for a music cue); `show` and `check` read | `films/x/fixes.json` (its `log` keeps round, who, before/after, note) and `notes/old/fixes.rNpre.json` once a round | `make_retake.py`, `PATCH`, `retake.json`, `fixes.json` of the scratchpad |
| make | `python -m studio.produce drive films/x --only video --max-new-jobs 4 --gate N [--look]` | the journal; `notes/logs/drive-<time>.txt` | `rt.sh`, `drive.sh`, `gate_loop.sh` |
| gate each clip | `python -m studio.review gate films/x --round N [--only IDs] [--look] [--watch]`; `checks` prints each shot's list (film-wide `REVIEW_CHECKS`, the lead's, the shot's `clip_checks`) | `notes/review/rN/<SHOT>.gate.json`; `--look` is booked in the ledger | `clipcheck.py` |
| the binding verdict | `python -m studio.review verdict films/x SHOT --round N --by eye1 --verdict use\|trim\|fix\|retake [--usable-until S] [--problem "2.1s major: …"] [--note …]` (`--from FILE` for a subagent's JSON); `from-site … --edits FILE` takes the site's verdicts and notes (`python -m studio.webapp notes films/x [--draft] --json > FILE`) | `notes/review/rN/<SHOT>.<who>.json` | `review/eye/<shot>.json` |
| what is left | `python -m studio.review summary films/x --round N` | (prints) the call per shot (retake > fix > trim > use) and the to-do list | — |
| lip sync | `python -m studio.lipsync phrases films/x SHOT --write …`, then the Omni take through `produce`, then `lipsync line films/x SHOT --voice own\|convert …`, `remend` after a mend, `score` | `voice/parts/<line>.wav`, `voice/lipsync.json`, the shot's `vo_at` in fixes.json | `lipomni.py`, `vc_try.py`, `mendline.py`, `lipparts.py` (case/09) |
| money | `python -m studio.ledger show films/x`; `adopt` for restores made before booking; `reconcile --bill FILE.csv` once the provider's bill is in | `journal/services.json`; charges on `spend.json` | the spend lines of `round_log.py`; restores booked nowhere; estimates never checked against a bill |
| the log | `python -m studio.rounds log films/x` | `notes/ROUNDS.md` from every round's head, fixes, gates, verdicts, spend and saves; the old log as `notes/old/ROUNDS.rNpre.md` | `round_log.py` |
| the end | `python -m studio.rounds save films/x --round N --ref films/x --review-folder DIR --review-ref experiments/x_review --what "…" --transcript FILE.jsonl` (`--rehearse` first, on the fake bucket); then `python -m studio.rounds check films/x` | both versions, `verify --download` on each, `notes/rounds/rN.saved.json` | `retake_saves20.py`, `session_log.py`, `save_when_token20.sh` |

`rounds save` stops before saving anything if its secrets scan finds a key, a personal address, a home path or the
project id in either save (`python -m studio.rounds scan PATH…` runs it alone). A finishing step books itself:
`studio.restore` (kind "finish"), `review gate --look` ("review"), `lipsync line --voice convert` ("voice").

## The retake loop as actually run (Tianmu, 16 Dec, rounds 1–7)

The retake ran on a patched copy of the film, not on the repository. The scripts sat in the session scratchpad
(`own/retake/`); copies are now in `case/scripts/retake/`, and their command lines are in "Helper scripts" below. This
is the record of what ran. A new film does the same steps with the repository's tools: "How to start a new film".
Each round:

1. **Build the film patch.** `python3 make_retake.py` reads the shot rewrites (`/dev/shm/audit/retake/g1–g4.json`
   from the prompt writers), `fixes.json`, `clip_retakes.json`, `music_fix.json` and the cue briefs, then writes
   `/dev/shm/rt/film/tianmu/film.py` (the repo's film.py plus `PATCH`) and `retake.json`, and sets up
   `/dev/shm/rt/work/tianmu` (cast picture, voice parts, `production.json`). Before changing any of these files, save
   the old copy as `<name>.rNpre.<ext>`.
2. **Make.** `rt.sh <studio module> [args…]` sources the placeholder keys, sets `CINEMA_WORK=/dev/shm/rt/work` and
   `CINEMA_MODELS`, and runs one studio module on the copy from the repo root. Key frames: `rt.sh produce run
   /dev/shm/rt/film/tianmu --only image:… --max-new-jobs N`; corrections with `rt.sh stills accept … --only <id>`.
   Clips: `drive.sh` repeats `produce run` until no chosen row is `running/ready/missing/blocked` without an error.
3. **Gate each clip as it lands.** `gate_loop.sh` runs `clipcheck.py` on every clip that has sat unchanged for 30 s,
   and stops when `studio.produce run` has ended and all are checked. `clipcheck.py` runs `studio.qc`, then Gemini Pro
   watches the clip at 6 frames a second and 1280 px against the shot's prompt and its per-shot CHECKS (e.g. "No cut,
   dissolve, crossfade or transition inside the clip"). The binding verdict comes from **eye reviewers** (subagents,
   about 8 clips each) who pull their own frames and write `review/eye/<shot>.json`: `verdict use|trim|retake,
   usable_until, problems, hints_checked, retake_note`.
4. **Retake** the failures: write the note into `clip_retakes.json` or `fixes.json`, then go back to step 1. Move a
   stubborn shot to Seedance with a `production.json` `overrides` entry (and a second key frame for first-last).
5. **Finish the clips.** `rt.sh mend …`; `rt.sh restore … --only <clips>`; `grade_match_r7.py` (now
   `eval_utils/grade_match.py`) writes the shot grades; `detail_scan.py` and `idscan.py` (YuNet + SFace against the
   sheets) check the result against the bars in [13 · Automated evaluation](../case/13-automated-eval.md), "Bars".
6. **Sound.** `produce run --only music:…` (`<cue>_s1` on Lyria 3 Pro, `<cue>_s2` on Lyria 3.5); `music_check.py`,
   the AST instrument tagger and `cue_ears.py` pick takes into `score/choices.json` → `score choose`; `timeline`;
   `mix`; `mix_check.py` (Gemini listens in 62 s chunks).
7. **Cut.** `rt.sh edit …` → `out/tianmu.mp4`, then `qc`, then a full re-audit by nine reviewers.
8. **Record.** `round_log.py` builds `notes/ROUNDS.md` from `rounds_head.md` (the narrative), every eye verdict per
   shot and round, and the journal's spend by route. Decisions go into `notes/decisions.md`. `session_log.py` extracts
   the conversation record with secrets scrubbed.
9. **Save** (commands in `reference/15-storage-and-records.md`). `retake_saves20.py` saved the film with `--work W --film-dir F
   --keep-renders` and the review record with `--folder /dev/shm/rt/review_save5`, after a rehearsal on the fake bucket
   and a dry run, then ran `verify --download` on both. When the storage token had lapsed, `save_when_token20.sh`
   waited for a new one.

| Film version | What it is |
|---|---|
| v15 | the retake's key frames (+ P01–P05 clips) |
| v16 | the clip round; its cut was skipped by the slug bug |
| v17 | the round 5 re-audit cut, `tianmu.b6b0e8ee.mp4` |
| v18 | round 6, `tianmu.6adffa40.mp4` |
| v19 | round 7, `tianmu.10e3df04.mp4`: 16,613 frames, 11:32.21, 938 MB (895 MiB) |
| v20 | notes only (review record v5 is its companion) |

## Helper scripts

This is the one list of the helper scripts the skill names. Other files name a script and point here. The rows give each
script as Tianmu ran it, from the session's scratchpad.

**The check scripts are now in the repository** (round 11, 17 Dec): `eval_utils/` at the repo's root holds the picture,
motion, lip-sync and sound checks and the whole-cut audit tools below (35 scripts in round 11, two of them new:
`lookalikes.py` and `look_regression.py`; round 12 added `tone_pitch.py` and `onsets.py`), cleaned of absolute paths and run as `python -m eval_utils.<name>`. `eval_utils/README.md` gives
each one's command line, inputs, outputs and source, and says which were dropped (`check2.py`) or abandoned
(`music_era.py`); `checks.md` says when each runs. Use those copies. The other scripts here (retake building and
driving, the paid lip-sync and picture generators, the records, saves and memory tools) are not studio tools. Reference
copies, as they ran, are in `case/scripts/` (round 12): `retake/`, `compare/`, `history/`, `review/` and `work/`, with a
[README](../case/scripts/README.md) that maps each job to the repository's own tool for a new film. The repo's own code is `studio/` (with
`studio/webapp/`), `scripts/*.sh`, `api/`, `tests/` and `eval_utils/`. In the bucket, unless a group says otherwise, the
latest copy is at `store://experiments/tianmu_retake_review@5/rounds_5_7/scripts/<name>`. Older copies sit beside it
(`clipcheck.r1.py`, `make_retake.r7pre.py`, …), and `clip_round/scripts/` holds the clip round's earlier copies. "Paid"
means the script calls a provider directly, outside the journal: read it before you run it.

**Fetch one script.** No `store` command fetches a single file. `show <ref> --files` lists each object with its hash
(`…/idscan.3293be4b.py`); the version's own key drops the hash. From the repo root:

```bash
PYTHONPATH=. python - <<'EOF'
from studio.store import open_store
st = open_store(); rec = st.record("experiments", "tianmu_retake_review", 5)
e = rec["files"]["rounds_5_7/scripts/idscan.py"]; st.b.download(e["object"], "idscan.py", size=e["bytes"])
EOF
```

**Edit before reuse.** Each script hard-codes Tianmu's paths, film id and shot ids. Short names in the last column:
**W** `/dev/shm/rt/work/tianmu` (the retake's work folder), **F** `/dev/shm/rt/film/tianmu` (the patched film copy),
**R** `/dev/shm/rt/review`, **FS** `/dev/shm/rt/fs`, **A3** `/dev/shm/audit3`, **AU** `/dev/shm/audit2/audio`,
**S** the session scratchpad (`<scratchpad>/models`, `<scratchpad>/own/retake`). Point the `/dev/shm` ones (A3, AU and the
rest) at folders on the main disk, or save them every round: a container restart wipes `/dev/shm`
(`reference/17-operations-and-safety.md`, "Container restarts").

Retake building and driving:

| Script | What it does | Command line | Edit |
|---|---|---|---|
| `make_retake.py` | Builds F (the repo's film.py + `PATCH` + `retake.json`) and W (cast picture, voice parts, `production.json`) from the prompt writers' `g1–g4.json` and the `fixes.json`, `clip_retakes.json`, `music_fix.json` beside it | `python3 make_retake.py` | F, W, S; `g1–g4.json` are read from `/dev/shm/audit/retake/` (saved in `…@1/audit/retake/`); the cue edits written as code |
| `rt.sh` | Runs one studio module on the copy with placeholder keys | `rt.sh <module> [args…]`, e.g. `rt.sh produce plan F --items` | S, `CINEMA_WORK` |
| `drive.sh` | `produce run` every 20 s, up to 200 rounds, until no chosen row is open | `drive.sh <name> <max new jobs> <only…>`; log `/dev/shm/rt/drive_<name>.log` | F, S |
| `gate_loop.sh` | `clipcheck.py` on each clip unchanged for 30 s; stops when `produce run` has ended | `gate_loop.sh` | W, R, S |
| `r7_notes_patch.py` (`…2.py`, `…3.py`) | One-off: the owner's round-7 notes written into `fixes.json`; asserts each old text is there | `python3 r7_notes_patch.py` (once) | a template only |
| `kf_inputs.py` | A key-frame reviewer's input: prompts as sent, clip prompt, checks, neighbours | `kf_inputs.py <group> <IDs…>` → `R/kf_<group>.json` | W, F |
| `regen.py` | Paid. An original (v14) frame redrawn from its own prompt with the new portrait (GPT Image 2.6) | `regen.py <out dir> <SID…>` | F, W |
| `dream_versions.py` | Paid. D01–D09 in the dream look: `regen` (same prompt) or `edit` (the frame edited) | `dream_versions.py regen\|edit <out dir> <SID…>` | F, W |
| `faceswap.py` | **Dead end** (`case/20-dead-ends.md`): crop, swap and paste a face | `faceswap.py nb3\|gpt <out dir> <SID:face_index…>` | — |
| `make_patch.py`, `studiox.py` | 13 Dec comparison: `prompt_patch.json` per work folder, and a studio module run with it | `make_patch.py [--show ID…]`; `python3 studiox.py <module> [args…]` | S; saved at `store://experiments/tianmu_compare_overview@1/tools/compare/` |

Picture checks and grade:

| Script | What it does | Command line | Edit |
|---|---|---|---|
| `clipcheck.py` | The Gemini gate: `studio.qc`, then Gemini Pro watches at 6 fps, 1280 px, against the shot's checks. Paid (cents) | `clipcheck.py <ID…>` → `$GATE_OUT/<ID>.json` (default `R/clipcheck2`) | W, F, the checks in `g1–g4.json`, `R/clip_q2.md` (saved in `…@5/rounds_5_7/review/`) |
| `ears.py` | One file and a question to Gemini; its `ask()` is what the Gemini checks import. **Dead end as a lip-sync judge** | `ears.py <file> <question file or text> [--model gemini-pro-latest] [--text]` | — |
| `motion_check.py` | Frozen clips: change after the first second | `motion_check.py [IDs…]` → `R/motion.json` | W, R |
| `idscan.py` | Identity per shot over a cut: YuNet + SFace against both sheets, a frame every `step` | `idscan.py <cut.mp4> <shots.json> <out.json> [step=12]`; `shots.json` is the audit's (`shots.py`: `id`, `frames`), not the film's export | `SHEETS` (W), the ONNX models (S) |
| `idstill.py` | The same for key frames | `idstill.py <png…>` | needs `idscan.py` beside it |
| `detail_scan.py` | Softness: Laplacian detail of frames 12 and 48 against the key frame | `detail_scan.py [IDs…]` → `FS/r7_fix/detail_scan.json` | W, FS |
| `judder.py` | The once-a-second dropped frame: share of change spikes on the 24-frame beat | `judder.py <clip.mp4…>` (prints) | — |
| `mend_verify.py` | A re-mended clip against its original: double steps left, half steps added | `mend_verify.py <work> <shot…>` → `FS/r7_checks/mend_verify.json` | FS |
| `clipsheets.py` | Every frame of a clip's used part on 8×6 contact sheets | `clipsheets.py <ID…>` → `R/clips/<ID>_NN.jpg` | W, R |
| Audit tools: `shots.py`, `frames.py`, `flags.py`, `check2.py`, `lineup.py`, `sheets.sh` | The whole-cut audit: shot table; every frame's change, motion, hash and faces; flags; camera-only and repeat checks; face lineup; contact sheets | `shots.py`; `frames.py <cut.mp4>`; `flags.py`; `check2.py <cut.mp4>`; `lineup.py` (reads `A3/film_r6.mp4`); `sheets.sh <cut.mp4>`; all write in A3 | A3, F, W, S. Latest in `…@5/rounds_5_7/audit3/`; round 5's in `…/audit2/`; the first audit's (with `audio.py`, `pinyin_check.py`, `sheet_one.sh`, CLAP's `music_era.py`) in `…@1/audit/` |
| `grade_match_r7.py` (round 6: `grade_match.py`) | The shot grade: each flagged shot pulled half way (K 0.5) toward its anchors' mean colour | `grade_match_r7.py [--dry-run]` → `production.json` `grade` (old copy kept once), report `FS/r7_fix/grade_match.json` | W, `GROUPS` (shots and anchors), K |

Lip sync (method in `case/09-lipsync-and-dialogue.md`):

| Script | What it does | Command line | Edit |
|---|---|---|---|
| `lipcmp.py` | Paid. The comparison: Omni, OmniHuman 1.5, sync-3 | `lipcmp.py track`; `lipcmp.py submit omni\|omnihuman\|sync3 <shot>`; `lipcmp.py collect` → `/dev/shm/rt/lipcmp/` with `receipts.json` | W, the output folder, the shots |
| `lipomni.py` | Paid (about $0.76 a take). Omni takes paced like our recorded line | `TAKE=r7a python3 lipomni.py P07\|P08` → `FS/r7_lip/omni_<shot><take>.mp4` | the phrase timings and prompts; needs `lipcmp.py` beside it |
| `lipscore.py` | Mouth opening (LivePortrait landmarks) against loudness: best lag in −6..+6, and mouth motion in the silences | `lipscore.py <clip.mp4> <sound.wav or the clip> <face x,y,w as fractions> [label]` → prints; `<clip>.lips.npy` | `CINEMA_MODELS` default |
| `lipcurve.py` | The correlation at every lag −15..+15 from a saved `.lips.npy` | `lipcurve.py <clip.lips.npy> <sound.wav> [label]` | imports `lipscore` from S |
| `lipfit.py` | Our line re-timed onto a clip's own speech, phrase by phrase (DTW on MFCCs, ffmpeg rubberband) | `lipfit.py <clip> <line> <out> [--from S] [--to S] [--phrases s-s,…] [--report F] [--lead 0.05] [--smooth 0.12]` | — |
| `lipparts.py` | The two final lines: P07 in Omni's own voice, P08 our line fitted | `lipparts.py` → `FS/r7_lip/parts/{friend,libai_intro}.wav`, `parts.json` | the takes, onsets, W |
| `vc_try.py` | Paid. Omni's reading converted to the narrator's voice (fal chatterbox speech-to-speech) | `vc_try.py <source.wav> <target_voice.wav> <out.wav>` | — |
| `mendline.py` | A line stretched by 25/24 for a mended clip, with its new onset | `mendline.py <line.wav> <onset frame in the provider's clip> <out.wav>` | — |
| `lipsync.py` | **Dropped**. Paid. LatentSync on fal over a finished clip | `lipsync.py <clip.mp4> <line.wav> <offset s> <out.mp4>` (`LIPSYNC_ENDPOINT` picks another) | — |
| `import_synced.py` | Round 6: the receipt for a LatentSync clip, then `produce import` | `import_synced.py <shot> <attempt id> <lipsync job id> [--dry]` | W, F, S; see "Importing a take made outside the plan" |

Sound:

| Script | What it does | Command line | Edit |
|---|---|---|---|
| `music_check.py` | Paid (cents). Gemini listens to each score take against its brief and scenes | `music_check.py [takes…]` → `R/music/<take>.json` | F (`retake.json`), W, `R/music_q.md` (saved in `…@5/rounds_5_7/review/`) |
| `take_ears.py`, `cue_ears.py` | Neutral instrument listening, twice per take or per chosen cue; fails on a bowed, keyboard, electronic or sung source | `take_ears.py <wav…>` → `AU/ears/`; `cue_ears.py` → `AU/cue_<id>_<k>.json` | AU, W |
| `mix_check.py` | Paid (cents). Gemini listens to the mix in 62 s chunks, with what is on screen | `mix_check.py [chunk numbers…]` → `AU/mix_<n>.json` (`MIXCHECK_OUT` changes it) | W, F |
| `stem_check.py` | Neutral listening of one stem over a window | `stem_check.py <music\|amb\|sfx> <start s> <length s>` (`STEMCHECK_OUT`) | W |
| `ast_tag.py` | The instrument gate: AudioSet (AST) classes over 10 s windows | `ast_tag.py <wav…>` → `AU/ast/<name>.json` | the AST model folder (`/dev/shm/hfast/ast`) |
| `ast_events.py`, `ast_fine.py` | AST top labels at given times; a fine scan of a stretch | `ast_events.py <wav> <len> <t…>`; `ast_fine.py <wav> <t0> <t1> [win] [hop]` | the AST model folder |
| `sfx_try.py` | Candidate one-shots through the studio's sfx chain, tagged by AST | `sfx_try.py <specs.json> [out dir]` | the AST model folder |
| `duck_curves.py`, `duck_stats.py` | The music's fader rides as the mix applies them, and their statistics | `CINEMA_WORK=… duck_curves.py <film dir> <out.npz>`; `duck_stats.py <out.npz>` | — |
| `tone_check.py` | Paid (cents). Pinyin with tone marks of a voice part, asked several times | `tone_check.py <part…>` | W |
| `briefs.py` | Data, imported: the Tang-instrument cue briefs and their fixed tail (`TANG`) | — | saved at `…@5/review_gpt/briefs.py` |

Records, saves and memory:

| Script | What it does | Command line | Edit |
|---|---|---|---|
| `round_log.py` | `W/notes/ROUNDS.md` from `rounds_head.md` (beside it), every eye verdict (`R/eye/`) and the journal's spend | `round_log.py` | W, R |
| `session_log.py` | The conversation record: owner's messages, replies, compaction summaries, subagents' reports; addresses and keys scrubbed | `session_log.py <out dir>` | the session transcript's path |
| `save_notes.py` | A version's notes: `CHANGES.md`, frame and clip prompts, the film patch, contact sheets | `save_notes.py` → `W/notes/` | W, F |
| `retake_saves20.py` | The two saves: rehearse on `tests/gcs_fake`, read-only dry run, real saves, `verify --download` | `retake_saves20.py fake\|dry\|real\|verify` | the refs, the expected numbers (film 20, review 5), the folders, `--what` |
| `save_when_token20.sh` (and `…19.sh`) | Waits for a storage token (a probe every 30 s), writes the session record, runs the secrets grep (exit 5 on a hit), then `real` and `verify` | `TRIES=225 save_when_token20.sh`; log `FS/r7_fix/logs/save20.log` | the paths, the saver |
| `flacpack.py` | WAVs packed as FLAC to free RAM disk, restored byte for byte | `flacpack.py pack <manifest.json> <wav…>`; `flacpack.py unpack <manifest.json>` | — |
| `shm_owners.py`, `shm_dups.py`, `shm_link_dups.py` | What fills the RAM disk; byte-identical copies; hard-linking them | `shm_owners.py`; `OUT=<dups.json> shm_dups.py <root…>`; `shm_link_dups.py` (reads `FS/r7_fix/dups_scan.json`) | the paths and the folders it never links |
| `build_history.py`, `installs.py`, `rounds.py` | The 14 Dec key-frame rounds rebuilt from the journal as versions (`rounds.py` is data) | `build_history.py gpt26\|nb3`; `installs.py <model>` | S; saved at `store://experiments/tianmu_compare_overview@1/tools/history/` |
| `spend.py` | The comparison's spend, counted once per attempt | `spend.py` | S; saved at `…overview@1/tools/compare/` |

Not in the retake's bucket folder: `keys.sh` (placeholder keys only, see `reference/17-operations-and-safety.md`);
the prototype's `sheet.py`, `clipsheet.py`, `balance.py`, `hear.py`, `pop_check.py`, `verify_v2.py`, `drive_parts.py`;
the first films' `render_full.sh` and `credits_splice.py`; the dead ends `face_track.py` and `fit_recede.py`. Round 11
saved them in the skill's sources record (`experiments/film_studio_skill_sources@16` and later, under
`round11/prototype_scripts/`), and they are in `case/scripts/work/` and `case/scripts/compare/`.

## How to start a new film

### Files to write

| File | Where | Start from | Must hold |
|---|---|---|---|
| `film.py` | `films/<slug>/` | `tests/demo_film.py`, `films/tianmu/film.py` | every name in the film.py table: `SLUG, FPS, SIZE`, titles, `POEM` with TTS text, `DELIVERY`, `DIALOGUE`, the lead's description, `STYLE_VIDEO`, `GLOSS`, `KEY`, `CUES`, `ACTS`, `SHOTS`, `RETOUCH`, `CREDITS` with the AI disclosure, `PRODUCTION`, the three functions; optionally the look and cast names |
| the lead's picture | `work/<slug>/cast/<name>.png` | the owner's reference picture | named by `LIBAI_PICTURE`; `REF_PROMPT` turns it into `REF_libai`; each `LIBAI_SHEETS` look makes `REF_libai_<look>` |
| `production.json` | `work/<slug>/` | the v20 example | routes per job, `voices`, takes, budgets per unit and `budget_usd`; `production_approved: true` once the work is priced (the code sends nothing without it) |
| `notes/bible.md` | `work/<slug>/notes/` | Tianmu's sections | the lead's face, age, mood; banned words; dress by scene; the look; who must not look like the lead |
| `notes/decisions.md`, `notes/rounds/rN.md`, `notes/CHANGES.md` | `work/<slug>/notes/` | film v20's notes | the owner's words quoted, per round (`notes/ROUNDS.md` is made from them by `studio.rounds log`) |

Write the film in film.py; once review starts, make each change with `python -m studio.fixes`, so it is data with its
reason and round (`fixes.json`). Any other file film.py reads must sit beside it: every top-level text file of the
film's folder is saved as a film record, and a save is refused if the film cannot load from its records alone.

### Commands, in order, with a check per stage (API path)

0. **Environment.** `export CINEMA_WORK=<work root> CINEMA_MODELS=<models>`. Keys: proxy secrets with placeholders in
   `GEMINI_API_KEY` and `FAL_KEY`. Storage: `CINEMA_GCS_TOKEN` or the proxy secret, minted with
   `scripts/setup_storage.sh` (one hour; `HOURS=12` needs a project in an organization: 15, "Tokens and access"). `python -m
   studio.fetch opencv fonts samples` (plus `whisper-turbo clap-music` for the listening steps; `opencv` is the face
   models every identity check needs).
1. **Script.** `python -m studio.cli export films/<slug>` (every save also re-exports). Check: `screenplay.md` reads as the story; every shot has
   still and video text; `line_at` makes sense; cards and glosses are right.
2. **Cost.** `python -m studio.produce routes`, then `python -m studio.produce plan films/<slug> --items`. Check: every
   request has a route and a price. Set `production_approved` and the budgets for the work you are about to run, and report the totals.
3. **Cast sheet first.** `python -m studio.produce run films/<slug> --only image:REF_libai` (and each
   `image:REF_libai_<look>`). This id works today for any film: `stills.py` and `plan.py` hard-code the lead's id as
   `libai`, and the lead is `LIBAI` in film.py with `libai=True` on his shots. `image:REF_<lead>` (as in 00 and
   SKILL.md) is the name only after the `CAST` change below. Other characters already get `image:REF_<id>` from
   `production.json` `cast`. Check: the face matches the reference picture and the bible. Save a version.
4. **Key frames.** `python -m studio.produce run films/<slug> --only image --max-new-jobs N`, repeated until
   `produce status` shows none open. Check every frame against the bible. Run the identity scan (`idstill.py`) and
   hold each frame to the identity and lookalike bars in [13 · Automated evaluation](../case/13-automated-eval.md), "Bars".
   (0.363 is SFace's own same-person line, used only for lookalikes, not as the lead's pass bar.) Fix by editing the
   prompt, by `RETOUCH` + `python -m studio.stills accept films/<slug> --only <id>`, or with a `_fix` request. Save a
   version per review round (Tianmu film v1–12 did).
5. **Voice.** `produce run --only speech`, then `python -m studio.voicecheck films/<slug>`, then
   `python -m studio.timeline films/<slug>`. Check `voice/voice.json` `report` (wrong syllables, rate) and listen.
6. **Clips.** `python -m studio.produce drive films/<slug> --only video --max-new-jobs N --gate N` (repeats `run` and
   gates each clip as it lands). Speaking shots need their voice part first and either a route with reference audio,
   or `lipsync=dict(...)` on the shot so Omni says the line itself (`studio.lipsync`; the method is case/09). Check
   each clip: the gate (`studio.review gate`, `--look` for the model's watch), then an eye reviewer's verdict
   (`studio.review verdict`) against the per-shot checks, the bible, mouth sync. Retake by writing what to avoid into
   the prompt (`studio.fixes shot … --append video "…"`); trim the model's opening frames with `clip_in` instead of
   retaking.
7. **Clip finishing.** `python -m studio.mend films/<slug>` (check `clips/mended.json`: gaps put back, clips retimed), `python -m studio.restore
   films/<slug> --only <soft clips>` (check detail against the key frame), the shot grade (then `timeline` again).
8. **Music** (needs only the timeline, so it can run beside steps 6–7). `produce run --only music` (two routes ×
   takes via `overrides`), then `python -m studio.score pick films/<slug>`, or picks by ear into
   `score/choices.json` and `python -m studio.score choose films/<slug>`. Check the instruments against the brief and
   the fades at the cuts.
9. **Mix.** `python -m studio.timeline films/<slug> && python -m studio.mix films/<slug>`. Check `mix/mix.json` against
   the loudness bar in 13, "Bars" (v20: −16.1 LUFS integrated, peak −1.7 dBFS; stems vo −28.3, music −34.2, amb −37.6,
   sfx −39.1). Listen in chunks. Keep 3 GB of RAM free.
10. **Cut.** `python -m studio.edit films/<slug>`, then `python -m studio.qc films/<slug>` (it reads the clips, not the
    finished file: check the file with case/11's "Checks"); `--deliver 500` for a copy under 500 MiB. Check titles,
    subtitles, black cards and the speaking shots' sync end to end; for a full re-audit, split the film by act among
    reviewers.
11. **Save** with `python -m studio.rounds save films/<slug> --round N …` (the log, the exports, the secrets scan,
    the work folder and the review record, `verify --download` on both; "The retake loop as studio commands"), or by
    hand with the commands in `reference/15-storage-and-records.md`. Report the version numbers: `save` prints
    `[store] saved <area>/<id>@N: …`, `notes/rounds/rN.saved.json` keeps them, and `history <ref>` lists every
    version.
12. **Site.** The film appears in the Library if `STUDIO_FOLDERS` matches (an owner-side setting: see
    `reference/16-review-web-app.md`, step 3, before telling the owner to look). Further retakes can come from the
    site's asks (`python -m studio.webapp apply … --yes`).

The local CPU path instead: `fetch` → `stills encode/render/accept` → `depth` → `flow` → `voice` → `voicecheck` →
`timeline` → `score gen && score pick` → `face` → `motion` → `mix` → `edit` → `cli export` (see `case/01-prototype.md`).

### Tianmu-specific code to change before scaling

| Where | Hard-coded | Generalize to |
|---|---|---|
| `studio/stills.py` (15 mentions), `plan.py` (17), `webapp/stages.py` (18), `webapp/apply.py` (6), `voice.py` (3), `mix.py`, `motion.py`, `cli.py`, `webapp/films.py` | the lead is `libai`: `LIBAI`, `LIBAI_PICTURE`, `LIBAI_SHEETS`, `REF_libai(_<look>)`, the shot flag `libai=True`, the dialogue key `libai_intro` | a `CAST` table `{id: {description, picture, sheets}}` and a shot field `cast=[…]`; `production.json` `cast` already does this for other characters |
| `studio/stills.py:22` `LEAD`, `GRADES` | "live-action historical epic set in Tang dynasty China"; Tianmu's grade names | a neutral default; the film already can override it with `STILL_LEAD`/`STILL_TAIL`/`GRADE_LINES` |
| `studio/plan.py:78` `SPEAKING`; `providers.py:582` | "Spoken on camera, in Mandarin"; "timed Mandarin performance guide" | a film `LANGUAGE` |
| `studio/voice.py:17` | `SPEAKER = "Uncle_Fu"` (local narrator preset) | a film setting |
| `studio/mix.py:41` `VERB` | reverb per speaker key (`eunuch`, `friend`, `libai_intro`) | derived from `DIALOGUE` |
| `studio/cli.py` | a fixed Li Bai sentence in the screenplay intro; labels 宦官 / 友人 / 李白 | done in round 12: the film's `SCREENPLAY` |
| `studio/timeline.py` `credit_rows`, `studio/titles.py` poem page | the credits' poem row "李白《梦游天姥吟留别》"; the byline "唐 · " | done in round 12: from `CREDITS` (`poem`, `sound`, `poem_by`) or the title and author |
| `studio/stills.py` `POSE_LEAD`, `SHEET_LEAD`, `REF_LEAD` | "man", "his", "beard" | done in round 12: the film can set its own; one `STILL_LEAD` per film, with a shot's `still_lead` for exceptions |
| `POEM`, `DELIVERY`, `voicecheck` | a classical poem in units and parts; Mandarin pinyin comparison | any text in units; checks per language |
| `studio/titles.py` | Noto Serif SC + English; bilingual subtitles | the film's languages |
| `PATCH` in v20's film.py | cue edits M7/M7b/M10/M3 written as code | done in round 13: `fixes.json` `cues` and `new_cues` |
| the helper scripts | absolute paths, shot ids, checks, store refs and version numbers (the "Edit" column of Helper scripts) | done in round 13: studio commands that take the film as an argument ("The retake loop as studio commands") |

The `S()` docstring still names prototype-era models ("SDXL-class", "MiniMax H3 / Veo / Wan").

## Tests, and how to run them under the memory limit

All tests are offline: providers, the bucket and Cloud Run go to stand-ins (`tests/gcs_fake.py` can fail with 503,
drop, half-write, lose a reply and forget). A static count on 18 Dec 2026 (after round 13 and the restore round that followed) gives 522 test
methods in 26 files; round 7's count was 373:

| File | Tests | Covers |
|---|---|---|
| `test_models.py` | 181 | routes, plan, journal, providers, produce (classes Catalog, Planning, Asked, Gates, Speaking, Handoff, Healing, Merging, …) |
| `test_site.py` | 72 | the site's API over the fake bucket with the demo film: checkpoints, auth, middleware, signing, stages, `apply`, `notes --json` |
| `test_cloudrun.py` | 44 | the Cloud Run client, job and metadata token |
| `test_store.py` | 37 | `gcs.py` and `store.py`: save, pull, verify, faults |
| `test_lipsync.py` | 25 | round 13: `studio.lipsync` phrases, line (own voice or converted), remend, score; plan's lip-sync fields |
| `test_rounds.py` | 22 | round 13: `studio.rounds` start, log, scan (the secrets patterns), session (the conversation record), save, check |
| `test_review.py` | 21 | round 13: `studio.review` checks, gate (`--look`, `--watch`), verdict, from-site, summary |
| `test_ledger.py` | 19 | round 13: `studio.ledger` book, settle, merge, note, adopt, report, reconcile with a bill |
| `test_new_film.py` | 14 | round 12: a new film's credits, screenplay, checklists, leads and sound names |
| `test_fixes.py` | 9 | round 13: `fixes.json` apply and overlay; a pulled version loads from its records alone |
| `test_qc.py`, `test_mix.py`, `test_grade.py` | 9, 9, 8 | qc faults; the music ride and piecewise mix; CDL arithmetic (same as `cdl.ts`) |
| `test_docs.py` | 6 | round 13: the docs say what the code does (live routes, keys, the runner, storage counts) |
| `test_timeline_black.py`, `test_restore.py`, `test_eval_tone_pitch.py` | 5, 9, 5 | black cards; restore takes back only the same shot and books its cost, runs side by side take turns on the ledger, a paid clip is kept when the ledger stays busy; the tone and pitch check |
| `test_store_rehearsal.py`, `test_hosted_cloud.py`, `test_eval_audit_defaults.py` | 4, 4, 4 | saves on the stand-in bucket; the run endpoint and `runs.runner`; the audit tools' defaults |
| `test_mend.py`, `test_eval_onsets.py`, `test_eval_clip_in.py`, `test_fetch.py` | 3, 3, 3, 3 | 1 Hz gaps; onsets; `clip_in` in the eval tools; `fetch` names |
| `test_clip_in.py`, `test_score_put.py` | 2, 1 | `clip_in`; a cue put in place |

On 19 Dec 2026 the 4-step cadence added 11: `test_mend.py` 11 (the fold on made-up motion, the retime of a
30 → 24 fps clip, clean and near-still clips left alone, `mend.run` routing each clip to its fix and retiming a clip
mended once a second from its original), `test_qc.py` 10 (the gate's `cadence`), `test_models.py` 183 (a retimed
clip stays the accepted one, after a mend or a restore). The full suite ran 526 tests, all passing.

Round 13's file-by-file run is in its record (`notes/review/` of the skill sources' round 13 folder). Not covered:
stills, depth, flow, voice, voicecheck, score gen/pick, face, motion, foley, titles, the edit's conform as a whole and
every scratchpad review tool. There is no UI test and no CI (no `.github/`); `npx tsc --noEmit` in `studio/ui` is the
type check.

```bash
python -m pytest -q -p no:cacheprovider tests/test_models.py   # one file at a time: what round 7 did
for f in tests/test_*.py; do python -m pytest -q -p no:cacheprovider "$f" || echo "FAILED $f"; done
python -m unittest tests.test_site              # unittest also works per file
```

Memory seen in the 16 GB, 4-CPU container: the limit was 13,674 MiB and counts `/dev/shm`. The full suite in one
process was killed at 525 MB free; four `test_mix` tests were killed with about 500 MB free (they pass on 25 s of audio
instead of 125 s). Mixes 13, 14 and 16 were killed (rc 137) until `studio/mix.py` was made piecewise and bit-identical
(mix22 peaked at about 1.8 GB). The first edit ran out of memory until WAVs in `/dev/shm` were packed to FLAC
(`flacpack.py`). Loading whisper-turbo was killed, so the listening checks used Gemini. Free disk fell to 283 MB at one
point. Before a test run, a mix or an edit: check `free -m` and `df -h /dev/shm /`, and move media out of `/dev/shm`.

## Known gaps and debt

Each gap: what it is, the evidence, and what a scaled pipeline must fix first. Round 13 (18 Dec 2026) built a fix for
each of the seven, offline and with tests; none has met a real film yet, and the second film is their first use
("Done in round 13" under each; [19](19-scaling-playbook.md), "Before film #2").

1. **The saved exports are stale.** `make_retake.py` copied the repo's `screenplay.md`, `shots.json` and
   `subtitles.srt` into the film copy and never re-exported. Film v20's three files are byte-identical to the
   klein-era exports: P03's `still_prompt` says "a lean 45-year-old … bright, lively eyes", words the bible bans; of
   `subtitles.srt`'s 52 entries only 3 match a timeline title; `notes/CHANGES.md` wrongly calls `shots.json` the
   retake's export. The site's 01 Story step shows these files.
   **Fix first:** make `studio.store save` export the film as loaded (or refuse to save when the saved exports differ
   from a fresh `studio.cli export`).
   **Done in round 13:** `store.refresh_film` makes the three exports again from the film as loaded before every
   `save`, in the site's runner and in `rounds save`; `store plan` reports which would change.
2. **The film patch is not saved as a film record.** `store.FILM_RECORDS` is film.py, screenplay.md, shots.json and
   subtitles.srt. v20's `film/film.py` loads `retake.json` from its own folder, but `film/retake.json` was never saved,
   so a `pull` of v20 cannot run its own film.py. `notes/film_patch/retake.json` is an early copy (no C10 sfx, no P06
   refs). The final `fixes.json` (sha `b3256ca9…`) and `make_retake.py` (`c2d6647f…`) exist only in the review record.
   **Fix first:** forbid side files, or add every file film.py reads to `FILM_RECORDS`; add a test that pulls a version
   into an empty folder and loads its film.py.
   **Done in round 13:** every top-level text file of the film's folder is a film record (`store.film_records`), the
   fixes are data in `fixes.json` instead of a patch, and a save is refused (409) when the film cannot load from its
   records alone in an empty folder; `tests/test_fixes.py` pulls a version and loads it. v20 itself still lacks its
   `retake.json` (a records-only version would add it; the film loop is paused).
3. **The site cannot see the overlay.** `studio/webapp/films.py` reads film.py with `ast` only, so values the `PATCH`
   sets at import time (the retake's prompts, look, cue edits) are invisible. The site shows the base film's texts "as
   written" while the journal holds what was sent.
   **Fix first:** put the film's data in a declarative file (JSON/TOML) that both the studio and the site read, or have
   the site read a fully resolved `shots.json` saved by fix 1.
   **Done in round 13:** both: the site lays the version's own `film/fixes.json` over what it reads of film.py
   (`webapp/films.py`, `film_fixes`), and the saved exports are fresh. The look texts (`STILL_LEAD`, `REF_PROMPT`, …)
   are now read from the film too, labelled "set in fixes.json" where the fixes set them.
4. **Spend and provenance outside the journal.** Restore ($3.16) is only in `clips/restored.json`. No Gemini review or
   listening call is booked anywhere. The lip-sync comparison and the Omni lip-sync takes were made outside the
   journal, and $32.40 of Seedance-reference estimates is booked on the five imported P07/P08 takes (accepted P07
   `3c89a8ef…`, P08 `c8d467cc…`; the recipe and the workaround are in "Importing a take made outside the plan"). All
   443 spend records are unconfirmed estimates.
   **Fix first:** every paid call (finishing, review, trials) goes through the journal under its own route; an
   imported take is booked on the route that made it; reconcile against provider bills once per film.
   **Done in round 13:** `studio.ledger` (`journal/services.json`): restore, the review's model watch and voice
   conversion book each call before it is sent; `produce import --route NAME [--charged]` books a take on its maker;
   `ledger show` totals every unit and lists money still outside, `adopt` books old restores, `reconcile --bill CSV`
   sets the bill's figures. A speaking shot's Omni take is now the plan's own request, booked on Omni
   (`lipsync=dict(...)`, `studio.lipsync`). The 443 Tianmu records are still estimates until a bill is reconciled.
5. **Cloud Run was never deployed.** The runner (`cloudrun/Dockerfile`, `studio/webapp/job.py`, `cloudrun.py`,
   `scripts/setup_cloud_run.sh`) is built and tested offline only; `studio/store.json` has no `cloudRun` entry, so the
   hosted site answers 501 with a command. No live `python -m studio.webapp apply --yes` appears in the session record
   (unclear; `python -m studio.store history` would show any "Applied: …" version). `HOURS=12` storage tokens cannot
   work on a project with no organization above it (found on 17 Dec: 15, "Tokens and access"); the owner refreshed
   1-hour tokens by hand ("storage token updated" [O186]; "How do I increase the retention of the secret…" [O204]).
   **Fix first:** deploy the job, run one dry run and one $1 live `apply` from the site, and confirm 16 GiB is enough
   for the largest film; or remove the run button and say so.
   **Done in round 13 (the second choice):** the film view says where runs happen (`runs.runner`: local, cloud or
   none); with none, the Queue shows no Run button, only the command to run in a studio on your own computer and one
   line on turning runs on. Deploying the job is still the owner's step (`docs/CLOUD_RUN.md`).
6. **Stale documentation.** `docs/MODELS.md` line 6, `studio/providers.py` line 8 and `README.md` line 100 say no
   request reached a live provider (443 did). MODELS.md "Keys" says the proxy-secret path "has not been tried yet" (it
   made the whole GPT film). `docs/CLOUD_RUN.md` "Status" says `hosted.py` does not start runs (it does). The README
   describes only the local CPU film. STORAGE.md's object count predates v19/v20.
   **Fix first:** correct these lines, and add a docs check to the end-of-round list.
   **Done in round 13:** all corrected (MODELS.md has a "Live" status paragraph), and `tests/test_docs.py` fails if a
   stale phrase comes back or a doc names a `python -m studio.X` that does not exist; `rounds check` runs it.
7. **The real loop lives in the scratchpad.** The gates, the overlay builder, the round log, the session log and the
   save scripts (all in "Helper scripts") are not in the repository (the checks are, since round 11: `eval_utils/`). They use absolute paths in `/dev/shm/rt` and
   `/dev/shm/audit`, which no longer exist, and their only copies are in the review record.
   **Fix first:** move them into the repository as studio steps that take the film as an argument (for example
   `studio.retake` for the fix lists, `studio.review` for the gates with per-shot checks as data, `studio.rounds` for the
   round log, and one save step that does the two saves, the secrets scan and `verify --download`), each with tests.
   **Done in round 13:** "The retake loop as studio commands" (`studio.fixes` in place of `studio.retake`,
   `produce drive`, `studio.review`, `studio.lipsync`, `studio.ledger`, `studio.rounds`), with tests.

Smaller debts: no CI or UI tests (the type check, `npx tsc --noEmit` in `studio/ui`, is run by hand); the site grade (via `apply`) and `grade_match_r7.py` both write the shot
grade, `production.json` `grade`: per shot the later write wins, and `grade_match_r7.py` also drops the grade of any
shot in its groups that it no longer grades, a site grade included; nothing checks the bible's banned words against
prompts; the old-copy names differ between bucket and scratchpad (map them by SHA-256); v16–18 lack `mended.json`,
`restored.json`, `cast/` and other folders (copies in review v4 `rounds_5_7/work_extras/`).

Order they were fixed in (round 13): 7 and 2 together (the loop and the film's data become repository code and
records), then 1 and 3 (one resolved film the site reads), then 4 (one ledger), then 5 and 6.

## Pointers

- Code: `studio/` (stages above), `studio/models.toml`, `studio/routes.py`, `studio/plan.py`, `studio/produce.py`,
  `studio/journal.py`, `studio/providers.py`, `studio/store.py`, `studio/gcs.py`; `tests/`; `docs/MODELS.md`,
  `docs/STORAGE.md`, `docs/SITE.md`, `docs/CLOUD_RUN.md`; the repo's `CLAUDE.md` (the record rule).
- Commits: `1f5a4b1` (`clip_in`), `3554643` (mend; qc flags the beat), `6f47abe` (qc gate, sheet from a portrait, black
  cards), `d7cc9f7` (`ref_lead`), `61fef75` (`LIBAI_SHEETS`), `530cf1d` (save the cut by `SLUG`), `acd8137` (main with
  rounds 5–7).
- Records: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/ROUNDS.md`, `…@20/notes/decisions.md`,
  `…@20/notes/film_patch/`, `…@20/journal/attempts.json`, `…@20/timeline.json`, `…@20/production.json`.
- Scripts: "Helper scripts" above. Run logs in `store://experiments/tianmu_retake_review@5/rounds_5_7/fs/r7_fix/logs/`
  (`save19.log`: "VERIFY: 2 versions, 0 with problems").
- Related files: `case/01-prototype.md` (the local path), `reference/16-review-web-app.md` (the site and its asks).
