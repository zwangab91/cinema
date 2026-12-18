"""studio.review: each shot's checks as data, the gate on a clip (studio.qc, and a model's look booked in the ledger),
eye verdicts and the site's verdicts as records in notes/review/r<N>/, the round's call and to-do list; and
python -m studio.produce drive, which repeats run and gates each clip it puts in place.

The film is tests/demo_film.py. No model is called: the look goes through review.ask_model, faked here; drive runs a
fake produce engine. The gate's own qc runs for real on small clips made here with ffmpeg.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio import fixes, ledger, load_film, produce, review  # noqa: E402
from studio.journal import lock_at  # noqa: E402
from studio.providers import NotSent  # noqa: E402
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent
HAVE_FFMPEG = shutil.which("ffmpeg") is not None


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*a, **k)
    return code, out.getvalue()


def frames(seed, n, start=0):
    """n frames (90x160, grey) of a slow pan over a textured scene that sways a little: a clean take."""
    import cv2
    rng = np.random.default_rng(seed)
    world = cv2.GaussianBlur(rng.random((260, 700)).astype(np.float32), (0, 0), 4)
    world = (world - world.min()) / (world.max() - world.min()) * 200 + 20
    ys, xs = np.mgrid[0:90, 0:160].astype(np.float32)
    out = []
    for i in range(start, start + n):
        mx = xs + 40 + 0.25 * i + 0.6 * np.sin(2 * np.pi * (ys / 30 + i / 24))
        my = ys + 60 + 0.6 * np.cos(2 * np.pi * (xs / 40 + i / 30))
        out.append(cv2.remap(world, mx, my, cv2.INTER_LINEAR))
    return out


def write_clip(path: Path, pictures):
    raw = np.stack([np.repeat(f.astype(np.uint8)[:, :, None], 3, 2) for f in pictures]).tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "160x90",
                    "-r", "24", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "10", str(path)],
                   input=raw, check=True)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.film_dir = self.root / "films" / "demo"
        self.film_dir.mkdir(parents=True)
        shutil.copyfile(HERE / "demo_film.py", self.film_dir / "film.py")
        self.work = self.root / "work" / "demo"
        (self.work / "clips").mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(self.root / "work")})
        env.start()
        self.addCleanup(env.stop)
        review._SHA.clear()

    def film(self):
        return load_film(self.film_dir)

    def fake_clip(self, sid, data=b"clip", age=0.0):
        p = self.work / "clips" / f"{sid}.mp4"
        p.write_bytes(data)
        if age:
            t = time.time() - age
            os.utime(p, (t, t))
        return p

    def record(self, sid, who, n=1):
        return json.loads((self.work / "notes" / "review" / f"r{n}" / f"{sid}.{who}.json").read_text())


class Checks(Base):
    def test_film_wide_then_the_leads_then_the_shots_own(self):
        f = self.film()
        a01 = review.checks_for(f, next(s for s in f.all_shots() if s["id"] == "A01"))
        a02 = review.checks_for(f, next(s for s in f.all_shots() if s["id"] == "A02"))
        self.assertEqual(a01["clip"], review.CLIP_CHECKS)                  # no lead in A01
        self.assertEqual(a02["clip"], review.CLIP_CHECKS + review.LEAD_CHECKS)
        self.assertIn(review.LEAD_KEY_FRAME_CHECKS[0], a02["key_frame"])
        fixes.change(self.film_dir, self.work, 1, "owner", "the gate missed the cup", "shot:A02", lambda d: d["shots"]
                     .setdefault("A02", {}).setdefault("set", {}).update(clip_checks=["The cup stays in his hand",
                                                                                      review.CLIP_CHECKS[0]]))
        f = self.film()
        a02 = review.checks_for(f, next(s for s in f.all_shots() if s["id"] == "A02"))
        self.assertEqual(a02["clip"][-1], "The cup stays in his hand")
        self.assertEqual(a02["clip"].count(review.CLIP_CHECKS[0]), 1)     # said once

    def test_the_film_replaces_the_defaults(self):
        with open(self.film_dir / "film.py", "a") as f:
            f.write("\nREVIEW_CHECKS = {'clip': ['One sun only'], 'lead': ['He keeps his hat']}\n")
        film = self.film()
        a02 = review.checks_for(film, next(s for s in film.all_shots() if s["id"] == "A02"))
        self.assertEqual(a02["clip"], ["One sun only", "He keeps his hat"])
        self.assertEqual(a02["key_frame"], review.KEY_FRAME_CHECKS + review.LEAD_KEY_FRAME_CHECKS)
        film.REVIEW_CHECKS = ["Only this"]
        self.assertEqual(review.checks_for(film, {"id": "A02", "libai": True})["clip"], ["Only this"])
        film.REVIEW_CHECKS = {"clips": []}
        with self.assertRaises(FilmError):
            review.checks_for(film, {"id": "A01"})

    def test_checks_command(self):
        code, out = quiet(review.main, ["checks", str(self.film_dir), "--only", "A03", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(list(json.loads(out)), ["A03"])
        code, out = quiet(review.main, ["checks", str(self.film_dir), "--only", "Z09"])
        self.assertEqual(code, 2)
        self.assertIn("no shot Z09", out)


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class GateWithQc(Base):
    """The gate's qc for real, on clips made here: one clean take, one with a hidden cut."""

    def setUp(self):
        super().setUp()
        write_clip(self.work / "clips" / "A01.mp4", frames(1, 72))
        write_clip(self.work / "clips" / "A05.mp4", frames(3, 36) + frames(4, 36))
        (self.work / "timeline.json").write_text(json.dumps({"shots": [
            {"id": "A01", "dur": 2.5, "head": 0, "tail": 0, "trans": "cut"},
            {"id": "A05", "dur": 2.5, "head": 0, "tail": 0, "trans": "cut"}]}))

    def test_a_clean_take_passes_and_a_hidden_cut_fails(self):
        code, out = quiet(review.main, ["gate", str(self.film_dir), "--round", "2"])
        self.assertEqual(code, 1, out)
        a01, a05 = self.record("A01", "gate", 2), self.record("A05", "gate", 2)
        self.assertEqual(a01["result"], "pass", a01)
        self.assertEqual(a05["result"], "fail")
        self.assertIn("cut", [f["kind"] for f in a05["qc_faults"]])
        self.assertEqual(a05["clip"]["path"], "clips/A05.mp4")
        self.assertEqual(len(a05["clip"]["sha256"]), 64)
        self.assertEqual(a05["used_seconds"], 2.5)
        self.assertIn(review.CLIP_CHECKS[0], a05["checks"])
        self.assertTrue(review.gated(self.work, 2, "A05"))

    def test_a_clip_qc_cannot_read_fails_and_is_not_looked_at(self):
        self.fake_clip("A02", b"half a file")
        with mock.patch.object(review, "ask_model") as asked:
            rec = review.gate(self.film(), self.work, 2, ["A02"], with_look=True, log=lambda m: None)["A02"]
        asked.assert_not_called()
        self.assertEqual(rec["result"], "fail")
        self.assertIn("qc could not read the clip", rec["why"][0])
        self.assertFalse((self.work / "journal" / "services.json").exists())    # nothing booked


class Gate(Base):
    """The gate with qc faked (qc_shot), so that only the gate's own logic is under test."""

    def setUp(self):
        super().setUp()
        self.found = {"A01": [], "A02": [{"kind": "flash", "frames": [3, 5], "in_cut": True, "seconds": 0.12},
                                         {"kind": "jump", "frames": [80, 81], "in_cut": False, "seconds": 3.3}],
                      "A03": [{"kind": "cut", "frames": [30, 31], "in_cut": True, "seconds": 1.25}]}
        p = mock.patch.object(review, "qc_shot", side_effect=lambda work, sid, fps=24: (self.found[sid], 6.0))
        p.start()
        self.addCleanup(p.stop)

    def test_only_faults_in_the_cut_fail_a_clip(self):
        for sid in ("A01", "A02", "A03"):
            self.fake_clip(sid, sid.encode())
        got = review.gate(self.film(), self.work, 1, log=lambda m: None)
        self.assertEqual({k: r["result"] for k, r in got.items()}, {"A01": "pass", "A02": "pass", "A03": "fail"})
        self.assertEqual(got["A03"]["why"], ["qc: cut at 1.25s"])
        self.assertNotIn("A04", got)                                       # no clip, nothing gated

    def test_gating_a_new_take_again_keeps_the_old_gate(self):
        self.fake_clip("A03", b"take 1")
        review.gate(self.film(), self.work, 1, ["A03"], log=lambda m: None)
        self.assertTrue(review.gated(self.work, 1, "A03"))
        self.fake_clip("A03", b"take two")
        self.assertFalse(review.gated(self.work, 1, "A03"))
        s = review.summary(self.film(), self.work, 1)
        self.assertIn("stale", s["shots"][0]["gate"])
        self.found["A03"] = []
        review.gate(self.film(), self.work, 1, ["A03"], log=lambda m: None)
        self.assertEqual(self.record("A03", "gate")["result"], "pass")
        old = json.loads((self.work / "notes/old/review/r1/A03.gate.1.json").read_text())
        self.assertEqual(old["result"], "fail")

    def test_a_look_is_booked_before_and_settled_after(self):
        self.fake_clip("A02", b"take")
        (self.work / "journal").mkdir()
        (self.work / "journal" / "attempts.json").write_text(json.dumps({
            "j1": {"id": "j1", "created_at": 10, "request": {"id": "video:A02", "prompt": "older words"}},
            "j2": {"id": "j2", "created_at": 20, "request": {"id": "video:A02", "prompt": "The poet raises a cup."}}}))
        asked = {}
        answer = {"verdict": "retake", "usable_until": 2.0,
                  "problems": [{"at": 2.1, "what": "a second cup appears", "severity": "major"}]}

        def fake_ask(path, question, *, model, **kw):
            asked.update(path=str(path), question=question, model=model)
            booked = ledger.read(self.work)
            asked["state_during_call"] = booked[-1]["state"]
            return json.dumps(answer), {"promptTokenCount": 10000, "candidatesTokenCount": 500,
                                        "thoughtsTokenCount": 500}, "resp-1"

        with mock.patch.object(review, "ask_model", side_effect=fake_ask):
            rec = review.gate(self.film(), self.work, 3, ["A02"], with_look=True, log=lambda m: None)["A02"]
        self.assertEqual(asked["state_during_call"], "reserved")           # booked before the call
        self.assertIn("The poet raises a cup.", asked["question"])         # the prompt as last sent
        self.assertIn("- " + review.LEAD_CHECKS[0], asked["question"])
        self.assertIn("6.00 s", asked["question"])
        self.assertEqual(asked["model"], review.LOOK_MODEL)
        booked = ledger.read(self.work)
        self.assertEqual(len(booked), 1)
        b = booked[0]
        self.assertEqual((b["kind"], b["route"], b["unit"], b["state"], b["request"], b["receipt"]),
                         ("review", f"gemini:{review.LOOK_MODEL}", "gemini_usd", "done", "video:A02", "resp-1"))
        self.assertAlmostEqual(b["amount"], review.look_cost({"promptTokenCount": 10000, "candidatesTokenCount": 500,
                                                               "thoughtsTokenCount": 500}))
        self.assertFalse(b["confirmed"])
        self.assertEqual(rec["result"], "fail")
        self.assertEqual(rec["look"]["answer"], answer)
        self.assertEqual(rec["look"]["booking"], b["id"])
        self.assertIn("look: retake (2.1s major: a second cup appears)", rec["why"])

    def test_a_look_that_was_not_sent_costs_nothing_and_does_not_pass(self):
        self.fake_clip("A01")
        with mock.patch.object(review, "ask_model", side_effect=NotSent("not sent: GEMINI_API_KEY is not set")):
            rec = review.gate(self.film(), self.work, 1, ["A01"], with_look=True, log=lambda m: None)["A01"]
        b = ledger.read(self.work)[0]
        self.assertEqual((b["state"], b["amount"]), ("failed", 0))
        self.assertEqual(rec["result"], "fail")
        self.assertIn("no readable answer", rec["why"][0])

    def test_a_look_waits_while_a_produce_step_holds_the_journal(self):
        self.fake_clip("A01")
        held = lock_at(self.work)
        held.__enter__()
        released = []

        def wait(_):
            if not released:
                held.__exit__(None, None, None)
                released.append(1)

        with mock.patch.object(review, "ask_model", return_value=('{"verdict": "use"}', {}, None)), \
                mock.patch.object(review.time, "sleep", side_effect=wait):
            rec = review.gate(self.film(), self.work, 1, ["A01"], with_look=True, log=lambda m: None)["A01"]
        self.assertEqual(released, [1])
        self.assertEqual(rec["result"], "pass")
        b = ledger.read(self.work)[0]
        self.assertEqual(b["state"], "done")
        self.assertEqual(b["amount"], review.look_estimate(6.0))          # no tokens reported: the estimate stands

    def test_watch_waits_for_a_clip_to_settle_and_for_production_to_end(self):
        self.fake_clip("A01", age=120)
        fresh = self.fake_clip("A03", b"new take")
        busy = iter([True, False, False, False])
        naps = []

        def nap(_):
            naps.append(1)
            if len(naps) == 1:      # the fresh clip has sat long enough by the next look
                t = time.time() - 60
                os.utime(fresh, (t, t))

        got = review.watch(self.film(), self.work, 1, ["A01", "A03", "A05"], settle=30, poll=0, log=lambda m: None,
                           sleep=nap, busy=lambda: next(busy))
        self.assertEqual(set(got), {"A01", "A03"})
        self.assertGreaterEqual(len(naps), 1)
        self.assertTrue(review.gated(self.work, 1, "A03"))

    def test_produce_busy_sees_the_journal_lock_without_taking_it(self):
        if not Path("/proc/locks").exists():
            self.skipTest("no /proc/locks")
        with mock.patch.object(Path, "glob", return_value=[]):             # no studio.produce process to find
            self.assertFalse(review.produce_busy(self.work))
            with lock_at(self.work):
                self.assertTrue(review.produce_busy(self.work))
            self.assertFalse(review.produce_busy(self.work))


class Verdicts(Base):
    def test_an_eye_verdict_in_the_reviewers_schema(self):
        self.fake_clip("A03")
        code, out = quiet(review.main, ["verdict", str(self.film_dir), "A03", "--round", "4", "--by", "eye2",
                                        "--verdict", "trim", "--usable-until", "4.5",
                                        "--problem", "4.6s major: his hand grows a sixth finger",
                                        "--problem", "the light flickers", "--hint", "qc cut at 1.2s: dismissed",
                                        "--note", "use until 4.5 s"])
        self.assertEqual(code, 0, out)
        v = self.record("A03", "eye2", 4)
        self.assertEqual({k: v[k] for k in ("verdict", "usable_until", "hints_checked", "retake_note", "by", "round")},
                         {"verdict": "trim", "usable_until": 4.5, "hints_checked": ["qc cut at 1.2s: dismissed"],
                          "retake_note": "use until 4.5 s", "by": "eye2", "round": 4})
        self.assertEqual(v["problems"], [{"at": 4.6, "severity": "major", "what": "his hand grows a sixth finger"},
                                         {"what": "the light flickers"}])
        self.assertEqual(len(v["clip"]["sha256"]), 64)

    def test_what_a_verdict_must_have(self):
        f = self.film()
        for kw, said in ((dict(shot="Z99", by="eye", value="use"), "no shot"),
                         (dict(shot="A01", by="gate", value="use"), "gate"),
                         (dict(shot="A01", by="eye one", value="use"), "cannot name"),
                         (dict(shot="A01", by="eye", value="keep"), "one of"),
                         (dict(shot="A01", by="eye", value="retake"), "needs a reason")):
            with self.subTest(**kw), self.assertRaises(FilmError) as e:
                review.verdict(f, self.work, kw["shot"], 1, kw["by"], kw["value"])
            self.assertIn(said, str(e.exception))

    def test_a_reviewers_file_and_a_changed_mind(self):
        src = self.root / "eye.json"
        src.write_text(json.dumps({"verdict": "retake", "usable_until": 1.0, "problems": [{"at": 1.1, "what": "x"}],
                                   "hints_checked": ["h"], "retake_note": "No smoke."}))
        code, out = quiet(review.main, ["verdict", str(self.film_dir), "A01", "--round", "1", "--by", "eye1",
                                        "--from", str(src)])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.record("A01", "eye1")["retake_note"], "No smoke.")
        code, out = quiet(review.main, ["verdict", str(self.film_dir), "A01", "--round", "1", "--by", "eye1",
                                        "--verdict", "use"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.record("A01", "eye1")["verdict"], "use")
        old = json.loads((self.work / "notes/old/review/r1/A01.eye1.1.json").read_text())
        self.assertEqual(old["verdict"], "retake")

    def test_the_sites_verdicts_by_owner_site(self):
        edits = {"format": 2, "shots": {
            "A01": {"verdict": "keep"},
            "A02": {"verdict": "fix", "note": "Trim the first half second",
                    "marks": [{"frame": 36, "where": "clip", "note": "a jump here"}, {"frame": 2, "where": "film"}],
                    "video_prompt": "The poet at a banquet table, still."},
            "A03": {"verdict": "retake", "note": "His face changes."},
            "A04": {"note": "only a note"},
            "Q01": {"verdict": "retake", "note": "not this film's"},
            "A05": {"verdict": "maybe"}}}
        p = self.root / "edits.json"
        p.write_text(json.dumps(edits))
        code, out = quiet(review.main, ["from-site", str(self.film_dir), "--round", "5", "--edits", str(p)])
        self.assertEqual(code, 0, out)
        self.assertIn("3 verdicts", out)
        self.assertEqual(self.record("A01", review.SITE, 5)["verdict"], "use")
        a02 = self.record("A02", review.SITE, 5)
        self.assertEqual((a02["verdict"], a02["retake_note"]), ("fix", "Trim the first half second"))
        self.assertEqual(a02["problems"], [{"at": 1.5, "frame": 36, "where": "clip", "what": "a jump here"}])
        self.assertEqual(a02["proposed"], {"video_prompt": "The poet at a banquet table, still."})
        self.assertEqual(self.record("A03", review.SITE, 5)["verdict"], "retake")
        names = sorted(f.name for f in (self.work / "notes/review/r5").iterdir())
        self.assertEqual(names, ["A01.owner-site.json", "A02.owner-site.json", "A03.owner-site.json"])


class Summary(Base):
    def test_the_call_and_the_to_do_list(self):
        f = self.film()
        for sid in ("A01", "A02", "A03", "A04"):
            self.fake_clip(sid, sid.encode())
        review.verdict(f, self.work, "A01", 1, "eye1", "use")
        review.verdict(f, self.work, "A02", 1, "eye1", "use")
        review.verdict(f, self.work, "A02", 1, "eye2", "trim", usable_until=3.0, note="cut before the jump")
        review.verdict(f, self.work, "A03", 1, "eye1", "fix", note="clip_in 12")
        review.verdict(f, self.work, "A03", 1, review.SITE, "retake", note="His face changes.")
        with mock.patch.object(review, "qc_shot", return_value=([], 5.0)):
            review.gate(f, self.work, 1, ["A04"], log=lambda m: None)
        s = review.summary(f, self.work, 1)
        self.assertEqual([(r["shot"], r["call"]) for r in s["shots"]],
                         [("A01", "use"), ("A02", "trim"), ("A03", "retake"), ("A04", None)])
        self.assertEqual(s["counts"], {"use": 1, "trim": 1, "retake": 1, "unreviewed": 1})
        self.assertEqual([(t["shot"], t["do"]) for t in s["todo"]],
                         [("A02", "trim"), ("A03", "retake"), ("A04", "review")])
        self.assertEqual(s["todo"][1]["why"], ["owner-site: His face changes."])
        self.assertEqual(s["shots"][3]["gate"], "pass")
        code, out = quiet(review.main, ["summary", str(self.film_dir), "--round", "1"])
        self.assertEqual(code, 0)
        self.assertIn("| A02 | - | eye1: use; eye2: trim (until 3.0 s) | trim |", out)
        self.assertIn("- A03: retake", out)
        code, out = quiet(review.main, ["summary", str(self.film_dir), "--round", "1", "--only", "A05", "--json"])
        self.assertEqual(json.loads(out)["todo"], [{"shot": "A05", "do": "make the clip", "why": []}])


class FakeEngine:
    """A stand-in for produce.Engine: each run answers the next scripted rows and does what each script step says."""
    script = []
    runs = []

    def __init__(self, plan):
        self.plan = plan
        self.journal = mock.Mock()
        self.journal.ledger.totals.return_value = {"fal_usd": 1.5 * len(FakeEngine.runs)}

    def run(self, only=None, *, max_new_jobs=1, handoff=False):
        FakeEngine.runs.append((tuple(only or ()), max_new_jobs))
        step = FakeEngine.script[min(len(FakeEngine.runs), len(FakeEngine.script)) - 1]
        if callable(step.get("do")):
            step["do"]()
        return [dict(r) for r in step["rows"]]


class Drive(Base):
    def setUp(self):
        super().setUp()
        FakeEngine.runs = []
        for p in (mock.patch.object(produce, "Engine", FakeEngine),
                  mock.patch.object(review, "qc_shot", return_value=([], 5.0))):
            p.start()
            self.addCleanup(p.stop)
        self.lines = []

    def drive(self, **kw):
        kw.setdefault("every", 0)
        return produce.drive(str(self.film_dir), ["video:A01", "video:A02"], sleep=lambda s: None,
                             say=self.lines.append, **kw)

    def test_runs_until_nothing_is_open_and_gates_each_new_clip(self):
        self.fake_clip("A02", b"there before the drive", age=600)
        FakeEngine.script = [
            {"rows": [{"request_id": "video:A01", "state": "running"}, {"request_id": "video:A02", "state": "cached"}]},
            {"rows": [{"request_id": "video:A01", "state": "running"}, {"request_id": "video:A02", "state": "cached"}]},
            {"rows": [{"request_id": "video:A01", "state": "cached", "installed": True},
                      {"request_id": "video:A02", "state": "cached"}], "do": lambda: self.fake_clip("A01", b"new")}]
        out = self.drive(max_new_jobs=2, gate=7)
        self.assertEqual(out["rounds"], 3)
        self.assertEqual(out["open"], [])
        self.assertEqual(out["gated"], {"A01": "pass"})                    # A02's clip was there before: not new
        self.assertEqual(FakeEngine.runs, [(("video:A01", "video:A02"), 2)] * 3)
        self.assertTrue((self.work / "notes/review/r7/A01.gate.json").exists())
        self.assertFalse((self.work / "notes/review/r7/A02.gate.json").exists())
        log = Path(out["log"]).read_text()
        self.assertTrue(out["log"].startswith(str(self.work / "notes" / "logs" / "drive-")))
        self.assertIn("round 1: open 1", log)
        self.assertIn("round 3: open 0", log)
        self.assertIn("A01: pass", log)

    def test_a_row_with_an_error_does_not_hold_the_drive_but_ends_it_with_1(self):
        FakeEngine.script = [{"rows": [{"request_id": "video:A01", "state": "ready", "error": "budget"},
                                       {"request_id": "video:A02", "state": "cached"}]}]
        code, out = quiet(produce.main, ["drive", str(self.film_dir), "--only", "video:A01", "--every", "0",
                                         "--log", str(self.root / "drive.txt")])
        self.assertEqual(code, 1, out)
        self.assertEqual(len(FakeEngine.runs), 1)
        self.assertIn('"error": "budget"', out)
        self.assertIn("round 1: open 0", (self.root / "drive.txt").read_text())

    def test_it_stops_after_its_rounds_and_waits_while_the_journal_is_held(self):
        FakeEngine.script = [{"rows": [{"request_id": "video:A01", "state": "running"}]}]
        held = lock_at(self.work)
        held.__enter__()
        naps = []

        def nap(_):
            naps.append(1)
            if len(naps) == 1:
                held.__exit__(None, None, None)

        out = produce.drive(str(self.film_dir), ["video:A01"], rounds=3, every=0, sleep=nap, say=self.lines.append)
        self.assertEqual((out["rounds"], out["open"]), (3, ["video:A01"]))
        self.assertEqual(len(FakeEngine.runs), 2)                         # the first round found the journal held
        self.assertIn("another command is working on the journal", self.lines[1])

    def test_look_needs_a_gate_round(self):
        code, out = quiet(produce.main, ["drive", str(self.film_dir), "--look", "--every", "0"])
        self.assertEqual(code, 2)
        self.assertIn("--look goes with --gate", out)


if __name__ == "__main__":
    unittest.main()
