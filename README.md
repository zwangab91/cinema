# cinema

AI Film Studio — a film is a Python file; the studio turns it into picture and sound.

## The film: 《梦游天姥吟留别》

**Dream Journey to Mount Tianmu — A Song of Farewell**, after Li Bai's poem of c. 745.
About eleven and a half minutes, 62 shots, 1920×1080 at 24 fps, Mandarin recitation with Chinese and English subtitles.

Every line of the poem is recited once, in order, over the shot that pictures it. A short prologue
(Li Bai walks out of the court at Chang'an, 744) and three spoken lines outside the poem set the scene:
he tells the dream to friends at a farewell banquet.

| | |
|---|---|
| `films/tianmu/film.py` | the single source: poem, translation, shot list, sound design, music cues |
| `films/tianmu/screenplay.md` | the same on paper, shot by shot |
| `films/tianmu/shots.json` | every shot with a ready-to-use prompt for a video model |
| `films/tianmu/subtitles.srt` | bilingual subtitles timed to the cut |

Picture, recitation and score are AI-generated; the end credits say so.

## How it is made

```
film.py ──► stills      photoreal key frames              FLUX.2 klein 4B
        ├─► depth       depth + sky/water masks           Depth Anything V2, CLIPSeg
        ├─► motion      camera moves, parallax, weather   numpy / OpenCV (2.5D)
        ├─► voice       recitation, several takes         Qwen3-TTS
        ├─► voicecheck  hear each take, keep the best     Whisper + pinyin comparison
        ├─► timeline    shot lengths follow the voice
        ├─► score       ten cues, lengths from timeline   ACE-Step 1.5
        ├─► foley       ambience and spot effects         synthesised, no samples
        ├─► mix         voice, score, ambience, effects   -16 LUFS
        └─► edit        dissolves, grain, titles, export  ffmpeg / x264
```

Everything runs on a CPU (4 cores, 16 GB is enough; AVX-512/AMX helps a lot). No GPU and no paid service is needed.

The motion is 2.5D: each shot is one generated photograph, re-projected through its depth map for a
moving camera, with fog, rain, snow, light rays, water shimmer and so on composited in depth. People
in the frame do not act. To get full motion, replace any `work/tianmu/clips/<shot>.mp4` with a clip from
a video model (the prompts are in `shots.json`, the key frames make good first frames) and run the
edit again — nothing else changes.

## Rebuild

```bash
pip install torch torchaudio diffusers transformers accelerate safetensors soundfile scipy opencv-python-headless pillow pypinyin fonttools
python -m venv --system-site-packages venv_tts && venv_tts/bin/pip install qwen-tts   # pins an older transformers

export CINEMA_MODELS=/path/to/models CINEMA_WORK=/path/to/work
python -m studio.fetch                              # models and fonts, about 45 GB

python -m studio.stills encode films/tianmu         # prompts -> embeddings
python -m studio.stills render films/tianmu         # 62 key frames, ~3 min each on 4 cores
python -m studio.depth films/tianmu
venv_tts/bin/python -m studio.voice films/tianmu --takes 2
python -m studio.voicecheck films/tianmu
python -m studio.timeline films/tianmu
python -m studio.score gen films/tianmu && python -m studio.score pick films/tianmu
python -m studio.motion films/tianmu
python -m studio.mix films/tianmu
python -m studio.edit films/tianmu                  # -> $CINEMA_WORK/tianmu/out/tianmu.mp4
python -m studio.cli export films/tianmu            # screenplay.md, shots.json, subtitles.srt
```

Each step skips what already exists; `--only <ids>` and `--force` redo single shots, lines or cues.

## Models and licences

| Use | Model | Licence |
|---|---|---|
| Key frames | black-forest-labs/FLUX.2-klein-4B | Apache-2.0 |
| Depth | depth-anything/Depth-Anything-V2-Small-hf | Apache-2.0 |
| Masks | CIDAS/clipseg-rd64-refined | Apache-2.0 |
| Recitation | Qwen/Qwen3-TTS-12Hz-1.7B (CustomVoice, VoiceDesign) | Apache-2.0 |
| Checking the recitation | openai/whisper-large-v3-turbo | MIT |
| Score | ACE-Step 1.5 XL turbo | MIT |
| Choosing between music takes | laion/clap-htsat-unfused | Apache-2.0 |
| Type | Noto Serif SC, Ma Shan Zheng, EB Garamond, Cormorant Garamond | SIL OFL 1.1 |

The poem is in the public domain. The English translation in `film.py` was written for this film.
