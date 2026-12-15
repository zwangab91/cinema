"""The shot grade (ASC CDL) as studio.edit applies it: the arithmetic the site's preview (ui/src/cdl.ts) also does."""
import json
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


# ------------------------------------------------------------------------------------- the site and the runner
from studio.webapp import films as F  # noqa: E402

GRADE = {"slope": [1.1, 1.0, 0.9], "offset": [0.01, 0.0, -0.01], "power": [1.0, 1.0, 1.05], "sat": 0.9}


class EditsTest(unittest.TestCase):
    def test_a_grade_and_a_drawn_note_are_kept_and_bad_ones_dropped(self):
        e = F.clean_edits({"format": 2, "shots": {
            "A01": {"grade": GRADE, "marks": [{"frame": 3, "where": "clip", "note": "", "draw": [{"p": [0.1, 0.2, 0.3, 0.4]}]}]},
            "A02": {"grade": {"slope": [9, 1, 1], "offset": [0, 0, 0], "power": [1, 1, 1], "sat": 1}},   # slope out of bounds
            "A03": {"grade": {"slope": [1, 1], "offset": [0, 0, 0], "power": [1, 1, 1], "sat": 1}},      # two channels
            "A04": {"marks": [{"frame": 1, "where": "film", "note": "x", "draw": [{"p": [2, 0]}, {"p": [0.5]}, "no"]}]}}})
        self.assertEqual(e["shots"]["A01"]["grade"], GRADE)
        self.assertEqual(e["shots"]["A01"]["marks"][0]["draw"], [{"p": [0.1, 0.2, 0.3, 0.4]}])
        self.assertNotIn("A02", e["shots"])
        self.assertNotIn("A03", e["shots"])
        self.assertNotIn("draw", e["shots"]["A04"]["marks"][0])

    def test_a_grade_merges_like_any_shot_field(self):
        from studio.webapp.desk import merge_edits
        start = {"format": 2, "shots": {"A01": {"note": "n"}}}
        mine = {"format": 2, "shots": {"A01": {"note": "n", "grade": GRADE}}}
        theirs = {"format": 2, "shots": {"A01": {"note": "n2"}}}
        out, conflicts = merge_edits(start, mine, theirs)
        self.assertEqual(out["shots"]["A01"], {"note": "n2", "grade": GRADE})
        self.assertEqual(conflicts, [])

    def test_the_order_and_the_plan_settings_take_it(self):
        from studio import plan
        from studio.webapp.apply import order_of
        self.assertEqual(order_of({"format": 2, "shots": {"A01": {"grade": GRADE}}})["grades"], {"A01": GRADE})
        self.assertEqual(plan.check_grade(GRADE, "grade['A01']"), GRADE)
        for bad in ({"slope": [1, 1, 1]}, dict(GRADE, sat=-1), dict(GRADE, power=[0, 1, 1]), dict(GRADE, slope=[1, True, 1])):
            with self.assertRaises(plan.FilmError):
                plan.check_grade(bad, "grade['A01']")


try:
    from tests.test_site import RunFixtures
except ImportError:  # run alone from the tests folder
    from test_site import RunFixtures


class RunGradeTest(RunFixtures):
    def test_a_grade_is_written_to_production_rebuilds_the_picture_and_is_cleared(self):
        self.draft(shots={"A01": {"grade": GRADE, "note": "cooler"}})
        out, said = self.apply(draft=True, yes=True)
        self.assertEqual(out["saved"], 2)
        steps = [c[0][0] for c in self.calls]
        self.assertEqual(steps, ["studio.timeline", "studio.edit"])          # no mix: the sound did not change
        self.assertEqual(self.calls[0][1]["grade"], {"A01": GRADE})          # what the timeline read
        rec = self.st.record("films", "reel")
        self.assertEqual(rec["label"], "Applied: 1 shot grade")
        self.assertEqual(json.loads(rec["records"]["production.json"]), {"grade": {"A01": GRADE}})
        self.assertEqual(json.loads(rec["records"][F.EDITS])["shots"], {"A01": {"note": "cooler"}})
        self.assertIn("A01 graded", rec["records"]["notes/CHANGES.md"])
        self.assertIn("grade: A01", said)
        v = F.build(rec)
        self.assertEqual(next(s for s in v["shots"] if s["id"] == "A01")["grade"], GRADE)

    def test_a_grade_alone_is_work_to_run(self):
        from studio.webapp import stages
        self.draft(shots={"A01": {"grade": GRADE}})
        p = self.desk.pending("films", "reel")
        self.assertTrue(p["todo"])
        self.assertEqual(p["estimate"]["grades"], 1)
        d, _ = self.desk.draft_of("films", "reel")
        self.assertEqual(stages.estimate(self.st.record("films", "reel"), d["edits"])["grades"], 1)
