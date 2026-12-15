"""The shot grade (ASC CDL) as studio.edit applies it: the arithmetic the site's preview (ui/src/cdl.ts) also does."""
import unittest

import numpy as np

from studio.edit import apply_cdl, cdl_tables

IDENTITY = {"slope": [1, 1, 1], "offset": [0, 0, 0], "power": [1, 1, 1], "sat": 1}


class CdlTest(unittest.TestCase):
    def frame(self):
        v = np.arange(256)
        return np.stack([v, v[::-1], (v * 7) % 256], axis=-1).astype(np.uint8)[None]  # 1 x 256 x 3

    def test_identity_changes_nothing(self):
        f = self.frame()
        self.assertTrue(np.array_equal(apply_cdl(f, cdl_tables(IDENTITY), 1.0), f))

    def test_slope_offset_power_per_channel(self):
        g = {"slope": [2, 1, 1], "offset": [0, 0.1, 0], "power": [1, 1, 2], "sat": 1}
        out = apply_cdl(self.frame(), cdl_tables(g), 1.0)[0]
        x = np.arange(256) / 255
        near = lambda a, b: np.abs(a.astype(int) - b).max() <= 1  # 8-bit rounding of a half
        self.assertTrue(near(out[:, 0], np.round(np.clip(x * 2, 0, 1) * 255)))  # slope, clamped at white
        self.assertEqual(out[200, 0], 255)
        self.assertTrue(near(out[:, 1], np.round(np.clip(x[::-1] + 0.1, 0, 1) * 255)))  # offset
        b = ((np.arange(256) * 7) % 256) / 255
        self.assertTrue(near(out[:, 2], np.round(b ** 2 * 255)))  # power

    def test_saturation_keeps_luma_and_zero_is_grey(self):
        f = np.array([[[200, 40, 90]]], np.uint8)
        grey = apply_cdl(f, cdl_tables(IDENTITY), 0.0)[0, 0]
        y = (0.2126 * 200 + 0.7152 * 40 + 0.0722 * 90)
        self.assertTrue(all(abs(int(c) - y) <= 1 for c in grey))
        more = apply_cdl(f, cdl_tables(IDENTITY), 1.5)[0, 0]
        self.assertGreater(int(more[0]) - int(more[1]), 200 - 40)  # further from grey


if __name__ == "__main__":
    unittest.main()
