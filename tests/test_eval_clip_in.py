"""eval_utils clipsheets, motion_check and detail_scan look only at the span of a clip the cut shows: from the shot's
clip_in (in timeline.json, a whole number of frames), head + dur + tail long. Without clip_in they read from frame 0,
as they did for Tianmu."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval_utils import clipsheets, detail_scan, motion_check  # noqa: E402

W, H = 320, 180


def write_clip(path, frames):
    raw = b"".join(np.ascontiguousarray(f, np.uint8).tobytes() for f in frames)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                    "-r", "24", "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", str(path)],
                   input=raw, check=True)


def grey(v):
    return np.full((H, W, 3), v, np.uint8)


def timeline(work, clip_in=None, dur=2.0):
    s = {"id": "X01", "act": "a", "start": 0.0, "dur": dur, "trans": "cut", "xfade": 0.0, "head": 0.0, "tail": 0.0}
    if clip_in:
        s["clip_in"] = clip_in
    (work / "timeline.json").write_text(json.dumps({"fps": 24, "shots": [s]}))


class ClipInTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.work = Path(self.d.name)
        (self.work / "clips").mkdir()
        (self.work / "stills").mkdir()

    def tearDown(self):
        self.d.cleanup()

    def test_clipsheets_starts_at_clip_in(self):
        write_clip(self.work / "clips" / "X01.mp4", [grey(4 * i) for i in range(60)])   # frame i is grey 4i
        f = clipsheets.frames(self.work / "clips" / "X01.mp4", 1.0, 10)
        self.assertEqual(len(f), 24)
        self.assertEqual([int(round(f[k].mean())) for k in (0, 1, 23)], [40, 44, 132])
        timeline(self.work, dur=1.0)
        row = clipsheets.sheets(self.work, self.work / "sheets", "X01")
        self.assertEqual((row["frames"], row["used_frames"]), (48, 24))
        self.assertNotIn("clip_in", row)                                      # as before for a shot without it
        timeline(self.work, clip_in=24, dur=1.0)
        row = clipsheets.sheets(self.work, self.work / "sheets", "X01")
        self.assertEqual((row["frames"], row["used_frames"], row["clip_in"]), (36, 24, 24))   # frames 24..59

    def test_overlong_read_never_fills_the_end_with_duplicate_frames(self):
        path = self.work / "clips" / "X01.mp4"
        write_clip(path, [grey(4 * i) for i in range(60)])
        frames = clipsheets.frames(path, 2, first=54)
        self.assertEqual(len(frames), 6)
        np.testing.assert_array_equal(frames, clipsheets.frames(path, 2.5)[54:])

    def test_motion_check_measures_the_used_span(self):
        # still for 48 frames, then brightening: with clip_in 48 the shot moves, from frame 0 it does not
        write_clip(self.work / "clips" / "X01.mp4", [grey(60)] * 48 + [grey(60 + 3 * k) for k in range(48)])
        out = self.work / "motion.json"
        for clip_in, moving in ((None, False), (48, True)):
            timeline(self.work, clip_in)
            with redirect_stdout(io.StringIO()):
                motion_check.main(["--work", str(self.work), "--out", str(out), "X01"])
            r = json.loads(out.read_text())["X01"]
            self.assertEqual(r["late_change"] > 10, moving, r)
            self.assertEqual(r.get("clip_in"), clip_in)

    def test_detail_scan_reads_frames_12_and_48_of_the_used_span(self):
        rng = np.random.default_rng(0)
        sharp = (rng.random((H, W, 3)) * 255).astype(np.uint8)
        soft = cv2.GaussianBlur(sharp, (0, 0), 6)
        # the key frame at the size detail_scan compares at, upscaled as ffmpeg upscales the clip's frames
        cv2.imwrite(str(self.work / "stills" / "X01.png"), cv2.resize(sharp, (1920, 1080), interpolation=cv2.INTER_CUBIC))
        write_clip(self.work / "clips" / "X01.mp4", [soft] * 30 + [sharp] * 70)   # soft until frame 30
        out = self.work / "detail.json"
        ratios = {}
        for clip_in in (None, 24):
            timeline(self.work, clip_in, dur=3.0)
            with redirect_stdout(io.StringIO()):
                detail_scan.main(["--work", str(self.work), "--out", str(out), "X01"])
            ratios[clip_in] = json.loads(out.read_text())[0][1]
        self.assertLess(ratios[None], 0.8)                 # frame 12 is soft
        self.assertGreater(ratios[24], 0.95)               # frames 36 and 72 are sharp


if __name__ == "__main__":
    unittest.main()
