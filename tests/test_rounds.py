"""studio.rounds: a round's head and window, the round log made from the heads, the fixes, the verdicts and the
journal's spend; the secrets scan; the conversation record; the round's two saves with the scan and verify
--download; and the end-of-round checks.

The film is tests/demo_film.py; the bucket is the offline stand-in (tests/gcs_fake.py). Every secret the scan is shown
here is built from pieces at run time, so that this file does not match the scan itself.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gcs_fake import Fake  # noqa: E402
from studio import fixes, load_film, review, rounds  # noqa: E402
from studio import store as S  # noqa: E402
from studio.gcs import Bucket  # noqa: E402
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# made-up secrets, one per pattern, built so that none is written whole in this file
SECRETS = {
    "a Google access token": "y" + "a29." + "A0b1C2d3" * 4,
    "a Google API key": "AI" + "za" + "Sy" + "Q" * 33,
    "a secret key": "s" + "k-" + "proj-" + "Z9y8X7w6" * 3,
    "a private key": "-----BEGIN RSA PRIVATE " + "KEY-----",
    "an email address": "someone.made.up@" + "gm" + "ail.com",
    "a path into the home folder": "/ro" + "ot/.claude/projects/x.jsonl",
    "a cloud project id": "gen-lang-" + "client-0000000000",
}


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*a, **k)
    return code, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.film_dir = self.root / "films" / "demo"
        self.film_dir.mkdir(parents=True)
        shutil.copyfile(HERE / "demo_film.py", self.film_dir / "film.py")
        self.work = self.root / "work" / "demo"
        self.work.mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(self.root / "work")})
        env.start()
        self.addCleanup(env.stop)
        review._SHA.clear()

    def film(self):
        return load_film(self.film_dir)

    def started(self, n, at):
        """Round n, started at the given time (seconds since 1970)."""
        rounds.start(self.film(), self.work, n, f"round {n}")
        p = self.work / "notes" / "rounds" / f"r{n}.json"
        rec = json.loads(p.read_text())
        rec["started"] = at
        p.write_text(json.dumps(rec))


class Start(Base):
    def test_a_round_starts_with_a_head_to_fill_in_and_its_window(self):
        code, out = quiet(rounds.main, ["start", str(self.film_dir), "--round", "3", "--title", "the clip retakes"])
        self.assertEqual(code, 0, out)
        head = (self.work / "notes/rounds/r3.md").read_text()
        self.assertTrue(head.startswith("## Round 3: the clip retakes ("))
        self.assertIn("- Asked by:", head)
        meta = json.loads((self.work / "notes/rounds/r3.json").read_text())
        self.assertEqual((meta["round"], meta["film"], meta["title"]), (3, "demo", "the clip retakes"))
        self.assertIsInstance(meta["started"], float)
        self.assertTrue((self.work / "notes/decisions.md").exists())
        code, out = quiet(rounds.main, ["start", str(self.film_dir), "--round", "3"])
        self.assertEqual(code, 2)
        self.assertIn("started already", out)


class Log(Base):
    def setUp(self):
        super().setUp()
        self.started(1, 1000.0)
        self.started(2, 2000.0)
        (self.work / "notes/rounds/r1.md").write_text("## Round 1: key frames (1 Jan)\n\n- Asked by: \"redo A01\"\n")
        j = self.work / "journal"
        j.mkdir()
        (j / "attempts.json").write_text(json.dumps({"a1": {"id": "a1", "created_at": 1500.0},
                                                     "a2": {"id": "a2", "created_at": 2500.0}}))
        (j / "spend.json").write_text(json.dumps([
            {"attempt_id": "a1", "route": "fal:seedance", "unit": "fal_usd", "amount": 2.0, "state": "accepted",
             "confirmed": False},
            {"attempt_id": "a2", "route": "gemini:omni", "unit": "gemini_usd", "amount": 0.5, "state": "accepted",
             "confirmed": True},
            {"attempt_id": "a9", "route": "fal:seedance", "unit": "fal_usd", "amount": 1.0, "state": "reserved",
             "confirmed": False}]))
        (j / "services.json").write_text(json.dumps([
            {"id": "svc-1", "kind": "review", "route": "gemini:gemini-pro-latest", "unit": "gemini_usd",
             "amount": 0.04, "state": "done", "estimate": True, "confirmed": False, "at": "1970-01-01T00:41:40Z"}]))
        fixes.change(self.film_dir, self.work, 1, "owner", "trim the mist", "shot:A01",
                     lambda d: d["shots"].setdefault("A01", {}).setdefault("set", {}).update(clip_in=12))
        fixes.change(self.film_dir, self.work, 2, "agent", "a plainer lead", "value:STILL_LEAD",
                     lambda d: d["globals"].update(STILL_LEAD="A film still."))
        review.verdict(self.film(), self.work, "A01", 2, "eye1", "retake", note="No smoke.")

    def test_each_round_with_its_fixes_verdicts_and_spend(self):
        code, out = quiet(rounds.main, ["log", str(self.film_dir)])
        self.assertEqual(code, 0, out)
        text = (self.work / "notes/ROUNDS.md").read_text()
        one, two = text.split("## Round 2:")[0], text.split("## Round 2:")[1].split("## Totals")[0]
        self.assertIn("## Round 1: key frames (1 Jan)", one)
        self.assertIn("| shot:A01 | owner | set clip_in | trim the mist |", one)
        self.assertIn("| `fal:seedance` | fal_usd | 1 | 2.00 | 0.00 |", one)
        self.assertIn("Total: 2.00 fal_usd", one)
        self.assertIn("| value:STILL_LEAD | agent | value replaced | a plainer lead |", two)
        self.assertIn("| A01 | - | eye1: retake | retake |", two)
        self.assertIn("- A01: retake (eye1: No smoke.)", two)
        self.assertIn("| `gemini:omni` | gemini_usd | 1 | 0.00 | 0.50 |", two)
        self.assertIn("| review | `gemini:gemini-pro-latest` | gemini_usd | 1 | 0.04 | 0.00 |", two)
        self.assertIn("still open", two)
        self.assertNotIn("fal_usd", two)
        totals = text.split("## Totals")[1]
        self.assertIn("| `fal:seedance` | fal_usd | 2 | 3.00 | 0.00 |", totals)
        self.assertIn("1 spend records have no time", totals)

    def test_the_old_log_is_kept_once_per_round(self):
        (self.work / "notes/ROUNDS.md").write_text("# the log before round 2\n")
        rounds.write_log(self.film(), self.film_dir, self.work, 2)
        old = self.work / "notes/old/ROUNDS.r2pre.md"
        self.assertEqual(old.read_text(), "# the log before round 2\n")
        review.verdict(self.film(), self.work, "A02", 2, "eye1", "use")
        rounds.write_log(self.film(), self.film_dir, self.work)              # the latest round is 2
        self.assertEqual(old.read_text(), "# the log before round 2\n")
        self.assertIn("| A02 | - | eye1: use | use |", (self.work / "notes/ROUNDS.md").read_text())

    def test_a_round_that_was_never_started(self):
        review.verdict(self.film(), self.work, "A03", 4, "eye1", "use")
        text = rounds.build_log(self.film(), self.film_dir, self.work)
        four = text.split("## Round 4")[1]
        self.assertIn("No head: `python -m studio.rounds start", four)
        self.assertIn("Not placed: the round was never started", four)


class Scan(Base):
    def test_every_pattern_and_the_hit_masked(self):
        for name, secret in SECRETS.items():
            with self.subTest(name):
                hits = rounds.scan_text(f"a line\nsome text {secret} more\n", "f.txt")
                self.assertIn(name, [h[2] for h in hits])
                self.assertEqual(hits[0][:2], ("f.txt", 2))
                self.assertNotIn(secret, " ".join(h[3] for h in hits))

    def test_the_project_id_comes_from_the_stores_settings(self):
        with mock.patch.object(rounds, "project_id", return_value="made-up-project-42"):
            hits = rounds.scan_text("the bucket made-up-project-42-cinema", "x")
        self.assertEqual([(h[2], h[3]) for h in hits], [("the project id", "[the project id]")])
        with mock.patch.dict(os.environ, {"CINEMA_STORE": json.dumps({"project": "another-made-up-9"})}):
            self.assertEqual(rounds.project_id(), "another-made-up-9")

    def test_words_that_are_not_keys(self):
        self.assertEqual(rounds.scan_text("task-notification risk-assessment desk-lamps whisk-everything", "x"), [])

    def test_files_and_folders(self):
        folder = self.root / "record"
        (folder / "logs" / "deep").mkdir(parents=True)
        (folder / "README.md").write_text("clean\n")
        (folder / "logs" / "deep" / "run.log").write_text("ok\n" + SECRETS["a Google API key"] + "\n")
        (folder / "logs" / "frame.png").write_bytes(SECRETS["a Google API key"].encode())       # a picture: not read
        (folder / "logs" / "blob.bin").write_bytes(b"\0\0" + SECRETS["a secret key"].encode())  # binary: not read
        code, out = quiet(rounds.main, ["scan", str(folder)])
        self.assertEqual(code, 1)
        self.assertIn(f"{folder / 'logs' / 'deep' / 'run.log'}:2: a Google API key: ", out)
        self.assertNotIn(SECRETS["a Google API key"], out)
        self.assertEqual(out.count(": a "), 1)
        (folder / "logs" / "deep" / "run.log").write_text("ok\n")
        self.assertEqual(quiet(rounds.main, ["scan", str(folder)])[0], 0)
        self.assertEqual(quiet(rounds.main, ["scan", str(folder), "--pattern", "cle[a]n"])[0], 1)

    def test_this_code_does_not_match_itself(self):
        paths = [ROOT / "studio" / "review.py", ROOT / "studio" / "rounds.py", HERE / "test_review.py",
                 HERE / "test_rounds.py"]
        self.assertEqual(rounds.scan_paths(paths), [])


class Session(Base):
    def transcript(self, *lines) -> Path:
        p = self.root / "t.jsonl"
        p.write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
        return p

    def test_the_conversation_record_without_tool_output_or_secrets(self):
        owner = (f"Please mail {SECRETS['an email address']} and use {SECRETS['a Google API key']}; the file is "
                 f"{SECRETS['a path into the home folder']} in made-up-project-42."
                 "<system-reminder>internal</system-reminder>")
        p = self.transcript(
            {"type": "user", "timestamp": "2026-12-18T01:02:03Z", "message": {"content": owner}},
            {"type": "user", "isMeta": True, "message": {"content": "meta"}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "TOOL OUTPUT"}]}},
            {"type": "assistant", "timestamp": "2026-12-18T01:03:00Z", "message": {"content": [
                {"type": "text", "text": "Done; the token " + SECRETS["a Google access token"] + " is gone."},
                {"type": "tool_use", "name": "Bash", "input": {"command": "TOOL CALL"}}]}},
            {"type": "user", "isCompactSummary": True, "message": {"content": "The summary of rounds 1-3."}},
            {"type": "attachment", "attachment": {"type": "queued_command",
                                                  "prompt": "<agent-message>the eye report</agent-message>"}},
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "and one more thing"}},
            {"type": "attachment", "attachment": {"type": "queued_command", "prompt": [
                {"type": "text", "text": "see this picture"},
                {"type": "image", "source": {"type": "base64", "data": "SECRETPIXELS" * 50}}]}},
            {"type": "user", "message": {"content": "the scan's own words: grep for " + "ya" + "29., " + "AI" + "za, "
                                                    "g" + "mail.com"}})
        out = self.root / "review" / "session"
        with mock.patch.object(rounds, "project_id", return_value="made-up-project-42"):
            code, said = quiet(rounds.main, ["session", "--transcript", str(p), "--out", str(out),
                                             "--session", "session_x"])
        self.assertEqual(code, 0, said)
        self.assertIn("5 messages, 1 summaries, 1 reports", said)
        log = (out / "session_log.md").read_text()
        self.assertIn("session session_x", log)
        self.assertIn("### Owner (2026-12-18 01:02 UTC)", log)
        self.assertIn("Please mail [email] and use [key]; the file is [path] in [project].", log)
        self.assertIn("Done; the token [token] is gone.", log)
        # a pasted picture is named, never copied; the scan's own words quoted in a message are not a secret
        self.assertIn("see this picture\n[image pasted: not copied here]", log)
        self.assertNotIn("SECRETPIXELS", log)
        self.assertIn("the scan's own words: grep for", log)
        self.assertIn("### Owner, during a turn", log)
        for gone in ("TOOL OUTPUT", "TOOL CALL", "internal", "meta"):
            self.assertNotIn(gone, log)
        self.assertIn("The summary of rounds 1-3.", (out / "session_summaries.md").read_text())
        self.assertIn("the eye report", (out / "session_subagent_reports.md").read_text())
        self.assertEqual(rounds.scan_paths([out]), [])

    def test_what_the_scrub_misses_the_scan_still_stops(self):
        p = self.transcript({"type": "user", "message": {"content": "a short one: " + "AI" + "za" + "xy12zw"}})
        code, said = quiet(rounds.main, ["session", "--transcript", str(p), "--out", str(self.root / "s")])
        self.assertEqual(code, 1)
        self.assertIn("do not save it", said)


class Save(Base):
    def setUp(self):
        super().setUp()
        self.fake = Fake().start()
        self.addCleanup(self.fake.stop)
        self.st = S.Store(Bucket(self.fake.bucket, token=self.fake.token, base=self.fake.base, backoff=0),
                          log=lambda m: None)
        self.review = self.root / "review"
        (self.review / "logs").mkdir(parents=True)
        (self.review / "README.md").write_text("# The review record of round 1\n")
        (self.review / "logs" / "gate.txt").write_text("A01: pass\n")
        (self.work / "stills").mkdir()
        (self.work / "stills" / "A01.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 64)
        rounds.start(self.film(), self.work, 1, "first save")
        review.verdict(self.film(), self.work, "A01", 1, "eye1", "use")

    def save(self, **kw):
        kw.setdefault("store", self.st)
        return rounds.save_round(self.film(), self.film_dir, self.work, 1, ref="experiments/demo",
                                 review_folder=self.review, review_ref="experiments/demo_review",
                                 what="Round 1: the first save", by="test", log=lambda m: None, **kw)

    def test_both_saves_verified_and_recorded(self):
        code, report = self.save()
        self.assertEqual(code, 0, report)
        self.assertEqual((report["work"]["ref"], report["work"]["verify"], report["work"]["new"]),
                         ("experiments/demo@1", [], True))
        self.assertEqual((report["review"]["ref"], report["review"]["verify"]), ("experiments/demo_review@1", []))
        rec = self.st.record("experiments", "demo", 1)
        for key in ("notes/ROUNDS.md", "notes/review/r1/A01.eye1.json", "notes/rounds/r1.md", "film/film.py",
                    "film/shots.json"):
            self.assertIn(key, rec["records"])
        self.assertIn("media/stills/A01.png", rec["files"])
        self.assertIn("| A01 | - | eye1: use | use |", rec["records"]["notes/ROUNDS.md"])
        self.assertIn("logs/gate.txt", self.st.record("experiments", "demo_review", 1)["files"])
        saved = json.loads((self.work / "notes/rounds/r1.saved.json").read_text())
        self.assertEqual(saved["work"]["version"], 1)
        # the next save takes the record of this one up with it; the review record had nothing new
        code, report = self.save()
        self.assertEqual(code, 0, report)
        self.assertEqual((report["work"]["version"], report["review"]["version"], report["review"]["new"]),
                         (2, 1, False))
        rec = self.st.record("experiments", "demo", 2)
        self.assertIn("notes/rounds/r1.saved.json", rec["records"])
        self.assertIn("- experiments/demo@1: verify --download clean", rec["records"]["notes/ROUNDS.md"])
        self.assertTrue((self.work / "notes/old/rounds/r1.saved.1.json").exists())

    def staged(self):
        manifest = self.root / "scratch" / "pins.json"
        entries = []
        for group, key in (("clip", "media/clips/new.mp4"), ("render", "mix/vo.wav"),
                           ("review", "rushes/new.mp4")):
            path = manifest.parent / group / key
            path.parent.mkdir(parents=True)
            path.write_bytes(group.encode())
            row = dict(group=group, key=key, sha256=S.hash_file(str(path))[0])
            if group == "render":
                old = self.work / key
                old.parent.mkdir(exist_ok=True)
                old.write_bytes(b"previous")
                row["previous"] = S.hash_file(str(old))[0]
            entries.append(row)
        manifest.write_text(json.dumps(entries))
        return manifest, entries

    def test_staged_files_are_verified_and_restore_without_changing_live_files(self):
        manifest, _ = self.staged()
        code, report = self.save(keep_renders=True, staged_media=manifest)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["staged_media"], dict(clip=1, review=1, render=1))
        self.assertEqual((self.work / "mix/vo.wav").read_bytes(), b"previous")
        self.assertFalse((self.work / "clips/new.mp4").exists())
        self.assertFalse((self.review / "rushes/new.mp4").exists())
        dest = self.root / "pulled"
        self.st.pull("experiments", "demo", str(dest), renders=True)
        self.assertEqual((dest / "clips/new.mp4").read_bytes(), b"clip")
        self.assertEqual((dest / "mix/vo.wav").read_bytes(), b"render")
        self.st.pull("experiments", "demo_review", str(dest / "review"))
        self.assertEqual((dest / "review/rushes/new.mp4").read_bytes(), b"review")

    def test_staged_media_rejected_before_either_save(self):
        manifest, entries = self.staged()
        with self.assertRaisesRegex(FilmError, "keep-renders"):
            self.save(staged_media=manifest)
        for bad in [[], entries * 2, [dict(entries[2], sha256="a" * 64)],
                    [dict(entries[0], key="../file.mp4")], [dict(entries[1], previous="b" * 64)]]:
            manifest.write_text(json.dumps(bad))
            with self.assertRaises((FilmError, S.StoreError)):
                self.save(keep_renders=True, staged_media=manifest)
        manifest.write_text(json.dumps(entries))
        link = manifest.parent / "review/rushes/new.mp4"
        link.rename(link.with_suffix(".mov"))
        link.symlink_to(link.with_suffix(".mov"))
        with self.assertRaisesRegex(FilmError, "regular"):
            self.save(keep_renders=True, staged_media=manifest)
        self.assertIsNone(self.st.record("experiments", "demo"))
        self.assertIsNone(self.st.record("experiments", "demo_review"))

    def test_changed_staged_file_fails_snapshot(self):
        manifest, _ = self.staged()
        plan = S.collect(str(self.film_dir), str(self.work), "demo")
        rounds.stage_media(plan, S.collect_folder(str(self.review)), manifest)
        (manifest.parent / "clip/media/clips/new.mp4").write_bytes(b"edited")
        with self.assertRaisesRegex(S.StoreError, "changed after preflight"):
            self.st.snapshot("experiments", "demo", plan, None, None, keep_renders=True)

    def test_archived_files_are_pinned_verified_and_recoverable(self):
        key = "media/early.mp4"
        clip = self.review / key
        clip.parent.mkdir()
        clip.write_bytes(b"old review")
        self.assertEqual(self.save()[0], 0)
        ref = ("experiments", "demo_review")
        previous = self.st.record(*ref)
        original = previous["files"][key]
        manifest = self.root / "pins.json"
        pins = dict(version=1, files={key: original["sha256"]})
        manifest.write_text(json.dumps(pins))
        clip.unlink()
        (self.review / "logs" / "gate.txt").write_text("Another review\n")
        code, report = self.save(retain_review=manifest)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["retained_review"], dict(version=1, files=1))
        self.assertEqual(self.st.record(*ref)["files"][key], original)
        self.assertEqual(report["review"]["verify"], [])
        restored = self.root / "restored"
        self.st.pull(*ref, str(restored))
        self.assertEqual((restored / key).read_bytes(), b"old review")
        local = S.collect_folder(self.review)
        self.assertTrue(self.st.verify(*ref, plan=local))  # regular disk comparison still reports the absent file
        local.retain(*ref, previous, pins)
        with self.assertRaises(S.StoreError):
            self.st.save(*ref, local, by="a", what="stale plan")
        obj = self.fake.objects[original["object"]]
        obj["data"] = b"bad review"  # same length and metadata, bad payload
        issues = self.st.verify(*ref, plan=local, download=True)
        self.assertTrue(any("SHA-256" in item and key in item for item in issues), issues)
        obj["generation"] += 1
        self.assertTrue(any("retained object" in item for item in self.st.verify(*ref, plan=local)))
        local.retain(*ref, self.st.record(*ref), dict(pins, version=2))
        with self.assertRaises(S.StoreError):
            self.st.save(*ref, local, by="a", what="object changed")

    def test_bad_or_incomplete_pins_abort_before_either_save(self):
        self.assertEqual(self.save()[0], 0)
        ref = ("experiments", "demo_review")
        previous = self.st.record(*ref)
        key = "logs/gate.txt"
        sha = previous["files"][key]["sha256"]
        pins = dict(version=1, files={key: sha})
        manifest = self.root / "pins.json"
        manifest.write_text(json.dumps(pins))
        with self.assertRaises(S.StoreError):
            self.save(retain_review=manifest)  # local file takes precedence, never secretly ignored
        (self.review / key).unlink()
        for bad in (dict(pins, version=9), dict(pins, version=True), dict(pins, files={}),
                    dict(pins, files={key: sha[:8]}), dict(pins, files={key: "0" * 64}),
                    dict(pins, files={"../gate.txt": sha}), dict(pins, files={"README.md": sha})):
            manifest.write_text(json.dumps(bad))
            with self.assertRaises(S.StoreError):
                self.save(retain_review=manifest)
        self.assertEqual(self.st.latest_number(*ref), 1)
        self.assertEqual(self.st.latest_number("experiments", "demo"), 1)
        plan = S.Plan("folder")
        another = dict(previous, files={**previous["files"], "other/gate.txt": previous["files"][key]})
        with self.assertRaises(S.StoreError):
            plan.retain(*ref, another, pins)

    def test_a_scan_hit_saves_nothing(self):
        (self.review / "logs" / "leak.txt").write_text("env: " + SECRETS["a Google access token"] + "\n")
        lines = []
        code, report = rounds.save_round(self.film(), self.film_dir, self.work, 1, ref="experiments/demo",
                                         review_folder=self.review, review_ref="experiments/demo_review",
                                         what="x", store=self.st, log=lines.append)
        self.assertEqual((code, report["scan"]), (1, 1))
        self.assertEqual(self.fake.objects, {})
        self.assertFalse((self.work / "notes/rounds/r1.saved.json").exists())
        self.assertTrue(any("experiments/demo_review:logs/leak.txt:1: a Google access token" in x for x in lines))
        self.assertFalse(any(SECRETS["a Google access token"] in x for x in lines))

    def test_a_dry_run_writes_nothing_to_the_bucket(self):
        code, report = self.save(dry_run=True)
        self.assertEqual(code, 0)
        self.assertEqual(self.fake.objects, {})
        self.assertNotIn("verify", report["work"])
        self.assertFalse((self.work / "notes/rounds/r1.saved.json").exists())

    def test_cloud_save_checks_brief_before_modifying_the_workspace(self):
        with mock.patch.dict(os.environ, {"CINEMA_GCS_AUTH": "codex-oidc"}), \
                mock.patch("studio.edit_session.check_save", side_effect=ValueError("wrong edit")) as guard, \
                mock.patch.object(rounds, "write_log") as log, self.assertRaisesRegex(ValueError, "wrong edit"):
            self.save(store=None, keep_renders=True)
        guard.assert_called_once_with(self.film_dir, self.work, self.review, "experiments/demo",
                                      "experiments/demo_review", True)
        log.assert_not_called()

    def test_keep_renders_protects_top_level_review_exports(self):
        movie = self.review / "screening.mp4"
        for n in (1, 2):
            movie.write_bytes(bytes([n]))
            code, report = self.save(keep_renders=True)
            self.assertEqual(code, 0, report)
        a, b = [self.st.record("experiments", "demo_review", n)["renders"]["screening.mp4"] for n in (1, 2)]
        self.assertNotEqual(a["object"], b["object"])
        self.assertEqual(self.st.b.read(a["object"]), bytes([1]))

    def test_named_deliveries_remain_in_the_verified_work_version(self):
        folder = self.work / "out"
        folder.mkdir()
        (folder / "unused.mp4").write_bytes(b"scratch")
        (folder / "titles.vtt").write_bytes(b"WEBVTT\n\n")
        for n in (1, 2):
            (folder / "alternate.mp4").write_bytes(bytes([n]))
            with mock.patch.object(rounds, "fake_store", return_value=(None, self.st)):
                code, out = quiet(rounds.main, [
                    "save", str(self.film_dir), "--round", "1", "--ref", "experiments/demo",
                    "--review-folder", str(self.review), "--review-ref", "experiments/demo_review",
                    "--what", "Two deliveries", "--rehearse", "--keep-renders",
                    "--render", "out/alternate.mp4", "--render", "out/titles.vtt",
                ])
            self.assertEqual(code, 0, out)
            self.assertIn(f"verify --download experiments/demo@{n}", out)
            rec = self.st.record("experiments", "demo", n)
            self.assertEqual(set(rec["renders"]), {"out/alternate.mp4", "out/titles.vtt"})
        for n in (1, 2):
            old = self.st.record("experiments", "demo", n)["renders"]
            self.assertEqual(self.st.b.read(old["out/alternate.mp4"]["object"]), bytes([n]))
            self.assertEqual(self.st.b.read(old["out/titles.vtt"]["object"]), b"WEBVTT\n\n")

    def test_bad_delivery_name_saves_nothing(self):
        for name in ("out/absent.mp4", "../other/mix.wav"):
            with self.subTest(name=name), self.assertRaises(S.StoreError):
                self.save(extra_renders=[name], keep_renders=True)
            self.assertEqual(self.fake.objects, {})

    def test_a_verify_problem_is_said_and_recorded(self):
        with mock.patch.object(self.st, "verify", return_value=["logs/gate.txt: its object is missing"]):
            code, report = self.save()
        self.assertEqual(code, 1)
        saved = json.loads((self.work / "notes/rounds/r1.saved.json").read_text())
        self.assertEqual(saved["review"]["verify"], ["logs/gate.txt: its object is missing"])

    def test_the_conversation_record_goes_into_the_review_folder(self):
        t = self.root / "t.jsonl"
        t.write_text(json.dumps({"type": "user", "message": {"content": "Make it so."}}) + "\n")
        code, _ = self.save(transcript=t, session="session_x")
        self.assertEqual(code, 0)
        rec = self.st.record("experiments", "demo_review", 1)
        self.assertIn("session/session_log.md", rec["files"])

    def test_refs_name_no_version(self):
        with self.assertRaises(FilmError):
            rounds.save_round(self.film(), self.film_dir, self.work, 1, ref="experiments/demo@3",
                              review_folder=self.review, review_ref="experiments/demo_review", what="x", store=self.st)

    def test_the_rehearsal_from_the_command_line(self):
        code, out = quiet(rounds.main, ["save", str(self.film_dir), "--round", "1", "--ref", "experiments/demo",
                                        "--review-folder", str(self.review), "--review-ref",
                                        "experiments/demo_review", "--what", "Round 1", "--rehearse"])
        self.assertEqual(code, 0, out)
        self.assertIn("rehearsal: the stand-in bucket", out)
        rec = json.loads((self.work / "notes/rounds/r1.rehearsal.json").read_text())
        self.assertEqual((rec["rehearsal"], rec["work"]["ref"], rec["work"]["verify"], rec["review"]["verify"]),
                         (True, "experiments/demo@1", [], []))
        self.assertFalse((self.work / "notes/rounds/r1.saved.json").exists())
        self.assertTrue((self.film_dir / "shots.json").exists())            # the exports made again first


class Check(Base):
    def setUp(self):
        super().setUp()
        self.repo = self.root / "repo"
        (self.repo / "tests").mkdir(parents=True)
        p = mock.patch.object(rounds, "ROOT", self.repo)
        p.start()
        self.addCleanup(p.stop)
        rounds.start(self.film(), self.work, 1)
        rounds.write_log(self.film(), self.film_dir, self.work)

    def check(self):
        return quiet(rounds.main, ["check", str(self.film_dir)])

    def test_a_clean_round(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("ok    notes/ROUNDS.md is current", out)
        self.assertIn("not in this checkout; skipped", out)

    def test_each_check_can_fail(self):
        (self.work / "notes" / "scratch.md").write_text(SECRETS["a secret key"] + "\n")
        review.verdict(self.film(), self.work, "A01", 1, "eye1", "use")
        (self.repo / "tests" / "test_docs.py").write_text(
            "import unittest\n\nclass Docs(unittest.TestCase):\n    def test_x(self):\n        self.fail('stale')\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL  the secrets scan of the work folder's notes and the film's folder: 1 hits", out)
        self.assertIn("FAIL  notes/ROUNDS.md is current", out)
        self.assertIn("FAIL  the docs check (tests/test_docs.py)", out)
        (self.film_dir / "fixes.json").write_text(json.dumps(
            dict(fixes.empty(), shots={"A01": {"replace": {"still": [["no such words", "x"]]}}})))
        code, out = self.check()
        self.assertIn("FAIL  the film loads with its fixes", out)

    def test_a_film_with_no_round_yet_needs_no_log(self):
        shutil.rmtree(self.work / "notes")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("ok    notes/ROUNDS.md is current: no round on record yet", out)

    def test_the_docs_check_passes(self):
        (self.repo / "tests" / "test_docs.py").write_text(
            "import unittest\n\nclass Docs(unittest.TestCase):\n    def test_x(self):\n        pass\n")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("ok    the docs check (tests/test_docs.py)", out)


if __name__ == "__main__":
    unittest.main()
