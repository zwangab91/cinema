"""The end credits: the page naming the models can be left out (film.CREDITS["card"] = False); the poem page and the
end card stay, the end card following the poem page at once."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from studio import load_film, timeline
from studio.routes import FilmError

HERE = Path(__file__).resolve().parent


class Credits(unittest.TestCase):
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

    def end(self, tl):
        c0 = tl["credits"]["t0"]
        return {t["kind"]: (round(t["t0"] - c0, 3), round(t["t1"] - c0, 3)) for t in tl["titles"]
                if t["t0"] >= c0 and t["kind"] in ("poem", "credits", "end")}

    def test_the_page_is_shown_unless_the_film_leaves_it_out(self):
        self.film.CREDITS = dict(self.film.CREDITS, dur=40)
        self.assertEqual(self.end(timeline.build(self.film)),
                         {"poem": (1.0, 19.0), "credits": (20.0, 33.5), "end": (34.5, 39.0)})

    def test_without_the_page_the_end_card_follows_the_poem(self):
        self.film.CREDITS = dict(self.film.CREDITS, dur=25.5, card=False)
        tl = timeline.build(self.film)
        self.assertEqual(self.end(tl), {"poem": (1.0, 19.0), "end": (20.0, 24.5)})
        self.assertAlmostEqual(tl["duration"] - tl["credits"]["t0"], 25.5, places=3)

    def test_an_end_card_too_short_is_refused(self):
        self.film.CREDITS = dict(self.film.CREDITS, dur=22, card=False)
        with self.assertRaises(FilmError):
            timeline.build(self.film)


if __name__ == "__main__":
    unittest.main()
