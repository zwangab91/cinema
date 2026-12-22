"""studio.mend: a clip that skips a frame once a second is found and given its frames back, and a clip that steps
unevenly every 4 frames (made at 30 fps, handed over at 24) is found and retimed."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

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


def glide(n, step, w=320, h=180):
    """A camera moving steadily across a scene by `step` pixels a frame, sub-pixel steps included."""
    scene = world()
    return [cv2.warpAffine(scene, np.float32([[1, 0, -(10 + i * step)], [0, 1, -40]]), (w, h), flags=cv2.INTER_LINEAR)
            for i in range(n)]


def at_24(frames):
    """Frames made at 30 a second handed over at 24 by dropping every 5th: the step from kept frame 3 to 4 (and every
    4th after it) spans two of the frames made."""
    return [f for i, f in enumerate(frames) if i % 5 != 4]


def seconds(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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
        self.assertFalse(mend.cadence(mend.motion(src))["found"])   # a skip once a second is not the 4-step cadence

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


class Cadence(unittest.TestCase):
    """The fold on its own, on motion made up step by step."""

    def test_every_4th_step_twice_as_long_is_found(self):
        c = mend.cadence(np.tile([2.0, 2.0, 2.0, 4.0], 84))           # F01: 336 steps, 84 of them double
        self.assertTrue(c["found"])
        self.assertEqual((c["phase"], len(c["doubles"]), c["share"]), (3, 84, 1.0))
        self.assertTrue(all(k % 4 == 3 for k in c["doubles"]))
        self.assertGreater(c["fold"][3], 1.4)
        self.assertLess(max(c["control"]), 1.05)                     # the fold on 5 stays flat

    def test_even_steps_a_skip_once_a_second_and_a_pulse_on_two_phases_are_not(self):
        self.assertFalse(mend.cadence(np.full(336, 2.0))["found"])
        once = np.full(336, 2.0)
        once[11::24] = 4.0                                           # one long step a second: the mend's, not this
        self.assertFalse(mend.cadence(once)["found"])
        self.assertFalse(mend.cadence(np.tile([2.0, 2.6, 2.6, 2.0], 84))["found"])     # an encoder's pulse
        rng = np.random.default_rng(1)
        self.assertFalse(mend.cadence(2.0 * rng.lognormal(0, 0.25, 336))["found"])    # uneven, but on no phase

    def test_a_near_still_shot_is_not_flagged(self):
        c = mend.cadence(np.tile([0.1, 0.1, 0.1, 0.2], 84))
        self.assertEqual((c["found"], c["why"]), (False, "still"))


class Retime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_clip_cut_from_30_to_24_is_found_and_retimed(self):
        src, dst = self.dir / "cut.mp4", self.dir / "retimed.mp4"
        write(str(src), at_24(glide(190, 2.4)))                      # 152 frames, about 6.3 s
        c = mend.cadence(mend.motion(src))
        self.assertTrue(c["found"], c)
        self.assertEqual(c["phase"], 3)
        self.assertGreater(c["fold"][3], 1.3)
        self.assertEqual(mend.beat(mend.change(src)), [])            # not taken for a frame missing once a second
        made = mend.retime(src, dst, c["phase"])
        # 151 steps, the double ones at k = 3, 7, ... 147: 37 of them, so the source spans 151 + 37 = 188 of the
        # maker's frames; frame j is taken at 1.25 j, on a source frame for every 4th j (38) and at the end, where
        # 1.25 * 151 = 188.75 is held at the last frame: 39 taken as they are, 113 made between
        self.assertEqual((made["frames"], made["source_steps"], made["double_steps"], made["step"]), (152, 151, 37, 1.25))
        self.assertEqual(made["made_between"], 113)
        before, after = mend.motion(src), mend.motion(dst)
        even = mend.cadence(after)
        self.assertFalse(even["found"], even)
        self.assertLess(max(even["fold"]) - min(even["fold"]), 0.1)  # the fold is even
        self.assertAlmostEqual(after.sum() / before.sum(), 1.0, delta=0.03)    # the speed is kept
        self.assertAlmostEqual(seconds(dst) / seconds(src), 1.0, delta=0.01)   # and the length

    def test_a_frame_a_quarter_of_the_way_is_a_quarter_of_the_way(self):
        frames = glide(5, 2.0)
        got = mend.between(frames[0], frames[4], 0.25).astype(np.float32)
        inner = (slice(20, -20), slice(20, -20))
        err = np.abs(got - frames[1])[inner].mean()
        self.assertLess(err, np.abs(frames[0].astype(np.float32) - frames[1])[inner].mean() / 3)
        self.assertLess(err, np.abs(got - frames[2])[inner].mean())

    def test_clean_and_near_still_clips_are_left_alone(self):
        clean, still = self.dir / "clean.mp4", self.dir / "still.mp4"
        write(str(clean), glide(150, 2.0))
        write(str(still), at_24(glide(190, 0.1)))                    # cut from 30 to 24, but hardly moving
        c = mend.cadence(mend.motion(clean))
        self.assertFalse(c["found"], c)
        self.assertLess(max(c["fold"]) - min(c["fold"]), 0.1)
        c = mend.cadence(mend.motion(still))
        self.assertEqual((c["found"], c["why"]), (False, "still"), c)


class Run(unittest.TestCase):
    """mend.run on a film's clips: the cadence is retimed, the once-a-second skip mended, a clean clip left alone."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.work = Path(self.tmp.name) / "t"
        self.clips = self.work / "clips"
        self.clips.mkdir(parents=True)
        ids = ["A01", "A02", "A03", "A04"]
        self.film = types.SimpleNamespace(SLUG="t", all_shots=lambda: [{"id": i} for i in ids])

    def test_each_clip_gets_its_own_fix(self):
        write(str(self.clips / "A01.mp4"), at_24(glide(125, 2.4)))                       # the cadence: 100 frames
        write(str(self.clips / "A02.mp4"), [f for i, f in enumerate(pan(125)) if i % 25 != 12])   # once a second
        write(str(self.clips / "A03.mp4"), glide(100, 2.0))                               # clean
        # A04: the cadence, mended once a second before (as the mend did before it knew the cadence)
        original = self.clips / "old" / "A04.1.mp4"
        original.parent.mkdir()
        write(str(original), at_24(glide(125, 2.0)))
        mend.mend(original, self.clips / "A04.mp4", [20, 44, 68])
        earlier = {"replaced": "clips/old/A04.1.mp4", "replaced_sha256": sha(original),
                   "sha256": sha(self.clips / "A04.mp4"), "gaps": [20, 44, 68], "frames": 103}
        (self.clips / "mended.json").write_text(json.dumps({"A04": earlier}))
        a01 = sha(self.clips / "A01.mp4")
        said = []
        out = mend.run(self.film, log=said.append)
        self.assertEqual(sorted(out), ["A01", "A02", "A04"], said)
        notes = mend.notes(self.work)

        n = notes["A01"]
        self.assertEqual((n["gaps"], n["frames"], n["replaced"], n["replaced_sha256"]), ([], 100, "clips/old/A01.1.mp4", a01))
        self.assertEqual(sha(self.work / n["replaced"]), a01)        # the clip as it came is kept
        self.assertEqual(n["sha256"], sha(self.clips / "A01.mp4"))
        r = n["retimed"]
        self.assertEqual({k: r[k] for k in ("cadence", "phase", "source_steps", "double_steps", "step")},
                         {"cadence": 4, "phase": 3, "source_steps": 99, "double_steps": 24, "step": 1.25})
        self.assertEqual(r["made_between"], 100 - 25 - 1)            # every 4th frame, and the last, are the source's
        self.assertLess(max(r["fold_after"]) - min(r["fold_after"]), 0.12)
        self.assertAlmostEqual(r["speed"], 1.0, delta=0.03)

        self.assertTrue(notes["A02"]["gaps"])                         # the skip still goes to the mend
        self.assertNotIn("retimed", notes["A02"])
        self.assertNotIn("A03", notes)

        n = notes["A04"]                                              # retimed from the original, not the mend
        self.assertEqual((n["replaced"], n["replaced_sha256"], n["frames"]),
                         ("clips/old/A04.1.mp4", earlier["replaced_sha256"], 100))
        self.assertEqual(n["superseded"], dict(earlier, kept_as="clips/old/A04.2.mp4", kept_sha256=earlier["sha256"]))
        self.assertEqual(sha(self.clips / "old" / "A04.2.mp4"), earlier["sha256"])    # the mend is kept too

        said.clear()
        self.assertEqual(mend.run(self.film, log=said.append), {}, said)    # run again: all steady

    def test_a_flicker_mend_and_a_retime_follow_each_other(self):
        # --frames looks for nothing else, even in a clip with the cadence; the retime that comes after it follows
        # it, and a flicker made again in the retimed clip follows the retime: the journal walks all three
        write(str(self.clips / "A01.mp4"), at_24(glide(125, 2.4)))
        made = sha(self.clips / "A01.mp4")
        quiet = lambda *_: None
        out = mend.run(self.film, only=["A01"], frames=[50], log=quiet)
        first = out["A01"]
        self.assertEqual((first["gaps"], first["swapped"], first["frames"], first["replaced_sha256"]), ([], [50], 100, made))
        self.assertNotIn("retimed", first)

        second = mend.run(self.film, log=quiet)["A01"]               # the cadence is still there: retimed
        self.assertEqual((second["gaps"], second["retimed"]["phase"], second["replaced_sha256"]), ([], 3, first["sha256"]))
        self.assertEqual(second["follows"], first)

        third = mend.run(self.film, only=["A01"], frames=[30], log=quiet)["A01"]    # retimed, yet made again
        self.assertEqual((third["swapped"], third["replaced_sha256"], third["follows"]), ([30], second["sha256"], second))
        self.assertEqual(mend.chain(mend.notes(self.work)["A01"]), [first, second, third])
        self.assertEqual(third["sha256"], sha(self.clips / "A01.mp4"))
        self.assertEqual(mend.timing_gaps(third), [])                 # no frame was put back
        self.assertEqual(mend.run(self.film, log=quiet), {})          # run again: steady

    def test_a_dry_run_changes_nothing(self):
        write(str(self.clips / "A01.mp4"), at_24(glide(125, 2.4)))
        before = sha(self.clips / "A01.mp4")
        out = mend.run(self.film, dry_run=True, log=lambda *_: None)
        self.assertEqual(out["A01"]["retimed"]["phase"], 3)
        self.assertEqual(sha(self.clips / "A01.mp4"), before)
        self.assertFalse((self.clips / "mended.json").exists())


if __name__ == "__main__":
    unittest.main()
