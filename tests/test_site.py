"""The studio site (studio/webapp, middleware.ts), offline: the API over tests/gcs_fake.py with the demo film saved in it.

    python -m unittest tests.test_site

Covers sign-in and the read token (and that middleware.ts accepts exactly the cookies the Python code signs), the film
view scene by scene, the checkpoints (draft, Save Version, discard, continue from, rebase, restore, promote, lock) and
their refusals, the media proxy, and the write checks (JSON only, same origin).
"""
from __future__ import annotations

import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from studio import gcs as G  # noqa: E402
from studio.webapp import films as F  # noqa: E402
from studio.webapp import auth as AUTH  # noqa: E402
from studio.webapp.auth import COOKIE, Auth, Settings  # noqa: E402
from studio.webapp.demo import fake_store  # noqa: E402
from studio.webapp.desk import BadSave, Desk, changes  # noqa: E402
from studio.webapp.hosted import HostedApp, make_server, media_name  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SHARED: dict = {}


def shared_store():
    """One seeded bucket for the read-only tests (seeding runs ffmpeg)."""
    if "st" not in _SHARED:
        _SHARED["st"], _SHARED["fake"] = fake_store()
    return _SHARED["st"]


def tearDownModule():
    if "fake" in _SHARED:
        _SHARED["fake"].stop()


class Site:
    """A local server over a store, and a client that talks to it like the site's pages."""

    def __init__(self, st, env=None, local_edit=False):
        self.app = HostedApp(Settings(env=env or {}, local_edit=local_edit), store=st)
        self.srv = make_server(self.app, port=0)
        self.port = self.srv.server_address[1]
        self.t = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.t.start()
        self.cookie = None

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()

    def req(self, method, path, body=None, headers=None, origin=True, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = dict(headers or {})
        if body is not None:
            h.setdefault("Content-Type", "application/json")
        if origin and method == "POST":
            h.setdefault("Origin", f"http://127.0.0.1:{self.port}")
        if self.cookie:
            h.setdefault("Cookie", self.cookie)
        data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        b = r.read()
        c.close()
        if raw:
            return r.status, dict(r.getheaders()), b
        try:
            return r.status, json.loads(b.decode() or "null")
        except ValueError:
            return r.status, b.decode("utf-8", "replace")

    def get(self, path, **kw):
        return self.req("GET", path, **kw)

    def post(self, path, body=None, **kw):
        return self.req("POST", path, body if body is not None else {}, **kw)


class FilmViewTest(unittest.TestCase):
    def test_the_demo_film_scene_by_scene(self):
        st = shared_store()
        v = F.build(st.record("films", "demo"), 2)
        self.assertEqual(v["title"], {"zh": "试片", "en": "Test Reel"})
        self.assertEqual([a["id"] for a in v["acts"]], ["act1", "act2"])
        self.assertEqual(v["acts"][0]["zh"], "一 · 海客")
        self.assertEqual([s["id"] for s in v["shots"]], ["A01", "A02", "B01", "B02"])
        a02 = v["shots"][1]
        self.assertEqual((a02["start"], a02["dur"]), (3.0, 2.5))
        self.assertEqual(a02["line"]["zh"], "烟涛微茫信难求；")
        self.assertIn("retake", a02["stills"][0]["prompt"])
        self.assertTrue(a02["stills"][0]["url"].startswith("/api/media/films/demo/"))
        self.assertEqual(len(a02["voice"]), 1)
        if shutil.which("ffmpeg"):
            self.assertTrue(a02["clip"]["url"].startswith("/api/media/films/demo/"))
            self.assertEqual(a02["clip"]["prompt"], "The camera pans slowly to the right.")
            self.assertEqual([r["name"] for r in v["renders"]], ["demo.mp4"])
        self.assertIn("notes/CHANGES.md", [n["key"] for n in v["notes"]])

    def test_each_shot_carries_its_prompts_as_written(self):
        # step 01 shows them for every shot, whether or not the version made its key frame or clip
        v = F.build(shared_store().record("films", "demo"), 2)
        a01 = v["shots"][0]
        self.assertEqual(a01["prompts"], {"still": "A painted scene for Seafarers speak of Yingzhou,",
                                          "video": "The camera pans slowly to the right."})
        rec = shared_store().record("films", "demo")
        rec["files"] = {k: e for k, e in rec["files"].items() if "stills/" not in k and "clips/" not in k}
        bare = F.build(rec, 2)["shots"][0]
        self.assertEqual((bare["stills"], bare["clip"], bare["prompts"]["still"]),
                         ([], None, "A painted scene for Seafarers speak of Yingzhou,"))

    def test_edits_are_cleaned(self):
        e = F.clean_edits({"shots": {"A01": {"note": "x" * 30000, "verdict": "maybe", "marks": [
            {"frame": 3, "where": "clip", "note": "a"}, {"frame": -1}, {"frame": "2"}, {"frame": 1, "where": "?"}]},
            "../x": {"note": "no"}}, "film": {"note": "  "}, "other": 1})
        self.assertEqual(list(e["shots"]), ["A01"])
        s = e["shots"]["A01"]
        self.assertEqual(len(s["note"]), 20000)
        self.assertNotIn("verdict", s)
        self.assertEqual(s["marks"], [{"frame": 3, "where": "clip", "note": "a"},
                                      {"frame": 1, "where": "film", "note": ""}])  # by where, then frame
        self.assertEqual(e["film"], {})

    def test_what_changed(self):
        old = {"shots": {"A01": {"note": "a"}}}
        new = {"shots": {"A01": {"note": "b", "verdict": "retake"}, "B02": {"marks": [{"frame": 1}]}},
               "film": {"note": "slow"}}
        self.assertEqual(changes(old, new), "note on A01 · verdict on A01 (retake) · frame marks on B02 · "
                                            "a note on the film")
        self.assertEqual(changes(new, new), "")

    def test_prompts_from_the_model_journal(self):
        rec = {"area": "experiments", "film": "x", "version": 1, "records": {
            "timeline.json": json.dumps({"fps": 24, "shots": [{"id": "A01", "start": 0, "dur": 2}]}),
            "journal/accepted.json": json.dumps({"image:A01": {"attempt_id": "f1", "requested_route": "fal:m"}}),
            "journal/attempts.json": json.dumps({"f1": {"created_at": 0, "request": {
                "id": "image:A01", "route": "fal:m", "prompt": "a lake at night", "references": ["image:REF"]}}}),
            "stills/accepted.json": json.dumps({"A01": {"retouch": "no statues"}})},
            "files": {"media/stills/A01.png": {"object": "experiments/x/media/stills/A01.png", "bytes": 1}}}
        still = F.build(rec)["shots"][0]["stills"][0]
        self.assertEqual((still["prompt"], still["route"], still["references"], still["asked"], still["made"]),
                         ("a lake at night", "fal:m", ["REF"], "1970-01-01T00:00:00Z", "then retouched: no statues"))

    def test_prompts_kept_as_a_list_of_attempts(self):
        # The comparison experiments kept notes/prompts.json as the attempts they bought: the view once failed on them
        rec = {"area": "experiments", "film": "x", "version": 1, "records": {
            "timeline.json": json.dumps({"fps": 24, "shots": [{"id": "A01", "start": 0, "dur": 2},
                                                              {"id": "A02", "start": 2, "dur": 2}]}),
            "notes/prompts.json": json.dumps([
                {"request": "image:A01", "attempt_id": "f1", "route": "gemini:nb", "state": "succeeded",
                 "cost_usd": 0.045, "references": ["image:A02"], "prompt": "a lake at night"},
                {"request": "image:A02", "state": "failed", "prompt": "never made"}, "not an attempt"]),
            "journal/accepted.json": json.dumps({"image:A01": {"attempt_id": "f1"}}),
            "journal/attempts.json": json.dumps({"f1": {"created_at": 0, "request": {"prompt": "older words"}}})},
            "files": {f"media/stills/{s}.png": {"object": f"experiments/x/media/stills/{s}.png", "bytes": 1}
                      for s in ("A01", "A02")}}
        v = F.build(rec)
        a01, a02 = (s["stills"][0] for s in v["shots"])
        self.assertEqual((a01["prompt"], a01["route"], a01["cost"], a01["references"], a01["asked"]),
                         ("a lake at night", "gemini:nb", 0.045, ["A02"], "1970-01-01T00:00:00Z"))
        self.assertNotIn("prompt", a02)
        for odd in ("[1, 2]", '"text"', "null"):
            rec["records"]["notes/prompts.json"] = odd
            self.assertEqual(len(F.build(rec)["shots"]), 2)

    def test_notes_for_a_terminal(self):
        from studio.webapp.__main__ import print_notes
        lines: list[str] = []
        print_notes({"film": {"note": "slower at the end"},
                     "shots": {"A02": {"verdict": "retake", "note": "the band is too dark",
                                       "video_prompt": "the mist lifts",
                                       "marks": [{"frame": 30, "where": "film", "note": "a seam",
                                                  "render": "out/demo.mp4"}]}}},
                    [{"id": "A02", "start": 1.0}], 24, out=lines.append)
        text = "\n".join(lines)
        self.assertIn("THE FILM\n  slower at the end", text)
        self.assertIn("A02  [retake]", text)
        self.assertIn("proposed video prompt: the mist lifts", text)
        self.assertIn("mark (film 0:01.250 (frame 30), out/demo.mp4): a seam", text)
        lines.clear()
        print_notes({}, [], 24, out=lines.append)
        self.assertEqual(lines, ["(no notes)"])


class CheckpointTest(unittest.TestCase):
    """The draft and version logic (desk.py), each test on its own bucket."""

    def setUp(self):
        self.st, self.fake = fake_store()
        self.addCleanup(self.fake.stop)
        self.d = Desk(self.st)

    def note(self, shot="A01", text="too dark", gen=None, base=None):
        v = self.d.film("films", "demo")
        return self.d.save("films", "demo", {"edits": {"shots": {shot: {"note": text}}},
                                             "draftGen": v["draftGen"] if gen is None else gen,
                                             "base": base or v["version"]})

    def test_notes_as_json_for_review_from_site(self):
        # python -m studio.webapp notes ... --json: stdout is the site's record alone, which studio.review from-site reads
        import contextlib
        import io
        from unittest import mock
        from studio.webapp import __main__ as M
        self.d.save("films", "demo", {"edits": {"shots": {"A01": {"verdict": "retake", "note": "too dark"}}},
                                      "draftGen": self.d.film("films", "demo")["draftGen"],
                                      "base": self.d.film("films", "demo")["version"]})
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(M.S, "open_store", return_value=self.st), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            self.assertEqual(M.main(["notes", "films/demo", "--draft", "--json"]), 0)
        edits = json.loads(out.getvalue())
        self.assertEqual(edits["shots"]["A01"], {"verdict": "retake", "note": "too dark"})
        self.assertIn("draft on version", err.getvalue())

    def test_a_note_is_a_draft_until_save_version(self):
        r = self.note()
        self.assertEqual(r["draft"]["what"], "note on A01")
        self.assertEqual(self.st.latest_number("films", "demo"), 2)  # no version yet
        v = self.d.film("films", "demo")
        self.assertEqual(v["edits"]["shots"]["A01"]["note"], "too dark")
        self.assertEqual(v["draft"]["base"], 2)
        c = self.d.commit("films", "demo", {"label": "first look", "draftGen": r["draftGen"]})
        self.assertEqual(c["version"], 3)
        rec = self.st.record("films", "demo", 3)
        self.assertEqual(json.loads(rec["records"][F.EDITS])["shots"]["A01"]["note"], "too dark")
        self.assertEqual(rec["label"], "first look")
        self.assertEqual(rec["parent"], {"area": "films", "film": "demo", "version": 2})
        old = self.st.record("films", "demo", 2)
        self.assertEqual(rec["files"], old["files"])  # the same objects: nothing copied
        self.assertIsNone(self.d.film("films", "demo")["draft"])
        h = self.st.history("films", "demo")[-1]
        self.assertEqual((h["label"], h["what"]), ("first look", "note on A01"))
        # its records are also plain files beside it
        self.assertIsNotNone(self.st.b.meta("films/demo/versions/000003/site/edits.json"))

    def test_back_to_what_the_version_holds_is_no_draft(self):
        r = self.note()
        v = self.d.film("films", "demo")
        r2 = self.d.save("films", "demo", {"edits": {}, "draftGen": r["draftGen"]})
        self.assertIsNone(r2["draft"])
        self.assertIsNone(self.d.film("films", "demo")["draft"])
        self.assertTrue(v["draft"])

    def test_another_window_cannot_overwrite_unseen(self):
        v = self.d.film("films", "demo")
        self.note(gen=v["draftGen"])
        with self.assertRaises(BadSave) as e:
            self.note(text="other", gen=v["draftGen"])
        self.assertEqual(e.exception.status, 409)
        self.assertTrue(e.exception.extra["conflict"])

    def test_discard(self):
        r = self.note()
        self.d.discard("films", "demo", {"draftGen": r["draftGen"]})
        self.assertIsNone(self.d.film("films", "demo")["draft"])
        self.assertEqual(self.st.latest_number("films", "demo"), 2)

    def test_continue_from_an_older_version(self):
        r = self.d.continue_from("films", "demo", {"version": 1})
        v = self.d.film("films", "demo")
        self.assertEqual((v["version"], v["draft"]["from"], v["draft"]["base"]), (1, 1, 2))
        self.assertNotIn("retake", v["shots"][1]["stills"][0]["prompt"])  # version 1's key frame
        c = self.d.commit("films", "demo", {"draftGen": r["draftGen"]})
        rec = self.st.record("films", "demo", c["version"])
        self.assertEqual(rec["restoredFrom"], 1)
        self.assertEqual(rec["files"], self.st.record("films", "demo", 1)["files"])
        self.assertEqual(rec["what"], "from version 1")

    def test_continue_refuses_to_replace_notes_unasked(self):
        self.note()
        with self.assertRaises(BadSave) as e:
            self.d.continue_from("films", "demo", {"version": 1})
        self.assertTrue(e.exception.extra["draftOpen"])
        self.d.continue_from("films", "demo", {"version": 1, "replace": True})
        self.assertEqual(self.d.film("films", "demo")["draft"]["from"], 1)

    def test_a_newer_version_saved_since_asks_first(self):
        r = self.note()
        self.d.restore("films", "demo", {"version": 1})  # version 3, saved by "someone else"
        with self.assertRaises(BadSave) as e:
            self.d.commit("films", "demo", {"draftGen": r["draftGen"]})
        self.assertEqual(e.exception.extra, {"stale": True, "base": 2, "latest": 3})
        self.assertTrue(self.d.film("films", "demo")["draft"]["stale"])
        # rebase: the notes on the newest version's content
        c = self.d.commit("films", "demo", {"draftGen": r["draftGen"], "rebase": True})
        rec = self.st.record("films", "demo", c["version"])
        self.assertEqual(rec["files"], self.st.record("films", "demo", 3)["files"])
        self.assertNotIn("basedOn", rec)

    def test_force_saves_on_the_version_the_notes_started_from(self):
        r = self.note()
        self.d.restore("films", "demo", {"version": 1})
        c = self.d.commit("films", "demo", {"draftGen": r["draftGen"], "force": True})
        rec = self.st.record("films", "demo", c["version"])
        self.assertEqual(rec["basedOn"], 2)
        self.assertEqual(rec["files"], self.st.record("films", "demo", 2)["files"])
        self.assertTrue(rec["what"].startswith("on version 2: "))

    def test_rebase_moves_the_draft(self):
        r = self.note()
        self.d.restore("films", "demo", {"version": 1})
        b = self.d.rebase("films", "demo", {"draftGen": r["draftGen"]})
        self.assertEqual(b["draft"]["base"], 3)
        self.assertFalse(self.d.film("films", "demo")["draft"]["stale"])

    def test_rebase_keeps_notes_saved_in_between(self):
        # version 3 (A01's note), a draft on it adds B01's; meanwhile version 4 adds A02's and a verdict on A01
        self.d.commit("films", "demo", {"draftGen": self.note("A01", "a")["draftGen"]})
        r = self.d.save("films", "demo", {"edits": {"shots": {"A01": {"note": "a"}, "B01": {"note": "b"}}},
                                          "draftGen": self.d.film("films", "demo")["draftGen"], "base": 3})
        other = Desk(self.st)
        latest = other._record("films", "demo", 3)
        other._write("films", "demo", latest, latest, F.clean_edits(
            {"shots": {"A01": {"note": "a", "verdict": "retake"}, "A02": {"note": "c"}}}), base_version=3,
            what="someone else's notes")
        c = self.d.commit("films", "demo", {"draftGen": r["draftGen"], "rebase": True})
        got = json.loads(self.st.record("films", "demo", c["version"])["records"][F.EDITS])["shots"]
        self.assertEqual(got, {"A01": {"note": "a", "verdict": "retake"}, "A02": {"note": "c"}, "B01": {"note": "b"}})
        self.assertEqual(self.st.history("films", "demo")[-1]["what"], "note on B01")

    def test_rebase_refuses_when_both_changed_the_same_note(self):
        r = self.note("A01", "mine")
        other = Desk(self.st)
        latest = other._record("films", "demo", 2)
        other._write("films", "demo", latest, latest, F.clean_edits({"shots": {"A01": {"note": "theirs"}}}),
                     base_version=2, what="x")
        for call in (lambda: self.d.commit("films", "demo", {"draftGen": r["draftGen"], "rebase": True}),
                     lambda: self.d.rebase("films", "demo", {"draftGen": r["draftGen"]})):
            with self.assertRaises(BadSave) as e:
                call()
            self.assertEqual((e.exception.status, e.exception.extra["conflicts"]), (409, ["note on A01"]))
        self.assertEqual(self.st.latest_number("films", "demo"), 3)

    def test_merge_edits(self):
        from studio.webapp.desk import merge_edits
        m = {"frame": 5, "where": "film", "note": "seam"}
        got, conflicts = merge_edits({"shots": {"A01": {"marks": [m]}}},
                                     {"shots": {"A01": {"marks": []}}, "film": {"note": "slow"}},  # removed it
                                     {"shots": {"A01": {"marks": [m, {**m, "frame": 9}]}}})          # added another
        self.assertEqual((got["shots"]["A01"]["marks"], got["film"], conflicts), ([{**m, "frame": 9}], {"note": "slow"}, []))

    def test_lock_refuses_new_versions(self):
        r = self.note()
        self.d.lock("films", "demo", {"locked": True})
        self.assertTrue(self.d.versions("films", "demo")["locked"])
        for fn, body in ((self.d.commit, {"draftGen": r["draftGen"]}), (self.d.restore, {"version": 1})):
            with self.assertRaises(BadSave) as e:
                fn("films", "demo", body)
            self.assertEqual((e.exception.status, e.exception.extra), (409, {"locked": True}))
        with self.assertRaises(BadSave):
            self.d.promote("experiments", "demo_alt", {})
        self.d.lock("films", "demo", {"locked": False})
        self.assertEqual(self.d.commit("films", "demo", {"draftGen": r["draftGen"]})["version"], 3)

    def test_promote_an_experiment_into_its_film(self):
        v = self.d.versions("films", "demo")
        self.assertEqual([e["film"] for e in v["experiments"]], ["demo_alt"])
        self.assertEqual(v["experiments"][0]["from"], {"area": "films", "film": "demo", "version": 1})
        p = self.d.promote("experiments", "demo_alt", {})
        self.assertEqual((p["film"], p["version"]), ("demo", 3))
        rec = self.st.record("films", "demo", 3)
        self.assertEqual(rec["parent"], {"area": "experiments", "film": "demo_alt", "version": 1})
        exp = self.st.record("experiments", "demo_alt", 1)
        self.assertEqual((rec["files"], rec["renders"]), (exp["files"], exp["renders"]))
        with self.assertRaises(BadSave) as e:
            self.d.promote("experiments", "demo_alt", {})
        self.assertEqual(e.exception.extra, {"promoted": 3})
        v = self.d.versions("films", "demo")
        self.assertEqual(v["experiments"][0]["promoted"], 3)
        self.assertEqual(self.d.versions("experiments", "demo_alt")["promotedAs"], [{"version": 3, "from": 1}])

    def test_a_version_number_taken_meanwhile_is_not_reused(self):
        r = self.note()
        real = self.st.latest_number
        calls = {"n": 0}

        def stale_latest(area, film):  # the commit reads version 2 as the latest, then someone saves version 3
            calls["n"] += 1
            if calls["n"] == 1:
                self.st.write_version("films", "demo", {"records": {}, "files": {}, "renders": {}}, 2, by="x",
                                      what="meanwhile")
                return 2
            return real(area, film)
        self.st.latest_number = stale_latest
        with self.assertRaises(BadSave) as e:
            self.d.commit("films", "demo", {"draftGen": r["draftGen"]})
        self.assertEqual(e.exception.status, 409)
        self.st.latest_number = real
        self.assertEqual(self.st.record("films", "demo", 3)["what"], "meanwhile")


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.st, self.fake = fake_store()
        self.addCleanup(self.fake.stop)

    def site(self, **kw):
        s = Site(self.st, **kw)
        self.addCleanup(s.stop)
        return s

    def test_open_on_this_machine_reads_and_with_edit_saves(self):
        s = self.site()
        self.assertEqual(s.get("/api/me")[1]["role"], "view")
        st, lib = s.get("/api/library")
        self.assertEqual(st, 200)
        self.assertEqual([r["film"] for r in lib["films"]], ["demo"])
        self.assertEqual(s.post("/api/save/films/demo", {"edits": {}})[0], 403)
        s = self.site(local_edit=True)
        self.assertTrue(s.get("/api/me")[1]["canEdit"])
        st, v = s.get("/api/film/films/demo")
        r = s.post("/api/save/films/demo", {"edits": {"shots": {"B01": {"verdict": "retake"}}},
                                            "draftGen": v["draftGen"], "base": v["version"]})
        self.assertEqual(r[0], 200, r)
        c = s.post("/api/commit/films/demo", {"draftGen": r[1]["draftGen"], "label": "x"})
        self.assertEqual((c[0], c[1]["version"]), (200, 3))
        st, vs = s.get("/api/versions/films/demo")
        self.assertEqual([x["version"] for x in vs["versions"]], [3, 2, 1])
        self.assertEqual(vs["versions"][0]["label"], "x")
        st, old = s.get("/api/film/films/demo?version=1")
        self.assertFalse(old["editing"])
        self.assertEqual(old["edits"]["shots"], {})

    def test_the_library_cards_count_each_latest_version_once(self):
        # Paperwing's card line ("49 scenes · 49/49 art · 49/49 clips · 7/7 cast · ZH · date"): counted from the latest
        # version's view, kept by its object and generation (a saved version never changes), one failure said on its card
        from unittest import mock

        from studio.webapp import desk as D
        D._CARDS.clear()
        s = self.site(local_edit=True)
        code, cards = s.get("/api/cards")
        self.assertEqual(code, 200)
        c = cards["films"]["demo"]
        self.assertEqual({k: c[k] for k in ("version", "shots", "frames", "cast", "sheets", "cues", "languages", "title")},
                         {"version": 2, "shots": 4, "frames": 4, "cast": 0, "sheets": 0, "cues": 1, "languages": ["ZH", "EN"],
                          "title": {"zh": "试片", "en": "Test Reel"}})
        self.assertIn("demo_alt", cards["experiments"])
        self.assertTrue(c["poster"].startswith("/api/media/"), c["poster"])     # the first shot's key frame
        with mock.patch.object(F, "build", side_effect=AssertionError("read again")):
            self.assertEqual(s.get("/api/cards")[1]["films"]["demo"]["shots"], 4)      # from the cache
        # a new version is counted afresh; a version that cannot be counted says why, and the others still are
        _, v = s.get("/api/film/films/demo")
        r = s.post("/api/save/films/demo", {"edits": {"shots": {"B01": {"verdict": "fix"}}}, "draftGen": v["draftGen"],
                                            "base": v["version"]})
        self.assertEqual(s.post("/api/commit/films/demo", {"draftGen": r[1]["draftGen"]})[0], 200)
        with mock.patch.object(F, "build", side_effect=ValueError("no shots")):
            code, cards = s.get("/api/cards")
        self.assertEqual(code, 200)
        self.assertEqual(cards["films"]["demo"], {"error": "ValueError: no shots"})
        self.assertEqual(cards["experiments"]["demo_alt"]["shots"], 4)
        self.assertEqual(s.get("/api/cards")[1]["films"]["demo"]["version"], 3)
        # where the films are kept: the bucket, and its console page only for the bucket the site is configured with
        self.assertEqual(s.get("/api/library")[1]["store"], {"name": "Cinema", "bucket": self.st.b.name, "url": None})
        self.assertEqual(s.get("/api/me")[1]["store"]["name"], "Cinema")

    def test_the_bucket_page_in_the_console(self):
        from types import SimpleNamespace
        from unittest import mock
        gcs = SimpleNamespace(b=SimpleNamespace(name="films-bucket", base="https://storage.googleapis.com"))
        cfg = json.dumps({"bucket": "films-bucket", "project": "proj-1"})
        with mock.patch.dict(os.environ, {"CINEMA_STORE": cfg}):
            self.assertEqual(Desk(gcs).store_info()["url"],
                             "https://console.cloud.google.com/storage/browser/films-bucket?project=proj-1")
            other = SimpleNamespace(b=SimpleNamespace(name="another", base="https://storage.googleapis.com"))
            self.assertIsNone(Desk(other).store_info()["url"])
            fake = SimpleNamespace(b=SimpleNamespace(name="films-bucket", base="http://127.0.0.1:9"))
            self.assertIsNone(Desk(fake).store_info()["url"])

    def test_passwords_cookies_and_the_read_token(self):
        env = {"STUDIO_PASSWORD": "edit-pw", "STUDIO_VIEW_PASSWORD": "view-pw", "STUDIO_READ_TOKEN": "tok-123"}
        s = self.site(env=env)
        self.assertEqual(s.get("/api/library")[0], 401)
        self.assertEqual(s.post("/api/login", {"password": "nope"})[0], 401)
        st, h, _ = s.req("POST", "/api/login", {"password": "view-pw"}, raw=True)
        self.assertEqual(st, 200)
        self.assertIn("HttpOnly", h["Set-Cookie"])
        s.cookie = h["Set-Cookie"].split(";")[0]
        self.assertEqual(s.get("/api/library")[0], 200)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True})[0], 403)
        st, h, _ = s.req("POST", "/api/login", {"password": "edit-pw"}, raw=True)
        s.cookie = h["Set-Cookie"].split(";")[0]
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True})[0], 200)
        s.cookie = None
        bearer = {"Authorization": "Bearer tok-123"}
        self.assertEqual(s.get("/api/raw/films/demo?version=2", headers=bearer)[1]["version"], 2)
        self.assertEqual(s.get("/api/raw/films/demo", headers={"Authorization": "Bearer wrong"})[0], 401)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": False}, headers=bearer)[0], 401)

    def test_writes_only_from_the_sites_own_pages(self):
        s = self.site(local_edit=True)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True}, origin=False)[0], 403)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True},
                                headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(s.req("POST", "/api/lock/films/demo", b"locked=1",
                               headers={"Content-Type": "application/x-www-form-urlencoded"})[0], 403)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True},
                                headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(s.post("/api/lock/films/demo", {"locked": True})[0], 200)

    def test_refusals_carry_what_the_page_needs(self):
        s = self.site(local_edit=True)
        st, v = s.get("/api/film/films/demo")
        r = s.post("/api/save/films/demo", {"edits": {"shots": {"A01": {"note": "n"}}}, "draftGen": v["draftGen"]})
        again = s.post("/api/save/films/demo", {"edits": {"shots": {"A01": {"note": "m"}}}, "draftGen": v["draftGen"]})
        self.assertEqual(again[0], 409)
        self.assertTrue(again[1]["conflict"])
        s.post("/api/restore/films/demo", {"version": 1})
        c = s.post("/api/commit/films/demo", {"draftGen": r[1]["draftGen"]})
        self.assertEqual((c[0], c[1]["stale"], c[1]["latest"]), (409, True, 3))
        self.assertEqual(s.get("/api/film/films/nope")[0], 404)
        self.assertEqual(s.get("/api/film/films/demo?version=9")[0], 404)
        self.assertEqual(s.get("/api/film/films/..%2Fx")[0], 400)
        self.assertEqual(s.post("/api/promote/films/demo", {})[0], 400)

    def test_records_and_media(self):
        s = self.site()
        st, text = s.get("/api/record/films/demo?key=notes/CHANGES.md&version=2")
        self.assertEqual(st, 200)
        self.assertIn("A02 retaken", text)
        st, v = s.get("/api/film/films/demo")
        url = v["shots"][0]["stills"][0]["url"]
        st, h, body = s.req("GET", url, raw=True)
        self.assertEqual((st, h["Content-Type"]), (200, "image/png"))
        self.assertTrue(body.startswith(b"\x89PNG"))
        st, h, part = s.req("GET", url, headers={"Range": "bytes=0-9"}, raw=True)
        self.assertEqual((st, len(part), h["Content-Range"]), (206, 10, f"bytes 0-9/{len(body)}"))
        self.assertEqual(part, body[:10])
        for bad in ("/api/media/renders/drafts/films/demo.json", "/api/media/films/demo/../../x",
                    "/api/media/other/thing.png"):
            self.assertEqual(s.get(bad)[0], 404, bad)

    def test_media_links_are_signed_where_the_bucket_can_sign(self):
        signed = []
        self.st.b.signer = lambda data: signed.append(data) or b"\x01" * 256
        self.st.b.service_account = "sa@example.iam.gserviceaccount.com"
        os.environ["STUDIO_MEDIA_LINKS"] = "1"
        self.addCleanup(os.environ.pop, "STUDIO_MEDIA_LINKS", None)
        s = self.site()
        st, v = s.get("/api/film/films/demo")
        st, h, _ = s.req("GET", v["shots"][0]["stills"][0]["url"], raw=True)
        self.assertEqual(st, 302)
        loc = urllib.parse.urlsplit(h["Location"])
        q = urllib.parse.parse_qs(loc.query)
        self.assertEqual(q["X-Goog-Algorithm"], ["GOOG4-RSA-SHA256"])
        self.assertEqual(q["X-Goog-Signature"], ["01" * 256])
        self.assertTrue(signed and signed[0].startswith(b"GOOG4-RSA-SHA256\n"))
        self.assertIn("private", h["Cache-Control"])

    def test_pages(self):
        s = self.site()
        st, h, _ = s.req("GET", "/", raw=True)
        self.assertEqual((st, h["Location"]), (302, "/studio/"))
        index = os.path.join(ROOT, "studio", "ui", "dist", "studio", "index.html")
        if os.path.isfile(index):
            st, h, body = s.req("GET", "/studio/", raw=True)
            self.assertEqual(st, 200)
            self.assertIn(b'<div id="root">', body)
            self.assertEqual(h.get("X-Frame-Options"), "DENY")  # vercel.json's headers, here too
            self.assertEqual(s.req("GET", "/studio/film/films/demo", raw=True)[0], 200)  # the app's own route
        self.assertEqual(s.req("GET", "/studio/../../etc/passwd", raw=True)[0], 404)

    def test_on_vercel_a_site_with_no_password_shows_nothing(self):
        s = self.site(env={"VERCEL": "1"})
        st, me = s.get("/api/me")
        self.assertIsNone(me["role"])
        self.assertIn("STUDIO_PASSWORD", me["readOnly"])
        self.assertEqual(s.get("/api/library")[0], 401)


class HardeningTest(unittest.TestCase):
    """What the review of the site found, each fixed: kept fixed."""

    def setUp(self):
        self.s = Site(shared_store(), env={"STUDIO_PASSWORD": "p"})
        self.addCleanup(self.s.stop)

    def test_a_bug_is_named_not_dropped(self):
        # A failure the server did not expect once closed the connection; on Vercel the platform then answered with
        # {"error": {...}}, which the page showed as "[object Object]". It is now a JSON error that names it.
        from unittest import mock
        s = Site(shared_store(), env={}, local_edit=True)
        self.addCleanup(s.stop)
        import contextlib
        import io
        with mock.patch.object(F, "build", side_effect=AttributeError("'list' object has no attribute 'get'")), \
                contextlib.redirect_stderr(io.StringIO()) as log:
            code, body = s.get("/api/film/films/demo?version=1")
        self.assertIn("Traceback", log.getvalue())   # and the log has the whole story
        self.assertEqual(code, 500)
        self.assertIsInstance(body["error"], str)
        self.assertIn("AttributeError: 'list' object has no attribute 'get'", body["error"])
        self.assertEqual(s.get("/api/film/films/demo?version=1")[0], 200)   # and the server carries on

    def raw(self, request: bytes, wait: float = 3.0) -> bytes:
        import socket
        c = socket.create_connection(("127.0.0.1", self.s.port), timeout=wait)
        c.sendall(request)
        out = b""
        try:
            while True:
                b = c.recv(65536)
                if not b:
                    break
                out += b
        except socket.timeout:
            pass
        c.close()
        return out

    def test_a_bad_content_length_is_refused(self):
        for n in (b"-1", b"abc", b"3000000"):
            out = self.raw(b"POST /api/login HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                           b"Origin: http://127.0.0.1\r\nContent-Length: " + n + b"\r\n\r\n{}")
            self.assertTrue(out.startswith(b"HTTP/1.0 400") or out.startswith(b"HTTP/1.1 400"), (n, out[:80]))

    def test_no_redirect_to_another_site(self):
        st, h, _ = self.s.req("GET", "/%2F%2Fevil.example%2F..%2Fstudio", raw=True)
        self.assertEqual(st, 404)
        self.assertNotIn("Location", h)

    def test_only_its_own_address(self):
        self.assertEqual(self.s.get("/api/me", headers={"Host": "rebound.attacker.example:8766"})[0], 421)
        self.assertEqual(self.s.get("/api/me", headers={"Host": "192.168.1.20:8766"})[0], 200)

    def test_the_forwarded_address_is_not_believed_here(self):
        for i in range(6):  # five failures from "different" forwarded addresses are one client's
            self.s.post("/api/login", {"password": "x"}, headers={"X-Forwarded-For": f"9.9.9.{i}"})
        self.assertEqual(self.s.post("/api/login", {"password": "p"})[0], 429)

    def test_a_backwards_range(self):
        st, h, _ = self.s.req("GET", "/api/media/films/demo/media/stills/A01.png", raw=True,
                              headers={"Range": "bytes=100-50", "Cookie": self.login()})
        self.assertEqual(st, 416)

    def login(self) -> str:
        st, h, _ = self.s.req("POST", "/api/login", {"password": "p"}, raw=True)
        return h["Set-Cookie"].split(";")[0]


class AuthTest(unittest.TestCase):
    def test_cookie_round_trip_and_expiry(self):
        a = Auth(Settings(env={"STUDIO_PASSWORD": "p", "STUDIO_VIEW_PASSWORD": "v"}))
        self.assertEqual(a.check("p"), "edit")
        self.assertEqual(a.check("v"), "view")
        self.assertIsNone(a.check("x"))
        tok = a.token("edit")
        self.assertEqual(a.role(f"{COOKIE}={tok}"), "edit")
        self.assertIsNone(a.role(f"{COOKIE}={tok[:-1]}{'1' if tok.endswith('0') else '0'}"))  # one character changed
        self.assertIsNone(a.role(f"{COOKIE}={a.token('view', now=1)}"))  # expired
        other = Auth(Settings(env={"STUDIO_PASSWORD": "changed", "STUDIO_VIEW_PASSWORD": "v"}))
        self.assertIsNone(other.role(f"{COOKIE}={tok}"))  # a new password signs everyone out

    def test_failed_sign_ins_are_limited(self):
        a = Auth(Settings(env={"STUDIO_PASSWORD": "p"}))
        for _ in range(4):
            a.failed("1.2.3.4")
        a.succeeded("1.2.3.4", "view")  # a view sign-in does not wipe the count
        a.failed("1.2.3.4")
        self.assertGreater(a.wait_for("1.2.3.4"), 0)
        self.assertEqual(a.wait_for("5.6.7.8"), 0)
        for i in range(40):  # many clients failing slow everyone's failures down, but lock no one out
            a.failed(f"10.0.0.{i}")
        self.assertEqual(a.wait_for("5.6.7.8"), 0)
        self.assertEqual(a.fail_delay(), AUTH.FAIL_DELAY_BUSY)
        a.succeeded("1.2.3.4", "edit")
        self.assertEqual(a.wait_for("1.2.3.4"), 0)

    def test_the_session_key_is_a_secret(self):
        here = Settings(env={"STUDIO_PASSWORD": "p"})
        self.assertTrue(here.signs_in)  # a random key for this process
        self.assertNotEqual(here.session_secret, Settings(env={"STUDIO_PASSWORD": "p"}).session_secret)
        on_vercel = Auth(Settings(env={"STUDIO_PASSWORD": "p", "VERCEL": "1", "STUDIO_SESSION_SECRET": "short"}))
        self.assertIsNone(on_vercel.role(f"{COOKIE}={on_vercel.token('edit')}"))
        self.assertIn("STUDIO_SESSION_SECRET", on_vercel.read_only_reason(None))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class MiddlewareTest(unittest.TestCase):
    """middleware.ts, run by Node, against cookies signed by auth.py."""

    def run_mw(self, env: dict, cases: list[dict]) -> list:
        script = """
import mw, { roleOf } from %s;
const cases = JSON.parse(process.argv[2]);
const out = [];
for (const c of cases) {
  const req = new Request('https://site.example' + (c.path || '/studio/'), { method: c.method || 'GET', headers: c.headers || {} });
  const role = await roleOf(req);
  const res = await mw(req);
  out.push({ role, status: res.status, next: res.headers.get('x-middleware-next') });
}
console.log(JSON.stringify(out));
""" % json.dumps(os.path.join(ROOT, "middleware.ts"))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "run.mts")
            with open(path, "w") as f:
                f.write(script)
            r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", path, json.dumps(cases)],
                               capture_output=True, text=True, env={**os.environ, **env}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_same_cookies_as_python(self):
        env = {"STUDIO_PASSWORD": "edit-pw", "STUDIO_VIEW_PASSWORD": "view-pw", "STUDIO_SESSION_SECRET": "0123456789abcdef0123456789abcdef",
               "STUDIO_READ_TOKEN": "tok"}
        a = Auth(Settings(env=env))
        edit, view = a.token("edit"), a.token("view")
        out = self.run_mw(env, [
            {"headers": {"cookie": f"x=1; {COOKIE}={edit}"}},
            {"headers": {"cookie": f"{COOKIE}={view}"}},
            {"headers": {"cookie": f"{COOKIE}={edit[:-2]}00", "accept": "text/html"}},
            {"headers": {"cookie": f"{COOKIE}={a.token('edit', now=1)}"}},
            {"headers": {"authorization": "Bearer tok"}},
            {"headers": {"authorization": "Bearer tok"}, "method": "POST"},
        ])
        self.assertEqual([o["role"] for o in out], ["edit", "view", None, None, "read", None])
        self.assertEqual([o["next"] for o in out], ["1", "1", None, None, "1", None])
        self.assertEqual(out[2]["status"], 401)

    def test_no_password_opens_to_nobody(self):
        out = self.run_mw({"STUDIO_PASSWORD": "", "STUDIO_VIEW_PASSWORD": ""}, [{"headers": {"accept": "text/html"}}])
        self.assertEqual(out[0]["status"], 503)

    def test_no_session_secret_lets_no_one_sign_in(self):
        env = {"STUDIO_PASSWORD": "edit-pw", "STUDIO_SESSION_SECRET": "short", "STUDIO_READ_TOKEN": "tok"}
        tok = Auth(Settings(env=env)).token("edit")  # signed with the short key all the same
        out = self.run_mw(env, [{"headers": {"cookie": f"{COOKIE}={tok}", "accept": "text/html"}},
                                {"headers": {"authorization": "Bearer tok"}}])
        self.assertEqual([(o["role"], o["status"]) for o in out], [(None, 503), ("read", 200)])


class MediaNameTest(unittest.TestCase):
    def test_only_files_of_films(self):
        self.assertEqual(media_name(["films", "x", "media", "a.png"]), "films/x/media/a.png")
        self.assertEqual(media_name(["renders", "experiments", "x", "out", "a.mp4"]), "renders/experiments/x/out/a.mp4")
        for bad in (["renders", "drafts", "films", "x.json"], ["films", "..", "x"], ["films", "x", "a b.png"], ["x"]):
            self.assertIsNone(media_name(bad), bad)


class SignTest(unittest.TestCase):
    def test_v4_link_signs_the_canonical_request(self):
        got = []
        url = G.sign_url("bkt", "films/x/a b.png", "sa@p.iam.gserviceaccount.com",
                         lambda d: got.append(d) or b"\xab" * 4, t=1_700_000_000, expires=3600)
        u = urllib.parse.urlsplit(url)
        self.assertEqual((u.scheme, u.netloc, u.path), ("https", "storage.googleapis.com", "/bkt/films/x/a%20b.png"))
        q = urllib.parse.parse_qs(u.query)
        self.assertEqual(q["X-Goog-Date"], ["20231114T221320Z"])
        self.assertEqual(q["X-Goog-Expires"], ["3600"])
        self.assertEqual(q["X-Goog-SignedHeaders"], ["host"])
        self.assertEqual(q["X-Goog-Signature"], ["abababab"])
        lines = got[0].decode().split("\n")
        self.assertEqual(lines[:3], ["GOOG4-RSA-SHA256", "20231114T221320Z", "20231114/auto/storage/goog4_request"])


# ------------------------------------------------------------------------------------------------ the production stages
DEMO_FILM = os.path.join(ROOT, "tests", "demo_film.py")
ROUTE = {"image": "fal:gpt-image-2.6", "speech": "gemini:gemini-3.8-flash-tts", "music": "gemini:lyria-3-pro-preview",
         "video": "fal:seedance-2.5"}


def reel_store():
    """films/reel version 1: the six-shot film of tests/demo_film.py with two takes of the first line, two of the
    first cue (the second chosen), Li Bai's sheet and an earlier key frame set aside; and experiments/reel_alt
    version 1, started from it, with another take of each and another A01. In a bucket of their own. -> (store,
    fake bucket)."""
    from unittest import mock
    from gcs_fake import Fake
    from studio import load_film, timeline, work_dir
    from studio import store as S
    from studio.webapp.demo import png, tone
    fake = Fake().start()
    st = S.Store(G.Bucket(fake.bucket, token=fake.token, base=fake.base, backoff=0), log=lambda m: None)
    tmp = tempfile.mkdtemp(prefix="reel-", dir=os.environ.get("TMPDIR"))
    try:
        with mock.patch.dict(os.environ, {"CINEMA_WORK": os.path.join(tmp, "work")}):
            film_dir = os.path.join(tmp, "repo", "films", "demo")
            os.makedirs(film_dir)
            shutil.copyfile(DEMO_FILM, os.path.join(film_dir, "film.py"))
            film = load_film(film_dir)
            wd = str(work_dir("demo"))

            def put(rel, data=None, hz=None, rgb=None):
                path = os.path.join(wd, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                if hz:
                    tone(path, 0.2, hz)
                elif rgb:
                    with open(path, "wb") as f:
                        f.write(png(320, 180, rgb))
                else:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))
            parts = {p: {"file": f"voice/parts/{p}.wav", "dur": d, "pause_at": None} for p, d in
                     (("1a", 2.0), ("1b", 2.2), ("2a", 1.8))}
            lines = {k: {"file": f"voice/parts/{k}.wav", "dur": d} for k, d in (("friend", 1.5), ("libai_intro", 2.5))}
            put("voice/voice.json", {"parts": parts, "lines": lines, "report": [
                {"unit": 1, "take": "u01_t1.wav", "wrong": 0, "of": 15, "heard": "海客谈瀛洲", "rate": 2.1,
                 "tempo": 1.0, "others": [{"take": "u01_t0.wav", "wrong": 2}]},
                {"line": "friend", "take": "friend_t0.wav", "wrong": 0, "of": 5, "heard": "何日再会"}]})
            for rel, hz in (("voice/raw/u01_t0.wav", 200), ("voice/raw/u01_t1.wav", 210), ("voice/raw/friend_t0.wav", 220),
                            ("voice/parts/1a.wav", 230), ("score/takes/M1_s1.wav", 240), ("score/takes/M1_s2.wav", 250),
                            ("score/M1.wav", 250)):
                put(rel, hz=hz)
            put("score/score.json", {"M1": [{"take": "M1_s2.wav", "score": 0.71, "hears": ["guqin"], "feels": "calm"},
                                            {"take": "M1_s1.wav", "score": 0.52}]})
            for rel, rgb in (("stills/REF_libai.png", (200, 190, 180)), ("stills/A01.png", (40, 70, 110)),
                             ("stills/A02.png", (150, 90, 40)), ("stills/old/A01.1.png", (10, 10, 10))):
                put(rel, rgb=rgb)
            put("notes/CHANGES.md", "# Changes\n\nFirst cut.\n")
            put("timeline.json", timeline.build(film))
            st.save("films", "reel", S.collect(film_dir, wd, "demo"), by="test", what="first cut")
            put("voice/raw/u01_t2.wav", hz=300)
            put("score/takes/M1_s3.wav", hz=310)
            put("stills/A01.png", rgb=(90, 30, 30))
            st.save("experiments", "reel_alt", S.collect(film_dir, wd, "demo"), by="test", what="other takes",
                    start=st.record("films", "reel", 1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return st, fake


class StagesTest(unittest.TestCase):
    """The production stages in the film view, the takes index, the record's format 2 and its merge."""

    @classmethod
    def setUpClass(cls):
        cls.st, cls.fake = reel_store()

    @classmethod
    def tearDownClass(cls):
        cls.fake.stop()

    def test_another_look_of_the_lead_is_a_card_of_its_own_with_the_shots_drawn_from_it(self):
        from studio.webapp import stages
        source = ('LIBAI = "a poet"\nLIBAI_SHEETS = {"dream": "bareheaded, a topknot"}\n'
                  'S("A02", 4, "x", "y", libai=True, sheet="dream")\nS("A03", 4, "x", "y", libai=True)\n')
        files = {f"stills/{n}.png": {"object": f"films/reel/media/stills/{n}.png", "bytes": 1} for n in ("REF_libai", "REF_libai_dream")}
        cast = {c["id"]: c for c in stages.cast({"files": files}, source, [{"id": "A02"}, {"id": "A03"}], [], {}, {}, {})}
        self.assertEqual(list(cast), ["libai", "libai_dream"])
        self.assertEqual((cast["libai_dream"]["name"], cast["libai_dream"]["description"]), ("Li Bai (dream)", "bareheaded, a topknot"))
        self.assertEqual((cast["libai"]["taggedByFilm"], cast["libai_dream"]["taggedByFilm"]), (["A03"], ["A02"]))
        self.assertEqual(cast["libai_dream"]["sheet"]["key"], "stills/REF_libai_dream.png")

    def test_the_stages_are_read_off_the_records(self):
        v = F.build(self.st.record("films", "reel"), 1)
        u01 = next(ln for ln in v["voice"] if ln["id"] == "u01")
        self.assertEqual((u01["kind"], u01["speaker"], u01["text"], u01["say"]),
                         ("poem", "libai", "海客谈瀛洲，烟涛微茫信难求；", "海客谈营洲，烟涛微茫信难求；"))
        self.assertEqual(u01["delivery"], "用低沉浑厚的声音朗诵古诗，语速缓慢。")
        self.assertEqual([p["id"] for p in u01["parts"]], ["1a"])          # the only part the version holds
        self.assertEqual([(t["take"], t["chosen"], t.get("wrong")) for t in u01["takes"]],
                         [("u01_t1", True, 0), ("u01_t0", False, 2)])
        self.assertEqual(u01["takes"][0]["heard"], "海客谈瀛洲")
        friend = next(ln for ln in v["voice"] if ln["id"] == "friend")
        self.assertEqual((friend["kind"], friend["speaker"], friend["delivery"]), ("dialogue", "friend", "中年文士，声音温厚。"))
        self.assertEqual([ln["id"] for ln in v["voice"]], ["u01", "u02", "friend", "libai_intro"])
        m1 = v["cues"][0]
        self.assertEqual((m1["id"], m1["bpm"], m1["key"], m1["prompt"]), ("M1", 56, "D minor", "guqin solo, xiao flute, sparse"))
        self.assertEqual([(t["take"], t["chosen"], t.get("score")) for t in m1["takes"]],
                         [("M1_s2", True, 0.71), ("M1_s1", False, 0.52)])
        self.assertEqual(v["cues"][1]["key"], "D major")
        cast = {c["id"]: c for c in v["cast"]}
        self.assertEqual(list(cast), ["libai", "friend"])
        self.assertEqual(cast["libai"]["shots"], ["A02", "A03"])            # film.py's libai=True, no journal
        self.assertEqual((cast["libai"]["tagged"], cast["libai"]["taggedByFilm"]), (["A02", "A03"], ["A02", "A03"]))
        self.assertEqual((cast["friend"]["tagged"], cast["friend"]["taggedByFilm"]), ([], []))
        self.assertTrue(cast["libai"]["sheet"]["url"].startswith("/api/media/films/reel/media/stills/REF_libai."))
        self.assertIn("poet of the Tang dynasty", cast["libai"]["description"])
        self.assertEqual(cast["libai"]["lines"], ["u01", "u02", "libai_intro"])
        self.assertIsNone(cast["friend"]["sheet"])
        style = {b["id"]: b for b in v["style"]}
        self.assertEqual(style["STYLE_VIDEO"]["source"], "film")
        self.assertEqual(style["LEAD"]["source"], "code")
        self.assertIn("neutral", style["GRADES"]["text"])
        # in the order a key-frame prompt is put together, each saying which prompt it goes into (or none)
        self.assertEqual([b["id"] for b in v["style"]][:4], ["LEAD", "REF_LEAD", "GRADES", "TAIL"])
        self.assertEqual(style["STYLE_VIDEO"]["use"], "Starts every clip prompt (04)")
        self.assertTrue(all(b.get("use") for b in v["style"] if b["source"] != "note"))
        routes = {r["id"]: r for r in v["routes"]}
        self.assertEqual(len(routes), 22)
        # runnable: what the site's runner sends itself (execution "api"); local and agent routes are listed, not run
        self.assertEqual([routes[r]["runnable"] for r in ("fal:gpt-image-2.6", "local:flux-2-klein-4b", "runway:lyria-3-pro")],
                         [True, False, False])
        self.assertEqual({r["id"] for r in v["routes"] if r["runnable"]},
                         {r["id"] for r in v["routes"] if r["execution"] == "api"})
        self.assertEqual(routes["fal:gpt-image-2.6"]["estimate"], {"base": 0.06, "perSecond": 0.0, "perReference": 0.008})
        self.assertEqual(routes["fal:gpt-image-2.6"]["price"], "$0.06 / image + $0.008 / reference picture")
        self.assertIsNone(routes["runway:lyria-3-pro"]["estimate"])
        self.assertEqual(v["runs"], {"local": False, "command": "python -m studio.webapp apply films/reel@1 "
                                                               "--work ~/studio-runs --budget 5"})
        empty = F.build({"area": "films", "film": "x", "version": 1, "records": {}, "files": {}})
        self.assertEqual((empty["voice"], empty["cues"], empty["cast"]), ([], [], []))

    def test_the_journal_names_routes_costs_and_who_used_a_sheet(self):
        from studio.webapp import stages
        rec = {"area": "films", "film": "x", "version": 3, "files": {
            "media/stills/A02.png": {"object": "films/x/media/stills/A02.aa.png", "sha256": "a"},
            "media/journal/media/image-A02.0123456789abcdef.png": {"object": "films/x/media/journal/media/i.png"},
            "media/journal/media/image-A05.0123456789abcdef.png": {"object": "films/x/media/journal/media/j.png"}},
            "records": {
                "journal/attempts.json": json.dumps({"j1": {"request": {"id": "image:A02", "route": ROUTE["image"],
                                                                        "references": ["image:REF_libai"], "prompt": "p"},
                                                            "created_at": 0, "asset": {"path": "journal/media/image-A02.0123456789abcdef.png"}}}),
                "journal/accepted.json": json.dumps({"image:A02": {"path": "stills/A02.png", "attempt_id": "j1",
                                                                   "original": {"path": "journal/media/image-A02.0123456789abcdef.png"}}}),
                "journal/spend.json": json.dumps([{"attempt_id": "j1", "unit": "fal_usd", "amount": 0.068}])}}
        info = stages.journal_index(rec)["stills/A02.png"]
        self.assertEqual((info["route"], info["cost"], info["asked"], info["request"]),
                         (ROUTE["image"], 0.068, "1970-01-01T00:00:00Z", "image:A02"))
        refs = {r["file"]: r for r in stages.refs(rec)}
        self.assertEqual(set(refs), {"stills/A02.png", "journal/media/image-A05.0123456789abcdef.png"})  # the original shown once
        self.assertEqual((refs["stills/A02.png"]["slot"], refs["stills/A02.png"]["route"]), ("image:A02", ROUTE["image"]))
        self.assertEqual(refs["journal/media/image-A05.0123456789abcdef.png"]["slot"], "image:A05")
        self.assertEqual(stages._sheet_users(rec, lambda f: f.rstrip("b")), {"libai": {"A02"}})
        for rel, slot in (("voice/raw/old/u05_t1.2.wav", "speech:u05"), ("voice/raw/libai_intro_tp1.wav", "speech:libai_intro"),
                          ("score/takes/M3_sp2.wav", "music:M3"), ("stills/old/B01b_twoheads.png", "image:B01b"),
                          ("stills/REF_friend.png", "image:REF_friend"), ("clips/old/B11.1.mp4", "video:B11"),
                          ("journal/media/speech-u05_t1.0123456789abcdef.wav", "speech:u05")):
            self.assertEqual(stages.classify(rel)[0], slot, rel)
        self.assertIsNone(stages.classify("depth/A01.npz"))

    def test_film_py_is_read_not_run(self):
        src = ("_F = 'score'\nCUES = [dict(id='M1', prompt='guqin, ' + _F, gain=-1.5)]\nA, B = 1, (2, 3)\n"
               "import os\nX = os.getcwd()\nY = [i for i in range(3)]\nZ = f'{_F}!'\nW = 'a'\nW += 'b'\n")
        c = F.constants(src)
        self.assertEqual(c["CUES"], [{"id": "M1", "prompt": "guqin, score", "gain": -1.5}])
        self.assertEqual((c["A"], c["B"], c["Z"], c["W"]), (1, (2, 3), "score!", "ab"))
        self.assertNotIn("X", c)
        self.assertNotIn("Y", c)
        with open(os.path.join(ROOT, "films", "tianmu", "film.py"), encoding="utf-8") as f:
            tianmu = f.read()
        self.assertEqual(len(F.literal(tianmu, "CUES")), 11)
        self.assertEqual(F.literal(tianmu, "PRODUCTION")["speech_takes"], 2)
        self.assertTrue(F.shot_calls(tianmu)["P08"]["libai"])
        F.literal(tianmu, "CUES")[0]["id"] = "changed"                    # a copy: the next reader is not misled
        self.assertEqual(F.literal(tianmu, "CUES")[0]["id"], "M1")

    def test_the_view_needs_no_numpy(self):
        code = ("import sys\nfor m in ('numpy', 'PIL', 'torch', 'scipy', 'soundfile'): sys.modules[m] = None\n"
                "from studio.webapp import films as F, hosted\n"
                "src = open('films/tianmu/film.py', encoding='utf-8').read()\n"
                "v = F.build({'area': 'films', 'film': 'tianmu', 'version': 1, 'records': {'film/film.py': src}, 'files': {}})\n"
                "assert len(v['cues']) == 11 and v['cast'][0]['id'] == 'libai' and v['style'], v['cues']\n")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])

    def test_every_take_of_the_family(self):
        desk = Desk(self.st)
        self.assertEqual(set(desk.related("films", "reel")), {("films", "reel"), ("experiments", "reel_alt")})
        self.assertEqual(set(desk.related("experiments", "reel_alt")), {("films", "reel"), ("experiments", "reel_alt")})
        ix = desk.takes("films", "reel")
        u01 = ix["slots"]["speech:u01"]
        # the newest version first, and a take both hold (the same object) under the newest that holds it, once
        self.assertEqual([(r["take"], r["film"]) for r in u01],
                         [("u01_t0", "reel_alt"), ("u01_t1", "reel_alt"), ("u01_t2", "reel_alt")])
        self.assertEqual(len({r["key"] for r in u01}), 3)
        self.assertTrue(next(r for r in u01 if r["take"] == "u01_t1")["chosen"])
        m1 = ix["slots"]["music:M1"]
        self.assertEqual(sorted((r["take"], r["chosen"]) for r in m1),
                         [("M1_s1", False), ("M1_s2", True), ("M1_s3", False)])          # score/M1.wav is M1_s2
        a01 = ix["slots"]["image:A01"]
        self.assertEqual(sorted((r["file"], r["film"], r["chosen"]) for r in a01),
                         [("stills/A01.png", "reel", True), ("stills/A01.png", "reel_alt", True),
                          ("stills/old/A01.1.png", "reel_alt", False)])
        self.assertIn("part:1a", ix["slots"])
        self.assertIs(desk.takes("films", "reel"), ix)                    # kept while no version changes
        site = Site(self.st)
        try:
            code, got = site.get("/api/takes/films/reel?kind=speech")
            self.assertEqual(code, 200)
            self.assertEqual(set(got["slots"]), {"speech:u01", "speech:friend"})
            code, got = site.get("/api/takes/films/reel?slot=music:M1")
            self.assertEqual(list(got["slots"]), ["music:M1"])
        finally:
            site.stop()

    def test_the_record_format_2(self):
        ask = {"id": "a1b2c3d4", "kind": "speech", "target": "u01", "route": ROUTE["speech"], "delivery": "slower",
               "takes": 2, "added": "2026-12-15T10:00:00Z"}
        e = F.clean_edits({"shots": {"A01": {"note": "dark", "still_pick": "experiments/reel_alt/media/stills/A01.1a2b3c4d.png",
                                             "clip_pick": "../etc/passwd"}},
                           "voice": {"u01": {"pick": "media/voice/raw/u01_t0.wav", "verdict": "fix", "note": "x" * 5000},
                                     "../x": {"note": "no"}},
                           "cues": {"M1": {"gain": -3}, "M2": {"gain": 40}},
                           "cast": {"friend": {"shots": ["A04", "A01", "A04", "?!"]}, "Bad": {"note": "n"}},
                           "style": {"note": "warmer"},
                           "asks": [ask, dict(ask, id="b"), dict(ask, id="a0000x", route="fal:flux-3.1"),
                                    dict(ask, id="a0000y", kind="sheet", target="friend", route=ROUTE["image"]), ask]})
        self.assertEqual(e["format"], 2)
        self.assertEqual(e["shots"]["A01"], {"note": "dark", "still_pick": "experiments/reel_alt/media/stills/A01.1a2b3c4d.png"})
        self.assertEqual((e["voice"]["u01"]["pick"], e["voice"]["u01"]["verdict"], len(e["voice"]["u01"]["note"])),
                         ("media/voice/raw/u01_t0.wav", "fix", 4000))
        self.assertEqual(e["cues"], {"M1": {"gain": -3.0}})
        self.assertEqual(e["cast"], {"friend": {"shots": ["A01", "A04"]}})
        self.assertEqual(e["style"], {"note": "warmer"})
        # left out: a bad id, a route for another job, the same id twice. Kept: a sheet with no prompt (the runner
        # says whether the character has one), as an ask on a route the catalog no longer has would be
        self.assertEqual([a["id"] for a in e["asks"]], ["a1b2c3d4", "a0000y"])
        self.assertEqual(F.clean_edits({"format": 1, "shots": {"A01": {"note": "n"}}})["asks"], [])
        probs = F.ask_problems({"asks": [ask, dict(ask, takes=5), dict(ask, route="nope"), dict(ask, route="fal:flux-3.1")]})
        self.assertTrue(any("takes must be 1 to 4" in p for p in probs) and any("not a route name" in p for p in probs))
        self.assertTrue(any("is a route for image, not for speech" in p for p in probs))
        self.assertTrue(any("two asks have this id" in p for p in probs))
        s = F.edits_summary(e)
        self.assertEqual((s["picks"], s["asks"], s["levels"], s["tags"]), (2, 2, 1, 1))
        self.assertEqual(F.describe_edits(e), "Notes on 1 shot, 2 notes on lines, cues, characters or the look, 1 to fix, "
                                              "2 picks, 1 cue level, shots tagged for 1 character, 2 asks to run")
        self.assertEqual(changes({}, e), "note on A01, u01 · verdict on u01 (fix) · take picked for A01, u01 · level of M1 · "
                                         "shots tagged for friend · 2 asks added · a note on the look")
        self.assertTrue(F.has_edits({"asks": [ask]}))
        self.assertFalse(F.has_edits({"format": 2, "voice": {}}))
        # the whole list of tagged shots: an empty one is kept (it untags them all), one of nothing but bad ids is not
        self.assertEqual(F.clean_edits({"cast": {"friend": {"shots": []}, "deer": {"shots": ["?!"]}}})["cast"],
                         {"friend": {"shots": []}})
        desk = Desk(self.st)
        got = desk.save("films", "reel", {"edits": {"asks": [dict(ask, route="nope")]}})   # left out; nothing else
        self.assertEqual((got["changed"], len(got["warnings"])), (False, 1))
        self.assertIn("not a route name", got["warnings"][0])

    def test_asks_and_picks_merge_item_by_item(self):
        from studio.webapp.desk import merge_edits
        a1 = {"id": "a1111", "kind": "music", "target": "M1", "route": ROUTE["music"], "added": "2026-12-15T10:00:00Z"}
        a2 = dict(a1, id="a2222", added="2026-12-15T10:01:00Z")
        a3 = dict(a1, id="a3333", added="2026-12-15T10:02:00Z")
        start = {"asks": [a1, a2], "voice": {"u01": {"note": "n"}}, "cues": {"M1": {"gain": -2}}}
        mine = {"asks": [a2, a3], "voice": {"u01": {"note": "n", "pick": "media/voice/raw/u01_t0.wav"}},
                "cues": {"M1": {"gain": -2}}}
        theirs = {"asks": [a1, dict(a2, done=2)], "voice": {"u01": {"note": "theirs"}}, "cues": {"M1": {"gain": 0}}}
        merged, conflicts = merge_edits(start, mine, theirs)
        self.assertEqual(conflicts, [])
        self.assertEqual([(a["id"], a.get("done")) for a in merged["asks"]], [("a2222", 2), ("a3333", None)])
        self.assertEqual(merged["voice"]["u01"], {"note": "theirs", "pick": "media/voice/raw/u01_t0.wav"})
        self.assertEqual(merged["cues"]["M1"], {"gain": 0.0})              # a level of 0 dB is a level
        _, conflicts = merge_edits(start, {"asks": [dict(a1, note="mine"), a2]}, {"asks": [dict(a1, note="theirs"), a2]})
        self.assertEqual(conflicts, ["ask a1111"])


class FixesInTheViewTest(unittest.TestCase):
    """The site shows the film as the studio loads it: the film's fixes (film/fixes.json, studio/fixes.py) laid over
    what its film.py writes, wherever the view reads film.py's values or a shot's S() keywords."""

    SRC = ('TITLE_ZH, TITLE_EN = "试片", "Test Reel"\n'
           'LIBAI = "a poet in white robes"\n'
           'STYLE_VIDEO = "Live-action."\n'
           'ACTS = [("act1", "一 · 海客", "I — The Seafarers")]\n'
           'CUES = [dict(id="M1", first="A01", last="A02", prompt="guqin", bpm=56)]\n'
           'SHOTS = {"act1": [S("A01", 3, "a misty sea", "pan"),\n'
           '                  S("A02", 3, "the poet on a cliff", "push in", libai=True)]}\n')
    FIXES = {"format": 1,
             "globals": {"LIBAI": "a poet in a black futou", "STILL_LEAD": "A film still of Tang China."},
             "merge": {}, "shots": {"A01": {"set": {"libai": True}},
                                    "A02": {"replace": {"still": [["on a cliff", "on a ridge"]]}}},
             "cues": {"M1": {"set": {"prompt": "guqin and xiao"}}},
             "new_cues": [{"after": "M1", "cue": {"id": "M2", "first": "A02", "last": "END", "prompt": "drums"}}],
             "log": [{"round": 8, "by": "owner", "target": "value:LIBAI", "change": {}, "note": "the futou"}]}
    PAPER = json.dumps({"shots": [{"id": "A01", "act": "act1", "seconds": 3}, {"id": "A02", "act": "act1", "seconds": 3}]})

    def rec(self, fixes=True, film="reel", **records):
        r = {"film/film.py": self.SRC, "film/shots.json": self.PAPER}
        if fixes:
            r["film/fixes.json"] = json.dumps(self.FIXES)
        return {"area": "films", "film": film, "version": 1, "records": {**r, **records}, "files": {}}

    def test_the_film_wide_values_are_the_fixed_ones(self):
        v = F.build(self.rec())
        self.assertEqual(v["cast"][0]["description"], "a poet in a black futou")    # the lead, as the studio loads him
        style = {b["id"]: b for b in v["style"]}
        # the film's own lead replaces the studio's LEAD (studio.stills.look), and says it was set by a fix
        self.assertEqual((style["STILL_LEAD"]["text"], style["STILL_LEAD"]["source"], style["STILL_LEAD"].get("fixed")),
                         ("A film still of Tang China.", "film", True))
        self.assertNotIn("LEAD", style)
        self.assertEqual([b["id"] for b in v["style"]][:2], ["STILL_LEAD", "REF_LEAD"])
        self.assertEqual((style["LIBAI"]["text"], style["LIBAI"].get("fixed")), ("a poet in a black futou", True))
        self.assertNotIn("fixed", style["STYLE_VIDEO"])
        self.assertEqual([(c["id"], c["prompt"]) for c in v["cues"]], [("M1", "guqin and xiao"), ("M2", "drums")])
        self.assertEqual(v["acts"][0]["zh"], "一 · 海客")
        plain = F.build(self.rec(fixes=False))      # no fixes: the film as its film.py writes it
        self.assertEqual(plain["cast"][0]["description"], "a poet in white robes")
        self.assertEqual({b["id"]: b["source"] for b in plain["style"]}["LEAD"], "code")
        self.assertEqual([(c["id"], c["prompt"]) for c in plain["cues"]], [("M1", "guqin")])

    def test_a_shots_keywords_are_the_fixed_ones(self):
        from studio.webapp import stages
        v = F.build(self.rec())
        self.assertEqual(v["cast"][0]["taggedByFilm"], ["A01", "A02"])        # A01 is the lead's by a fix
        self.assertEqual(F.build(self.rec(fixes=False))["cast"][0]["taggedByFilm"], ["A02"])
        calls = F.shot_calls(self.SRC, F.film_fixes(self.rec(), None))
        self.assertEqual((calls["A01"]["libai"], calls["A02"]["still"]), (True, "the poet on a ridge"))
        self.assertNotIn("libai", F.shot_calls(self.SRC)["A01"])
        # the estimate counts the lead's sheet as a reference picture of A01's key frame once a fix makes it his
        ask = {"id": "a0001", "kind": "image", "target": "A01", "route": ROUTE["image"], "added": ""}
        self.assertEqual(stages.estimate(self.rec(), {"asks": [ask]})["asks"][0]["references"], 1)
        self.assertEqual(stages.estimate(self.rec(fixes=False), {"asks": [ask]})["asks"][0]["references"], 0)

    def test_the_fixes_come_from_where_the_film_py_comes_from(self):
        from pathlib import Path
        from unittest import mock
        tmp = tempfile.mkdtemp(prefix="films-")
        self.addCleanup(shutil.rmtree, tmp, True)
        os.makedirs(os.path.join(tmp, "reel"))
        with open(os.path.join(tmp, "reel", "film.py"), "w", encoding="utf-8") as f:
            f.write(self.SRC)
        with open(os.path.join(tmp, "reel", "fixes.json"), "w", encoding="utf-8") as f:
            json.dump(self.FIXES, f)
        with mock.patch.object(F, "FILMS_DIR", Path(tmp)):
            # a version that holds no film.py is shown with the repository's film.py and its fixes.json
            bare = {"area": "experiments", "film": "reel_alt", "version": 1, "records": {"film/shots.json": self.PAPER},
                    "files": {}}
            self.assertEqual(F.build(bare)["cast"][0]["description"], "a poet in a black futou")
            # one with its own film.py and no fixes.json had none: today's repository fixes are not laid over it
            self.assertEqual(F.build(self.rec(fixes=False))["cast"][0]["description"], "a poet in white robes")
        # a fixes record that is not a fixes file is passed over: the film shows as its film.py writes it
        for bad in ("{not json", json.dumps({"format": 9}), json.dumps(["x"])):
            v = F.build(self.rec(fixes=False, **{"film/fixes.json": bad}))
            self.assertEqual(v["cast"][0]["description"], "a poet in white robes")


class RunFixtures(unittest.TestCase):
    """A reel in the fake bucket, a runs folder, and studio.produce stood in for (no tests of its own)."""

    def setUp(self):
        self.st, self.fake = reel_store()
        self.addCleanup(self.fake.stop)
        self.tmp = tempfile.mkdtemp(prefix="runs-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.desk = Desk(self.st)
        self.calls = []

    def draft(self, **edits):
        return self.desk.save("films", "reel", {"edits": edits, "base": self.st.latest_number("films", "reel")})

    def runner(self, argv, env, log):
        """studio.produce and the studio's steps, stood in for: what was asked, and production.json as it was then."""
        work = os.path.join(env["CINEMA_WORK"], "demo")
        with open(os.path.join(work, "production.json"), encoding="utf-8") as f:
            self.calls.append((argv[1:], json.load(f)))
        return 0

    def apply(self, ref="films/reel", **kw):
        from studio.webapp.apply import apply
        said = []
        kw.setdefault("made", lambda plan, ids: ids)
        out = apply(self.st, ref, work=self.tmp, runner=self.runner, log=said.append, **kw)
        return out, "\n".join(said)

    def ask(self, aid, kind, target, **more):
        return {"id": aid, "kind": kind, "target": target, "route": more.pop("route", ROUTE["image" if kind == "sheet" else kind]),
                "added": "2026-12-15T10:00:00Z", **more}


class RunTest(RunFixtures):
    """Running asks and picks: python -m studio.webapp apply (a dry run, picks end to end, the spending path with
    studio.produce stood in for) and the local server's run endpoint."""

    def test_a_dry_run_prices_the_plan_and_keeps_nothing(self):
        self.draft(asks=[self.ask("a0001", "image", "A01", prompt="a calmer sea", takes=2),
                         self.ask("a0002", "speech", "u01", delivery="slower", voice="Charon"),
                         self.ask("a0003", "music", "M1", prompt="guqin alone"),
                         self.ask("a0004", "sheet", "friend", prompt="a scholar in grey"),
                         self.ask("a0005", "image", "A02", route="local:flux-2-klein-4b")],
                   cues={"M1": {"gain": -3}})
        out, said = self.apply(draft=True)
        got = [(r["request"], r["take"], r["route"], r["estimate"]) for r in out["requests"]]
        self.assertEqual(got, [("image:A01", 2, ROUTE["image"], 0.06), ("image:A01", 3, ROUTE["image"], 0.06),
                               ("speech:u01_t2", 1, ROUTE["speech"], 0.03), ("music:M1_s3", 1, ROUTE["music"], 0.08),
                               ("image:REF_friend", 1, ROUTE["image"], 0.06)])
        self.assertEqual(out["totals"], {"fal_usd": 0.18, "gemini_usd": 0.11})
        self.assertEqual(out["total"], 0.29)
        self.assertEqual(len(out["local"]), 1)
        self.assertIn("local:flux-2-klein-4b", out["local"][0])
        self.assertIn("expected to cost: 0.18 fal_usd, 0.11 gemini_usd", said)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.st.latest_number("films", "reel"), 1)
        self.assertEqual(os.listdir(self.tmp), [])                    # the records it read are gone again
        d, _ = self.desk.draft_of("films", "reel")
        self.assertEqual(d["state"], "open")
        from studio.webapp import stages
        est = stages.estimate(self.st.record("films", "reel"), d["edits"])
        self.assertEqual(est["total"], 0.29)                              # the page's estimate, from the same catalog

    def test_picks_are_put_in_place_and_saved_as_the_next_version(self):
        ix = self.desk.takes("films", "reel")
        alt_take = next(r for r in ix["slots"]["speech:u01"] if r["take"] == "u01_t2")
        alt_a01 = next(r for r in ix["slots"]["image:A01"] if r["film"] == "reel_alt")
        self.draft(voice={"u01": {"pick": alt_take["key"]}}, cues={"M1": {"pick": "media/score/takes/M1_s1.wav", "gain": -3}},
                   shots={"A01": {"still_pick": alt_a01["key"], "note": "warmer"}})
        out, said = self.apply(draft=True, yes=True, render=False)
        self.assertEqual(out["saved"], 2)
        self.assertEqual([c[0][:2] for c in self.calls], [["studio.voicecheck", out["folder"] + "/film"],
                                                          ["studio.score", "choose"], ["studio.timeline", out["folder"] + "/film"],
                                                          ["studio.mix", out["folder"] + "/film"]])
        rec = self.st.record("films", "reel")
        self.assertEqual(rec["label"], "Applied: 3 picks, 1 cue level")
        files, records = rec["files"], rec["records"]
        alt = self.st.record("experiments", "reel_alt")
        self.assertEqual(files["media/voice/raw/u01_tp1.wav"]["sha256"], alt["files"]["media/voice/raw/u01_t2.wav"]["sha256"])
        self.assertEqual(json.loads(records["voice/choices.json"]), {"u01": "u01_tp1.wav"})
        self.assertEqual(json.loads(records["score/choices.json"]), {"M1": "M1_s1.wav"})
        self.assertEqual(files["media/stills/A01.png"]["sha256"], alt["files"]["media/stills/A01.png"]["sha256"])
        self.assertIn("media/stills/old/A01.2.png", files)               # the one it replaced, kept
        accepted = json.loads(records["journal/accepted.json"])["image:A01"]
        self.assertEqual((accepted["source"], accepted["path"], accepted["picked"]), ("pick", "stills/A01.png", alt_a01["key"]))
        production = json.loads(records["production.json"])
        self.assertEqual(production, {"cue_gain": {"M1": -3}})           # no go-ahead kept in the version
        self.assertIn("picked the voice take of u01", records["notes/CHANGES.md"])
        kept = json.loads(records[F.EDITS])
        self.assertEqual((kept["voice"], kept["cues"], kept["shots"]), ({}, {}, {"A01": {"note": "warmer"}}))
        self.assertIsNone(self.desk.draft_of("films", "reel")[0])        # the draft became the version
        v = F.build(rec)
        self.assertEqual(v["voice"][0]["takes"][0]["take"], "u01_t1")    # voicecheck (stood in for) has not run

    def test_asks_are_made_with_the_go_ahead_and_budget_for_them_alone(self):
        self.draft(asks=[self.ask("a0001", "image", "A01", prompt="a calmer sea", takes=2),
                         self.ask("a0002", "speech", "u01", delivery="slower", voice="Charon")])
        self.desk.commit("films", "reel", {})                              # asks kept in the version itself
        out, said = self.apply(yes=True, budget=2)
        produce = [(argv, prod) for argv, prod in self.calls if argv[0] == "studio.produce"]
        self.assertEqual([argv[2:] for argv, _ in produce],
                         [[out["folder"] + "/film", "--only", "image:A01", "speech:u01_t2", "--max-new-jobs", "2"],
                          [out["folder"] + "/film", "--only", "image:A01", "--max-new-jobs", "1"]])
        first, second = produce[0][1], produce[1][1]
        self.assertTrue(first["production_approved"])
        self.assertEqual((first["budgets"], first["budget_usd"]), ({"fal_usd": 2.0, "gemini_usd": 2.0}, 2.0))
        self.assertEqual((first["takes"], second["takes"]), ({"image:A01": 2}, {"image:A01": 3}))
        self.assertEqual(first["overrides"], {"image:A01": ROUTE["image"], "speech:u01_t2": ROUTE["speech"]})
        self.assertEqual((first["prompts"], first["deliveries"], first["voices"], first["speech_takes"]),
                         ({"image:A01": "a calmer sea"}, {"u01_t2": "slower"}, {"libai": "Charon"},
                          {"default": 1, "u01": 3}))     # after the two takes the version holds
        self.assertEqual([argv[0] for argv, _ in self.calls[2:]],
                         ["studio.voicecheck", "studio.timeline", "studio.mix", "studio.edit"])
        rec = self.st.record("films", "reel")
        self.assertEqual(rec["version"], 3)
        self.assertEqual([(a["id"], a["done"]) for a in json.loads(rec["records"][F.EDITS])["asks"]],
                         [("a0001", 3), ("a0002", 3)])
        saved = json.loads(rec["records"]["production.json"])
        self.assertNotIn("production_approved", saved)
        self.assertNotIn("budget_usd", saved)
        self.assertEqual(saved["takes"], {"image:A01": 3})

    def test_what_apply_refuses(self):
        from studio.webapp.apply import ApplyError
        with self.assertRaises(ApplyError):
            self.apply(draft=True)                                         # no draft
        self.draft(voice={"u01": {"pick": "media/score/takes/M1_s1.wav"}})
        with self.assertRaises(ApplyError) as caught:
            self.apply(draft=True)
        self.assertIn("is a take of music:M1, not of speech:u01", str(caught.exception))
        self.draft(cues={"M1": {"gain": -3}})
        self.desk.lock("films", "reel", {"locked": True})
        with self.assertRaises(ApplyError) as caught:
            self.apply(draft=True, yes=True)
        self.assertIn("locked", str(caught.exception))
        self.desk.lock("films", "reel", {"locked": False})
        self.assertEqual(self.calls, [])

    def test_the_run_endpoint(self):
        started = []

        class Proc:
            def __init__(self, code=None):
                self.code = code

            def poll(self):
                return self.code

        def start(argv, log):
            with open(log, "w") as f:
                f.write("pulling...\nexpected to cost: 0.06 fal_usd\n")
            started.append(argv)
            return proc
        proc = Proc()
        app = HostedApp(Settings(env={}, local_edit=True), store=self.st, work=self.tmp, start=start)
        srv = make_server(app, port=0)
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        t.start()
        site = Site.__new__(Site)
        site.port, site.cookie = srv.server_address[1], None
        try:
            code, got = site.post("/api/run/films/reel", {"dryRun": True})
            self.assertEqual((code, "Nothing to run" in got["error"]), (400, True))
            self.draft(asks=[self.ask("a0001", "image", "A01")])
            code, got = site.get("/api/film/films/reel")
            self.assertTrue(got["runs"]["local"])
            self.assertEqual((got["runs"]["runner"], got["runs"]["hosted"]), ("local", False))   # the Queue's Run
            self.assertIn("--draft --work " + str(app.runs.work), got["runs"]["command"])
            # with no studio password, a run starts only from this machine: the socket's peer, not what Host says
            real = srv.finish_request
            srv.finish_request = lambda request, address: real(request, ("192.0.2.7", 40000))
            code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 3})
            self.assertEqual(code, 403)
            self.assertIn("Set STUDIO_PASSWORD to run from another machine", got["error"])
            code, got = site.get("/api/run/films/reel")
            self.assertEqual((code, got["state"], got["version"], got["from"]), (200, "idle", None, 1))
            self.assertEqual(started, [])
            srv.finish_request = lambda request, address: real(request, ("::ffff:127.0.0.1", 40000, 0, 0))
            code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 3})
            self.assertEqual((code, got["state"], got["estimate"]["total"]), (200, "running", 0.06))
            srv.finish_request = real
            report = started[0][-1]
            self.assertEqual(started[0], ["-m", "studio.webapp", "apply", "films/reel", "--draft", "--work",
                                          str(app.runs.work), "--budget", "3", "--report", report])
            self.assertTrue(report.startswith(str(app.runs.work / ".runs")) and report.endswith(".json"))
            code, got = site.post("/api/run/films/reel", {"dryRun": False})
            self.assertEqual((code, got.get("running")), (409, True))
            proc.code = 0
            code, got = site.get("/api/run/films/reel")
            self.assertEqual((got["state"], got["exit"], got["log"][-1]), ("done", 0, "expected to cost: 0.06 fal_usd"))
            # version: only a run that finished and saved one (from: the version it ran)
            self.assertEqual((got["version"], got["from"], got["nothing"]), (None, 1, False))
            with open(report, "w") as f:
                json.dump({"saved": None, "nothing": True, "local": ["ask a0001 is for local:..."], "exit": 0}, f)
            code, got = site.get("/api/run/films/reel")
            self.assertEqual((got["version"], got["nothing"], got["notRun"]), (None, True, ["ask a0001 is for local:..."]))
            with open(report, "w") as f:
                json.dump({"saved": 2, "label": "Applied: 1 new take; render failed at studio.edit: exit code 1",
                           "failedAt": "studio.edit: exit code 1", "skipped": [{"ask": "a0002", "why": "..."}]}, f)
            proc.code = 1
            code, got = site.get("/api/run/films/reel")
            self.assertEqual((got["state"], got["version"], got["from"], got["failedAt"], got["skipped"][0]["ask"]),
                             ("failed", 2, 1, "studio.edit: exit code 1", "a0002"))
            self.desk.lock("films", "reel", {"locked": True})
            code, got = site.post("/api/run/films/reel", {"dryRun": False})
            self.assertEqual(code, 409)
            code, got = site.post("/api/run/films/reel", {"budget": "lots"})
            self.assertEqual(code, 400)
        finally:
            srv.shutdown()
            srv.server_close()
        vercel = {"VERCEL": "1", "STUDIO_PASSWORD": "pw", "STUDIO_SESSION_SECRET": "s" * 40, "STUDIO_READ_TOKEN": "tok"}
        for env, local in ((vercel, False), ({}, True)):
            app = HostedApp(Settings(env=env, local_edit=local), store=self.st, work=self.tmp if env else None)
            self.assertIsNone(app.runs)
            srv = make_server(app, port=0)
            t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            t.start()
            site.port = srv.server_address[1]
            try:
                if env:     # on Vercel: never run, whatever --work says; the command instead
                    code, got = site.get("/api/film/films/reel", headers={"Authorization": "Bearer tok"})
                    self.assertEqual((got["runs"]["runner"], got["runs"]["hosted"]), (None, True))    # no Run offered
                    code, got = site.get("/api/run/films/reel", headers={"Authorization": "Bearer tok"})
                    self.assertEqual((code, got["local"]), (501, False))
                    self.assertIn("hosted site", got["error"])
                    self.assertTrue(got["command"].startswith("python -m studio.webapp apply films/reel --draft"))
                    continue
                code, got = site.get("/api/run/films/reel")
                self.assertEqual(code, 501)
                self.assertTrue(got["command"].startswith("python -m studio.webapp apply films/reel --draft"))
                code, got = site.post("/api/run/films/reel", {"dryRun": True})
                self.assertEqual(code, 501)
            finally:
                srv.shutdown()
                srv.server_close()


class RunFixTest(RunFixtures):
    """What a run does when something goes wrong, or the site changes while it goes on (the review of the stages)."""

    def produce_calls(self):
        return [(argv, prod) for argv, prod in self.calls if argv[0] == "studio.produce"]

    def edits_of(self, version=None):
        return json.loads(self.st.record("films", "reel", version)["records"][F.EDITS])

    def test_paid_takes_are_saved_when_a_later_step_fails(self):
        self.draft(asks=[self.ask("a0001", "speech", "u01", delivery="slower", voice="Charon")])
        self.desk.commit("films", "reel", {})                              # version 2 holds the ask
        steps = []

        def runner(argv, env, log):
            steps.append(argv[1])
            RunTest.runner(self, argv, env, log)
            return 1 if argv[1] == "studio.voicecheck" else 0
        self.runner = runner
        out, said = self.apply(yes=True)
        self.assertEqual(steps, ["studio.produce", "studio.voicecheck"])  # it stops at the step that failed ...
        self.assertEqual((out["saved"], out["failedAt"]), (3, "studio.voicecheck: exit code 1"))   # ... and keeps it
        rec = self.st.record("films", "reel")
        self.assertEqual(rec["label"], "Applied: 1 new take; render failed at studio.voicecheck: exit code 1")
        self.assertEqual([(a["id"], a.get("done")) for a in self.edits_of()["asks"]], [("a0001", 3)])
        with open(os.path.join(out["folder"], "work", "demo", "production.json"), encoding="utf-8") as f:
            in_folder = json.load(f)
        for production in (json.loads(rec["records"]["production.json"]), in_folder):
            self.assertFalse({"production_approved", "budget_usd", "budgets"} & set(production))   # put back
        self.assertIn("render failed at studio.voicecheck", rec["records"]["notes/CHANGES.md"])
        self.assertNotIn("studio.store save", said)
        # studio.produce refusing before anything was sent: refused, nothing saved, the go-ahead put back all the same
        self.draft(asks=[self.ask("a0002", "image", "A01", prompt="a calmer sea")])
        self.runner = lambda argv, env, log: 2 if argv[1] == "studio.produce" else 0
        from studio.webapp.apply import ApplyError
        with self.assertRaises(ApplyError) as caught:
            self.apply(draft=True, yes=True, made=lambda plan, ids: [])
        self.assertIn("before anything was sent", str(caught.exception))
        self.assertEqual(self.st.latest_number("films", "reel"), 3)
        kept = [f for f in os.listdir(self.tmp) if f.startswith("films_reel_v3")]
        with open(os.path.join(self.tmp, kept[0], "work", "demo", "production.json"), encoding="utf-8") as f:
            production = json.load(f)
        self.assertNotIn("production_approved", production)

    def test_two_asks_for_one_line_or_one_key_frame_are_two_takes(self):
        self.draft(asks=[self.ask("a0001", "speech", "u01", delivery="slower", voice="Charon"),
                         self.ask("a0002", "speech", "u01", delivery="warmer"),
                         self.ask("a0003", "image", "A01", prompt="a calmer sea"),
                         self.ask("a0004", "image", "A01", prompt="a stormier sea", route="fal:flux-3.1")])
        out, _ = self.apply(draft=True)
        self.assertEqual([(r["ask"], r["request"], r["take"], r["round"]) for r in out["requests"]],
                         [("a0001", "speech:u01_t2", 1, 1), ("a0002", "speech:u01_t3", 1, 1),
                          ("a0003", "image:A01", 2, 1), ("a0004", "image:A01", 3, 2)])
        out, _ = self.apply(draft=True, yes=True, made=lambda plan, ids: [i for i in ids if i != "speech:u01_t3"])
        (one, first), (two, second) = self.produce_calls()
        self.assertEqual(one[4:], ["speech:u01_t2", "speech:u01_t3", "image:A01", "--max-new-jobs", "3"])
        self.assertEqual(two[4:], ["image:A01", "--max-new-jobs", "1"])
        self.assertEqual((first["deliveries"], first["speech_takes"]),
                         ({"u01_t2": "slower", "u01_t3": "warmer"}, {"default": 1, "u01": 4}))
        self.assertEqual((first["takes"], first["prompts"], first["overrides"]["image:A01"]),
                         ({"image:A01": 2}, {"image:A01": "a calmer sea"}, ROUTE["image"]))
        self.assertEqual((second["takes"], second["prompts"], second["overrides"]["image:A01"]),
                         ({"image:A01": 3}, {"image:A01": "a stormier sea"}, "fal:flux-3.1"))
        # an ask is done only when its takes were made: u01_t3 was not, so a0002 still asks for it
        self.assertEqual([(a["id"], a.get("done")) for a in self.edits_of()["asks"]],
                         [("a0001", 2), ("a0002", None), ("a0003", 2), ("a0004", 2)])
        saved = json.loads(self.st.record("films", "reel")["records"]["production.json"])
        self.assertEqual((saved["takes"], saved["prompts"]), ({"image:A01": 3}, {"image:A01": "a stormier sea"}))

    def test_what_the_site_saves_while_a_run_goes_on_is_kept(self):
        self.draft(asks=[self.ask("a0001", "image", "A01", prompt="a calmer sea")])
        self.desk.commit("films", "reel", {})                              # version 2 holds the ask

        def runner(argv, env, log):
            if argv[1] == "studio.produce":     # meanwhile, on the site: a note on the film, saved as version 3
                e = F.clean_edits(self.edits_of())
                e["film"] = {"note": "the sea is too dark"}
                e["asks"].append(self.ask("a0009", "music", "M1", prompt="guqin alone"))
                self.desk.save("films", "reel", {"edits": e, "base": 2})
                self.desk.commit("films", "reel", {})
            return RunTest.runner(self, argv, env, log)
        self.runner = runner
        out, said = self.apply(yes=True, render=False)
        self.assertEqual((out["saved"], self.st.latest_number("films", "reel")), (4, 4))
        e = self.edits_of(4)
        self.assertEqual(e["film"], {"note": "the sea is too dark"})
        self.assertEqual([(a["id"], a.get("done")) for a in e["asks"]], [("a0001", 4), ("a0009", None)])
        self.assertIn("version 3 was saved while this ran: its notes are kept", said)
        self.assertNotIn("note: saved as version", said)
        # a version that changed the film itself meanwhile: this run is not saved over it, its folder is kept
        self.draft(**{**self.edits_of(4), "asks": [self.ask("a0002", "image", "A02", prompt="a later banquet")]})

        def runner2(argv, env, log):
            if argv[1] == "studio.produce":
                rec = self.st.record("films", "reel")
                self.st.write_version("films", "reel", {"layout": rec["layout"], "files": rec["files"],
                                                        "renders": rec["renders"],
                                                        "records": {**rec["records"], "notes/other.md": "x"}},
                                      rec["version"], by="test", what="another machine")
            return RunTest.runner(self, argv, env, log)
        self.runner = runner2
        out, said = self.apply(draft=True, yes=True, render=False)
        self.assertIsNone(out["saved"])
        self.assertIn("this run was not saved", out["notSaved"])
        self.assertEqual(self.st.latest_number("films", "reel"), 5)
        self.assertTrue(os.path.isdir(out["folder"]))

    def test_a_draft_changed_while_its_run_goes_on_keeps_its_changes(self):
        self.draft(asks=[self.ask("a0001", "image", "A01", prompt="a calmer sea")])

        def runner(argv, env, log):
            if argv[1] == "studio.produce":     # the page keeps saving the draft
                d, gen = self.desk.draft_of("films", "reel")
                self.desk.save("films", "reel", {"edits": {**d["edits"], "film": {"note": "later"}}, "draftGen": gen})
            return RunTest.runner(self, argv, env, log)
        self.runner = runner
        out, said = self.apply(draft=True, yes=True, render=False)
        self.assertEqual(out["saved"], 2)
        d, _ = self.desk.draft_of("films", "reel")
        self.assertEqual((d["base"], d["edits"]["film"], [a.get("done") for a in d["edits"]["asks"]]),
                         (2, {"note": "later"}, [2]))

    def test_a_run_with_nothing_it_can_send_saves_nothing(self):
        from studio.webapp.apply import main
        self.draft(asks=[self.ask("a0001", "image", "A02", route="local:flux-2-klein-4b"),
                         self.ask("a0002", "speech", "u01", route="runway:gemini-3.8-flash-tts")])
        report = os.path.join(self.tmp, "report.json")
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = main(["films/reel", "--draft", "--work", self.tmp, "--yes", "--report", report], store=self.st)
        self.assertIn("nothing to save", said.getvalue())
        with open(report, encoding="utf-8") as f:
            got = json.load(f)
        self.assertEqual((code, got["exit"], got["saved"], got["nothing"]), (0, 0, None, True))
        self.assertEqual(len(got["local"]), 2)
        self.assertIn("connected tool or a person", got["local"][1])
        self.assertEqual(self.st.latest_number("films", "reel"), 1)
        self.assertEqual(self.desk.draft_of("films", "reel")[0]["state"], "open")      # the asks stay asked
        self.assertEqual([f for f in os.listdir(self.tmp) if f.startswith("films_")], [])

    def test_an_ask_that_cannot_run_is_skipped_and_the_rest_run(self):
        from studio.webapp import desk as D
        self.draft(asks=[self.ask("a0001", "speech", "u01", delivery="slower"),       # no voice for libai anywhere
                         self.ask("a0002", "music", "M2", route="gemini:lyria-3-clip-preview"),   # 30 s; M2 runs 33
                         self.ask("a0003", "image", "A04"),                            # A04 reuses A02's pictures
                         self.ask("a0004", "image", "A01", prompt="a calmer sea")])
        out, said = self.apply(draft=True)
        self.assertEqual([r["request"] for r in out["requests"]], ["image:A01"])
        why = {s["ask"]: s["why"] for s in out["skipped"]}
        self.assertEqual(set(why), {"a0001", "a0002", "a0003"})
        self.assertIn("u01): Gemini 3.8 Flash TTS needs a voice for libai; none is set in this version", why["a0001"])
        self.assertIn("makes 30 seconds; the cue runs 33", why["a0002"])
        self.assertIn("the film makes no key frame A04", why["a0003"])
        self.assertIn("skipped: ask a0001", said)
        # a voice the film's family used on that route (an experiment's production.json) is taken, and said so
        self.st.write_version("experiments", "reel_voices", {
            "layout": "work", "files": {}, "renders": {}, "records": {"production.json": json.dumps(
                {"speech_model": ROUTE["speech"], "voices": {"libai": "Kore"}})}}, 0, by="test", what="voices",
            parent={"area": "films", "film": "reel", "version": 1})
        D._EXPS.clear()
        out, said = self.apply(draft=True, yes=True)
        self.assertEqual([r["request"] for r in out["requests"]], ["speech:u01_t2", "image:A01"])
        self.assertIn("libai speaks in Kore on gemini:gemini-3.8-flash-tts, as in experiments/reel_voices@1", said)
        first = self.produce_calls()[0][1]
        self.assertEqual(first["voices"], {"libai": "Kore"})
        asks = {a["id"]: a.get("done") for a in self.edits_of()["asks"]}
        self.assertEqual(asks, {"a0001": 2, "a0002": None, "a0003": None, "a0004": 2})

    def test_one_bad_ask_never_stops_the_notes_being_kept(self):
        got = self.draft(film={"note": "keep this"},
                         asks=[self.ask("a0001", "sheet", "deer"),                     # no prompt: kept, skipped later
                               self.ask("a0002", "image", "A01", takes=7),             # not an ask: left out
                               self.ask("a0003", "image", "A01", route="fal:gone-model"),   # renamed route: kept
                               self.ask("a0004", "image", "A01", route="fal:gone-model", done=1)])
        self.assertTrue(got["changed"])
        self.assertEqual(len(got["warnings"]), 2)
        self.assertTrue(any("a0002: takes must be 1 to 4: left out" in w for w in got["warnings"]))
        self.assertTrue(any("a0003" in w and "not in studio/models.toml" in w for w in got["warnings"]))
        d, _ = self.desk.draft_of("films", "reel")
        self.assertEqual((d["edits"]["film"], [a["id"] for a in d["edits"]["asks"]]),
                         ({"note": "keep this"}, ["a0001", "a0003", "a0004"]))
        from studio.webapp import stages
        est = stages.estimate(self.st.record("films", "reel"), d["edits"])
        self.assertEqual({p["id"] for p in est["problems"]}, {"a0001", "a0003"})
        out, said = self.apply(draft=True)
        why = {s["ask"]: s["why"] for s in out["skipped"]}
        self.assertIn("deer has no sheet yet", why["a0001"])
        self.assertIn("'fal:gone-model' is not in studio/models.toml", why["a0003"])
        self.assertEqual(out["requests"], [])

    def test_tagged_shots_are_the_whole_list(self):
        self.draft(asks=[self.ask("a0001", "sheet", "friend", prompt="a scholar in grey")],
                   cast={"friend": {"shots": ["A01", "A05"]}, "deer": {"shots": ["A06"]}, "libai": {"shots": ["A01"]}})
        out, said = self.apply(draft=True, yes=True, render=False)
        self.assertEqual(out["saved"], 2)
        self.assertIn("deer has no reference sheet", " ".join(s["why"] for s in out["skipped"]))
        self.assertIn("A02, A03 stay drawn from Li Bai's sheet", said)
        rec = self.st.record("films", "reel")
        cast = json.loads(rec["records"]["production.json"])["cast"]
        self.assertEqual(cast, {"friend": {"prompt": "a scholar in grey", "shots": ["A01", "A05"]},
                                "libai": {"shots": ["A01"]}})
        self.assertEqual(self.edits_of()["cast"], {"deer": {"shots": ["A06"]}})   # kept until deer has a sheet
        view = {c["id"]: c for c in F.build(rec)["cast"]}
        self.assertEqual(view["friend"]["tagged"], ["A01", "A05"])
        self.assertEqual((view["libai"]["tagged"], view["libai"]["taggedByFilm"]), (["A01", "A02", "A03"], ["A02", "A03"]))
        # the list replaces the one in effect: a shot left out is untagged, an empty list untags them all
        self.draft(cast={"friend": {"shots": ["A05"]}})
        self.apply(draft=True, yes=True, render=False)
        cast = json.loads(self.st.record("films", "reel")["records"]["production.json"])["cast"]
        self.assertEqual(cast["friend"], {"prompt": "a scholar in grey", "shots": ["A05"]})
        self.draft(cast={"friend": {"shots": []}, "libai": {"shots": []}})
        self.apply(draft=True, yes=True, render=False)
        cast = json.loads(self.st.record("films", "reel")["records"]["production.json"])["cast"]
        self.assertEqual(cast, {"friend": {"prompt": "a scholar in grey"}})
        self.assertEqual(self.edits_of()["cast"], {})

    def test_the_takes_index_is_bounded_and_the_experiments_kept_a_while(self):
        from unittest import mock
        from studio.webapp import desk as D
        D._EXPS.clear()
        part = self.desk.takes("films", "reel", records=1)
        self.assertEqual((part["partial"], part["missing"]), (True, 1))
        self.assertEqual({r["film"] for refs in part["slots"].values() for r in refs}, {"reel_alt"})   # newest first
        whole = self.desk.takes("films", "reel")
        self.assertEqual((whole["partial"], whole["missing"]), (False, 0))
        self.assertIs(self.desk.takes("films", "reel"), whole)
        with mock.patch.object(self.st, "history", wraps=self.st.history) as history:
            self.desk.takes("films", "reel")
            self.desk.related("experiments", "reel_alt")
        self.assertEqual([c.args[0] for c in history.call_args_list], ["films", "films"])   # no experiment read again


if __name__ == "__main__":
    unittest.main()
