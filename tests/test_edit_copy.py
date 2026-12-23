"""Use a private in-memory pair. The network and model services are never contacted."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from studio import edit_copy as copyout, edit_session as edit, store


class IsolatedCopy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.cfg = dict(branch="edit", slug="demo", source="films/src", source_version=1,
                        source_lock="version-record", cuts="films/cut", reviews="films/book", fps=24)
        origin = json.dumps(dict(edit=edit.edit_key(self.cfg), master_sha256="1" * 64))
        common = dict(area="films", what="R3 Pickups", commit="a" * 40)
        self.film = dict(**common, film="cut", layout="work", version=2, records={
            "film/film.py": "raise SystemExit(2)", "notes/edit-origin.json": origin, "production.json": "{}",
            "timeline.json": '{"fps":24}', "notes/rebuild.json": json.dumps({
                "cuts": {"records": ["film/film.py", "notes/edit-origin.json"], "files": ["media/clips/x.mp4"]},
                "reviews": {"records": ["edit-origin.json"], "files": ["takes/sound.wav"]}})},
            renders={}, files={})
        self.peer = dict(**common, film="book", layout="folder", version=6,
                         records={"edit-origin.json": origin}, files={})
        self.b = Mock()
        self.objects = {}
        self.st = store.Store(self.b, log=lambda _: None)
        for record, section, key in ((self.film, "renders", "out/demo.mp4"),
                                     (self.film, "renders", "mix/music.wav"),
                                     (self.film, "files", "media/clips/x.mp4"),
                                     (self.peer, "files", "takes/sound.wav")):
            data = key.encode()
            sha = hashlib.sha256(data).hexdigest()
            name = store.content_object(("renders/" if section == "renders" else "") +
                                        "films/" + record["film"], key, sha)
            record[section][key] = dict(object=name, bytes=len(data), generation="37", sha256=sha)
            self.objects[name] = data
        self.b.read_json.side_effect = {"films/cut/versions/000002.json": self.film,
                                       "films/book/versions/000006.json": self.peer}.__getitem__

        def get(name, path, generation, size):
            self.assertEqual(generation, "37")
            self.assertEqual(size, len(self.objects[name]))
            Path(path).write_bytes(self.objects[name])
        self.b.download.side_effect = get

    def fetch(self, **kw):
        return copyout.retrieve(self.st, self.home, self.cfg, (2, 6), **kw)

    def test_delivery_leaves_active_edit_alone_and_can_retry(self):
        marker = self.home / "live/demo/out/demo.mp4"
        marker.parent.mkdir(parents=True)
        marker.write_bytes(b"other")
        dest = self.fetch(plan_only=True)
        self.assertFalse(dest.exists())
        self.b.download.assert_not_called()
        self.assertEqual(self.fetch(), dest)
        self.assertEqual((dest / "demo/out/demo.mp4").read_bytes(), b"out/demo.mp4")
        self.assertEqual((dest / "demo/mix/music.wav").read_bytes(), b"mix/music.wav")
        self.assertFalse((dest / "film").exists())
        self.fetch()
        self.assertEqual(self.b.download.call_count, 2)
        self.assertEqual(marker.read_bytes(), b"other")
        (dest / "demo/out/demo.mp4").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "Existing file"):
            self.fetch()

    def test_input_names_and_no_inherited_approval(self):
        dest = self.fetch(inputs=True)
        self.assertEqual((dest / "demo/clips/x.mp4").read_bytes(), b"media/clips/x.mp4")
        self.assertEqual((dest / "review/takes/sound.wav").read_bytes(), b"takes/sound.wav")
        self.assertEqual((dest / "film/film.py").read_text(), "raise SystemExit(2)")
        self.assertFalse((dest / "demo/production.json").exists())
        self.assertFalse((dest / "demo/out").exists())
        self.assertFalse((self.home / "live").exists())

    def test_reject_unpaired_records_and_positive_versions_only(self):
        for field, value in (("commit", None), ("what", "R2 Pickups"), ("film", "another"),
                             ("records", {"edit-origin.json": "{}"}), ("version", 7)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.peer[field], old = value, self.peer[field]
                try:
                    self.fetch()
                finally:
                    self.peer[field] = old
        with self.assertRaises(ValueError):
            copyout.pair(self.st, self.cfg, (0, 6))
        self.b.download.assert_not_called()

    def test_reject_unsafe_or_unpinned_content(self):
        for key in ("out/../escape", "out//test", "out/.git/txt"):
            with self.subTest(key=key), self.assertRaises((store.StoreError, ValueError)):
                rec = copy.deepcopy(self.film)
                rec["renders"][key] = rec["renders"]["out/demo.mp4"]
                copyout.selection(self.cfg, rec, self.peer, False)
        for bad in ({"generation": ""}, {"object": "renders/films/src/out/demo.mp4"}, {"bytes": -3}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rec = copy.deepcopy(self.film)
                rec["renders"]["out/demo.mp4"].update(bad)
                copyout.selection(self.cfg, rec, self.peer, False)
        with self.assertRaisesRegex(ValueError, "settings"):
            self.film["records"]["notes/rebuild.json"] = json.dumps({
                "cuts": {"records": ["production.json"]}, "reviews": {}})
            self.fetch(inputs=True)
        self.b.download.assert_not_called()

    def test_do_not_follow_local_links(self):
        dest = self.fetch(plan_only=True)
        dest.mkdir()
        (dest / "demo").symlink_to(self.home)
        with self.assertRaisesRegex(ValueError, "Unsafe destination"):
            self.fetch()
        self.b.download.assert_not_called()

    def test_bad_bytes_never_presented_as_a_master(self):
        dest = self.fetch(plan_only=True)
        self.objects[self.film["renders"]["out/demo.mp4"]["object"]] = b"X" * len(b"out/demo.mp4")
        with self.assertRaisesRegex(ValueError, "Downloaded content"):
            self.fetch()
        self.assertFalse((dest / "demo/out/demo.mp4").exists())
