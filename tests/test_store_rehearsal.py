"""CINEMA_GCS_FAKE: the store's commands rehearsed against tests/gcs_fake.py's stand-in bucket, with the real bucket's
way in left as it was when it is not set (studio/gcs.py open_bucket, tests/gcs_fake_serve.py)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gcs_fake import Fake  # noqa: E402
from studio import gcs  # noqa: E402
from studio.gcs import STORAGE, StoreError, open_bucket  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def blob(seed: str, n: int) -> bytes:
    return hashlib.shake_256(seed.encode()).digest(n)


class Switch(unittest.TestCase):
    def setUp(self):
        self.fake = Fake().start()
        self.addCleanup(self.fake.stop)

    def test_the_switch_opens_the_stand_in_and_nothing_else(self):
        env = {"CINEMA_GCS_FAKE": self.fake.base, "CINEMA_GCS_TOKEN": "a-real-looking-token",
               "CINEMA_STORE": json.dumps({"bucket": "the-real-bucket"}), "VERCEL": "1", "K_SERVICE": "x"}
        b = open_bucket(env=env)
        self.assertEqual((b.name, b.base, b.token), (self.fake.bucket, self.fake.base, self.fake.token))
        b.upload("films/x/a.txt", data=b"hello")
        self.assertEqual(b.read("films/x/a.txt"), b"hello")
        sent = json.dumps(self.fake.auth)
        self.assertNotIn("a-real-looking-token", sent)
        self.assertIn(self.fake.token, sent)

    def test_only_a_server_on_this_machine(self):
        for base in ("https://storage.googleapis.com", "http://example.com:8080", "http://127.0.0.1",
                     "https://127.0.0.1:9000", "http://user:pw@127.0.0.1:9000", "http://127.0.0.1:9000/b/real",
                     "http://127.0.0.1:x"):
            with self.subTest(base=base), self.assertRaises(StoreError):
                open_bucket(env={"CINEMA_GCS_FAKE": base})
        for base in ("http://127.0.0.1:9000", "http://localhost:9000/", "http://[::1]:9000"):
            self.assertEqual(open_bucket(env={"CINEMA_GCS_FAKE": base}).name, gcs.FAKE_BUCKET)

    def test_unset_the_real_bucket_is_opened_as_before(self):
        cfg = json.dumps({"bucket": "the-real-bucket", "serviceAccount": "sa@example.iam.gserviceaccount.com"})
        for env in ({"CINEMA_STORE": cfg}, {"CINEMA_STORE": cfg, "CINEMA_GCS_FAKE": "  "}):
            b = open_bucket(env=env, vercel=False, cloud_run=False)
            self.assertEqual((b.name, b.base, b.token), ("the-real-bucket", STORAGE, None))
        b = open_bucket(env={"CINEMA_STORE": cfg, "CINEMA_GCS_TOKEN": "tok"}, vercel=False, cloud_run=False)
        self.assertEqual((b.name, b.base, b.token), ("the-real-bucket", STORAGE, "tok"))


class Rehearsal(unittest.TestCase):
    """python -m studio.store save, verify --download and pull, as a person runs them, against the stand-in."""

    def setUp(self):
        self.fake = Fake().start()
        self.addCleanup(self.fake.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        # The stand-in runs on loopback. Do not inherit a live storage mode.
        storage = {"CINEMA_GCS_AUTH", "CINEMA_GCS_TOKEN", "CINEMA_STORE"}
        self.env = {k: v for k, v in os.environ.items() if k not in storage}
        self.env.update(CINEMA_GCS_FAKE=self.fake.base, PYTHONDONTWRITEBYTECODE="1", CINEMA_WORK=str(self.tmp / "work"))

    def store(self, *argv) -> subprocess.CompletedProcess:
        r = subprocess.run([sys.executable, "-m", "studio.store", *argv], cwd=ROOT, env=self.env, capture_output=True,
                           text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rehearsal: the stand-in bucket", r.stderr)
        return r

    def test_save_verify_and_pull_a_film(self):
        film_dir, work = self.tmp / "films" / "tiny", self.tmp / "work" / "tiny"
        files = {film_dir / "film.py": b"SLUG = 'tiny'\nTITLE_ZH = '\xe8\xaf\x95'\n",
                 film_dir / "screenplay.md": b"# tiny\n", work / "timeline.json": b'{"shots": []}',
                 work / "stills" / "A01.png": blob("A01", 5000), work / "voice" / "parts" / "1a.wav": blob("1a", 7000),
                 work / "notes" / "ROUNDS.md": b"# Round 1\n"}
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.store("save", "films/tiny", "--work", str(work), "--film-dir", str(film_dir), "--what", "rehearsal")
        self.assertTrue(any(name.startswith("films/tiny/versions/000001") for name in self.fake.objects))
        r = self.store("verify", "films/tiny@1", "--download")
        self.assertIn("byte for byte", r.stdout)
        back, back_film = self.tmp / "pulled", self.tmp / "pulled_film"
        self.store("pull", "films/tiny@1", "--work", str(back), "--film-dir", str(back_film))
        for path, data in files.items():
            rel = path.relative_to(film_dir if film_dir in path.parents else work)
            got = (back_film if film_dir in path.parents else back) / rel
            self.assertEqual(got.read_bytes(), data, str(rel))
        self.store("verify", "films/tiny@1", "--local", "--work", str(back), "--film-dir", str(back_film))


if __name__ == "__main__":
    unittest.main()
