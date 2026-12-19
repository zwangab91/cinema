"""The bucket client and the store (studio/gcs.py, studio/store.py), offline against tests/gcs_fake.py.

    python -m unittest discover -s tests
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gcs_fake import Fake  # noqa: E402
from studio import store as S  # noqa: E402
from studio.gcs import PLACEHOLDER, Bucket, Denied, NotFound, PreconditionFailed, StoreError, load_config  # noqa: E402

KIB = 1024


def md5_b64(data: bytes) -> str:
    return base64.b64encode(hashlib.md5(data).digest()).decode("ascii")


def blob(seed: str, n: int) -> bytes:
    return hashlib.shake_256(seed.encode()).digest(n)


def write(root: str, rel: str, data: bytes | str):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data.encode("utf-8") if isinstance(data, str) else data)


class Base(unittest.TestCase):
    def setUp(self):
        self.fake = Fake().start()
        self.addCleanup(self.fake.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.b = Bucket(self.fake.bucket, token=self.fake.token, base=self.fake.base, backoff=0,
                        chunk=1024 * KIB, small=256 * KIB)

    def uploads(self, name_part: str = ""):
        """The requests that started a write of an object whose name holds name_part."""
        return [(m, p, q) for m, p, q in self.fake.requests if m == "POST" and name_part in q.get("name", "")]


class GcsTest(Base):
    def test_needs_a_token(self):
        with self.assertRaises(Denied) as e:
            Bucket(self.fake.bucket, base=self.fake.base, backoff=0).list("films/")
        self.assertEqual(e.exception.status, 401)
        self.assertIn("scripts/setup_storage.sh", e.exception.message)

    def test_a_proxy_may_add_the_token(self):
        # the session's proxy holds the token; here the stand-in bucket accepts the placeholder it would replace
        self.fake.token = PLACEHOLDER
        b = Bucket(self.fake.bucket, base=self.fake.base, backoff=0)
        self.assertEqual(b.list("films/"), ([], []))
        self.assertEqual([dict(h).get("Authorization") is not None for h in self.fake.auth], [False, True])
        b.upload("films/x/media/a.png", b"a")
        self.assertEqual(self.fake.objects["films/x/media/a.png"]["data"], b"a")
        with self.assertRaises(Denied):
            Bucket(self.fake.bucket, token="another", base=self.fake.base, backoff=0).list("films/")

    def test_small_upload_is_create_only(self):
        data = b"key frame"
        res = self.b.upload("films/x/media/a.png", data, metadata={"sha256": "ab", "n": 3}, md5=md5_b64(data),
                            cache_control="private, max-age=43200, immutable")
        self.assertEqual(res["size"], str(len(data)))
        o = self.fake.objects["films/x/media/a.png"]
        self.assertEqual((o["data"], o["contentType"], o["cacheControl"]),
                         (data, "image/png", "private, max-age=43200, immutable"))
        self.assertEqual(o["metadata"], {"sha256": "ab", "n": "3"})
        self.assertEqual(self.b.read("films/x/media/a.png"), data)
        self.assertEqual(self.b.meta("films/x/media/a.png")["md5Hash"], md5_b64(data))
        self.assertIsNone(self.b.meta("films/x/media/none.png"))
        with self.assertRaises(PreconditionFailed):
            self.b.upload("films/x/media/a.png", b"other bytes")
        self.assertEqual(self.fake.objects["films/x/media/a.png"]["data"], data)

    def test_wrong_md5_is_refused(self):
        with self.assertRaises(StoreError) as e:
            self.b.upload("films/x/media/a.png", b"bytes", md5=md5_b64(b"other"))
        self.assertEqual(e.exception.status, 400)
        self.assertNotIn("films/x/media/a.png", self.fake.objects)
        big = blob("big", 700 * KIB)
        with self.assertRaises(StoreError):
            self.b.upload("films/x/media/big.mp4", big, md5=md5_b64(b"other"))
        self.assertNotIn("films/x/media/big.mp4", self.fake.objects)

    def test_large_upload_goes_in_pieces(self):
        data = blob("clip", 5 * 1024 * KIB + 123)
        path = os.path.join(self.tmp.name, "clip.mp4")
        write(self.tmp.name, "clip.mp4", data)
        seen = []
        res = self.b.upload("films/x/media/clip.mp4", path=path, md5=md5_b64(data), progress=seen.append,
                            metadata={"sha256": "cd"}, cache_control="private")
        self.assertEqual(res["size"], str(len(data)))
        o = self.fake.objects["films/x/media/clip.mp4"]
        self.assertEqual((o["data"], o["metadata"], o["cacheControl"], o["contentType"]),
                         (data, {"sha256": "cd"}, "private", "video/mp4"))
        self.assertEqual(len([r for r in self.fake.requests if r[0] == "PUT"]), 6)
        self.assertEqual(sum(seen), len(data))
        with self.assertRaises(PreconditionFailed):  # the name is taken: found when the last piece lands
            self.b.upload("films/x/media/clip.mp4", path=path)

    def test_large_upload_survives_dead_requests(self):
        data = blob("master", 6 * 1024 * KIB + 77)

        def piece(method, path, params):
            return method == "PUT"

        def start(method, path, params):
            return method == "POST"

        for kind, match in (("503", start), ("drop", piece), ("half", piece), ("503", piece), ("drop", piece)):
            self.fake.fault(kind, match)
        seen = []
        self.b.upload("renders/films/x/out/x.mp4", data, create_only=False, md5=md5_b64(data), progress=seen.append)
        self.assertEqual(self.fake.objects["renders/films/x/out/x.mp4"]["data"], data)
        self.assertEqual(sum(seen), len(data))
        self.assertEqual(self.fake.faults, [])

    def test_a_cut_connection_makes_the_pieces_smaller(self):
        data = blob("long", 6 * 1024 * KIB)
        sizes, once = [], self.b._once

        def spy(method, url, headers=None, body=None, timeout=None):
            if method == "PUT" and body:
                sizes.append(len(body))
            return once(method, url, headers, body, timeout)

        self.b._once = spy
        self.fake.fault("half", lambda m, p, q: m == "PUT")
        self.b.upload("films/x/media/long.mp4", data, md5=md5_b64(data))
        self.assertEqual(self.fake.objects["films/x/media/long.mp4"]["data"], data)
        self.assertEqual(sizes, [1024 * KIB] + [512 * KIB] * 11)  # half of the first piece arrived; the rest in halves

    def test_large_upload_whose_last_reply_is_lost(self):
        data = blob("lost", 3 * 1024 * KIB)
        self.fake.fault("lose-reply", lambda m, p, q: m == "PUT" and len(self.fake.requests) >= 4)
        res = self.b.upload("films/x/media/lost.mp4", data, md5=md5_b64(data))
        self.assertEqual(res["size"], str(len(data)))
        self.assertEqual(self.fake.objects["films/x/media/lost.mp4"]["data"], data)

    def test_large_upload_starts_again_when_its_session_is_lost(self):
        data = blob("again", 3 * 1024 * KIB + 5)
        self.fake.fault("forget", lambda m, p, q: m == "PUT" and len(self.fake.requests) >= 3)
        seen = []
        self.b.upload("films/x/media/again.mp4", data, md5=md5_b64(data), progress=seen.append)
        self.assertEqual(self.fake.objects["films/x/media/again.mp4"]["data"], data)
        self.assertEqual(sum(seen), len(data))
        self.assertEqual(len([r for r in self.fake.requests if r[0] == "POST"]), 2)

    def test_gives_up_on_a_bucket_that_stays_down(self):
        for _ in range(20):
            self.fake.fault("503")
        with self.assertRaises(StoreError) as e:
            self.b.list("films/")
        self.assertEqual(e.exception.status, 502)

    def test_list_reads_every_page(self):
        self.fake.page = 2
        for i in range(7):
            self.b.upload(f"films/f{i}/versions/000001.json", b"{}")
        self.b.upload("films/f0/media/a.png", b"a")
        items, prefixes = self.b.list("films/f0/")
        self.assertEqual([i["name"] for i in items], ["films/f0/media/a.png", "films/f0/versions/000001.json"])
        items, prefixes = self.b.list("films/", delimiter="/")
        self.assertEqual((items, prefixes), ([], [f"films/f{i}/" for i in range(7)]))

    def test_download_in_pieces(self):
        data = blob("down", 3 * 1024 * KIB + 9)
        self.b.upload("renders/films/x/out/x.mp4", data, create_only=False)
        path = os.path.join(self.tmp.name, "got", "x.mp4")
        self.fake.fault("drop", lambda m, p, q: m == "GET" and q.get("alt") == "media")
        self.assertEqual(self.b.download("renders/films/x/out/x.mp4", path), len(data))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), data)
        self.assertEqual(os.listdir(os.path.dirname(path)), ["x.mp4"])
        sha = hashlib.sha256()
        self.b.download("renders/films/x/out/x.mp4", size=len(data), sink=sha.update)
        self.assertEqual(sha.hexdigest(), hashlib.sha256(data).hexdigest())
        old = self.fake.objects["renders/films/x/out/x.mp4"]["generation"]
        self.b.upload("renders/films/x/out/x.mp4", b"a later render", create_only=False)
        with self.assertRaises(NotFound):
            self.b.download("renders/films/x/out/x.mp4", path, generation=old, size=len(data))
        self.b.upload("films/x/media/empty.json", b"")
        self.assertEqual(self.b.download("films/x/media/empty.json", os.path.join(self.tmp.name, "e.json")), 0)

    def test_replaces_only_renders(self):
        self.b.upload("films/x/media/a.png", b"one")
        with self.assertRaises(Denied) as e:
            self.b.upload("films/x/media/a.png", b"two", create_only=False)
        self.assertEqual(e.exception.status, 403)
        self.assertEqual(self.fake.objects["films/x/media/a.png"]["data"], b"one")
        first = self.b.upload("renders/films/x/out/x.mp4", b"one", create_only=False)
        second = self.b.upload("renders/films/x/out/x.mp4", b"two", create_only=False)
        self.assertNotEqual(first["generation"], second["generation"])
        self.assertEqual([o["data"] for o in self.fake.replaced], [b"one"])
        with self.assertRaises(PreconditionFailed):
            self.b.upload("renders/films/x/out/x.mp4", b"three", create_only=False, if_generation=first["generation"])

    def test_settings(self):
        env = {"CINEMA_STORE": '{"project": "p", "bucket": "p-cinema"}'}
        self.assertEqual(load_config(env=env)["bucket"], "p-cinema")
        self.assertIsNone(load_config(os.path.join(self.tmp.name, "none.json"), env={}))
        self.assertIsNone(load_config(env={"CINEMA_STORE": "not json"}))


TIMELINE = json.dumps({"duration": 12.5, "shots": [{"id": "A01"}, {"id": "P08"}]})


class StoreTest(Base):
    def setUp(self):
        super().setUp()
        self.film_dir = os.path.join(self.tmp.name, "repo", "films", "demo")
        self.work = os.path.join(self.tmp.name, "work", "demo")
        self.lines: list[str] = []
        self.st = S.Store(self.b, log=self.lines.append)
        for name, text in (("film.py", "TITLE = '梦'\n"), ("screenplay.md", "# 梦\n"), ("shots.json", "{}"),
                           ("subtitles.srt", "1\n")):
            write(self.film_dir, name, text)
        kept = {"timeline.json": TIMELINE, "stills/prompts.json": '{"A01": "a mountain"}',
                "voice/voice.json": "{}", "score/score.json": "{}", "mix/mix.json": "{}",
                "stills/A01.png": blob("A01", 900), "stills/REF_libai.png": blob("ref", 800),
                "stills/old/A01.png": blob("A01 old", 700), "depth/A01.npz": blob("depth", 300),
                "flow/A01.npy": blob("flow", 400), "voice/raw/u01_t0.wav": blob("raw", 500),
                "voice/parts/1a.wav": blob("part", 450), "score/M1.wav": blob("M1", 600),
                "score/takes/M1_s1.wav": blob("M1", 600), "face/P08.npy": blob("face", 2000),
                "face/P08.json": '{"sig": 1}', "face/P08.jpg": blob("sheet", 100),
                "clips/A01.mp4": blob("clip A01", 700 * KIB), "clips/P08.mp4": blob("clip P08", 3000),
                "mix/mix.wav": blob("mix", 1200), "mix/vo.wav": blob("vo", 1100),
                "out/demo.mp4": blob("film", 2 * 1024 * KIB + 3), "out/Demo_1080p.mp4": blob("delivery", 5000)}
        self.scratch = {"stills/emb/A01.pt": blob("emb", 5000), "stills/ref_sheet.jpg": b"sheet",
                        "face/P08_preview.jpg": b"preview", "face/cand.jpg": b"cand", "face/P08_ab.png": b"ab",
                        "mix/premaster.wav": b"temp", "out/demo_picture.mp4": b"picture", "out/rough.mp4": b"rough",
                        "out/demo_picture_parts/000.mp4": b"part", "notes.txt": b"notes"}
        for rel, data in {**kept, **self.scratch}.items():
            write(self.work, rel, data)
        for rel in (".cache/x", "clips/A01.mp4.part-1234", "stills/x.tmp", "__pycache__/a.pyc"):
            write(self.work, rel, b"never")

    def plan(self, extra=("out/Demo_1080p.mp4",)):
        return S.collect(self.film_dir, self.work, "demo", extra)

    def save(self, what="first cut", **kw):
        return self.st.save("films", "demo", self.plan(), by="tests", what=what, commit="c0ffee" * 6 + "abcd", **kw)

    def names(self, prefix=""):
        return sorted(n for n in self.fake.objects if n.startswith(prefix))

    def test_a_film_saved_under_another_id_keeps_its_cut(self):
        # the edit names the cut after the film's SLUG; the save looked for out/<bucket id>.mp4 and left it out
        write(self.film_dir, "film.py", "TITLE = '梦'\nSLUG = 'demo'\n")
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            self.assertEqual(S.main(["save", "experiments/demo_full_model-x", "--what", "a cut", "--film-dir",
                                     self.film_dir, "--work", self.work], store=self.st), 0)
        rec = self.st.record("experiments", "demo_full_model-x")
        self.assertEqual(sorted(rec["renders"]), ["mix/mix.wav", "mix/vo.wav", "out/demo.mp4"])
        self.assertIn("not saved: out/Demo_1080p.mp4", out.getvalue())  # said, not left out unseen
        self.assertNotIn("demo_picture", out.getvalue())
        self.assertEqual(S.film_slug(self.tmp.name, "fallback"), "fallback")  # no film.py: the id

    def test_plan_sorts_the_work_folder(self):
        p = self.plan()
        self.assertEqual(sorted(p.records), ["film/film.py", "film/screenplay.md", "film/shots.json",
                                             "film/subtitles.srt", "mix/mix.json", "score/score.json",
                                             "stills/prompts.json", "timeline.json", "voice/voice.json"])
        self.assertEqual(sorted(p.files), ["media/clips/A01.mp4", "media/clips/P08.mp4", "media/depth/A01.npz",
                                           "media/face/P08.jpg", "media/face/P08.json", "media/face/P08.npy",
                                           "media/flow/A01.npy", "media/score/M1.wav", "media/score/takes/M1_s1.wav",
                                           "media/stills/A01.png", "media/stills/REF_libai.png",
                                           "media/stills/old/A01.png", "media/voice/parts/1a.wav",
                                           "media/voice/raw/u01_t0.wav"])
        self.assertEqual(sorted(p.renders), ["mix/mix.wav", "mix/vo.wav", "out/Demo_1080p.mp4", "out/demo.mp4"])
        self.assertEqual(sorted(r for r, _ in p.scratch), sorted(self.scratch))
        self.assertEqual(sorted(self.plan(()).renders), ["mix/mix.wav", "mix/vo.wav", "out/demo.mp4"])
        with self.assertRaises(StoreError):
            self.plan(("out/none.mp4",))
        with self.assertRaises(StoreError):
            self.plan(("../elsewhere.mp4",))

    def test_the_journal_of_what_models_were_asked_is_kept(self):
        """docs/MODELS.md: the journal's records are records; what providers returned, and takes set aside, are files."""
        before = self.plan()
        records = {"production.json": '{"production_approved": true}', "stills/accepted.json": "{}",
                   "journal/attempts.json": "{}", "journal/spend.json": "[]", "journal/accepted.json": "{}"}
        files = {"journal/media/video-A01.0123456789abcdef.mp4": blob("as it came", 800),
                 "journal/receipts/ab12.json": '{"amount": 1}', "journal/handoffs/ab12.json": '{"attempt_id": "ab12"}',
                 "journal/conditioning/ab12.mp3": blob("guide", 200), "journal/conditioning/ab12.json": "{}",
                 "journal/answers/cd34.json": '{"candidates": []}', "journal/answers/ef56.sse": "data: {}\n\n",
                 "clips/old/A01.1.mp4": blob("clip before", 600), "voice/raw/old/u01_t0.1.wav": blob("raw before", 300),
                 "score/takes/old/M1_s1.1.wav": blob("M1 before", 300), "stills/old/A01.1.png": blob("frame before", 400)}
        scratch = {"journal/hashes.json": "{}", "journal/requests.json": "{}"}
        for rel, data in {**records, **files, **scratch, "journal/.lock": "", "journal/media/.asset-x1": "half",
                          "journal/answers/.cd34.json.tmp": "half"}.items():
            write(self.work, rel, data)
        p = self.plan()
        self.assertEqual(sorted(set(p.records) - set(before.records)), sorted(records))
        self.assertEqual(sorted(set(p.files) - set(before.files)), sorted("media/" + rel for rel in files))
        self.assertEqual(sorted({r for r, _ in p.scratch} - {r for r, _ in before.scratch}), sorted(scratch))
        self.assertEqual(p.renders, before.renders)

    def test_what_was_done_to_clips_and_the_cast_are_kept(self):
        """The mend's and the restore's notes are records (the journal reads them to accept the clip), and a handoff's
        own folder, voice lines set aside, imported frames, the cast's pictures and mouth curves are files: none of
        them is scratch. Each scratch file a save passes over is named."""
        before = self.plan()
        records = {"clips/mended.json": '{"F04": {"gaps": [11]}}', "clips/restored.json": '{"A07": {"model": "x"}}'}
        files = {"journal/handoffs/lipsync/P07_sync.mp4": blob("sync", 300),
                 "journal/handoffs/stills/C04_edit.png": blob("edit", 200),
                 "voice/parts/old/friend.r7.wav": blob("line before", 250), "stills/imported/D09_f143.png": blob("f", 90),
                 "cast/libai.png": blob("the cast's picture", 400), "clips/P08.lips.npy": blob("mouth", 80)}
        for rel, data in {**records, **files, "clips/.restored.json.tmp": "half"}.items():
            write(self.work, rel, data)
        p = self.plan()
        self.assertEqual(sorted(set(p.records) - set(before.records)), sorted(records))
        self.assertEqual(sorted(set(p.files) - set(before.files)), sorted("media/" + rel for rel in files))
        self.assertEqual({r for r, _ in p.scratch}, {r for r, _ in before.scratch})
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            self.assertEqual(S.main(["save", "films/demo", "--what", "kept", "--film-dir", self.film_dir, "--work",
                                     self.work], store=self.st), 0)
        for rel in self.scratch:
            if rel in S.TEMP or "demo_picture" in rel:
                self.assertNotIn(rel, out.getvalue())  # the edit's and the mix's own intermediates
            else:
                self.assertIn(f"not saved: {rel}", out.getvalue())
        back = os.path.join(self.tmp.name, "back")
        self.st.pull("films", "demo", back)
        for rel, data in {**records, **files}.items():
            with open(os.path.join(back, rel), "rb") as f:
                self.assertEqual(f.read(), data.encode() if isinstance(data, str) else data, rel)

    def test_notes_are_records_and_their_pictures_are_files(self):
        """notes/: what changed and why, and the prompts as sent, readable beside the version; pictures kept as files."""
        before = self.plan()
        notes = {"notes/CHANGES.md": "# v2\n梦游: the lions are gone\n", "notes/prompts.json": '{"C10": "a gate"}',
                 "notes/rounds/v01.md": "first takes\n", "notes/make_patch.py": "PATCH = {}\n"}
        pictures = {"notes/changes.jpg": blob("before and after", 900), "notes/frames.png": blob("sheet", 700)}
        for rel, data in {**notes, **pictures, "notes/raw.bin": blob("other", 50),
                          "notes/half.json": '{"C10": '}.items():
            write(self.work, rel, data)
        p = self.plan()
        self.assertEqual(sorted(set(p.records) - set(before.records)), sorted(notes))
        self.assertEqual(p.records["notes/CHANGES.md"], notes["notes/CHANGES.md"])
        self.assertEqual(sorted(set(p.files) - set(before.files)), sorted("media/" + r for r in pictures))
        self.assertEqual(sorted({r for r, _ in p.scratch} - {r for r, _ in before.scratch}),
                         ["notes/half.json", "notes/raw.bin"])
        n = self.save()
        self.assertEqual(n, 1)
        self.assertIn("films/demo/versions/000001/notes/CHANGES.md", self.fake.objects)
        self.assertIn("films/demo/versions/000001/notes/rounds/v01.md", self.fake.objects)
        self.assertTrue(any(k.startswith("films/demo/media/notes/changes.") for k in self.fake.objects))
        back = os.path.join(self.tmp.name, "back")
        self.st.pull("films", "demo", back)
        for rel, text in notes.items():
            with open(os.path.join(back, rel), encoding="utf-8") as f:
                self.assertEqual(f.read(), text)
        for rel, data in pictures.items():
            with open(os.path.join(back, rel), "rb") as f:
                self.assertEqual(f.read(), data)

    def test_a_half_written_record_waits(self):
        write(self.work, "score/score.json", '{"M1": ')
        self.assertNotIn("score/score.json", self.plan().records)

    def test_first_version(self):
        self.assertEqual(self.save(note="as delivered", session="session_x", link="https://example.test/c"), 1)
        sha = hashlib.sha256(blob("A01", 900)).hexdigest()
        rec = json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"])
        self.assertEqual({k: rec[k] for k in ("format", "area", "film", "version", "parent", "by", "what", "note",
                                              "session", "layout")},
                         {"format": 1, "area": "films", "film": "demo", "version": 1, "parent": None, "by": "tests",
                          "what": "first cut", "note": "as delivered", "session": "session_x", "layout": "work"})
        self.assertEqual(rec["records"]["film/film.py"], "TITLE = '梦'\n")
        self.assertEqual(rec["records"]["timeline.json"], TIMELINE)
        e = rec["files"]["media/stills/A01.png"]
        self.assertEqual((e["object"], e["bytes"], e["sha256"], e["md5"]),
                         (f"films/demo/media/stills/A01.{sha[:8]}.png", 900, sha, md5_b64(blob("A01", 900))))
        o = self.fake.objects[e["object"]]
        self.assertEqual((o["data"], o["cacheControl"], o["metadata"], str(o["generation"])),
                         (blob("A01", 900), S.MEDIA_CACHE, {"sha256": sha}, e["generation"]))
        self.assertEqual(rec["renders"]["out/demo.mp4"]["object"], "renders/films/demo/out/demo.mp4")
        self.assertEqual(self.fake.objects["renders/films/demo/out/demo.mp4"]["data"], blob("film", 2 * 1024 * KIB + 3))
        self.assertIsNone(self.fake.objects["renders/films/demo/out/demo.mp4"]["cacheControl"])
        self.assertEqual(len(rec["files"]), 14)
        self.assertEqual(len(self.names("films/demo/media/")), 14)  # a cue and the take it was picked from hold the
        self.assertEqual(rec["files"]["media/score/M1.wav"]["sha256"],  # same bytes: each keeps its own name
                         rec["files"]["media/score/takes/M1_s1.wav"]["sha256"])
        self.assertEqual(self.names("renders/"), ["renders/films/demo/mix/mix.wav", "renders/films/demo/mix/vo.wav",
                                                  "renders/films/demo/out/Demo_1080p.mp4",
                                                  "renders/films/demo/out/demo.mp4"])
        meta = self.fake.objects["films/demo/versions/000001.json"]["metadata"]
        self.assertEqual({k: meta[k] for k in ("by", "what", "note", "commit", "files", "renders", "shots", "seconds",
                                               "session")},
                         {"by": "tests", "what": "first cut", "note": "as delivered", "commit": "c0ffeec0ffee",
                          "files": "14", "renders": "4", "shots": "2", "seconds": "12.5", "session": "session_x"})
        self.assertEqual(int(meta["bytes"]), sum(e["bytes"] for k in ("files", "renders") for e in rec[k].values()))
        # nothing that is scratch reached the bucket, nothing was deleted, and only renders were written without
        # the create-only precondition
        self.assertFalse([n for n in self.fake.objects if "emb" in n or "preview" in n or "premaster" in n
                          or "picture" in n or "rough" in n])
        self.assertFalse([r for r in self.fake.requests if r[0] == "DELETE"])
        for _, _, q in self.uploads():
            self.assertEqual(q.get("ifGenerationMatch") == "0", not q["name"].startswith("renders/"), q["name"])
        self.assertEqual(self.st.films(), ["demo"])
        self.assertEqual([(h["version"], h["what"]) for h in self.st.history("films", "demo")], [(1, "first cut")])

    def test_records_are_also_plain_files_beside_the_version(self):
        self.assertEqual(self.save(), 1)
        plain = self.names("films/demo/versions/000001/")
        self.assertEqual(plain, [f"films/demo/versions/000001/{k}" for k in sorted(self.plan().records)])
        o = self.fake.objects["films/demo/versions/000001/film/film.py"]
        self.assertEqual((o["data"].decode("utf-8"), o["contentType"]), ("TITLE = '梦'\n", "text/plain; charset=utf-8"))
        self.assertEqual(self.fake.objects["films/demo/versions/000001/timeline.json"]["contentType"],
                         "application/json; charset=utf-8")
        self.assertEqual(o["metadata"]["copyOf"], "films/demo/versions/000001.json")
        self.assertEqual([h["version"] for h in self.st.history("films", "demo")], [1])  # they are not versions
        self.assertEqual(self.st.readable("films", "demo", 1), [])  # there already: nothing is written twice
        self.assertEqual(self.st.verify("films", "demo", plan=self.plan()), [])

    def test_a_save_that_stopped_before_its_plain_copies_is_completed(self):
        self.fake.fault("503", lambda m, p, q: m == "POST" and "versions/000001/" in q.get("name", ""))
        self.st.b.retries = 1
        with self.assertRaises(StoreError):  # the version is written; the bucket goes away before the plain copies
            self.save()
        self.st.b.retries = 6
        self.fake.faults.clear()
        self.assertEqual(self.names("films/demo/versions/"), ["films/demo/versions/000001.json"])
        self.assertTrue(any("plain copy" in p and "missing" in p for p in self.st.verify("films", "demo")))
        self.assertIsNone(self.save())  # nothing new: no second version, and the copies are completed
        self.assertEqual(len(self.names("films/demo/versions/000001/")), 9)
        self.assertEqual(self.st.verify("films", "demo", plan=self.plan()), [])
        self.fake.objects["films/demo/versions/000001/film/film.py"]["data"] = b"other"
        self.fake.objects["films/demo/versions/000001/film/film.py"]["md5Hash"] = md5_b64(b"other")
        self.assertTrue(any("differs from the record" in p for p in self.st.verify("films", "demo")))
        with self.assertRaises(StoreError):  # a name that holds other bytes is never overwritten
            self.st.readable("films", "demo", 1)

    def test_nothing_new_saves_nothing(self):
        self.save()
        before, asked = dict(self.fake.objects), len(self.uploads())
        self.assertIsNone(self.save(what="again"))
        self.assertEqual((self.fake.objects, len(self.uploads())), (before, asked))
        self.assertEqual(self.save(what="again", force=True), 2)

    def test_second_version_uploads_only_what_changed(self):
        self.save()
        first = json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"])
        write(self.work, "clips/P08.mp4", blob("clip P08, acted", 3100))
        write(self.work, "out/demo.mp4", blob("film 2", 2 * 1024 * KIB + 9))
        write(self.film_dir, "film.py", "TITLE = '梦游'\n")
        write(self.work, "face/A01.npy", blob("face A01", 1000))
        asked = len(self.uploads())
        self.assertEqual(self.save(what="P08 acts"), 2)
        rec = json.loads(self.fake.objects["films/demo/versions/000002.json"]["data"])
        self.assertEqual(rec["parent"], {"area": "films", "film": "demo", "version": 1})
        new = [q["name"] for _, _, q in self.uploads()[asked:]]
        plain = [n for n in new if n.startswith("films/demo/versions/000002/")]  # the records as plain files
        self.assertEqual(len(plain), 9)
        sha = hashlib.sha256(blob("clip P08, acted", 3100)).hexdigest()
        self.assertEqual(sorted(set(new) - set(plain)),
                         sorted([f"films/demo/media/clips/P08.{sha[:8]}.mp4",
                                 rec["files"]["media/face/A01.npy"]["object"],
                                 "renders/films/demo/out/demo.mp4", "films/demo/versions/000002.json"]))
        self.assertEqual(rec["files"]["media/clips/A01.mp4"], first["files"]["media/clips/A01.mp4"])
        self.assertEqual(rec["renders"]["mix/mix.wav"], first["renders"]["mix/mix.wav"])
        self.assertNotEqual(rec["renders"]["out/demo.mp4"]["generation"], first["renders"]["out/demo.mp4"]["generation"])
        self.assertEqual(rec["records"]["film/film.py"], "TITLE = '梦游'\n")
        # the first version's clip is still there, under its own name, and its record is unchanged
        old = first["files"]["media/clips/P08.mp4"]["object"]
        self.assertEqual(self.fake.objects[old]["data"], blob("clip P08", 3000))
        self.assertEqual(json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"]), first)
        self.assertEqual([o["name"] for o in self.fake.replaced], ["renders/films/demo/out/demo.mp4"])

    def test_an_earlier_cut_kept_beside_the_latest(self):
        self.assertEqual(self.save(keep_renders=True), 1)
        first = json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"])
        sha = hashlib.sha256(blob("film", 2 * 1024 * KIB + 3)).hexdigest()
        self.assertEqual(first["renders"]["out/demo.mp4"]["object"], f"renders/films/demo/out/demo.{sha[:8]}.mp4")
        self.assertNotIn("renders/films/demo/out/demo.mp4", self.fake.objects)
        write(self.work, "out/demo.mp4", blob("film 2", 2 * 1024 * KIB + 9))
        self.assertEqual(self.save(what="second cut"), 2)
        self.assertEqual(self.fake.objects["renders/films/demo/out/demo.mp4"]["data"], blob("film 2", 2 * 1024 * KIB + 9))
        self.assertEqual(self.fake.objects[f"renders/films/demo/out/demo.{sha[:8]}.mp4"]["data"],
                         blob("film", 2 * 1024 * KIB + 3))
        self.assertEqual(self.fake.replaced, [])
        self.assertEqual(self.st.verify("films", "demo", 1, download=True), [])
        self.assertEqual(self.st.verify("films", "demo", 2, download=True), [])

    def test_a_save_that_was_cut_short_carries_on(self):
        for _ in range(40):  # the bucket goes away while the film's large clip is going up
            self.fake.fault("503", lambda m, p, q: m == "PUT")
        with self.assertRaises(StoreError):
            self.save()
        self.fake.faults.clear()
        self.assertEqual(self.names("films/demo/versions/"), [])  # no version points at files that are not there
        there = set(self.names("films/demo/media/"))
        self.assertTrue(there)
        asked = len(self.uploads())
        self.assertEqual(self.save(), 1)
        again = [q["name"] for _, _, q in self.uploads()[asked:]]
        self.assertFalse(there & set(again))
        self.assertEqual(self.st.verify("films", "demo", download=True, plan=self.plan()), [])

    def test_a_render_that_arrived_before_the_stop_is_not_sent_again(self):
        self.fake.fault("503", lambda m, p, q: m == "POST" and "versions/" in q.get("name", ""))
        self.st.b.retries = 1  # the bucket goes away just as the version is to be written
        with self.assertRaises(StoreError):
            self.save()
        self.st.b.retries = 6
        self.assertEqual(self.names("films/demo/versions/"), [])
        self.assertEqual(len(self.names("renders/films/demo/")), 4)
        asked = len(self.uploads())
        self.assertEqual(self.save(), 1)
        again = [q["name"] for _, _, q in self.uploads()[asked:]]  # the version and its records as plain files
        self.assertEqual([n for n in again if not n.startswith("films/demo/versions/000001/")],
                         ["films/demo/versions/000001.json"])
        self.assertEqual(self.fake.replaced, [])
        self.assertEqual(self.st.verify("films", "demo", download=True, plan=self.plan()), [])
        write(self.work, "out/demo.mp4", blob("a new cut", 9000))  # a render that did change replaces the latest
        self.assertEqual(self.save("second"), 2)
        self.assertEqual([o["name"] for o in self.fake.replaced], ["renders/films/demo/out/demo.mp4"])

    def test_a_name_taken_by_other_bytes_is_never_overwritten(self):
        sha = hashlib.sha256(blob("A01", 900)).hexdigest()
        self.fake.put(f"films/demo/media/stills/A01.{sha[:8]}.png", b"something else")
        with self.assertRaises(StoreError) as e:
            self.save()
        self.assertIn("not overwriting", e.exception.message)
        self.assertEqual(self.fake.objects[f"films/demo/media/stills/A01.{sha[:8]}.png"]["data"], b"something else")
        self.assertEqual(self.names("films/demo/versions/"), [])

    def test_two_saves_cannot_both_become_one_version(self):
        def someone_else():
            self.fake.put("films/demo/versions/000001.json", b'{"version": 1}', {"metadata": {"saveId": "theirs"}})

        self.fake.fault(someone_else, lambda m, p, q: m == "POST" and "versions/" in q.get("name", ""))
        self.assertEqual(self.save(), 2)
        self.assertEqual(self.fake.objects["films/demo/versions/000001.json"]["data"], b'{"version": 1}')
        rec = json.loads(self.fake.objects["films/demo/versions/000002.json"]["data"])
        self.assertEqual((rec["version"], rec["parent"]), (2, {"area": "films", "film": "demo", "version": 1}))

    def test_a_version_whose_reply_was_lost_is_written_once(self):
        self.fake.fault("lose-reply", lambda m, p, q: m == "POST" and "versions/" in q.get("name", ""))
        self.assertEqual(self.save(), 1)
        self.assertEqual([n for n in self.names("films/demo/versions/") if n.count("/") == 3],
                         ["films/demo/versions/000001.json"])

    def test_dry_run_writes_nothing(self):
        self.assertIsNone(self.save(dry_run=True))
        self.assertEqual(self.fake.objects, {})
        self.assertFalse([r for r in self.fake.requests if r[0] != "GET"])

    def test_pull_writes_a_version_back(self):
        self.save()
        write(self.work, "clips/P08.mp4", blob("clip P08, acted", 3100))
        write(self.work, "out/demo.mp4", blob("film 2", 2 * 1024 * KIB + 9))
        self.save(what="P08 acts")
        work, film_dir = os.path.join(self.tmp.name, "pulled"), os.path.join(self.tmp.name, "pulled-film")
        rec = self.st.pull("films", "demo", work, 1, film_dir=film_dir)
        self.assertEqual(rec["version"], 1)
        got = S.collect(film_dir, work, "demo")
        first = json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"])
        self.assertEqual(got.records, first["records"])
        self.assertEqual({k: S.hash_file(p)[0] for k, p in got.files.items()},
                         {k: e["sha256"] for k, e in first["files"].items()})
        self.assertEqual(got.renders, {})
        with open(os.path.join(work, "clips", "P08.mp4"), "rb") as f:
            self.assertEqual(f.read(), blob("clip P08", 3000))
        self.assertEqual(os.path.getmtime(os.path.join(work, "clips", "P08.mp4")),
                         first["files"]["media/clips/P08.mp4"]["mtime"])
        # the latest, with its renders, over the same folder: only what differs comes down
        asked = len(self.fake.requests)
        self.st.pull("films", "demo", work, renders=True)
        media = [q for m, p, q in self.fake.requests[asked:] if q.get("alt") == "media" and "/versions/" not in p]
        self.assertEqual(len(media), 1 + 4 + 2)  # the changed clip; four renders, the film in three pieces
        with open(os.path.join(work, "out", "demo.mp4"), "rb") as f:
            self.assertEqual(f.read(), blob("film 2", 2 * 1024 * KIB + 9))
        # the first version's film was replaced by the second's: said, not fatal
        self.lines.clear()
        self.st.pull("films", "demo", os.path.join(self.tmp.name, "pulled-1"), 1, renders=True)
        self.assertTrue(any("out/demo.mp4" in line and "replaced" in line for line in self.lines))
        self.assertIsNone(self.st.pull("films", "none", work))

    def test_verify_finds_what_is_wrong(self):
        self.save()
        self.assertEqual(self.st.verify("films", "demo", download=True, plan=self.plan()), [])
        rec = json.loads(self.fake.objects["films/demo/versions/000001.json"]["data"])
        clip, still = rec["files"]["media/clips/P08.mp4"]["object"], rec["files"]["media/stills/A01.png"]["object"]
        self.fake.objects[clip]["data"] = blob("rot", 3000)  # the listing still shows the old MD5: only reading tells
        self.assertEqual(self.st.verify("films", "demo"), [])
        self.assertEqual(self.st.verify("films", "demo", download=True),
                         [f"media/clips/P08.mp4: {clip} does not match its record (SHA-256)"])
        del self.fake.objects[clip]
        del self.fake.objects[still]
        self.assertEqual(self.st.verify("films", "demo"), [f"media/clips/P08.mp4: {clip} is missing",
                                                         f"media/stills/A01.png: {still} is missing"])
        self.fake.objects[clip] = dict(self.fake.objects[rec["files"]["media/clips/A01.mp4"]["object"]], name=clip)
        self.assertIn("bytes, the record says 3000", self.st.verify("films", "demo")[0])
        self.b.upload("renders/films/demo/out/demo.mp4", b"a later render", create_only=False)
        self.assertTrue(any("replaced since this version" in p for p in self.st.verify("films", "demo")))
        write(self.work, "clips/A01.mp4", blob("changed on disk", 500))
        write(self.work, "clips/B01.mp4", b"new on disk")
        os.remove(os.path.join(self.work, "depth", "A01.npz"))
        local = self.st.verify("films", "demo", plan=self.plan())
        for line in ("media/clips/A01.mp4: differs from the file on disk", "media/clips/B01.mp4: on disk, not in the "
                     "version", "media/depth/A01.npz: in the version, not on disk"):
            self.assertIn(line, local)
        self.assertEqual(self.st.verify("films", "none"), ["films/none has no versions"])

    def test_an_experiment_from_a_plain_folder(self):
        self.save()
        film = self.st.record("films", "demo")
        exp = os.path.join(self.tmp.name, "exp")
        write(exp, "notes.md", "# what was tried\n")
        write(exp, "prompts.json", '{"P08": "he laughs"}')
        write(exp, "media/P08.mp4", blob("video model", 4000))
        write(exp, "media/stills/A01.png", blob("A01", 900))  # the film's own key frame, by another path
        write(exp, "sheet.jpg", b"contact sheet")
        plan = S.collect_folder(exp)
        self.assertEqual((sorted(plan.records), sorted(plan.files), sorted(plan.renders)),
                         (["notes.md", "prompts.json"], ["media/P08.mp4", "media/stills/A01.png"], ["sheet.jpg"]))
        n = self.st.save("experiments", "demo_video_model", plan, by="tests", what="a video model", start=film)
        self.assertEqual(n, 1)
        rec = self.st.record("experiments", "demo_video_model")
        self.assertEqual((rec["parent"], rec["layout"]), ({"area": "films", "film": "demo", "version": 1}, "folder"))
        sha = hashlib.sha256(blob("video model", 4000)).hexdigest()
        self.assertEqual(rec["files"]["media/P08.mp4"]["object"], f"experiments/demo_video_model/media/P08.{sha[:8]}.mp4")
        self.assertEqual(rec["files"]["media/stills/A01.png"], film["files"]["media/stills/A01.png"])
        self.assertEqual(rec["renders"]["sheet.jpg"]["object"], "renders/experiments/demo_video_model/sheet.jpg")
        self.assertEqual(self.st.films("experiments"), ["demo_video_model"])
        self.assertEqual(self.st.verify("experiments", "demo_video_model", download=True), [])
        back = os.path.join(self.tmp.name, "exp-back")
        self.st.pull("experiments", "demo_video_model", back, renders=True)
        self.assertEqual({k: S.hash_file(p)[0] for k, p in S.collect_folder(back).paths().items()},
                         {k: S.hash_file(p)[0] for k, p in plan.paths().items()})
        self.assertEqual(S.collect_folder(back).records, plan.records)

    def test_a_folder_added_to_the_latest_version(self):
        exp = os.path.join(self.tmp.name, "rec1")
        write(exp, "notes.md", "# round 1\n")
        write(exp, "round1/log.txt", b"first round")
        write(exp, "round1/frame.jpg", blob("frame", 700))
        write(exp, "sheet.jpg", b"contact sheet")
        self.assertEqual(self.st.save("experiments", "demo_record", S.collect_folder(exp), by="tests", what="one"), 1)
        one = self.st.record("experiments", "demo_record")
        new = os.path.join(self.tmp.name, "rec2")   # only what is new: round 2, and the notes grown
        write(new, "notes.md", "# round 1\n# round 2\n")
        write(new, "round2/log.txt", b"second round")
        write(new, "round1/frame.jpg", blob("frame, corrected", 700))
        with self.assertRaises(StoreError):          # nothing to add to
            self.st.save("experiments", "demo_none", S.collect_folder(new), by="tests", what="x", add=True)
        self.assertEqual(self.st.save("experiments", "demo_record", S.collect_folder(new), by="tests", what="two",
                                      add=True), 2)
        two = self.st.record("experiments", "demo_record")
        self.assertEqual(sorted(two["files"]), ["round1/frame.jpg", "round1/log.txt", "round2/log.txt"])
        self.assertEqual(two["files"]["round1/log.txt"], one["files"]["round1/log.txt"])     # kept, not sent again
        self.assertNotEqual(two["files"]["round1/frame.jpg"], one["files"]["round1/frame.jpg"])  # the folder's wins
        self.assertEqual(two["records"]["notes.md"], "# round 1\n# round 2\n")
        self.assertEqual(two["renders"]["sheet.jpg"], one["renders"]["sheet.jpg"])
        self.assertEqual(self.st.verify("experiments", "demo_record", download=True), [])
        self.assertIsNone(self.st.save("experiments", "demo_record", S.collect_folder(new), by="tests", what="same",
                                       add=True))   # nothing new: no version
        back = os.path.join(self.tmp.name, "rec-back")
        self.st.pull("experiments", "demo_record", back, renders=True)
        self.assertEqual(sorted(S.collect_folder(back).paths()), ["round1/frame.jpg", "round1/log.txt",
                                                                  "round2/log.txt", "sheet.jpg"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = S.main(["save", "experiments/demo_record", "--work", self.work, "--add", "--what", "x"], store=self.st)
        self.assertEqual(code, 2)
        self.assertIn("give --folder", out.getvalue())

    def test_names(self):
        self.assertEqual(S.parse_ref("films/tianmu@2"), ("films", "tianmu", 2))
        self.assertEqual(S.parse_ref("tianmu"), ("films", "tianmu", None))
        self.assertEqual(S.content_object("films/t", "media/clips/A01.mp4", "1a2b3c4d5e"), "films/t/media/clips/A01.1a2b3c4d.mp4")
        self.assertEqual(S.render_object("films", "t", "out/t.mp4"), "renders/films/t/out/t.mp4")
        self.assertEqual(S.version_object("films", "t", 7), "films/t/versions/000007.json")
        for bad in ("films/../x", "elsewhere/x", "films/x@two", "films/a b"):
            with self.assertRaises(StoreError):
                S.parse_ref(bad)
        for bad in ("../x", "/x", "a/../b", ""):
            with self.assertRaises(StoreError):
                S.safe_rel(bad)

    def test_command_line(self):
        def run(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = S.main(list(argv), store=self.st)
            return code, out.getvalue()

        src = ["--work", self.work, "--film-dir", self.film_dir, "--render", "out/Demo_1080p.mp4"]
        manifest = os.path.join(self.tmp.name, "manifest.json")
        code, out = run("plan", "films/demo", *src, "--manifest", manifest)
        self.assertEqual(code, 0)
        self.assertIn("not saved: scratch (10", out)
        with open(manifest, encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual((len(m["objects"]), len(m["records"]), len(m["notSaved"])), (18, 9, 10))
        self.assertEqual(self.fake.requests, [])  # a plan needs no access
        self.assertEqual(run("save", "films/demo", *src, "--what", "first cut", "--by", "tests")[0], 0)
        self.assertEqual({o["object"] for o in m["objects"]},
                         {n for n in self.fake.objects if "/versions/" not in n})
        self.assertEqual({o["object"]: o["md5"] for o in m["objects"]},
                         {n: o["md5Hash"] for n, o in self.fake.objects.items() if "/versions/" not in n})
        self.assertEqual(run("save", "films/demo", *src, "--what", "again")[0], 3)
        code, out = run("history", "films/demo")
        self.assertIn("@1", out)
        self.assertIn("first cut", out)
        code, out = run("show", "films/demo@1", "--files")
        self.assertIn('"what": "first cut"', out)
        self.assertIn("renders/films/demo/out/demo.mp4", out)
        self.assertIn("films/demo@1", run("films")[1])
        code, out = run("verify", "films/demo", *src, "--download", "--local")
        self.assertEqual(code, 0, out)
        self.assertIn("byte for byte, and matches the files on disk", out)
        back = os.path.join(self.tmp.name, "back")
        self.assertEqual(run("pull", "films/demo@1", "--work", back, "--renders")[0], 0)
        self.assertTrue(os.path.isfile(os.path.join(back, "out", "demo.mp4")))
        code, out = run("bucket")
        self.assertEqual(code, 0, out)
        for line in ("gs://test-bucket  us-east1", "public access prevention: enforced", "uniform bucket-level access: on",
                     "Autoclass: on, down to ARCHIVE", "soft delete: 30 days", "deletion rules: 0", "films/demo@1"):
            self.assertIn(line, out)
        self.assertEqual(run("show", "films/none")[0], 2)
        self.assertEqual(run("save", "films/demo", *src, "--what", "x", "--from", "films/none@1")[0], 2)


if __name__ == "__main__":
    unittest.main()
