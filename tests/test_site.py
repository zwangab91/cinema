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
        self.assertIsNone(a.role(f"{COOKIE}={tok[:-1]}0"))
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
        self.assertTrue(cast["libai"]["sheet"]["url"].startswith("/api/media/films/reel/media/stills/REF_libai."))
        self.assertIn("poet of the Tang dynasty", cast["libai"]["description"])
        self.assertEqual(cast["libai"]["lines"], ["u01", "u02", "libai_intro"])
        self.assertIsNone(cast["friend"]["sheet"])
        style = {b["id"]: b for b in v["style"]}
        self.assertEqual(style["STYLE_VIDEO"]["source"], "film")
        self.assertEqual(style["LEAD"]["source"], "code")
        self.assertIn("neutral", style["GRADES"]["text"])
        routes = {r["id"]: r for r in v["routes"]}
        self.assertEqual(len(routes), 20)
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
        self.assertEqual([a["id"] for a in e["asks"]], ["a1b2c3d4"])     # bad id, wrong kind of route, no prompt, twice
        self.assertEqual(F.clean_edits({"format": 1, "shots": {"A01": {"note": "n"}}})["asks"], [])
        probs = F.ask_problems({"asks": [ask, dict(ask, takes=5), dict(ask, route="nope")]})
        self.assertTrue(any("takes must be 1 to 4" in p for p in probs) and any("not a speech route" in p for p in probs))
        self.assertTrue(any("two asks have this id" in p for p in probs))
        s = F.edits_summary(e)
        self.assertEqual((s["picks"], s["asks"], s["levels"], s["tags"]), (2, 1, 1, 1))
        self.assertEqual(F.describe_edits(e), "Notes on 1 shot, 2 notes on lines, cues, characters or the look, 1 to fix, "
                                              "2 picks, 1 cue level, shots tagged for 1 character, 1 ask to run")
        self.assertEqual(changes({}, e), "note on A01, u01 · verdict on u01 (fix) · take picked for A01, u01 · level of M1 · "
                                         "shots tagged for friend · 1 ask added · a note on the look")
        self.assertTrue(F.has_edits({"asks": [ask]}))
        self.assertFalse(F.has_edits({"format": 2, "voice": {}}))
        desk = Desk(self.st)
        with self.assertRaises(BadSave) as caught:
            desk.save("films", "reel", {"edits": {"asks": [dict(ask, route="nope")]}})
        self.assertEqual(caught.exception.status, 400)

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


class RunTest(unittest.TestCase):
    """Running asks and picks: python -m studio.webapp apply (a dry run, picks end to end, the spending path with
    studio.produce stood in for) and the local server's run endpoint."""

    def setUp(self):
        self.st, self.fake = reel_store()
        self.addCleanup(self.fake.stop)
        self.tmp = tempfile.mkdtemp(prefix="runs-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.desk = Desk(self.st)
        self.calls = []

    def draft(self, **edits):
        self.desk.save("films", "reel", {"edits": edits, "base": 1})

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
            self.assertIn("--draft --work " + str(app.runs.work), got["runs"]["command"])
            code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 3})
            self.assertEqual((code, got["state"], got["estimate"]["total"]), (200, "running", 0.06))
            self.assertEqual(started[0], ["-m", "studio.webapp", "apply", "films/reel", "--draft", "--work",
                                          str(app.runs.work), "--budget", "3"])
            code, got = site.post("/api/run/films/reel", {"dryRun": False})
            self.assertEqual((code, got.get("running")), (409, True))
            proc.code = 0
            code, got = site.get("/api/run/films/reel")
            self.assertEqual((got["state"], got["exit"], got["log"][-1]), ("done", 0, "expected to cost: 0.06 fal_usd"))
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


if __name__ == "__main__":
    unittest.main()
