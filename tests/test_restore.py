"""studio.restore: a clip is sent to the restorer and taken back only when it is the same shot, frame for frame."""
import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from studio import restore
from tests.test_mend import pan, write


class FakeFal:
    """Hands back what it is given (or a clip one frame short), as fal's queue would after a restoration."""

    def __init__(self, short=None):
        self.sent, self.short = [], short

    def upload(self, raw, mime):
        self.sent.append(raw)
        return "data:video/mp4;base64,AAAA"

    def submit(self, endpoint, args):
        self.args = (endpoint, args)
        return None

    def ticket(self, response):
        return {"request_id": "req-1"}

    def wait(self, ticket):
        return {"video": {"url": "https://example.invalid/out.mp4"}}

    def download(self, url):
        return (self.short or self.sent[-1]), "video/mp4"


class Restore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name)
        (self.work / "clips").mkdir()
        write(str(self.work / "clips" / "A01.mp4"), pan(24))
        self.film = types.SimpleNamespace(SLUG="t", all_shots=lambda: [{"id": "A01"}, {"id": "A02"}])
        self.patch = mock.patch.object(restore, "work_dir", lambda slug: self.work)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_restores_keeps_the_original_and_notes_it(self):
        before = restore._sha(self.work / "clips" / "A01.mp4")
        fal = FakeFal()
        done = restore.run(self.film, fal=fal, log=lambda *a: None)
        self.assertEqual(list(done), ["A01"])
        self.assertEqual(fal.args[0], restore.ENDPOINT)
        self.assertEqual(fal.args[1]["upscale_factor"], 1)
        note = json.loads((self.work / "clips" / "restored.json").read_text())["A01"]
        self.assertEqual(note["replaced_sha256"], before)
        self.assertTrue((self.work / note["replaced"]).exists())
        self.assertEqual(note["sha256"], restore._sha(self.work / "clips" / "A01.mp4"))
        self.assertEqual(note["frames"], 24)
        # run again: the clip in place is the restored one, so nothing is sent
        fal2 = FakeFal()
        self.assertEqual(restore.run(self.film, fal=fal2, log=lambda *a: None), {})
        self.assertEqual(fal2.sent, [])

    def test_a_clip_that_comes_back_another_length_is_not_taken(self):
        short = self.work / "short.mp4"
        write(str(short), pan(23))
        before = restore._sha(self.work / "clips" / "A01.mp4")
        done = restore.run(self.film, fal=FakeFal(short=short.read_bytes()), log=lambda *a: None)
        self.assertEqual(done, {})
        self.assertEqual(restore._sha(self.work / "clips" / "A01.mp4"), before)
        self.assertFalse((self.work / "clips" / "restored.json").exists())
        self.assertFalse(any(n.startswith(".") for n in os.listdir(self.work / "clips")))

    def test_dry_run_sends_nothing(self):
        done = restore.run(self.film, dry_run=True, log=lambda *a: None)
        self.assertIn("A01", done)
        self.assertFalse((self.work / "clips" / "restored.json").exists())


if __name__ == "__main__":
    unittest.main()
