"""Model routes, offline (studio/routes.py, plan.py, journal.py, providers.py, produce.py; docs/MODELS.md).

    python -m unittest discover -s tests

No request leaves the machine: Gemini and fal are stood in for by FakeHttp, which answers from a script and
remembers what it was asked. The media are real - pictures from PIL, clips and sound from ffmpeg - and every
conversion the studio makes of them (a provider's clip to the film's size and frame rate, voices to 24 kHz, the timed
voice guide, the export at the end) is a real ffmpeg run. The film is tests/demo_film.py: six shots, one of each kind.
"""
from __future__ import annotations

import base64
import contextlib
import dataclasses
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from studio import journal as journaling  # noqa: E402
from studio import load_film, routes, stills, timeline  # noqa: E402
from studio import plan as planning  # noqa: E402
from studio import store as storing  # noqa: E402
from studio.gcs import StoreError  # noqa: E402
from studio.journal import Journal, Ledger, file_hash, lock, probe  # noqa: E402
from studio.produce import Engine, main  # noqa: E402
from studio.providers import (FAL_QUEUE, GEMINI, Adapters, Fal, Gemini, Http, NotSent, Response,  # noqa: E402
                              Unreachable, price_of, scrub, sniff)
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GEMINI_HOST = GEMINI.split("//")[1]
FAL_JOB = f"https://{FAL_QUEUE}/bytedance/seedance-2.5/requests/"
LOCAL = dict(image="local:flux-2-klein-4b", video="local:studio-2.5d")
QUOTE = {"source": "the provider's price page", "checked_at": "2026-12-13"}

_made = tempfile.TemporaryDirectory()
_cache: dict = {}


def tearDownModule():
    """Remove the files made for this module. Not addModuleCleanup at import: unittest keeps one list of
    module cleanups for the whole run and empties it after the first module it finishes, which removed
    this folder before these tests ran whenever another test module was loaded with this one."""
    _made.cleanup()


# ------------------------------------------------------------------------------------------------ media
def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, capture_output=True)


def made(name: str, build) -> Path:
    """A file made once for the whole run."""
    if name not in _cache:
        path = Path(_made.name) / name
        build(path)
        _cache[name] = path
    return _cache[name]


def picture(seed="x", size=(640, 360), fmt="PNG") -> bytes:
    n = zlib.crc32(str(seed).encode())
    buf = io.BytesIO()
    Image.new("RGB", size, (n & 255, (n >> 8) & 255, (n >> 16) & 255)).save(buf, fmt)
    return buf.getvalue()


def clip(seconds, size=(320, 180), fps=24, sound=False, look="testsrc2") -> Path:
    """A clip as the studio's own step writes one (the film's size and rate, silent) or as a provider returns one."""
    def build(path):
        audio = ["-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100"] if sound else []
        ffmpeg("-f", "lavfi", "-i", f"{look}=size={size[0]}x{size[1]}:rate={fps}", *audio, "-t", seconds,
               "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", *(["-c:a", "aac"] if sound else []), path)
    return made(f"clip-{seconds}-{size[0]}x{size[1]}-{fps}-{int(sound)}-{look}.mp4", build)


def tone(seconds, rate=24000, channels=1, ext="wav", hz=220) -> Path:
    def build(path):
        codec = ["-c:a", "pcm_s16le"] if ext == "wav" else ["-c:a", "libmp3lame", "-b:a", "48k"]
        ffmpeg("-f", "lavfi", "-i", f"sine=frequency={hz}:sample_rate={rate}", "-t", seconds, "-ac", channels, *codec, path)
    return made(f"tone-{seconds}-{rate}-{channels}-{hz}.{ext}", build)


def frames(path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_frames", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return int(out.stdout.strip())


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


# ------------------------------------------------------------------------------------------------ providers, stood in for
class FakeHttp:
    """Answers like providers.Http, from a script. `calls` is everything that was asked, in order."""

    def __init__(self):
        self.calls, self.script = [], []

    def on(self, method: str, pattern: str, *answers):
        """Requests whose address matches `pattern` get these answers in turn; the last one repeats. An answer is a
        Response, an exception to raise, or a function of the call."""
        self.script.insert(0, (method, re.compile(pattern), list(answers)))

    def request(self, method, url, *, headers=None, payload=None, timeout=120, follow=False):
        call = {"method": method, "url": url, "headers": dict(headers or {}), "payload": payload, "follow": follow}
        self.calls.append(call)
        for m, pattern, answers in self.script:
            if m == method and pattern.search(url):
                answer = answers.pop(0) if len(answers) > 1 else answers[0]
                if callable(answer):
                    answer = answer(call)
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"a request nobody expected: {method} {url}")

    def post(self, url, payload, *, headers=None, timeout=120):
        return self.request("POST", url, headers=headers, payload=payload, timeout=timeout)

    def get(self, url, *, headers=None, timeout=120, follow=False):
        return self.request("GET", url, headers=headers, timeout=timeout, follow=follow)

    def sent(self, method="POST", pattern=""):
        return [c for c in self.calls if c["method"] == method and re.search(pattern, c["url"])]


def ok(value) -> Response:
    return Response(200, {"Content-Type": "application/json"}, json.dumps(value).encode())


def data(raw: bytes, mime: str) -> Response:
    return Response(200, {"Content-Type": mime}, raw)


IMAGE_USAGE = {"promptTokenCount": 300, "candidatesTokenCount": 1300,
               "candidatesTokensDetails": [{"modality": "IMAGE", "tokenCount": 1290}]}
IMAGE_PRICE = round((300 * 1.50 + 10 * 7.50 + 1290 * 30.00) / 1e6, 8)


def gemini_picture(raw=None, mime="image/png"):
    """Gemini's answer to a picture request: a new picture every time unless one is given."""
    count = iter(range(10 ** 6))

    def answer(call):
        body = raw if raw is not None else picture(f"gemini {next(count)}", (1376, 768))
        return ok({"candidates": [{"content": {"parts": [{"text": "Here it is."}, {"inlineData": {"mimeType": mime, "data": b64(body)}}]}}],
                   "usageMetadata": IMAGE_USAGE, "modelVersion": "gemini-nano-banana-3-001"})
    return answer


def fal_job(n=1) -> Response:
    return ok({"request_id": f"r{n}", "status_url": f"{FAL_JOB}r{n}/status", "response_url": f"{FAL_JOB}r{n}"})


# ------------------------------------------------------------------------------------------------ the film under test
class Studio(unittest.TestCase):
    """The demo film in a repository and a work folder of its own, with the recitation already measured."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.film_dir = root / "repo" / "films" / "demo"
        self.film_dir.mkdir(parents=True)
        shutil.copyfile(HERE / "demo_film.py", self.film_dir / "film.py")
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(root / "work")})
        env.start()
        self.addCleanup(env.stop)
        self.work = root / "work" / "demo"
        self.film = load_film(self.film_dir)
        self.http = FakeHttp()
        parts = {p: {"file": f"voice/parts/{p}.wav", "dur": d, "pause_at": None} for p, d in (("1a", 2.0), ("1b", 2.2), ("2a", 1.8))}
        lines = {k: {"file": f"voice/parts/{k}.wav", "dur": d} for k, d in (("friend", 1.5), ("libai_intro", 2.5))}
        self.put("voice/voice.json", json.dumps({"parts": parts, "lines": lines}))
        self.put("voice/parts/libai_intro.wav", tone(2.5))
        self.put("timeline.json", json.dumps(timeline.build(self.film)))

    # ---- the work folder
    def put(self, relative, content):
        """Write a file in the work folder, as text, bytes or a copy of another file."""
        path = self.work / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copyfile(content, path)
        elif isinstance(content, str):
            path.write_text(content, encoding="utf-8")
        else:
            path.write_bytes(content)
        return path

    def saved(self, name):
        path = self.work / "journal" / name
        return json.loads(path.read_text()) if path.exists() else None

    def spend(self):
        return {r["request_id"]: r for r in self.saved("spend.json") or []}

    # ---- choosing and allowing
    def choose(self, **selection):
        self.film.PRODUCTION = selection

    def write(self, **selection):
        """Choose in the film's own script, so that the command line (self.call) plans the same film."""
        (self.film_dir / "film.py").write_text((HERE / "demo_film.py").read_text() + f"\nPRODUCTION = {selection!r}\n")
        self.film = load_film(self.film_dir)

    def allow(self, **private):
        self.put("production.json", json.dumps({"production_approved": True, **private}))

    def plan(self):
        return planning.build(self.film)

    def engine(self, gemini_key="g-key", fal_key="f-key"):
        return Engine(self.plan(), Adapters(self.work, gemini=Gemini(gemini_key, self.http), fal=Fal(fal_key, self.http)))

    def do(self, method, *args, **kw):
        with lock(self.film.SLUG):
            return getattr(self.engine(), method)(*args, **kw)

    def run_(self, *only, **kw):
        return {r["request_id"]: r for r in self.do("run", list(only) or None, **kw)}

    def states(self):
        return {r["request_id"]: r["state"] for r in self.do("status")}

    def job_of(self, request_id):
        """The id of the request's latest attempt."""
        return [j["id"] for j in self.saved("attempts.json").values() if j["request"]["id"] == request_id][-1]

    def local(self, *only):
        """Stand in for the studio's own steps: write what they would for the film's local requests, then adopt it."""
        plan = self.plan()
        for r in plan.requests:
            path = self.work / plan.slots[r.id]
            if not plan.routes[r.route].local or path.exists() or (only and r.id not in only and r.capability not in only):
                continue
            if r.capability == "image":
                self.put(plan.slots[r.id], picture(r.id))
            elif r.capability == "speech":
                self.put(plan.slots[r.id], tone(1.5))
            elif r.capability == "music":
                self.put(plan.slots[r.id], tone(r.ask["needed"] + 1, 48000, 2))
            else:
                self.put(plan.slots[r.id], clip(r.ask["needed"]))
        return self.do("adopt", list(only) or None)

    def nothing_sent(self):
        self.assertEqual(self.http.calls, [])
        self.assertFalse(self.saved("attempts.json"))

    def call(self, *argv):
        """python -m studio.produce ...: (exit code, what it printed as JSON, what it said on stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(a) for a in argv])
        return code, (json.loads(out.getvalue()) if out.getvalue() else None), err.getvalue()


# ------------------------------------------------------------------------------------------------ the catalog
class Catalog(unittest.TestCase):
    def test_the_routes(self):
        cat = routes.catalog()
        self.assertEqual(len(cat), 22)
        self.assertFalse([n for n in cat if n.startswith("chatgpt")])
        for capability, name in routes.DEFAULTS.items():
            self.assertTrue(cat[name].local and cat[name].capability == capability)
        for capability in routes.CAPABILITIES:
            kinds = {r.execution for r in cat.values() if r.capability == capability}
            self.assertEqual(kinds, {"local", "api", "agent"} if capability != "image" else {"local", "api"})
        self.assertEqual({r.provider for r in cat.values() if r.execution == "api"}, {"gemini", "fal"})
        self.assertEqual({r.provider for r in cat.values() if r.execution == "agent"}, {"runway"})
        self.assertEqual({r.unit for r in cat.values() if r.provider == "fal"}, {"fal_usd"})
        for r in cat.values():    # evidence for every price; a local route costs machine time, not money
            self.assertTrue(r.evidence_source and r.credit)
            self.assertEqual(r.local, r.unit == "local_compute_seconds")
            if r.estimate(8, 1) is not None:
                self.assertTrue(r.evidence_date and not r.local)

    def test_an_unknown_price_is_not_zero(self):
        self.assertIsNone(routes.resolve("fal:seedance-2.5-reference", "video").estimate(8, 2))
        self.assertIsNone(routes.resolve("runway:lyria-3-pro", "music").estimate())
        self.assertEqual(routes.resolve("gemini:gemini-omni-1.2-flash", "video").estimate(8), round(0.069504 * 8, 6))
        self.assertEqual(routes.resolve("fal:gpt-image-2.6", "image").estimate(0, 2), 0.076)
        self.assertEqual(routes.resolve("fal:seedance-2.5-1080p", "video").estimate(14), round(1.164 * 14, 6))

    def test_a_price_is_not_part_of_what_a_route_makes(self):
        route = routes.resolve("fal:seedance-2.5", "video")
        self.assertEqual(dataclasses.replace(route, per_second=9, evidence_source="elsewhere", credit="X").version(), route.version())
        self.assertNotEqual(dataclasses.replace(route, max_seconds=20).version(), route.version())
        self.assertNotEqual(dataclasses.replace(route, transport={**route.transport, "endpoint": "other"}).version(), route.version())

    def test_what_a_route_cannot_take(self):
        omni = routes.resolve("gemini:gemini-omni-1.2-flash", "video")
        omni.validate(seconds=3, references=1)
        for bad in (dict(seconds=16, references=1), dict(seconds=2, references=1), dict(seconds=8, references=2),
                    dict(seconds=8, references=1, audio=True)):
            with self.assertRaises(FilmError):
                omni.validate(**bad)
        for name, capability in (("gemini:gemini-omni-1.2-flash", "image"), ("chatgpt:built-in-image", "image"),
                                 ("nano-banana", "image"), ("fal:flux-3.1", "pictures")):
            with self.assertRaises(FilmError):
                routes.resolve(name, capability)


# ------------------------------------------------------------------------------------------------ the plan
class Planning(Studio):
    def test_everything_is_local_unless_chosen(self):
        plan = self.plan()
        self.assertEqual([r.id for r in plan.requests if r.capability == "image"],
                         ["image:REF_libai", "image:A01", "image:A02", "image:A02b", "image:A03", "image:A05", "image:A05b", "image:A06"])
        self.assertEqual(len(plan.requests), 8 + 4 + 2 + 6)
        self.assertTrue(all(plan.routes[r.route].local for r in plan.requests))
        est = plan.estimate()
        self.assertEqual((est["totals"], est["unpriced"], est["production_approved"], est["notes"]), ({}, [], False, []))
        seen = set(plan.sources)
        for r in plan.requests:     # everything is made after what it is made from
            self.assertLessEqual(set(r.references), seen, r.id)
            seen.add(r.id)
        self.assertEqual(plan.slots["image:A02b"], "stills/A02b.png")
        self.assertEqual(plan.slots["speech:libai_intro_t0"], "voice/raw/libai_intro_t0.wav")
        self.assertEqual(plan.slots["music:M2_s1"], "score/takes/M2_s1.wav")
        self.assertEqual(plan.slots["video:A04"], "clips/A04.mp4")
        self.assertEqual(plan.request("image:A02").references, ("image:REF_libai",))
        self.assertEqual(plan.request("image:A02b").references, ("image:A02",))
        self.assertEqual(plan.request("music:M2_s1").ask, {"seconds": 36, "needed": 33.0})

    def test_who_speaks_and_who_is_only_heard(self):
        plan = self.plan()
        spoken = plan.request("video:A03")      # on camera: the clip follows the selected recording
        self.assertEqual(spoken.references, ("image:A03", "part:libai_intro"))
        self.assertEqual(spoken.settings["speech"], [{"id": "libai_intro", "offset": 2.0}])
        self.assertEqual(plan.sources, {"part:libai_intro": "voice/parts/libai_intro.wav"})
        for silent in ("video:A01", "video:A04", "video:A06"):  # recited over, another speaker off camera, no line
            self.assertEqual(plan.request(silent).settings["speech"], [])
            self.assertFalse([x for x in plan.request(silent).references if x.startswith("part:")])
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": "fal:seedance-2.5-reference"})
        self.allow(prices={"fal:seedance-2.5-reference": {"per_second": 0.5, **QUOTE}})
        remote = self.plan().request("video:A03")
        self.assertIn('Spoken on camera, in Mandarin: "诸君，且听我一梦。"', remote.prompt)
        self.assertEqual(remote.references, ("image:A03", "image:REF_libai", "part:libai_intro"))
        self.assertNotIn("Spoken on camera", self.plan().request("video:A04").prompt)

    def test_the_pictures_a_clip_starts_and_ends_on(self):
        shots = {s["id"]: s for s in self.film.all_shots()}
        frames_of = {k: planning.key_frames(self.film, s) for k, s in shots.items()}
        self.assertEqual(frames_of["A01"], ("A01", None, ["A01"]))
        self.assertEqual(frames_of["A02"], ("A02", "A02b", ["A02", "A02b"]))        # ends on the new pose
        self.assertEqual(frames_of["A04"], ("A02b", None, ["A02", "A02b"]))         # carries on from it
        self.assertEqual(frames_of["A05"], ("A05b", "A05", ["A05", "A05b"]))        # starts on the re-made picture
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": "local:studio-2.5d"})
        plan = self.plan()
        got = {r.name: (r.settings["image_mode"], r.references, r.ask["seconds"]) for r in plan.requests if r.capability == "video"}
        self.assertEqual(got["A01"], ("start_frame", ("image:A01",), 6))
        self.assertEqual(got["A02"], ("first_last", ("image:A02", "image:A02b"), 6))
        self.assertEqual(got["A04"], ("start_frame", ("image:A02b",), 5))
        self.assertEqual(got["A05"], ("first_last", ("image:A05b", "image:A05"), 6))
        self.assertEqual(got["A06"], ("start_frame", ("image:A06",), 17))
        self.assertEqual(got["A03"], ("key_frames", ("image:A03", "part:libai_intro"), 6.5))
        a01 = plan.request("video:A01")
        self.assertTrue(a01.prompt.startswith(self.film.STYLE_VIDEO) and "Camera: Push In" in a01.prompt)
        self.assertEqual(plan.request("video:A03").prompt, "")      # the 2.5D step reads the shot, not a prompt
        self.assertEqual(plan.estimate()["totals"], {"fal_usd": round(0.473 * (6 + 6 + 5 + 6 + 17), 6)})
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        got = {r.name: (r.settings["image_mode"], r.references) for r in self.plan().requests if r.capability == "video"}
        self.assertEqual(got["A02"], ("start_frame", ("image:A02",)))                # one starting picture is all it takes
        # at 1080p Omni also ends on the shot's last picture, but only for a clip of at most 10 seconds (Google's guide)
        omni = "gemini:gemini-omni-1.2-flash-1080p"
        self.choose(clip_model=omni, overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        plan = self.plan()
        a02 = plan.request("video:A02")
        self.assertEqual((a02.settings["image_mode"], a02.references, a02.ask["seconds"], a02.settings["resolution"]),
                         ("first_last", ("image:A02", "image:A02b"), 6, "1080p"))
        self.assertEqual(plan.request("video:A01").settings["image_mode"], "start_frame")
        with mock.patch.dict(routes.catalog()[omni].transport, {"first_last_max_seconds": 5}):
            a02 = self.plan().request("video:A02")         # a longer clip than that starts on its first picture alone
        self.assertEqual((a02.settings["image_mode"], a02.references), ("start_frame", ("image:A02",)))
        # ... unless all that runs past it is under the shot's fade out (A06 opening on white fades A05 out for 1 s):
        # the clip then ends where the fade starts and the edit holds its last frame under the fade
        next(s for s in self.film.SHOTS["act1"] if s["id"] == "A06")["trans"] = "white_in"
        a05 = self.plan().request("video:A05")
        needed = a05.ask["needed"]
        for limit, mode in ((needed - 0.5, "first_last"), (needed - 1.5, "start_frame")):
            with mock.patch.dict(routes.catalog()[omni].transport, {"first_last_max_seconds": limit}):
                a05 = self.plan().request("video:A05")
            self.assertEqual(a05.settings["image_mode"], mode)
            if mode == "first_last":
                self.assertEqual(a05.ask["seconds"], limit)        # asked no longer than the model can end on a picture
                self.assertEqual(a05.ask["held"], round(needed - limit, 4))
                from types import SimpleNamespace
                fit = lambda seconds: Journal._fit(SimpleNamespace(plan=SimpleNamespace(film=self.film)), a05,  # noqa: E731
                                                   {"duration": seconds}, local=False)
                self.assertIsNone(fit(limit))                      # it ends where the fade starts: the cut can use it
                self.assertIn("under the fade out", fit(limit - 0.5))
            else:
                self.assertNotIn("held", a05.ask)

    def refused(self, *needles, **selection):
        self.choose(**selection)
        with self.assertRaises(FilmError) as caught:
            self.plan()
        for needle in needles:
            self.assertIn(needle, str(caught.exception))
        return str(caught.exception)

    def test_a_route_that_cannot_do_it_refuses_the_whole_plan(self):
        text = self.refused("video:A03: gemini:gemini-omni-1.2-flash cannot be made to follow a selected voice recording",
                            "fal:seedance-2.5-reference", "video:A06: gemini:gemini-omni-1.2-flash makes at most 15 seconds; the shot runs 16",
                            clip_model="gemini:gemini-omni-1.2-flash")
        self.assertEqual(text.count("\n"), 2)       # the two refusals, and nothing about the shots it can make
        self.refused("video:A03", clip_model="fal:seedance-2.5")
        text = self.refused("music:M2_s1: gemini:lyria-3-clip-preview makes 30 seconds; the cue runs 33",
                            music_model="gemini:lyria-3-clip-preview")
        self.assertNotIn("M1", text)                # nineteen seconds fit in a thirty-second clip
        self.refused("needs a voice for 'libai'", "needs a voice for 'friend'", speech_model="gemini:gemini-3.8-flash-tts")
        self.refused("needs a voice for 'friend'", speech_model="gemini:gemini-3.8-flash-tts", voices={"libai": "Charon"})
        self.refused("is not a registered image route", image_model="fal:seedance-2.5")
        self.refused("is not a registered image route", image_model="chatgpt:built-in-image")
        self.refused("names requests the film does not have: ['video:Z99']", overrides={"video:Z99": "fal:seedance-2.5"})
        self.refused("names requests the film does not have", takes={"image:A04": 2})   # A04 reuses A02's pictures
        self.refused("unknown settings ['video_model']", video_model="fal:seedance-2.5")
        self.refused("takes['video:A01'] must be 1 to 9", takes={"video:A01": 0})
        self.refused("execution_mode", execution_mode="yolo")
        self.refused("prices: ['fal:flux-3.1'] are not routes this film uses", prices={"fal:flux-3.1": {"base": 0.03, **QUOTE}})
        self.refused("needs source and checked_at", image_model="fal:flux-3.1", prices={"fal:flux-3.1": {"base": 0.03}})
        self.refused("budgets are kept per unit", budgets={"usd": 5})
        self.assertEqual(self.http.calls, [])

    def test_too_many_reference_pictures_are_refused(self):
        cat = routes.catalog()
        cat["fal:seedance-2.5-reference"] = dataclasses.replace(cat["fal:seedance-2.5-reference"], max_refs=1)
        with mock.patch.object(routes, "catalog", lambda path=None: dict(cat)):
            self.refused("video:A03: fal:seedance-2.5-reference takes at most 1 reference pictures; this needs 2",
                         overrides={"video:A03": "fal:seedance-2.5-reference"})

    def test_how_long_is_not_part_of_what_a_request_is(self):
        before = {r.id: r for r in self.plan().requests}
        self.film.CUES[0]["at"] = 1.5                   # the cue comes in later
        self.film.SHOTS["act1"][5]["dur"] = 20          # and the last shot runs longer
        after = {r.id: r for r in self.plan().requests}
        self.assertNotEqual(before["music:M1_s1"].ask, after["music:M1_s1"].ask)
        self.assertNotEqual(before["video:A06"].ask, after["video:A06"].ask)
        for rid in ("music:M1_s1", "music:M2_s1", "speech:u01_t0"):
            self.assertEqual(before[rid].fingerprint({}), after[rid].fingerprint({}))
        still = {"image:A06": {"sha256": "0" * 64}}
        self.assertEqual(before["video:A06"].fingerprint(still), after["video:A06"].fingerprint(still))
        self.assertNotEqual(before["video:A06"].fingerprint(still), before["video:A06"].fingerprint({"image:A06": {"sha256": "1" * 64}}))
        self.film.CUES[0]["prompt"] += ", bronze bells"   # what it is asked for is
        self.assertNotEqual(self.plan().request("music:M1_s1").fingerprint({}), before["music:M1_s1"].fingerprint({}))

    def test_the_makers_settings_lie_over_the_films(self):
        self.choose(image_model="fal:flux-3.1", overrides={"video:A03": "fal:seedance-2.5-reference"}, budgets={"fal_usd": 1})
        self.assertEqual(self.plan().estimate()["unpriced"], ["video:A03"])
        fingerprint = self.plan().request("video:A03").route_version
        self.allow(budgets={"gemini_usd": 2}, budget_usd=2.5, prices={"fal:seedance-2.5-reference": {"per_second": 0.5, **QUOTE}})
        plan = self.plan()
        self.assertEqual(plan.data["budgets"], {"fal_usd": 1, "gemini_usd": 2})
        self.assertTrue(plan.data["production_approved"])
        self.assertEqual(plan.price(plan.request("video:A03")), 3.5)
        self.assertEqual(plan.estimate()["unpriced"], [])
        self.assertEqual(plan.request("video:A03").route_version, fingerprint)     # a quote remakes nothing
        self.put("production.json", "{not json")
        with self.assertRaises(FilmError):
            self.plan()
        self.put("production.json", json.dumps({"clip_models": "x"}))
        with self.assertRaises(FilmError):
            self.plan()

    def test_the_credits_name_the_models(self):
        self.assertEqual(planning.credit_rows(self.film), ["FLUX.2 klein · Depth Anything V2 · LivePortrait", "Qwen3-TTS", "ACE-Step 1.5"])
        self.choose(image_model="gemini:gemini-nano-banana-3", clip_model="fal:seedance-2.5", speech_model="gemini:gemini-3.8-flash-tts",
                    voices={"libai": "Charon", "friend": "Fenrir"}, music_model="gemini:lyria-3-pro-preview",
                    overrides={"video:A03": LOCAL["video"], "music:M1": "local:ace-step-1.5-turbo"})
        rows = planning.credit_rows(self.film)
        self.assertEqual(rows, ["Nano Banana 3 · Seedance 2.5 · Depth Anything V2 · LivePortrait", "Gemini 3.8 Flash TTS",
                                "ACE-Step 1.5 · Lyria 3 Pro"])
        credits = next(e for e in timeline.build(self.film)["titles"] if e["kind"] == "credits")
        self.assertEqual([row[2] for row in credits["args"][0]][1:4], rows)


# ------------------------------------------------------------------------------------------------ what the studio site asks for
class Asked(Studio):
    """What python -m studio.webapp apply writes for the maker's asks and picks: prompts, deliveries, characters,
    a cue's level, and a chosen take of a line or cue."""

    def test_a_prompt_given_for_a_request_or_its_takes_is_the_one_sent_and_only_it_changes(self):
        before = {r.id: r for r in self.plan().requests}
        self.allow(prompts={"image:A01": "a calm sea at first light", "music:M1": "guqin alone"},
                   deliveries={"friend": "warmly, as to an old friend", "u01_t0": "slowly"})
        after = {r.id: r for r in self.plan().requests}
        # the written text is given: the look's lead, the shot's grade and the tail stay around it
        self.assertEqual(after["image:A01"].prompt, f"{stills.LEAD} A calm sea at first light. Natural light. {stills.TAIL}")
        self.assertEqual(after["music:M1_s1"].prompt, "guqin alone")     # a local route: the prompt is the cue's own
        self.assertEqual(after["speech:friend_t0"].settings["delivery"], "warmly, as to an old friend")
        self.assertEqual(after["speech:u01_t0"].settings["delivery"], "slowly")
        made = {i: {"sha256": "0" * 64} for i in before} | {"part:libai_intro": {"sha256": "0" * 64}}
        changed = {i for i in before if before[i].fingerprint(made) != after[i].fingerprint(made)}
        self.assertEqual(changed, {"image:A01", "music:M1_s1", "speech:friend_t0", "speech:u01_t0"})
        for bad, needle in (({"prompts": {"image:Z9": "x"}}, "names requests the film does not have"),
                            ({"deliveries": {"u09": "x"}}, "names lines the film does not have"),
                            ({"prompts": {"image:A01": " "}}, "must be text")):
            self.allow(**bad)
            with self.assertRaises(FilmError) as caught:
                self.plan()
            self.assertIn(needle, str(caught.exception))

    def test_the_leads_sheet_can_be_made_from_a_picture_the_maker_gives(self):
        self.film.LIBAI_PICTURE = "cast/libai.png"
        self.film.REF_PROMPT = "The man in the reference painting as a real actor: {who}. Front, three-quarter, profile."
        plan = self.plan()
        sheet = plan.request("image:REF_libai")
        self.assertEqual(sheet.references, ("image:PICTURE_libai",))
        self.assertEqual(sheet.prompt, self.film.REF_PROMPT.format(who=self.film.LIBAI))
        self.assertEqual(plan.sources["image:PICTURE_libai"], "cast/libai.png")
        self.assertEqual(plan.request("image:A02").references, ("image:REF_libai",))
        self.assertNotIn("image:PICTURE_libai", {r.id for r in plan.requests})    # given, never made

    def test_a_key_frame_can_be_drawn_from_other_key_frames_and_in_the_films_own_words(self):
        """The same mountain or animal in two shots: the second shot's frame is made with the first as a reference, and
        waits for it. A film may word its own prompt opening, closing and grade lines."""
        self.film.SHOTS["act1"][5]["refs"] = ["A01"]           # A06: the place first seen in A01
        self.film.STILL_LEAD, self.film.STILL_TAIL = "A real photograph.", "No text."
        self.film.GRADE_LINES = {self.film.SHOTS["act1"][5]["grade"]: "Grey morning light."}
        plan = self.plan()
        a06 = plan.request("image:A06")
        self.assertEqual(a06.references[-1], "image:A01")
        self.assertTrue(a06.prompt.startswith("A real photograph.") and a06.prompt.endswith("Grey morning light. No text."))
        ids = [r.id for r in plan.requests]
        self.assertLess(ids.index("image:A01"), ids.index("image:A06"))
        self.allow(prompts={"image:A06": "fog over the ridge"})        # a retake's text is wrapped in the same words
        self.assertEqual(self.plan().request("image:A06").prompt, "A real photograph. Fog over the ridge. Grey morning light. No text.")

    def test_a_shot_seen_over_his_shoulder_says_which_man_is_the_reference(self):
        """The default lead says the man in the scene is the reference's man. When he is seen only from behind and someone
        else's face is the one in view, the shot words it itself, so the other face is not drawn as his."""
        shot = dict(self.film.SHOTS["act1"][1], libai=True)
        self.assertIn(stills.REF_LEAD.strip(), stills.prompt_for(self.film, shot))
        shot["ref_lead"] = "Li Bai, seen from behind, is the man in the reference image; every other man looks nothing like him."
        made = stills.prompt_for(self.film, shot)
        self.assertIn(shot["ref_lead"], made)
        self.assertNotIn(stills.REF_LEAD.strip(), made)

    def test_the_lead_can_have_another_look_and_a_shot_names_the_one_it_is_drawn_from(self):
        """Bareheaded in a dream, hatted at court: the other look is his sheet made again with that one thing changed, and a
        shot that names it is drawn from it (its key frame, and its clip where the clip route takes a sheet)."""
        self.film.LIBAI_SHEETS = {"dream": "he wears no hat: his hair is tied up in a topknot with a wooden pin"}
        a02 = next(s for act in self.film.SHOTS.values() for s in act if s["id"] == "A02")
        a02["sheet"] = "dream"
        self.choose(clip_model="fal:seedance-2.5-reference")
        plan = self.plan()
        sheet = plan.request("image:REF_libai_dream")
        self.assertEqual((sheet.references, sheet.settings["aspect_ratio"]), (("image:REF_libai",), "1:1"))
        self.assertEqual(sheet.prompt, stills.SHEET_LEAD + "He wears no hat: his hair is tied up in a topknot with a wooden "
                                       "pin. " + stills.SHEET_TAIL)
        self.assertEqual(plan.slots["image:REF_libai_dream"], "stills/REF_libai_dream.png")
        self.assertEqual(plan.request("image:A02").references, ("image:REF_libai_dream",))
        self.assertIn("image:REF_libai_dream", plan.request("video:A02").references)
        others = [s["id"] for s in self.film.all_shots() if s.get("libai") and s["id"] != "A02" and s["still"]]
        self.assertTrue(others)
        for sid in others:
            self.assertEqual(plan.request(f"image:{sid}").references[0], "image:REF_libai")
        ids = [r.id for r in plan.requests]
        self.assertLess(ids.index("image:REF_libai"), ids.index("image:REF_libai_dream"))
        self.assertLess(ids.index("image:REF_libai_dream"), ids.index("image:A02"))
        wrap = planning._still_wrap(self.film, "REF_libai_dream", None)
        self.assertEqual(wrap(self.film.LIBAI_SHEETS["dream"]), sheet.prompt)
        self.assertEqual(wrap(sheet.prompt), sheet.prompt)
        a02["sheet"] = "storm"
        with self.assertRaises(FilmError) as caught:
            self.plan()
        self.assertIn("image:REF_libai_storm", str(caught.exception))

    def test_a_character_gets_a_sheet_and_the_shots_it_is_tagged_in_are_drawn_from_it(self):
        self.allow(cast={"friend": {"prompt": "a scholar in a grey robe", "shots": ["A01", "A04"]},
                         "libai": {"prompt": "an older poet, white-haired", "shots": ["A05"]}})
        plan = self.plan()
        sheet = plan.request("image:REF_friend")
        self.assertEqual((sheet.prompt, sheet.references, sheet.settings["aspect_ratio"]),
                         ("a scholar in a grey robe", (), "1:1"))
        self.assertEqual(plan.slots["image:REF_friend"], "stills/REF_friend.png")
        self.assertEqual(plan.request("image:REF_libai").prompt, stills.REF_PROMPT.format(who="an older poet, white-haired"))
        self.assertEqual(plan.request("image:A01").references, ("image:REF_friend",))
        self.assertEqual(plan.request("image:A05").references, ("image:REF_libai",))
        self.assertEqual(plan.request("image:A02").references, ("image:REF_libai",))     # film.py's own tag stays
        self.assertEqual(plan.request("image:A02b").references, ("image:A02",))         # a correction keeps its source
        ids = [r.id for r in plan.requests]
        self.assertLess(ids.index("image:REF_friend"), ids.index("image:A01"))
        self.allow(cast={"deer": {"shots": ["A06"]}})
        with self.assertRaises(FilmError) as caught:
            self.plan()
        self.assertIn("give it a prompt", str(caught.exception))
        self.allow(cast={"Deer!": {"prompt": "x"}})
        with self.assertRaises(FilmError):
            self.plan()

    def test_a_prompt_asked_again_keeps_what_the_plan_puts_around_the_written_one(self):
        """A retake's prompt is the written text (a shot's still text, a cue's prompt, a clip's prompt, who a character
        is): sent, it keeps the lead and tail, the cue's tempo, key and 'Instrumental only', and a line said on camera."""
        self.choose(music_model="gemini:lyria-3-pro-preview", clip_model="fal:seedance-2.5-reference")
        built = {r.id: r.prompt for r in self.plan().requests}
        self.assertTrue(built["music:M1_s1"].endswith("Tempo 56 BPM, in D minor. Instrumental only, no vocals."))
        self.allow(prompts={"music:M1": "guqin alone, slower", "music:M2_s1": "drums only. Tempo 72 BPM, in D major. "
                            "Instrumental only, no vocals.", "video:A03": "The poet raises his cup to his friends.",
                            "image:A02b": "he drops his cup", "image:A05b": "the gate is half open"})
        after = {r.id: r.prompt for r in self.plan().requests}
        self.assertEqual(after["music:M1_s1"], "guqin alone, slower. Tempo 56 BPM, in D minor. Instrumental only, no vocals.")
        self.assertEqual(after["music:M2_s1"], "drums only. Tempo 72 BPM, in D major. Instrumental only, no vocals.")  # once
        said = planning.SPEAKING.format("诸君，且听我一梦。")
        self.assertTrue(built["video:A03"].endswith(said))
        self.assertEqual(after["video:A03"], "The poet raises his cup to his friends. " + said)
        self.assertEqual(after["image:A02b"], stills.POSE_LEAD + "He drops his cup. " + stills.POSE_TAIL)
        self.assertEqual(after["image:A05b"], stills.EDIT_LEAD + "The gate is half open. " + stills.POSE_TAIL)
        # the written text of every key frame, wrapped, is the prompt the plan builds: nothing changes for a retake
        # asked with the prompt as it was written
        for name, prompt, shot in stills.jobs(self.film):
            written = (self.film.LIBAI if name == "REF_libai" else shot["still"] if not shot.get("edit_of")
                       else (shot.get("pose2") or shot.get("pre2") or [shot.get("strike")])[0])
            self.assertEqual(planning._still_wrap(self.film, name, shot)(written), prompt, name)
            self.assertEqual(planning._still_wrap(self.film, name, shot)(prompt), prompt, name)   # a whole prompt kept

    def test_a_cues_level_set_by_the_maker_is_the_one_the_timeline_carries(self):
        self.assertEqual([m["gain"] for m in timeline.build(self.film)["music"]], [0.0, 0.0])
        self.allow(cue_gain={"M2": -6})
        self.assertEqual([m["gain"] for m in timeline.build(self.film)["music"]], [0.0, -6])
        for bad in ({"M2": 30}, {"M9": 1}):
            self.allow(cue_gain=bad)
            with self.assertRaises(FilmError):
                self.plan()

    def test_a_take_a_person_chose_comes_first_whatever_the_ranking_says(self):
        from studio import score, voicecheck
        cands = [dict(path=Path(f"u01_t{k}.wav"), err=e, dur=d) for k, e, d in ((0, 0, 2.0), (1, 2, 2.4), (2, 0, 2.2))]
        self.assertEqual([c["path"].name for c in voicecheck.order(cands)], ["u01_t2.wav", "u01_t0.wav", "u01_t1.wav"])
        self.assertEqual([c["path"].name for c in voicecheck.order(cands, "u01_t1.wav")][0], "u01_t1.wav")
        self.put("voice/choices.json", json.dumps({"u01": "u01_t1.wav", "bad": 3}))
        self.assertEqual(voicecheck.choices(self.work / "voice"), {"u01": "u01_t1.wav"})
        rows = [{"take": "M1_s1.wav", "score": 0.6}, {"take": "M1_s2.wav", "score": 0.4}]
        self.assertEqual(score.order(rows), rows)
        self.assertEqual(score.order(rows, "M1_s2.wav")[0], {"take": "M1_s2.wav", "score": 0.4, "chosen_by": "person"})
        self.put("score/takes/M1_s1.wav", tone(1.0))
        self.put("score/takes/M1_sp1.wav", tone(1.5))
        self.put("score/M1.wav", tone(1.0))
        self.put("score/score.json", json.dumps({"M1": rows}))
        self.put("score/choices.json", json.dumps({"M1": "M1_sp1.wav", "M2": "M2_s9.wav"}))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            report = score.choose(self.film)
        self.assertIn("M2: the chosen take M2_s9.wav is not in score/takes", said.getvalue())
        self.assertEqual([r["take"] for r in report["M1"]], ["M1_sp1.wav", "M1_s1.wav", "M1_s2.wav"])
        self.assertEqual((self.work / "score/M1.wav").read_bytes(), (self.work / "score/takes/M1_sp1.wav").read_bytes())
        self.assertNotIn("M2", report)      # a take that is not there is said so, and nothing is put in place


# ------------------------------------------------------------------------------------------------ the studio's own steps
class Local(Studio):
    def test_what_the_steps_wrote_is_adopted(self):
        self.put("stills/REF_libai.png", picture("ref"))
        self.put("stills/A02.png", picture("A02"))
        before = self.states()
        self.assertEqual((before["image:REF_libai"], before["image:A02"], before["image:A01"]), ("found", "blocked", "missing"))
        rows = self.run_()                           # run sends nothing for local requests: it says what would make them
        self.assertIn("python -m studio.stills encode", rows["image:A01"]["next"])
        self.assertIn("venv_tts/bin/python -m studio.voice", rows["speech:u01_t0"]["next"])
        self.assertIn("python -m studio.score gen", rows["music:M1_s1"]["next"])
        self.assertIn("adopt", rows["image:REF_libai"]["next"])
        self.local()
        self.assertEqual(set(self.states().values()), {"accepted"})
        self.assertEqual(len(self.saved("accepted.json")), 20)
        record = self.saved("accepted.json")["video:A03"]
        self.assertEqual((record["source"], record["requested_route"], record["reported_model"]), ("local", LOCAL["video"], None))
        self.assertEqual(self.do("adopt"), [])       # nothing left to take
        self.assertEqual({r["state"] for r in self.run_().values()}, {"cached"})
        self.nothing_sent()
        self.assertIsNone(self.saved("spend.json"))

    def test_a_clip_cut_for_another_length_is_unfit(self):
        self.local("image")
        self.put("clips/A01.mp4", clip(3))
        self.do("adopt")
        rows = {r["request_id"]: r for r in self.do("status")}
        self.assertEqual(rows["video:A01"]["state"], "unfit")
        self.assertIn("the cut needs 5.00 s", rows["video:A01"]["detail"])
        self.assertIn("studio.motion", rows["video:A01"]["next"])
        self.put("clips/A01.mp4", clip(5))           # rendered again
        self.assertEqual(self.states()["video:A01"], "changed")
        self.do("adopt", ["video:A01"])
        self.assertEqual(self.states()["video:A01"], "accepted")
        self.put("clips/A06.mp4", clip(18))          # too long is as wrong: the step paces its moves to the shot
        self.do("adopt")
        self.assertEqual(self.states()["video:A06"], "unfit")

    def test_a_mended_clip_is_still_the_accepted_one(self):
        # studio.mend gives a clip back the frame its provider dropped once a second: the journal takes it as the
        # accepted clip corrected, with the step in its record, not as a file replaced behind its back
        self.local()
        before = self.saved("accepted.json")["video:A01"]["sha256"]
        (self.work / "clips" / "old").mkdir(exist_ok=True)
        shutil.copyfile(self.work / "clips/A01.mp4", self.work / "clips/old/A01.1.mp4")
        self.put("clips/A01.mp4", clip(5, look="smptebars"))
        self.assertEqual(self.states()["video:A01"], "changed")             # not yet noted as a mend
        after = hashlib.sha256((self.work / "clips/A01.mp4").read_bytes()).hexdigest()
        self.put("clips/mended.json", json.dumps({"A01": {"replaced": "clips/old/A01.1.mp4", "replaced_sha256": before,
                                                          "sha256": after, "gaps": [11, 35, 59, 83, 107]}}))
        self.assertEqual(self.states()["video:A01"], "accepted")
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual(record["sha256"], after)
        self.assertEqual(record["processing"][-1], {"operation": "mend", "tool": "studio.mend",
                                                    "input_path": "clips/old/A01.1.mp4", "input_sha256": before,
                                                    "output_path": "clips/A01.mp4", "output_sha256": after, "gaps": 5})

    def test_a_clip_mended_twice_is_still_the_accepted_one(self):
        # a flicker frame made again (studio.mend --frames) on a clip mended before: the second mend follows the
        # first, and the journal walks both, whichever of the two clips it last took
        self.local()
        before = self.saved("accepted.json")["video:A01"]["sha256"]
        (self.work / "clips" / "old").mkdir(exist_ok=True)
        shutil.copyfile(self.work / "clips/A01.mp4", self.work / "clips/old/A01.1.mp4")
        self.put("clips/A01.mp4", clip(5, look="smptebars"))
        middle = hashlib.sha256((self.work / "clips/A01.mp4").read_bytes()).hexdigest()
        shutil.copyfile(self.work / "clips/A01.mp4", self.work / "clips/old/A01.2.mp4")
        self.put("clips/A01.mp4", clip(5, look="rgbtestsrc"))
        after = hashlib.sha256((self.work / "clips/A01.mp4").read_bytes()).hexdigest()
        first = {"replaced": "clips/old/A01.1.mp4", "replaced_sha256": before, "sha256": middle, "gaps": [11, 35]}
        self.put("clips/mended.json", json.dumps({"A01": {
            "replaced": "clips/old/A01.2.mp4", "replaced_sha256": middle, "sha256": after, "gaps": [], "swapped": [40],
            "follows": first}}))
        self.assertEqual(self.states()["video:A01"], "accepted")
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual(record["sha256"], after)
        self.assertEqual([(p["input_sha256"], p["output_sha256"], p["gaps"], p.get("swapped")) for p in record["processing"]],
                         [(before, middle, 2, None), (middle, after, 0, [40])])

    def test_a_retimed_clip_that_replaced_a_mend_is_still_the_accepted_one(self):
        # a clip made at 30 fps and handed over at 24 was mended once a second; the retime from the original takes
        # the mend's place (kept under superseded), and the journal follows the recorded clip to the retimed one
        self.local()
        before = self.saved("accepted.json")["video:A01"]["sha256"]
        (self.work / "clips" / "old").mkdir(exist_ok=True)
        shutil.copyfile(self.work / "clips/A01.mp4", self.work / "clips/old/A01.1.mp4")
        self.put("clips/old/A01.2.mp4", clip(5, look="smptebars"))       # the once-a-second mend, set aside
        mended = hashlib.sha256((self.work / "clips/old/A01.2.mp4").read_bytes()).hexdigest()
        self.put("clips/A01.mp4", clip(5, look="rgbtestsrc"))            # the retime, in place
        after = hashlib.sha256((self.work / "clips/A01.mp4").read_bytes()).hexdigest()
        retimed = {"cadence": 4, "double_steps": 30, "phase": 3, "source_steps": 119, "step": 1.25, "made_between": 90}
        earlier = {"replaced": "clips/old/A01.1.mp4", "replaced_sha256": before, "sha256": mended, "gaps": [11, 35]}
        self.put("clips/mended.json", json.dumps({"A01": {
            "replaced": "clips/old/A01.1.mp4", "replaced_sha256": before, "sha256": after, "gaps": [], "frames": 120,
            "retimed": retimed, "superseded": dict(earlier, kept_as="clips/old/A01.2.mp4", kept_sha256=mended)}}))
        self.assertEqual(self.states()["video:A01"], "accepted")
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual(record["sha256"], after)
        self.assertEqual(record["processing"][-1], {"operation": "retime", "tool": "studio.mend",
                                                    "input_path": "clips/old/A01.1.mp4", "input_sha256": before,
                                                    "output_path": "clips/A01.mp4", "output_sha256": after,
                                                    **retimed})

    def test_a_clip_retimed_after_its_restore_is_still_the_accepted_one(self):
        # the restore came first and the retime was made from the restored clip: the chain is followed either way
        self.local()
        before = self.saved("accepted.json")["video:A01"]["sha256"]
        (self.work / "clips" / "old").mkdir(exist_ok=True)
        shutil.copyfile(self.work / "clips/A01.mp4", self.work / "clips/old/A01.1.mp4")
        self.put("clips/old/A01.2.mp4", clip(5, look="smptebars"))       # the restored clip, set aside
        restored = hashlib.sha256((self.work / "clips/old/A01.2.mp4").read_bytes()).hexdigest()
        self.put("clips/A01.mp4", clip(5, look="rgbtestsrc"))
        after = hashlib.sha256((self.work / "clips/A01.mp4").read_bytes()).hexdigest()
        self.put("clips/restored.json", json.dumps({"A01": {"replaced": "clips/old/A01.1.mp4", "replaced_sha256": before,
                                                            "sha256": restored, "model": "Starlight Precise 2.5"}}))
        self.put("clips/mended.json", json.dumps({"A01": {
            "replaced": "clips/old/A01.2.mp4", "replaced_sha256": restored, "sha256": after, "gaps": [], "frames": 120,
            "retimed": {"cadence": 4, "double_steps": 30, "phase": 0, "source_steps": 119, "step": 1.25,
                        "made_between": 90}}}))
        self.assertEqual(self.states()["video:A01"], "accepted")
        steps = self.saved("accepted.json")["video:A01"]["processing"]
        self.assertEqual([(s["operation"], s["input_sha256"], s["output_sha256"]) for s in steps[-2:]],
                         [("restore", before, restored), ("retime", restored, after)])

    def test_what_the_records_speak_against_is_not_adopted_unasked(self):
        self.put("stills/A01.png", picture("A01"))
        self.put("stills/prompts.json", json.dumps({"A01": "another prompt"}))
        rows = self.do("adopt")
        self.assertEqual([(r["request_id"], r["state"]) for r in rows], [("image:A01", "found")])
        self.assertIn("another prompt than the film has now", rows[0]["refused"])
        self.assertIn("--force", rows[0]["next"])
        self.do("adopt", ["image:A01"], force=True)
        record = self.saved("accepted.json")["image:A01"]
        self.assertIn("prompts.json", record["taken_despite"])      # taken on the person's word, and it says so
        self.assertEqual(self.states()["image:A01"], "accepted")

    def test_a_changed_frame_takes_its_clip_with_it_and_nothing_else(self):
        self.local()
        self.film.SHOTS["act1"][0]["still"] = "a stormy sea at dawn"
        states = self.states()
        self.assertEqual({k for k, v in states.items() if v != "accepted"}, {"image:A01", "video:A01"})
        self.assertEqual((states["image:A01"], states["video:A01"]), ("stale", "blocked"))
        rows = self.do("adopt")                      # the frame in place is still the old one
        self.assertIn("still the file taken for an earlier form", rows[0]["refused"])
        self.put("stills/A01.png", picture("A01 again"))
        self.do("adopt", ["image:A01"])
        states = self.states()
        self.assertEqual({k for k, v in states.items() if v != "accepted"}, {"video:A01"})
        self.assertEqual(states["video:A01"], "stale")
        self.assertEqual(self.do("adopt")[0]["state"], "stale")     # nor is the old clip the new frame's clip
        self.put("clips/A01.mp4", clip(5, look="smptebars"))
        self.do("adopt")
        self.assertEqual(set(self.states().values()), {"accepted"})

    def test_a_moved_cue_remakes_nothing_and_a_longer_cut_is_measured(self):
        self.local()
        self.film.CUES[0]["at"] = 1.5
        self.assertEqual(set(self.states().values()), {"accepted"})
        self.film.SHOTS["act1"][5]["dur"] = 20       # the last shot, and with it the last cue, now run four seconds longer
        rows = {r["request_id"]: r for r in self.do("status")}
        self.assertEqual({k: r["state"] for k, r in rows.items() if r["state"] != "accepted"},
                         {"video:A06": "unfit", "music:M2_s1": "unfit"})
        self.assertIn("the cue needs 37.0 s", rows["music:M2_s1"]["detail"])

    def test_a_new_recording_takes_only_the_shot_that_speaks_it(self):
        self.local()
        self.put("voice/parts/libai_intro.wav", tone(2.5, hz=330))
        states = self.states()
        self.assertEqual({k: v for k, v in states.items() if v != "accepted"}, {"video:A03": "stale"})

    def test_the_steps_leave_alone_what_another_route_makes(self):
        self.choose(image_model="gemini:gemini-nano-banana-3", overrides={"image:A06": LOCAL["image"], "music:M1": "local:ace-step-1.5-turbo"},
                    music_model="gemini:lyria-3-pro-preview", speech_model="gemini:gemini-3.8-flash-tts",
                    voices={"libai": "Charon", "friend": "Fenrir"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual([name for name, _, _ in stills.todo(self.film)], ["A06"])
            self.assertEqual([name for name, _, _ in stills.todo(self.film, ["A01", "A06"])], ["A06"])
            from studio import score
            self.assertEqual([(c["id"], s, m) for c, s, m in score.takes(self.film, seeds=(1, 2))],
                             [("M1", 1, "acestep-turbo"), ("M1", 2, "acestep-turbo")])
            self.assertEqual(score.takes(self.film, only=["M1"], model="acestep-xl-turbo")[0][2], "acestep-xl-turbo")
        self.assertIn("skip A01: made by gemini:gemini-nano-banana-3 (python -m studio.produce)", out.getvalue())
        self.assertIn("skip M2_s1: made by gemini:lyria-3-pro-preview", out.getvalue())
        self.assertFalse(planning.route_for(self.film, "speech:u01_t7").local)       # a take beyond those planned, too
        self.assertEqual(set(planning.routed_elsewhere(self.film)) & {"image:A06", "music:M1_s1", "video:A01"}, set())


# ------------------------------------------------------------------------------------------------ before anything is sent
class Gates(Studio):
    def setUp(self):
        super().setUp()
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.http.on("POST", ":generateContent$", gemini_picture())

    def refused(self, needle, *only, whole=False, **kw):
        """run - of image:A01 unless told, of everything for "*" - starts nothing, and nothing was sent or set aside.

        A request that may not start says so in its own row and the run goes on; only what speaks against the run
        as a whole (``whole``) ends it."""
        with lock(self.film.SLUG):
            engine = self.engine(**kw.pop("keys", {}))
            selected = None if only == ("*",) else list(only) or ["image:A01"]
            if whole:
                with self.assertRaises(FilmError) as caught:
                    engine.run(selected, **kw)
                said = [str(caught.exception)]
            else:
                said = [row["error"] for row in engine.run(selected, **kw) if row.get("error")]
        self.assertTrue([text for text in said if needle in text], said)
        self.nothing_sent()
        self.assertFalse([r for r in self.saved("spend.json") or [] if r["amount"]])

    def test_not_without_the_makers_word(self):
        self.refused("production_approved")
        self.put("production.json", json.dumps({"budgets": {"gemini_usd": 5}}))
        self.refused("production_approved")

    def test_not_without_a_budget_in_the_routes_own_unit(self):
        self.allow()
        self.refused("no budget for gemini_usd")
        self.allow(budgets={"fal_usd": 50, "runway_credits": 500})      # other providers' money is not Gemini's
        self.refused("no budget for gemini_usd")
        self.allow(budgets={"gemini_usd": 0.04})
        self.refused("past its budget of 0.04")

    def test_not_without_a_price(self):
        self.choose(overrides={"video:A03": "fal:seedance-2.5-reference"})
        self.local()
        self.allow(budgets={"fal_usd": 50})
        self.refused("no price is known for fal:seedance-2.5-reference", "video:A03")

    def test_not_without_a_key(self):
        self.allow(budgets={"gemini_usd": 5})
        self.refused("GEMINI_API_KEY", keys={"gemini_key": ""})
        self.choose(image_model="fal:flux-3.1")
        self.allow(budgets={"fal_usd": 5})
        self.refused("FAL_KEY", keys={"fal_key": ""})

    def test_not_while_shot_lengths_are_guesses(self):
        (self.work / "voice" / "voice.json").unlink()
        self.film.POEM.append((17, [("17a", "列缺霹雳，", "Lightning split the sky.", "列缺霹雳，")]))
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.assertTrue(self.plan().estimated)
        self.local("image")
        self.refused("shot lengths are still estimates", "video:A01")

    def test_dollars_have_one_ceiling_across_providers(self):
        self.choose(image_model="gemini:gemini-nano-banana-3", overrides={"image:A06": "fal:flux-3.1"})
        self.http.on("POST", FAL_QUEUE, fal_job())
        self.allow(budgets={"gemini_usd": 5, "fal_usd": 5}, budget_usd=0.06)
        self.assertEqual(self.run_("image:A01")["image:A01"]["state"], "succeeded")
        self.assertEqual(self.spend()["image:A01"]["amount"], IMAGE_PRICE)     # what the tokens came to, not the estimate
        row = self.run_("image:A06")["image:A06"]    # 0.039 spent with Gemini; fal's 0.03 would pass 0.06
        self.assertIn("past budget_usd of 0.06", row["error"])
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("missing", 1))
        self.allow(budgets={"gemini_usd": 5, "fal_usd": 5, "runway_credits": 1}, budget_usd=0.07)
        self.assertEqual(self.run_("image:A06")["image:A06"]["state"], "running")
        self.assertEqual(self.do("status") and self.engine().journal.ledger.totals(), {"gemini_usd": IMAGE_PRICE, "fal_usd": 0.03})

    def test_one_new_request_at_a_time_unless_told(self):
        self.allow(budgets={"gemini_usd": 5})
        rows = self.run_("image")
        self.assertEqual(len(self.http.sent("POST")), 1)
        self.assertEqual(rows["image:REF_libai"]["state"], "succeeded")
        self.assertEqual({rows[k]["state"] for k in ("image:A01", "image:A05", "image:A06")}, {"ready"})
        self.assertEqual(rows["image:A05b"]["state"], "blocked")
        rows = self.run_("image", max_new_jobs=3)
        self.assertEqual(len(self.http.sent("POST")), 4)
        self.assertEqual([k for k, r in rows.items() if r["state"] == "succeeded"], ["image:A01", "image:A02", "image:A02b"])
        self.assertEqual(rows["image:REF_libai"]["state"], "cached")
        self.run_("image", max_new_jobs=0)
        self.assertEqual(len(self.http.sent("POST")), 4)
        with self.assertRaises(FilmError):
            self.run_("pictures")

    def test_unattended_refuses_what_needs_a_person_before_anything_is_sent(self):
        self.choose(image_model="gemini:gemini-nano-banana-3", execution_mode="unattended",
                    overrides={"video:A01": "runway:seedance-2.5"})
        self.allow(budgets={"gemini_usd": 5, "runway_credits": 500}, prices={"runway:seedance-2.5": {"per_second": 12, **QUOTE}})
        self.refused("unattended", "image", "video", whole=True)
        self.refused("runway:seedance-2.5", "*", whole=True)                 # everything: the handoff and the local steps
        self.refused("unattended", "image:A01", whole=True, handoff=True)    # nor may an API request be handed off
        self.assertEqual(self.run_("image:REF_libai")["image:REF_libai"]["state"], "succeeded")    # API work alone runs
        self.assertEqual(len(self.http.sent("POST")), 1)


# ------------------------------------------------------------------------------------------------ Gemini
class GeminiRoutes(Studio):
    def test_a_picture(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        jpeg = picture("portrait", (1024, 1024), "JPEG")
        self.http.on("POST", ":generateContent$", gemini_picture(jpeg, "image/jpeg"), gemini_picture())
        self.put("stills/REF_libai.png", picture("made some other way"))
        row = self.run_("image:REF_libai")["image:REF_libai"]
        self.assertEqual((row["state"], row["file"]), ("succeeded", "stills/REF_libai.png"))
        call = self.http.calls[0]
        self.assertEqual(call["url"], f"{GEMINI}/v1beta/models/gemini-nano-banana-3:generateContent")
        self.assertEqual(call["headers"]["x-goog-api-key"], "g-key")
        self.assertEqual(call["payload"]["generationConfig"], {"responseModalities": ["TEXT", "IMAGE"],
                                                               "imageConfig": {"aspectRatio": "1:1", "imageSize": "1K"}})
        self.assertEqual(call["payload"]["contents"][0]["parts"], [{"text": self.plan().request("image:REF_libai").prompt}])
        # kept as it came; in its place as the PNG the steps read; what was there before set aside, not deleted
        self.assertEqual((self.work / row["original"]).read_bytes(), jpeg)
        self.assertTrue(row["original"].startswith("journal/media/image-REF_libai.") and row["original"].endswith(".jpg"))
        self.assertEqual(probe(self.work / "stills/REF_libai.png", "image")["format"], "png")
        self.assertEqual((self.work / "stills/old/REF_libai.1.png").read_bytes(), picture("made some other way"))
        record = self.saved("accepted.json")["image:REF_libai"]
        self.assertEqual((record["reported_model"], record["requested_route"], record["reported_revision"], record["replaced"]),
                         ("gemini-nano-banana-3-001", "gemini:gemini-nano-banana-3", None, "stills/old/REF_libai.1.png"))
        self.assertEqual(record["original"]["sha256"], file_hash(self.work / row["original"]))
        spent = self.spend()["image:REF_libai"]
        self.assertEqual((spent["unit"], spent["amount"], spent["state"], spent["confirmed"], spent["price_is_estimate"]),
                         ("gemini_usd", IMAGE_PRICE, "accepted", False, True))

        self.run_("image:A02")                       # the lead: made from the portrait
        parts = self.http.calls[1]["payload"]["contents"][0]["parts"]
        self.assertEqual(parts[0], {"text": "Reference image 1 (REF_libai):"})
        self.assertEqual(parts[1], {"inlineData": {"mimeType": "image/png", "data": b64((self.work / "stills/REF_libai.png").read_bytes())}})
        self.assertEqual(self.http.calls[1]["payload"]["generationConfig"]["imageConfig"]["aspectRatio"], "16:9")
        with Image.open(self.work / "stills/A02.png") as im:
            self.assertEqual(im.size, (1376, 768))   # near enough 16:9: as it came
        self.assertEqual({r["state"] for r in self.run_("image:REF_libai", "image:A02").values()}, {"cached"})
        self.assertEqual(len(self.http.calls), 2)

    def test_a_picture_of_another_shape_is_cut_to_the_films(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture(picture("square", (1024, 1024), "WEBP"), "image/webp"))
        row = self.run_("image:A01")["image:A01"]
        self.assertTrue(row["original"].endswith(".webp"))
        with Image.open(self.work / "stills/A01.png") as im:
            self.assertEqual((im.format, im.size), ("PNG", (1024, 576)))
        self.assertEqual(self.saved("accepted.json")["image:A01"]["written"], {"as": "png", "size": [1024, 576], "cropped": True})

    def test_what_the_model_drew_while_thinking_is_not_the_picture(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        sketch, final = picture("a first try", (1344, 756)), picture("the picture", (1344, 756))
        self.http.on("POST", ":generateContent$", ok({"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "Composing the shot.", "thought": True},
            {"inlineData": {"mimeType": "image/png", "data": b64(sketch)}, "thought": True},
            {"text": "Here it is."},
            {"inlineData": {"mimeType": "image/png", "data": b64(final)}, "thoughtSignature": "c2ln"}]}}],
            "usageMetadata": IMAGE_USAGE}))
        row = self.run_("image:A01")["image:A01"]
        self.assertEqual(row["state"], "succeeded")
        self.assertEqual((self.work / row["original"]).read_bytes(), final)
        self.assertEqual(len(list((self.work / "journal/media").glob("image-A01.*"))), 1)

    def test_an_answer_that_is_no_picture_is_not_asked_for_again(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", ok({"candidates": [{"finishReason": "IMAGE_SAFETY", "content": {"parts": [{"text": "I cannot draw that."}]}}]}))
        row = self.run_("image:A01")["image:A01"]
        self.assertEqual(row["state"], "outcome_unknown")
        self.assertIn("held no generated media (IMAGE_SAFETY)", row["error"])
        rows = self.run_("image:A01")                # asked once; whether it was charged is for the person to settle
        self.assertEqual(rows["image:A01"]["state"], "outcome_unknown")
        self.assertIn("reconcile", rows["image:A01"]["next"])
        self.assertEqual(len(self.http.calls), 1)
        self.assertEqual(self.spend()["image:A01"]["state"], "reserved")

    def test_an_answer_that_was_saved_is_taken_in_later_and_never_asked_for_again(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture())
        with mock.patch.object(Journal, "complete", side_effect=OSError("No space left on device")):
            with self.assertRaises(OSError):         # the picture arrived and was saved - and there the command dies
                self.run_("image:A01")
        attempt = self.job_of("image:A01")
        self.assertEqual(self.saved("attempts.json")[attempt]["state"], "submitting")
        self.assertEqual(len(list((self.work / "journal/media").glob("image-A01.*.png"))), 1)
        self.assertFalse((self.work / "stills/A01.png").exists())
        row = self.run_("image:A01")["image:A01"]
        self.assertEqual((row["state"], row["file"]), ("succeeded", "stills/A01.png"))
        self.assertEqual(len(self.http.calls), 1)
        self.assertEqual((self.spend()["image:A01"]["state"], self.spend()["image:A01"]["amount"]), ("accepted", IMAGE_PRICE))

    def test_a_saved_answer_is_taken_in_even_when_the_request_has_changed_since(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture())
        with mock.patch.object(Journal, "complete", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):         # paid for, saved - and there the command ends
                self.run_("image:A01")
        attempt, asked = self.job_of("image:A01"), self.film.SHOTS["act1"][0]["still"]
        self.film.SHOTS["act1"][0]["still"] += " At first light."      # the prompt is changed before the next run
        stray, = self.do("strays")                  # no row of the film shows the attempt now; what settles it is on this machine
        self.assertEqual((stray["attempt_id"], stray["state"], stray["why"]), (attempt, "outcome_unknown", "an attempt at an earlier form of this request"))
        self.assertEqual(stray["next"], "its answer is saved on this machine; it is taken in, and nothing is sent, by: "
                                        f"python -m studio.produce resume {planning._film_arg(self.film)} --job {attempt}")
        with self.assertRaises(FilmError) as caught:
            self.do("reconcile", attempt, failed=True)
        self.assertIn("this attempt's result is saved on this machine and only waits to be taken in", str(caught.exception))
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.spend()["image:A01"]["state"]), ("submitting", "reserved"))
        row = self.run_("image:A01", max_new_jobs=0)["image:A01"]      # run takes it in before anything else
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.spend()["image:A01"]["state"], self.do("strays")),
                         ("succeeded", "accepted", []))
        self.assertEqual((row["state"], len(self.http.sent("POST")), (self.work / "stills/A01.png").exists()), ("ready", 1, False))
        self.film.SHOTS["act1"][0]["still"] = asked                    # the film comes back to what was asked: it is there
        row = self.run_("image:A01")["image:A01"]
        self.assertEqual(((self.work / "stills/A01.png").is_file(), self.states()["image:A01"], len(self.http.sent("POST"))),
                         (True, "accepted", 1))

    def test_an_answer_the_studio_cannot_read_is_kept_and_read_again_without_asking(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        answer = gemini_picture()(None)
        self.http.on("POST", ":generateContent$", answer)
        with mock.patch.object(Adapters, "_content_output", side_effect=KeyError("candidates")):   # a reader with a fault
            row = self.run_("image:A01")["image:A01"]
        attempt = self.job_of("image:A01")
        self.assertIn(f"could not be read (KeyError: 'candidates'); the answer is kept as journal/answers/{attempt}.json",
                      row["error"])
        self.assertEqual((row["state"], row["kept_answer"]), ("outcome_unknown", f"journal/answers/{attempt}.json"))
        self.assertEqual((self.work / f"journal/answers/{attempt}.json").read_bytes(), answer.content)   # as it came
        self.assertEqual((self.states()["image:A01"], self.spend()["image:A01"]["state"]), ("outcome_unknown", "reserved"))
        row = self.run_("image:A01")["image:A01"]    # the reader put right: the kept answer is read; nothing is asked
        self.assertEqual((row["state"], row["file"]), ("succeeded", "stills/A01.png"))
        self.assertEqual(len(self.http.calls), 1)
        self.assertEqual((self.spend()["image:A01"]["state"], self.spend()["image:A01"]["amount"]), ("accepted", IMAGE_PRICE))

    def test_two_pictures_where_one_was_asked_for_are_kept_for_the_maker_to_choose_from(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        one, two = picture("one", (1344, 756)), picture("two", (1344, 756))
        self.http.on("POST", ":generateContent$", ok({"candidates": [{"content": {"parts": [
            {"inlineData": {"mimeType": "image/png", "data": b64(one)}},
            {"inlineData": {"mimeType": "image/png", "data": b64(two)}}]}}]}))
        self.assertIn("several results where one was asked for", self.run_("image:A01")["image:A01"]["error"])
        attempt = self.job_of("image:A01")
        row = self.run_("image:A01")["image:A01"]    # read again, and still two: the studio does not choose
        self.assertEqual((row["state"], row["kept_answer"]), ("outcome_unknown", f"journal/answers/{attempt}.json"))
        self.assertIn("still cannot be read (Gemini returned several results", row["error"])
        self.assertIn(f"import {planning._film_arg(self.film)} --job {attempt} --file FILE", row["next"])
        kept = json.loads((self.work / f"journal/answers/{attempt}.json").read_text())
        chosen = self.put("incoming/chosen.png", base64.b64decode(kept["candidates"][0]["content"]["parts"][1]["inlineData"]["data"]))
        done = self.do("import_asset", attempt, chosen)
        self.assertEqual((done["state"], done["file"]), ("succeeded", "stills/A01.png"))
        self.assertEqual((self.work / done["original"]).read_bytes(), two)
        self.assertEqual((self.states()["image:A01"], self.spend()["image:A01"]["state"]), ("accepted", "accepted"))
        self.assertEqual(len(self.http.calls), 1)

    def test_voices(self):
        self.choose(speech_model="gemini:gemini-3.8-flash-tts", voices={"libai": "Charon", "friend": "Fenrir"})
        self.allow(budgets={"gemini_usd": 5})
        pcm = bytes(48000)                           # a second of raw 16-bit sound, as the voices come
        answer = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": b64(pcm)}}]}}],
                  "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 25}, "modelVersion": "gemini-3.8-flash-tts"}
        wav = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/wav", "data": b64(tone(1.5, 44100, 2).read_bytes())}}]}}]}
        self.http.on("POST", ":generateContent$", ok(answer), ok(answer), ok(wav))
        rows = self.run_("speech", max_new_jobs=3)
        self.assertEqual([r["state"] for r in rows.values()], ["succeeded", "succeeded", "succeeded", "ready"])
        first = self.http.calls[0]
        self.assertEqual(first["url"], f"{GEMINI}/v1beta/models/gemini-3.8-flash-tts:generateContent")
        self.assertEqual(first["payload"]["contents"][0]["parts"],
                         [{"text": "海客谈营洲，烟涛微茫信难求；", "speechMetadata": {"style": self.film.DELIVERY["default"]}}])
        self.assertEqual(first["payload"]["generationConfig"],
                         {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}}})
        self.assertEqual(self.http.calls[2]["payload"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"], "Fenrir")
        for name in ("u01_t0", "friend_t0"):         # whatever came, the take is what studio.voicecheck reads
            media = probe(self.work / f"voice/raw/{name}.wav", "speech")
            self.assertEqual((media["format"], media["codec"], media["sample_rate"], media["channels"]), ("wav", "pcm_s16le", 24000, 1))
        self.assertEqual(probe(self.work / "voice/raw/u01_t0.wav", "speech")["duration"], 1.0)
        written = {k: v["written"] for k, v in self.saved("accepted.json").items()}
        self.assertEqual(written["speech:u01_t0"], {"as": "it came"})
        self.assertEqual(written["speech:friend_t0"], {"as": "wav", "sample_rate": 24000, "channels": 1})
        self.assertEqual(self.spend()["speech:u01_t0"]["amount"], round((40 * 0.5 + 25 * 9.0) / 1e6, 8))
        self.assertEqual(self.spend()["speech:friend_t0"]["amount"], 0.03)   # no token count came back: the estimate stands

    def test_music_as_a_clip_and_as_a_song(self):
        self.choose(music_model="gemini:lyria-3-pro-preview", overrides={"music:M1": "gemini:lyria-3-clip-preview"})
        self.allow(budgets={"gemini_usd": 5})
        mp3 = tone(30, 44100, 2, "mp3").read_bytes()
        half = len(mp3) // 2
        chunk = lambda raw, **more: "data: " + json.dumps(
            {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/mpeg", "data": b64(raw)}}]}}], **more})
        stream = "\n\n".join([chunk(mp3[:half]), chunk(mp3[half:], usageMetadata={"promptTokenCount": 30}), "data: [DONE]", ""])
        self.http.on("POST", ":streamGenerateContent", data(stream.encode(), "text/event-stream"))
        song = lambda seconds: ok({"id": "int-9", "status": "completed", "model": "lyria-3-pro-preview", "steps": [
            {"type": "thought"}, {"type": "model_output", "content": [
                {"type": "text", "text": "A heroic cue."},
                {"type": "audio", "mime_type": "audio/mpeg", "data": b64(tone(seconds, 44100, 2, "mp3").read_bytes())}]}]})
        self.http.on("POST", "/v1beta/interactions$", song(20), song(36))

        row = self.run_("music:M1_s1")["music:M1_s1"]
        self.assertEqual(row["state"], "succeeded")
        call = self.http.calls[0]
        self.assertEqual(call["url"], f"{GEMINI}/v1beta/models/lyria-3-clip-preview:streamGenerateContent?alt=sse")
        self.assertEqual(call["payload"], {"contents": [{"role": "user", "parts": [
            {"text": "guqin solo, xiao flute, sparse. Tempo 56 BPM, in D minor. Instrumental only, no vocals."}]}]})
        self.assertEqual((self.work / row["original"]).read_bytes(), mp3)          # the stream's pieces, joined
        take = probe(self.work / "score/takes/M1_s1.wav", "music")
        self.assertEqual((take["format"], take["codec"]), ("wav", "pcm_s24le"))
        self.assertAlmostEqual(take["duration"], 30, delta=0.2)

        row = self.run_("music:M2_s1")["music:M2_s1"]   # twenty seconds for a cue of thirty-three
        self.assertEqual(row["state"], "failed")
        self.assertIn("the cue needs 33.0 s", row["error"])
        call = self.http.calls[1]
        self.assertEqual((call["url"], call["headers"]["Api-Revision"]), (f"{GEMINI}/v1beta/interactions", "2026-05-20"))
        self.assertEqual(call["payload"], {"model": "lyria-3-pro-preview", "input": "heroic Chinese orchestra, dizi, drums. Tempo 72 BPM, "
                                           "in D major. Instrumental only, no vocals. About 36 seconds long."})
        self.assertFalse((self.work / "score/takes/M2_s1.wav").exists())
        self.assertEqual(len(list((self.work / "journal/media").glob("music-M2_s1.*.mp3"))), 1)    # kept all the same
        self.assertEqual((self.spend()["music:M2_s1"]["state"], self.spend()["music:M2_s1"]["amount"]), ("failed", 0.08))
        again = self.run_("music:M2_s1")["music:M2_s1"]
        self.assertEqual(again["state"], "failed")
        self.assertIn("PRODUCTION['takes']['music:M2_s1'] = 2", again["next"])
        self.assertEqual(len(self.http.calls), 2)       # a failure is not tried again by itself

        self.choose(music_model="gemini:lyria-3-pro-preview", overrides={"music:M1": "gemini:lyria-3-clip-preview"},
                    takes={"music:M2_s1": 2})
        row = self.run_("music:M2_s1")["music:M2_s1"]
        self.assertEqual((row["state"], len(self.http.calls)), ("succeeded", 3))
        self.assertAlmostEqual(probe(self.work / "score/takes/M2_s1.wav", "music")["duration"], 36, delta=0.2)
        self.assertEqual(self.saved("accepted.json")["music:M2_s1"]["source_job_id"], "int-9")
        self.assertEqual(self.states()["music:M1_s1"], "accepted")

    def test_a_song_that_is_not_there_at_once_is_asked_after(self):
        self.choose(music_model="gemini:lyria-3-pro-preview")
        self.allow(budgets={"gemini_usd": 5})
        mp3 = tone(40, 44100, 2, "mp3").read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({"id": "int-1", "status": "in_progress"}), ok({"id": "int-2", "status": "completed"}))
        self.http.on("GET", "/v1beta/interactions/int-1$", ok({"id": "int-1", "status": "requires_action"}),
                     ok({"id": "int-1", "status": "completed", "steps": [{"type": "model_output", "content": [
                         {"type": "audio", "mime_type": "audio/mpeg", "data": b64(mp3)}]}]}))
        self.http.on("GET", "/v1beta/interactions/int-2$", ok({"id": "int-2", "status": "failed", "error": {"message": "blocked"}}))
        self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "running")
        row = self.run_("music:M1_s1")["music:M1_s1"]      # a word the studio cannot read: not a failure, not a result
        self.assertEqual(row["state"], "running")
        self.assertIn("'requires_action'", row["error"])
        self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "succeeded")
        self.assertEqual(self.run_("music:M2_s1")["music:M2_s1"]["state"], "running")    # over, without music
        row = self.run_("music:M2_s1")["music:M2_s1"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("ended without a result: failed (blocked)", row["error"])
        self.assertEqual(len(self.http.sent("POST")), 2)

    def test_the_song_model_google_names_now_is_asked_for_the_same_way(self):
        self.choose(music_model="gemini:lyria-3.5")
        self.allow(budgets={"gemini_usd": 5})
        mp3 = tone(40, 44100, 2, "mp3").read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({"id": "int-5", "status": "completed", "model": "lyria-3.5", "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": "[Intro]"},
                                                 {"type": "audio", "mime_type": "audio/mpeg", "data": b64(mp3)}]}]}))
        self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "succeeded")
        call = self.http.calls[0]
        self.assertEqual((call["url"], call["headers"]["Api-Revision"], call["payload"]["model"]),
                         (f"{GEMINI}/v1beta/interactions", "2026-05-20", "lyria-3.5"))
        record = self.saved("accepted.json")["music:M1_s1"]
        self.assertEqual((record["requested_route"], record["reported_model"]), ("gemini:lyria-3.5", "lyria-3.5"))
        self.assertEqual(self.spend()["music:M1_s1"]["amount"], 0.08)
        self.assertEqual(planning.credit_rows(self.film)[2], "Lyria 3.5")

    def test_a_clip_from_one_starting_picture(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        self.allow(budgets={"gemini_usd": 5})
        self.local()
        usage = {"total_input_tokens": 1000, "total_output_tokens": 34752, "output_tokens_by_modality": [{"modality": "video", "tokens": 34752}]}
        film_clip = clip(6, (1280, 720), 30, sound=True).read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({"id": "int-1", "status": "in_progress"}), ok({"id": "int-2", "status": "queued"}))
        self.http.on("GET", "/v1beta/interactions/int-1$", ok({"id": "int-1", "status": "in_progress"}),
                     ok({"id": "int-1", "status": "completed", "model": "gemini-omni-1.2-flash", "usage": usage,
                         "outputs": [{"type": "video", "mime_type": "video/mp4", "uri": f"{GEMINI}/v1beta/files/abc:download?alt=media"}]}))
        self.http.on("GET", "/v1beta/files/abc", data(film_clip, "video/mp4"))
        self.http.on("GET", "/v1beta/interactions/int-2$", ok({"id": "int-2", "status": "completed", "output_video": {
            "mime_type": "video/mp4", "uri": "https://storage.example.test/signed/clip.mp4?sig=1"}}))
        self.http.on("GET", "storage.example.test", data(film_clip, "video/mp4"))

        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        body = self.http.calls[0]["payload"]
        self.assertEqual(body["input"], [{"type": "image", "mime_type": "image/png", "data": b64((self.work / "stills/A01.png").read_bytes())},
                                         {"type": "text", "text": self.plan().request("video:A01").prompt}])
        self.assertEqual({k: v for k, v in body.items() if k != "input"}, {
            "model": "gemini-omni-1.2-flash", "background": False, "store": True, "stream": False,
            "response_format": {"type": "video", "aspect_ratio": "16:9", "duration": "6s", "resolution": "720p"}})
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # still being made
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)                               # asked after twice, sent once
        slot = probe(self.work / "clips/A01.mp4", "video")
        self.assertEqual((slot["width"], slot["height"], slot["fps"], slot["has_audio"], slot["codec"]), (320, 180, 24.0, False, "h264"))
        self.assertGreaterEqual(slot["duration"], 5.0)
        self.assertEqual((self.work / row["original"]).read_bytes(), film_clip)
        self.assertEqual(self.spend()["video:A01"]["amount"], round((1000 * 1.5 + 34752 * 12.0) / 1e6, 8))

        self.run_("video:A02")
        self.assertEqual(self.run_("video:A02")["video:A02"]["state"], "succeeded")
        self.assertEqual(len(self.http.calls[-3]["payload"]["input"]), 2)              # the first picture only, and the prompt
        for call in self.http.calls:    # the key goes to Gemini's own host and nowhere else, and is never followed away
            own = call["url"].startswith(GEMINI + "/")
            self.assertEqual("x-goog-api-key" in call["headers"], own, call["url"])
            self.assertEqual(call["follow"], not own)
        self.assertEqual(self.http.sent("GET", "storage.example.test")[0]["headers"], {})

    def test_a_clip_that_comes_with_the_answer_is_taken_from_it(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        self.allow(budgets={"gemini_usd": 5})
        self.local()
        film_clip = clip(6, (1280, 720), 30, sound=True).read_bytes()
        sent_along = clip(4, (640, 360), 30).read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({     # the answer as Google's guide gives it for REST
            "steps": [{"type": "user_input", "content": [{"type": "video", "mime_type": "video/mp4", "data": b64(sent_along)},
                                                         {"type": "text", "text": "..."}]},
                      {"type": "thought", "content": [{"text": "...", "type": "thought"}]},
                      {"type": "model_output", "content": [{"type": "video", "mime_type": "video/mp4", "data": b64(film_clip)}]}],
            "id": "v1_abc", "status": "completed", "model": "gemini-omni-1.2-flash", "object": "interaction"}))
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], row["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual((self.work / row["original"]).read_bytes(), film_clip)     # what was made, not what was sent
        self.assertEqual(len(self.http.calls), 1)                                   # and not fetched a second time
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual((record["source_job_id"], record["reported_model"]), ("v1_abc", "gemini-omni-1.2-flash"))


# ------------------------------------------------------------------------------------------------ fal
class FalRoutes(Studio):
    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()
        self.returned = clip(6, (640, 360), 30, sound=True).read_bytes()
        self.http.on("GET", "v3.fal.media", data(self.returned, "video/mp4"))
        self.http.on("GET", f"{FAL_JOB}r\\d+$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))

    def test_a_clip_through_the_queue(self):
        self.http.on("POST", FAL_QUEUE, fal_job(1), fal_job(2))
        waits = lambda word: Response(202, {"Content-Type": "application/json"}, json.dumps({"status": word}).encode())
        self.http.on("GET", f"{FAL_JOB}r1/status$", waits("IN_QUEUE"), waits("IN_PROGRESS"), ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r2/status$", ok({"status": "COMPLETED"}))
        self.put("clips/A01.mp4", clip(5))           # a clip the local step made before the shot was given to fal
        waiting = {r["request_id"]: r for r in self.do("status")}["video:A01"]
        self.assertEqual((waiting["state"], waiting["estimate"], waiting["unit"]), ("missing", 2.838, "fal_usd"))
        self.assertIn("kept in old/", waiting["in_place"])
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "running")
        sent = self.http.calls[0]
        self.assertEqual(sent["url"], f"https://{FAL_QUEUE}/bytedance/seedance-2.5/us/image-to-video")
        self.assertEqual(sent["headers"]["Authorization"], "Key f-key")
        still = "data:image/png;base64," + b64((self.work / "stills/A01.png").read_bytes())
        self.assertEqual(sent["payload"], {"prompt": self.plan().request("video:A01").prompt, "duration": "6",
                                           "resolution": "720p", "generate_audio": False, "image_url": still})
        self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]), ("submitted", 2.838))
        job = self.saved("attempts.json")[row["attempt_id"]]
        self.assertEqual((job["ticket"]["id"], job["ticket"]["provider"], job["execution"]), ("r1", "fal", "api"))

        for _ in range(2):                          # queued, then being made: asked after, never sent again
            self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], row["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual(len(self.http.sent("POST")), 1)
        self.assertEqual((self.work / row["original"]).read_bytes(), self.returned)
        slot = probe(self.work / "clips/A01.mp4", "video")
        self.assertEqual((slot["width"], slot["height"], slot["fps"], slot["has_audio"], slot["duration"]), (320, 180, 24.0, False, 6.0))
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual((record["source_job_id"], record["written"]["fps"], record["replaced"]), ("r1", 24, "clips/old/A01.1.mp4"))
        self.assertEqual((self.work / "clips/old/A01.1.mp4").read_bytes(), clip(5).read_bytes())   # set aside, not deleted
        self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["confirmed"]), ("accepted", False))

        self.run_("video:A02")                       # a shot that ends on a second picture
        sent = self.http.sent("POST")[1]["payload"]
        self.assertEqual(sent["image_url"], "data:image/png;base64," + b64((self.work / "stills/A02.png").read_bytes()))
        self.assertEqual(sent["end_image_url"], "data:image/png;base64," + b64((self.work / "stills/A02b.png").read_bytes()))
        self.assertEqual(self.run_("video:A02")["video:A02"]["state"], "succeeded")
        for call in self.http.calls:                # fal's key to fal's queue only; the result's address is its own pass
            self.assertEqual("Authorization" in call["headers"], call["url"].startswith(f"https://{FAL_QUEUE}/"), call["url"])
            self.assertNotIn("x-goog-api-key", call["headers"])
        self.assertTrue(all(c["follow"] for c in self.http.sent("GET", "v3.fal.media")))
        self.assertEqual({k: v for k, v in self.states().items() if v != "accepted"},
                         {k: "missing" for k in ("video:A04", "video:A05", "video:A06")})

    def test_an_attempt_under_way_is_never_started_a_second_time(self):
        self.http.on("POST", FAL_QUEUE, fal_job(1), fal_job(2))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        with lock(self.film.SLUG):                  # run would ask after it; whoever starts it instead is refused
            engine = self.engine()
            assets, _ = engine.journal.survey()
            request = engine.plan.request("video:A01")
            with self.assertRaises(FilmError) as caught:
                engine._start(request, engine.plan.routes[request.route], assets, False)
        self.assertIn("already running", str(caught.exception))
        self.assertEqual(len(self.http.sent("POST")), 1)
        self.assertEqual((self.states()["video:A01"], self.spend()["video:A01"]["state"]), ("running", "submitted"))

    def test_a_submission_without_an_answer_is_never_repeated(self):
        self.http.on("POST", FAL_QUEUE, Unreachable("no answer from queue.fal.run: TimeoutError"), fal_job(7))
        self.http.on("GET", f"{FAL_JOB}r7/status$", ok({"status": "COMPLETED"}))
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], row["error"]), ("outcome_unknown", "no answer from queue.fal.run: TimeoutError"))
        self.assertEqual((self.states()["video:A01"], self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]),
                         ("outcome_unknown", "reserved", 2.838))
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "outcome_unknown")
        self.assertIn("reconcile", row["next"])
        self.assertEqual(len(self.http.sent("POST")), 1)
        with self.assertRaises(FilmError):
            self.do("resume", row["attempt_id"])
        with self.assertRaises(FilmError):          # the provider's record is fal's, or it is not this request's
            self.do("reconcile", row["attempt_id"], ticket={"provider": "gemini", "id": "x"})
        with self.assertRaises(FilmError):
            self.do("reconcile", row["attempt_id"])
        # the provider's own record shows the job after all
        ticket = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}
        self.assertEqual(self.do("reconcile", row["attempt_id"], ticket=ticket)["state"], "running")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_an_answer_without_a_job_is_kept_and_settled_from_fals_own_record(self):
        self.http.on("POST", FAL_QUEUE, ok({"detail": "accepted"}))
        self.http.on("GET", f"{FAL_JOB}r7/status$", ok({"status": "COMPLETED"}))
        said = self.run_("video:A01")["video:A01"]["error"]
        attempt = self.job_of("video:A01")
        self.assertIn(f"gave no job id; the answer is kept as journal/answers/{attempt}.json", said)
        self.assertEqual(json.loads((self.work / f"journal/answers/{attempt}.json").read_text()), {"detail": "accepted"})
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("outcome_unknown", 1))
        ticket = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}
        self.assertEqual(self.do("reconcile", attempt, ticket=ticket)["state"], "running")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_an_unanswered_submission_settled_as_failed(self):
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"), fal_job(3))
        self.assertIn("HTTP 502", self.run_("video:A01")["video:A01"]["error"])
        attempt = self.job_of("video:A01")
        self.assertEqual(self.states()["video:A01"], "outcome_unknown")
        self.assertEqual(self.do("reconcile", attempt, failed=True, amount=0)["state"], "failed")
        spent = self.spend()["video:A01"]
        self.assertEqual((spent["state"], spent["amount"], spent["confirmed"]), ("failed", 0, True))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "failed")
        self.assertEqual(len(self.http.sent("POST")), 1)
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]}, takes={"video:A01": 2})
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # a new take is a new request
        self.assertEqual(len(self.http.sent("POST")), 2)
        self.assertEqual(len(self.saved("attempts.json")), 2)

    def test_a_refused_request_owes_nothing_and_may_be_sent_again(self):
        self.http.on("POST", FAL_QUEUE, Response(422, {}, json.dumps({"detail": "duration must be 4 to 30"}).encode()), fal_job(4))
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "rejected")
        self.assertIn("duration must be 4 to 30", row["error"])
        rows = {r["request_id"]: r for r in self.do("status")}
        self.assertEqual((rows["video:A01"]["state"], rows["video:A01"]["estimate"]), ("rejected", 2.838))
        self.assertIn("duration must be 4 to 30", rows["video:A01"]["last_error"])   # why, for whoever puts it right
        self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]), ("rejected", 0))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        self.assertEqual(len(self.http.sent("POST")), 2)
        job = self.saved("attempts.json")[self.job_of("video:A01")]
        self.assertEqual(len(job["rejections"]), 1)
        self.assertEqual(self.spend()["video:A01"]["amount"], 2.838)

    def test_a_job_that_failed_needs_a_new_take(self):
        self.http.on("POST", FAL_QUEUE, fal_job(5))
        self.http.on("GET", f"{FAL_JOB}r5/status$", ok({"status": "FAILED", "error": "content policy"}))
        self.run_("video:A01")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("content policy", row["error"])
        row = self.run_("video:A01")["video:A01"]
        self.assertIn("PRODUCTION['takes']['video:A01'] = 2", row["next"])
        self.assertEqual(len(self.http.sent("POST")), 1)
        self.assertEqual(self.states()["video:A02"], "missing")     # the shots beside it are not held up

    def test_a_job_that_ends_in_an_error_has_failed(self):
        self.http.on("POST", FAL_QUEUE, fal_job(5))
        self.http.on("GET", f"{FAL_JOB}r5/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r5$", Response(422, {}, json.dumps({"detail": [{"type": "content_policy_violation"}]}).encode()))
        self.run_("video:A01")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("content_policy_violation", row["error"])
        self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]), ("failed", 2.838))
        self.do("reconcile", row["attempt_id"], failed=True, amount=0)      # fal's own record shows no charge
        self.assertEqual((self.spend()["video:A01"]["amount"], self.spend()["video:A01"]["confirmed"]), (0, True))

    def test_an_error_without_a_word_of_why_is_not_a_failure(self):
        self.http.on("POST", FAL_QUEUE, fal_job(5))
        self.http.on("GET", f"{FAL_JOB}r5/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r5$", Response(400, {}, b""), Response(422, {"Content-Type": "text/html"}, b"<html></html>"),
                     ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.run_("video:A01")
        for code in (400, 422):                     # something between here and fal, by the look of it: fal says why
            row = self.run_("video:A01")["video:A01"]
            self.assertEqual((row["state"], self.spend()["video:A01"]["state"]), ("running", "submitted"))
            self.assertIn(f"HTTP {code}", row["error"])
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_the_job_is_the_one_fals_request_id_names_whatever_else_the_answer_says(self):
        for n, more in ((1, {"id": 17}), (2, {"id": None}), (4, {"provider": "bytedance", "status": "IN_QUEUE"})):
            request, ticket = f"video:A0{n}", json.loads(fal_job(n).content)
            self.http.on("POST", FAL_QUEUE, ok({**ticket, **more}))
            self.http.on("GET", f"{FAL_JOB}r{n}/status$", ok({"status": "COMPLETED"}))
            self.assertEqual(self.run_(request)[request]["state"], "running")
            self.assertEqual(self.saved("attempts.json")[self.job_of(request)]["ticket"], {"provider": "fal", "id": f"r{n}", **ticket})
            self.assertEqual(self.run_(request)[request]["state"], "succeeded")     # and it can be asked after
        self.assertFalse((self.work / "journal/answers").exists())

    def test_a_word_the_studio_does_not_know_is_not_a_failure(self):
        self.http.on("POST", FAL_QUEUE, fal_job(5))
        self.http.on("GET", f"{FAL_JOB}r5/status$", ok({"status": "PAUSED"}), Response(503, {}, b"busy"), ok({"status": "COMPLETED"}))
        self.run_("video:A01")
        for needle in ("'PAUSED'", "HTTP 503 when asked after the job"):
            row = self.run_("video:A01")["video:A01"]
            self.assertEqual(row["state"], "running")
            self.assertIn(needle, row["error"])
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_a_status_that_cannot_be_read_just_now_holds_nothing_up(self):
        self.http.on("POST", FAL_QUEUE, fal_job(6), fal_job(2))
        self.http.on("GET", f"{FAL_JOB}r6/status$", Unreachable("no answer"), ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r2/status$", ok({"status": "IN_QUEUE"}))
        self.run_("video:A01")
        rows = self.run_("video:A01", "video:A02")
        self.assertEqual((rows["video:A01"]["state"], rows["video:A01"]["error"]), ("running", "no answer"))
        self.assertEqual(rows["video:A02"]["state"], "running")     # the next request was still started
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")

    def test_a_result_saved_but_not_yet_taken_in_is_not_fetched_again(self):
        self.http.on("POST", FAL_QUEUE, fal_job(8))
        self.http.on("GET", f"{FAL_JOB}r8/status$", ok({"status": "COMPLETED"}))
        self.run_("video:A01")
        attempt = self.job_of("video:A01")
        with lock(self.film.SLUG):                  # the result arrives and is saved - and there the command dies
            engine = self.engine()
            job = engine.journal.jobs[attempt]
            engine.adapters.collect(planning.request_from(job["request"]), routes.Route(**job["route_spec"]), job)
        self.assertEqual(self.states()["video:A01"], "running")
        asked = len(self.http.calls)
        self.assertEqual(self.do("resume", attempt)["state"], "succeeded")
        self.assertEqual(len(self.http.calls), asked)

    def test_a_picture(self):
        self.choose(image_model="fal:gpt-image-2.6", clip_model=LOCAL["video"])
        self.http.on("POST", FAL_QUEUE, fal_job(1), fal_job(2))
        self.http.on("GET", "/requests/r\\d/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", "/requests/r1$", ok({"images": [{"url": "https://v3.fal.media/files/b/one.png"}]}))
        self.http.on("GET", "/requests/r2$", ok({"images": [{"url": "https://v3.fal.media/files/b/one.png"}, {"url": "https://v3.fal.media/files/b/two.png"}]}))
        self.http.on("GET", "v3.fal.media", data(picture("fal", (1344, 768)), "image/png"))
        self.run_("image:REF_libai")
        self.assertEqual(self.run_("image:REF_libai")["image:REF_libai"]["state"], "succeeded")
        sent = self.http.sent("POST")[0]
        self.assertEqual(sent["url"], f"https://{FAL_QUEUE}/openai/gpt-image-2.6/sunburst/text-to-image")
        self.assertEqual(sent["payload"], {"prompt": self.plan().request("image:REF_libai").prompt, "quality": "high",
                                           "image_size": {"width": 1024, "height": 1024}, "output_format": "png", "num_images": 1})
        self.assertEqual(self.spend()["image:REF_libai"]["amount"], 0.06)
        self.run_("image:A02")                       # with the portrait: the edit endpoint, and a reference more to pay for
        sent = self.http.sent("POST")[1]
        self.assertEqual(sent["url"], f"https://{FAL_QUEUE}/openai/gpt-image-2.6/sunburst/edit")
        self.assertEqual(sent["payload"]["image_urls"], ["data:image/png;base64," + b64((self.work / "stills/REF_libai.png").read_bytes())])
        self.assertEqual(sent["payload"]["image_size"], {"width": 1344, "height": 768})
        self.assertEqual(self.spend()["image:A02"]["amount"], 0.068)
        row = self.run_("image:A02")["image:A02"]    # two pictures came back where one was asked for: none is chosen
        self.assertEqual(row["state"], "running")
        self.assertIn("several pictures", row["error"])


# ------------------------------------------------------------------------------------------------ someone speaks
class Speaking(Studio):
    def setUp(self):
        super().setUp()
        self.choose(overrides={"video:A03": "fal:seedance-2.5-reference"})
        self.allow(budgets={"fal_usd": 50}, prices={"fal:seedance-2.5-reference": {"per_second": 0.5, **QUOTE}})
        self.local()
        self.returned = clip(7, (640, 360), 30, sound=True)
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/talk.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(self.returned.read_bytes(), "video/mp4"))
        self.recording = {"part:libai_intro": file_hash(self.work / "voice/parts/libai_intro.wav")}

    def generate(self):
        self.run_("video:A03")
        return self.run_("video:A03")["video:A03"]

    def test_the_request_carries_the_selected_recording_at_its_place_in_the_clip(self):
        self.run_("video:A03")
        sent = self.http.calls[0]
        self.assertEqual(sent["url"], f"https://{FAL_QUEUE}/bytedance/seedance-2.5/reference-to-video")
        body = sent["payload"]
        self.assertEqual({k: v for k, v in body.items() if k not in ("prompt", "image_urls", "audio_urls")},
                         {"duration": "7", "resolution": "720p", "generate_audio": True, "task": "reference",
                          "output_format": "mp4", "aspect_ratio": "16:9"})
        self.assertEqual(body["image_urls"], ["data:image/png;base64," + b64((self.work / f"stills/{n}.png").read_bytes())
                                              for n in ("A03", "REF_libai")])
        for needle in ("@Image1", "@Audio1", 'Spoken on camera, in Mandarin: "诸君，且听我一梦。"', "do not translate"):
            self.assertIn(needle, body["prompt"])
        attempt = self.job_of("video:A03")
        guide, = (self.work / "journal/conditioning").glob(f"{attempt}.*.mp3")      # named for what it is made of
        self.assertEqual(body["audio_urls"], ["data:audio/mpeg;base64," + b64(guide.read_bytes())])
        media = probe(guide, "music")
        self.assertAlmostEqual(media["duration"], 7.0, delta=0.1)       # the whole clip's length: silence, the line, silence
        note = json.loads(guide.with_suffix(".json").read_text())
        self.assertEqual(note["recipe"], {"sources": self.recording, "events": [{"id": "libai_intro", "offset": 2.0}],
                                          "seconds": 7, "format": "mp3-48k-mono-24k-v1"})
        levels = subprocess.run(["ffmpeg", "-v", "info", "-i", str(guide), "-af", "silencedetect=noise=-50dB:d=0.5", "-f", "null", "-"],
                                capture_output=True, text=True).stderr
        self.assertRegex(levels, r"silence_end: 2\.0")      # the line starts two seconds in
        self.assertRegex(levels, r"silence_start: 4\.[45]")  # and is over after its two and a half

    def test_generated_is_not_accepted_until_it_has_been_looked_at(self):
        row = self.generate()
        self.assertEqual(row["state"], "review")
        self.assertEqual((self.work / row["review_file"]).read_bytes(), self.returned.read_bytes())
        self.assertFalse((self.work / "clips/A03.mp4").exists())
        self.assertEqual(self.spend()["video:A03"]["state"], "generated_review_pending")
        status = {r["request_id"]: r for r in self.do("status")}["video:A03"]
        self.assertEqual(status["state"], "review")
        self.assertIn("import", status["next"])
        attempt, kept = row["attempt_id"], self.work / row["review_file"]
        for receipt in (None, {}, {"synced_audio_hashes": {"part:libai_intro": "0" * 64}}):
            with self.assertRaises(FilmError) as caught:
                self.do("import_asset", attempt, kept, receipt)
            self.assertIn("synced_audio_hashes", str(caught.exception))
        self.assertEqual(self.states()["video:A03"], "review")
        done = self.do("import_asset", attempt, kept, {"synced_audio_hashes": self.recording})
        self.assertEqual((done["state"], done["file"]), ("succeeded", "clips/A03.mp4"))
        slot = probe(self.work / "clips/A03.mp4", "video")
        self.assertEqual((slot["has_audio"], slot["fps"], slot["duration"]), (False, 24.0, 7.0))   # the film's sound is the mix's
        record = self.saved("accepted.json")["video:A03"]
        self.assertEqual(record["synced_audio_hashes"], self.recording)
        self.assertEqual(self.spend()["video:A03"]["state"], "accepted")
        self.assertEqual(self.states()["video:A03"], "accepted")
        self.put("voice/parts/libai_intro.wav", tone(2.5, hz=440))     # another recording is chosen: the clip no longer follows it
        self.assertEqual(self.states()["video:A03"], "missing")

    def test_what_was_done_to_the_clip_afterwards_is_on_record(self):
        row = self.generate()
        attempt = row["attempt_id"]
        synced = self.put("review/A03_synced.mp4", clip(7, (640, 360), 30, sound=True, look="smptebars"))
        receipt = {"synced_audio_hashes": self.recording}
        with self.assertRaises(FilmError) as caught:        # another file than the one kept, and no word on how it came about
            self.do("import_asset", attempt, synced, receipt)
        self.assertIn("say what was done to it", str(caught.exception))
        step = {"operation": "lip sync", "tool": "a lip-sync model, run elsewhere", "input_path": row["review_file"],
                "input_sha256": file_hash(self.work / row["review_file"]), "output_path": "review/A03_synced.mp4",
                "output_sha256": file_hash(synced), "references": [{"path": "voice/parts/libai_intro.wav",
                                                                    "sha256": self.recording["part:libai_intro"]}]}
        for broken in ({**step, "input_sha256": "0" * 64}, {**step, "output_path": "../elsewhere.mp4"},
                       {k: v for k, v in step.items() if k != "tool"}, {**step, "command": "rm -rf"}):
            with self.assertRaises(FilmError):
                self.do("import_asset", attempt, synced, {**receipt, "processing": [broken]})
        done = self.do("import_asset", attempt, synced, {**receipt, "processing": [step], "amount": 3.5, "confirmed": True})
        self.assertEqual(done["state"], "succeeded")
        record = self.saved("accepted.json")["video:A03"]
        self.assertEqual(record["processing"], [step])
        self.assertEqual(record["original"]["sha256"], file_hash(synced))
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["amount"], spent["confirmed"], spent["price_is_estimate"]), (3.5, True, False))


# ------------------------------------------------------------------------------------------------ handed to a connected tool
class Handoff(Studio):
    def setUp(self):
        super().setUp()
        self.choose(overrides={"video:A01": "runway:seedance-2.5"})
        self.allow(budgets={"runway_credits": 500}, prices={"runway:seedance-2.5": {"per_second": 12, **QUOTE}})
        self.local()

    def test_exported_made_elsewhere_and_imported(self):
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "waiting_for_asset")
        self.assertEqual(self.http.calls, [])
        note = json.loads(Path(row["handoff"]).read_text())
        request = self.plan().request("video:A01")
        self.assertEqual((note["attempt_id"], note["request"]["prompt"], note["route"]["name"], note["slot"]),
                         (row["attempt_id"], request.prompt, "runway:seedance-2.5", "clips/A01.mp4"))
        self.assertEqual(note["request"]["ask"], {"seconds": 6, "needed": 5.0})
        self.assertEqual(note["references"]["image:A01"]["path"], "stills/A01.png")
        self.assertEqual(note["references"]["image:A01"]["sha256"], file_hash(self.work / "stills/A01.png"))
        self.assertNotIn("provider_request", note)
        spent = self.spend()["video:A01"]
        self.assertEqual((spent["unit"], spent["amount"], spent["state"]), ("runway_credits", 72, "reserved"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "waiting_for_asset")    # asked again: still waiting, once
        self.assertEqual(len(self.saved("attempts.json")), 1)

        attempt = row["attempt_id"]
        made_elsewhere = self.put("incoming/runway.mp4", clip(6, (1280, 720), 30, sound=True))
        for wrong, receipt in ((self.put("incoming/p.png", picture("no clip")), None), (clip(3), None),
                               (made_elsewhere, {"cost": 70}), (made_elsewhere, {"confirmed": "yes"}),
                               (made_elsewhere, {"confirmed": True}), (made_elsewhere, {"reported_model": ""}),
                               # nobody speaks in this shot: a receipt naming a recording is another clip's receipt
                               (made_elsewhere, {"synced_audio_hashes": {"part:libai_intro": "0" * 64}})):
            with self.assertRaises(FilmError):
                self.do("import_asset", attempt, wrong, receipt)
        with self.assertRaises(FilmError):
            self.do("import_asset", "f" * 64, made_elsewhere)
        self.assertEqual(self.states()["video:A01"], "waiting_for_asset")
        done = self.do("import_asset", attempt, made_elsewhere,
                       {"reported_model": "seedance-2.5", "source_job_id": "rw-123", "amount": 70, "confirmed": True})
        self.assertEqual((done["state"], done["file"]), ("succeeded", "clips/A01.mp4"))
        slot = probe(self.work / "clips/A01.mp4", "video")
        self.assertEqual((slot["width"], slot["height"], slot["fps"], slot["has_audio"]), (320, 180, 24.0, False))
        record = self.saved("accepted.json")["video:A01"]
        self.assertEqual((record["reported_model"], record["reported_revision"], record["source_job_id"]), ("seedance-2.5", None, "rw-123"))
        spent = self.spend()["video:A01"]
        self.assertEqual((spent["amount"], spent["confirmed"], spent["price_is_estimate"], spent["state"]), (70, True, False, "accepted"))
        self.assertEqual(self.do("import_asset", attempt, made_elsewhere)["state"], "succeeded")   # the same file again: nothing new
        with self.assertRaises(FilmError):
            self.do("import_asset", attempt, clip(6, (640, 360), 30, sound=True))
        self.assertEqual(set(self.states().values()), {"accepted"})
        self.assertEqual(self.http.calls, [])

    def test_a_file_that_is_refused_leaves_nothing_of_its_receipt_behind(self):
        attempt = self.run_("video:A01")["video:A01"]["attempt_id"]
        before = self.saved("attempts.json")
        with self.assertRaises(FilmError) as caught:        # the tool's first clip is too short for the cut
            self.do("import_asset", attempt, clip(3), {"source_job_id": "rw-1"})
        self.assertIn("the clip runs 3.00 s; the cut needs 5.00 s", str(caught.exception))
        self.assertEqual(self.saved("attempts.json"), before)
        # the clip it makes next for the same request is another job there
        done = self.do("import_asset", attempt, clip(6, (1280, 720), 30, sound=True), {"source_job_id": "rw-2"})
        self.assertEqual((done["state"], self.saved("accepted.json")["video:A01"]["source_job_id"]), ("succeeded", "rw-2"))
        self.assertEqual(self.saved("attempts.json")[attempt]["ticket"], {"provider": "runway", "id": "rw-2"})

    def test_a_clip_someone_speaks_in_is_imported_with_the_recording_it_follows(self):
        self.choose(overrides={"video:A03": "runway:seedance-2.5"})
        row = self.run_("video:A03")["video:A03"]
        note = json.loads(Path(row["handoff"]).read_text())
        recording = {"part:libai_intro": file_hash(self.work / "voice/parts/libai_intro.wav")}
        self.assertEqual(note["receipt"]["synced_audio_hashes"], recording)
        self.assertEqual(note["request"]["settings"]["speech"], [{"id": "libai_intro", "offset": 2.0}])
        made_elsewhere = clip(7, (1280, 720), 30, sound=True)
        with self.assertRaises(FilmError):
            self.do("import_asset", row["attempt_id"], made_elsewhere, {"amount": 80})
        self.do("import_asset", row["attempt_id"], made_elsewhere, {"amount": 80, "synced_audio_hashes": recording})
        self.assertEqual(self.states()["video:A03"], "accepted")

    def test_handing_off_changes_who_sends_it_not_what_is_asked(self):
        self.choose(image_model="fal:flux-3.1", overrides={"video:A01": "runway:seedance-2.5"})
        self.allow(budgets={"fal_usd": 5})
        for path in (self.work / "stills").glob("*.png"):
            path.unlink()
        row = self.run_("image:REF_libai", handoff=True)["image:REF_libai"]
        self.assertEqual(self.http.calls, [])
        self.assertEqual(row["attempt_id"], self.plan().request("image:REF_libai").fingerprint({}))
        note = json.loads(Path(row["handoff"]).read_text())
        self.assertEqual(note["provider_request"], {"endpoint_id": "blackforestlabs/flux-3.1/text-to-image", "media_inputs": {}, "input": {
            "prompt": self.plan().request("image:REF_libai").prompt, "aspect_ratio": "1:1", "resolution": "1k", "output_format": "png",
            "enable_prompt_expansion": False}})
        self.assertEqual(self.saved("attempts.json")[row["attempt_id"]]["execution"], "agent")
        self.do("import_asset", row["attempt_id"], self.put("incoming/ref.png", picture("by a connected tool", (1024, 1024))),
                {"source_job_id": "fal-req-1", "amount": 0.03, "confirmed": True})
        self.assertEqual(self.states()["image:REF_libai"], "accepted")
        row = self.run_("image:A02", handoff=True)["image:A02"]        # with a picture to work from: which file, and its hash
        note = json.loads(Path(row["handoff"]).read_text())
        self.assertEqual(note["provider_request"]["endpoint_id"], "blackforestlabs/flux-3.1/edit-image")
        self.assertEqual(note["provider_request"]["media_inputs"], {"image_urls": [
            {"path": "stills/REF_libai.png", "sha256": file_hash(self.work / "stills/REF_libai.png"), "mime_type": "image/png"}]})
        self.assertEqual(self.http.calls, [])

    def test_an_abandoned_handoff_gives_its_money_back(self):
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(self.do("reconcile", row["attempt_id"], failed=True, amount=0)["state"], "failed")
        self.assertEqual(self.engine().journal.ledger.totals(), {"runway_credits": 0})


# ------------------------------------------------------------------------------------------------ pictures change
class Pictures(Studio):
    def setUp(self):
        super().setUp()
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture())

    def test_a_new_take_of_a_frame_remakes_what_is_made_from_it_and_nothing_else(self):
        self.run_("image", max_new_jobs=20)
        self.local()
        self.assertEqual(set(self.states().values()), {"accepted"})
        self.assertEqual(len(self.http.calls), 8)
        first = (self.work / "stills/A05.png").read_bytes()
        self.choose(image_model="gemini:gemini-nano-banana-3", takes={"image:A05": 2})
        self.assertEqual({k: v for k, v in self.states().items() if v != "accepted"},
                         {"image:A05": "missing", "image:A05b": "blocked", "video:A05": "blocked"})
        rows = self.run_(max_new_jobs=20)
        self.assertEqual(len(self.http.calls), 10)   # the frame, and the frame that is an edit of it
        self.assertEqual({k: r["state"] for k, r in rows.items() if r["state"] != "cached"},
                         {"image:A05": "succeeded", "image:A05b": "succeeded", "video:A05": "stale"})
        self.assertEqual((self.work / "stills/old/A05.1.png").read_bytes(), first)
        self.assertEqual(len(self.saved("attempts.json")), 10)     # the first take's attempt is still on record
        self.choose(image_model="gemini:gemini-nano-banana-3")     # back to the first take: it is put back, not made again
        self.assertEqual(self.states()["image:A05"], "made")
        self.run_("image:A05")
        self.assertEqual((self.work / "stills/A05.png").read_bytes(), first)
        self.assertEqual(len(self.http.calls), 10)

    def test_a_frame_replaced_by_hand_is_noticed_and_can_be_put_back(self):
        row = self.run_("image:A01")["image:A01"]
        made_by_gemini = (self.work / "stills/A01.png").read_bytes()
        self.put("stills/A01.png", picture("painted over"))
        rows = {r["request_id"]: r for r in self.do("status")}
        self.assertEqual(rows["image:A01"]["state"], "changed")
        self.assertIn(f"install {self.film_dir} --job {row['attempt_id']}", rows["image:A01"]["next"])
        self.do("install", row["attempt_id"])
        self.assertEqual((self.work / "stills/A01.png").read_bytes(), made_by_gemini)
        self.assertEqual((self.work / "stills/old/A01.1.png").read_bytes(), picture("painted over"))
        (self.work / "stills/A01.png").unlink()
        self.assertEqual(self.states()["image:A01"], "lost")
        self.do("install", row["attempt_id"])
        self.assertEqual(self.states()["image:A01"], "accepted")
        self.assertEqual(len(self.http.calls), 1)

    def test_a_corrected_frame_is_the_provider_s_frame_with_its_correction_on_record(self):
        self.film.RETOUCH = {"A01": "there are no boats on the sea"}
        self.choose(image_model="gemini:gemini-nano-banana-3", overrides={"image:A01_fix": LOCAL["image"]})
        fix = self.plan().request("image:A01_fix")
        self.assertEqual((fix.references, self.plan().routes[fix.route].local), (("image:A01",), True))
        self.put("stills/A01.png", picture("an earlier frame"))
        self.run_("image:A01")
        self.assertTrue((self.work / "stills/old/A01.1.png").exists())
        self.assertIn("image:A01_fix", self.states())    # a frame set aside is not a correction taken over
        from_gemini = file_hash(self.work / "stills/A01.png")
        self.local("image:A01_fix", "video:A01")
        self.assertEqual((self.states()["image:A01_fix"], self.states()["video:A01"]), ("accepted", "accepted"))
        with contextlib.redirect_stdout(io.StringIO()):
            stills.accept(self.film, ["A01"])        # the person looked at the correction and took it
        self.assertNotIn("image:A01_fix", self.states())
        states = self.states()
        self.assertEqual((states["image:A01"], states["video:A01"]), ("accepted", "stale"))   # its clip shows the old frame
        record = self.saved("accepted.json")["image:A01"]
        self.assertEqual(record["sha256"], file_hash(self.work / "stills/A01.png"))
        step = record["processing"][-1]
        self.assertEqual((step["operation"], step["retouch"], step["input_sha256"], step["output_sha256"], step["input_path"]),
                         ("retouch", "there are no boats on the sea", from_gemini, record["sha256"], "stills/old/A01_1.png"))
        self.assertEqual(file_hash(self.work / "stills/old/A01_1.png"), from_gemini)     # where studio.stills accept put it
        self.assertEqual(len(self.http.calls), 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual([name for name, _, _ in stills.todo(self.film)], [])     # nor is the correction rendered again


# ------------------------------------------------------------------------------------------------ all of it, to a film
class Export(Studio):
    def test_a_cut_from_three_makers_clips(self):
        """Clips from the studio's own step, fal's queue and a connected tool, cut together by ffmpeg with the score."""
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"], "video:A06": "runway:seedance-2.5"})
        self.allow(budgets={"fal_usd": 50, "runway_credits": 500}, prices={"runway:seedance-2.5": {"per_second": 12, **QUOTE}})
        self.local()
        count = iter(range(1, 10))
        self.http.on("POST", FAL_QUEUE, lambda call: fal_job(next(count)))
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r\\d+$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        rows = self.run_(max_new_jobs=20)
        self.do("import_asset", rows["video:A06"]["attempt_id"], clip(17, (1280, 720), 25, sound=True), {"amount": 200})
        self.run_()
        self.assertEqual(set(self.states().values()), {"accepted"})
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": round(0.473 * (6 + 6 + 5 + 6), 6), "runway_credits": 200})

        plan = self.plan()
        shots = [r for r in plan.requests if r.capability == "video"]
        inputs, chain = [], []
        for i, r in enumerate(shots):               # each clip for as long as the cut needs it, whoever made it
            inputs += ["-i", self.work / plan.slots[r.id]]
            chain.append(f"[{i}:v]trim=duration={r.ask['needed']},setpts=PTS-STARTPTS[v{i}]")
        chain.append("".join(f"[v{i}]" for i in range(len(shots))) + f"concat=n={len(shots)}:v=1:a=0[v]")
        total = sum(r.ask["needed"] for r in shots)
        self.assertEqual(total, 42.0)
        chain.append(f"[{len(shots)}:a]adelay=11500:all=1[line];[{len(shots) + 1}:a][line]amix=inputs=2:duration=longest,"
                     f"apad,atrim=duration={total}[a]")      # the spoken line at its place over the first cue
        film = self.work / "out/demo.mp4"
        film.parent.mkdir()
        ffmpeg(*inputs, "-i", self.work / "voice/parts/libai_intro.wav", "-i", self.work / "score/takes/M1_s1.wav",
               "-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", film)
        result = probe(film, "video")
        self.assertEqual((result["width"], result["height"], result["fps"], result["has_audio"]), (320, 180, 24.0, True))
        self.assertEqual(frames(film), round(total * 24))       # every frame of every shot is there: no clip ran out
        self.assertAlmostEqual(probe(film, "music")["duration"], total, delta=0.1)


# ------------------------------------------------------------------------------------------------ what a price is, and is not
class Prices(Studio):
    def test_a_new_token_price_buys_nothing_again(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture())
        self.run_("image", max_new_jobs=20)
        self.local()
        self.assertEqual(set(self.states().values()), {"accepted"})
        version = self.plan().request("image:A01").route_version
        cat = routes.catalog()
        old = cat["gemini:gemini-nano-banana-3"]
        self.assertNotIn("prices", old.transport)
        cat[old.name] = dataclasses.replace(old, token_prices={**old.token_prices, "image_output": 60.0})   # Google's list changes
        with mock.patch.object(routes, "catalog", lambda path=None: dict(cat)):
            self.assertEqual(self.plan().request("image:A01").route_version, version)
            self.assertEqual(set(self.states().values()), {"accepted"})
            self.assertEqual({r["state"] for r in self.run_("image", max_new_jobs=20).values()}, {"cached"})
        self.assertEqual(len(self.http.sent("POST")), 8)

    def test_token_prices_have_a_place_of_their_own_in_the_catalog(self):
        head = '[routes."gemini:x"]\ncapability = "image"\nexecution = "api"\nnative_model = "x"\nunit = "gemini_usd"\n'
        for name, line, needle in (
                ("a", 'transport = { prices = { input = 1.0, output = 2.0 } }', "prices go in token_prices, not in transport"),
                ("b", 'token_prices = { input = 1.0 }', "token_prices needs input and output"),
                ("c", 'token_prices = { input = 1.0, output = 2.0, audio = 3.0 }', "token_prices needs input and output"),
                ("d", 'token_prices = { input = 1.0, output = -2.0 }', "token_prices must be a table of numbers")):
            with self.assertRaises(FilmError) as caught:
                routes.catalog(self.put(f"catalog/{name}.toml", head + line + "\n"))
            self.assertIn(needle, str(caught.exception))
        for route in routes.catalog().values():     # and no route of the studio's keeps a price where it would remake things
            self.assertNotIn("prices", route.transport)

    def test_tokens_are_priced_only_when_the_report_says_what_a_price_is_made_of(self):
        picture_route, voice = routes.resolve("gemini:gemini-nano-banana-3", "image"), routes.resolve("gemini:gemini-3.8-flash-tts", "speech")
        omni, song = routes.resolve("gemini:gemini-omni-1.2-flash", "video"), routes.resolve("gemini:lyria-3.5", "music")
        self.assertEqual(price_of(picture_route, IMAGE_USAGE), IMAGE_PRICE)
        self.assertEqual(price_of(picture_route, {**IMAGE_USAGE, "thoughtsTokenCount": 100}), round(IMAGE_PRICE + 100 * 7.5 / 1e6, 8))
        self.assertEqual(price_of(voice, {"promptTokenCount": 40, "candidatesTokenCount": 25}), round((40 * 0.5 + 25 * 9.0) / 1e6, 8))
        video = {"total_input_tokens": 1000, "total_output_tokens": 34752, "output_tokens_by_modality": [{"modality": "video", "tokens": 34752}]}
        self.assertEqual(price_of(omni, video), round((1000 * 1.5 + 34752 * 12.0) / 1e6, 8))
        for route, usage in (
                (picture_route, {"promptTokenCount": 300}),                                         # nothing about what came out
                (picture_route, {"promptTokenCount": 300, "candidatesTokenCount": 1300}),            # ... or how much of it was the picture
                (picture_route, {**IMAGE_USAGE, "candidatesTokensDetails": None}),
                (picture_route, {**IMAGE_USAGE, "candidatesTokensDetails": [{"modality": "IMAGE", "tokenCount": 5000}]}),
                (picture_route, {**IMAGE_USAGE, "candidatesTokenCount": "1300"}),
                (picture_route, {**IMAGE_USAGE, "promptTokenCount": None}),
                (picture_route, {**IMAGE_USAGE, "thoughtsTokenCount": -1}),
                (voice, {"promptTokenCount": 40}), (voice, {"promptTokenCount": 40, "candidatesTokenCount": 0}),
                (voice, None), (voice, []), (voice, "many"),
                (omni, {**video, "output_tokens_by_modality": None}), (omni, {**video, "total_output_tokens": None}),
                (omni, {"total_input_tokens": 1000}), (song, video)):                               # a song is priced by the song
            self.assertIsNone(price_of(route, usage), usage)

    def test_a_report_without_the_output_count_leaves_what_was_set_aside(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 0.12})     # room for two pictures at their estimate of five cents
        count = iter(range(100))
        self.http.on("POST", ":generateContent$", lambda call: ok({
            "candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": b64(picture(next(count), (1376, 768)))}}]}}],
            "usageMetadata": {"promptTokenCount": 300}}))
        rows = [self.run_(f"image:{name}")[f"image:{name}"] for name in ("REF_libai", "A01", "A05", "A06")]
        self.assertEqual([r["state"] for r in rows], ["succeeded", "succeeded", "missing", "missing"])
        self.assertIn("past its budget of 0.12", rows[2]["error"])
        self.assertEqual(len(self.http.sent("POST")), 2)
        self.assertEqual(self.engine().journal.ledger.totals(), {"gemini_usd": 0.1})

    def test_a_charge_read_off_the_providers_record_is_not_replaced_by_an_estimate(self):
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()
        self.http.on("POST", FAL_QUEUE, Unreachable("no answer from queue.fal.run: TimeoutError"))
        self.http.on("GET", f"{FAL_JOB}r7/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r7$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        self.run_("video:A01")
        ticket = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}
        self.do("reconcile", self.job_of("video:A01"), ticket=ticket, amount=3.2)     # fal's own record: the job, and $3.20
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        spent = self.spend()["video:A01"]
        self.assertEqual((spent["amount"], spent["confirmed"], spent["price_is_estimate"], spent["state"]), (3.2, True, False, "accepted"))
        with lock(self.film.SLUG):                  # only another confirmed figure replaces it
            ledger = self.engine().journal.ledger
            ledger.finish(self.job_of("video:A01"), 2.838)
            self.assertEqual(ledger.record_for(self.job_of("video:A01"))["amount"], 3.2)
            ledger.finish(self.job_of("video:A01"), 3.1, confirmed=True)
        self.assertEqual(self.spend()["video:A01"]["amount"], 3.1)


# ------------------------------------------------------------------------------------------------ keys
class Keys(Studio):
    SECRET = "fal-SECRET-0123456789abcdef"
    # made up for these tests, and with no eight characters in a row that a hash or a number could hold by chance
    FAL = "Fk7Qw-Xy9Pt_Lm3Rv:Hs5Nd-Gj2Bc-Zt8Wq"
    GOOGLE = "AIzaSyQ-Xw7Tk_Zp9Lm3RvHs5NdGj2BcYt8Wq"

    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()

    def run_with(self, fal_key, *only, gemini_key="g-key"):
        with lock(self.film.SLUG):
            engine = Engine(self.plan(), Adapters(self.work, gemini=Gemini(gemini_key, self.http), fal=Fal(fal_key, self.http)))
            return {r["request_id"]: r for r in engine.run(list(only))}

    def readable(self, row, *keys):
        """Where eight characters in a row of a key can be read: files of the work folder, and the row that is printed."""
        pieces = {key[i:i + 8] for key in keys for i in range(len(key) - 7)}
        places = [path.relative_to(self.work).as_posix() for path in sorted(self.work.rglob("*"))
                  if path.is_file() and any(piece.encode() in path.read_bytes() for piece in pieces)]
        return places + (["the row"] if row is not None and any(piece in json.dumps(row) for piece in pieces) else [])

    def nowhere(self):
        for path in self.work.rglob("*"):
            if path.is_file() and path.suffix in (".json", ".sse", ".txt"):
                self.assertNotIn(self.SECRET, path.read_text(errors="replace"), path)

    def test_a_key_pasted_with_its_line_end_is_sent_without_it(self):
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        for pasted in (self.SECRET + "\n", f"  {self.SECRET}\r\n"):
            self.assertEqual(Fal(pasted, self.http).headers()["Authorization"], f"Key {self.SECRET}")
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "AIzaSECRET0123456789\r"}):
            self.assertEqual(Gemini(http=self.http).headers()["x-goog-api-key"], "AIzaSECRET0123456789")
        self.assertEqual(self.run_with(self.SECRET + "\n", "video:A01")["video:A01"]["state"], "running")
        self.assertEqual(self.http.sent("POST")[0]["headers"]["Authorization"], f"Key {self.SECRET}")
        self.nowhere()

    def test_a_key_that_could_not_be_sent_is_refused_before_anything_and_never_quoted(self):
        for broken in (self.SECRET[:10] + "\n" + self.SECRET[10:], self.SECRET + " again", self.SECRET + "\x00", self.SECRET + "é"):
            row = self.run_with(broken, "video:A01")["video:A01"]
            self.assertEqual(row["state"], "missing")
            self.assertIn("FAL_KEY holds something no key has in it", row["error"])
            self.assertNotIn(self.SECRET[:10], row["error"])
        self.nothing_sent()
        self.nowhere()

    def test_no_message_that_is_kept_or_printed_carries_a_key(self):
        # whoever words an error - here http.client's own, which quotes the header it will not send
        self.http.on("POST", FAL_QUEUE, ValueError(f"Invalid header value b'Key {self.SECRET}\\n'"))
        row = self.run_with(self.SECRET, "video:A01")["video:A01"]
        self.assertEqual((row["state"], row["error"]), ("outcome_unknown", "ValueError: Invalid header value b'Key [key]\\n'"))
        self.nowhere()
        self.assertEqual(scrub(f"a {self.SECRET} b", self.SECRET + "\n"), "a [key] b")
        self.assertEqual(scrub("the key is short", "key"), "the key is short")        # nothing that short is a key
        self.assertEqual(scrub(f"b'{self.SECRET[:12]}\\x00{self.SECRET[12:]}'", f"{self.SECRET[:12]}\x00{self.SECRET[12:]}"), "b'[key]\\x00[key]'")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"FAL_KEY": self.SECRET + "\n"}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["status", str(self.film_dir.parent / self.SECRET)])
        self.assertEqual(code, 2)
        self.assertIn("[key]", err.getvalue())
        self.assertNotIn(self.SECRET, err.getvalue() + out.getvalue())

    def test_a_key_that_comes_back_in_an_answer_is_not_kept_with_it(self):
        # an answer without a job, which is kept as it came - and which quotes the header the request was sent with
        self.http.on("POST", FAL_QUEUE, ok({"detail": "queued elsewhere", "echo": {"authorization": f"Key {self.FAL}"}}))
        row = self.run_with(self.FAL, "video:A01")["video:A01"]
        kept = self.work / f"journal/answers/{row['attempt_id']}.json"
        self.assertEqual((row["state"], row["kept_answer"]), ("outcome_unknown", f"journal/answers/{row['attempt_id']}.json"))
        self.assertEqual(json.loads(kept.read_text()), {"detail": "queued elsewhere", "echo": {"authorization": "Key [key]"}})
        self.assertEqual(self.readable(row, self.FAL), [])

    def test_nor_is_one_that_comes_back_from_google(self):
        # no picture in the answer, and the key in what it says of the request
        self.choose(image_model="gemini:gemini-nano-banana-3", clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50, "gemini_usd": 5})
        self.http.on("POST", ":generateContent$", ok({"error": "upstream said no", "request": {"headers": {"x-goog-api-key": self.GOOGLE}}}))
        row = self.run_with(self.FAL, "image:A01", gemini_key=self.GOOGLE)["image:A01"]
        kept = json.loads((self.work / row["kept_answer"]).read_text())
        self.assertEqual((row["state"], kept), ("outcome_unknown", {"error": "upstream said no", "request": {"headers": {"x-goog-api-key": "[key]"}}}))
        self.assertEqual(self.readable(row, self.FAL, self.GOOGLE), [])

    def test_part_of_a_key_is_not_kept_or_printed_either(self):
        # a refusal that names the key it was given by its first characters, as some services do
        refusal = json.dumps({"detail": f"No user for key {self.FAL[:12]}***{self.FAL[-4:]}"}).encode()
        self.http.on("POST", FAL_QUEUE, Response(401, {}, refusal))
        row = self.run_with(self.FAL, "video:A01")["video:A01"]
        self.assertEqual((row["state"], row["error"]), ("rejected", f"fal refused the request (HTTP 401): No user for key [key]***{self.FAL[-4:]}"))
        self.assertEqual(self.readable(row, self.FAL), [])
        self.choose(image_model="gemini:gemini-nano-banana-3", clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50, "gemini_usd": 5})
        refusal = json.dumps({"error": {"message": f"API key not valid: {self.GOOGLE[:14]}..."}}).encode()
        self.http.on("POST", ":generateContent$", Response(400, {}, refusal))
        row = self.run_with(self.FAL, "image:A01", gemini_key=self.GOOGLE)["image:A01"]
        self.assertEqual((row["state"], row["error"]), ("rejected", "Gemini refused the request (HTTP 400): API key not valid: [key]..."))
        self.assertEqual(self.readable(row, self.FAL, self.GOOGLE), [])
        self.assertEqual(scrub(f"{self.FAL[:8]} and {self.FAL[3:10]}", self.FAL), f"[key] and {self.FAL[3:10]}")   # eight in a row, not seven

    def test_what_a_provider_reports_of_itself_is_kept_without_a_key_in_it(self):
        self.choose(image_model="gemini:gemini-nano-banana-3", clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50, "gemini_usd": 5})
        answer = json.loads(gemini_picture()(None).content)
        answer.update(modelVersion=f"gemini-nano-banana-3-001 (as asked with {self.GOOGLE})",
                      usageMetadata={**IMAGE_USAGE, "billedTo": {"key": self.GOOGLE, "project": "p-1"}})
        self.http.on("POST", ":generateContent$", ok(answer))
        row = self.run_with(self.FAL, "image:A01", gemini_key=self.GOOGLE)["image:A01"]
        record = self.saved("accepted.json")["image:A01"]
        self.assertEqual((row["state"], record["reported_model"]), ("succeeded", "gemini-nano-banana-3-001 (as asked with [key])"))
        self.assertEqual(self.spend()["image:A01"]["amount"], IMAGE_PRICE)      # the counts themselves are read as they came
        self.assertEqual(self.readable(row, self.FAL, self.GOOGLE), [])
        # and of fal's answer to a submission, only the job's own name and addresses are written down
        self.http.on("POST", FAL_QUEUE, ok({**json.loads(fal_job(1).content), "gateway": {"authorization": f"Key {self.FAL}"}}))
        row = self.run_with(self.FAL, "video:A01")["video:A01"]
        self.assertEqual((row["state"], sorted(self.saved("attempts.json")[row["attempt_id"]]["ticket"])),
                         ("running", ["id", "provider", "request_id", "response_url", "status_url"]))
        self.assertEqual(self.readable(row, self.FAL, self.GOOGLE), [])

    def keyed(self, fal_key, gemini_key="g-key"):
        return Engine(self.plan(), Adapters(self.work, gemini=Gemini(gemini_key, self.http), fal=Fal(fal_key, self.http)))

    def test_a_job_named_by_something_that_holds_a_key_is_not_put_on_record(self):
        """What names a job is written to the journal as it came: its id, and the addresses it is asked after at.
        An answer that carries a key there is not taken for a job. The request was sent all the same, so the attempt
        stays open and what was set aside for it stays set aside."""
        answers = (("video:A01", {"request_id": "r1", "status_url": f"{FAL_JOB}r1/status?fal_key={self.FAL}",
                                  "response_url": f"{FAL_JOB}r1?fal_key={self.FAL}"}),
                   ("video:A02", {"request_id": self.FAL, "status_url": f"{FAL_JOB}r2/status", "response_url": f"{FAL_JOB}r2"}),
                   ("video:A04", {"request_id": "r3", "status_url": f"{FAL_JOB}r3/status", "response_url": f"{FAL_JOB}{self.FAL[4:14]}"}))
        for sent, (request_id, answer) in enumerate(answers, 1):
            plain = {"provider": "fal", "id": f"r{sent}", "status_url": f"{FAL_JOB}r{sent}/status", "response_url": f"{FAL_JOB}r{sent}"}
            with self.subTest(answer=sorted(k for k, v in answer.items() if self.FAL[4:14] in v)):
                self.http.on("POST", FAL_QUEUE, ok(answer))
                row = self.run_with(self.FAL, request_id)[request_id]
                attempt = row["attempt_id"]
                self.assertEqual((row["state"], row["kept_answer"]), ("outcome_unknown", f"journal/answers/{attempt}.json"))
                self.assertIn("what names the provider's job holds an API key, or a piece of one", row["error"])
                self.assertIsNone(self.saved("attempts.json")[attempt]["ticket"])
                self.assertEqual((self.spend()[request_id]["state"], self.spend()[request_id]["amount"] > 2), ("reserved", True))
                self.assertEqual(self.readable(row, self.FAL), [])
                self.assertIn("[key]", (self.work / row["kept_answer"]).read_text())
                # the kept answer, read again, is no better: what it called the job is not in it any more
                row = self.run_with(self.FAL, request_id)[request_id]
                self.assertEqual((row["state"], len(self.http.sent("POST"))), ("outcome_unknown", sent))
                self.assertEqual(self.readable(row, self.FAL), [])
                # nor is the job taken by hand under such a name; under its own, it is
                before = self.saved("attempts.json")
                with lock(self.film.SLUG):
                    with self.assertRaises(FilmError) as caught:
                        self.keyed(self.FAL).reconcile(attempt, ticket={**plain, "status_url": answers[0][1]["status_url"]})
                    self.assertNotIn(self.FAL[:8], str(caught.exception))
                    self.assertEqual(self.saved("attempts.json"), before)
                    self.assertEqual(self.keyed(self.FAL).reconcile(attempt, ticket=plain)["state"], "running")
                self.assertEqual(self.readable(None, self.FAL), [])

    def test_nor_is_a_job_of_googles(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        self.allow(budgets={"gemini_usd": 50})
        self.http.on("POST", "/v1beta/interactions$", ok({"id": self.GOOGLE, "status": "in_progress"}))
        row = self.run_with(self.FAL, "video:A01", gemini_key=self.GOOGLE)["video:A01"]
        self.assertEqual(row["state"], "outcome_unknown")
        self.assertIn("what names the provider's job holds an API key, or a piece of one", row["error"])
        self.assertIsNone(self.saved("attempts.json")[row["attempt_id"]]["ticket"])
        self.assertEqual(self.readable(row, self.FAL, self.GOOGLE), [])
        with lock(self.film.SLUG), self.assertRaises(FilmError):
            self.keyed(self.FAL, self.GOOGLE).reconcile(row["attempt_id"], ticket={"provider": "gemini", "id": self.GOOGLE})
        self.assertEqual(self.readable(None, self.FAL, self.GOOGLE), [])

    def test_nor_is_a_key_taken_from_a_receipt_written_by_hand(self):
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"))
        row = self.run_with(self.FAL, "video:A01")["video:A01"]
        self.assertEqual(row["state"], "outcome_unknown")
        made, before = clip(6, (640, 360), 30, sound=True), self.saved("attempts.json")
        for field in ("source_job_id", "reported_model", "reported_revision"):
            with lock(self.film.SLUG), self.assertRaises(FilmError) as caught:
                self.keyed(self.FAL).import_asset(row["attempt_id"], made, {field: f"as fal's page shows it: {self.FAL[3:20]}"})
            self.assertIn(f"the receipt's {field} holds an API key, or a piece of one", str(caught.exception))
            self.assertNotIn(self.FAL[3:11], str(caught.exception))
            self.assertEqual(self.saved("attempts.json"), before)
        self.assertEqual(self.readable(None, self.FAL), [])
        with lock(self.film.SLUG):
            taken = self.keyed(self.FAL).import_asset(row["attempt_id"], made, {"source_job_id": "r1", "reported_model": "seedance-2.5"})
        self.assertEqual((taken["state"], self.readable(taken, self.FAL)), ("succeeded", []))

    def test_a_key_that_shares_words_with_fals_own_addresses_is_refused_before_anything_is_sent(self):
        """Nothing that holds eight characters in a row of a key is put on record - so a key, or what stands in for
        one where a proxy adds the real key, that is made of the words fal's addresses are made of would leave
        every job unrecorded. That is said before a request is begun, not after it was paid for."""
        for fal_key, gemini_key in (("seedance-2.5-key-set-by-the-proxy", "g-key"), ("f-key", "queue.fal.run"),
                                    ("the-key-for-requests", "g-key")):
            row = self.run_with(fal_key, "video:A01", gemini_key=gemini_key)["video:A01"]
            self.assertEqual(row["state"], "missing", (fal_key, gemini_key))
            self.assertIn("holds 8 characters in a row that fal's own addresses hold as well", row["error"])
        self.nothing_sent()
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.assertEqual(self.run_with("a-key-set-by-the-proxy", "video:A01")["video:A01"]["state"], "running")

    def test_the_transport_itself_sends_no_header_it_would_have_to_quote(self):
        transport = Http()
        opened = []
        for opener in (transport._strict, transport._loose):
            opener.open = lambda *a, **kw: opened.append(a)
        with self.assertRaises(NotSent) as caught:
            transport.request("POST", f"https://{FAL_QUEUE}/x", headers={"Authorization": f"Key {self.SECRET}\n"}, payload={})
        self.assertEqual((opened, self.SECRET in str(caught.exception)), ([], False))
        self.assertIn("nothing was sent", str(caught.exception))

    def test_an_answer_that_breaks_off_is_no_answer(self):
        transport = Http()

        def cut_short(*a, **kw):
            raise http.client.IncompleteRead(b"x" * 10, 1000)
        transport._loose.open = cut_short
        with self.assertRaises(Unreachable):
            transport.request("GET", "https://v3.fal.media/files/a/out.mp4", follow=True)


# ------------------------------------------------------------------------------------------------ what a file is
class Measuring(Studio):
    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})

    @contextlib.contextmanager
    def without_ffprobe(self, failure):
        real = subprocess.run

        def run(args, *a, **kw):
            if args and args[0] == "ffprobe":
                raise failure
            return real(args, *a, **kw)
        with mock.patch.object(journaling.subprocess, "run", run):
            yield

    def test_a_paid_result_that_could_not_be_measured_is_not_a_failure(self):
        self.local()
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        for failure in (FileNotFoundError(2, "No such file or directory", "ffprobe"), subprocess.TimeoutExpired("ffprobe", 60)):
            with self.without_ffprobe(failure):
                row = self.run_("video:A01")["video:A01"]
            self.assertEqual(row["state"], "running")
            self.assertIn(f"could not be measured just now (ffprobe: {type(failure).__name__})", row["error"])
            self.assertIn("its result is saved", row["next"])
            self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]), ("submitted", 2.838))
        row = self.run_("video:A01")["video:A01"]    # ffprobe is back: the clip that was kept is taken in
        self.assertEqual((row["state"], row["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual((len(self.http.sent("POST")), len(self.http.sent("GET", "v3.fal.media"))), (1, 1))

    def test_a_file_that_is_no_clip_is_still_refused(self):
        self.local()
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(b"\x00\x00\x00\x18ftypmp42" + bytes(200), "video/mp4"))
        self.run_("video:A01")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("not usable video", row["error"])

    @contextlib.contextmanager
    def an_ffprobe_that_cannot_start(self):
        """ffprobe is installed and cannot run: what the loader says of a library that is gone, and its exit code."""
        shim = Path(self.tmp.name) / "shim"
        shim.mkdir(exist_ok=True)
        (shim / "ffprobe").write_text("#!/bin/sh\necho 'ffprobe: error while loading shared libraries: libavdevice.so.61: "
                                      "cannot open shared object file: No such file or directory' >&2\nexit 127\n")
        (shim / "ffprobe").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": f"{shim}{os.pathsep}{os.environ['PATH']}"}):
            yield

    def test_a_tool_that_gives_up_on_every_file_says_nothing_about_this_one(self):
        self.local()
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        with self.an_ffprobe_that_cannot_start():   # it starts and ends at once, as it would for any file
            row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], self.spend()["video:A01"]["state"]), ("running", "submitted"))
        self.assertIn("could not be measured just now (ffprobe: it cannot run here (exit 127))", row["error"])
        self.assertIn("its result is saved, and is taken in when the command is run again", row["next"])
        row = self.run_("video:A01")["video:A01"]    # ffprobe is back: the clip that was kept is taken in
        self.assertEqual((row["state"], row["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual((len(self.http.sent("POST")), len(self.http.sent("GET", "v3.fal.media"))), (1, 1))

    def test_a_take_that_came_with_the_answer_waits_for_the_tool_too(self):
        self.choose(speech_model="gemini:gemini-3.8-flash-tts", voices={"libai": "Charon", "friend": "Fenrir"})
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", ok({
            "candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": b64(bytes(48000))}}]}}],
            "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 25}}))
        with self.an_ffprobe_that_cannot_start():
            row = self.run_("speech:u01_t0")["speech:u01_t0"]
        attempt = row["attempt_id"]                 # no job to ask after: the take is on this machine or nowhere
        self.assertEqual((row["state"], self.spend()["speech:u01_t0"]["state"]), ("outcome_unknown", "reserved"))
        self.assertIn("could not be measured just now (ffprobe: it cannot run here (exit 127))", row["error"])
        self.assertIn("its result is saved, and is taken in when the command is run again", row["next"])
        waiting = {r["request_id"]: r for r in self.do("status")}["speech:u01_t0"]
        self.assertEqual((waiting["state"], waiting["next"]), ("outcome_unknown", (
            "its answer is saved on this machine; it is taken in, and nothing is sent, by: "
            f"python -m studio.produce resume {planning._film_arg(self.film)} --job {attempt}")))
        with self.assertRaises(FilmError) as caught:        # and it is not for the provider's record to settle
            self.do("reconcile", attempt, failed=True)
        self.assertIn("this attempt's result is saved on this machine and only waits to be taken in", str(caught.exception))
        row = self.run_("speech:u01_t0")["speech:u01_t0"]
        self.assertEqual((row["state"], self.states()["speech:u01_t0"], len(self.http.sent("POST"))), ("succeeded", "accepted", 1))

    @staticmethod
    def one_sample() -> bytes:
        """A WAV of one sample: ffprobe gives it a length (0.00004 s); written down to a ten-thousandth of a second
        that is 0, which is no length the journal could read back."""
        held = io.BytesIO()
        with wave.open(held, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(24000)
            out.writeframes(bytes(2))
        return held.getvalue()

    def test_a_take_too_short_to_have_a_length_is_not_a_take(self):
        self.choose(speech_model="gemini:gemini-3.8-flash-tts", voices={"libai": "Charon", "friend": "Fenrir"})
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", ok({
            "candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": b64(bytes(2))}}]}}],
            "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 25}}))
        row = self.run_("speech:u01_t0")["speech:u01_t0"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("not usable audio", row["error"])
        attempt = self.saved("attempts.json")[row["attempt_id"]]
        self.assertEqual((attempt["state"], attempt["asset"]), ("failed", None))
        self.assertTrue(list((self.work / "journal/media").glob("speech-u01_t0.*")))    # what came is kept all the same
        # what was written down is what every later command reads back
        self.assertEqual((self.states()["speech:u01_t0"], len(self.http.sent("POST"))), ("failed", 1))

    def test_nor_is_one_the_studios_own_step_wrote(self):
        plan = self.plan()
        self.assertTrue(plan.routes[plan.request("speech:u01_t0").route].local)
        self.put(plan.slots["speech:u01_t0"], self.one_sample())
        with self.assertRaises(FilmError) as caught:
            probe(self.work / plan.slots["speech:u01_t0"], "speech")
        self.assertIn("not usable audio", str(caught.exception))
        self.assertEqual(probe(tone(0.5), "speech")["duration"], 0.5)
        rows = self.do("adopt", ["speech:u01_t0"])
        self.assertNotIn("speech:u01_t0", self.saved("accepted.json") or {})
        self.assertIn("not usable audio", json.dumps(rows))
        self.assertEqual(self.states()["speech:u01_t0"], "found")           # and the journal is one every command still reads

    def test_a_record_the_journal_could_not_read_back_never_reaches_the_disk(self):
        """Should a step of the studio ever write down what its own readers refuse, that is a fault met before the
        write. The journal on disk stays one every command reads, and nothing is sent again."""
        self.write(speech_model="gemini:gemini-3.8-flash-tts", voices={"libai": "Charon", "friend": "Fenrir"})
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", ok({
            "candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": b64(bytes(48000))}}]}}],
            "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 25}}))
        real = journaling.probe

        def wrong(path, capability):                # a measuring step that writes a length down as 0
            return {**real(path, capability), "duration": 0.0}
        with mock.patch.object(journaling, "probe", wrong):
            with self.assertRaises(journaling.Unwritable) as caught:
                self.run_("speech:u01_t0")
            self.assertIn("attempts.json: not written", str(caught.exception))
            code, out, err = self.call("run", self.film_dir, "--only", "speech:u01_t0")
            self.assertEqual((code, out), (3, None))            # a fault of the studio's, and said as one
            self.assertIn("This is a fault in the studio, not in the film", err)
        attempt = self.job_of("speech:u01_t0")      # on disk: the request's intent, its money, and the answer that came
        self.assertEqual(self.saved("attempts.json")[attempt]["state"], "submitting")
        self.assertGreater(self.spend()["speech:u01_t0"]["amount"], 0)
        code, status, _ = self.call("status", self.film_dir)
        self.assertEqual((code, {r["request_id"]: r["state"] for r in status["requests"]}["speech:u01_t0"]), (0, "outcome_unknown"))
        row = self.run_("speech:u01_t0")["speech:u01_t0"]      # with the fault gone, the saved answer is taken in
        self.assertEqual((row["state"], self.states()["speech:u01_t0"], len(self.http.sent("POST"))), ("succeeded", "accepted", 1))

    def test_what_is_measured_of_a_file_is_what_the_journal_reads_back(self):
        """probe writes a file's measurements down; is_media is what attempts.json and accepted.json are read by."""
        self.put("seen/frame.png", picture("A01"))
        self.put("seen/frame.jpg", picture("A01", fmt="JPEG"))
        for capability, path in (("image", self.work / "seen/frame.png"), ("image", self.work / "seen/frame.jpg"),
                                 ("speech", tone(1.5)), ("music", tone(3, 48000, 2)), ("music", tone(2, 44100, 2, "mp3")),
                                 ("video", clip(2)), ("video", clip(2, (640, 360), 30, sound=True))):
            with self.subTest(capability=capability, file=path.name):
                self.assertTrue(journaling.is_media(capability, journaling.probe(path, capability)))

    def test_a_picture_this_pillow_cannot_read_is_not_called_unusable(self):
        from PIL import UnidentifiedImageError, features
        real_open, real_check = Image.open, features.check

        def no_webp(path, *a, **kw):                # a Pillow that was built without WebP
            with open(path, "rb") as f:
                if f.read(12)[8:12] == b"WEBP":
                    raise UnidentifiedImageError(f"cannot identify image file {str(path)!r}")
            return real_open(path, *a, **kw)
        without_webp = (mock.patch.object(Image, "open", no_webp),
                        mock.patch.object(features, "check", lambda name: name != "webp" and real_check(name)))
        self.choose(image_model="gemini:gemini-nano-banana-3", clip_model=LOCAL["video"])
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture(picture("as webp", (1376, 768), "WEBP"), "image/webp"))
        with without_webp[0], without_webp[1]:
            row = self.run_("image:A01")["image:A01"]
            self.assertEqual((row["state"], self.spend()["image:A01"]["state"]), ("outcome_unknown", "reserved"))
            self.assertIn("could not be looked at just now (the Pillow installed here does not read this kind of picture)", row["error"])
            self.assertEqual(probe(self.put("incoming/a.png", picture("p")), "image")["format"], "png")
            with self.assertRaises(FilmError) as caught:    # a file that is no picture of any kind is still refused
                probe(self.put("incoming/b.png", b"\x89PNG\r\n\x1a\n" + bytes(64)), "image")
            self.assertNotIsInstance(caught.exception, journaling.Unchecked)
            self.assertIn("not a usable picture", str(caught.exception))
        row = self.run_("image:A01")["image:A01"]    # read where WebP is read: taken in, and asked for once
        self.assertEqual((row["state"], row["file"], len(self.http.sent("POST"))), ("succeeded", "stills/A01.png", 1))

    def test_the_studios_own_files_wait_to_be_measured_too(self):
        plan = self.plan()
        for r in plan.requests:
            if plan.routes[r.route].local and r.capability in ("image", "speech"):
                self.put(plan.slots[r.id], picture(r.id) if r.capability == "image" else tone(1.5))
        with self.without_ffprobe(FileNotFoundError(2, "No such file or directory", "ffprobe")):
            rows = {r["request_id"]: r for r in self.do("adopt")}
        # the pictures, which need no ffprobe, were taken; the takes wait, and nothing is said against them
        self.assertEqual({(k.split(":")[0], r["state"]) for k, r in rows.items()}, {("image", "accepted"), ("speech", "found")})
        row = rows["speech:u01_t0"]
        self.assertIn("could not be measured just now", row["refused"])
        self.assertTrue(row["next"].endswith(f"adopt {self.film_dir} --only speech:u01_t0"))
        self.assertEqual({(r["request_id"].split(":")[0], r["state"]) for r in self.do("adopt")}, {("speech", "accepted")})
        self.assertEqual({v for k, v in self.states().items() if k.startswith(("image", "speech"))}, {"accepted"})
        self.put("voice/raw/u01_t0.wav", b"not sound at all")       # this one is looked at, and is no take
        row = self.do("adopt")[0]
        self.assertEqual(row["state"], "changed")
        self.assertIn("not usable audio", row["refused"])
        self.assertTrue(row["next"].startswith("make it again (venv_tts/bin/python -m studio.voice"))
        self.assertNotIn("adopt", row["next"])      # taking it as it is would not make it a take

    def test_a_result_is_known_by_what_it_is_not_by_what_it_is_called(self):
        self.local()
        film_clip = clip(6, (640, 360), 30, sound=True).read_bytes()
        count = iter(range(1, 10))
        self.http.on("POST", FAL_QUEUE, lambda call: fal_job(next(count)))
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/1.mp4", "content_type": "video/mp4"}}))
        self.http.on("GET", f"{FAL_JOB}r2$", ok({"video": {"url": "https://v3.fal.media/files/a/2.bin"}}))
        self.http.on("GET", f"{FAL_JOB}r3$", ok({"video": {"url": "https://v3.fal.media/files/a/3.bin", "content_type": 7}}))
        self.http.on("GET", "files/a/[12]", data(film_clip, "application/octet-stream"), data(film_clip, ""))
        self.http.on("GET", "files/a/3", data(b"<html>try again later</html>", "application/octet-stream"))
        for shot in ("A01", "A02"):                 # by the result's own word for itself, then by its first bytes
            self.run_(f"video:{shot}")
            row = self.run_(f"video:{shot}")[f"video:{shot}"]
            self.assertEqual((row["state"], row["original"][-4:]), ("succeeded", ".mp4"))
        self.run_("video:A04")
        row = self.run_("video:A04")["video:A04"]
        self.assertEqual(row["state"], "running")
        self.assertIn("returned nothing usable (application/octet-stream)", row["error"])
        self.assertIn("take the result by hand", row["next"])
        for raw, capability, kind in ((picture("x"), "image", "image/png"), (picture("x", fmt="JPEG"), "image", "image/jpeg"),
                                      (picture("x", fmt="WEBP"), "image", "image/webp"), (tone(1).read_bytes(), "speech", "audio/wav"),
                                      (tone(1, ext="mp3").read_bytes(), "music", "audio/mpeg"), (film_clip, "video", "video/mp4"),
                                      (film_clip, "music", None), (b"GIF89a....", "image", None), (b"", "image", None)):
            self.assertEqual(sniff(raw, capability), kind)


# ------------------------------------------------------------------------------------------------ answers of another shape
class Shapes(Studio):
    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50, "gemini_usd": 5})
        self.local()
        self.http.on("POST", FAL_QUEUE, fal_job(1), fal_job(2))
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}), ok({"status": "IN_QUEUE"}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))

    def asked_after(self, needle):
        """The job stays as it is with the error in its row, and the request after it is still started."""
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        rows = self.run_("video:A01", "video:A02")
        self.assertEqual(rows["video:A01"]["state"], "running")
        self.assertIn(needle, rows["video:A01"]["error"])
        self.assertIn(f"import --job {rows['video:A01']['attempt_id']} --file FILE", rows["video:A01"]["next"])
        self.assertEqual(rows["video:A02"]["state"], "running")
        self.assertEqual(self.spend()["video:A01"]["state"], "submitted")

    def test_a_result_that_is_a_list(self):
        self.http.on("GET", f"{FAL_JOB}r1$", ok([{"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}]))
        self.asked_after("fal's result is not the JSON object its description gives")

    def test_a_clip_given_as_a_bare_address(self):
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": "https://v3.fal.media/files/a/out.mp4"}))
        self.asked_after("fal's result holds no clip where its description puts one")

    def test_an_address_that_is_not_one(self):
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": ["https://v3.fal.media/files/a/out.mp4"]}}))
        self.asked_after("fal's result has no HTTPS address")

    def test_a_status_that_is_not_an_object(self):
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok(["COMPLETED"]))
        self.asked_after("fal calls the job 'None'")

    def test_a_download_that_breaks_off(self):
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", http.client.IncompleteRead(b"x" * 10, 1000))    # past a transport that let it through
        self.asked_after("could not be read (IncompleteRead")

    def test_a_usage_report_with_a_hole_in_it_does_not_cost_the_clip(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        self.put("clips/A06.mp4", clip(16))
        self.do("adopt")
        film_clip = clip(6, (1280, 720), 30, sound=True).read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({"id": "int-1", "status": "in_progress"}))
        self.http.on("GET", "/v1beta/interactions/int-1$", ok({
            "id": "int-1", "status": "completed", "model": ["gemini-omni-1.2-flash"],
            "usage": {"total_input_tokens": 1000, "total_output_tokens": 34752, "output_tokens_by_modality": None},
            "outputs": [{"type": "video", "mime_type": "video/mp4", "data": b64(film_clip)}]}))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], row["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual(self.spend()["video:A01"]["amount"], round(0.069504 * 6, 6))       # the estimate stands
        self.assertIsNone(self.saved("accepted.json")["video:A01"]["reported_model"])       # and a name that is no name is none

    def test_a_finished_job_whose_result_is_not_where_it_is_read_has_not_failed(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        elsewhere = ({"outputs": [{"type": "video", "mime_type": "video/mp4", "file_uri": f"{GEMINI}/v1beta/files/abc:download?alt=media"}]},
                     {"outputs": [{"type": "video", "video": {"mime_type": "video/mp4", "uri": "https://storage.example.test/clip.mp4"}}]},
                     {})                            # named another way, one level down, or not listed at all
        for n, (shot, answer) in enumerate(zip(("A01", "A02", "A04"), elsewhere), 1):
            request = f"video:{shot}"
            self.http.on("POST", "/v1beta/interactions$", ok({"id": f"int-{n}", "status": "in_progress"}))
            self.http.on("GET", f"/v1beta/interactions/int-{n}$", ok({"id": f"int-{n}", "status": "completed", **answer}))
            self.assertEqual(self.run_(request)[request]["state"], "running")
            row = self.run_(request)[request]       # no file was looked at: nothing says the clip is not there
            self.assertEqual((row["state"], self.spend()[request]["state"]), ("running", "submitted"))
            self.assertIn("Gemini says the job is done, but its result is not where the studio reads one", row["error"])
            self.assertIn(f"take the result by hand (import --job {row['attempt_id']} --file FILE)", row["next"])
        done = self.do("import_asset", row["attempt_id"], clip(6, (1280, 720), 30, sound=True))    # fetched from Google's own pages
        self.assertEqual((done["state"], done["file"], self.spend()["video:A04"]["state"]), ("succeeded", "clips/A04.mp4", "accepted"))
        self.assertEqual((len(self.http.sent("POST")), self.states()["video:A01"]), (3, "running"))

    def test_a_job_id_that_is_no_id_is_not_asked_after(self):
        self.choose(music_model="gemini:lyria-3-pro-preview")
        for take, answer in enumerate(({"id": 12345, "status": "in_progress"}, ["in_progress"],
                                       {"id": "../models", "status": "in_progress"}), 1):
            self.http.on("POST", "/v1beta/interactions$", ok(answer))
            self.choose(music_model="gemini:lyria-3-pro-preview", takes={"music:M1_s1": take})
            row = self.run_("music:M1_s1")["music:M1_s1"]
            self.assertEqual((row["state"], "kept_answer" in row), ("outcome_unknown", True))
            self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "outcome_unknown")   # read again: no job in it
            with self.assertRaises(FilmError) as caught:        # nor is a number a job's name when a person gives it
                self.do("reconcile", row["attempt_id"], ticket={"provider": "gemini", "id": 12345})
            self.assertIn("named by its interaction id, as text", str(caught.exception))
            self.do("reconcile", row["attempt_id"], failed=True, amount=0)
        self.assertEqual((len(self.http.sent("POST")), self.http.sent("GET")), (3, []))



# ------------------------------------------------------------------------------------------------ one request does not stop the others
class RunGoesOn(Studio):
    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()
        self.jobs = iter(range(1, 100))
        self.returned = clip(6, (640, 360), 30, sound=True).read_bytes()
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r\\d+$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(self.returned, "video/mp4"))

    def queue(self, *first):
        """fal's queue: these answers first, then a new job for every request."""
        waiting = list(first)
        self.http.on("POST", FAL_QUEUE, lambda call: waiting.pop(0) if waiting else fal_job(next(self.jobs)))

    def test_a_request_that_may_not_start_keeps_nothing_else_from_going_on(self):
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"], "image:A06": "gemini:gemini-nano-banana-3"})
        self.queue()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # sent, paid for, and done at fal
        rows = self.run_()                           # one frame is Gemini's now, and Gemini has no budget
        self.assertEqual(rows["image:A06"]["state"], "missing")
        self.assertIn("no budget for gemini_usd", rows["image:A06"]["error"])
        self.assertEqual(rows["video:A01"]["state"], "succeeded")                      # the finished job was still collected
        self.assertEqual((rows["video:A02"]["state"], rows["video:A04"]["state"]), ("running", "ready"))   # and the one new request sent
        self.assertEqual(rows["video:A06"]["state"], "blocked")
        self.assertEqual((len(self.http.sent("POST")), self.spend().get("image:A06")), (2, None))

    def test_what_the_provider_refused_waits_behind_what_was_not_yet_tried(self):
        self.queue(Response(422, {}, json.dumps({"detail": "prompt blocked"}).encode()))
        rows = self.run_("video")
        self.assertEqual((rows["video:A01"]["state"], rows["video:A02"]["state"]), ("rejected", "ready"))   # it did leave this machine
        self.assertIn("prompt blocked", rows["video:A01"]["error"])
        rows = self.run_("video")                    # the next run's one request is not spent on being refused again
        self.assertEqual((rows["video:A01"]["state"], rows["video:A02"]["state"]), ("ready", "running"))
        self.assertIn("prompt blocked", rows["video:A01"]["last_error"])
        self.assertEqual(len(self.http.sent("POST")), 2)
        rows = self.run_("video:A01", "video:A04", max_new_jobs=2)      # with room for it, it is sent again, last
        self.assertEqual((rows["video:A01"]["state"], rows["video:A04"]["state"]), ("running", "running"))
        prompts = [c["payload"]["prompt"] for c in self.http.sent("POST")]
        plan = self.plan()
        self.assertEqual(prompts, [plan.request(f"video:{shot}").prompt for shot in ("A01", "A02", "A04", "A01")])
        self.assertEqual(len(self.saved("attempts.json")[self.job_of("video:A01")]["rejections"]), 1)

    def test_what_never_left_this_machine_uses_no_turn_up(self):
        self.queue()
        real = Adapters.build

        def build(adapters, request, route, job):
            if request.id == "video:A01":
                raise FilmError("stills/A01.png changed after the request was prepared")
            return real(adapters, request, route, job)
        with mock.patch.object(Adapters, "build", build):
            rows = self.run_("video")
        self.assertEqual((rows["video:A01"]["state"], rows["video:A01"]["error"]),
                         ("rejected", "not sent: stills/A01.png changed after the request was prepared"))
        self.assertEqual((self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]), ("rejected", 0))
        self.assertEqual((rows["video:A02"]["state"], len(self.http.sent("POST"))), ("running", 1))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # put right: sent at once, not last

    def test_a_disk_that_fails_ends_the_run_with_nothing_sent(self):
        self.queue()
        with mock.patch.object(Adapters, "build", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                self.run_("video")
        self.assertEqual(self.http.calls, [])
        job = self.saved("attempts.json")[self.job_of("video:A01")]
        self.assertEqual((job["state"], job["refused_by_provider"], self.spend()["video:A01"]["amount"]), ("rejected", False, 0))
        self.assertEqual(len(self.saved("attempts.json")), 1)           # and no request after it was begun

    def test_a_command_stopped_while_sending_leaves_the_attempt_open(self):
        def stopped(call):
            raise KeyboardInterrupt()
        self.http.on("POST", FAL_QUEUE, stopped)
        with self.assertRaises(KeyboardInterrupt):
            self.run_("video")
        self.assertEqual((self.states()["video:A01"], self.spend()["video:A01"]["state"], self.spend()["video:A01"]["amount"]),
                         ("outcome_unknown", "reserved", 2.838))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")
        self.assertEqual(len(self.http.sent("POST")), 1)                # whether it arrived is not known: never sent again

    def test_a_result_fetched_by_hand_settles_a_submission_that_got_no_answer(self):
        at_the_kill = {}

        def killed(call):
            for name in ("attempts.json", "spend.json"):        # the journal as a killed process leaves it
                at_the_kill[name] = (self.work / "journal" / name).read_text()
            raise KeyboardInterrupt()
        self.http.on("POST", FAL_QUEUE, killed)
        with self.assertRaises(KeyboardInterrupt):
            self.run_("video:A01")
        for name, text in at_the_kill.items():
            self.put(f"journal/{name}", text)
        attempt = self.job_of("video:A01")
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.spend()["video:A01"]["state"]), ("submitting", "reserved"))
        # the maker finds the job on fal's own pages, done and charged, and brings its clip
        row = self.do("import_asset", attempt, clip(6, (640, 360), 30, sound=True),
                      {"source_job_id": "r77", "amount": 2.9, "confirmed": True})
        record = self.spend()["video:A01"]
        self.assertEqual((row["state"], record["state"], record["amount"], record["confirmed"]), ("succeeded", "accepted", 2.9, True))
        self.assertEqual(self.saved("attempts.json")[attempt]["ticket"], {"provider": "fal", "id": "r77"})
        self.assertEqual((self.states()["video:A01"], len(self.http.sent("POST"))), ("accepted", 1))

    def test_a_request_that_is_out_is_not_started_in_another_form(self):
        first = self.run_("video:A01", handoff=True)["video:A01"]       # a connected tool is making it, and being charged
        self.film.SHOTS["act1"][0]["motion"] = "Mist drifts slowly."    # one word in the shot's prompt
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "held")
        self.assertEqual([(e["attempt_id"], e["state"]) for e in row["earlier_attempts"]], [(first["attempt_id"], "waiting_for_asset")])
        self.assertIn(f"import --job {first['attempt_id']} --file FILE", row["earlier_attempts"][0]["next"])
        self.assertEqual((self.http.calls, len(self.saved("attempts.json"))), ([], 1))
        with lock(self.film.SLUG):                  # and whoever starts it past the run is refused as well
            engine = self.engine()
            assets, _ = engine.journal.survey()
            request = engine.plan.request("video:A01")
            with self.assertRaises(FilmError) as caught:
                engine._start(request, engine.plan.routes[request.route], assets, False)
        self.assertIn("an earlier attempt at it is waiting for asset and may still be charged", str(caught.exception))
        # it has not dropped out of sight: the request's row names it, and so does the list of open attempts
        code, status, _ = self.call("status", self.film_dir)
        listed = status["open_attempts_not_shown_above"]
        self.assertEqual([(e["attempt_id"], e["state"], e["why"]) for e in listed],
                         [(first["attempt_id"], "waiting_for_asset", "an attempt at an earlier form of this request")])
        self.assertEqual(next(r for r in status["requests"] if r["request_id"] == "video:A01")["earlier_attempts"][0]["attempt_id"],
                         first["attempt_id"])
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 2.838})     # what was set aside for it is still held
        self.do("reconcile", first["attempt_id"], failed=True, amount=0)                # given up: nothing was charged
        self.queue()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        self.assertEqual((self.do("strays"), len(self.http.sent("POST"))), ([], 1))

    def test_an_earlier_job_is_asked_after_before_its_request_is_started_anew(self):
        self.queue()
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "IN_PROGRESS"}), Unreachable("no answer"), ok({"status": "COMPLETED"}))
        first = self.run_("video:A01")["video:A01"]
        self.film.SHOTS["act1"][0]["motion"] = "Mist drifts slowly."
        row = self.run_("video:A01")["video:A01"]    # still being made at fal
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("held", 1))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "held")        # fal could not be asked just now
        with lock(self.film.SLUG):
            engine = self.engine()
            engine.run(["video:A02"], max_new_jobs=0)       # another request's run leaves it alone
            self.assertEqual(engine.stray_errors, {})
        row = self.run_("video:A01")["video:A01"]    # done: its clip is kept, and the request starts in its new form
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("running", 2))
        done = self.saved("attempts.json")[first["attempt_id"]]
        self.assertEqual((done["state"], (self.work / done["asset"]["path"]).read_bytes()), ("succeeded", self.returned))
        self.assertFalse((self.work / "clips/A01.mp4").exists())        # not the clip the film asks for now
        self.assertEqual(self.do("strays"), [])

    def test_a_job_of_a_shot_the_film_dropped_is_still_collected(self):
        self.queue()
        self.http.on("GET", f"{FAL_JOB}r1/status$", Unreachable("no answer"), ok({"status": "COMPLETED"}))
        first = self.run_("video:A05")["video:A05"]
        del self.film.SHOTS["act1"][4]              # the shot is cut from the film while its clip is being made
        self.put("timeline.json", json.dumps(timeline.build(self.film)))
        self.assertNotIn("video:A05", self.states())
        with lock(self.film.SLUG):
            engine = self.engine()
            engine.run(max_new_jobs=0)
            listed = engine.strays()
        self.assertEqual([(e["attempt_id"], e["state"], e["why"], e["error"]) for e in listed],
                         [(first["attempt_id"], "running", "the film no longer makes this request", "no answer")])
        self.run_(max_new_jobs=0)
        done = self.saved("attempts.json")[first["attempt_id"]]
        self.assertEqual((done["state"], self.spend()["video:A05"]["state"], self.do("strays")), ("succeeded", "accepted", []))
        self.assertFalse((self.work / "clips/A05.mp4").exists())

    def test_after_the_last_take_the_request_itself_has_to_change(self):
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]}, takes={"video:A01": 9})
        self.queue()
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "FAILED", "error": "content policy"}))
        self.run_("video:A01")
        for row in (self.run_("video:A01")["video:A01"], self.run_("video:A01")["video:A01"]):
            self.assertEqual(row["state"], "failed")
            self.assertIn("this was take 9, the last there is", row["next"])
            self.assertNotIn("= 10", row["next"])
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]}, takes={"video:A02": 8})
        self.http.on("GET", f"{FAL_JOB}r2/status$", ok({"status": "FAILED", "error": "content policy"}))
        self.run_("video:A02")
        self.assertIn("PRODUCTION['takes']['video:A02'] = 9", self.run_("video:A02")["video:A02"]["next"])

    def test_unattended_buys_no_clip_a_person_would_have_to_look_at(self):
        spoken = dict(clip_model="fal:seedance-2.5", overrides={"video:A03": "fal:seedance-2.5-reference"})
        self.choose(**spoken, execution_mode="unattended")
        self.allow(budgets={"fal_usd": 50}, prices={"fal:seedance-2.5-reference": {"per_second": 0.5, **QUOTE}})
        self.queue()
        for only in (("video:A03",), ()):
            with self.assertRaises(FilmError) as caught:
                self.run_(*only)
            self.assertIn("unattended: someone speaks in ['video:A03']", str(caught.exception))
        self.nothing_sent()
        self.choose(**spoken)                       # with someone there, it is made and waits to be seen
        self.http.on("GET", "v3.fal.media", data(clip(7, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        in_the_cut = (self.work / "clips/A03.mp4").read_bytes()
        self.run_("video:A03")
        row = self.run_("video:A03")["video:A03"]
        self.assertEqual((row["state"], self.spend()["video:A03"]["state"]), ("review", "generated_review_pending"))
        self.assertEqual((self.work / "clips/A03.mp4").read_bytes(), in_the_cut)       # not in the cut until it was seen

    def test_a_job_named_by_hand_is_checked_like_one_the_provider_named(self):
        self.queue(Unreachable("no answer from queue.fal.run: TimeoutError"))
        self.run_("video:A01")
        lost = self.job_of("video:A01")
        ticket = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}
        for wrong, needle in (({**ticket, "id": 7}, "named by its request id, as text"),
                              ({**ticket, "status_url": "https://elsewhere.example.test/r7/status"}, "its own HTTPS queue host"),
                              ({**ticket, "response_url": None}, "its own HTTPS queue host"),
                              ({**ticket, "status_url": f"https://{FAL_QUEUE}:8443/bytedance/seedance-2.5/requests/r7/status"}, "its own HTTPS queue host"),
                              ({**ticket, "response_url": f"https://someone:pw@{FAL_QUEUE}/bytedance/seedance-2.5/requests/r7"}, "its own HTTPS queue host"),
                              ({**ticket, "status_url": f"https://{FAL_QUEUE}:port/r7/status"}, "its own HTTPS queue host"),
                              ({**ticket, "provider": "gemini"}, "another provider"), ([ticket], "another provider"), ({}, "another provider")):
            with self.assertRaises(FilmError) as caught:
                self.do("reconcile", lost, ticket=wrong)
            self.assertIn(needle, str(caught.exception))
        self.assertEqual(self.states()["video:A01"], "outcome_unknown")
        self.assertEqual(self.do("reconcile", lost, ticket=ticket)["state"], "running")
        with self.assertRaises(FilmError) as caught:        # a job on record is asked after, not named a second time
            self.do("reconcile", lost, ticket=ticket)
        self.assertIn("with its job on record already", str(caught.exception))
        out = self.run_("video:A02", handoff=True)["video:A02"]         # written out for a connected tool
        with self.assertRaises(FilmError) as caught:
            self.do("reconcile", out["attempt_id"], ticket={**ticket, "id": "r8"})
        self.assertIn("the tool's own job id goes in that receipt as source_job_id", str(caught.exception))
        self.assertEqual(self.states()["video:A02"], "waiting_for_asset")
        for receipt in ([1, 2], 5, "a receipt"):    # and its receipt is one JSON object
            with self.assertRaises(FilmError) as caught:
                self.do("import_asset", out["attempt_id"], clip(6, (1280, 720), 30, sound=True), receipt)
            self.assertIn("the receipt must be one JSON object", str(caught.exception))
        done = self.do("import_asset", out["attempt_id"], clip(6, (1280, 720), 30, sound=True), {"source_job_id": "r8"})
        self.assertEqual((done["state"], self.saved("accepted.json")["video:A02"]["source_job_id"]), ("succeeded", "r8"))

    def test_a_route_that_answers_in_the_request_has_no_job_to_name(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", Unreachable("no answer"))
        row = self.run_("image:A01")["image:A01"]
        with self.assertRaises(FilmError) as caught:
            self.do("reconcile", row["attempt_id"], ticket={"provider": "gemini", "id": "abc"})
        self.assertIn("answers in the request itself: there is no job to ask after", str(caught.exception))
        self.assertEqual(self.do("reconcile", row["attempt_id"], failed=True, amount=0)["state"], "failed")

    def test_a_result_that_is_in_but_could_not_be_put_in_place_says_so(self):
        self.queue()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        failing = FilmError("video:A01: writing the clip at the film's size and frame rate failed: Conversion failed!")
        with mock.patch.object(journaling, "conform", side_effect=failing):
            row = self.run_("video:A01")["video:A01"]
        attempt = row["attempt_id"]                 # collected, measured and paid for; only its place in the film is empty
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.spend()["video:A01"]["state"]), ("succeeded", "accepted"))
        self.assertEqual((row["state"], row["error"]), ("made", str(failing)))
        self.assertIn(f"only has to be put in place: run the command again, or python -m studio.produce install "
                      f"{planning._film_arg(self.film)} --job {attempt}. Nothing is sent again", row["next"])
        self.assertNotIn("reconcile", row["next"])
        with self.assertRaises(FilmError) as caught:        # nothing about it is for the provider's record to settle
            self.do("reconcile", attempt, failed=True)
        self.assertIn("this attempt has its result", str(caught.exception))
        self.assertEqual(self.states()["video:A01"], "made")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], (self.work / "clips/A01.mp4").is_file(), len(self.http.sent("POST"))), ("cached", True, 1))


# ------------------------------------------------------------------------------------------------ what the provider's own record says
class Settling(Studio):
    """reconcile and import: an attempt settled from what the provider's own pages show."""

    TICKET = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}

    def setUp(self):
        super().setUp()
        self.write(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 3})          # one clip (2.838), not two
        self.local()
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r\\d+$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"), fal_job(8))

    def money(self, request_id="video:A01"):
        record = self.spend()[request_id]
        return record["state"], record["amount"], record["confirmed"]

    def totals(self):
        return self.engine().journal.ledger.totals()

    def unanswered(self) -> str:
        """The first clip is sent and gets no answer: its attempt."""
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")
        return self.job_of("video:A01")

    def test_a_job_that_turns_up_after_its_attempt_was_given_up_is_set_aside_for_again(self):
        attempt = self.unanswered()
        self.assertEqual(self.do("reconcile", attempt, failed=True, amount=0)["state"], "failed")     # nothing on fal's pages
        self.assertEqual((self.money(), self.totals()), (("failed", 0, True), {"fal_usd": 0}))
        self.assertEqual(self.do("reconcile", attempt, ticket=self.TICKET)["state"], "running")       # ... and there it is
        # "nothing was charged" was said of a failure: a job that is being made will cost what a clip costs
        self.assertEqual((self.money(), self.totals()), (("submitted", 2.838, False), {"fal_usd": 2.838}))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual((self.money(), self.totals()), (("accepted", 2.838, False), {"fal_usd": 2.838}))
        row = self.run_("video:A02")["video:A02"]   # which the budget of 3 has no second one of
        self.assertEqual(row["state"], "missing")
        self.assertIn("would take fal_usd past its budget of 3 (2.838 set aside or spent)", row["error"])
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_what_a_result_came_to_can_be_put_on_record_afterwards(self):
        attempt = self.unanswered()
        self.do("reconcile", attempt, ticket=self.TICKET)
        self.assertEqual(self.do("reconcile", attempt, amount=2.61)["state"], "running")     # read off fal's pages while it is made
        self.assertEqual(self.money(), ("submitted", 2.61, True))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(self.money(), ("accepted", 2.61, True))                             # a figure that was read off stands
        code, row, _ = self.call("reconcile", self.film_dir, "--job", attempt, "--charged", "2.7")   # and can be put right
        self.assertEqual((code, row["state"], self.money(), self.totals()), (0, "succeeded", ("accepted", 2.7, True), {"fal_usd": 2.7}))
        self.assertEqual((self.states()["video:A01"], len(self.http.sent("POST"))), ("accepted", 1))

    def test_a_failure_that_was_charged_more_than_a_clip_costs_stays_at_that(self):
        attempt = self.unanswered()
        self.do("reconcile", attempt, failed=True, amount=3.5)
        self.assertEqual(self.do("reconcile", attempt, ticket=self.TICKET)["state"], "running")
        self.assertEqual(self.money(), ("submitted", 3.5, True))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual((self.money(), self.totals()), (("accepted", 3.5, True), {"fal_usd": 3.5}))

    def test_a_job_on_record_is_not_replaced_by_another(self):
        self.http.on("POST", FAL_QUEUE, fal_job(8))
        self.http.on("GET", f"{FAL_JOB}r8/status$", ok({"status": "FAILED", "error": "the worker was lost"}), ok({"status": "COMPLETED"}))
        self.run_("video:A01")
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], self.money()), ("failed", ("failed", 2.838, False)))
        attempt, own = row["attempt_id"], {**self.TICKET, "id": "r8", "status_url": f"{FAL_JOB}r8/status", "response_url": f"{FAL_JOB}r8"}
        with self.assertRaises(FilmError) as caught:
            self.do("reconcile", attempt, ticket=self.TICKET)       # r7 is some other request's job
        self.assertIn("this attempt's job is on record already (r8); another job would be another request", str(caught.exception))
        self.assertEqual(self.saved("attempts.json")[attempt]["ticket"]["id"], "r8")
        # fal's pages show r8 was picked up again after all: it is asked after once more, under its own name
        self.assertEqual(self.do("reconcile", attempt, ticket=own)["state"], "running")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual((self.money(), len(self.http.sent("POST"))), (("accepted", 2.838, False), 1))

    def test_the_file_of_an_attempt_that_was_given_up_can_still_be_taken(self):
        attempt = self.unanswered()
        self.do("reconcile", attempt, failed=True, amount=0)
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual(row["state"], "failed")
        self.assertIn("PRODUCTION['takes']['video:A01'] = 2", row["next"])
        self.assertIn(f"take it without asking again: python -m studio.produce import {planning._film_arg(self.film)} "
                      f"--job {attempt} --file FILE", row["next"])
        # the job is on fal's pages after all, finished: its clip is fetched there by hand
        done = self.do("import_asset", attempt, clip(6, (640, 360), 30, sound=True), {"source_job_id": "r7"})
        self.assertEqual((done["state"], done["file"]), ("succeeded", "clips/A01.mp4"))
        self.assertEqual((self.money(), self.totals()), (("accepted", 2.838, False), {"fal_usd": 2.838}))
        self.assertEqual(self.saved("attempts.json")[attempt]["ticket"], {"provider": "fal", "id": "r7"})
        self.assertEqual((self.states()["video:A01"], len(self.http.sent("POST"))), ("accepted", 1))

    def test_an_attempt_that_never_started_has_no_file_to_take(self):
        self.http.on("POST", FAL_QUEUE, Response(422, {}, json.dumps({"detail": "prompt blocked"}).encode()))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "rejected")
        attempt, before = self.job_of("video:A01"), self.saved("attempts.json")
        for refused in (lambda: self.do("import_asset", attempt, clip(6, (640, 360), 30, sound=True)),
                        lambda: self.do("reconcile", attempt, failed=True), lambda: self.do("reconcile", attempt, amount=1),
                        lambda: self.do("reconcile", attempt, ticket=self.TICKET)):
            with self.assertRaises(FilmError) as caught:
                refused()
            self.assertIn("refused before anything was started", str(caught.exception))
        self.assertEqual((self.saved("attempts.json"), self.money()), (before, ("rejected", 0, False)))

    def test_what_reconcile_has_to_be_told(self):
        attempt = self.unanswered()
        for told, needle in (({}, "say what the provider's own record shows"),
                             ({"ticket": self.TICKET, "failed": True}, "say which"),
                             ({"amount": -1}, "the charged amount"), ({"amount": float("nan")}, "the charged amount"),
                             ({"failed": True, "amount": float("inf")}, "the charged amount")):
            with self.assertRaises(FilmError) as caught:
                self.do("reconcile", attempt, **told)
            self.assertIn(needle, str(caught.exception))
        with self.assertRaises(FilmError) as caught:
            self.do("reconcile", "f" * 64, amount=1)
        self.assertIn("no attempt", str(caught.exception))
        self.assertEqual((self.states()["video:A01"], self.money()), ("outcome_unknown", ("reserved", 2.838, False)))
        for text in ("null", "[]", '"r7"'):          # the job is one JSON object
            code, out, err = self.call("reconcile", self.film_dir, "--job", attempt, "--ticket", self.put("incoming/ticket.json", text))
            self.assertEqual((code, out), (2, None))
            self.assertIn("--ticket: the file has to hold the provider's job as one JSON object", err)
        code, out, err = self.call("reconcile", self.film_dir, "--job", attempt)
        self.assertEqual(code, 2)
        self.assertIn("say what the provider's own record shows", err)
        self.assertEqual(self.states()["video:A01"], "outcome_unknown")
        code, out, _ = self.call("reconcile", self.film_dir, "--job", attempt, "--ticket",
                                 self.put("incoming/ticket.json", json.dumps(self.TICKET)))
        self.assertEqual((code, out["state"]), (0, "running"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        for told in ({"failed": True}, {"ticket": self.TICKET}):       # a result is not given up, nor asked after again
            with self.assertRaises(FilmError) as caught:
                self.do("reconcile", attempt, **told)
            self.assertIn("this attempt has its result. Only what it was charged can still be put right", str(caught.exception))
        self.assertEqual((self.money(), len(self.http.sent("POST"))), (("accepted", 2.838, False), 1))


# ------------------------------------------------------------------------------------------------ how long is said when it is sent
class Lengths(Studio):
    def test_a_cut_timed_again_does_not_buy_the_song_again(self):
        self.choose(music_model="gemini:lyria-3-pro-preview")
        self.allow(budgets={"gemini_usd": 5})
        mp3 = tone(40, 44100, 2, "mp3").read_bytes()
        self.http.on("POST", "/v1beta/interactions$", ok({"id": "int-9", "status": "completed", "steps": [
            {"type": "model_output", "content": [{"type": "audio", "mime_type": "audio/mpeg", "data": b64(mp3)}]}]}))
        self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "succeeded")
        before, route = self.plan().request("music:M1_s1"), routes.resolve("gemini:lyria-3-pro-preview", "music")
        self.assertTrue(self.http.calls[0]["payload"]["input"].endswith("Instrumental only, no vocals. About 22 seconds long."))
        self.assertTrue(before.prompt.endswith("Instrumental only, no vocals."))       # what it is; not where it sits
        self.film.SHOTS["act1"][0]["dur"] = 6       # the first shot runs a second longer; the take of forty still covers the cue
        after = self.plan().request("music:M1_s1")
        self.assertEqual((after.prompt, after.fingerprint({})), (before.prompt, before.fingerprint({})))
        self.assertNotEqual(after.ask, before.ask)
        self.assertTrue(planning.prompt_as_sent(after, route).endswith("no vocals. About 23 seconds long."))
        self.assertEqual(self.states()["music:M1_s1"], "accepted")
        self.assertEqual(self.run_("music:M1_s1")["music:M1_s1"]["state"], "cached")
        self.assertEqual((len(self.http.sent("POST")), len(self.saved("spend.json"))), (1, 1))

    def test_a_request_written_out_carries_its_prompt_as_it_is_to_be_sent(self):
        self.choose(music_model="runway:lyria-3-pro")
        self.allow(budgets={"runway_credits": 500}, prices={"runway:lyria-3-pro": {"base": 40, **QUOTE}})
        note = json.loads(Path(self.run_("music:M2_s1")["music:M2_s1"]["handoff"]).read_text())
        self.assertTrue(note["prompt"].endswith("Instrumental only, no vocals. About 36 seconds long."))
        self.assertEqual(note["prompt"], note["request"]["prompt"] + " About 36 seconds long.")
        self.assertIn('the words under "prompt"', note["note"])

    def test_a_refused_speaking_clip_can_be_sent_again_after_its_shot_was_timed_again(self):
        self.choose(overrides={"video:A03": "fal:seedance-2.5-reference"})
        self.allow(budgets={"fal_usd": 50}, prices={"fal:seedance-2.5-reference": {"per_second": 0.5, **QUOTE}})
        self.local()
        refusal = Response(422, {}, json.dumps({"detail": "duration must be one of 4, 8, 12"}).encode())
        self.http.on("POST", FAL_QUEUE, refusal, refusal, fal_job(1))
        self.assertEqual(self.run_("video:A03")["video:A03"]["state"], "rejected")
        attempt, guides = self.job_of("video:A03"), self.work / "journal/conditioning"
        first, = guides.glob(f"{attempt}.*.mp3")
        self.film.SHOTS["act1"][2]["dur"] = 7       # the maker gives the shot a length fal takes
        self.put("timeline.json", json.dumps(timeline.build(self.film)))
        self.assertEqual((self.plan().request("video:A03").ask["seconds"], self.job_of("video:A03")), (8, attempt))
        self.assertEqual(self.run_("video:A03")["video:A03"]["state"], "rejected")     # sent with a guide of its new length
        self.assertEqual(self.http.sent("POST")[1]["payload"]["duration"], "8")
        second, = (g for g in guides.glob(f"{attempt}.*.mp3") if g != first)
        self.assertEqual(self.http.sent("POST")[1]["payload"]["audio_urls"], ["data:audio/mpeg;base64," + b64(second.read_bytes())])
        self.assertAlmostEqual(probe(second, "music")["duration"], 8.0, delta=0.1)
        self.assertAlmostEqual(probe(first, "music")["duration"], 7.0, delta=0.1)      # the earlier guide stays
        second.write_bytes(b"cut short")            # a guide that is no longer what its record says is made again
        self.assertEqual(self.run_("video:A03")["video:A03"]["state"], "running")
        self.assertAlmostEqual(probe(second, "music")["duration"], 8.0, delta=0.1)
        self.assertEqual(self.http.sent("POST")[2]["payload"]["audio_urls"], ["data:audio/mpeg;base64," + b64(second.read_bytes())])
        self.assertEqual(len(list(guides.glob("*.mp3"))), 2)

    def test_a_file_gemini_sends_on_is_fetched_there_without_the_key(self):
        self.choose(clip_model="gemini:gemini-omni-1.2-flash", overrides={"video:A03": LOCAL["video"], "video:A06": LOCAL["video"]})
        self.allow(budgets={"gemini_usd": 5})
        self.local()
        film_clip = clip(6, (1280, 720), 30, sound=True).read_bytes()
        answer = lambda n: ok({"id": f"int-{n}", "status": "completed", "outputs": [
            {"type": "video", "mime_type": "video/mp4", "uri": f"{GEMINI}/v1beta/files/f{n}:download?alt=media"}]})
        self.http.on("POST", "/v1beta/interactions$", answer(1), answer(2))
        self.http.on("GET", "/v1beta/interactions/int-2$", answer(2))
        self.http.on("GET", "/v1beta/files/f1", Response(302, {"Location": "https://storage.example.test/signed/clip.mp4?sig=1"}, b""))
        self.http.on("GET", "/v1beta/files/f2", Response(302, {"location": "http://storage.example.test/plain/clip.mp4"}, b""))
        self.http.on("GET", "https://storage.example.test", data(film_clip, "video/mp4"))
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], (self.work / row["original"]).read_bytes()), ("succeeded", film_clip))
        asked, onward = self.http.sent("GET")
        self.assertEqual((asked["headers"]["x-goog-api-key"], asked["follow"]), ("g-key", False))
        self.assertEqual((onward["url"], onward["headers"], onward["follow"]),
                         ("https://storage.example.test/signed/clip.mp4?sig=1", {}, True))
        row = self.run_("video:A02")["video:A02"]    # sent on to an address without HTTPS: not gone after
        self.assertEqual(row["state"], "running")
        row = self.run_("video:A02")["video:A02"]
        self.assertEqual(row["state"], "running")
        self.assertIn("could not be fetched", row["error"])
        self.assertFalse([c for c in self.http.calls if c["url"].startswith("http://")])



# ------------------------------------------------------------------------------------------------ a command that ended half way
class Died(BaseException):
    """The process is gone (killed, the power cut): nothing after this point runs."""


class Healing(Studio):
    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()

    def money(self, request_id="video:A01"):
        record = self.spend().get(request_id)
        return record and (record["state"], record["amount"])

    def test_a_refusal_half_written_down_owes_nothing_and_can_be_sent_again(self):
        refusal = Response(422, {}, json.dumps({"detail": "duration must be 4 to 30"}).encode())
        self.http.on("POST", FAL_QUEUE, refusal, fal_job(4))
        with mock.patch.object(Ledger, "release", side_effect=Died()):      # it ends between the journal's two files
            with self.assertRaises(Died):
                self.run_("video:A01")
        attempt = self.job_of("video:A01")
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.money()), ("rejected", ("reserved", 2.838)))
        self.assertEqual(self.states()["video:A01"], "rejected")            # whichever command comes next puts it right
        self.assertEqual((self.money(), self.engine().journal.ledger.totals()), (("rejected", 0), {"fal_usd": 0}))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        self.assertEqual((len(self.http.sent("POST")), self.money()), (2, ("submitted", 2.838)))

    def test_an_attempt_on_record_without_its_money_has_it_set_aside(self):
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        with mock.patch.object(Ledger, "reserve", side_effect=Died()):      # it ends before anything was set aside
            with self.assertRaises(Died):
                self.run_("video:A01")
        attempt = self.job_of("video:A01")
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.money(), self.http.calls), ("submitting", None, []))
        self.allow(budgets={"fal_usd": 1})          # whatever the budget says now: the attempt is there
        self.assertEqual(self.states()["video:A01"], "outcome_unknown")
        record = self.spend()["video:A01"]
        self.assertEqual((record["state"], record["amount"], record["restored"], record["confirmed"], record["unit"]),
                         ("reserved", 2.838, True, False, "fal_usd"))
        rows = self.run_("video:A01", "video:A02")
        self.assertEqual(rows["video:A01"]["state"], "outcome_unknown")     # whether it was sent is not known: not sent blind
        self.assertIn("past its budget of 1 (2.838 set aside or spent)", rows["video:A02"]["error"])
        self.assertEqual(self.http.calls, [])
        row = self.do("reconcile", attempt, failed=True, amount=0)          # the provider's own record shows no such job
        self.assertEqual((row["state"], self.money()), ("failed", ("failed", 0)))
        # a record that does not say what its route costs is set aside as unknown, not as nothing known to be owed
        jobs = self.saved("attempts.json")
        jobs[attempt]["route_spec"].update(per_second=None, base=None)
        self.put("journal/attempts.json", json.dumps(jobs))
        self.put("journal/spend.json", "[]")
        self.states()
        record = self.spend()["video:A01"]
        self.assertEqual((record["state"], record["amount"], record.get("price_unknown"), record["restored"]), ("failed", 0, True, True))

    def test_a_finished_attempt_whose_money_went_missing_is_accounted_for(self):
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.http.on("GET", "/status$", ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{FAL_JOB}r1$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))
        self.run_("video:A01")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        (self.work / "journal/spend.json").unlink()                         # the file is lost, or came from elsewhere without it
        self.assertEqual(self.states()["video:A01"], "accepted")
        self.assertEqual((self.money(), self.engine().journal.ledger.totals()), (("accepted", 2.838), {"fal_usd": 2.838}))


# ------------------------------------------------------------------------------------------------ loading a saved version
class Shelf:
    """A bucket that is a folder: a version's files as they were when it was saved."""

    def __init__(self, root: Path):
        self.root = root

    def keep(self, name: str, path: str):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    def download(self, name, path, generation=None, size=None):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(self.root / name, path)


JOURNAL_FILES = ("attempts.json", "spend.json", "accepted.json")


class Loading(Studio):
    """python -m studio.store pull: the journal is merged, never written over (studio.journal.merge)."""

    def setUp(self):
        super().setUp()
        self.choose(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()
        self.shelf, self.log = Shelf(Path(self.tmp.name) / "shelf"), []
        jobs = iter(range(1, 100))
        self.http.on("POST", FAL_QUEUE, lambda call: fal_job(next(jobs)))
        self.http.on("GET", "/status$", ok({"status": "IN_PROGRESS"}))
        self.http.on("GET", f"{FAL_JOB}r\\d+$", ok({"video": {"url": "https://v3.fal.media/files/a/out.mp4"}}))
        self.http.on("GET", "v3.fal.media", data(clip(6, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))

    def done(self, n):
        self.http.on("GET", f"{FAL_JOB}r{n}/status$", ok({"status": "COMPLETED"}))

    def version(self, number=1) -> dict:
        """What `studio.store save` records of the work folder as it is now; its files go on the shelf."""
        plan = storing.collect(str(self.film_dir), str(self.work), "demo")
        files = {}
        for key, path in plan.files.items():
            sha = storing.hash_file(path)[0]
            files[key] = {"object": f"films/demo/{key}.{sha[:12]}", "bytes": os.path.getsize(path), "sha256": sha}
            self.shelf.keep(files[key]["object"], path)
        return {"version": number, "layout": plan.layout, "records": dict(plan.records), "files": files, "renders": {}}

    def pull(self, version):
        self.log = []
        store = storing.Store(self.shelf, log=self.log.append)
        store.record = lambda area, film, number=None: version
        return store.pull("films", "demo", str(self.work))

    def journal(self) -> dict:
        return {name: (self.work / "journal" / name).read_text() for name in JOURNAL_FILES if (self.work / "journal" / name).exists()}

    def elsewhere(self, before: dict):
        """The work folder as another machine has it: its journal as it was at ``before``, knowing nothing since."""
        for name in JOURNAL_FILES:
            if name in before:
                self.put(f"journal/{name}", before[name])
            else:
                (self.work / "journal" / name).unlink(missing_ok=True)

    def refused_elsewhere(self):
        """Another machine was refused the first clip twice, and saved a version: (the attempt, that version). This
        folder is left as it was before, with the next submission to be taken as job r7."""
        refusal = Response(429, {}, json.dumps({"detail": "rate limited, try again"}).encode())
        before = self.journal()
        self.http.on("POST", FAL_QUEUE, refusal, refusal, lambda call: fal_job(7))
        for _ in range(2):                          # two refusals: four writes of the attempt's record
            self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "rejected")
        attempt, there = self.job_of("video:A01"), self.version()
        self.elsewhere(before)
        return attempt, there

    def test_what_was_started_since_the_version_stays_on_record(self):
        self.done(1)
        self.run_("video:A02")
        self.assertEqual(self.run_("video:A02")["video:A02"]["state"], "succeeded")    # an earlier clip, bought and in place
        version = self.version()
        self.assertTrue(set(storing.JOURNAL) <= set(version["records"]))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")      # sent since: being made at fal
        attempt, before = self.job_of("video:A01"), self.journal()
        self.pull(version)
        self.assertEqual(self.journal(), before)    # nothing of it went back to the day of the version
        self.assertIn("journal: merged, not replaced. 0 attempts and 0 accepted files taken from the version; "
                      "1 attempts started here that it does not have stay on record", " ".join(self.log))
        row = self.run_("video:A01")["video:A01"]   # asked after, not sent a second time
        self.assertEqual((row["state"], row["attempt_id"], len(self.http.sent("POST"))), ("running", attempt, 2))
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 5.676})

    def test_what_another_machine_did_is_added(self):
        self.done(1)
        self.run_("video:A02")
        self.assertEqual(self.run_("video:A02")["video:A02"]["state"], "succeeded")
        theirs, there = self.job_of("video:A02"), self.version()          # as the other machine saved it
        # this machine never saw that attempt, and has started one of its own
        for name in JOURNAL_FILES:
            (self.work / "journal" / name).unlink()
        (self.work / "clips/A02.mp4").unlink()
        shutil.rmtree(self.work / "journal/media")
        self.local()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        mine = self.job_of("video:A01")
        self.assertEqual(set(self.saved("attempts.json")), {mine})
        self.pull(there)
        jobs = self.saved("attempts.json")
        self.assertEqual((jobs[mine]["state"], jobs[theirs]["state"]), ("running", "succeeded"))
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 5.676})    # both are money set aside or spent
        self.assertIn("1 attempts and 1 accepted files taken from the version; 1 attempts started here", " ".join(self.log))
        states = self.states()
        self.assertEqual((states["video:A01"], states["video:A02"]), ("running", "accepted"))
        self.assertEqual(self.run_("video:A02")["video:A02"]["state"], "cached")       # theirs is not bought again here
        self.assertEqual(len(self.http.sent("POST")), 2)

    def test_an_earlier_version_does_not_take_an_attempt_back(self):
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "IN_PROGRESS"}), ok({"status": "COMPLETED"}))
        self.run_("video:A01")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        attempt, early = self.job_of("video:A01"), self.version(1)
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        late, done = self.version(2), self.journal()
        self.pull(early)                            # the version of the day before: the clip is not "being made" again
        self.assertEqual(self.journal(), done)
        self.assertEqual(self.states()["video:A01"], "accepted")
        # and a folder that only knows the earlier day takes what the later version has
        for key, name in storing.JOURNAL.items():
            self.put(f"journal/{name}", early["records"][key])
        (self.work / "clips/A01.mp4").unlink()
        self.assertEqual(self.saved("attempts.json")[attempt]["state"], "running")
        self.pull(late)
        self.assertEqual((self.saved("attempts.json")[attempt]["state"], self.spend()["video:A01"]["state"]), ("succeeded", "accepted"))
        self.assertEqual((self.states()["video:A01"], len(self.http.sent("POST"))), ("accepted", 1))

    def test_a_loaded_file_is_answered_for_by_the_record_that_names_it(self):
        version = self.version()
        was = (self.work / "stills/A01.png").read_bytes()
        self.put("stills/A01.png", picture("another look"))         # the picture is made again after the version was saved
        self.local()                                                # ... and taken as the film's
        mine = self.saved("accepted.json")["image:A01"]
        self.assertEqual((self.states()["image:A01"], mine["sha256"]), ("accepted", file_hash(self.work / "stills/A01.png")))
        self.pull(version)                          # the version's picture is back in its place, and its record with it
        self.assertEqual((self.work / "stills/A01.png").read_bytes(), was)
        record = self.saved("accepted.json")["image:A01"]
        self.assertEqual(record, json.loads(version["records"]["journal/accepted.json"])["image:A01"])
        self.assertNotEqual(record["sha256"], mine["sha256"])
        self.assertEqual(self.states()["image:A01"], "accepted")

    def test_the_go_ahead_given_here_is_not_changed_by_a_load(self):
        version = self.version()
        self.allow(budgets={"fal_usd": 80})         # the maker raised the budget after the version was saved
        mine = (self.work / "production.json").read_text()
        self.pull(version)
        self.assertEqual((self.work / "production.json").read_text(), mine)
        self.assertIn("production.json: the one in", " ".join(self.log))
        (self.work / "production.json").unlink()    # a folder without one gets the version's
        self.pull(version)
        self.assertEqual(json.loads((self.work / "production.json").read_text())["budgets"], {"fal_usd": 50})
        self.pull(version)
        self.assertNotIn("production.json", " ".join(self.log))

    def test_a_journal_that_cannot_be_read_stops_the_load_before_anything_is_written(self):
        self.run_("video:A01")
        version = self.version()
        (self.work / "clips/A03.mp4").unlink()      # a file the load would bring back
        self.put("timeline.json", (self.work / "timeline.json").read_text() + "\n")
        before, cut = self.journal(), (self.work / "timeline.json").read_text()
        for name, text in (("spend.json", '[{"amount": 1}]'), ("attempts.json", "{ half a record"), ("accepted.json", "[]"),
                           ("attempts.json", json.dumps({"a1": {"id": "a1", "state": "running"}}))):
            broken = {**version, "records": {**version["records"], f"journal/{name}": text}}
            with self.assertRaises(StoreError) as caught:
                self.pull(broken)
            self.assertEqual(caught.exception.status, 409)
            self.assertIn(f"the saved version's journal/{name}: unreadable", str(caught.exception))
            self.assertEqual((self.journal(), (self.work / "timeline.json").read_text()), (before, cut))
            self.assertFalse((self.work / "clips/A03.mp4").exists())
        self.put("journal/attempts.json", "{ half a record")        # and so does the one here
        with self.assertRaises(StoreError) as caught:
            self.pull(version)
        self.assertEqual(caught.exception.status, 409)
        self.assertIn(f"{self.work / 'journal/attempts.json'}: unreadable", str(caught.exception))
        self.assertFalse((self.work / "clips/A03.mp4").exists())
        self.put("journal/attempts.json", before["attempts.json"])
        self.pull(version)
        self.assertTrue((self.work / "clips/A03.mp4").exists())
        self.assertEqual(self.journal(), before)

    def test_nothing_is_loaded_while_a_command_is_working_on_the_journal(self):
        version = self.version()
        (self.work / "clips/A03.mp4").unlink()
        with lock(self.film.SLUG):
            with self.assertRaises(StoreError) as caught:
                self.pull(version)
        self.assertEqual(caught.exception.status, 409)
        self.assertIn("another command is working on this film's journal", str(caught.exception))
        self.assertFalse((self.work / "clips/A03.mp4").exists())
        self.pull(version)
        self.assertTrue((self.work / "clips/A03.mp4").exists())

    def test_nothing_is_saved_while_a_command_is_working_on_the_journal(self):
        self.run_("video:A01")
        with lock(self.film.SLUG):                  # between two of the journal's files, a version would be half a story
            with self.assertRaises(StoreError) as caught:
                self.version()
        self.assertEqual(caught.exception.status, 409)
        self.assertIn("another command is working on this film's journal", str(caught.exception))
        self.assertTrue(set(storing.JOURNAL) <= set(self.version()["records"]))

    def test_a_job_being_made_here_is_not_given_up_for_what_another_machine_was_refused(self):
        attempt, there = self.refused_elsewhere()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # here fal took it: job r7
        mine = self.journal()
        self.pull(there)                            # the version's record of the same attempt was written more often
        self.assertEqual(self.journal(), mine)
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 2.838})
        row = self.run_("video:A01")["video:A01"]   # asked after, not sent a second time
        self.assertEqual((row["state"], row["attempt_id"], self.saved("attempts.json")[attempt]["ticket"]["id"]),
                         ("running", attempt, "r7"))
        self.assertEqual(len(self.http.sent("POST")), 3)

    def test_what_a_failure_was_charged_here_is_not_given_up_for_what_another_machine_was_refused(self):
        attempt, there = self.refused_elsewhere()
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"), lambda call: fal_job(9))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")
        # fal's own pages show it failed, and what it was charged all the same
        self.assertEqual(self.do("reconcile", attempt, failed=True, amount=1.25)["state"], "failed")
        mine = self.journal()
        self.pull(there)
        self.assertEqual(self.journal(), mine)
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 1.25})
        row = self.run_("video:A01")["video:A01"]   # failed: a new take is the maker's to ask for, not the load's
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("failed", 3))

    def test_a_request_that_left_two_machines_is_counted_twice_and_said_so(self):
        self.write(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        before = self.journal()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # the other machine sends it: job r1
        attempt, there = self.job_of("video:A01"), self.version()
        self.elsewhere(before)
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")     # and so does this one: job r2
        self.assertEqual((self.job_of("video:A01"), self.saved("attempts.json")[attempt]["ticket"]["id"]), (attempt, "r2"))
        self.pull(there)
        self.assertIn("journal: 1 request(s) were sent from this folder and from the version's, each not knowing of the "
                      "other. Both sendings stay in the budget", " ".join(self.log))
        self.assertEqual(self.saved("attempts.json")[attempt]["ticket"]["id"], "r1")  # the one sent first is followed
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 5.676})   # and both may be charged
        code, status, _ = self.call("status", self.film_dir)
        second, = status["sent_from_two_machines"]
        self.assertEqual((code, second["attempt_id"], second["request_id"], second["job"], second["state"], second["set_aside"]),
                         (0, attempt, "video:A01", "r2", "running", 2.838))
        self.assertIn(f"reconcile --job {second['id']} --charged AMOUNT. A file it made can be taken", second["next"])
        for wrong in (("--failed",), ("--ticket", self.put("incoming/ticket.json", json.dumps({"provider": "fal", "id": "r2"})))):
            code, _, err = self.call("reconcile", self.film_dir, "--job", second["id"], *wrong)
            self.assertEqual(code, 2)               # its attempt's record follows the other sending
            self.assertIn("Only what it was charged can be put on record", err)
        # fal's own pages show the second job was cancelled before anything was made
        code, settled, _ = self.call("reconcile", self.film_dir, "--job", second["id"], "--charged", "0")
        self.assertEqual((code, settled["attempt_id"], settled["charged"]), (0, attempt, 0))
        code, status, _ = self.call("status", self.film_dir)
        self.assertNotIn("sent_from_two_machines", status)
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 2.838})
        before = self.journal()
        self.pull(there)                            # loading the version again brings the second sending's money not back
        self.assertEqual(self.journal(), before)
        self.assertNotIn("were sent from this folder and from the version's", " ".join(self.log))    # settled: not said again
        row = self.run_("video:A01")["video:A01"]   # the job that is followed is asked after; nothing is sent
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("running", 2))

    def test_an_earlier_version_takes_nothing_back_from_an_attempt_that_went_on(self):
        """Given up at no charge, and saved. Then its job turned up and fal made a clip - one the cut cannot use, so
        the attempt is failed again, now with a clip that was made and its estimate set aside. The earlier version's
        "failed, nothing charged" was read off for the first failure; loading it changes nothing."""
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")
        attempt = self.job_of("video:A01")
        self.assertEqual(self.do("reconcile", attempt, failed=True, amount=0)["state"], "failed")
        earlier, as_it_was = self.version(1), self.journal()
        found = {"provider": "fal", "id": "r1", "status_url": f"{FAL_JOB}r1/status", "response_url": f"{FAL_JOB}r1"}
        self.assertEqual(self.do("reconcile", attempt, ticket=found)["state"], "running")
        self.assertEqual([(r["state"], r["amount"], r["confirmed"], r["reopened"]) for r in self.saved("spend.json")],
                         [("submitted", 2.838, False, 1)])
        self.assertEqual(self.saved("attempts.json")[attempt]["reopened"], 1)
        self.done(1)
        self.http.on("GET", "v3.fal.media", data(clip(3, (640, 360), 30, sound=True).read_bytes(), "video/mp4"))   # the cut needs five
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "failed")
        before = self.journal()
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 2.838})
        self.pull(earlier)
        self.assertEqual(self.journal(), before)
        later = self.version(2)
        self.elsewhere(as_it_was)                   # and a machine that still has the earlier day learns of the later one
        self.pull(later)
        self.assertEqual(self.journal(), before)
        # what the clip was charged, read off fal's record after all that, stands - here and wherever it is loaded
        self.assertEqual(self.do("reconcile", attempt, amount=1.5)["state"], "failed")
        settled = self.journal()
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 1.5})
        for version in (earlier, later):
            self.pull(version)
            self.assertEqual(self.journal(), settled)
        after = self.version(3)
        for knowing in (as_it_was, before):
            self.elsewhere(knowing)
            self.pull(after)
            self.assertEqual(self.journal(), settled)

    def test_a_job_named_later_by_the_machine_that_sent_it_stays_on_record(self):
        """One clip left two machines; the other's sending got no answer, and this machine loaded that. Then the
        other found its job on fal's pages and named it. Whichever loads the other's version after that: the job is
        on record on both. A job that is being made is never dropped for an earlier word on the same sending."""
        self.write(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        nothing = self.journal()
        self.http.on("POST", FAL_QUEUE, fal_job(2), Response(502, {}, b"bad gateway"))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")              # here: job r2
        here = self.journal()
        self.elsewhere(nothing)
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")      # there: sent, no answer
        attempt = self.job_of("video:A01")
        unanswered, there = self.version(1), self.journal()
        self.elsewhere(here)
        self.pull(unanswered)
        self.assertEqual(self.books()[:2], (5.676, ["r2"]))
        ours, here = self.version(2), self.journal()
        self.elsewhere(there)                       # there: the job is on fal's pages after all
        found = {"provider": "fal", "id": "r1", "status_url": f"{FAL_JOB}r1/status", "response_url": f"{FAL_JOB}r1"}
        self.assertEqual(self.do("reconcile", attempt, ticket=found)["state"], "running")
        named = self.version(3)
        self.pull(ours)                             # it goes over to the sending begun first, and keeps its own by name
        total, jobs, records = self.books()
        self.assertEqual((total, jobs), (5.676, ["r1", "r2"]))
        code, status, _ = self.call("status", self.film_dir)
        second, = status["sent_from_two_machines"]
        self.assertEqual((code, second["job"], second["state"], second["set_aside"]), (0, "r1", "running", 2.838))
        self.elsewhere(here)
        self.pull(named)
        self.assertEqual(self.books(), (total, jobs, records))

    def test_a_figure_put_right_stays_right_when_an_earlier_version_is_loaded(self):
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        attempt = self.job_of("video:A01")
        self.assertEqual(self.do("reconcile", attempt, amount=3.5)["state"], "running")
        earlier, as_it_was = self.version(1), self.journal()
        self.assertEqual(self.do("reconcile", attempt, amount=1.25)["state"], "running")   # read again, and put right
        before = self.journal()
        self.assertEqual([(r["amount"], r["confirmed"], r["read"]) for r in self.saved("spend.json")], [(1.25, True, 2)])
        self.pull(earlier)
        self.assertEqual(self.journal(), before)
        later = self.version(2)
        self.elsewhere(as_it_was)                   # and the machine that only had the first reading learns the second
        self.pull(later)
        self.assertEqual(self.journal(), before)

    def test_a_new_take_waits_while_a_sending_no_attempt_follows_is_open(self):
        """One clip left two machines. After the load this folder's attempt follows the other's job, and its own
        job is kept by name: still being made, still to be charged. When the job that is followed fails, a new
        take is not sent beside the one that is still open - as it would not be on one machine."""
        base = dict(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.write(**base)
        nothing = self.journal()
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")       # the other machine: job r1
        theirs = self.version(1)
        self.elsewhere(nothing)
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")       # this one: job r2
        self.pull(theirs)
        self.http.on("GET", f"{FAL_JOB}r1/status$", ok({"status": "COMPLETED", "error": "the worker was lost"}))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "failed")        # the job that is followed fails
        attempt = self.job_of("video:A01")
        self.write(**base, takes={"video:A01": 2})
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("held", 2))
        self.assertIn("left two machines, and the sending this journal does not follow is still open", row["detail"])
        second, = row["second_sendings"]
        self.assertEqual((second["job"], second["state"], second["set_aside"], second["attempt_id"]), ("r2", "running", 2.838, attempt))
        self.assertEqual(second["next"], f"what the provider's own record shows it was charged (0 if nothing): "
                                         f"reconcile --job {second['id']} --charged AMOUNT. A file it made can be "
                                         f"taken for the attempt by hand: import --job {attempt} --file FILE")
        code, out, _ = self.call("run", self.film_dir, "--only", "video:A01")          # and from the command line
        self.assertEqual((code, out["requests"][0]["state"], len(self.http.sent("POST"))), (0, "held", 2))
        with lock(self.film.SLUG):                                                     # the last gate says the same
            engine = self.engine()
            assets, _ = engine.journal.survey()
            request = next(r for r in engine.plan.requests if r.id == "video:A01")
            with self.assertRaises(FilmError) as caught:
                engine.journal.begin(request, assets, execution="api")
        self.assertIn("it left two machines, and the sending this journal does not follow is still open", str(caught.exception))
        self.assertEqual(self.engine().journal.ledger.totals(), {"fal_usd": 5.676})
        # settled from fal's own record, it holds nothing back any more
        self.assertEqual(self.do("reconcile", second["id"], amount=2.838)["charged"], 2.838)
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("running", 3))
        self.assertNotIn("second_sendings", row)

    def test_saving_only_reads_the_work_folder(self):
        """`studio.store plan` and `save` wait for a command that is writing the journal - and write nothing
        themselves: the folder that is saved may be one that cannot be written."""
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        journal = self.work / "journal"

        def listing():
            return sorted((p.relative_to(self.work).as_posix(), p.stat().st_mtime_ns) for p in self.work.rglob("*"))

        (journal / ".lock").unlink()                # a folder as a load on another machine left it: no lock file yet
        before = listing()
        plan = storing.collect(str(self.film_dir), str(self.work), "demo")
        self.assertEqual((sorted(k for k in plan.records if k.startswith("journal/")), listing()),
                         (["journal/accepted.json", "journal/attempts.json", "journal/spend.json"], before))
        # while it reads, no command writes; while a command writes, it does not read; two that read do not mind each other
        (journal / ".lock").touch()
        with journaling.reading_at(self.work), journaling.reading_at(self.work):
            with self.assertRaises(FilmError) as caught, lock(self.film.SLUG):
                pass
            self.assertIn("another command is working on this film's journal", str(caught.exception))
        with lock(self.film.SLUG), self.assertRaises(StoreError) as caught:
            storing.collect(str(self.film_dir), str(self.work), "demo")
        self.assertEqual(caught.exception.status, 409)
        # a folder nothing can be written to: as root no permission bit stops a write, so the files are made immutable
        targets = [journal / ".lock", journal]
        if os.geteuid() == 0:
            made = [subprocess.run(["chattr", "+i", str(p)], capture_output=True).returncode == 0 for p in targets]
            undo = lambda: [subprocess.run(["chattr", "-i", str(p)], capture_output=True) for p in targets]
        else:
            modes = [p.stat().st_mode for p in targets]
            made = [os.chmod(p, 0o555 if p.is_dir() else 0o444) is None for p in targets]
            undo = lambda: [os.chmod(p, m) for p, m in zip(targets, modes)]
        self.addCleanup(undo)
        if not all(made):
            self.skipTest("this machine has no way to make a folder unwritable for the test")
        with self.assertRaises(OSError):
            open(journal / ".lock", "w")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = storing.main(["plan", "films/demo", "--film-dir", str(self.film_dir), "--work", str(self.work)])
        self.assertEqual((code, err.getvalue()), (0, ""))
        self.assertIn("journal/", out.getvalue())

    def books(self) -> tuple:
        """(what is set aside in all, the provider's jobs the journal names, its records whatever their order)."""
        jobs, spend = self.saved("attempts.json"), self.saved("spend.json")
        named = {(j.get("ticket") or {}).get("id") for j in jobs.values()} | {(r.get("job") or {}).get("id") for r in spend}
        return (round(sum(r["amount"] for r in spend), 3), sorted(n for n in named if n),
                (jobs, sorted(json.dumps(r, sort_keys=True) for r in spend)))

    def test_a_second_sending_given_up_and_then_found_is_set_aside_for_again_on_every_machine(self):
        """One clip left two machines. On the other, no answer came and it was given up at no charge; this one
        loaded that. Then the other's job turned up after all. What this machine kept of the other's sending is
        read off its record again - not left at "failed, nothing charged" while fal makes the clip."""
        self.write(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 6})          # the two sendings fit (5.676); a third clip does not
        lost = Response(502, {}, b"bad gateway")
        found = {"provider": "fal", "id": "r1", "status_url": f"{FAL_JOB}r1/status", "response_url": f"{FAL_JOB}r1"}
        for they_sent_first in (True, False):
            with self.subTest(they_sent_first=they_sent_first):
                for name in JOURNAL_FILES:
                    (self.work / "journal" / name).unlink(missing_ok=True)
                self.local()
                nothing, sent = self.journal(), len(self.http.sent("POST"))
                self.http.on("POST", FAL_QUEUE, *((lost, fal_job(2)) if they_sent_first else (fal_job(2), lost)), fal_job(3))
                if not they_sent_first:
                    self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")      # here: job r2
                    here = self.journal()
                    self.elsewhere(nothing)
                self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "outcome_unknown")  # there: no answer
                attempt = self.job_of("video:A01")
                self.assertEqual(self.do("reconcile", attempt, failed=True, amount=0)["state"], "failed")
                given_up, there = self.version(1), self.journal()
                if they_sent_first:
                    self.elsewhere(nothing)
                    self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")      # here: job r2
                else:
                    self.elsewhere(here)
                self.pull(given_up)
                self.assertEqual(self.books()[:2], (2.838, ["r2"]))        # theirs came to nothing, as far as anyone knew
                here = self.journal()
                self.elsewhere(there)               # there: fal's pages show the job after all
                self.assertEqual(self.do("reconcile", attempt, ticket=found)["state"], "running")
                self.assertEqual(self.books()[:2], (2.838, ["r1"]))
                found_after_all, there = self.version(2), self.journal()
                self.elsewhere(here)
                self.pull(found_after_all)
                total, jobs, ours = self.books()
                self.assertEqual((total, jobs), (5.676, ["r1", "r2"]))      # two jobs are being made: both are set aside for
                self.assertEqual(self.saved("attempts.json")[attempt]["ticket"]["id"], "r1" if they_sent_first else "r2")
                second, = self.do("sent_twice")
                self.assertEqual((second["job"], second["state"], second["set_aside"]), ("r2" if they_sent_first else "r1", "running", 2.838))
                row = self.run_("video:A02")["video:A02"]                   # so a third clip does not fit the budget
                self.assertEqual((row["state"], len(self.http.sent("POST")) - sent), ("missing", 2))
                self.assertIn("would take fal_usd past its budget of 6", row["error"])
                ours_now = self.version(3)
                self.elsewhere(there)
                self.pull(ours_now)                 # and the machine that had it right still has: the same records as here
                self.assertEqual(self.books(), (total, jobs, ours))


class Merging(unittest.TestCase):
    """studio.journal.merge on its own: two journals of one film, one here and one saved."""

    SENT = 1765600000.25    # when the request was begun: a record begun at another time is of another sending
    FRAME = {"id": "image:A01", "path": "stills/A01.png", "sha256": "1" * 64, "fingerprint": "f" * 64,
             "media": {"width": 640, "height": 360, "format": "png", "mime_type": "image/png"}}
    CLIP = {"id": "video:A01", "path": "journal/media/video-A01.2222222222222222.mp4", "sha256": "2" * 64,
            "media": {"duration": 6.0, "codec": "h264", "format": "mov,mp4,m4a,3gp,3g2,mj2", "width": 640, "height": 360,
                      "fps": 30.0, "has_audio": True, "mime_type": "video/mp4"}}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)

    @classmethod
    def job(cls, state, rev, key="a1", **more):
        """A record of an attempt as Journal.begin writes one, in the given state: {its id: the record}."""
        route = routes.catalog()["fal:seedance-2.5"]
        request = planning.VideoRequest("video:A01", route.name, "A boat leaves the shore.", ("image:A01",), 1,
                                        {"aspect_ratio": "16:9", "speech": [], "image_mode": "start_frame", "resolution": "720p"},
                                        route.version(), {"seconds": 6, "needed": 5.5})
        record = {"id": key, "request": dataclasses.asdict(request), "state": state, "ticket": None, "created_at": cls.SENT,
                  "asset": {**cls.CLIP, "fingerprint": key} if state == "succeeded" else None,
                  "inputs": {"image:A01": cls.FRAME}, "route_spec": dataclasses.asdict(route), "execution": "api", "rev": rev}
        return json.loads(json.dumps({key: {**record, **more}}))

    @staticmethod
    def money(state, amount, key="a1", **more):
        return [{"attempt_id": key, "unit": "fal_usd", "state": state, "amount": amount, **more}]

    def merge(self, here: dict, saved: dict, **kw):
        folder = self.work / "journal"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        for name, value in here.items():
            (folder / name).write_text(value if isinstance(value, str) else json.dumps(value))
        counts = journaling.merge(self.work, {name: value if isinstance(value, str) else json.dumps(value)
                                              for name, value in saved.items()}, **kw)
        return counts, {name: json.loads((folder / name).read_text()) for name in JOURNAL_FILES if (folder / name).exists()}

    def test_the_record_that_is_further_along_is_kept(self):
        making = {"attempts.json": self.job("running", 2), "spend.json": self.money("submitted", 2.838)}
        made = {"attempts.json": self.job("succeeded", 3), "spend.json": self.money("accepted", 2.838)}
        counts, now = self.merge(making, made)
        self.assertEqual((now["attempts.json"], now["spend.json"]), (made["attempts.json"], made["spend.json"]))
        self.assertEqual((counts["attempts"], counts["spend"]),
                         ({"taken": 1, "only_here": 0}, {"taken": 1, "only_here": 0, "second_sendings": 0}))
        counts, now = self.merge(made, making)
        self.assertEqual((now["attempts.json"], now["spend.json"]), (made["attempts.json"], made["spend.json"]))
        self.assertEqual(counts["attempts"], {"taken": 0, "only_here": 0})
        # written equally often: one that ended beats one that is open, and a result beats a failure
        for here, saved, kept in (("running", "failed", "failed"), ("failed", "succeeded", "succeeded"),
                                  ("succeeded", "failed", "succeeded"), ("outcome_unknown", "running", "running"),
                                  ("waiting_for_asset", "running", "waiting_for_asset")):
            _, now = self.merge({"attempts.json": self.job(here, 4)}, {"attempts.json": self.job(saved, 4)})
            self.assertEqual(now["attempts.json"]["a1"]["state"], kept, (here, saved))
        # one that was refused and sent again is later than the one that only knows the first sending
        again = self.job("submitting", 2, rejections=["HTTP 422"])
        _, now = self.merge({"attempts.json": again}, {"attempts.json": self.job("rejected", 2)})
        self.assertEqual(now["attempts.json"], again)
        # a result that is in is not given up for a record that is still asking, however often that one was written
        # (another machine asked after the job nine times and never got through)
        asking = {"attempts.json": self.job("running", 12, error="no answer"), "spend.json": self.money("submitted", 2.838)}
        for here, saved in ((made, asking), (asking, made)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (made["attempts.json"], made["spend.json"]))
        later = {"attempts.json": self.job("succeeded", 5, note="installed again"), "spend.json": made["spend.json"]}
        _, now = self.merge(made, later)            # of two that are in, the one written last
        self.assertEqual(now["attempts.json"], later["attempts.json"])

    def test_a_record_that_says_it_was_sent_is_never_given_up_for_one_that_was_only_refused(self):
        # the other machine was refused twice (four writes); here the request was taken, or may have been
        refused = {"attempts.json": self.job("rejected", 4, rejections=["HTTP 429"], error="fal refused the request (HTTP 429)"),
                   "spend.json": self.money("rejected", 0)}
        for state, money in (("running", "submitted"), ("outcome_unknown", "reserved"), ("submitting", "reserved"),
                             ("waiting_for_asset", "reserved"), ("failed", "failed")):
            sent = {"attempts.json": self.job(state, 2, ticket={"provider": "fal", "id": "r7"}),
                    "spend.json": self.money(money, 2.838)}
            for here, saved in ((sent, refused), (refused, sent)):
                _, now = self.merge(here, saved)
                self.assertEqual((now["attempts.json"], now["spend.json"]), (sent["attempts.json"], sent["spend.json"]), state)
        charged = {"attempts.json": self.job("failed", 3),
                   "spend.json": self.money("failed", 1.25, confirmed=True, price_is_estimate=False)}
        for here, saved in ((charged, refused), (refused, charged)):    # nor is what it was charged
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"]["a1"]["state"], now["spend.json"]), ("failed", charged["spend.json"]))

    def test_a_record_that_names_the_providers_job_is_never_given_up_for_one_that_does_not_know_it(self):
        # One submission got no answer. On one machine its job was found on the provider's pages and is being made;
        # on the other the attempt was given up at no charge, or its kept answer was read again and again.
        found = {"attempts.json": self.job("running", 3, ticket={"provider": "fal", "id": "r7"}), "spend.json": self.money("submitted", 2.838)}
        given_up = {"attempts.json": self.job("failed", 30, error="reconciled as failed"),
                    "spend.json": self.money("failed", 0, confirmed=True, price_is_estimate=False)}
        asking = {"attempts.json": self.job("outcome_unknown", 9, error="fal took the request but gave no job id"),
                  "spend.json": self.money("reserved", 2.838)}
        # "nothing charged" was read off for the failure: it is withdrawn, and the money says that the attempt went on
        withdrawn = self.money("submitted", 2.838, reopened=1)
        for unknowing, money in ((given_up, withdrawn), (asking, found["spend.json"])):
            for here, saved in ((found, unknowing), (unknowing, found)):
                _, now = self.merge(here, saved)
                self.assertEqual((now["attempts.json"], now["spend.json"]), (found["attempts.json"], money))
        # ... and it stays withdrawn: the job that was found fails in its turn, and nothing was read off for that.
        # The day the attempt was given up does not put "nothing charged" back when it is loaded again.
        _, now = self.merge(given_up, found)
        now["attempts.json"]["a1"].update(state="failed", rev=4, error="fal's job did not complete")
        now["spend.json"][0]["state"] = "failed"
        for here, saved in ((now, given_up), (given_up, now)):
            _, after = self.merge(here, saved)
            self.assertEqual((after["attempts.json"], after["spend.json"]), (now["attempts.json"], now["spend.json"]))
        # a machine that never met the withdrawn figure comes to the same once it has loaded this one's journal
        never_met = {"attempts.json": now["attempts.json"], "spend.json": self.money("failed", 2.838)}
        for here, saved in ((never_met, now), (now, never_met)):
            _, after = self.merge(here, saved)
            self.assertEqual(after["spend.json"], now["spend.json"])
        # ... and it stays withdrawn where the money comes to follow another machine's record of the attempt: the
        # machine the job was found on saw it fail, and knows nothing of what was read off here
        _, went_on = self.merge(given_up, found)
        failed_there = {"attempts.json": self.job("failed", 4, ticket={"provider": "fal", "id": "r7"}, error="fal's job did not complete"),
                        "spend.json": self.money("failed", 2.838)}
        for here, saved in ((went_on, failed_there), (failed_there, went_on)):
            _, after = self.merge(here, saved)
            self.assertEqual((after["attempts.json"], after["spend.json"]),
                             (failed_there["attempts.json"], self.money("failed", 2.838, reopened=1)))
            for mine, theirs in ((after, given_up), (given_up, after)):
                _, again = self.merge(mine, theirs)
                self.assertEqual((again["attempts.json"], again["spend.json"]), (after["attempts.json"], after["spend.json"]))
        # where both know the job, a load of an earlier day does not open again what has ended since
        ended = {"attempts.json": self.job("failed", 4, ticket={"provider": "fal", "id": "r7"}, error="fal's job did not complete"),
                 "spend.json": self.money("failed", 2.838)}
        for here, saved in ((ended, found), (found, ended)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (ended["attempts.json"], ended["spend.json"]))
        for here, saved in ((given_up, asking), (asking, given_up)):    # nor, where neither does, what a person settled
            _, now = self.merge(here, saved)
            self.assertEqual(now["attempts.json"], given_up["attempts.json"])
        # The job was found and made a clip the cut cannot use: failed again, after going on. "Nothing charged" was
        # read off for the first failure, and does not come back for the second with a version of an earlier day.
        again = {"attempts.json": self.job("failed", 5, ticket={"provider": "fal", "id": "r7"}, error="the clip runs 3.00 s"),
                 "spend.json": self.money("failed", 2.838, reopened=1)}
        for here, saved in ((again, given_up), (given_up, again)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (again["attempts.json"], again["spend.json"]))
        # what is read off the provider's record after that stands, whichever machine loads the other's
        read_off = {"attempts.json": again["attempts.json"],
                    "spend.json": self.money("failed", 0.4, confirmed=True, price_is_estimate=False, reopened=1)}
        for here, saved in ((read_off, given_up), (given_up, read_off), (read_off, again), (again, read_off)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (read_off["attempts.json"], read_off["spend.json"]))
        # a command that ended between the two writes of going on left the count on the money alone: still the later word
        between = {"attempts.json": given_up["attempts.json"], "spend.json": self.money("failed", 2.838, reopened=1)}
        for here, saved in ((between, given_up), (given_up, between)):
            _, now = self.merge(here, saved)
            self.assertEqual(now["spend.json"], between["spend.json"])

    def test_a_figure_that_was_put_right_is_not_put_wrong_again_by_an_earlier_day(self):
        # read off fal's record as 3.5, then read again and put right: every reading is counted (Ledger.charged)
        first = {"attempts.json": self.job("failed", 4),
                 "spend.json": self.money("failed", 3.5, confirmed=True, price_is_estimate=False, read=1)}
        put_right = {"attempts.json": first["attempts.json"],
                     "spend.json": self.money("failed", 1.25, confirmed=True, price_is_estimate=False, read=2)}
        for here, saved in ((put_right, first), (first, put_right)):
            _, now = self.merge(here, saved)
            self.assertEqual(now["spend.json"], put_right["spend.json"])
        # ... whichever copy of the attempt's record is further along
        further = {"attempts.json": self.job("failed", 9, error="asked again"), "spend.json": first["spend.json"]}
        for here, saved in ((put_right, further), (further, put_right)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], [(r["amount"], r["confirmed"], r["read"]) for r in now["spend.json"]]),
                             (further["attempts.json"], [(1.25, True, 2)]))
        # a figure withdrawn when the attempt went on (read as 3.5, then as 0 for the failure, then the job was
        # found) does not come back from the day it was first read
        early = {"attempts.json": self.job("outcome_unknown", 1),
                 "spend.json": self.money("reserved", 3.5, confirmed=True, price_is_estimate=False, read=1)}
        gone_on = {"attempts.json": self.job("running", 3, ticket={"provider": "fal", "id": "r7"}),
                   "spend.json": self.money("submitted", 2.838, confirmed=False, price_is_estimate=True, read=2, reopened=1)}
        for here, saved in ((gone_on, early), (early, gone_on)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (gone_on["attempts.json"], gone_on["spend.json"]))
        # Two machines went their own way with one job. On one it was looked at thirty times and then given up
        # by hand, at no charge; on the other it was given up early and then found again, and is being made. The
        # record that went on from the failure is the later word, however often the other was written.
        job_r7 = {"provider": "fal", "id": "r7"}
        many_looks = {"attempts.json": self.job("failed", 31, ticket=job_r7, error="reconciled as failed"),
                      "spend.json": self.money("failed", 0, confirmed=True, price_is_estimate=False, read=1)}
        went_on = {"attempts.json": self.job("running", 5, ticket=job_r7, reopened=1),
                   "spend.json": self.money("submitted", 2.838, confirmed=False, price_is_estimate=True, read=1, reopened=1)}
        for here, saved in ((many_looks, went_on), (went_on, many_looks)):
            _, now = self.merge(here, saved)
            self.assertEqual((now["attempts.json"], now["spend.json"]), (went_on["attempts.json"], went_on["spend.json"]))
        # read on another machine, a figure is news to a record that only holds an estimate: it stands there
        unread = {"attempts.json": first["attempts.json"], "spend.json": self.money("failed", 2.838)}
        for here, saved in ((unread, put_right), (put_right, unread)):
            _, now = self.merge(here, saved)
            self.assertEqual(now["spend.json"], put_right["spend.json"])

    def test_each_keeps_what_only_it_has(self):
        here = {"attempts.json": self.job("running", 2, "a1"), "spend.json": self.money("submitted", 2.838, "a1")}
        saved = {"attempts.json": self.job("succeeded", 3, "b2"), "spend.json": self.money("accepted", 1.5, "b2")}
        counts, now = self.merge(here, saved)
        self.assertEqual(now["attempts.json"], {**here["attempts.json"], **saved["attempts.json"]})
        self.assertEqual(now["spend.json"], here["spend.json"] + saved["spend.json"])
        self.assertEqual((counts["attempts"], counts["spend"]),
                         ({"taken": 1, "only_here": 1}, {"taken": 1, "only_here": 1, "second_sendings": 0}))
        counts, now = self.merge(here, {})          # a version from before there was a journal
        self.assertEqual((now["attempts.json"], counts["attempts"]), (here["attempts.json"], {"taken": 0, "only_here": 1}))
        counts, now = self.merge({}, saved)         # a folder that has none yet
        self.assertEqual(now, saved)                # and no file for what the version did not have

    def test_a_charge_read_off_the_providers_record_is_not_replaced_by_an_estimate(self):
        charged = dict(confirmed=True, price_is_estimate=False)
        asked = {"attempts.json": self.job("running", 3), "spend.json": self.money("submitted", 2.5, **charged)}
        made = {"attempts.json": self.job("succeeded", 3), "spend.json": self.money("accepted", 2.838, confirmed=False, price_is_estimate=True)}
        for here, saved in ((asked, made), (made, asked)):
            _, now = self.merge(here, saved)
            record, = now["spend.json"]
            self.assertEqual(now["attempts.json"]["a1"]["state"], "succeeded")
            self.assertEqual((record["state"], record["amount"], record["confirmed"], record["price_is_estimate"]), ("accepted", 2.5, True, False))
        both = {"attempts.json": self.job("succeeded", 4), "spend.json": self.money("accepted", 3.0, **charged)}
        _, now = self.merge(asked, both)            # of two confirmed figures, the one of the record that is kept
        self.assertEqual(now["spend.json"][0]["amount"], 3.0)

    def test_what_a_failure_was_charged_does_not_stand_for_an_attempt_that_went_on(self):
        # Settled as failed with nothing charged on one machine; on the other its job turned up and the clip came.
        # "Nothing was charged" was said of the failure: it is not what the clip cost.
        nothing = {"attempts.json": self.job("failed", 3), "spend.json": self.money("failed", 0, confirmed=True, price_is_estimate=False)}
        made = {"attempts.json": self.job("succeeded", 5), "spend.json": self.money("accepted", 2.838, confirmed=False, price_is_estimate=True)}
        making = {"attempts.json": self.job("running", 4), "spend.json": self.money("submitted", 2.838, confirmed=False)}
        for further in (made, making):
            for here, saved in ((nothing, further), (further, nothing)):
                _, now = self.merge(here, saved)       # counted on the money: the attempt went on from that failure
                self.assertEqual((now["attempts.json"], now["spend.json"]),
                                 (further["attempts.json"], [{**further["spend.json"][0], "reopened": 1}]))
        more = {"attempts.json": self.job("failed", 3), "spend.json": self.money("failed", 3.2, confirmed=True, price_is_estimate=False)}
        for here, saved in ((more, made), (made, more)):    # ... unless the failure was charged more than that
            _, now = self.merge(here, saved)
            record, = now["spend.json"]
            self.assertEqual((now["attempts.json"]["a1"]["state"], record["state"], record["amount"], record["confirmed"]),
                             ("succeeded", "accepted", 3.2, True))

    def two(self, mine, theirs, mine_money, theirs_money, later=60.0):
        """The same request sent from here (first) and from the saved version's machine (``later`` seconds after)."""
        here = {"attempts.json": self.job(*mine, ticket={"provider": "fal", "id": "r7"}), "spend.json": self.money(*mine_money)}
        saved = {"attempts.json": self.job(*theirs, ticket={"provider": "fal", "id": "r9"}, created_at=self.SENT + later),
                 "spend.json": self.money(*theirs_money)}
        return here, saved

    def test_a_request_that_left_two_machines_is_set_aside_for_twice(self):
        here, saved = self.two(("running", 2), ("running", 7), ("submitted", 2.838), ("submitted", 2.838))
        other = f"a1+{self.SENT + 60.0!r}"
        counts, now = self.merge(here, saved)
        self.assertEqual(now["attempts.json"], here["attempts.json"])       # the one sent first is followed, here and there
        mine, second = now["spend.json"]
        self.assertEqual(mine, here["spend.json"][0])
        self.assertEqual({k: second[k] for k in ("attempt_id", "second_sending_of", "sent_at", "amount", "state", "attempt_state", "request_id")},
                         {"attempt_id": other, "second_sending_of": "a1", "sent_at": self.SENT + 60.0, "amount": 2.838,
                          "state": "submitted", "attempt_state": "running", "request_id": "video:A01"})
        self.assertEqual((second["job"]["id"], counts["spend"]["second_sendings"]), ("r9", 1))
        again, same = self.merge(now, saved)        # loading it a second time changes nothing
        self.assertEqual((same, again["spend"]["second_sendings"]), (now, 1))
        _, there = self.merge(saved, here)          # and the other machine, loading this one's, comes to the same
        self.assertEqual(there["attempts.json"], here["attempts.json"])
        self.assertEqual(sorted(r["attempt_id"] for r in there["spend.json"]), ["a1", other])
        self.assertEqual(sum(r["amount"] for r in there["spend.json"]), 2 * 2.838)
        _, both = self.merge(now, there)            # each then loads what the other has made of it
        self.assertEqual(both, now)

    def test_of_two_sendings_the_one_that_can_still_end_in_a_result_is_followed(self):
        # theirs has its clip: it is followed whatever was written how often, and what was sent from here still counts
        here, saved = self.two(("running", 9), ("succeeded", 3), ("submitted", 2.838), ("accepted", 2.838))
        _, now = self.merge(here, saved)
        self.assertEqual(now["attempts.json"], saved["attempts.json"])
        self.assertEqual([(r["attempt_id"], r["state"], r["amount"]) for r in now["spend.json"]],
                         [("a1", "accepted", 2.838), (f"a1+{self.SENT!r}", "submitted", 2.838)])
        # here it was settled as failed, at no charge; there it is being made: that one is followed
        here, saved = self.two(("failed", 5), ("running", 2), ("failed", 0, "a1"), ("submitted", 2.838))
        here["spend.json"][0].update(confirmed=True, price_is_estimate=False)
        for mine, theirs in ((here, saved), (saved, here)):
            _, now = self.merge(mine, theirs)
            self.assertEqual(now["attempts.json"], saved["attempts.json"])
            self.assertEqual(sorted((r["attempt_id"], r["amount"], bool(r.get("confirmed"))) for r in now["spend.json"]),
                             [("a1", 2.838, False), (f"a1+{self.SENT!r}", 0, True)])
        # a sending whose money did not come with it is set aside for at its estimate
        here, saved = self.two(("running", 2), ("running", 2), ("submitted", 2.838), ("submitted", 2.838))
        _, now = self.merge(here, {"attempts.json": saved["attempts.json"]})
        second = now["spend.json"][1]
        self.assertEqual((second["amount"], second["state"], second["restored"], second["unit"]), (2.838, "reserved", True, "fal_usd"))

    def test_the_sending_an_attempt_follows_is_counted_once(self):
        here, saved = self.two(("running", 2), ("running", 2), ("submitted", 2.838), ("submitted", 2.838))
        _, first = self.merge(here, saved)          # followed: ours; theirs under a name of its own
        other = f"a1+{self.SENT + 60.0!r}"
        self.assertEqual([r["attempt_id"] for r in first["spend.json"]], ["a1", other])
        # theirs then got its clip, and what it cost was read off the provider's pages there
        done = {"attempts.json": self.job("succeeded", 4, ticket={"provider": "fal", "id": "r9"}, created_at=self.SENT + 60.0),
                "spend.json": self.money("accepted", 2.9, confirmed=True, price_is_estimate=False)}
        _, now = self.merge(first, done)
        self.assertEqual(now["attempts.json"], done["attempts.json"])
        self.assertEqual(sorted((r["attempt_id"], r["state"], r["amount"]) for r in now["spend.json"]),
                         [("a1", "accepted", 2.9), (f"a1+{self.SENT!r}", "submitted", 2.838)])
        # a charge put on record for the second sending stands when the version is loaded again
        first["spend.json"][1].update(amount=1.0, confirmed=True, price_is_estimate=False)
        _, now = self.merge(first, saved)
        self.assertEqual((now["spend.json"][1]["amount"], now["spend.json"][1]["confirmed"]), (1.0, True))

    @staticmethod
    def records(journal: dict) -> tuple:
        """What a journal says was sent and what it cost, whatever order it was written in."""
        return journal["attempts.json"], sorted(json.dumps(r, sort_keys=True) for r in journal["spend.json"])

    def test_two_machines_that_load_each_other_keep_the_same_records(self):
        charged, job = dict(confirmed=True, price_is_estimate=False), {"provider": "fal", "id": "r7"}
        running = self.job("running", 4, ticket=job)
        cases = {       # nothing in the attempt's own record says which of the two to keep
            "one step, written on each machine in its own words": (
                {"attempts.json": self.job("running", 4, ticket=job, error="asked at noon: HTTP 503"), "spend.json": self.money("submitted", 2.838)},
                {"attempts.json": self.job("running", 4, ticket=job, error="asked at one: HTTP 502"), "spend.json": self.money("submitted", 2.838)}),
            "what a finished attempt came to, read off the provider's record twice": (
                {"attempts.json": self.job("succeeded", 4), "spend.json": self.money("accepted", 1.25, **charged)},
                {"attempts.json": self.job("succeeded", 4), "spend.json": self.money("accepted", 1.3, **charged)}),
            "a figure read off the record on one machine only": (
                {"attempts.json": self.job("succeeded", 4), "spend.json": self.money("accepted", 2.838)},
                {"attempts.json": self.job("succeeded", 4), "spend.json": self.money("accepted", 1.25, **charged)}),
            "the money put right on one machine after a command ended half way": (
                {"attempts.json": running, "spend.json": self.money("submitted", 2.838)},
                {"attempts.json": running, "spend.json": self.money("reserved", 2.838, restored=True, price_is_estimate=True, confirmed=False)}),
            "what a failure was charged, left behind on a machine where the attempt has gone on": (
                {"attempts.json": running, "spend.json": self.money("failed", 0, **charged)},
                {"attempts.json": running, "spend.json": self.money("submitted", 2.838)}),
        }
        kept = {}
        for what, (here, there) in cases.items():
            with self.subTest(what):
                _, one = self.merge(here, there)
                _, other = self.merge(there, here)
                self.assertEqual(self.records(one), self.records(other))
                for version in (here, there):               # and loading either again changes nothing
                    self.assertEqual(self.records(self.merge(one, version)[1]), self.records(one))
                kept[what] = one
        money = {what: (journal["spend.json"][0]["amount"], bool(journal["spend.json"][0].get("confirmed"))) for what, journal in kept.items()}
        self.assertEqual(money["what a finished attempt came to, read off the provider's record twice"], (1.3, True))   # the higher
        self.assertEqual(money["a figure read off the record on one machine only"], (1.25, True))
        self.assertEqual(money["what a failure was charged, left behind on a machine where the attempt has gone on"], (2.838, False))
        self.assertEqual(len(kept["one step, written on each machine in its own words"]["attempts.json"]), 1)

    def test_a_second_sending_settled_on_both_machines_stands_at_the_higher_figure(self):
        here, saved = self.two(("running", 2), ("running", 2), ("submitted", 2.838), ("submitted", 2.838))
        _, ours = self.merge(here, saved)           # each has loaded the other's: one attempt, and the second sending beside it
        _, theirs = self.merge(saved, here)
        self.assertEqual(self.records(ours), self.records(theirs))
        other = f"a1+{self.SENT + 60.0!r}"
        for journal, amount in ((ours, 1.0), (theirs, 2.0)):        # then each reads off what the second sending was charged
            record, = [r for r in journal["spend.json"] if r["attempt_id"] == other]
            record.update(amount=amount, confirmed=True, price_is_estimate=False)
        _, one = self.merge(ours, theirs)
        _, two = self.merge(theirs, ours)
        self.assertEqual(self.records(one), self.records(two))
        self.assertEqual([(r["amount"], r["confirmed"]) for r in one["spend.json"] if r["attempt_id"] == other], [(2.0, True)])

    def test_a_sending_followed_by_an_earlier_copy_of_its_record_is_brought_up_to_the_latest_word(self):
        other, own = f"a1+{self.SENT + 60.0!r}", f"a1+{self.SENT!r}"
        # This machine sent first and got no answer; that day's journal was saved (``early``).
        early = {"attempts.json": self.job("outcome_unknown", 1, error="fal took the request but gave no job id"),
                 "spend.json": self.money("reserved", 2.838)}
        # Then it gave the sending up, at no charge, and loaded another machine's journal, where the same request
        # was being made: that sending is followed, and its own is kept beside it - failed, nothing charged.
        given_up = {"attempts.json": self.job("failed", 4, error="reconciled as failed"),
                    "spend.json": self.money("failed", 0, confirmed=True, price_is_estimate=False, read=1)}
        theirs = {"attempts.json": self.job("running", 2, ticket={"provider": "fal", "id": "r9"}, created_at=self.SENT + 60.0),
                  "spend.json": self.money("submitted", 2.838)}
        _, now = self.merge(given_up, theirs)
        self.assertEqual((now["attempts.json"], [(r["attempt_id"], r["amount"]) for r in now["spend.json"]]),
                         (theirs["attempts.json"], [("a1", 2.838), (own, 0)]))
        # The other machine's job then failed as well.
        now["attempts.json"]["a1"].update(state="failed", rev=3, error="fal's job did not complete")
        now["spend.json"][0]["state"] = "failed"
        # Loading the day it was saved does not bring back, for its own sending, a record of before it was given up.
        for here, saved in ((now, early), (early, now)):
            _, after = self.merge(here, saved)
            job = after["attempts.json"]["a1"]
            self.assertEqual((job["created_at"], job["state"], job["rev"], job["ticket"]), (self.SENT, "failed", 4, None))
            self.assertEqual(sorted((r["attempt_id"], r["state"], r["amount"], bool(r.get("confirmed"))) for r in after["spend.json"]),
                             [("a1", "failed", 0, True), (other, "failed", 2.838, False)])
            second, = [r for r in after["spend.json"] if r["attempt_id"] == other]
            self.assertEqual((second["attempt_state"], second["job"]["id"]), ("failed", "r9"))
            self.assertEqual(self.records(self.merge(after, saved)[1]), self.records(after))    # and again changes nothing
        self.assertEqual(self.records(self.merge(now, early)[1]), self.records(self.merge(early, now)[1]))

        # A job that was found stays on record. On a third machine, which had this one's journal, the job of the
        # first sending was found. A machine that followed its own sending while that one was ahead kept that word
        # beside it, and then gave its own up.
        found = {"attempts.json": self.job("running", 3, ticket={"provider": "fal", "id": "r7"}),
                 "spend.json": self.money("submitted", 2.838)}
        ahead = {"attempts.json": self.job("waiting_for_asset", 2, created_at=self.SENT + 60.0), "spend.json": self.money("reserved", 2.838)}
        _, there = self.merge(ahead, found)
        self.assertEqual(there["attempts.json"]["a1"]["created_at"], self.SENT + 60.0)
        there["attempts.json"]["a1"].update(state="failed", rev=3, error="reconciled as failed")
        there["spend.json"][0]["state"] = "failed"
        for here, saved in ((early, there), (there, early)):
            _, after = self.merge(here, saved)
            job = after["attempts.json"]["a1"]
            self.assertEqual((job["created_at"], job["state"], job["rev"], job["ticket"], "error" in job),
                             (self.SENT, "running", 3, {"provider": "fal", "id": "r7"}, False))
            self.assertEqual(sorted((r["attempt_id"], r["state"], r["amount"]) for r in after["spend.json"]),
                             [("a1", "submitted", 2.838), (other, "failed", 2.838)])
            self.assertEqual(self.records(self.merge(after, saved)[1]), self.records(after))
        self.assertEqual(self.records(self.merge(early, there)[1]), self.records(self.merge(there, early)[1]))

        # A result cannot be caught up with - its file is on the machine that took it in: where the job is known
        # it is asked after again, and where it is not the record stays as it is.
        behind = early["attempts.json"]["a1"]
        word = {"attempt_state": "succeeded", "job": {"provider": "fal", "id": "r7"},
                "seen": [True, True, True, 1, 6, 0, journaling.ORDER.index("succeeded")]}
        asked = journaling._caught_up(behind, word)
        self.assertEqual((asked["state"], asked["ticket"], asked["rev"], asked["reopened"], "error" in asked),
                         ("running", word["job"], 6, 1, False))
        self.assertTrue(journaling.is_attempt("a1", asked))
        self.assertIs(journaling._caught_up(behind, {**word, "job": None}), behind)
        self.assertIs(journaling._caught_up(behind, {**word, "seen": [True, True, True, 6, 0, 6]}), behind)   # not a word this code wrote
        self.assertIs(journaling._caught_up(behind, {**word, "attempt_state": "rejected"}), behind)
        done = self.job("succeeded", 2)["a1"]
        self.assertIs(journaling._caught_up(done, word), done)

    def test_which_file_answers_a_request_is_read_off_the_file_in_place(self):
        (self.work / "stills").mkdir()
        (self.work / "stills/A01.png").write_bytes(b"the picture in place")
        in_place = {**self.FRAME, "sha256": file_hash(self.work / "stills/A01.png")}
        other = {**in_place, "sha256": "0" * 64}
        for here, saved, kept in ((other, in_place, in_place), (in_place, other, in_place), (other, {**other, "note": 1}, other),
                                  (in_place, {**in_place, "accepted_at": 5}, in_place), (other, {**in_place, "path": "../x"}, other)):
            _, now = self.merge({"accepted.json": {"image:A01": here}}, {"accepted.json": {"image:A01": saved}})
            self.assertEqual(now["accepted.json"]["image:A01"], kept)
        counts, now = self.merge({"accepted.json": {"image:A01": in_place}}, {"accepted.json": {"image:A02": other}})
        self.assertEqual((set(now["accepted.json"]), counts["accepted"]), ({"image:A01", "image:A02"}, {"taken": 1, "only_here": 1}))

    def test_a_journal_that_cannot_be_read_is_not_merged(self):
        good = {"attempts.json": self.job("running", 2), "spend.json": self.money("submitted", 2.838),
                "accepted.json": {"image:A01": self.FRAME}}
        job = good["attempts.json"]["a1"]
        without = lambda record, key: {k: v for k, v in record.items() if k != key}
        for name, bad in (("attempts.json", "{"), ("attempts.json", []), ("attempts.json", {"a1": {"id": "zz"}}),
                          ("attempts.json", {"a1": {**job, "rev": "2"}}),
                          ("attempts.json", {"a1": {**job, "state": ["running"]}}), ("attempts.json", {"a1": {**job, "state": {}}}),
                          # records with an id, a state and a request id - and not what the readers go on to use
                          ("attempts.json", {"a1": {**job, "route_spec": {"name": "fal:seedance-2.5", "unit": "fal_usd"}}}),
                          ("attempts.json", {"a1": {**job, "request": {"id": "video:A01"}}}),
                          ("attempts.json", {"a1": {**job, "request": {**job["request"], "ask": {"seconds": "six"}}}}),
                          ("attempts.json", {"a1": {**job, "request": {**job["request"], "settings": {"aspect_ratio": "wide"}}}}),
                          ("attempts.json", {"a1": {**job, "inputs": {}}}), ("attempts.json", {"a1": {**job, "ticket": "r7"}}),
                          ("attempts.json", {"a1": {**job, "state": "succeeded", "asset": None}}),
                          ("attempts.json", {"a1": {**job, "state": "succeeded", "asset": without(self.CLIP, "media")}}),
                          ("attempts.json", {"a1": {**job, "created_at": "yesterday"}}),
                          ("spend.json", {}),
                          ("spend.json", [{"attempt_id": "a1", "unit": "fal_usd", "state": "reserved", "amount": -1}]),
                          ("spend.json", [{"attempt_id": "a1", "unit": "fal_usd", "state": "reserved", "amount": float("nan")}]),
                          ("spend.json", [{"attempt_id": "a1", "unit": "fal_usd", "state": "reserved", "amount": 1, "sent_at": [1]}]),
                          ("accepted.json", {"image:A01": "a path"}), ("accepted.json", {"image:A01": without(self.FRAME, "sha256")}),
                          ("accepted.json", {"image:A01": without(self.FRAME, "media")}),
                          ("accepted.json", {"image:A01": {**self.FRAME, "media": {"mime_type": "image/png"}}})):
            with self.assertRaises(FilmError) as caught:
                self.merge(good, {**good, name: bad})
            self.assertIn(f"the saved version's journal/{name}: unreadable", str(caught.exception))
            self.assertEqual(json.loads((self.work / "journal/attempts.json").read_text()), good["attempts.json"])
            with self.assertRaises(FilmError) as caught:
                self.merge({**good, name: bad}, good)
            self.assertIn(f"{self.work / 'journal' / name}: unreadable", str(caught.exception))
        made = {"attempts.json": self.job("succeeded", 3), "spend.json": self.money("accepted", 2.838)}
        counts, now = self.merge(good, made, write=False)       # only looked at
        self.assertEqual((now["attempts.json"], counts["attempts"]["taken"]), (good["attempts.json"], 1))


# ------------------------------------------------------------------------------------------------ the command line
class CommandLine(Studio):
    def test_reading_commands(self):
        code, listed, _ = self.call("routes")
        self.assertEqual((code, len(listed)), (0, 22))
        self.assertEqual({r["capability"] for r in listed}, set(routes.CAPABILITIES))
        code, plan, _ = self.call("plan", self.film_dir, "--items")
        self.assertEqual((code, plan["requests"], len(plan["items"]), plan["totals"]), (0, 20, 20, {}))
        code, status, _ = self.call("status", self.film_dir)
        self.assertEqual((code, status["summary"]), (0, {"missing": 10, "blocked": 10}))
        self.local()
        code, status, _ = self.call("status", self.film_dir, "--all")
        self.assertEqual((code, status["summary"], len(status["requests"])), (0, {"accepted": 20}, 20))
        code, adopted, _ = self.call("adopt", self.film_dir)
        self.assertEqual((code, adopted["adopted"]), (0, 0))
        code, prepared, _ = self.call("prepare", self.film_dir)
        self.assertEqual((code, prepared["pending"]), (0, 0))

    def test_a_refusal_is_said_plainly_and_ends_with_code_2(self):
        (self.film_dir / "film.py").write_text((HERE / "demo_film.py").read_text() + '\nPRODUCTION = dict(clip_model="fal:seedance-2.5")\n')
        code, out, err = self.call("plan", self.film_dir)
        self.assertEqual((code, out), (2, None))
        self.assertIn("studio.produce: The plan cannot be made as chosen", err)
        self.assertIn("video:A03", err)
        (self.film_dir / "film.py").write_text((HERE / "demo_film.py").read_text() + '\nPRODUCTION = dict(image_model="fal:flux-3.1")\n')
        code, out, err = self.call("run", self.film_dir, "--only", "image:A01", "image:A06")
        self.assertEqual(code, 1)                   # the run went through; the requests that may not start say why
        self.assertEqual([(r["request_id"], r["state"]) for r in out["requests"]], [("image:A01", "missing"), ("image:A06", "missing")])
        self.assertIn("production_approved", out["requests"][0]["error"])
        self.assertIn('2 request(s) could not be moved on (image:A01, image:A06); each row says why under "error"', err)
        code, out, err = self.call("resume", self.film_dir, "--job", "nope")
        self.assertEqual(code, 2)
        with lock("demo"):                          # one writer at a time
            code, out, err = self.call("status", self.film_dir)
        self.assertEqual(code, 2)
        self.assertIn("another command", err)

    def test_a_journal_no_command_could_use_is_called_unreadable(self):
        self.write(clip_model="fal:seedance-2.5", overrides={"video:A03": LOCAL["video"]})
        self.allow(budgets={"fal_usd": 50})
        self.local()
        self.http.on("POST", FAL_QUEUE, fal_job(1))
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "running")
        attempt = self.job_of("video:A01")
        good = {name: self.saved(name) for name in JOURNAL_FILES}
        job, frame = good["attempts.json"][attempt], good["accepted.json"]["image:A01"]
        without = lambda record, key: {k: v for k, v in record.items() if k != key}
        # each has an id, a state and a request id, as a record should - and not what the commands go on to use
        for name, bad in (("accepted.json", {**good["accepted.json"], "image:A01": "stills/A01.png"}),
                          ("accepted.json", {**good["accepted.json"], "image:A01": without(frame, "sha256")}),
                          ("accepted.json", {**good["accepted.json"], "image:A01": {**frame, "media": {"duration": 6.0}}}),
                          ("attempts.json", {attempt: {**job, "route_spec": {"name": "fal:seedance-2.5", "unit": "fal_usd"}}}),
                          ("attempts.json", {attempt: {**job, "state": "succeeded", "asset": None}}),
                          ("attempts.json", {attempt: {**job, "inputs": {}}}),
                          ("attempts.json", {attempt: {**job, "state": ["running"]}}),       # no word at all
                          ("attempts.json", {attempt: {**job, "state": {"is": "running"}}}),
                          ("spend.json", [{**good["spend.json"][0], "amount": "2.838"}]),
                          # numbers JSON can spell and no sum could take
                          ("spend.json", [{**good["spend.json"][0], "amount": 10 ** 400}]),
                          ("accepted.json", {**good["accepted.json"], "image:A01": {**frame, "media": {**frame["media"], "width": 10 ** 400}}}),
                          ("attempts.json", {attempt: {**job, "created_at": 10 ** 400}})):
            self.put(f"journal/{name}", json.dumps(bad))
            for argv in (("status", self.film_dir), ("resume", self.film_dir, "--job", attempt),
                         ("run", self.film_dir, "--max-new-jobs", "0"), ("install", self.film_dir, "--job", attempt)):
                code, out, err = self.call(*argv)
                self.assertEqual((code, out), (2, None), (name, argv, err))        # refused in plain words: not a fault (3)
                self.assertIn(f"{self.work / 'journal' / name}: unreadable", err)
                self.assertNotIn("Traceback", err)
            self.put(f"journal/{name}", json.dumps(good[name]))
        code, status, _ = self.call("status", self.film_dir)
        self.assertEqual((code, status["summary"]["running"]), (0, 1))

    def test_a_saved_answer_that_cannot_be_read_is_said_so_and_its_file_can_still_be_taken(self):
        self.write(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        self.http.on("POST", ":generateContent$", gemini_picture())
        with mock.patch.object(Journal, "complete", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                self.run_("image:A01")
        attempt = self.job_of("image:A01")
        receipt = self.work / f"journal/receipts/{attempt}.json"
        good = json.loads(receipt.read_text())
        for text in ("[]", "null", "{ half", json.dumps({**good, "fingerprint": "0" * 64}), json.dumps({**good, "sha256": 7}),
                     json.dumps({k: v for k, v in good.items() if k != "path"})):
            receipt.write_text(text)
            code, out, err = self.call("resume", self.film_dir, "--job", attempt)
            self.assertEqual((code, out), (2, None), text)
            self.assertIn(f"journal/receipts/{attempt}.json: unreadable (not the record of an answer saved for this attempt)", err)
            self.assertIn(f"import --job {attempt} --file FILE", err)
            code, out, err = self.call("run", self.film_dir, "--only", "image:A01", "--max-new-jobs", "0")
            self.assertEqual((code, out["requests"][0]["state"]), (1, "outcome_unknown"), text)   # the run goes on; the row says why
            self.assertIn("unreadable (not the record of an answer saved for this attempt)", out["requests"][0]["error"])
        self.assertEqual(self.saved("attempts.json")[attempt]["state"], "submitting")
        saved, = (self.work / "journal/media").glob("image-A01.*.png")          # the picture itself is on this machine
        code, out, _ = self.call("import", self.film_dir, "--job", attempt, "--file", saved)
        self.assertEqual((code, out["state"], out["file"]), (0, "succeeded", "stills/A01.png"))
        code, out, _ = self.call("run", self.film_dir, "--only", "image:A01")
        self.assertEqual((code, out["summary"], len(self.http.sent("POST"))), (0, {"cached": 1}, 1))

    def test_a_handoff_from_the_command_line(self):
        (self.film_dir / "film.py").write_text((HERE / "demo_film.py").read_text()
                                               + '\nPRODUCTION = dict(overrides={"video:A01": "runway:seedance-2.5"})\n')
        self.film = load_film(self.film_dir)
        self.allow(budgets={"runway_credits": 500}, prices={"runway:seedance-2.5": {"per_second": 12, **QUOTE}})
        self.local()
        code, out, _ = self.call("run", self.film_dir, "--only", "video:A01")
        self.assertEqual((code, out["summary"], out["spent"]), (0, {"waiting_for_asset": 1}, {"runway_credits": 72}))
        attempt = out["requests"][0]["attempt_id"]
        receipt = self.put("incoming/receipt.json", json.dumps({"amount": 64, "confirmed": True, "source_job_id": "rw-9"}))
        code, out, _ = self.call("import", self.film_dir, "--job", attempt, "--file", clip(6, (1280, 720), 30, sound=True), "--receipt", receipt)
        self.assertEqual((code, out["state"], out["file"]), (0, "succeeded", "clips/A01.mp4"))
        code, out, _ = self.call("run", self.film_dir)
        self.assertEqual((code, out["summary"], out["spent"], out["requests"]), (0, {"cached": 20}, {"runway_credits": 64}, []))
        code, out, _ = self.call("install", self.film_dir, "--job", attempt)
        self.assertEqual((code, out["state"]), (0, "succeeded"))


# ------------------------------------------------------------------------------------------------ the film itself
class Tianmu(unittest.TestCase):
    def test_the_plan_needs_no_model_library_and_no_network(self):
        """Planning 梦游天姥吟留别 from nothing but its script, in a fresh interpreter."""
        code = ("import json, sys\n"
                "from studio import load_film, plan\n"
                "p = plan.build(load_film('films/tianmu'))\n"
                "heavy = [m for m in ('torch', 'diffusers', 'transformers', 'cv2', 'numpy', 'soundfile', 'scipy', 'PIL', 'urllib.request') if m in sys.modules]\n"
                "print(json.dumps({'heavy': heavy, 'requests': len(p.requests), 'routes': sorted(p.routes), 'estimate': p.estimate()}))\n")
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "CINEMA_WORK": work},
                                 capture_output=True, text=True, check=True)
        got = json.loads(out.stdout)
        self.assertEqual(got["heavy"], [])
        self.assertEqual(got["routes"], sorted(routes.DEFAULTS.values()))
        self.assertEqual(got["requests"], 87 + 50 + 23 + 62)       # with its three corrections still to be taken over
        self.assertEqual((got["estimate"]["totals"], got["estimate"]["unpriced"], got["estimate"]["lengths_estimated"]), ({}, [], True))

    def test_its_credits_read_as_before(self):
        film = load_film(ROOT / "films" / "tianmu")
        with tempfile.TemporaryDirectory() as work, mock.patch.dict(os.environ, {"CINEMA_WORK": work}):
            self.assertEqual(planning.credit_rows(film), ["FLUX.2 klein · Depth Anything V2 · LivePortrait", "Qwen3-TTS", "ACE-Step 1.5"])
            self.assertEqual(planning.routed_elsewhere(film), {})


if __name__ == "__main__":
    unittest.main()
