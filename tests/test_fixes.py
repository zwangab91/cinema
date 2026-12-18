"""A film's fixes kept as data (studio.fixes): laid over the film at every load, refused when they no longer fit,
kept by round with an old copy, saved with the film, and enough on their own for a pulled version to load.

The film is tests/demo_film.py; the bucket is the offline fake (tests/gcs_fake.py).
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

from studio import fixes, load_film  # noqa: E402
from studio import store as S  # noqa: E402
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent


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
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(self.root / "work"),
                                           "CINEMA_MODELS": str(self.root / "models")})
        env.start()
        self.addCleanup(env.stop)

    def shot(self, film, sid):
        return next(s for s in film.all_shots() if s["id"] == sid)

    def write(self, data):
        (self.film_dir / "fixes.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class Fixes(Base):
    def test_fixes_are_laid_over_the_film_in_order_set_append_replace(self):
        base = load_film(self.film_dir)
        d = fixes.empty()
        d["shots"]["A01"] = {"set": {"clip_in": 12, "flip": True, "card": ["两年后", "Two years later"]},
                             "append": {"video": "No subtitles."},
                             "replace": {"video": [["subtitles", "captions"]], "still": [["misty", "calm"]]}}
        d["globals"]["STILL_LEAD"] = "A film still."
        d["merge"]["RETOUCH"] = {"A02": "no hat"}
        self.write(d)
        film = load_film(self.film_dir)
        a01 = self.shot(film, "A01")
        self.assertEqual(a01["clip_in"], 12)
        self.assertTrue(a01["flip"])
        self.assertEqual(a01["card"], ("两年后", "Two years later"))      # a tuple, as the film writes cards
        self.assertTrue(a01["video"].endswith("No captions."))              # the append, then the replacement
        self.assertEqual(a01["still"], self.shot(base, "A01")["still"].replace("misty", "calm"))
        self.assertEqual(film.STILL_LEAD, "A film still.")
        self.assertEqual(film.RETOUCH, {"A02": "no hat"})
        self.assertEqual(self.shot(load_film(self.film_dir, fixes=False), "A01")["still"], self.shot(base, "A01")["still"])

    def test_a_fix_that_no_longer_fits_stops_the_load(self):
        for bad, said in (({"shots": {"A01": {"replace": {"still": [["not there", "x"]]}}}}, "no longer holds"),
                          ({"shots": {"Z99": {"set": {"flip": True}}}}, "no shot Z99"),
                          ({"shots": {"A01": {"set": {"colour": "red"}}}}, "no field 'colour'"),
                          ({"cues": {"M99": {"set": {"tail": 1}}}}, "no cue M99"),
                          ({"globals": {"lower": 1}}, "not a film-wide name")):
            d = fixes.empty()
            for k, v in bad.items():
                d[k].update(v)
            self.write(d)
            with self.assertRaises(FilmError) as e:
                load_film(self.film_dir)
            self.assertIn(said, str(e.exception))

    def test_cues_are_changed_and_added(self):
        cues = load_film(self.film_dir).CUES
        first = cues[0]["id"]
        new = dict(cues[0], id="M1b")
        d = fixes.empty()
        d["cues"][first] = {"set": {"tail": 3.0}}
        d["new_cues"].append({"after": first, "cue": new})
        self.write(d)
        film = load_film(self.film_dir)
        self.assertEqual([c["id"] for c in film.CUES][:2], [first, "M1b"])
        self.assertEqual(film.CUES[0]["tail"], 3.0)

    def test_the_command_line_keeps_the_old_copy_and_the_log(self):
        code, out = quiet(fixes.main, ["shot", str(self.film_dir), "A01", "--round", "8", "--by", "owner",
                                       "--note", "owner: 'trim the first half second'", "--set", "clip_in=12",
                                       "--replace", "still", "misty", "calm"])
        self.assertEqual(code, 0, out)
        old = self.work / "notes" / "old" / "fixes.r8pre.json"
        self.assertEqual(json.loads(old.read_text())["shots"], {})          # as it was before round 8: empty
        code, out = quiet(fixes.main, ["shot", str(self.film_dir), "A02", "--round", "8", "--by", "agent",
                                       "--note", "second fix of the round", "--append", "video", "Static."])
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(old.read_text())["shots"], {})          # kept once per round
        data = fixes.read(self.film_dir)
        self.assertEqual([e["target"] for e in data["log"]], ["shot:A01", "shot:A02"])
        self.assertEqual(data["log"][0]["change"]["after"]["set"], {"clip_in": 12})
        self.assertEqual(self.shot(load_film(self.film_dir), "A01")["clip_in"], 12)
        # a fix that would not fit is refused and nothing is written
        code, out = quiet(fixes.main, ["shot", str(self.film_dir), "A01", "--round", "9", "--by", "agent",
                                       "--note", "x", "--replace", "still", "no such words", "y"])
        self.assertEqual(code, 2)
        self.assertIn("no longer holds", out)
        self.assertEqual(len(fixes.read(self.film_dir)["log"]), 2)
        self.assertFalse((self.work / "notes" / "old" / "fixes.r9pre.json").exists())
        code, out = quiet(fixes.main, ["show", str(self.film_dir)])
        self.assertIn("clip_in: None -> 12", out)
        self.assertIn("round 8: 2 changes", out)

    def test_site_overlays(self):
        d = fixes.empty()
        d["globals"]["LIBAI"] = "new words"
        d["merge"]["GLOSS"] = {"x": ["甲", "a"]}
        d["shots"]["A01"] = {"set": {"libai": True}, "replace": {"still": [["sea", "lake"]]}}
        env = fixes.overlay_constants({"LIBAI": "old", "GLOSS": {"y": ("乙", "b")}}, d)
        self.assertEqual(env["LIBAI"], "new words")
        self.assertEqual(set(env["GLOSS"]), {"x", "y"})
        calls = fixes.overlay_shot_calls({"A01": {"still": "a misty sea"}}, d)
        self.assertEqual(calls["A01"], {"still": "a misty lake", "libai": True})


class FilmRecords(Base):
    """Gaps 1 and 2 of reference/14: a version holds every file its film.py reads, loads alone, and carries its
    exports as the film loads."""

    def test_every_text_file_of_the_film_folder_is_a_record(self):
        (self.film_dir / "fixes.json").write_text(json.dumps(fixes.empty()))
        (self.film_dir / "notes.md").write_text("why")
        (self.film_dir / "film.py.tmp").write_text("x")
        names = S.film_records(str(self.film_dir))
        self.assertEqual(names[0], "film.py")
        self.assertIn("fixes.json", names)
        self.assertIn("notes.md", names)
        self.assertNotIn("film.py.tmp", names)

    def test_a_film_that_reads_a_side_file_it_does_not_keep_is_refused(self):
        text = (self.film_dir / "film.py").read_text()
        (self.film_dir / "film.py").write_text(
            text + "\nimport json as _j, pathlib as _p\n_R = _j.loads((_p.Path(__file__).with_name('retake.bin'))"
                   ".read_text())\n")
        (self.film_dir / "retake.bin").write_text("{}")     # read by film.py, but not a text record
        load_film(self.film_dir)                            # loads here ...
        with self.assertRaises(S.StoreError) as e:          # ... but not from its records alone
            S.refresh_film(str(self.film_dir), str(self.work), log=lambda *a: None)
        self.assertIn("does not load from its own records alone", e.exception.message)

    def test_save_makes_the_exports_again_from_the_film_as_loaded(self):
        d = fixes.empty()
        d["shots"]["A01"] = {"replace": {"still": [["misty", "calm"]]}}
        self.write(d)
        (self.film_dir / "shots.json").write_text("{}")     # stale
        said = []
        got = S.refresh_film(str(self.film_dir), str(self.work), log=said.append)
        self.assertEqual(got["exports"]["shots.json"], "refreshed")
        shots = json.loads((self.film_dir / "shots.json").read_text())
        a01 = next(s for s in shots["shots"] if s["id"] == "A01")
        self.assertIn("calm sea", a01["still_prompt"])
        again = S.refresh_film(str(self.film_dir), str(self.work), log=said.append)
        self.assertEqual(set(again["exports"].values()), {"same"})
        # write=False only says so
        (self.film_dir / "subtitles.srt").write_text("stale")
        got = S.refresh_film(str(self.film_dir), str(self.work), write=False, log=said.append)
        self.assertEqual(got["exports"]["subtitles.srt"], "refreshed")
        self.assertEqual((self.film_dir / "subtitles.srt").read_text(), "stale")

    def test_a_pulled_version_loads_its_own_film_with_its_fixes(self):
        from studio.gcs import Bucket
        from tests.test_store import KIB, Fake       # the offline bucket the store tests use
        fake = Fake().start()
        self.addCleanup(fake.stop)
        st = S.Store(Bucket(fake.bucket, token=fake.token, base=fake.base, backoff=0, chunk=1024 * KIB,
                            small=256 * KIB), log=lambda *a: None)
        d = fixes.empty()
        d["shots"]["A01"] = {"set": {"clip_in": 7}}
        self.write(d)
        S.refresh_film(str(self.film_dir), str(self.work), log=lambda *a: None)
        (self.work / "timeline.json").write_text(json.dumps({"shots": []}))
        plan = S.collect(str(self.film_dir), str(self.work), "demo")
        self.assertIn("film/fixes.json", plan.records)
        st.save("films", "demo", plan, by="test", what="first")
        back_film, back_work = self.root / "pulled" / "film", self.root / "pulled" / "demo"
        back_film.mkdir(parents=True)
        st.pull("films", "demo", str(back_work), film_dir=str(back_film))
        self.assertEqual(self.shot(load_film(back_film), "A01")["clip_in"], 7)


if __name__ == "__main__":
    unittest.main()
