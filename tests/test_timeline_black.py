"""A shot that opens on black with its card ("两年后　东鲁"): the black is a gap in the picture, the shot before fades
out into it, and the card stands on the black instead of over the shot."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from studio import load_film, timeline, titles

HERE = Path(__file__).resolve().parent


class DemoFilm(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        film_dir = Path(tmp.name) / "films" / "demo"
        film_dir.mkdir(parents=True)
        shutil.copyfile(HERE / "demo_film.py", film_dir / "film.py")
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(Path(tmp.name) / "work")})
        env.start()
        self.addCleanup(env.stop)
        self.film = load_film(film_dir)

    def shots(self, tl):
        return {s["id"]: s for s in tl["shots"]}


class BlackCard(DemoFilm):
    def test_black_before_a_shot_with_its_card(self):
        before = timeline.build(self.film)
        a05 = next(s for s in self.film.SHOTS["act1"] if s["id"] == "A05")
        a05.update(black=3.0, card=("两年后　东鲁", "Two years later"), trans="fade_in")
        after = timeline.build(self.film)
        b, a = self.shots(before), self.shots(after)
        self.assertAlmostEqual(a["A05"]["start"], a["A04"]["start"] + a["A04"]["dur"] + 3.0, places=3)
        self.assertAlmostEqual(a["A06"]["start"] - b["A06"]["start"], 3.0, places=3)     # everything after moves on
        self.assertEqual(a["A04"]["out_fade"], ["black", timeline.BLACK_OUT])
        self.assertEqual(a["A05"]["fade"], ["black", 2.4])
        cards = [t for t in after["titles"] if t["kind"] in ("card", "slate") and t["args"][0] == "两年后　东鲁"]
        self.assertEqual(len(cards), 1)                                                   # on the black, not again
        self.assertEqual(cards[0]["kind"], "slate")                                       # in the middle of the frame
        self.assertGreaterEqual(cards[0]["t0"], a["A04"]["start"] + a["A04"]["dur"])
        self.assertLessEqual(cards[0]["t1"], a["A05"]["start"])
        voice = {v["shot"]: v["t"] for v in after["vo"]}
        self.assertAlmostEqual(voice["A05"] - a["A05"]["start"], a05["vo_at"], places=3)  # the line moves with its shot

    def test_a_shot_that_comes_up_out_of_black_or_white_takes_the_shot_before_down_into_it(self):
        shots = {s["id"]: s for act in self.film.SHOTS.values() for s in act}
        shots["A03"]["trans"], shots["A05"]["trans"] = "fade_in_fast", "white_in"
        a = self.shots(timeline.build(self.film))
        self.assertEqual(a["A02"]["out_fade"], list(timeline.DIP_OUT["fade_in_fast"]))
        self.assertEqual(a["A04"]["out_fade"], ["white", 1.0])
        self.assertIsNone(a["A03"]["out_fade"])                                          # a cut into the next


if __name__ == "__main__":
    unittest.main()


class ChapterMark(DemoFilm):
    """The act's chapter mark (top right) and the act's first line (bottom) are not on screen together."""

    def mark_and_line(self, tl):
        start = next(s["start"] for s in tl["shots"] if s["id"] == "A01")
        act = next(t for t in tl["titles"] if t["kind"] == "act")
        sub = next(t for t in tl["titles"] if t["kind"] == "sub" and t["t0"] >= start)
        return act, sub

    def test_the_chapter_mark_leaves_before_the_first_line(self):
        a01 = next(s for s in self.film.SHOTS["act1"] if s["id"] == "A01")
        a01.update(vo_at=4.6, dur=10)
        act, sub = self.mark_and_line(timeline.build(self.film))
        self.assertLessEqual(act["t1"], sub["t0"])
        self.assertGreaterEqual(act["t1"] - act["t0"], 2.6)

    def test_an_early_line_still_leaves_the_mark_long_enough_to_read(self):
        act, sub = self.mark_and_line(timeline.build(self.film))       # A01's line at 1.0 s
        self.assertAlmostEqual(act["t1"] - act["t0"], 2.6, places=3)

    def test_a_line_can_go_at_the_top(self):
        a02 = next(s for s in self.film.SHOTS["act1"] if s["id"] == "A02")
        a02["sub_top"] = True
        tl = timeline.build(self.film)
        start = next(s["start"] for s in tl["shots"] if s["id"] == "A02")
        subs = [t for t in tl["titles"] if t["kind"] == "sub"]
        self.assertEqual([bool(t.get("top")) for t in subs], [t["t0"] >= start and t["t0"] < start + 5 for t in subs])
