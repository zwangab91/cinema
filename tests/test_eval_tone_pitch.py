"""eval_utils.tone_pitch: made-up syllables with known pitch shapes come out as the tones they are drawn as."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval_utils import tone_pitch as tp  # noqa: E402

SR = 16000
# (start, middle, end) Hz of each drawn tone; the line's middle pitch comes out near 137 Hz
SHAPES = {1: (210, 210, 210), 2: (120, 150, 190), 3: (135, 100, 140), 4: (220, 165, 110), "3low": (105, 103, 101)}
LINE = [4, 2, 1, 3, "3low"]          # expected guesses: 4 2 1 3 3


def syllable(a, m, b, dur=0.34, edge=0.03, floor=0.0):
    """A voiced syllable: eight harmonics on a pitch going a -> m -> b, faded in and out (to FLOOR of full level)."""
    n = int(dur * SR)
    u = np.linspace(0, 1, n)
    f = np.where(u < 0.5, a + (m - a) * u * 2, m + (b - m) * (u - 0.5) * 2)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k for k in range(1, 9))
    e = np.minimum(1, np.minimum(u, 1 - u) * dur / edge)
    return 0.2 * x * (floor + (1 - floor) * e)


def line(path, shapes=LINE, gap=0.08, floor=0.0):
    parts = [np.zeros(int(0.2 * SR))]
    for s in shapes:
        parts += [syllable(*SHAPES[s], floor=floor), np.zeros(int(gap * SR))]
    x = np.concatenate(parts + [np.zeros(int(0.2 * SR))])
    sf.write(path, x + np.random.default_rng(0).normal(0, 1e-4, len(x)), SR)


class PinyinTest(unittest.TestCase):
    def test_tone_marks_and_numbers(self):
        for p, t in [("shēng", 1), ("sheng1", 1), ("shèng", 4), ("NIǍO", 3), ("lǘ", 2), ("zai", 5), ("de5", 5), ("ma0", 5)]:
            self.assertEqual(tp.tone_of(p), t, p)
        self.assertEqual(tp.numbered("lǜ"), "lv4")
        self.assertEqual(tp.han("浑欲不胜簪。"), list("浑欲不胜簪"))


class ToneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.TemporaryDirectory()
        cls.gaps = Path(cls.d.name) / "gaps.wav"
        cls.joined = Path(cls.d.name) / "joined.wav"
        line(cls.gaps)
        line(cls.joined, gap=0.0, floor=0.15)   # no silence between syllables: only the loudness dips split them

    @classmethod
    def tearDownClass(cls):
        cls.d.cleanup()

    def test_each_drawn_tone_is_guessed_after_the_split(self):
        for f in (self.gaps, self.joined):
            a = tp.analyse(f)
            got = [tp.one(f, text="国破山河在", index=i, a=a)[0]["guess"] for i in range(5)]
            self.assertEqual(got, [4, 2, 1, 3, 3], f.name)

    def test_the_split_finds_the_syllables(self):
        row, _ = tp.one(self.joined, text="国破山河在", index=2)
        starts = [s for s, _ in row["segments"]]
        for got, want in zip(starts, [0.2, 0.54, 0.88, 1.22, 1.56]):
            self.assertAlmostEqual(got, want, delta=0.03)

    def test_at_span_and_the_expected_tone(self):
        row, _ = tp.one(self.gaps, at=(0.62, 0.96), expect=2)       # the rising syllable
        self.assertEqual((row["guess"], row["agrees"], row["span_from"]), (2, True, "at"))
        row, _ = tp.one(self.gaps, at=(0.62, 0.96), expect=4)
        self.assertFalse(row["agrees"])
        self.assertGreater(row["rise"], 4)

    def test_readings_file_checks_every_reading_in_one_run(self):
        d = Path(self.d.name)
        (d / "parts").mkdir(exist_ok=True)
        (d / "parts" / "1a.wav").write_bytes(self.gaps.read_bytes())
        readings = d / "readings.json"
        readings.write_text(json.dumps({"readings": [
            {"line": "1a", "char": "国", "index": 0, "pinyin": "guó", "text": "国破山河在，"},   # drawn falling
            {"line": "1a", "char": "破", "index": 1, "pinyin": "po2", "text": "国破山河在，"},   # drawn rising
            {"line": "1a", "char": "山", "index": 3, "pinyin": "shān", "text": "国破山河在，"},  # wrong index
            {"line": "1a", "char": "在", "pinyin": "zai", "at": [1.84, 2.18]},               # neutral: not checked
            {"line": "9z", "char": "烽", "index": 0, "pinyin": "fēng", "text": "烽火连三月，"}]}, ensure_ascii=False))
        out = d / "tones.json"
        tp.main(["--readings", str(readings), "--voice-dir", str(d / "parts"), "--out", str(out),
                 "--plot-dir", str(d / "plots")])
        rows = json.loads(out.read_text())
        self.assertEqual([r.get("agrees") for r in rows[:2]], [False, True])
        self.assertIn("is 河, not 山", rows[2]["error"])
        self.assertEqual((rows[3]["expected"], rows[3]["agrees"]), (5, None))
        self.assertEqual(rows[4]["error"], "no such file")
        self.assertTrue((d / "plots" / "1a_0.png").exists())


if __name__ == "__main__":
    unittest.main()
