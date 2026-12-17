"""eval_utils.onsets: made-up hits are found where they were put, in a file, a span of it, and the effects stem."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval_utils import onsets  # noqa: E402

SR = 48000
HITS = [(0.5, 0.8), (1.25, 0.3), (2.0, 0.6), (3.1, 0.05)]


def hits(path, at=HITS, seconds=4.0, floor_db=-60, silent=False):
    """Decaying noise-and-tone hits on a -60 dBFS floor (or on digital silence, like an effects stem)."""
    rng = np.random.default_rng(1)
    x = np.zeros(int(seconds * SR)) if silent else rng.normal(0, 10 ** (floor_db / 20), int(seconds * SR))
    for t, amp in at:
        k = np.arange(int(0.6 * SR)) / SR
        burst = amp * (rng.normal(0, 1, len(k)) * np.exp(-k * 12) + np.sin(2 * np.pi * 180 * k) * np.exp(-k * 6))
        i = int(t * SR)
        x[i:i + len(k)] += burst[:len(x) - i]
    sf.write(path, np.stack([x, x], 1).astype(np.float32), SR)


class OnsetTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.dir = Path(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def test_every_hit_is_found_within_5_ms(self):
        f = self.dir / "hits.wav"
        hits(f)
        y, off = onsets.load(f)
        rows = onsets.onsets(y, off)
        self.assertEqual(len(rows), 4)
        for r, (t, _) in zip(rows, HITS):
            self.assertLess(abs(r["t"] - t), 0.005)
            self.assertEqual(r["frame"], round(t * 24))
        # a span keeps the file's seconds; rel counts from the span's start
        y, off = onsets.load(f, (1.0, 2.5))
        rows = onsets.onsets(y, off)
        self.assertEqual([round(r["t"], 2) for r in rows], [1.25, 2.0])
        self.assertAlmostEqual(rows[0]["rel"], 0.25, delta=0.005)

    def test_a_quiet_hit_under_the_line_is_dropped(self):
        f = self.dir / "hits.wav"
        hits(f)
        y, off = onsets.load(f)
        self.assertEqual(len(onsets.onsets(y, off, over=40)), 3)   # the 0.05 hit is about 33 dB over the floor

    def test_each_effect_of_the_timeline_lands_on_its_frame(self):
        work = self.dir / "w"
        (work / "mix").mkdir(parents=True)
        hits(work / "mix" / "sfx.wav", at=[(2.5, 0.5), (5.0, 0.5)], seconds=7.0, silent=True)
        tl = {"fps": 24, "shots": [{"id": "A01", "start": 0.0, "dur": 4.0, "head": 0.0},
                                   {"id": "A02", "start": 4.0, "dur": 3.0, "head": 0.5, "clip_in": 10}],
              "sfx": [{"name": "gong", "t": 2.5, "gain": -12, "shot": "A01"},
                      {"name": "cup_clink", "t": 4.9, "gain": -6, "shot": "A02"},       # placed 100 ms early
                      {"name": "drum_deep", "t": 6.5, "gain": -6, "shot": "A02"}]}      # nothing there
        (work / "timeline.json").write_text(json.dumps(tl))
        out = self.dir / "sfx.json"
        onsets.main(["--work", str(work), "--sfx", "--out", str(out)])
        rows = json.loads(out.read_text())
        self.assertLess(abs(rows[0]["offset_ms"]), 5)
        self.assertEqual((rows[0]["cut_frame"], rows[0]["clip_frame"]), (60, 60))
        self.assertAlmostEqual(rows[1]["offset_ms"], 100, delta=5)
        # A02's clip shows its frame 10 from 3.5 s (start - head): 5.0 s is cut frame 120, clip frame 10 + 120 - 84
        self.assertEqual((rows[1]["cut_frame"], rows[1]["clip_frame"]), (120, 46))
        self.assertIsNone(rows[2]["hit"])


if __name__ == "__main__":
    unittest.main()
