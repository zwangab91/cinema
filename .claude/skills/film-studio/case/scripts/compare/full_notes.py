"""Notes for a bucket version of a full film: what it is, why, the exact prompt of every clip, the speaking shots.

    python3 full_notes.py <gpt26|nb3> <qwen|gemini> <N> <notes dir>

Writes CHANGES.md, clip_prompts.json, speaking_shots.json and the clip contact sheets into <notes dir>.
"""
import json
import pathlib
import re
import shutil
import sys

S = pathlib.Path("/tmp/claude-0/s/793216429093/scratchpad")
C = S / "compare"
M, V, N, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), pathlib.Path(sys.argv[4])
MODEL = {"gpt26": ("GPT Image 2.6", "tianmu_full_gpt-image-2.6", "fal:gpt-image-2.6", 12),
         "nb3": ("Nano Banana 3", "tianmu_full_nano-banana-3", "gemini:gemini-nano-banana-3", 3)}[M]
VOICE = {"qwen": "Qwen3-TTS (the delivered film's narration)", "gemini": "Gemini 3.8 Flash TTS"}[V]
SCORES = [("acestep", "ACE-Step 1.5 XL Turbo (the delivered film's score)"), ("lyria3pro", "Lyria 3 Pro"),
          ("lyria35", "Lyria 3.5")]
W = C / "full" / M / "tianmu"
OUT.mkdir(parents=True, exist_ok=True)
J = W / "journal"
att = json.loads((J / "attempts.json").read_text())
acc = json.loads((J / "accepted.json").read_text())
spend = {r["attempt_id"]: r for r in json.loads((J / "spend.json").read_text()) if r.get("state") == "accepted"}
tl = json.loads((W / "timeline.json").read_text())
order = [s["id"] for s in tl["shots"]]
import datetime
utc = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%H:%M:%S")

clips, total = [], 0.0
for sid in order:
    a = acc.get(f"video:{sid}")
    if not a or a.get("requested_route") != "gemini:gemini-omni-1.2-flash":
        continue
    r = att[a["attempt_id"]]
    q = r["request"]
    img = r["inputs"][q["references"][0]]
    cost = spend.get(a["attempt_id"], {}).get("amount", 0.0)
    total += cost
    clips.append(dict(shot=sid, route=q["route"], prompt=q["prompt"], seconds_asked=q["ask"]["seconds"],
                      seconds_needed=q["ask"]["needed"], settings=q["settings"],
                      start_frame=dict(id=img["id"], path=img["path"], sha256=img["sha256"],
                                       made_by=img.get("requested_route")),
                      asked_at_utc=utc(r["created_at"]), job=a.get("source_job_id"), cost_usd=round(cost, 4),
                      returned=a["original"]["path"], in_film=a["path"], attempt_id=a["attempt_id"]))
omni = [r for r in att.values() if r["request"]["route"] == "gemini:gemini-omni-1.2-flash"]
states = {}
for r in omni:
    states[r["state"]] = states.get(r["state"], 0) + 1
tries = "All succeeded at the first request; none was taken again." if len(omni) == len(clips) and states == {"succeeded": len(clips)} \
    else f"Omni requests in the journal: {len(omni)} ({states}) for {len(clips)} clips in use."
(OUT / "clip_prompts.json").write_text(json.dumps(clips, ensure_ascii=False, indent=1))

film = (C / "films_full" / M / "tianmu" / "film.py").read_text()
face_lines = {s: re.search(rf'S\("{s}".*?face=(dict\([^)]*\))', film, re.S).group(1) for s in ("P08", "F05")}
found = {s: json.loads((W / f"face_{V}" / f"{s}.json").read_text()) for s in ("P08", "F05")}
speak = dict(voice=V, settings_in_film_py=face_lines, found=found,
             clips={s: f"clips/{s}.mp4" for s in ("P07", "P08", "F05")})
(OUT / "speaking_shots.json").write_text(json.dumps(speak, ensure_ascii=False, indent=1))
credits = {}
for sc, _ in SCORES:
    t = C / "full" / "_credits" / M / f"{V}_{sc}" / "tianmu" / "timeline.json"
    if t.exists():
        credits[sc] = [x for x in json.loads(t.read_text())["titles"] if x["kind"] == "credits"][0]["args"][0]
(OUT / "credits.json").write_text(json.dumps(dict(
    note="The end credits of this version's three films, row by row (Chinese, English, text). timeline.json keeps the "
         "studio's own credits; the films carry these (credits_splice.py).", films=credits), ensure_ascii=False, indent=1))
for p in sorted((C / "full" / "_check").glob(f"{M}_clips_*.jpg")):
    shutil.copy2(p, OUT / p.name)

name, eid, image_route, last_frames = MODEL
prev = (f"version {N - 1} (the final key frames)" if V == "qwen"
        else f"version {N - 1} (the same film with the Qwen3-TTS voice)")
vc = ""
if V == "gemini":
    log = (C / "fullsound" / "voicecheck2.log").read_text()
    vc = log[log.find("45 parts"):].strip() if "45 parts" in log else "(voice check log not found)"
renders = [f"out/Tianmu_{name.replace(' ', '-')}_Omni-1.2-Flash_{'Qwen3-TTS' if V == 'qwen' else 'Gemini-3.8-Flash-TTS'}_"
           f"{x}.mp4" for x in ("ACE-Step-1.5-XL-Turbo", "Lyria-3-Pro", "Lyria-3.5")]

AUDIO = ("AAC 192 kb/s (at 256 kb/s the files came to 404.6 MiB, over the app's 400 MiB upload limit; the picture "
         "was kept as it was)" if M == "nb3" else "AAC 256 kb/s")
md = f"""# {name} full film, version {N}: the whole film animated by Gemini Omni 1.2 Flash, {VOICE.split(' (')[0]} voice

Film: 梦游天姥吟留别 (Tianmu), the full film made with {name} key frames (work folder `compare/full/{M}`).
Made 14 Dec 2026. Previous: {prev}.

## What the owner asked

2026-12-14 06:26 UTC, the set-up for the full film:

> For voice model, I'd like to use Qwen3-TTS (current), Gemini 3.8 Flash TTS / For score, I'd like to use ACE-Step 1.5 XL
> Turbo (current), Lyria 3 Pro, Lyria 3.5 / For animation, I'd like to use Gemini Omni 1.2 Flash / ... So for the videos,
> we'll have 3 (scene key frames / images) x 1 (animation model) = 3 combinations / For soundtrack, we'll have 2
> (Qwen3-TTS, Gemini 3.8 Flash TTS) x 3 (score models) = 6 combinations

2026-12-14 09:05 UTC:

> Alright I think we're ready to start taking the full film for GPT and NB 3 versions. ...

## What this version is

- **Key frames**: version {last_frames}'s, unchanged ({image_route}).
- **Animation**: {len(clips)} of the 62 shots by Gemini Omni 1.2 Flash: one request a shot, the shot's key frame as the
  starting picture, and a prompt the studio's route builds from the film: the film's style line, the shot's
  description, its motion line, its camera move and its sound line. 720p, 24 fps, the length asked between 7 and 15 s
  (each shot's length in the cut plus its handles, rounded up); the studio scales each clip to 1920x1080 for the cut.
  Every prompt, word for word, with its start frame, length, cost and job: notes/clip_prompts.json.
- **The three speaking shots (P07, P08, F05)** were made here, not by Omni: someone on screen speaks a recorded line in
  them, and Omni cannot be given a recorded line to speak, so the studio refuses that route for them. They are the
  studio's own 2.5D animation of the key frame (depth, parallax, the film's camera move), with the face acted to
  **this version's voice** by the portrait-animation step (LivePortrait). The face's place in each model's frame is
  set in film.py (`face=dict(at=...)`); in F05 the head throw is held back (`to`) because at full throw the hair bun
  smeared: notes/speaking_shots.json.
- **Voice**: {VOICE}. The picture of the Qwen and Gemini versions differs only in P08 and F05 (the lips).
- **Score**: three mixes of this picture, one per score: {', '.join(x for _, x in SCORES)}; each through the film's own
  mixer (voice, score, ambience and effects, -16 LUFS).
- **End credits** name each film's own models: Picture (the key-frame model, Gemini Omni 1.2 Flash), Reference &
  lip sync (FLUX.2 klein made the Li Bai reference portrait 8 frames were drawn from; Depth Anything V2 and
  LivePortrait made the speaking shots), Recitation and Score. The credits page lies wholly in the 30 s part
  660-690 s, so that part was conformed again for each film and put in place by stream copy (credits_splice.py).
- **Subtitles** stay up until 1.1 s after the longer of the two readings of each line (Qwen or Gemini), so that both
  voices' films share one timeline and differ in picture only where the lips do.

## Requests made for this film: {len(clips)} clips, ${total:.2f}

{tries} Every clip was checked on contact sheets (first, middle and
last frame of each clip: notes/{M}_clips_1.jpg to _5.jpg): no clip was rejected.

{"## The Gemini voice's check" + chr(10) + chr(10) + "Whisper's reading of every part against the poem (what it heard differently):" + chr(10) + chr(10) + "```" + chr(10) + vc + chr(10) + "```" + chr(10) if V == "gemini" else ""}
## Renders kept with this version

{chr(10).join('- ' + r for r in renders)}

1080p, 24 fps, x264 CRF 23 straight from the clips (one encode), {AUDIO}; one per score, the same picture.
"""
(OUT / "CHANGES.md").write_text(md)
print(f"{OUT}: {len(clips)} clips, ${total:.2f}; {len(list(OUT.iterdir()))} files")
