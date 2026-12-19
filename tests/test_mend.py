"""studio.mend: a clip that skips a frame once a second is found and given its frames back."""
import os
import subprocess
import tempfile
import unittest

import numpy as np

cv2 = __import__("cv2")
from studio import mend  # noqa: E402


def world(seed=3, size=(400, 900)):
    rng = np.random.default_rng(seed)
    x = cv2.GaussianBlur(rng.random(size).astype(np.float32), (0, 0), 5)
    x = (x - x.min()) / (x.max() - x.min()) * 200 + 20
    return np.repeat(x[..., None], 3, 2).astype(np.uint8)


def write(path, frames, fps=24):
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", path],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def frames(path):
    w, h = mend.size_of(path)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return list(np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3))


def pan(n, step=3.0, w=320, h=180):
    """A camera moving steadily across a scene: step pixels a frame."""
    scene = world()
    return [scene[40:40 + h, int(10 + i * step):int(10 + i * step) + w] for i in range(n)]


class Mend(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_steady_clip_has_no_beat(self):
        self.assertEqual(mend.beat(np.full(120, 1.0)), [])
        p = os.path.join(self.tmp.name, "steady.mp4")
        write(p, pan(96))
        self.assertEqual(mend.beat(mend.change(p)), [])

    def test_the_dropped_frames_are_found_and_put_back(self):
        made = pan(125)                                   # five seconds "at 25 frames a second"
        kept = [f for i, f in enumerate(made) if i % 25 != 12]
        src, dst = (os.path.join(self.tmp.name, n) for n in ("skip.mp4", "mended.mp4"))
        write(src, kept)
        gaps = mend.beat(mend.change(src))
        self.assertEqual(gaps, [11, 35, 59, 83, 107])     # the jump from frame 11 to 12, once a second
        self.assertEqual(mend.mend(src, dst, gaps), len(kept) + len(gaps))
        self.assertEqual(mend.beat(mend.change(dst)), [])
        d = mend.change(dst)
        self.assertLess(d.max() / np.median(d), 1.3)      # no frame moves twice as far as the rest

    def test_a_flicker_frame_is_made_again_from_its_neighbours(self):
        made = pan(24, step=1.0)
        made[10] = np.clip(made[10].astype(np.int16) - 25, 0, 255).astype(np.uint8)    # one frame darker
        src, dst = (os.path.join(self.tmp.name, n) for n in ("flicker.mp4", "fixed.mp4"))
        write(src, made)
        self.assertEqual(mend.mend(src, dst, [], swap=[10]), 24)                       # no frame added
        got = frames(dst)
        self.assertEqual(len(got), 24)
        m = [f.astype(np.float32).mean() for f in got]
        self.assertLess(abs(m[10] - (m[9] + m[11]) / 2), 1.5)
        self.assertGreater(abs(frames(src)[10].astype(np.float32).mean() - m[10]), 15)
        with self.assertRaises(ValueError):                                             # nothing on one side
            mend.mend(src, os.path.join(self.tmp.name, "edge.mp4"), [], swap=[23])

    def test_a_later_mend_that_adds_no_frame_keeps_the_first_ones_timing(self):
        first = {"replaced": "clips/old/C10.1.mp4", "replaced_sha256": "a", "sha256": "b", "gaps": [84, 127, 190]}
        then = {"replaced": "clips/old/C10.2.mp4", "replaced_sha256": "b", "sha256": "c", "gaps": [], "swapped": [192],
                "follows": first}
        self.assertEqual(mend.timing_gaps(then), [84, 127, 190])
        self.assertEqual(mend.timing_gaps(first), [84, 127, 190])
        self.assertEqual(mend.timing_gaps(None), [])
        self.assertEqual(mend.chain(then), [first, then])

    def test_the_frame_put_back_is_half_way(self):
        a, mid, b = pan(3, step=6.0)
        got = mend.between(a, b).astype(np.float32)
        inner = (slice(20, -20), slice(20, -20))
        self.assertLess(np.abs(got - mid)[inner].mean(), np.abs(a.astype(np.float32) - mid)[inner].mean() / 3)


if __name__ == "__main__":
    unittest.main()
