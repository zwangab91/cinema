import unittest

from studio.continuity import audit, joins, FIELDS


class Continuity(unittest.TestCase):
    def setUp(self):
        self.tl = dict(fps=24, duration=15, shots=[
            dict(id="a", start=0, dur=4), dict(id="b", start=4, dur=7, xfade=1),
            dict(id="c", start=12, dur=3)],
            vo=[dict(id="v", t=3, dur=2)])
        self.report = joins(self.tl)

    def test_timing_voice_and_context(self):
        first, last = self.report["joins"]
        self.assertEqual(first["frame"], 96)
        self.assertEqual(first["overlap_frames"], 24)
        self.assertEqual(first["voice_across"], ["v"])
        self.assertEqual(last["gap_frames"], 24)
        self.assertEqual(last["context"], [9, 15])
        self.assertTrue(audit(self.tl, self.report))

    def test_motion_requires_a_testable_plan(self):
        for row in self.report["joins"]:
            row.update(dict.fromkeys(FIELDS, "reviewed"))
            row["decision"] = "keep"
        self.assertFalse(audit(self.tl, self.report))
        self.report["joins"][0]["decision"] = "regenerate_pair"
        self.assertIn("motion_prompt", audit(self.tl, self.report)[0])

    def test_stale_input_detected(self):
        self.tl["shots"][1]["start"] += 0.5
        self.assertTrue(any("stale" in x for x in audit(self.tl, self.report)))
        self.tl["shots"][1]["start"] = 0
        with self.assertRaises(ValueError):
            joins(self.tl)
