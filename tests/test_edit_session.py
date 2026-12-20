"""Exercise studio.store's real pull and journal logic without sockets, a bucket or paid services."""
import contextlib
import copy
import io
import subprocess
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studio import edit_session as cut, store


def fixture():
    return dict(branch="edit/test", base="a"*40, slug="demo",
                source="films/demo", source_version=7, cuts="films/new", reviews="films/notes",
                master_prefix="a"*8, seconds=45, fps=24, required_shots=["A", "B"],
                spoken=["intro", "middle", "close"], english={"close": "Fin."},
                top=["middle"], cards=[["Hello", ["Hi", "Short"]]])


class Settings(unittest.TestCase):
    def test_private_config(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "brief.md"
            cfg = fixture()
            path.write_text("A note.\n```json\n" + json.dumps(cfg) + "\n```\n")
            self.assertEqual(cut.settings(path), cfg)
            cfg["cuts"] = cfg["source"]
            path.write_text("```json\n" + json.dumps(cfg) + "\n```\n")
            with self.assertRaisesRegex(ValueError, "distinct"):
                cut.settings(path)



class BranchChecks(unittest.TestCase):
    def test_wrong_branch_never_contacts_storage(self):
        wrong = subprocess.CompletedProcess([], 0, "main", "")
        with patch.object(cut.subprocess, "run", return_value=wrong), patch.object(
                store, "open_store") as client, patch.object(cut, "settings", return_value=fixture()):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cut.main(["restore"]), 1)
            client.assert_not_called()

    def test_missing_history_or_ignore_rule_blocks_restore(self):
        ok = subprocess.CompletedProcess([], 0, fixture()["branch"], "")
        fail = subprocess.CompletedProcess([], 1, "", "")
        for results in ([ok, fail], [ok, ok, fail]):
            with patch.object(cut.subprocess, "run", side_effect=results), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(ValueError):
                    cut.preflight(fixture())


class MemoryBucket:
    def __init__(self):
        self.records, self.files = {}, {}

    def asset(self, name, data):
        self.files[name] = data
        return {"object": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def put(self, ref, version, record):
        self.records[store.version_object(*ref.split("/"), version)] = record

    def read_json(self, name):
        return self.records[name]

    def download(self, name, path, generation=None, size=None):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(self.files[name])


class Restore(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.bucket = b = MemoryBucket()
        self.st = store.Store(b, log=lambda _: None)
        self.cfg = fixture()
        shots = self.cfg["required_shots"]
        tl = {"fps": 24, "duration": 45, "shots": [{"id": s} for s in shots]}
        data = {"production_approved": True, "budget_usd": 89, "budgets": {"fal_usd": 89},
                "cue_gain": {"M1": 1}}
        rec = {"film/film.py": 'SLUG = "demo"', "film/edits.json": "{}",
               "timeline.json": json.dumps(tl), "production.json": json.dumps(data)}
        renders = {"out/demo.mp4": b.asset("master", b"sample")}
        renders.update({f"mix/{key}.wav": b.asset(key, key.encode()) for key in ("vo", "music", "amb", "sfx")})
        self.item = {"layout": "work", "version": 7, "records": rec, "renders": renders,
                     "files": {f"media/clips/{s}.mp4": b.asset(s, s.encode()) for s in shots}}
        b.put(self.cfg["source"], 7, self.item)
        self.cfg["master_prefix"] = renders["out/demo.mp4"]["sha256"][:8]

    def test_pinned_staging_and_no_inherited_spend(self):
        m = cut.restore(self.st, self.home, self.cfg)
        self.assertEqual(m["ref"], self.cfg["source"] + "@7")
        live = self.home / "live"
        self.assertEqual((live / "reference/source.mp4").read_bytes(), b"sample")
        self.assertFalse((live / "demo" / "out/demo.mp4").exists())
        self.assertTrue((live / "film/edits.json").is_file())
        p = cut.read_json(live / "demo/production.json")
        self.assertFalse(p["production_approved"])
        self.assertEqual((p["budgets"], p["budget_usd"], p["cue_gain"]), ({}, 0, {"M1": 1}))

    def test_never_replaces_a_live_edit(self):
        live = self.home / "live"
        live.mkdir()
        (live / "edits").write_text("new")
        with self.assertRaisesRegex(ValueError, "live edit"):
            cut.restore(self.st, self.home, self.cfg)
        self.assertEqual((live / "edits").read_text(), "new")

    def test_wrong_master_rejected_before_download(self):
        self.item["renders"]["out/demo.mp4"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "master"):
            cut.restore(self.st, self.home, self.cfg)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_corrupt_transfer_can_be_retried(self):
        self.bucket.files["A"] = b"X"
        with self.assertRaises(store.StoreError):
            cut.restore(self.st, self.home, self.cfg)
        self.assertFalse((self.home / "live").exists())
        self.bucket.files["A"] = b"A"
        cut.restore(self.st, self.home, self.cfg)
        self.assertTrue((self.home / "live/demo/clips/A.mp4").exists())

    def test_missing_audio_bus(self):
        del self.item["renders"]["mix/vo.wav"]
        with self.assertRaisesRegex(ValueError, "stems"):
            cut.restore(self.st, self.home, self.cfg)

    def test_resume_different_film_and_review_version_numbers(self):
        self.bucket.put(self.cfg["cuts"], 4, dict(self.item, version=4))
        self.bucket.put(self.cfg["reviews"], 3, {"version": 3, "layout": "folder", "records": {"log.md": "ok"}})
        m = cut.restore(self.st, self.home, self.cfg, (4, 3))
        self.assertEqual((m["ref"], m["review"]), (self.cfg["cuts"] + "@4", self.cfg["reviews"] + "@3"))
        self.assertEqual((self.home / "live/review/log.md").read_text(), "ok")


class Captions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cfg = fixture()
        titles = [{"kind": "title"}, {"kind": "card", "args": ["Hello there", "Long"]},
                  {"kind": "card", "args": ["Other", "Unneeded"]}, {"kind": "gloss"}, {"kind": "act"}]
        self.tl = {"titles": titles, "vo": [], "duration": 20}
        for i, word in enumerate(self.cfg["spoken"]):
            t = 1 + i * 5
            self.tl["vo"].append({"id": word, "t": t, "dur": 2})
            titles.append({"kind": "sub", "t0": t - 0.1, "t1": t + 3, "args": ["月", "Moon"]})

    def test_all_voices_and_original_study_overlay(self):
        before = copy.deepcopy(self.tl)
        out = self.root / "text"
        cut.tracks(self.tl, out, self.cfg)
        self.assertEqual(self.tl, before)
        self.assertEqual(cut.read_json(out / "study-titles.json"), before["titles"])
        film = cut.read_json(out / "cinema-titles.json")
        self.assertFalse({"sub", "act", "poem", "end", "gloss"} & {e["kind"] for e in film})
        self.assertIn("title", {e["kind"] for e in film})
        self.assertEqual(film[1]["args"], ["Hi", "Short"])
        self.assertEqual(len(film), 2)
        for lang in ("zh", "en", "zh-en"):
            self.assertEqual((out / f"demo.{lang}.srt").read_text().count("-->"), 3)
            self.assertEqual((out / f"demo.{lang}.ass").read_text().count("Dialogue: "), 3)
        self.assertIn(r"{\an8}月", (out / "demo.zh.ass").read_text())
        en = (out / "demo.en.srt").read_text()
        self.assertIn("Fin.", en)
        with self.assertRaises(FileExistsError):
            cut.tracks(self.tl, out, self.cfg)

    def test_lost_or_reordered_verse(self):
        self.tl["vo"][1]["id"] = "close"
        with self.assertRaisesRegex(ValueError, "reordered"):
            cut.caption_plan(self.tl, self.cfg)

    def test_caption_cutting_off_speech(self):
        self.tl["vo"][0]["dur"] += 10
        with self.assertRaisesRegex(ValueError, "clips speech"):
            cut.caption_plan(self.tl, self.cfg)

    def test_time_rollover(self):
        self.assertEqual(cut.stamp(59.9999), "00:01:00,000")
        self.assertEqual(cut.stamp(3599.9999, True), "1:00:00.00")
