"""studio.edit's parts: a part is rendered again only when something it shows changes, and a part is replaced, with
its .sig, only once its new render is whole."""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

from studio import edit

FPS = 24


def film_ns(slug="parts", **kw):
    """What studio.edit reads of a film: its slug, and the words the main title and the poem page are drawn from."""
    film = types.SimpleNamespace(SLUG=slug, TITLE_ZH="试片", TITLE_EN="Test Reel", SUBTITLE_EN="six shots",
                                 AUTHOR_ZH="佚名", AUTHOR_EN="Anonymous", CREDITS=dict(dur=40),
                                 POEM=[(1, [("1a", "海客谈瀛洲，", "Seafarers speak of Yingzhou,")])])
    for k, v in kw.items():
        setattr(film, k, v)
    return film


def timeline(n=24):
    """A timeline as studio.timeline builds it: n shots of 7-9 s, a dissolve every fourth, a subtitle on each, the
    main title on the first, a gloss on S07 and a subtitle at the top beside it (across the 60 s mark between two
    parts), then the poem, the credits and the end on black. 192 s of shots and 40 of credits: 8 parts of 30 s."""
    shots, titles, t = [], [], 0.0
    for i in range(n):
        dur, x = 7.0 + i % 3, (1.0 if i % 4 == 1 else 0.0)
        if shots and x:
            shots[-1]["tail"] = x / 2
        shots.append(dict(id=f"S{i:02d}", act="a", start=t, dur=dur, trans="dissolve" if x else "cut", xfade=x,
                          head=x / 2, tail=0.0, fade=["black", 1.0] if i == 0 else None, out_fade=None))
        titles.append(dict(kind="sub", t0=t + 1.0, t1=t + 4.0, fin=0.35, fout=0.6, args=[f"行{i}", f"line {i}"]))
        t += dur
    shots[-1]["out_fade"] = ["black", 3.0]
    titles.append(dict(kind="title", t0=1.2, t1=6.4, fin=2.2, fout=1.4, args=[]))
    s7 = shots[7]                                           # 55-63 s
    titles.append(dict(kind="gloss", t0=s7["start"] - 1.0, t1=s7["start"] + 3.5, fin=0.7, fout=0.8, args=["吴越", "Wu-Yue"]))
    titles.append(dict(kind="sub", t0=s7["start"] + 3.2, t1=s7["start"] + 8.0, fin=0.35, fout=0.6, args=["上", "top"],
                       top=True))
    titles += [dict(kind="poem", t0=t + 1.0, t1=t + 19.0, fin=2.0, fout=1.5, args=[]),
               dict(kind="credits", t0=t + 20.0, t1=t + 33.5, fin=1.5, fout=1.5,
                    args=[[["导演", "Director", "某"]], ["人工智能生成", "AI-generated"]]),
               dict(kind="end", t0=t + 34.5, t1=t + 39.0, fin=1.5, fout=2.0, args=[])]
    return dict(fps=FPS, size=[1920, 1080], shots=shots, vo=[], titles=titles, sfx=[], amb=[], music=[],
                credits=dict(t0=t, dur=40), duration=t + 40)


def parts_of(tl, t0, t1, part=30.0):
    """The parts (by number) whose frames reach into t0..t1 seconds, counted here in seconds, apart from the code."""
    total = round(tl["duration"] * FPS)
    return {k for k in range(-(-total // round(part * FPS))) if t0 < (k + 1) * part and t1 > k * part}


def shot_parts(tl, sid):
    s = next(s for s in tl["shots"] if s["id"] == sid)
    return parts_of(tl, s["start"] - s["head"], s["start"] + s["dur"] + s["tail"])


class Work(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {"CINEMA_WORK": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.film = film_ns()
        self.wd = pathlib.Path(self.tmp.name) / self.film.SLUG
        (self.wd / "clips").mkdir(parents=True)
        self.out = self.wd / "out" / "parts_picture.mp4"
        self.out.parent.mkdir()
        self.pd = self.out.parent / "parts_picture_parts"

    def put_timeline(self, tl):
        (self.wd / "timeline.json").write_text(json.dumps(tl))


class Signature(Work):
    """The plan only: which parts are stale. Each part is taken to have been rendered (a file and its .sig)."""

    def setUp(self):
        super().setUp()
        self.tl = timeline()
        for s in self.tl["shots"]:
            (self.wd / "clips" / f"{s['id']}.mp4").write_bytes(b"clip " + s["id"].encode())
        self.put_timeline(self.tl)
        self.pd.mkdir()
        for p in edit.plan_parts(self.film, self.out):
            p["file"].write_bytes(b"part")
            p["sig_file"].write_text(p["sig"])

    def stale(self, **kw):
        return {p["k"] for p in edit.plan_parts(kw.pop("film", self.film), self.out, **kw) if p["stale"]}

    def sigs(self):
        return {m.name: m.read_text() for m in sorted(self.pd.glob("*.sig"))}

    def test_the_film_is_in_eight_parts_and_none_is_stale(self):
        self.assertEqual(len(edit.plan_parts(self.film, self.out)), 8)
        self.assertEqual(self.stale(), set())

    def test_one_shots_clip_in_marks_only_the_parts_it_is_seen_in(self):
        before = self.sigs()
        want = shot_parts(self.tl, "S11")               # 87-96 s: parts 2 and 3 of 8
        self.assertEqual(want, {2, 3})
        self.tl["shots"][11]["clip_in"] = 3
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), want)
        self.assertEqual(self.sigs(), before)           # deciding deletes no .sig: only replacing a part does
        # a shot whose dissolve reaches into the part before it (its head) and after it (the next shot's)
        self.tl["shots"][9]["clip_in"] = 2
        self.put_timeline(self.tl)
        self.assertEqual(shot_parts(self.tl, "S09"), {2})
        self.assertEqual(self.stale(), {2, 3})

    def test_a_grade_a_flip_or_a_new_clip_marks_the_same_parts(self):
        sid = "S15"
        want = shot_parts(self.tl, sid)
        self.tl["shots"][15]["grade"] = dict(slope=[1.1, 1, 1], offset=[0, 0, 0], power=[1, 1, 1], sat=0.9)
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), want)
        self.tl["shots"][15].pop("grade")
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), set())           # back as it was: nothing to render
        (self.wd / "clips" / f"{sid}.mp4").write_bytes(b"a longer clip, made again")
        self.assertEqual(self.stale(), want)

    def test_a_shots_length_marks_the_parts_from_it_on(self):
        self.tl = timeline()
        t = 0.0
        for i, s in enumerate(self.tl["shots"]):
            if i == 12:
                s["dur"] -= 1.0                         # trimmed: every shot after it starts a second earlier
            s["start"] = t
            t += s["dur"]
        self.tl["duration"] = t + 40
        self.put_timeline(self.tl)
        first = min(shot_parts(self.tl, "S12"))
        self.assertGreater(first, 0)
        stale = self.stale()
        self.assertFalse(stale & set(range(first)))     # the parts before it are as they were
        self.assertIn(first, stale)

    def test_a_title_marks_only_the_parts_it_is_on(self):
        sub = self.tl["titles"][20]
        sub["args"] = ["改", "changed"]
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), parts_of(self.tl, sub["t0"], sub["t1"]))
        self.put_timeline(timeline())
        # the main title is drawn from the film's own words, not from its event
        self.assertEqual(self.stale(film=film_ns(TITLE_EN="Another Reel")), {0})
        poem = self.tl["titles"][-3]
        self.assertEqual(parts_of(self.tl, poem["t0"], poem["t1"]), {6, 7})
        self.assertEqual(self.stale(film=film_ns(POEM=[(1, [("1a", "烟涛微茫信难求；", "lost in mist")])])), {6, 7})

    def test_a_gloss_moves_the_line_at_the_top_beside_it(self):
        gloss = next(e for e in self.tl["titles"] if e["kind"] == "gloss")
        top = next(e for e in self.tl["titles"] if e.get("top"))
        self.assertTrue(parts_of(self.tl, top["t0"], top["t1"]) - parts_of(self.tl, gloss["t0"], gloss["t1"]))
        gloss["args"] = ["吴越之地", "the land of Wu and Yue"]   # wider: the line at the top moves right of it
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), parts_of(self.tl, gloss["t0"], gloss["t1"]) | parts_of(self.tl, top["t0"], top["t1"]))

    def test_the_last_shot_leaves_the_credits_alone(self):
        last = self.tl["shots"][-1]
        last["clip_in"] = 4
        self.put_timeline(self.tl)
        self.assertEqual(self.stale(), shot_parts(self.tl, last["id"]))
        self.assertEqual(self.stale(), {6})              # not part 7: the credits on black after it

    def test_export_settings_and_fresh_mark_every_part(self):
        self.assertEqual(self.stale(crf=18), set(range(8)))
        self.assertEqual(self.stale(fresh=True), set(range(8)))
        self.assertEqual(self.stale(), set())

    def test_a_part_signed_the_old_way_for_this_timeline_is_kept_and_signed_anew(self):
        step = 30 * FPS
        for p in edit.plan_parts(self.film, self.out):
            p["sig_file"].write_text(edit._legacy_signature(self.tl, self.wd, p["a"], p["b"], 19, "medium", 1.5, 1.0, step))
        old = self.sigs()
        self.assertEqual(self.stale(), set())
        self.assertNotEqual(self.sigs(), old)
        self.assertEqual(self.sigs(), {p["sig_file"].name: p["sig"] for p in edit.plan_parts(self.film, self.out)})
        # signed the old way for another timeline: rendered again
        for p in edit.plan_parts(self.film, self.out):
            other = dict(self.tl)
            other["shots"] = [dict(s, clip_in=1) if s["id"] == "S00" else s for s in self.tl["shots"]]
            p["sig_file"].write_text(edit._legacy_signature(other, self.wd, p["a"], p["b"], 19, "medium", 1.5, 1.0, step))
        self.assertEqual(self.stale(), set(range(8)))


class Replace(Work):
    """_part: the part and its .sig are replaced only once the new render is whole."""

    def setUp(self):
        super().setUp()
        self.pd.mkdir()
        self.part, self.sig = self.pd / "001.mp4", self.pd / "001.sig"
        self.part.write_bytes(b"old part")
        self.sig.write_text("old sig")
        (self.wd / "film.py").write_text("SLUG = 'parts'\n")
        self.job = (str(self.wd), str(self.part), 1.0, 2.0, 19, "medium", 1.5, 1.0, str(self.sig), "new sig")

    def test_a_render_that_fails_leaves_the_part_and_its_sig(self):
        def half(film, out, *a, **kw):
            pathlib.Path(out).write_bytes(b"half a part")
            raise RuntimeError("the encoder failed (-9)")
        with mock.patch.object(edit, "conform", half), self.assertRaises(RuntimeError):
            edit._part(self.job)
        self.assertEqual(self.part.read_bytes(), b"old part")
        self.assertEqual(self.sig.read_text(), "old sig")
        self.assertEqual(sorted(p.name for p in self.pd.iterdir()), ["001.mp4", "001.sig"])

    def test_a_whole_render_replaces_the_part_then_its_sig(self):
        def whole(film, out, *a, **kw):
            self.assertEqual(pathlib.Path(out).name, "001.partial.mp4")
            self.assertEqual(self.sig.read_text(), "old sig")      # still there while the part is made
            pathlib.Path(out).write_bytes(b"new part")
            return dict(missing=[], short={}, t0=1.0, t1=2.0)
        with mock.patch.object(edit, "conform", whole):
            edit._part(self.job)
        self.assertEqual(self.part.read_bytes(), b"new part")
        self.assertEqual(self.sig.read_text(), "new sig")
        self.assertFalse((self.pd / "001.partial.mp4").exists())


def ramp(path, base, n=40, w=64, h=36):
    """A clip whose frame k is a flat grey of base + 3 k."""
    raw = b"".join(np.full((h, w, 3), base + 3 * k, np.uint8).tobytes() for k in range(n))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", str(path)],
                   input=raw, check=True)


def level(video, n):
    """The mean grey of frame n of a video."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-vf", f"select=eq(n\\,{n}),scale=64:36",
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True,
                         check=True).stdout
    return float(np.frombuffer(raw, np.uint8).mean())


class Render(Work):
    """Three one-second shots in three one-second parts, rendered for real."""

    def setUp(self):
        super().setUp()
        (self.wd / "film.py").write_text("SLUG = 'parts'\n")
        self.tl = dict(fps=FPS, size=[1920, 1080], titles=[], credits=dict(t0=3.0, dur=0), duration=3.0,
                       shots=[dict(id=f"S{i}", start=float(i), dur=1.0, head=0.0, tail=0.0, trans="cut", xfade=0.0,
                                   fade=None, out_fade=None) for i in range(3)])
        self.put_timeline(self.tl)
        for i in range(3):
            ramp(self.wd / "clips" / f"S{i}.mp4", 30 + 30 * i)

    def run_parts(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            edit.conform_parts(str(self.wd), self.film, self.out, preset="ultrafast", grain=0, jobs=2, part=1.0)
        return out.getvalue()

    def stamps(self):
        return {f.name: f.stat().st_mtime_ns for f in sorted(self.pd.glob("*.mp4"))}

    def test_one_shots_clip_in_renders_its_part_again_and_no_other(self):
        self.assertIn("3 parts, 3 to render", self.run_parts())
        self.assertAlmostEqual(level(self.out, 30), 60 + 3 * 6, delta=3)      # S1's frame 6
        before = self.stamps()
        self.assertIn("3 parts, 0 to render", self.run_parts())
        self.assertEqual(self.stamps(), before)
        self.tl["shots"][1]["clip_in"] = 6
        self.put_timeline(self.tl)
        self.assertIn("3 parts, 1 to render", self.run_parts())
        after = self.stamps()
        self.assertEqual([k for k in before if after[k] != before[k]], ["001.mp4"])
        self.assertAlmostEqual(level(self.out, 30), 60 + 3 * 12, delta=3)     # now its frame 12
        self.assertAlmostEqual(level(self.out, 6), 30 + 3 * 6, delta=3)       # S0 as it was

    def test_a_run_stopped_part_way_keeps_what_it_had_not_replaced(self):
        self.run_parts()
        sig2 = (self.pd / "002.sig").read_text()
        self.tl["shots"][0]["clip_in"] = 3
        self.tl["shots"][1]["clip_in"] = 3
        self.put_timeline(self.tl)
        plan = edit.plan_parts(self.film, self.out, preset="ultrafast", grain=0, part=1.0)
        self.assertEqual([p["k"] for p in plan if p["stale"]], [0, 1])
        p = plan[0]          # the run renders part 0, then is stopped (killed) while rendering part 1
        edit._part((str(self.wd), str(p["file"]), p["a"] / FPS, p["b"] / FPS, 19, "ultrafast", 0, 1.0,
                    str(p["sig_file"]), p["sig"]))
        (self.pd / "001.partial.mp4").write_bytes(b"half a part")
        self.assertEqual((self.pd / "002.sig").read_text(), sig2)
        self.assertTrue((self.pd / "001.sig").exists())                       # the old one, until 001 is replaced
        out = self.run_parts()
        self.assertIn("3 parts, 1 to render", out)                             # only the part it had not done
        self.assertFalse((self.pd / "001.partial.mp4").exists())
        self.assertAlmostEqual(level(self.out, 24 + 4), 60 + 3 * 7, delta=3)  # S1's frame 3 + 4
        self.assertAlmostEqual(level(self.out, 4), 30 + 3 * 7, delta=3)       # and S0's, from the part done first


if __name__ == "__main__":
    unittest.main()
