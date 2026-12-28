import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from studio import cli, store
from studio.routes import FilmError
from studio.splice import Range, assemble


class ConformTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "example"
        self.work.mkdir()
        env = patch.dict(os.environ, CINEMA_WORK=str(self.root))
        env.start()
        self.addCleanup(env.stop)
        self.film = SimpleNamespace(TITLE_ZH="路", TITLE_EN="Road", SLUG="example", FPS=24, SIZE=(64, 36))
        self.tl = assemble([Range("street", 10, 62), Range("sky", 1, 53, 8), Range("street", 72, 96, key="again")],
                           {"street": 96, "sky": 60}, fps=self.film.FPS, size=self.film.SIZE)
        self.tl["shots"][0].update(chapter="Start", description="Morning light.", sound="A bell.")
        self.tl.update(voice_estimated=False, captions=[
            dict(zh="来", en="Come", at=43, out=54), dict(zh="回", en="Return", at=54, out=120)])
        self.pin()

    def pin(self):
        raw = json.dumps(self.tl, ensure_ascii=False).encode("utf8")
        (self.work / "timeline.json").write_bytes(raw)
        self.film.MEASURED_EDIT = hashlib.sha256(raw).hexdigest()

    def test_speech_spans_dissolve_and_reused_take(self):
        with patch.object(cli.timeline, "build", side_effect=AssertionError):
            texts = cli.export_texts(self.film)
        self.assertFalse(texts[cli.ESTIMATED])
        self.assertEqual(json.loads(texts["shots.json"])["shots"], self.tl["shots"])
        self.assertEqual(texts["subtitles.srt"], "1\n00:00:01,792 --> 00:00:02,250\n来\nCome\n\n"
                                                 "2\n00:00:02,250 --> 00:00:05,000\n回\nReturn\n\n")
        paper = texts["screenplay.md"]
        self.assertIn("## Start", paper)
        self.assertIn("A bell.", paper)
        self.assertLess(paper.index("Come"), paper.index("· sky"))
        self.assertLess(paper.index("· sky"), paper.index("Return"))
        self.assertEqual(paper.count("Return"), 1)

    def test_chinese_only_captions_exclude_existing_translations(self):
        self.tl["caption_languages"] = ["zh"]
        del self.tl["captions"][1]["en"]
        self.pin()
        texts = cli.export_texts(self.film)
        self.assertEqual(texts["subtitles.srt"], "1\n00:00:01,792 --> 00:00:02,250\n来\n\n"
                                                 "2\n00:00:02,250 --> 00:00:05,000\n回\n\n")
        self.assertIn("> 来\n", texts["screenplay.md"])
        self.assertNotIn("Come", texts["screenplay.md"])
        for cue in json.loads(texts["shots.json"])["captions"]:
            self.assertNotIn("en", cue)

    def test_languages_must_be_explicit_and_supported(self):
        del self.tl["captions"][0]["en"]
        self.pin()
        with self.assertRaises(FilmError):
            cli.export_texts(self.film)
        self.tl["caption_languages"] = []
        self.pin()
        with self.assertRaisesRegex(FilmError, "caption languages"):
            cli.export_texts(self.film)

    def test_stale_timeline_is_refused(self):
        (self.work / "timeline.json").write_bytes(b"{}")
        with self.assertRaisesRegex(FilmError, "checksum"):
            cli.export_texts(self.film)

    def test_invalid_clock_or_caption(self):
        original = json.dumps(self.tl)
        for name, index, change in [
            ("shots", 0, dict(record_in=1)), ("shots", 1, dict(key="street")),
            ("shots", 2, dict(clip_out=100)), ("shots", 2, dict(start=0)),
            ("captions", 1, dict(at=53)), ("captions", 0, dict(at=1.5)),
            ("captions", 1, dict(out=121)), ("captions", 0, dict(zh="a\n\nb"))]:
            with self.subTest(name=name, change=change):
                self.tl = json.loads(original)
                self.tl[name][index].update(change)
                self.pin()
                with self.assertRaises(FilmError):
                    cli.export_texts(self.film)

    def test_store_refresh_uses_pinned_sequence(self):
        film = self.root / "play"
        film.mkdir()
        (film / "film.py").write_text("\n".join(f"{k} = {v!r}" for k, v in vars(self.film).items()))
        for state in ("written", "same"):
            result = store.refresh_film(str(film), str(self.work), log=lambda msg: None)
            self.assertIsNone(result["skipped"])
            self.assertEqual(set(result["exports"].values()), {state})
        self.assertIn("· again", (film / "screenplay.md").read_text())
