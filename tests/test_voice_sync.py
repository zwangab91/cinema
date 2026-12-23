import unittest

import numpy as np

from studio.voice_sync import locate, measure


class MatchTest(unittest.TestCase):
    def setUp(self):
        self.ref = np.random.default_rng(307).normal(size=100)
        self.render = np.zeros((510, 2))
        self.render[108:208] = self.ref[:, None] * [.2, .4] + .6
        self.render[410:] = self.ref[:, None] * .1

    def test_inclusive_bounds_and_clipped_search(self):
        for target, radius, exact in [(100, 8, 108), (116, 8, 108), (108, 0, 108),
                                      (0, 108, 108), (494, 84, 410), (410, 0, 410)]:
            with self.subTest(target=target):
                pos, score = locate(self.render, self.ref, target, radius)
                self.assertEqual(pos, exact)
                self.assertAlmostEqual(score, 1)

    def test_earliest_tied_peak(self):
        x = np.zeros(700)
        x[115:215] = .004 * self.ref + .068
        x[430:530] = .1 * self.ref
        pos, score = locate(x, self.ref, 270, 295)
        self.assertEqual(pos, 115)
        self.assertAlmostEqual(score, 1)

    def test_bad_windows_and_silence(self):
        for ref, target, radius in [(self.ref, 0, 1), (self.ref, 480, 3), (self.ref, -1, 9),
                                    (self.ref, 510, 200), (self.ref, 110, -1), (self.ref, .2, 1),
                                    ([1, 1], 110, 1), ([0, np.nan], 110, 1), ([], 1, 1),
                                    (np.zeros((10, 3)), 120, 0)]:
            with self.subTest(target=target, size=len(ref)), self.assertRaises(ValueError):
                locate(self.render, ref, target, radius)

    def test_local_gain_and_noise(self):
        x = np.random.default_rng(17).normal(size=10000)
        x[210:310] += .8 * self.ref
        x[7010:7110] = .01 * self.ref + .0005 * x[7010:7110]
        offset, quality = locate(x, np.column_stack([self.ref] * 2), 3500, 5200)
        self.assertEqual(offset, 7010)
        self.assertGreater(quality, .99)


class EntranceTest(unittest.TestCase):
    def setUp(self):
        self.ref = np.random.default_rng(241).normal(size=250)
        self.mix = np.zeros(10000)
        self.mix[6303:6553] = .1 * self.ref
        self.timeline = dict(fps=7, frames=14,
                             shots=[dict(key="dawn", id="city", cut_frame=0),
                                    dict(key="dusk", id="city", cut_frame=10)],
                             vo=[dict(id="verse", sample=6299)])
        self.rows = [dict(id="verse", at=13), dict(id="verse", at=9)]
        self.anchors = {"verse": "dusk"}
        self.refs = {"verse": self.ref}

    def check(self, rate=4410):
        return measure(self.timeline, self.rows, self.anchors, self.mix, self.refs,
                       rate=rate, radius=60)

    def test_first_caption_and_distinct_visits_to_same_image(self):
        row, = self.check()
        self.assertEqual((row.frame, row.target), (10, 6300))
        self.assertEqual((row.voice_offset, row.caption_offset, row.measured_offset), (-1, -1, 3))
        self.assertAlmostEqual(row.correlation, 1)

    def test_round_once(self):
        row, = self.check(4412)
        self.assertEqual(row.target, 6303)
        self.assertEqual(row.measured_offset, 0)

    def test_missing_entries_do_not_disappear(self):
        for group in [self.rows, self.refs, self.anchors, self.timeline["shots"], self.timeline["vo"]]:
            item = group.copy()
            group.clear()
            with self.assertRaises(ValueError):
                self.check()
            if isinstance(item, list):
                group.extend(item)
            else:
                group.update(item)

    def test_duplicates_and_bad_coordinates(self):
        for group in [self.timeline["vo"], self.timeline["shots"]]:
            group.append(group[0])
            with self.assertRaises(ValueError):
                self.check()
            group.pop()
        for row, field, bad in [(self.timeline["vo"][0], "sample", True),
                                (self.timeline["shots"][1], "cut_frame", 14),
                                (self.rows[0], "at", -1), (self.timeline, "fps", 0)]:
            good = row[field]
            row[field] = bad
            with self.assertRaises(ValueError):
                self.check()
            row[field] = good
