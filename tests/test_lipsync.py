"""Lip sync as a studio stage (studio/lipsync.py; studio/plan.py), offline.

    python -m unittest tests.test_lipsync

The film is tests/demo_film.py (tests.test_models.Studio): in A03 Li Bai says "诸君，且听我一梦。" on camera. Nothing
leaves the machine: Gemini Omni and fal's speech-to-speech are stood in for by FakeHttp. The take is a real clip with
real sound made by ffmpeg (two bursts of a voiced tone where the line's two phrases were asked for, faint noise
between), and every cut, filter and stretch the stage makes of it is a real ffmpeg run.
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio import ledger, lipsync, load_film, timeline  # noqa: E402
from studio.journal import file_hash  # noqa: E402
from studio.providers import FAL_QUEUE, Fal  # noqa: E402
from studio.routes import FilmError  # noqa: E402
from tests import test_models as tm  # noqa: E402
from tests.test_models import Studio, b64, data, ok, tone  # noqa: E402

OMNI, REFERENCE, SILENT = "gemini:gemini-omni-1.2-flash", "fal:seedance-2.5-reference", "fal:seedance-2.5"
HEAD = 0.5          # A03 opens on a dissolve: its clip starts half the dissolve before the shot
PHRASES = [[1.5, "诸君，", 0.8], [3.1, "且听我一梦。", 0.8]]     # in the shot: 2.0-2.8 and 3.6-4.4 s in the clip
CONVERTER = f"https://{FAL_QUEUE}/fal-ai/chatterbox/requests/c1"


def setUpModule():
    """test_models removes the media it made once its own tests are done; run after it in one process, make them
    again."""
    if not Path(tm._made.name).is_dir():
        tm._made = tempfile.TemporaryDirectory()
    for name, path in list(tm._cache.items()):
        if not Path(path).exists():
            del tm._cache[name]


def voiced(seconds, bursts, sr=44100, level=0.2, noise=0.01, hz=220, seed=1):
    """A voiced tone (a fundamental and its third harmonic) during each (start, end), faint noise everywhere."""
    t = np.arange(int(seconds * sr)) / sr
    on = np.zeros(len(t), bool)
    for a, b in bursts:
        on |= (t >= a) & (t < b)
    y = level * (np.sin(2 * np.pi * hz * t) + 0.5 * np.sin(2 * np.pi * 3 * hz * t)) * on
    return (y + noise * (2 * np.random.default_rng(seed).random(len(t)) - 1)).astype(np.float32)


def take(bursts=((2.0, 2.8), (3.6, 4.4)), seconds=7) -> Path:
    """A clip as Omni returns one: 1280x720 at 30 frames a second, with its own sound."""
    def build(path):
        wav = path.with_suffix(".wav")
        sf.write(wav, voiced(seconds, bursts), 44100)
        tm.ffmpeg("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-i", wav, "-t", seconds, "-c:v", "libx264",
                  "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", path)
    return tm.made(f"take-{seconds}-{'-'.join(f'{a}_{b}' for a, b in bursts)}.mp4", build)


def rms_db(y) -> float:
    return 20 * math.log10(max(float(np.sqrt(np.mean(np.asarray(y, np.float64) ** 2))), 1e-12))


def quiet(fn, *a, **k):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(*a, **k)
    return code, out.getvalue(), err.getvalue()


class Base(Studio):
    """The demo film with A03 made by Omni, which says the line itself."""
    lip = dict(voice="own", phrases=PHRASES, voice_desc="a calm, warm male voice")

    def setUp(self):
        super().setUp()
        self.choose(overrides={"video:A03": OMNI})
        self.speaks(self.lip)

    def speaks(self, lip, sid="A03", **more):
        """The shot's lipsync (and any other field), in the film's fixes.json."""
        sets = dict(more, **({"lipsync": lip} if lip is not None else {}))
        (self.film_dir / "fixes.json").write_text(json.dumps({"format": 1, "shots": {sid: {"set": sets}}},
                                                             ensure_ascii=False), encoding="utf-8")
        self.reload()

    def reload(self):
        """The film as a command loads it now, fixes.json and all (the choice of routes kept)."""
        production = self.film.PRODUCTION
        self.film = load_film(self.film_dir)
        self.film.PRODUCTION = production

    def fixes(self) -> dict:
        return json.loads((self.film_dir / "fixes.json").read_text(encoding="utf-8"))

    def shot(self, sid="A03") -> dict:
        return next(s for s in load_film(self.film_dir).all_shots() if s["id"] == sid)


# ------------------------------------------------------------------------------------------------ what is asked
class Asking(Base):
    def test_a_shot_that_says_its_line_is_asked_for_it_phrase_by_phrase_and_sends_no_recording(self):
        plan = self.plan()
        r = plan.request("video:A03")
        self.assertEqual(r.route, OMNI)
        self.assertEqual(r.references, ("image:A03",))                  # the key frame; no recording
        self.assertNotIn("part:libai_intro", plan.sources)
        self.assertEqual(r.settings["phrases"], [[2.0, "诸君，", 0.8], [3.6, "且听我一梦。", 0.8]])   # in the clip
        self.assertEqual((r.settings["speaks_itself"], r.settings["language"]), (True, "Mandarin Chinese"))
        self.assertEqual(r.settings["speech"], [{"id": "libai_intro", "offset": 2.0}])     # held for review
        for needle in ("The speaker says the line in Mandarin Chinese, in a calm, warm male voice: "
                       'at about 2.0 seconds "诸君，" (about one second); a pause; '
                       'at about 3.6 seconds "且听我一梦。" (about one second).',
                       "Then the speaker is silent, mouth calmly closed, to the end of the take.",
                       "the lips close fully for the m and b sounds", "A single continuous take with no cuts.",
                       "Camera: static.", "Sound: only the speaker's voice; no music.",
                       "No subtitles, no captions and no on-screen text of any kind."):
            self.assertIn(needle, r.prompt)
        self.assertNotIn("Spoken on camera", r.prompt)                  # no recording to follow
        self.assertTrue(r.prompt.startswith(self.film.STYLE_VIDEO))
        self.assertNotIn("Push In", r.prompt)                           # the shot's own camera is not the take's

    def test_a_short_breath_and_the_shots_sound_under_the_voice(self):
        self.speaks(dict(phrases=[[1.5, "诸君，", 0.6], [2.4, "且听我一梦。", 1.4]], language="zh"),
                    sound="crickets and a quiet fire")
        r = self.plan().request("video:A03")
        self.assertIn('(about half a second); a short breath; at about 2.9 seconds "且听我一梦。" (about one and a half '
                      'seconds)', r.prompt)
        self.assertIn("Sound: only the speaker's voice, and quietly under it: crickets and a quiet fire; no music.",
                      r.prompt)

    def test_its_own_prompt_replaces_what_the_clip_shows_and_keeps_the_words(self):
        self.speaks(dict(self.lip, prompt="A close shot of the poet at a pavilion table."))
        r = self.plan().request("video:A03")
        self.assertTrue(r.prompt.startswith("A close shot of the poet at a pavilion table. The speaker says the line"))

    def test_without_phrases_they_are_measured_on_the_recording_where_the_shot_lays_it(self):
        line = self.put("voice/parts/libai_intro.wav", b"")
        sf.write(line, voiced(2.5, [(0.1, 0.8), (1.3, 2.3)], sr=48000), 48000, subtype="PCM_24")
        self.speaks(dict(voice="own"))
        vo_at = self.shot()["vo_at"]
        got = self.plan().request("video:A03").settings["phrases"]
        self.assertEqual([p[1] for p in got], ["诸君，", "且听我一梦。"])
        for (at, _, n), (a, b) in zip(got, [(0.1, 0.8), (1.3, 2.3)]):
            self.assertAlmostEqual(at, vo_at + HEAD + a, delta=0.03)
            self.assertAlmostEqual(n, b - a, delta=0.05)
        code, out, _ = quiet(lipsync.main, ["phrases", str(self.film_dir), "A03"])
        self.assertEqual(code, 0)
        shown = json.loads(out)
        self.assertEqual((shown["line"], shown["written"]), ("libai_intro", False))
        self.assertEqual([[round(a + HEAD, 3), w, n] for a, w, n in shown["phrases"]], got)

    def test_measured_phrases_are_kept_through_the_fixes(self):
        line = self.put("voice/parts/libai_intro.wav", b"")
        sf.write(line, voiced(2.5, [(0.1, 0.8), (1.3, 2.3)], sr=48000), 48000, subtype="PCM_24")
        self.speaks(None)
        code, _, err = quiet(lipsync.main, ["phrases", str(self.film_dir), "A03", "--write"])
        self.assertEqual(code, 2)
        self.assertIn("--round", err)
        code, out, _ = quiet(lipsync.main, ["phrases", str(self.film_dir), "A03", "--write", "--round", "3", "--by",
                                            "owner", "--note", "time the take to the recording"])
        self.assertEqual(code, 0)
        written = self.fixes()
        self.assertEqual(written["shots"]["A03"]["set"]["lipsync"]["phrases"], json.loads(out)["phrases"])
        self.assertEqual(written["log"][-1]["round"], 3)
        self.assertEqual(written["log"][-1]["note"], "time the take to the recording")
        self.assertTrue((self.work / "notes/old/fixes.r3pre.json").is_file())
        self.assertEqual(self.shot()["lipsync"]["phrases"], json.loads(out)["phrases"])

    def test_a_route_that_makes_no_sound_cannot_say_the_line(self):
        self.choose(overrides={"video:A03": SILENT})
        with self.assertRaises(FilmError) as caught:
            self.plan()
        self.assertIn(f"video:A03: {SILENT} makes its clips without sound, so it cannot say the line itself",
                      str(caught.exception))
        self.assertIn(OMNI, str(caught.exception))

    def test_a_route_that_takes_the_recording_is_still_given_it(self):
        self.choose(overrides={"video:A03": REFERENCE})
        plan = self.plan()
        r = plan.request("video:A03")
        self.assertIn("part:libai_intro", r.references)
        self.assertEqual(plan.sources["part:libai_intro"], "voice/parts/libai_intro.wav")
        self.assertNotIn("speaks_itself", r.settings)
        self.assertIn('Spoken on camera, in Mandarin: "诸君，且听我一梦。"', r.prompt)

    def test_without_lipsync_the_refusal_says_the_route_may_say_the_line_itself(self):
        self.speaks(None)
        with self.assertRaises(FilmError) as caught:
            self.plan()
        text = str(caught.exception)
        self.assertIn(f"or let {OMNI} say the line itself: lipsync=dict(...) on the shot (studio.lipsync)", text)
        self.assertEqual(text.count("\n"), 1)       # still one line for the one request

    def test_what_lipsync_holds_is_checked(self):
        for wrong, needle in ((dict(voice="clone"), "'voice'] is one of own, convert"),
                              (dict(voice="own", speed=2), "not ['speed']"),
                              (dict(phrases=[[2.0, "诸君，"]]), "'phrases'] is a list of"),
                              (dict(phrases=[[3.0, "且听", 1.0], [1.0, "诸君", 1.0]]), "in order"),
                              (dict(target="1a"), "'target'] is a list")):
            self.speaks(wrong)
            with self.assertRaises(FilmError, msg=str(wrong)) as caught:
                self.plan()
            self.assertIn(needle, str(caught.exception))
        self.speaks(dict(voice="own"), sid="A04")       # heard, not seen: nobody says it on camera
        with self.assertRaises(FilmError) as caught:
            lipsync.spec(self.shot("A04"))
        self.assertIn("nobody is seen saying a line", str(caught.exception))

    def test_how_long_a_phrase_is_said_in_words(self):
        for seconds, words in ((0.2, "about half a second"), (0.6, "about half a second"), (1.0, "about one second"),
                               (1.3, "about one and a half seconds"), (2.0, "about two seconds"),
                               (2.6, "about two and a half seconds"), (12.2, "about 12 seconds")):
            self.assertEqual(lipsync.say_length(seconds), words)

    def test_whose_voice_by_default(self):
        film = load_film(self.film_dir)
        self.assertEqual(lipsync.mode_of(film, self.shot(), {}), "convert")     # Li Bai also recites the poem
        friend = dict(self.shot("A04"), say=("friend", "何日再会？"))
        self.assertEqual(lipsync.mode_of(film, friend, {}), "own")             # the friend is heard only here
        self.assertEqual(lipsync.mode_of(film, friend, {"voice": "convert"}), "convert")


class Measuring(unittest.TestCase):
    def test_speech_is_found_and_paired_with_the_written_phrases(self):
        y = voiced(4, [(0.5, 1.0), (1.1, 1.6), (2.4, 3.5)], sr=16000)       # a 0.1 s gap inside the first phrase
        found = lipsync.spans(y, 16000)
        self.assertEqual(len(found), 2)
        self.assertAlmostEqual(found[0][0], 0.5, delta=0.03)
        self.assertAlmostEqual(found[1][1], 3.5, delta=0.03)
        self.assertEqual([w for *_, w in lipsync.pair(found, ["诸君，", "且听我一梦。"])], ["诸君，", "且听我一梦。"])
        # more pauses than phrases: the shortest are joined
        self.assertEqual(lipsync.pair([(0, 1), (1.3, 2), (3, 4)], ["a", "b"]), [(0, 2, "a"), (3, 4, "b")])
        # fewer: each phrase goes where its middle falls in the speaking time
        self.assertEqual(lipsync.pair([(0, 1), (2, 5)], ["诸君，", "且听我一梦。", "何日再会？"]),
                         [(0, 1, "诸君，"), (2, 5, "且听我一梦。何日再会？")])
        self.assertEqual(lipsync.texts("诸君，且听我一梦。"), ["诸君，", "且听我一梦。"])


# ------------------------------------------------------------------------------------------------ the mend
class Mend(unittest.TestCase):
    beat = {"gaps": list(range(10, 200, 24))}

    def test_a_line_on_an_evenly_mended_clip_is_laid_about_25_24_of_its_onset_and_stretched_as_much(self):
        # gaps exactly a second apart: the frames put back before 2.0 s (two) and in the line (one) are what 25/24
        # of it would give
        plain = lipsync.placed(2.0, 1.0, None, HEAD, 0)
        self.assertEqual((plain["vo_at"], plain["pad_s"], plain["ratio"]), (1.5, 0.0, 1.0))
        mended = lipsync.placed(2.0, 1.0, self.beat, HEAD, 0)
        self.assertAlmostEqual(mended["ratio"], 25 / 24, places=9)
        self.assertAlmostEqual(mended["shown_at"], 2.0 * 25 / 24, places=6)
        self.assertEqual(mended["vo_at"], round(38 / 24, 6))           # 2.0833 - 0.5 = 1.5833: frame 38
        self.assertAlmostEqual(mended["pad_s"], 2.0 * 25 / 24 - HEAD - 38 / 24, places=6)
        # Tianmu's P07 (an onset 1.583 s into the cut, no head): 1.583 -> 1.625 once the clip was mended
        p07 = lipsync.placed(1.5833, 3.0, self.beat, 0.0, 0)
        self.assertEqual(p07["vo_at"], round(39 / 24, 6))
        self.assertAlmostEqual(p07["vo_at"], 1.625, places=3)
        trimmed = lipsync.placed(2.0, 1.0, None, HEAD, 12)          # the cut shows the clip from its 12th frame
        self.assertEqual(trimmed["vo_at"], 1.0)
        early = lipsync.placed(0.3, 1.0, None, HEAD, 0)             # before the cut shows the clip: cut off in front
        self.assertEqual((early["vo_at"], early["trim_s"]), (0.0, 0.2))

    def test_a_line_on_a_beat_mend_is_laid_where_the_mend_put_its_frames_back(self):
        # the skip moved part way (studio.mend.follow): frames put back after 11 and 39, then every 24 or so. A line
        # starting 1.56 s into the take has one frame put back before it, not the 1.56 that 25/24 of its onset says
        gaps = [11, 39, 63, 87, 111, 135, 159, 183]
        self.assertTrue(lipsync.is_beat(gaps))
        onset, length = 1.56, 2.0
        self.assertAlmostEqual(lipsync.mended_time(onset, gaps), (onset * 24 + 1) / 24)
        p = lipsync.placed(onset, length, {"gaps": gaps}, 0.0, 0)
        self.assertAlmostEqual(p["shown_at"], lipsync.mended_time(onset, gaps), places=6)
        self.assertEqual(p["vo_at"], round(38 / 24, 6))                    # 38.44 frames: laid on frame 38 ...
        self.assertAlmostEqual(p["pad_s"], 0.44 / 24, places=6)            # ... with the rest as silence in front
        old = onset * 25 / 24                                              # the old 25/24 of the onset: 39.0 frames
        self.assertGreater((old - p["shown_at"]) * 24, 0.5)
        self.assertGreater(math.floor(old * 24 + 1e-6), round(p["vo_at"] * 24))   # laid a whole frame late
        # its end where the mended clip shows the end: the gaps after 39 and 63 are in the line, 48 frames long
        shown = lipsync.mended_time(onset, gaps)
        self.assertAlmostEqual(p["ratio"], (lipsync.mended_time(onset + length, gaps) - shown) / length)
        self.assertAlmostEqual(p["ratio"], 50 / 48)
        self.assertEqual(p["mended"], {"gaps": len(gaps), "beat": True})
        # the head and the clip_in are taken off where the mended clip shows it, as before
        self.assertAlmostEqual(lipsync.placed(onset, length, {"gaps": gaps}, HEAD, 2)["vo_at"],
                               math.floor((p["shown_at"] - HEAD - 2 / 24) * 24 + 1e-6) / 24, places=6)

    def test_the_stretch_on_a_beat_mend_stays_between_no_frame_and_two_a_second(self):
        gaps = [11, 39, 63, 87, 111, 135, 159, 183]
        between = lipsync.placed(41 / 24, 20 / 24, {"gaps": gaps}, 0.0, 0)    # no frame put back in the line
        self.assertEqual(between["ratio"], 1.0)
        self.assertIs(lipsync.stretch(np.zeros(4800, np.float32), between["ratio"]).dtype, np.dtype(np.float32))
        tight = [10, 30, 50, 74, 98, 122]                                    # gaps 20 frames apart
        short = lipsync.placed(10 / 24, 21 / 24, {"gaps": tight}, 0.0, 0)    # both in a line of 21 frames
        self.assertEqual(short["ratio"], 26 / 24)                            # not 23/21: kept to two frames a second
        shown = lipsync.mended_time(10 / 24, tight)
        self.assertAlmostEqual(short["shown_at"], shown, places=6)
        end = lipsync.mended_time(31 / 24, tight)                            # 33 frames
        self.assertLess(end - (shown + short["ratio"] * 21 / 24), 1 / 24)   # its end under a frame early
        self.assertEqual(lipsync.placed(2.0, 0.0, {"gaps": gaps}, 0.0, 0)["ratio"], 1.0)  # nothing to stretch

    def test_a_few_lone_frames_put_back_move_each_moment_by_those_before_it(self):
        self.assertFalse(lipsync.is_beat([30]))
        self.assertAlmostEqual(lipsync.mended_time(2.0, [30]), 49 / 24)          # one frame put back before it
        self.assertAlmostEqual(lipsync.mended_time(1.0, [30]), 1.0)              # none
        self.assertAlmostEqual(lipsync.mended_time(30.5 / 24, [30]), 31 / 24)    # inside the frame that was doubled
        lone = lipsync.placed(2.0, 1.0, {"gaps": [30, 60]}, HEAD, 0)
        self.assertAlmostEqual(lone["shown_at"], 49 / 24, places=5)
        self.assertAlmostEqual(lone["ratio"], (lipsync.mended_time(3.0, [30, 60]) - 49 / 24) / 1.0)

    def test_the_stretch_keeps_the_pitch(self):
        sr = 48000
        y = (0.3 * np.sin(2 * np.pi * 440 * np.arange(sr * 2) / sr)).astype(np.float32)
        out = lipsync.stretch(y, 25 / 24, sr)
        self.assertAlmostEqual(len(out) / len(y), 25 / 24, delta=0.01)
        spectrum = np.abs(np.fft.rfft(out[sr // 4: sr // 4 + sr]))
        self.assertAlmostEqual(np.argmax(spectrum), 440, delta=3)      # 1 Hz bins: still 440 Hz
        self.assertIs(lipsync.stretch(y, 1.0, sr), y)


# ------------------------------------------------------------------------------------------------ the line
class Line(Base):
    """A03's take made by Omni (faked), looked at, imported; then its line cut from it."""

    def setUp(self):
        super().setUp()
        self.allow(budgets={"gemini_usd": 5, "fal_usd": 1})
        self.local()
        self.returned = take()
        self.http.on("POST", "/v1beta/interactions$", ok({
            "steps": [{"type": "model_output", "content": [{"type": "video", "mime_type": "video/mp4",
                                                             "data": b64(self.returned.read_bytes())}]}],
            "id": "v1_omni", "status": "completed", "model": "gemini-omni-1.2-flash", "object": "interaction"}))
        self.old_line = (self.work / "voice/parts/libai_intro.wav").read_bytes()

    def made(self, *, imported=True):
        row = self.run_("video:A03")["video:A03"]
        self.assertEqual(row["state"], "review")        # someone speaks: a person looks before it is taken
        body = self.http.calls[0]["payload"]
        self.assertEqual([i["type"] for i in body["input"]], ["image", "text"])     # no recording sent
        if imported:
            done = self.do("import_asset", row["attempt_id"], self.work / row["review_file"], {})
            self.assertEqual(done["state"], "succeeded")
            self.assertEqual(self.states()["video:A03"], "accepted")
        return row

    def line(self, **kw):
        kw.setdefault("round_no", 4)
        kw.setdefault("by", "owner")
        kw.setdefault("note", "use Omni's own reading of the line")
        try:
            return lipsync.make_line(self.film_dir, "A03", **kw)
        finally:
            self.reload()

    def test_the_line_is_cut_from_the_take_and_laid_where_the_mouth_says_it(self):
        row = self.made()
        attempt = row["attempt_id"]
        code, out, err = quiet(lipsync.main, ["line", str(self.film_dir), "A03", "--round", "4", "--by", "owner",
                                              "--note", "use Omni's own reading of the line", "--voice", "own"])
        self.assertEqual(code, 0, err)
        self.reload()
        shown = json.loads(out)
        self.assertIn(f"python -m studio.timeline {self.film_dir}", shown["next"])
        rec = json.loads((self.work / "voice/lipsync.json").read_text())["A03"]
        accepted = self.saved("accepted.json")["video:A03"]
        self.assertEqual((rec["attempt"], rec["mode"], rec["line"], rec["conversion"]),
                         (attempt, "own", "libai_intro", None))
        self.assertEqual(rec["source"], accepted["original"])             # the provider's file, with its sound
        self.assertEqual(rec["source"]["sha256"], file_hash(self.returned))
        self.assertAlmostEqual(rec["onset_in_clip"], 2.0 - lipsync.PRE, delta=0.03)
        self.assertEqual(len(rec["speech"]), 2)

        # laid on a whole frame after the head, the rest of its onset as silence in front of it
        onset = rec["onset_in_clip"]
        lay = math.floor((onset - HEAD) * 24 + 1e-6)
        self.assertEqual(self.shot()["vo_at"], round(lay / 24, 6))
        self.assertAlmostEqual(rec["placed"]["pad_s"], onset - HEAD - lay / 24, places=5)
        fixed = self.fixes()
        self.assertEqual(fixed["shots"]["A03"]["set"]["vo_at"], round(lay / 24, 6))
        self.assertEqual((fixed["log"][-1]["round"], fixed["log"][-1]["by"]), (4, "owner"))
        self.assertTrue((self.work / "notes/old/fixes.r4pre.json").is_file())

        # the old line set aside, the new one the take's, its length on record
        self.assertEqual((self.work / "voice/parts/old/libai_intro.1.wav").read_bytes(), self.old_line)
        part = self.work / "voice/parts/libai_intro.wav"
        y, sr = sf.read(part, dtype="float32")
        self.assertEqual((sr, sf.info(part).subtype), (48000, "PCM_24"))
        self.assertAlmostEqual(len(y) / sr, rec["placed"]["pad_s"] + (4.4 + lipsync.POST - onset), delta=0.05)
        self.assertEqual(rec["part"]["sha256"], file_hash(part))
        voice = json.loads((self.work / "voice/voice.json").read_text())
        self.assertEqual(voice["lines"]["libai_intro"], {"file": "voice/parts/libai_intro.wav",
                                                         "dur": round(len(y) / sr, 3), "lipsync": "A03"})
        self.assertEqual(lipsync.made_here(self.work, "libai_intro")["shot"], "A03")
        self.assertTrue((self.work / rec["made"]["path"]).is_file())    # the line as cut, kept for a later mend

        # its speech as loud as the old line's; between the phrases the take's room held well down
        pad = rec["placed"]["pad_s"]
        old = tone(2.5)
        old_y, _ = sf.read(old, dtype="float32")
        speech = np.concatenate([y[int((pad + a) * sr):int((pad + b) * sr)] for a, b in rec["speech"]])
        self.assertAlmostEqual(rms_db(speech), rms_db(old_y), delta=1.0)
        between = y[int((pad + 3.0 - onset) * sr):int((pad + 3.4 - onset) * sr)]
        self.assertLess(rms_db(between), rms_db(speech) - 50)

        # the take, the recording it no longer has to follow: the request is the one made, still accepted
        self.assertEqual(self.states()["video:A03"], "accepted")
        self.assertEqual(self.plan().request("video:A03").settings["phrases"],
                         [[2.0, "诸君，", 0.8], [3.6, "且听我一梦。", 0.8]])
        cut = next(v for v in timeline.build(load_film(self.film_dir))["vo"] if v["id"] == "libai_intro")
        self.assertAlmostEqual(cut["dur"], round(len(y) / sr, 3))

    def test_phrases_measured_on_the_old_line_are_kept_with_the_take(self):
        line = self.put("voice/parts/libai_intro.wav", b"")
        sf.write(line, voiced(2.5, [(0.0, 0.8), (1.6, 2.4)], sr=48000), 48000, subtype="PCM_24")
        self.old_line = line.read_bytes()
        self.speaks(dict(voice="own"))
        self.choose(overrides={"video:A03": OMNI})
        before = self.plan().request("video:A03")
        asked = before.settings["phrases"]
        self.made()
        self.line()
        self.assertEqual(self.plan().request("video:A03"), before)
        kept = self.shot()["lipsync"]["phrases"]
        self.assertEqual([[round(a + HEAD, 3), w, n] for a, w, n in kept], asked)
        self.assertEqual(self.states()["video:A03"], "accepted")        # measured again on the new line, it would not

    def test_a_take_still_in_review_can_be_cut_and_is_said_to_be_so(self):
        row = self.made(imported=False)
        rec = self.line(job=row["attempt_id"])
        self.assertEqual((rec["attempt"], rec["take_state"]), (row["attempt_id"], "waiting_for_asset"))
        self.assertIn("not the clip in place", rec["warnings"][0])
        self.assertEqual(rec["source"]["path"], row["review_file"])

    def test_nothing_without_a_take_said_by_its_model(self):
        with self.assertRaises(FilmError) as caught:
            self.line()
        self.assertIn("no accepted take made by a provider", str(caught.exception))
        self.choose(overrides={"video:A03": REFERENCE})
        self.speaks(None)
        with self.assertRaises(FilmError) as caught:
            self.line()
        self.assertIn("does not ask for lip sync", str(caught.exception))
        self.assertFalse((self.work / "voice/parts/old").exists())

    def test_a_mended_clip_gets_its_line_laid_again(self):
        self.made()
        first = self.line()
        clip = self.work / "clips/A03.mp4"
        note = {"replaced": "clips/old/A03.1.mp4", "replaced_sha256": "1" * 64, "sha256": file_hash(clip),
                "gaps": list(range(10, 160, 24)), "frames": 175}
        self.put("clips/mended.json", json.dumps({"A03": note}))
        code, out, err = quiet(lipsync.main, ["remend", str(self.film_dir), "--round", "5", "--by", "agent", "--note",
                                              "A03 was mended: its line follows"])
        self.assertEqual(code, 0, err)
        self.reload()
        done, = json.loads(out)
        rec = json.loads((self.work / "voice/lipsync.json").read_text())["A03"]
        onset, dur = first["onset_in_clip"], first["made"]["dur"]
        shown = lipsync.mended_time(onset, note["gaps"])                  # where the mended clip shows the onset
        ratio = (lipsync.mended_time(onset + dur, note["gaps"]) - shown) / dur
        self.assertEqual((done["shot"], done["state"]), ("A03", "laid again"))
        self.assertAlmostEqual(done["ratio"], ratio, places=3)
        self.assertAlmostEqual(rec["placed"]["shown_at"], shown, places=6)
        lay = math.floor((shown - HEAD) * 24 + 1e-6)
        self.assertEqual(self.shot()["vo_at"], round(lay / 24, 6))
        self.assertEqual(rec["mended_clip_sha256"], note["sha256"])
        self.assertEqual(rec["earlier"][-1]["placed"]["ratio"], 1.0)
        y, sr = sf.read(self.work / "voice/parts/libai_intro.wav", dtype="float32")
        self.assertAlmostEqual(len(y) / sr, dur * ratio + rec["placed"]["pad_s"], delta=0.03)
        self.assertTrue((self.work / "voice/parts/old/libai_intro.2.wav").is_file())    # the unmended line kept
        code, out, _ = quiet(lipsync.main, ["remend", str(self.film_dir), "--round", "5", "--by", "agent", "--note",
                                            "again"])
        self.assertEqual(json.loads(out)[0]["state"], "unchanged")
        self.put("voice/parts/libai_intro.wav", tone(2.5, 48000, hz=300))     # another line put in its place since
        self.put("clips/mended.json", json.dumps({}))
        code, out, _ = quiet(lipsync.main, ["remend", str(self.film_dir), "--round", "6", "--by", "agent", "--note",
                                            "the clip was made again"])
        self.assertEqual(json.loads(out)[0]["state"], "left alone")       # not this command's to move
        self.assertEqual(file_hash(self.work / "voice/parts/libai_intro.wav"), file_hash(tone(2.5, 48000, hz=300)))

    def test_the_score_says_skipped_without_the_model_and_is_kept_with_it(self):
        self.made()
        self.line()
        code, out, _ = quiet(lipsync.main, ["score", str(self.film_dir), "A03"])
        self.assertEqual(code, 0)
        self.assertIn("skipped", out)
        self.assertFalse((self.work / "notes/review/lipsync").exists())
        rec = json.loads((self.work / "voice/lipsync.json").read_text())["A03"]
        heard = []

        def mouth(clip, sound, at, label, npy):
            heard.append((Path(clip).name, at, label))
            native = "own voice" in label
            return {"score": {"corr": 0.5, "lag": 1, "silence_motion": 0.2},
                    "curve": {"best_lag": 1 if native else 2, "best": 0.55, "curve": {}}}
        with mock.patch.object(lipsync, "missing_models", return_value=[]), \
                mock.patch.object(lipsync, "mouth", side_effect=mouth):
            code, out, err = quiet(lipsync.main, ["score", str(self.film_dir), "A03"])
        self.assertEqual(code, 0, err)
        self.reload()
        kept = json.loads((self.work / "notes/review/lipsync/A03.json").read_text())
        self.assertEqual(heard, [("A03.mp4", "0.5,0.4,0.2", "A03"),
                                 (Path(rec["source"]["path"]).name, "0.5,0.4,0.2", "A03 own voice")])
        self.assertEqual((kept["bar"]["lag_vs_native"], kept["bar"]["lag_within_one_frame_of_native"],
                          kept["bar"]["corr_at_least_0.4"]), (1, True, True))
        self.assertAlmostEqual(kept["onset_in_clip"], self.shot()["vo_at"] + HEAD, places=3)
        self.assertEqual(kept["part"]["sha256"], file_hash(self.work / "voice/parts/libai_intro.wav"))


class Converting(Line):
    """The take's reading said again in Li Bai's own voice (the poem's), by fal's speech-to-speech, faked."""
    lip = dict(voice="convert", phrases=PHRASES, target=["1a", "1b"])

    def setUp(self):
        super().setUp()
        self.put("voice/parts/1a.wav", tone(2.0, 48000, hz=180))
        self.put("voice/parts/1b.wav", tone(2.2, 48000, hz=200))
        self.http.on("POST", f"{FAL_QUEUE}/fal-ai/chatterbox/speech-to-speech$", ok({
            "request_id": "c1", "status_url": f"{CONVERTER}/status", "response_url": CONVERTER}))
        self.http.on("GET", f"{CONVERTER}/status$", ok({"status": "IN_PROGRESS"}), ok({"status": "COMPLETED"}))
        self.http.on("GET", f"{CONVERTER}$", ok({"audio": {"url": "https://v3.fal.media/files/x/converted.wav"}}))
        self.http.on("GET", "v3.fal.media", self.converted)

    def converted(self, call):
        """What the converter gives back: the reading it was sent, 40 ms late, a little quieter."""
        sent = next(c for c in self.http.calls if c["url"].endswith("speech-to-speech"))["payload"]
        y, sr = sf.read(io.BytesIO(base64.b64decode(sent["source_audio_url"].split(",", 1)[1])), dtype="float32")
        out = io.BytesIO()
        sf.write(out, np.concatenate([np.zeros(int(0.04 * sr), np.float32), 0.7 * y]), sr, format="WAV")
        return data(out.getvalue(), "audio/wav")

    def converter(self):
        return lipsync.Converter(Fal("f-key", self.http), every=0)

    def test_the_line_is_said_again_in_his_own_voice_booked_and_settled(self):
        self.made()
        rec = self.line(converter=self.converter())
        sent = self.http.sent("POST", "speech-to-speech")[0]
        self.assertEqual(set(sent["payload"]), {"source_audio_url", "target_voice_audio_url"})
        self.assertTrue(all(v.startswith("data:audio/wav;base64,") for v in sent["payload"].values()))
        for call in self.http.calls:        # the key goes to fal's queue and nowhere else
            self.assertEqual("Authorization" in call["headers"], FAL_QUEUE in call["url"], call["url"])
        booked, = ledger.read(self.work)
        self.assertEqual((booked["kind"], booked["route"], booked["unit"], booked["state"], booked["receipt"],
                          booked["request"]), ("voice", lipsync.CONVERT_ROUTE, "fal_usd", "done", "c1", "video:A03"))
        self.assertEqual(booked["amount"], round(booked["seconds"] / 60 * lipsync.CONVERT_PER_MINUTE, 6))
        conversion = rec["conversion"]
        self.assertEqual((conversion["booking"], conversion["receipt"], conversion["target"]),
                         (booked["id"], "c1", ["1a", "1b"]))
        self.assertEqual(conversion["target_sha256"]["1a"], file_hash(self.work / "voice/parts/1a.wav"))
        kept = self.work / conversion["output"]["path"]
        self.assertTrue(kept.name.startswith("lipsync-A03.") and kept.suffix == ".wav")
        self.assertEqual(file_hash(kept), conversion["output"]["sha256"])
        self.assertAlmostEqual(conversion["moved_s"], 0.04, delta=0.011)        # lined up with the take's reading
        self.assertLessEqual(rec["timing_ms"], 20)
        self.assertNotIn("warnings", rec)
        self.assertEqual(rec["mode"], "convert")
        self.assertEqual(self.shot()["lipsync"]["voice"], "convert")
        self.assertEqual(self.states()["video:A03"], "accepted")

    def test_nothing_is_sent_or_booked_without_the_makers_word(self):
        self.made()
        self.put("production.json", json.dumps({"production_approved": False}))
        with self.assertRaises(FilmError) as caught:
            self.line(converter=self.converter())
        self.assertIn("production_approved", str(caught.exception))
        self.assertEqual(self.http.sent("POST", "speech-to-speech"), [])
        self.assertEqual(ledger.read(self.work), [])
        self.assertEqual((self.work / "voice/parts/libai_intro.wav").read_bytes(), self.old_line)
        self.assertNotIn("vo_at", self.fixes()["shots"]["A03"]["set"])

    def test_a_refusal_owes_nothing(self):
        self.made()
        self.http.on("POST", f"{FAL_QUEUE}/fal-ai/chatterbox/speech-to-speech$",
                     tm.Response(422, {"Content-Type": "application/json"}, b'{"detail": "audio too short"}'))
        with self.assertRaises(FilmError):
            self.line(converter=self.converter())
        booked, = ledger.read(self.work)
        self.assertEqual((booked["state"], booked["amount"]), ("failed", 0))
        self.assertEqual((self.work / "voice/parts/libai_intro.wav").read_bytes(), self.old_line)

    # the own-voice tests of Line, run again here, would cut and convert: they are Line's
    test_the_line_is_cut_from_the_take_and_laid_where_the_mouth_says_it = None
    test_phrases_measured_on_the_old_line_are_kept_with_the_take = None
    test_a_take_still_in_review_can_be_cut_and_is_said_to_be_so = None
    test_nothing_without_a_take_said_by_its_model = None
    test_a_mended_clip_gets_its_line_laid_again = None
    test_the_score_says_skipped_without_the_model_and_is_kept_with_it = None


class Storing(unittest.TestCase):
    def test_the_record_of_where_a_line_came_from_is_saved_with_the_work(self):
        from studio import store
        self.assertIn("voice/lipsync.json", store.WORK_RECORDS)


if __name__ == "__main__":
    unittest.main()
