"""The music ride under a spoken line (studio.mix): slow, shallow, held through the short pauses inside a passage."""
import unittest

import numpy as np

from studio import mix
from studio.mix import RATE, ride, spread


def voiced(*spans, seconds=40):
    v = np.zeros(seconds * RATE, bool)
    for a, b in spans:
        v[int(a * RATE):int(b * RATE)] = True
    return v


class RideTest(unittest.TestCase):
    def test_starts_ahead_of_the_line_and_ramps_slowly(self):
        r = ride(voiced((10, 14)))
        self.assertEqual(r[int(7.5 * RATE)], 0.0)                       # still open well before the line
        lead = int((10 - mix.RIDE_LEAD) * RATE)
        self.assertGreater(r[lead + 1], 0.0)                             # starts moving RIDE_LEAD s ahead
        self.assertAlmostEqual(float(r[int(10.05 * RATE)]), 1.0, places=6)   # fully down by the first word
        self.assertTrue(np.all(np.diff(r) <= 1.0 / (mix.RIDE_DOWN * RATE) + 1e-6))   # never faster than the down ramp
        self.assertTrue(np.all(np.diff(r) >= -1.0 / (mix.RIDE_UP * RATE) - 1e-6))    # never faster than the up ramp
        self.assertGreater(r[int(16 * RATE)], 0.0)                       # still coming back two seconds after the line
        self.assertEqual(r[int(18.5 * RATE)], 0.0)                       # back up within RIDE_UP s

    def test_short_pauses_are_bridged_long_ones_are_not(self):
        r = ride(voiced((5, 9), (11, 15), (25, 29)))
        self.assertTrue(np.all(r[int(9 * RATE):int(11 * RATE)] == 1.0))   # a 2 s pause inside the passage holds the ride
        self.assertEqual(r[int(20 * RATE)], 0.0)                         # a 10 s gap lets the music back up

    def test_a_breath_between_lines_of_a_passage_is_held(self):
        # the pauses inside a recited passage run 4.5-8 s: the music stays down through them instead of swelling back
        r = ride(voiced((5, 9), (16, 20)))
        self.assertTrue(np.all(r[int(9 * RATE):int(16 * RATE)] == 1.0))

    def test_spread_is_linear_between_blocks(self):
        blocks = np.array([0.0, 1.0, 1.0, 0.0], np.float32)
        k = mix.SR // RATE
        s = spread(blocks, 4 * k)
        self.assertEqual(s.shape, (4 * k,))
        self.assertAlmostEqual(float(s[k // 2]), 0.0, places=5)
        self.assertAlmostEqual(float(s[k + k // 2]), 1.0, places=5)
        self.assertTrue(0.0 < s[k] < 1.0)

    def test_the_dip_is_a_few_db(self):
        # the music is ridden down DUCK_MUSIC (plus half a louder cue's own gain), not the 12 dB it used to be
        self.assertGreaterEqual(mix.DUCK_MUSIC, -6.0)
        self.assertLessEqual(mix.DUCK_MUSIC, -3.0)


if __name__ == "__main__":
    unittest.main()


class PiecewiseTest(unittest.TestCase):
    """The mixer works a minute at a time to keep memory down: the results must be those of the whole-array forms."""

    def setUp(self):
        rng = np.random.default_rng(7)
        self.n = mix.SR * 125 + 777                     # more than two pieces, and a ragged end
        self.buses = [(rng.standard_normal((self.n, 2)) * 0.3).astype(np.float32) for _ in range(3)]

    def test_blocks_rms_of_a_sum_is_that_of_the_summed_bus(self):
        k = mix.SR // mix.RATE
        x = self.buses[0] + self.buses[1] + self.buses[2]
        m = len(x) // k
        whole = np.zeros(m + 1)
        whole[:m] = np.mean(np.square(x[: m * k], dtype=np.float64), axis=1).reshape(m, k).mean(1)
        np.testing.assert_array_equal(mix.blocks_rms(*self.buses), whole)

    def test_spread_matches_one_interpolation(self):
        k = mix.SR // mix.RATE
        blocks = np.random.default_rng(8).random(self.n // k + 1)
        whole = np.interp(np.arange(self.n, dtype=np.float64), np.arange(len(blocks)) * k + k / 2, blocks).astype(np.float32)
        np.testing.assert_array_equal(mix.spread(blocks, self.n), whole)

    def test_stem_and_its_level(self):
        import os
        import tempfile

        import soundfile as sf
        x = self.buses[0] * 4                            # goes past full scale: clipped in the file
        x[1000:60000] = 0
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
            sf.write(a, np.clip(x, -1, 1), mix.SR, subtype="PCM_16")
            mix.write_stem(b, x)
            self.assertEqual(open(a, "rb").read(), open(b, "rb").read())
        live = np.abs(x).max(1) > 1e-4
        self.assertEqual(mix.live_rms_db(x), round(float(mix.rms_db(x[live])), 1))
        self.assertEqual(mix.live_rms_db(np.zeros((1000, 2), np.float32)), -120.0)

    def test_limiter_gain_applied_in_place_is_the_limiter(self):
        x = self.buses[0] * 3
        y = x.copy()
        y *= mix.limiter_gain(y, -2.5)[:, None]
        np.testing.assert_array_equal(mix.limiter(x, -2.5), y)
        self.assertLessEqual(float(np.abs(y).max()), mix.db(-2.5) + 1e-6)
