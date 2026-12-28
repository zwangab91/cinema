# cinema

Cinema turns a film script into picture and sound. It can also recut existing footage on a measured timeline.

## Choose a starting point

| Task | Start here |
|---|---|
| Make the example from scratch | [Tianmu script](films/tianmu/film.py) and [CPU build](#cpu-build) |
| Plan a shoot or review a retake | [Film studio skill](.claude/skills/film-studio/SKILL.md) and [checks](.claude/skills/film-studio/checks.md) |
| Revise an existing cut | [V29 editing lessons from R12–R27](.claude/skills/film-studio/case/21-recut.md) and [cloud editing](docs/CLOUD_EDIT.md) |
| Find a cut or trace a prompt | [Version history and generation records](docs/STORAGE.md#trace-a-shot-to-a-request) |

## The example in Git · 《梦游天姥吟留别》

**Dream Journey to Mount Tianmu — A Song of Farewell**, after Li Bai's poem of c. 745.
The checked-in example runs about eleven and a half minutes, with 62 shots, 1920×1080 at 24 fps,
Mandarin recitation and Chinese and English subtitles.

Every line of the poem is recited once, in order, over the shot that pictures it. A short prologue
(Li Bai walks out of the court at Chang'an, 744) and three spoken lines outside the poem set the scene:
he tells the dream to friends at a farewell banquet.

| | |
|---|---|
| `films/tianmu/film.py` | example script, poem, translation, shot list, sound design and music cues |
| `films/tianmu/screenplay.md` | the same on paper, shot by shot |
| `films/tianmu/shots.json` | planned shots and prompts exported from the example |
| `films/tianmu/subtitles.srt` | bilingual subtitles timed to that example |

Picture, recitation and score are AI-generated; the end credits say so.

## Working on a later cut

For a private edit such as V29, Git tracks the reusable tools. The private project and its companion
review archive hold the actual edit, takes, request records and evidence. Several rounds can use the
same Git commit. A branch checkout alone cannot reproduce a specific delivery.

1. In the [Studio library](docs/SITE.md#finding-an-earlier-cut-or-its-prompt), choose **History** on
   the project card and locate the round by its label. The review folder has its own history and
   may show zero shots. Open the project version for playback.
2. For recovery, match both version numbers and the tool commit to the private receipt. Follow
   [the cloud edit guide](docs/CLOUD_EDIT.md) to retrieve a delivery, selected inputs or the full workspace.
3. Use the saved timeline to locate each use of a source clip. One take can span several cuts and one
   spoken phrase can span several shots. The measured export follows those timings.

## How the CPU example works

```
film.py ──► stills      photoreal key frames, and edits   FLUX.2 klein 4B
        │               of them (pose, light, a door)
        ├─► depth       depth + sky/water/falls masks     Depth Anything V2, CLIPSeg
        ├─► flow        motion between two key frames     RAFT
        ├─► voice       recitation, several takes         Qwen3-TTS
        ├─► voicecheck  hear each take, keep the best     Whisper + pinyin comparison
        ├─► timeline    shot lengths follow the voice
        ├─► face        the lead's face in close-up:      LivePortrait
        │               blinks, speech, a turn of the head
        ├─► motion      camera moves, parallax, weather,  numpy / OpenCV (2.5D)
        │               morphs between two key frames
        ├─► score       eleven cues, takes ranked by ear  ACE-Step 1.5, CLAP
        ├─► foley       ambience and spot effects         CC0 field recordings + synthesis
        ├─► mix         voice, score, ambience, effects   -16 LUFS
        └─► edit        dissolves, grain, titles, export  ffmpeg / x264
```

The CPU example can run on four cores and 16 GB of memory. AVX-512 or AMX helps. Hosted model
routes have separate requirements and may incur charges.

The motion is 2.5D: each shot is one generated photograph, re-projected through its depth map for a
moving camera, with fog, rain, snow, light rays, water shimmer, flowing waterfalls and bird flocks composited in depth.

Where something has to happen in a shot, the frame is made a second time as an *edit* of the first —
the same picture with one thing changed — and the renderer morphs from one to the other along the
optical flow between them, so the in-between frames are a movement and not a double exposure. That is how
Li Bai falls asleep, wakes and sighs, how the rooster crows, the bears roar, the deer
lifts its head, the stone doors part and the daylight drains into dusk (`pose2` and `pre2` in `film.py`).
A move too large to morph — the tiger's paw over the zither strings — is made quickly and repeated on each note;
laughter rocks back and forth between two poses. The sun rises as a disc lifted off its frame and raised from
behind the horizon while the pre-dawn sky turns into the lit one (`sun`). A figure that walks away — out through the palace gate,
up the stairway, down the throne hall, off along the ridge — is cut out of its frame and shrunk toward the
vanishing point at a walking pace, over a second frame that has it far off or shows the place empty (`recede`). The storm frames are re-made without their lightning,
and the picture with the bolt is shown only for the instant of each strike, a moment before its thunder
(`strike`). Frames that were right except for one anachronism are corrected the same way (`RETOUCH`).

In five shots Li Bai acts (`face` in `film.py`, `studio/face.py`): his four close-ups and the walk across the
bridge of light. A portrait-animation model moves the face of the key frame itself: he blinks, his head is
never quite still, his lips follow the loudness of his spoken line syllable by syllable, and he reaches his
second pose — the look up at his friends, the glance up and aside on the bridge, the head thrown back in
laughter — by turning his own head, so the face stays the same man's from the first frame to the last. A change
too faint for the model to read in the second frame, the half-smile in the throne hall, is given with the
model's own smile control (`smile=`). The model sees the face as a 512 × 512 picture and returns it a little
smoother than the key frame; what it loses is put back in the key frame's own pixels, carried along the
model's own motion field, so a face that does not move is the key frame to the pixel, and where it moves its
pores, hairs and grain move with it. Only where a frame shows what the key frame does not have — the inside
of an opening mouth, a lowered eyelid — does the model's picture stand alone.

To use a video model for continuous movement, select a clip route and inspect its planned inputs.
The exported shot description can differ from the request sent for a take. Check the generation
records and review the returned clip at the intended speed.

## Other models

The example defaults to local models. The `PRODUCTION` dictionary in `film.py` selects routes for
key frames, clips, voices and score. To try a different clip route in a copy of the example,
add this after the existing dictionary. The three speaking shots retain their local route.

```python
PRODUCTION["clip_model"] = "fal:seedance-2.5"
PRODUCTION.setdefault("overrides", {}).update(
    {key: "local:studio-2.5d" for key in ("video:P07", "video:P08", "video:F05")}
)
```

```bash
python -m studio.produce routes                    # the routes: Gemini, fal and Runway models beside the local ones
python -m studio.produce plan films/tianmu         # what the film asks of which route, and what that would cost
python -m studio.produce status films/tianmu       # where every request stands
```

`plan` needs no key or network access. Once spending is authorized and the work folder's budget
is set, `python -m studio.produce run films/tianmu --only video:A05` can start or check a request.
See [models and routes](docs/MODELS.md) for the approval checks, request records and retry rules.

## The API path

In December 2026 the whole film was made again this way: key frames by GPT Image 2.6, clips by Gemini Omni 1.2
Flash and Seedance 2.5, the voice by Gemini 3.8 Flash TTS and the score by Lyria 3 Pro and Lyria 3.5, each asked
for through `studio.produce`. The retake of 16 December, reviewed with the owner and fixed over seven rounds, is 443
requests in its journal, about $375 by the studio's estimates.

A film made this way goes through more than the CPU steps above: the shot lengths fixed from the voice before any
clip is asked for, the providers' dropped frames put back (`python -m studio.mend`), each clip checked
(`python -m studio.qc`), and the review's changes kept as data beside the film (`films/<slug>/fixes.json`,
`python -m studio.fixes`). Every round is saved to the bucket with its notes (`CLAUDE.md`, `docs/STORAGE.md`).

The [quick start](.claude/skills/film-studio/reference/00-quickstart.md) covers a new production.
Use the current brief to determine permitted routes and spending for each project.

## CPU build

Run this example in a separate work directory. The final export writes the example's text files in place.

```bash
pip install torch torchaudio torchvision diffusers transformers accelerate safetensors soundfile scipy opencv-python-headless pillow pypinyin fonttools onnxruntime
python -m venv --system-site-packages venv_tts && venv_tts/bin/pip install qwen-tts   # pins an older transformers

export CINEMA_MODELS=/path/to/models CINEMA_WORK=/path/to/work
python -m studio.fetch                              # models, fonts and field recordings, about 45 GB

python -m studio.stills encode films/tianmu         # prompts -> embeddings
python -m studio.stills render films/tianmu         # 80-odd key frames, 2.5-4.5 min each on 4 cores
python -m studio.stills accept films/tianmu --only P04 A01 A03   # take over the corrected frames
python -m studio.depth films/tianmu                  # also for the second frames (run it again after `stills render`)
python -m studio.flow films/tianmu                  # motion between the two key frames of a shot
venv_tts/bin/python -m studio.voice films/tianmu --takes 2
python -m studio.voicecheck films/tianmu
python -m studio.timeline films/tianmu
python -m studio.score gen films/tianmu && python -m studio.score pick films/tianmu
python -m studio.face films/tianmu                  # the acted close-ups, about 2 s a frame (--preview: a strip to look at first)
python -m studio.motion films/tianmu
python -m studio.mix films/tianmu
python -m studio.edit films/tianmu                  # -> $CINEMA_WORK/tianmu/out/tianmu.mp4 (in 30 s parts; only changed ones are redone)
python -m studio.edit films/tianmu --deliver 500    # optional: a two-pass copy that fits under 500 MiB
python -m studio.cli export films/tianmu            # screenplay.md, shots.json, subtitles.srt
```

Each step skips what already exists; `--only <ids>` and `--force` redo single shots, lines or cues.

## Storage

The [store](docs/STORAGE.md) keeps snapshots in private Google Cloud Storage. For an editing round,
save both the project and the review evidence with `studio.rounds save` and `--keep-renders`.
Check the two download results before reporting success. The commands below inspect the example
and run offline tests.

```bash
python -m studio.store plan films/tianmu            # what a save would hold, and what it leaves out (no access needed)
python -m unittest discover -s tests                # offline suite
```

## Studio site

A web app laid out as the film is made, in six steps (01 Story, 02 Cast & Look, 03 Key frames, 04 Clips, 05 Sound,
06 Watch), each saying what it is made from and what it feeds; a Files page says what each file is for. It shows any
saved version scene by scene and frame by frame, keeps notes on single frames, and keeps them as versions in Google
Cloud: edits kept as you go, Sync, Continue from, Restore, Promote, Lock, and the Library of saved productions. It is
Paperwing Studio's site and checkpoint model on this repository's store; `docs/SITE.md` says how it works, how to run it here, and how to put
it on Vercel.

```bash
bash scripts/build_site.sh && python -m studio.webapp --demo --edit   # http://127.0.0.1:8766/studio/
python -m studio.webapp notes films/tianmu                           # the notes saved with the latest version
```

## Models and licences

| Use | Model | Licence |
|---|---|---|
| Key frames | black-forest-labs/FLUX.2-klein-4B | Apache-2.0 |
| Depth | depth-anything/Depth-Anything-V2-Small-hf | Apache-2.0 |
| Masks | CIDAS/clipseg-rd64-refined | Apache-2.0 |
| Motion between key frames | RAFT (large), torchvision weights | BSD-3-Clause |
| Acted faces | KwaiVGI/LivePortrait (weights only; the networks are written out in `studio/lpnets.py`, the smile table in `studio/face.py`) | MIT |
| Recitation | Qwen/Qwen3-TTS-12Hz-1.7B (CustomVoice, VoiceDesign) | Apache-2.0 |
| Checking the recitation | openai/whisper-large-v3-turbo | MIT |
| Score | ACE-Step 1.5 XL turbo | MIT |
| Choosing between music takes | laion/larger_clap_music_and_speech | Apache-2.0 |
| Type | Noto Serif SC, Ma Shan Zheng, EB Garamond, Cormorant Garamond | SIL OFL 1.1 |

LivePortrait's own program finds the face with InsightFace, whose models are licensed for non-commercial
research only. The studio does not use it: the film script gives the rough place of the face, and
LivePortrait's own landmark network (part of the MIT release) does the rest. No code is downloaded with the
weights; `studio/lpnets.py` carries the networks, with LivePortrait's licence notice.

The poem is in the public domain. The English translation in `film.py` was written for this film.

## Sound sources

Wind, water, rain, thunder, birdsong, crickets, the gong, bells, drum and animal calls are real recordings,
all released by their authors under CC0 1.0 on Freesound and redistributed with per-clip licence metadata in the
[FSD50K](https://zenodo.org/record/4060432) dataset; `studio/samples.py` says where each one is cut and how it is used.
Room tones, the celestial pad, the stone doors and a few other effects are synthesised in `studio/foley.py`,
which also stands in for any recording that has not been downloaded.

| Sound | Recording | Uploader | Source | Licence |
|---|---|---|---|---|
| `wind_breeze` | Wind_Arctic_Storm_Breeze-001.wav | erothebest | https://freesound.org/s/407013/ | CC0 1.0 |
| `wind_howl` | Wind_Arctic_Storm_Breeze-004.wav | erothebest | https://freesound.org/s/407010/ | CC0 1.0 |
| `wind_low` | Wind_Heulen_Wind howling_2.mp3 | Jeffreys2 | https://freesound.org/s/327771/ | CC0 1.0 |
| `leaves` | Rustling leaves | Kinoton | https://freesound.org/s/347557/ | CC0 1.0 |
| `sea` | Ocean Crete .wav | johnderekbishop | https://freesound.org/s/404684/ | CC0 1.0 |
| `sea_night` | The Black Sea - waves' rustle | tomattka | https://freesound.org/s/400660/ | CC0 1.0 |
| `lake` | Gentle Waves - Quiet Beach 2 | amholma | https://freesound.org/s/376796/ | CC0 1.0 |
| `creek` | Water_creek_fast_SilverFalls_May2016.aiff | marcuspun | https://freesound.org/s/361309/ | CC0 1.0 |
| `river` | River_02.wav | MarcMatthewsMusic | https://freesound.org/s/420557/ | CC0 1.0 |
| `rapids` | Water Flowing Through Distant Rapids 1 | Yoyodaman234 | https://freesound.org/s/349071/ | CC0 1.0 |
| `waterfall` | Huge Waterfall | deleted_user_7146007 | https://freesound.org/s/383732/ | CC0 1.0 |
| `rain_trees` | Rain in Discovery Park Seattle WA USA Nov 2015.ogg | davenatale | https://freesound.org/s/328995/ | CC0 1.0 |
| `rain` | rain01.wav | BlindRainGames | https://freesound.org/s/395937/ | CC0 1.0 |
| `crickets` | Crickets.wav | michaeljblake | https://freesound.org/s/220281/ | CC0 1.0 |
| `cricket_solo` | Cricket 2.wav | nigelcoop | https://freesound.org/s/317445/ | CC0 1.0 |
| `birds` | birds 01.wav | Anthousai | https://freesound.org/s/398736/ | CC0 1.0 |
| `chorus` | Evening Chorus.m4a | zoefitzgerald | https://freesound.org/s/431895/ | CC0 1.0 |
| `birds_far` | Birds_Outside_2_SR.wav | Cribbler | https://freesound.org/s/427435/ | CC0 1.0 |
| `rooster` | 161229-Four-Rooster-Calls-Bali.mp3 | Oxlaey | https://freesound.org/s/371881/ | CC0 1.0 |
| `gong_wuhan` | Chinese Gong, finish Session 2014-06-10-29,143 | the_very_Real_Horst | https://freesound.org/s/240382/ | CC0 1.0 |
| `bell_funeral` | funeral bell-cloche funèbre.wav | aoristos | https://freesound.org/s/329324/ | CC0 1.0 |
| `chime` | Single chime | LloydEvans09 | https://freesound.org/s/185822/ | CC0 1.0 |
| `saucers` | Two Saucers 170504_1507.wav | megashroom | https://freesound.org/s/391496/ | CC0 1.0 |
| `steps_stone` | Walking down the mountain river (steps stones) | DallasBass | https://freesound.org/s/258004/ | CC0 1.0 |
| `door_heavy` | Heavy_wooden_door_close_mansion.wav | elliottmoo | https://freesound.org/s/367221/ | CC0 1.0 |
| `lion` | lion_growls.wav | stratcat322 | https://freesound.org/s/270383/ | CC0 1.0 |
| `dragon` | dragonroar.wav | juryduty | https://freesound.org/s/185069/ | CC0 1.0 |
| `timpani` | timp64_D#_p5.flac | spt3125 | https://freesound.org/s/24825/ | CC0 1.0 |
| `thunder_hit` | Lightning_direct_hit-Rowy101.wav | Rowy101 | https://freesound.org/s/186907/ | CC0 1.0 |
| `thunder_peal` | peal of thunder close | bastipictures | https://freesound.org/s/243778/ | CC0 1.0 |
| `thunder_clap` | Thunder clap # 3.wav | the_yura | https://freesound.org/s/240228/ | CC0 1.0 |
| `thunder_far` | 2 distant thunder claps.wav | mattoad | https://freesound.org/s/434352/ | CC0 1.0 |
| `cranes` | Cranes 2.wav | straget | https://freesound.org/s/424137/ | CC0 1.0 |
| `glass` | Glass_Smash.wav | Brokenphono | https://freesound.org/s/343756/ | CC0 1.0 |
| `collapse` | Tectonic Plates Collide | benjaminharveydesign | https://freesound.org/s/366090/ | CC0 1.0 |
