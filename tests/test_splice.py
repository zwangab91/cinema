import subprocess
import tempfile
import unittest
from pathlib import Path

from studio import continuity
from studio.splice import Range, assemble, probe


class EditTest(unittest.TestCase):
    def build(self, *ranges):
        return assemble(ranges, {"a": 90, "b": 30, "c": 100}, fps=25, size=(64, 36))

    def test_cuts_overlap_and_reprise(self):
        seq = [Range("a", 9, 37), Range("b", 0, 30, 8), Range("c", 30, 61, 4),
               Range("a", 37, 90, key="again")]
        t = self.build(*seq)
        self.assertEqual(t["frames"], 28 + 30 + 31 + 53 - 12)
        self.assertEqual(t["duration"], t["frames"] / 25)
        for r, s in zip(seq, t["shots"]):
            self.assertEqual(s["clip_in"], r.first)
            self.assertEqual(s["clip_out"], r.stop)
            self.assertEqual(s["record_in"], round((s["start"] - s["head"]) * 25))
            self.assertEqual(s["record_out"], round((s["start"] + s["dur"] + s["tail"]) * 25))
            self.assertEqual(s["record_out"] - s["record_in"], r.stop - r.first)
        joins = continuity.joins(t)["joins"]
        self.assertEqual([j["frame"] for j in joins], [24, 48, 77])
        self.assertEqual([j["gap_frames"] for j in joins], [0, 0, 0])
        self.assertEqual([j["overlap_frames"] for j in joins], [8, 4, 0])

    def test_reject_invalid_edits(self):
        a = Range("a", 0, 16)
        for seq in [[], [Range("a", 0, 1, 2)], [a, a], [a, Range("b", 0, 30, 5)],
                    [a, Range("b", 4, 13, 6), Range("c", 96, 100, 4)],
                    [a, Range("b", 0, 20, 18)], [Range("b", 0, 31)], [Range("a", 1, 1)],
                    [Range("x", 1, 2)], [Range("../a", 1, 2)], [Range("a", -1, 1)],
                    [Range("a", 1, 2.5)], [a, Range("b", 0, 20, -2)]]:
            with self.subTest(edit=seq), self.assertRaises(ValueError):
                self.build(*seq)

    def test_probe_exact_rate_and_dimensions(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "small.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=s=64x36:r=25", "-frames:v", "9", str(src)], check=True)
            self.assertEqual(probe(src, 25, (64, 36)), 9)
            with self.assertRaises(ValueError):
                probe(src, 24, (64, 36))
            with self.assertRaises(ValueError):
                probe(src, 25, (36, 64))


if __name__ == "__main__":
    unittest.main()
