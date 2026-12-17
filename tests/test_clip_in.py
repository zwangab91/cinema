"""A shot's clip_in: the timeline carries it and studio.edit starts the shot's clip that many frames in."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from studio import edit, timeline

from test_models import Studio


def grey_clip(path, levels, w=64, h=36):
    """A clip whose frame k is a flat grey of levels[k]."""
    raw = b"".join(np.full((h, w, 3), v, np.uint8).tobytes() for v in levels)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", "24", "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", str(path)],
                   input=raw, check=True)


class ClipInTest(unittest.TestCase):
    def test_the_clip_starts_that_many_frames_in(self):
        levels = [20, 60, 100, 140, 180, 220]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.mp4"
            grey_clip(p, levels)
            for skip in (0, 1, 3):
                c = edit.Clip(p, None, skip)
                try:
                    self.assertLess(abs(float(c.read().mean()) - levels[skip]), 3, skip)
                    self.assertLess(abs(float(c.read().mean()) - levels[skip + 1]), 3, skip)
                finally:
                    c.close()


class TimelineClipInTest(Studio):
    def test_the_timeline_carries_clip_in_only_where_it_is_set(self):
        shots = timeline.build(self.film)["shots"]
        self.assertFalse(any("clip_in" in s for s in shots))   # a film without it: the timeline is as it was
        first = self.film.all_shots
        self.film.all_shots = lambda: [dict(s, clip_in=2) if s["id"] == "A01" else s for s in first()]
        shots = {s["id"]: s for s in timeline.build(self.film)["shots"]}
        self.assertEqual(shots["A01"]["clip_in"], 2)
        self.assertNotIn("clip_in", shots["A02"])


if __name__ == "__main__":
    unittest.main()
