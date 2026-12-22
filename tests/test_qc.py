"""studio.qc: the measurable faults the audit of the GPT film found by eye, found on made-up clips."""
import os
import subprocess
import tempfile
import unittest

import numpy as np

cv2 = __import__("cv2")
from studio import qc  # noqa: E402


def texture(seed, size=(260, 700)):
    rng = np.random.default_rng(seed)
    x = cv2.GaussianBlur(rng.random(size).astype(np.float32), (0, 0), 4)
    return (x - x.min()) / (x.max() - x.min()) * 200 + 20


def shot(seed, n, start=0, alive=True, speed=0.25):
    """n frames of a slow pan (speed px a frame) over a scene; when alive, everything in it sways a little, as leaves,
    water and cloth do, so that more changes than the camera's move."""
    world = texture(seed)
    ys, xs = np.mgrid[0:qc.H, 0:qc.W].astype(np.float32)
    frames = []
    for i in range(start, start + n):
        sway = 0.6 if alive else 0.0
        mx = xs + 40 + speed * i + sway * np.sin(2 * np.pi * (ys / 30 + i / 24))
        my = ys + 60 + sway * np.cos(2 * np.pi * (xs / 40 + i / 30))
        frames.append(cv2.remap(world, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR))
    return frames


def hists(frames):
    out = []
    for f in frames:
        hsv = cv2.cvtColor(cv2.cvtColor(f.astype(np.uint8), cv2.COLOR_GRAY2BGR), cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
        out.append(cv2.normalize(h, h))
    return out


def clip(path, frames, fps=24):
    """Grey frames written as a clip, nearly losslessly."""
    h, w = frames[0].shape
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", path],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    p.wait()


def kinds(frames, used=None):
    frames = np.stack(frames).astype(np.float32)
    return [(f["kind"], f["frames"][0]) for f in qc.findings(qc.measure(frames, hists(frames)), used=used)]


class Checks(unittest.TestCase):
    def test_a_clean_take_has_nothing(self):
        self.assertEqual(kinds(shot(1, 72)), [])

    def test_a_hidden_cut(self):
        found = kinds(shot(1, 40) + shot(2, 40))
        self.assertIn(("cut", 39), found)

    def test_a_hidden_dissolve(self):
        a, b = shot(1, 70), shot(2, 70, start=40)
        mixed = a[:30] + [(1 - t) * a[30 + k] + t * b[k] for k, t in enumerate(np.linspace(0, 1, 12))] + b[12:40]
        found = kinds(mixed)
        self.assertTrue(any(k in ("dissolve", "change") and 22 <= at <= 44 for k, at in found), found)
        self.assertFalse(any(k == "cut" for k, _ in found), found)

    def test_lightning_is_a_flash_not_a_cut(self):
        frames = shot(1, 60)
        for i in (30, 31):
            frames[i] = np.clip(frames[i] + 90, 0, 255)
        self.assertEqual(kinds(frames), [("flash", 30)])

    def test_a_frame_missing_once_a_second(self):
        # made at 25 frames a second and handed over at 24 by dropping one frame in every 25 (a provider's own files)
        frames = [f for i, f in enumerate(shot(1, 150)) if i % 25 != 12]
        found = kinds(frames)
        self.assertIn("beat", [k for k, _ in found])
        self.assertNotIn("beat", [k for k, _ in kinds(shot(1, 144))])

    def test_a_clip_cut_from_30_to_24_is_a_cadence_not_a_beat(self):
        # made at 30 frames a second and handed over at 24 by dropping every 5th (F01's fault): every 4th step is
        # twice as long. The gate measures it on the clip's motion (check), and does not call it a beat
        frames = [f for i, f in enumerate(shot(1, 190, speed=1.4)) if i % 5 != 4]
        self.assertNotIn("beat", [k for k, _ in kinds(frames)])     # measured or not, it is not a skip once a second
        with tempfile.TemporaryDirectory() as d:
            cut, clean = os.path.join(d, "cut.mp4"), os.path.join(d, "clean.mp4")
            clip(cut, frames)
            clip(clean, shot(1, 152, speed=1.4))
            found, grey = qc.check(cut)
            self.assertEqual(len(grey), 152)
            got = {f["kind"]: f for f in found}
            self.assertIn("cadence", got)
            self.assertEqual((got["cadence"]["phase"], got["cadence"]["in_cut"]), (3, True))
            self.assertGreater(got["cadence"]["doubles"], 30)          # of the 37 long steps
            self.assertFalse({"beat", "jolt"} & set(got), found)        # its long steps are not each a jolt
            self.assertNotIn("cadence", [f["kind"] for f in qc.check(clean)[0]])

    def test_a_still_picture_moved_by_the_camera(self):
        self.assertEqual(kinds(shot(3, 72, alive=False)), [("held", 0)])

    def test_a_fault_after_the_part_the_cut_uses_is_marked_outside_it(self):
        frames = np.stack(shot(1, 40) + shot(2, 30)).astype(np.float32)
        found = qc.findings(qc.measure(frames, hists(frames)), used=30)
        self.assertEqual([(f["kind"], f["in_cut"]) for f in found], [("cut", False)])

    def test_a_shot_that_starts_the_one_before_again(self):
        before = np.stack(shot(4, 96)).astype(np.float32)
        again = np.stack(shot(4, 48)).astype(np.float32)           # from the same first picture
        onward = np.stack(shot(4, 48, start=95)).astype(np.float32)  # carries on from where it ended
        found = qc.replay(before, again)
        self.assertEqual((found["kind"], found["matches_frame"] < 48), ("replay", True))
        self.assertIsNone(qc.replay(before, onward))

    def test_a_mouth_that_does_not_move_while_the_line_is_heard(self):
        face = (40, 10, 60, 70)
        still = np.stack(shot(5, 48, alive=False)).astype(np.float32)
        talking = still.copy()
        for i in range(48):
            talking[i, 60:78, 58:84] = 40 + 160 * (i % 2)     # lips opening and closing
        voice = np.ones(48, bool)
        self.assertEqual(qc.mouth(still, [face] * 48, voice)["kind"], "mouth")
        self.assertIsNone(qc.mouth(talking, [face] * 48, voice))


if __name__ == "__main__":
    unittest.main()
