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
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from studio import load_film, routes, stills, timeline  # noqa: E402
from studio import plan as planning  # noqa: E402
from studio.journal import Journal, file_hash, lock, probe  # noqa: E402
from studio.produce import Engine, main  # noqa: E402
from studio.providers import FAL_QUEUE, GEMINI, Adapters, Fal, Gemini, Rejected, Response, Unreachable  # noqa: E402
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GEMINI_HOST = GEMINI.split("//")[1]
FAL_JOB = f"https://{FAL_QUEUE}/bytedance/seedance-2.5/requests/"
LOCAL = dict(image="local:flux-2-klein-4b", video="local:studio-2.5d")
QUOTE = {"source": "the provider's price page", "checked_at": "2026-12-13"}

_made = tempfile.TemporaryDirectory()
unittest.addModuleCleanup(_made.cleanup)
_cache: dict = {}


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


# ------------------------------------------------------------------------------------------------ the catalog
class Catalog(unittest.TestCase):
    def test_the_routes(self):
        cat = routes.catalog()
        self.assertEqual(len(cat), 20)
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

    def refused(self, needle, *only, **kw):
        """run - of image:A01 unless told, of everything for "*" - is refused, and nothing was sent or set aside."""
        with self.assertRaises(FilmError) as caught:
            with lock(self.film.SLUG):
                self.engine(**kw.pop("keys", {})).run(None if only == ("*",) else list(only) or ["image:A01"], **kw)
        self.assertIn(needle, str(caught.exception))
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
        with self.assertRaises(FilmError) as caught:
            self.run_("image:A06")                   # 0.039 spent with Gemini; fal's 0.03 would pass 0.06
        self.assertIn("past budget_usd of 0.06", str(caught.exception))
        self.assertEqual(len(self.http.sent("POST")), 1)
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
        self.refused("unattended", "image", "video")
        self.refused("runway:seedance-2.5", "*")                             # everything: the handoff and the local steps
        self.refused("unattended", "image:A01", handoff=True)                # nor may an API request be handed off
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
        with self.assertRaises(FilmError) as caught:
            self.run_("image:A01")
        self.assertIn("held no generated media (IMAGE_SAFETY)", str(caught.exception))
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

    def test_an_answer_the_studio_cannot_read_is_kept_and_read_again_without_asking(self):
        self.choose(image_model="gemini:gemini-nano-banana-3")
        self.allow(budgets={"gemini_usd": 5})
        answer = gemini_picture()(None)
        self.http.on("POST", ":generateContent$", answer)
        with mock.patch.object(Adapters, "_content_output", side_effect=KeyError("candidates")):   # a reader with a fault
            with self.assertRaises(FilmError) as caught:
                self.run_("image:A01")
        attempt = self.job_of("image:A01")
        self.assertIn(f"could not be read (KeyError: 'candidates'); the answer is kept as journal/answers/{attempt}.json",
                      str(caught.exception))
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
        with self.assertRaises(FilmError) as caught:
            self.run_("image:A01")
        self.assertIn("several results where one was asked for", str(caught.exception))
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
        with self.assertRaises(Unreachable):
            self.run_("video:A01")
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
        with self.assertRaises(FilmError) as caught:
            self.run_("video:A01")
        attempt = self.job_of("video:A01")
        self.assertIn(f"gave no job id; the answer is kept as journal/answers/{attempt}.json", str(caught.exception))
        self.assertEqual(json.loads((self.work / f"journal/answers/{attempt}.json").read_text()), {"detail": "accepted"})
        row = self.run_("video:A01")["video:A01"]
        self.assertEqual((row["state"], len(self.http.sent("POST"))), ("outcome_unknown", 1))
        ticket = {"provider": "fal", "id": "r7", "status_url": f"{FAL_JOB}r7/status", "response_url": f"{FAL_JOB}r7"}
        self.assertEqual(self.do("reconcile", attempt, ticket=ticket)["state"], "running")
        self.assertEqual(self.run_("video:A01")["video:A01"]["state"], "succeeded")
        self.assertEqual(len(self.http.sent("POST")), 1)

    def test_an_unanswered_submission_settled_as_failed(self):
        self.http.on("POST", FAL_QUEUE, Response(502, {}, b"bad gateway"), fal_job(3))
        with self.assertRaises(FilmError) as caught:
            self.run_("video:A01")
        self.assertIn("HTTP 502", str(caught.exception))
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
        with self.assertRaises(Rejected) as caught:
            self.run_("video:A01")
        self.assertIn("duration must be 4 to 30", str(caught.exception))
        rows = {r["request_id"]: r for r in self.do("status")}
        self.assertEqual((rows["video:A01"]["state"], rows["video:A01"]["estimate"]), ("rejected", 2.838))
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
        guide = self.work / f"journal/conditioning/{attempt}.mp3"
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


# ------------------------------------------------------------------------------------------------ the command line
class CommandLine(Studio):
    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(a) for a in argv])
        return code, (json.loads(out.getvalue()) if out.getvalue() else None), err.getvalue()

    def test_reading_commands(self):
        code, listed, _ = self.call("routes")
        self.assertEqual((code, len(listed)), (0, 20))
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
        code, out, err = self.call("run", self.film_dir, "--only", "image:A01")
        self.assertEqual(code, 2)
        self.assertIn("production_approved", err)
        code, out, err = self.call("resume", self.film_dir, "--job", "nope")
        self.assertEqual(code, 2)
        with lock("demo"):                          # one writer at a time
            code, out, err = self.call("status", self.film_dir)
        self.assertEqual(code, 2)
        self.assertIn("another command", err)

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
