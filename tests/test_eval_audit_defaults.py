"""eval_utils lineup and flags on a film that is not Tianmu: lineup finds the audit folder of the cut's own work
folder, and flags takes the lead's shots from --lead-pattern or the film, never silently from Tianmu's pattern."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval_utils import flags, lineup  # noqa: E402

SHOTS = [{"id": "A01", "still_brief": "ruined city walls in spring", "motion_brief": ""},
         {"id": "A03", "still_brief": "Du Fu looks at the flowers", "motion_brief": "tears in his eyes"},
         {"id": "A04", "still_brief": "close-up of the scholar", "motion_brief": "the scholar speaks"},
         {"id": "A05", "still_brief": "a bird leaves a branch", "motion_brief": ""}]
FILM = '''LIBAI = {libai!r}
{extra}
def all_shots():
    return [dict(id="A01"), dict(id="A03"), dict(id="A04", libai=True), dict(id="A05")]
'''


class LineupTest(unittest.TestCase):
    def test_the_audit_folder_comes_from_the_cut_or_work(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d) / "work" / "chunwang"
            (w / "out").mkdir(parents=True)
            cut = w / "out" / "chunwang.mp4"
            self.assertEqual(lineup.audit_dir(cut), w / "checks" / "audit")
            self.assertEqual(lineup.audit_dir(cut, Path(d) / "other"), Path(d) / "other" / "checks" / "audit")
            with self.assertRaises(SystemExit) as e:                 # no faces.json there yet: a clear stop
                lineup.main([str(cut)])
            self.assertIn("no faces.json in", str(e.exception))


class FlagsLeadTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def film(self, libai, extra=""):
        f = self.root / "film"
        f.mkdir(exist_ok=True)
        (f / "film.py").write_text(FILM.format(libai=libai, extra=extra))
        return f

    def test_a_pattern_given_is_used_as_before(self):
        ids, pat, _ = flags.lead_shots(SHOTS, flags.TIANMU_LEAD_PATTERN, None, self.root / "chunwang" / "checks")
        self.assertEqual((ids, pat), (["A03"], flags.TIANMU_LEAD_PATTERN))   # "his": Tianmu's pattern as it was

    def test_tianmu_default_only_in_tianmus_folder(self):
        ids, pat, note = flags.lead_shots(SHOTS, None, None, self.root / "work" / "tianmu" / "checks" / "audit")
        self.assertEqual(pat, flags.TIANMU_LEAD_PATTERN)
        with self.assertRaises(SystemExit) as e:
            flags.lead_shots(SHOTS, None, None, self.root / "work" / "chunwang" / "checks" / "audit")
        self.assertIn("--lead-pattern", str(e.exception))

    def test_the_film_gives_the_name_and_the_marked_shots(self):
        f = self.film("Du Fu, the Tang dynasty poet, as a real Chinese actor of about 45")
        ids, pat, _ = flags.lead_shots(SHOTS, None, f, self.root)
        self.assertEqual(ids, ["A03", "A04"])          # A03 by name, A04 by libai=True
        f = self.film("a gaunt 45-year-old Tang scholar in a worn grey robe")   # a description, not a name
        ids, pat, note = flags.lead_shots(SHOTS, None, f, self.root)
        self.assertEqual((ids, pat), (["A04"], None))
        self.assertIn("no name", note)
        ids, _, _ = flags.lead_shots(SHOTS, "the scholar", f, self.root)
        self.assertEqual(ids, ["A04"])
        f = self.film("a gaunt scholar", 'LEAD_PATTERN = r"scholar|Du Fu"')
        ids, pat, _ = flags.lead_shots(SHOTS, None, f, self.root)
        self.assertEqual((ids, pat), (["A03", "A04"], "scholar|Du Fu"))


if __name__ == "__main__":
    unittest.main()
