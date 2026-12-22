import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from studio import printmaster as pm


class MasterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "new"
        sr = pm.RATE
        t = np.arange(2 * sr) / sr
        x = .10 * np.stack([np.sin(2 * np.pi * t * f) for f in (440, 554)], axis=1)
        self.tracks = {k: np.zeros_like(x) for k in pm.STEMS}
        self.tracks["music"][:] = x
        self.tracks["vo"][3000:-3000] = .4 * x[3000:-3000, ::-1]
        self.tracks["vo"][sr] = [-1.55, 2.4]
        self.tracks["sfx"][sr] = [1.55, -2.4]

    def test_exact_stem_sum_and_linked_gain(self):
        report = pm.print_master(self.tracks, self.out)
        self.assertEqual(report["samples"], pm.RATE * 2)
        self.assertAlmostEqual(report["after"]["lufs"], -16, delta=.21)
        self.assertLessEqual(report["after"]["dbtp"], -1.75)
        self.assertGreater(report["max_reduction_db"], 7)
        self.assertFalse(sf.read(self.out / "amb.wav")[0].any())
        self.assertGreater(np.max(np.abs(sf.read(self.out / "vo.wav")[0])), .25)
        with self.assertRaises(FileExistsError):
            pm.print_master(self.tracks, self.out)
        with sf.SoundFile(self.out / "amb.wav", "r+") as f:
            f.seek(170)
            f.write(np.array([[256, 0]], dtype=np.int32))
        with self.assertRaisesRegex(ValueError, "nonzero"):
            pm.verify(self.out)

    def test_oversampled_peaks_at_block_edges(self):
        rng = np.random.default_rng(987)
        x = rng.random((pm.BLOCK + 256, 2)) * 2 - 1
        y = np.abs(resample_poly(x, 4, 1, axis=0)).reshape(-1, 8).max(axis=1)
        np.testing.assert_allclose(pm._peaks(x), y, atol=1e-6)

    def test_gain_respects_peaks_at_both_ends(self):
        x = np.zeros(pm.RATE, np.float32)
        x[[0, 16000, 24000, -1]] = [1.2, 2.5, .10, 1.78]
        g = pm._gain(x, 2, -2)
        self.assertLessEqual((x * g).max(), 10 ** (-2 / 20) + 1e-6)
        self.assertAlmostEqual(g[24000], 10 ** (2 / 20), places=5)

    def test_invalid_track_sets(self):
        x = self.tracks["music"]
        for bad in (x[:-1], x[:, 0], x * np.nan, x.astype(int)):
            with self.assertRaises(ValueError):
                pm.print_master(dict(self.tracks, vo=bad), self.out)
        with self.assertRaises(ValueError):
            pm.print_master({}, self.out)
        with self.assertRaises(ValueError):
            pm.print_master({k: np.zeros_like(x) for k in pm.STEMS}, self.out)


if __name__ == "__main__":
    unittest.main()
