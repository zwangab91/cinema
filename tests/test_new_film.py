"""What a second film gets from the studio, with nothing of Tianmu's in it: its own credits, its own words on paper,
its own lead's wording and shot leads, checklists, and sound names that fail at the timeline, not at the mix.

The new film is tests/demo_film.py; Tianmu's own outputs are checked to be what they were.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from studio import cli, load_film, sounds, stills, timeline, titles  # noqa: E402
from studio import plan as planning  # noqa: E402
from studio.routes import FilmError  # noqa: E402

HERE = Path(__file__).resolve().parent
TIANMU = HERE.parent / "films" / "tianmu"
TIANMU_INTRO = ("Every line of the poem is recited once, in order, over the shot that pictures it. The prologue and "
                "the three spoken lines outside the poem set the scene: Li Bai, dismissed from the court in 744, tells "
                "the dream to friends at a farewell banquet the following year.")


class Films(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        film_dir = self.root / "films" / "demo"
        film_dir.mkdir(parents=True)
        shutil.copyfile(HERE / "demo_film.py", film_dir / "film.py")
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": str(self.root / "work"),
                                           "CINEMA_MODELS": str(self.root / "models")})
        env.start()
        self.addCleanup(env.stop)
        self.film = load_film(film_dir)

    def shot(self, sid):
        return next(s for s in self.film.SHOTS["act1"] if s["id"] == sid)

    def export(self, film):
        out = self.root / "export"
        out.mkdir(exist_ok=True)
        film.__dir_path__ = out
        with contextlib.redirect_stdout(io.StringIO()):
            cli.export(film)
        return (out / "screenplay.md").read_text(), json.loads((out / "shots.json").read_text())


class Credits(Films):
    def test_a_new_film_names_its_own_poem_and_never_tianmus(self):
        rows = timeline.credit_rows(self.film)
        self.assertEqual(rows[0], ("原诗", "Poem", "佚名《试片》"))
        self.assertEqual(rows[4], ("音效", "Sound", timeline.SOUND_CREDIT))
        self.assertNotIn("天姥", json.dumps(rows, ensure_ascii=False))
        self.film.CREDITS = dict(self.film.CREDITS, poem="杜甫《春望》（至德二载）", sound="采录 · 程序合成")
        rows = timeline.credit_rows(self.film)
        self.assertEqual((rows[0][2], rows[4][2]), ("杜甫《春望》（至德二载）", "采录 · 程序合成"))
        credits = next(e for e in timeline.build(self.film)["titles"] if e["kind"] == "credits")
        self.assertEqual(tuple(credits["args"][0][0]), ("原诗", "Poem", "杜甫《春望》（至德二载）"))

    def test_tianmus_credits_are_what_they_were(self):
        rows = timeline.credit_rows(load_film(TIANMU))
        self.assertEqual(rows[0], ("原诗", "Poem", "李白《梦游天姥吟留别》"))
        self.assertEqual(rows[4], ("音效", "Sound", "Freesound 采录，每条均为 CC0 1.0 (据 FSD50K 元数据) · 程序合成"))

    def test_the_poem_page_byline_is_the_films(self):
        said = []

        def line(text, *a, **k):
            said.append(text)
            return Image.new("RGBA", (40, 20), (0, 0, 0, 0))
        with mock.patch.object(titles, "line", line):
            titles.poem_page(self.film)
            self.assertIn("唐 · 佚名", said)
            self.film.CREDITS = dict(self.film.CREDITS, poem_by="宋 · 苏轼")
            said.clear()
            titles.poem_page(self.film)
            self.assertIn("宋 · 苏轼", said)


class Screenplay(Films):
    def test_a_new_film_gets_none_of_tianmus_words(self):
        md, _ = self.export(self.film)
        self.assertNotIn("Li Bai, dismissed", md)
        self.assertNotIn("李白 Li Bai: ", md)                 # its libai_intro line has no speaker named
        self.assertIn("> **诸君，且听我一梦。**", md)

    def test_its_own_intro_and_speakers(self):
        self.film.SCREENPLAY = dict(intro="Du Fu, in occupied Chang'an, sees the spring.",
                                    speakers={"friend": "友人 Friend", "libai_intro": "杜甫 Du Fu"})
        md, _ = self.export(self.film)
        self.assertIn("\n\nDu Fu, in occupied Chang'an, sees the spring.\n\n", md)
        self.assertIn("> 杜甫 Du Fu: **诸君，且听我一梦。**", md)
        self.assertIn("> 友人 Friend: **何日再会？**", md)

    def test_tianmus_words_moved_into_its_film(self):
        film = load_film(TIANMU)
        self.assertEqual(film.SCREENPLAY["intro"], TIANMU_INTRO)
        self.assertEqual(film.SCREENPLAY["speakers"], {"eunuch": "宦官 Eunuch", "friend": "友人 Friend",
                                                       "libai_intro": "李白 Li Bai"})


class Checklists(Films):
    def test_a_shots_checklists_go_to_shots_json_only_where_it_has_them(self):
        self.shot("A01")["key_frame_checks"] = ["the sea fills the lower half", "no boat"]
        self.shot("A01")["clip_checks"] = ["the mist drifts left to right"]
        _, shots = self.export(self.film)
        by_id = {s["id"]: s for s in shots["shots"]}
        self.assertEqual(by_id["A01"]["key_frame_checks"], ["the sea fills the lower half", "no boat"])
        self.assertEqual(by_id["A01"]["clip_checks"], ["the mist drifts left to right"])
        self.assertFalse({"key_frame_checks", "clip_checks"} & set(by_id["A02"]))

    def test_a_checklist_is_a_list_of_sentences(self):
        self.shot("A01")["clip_checks"] = "the mist drifts"
        with self.assertRaises(ValueError):
            self.export(self.film)


class Leads(Films):
    def test_a_film_words_its_own_lead(self):
        """A lead who is not a bearded man: the film's POSE_LEAD, SHEET_LEAD and REF_LEAD replace the studio's in the
        key frames, the second poses, the other looks, and in a retake's prompt as the plan wraps it."""
        self.film.LIBAI_SHEETS = {"dream": "her hair is loose"}
        self.film.POSE_LEAD = "The same film frame a few seconds later, the same woman. Only her pose has changed. "
        self.film.SHEET_LEAD = "The same character sheet: the same actress. Only this is different: "
        self.film.REF_LEAD = "The woman in this scene is the woman in the reference image. "
        jobs = {name: prompt for name, prompt, _ in stills.jobs(self.film)}
        self.assertTrue(jobs["REF_libai_dream"].startswith(self.film.SHEET_LEAD + "Her hair is loose."))
        self.assertTrue(jobs["A02b"].startswith(self.film.POSE_LEAD + "He raises his cup."))
        self.assertIn(self.film.REF_LEAD.strip(), jobs["A02"])
        text = json.dumps(jobs)
        for studio_words in (stills.POSE_LEAD, stills.SHEET_LEAD, stills.REF_LEAD):
            self.assertNotIn(studio_words.strip(), text)
        by_name = {name: shot for name, _, shot in stills.jobs(self.film)}
        self.assertEqual(planning._still_wrap(self.film, "A02b", by_name["A02b"])("she smiles"),
                         self.film.POSE_LEAD + "She smiles. " + stills.POSE_TAIL)
        self.assertEqual(planning._still_wrap(self.film, "REF_libai_dream", by_name["REF_libai_dream"])("a red sash"),
                         self.film.SHEET_LEAD + "A red sash. " + stills.SHEET_TAIL)

    def test_a_shot_can_have_its_own_lead(self):
        """An empty landscape in a film whose lead is written for scenes with people: the shot's still_lead begins its
        prompt, and a prompt given for it that already begins so is taken as it is, not wrapped again."""
        lead = "A real landscape photograph of Tang dynasty China, no people anywhere in the frame."
        a01 = dict(self.shot("A01"), still_lead=lead)
        self.assertTrue(stills.prompt_for(self.film, a01).startswith(lead + " A misty sea at dawn."))
        wrap = planning._still_wrap(self.film, "A01", a01)
        given = lead + " A grey sea under rain. No boats."
        self.assertEqual(wrap(given), given)
        self.assertTrue(wrap("a grey sea").startswith(lead + " A grey sea."))
        none = dict(self.shot("A01"), still_lead="")
        self.assertTrue(stills.prompt_for(self.film, none).startswith("A misty sea at dawn."))
        self.assertTrue(planning._still_wrap(self.film, "A01", none)("a grey sea").startswith("A grey sea."))
        him = dict(self.shot("A02"), still_lead="")
        self.assertTrue(stills.prompt_for(self.film, him).startswith(stills.REF_LEAD))

    def test_tianmus_shot_function_passes_other_fields_through(self):
        film = load_film(TIANMU)
        s = film.S("X01", 5, "a", "b", ref_lead="r", sheet="dream", clip_in=6, still_lead="l", clip_checks=["c"])
        self.assertEqual((s["ref_lead"], s["sheet"], s["clip_in"], s["still_lead"], s["clip_checks"]),
                         ("r", "dream", 6, "l", ["c"]))
        self.assertFalse({"ref_lead", "still_lead", "clip_checks"} & set(film.S("X02", 5, "a", "b")))


class Sounds(Films):
    def test_an_unknown_name_stops_the_timeline_and_the_export(self):
        path = self.film.__dir_path__ / "film.py"          # in the script itself: the command line loads it anew
        text = path.read_text()
        for old, new in (('vo="1a", trans="fade_in"', 'vo="1a", amb=["birds"], trans="fade_in"'),
                         ('pose2=("he raises his cup", 2.0, 1.5)',
                          'pose2=("he raises his cup", 2.0, 1.5), sfx=[("crow", 0.5, -6)]')):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        path.write_text(text)
        self.film = load_film(self.film.__dir_path__)
        with self.assertRaises(FilmError) as e:
            timeline.build(self.film)
        msg = str(e.exception)
        self.assertIn("A01: ambience 'birds'", msg)
        self.assertIn("A02: effect 'crow'", msg)
        self.assertIn("birds_day", msg)                 # the names it can have
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["export", str(self.film.__dir_path__)]), 2)
        self.assertIn("ambience 'birds'", err.getvalue())
        self.assertFalse((self.film.__dir_path__ / "shots.json").exists())

    def test_every_name_can_be_made(self):
        from studio import foley, samples
        self.assertEqual((foley.AMBIENCES, foley.EFFECTS), (sounds.AMBIENCES, sounds.EFFECTS))
        self.assertLessEqual(set(samples.AMB), set(sounds.AMBIENCES))
        self.assertLessEqual(set(samples.SFX), set(sounds.EFFECTS))
        for name in sounds.AMBIENCES:               # no recordings in this test's models folder: all synthesised
            self.assertEqual(foley.amb(name, 0.2).shape, (int(0.2 * foley.SR), 2), name)
        for name in sounds.EFFECTS:
            x, _ = foley.sfx(name)
            self.assertEqual(x.ndim, 2, name)

    def test_the_listing_and_the_mix_record_say_what_is_synthesised(self):
        self.assertEqual(sounds.made_by("ambience", "wind_soft"), sounds.NOT_ON_DISK)
        self.assertEqual(sounds.made_by("ambience", "room_hall"), sounds.SYNTHESIS)
        self.assertEqual(sounds.made_by("effect", "gibbon"), sounds.SYNTHESIS)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(sounds.main([]), 0)
        self.assertIn("room_hall", out.getvalue())
        self.assertIn(sounds.SYNTHESIS, out.getvalue())
        from studio import mix
        tl = {"amb": [{"name": "wind_soft"}, {"name": "room_hall"}, {"name": "wind_soft"}],
              "sfx": [{"name": "gong"}, {"name": "gibbon"}]}
        with contextlib.redirect_stdout(io.StringIO()) as said:
            got = mix.synthesized(tl)
        self.assertEqual(got, {"ambiences": {"wind_soft": sounds.NOT_ON_DISK, "room_hall": sounds.SYNTHESIS},
                               "effects": {"gong": sounds.NOT_ON_DISK, "gibbon": sounds.SYNTHESIS}})
        self.assertIn("gong, wind_soft", said.getvalue())


if __name__ == "__main__":
    unittest.main()
