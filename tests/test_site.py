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


if __name__ == "__main__":
    unittest.main()
