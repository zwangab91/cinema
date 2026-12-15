"""A small made-up film saved into a store, for the site's tests and for trying the site with no bucket:

    python -m studio.webapp --demo --edit      (an in-memory bucket: tests/gcs_fake.py)

films/demo has two versions (the second retakes A02's key frame), and experiments/demo_alt one, started from
films/demo version 1. Key frames are plain coloured pictures; with ffmpeg on the PATH the shots also get clips and the
film a render, so the Screening Room has something to step through frame by frame.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave
import zlib

from .. import store as S

FPS = 24
SIZE = (320, 180)
SHOTS = [  # id, act, seconds, colour, line (zh, en)
    ("A01", "act1", 3.0, (40, 70, 110), ("海客谈瀛洲，", "Seafarers speak of Yingzhou,")),
    ("A02", "act1", 2.5, (150, 90, 40), ("烟涛微茫信难求；", "lost in mist and waves.")),
    ("B01", "act2", 3.5, (30, 110, 70), ("越人语天姥，", "But men of Yue tell of Tianmu.")),
    ("B02", "act2", 2.0, (120, 40, 60), ("云霞明灭或可睹。", "glimpsed through clouds.")),
]
FILM_PY = '''TITLE_ZH, TITLE_EN = "试片", "Test Reel"
ACTS = [("act1", "一 · 海客", "I — The Seafarers"), ("act2", "二 · 天姥", "II — Tianmu")]
'''


def png(w: int, h: int, rgb, stripe=None) -> bytes:
    """A plain picture (with a lighter band across it, so a retake looks different)."""
    rows = []
    for y in range(h):
        c = rgb if not stripe or not (stripe[0] <= y < stripe[1]) else tuple(min(255, v + 80) for v in rgb)
        rows.append(b"\0" + bytes(c) * w)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def tone(path: str, seconds: float, hz: float):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        n = int(seconds * 16000)
        w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * hz * i / 16000)
                                                         * min(1, i / 800, (n - i) / 800))) for i in range(n)))


def _ffmpeg(*args) -> bool:
    exe = shutil.which("ffmpeg")
    if not exe:
        return False
    return subprocess.run([exe, "-v", "error", "-y", *args], capture_output=True).returncode == 0


def clip(path: str, still: str, seconds: float, label: str) -> bool:
    """A clip that pans across the key frame, with its frame number drawn on it (to check frame stepping)."""
    draw = ("drawtext=text='%{n}':x=10:y=10:fontsize=20:fontcolor=white" if _has_drawtext() else "null")
    return _ffmpeg("-loop", "1", "-i", still, "-t", f"{seconds}", "-r", str(FPS),
                   "-vf", f"scale={SIZE[0] * 2}:{SIZE[1] * 2},crop={SIZE[0]}:{SIZE[1]}:x='t/{seconds}*{SIZE[0]}':y=0,"
                          f"{draw}", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", path)


_DRAWTEXT: bool | None = None


def _has_drawtext() -> bool:
    global _DRAWTEXT
    if _DRAWTEXT is None:
        exe = shutil.which("ffmpeg")
        out = subprocess.run([exe, "-hide_banner", "-filters"], capture_output=True, text=True).stdout if exe else ""
        _DRAWTEXT = " drawtext " in out
    return _DRAWTEXT


def _work(root: str, retake: bool) -> tuple[S.Plan, dict]:
    plan = S.Plan("work")
    t, cut, vo = 0.0, [], []
    for i, (sid, act, dur, rgb, line) in enumerate(SHOTS):
        still = os.path.join(root, f"stills/{sid}.png")
        os.makedirs(os.path.dirname(still), exist_ok=True)
        with open(still, "wb") as f:
            f.write(png(*SIZE, rgb, stripe=(60, 120) if retake and sid == "A02" else None))
        plan.files[f"media/stills/{sid}.png"] = still
        mp4 = os.path.join(root, f"clips/{sid}.mp4")
        os.makedirs(os.path.dirname(mp4), exist_ok=True)
        if clip(mp4, still, dur, sid):
            plan.files[f"media/clips/{sid}.mp4"] = mp4
        part = os.path.join(root, f"voice/parts/v{i + 1}.wav")
        os.makedirs(os.path.dirname(part), exist_ok=True)
        tone(part, min(dur - 0.5, 1.5), 220 + 40 * i)
        plan.files[f"media/voice/parts/v{i + 1}.wav"] = part
        cut.append({"id": sid, "act": act, "start": round(t, 3), "dur": dur, "trans": "cut"})
        vo.append({"id": f"v{i + 1}", "file": f"voice/parts/v{i + 1}.wav", "t": round(t + 0.25, 3),
                   "dur": min(dur - 0.5, 1.5), "shot": sid})
        t += dur
    timeline = {"fps": FPS, "size": list(SIZE), "duration": t, "shots": cut, "vo": vo,
                "music": [{"id": "M1", "t0": 0, "t1": t}], "titles": []}
    shots = {"title": "试片", "title_en": "Test Reel", "fps": FPS, "size": list(SIZE), "seconds": t, "shots": [
        {"id": sid, "act": act, "seconds": dur, "line_zh": line[0], "line_en": line[1], "caption": f"shot {sid}",
         "still_prompt": f"A painted scene for {line[1]}", "video_prompt": "The camera pans slowly to the right.",
         "camera": "slow pan"} for sid, act, dur, rgb, line in SHOTS]}
    prompts = {sid: {"file": f"stills/{sid}.png", "route": "demo-image", "cost_usd": 0.04,
                     "prompt": f"A painted scene for {line[1]}" + (" (retake: brighter band)" if retake and
                                                                     sid == "A02" else "")}
               for sid, act, dur, rgb, line in SHOTS}
    clips = [{"shot": sid, "route": "demo-video", "prompt": "The camera pans slowly to the right.",
              "seconds_asked": dur, "cost_usd": 0.1, "start_frame": {"id": sid}} for sid, act, dur, rgb, line in SHOTS]
    plan.records.update({"film/film.py": FILM_PY, "film/shots.json": json.dumps(shots, ensure_ascii=False, indent=1),
                         "timeline.json": json.dumps(timeline, indent=1),
                         "notes/prompts.json": json.dumps(prompts, ensure_ascii=False, indent=1),
                         "notes/clip_prompts.json": json.dumps(clips, indent=1),
                         "notes/CHANGES.md": "# Changes\n\n" + ("A02 retaken: the band was missing.\n" if retake
                                                               else "First cut.\n")})
    film = os.path.join(root, "out/demo.mp4")
    listed = [plan.files[f"media/clips/{s[0]}.mp4"] for s in SHOTS if f"media/clips/{s[0]}.mp4" in plan.files]
    if len(listed) == len(SHOTS):
        os.makedirs(os.path.dirname(film), exist_ok=True)
        lst = os.path.join(root, "clips.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in listed)
        if _ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", film):
            plan.renders["out/demo.mp4"] = film
    return plan, timeline


def seed(st: S.Store) -> dict:
    """films/demo versions 1 and 2, experiments/demo_alt version 1 (from films/demo version 1). -> what was saved."""
    with tempfile.TemporaryDirectory() as tmp:
        p1, _ = _work(os.path.join(tmp, "v1"), retake=False)
        v1 = st.save("films", "demo", p1, by="demo", what="first cut")
        p2, _ = _work(os.path.join(tmp, "v2"), retake=True)
        v2 = st.save("films", "demo", p2, by="demo", what="A02 retaken", note="the band was missing")
        start = st.record("films", "demo", 1)
        e1 = st.save("experiments", "demo_alt", p1, by="demo", what="the first cut, for another score", start=start)
    return {"films/demo": [v1, v2], "experiments/demo_alt": [e1]}


def fake_store(log=lambda m: None):
    """An in-memory bucket (tests/gcs_fake.py) with the demo film saved in it. -> (store, fake)."""
    import sys
    tests = str(S.ROOT / "tests")
    if tests not in sys.path:
        sys.path.insert(0, tests)
    from gcs_fake import Fake  # noqa: E402
    from ..gcs import Bucket
    fake = Fake().start()
    st = S.Store(Bucket(fake.bucket, token=fake.token, base=fake.base, backoff=0), log=log)
    seed(st)
    return st, fake


__all__ = ["fake_store", "png", "seed"]
