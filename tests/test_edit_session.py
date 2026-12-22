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

    def test_version_record_must_be_explicit_and_unambiguous(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "brief.md"
            cfg = fixture()
            def parse():
                path.write_text("```json\n" + json.dumps(cfg) + "\n```\n")
                return cut.settings(path)
            cfg["source_lock"] = "version-record"
            with self.assertRaisesRegex(ValueError, "checksum"):
                parse()
            del cfg["master_prefix"], cfg["seconds"]
            self.assertEqual(parse(), cfg)
            del cfg["source_lock"]
            with self.assertRaisesRegex(ValueError, "checksum"):
                parse()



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
        if name not in self.records:
            raise store.NotFound()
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

    def use_record(self):
        self.cfg["source_lock"] = "version-record"
        del self.cfg["master_prefix"], self.cfg["seconds"]
        self.item.update(area="films", film="demo")
        for key, entry in self.item["renders"].items():
            entry.update(generation="184", object="renders/films/demo/" + entry["object"])
            self.bucket.files[entry["object"]] = self.bucket.files[entry["object"].split("/")[-1]]

    def test_missing_version_never_downloads_an_adjacent_cut(self):
        self.use_record()
        self.cfg["source_version"] = 8
        self.bucket.put(self.cfg["source"], 9, dict(self.item, version=9))
        with patch.object(self.st, "pull") as download, self.assertRaisesRegex(ValueError, "@8 unavailable"):
            cut.restore(self.st, self.home, self.cfg)
        download.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def test_version_requires_correct_origin_and_complete_media(self):
        self.use_record()
        for field, value in (("version", 9), ("film", "other"), ("area", "experiments")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                cut.inspect_record(dict(self.item, **{field: value}), 7, True, self.cfg)
        for field, value in (("bytes", 0), ("generation", ""), ("sha256", "f"*8),
                             ("object", "renders/films/demo-copy/music")):
            broken = copy.deepcopy(self.item)
            broken["renders"]["mix/music.wav"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "source render"):
                cut.inspect_record(broken, 7, True, self.cfg)

    def test_verified_origin_survives_a_new_workspace_and_rejects_mixing(self):
        self.use_record()
        m = cut.restore(self.st, self.home, self.cfg)
        live = self.home / "live"
        origin = cut.live_origin(live, self.cfg)
        self.assertEqual(origin["master_sha256"], hashlib.sha256(b"sample").hexdigest())
        self.assertEqual(m["master_sha256"], origin["master_sha256"])
        for field, other in (("branch", "edit/another"), ("source_version", 8), ("reviews", "films/other")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "another edit"):
                cut.live_origin(live, dict(self.cfg, **{field: other}))
        records = dict(self.item["records"], **{"notes/edit-origin.json": json.dumps(origin)})
        self.bucket.put(self.cfg["cuts"], 2, dict(self.item, version=2, film="new", records=records))
        for n, digest in ((3, origin["master_sha256"]), (4, "0"*64)):
            self.bucket.put(self.cfg["reviews"], n, {"version": n, "layout": "folder", "records": {
                "edit-origin.json": json.dumps(dict(origin, master_sha256=digest))}})
        with self.assertRaisesRegex(ValueError, "origins differ"):
            cut.restore(self.st, self.home / "recovery", self.cfg, (2, 4))
        cut.restore(self.st, self.home / "recovery", self.cfg, (2, 3))
        self.assertEqual(cut.live_origin(self.home / "recovery/live", self.cfg), origin)

    def test_cloud_save_requires_both_scoped_destinations_and_active_paths(self):
        self.use_record()
        cut.restore(self.st, self.home, self.cfg)
        live = self.home.resolve() / "live"
        args = [live / "film", live / "demo", live / "review", self.cfg["cuts"], self.cfg["reviews"], True]
        with patch.object(cut, "HOME", live.parent), patch.object(cut, "preflight"), \
                patch.object(cut, "settings", return_value=self.cfg):
            cut.check_save(*args)
            for i, bad in ((1, live), (3, self.cfg["source"]), (4, self.cfg["cuts"]), (5, False)):
                with self.subTest(index=i), self.assertRaises(ValueError):
                    cut.check_save(*args[:i], bad, *args[i+1:])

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

    def install_pair(self):
        self.use_record()
        cut.restore(self.st, self.home, self.cfg)
        origin = cut.read_json(self.home / "live/review/edit-origin.json")
        records = dict(self.item["records"], **{"notes/edit-origin.json": json.dumps(origin)})
        self.bucket.put(self.cfg["cuts"], 2, dict(self.item, version=2, film="new", records=records))
        files = {f"rushes/{k}/original.mp4": self.bucket.asset(k + " copy", data)
                 for k, data in (("same", b"A"), ("diff", b"X"))}
        files["proofs/original.mp4"] = self.bucket.asset("out of scope", b"A")
        self.bucket.put(self.cfg["reviews"], 3, {"version": 3, "layout": "folder", "records": {
            "edit-origin.json": json.dumps(origin)}, "files": files})

    def test_explicit_link_uses_only_immutable_originals_and_matches_full_checksum(self):
        self.install_pair()
        for use in (True, False):
            home = self.home / ("short" if use else "all")
            cut.restore(self.st, home, self.cfg, (2, 3), link_media=use)
            one = home / "live/demo/clips/A.mp4"
            peer = home / "live/review"
            self.assertEqual(one.samefile(peer / "rushes/same/original.mp4"), use)
            self.assertFalse(one.samefile(peer / "proofs/original.mp4"))
            self.assertEqual((peer / "rushes/diff/original.mp4").read_bytes(), b"X")
            self.assertEqual((peer / "rushes/same/original.mp4").read_bytes(), b"A")

    def test_link_fallback_and_retry_after_interruption(self):
        self.install_pair()
        home = self.home / "again"
        self.bucket.files["same copy"] = b"!"
        with patch.object(cut.os, "link", side_effect=OSError), self.assertRaises(store.StoreError):
            cut.restore(self.st, home, self.cfg, (2, 3), link_media=True)
        self.assertFalse((home / "live").exists())
        cut.restore(self.st, home, self.cfg, (2, 3), link_media=True)
        self.assertTrue((home / "live/demo/clips/A.mp4").samefile(home / "live/review/rushes/same/original.mp4"))

    def test_links_reject_changed_media_and_symlinks(self):
        self.install_pair()
        wd = self.home / "live/demo"
        peer = self.home / "live/review"
        record = self.st.record("films", "notes", 3)
        src = wd / "clips/A.mp4"
        src.write_bytes(b"U")
        with self.assertRaisesRegex(ValueError, "changed"):
            cut.link_originals(wd, peer, self.item, record)
        src.write_bytes(b"A")
        (peer / "rushes").symlink_to(wd)
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            cut.link_originals(wd, peer, self.item, record)
        self.assertFalse((wd / "same").exists())

    def test_links_need_a_pinned_resume(self):
        with self.assertRaisesRegex(ValueError, "pinned resume"):
            cut.restore(self.st, self.home, self.cfg, link_media=True)
        self.assertFalse((self.home / "live").exists())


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
