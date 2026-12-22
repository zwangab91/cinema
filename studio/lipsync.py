"""Lip sync: a shot in which someone is seen saying a line, with the mouth and the voice from one take.

The method is Tianmu's round 7 (.claude/skills/film-studio/case/09-lipsync-and-dialogue.md): the routes that drove a
mouth from a recording scored worst, and Gemini Omni speaking the line itself, in its own voice, scored best. Omni
takes a picture and words, never a recording, so the line it speaks is asked for phrase by phrase, each at its time
("at about 1.6 seconds "太白兄，" (about one second); a pause; ..."), and the line the film plays is then cut from the
take's own sound. A shot asks for this with lipsync=dict(...) beside its say and vo (in film.py, or in fixes.json):

    lipsync=dict(
        voice="own",                     # "own": the take's voice is the line (a speaker heard only here);
                                         # "convert": the take's reading said again in the speaker's own voice, the
                                         # one heard elsewhere (the narrator), by speech-to-speech. Left out: "convert"
                                         # if the speaker says anything else in the film, else "own"
        phrases=[[1.6, "太白兄，", 1.0], [3.5, "此去吴越，", 1.0]],   # start in the shot (s), words, length (s);
                                         # left out, measured on the recorded line where the shot lays it
        target=["1a", "1b", "2a", "2b"], # convert: the voice parts whose recordings are the voice to convert to
                                         # (left out: about 15 s of the speaker's other lines)
        voice_desc="a deep, calm, slightly hoarse male voice",
        language="Mandarin Chinese",     # left out: the film's LANGUAGE, else Mandarin Chinese
        prompt="...",                    # what the clip shows, in place of the one built from video and motion;
    )                                    # the timed words and the speaking tail are still added to it

The plan (studio.plan) then lets the shot take a clip route without reference audio that makes sound (Omni): the
request asks the model to say the line itself (settings speaks_itself and phrases), sends no recording, and is made,
booked on its own route and held for review through the journal like any clip in which someone speaks
(studio.produce run, then import once a person has looked at it). The commands here do the rest:

    python -m studio.lipsync phrases films/x SHOT [--round N --by NAME --note "..." --write]
        the phrase timings of the recorded line (voice/parts/<line>.wav) where the timeline lays it in the shot;
        --write keeps them as the shot's lipsync.phrases (fixes.json), which the take is asked with
    python -m studio.lipsync line films/x SHOT --round N --by NAME --note "..." [--voice own|convert]
                                 [--job ATTEMPT] [--from S --to S]
        the line cut from the accepted take's sound as the provider made it (journal/media; or the attempt named,
        one still in review included), cleaned, the sound between phrases held 30 dB down; "own" levelled to the old
        line, "convert" said again in the target voice (fal-ai/chatterbox/speech-to-speech; booked in
        journal/services.json before it is sent and settled after); written as voice/parts/<line>.wav (the old one
        set aside in voice/parts/old/), its length in voice/voice.json, and the shot's vo_at set (fixes.json) so
        the line lands where the mouth speaks: after the shot's head and clip_in, and on a mended clip laid where
        the mended clip shows its onset and stretched to end where it shows its end (the frames the mend put back)
    python -m studio.lipsync remend films/x [--only SHOT ...] --round N --by NAME --note "..."
        the same placing done again for every line made here whose clip was mended (or trimmed) since
    python -m studio.lipsync score films/x SHOT [--at X,Y,W] [--no-native]
        the mouth against the line on the clip in place (eval_utils.lipscore and lipcurve) and against the take's
        own voice (its native lag): notes/review/lipsync/<SHOT>.json. Without the landmark model (CINEMA_MODELS) it
        says "skipped" and changes nothing

Why the replaced line is not a journal import: voice/parts/<line>.wav is no request's slot (the speech requests fill
voice/raw/<line>_t<k>.wav, which stay as they are), and a clip that speaks its line itself is not made from a
recording, so its request has no part:<line> reference and its fingerprint does not change with the part. Replacing
the part therefore leaves every request where it stood (`produce status` calls the take and the speech takes
accepted). What the part now is, and where it came from, is in voice/lipsync.json: the take (attempt id, its file
and SHA-256), the mode, the conversion's booking and the provider's request id, where the line was cut, its gain,
and the mend. The line as cut from the take is kept (voice/parts/old/<line>.take-<attempt>.<mode>.wav), the
converter's file as it came (journal/media/lipsync-<shot>.<hash16>.<ext>), and studio.voicecheck leaves a line made
here as it is.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import load_film, models_dir, work_dir
from .routes import FilmError

SR = 48000              # the voice parts' rate (studio.voicecheck)
DETECT_SR = 16000       # where speech is looked for
KEYS = ("voice", "phrases", "target", "voice_desc", "language", "prompt")
VOICES = ("own", "convert")
LANGUAGE = "Mandarin Chinese"
PRE, POST = 0.06, 0.3   # seconds of the take kept before the first phrase and after the last
HOLD_DB = -30.0         # the take's own room between phrases: the mix lays the shot's ambience
TARGET_SECONDS = 15.0   # of the speaker's own voice, for the converter (Tianmu: 15.6 s)
RECORD = "voice/lipsync.json"
REVIEW = "notes/review/lipsync"
# speech-to-speech on fal: a reading said again in another voice, its timing kept (Tianmu P08: within 20 ms)
CONVERT_ENDPOINT = "fal-ai/chatterbox/speech-to-speech"
CONVERT_ROUTE = "fal:chatterbox-speech-to-speech"
CONVERT_PER_MINUTE = 0.015      # fal_usd; fal's price page as read for Tianmu round 7 (2026-12-16). An estimate
# ffmpeg's rubberband as studio.mend's lines were stretched (mendline.py): pitch and formants kept
RUBBERBAND = ("rubberband=tempo={:.6f}:transients=smooth:detector=soft:formant=preserved:pitchq=quality:"
              "channels=together")
PHRASE = re.compile(r"[^，。？！；、,.?!;]+[，。？！；、,.?!;]*")
HAN = re.compile(r"[一-鿿]")

SPEAKING_TAIL = ("The speaker's lips, jaw and cheeks form every syllable naturally, with real teeth and tongue and "
                 "small breaths between phrases; the lips close fully for the m and b sounds. Only the speaker "
                 "speaks; anyone else in the frame stays silent, mouth closed. A single continuous take with no cuts. "
                 "Camera: static. Sound: only the speaker's voice{under}; no music. No subtitles, no captions and no "
                 "on-screen text of any kind.")


# ------------------------------------------------------------------------------------------------ the shot's data
def spec(shot) -> dict | None:
    """The shot's lipsync, checked: None if it has none. A key the studio does not read is refused, not ignored."""
    lip = shot.get("lipsync")
    if not lip:
        return None
    where = f"shot {shot['id']}: lipsync"
    if not isinstance(lip, dict) or set(lip) - set(KEYS):
        raise FilmError(f"{where} is a dict of {', '.join(KEYS)}"
                        + (f"; not {sorted(set(lip) - set(KEYS))}" if isinstance(lip, dict) else ""))
    if not (shot.get("say") and shot.get("vo")):
        raise FilmError(f"{where}: nobody is seen saying a line in this shot (say and vo)")
    if lip.get("voice") is not None and lip["voice"] not in VOICES:
        raise FilmError(f"{where}['voice'] is one of {', '.join(VOICES)}")
    phrases = lip.get("phrases")
    if phrases is not None:
        ok = isinstance(phrases, (list, tuple)) and phrases and all(
            isinstance(p, (list, tuple)) and len(p) == 3 and _num(p[0]) and p[0] >= 0 and isinstance(p[1], str)
            and p[1].strip() and _num(p[2]) and p[2] > 0 for p in phrases)
        if not ok or any(b[0] < a[0] for a, b in zip(phrases, phrases[1:])):
            raise FilmError(f"{where}['phrases'] is a list of [start in the shot (s), words, length (s)], in order")
    target = lip.get("target")
    if target is not None and not (isinstance(target, (list, tuple)) and target
                                   and all(isinstance(x, str) and x for x in target)):
        raise FilmError(f"{where}['target'] is a list of voice part ids")
    for key in ("voice_desc", "language", "prompt"):
        if lip.get(key) is not None and (not isinstance(lip[key], str) or not lip[key].strip()):
            raise FilmError(f"{where}[{key!r}] must be text")
    return dict(lip)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def mode_of(film, shot, lip) -> str:
    """own or convert: as the shot says, else convert where the speaker is heard elsewhere in the film."""
    if lip.get("voice"):
        return lip["voice"]
    return "convert" if speaker_of(film, shot) in other_voices(film, shot["vo"]) else "own"


def speaker_of(film, shot) -> str:
    line = (getattr(film, "DIALOGUE", None) or {}).get(shot["vo"]) or {}
    return line.get("voice") or shot["say"][0]


def other_voices(film, line_id) -> set:
    """Who is heard in the film besides in this line: the poem's reciter (libai) and every other line's speaker."""
    return {"libai"} | {d.get("voice") for k, d in (getattr(film, "DIALOGUE", None) or {}).items() if k != line_id}


def language_of(film, lip) -> str:
    given = lip.get("language") or getattr(film, "LANGUAGE", None)
    return {"zh": LANGUAGE, "cmn": LANGUAGE, "en": "English"}.get(given, given) if given else LANGUAGE


def texts(text: str) -> list[str]:
    """The written line in its phrases, cut after each mark of punctuation: 诸君，且听我一梦。 -> 诸君， | 且听我一梦。"""
    out = [p.strip() for p in PHRASE.findall(text or "") if p.strip()]
    return out or [text.strip()]


# ------------------------------------------------------------------------------------------------ what the plan asks
def makes_sound(route) -> bool:
    """Whether a clip route gives its clips their own sound: one that is asked for none (generate_audio = false)
    cannot say a line."""
    return route.capability == "video" and not route.local and (route.transport.get("args") or {}).get(
        "generate_audio") is not False


def speaks_itself(shot, route) -> bool:
    """Whether the plan asks this shot's route to say its line itself: the shot asks for it (lipsync) and the route
    takes no recording to follow. A route that does take one keeps doing so (the recording is sent)."""
    return bool(shot.get("lipsync")) and not route.local and not route.reference_audio


def asked(film, shot, line, t, route) -> dict:
    """What the plan asks a route that says the line itself: the phrases in the clip's own time (start, words,
    length), the language, the shot's part of the prompt (base) and the words added to it (said).

    A phrase's time in the clip is its time in the shot plus the shot's head (the half dissolve the clip starts
    with), as the plan places a recording; clip_in is chosen after the take, so it is left out (studio.lipsync line
    lays the line after it)."""
    from .routes import catalog
    lip = spec(shot)
    if not makes_sound(route):
        can = sorted(r.name for r in catalog().values() if r.capability == "video" and makes_sound(r)
                     and not r.reference_audio)
        raise FilmError(f"{route.name} makes its clips without sound, so it cannot say the line itself; one that "
                        f"can: {can}")
    language = language_of(film, lip)
    at_shot = lip.get("phrases") or planned(film, shot, line)
    head = t["head"]
    phrases = [[round(a + head, 3), w, round(n, 3)] for a, w, n in at_shot]
    if phrases[-1][0] + phrases[-1][2] > (route.max_seconds or 1e9):
        raise FilmError(f"the line's last phrase ends at {phrases[-1][0] + phrases[-1][2]:.1f} s in the clip; "
                        f"{route.name} makes at most {route.max_seconds:g} seconds")
    return {"phrases": phrases, "language": language, "base": base_prompt(film, shot, lip),
            "said": speaking(phrases, language, lip.get("voice_desc"), shot.get("sound") or "")}


def planned(film, shot, line) -> list:
    """The shot's phrases in shot time when the film gives none: measured on the recorded line where the shot lays
    it, else (no line recorded yet) the whole line at its place, for its estimated length. `line` keeps the phrases
    a take was asked with as the shot's own once it replaces the recording, so the request stays the one made."""
    if (work_dir(film.SLUG) / "voice" / "parts" / f"{shot['vo']}.wav").is_file():
        return measure(film, shot)
    return [[round(float(shot["vo_at"]), 3), shot["say"][1], round(float(line["dur"]), 3)]]


def base_prompt(film, shot, lip) -> str:
    """What the clip shows: the film's style, the shot's video and motion (or lipsync.prompt). The camera and the
    sound are the speaking tail's: a mouth is read best on a still frame."""
    if lip.get("prompt"):
        return lip["prompt"].strip()
    bits = [film.STYLE_VIDEO + ".", shot["video"]]
    if shot.get("motion"):
        bits.append(shot["motion"])
    return " ".join(b.strip() for b in bits if b and b.strip())


NUMBERS = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def say_length(seconds: float) -> str:
    """A phrase's length in words, to the nearest half second: about half a second, about one and a half seconds."""
    h = max(round(seconds * 2) / 2, 0.5)
    whole, half = int(h), h % 1 == 0.5
    if h == 0.5:
        return "about half a second"
    if whole > 10:
        return f"about {h:g} seconds"
    if whole == 1 and not half:
        return "about one second"
    return f"about {NUMBERS[whole]}{' and a half' if half else ''} seconds"


def speaking(phrases, language, voice_desc=None, sound="") -> str:
    """The words added to a speaking clip's prompt: the line phrase by phrase at its times, then how the mouth moves
    and what is heard (Tianmu's round 7 prompts, lipomni.py)."""
    how = f"in {language}" + (f", in {voice_desc.strip().rstrip('.')}" if voice_desc else "")
    words = []
    for i, (at, text, n) in enumerate(phrases):
        if i:
            gap = at - (phrases[i - 1][0] + phrases[i - 1][2])
            words.append("a pause" if gap >= 0.6 else "a short breath")
        words.append(f'at about {at:.1f} seconds "{text}" ({say_length(n)})')
    under = f", and quietly under it: {sound.strip().rstrip('.')}" if sound and sound.strip() else ""
    return (f"The speaker says the line {how}: {'; '.join(words)}. Then the speaker is silent, mouth calmly closed, "
            f"to the end of the take. " + SPEAKING_TAIL.format(under=under))


# ------------------------------------------------------------------------------------------------ sound
def read(path=None, sr=SR, *, data: bytes | None = None, name=None):
    """The sound of a file (or of bytes), mono float32 at sr, from its first sample."""
    import numpy as np
    source = "pipe:0" if data is not None else str(path)
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", source, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       input=data, capture_output=True)
    label = name or (Path(path).name if path else "the file")
    if r.returncode:
        raise FilmError(f"{label}: its sound could not be read ({r.stderr.decode(errors='replace').strip()[-160:]})")
    y = np.frombuffer(r.stdout, np.float32).copy()
    if not len(y):
        raise FilmError(f"{label}: there is no sound in it")
    return y


def filtered(y, sr, af: str):
    """y through an ffmpeg audio filter."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", af,
                        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-"], input=y.astype(np.float32).tobytes(),
                       capture_output=True)
    if r.returncode:
        raise FilmError(f"ffmpeg {af.split('=')[0]}: {r.stderr.decode(errors='replace').strip()[-200:]}")
    return np.frombuffer(r.stdout, np.float32).copy()


def write_wav(path: Path, y, sr=SR):
    """A voice part as studio.voicecheck writes them: 48 kHz mono, 24-bit; whole or not at all."""
    import numpy as np
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.wav")
    try:
        sf.write(tmp, np.clip(y, -1, 1).astype(np.float32), sr, subtype="PCM_24")
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()


def wav_bytes(y, sr=SR) -> bytes:
    import numpy as np
    import soundfile as sf
    buf = io.BytesIO()
    sf.write(buf, np.clip(y, -1, 1).astype(np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def envelope(y, sr):
    """The speech band's loudness (120-4000 Hz, RMS over 25 ms) every 10 ms, its peak 1."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    x = np.asarray(y, np.float64)
    if len(x) > 30:
        x = sosfiltfilt(butter(4, [120, min(4000, 0.45 * sr)], btype="band", fs=sr, output="sos"), x)
    hop, win = sr // 100, int(0.025 * sr)
    p = np.concatenate([[0.0], np.cumsum(np.pad(x * x, (win // 2, win - win // 2)))])
    n = len(x) // hop
    starts = np.arange(n) * hop
    e = np.sqrt(np.maximum((p[starts + win] - p[starts]) / win, 0))
    return e / (e.max() + 1e-12) if n else e


def spans(y, sr, *, thr=0.06, gap=0.25, shortest=0.08) -> list:
    """Where speech is: the speech band's loudness over thr of its peak, pauses under gap joined, bits under
    shortest dropped (lipfit.py's phrases()). [(start, end)] in seconds."""
    e = envelope(y, sr) > thr
    runs, i = [], 0
    while i < len(e):
        if e[i]:
            j = i
            while j < len(e) and e[j]:
                j += 1
            runs.append([i / 100, j / 100])
            i = j
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] < gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [(round(a, 3), round(b, 3)) for a, b in merged if b - a >= shortest]


def pair(found, words) -> list:
    """Speech spans and the written phrases, one to one: [(start, end, words)]. More pauses than phrases: the
    shortest pauses are joined. Fewer: each phrase goes to the span in whose share of the speaking time its middle
    syllable falls, and a span no phrase falls in joins the one before."""
    found = [list(s) for s in found]
    while len(found) > len(words) and len(found) > 1:
        i = min(range(len(found) - 1), key=lambda k: found[k + 1][0] - found[k][1])
        found[i][1] = found[i + 1][1]
        del found[i + 1]
    if len(found) == len(words):
        return [(a, b, w) for (a, b), w in zip(found, words)]
    sizes = [max(len(HAN.findall(w)) or len(w.split()), 1) for w in words]
    talk = [b - a for a, b in found]
    groups, done = [[] for _ in found], 0
    for w, n in zip(words, sizes):
        at = (done + n / 2) / sum(sizes) * sum(talk)
        done += n
        k, edge = 0, talk[0]
        while k < len(found) - 1 and at > edge:
            k += 1
            edge += talk[k]
        groups[k].append(w)
    out, start = [], None
    for (a, b), g in zip(found, groups):
        if g:
            out.append([a if start is None else start, b, "".join(g)])
            start = None
        elif out:
            out[-1][1] = b
        else:
            start = a if start is None else start
    return [tuple(x) for x in out]


def speech_rms(y, found, sr=SR) -> float:
    import numpy as np
    parts = [y[int(a * sr):int(b * sr)] for a, b in found if int(b * sr) > int(a * sr)]
    seg = np.concatenate(parts) if parts else y
    return float(np.sqrt(np.mean(seg.astype(np.float64) ** 2))) if len(seg) else 0.0


def hold(y, found, sr=SR, db=HOLD_DB):
    """y with everything outside the speech (each span from 80 ms before to 120 ms after) held db down, with 60 ms
    ramps (lipparts.py): the take's crickets and fire between phrases are not the line."""
    import numpy as np
    low = 10 ** (db / 20)
    gain = np.full(len(y), low, np.float32)
    ramp = int(0.06 * sr)
    for a, b in found:
        i0, i1 = max(int((a - 0.08) * sr), 0), min(int((b + 0.12) * sr), len(y))
        if i1 <= i0:
            continue
        gain[i0:i1] = 1.0
        lo = max(i0 - ramp, 0)
        gain[lo:i0] = np.maximum(gain[lo:i0], np.linspace(low, 1, i0 - lo, dtype=np.float32))
        hi = min(i1 + ramp, len(y))
        gain[i1:hi] = np.maximum(gain[i1:hi], np.linspace(1, low, hi - i1, dtype=np.float32))
    return (y * gain).astype(np.float32)


def fades(y, sr=SR, fin=0.01, fout=0.03):
    import numpy as np
    y = y.copy()
    a, b = min(int(fin * sr), len(y)), min(int(fout * sr), len(y))
    if a:
        y[:a] *= np.linspace(0, 1, a, dtype=np.float32)
    if b:
        y[-b:] *= np.linspace(1, 0, b, dtype=np.float32)
    return y


def measure(film, shot) -> list:
    """The phrases of the shot's recorded line (voice/parts/<line>.wav) where the shot lays it (vo_at):
    [[start in the shot, words, length]]."""
    work = work_dir(film.SLUG)
    path = work / "voice" / "parts" / f"{shot['vo']}.wav"
    if not path.is_file():
        raise FilmError(f"{shot['id']}: no recorded line to measure (voice/parts/{shot['vo']}.wav); make the voice "
                        "first (studio.voicecheck)")
    found = spans(read(path, DETECT_SR), DETECT_SR)
    if not found:
        raise FilmError(f"voice/parts/{shot['vo']}.wav: no speech found in it")
    at = float(shot["vo_at"])
    return [[round(at + a, 3), w, round(b - a, 3)] for a, b, w in pair(found, texts(shot["say"][1]))]


# ------------------------------------------------------------------------------------------------ the mend
def is_beat(gaps, fps=24) -> bool:
    """Whether a mend's gaps are a once-a-second skip (studio.mend.beat): a frame put back about every second."""
    if len(gaps) < 2:
        return False
    steps = sorted(b - a for a, b in zip(gaps, gaps[1:]))
    return fps - 4 <= steps[len(steps) // 2] <= fps + 4


def mended_time(t: float, gaps, fps=24) -> float:
    """Where a moment t seconds into a clip is shown once studio.mend has put a frame back after each frame in
    gaps: every frame after a gap one frame later, and the moments between a gap's two frames spread over both."""
    f = t * fps
    k = math.floor(f)
    before = sum(1 for g in gaps if g < k)
    return (k + before + (2 if k in set(gaps) else 1) * (f - k)) / fps


def placed(onset: float, length: float, note, head: float, clip_in: int, fps=24) -> dict:
    """Where a line cut from the take at onset (s, in the take as the provider made it) is laid in the shot.

    On a mended clip every moment is shown later by the frames studio.mend put back before it (mended_time): the
    line is laid where the mended clip shows its onset and stretched to end where it shows its end. A once-a-second
    mend puts its frames back at the gaps it found, not one every 24th of a second: averaged, its picture runs
    about 25/24 as long, but a line starting at 1.56 s after gaps at frames 11 and 39 has one frame put back before
    it, not 1.56 (25/24 of its onset laid it late). Over a line the beat's stretch is (the line's frames + the gaps
    in it) / its frames; it is kept between 1 (no gap in it) and (fps + 2) / fps, which a line of a second or more
    never passes (the gaps are 20-28 frames apart), so a shorter line with a gap near each end is not stretched
    past two frames a second (its end then lands under a frame early). The cut shows the clip from its head
    before the shot's start and from its clip_in-th frame; the line is laid on a whole frame (vo_at) with the rest
    of its onset as silence in front of it (pad)."""
    gaps = list((note or {}).get("gaps") or [])
    if gaps:
        shown = mended_time(onset, gaps, fps)
        ratio = (mended_time(onset + length, gaps, fps) - shown) / length if length > 0 else 1.0
        if is_beat(gaps, fps):
            ratio = min(max(ratio, 1.0), (fps + 2) / fps)
    else:
        ratio, shown = 1.0, onset
    target = shown - head - clip_in / fps
    trim = 0.0
    if target < 0:      # the mouth opens before the cut shows the clip: the line starts at the shot's first frame
        trim, target = -target, 0.0
    lay = math.floor(target * fps + 1e-6)
    return {"vo_at": round(lay / fps, 6), "pad_s": round(target - lay / fps, 6), "trim_s": round(trim, 6),
            "ratio": ratio, "shown_at": round(shown, 6), "head": head, "clip_in": clip_in,
            "mended": {"gaps": len(gaps), "beat": is_beat(gaps, fps)} if gaps else None}


def stretch(y, ratio: float, sr=SR):
    """y made ratio times as long, its pitch and formants kept (ffmpeg's rubberband, as mendline.py)."""
    if abs(ratio - 1) < 1e-6:
        return y
    return filtered(y, sr, RUBBERBAND.format(1 / ratio))


def laid(y, place: dict, sr=SR):
    """The line as the shot plays it: stretched for the mend, its onset's sub-frame part as silence before it."""
    import numpy as np
    y = stretch(y, place["ratio"], sr)
    if place["trim_s"]:
        y = y[int(place["trim_s"] * sr):]
    return np.concatenate([np.zeros(int(round(place["pad_s"] * sr)), np.float32), y]).astype(np.float32)


def mend_note(work: Path, sid: str):
    """The mend of the clip in place (clips/mended.json), if the clip in place is that mended clip (or a restore of
    it); None if it was never mended, or the clip has been replaced since."""
    from . import mend, restore
    from .journal import file_hash
    note = mend.notes(work).get(sid)
    here = Path(work) / "clips" / f"{sid}.mp4"
    gaps = mend.timing_gaps(note)        # a later mend that only made frames again keeps the first one's timing
    if not note or not gaps or not here.is_file():
        return None
    note = dict(note, gaps=gaps)
    sha = file_hash(here)
    if sha == note.get("sha256"):
        return note
    fixed = restore.notes(work).get(sid) or {}
    if fixed.get("replaced_sha256") == note.get("sha256") and fixed.get("sha256") == sha:
        return note
    return None


# ------------------------------------------------------------------------------------------------ the take
def _json(path: Path, empty):
    if not path.exists():
        return empty
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise FilmError(f"{path}: unreadable") from None
    return value


def take_of(work: Path, sid: str, job_id: str | None = None) -> dict:
    """The take the line is cut from: the accepted clip's file as its provider made it (journal/media, with its
    sound), or the attempt named (one in review included)."""
    from .journal import file_hash, inside, is_attempt
    rid = f"video:{sid}"
    attempts = _json(work / "journal" / "attempts.json", {})
    accepted = _json(work / "journal" / "accepted.json", {})
    if not isinstance(attempts, dict) or not all(is_attempt(k, v) for k, v in attempts.items()):
        raise FilmError("journal/attempts.json: unreadable")
    record = accepted.get(rid) if isinstance(accepted, dict) else None
    if job_id:
        job = attempts.get(job_id)
        if not job or job["request"]["id"] != rid:
            raise FilmError(f"no attempt {job_id!r} at {rid} in the journal")
    elif record and record.get("attempt_id") in attempts and record.get("original"):
        job = attempts[record["attempt_id"]]
    else:
        review = [j for j in attempts.values() if j["request"]["id"] == rid and j["state"] == "waiting_for_asset"
                  and j.get("review_file")]
        if len(review) != 1:
            raise FilmError(f"{rid} has no accepted take made by a provider"
                            + (f"; name one of the takes in review with --job: {[j['id'] for j in review]}"
                               if review else ": make it first (python -m studio.produce run ... --only " + rid + ")"))
        job = review[0]
    in_place = bool(record and record.get("attempt_id") == job["id"])
    if job["state"] == "succeeded":
        path, sha = job["asset"]["path"], job["asset"]["sha256"]
    elif job.get("review_file"):
        path = job["review_file"]
        receipt = _json(work / "journal" / "receipts" / f"{job['id']}.json", {})
        sha = receipt.get("sha256") if isinstance(receipt, dict) and receipt.get("path") == path else None
        sha = sha or file_hash(inside(work, path))
    else:
        raise FilmError(f"{rid}: attempt {job['id']} has no file yet ({job['state'].replace('_', ' ')})")
    if in_place and record.get("original", {}).get("path"):
        path, sha = record["original"]["path"], record["original"]["sha256"]
    source = inside(work, path)
    if not source.is_file() or file_hash(source) != sha:
        raise FilmError(f"{path} is missing or is not the file the journal names; bring it back (studio.store pull)")
    return {"attempt": job["id"], "path": path, "sha256": sha, "settings": job["request"]["settings"],
            "route": job["request"]["route"], "state": job["state"], "in_place": in_place}


def stream_start(path: Path, kind: str) -> float:
    """When a file's first audio (or video) frame is meant to be heard (seen), as ffprobe reads it."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0" if kind == "audio" else "v:0",
                        "-show_entries", "stream=start_time", "-of", "json", str(path)], capture_output=True)
    try:
        return float(json.loads(r.stdout)["streams"][0].get("start_time") or 0)
    except (ValueError, KeyError, IndexError, TypeError):
        return 0.0


def find_speech(y, sr, asked_phrases=None, window=None) -> list:
    """Where the take speaks the line: speech spans in the take's own time, looked for around the phrases it was
    asked for (from a second before the first to two after the last) or in the window given; a short sound away
    from every phrase asked for (a cup set down, a crackle) is not the line."""
    dur = len(y) / sr
    if window:
        lo, hi = max(window[0], 0.0), min(window[1], dur)
    elif asked_phrases:
        lo = max(asked_phrases[0][0] - 1.0, 0.0)
        hi = min(asked_phrases[-1][0] + asked_phrases[-1][2] + 2.0, dur)
    else:
        lo, hi = 0.0, dur
    if hi - lo < 0.2:
        raise FilmError(f"the take's sound runs {dur:.2f} s: nothing to look for the line in between {lo:.2f} and "
                        f"{hi:.2f} s")
    found = [(round(lo + a, 3), round(lo + b, 3)) for a, b in spans(y[int(lo * sr):int(hi * sr)], sr)]
    if asked_phrases and not window:
        near = [(p[0] - 0.4, p[0] + p[2] + 0.4) for p in asked_phrases]
        found = [s for s in found if s[1] - s[0] >= 0.2 or any(s[0] < b and s[1] > a for a, b in near)]
    if not found:
        raise FilmError(f"no speech found in the take's sound between {lo:.2f} and {hi:.2f} s; give the window "
                        "(--from S --to S)")
    return found


# ------------------------------------------------------------------------------------------------ conversion
class Converter:
    """fal's speech-to-speech (chatterbox): a reading said again in another voice, its timing kept. Built on the
    studio's fal client (studio.providers.Fal): the key goes to fal's queue host only, files go as data URIs."""
    endpoint = CONVERT_ENDPOINT

    def __init__(self, fal=None, *, every=3.0, patience=900.0):
        from .providers import Fal
        self.fal = fal or Fal()
        self.every, self.patience = every, patience

    def ready(self):
        """Refuse before anything is booked or sent when there is no usable key."""
        self.fal.headers()

    def submit(self, source: bytes, target: bytes) -> dict:
        body = {"source_audio_url": self.fal.upload(source, "audio/wav"),
                "target_voice_audio_url": self.fal.upload(target, "audio/wav")}
        return self.fal.ticket(self.fal.submit(self.endpoint, body))

    def collect(self, ticket: dict) -> tuple[bytes, str]:
        from .providers import sniff
        deadline = time.monotonic() + self.patience
        while True:
            result = self.fal.wait(ticket)
            if result is not None:
                break
            if time.monotonic() > deadline:
                raise FilmError(f"fal's job {ticket['request_id']} is still running")
            time.sleep(self.every)
        audio = result.get("audio") if isinstance(result, dict) else None
        url = audio.get("url") if isinstance(audio, dict) else audio
        if not isinstance(url, str):
            raise FilmError("fal's answer holds no audio where its description puts one")
        raw, kind = self.fal.download(url)
        kind = sniff(raw, "speech") or kind
        if not kind.startswith("audio/"):
            raise FilmError(f"fal's converted line is not sound ({kind or 'no type'})")
        return raw, kind


def target_ids(film, shot, lip, work: Path) -> list:
    """The voice parts the converter takes as the voice to say the line in: the shot's lipsync.target, else about
    TARGET_SECONDS of the speaker's other recordings (the poem's parts for libai, other lines for another speaker)."""
    if lip.get("target"):
        return list(lip["target"])
    voice = _json(work / "voice" / "voice.json", {})
    lengths = {**(voice.get("parts") or {}), **(voice.get("lines") or {})}
    who = speaker_of(film, shot)
    pool = list(film.poem_parts()) if who == "libai" else []
    pool += [k for k, d in (getattr(film, "DIALOGUE", None) or {}).items() if d.get("voice") == who and k != shot["vo"]]
    out, total = [], 0.0
    for pid in pool:
        if (work / "voice" / "parts" / f"{pid}.wav").is_file():
            out.append(pid)
            total += float((lengths.get(pid) or {}).get("dur") or 0)
            if total >= TARGET_SECONDS:
                break
    if not out:
        raise FilmError(f"shot {shot['id']}: no recording of {who!r}'s own voice to convert to; give "
                        "lipsync target=[voice part ids]")
    return out


def target_voice(work: Path, ids) -> tuple:
    """The target parts in one sound, 0.15 s apart, and each part's SHA-256."""
    import numpy as np
    from .journal import file_hash
    pieces, hashes = [], {}
    for pid in ids:
        path = work / "voice" / "parts" / f"{pid}.wav"
        if not path.is_file():
            raise FilmError(f"lipsync target: no voice/parts/{pid}.wav")
        hashes[pid] = file_hash(path)
        pieces += [read(path, SR), np.zeros(int(0.15 * SR), np.float32)]
    return np.concatenate(pieces[:-1]), hashes


def convert(work: Path, converter, source, target, *, shot: str, line: str, approved: bool) -> tuple:
    """The take's reading said again in the target voice: booked in journal/services.json before it is sent,
    settled with fal's request id after; the converter's file kept as it came in journal/media. Returns the
    converted sound and the record of the call."""
    from . import ledger
    from .journal import EXTENSIONS, FOLDER, atomic_bytes
    from .providers import Failed, Rejected, scrub
    if not approved:
        raise FilmError("Nothing is sent to a provider until the film's maker says so: \"production_approved\": true "
                        "in the work folder's production.json")
    converter.ready()
    seconds = len(source) / SR
    estimate = round(max(seconds, 1.0) / 60 * CONVERT_PER_MINUTE, 6)
    booked = ledger.book(work, kind="voice", route=CONVERT_ROUTE, unit="fal_usd", amount=estimate,
                         what=f"{shot}: the take's reading of {line} said again in the speaker's own voice",
                         request=f"video:{shot}", by="studio.lipsync", locked=True, endpoint=converter.endpoint,
                         seconds=round(seconds, 3))
    try:
        ticket = converter.submit(wav_bytes(source), wav_bytes(target))
    except Rejected as e:       # refused outright: nothing was started, nothing is owed
        ledger.settle(work, booked["id"], state="failed", amount=0, locked=True, error=scrub(str(e))[:300])
        raise
    except Exception as e:      # whether it arrived is not known: the booking stays open, settled from fal's record
        ledger.note(work, booked["id"], locked=True,
                    error=f"no clear answer; look at fal's own record ({scrub(str(e))[:200]})")
        raise
    request_id = ticket["request_id"]
    ledger.note(work, booked["id"], locked=True, receipt=request_id)     # fal's id, as soon as it is known
    try:
        raw, kind = converter.collect(ticket)
    except Failed as e:
        ledger.settle(work, booked["id"], state="failed", receipt=request_id, locked=True, error=scrub(str(e))[:300])
        raise
    except Exception as e:
        raise FilmError(f"{scrub(str(e))[:200]}; fal's job {request_id} is on record in journal/services.json "
                        f"({booked['id']}), still reserved until fal's bill settles it (python -m studio.ledger reconcile); "
                        "running this command again sends, and pays for, a new conversion") from None
    import hashlib
    sha = hashlib.sha256(raw).hexdigest()
    kept = Path(work) / FOLDER / "media" / f"lipsync-{shot}.{sha[:16]}{EXTENSIONS.get(kind, '.bin')}"
    if not kept.is_file():
        atomic_bytes(kept, raw)
    done = ledger.settle(work, booked["id"], state="done", receipt=request_id, locked=True,
                         output=kept.relative_to(work).as_posix())
    y = read(data=raw, name="the converted line")
    return y, {"booking": booked["id"], "receipt": request_id, "endpoint": converter.endpoint,
               "route": CONVERT_ROUTE, "unit": "fal_usd", "amount": done["amount"], "estimate": True,
               "output": {"path": kept.relative_to(work).as_posix(), "sha256": sha, "mime_type": kind}}


def align(y, ref, sr=SR, most=0.5):
    """y moved to line up with ref by their speech loudness (within most seconds), cut or padded to ref's length.
    Returns (y, how far it was moved in seconds; + means y came late)."""
    import numpy as np
    a, b = envelope(ref, sr), envelope(y, sr)
    n = max(len(a), len(b))
    a, b = np.pad(a, (0, n - len(a))), np.pad(b, (0, n - len(b)))
    best, lag = -np.inf, 0
    for k in range(-int(most * 100), int(most * 100) + 1):
        c = float(np.dot(a[max(0, -k):n - max(0, k)], b[max(0, k):n - max(0, -k)]))
        if c > best:
            best, lag = c, k
    shift = int(round(lag / 100 * sr))
    y = y[shift:] if shift >= 0 else np.concatenate([np.zeros(-shift, np.float32), y])
    y = y[:len(ref)] if len(y) >= len(ref) else np.concatenate([y, np.zeros(len(ref) - len(y), np.float32)])
    return y.astype(np.float32), lag / 100


# ------------------------------------------------------------------------------------------------ records
def records(work: Path) -> dict:
    """{shot: what its line is} of the lines made here (voice/lipsync.json)."""
    data = _json(Path(work) / RECORD, {})
    return data if isinstance(data, dict) else {}


def save_record(work: Path, sid: str, record: dict):
    """Write a shot's record; the one it replaces is kept under its "earlier"."""
    from .journal import atomic_json
    data = records(work)
    old = data.get(sid)
    if old:
        record["earlier"] = old.get("earlier", []) + [{k: v for k, v in old.items() if k != "earlier"}]
    data[sid] = record
    atomic_json(Path(work) / RECORD, data)


def put_part(work: Path, line: str, y) -> dict:
    """voice/parts/<line>.wav replaced: the old one set aside in voice/parts/old/ (never deleted), the new one
    written whole."""
    from .journal import file_hash, set_aside
    path = Path(work) / "voice" / "parts" / f"{line}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.new.wav")
    write_wav(tmp, y)
    moved = set_aside(path)
    tmp.replace(path)
    return {"path": f"voice/parts/{line}.wav", "sha256": file_hash(path), "dur": round(len(y) / SR, 3),
            "replaced": f"voice/parts/{moved}" if moved else None}


def keep_cut(work: Path, line: str, attempt: str, mode: str, y) -> str:
    """The line as cut from the take, before any mend (what remend lays again), kept beside the parts set aside:
    voice/parts/old/<line>.take-<attempt>.<mode>.wav, or .<k>.wav where another cut of that take is kept."""
    from .journal import file_hash
    stem = f"voice/parts/old/{line}.take-{attempt[:12]}.{mode}"
    new = Path(work) / f"{stem}.new.wav"
    write_wav(new, y)
    sha, k = file_hash(new), 1
    while True:
        rel = f"{stem}.wav" if k == 1 else f"{stem}.{k}.wav"
        if not (Path(work) / rel).exists() or file_hash(Path(work) / rel) == sha:
            new.replace(Path(work) / rel)
            return rel
        k += 1


def put_length(work: Path, line: str, sid: str, dur: float) -> dict | None:
    """The line's length in voice/voice.json, which the timeline cuts the shot to (a poem part's entry keeps its
    unit and pause). Returns its entry before."""
    from .journal import atomic_json
    path = Path(work) / "voice" / "voice.json"
    voice = _json(path, {"parts": {}, "lines": {}})
    section = "parts" if line in (voice.get("parts") or {}) else "lines"
    before = (voice.get(section) or {}).get(line)
    voice.setdefault(section, {})[line] = {**(before or {}), "file": f"voice/parts/{line}.wav", "dur": round(dur, 3),
                                           "lipsync": sid}
    atomic_json(path, voice)
    return before


def made_here(work: Path, line: str) -> dict | None:
    """{shot, entry} if voice/parts/<line>.wav is still the line studio.lipsync made (its voice.json entry), so that
    studio.voicecheck, cutting the recitation again, leaves it as it is; None otherwise."""
    from .journal import file_hash
    part = Path(work) / "voice" / "parts" / f"{line}.wav"
    if not part.is_file():
        return None
    for sid, rec in records(work).items():
        if rec.get("line") == line and (rec.get("part") or {}).get("sha256") == file_hash(part):
            voice = _json(Path(work) / "voice" / "voice.json", {})
            entry = (voice.get("parts") or {}).get(line) or (voice.get("lines") or {}).get(line) or {}
            return {"shot": sid, "entry": {**entry, "file": f"voice/parts/{line}.wav", "dur": rec["part"]["dur"],
                                           "lipsync": sid}}
    return None


def set_shot(film_dir: Path, work: Path, sid: str, values: dict, *, round_no, by, note):
    """Change the shot's fields in fixes.json (studio.fixes keeps the old copy and refuses a fix that does not fit)."""
    from . import fixes

    def edit(d):
        d["shots"].setdefault(sid, {}).setdefault("set", {}).update(values)
    fixes.change(film_dir, work, round_no, by, note, f"shot:{sid}", edit)


# ------------------------------------------------------------------------------------------------ the commands
def _film(film_dir):
    film_dir = Path(film_dir)
    if film_dir.is_file():
        film_dir = film_dir.parent
    return film_dir, load_film(film_dir)


def _shot(film, sid: str) -> dict:
    shot = next((s for s in film.all_shots() if s["id"] == sid), None)
    if shot is None:
        raise FilmError(f"the film has no shot {sid}")
    if not (shot.get("say") and shot.get("vo")):
        raise FilmError(f"{sid}: nobody is seen saying a line in this shot (say and vo)")
    return shot


def _cut_of(film, sid: str) -> dict:
    from . import timeline
    return next(s for s in timeline.build(film)["shots"] if s["id"] == sid)


def phrases(film_dir, sid: str, *, write=False, round_no=None, by=None, note=None) -> dict:
    """Measure the phrase timings of the shot's recorded line where the timeline lays it; with write, keep them as
    the shot's lipsync.phrases."""
    film_dir, film = _film(film_dir)
    shot = _shot(film, sid)
    found = measure(film, shot)
    out = {"shot": sid, "line": shot["vo"], "vo_at": shot["vo_at"], "phrases": found, "written": False}
    if write:
        if round_no is None or not by:
            raise FilmError("--write changes the film: give --round, --by and --note")
        lip = spec(shot) or {}
        set_shot(film_dir, work_dir(film.SLUG), sid, {"lipsync": {**lip, "phrases": found}},
                 round_no=round_no, by=by, note=note)
        out["written"] = True
    return out


def make_line(film_dir, sid: str, *, round_no: int, by: str, note: str, voice: str | None = None,
              job: str | None = None, window=None, converter=None) -> dict:
    """The line cut from the shot's take, made the film's: see the module's notes (line). Returns its record."""
    import numpy as np
    from . import plan as planning
    from .journal import file_hash, lock_at
    if not note or not note.strip():
        raise FilmError("say why (--note): the round log quotes it")
    film_dir, film = _film(film_dir)
    shot = _shot(film, sid)
    lip = spec(shot)
    if lip is None:
        raise FilmError(f"{sid}: the shot does not ask for lip sync (lipsync=dict(...)); its clip follows a recording")
    mode = voice or mode_of(film, shot, lip)
    if mode not in VOICES:
        raise FilmError(f"--voice is one of {', '.join(VOICES)}")
    line, fps, work = shot["vo"], film.FPS, work_dir(film.SLUG)
    cut = _cut_of(film, sid)
    clip_in = int(shot.get("clip_in") or 0)
    with lock_at(work):
        take = take_of(work, sid, job)
        settings = take["settings"]
        if not settings.get("speaks_itself"):
            raise FilmError(f"video:{sid}: attempt {take['attempt']} was made to follow a recording "
                            f"({take['route']}), not said by its clip model: its sound is not the line")
        source = work / take["path"]
        offset = stream_start(source, "audio") - stream_start(source, "video")
        y16 = read(source, DETECT_SR)
        found = [(round(a + offset, 3), round(b + offset, 3))
                 for a, b in find_speech(y16, DETECT_SR, [[p[0] - offset, p[1], p[2]] for p in settings.get(
                     "phrases") or []] or None, window and (window[0] - offset, window[1] - offset))]
        y = read(source, SR)
        a = max(found[0][0] - PRE, offset, 0.0)
        b = min(found[-1][1] + POST, offset + len(y) / SR)
        speech = [(round(s - a, 3), round(e - a, 3)) for s, e in found]
        piece = y[int(round((a - offset) * SR)):int(round((b - offset) * SR))]
        cleaned = hold(filtered(piece, SR, "highpass=f=70,afftdn=nr=10:nf=-45"), speech)
        old = work / "voice" / "parts" / f"{line}.wav"
        ref = None
        if old.is_file():
            ref_y = read(old, SR)
            ref = speech_rms(ref_y, spans(read(old, DETECT_SR), DETECT_SR) or [(0, len(ref_y) / SR)])
        conversion, timing = None, None
        if mode == "convert":
            ids = target_ids(film, shot, lip, work)
            target, hashes = target_voice(work, ids)
            approved = planning.production(film)["production_approved"]
            said, conversion = convert(work, converter or Converter(), cleaned, target, shot=sid, line=line,
                                       approved=approved)
            said, moved = align(said, cleaned)
            conversion.update(target=ids, target_sha256=hashes, target_seconds=round(len(target) / SR, 3),
                              moved_s=moved)
            # where its phrases start against the take's reading, both measured the same way (Tianmu kept one
            # whose phrases started within 20 ms of the reading's)
            again, was = spans(said, SR), spans(cleaned, SR)
            if again and len(again) == len(was):
                timing = round(max(abs(p[0] - q[0]) for p, q in zip(again, was)) * 1000)
            out = hold(said, speech)
        else:
            out = cleaned
        level = speech_rms(out, speech)
        gain = (ref / level) if ref and level > 0 else (10 ** (-20 / 20) / level if level > 0 else 1.0)
        out = out * gain
        peak = float(np.abs(out).max()) if len(out) else 0.0
        if peak > 10 ** (-1 / 20):      # held under -1 dBFS by turning it down, not by clipping it
            gain *= 10 ** (-1 / 20) / peak
            out = out * (10 ** (-1 / 20) / peak)
        out = fades(out.astype(np.float32))
        made_rel = keep_cut(work, line, take["attempt"], mode, out)
        note_m = mend_note(work, sid) if take["in_place"] else None
        place = placed(a, len(out) / SR, note_m, cut["head"], clip_in, fps)
        final = laid(out, place)
        values = {"vo_at": place["vo_at"]}
        lip_now = dict(lip, voice=mode)
        if not lip.get("phrases") and settings.get("phrases"):
            # the take was asked with phrases measured on the line this replaces: kept, so the plan asks the same
            lip_now["phrases"] = [[round(p[0] - cut["head"], 3), p[1], p[2]] for p in settings["phrases"]]
        if lip_now != lip:
            values["lipsync"] = lip_now
        set_shot(film_dir, work, sid, values, round_no=round_no, by=by, note=note)
        part = put_part(work, line, final)
        before = put_length(work, line, sid, len(final) / SR)
        record = {
            "line": line, "shot": sid, "mode": mode, "attempt": take["attempt"], "route": take["route"],
            "take_state": take["state"], "source": {"path": take["path"], "sha256": take["sha256"]},
            "asked_phrases": settings.get("phrases"),
            "asked_phrases_in_shot": lip_now.get("phrases"),
            "onset_in_clip": round(a, 6), "cut": {"from_s": round(a, 3), "to_s": round(b, 3)},
            "audio_offset_s": round(offset, 6), "speech": speech, "gain": round(float(gain), 4),
            "gain_db": round(20 * math.log10(max(float(gain), 1e-9)), 2), "levelled_to": "the old line" if ref
            else "-20 dBFS speech", "conversion": conversion, "timing_ms": timing,
            "made": {"path": made_rel, "sha256": file_hash(work / made_rel), "dur": round(len(out) / SR, 3)},
            "placed": place, "mended_clip_sha256": (note_m or {}).get("sha256"), "part": part,
            "voice_json_before": before, "vo_at_before": shot["vo_at"],
            "round": round_no, "by": by, "note": note.strip(),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        warnings = []
        if not take["in_place"]:
            warnings.append("this take is not the clip in place: the line is laid for the take as its provider made "
                            "it; import the take, then run remend if it is mended")
        if conversion and (timing is None or timing > 20):
            warnings.append("the converted line's phrases start " + (f"up to {timing} ms off the take's" if timing
                            else "where they could not be matched with the take's") + " (Tianmu kept one within "
                            "20 ms); listen before keeping it")
        if warnings:
            record["warnings"] = warnings
        save_record(work, sid, record)
    return record


def remend(film_dir, *, only=None, round_no: int, by: str, note: str) -> list:
    """Lay again every line made here whose clip was mended (or trimmed, or given another head) since it was laid."""
    from .journal import file_hash, lock_at
    if not note or not note.strip():
        raise FilmError("say why (--note): the round log quotes it")
    film_dir, film = _film(film_dir)
    work, fps, out = work_dir(film.SLUG), film.FPS, []
    with lock_at(work):
        for sid, rec in sorted(records(work).items()):
            if only and sid not in only:
                continue
            shot = _shot(film, sid)
            part_now = work / "voice" / "parts" / f"{rec['line']}.wav"
            if not part_now.is_file() or file_hash(part_now) != rec["part"]["sha256"]:
                # another line has been put in its place since: that one is not this command's to move
                out.append({"shot": sid, "state": "left alone", "why": f"voice/parts/{rec['line']}.wav is no longer "
                            "the line made here"})
                continue
            accepted = _json(work / "journal" / "accepted.json", {}).get(f"video:{sid}") or {}
            in_place = accepted.get("attempt_id") == rec["attempt"]
            note_m = mend_note(work, sid) if in_place else None
            made = work / rec["made"]["path"]
            if not made.is_file() or file_hash(made) != rec["made"]["sha256"]:
                raise FilmError(f"{rec['made']['path']} is missing or changed: the line cannot be laid again; make "
                                f"it again (python -m studio.lipsync line ... {sid})")
            y = read(made, SR)
            place = placed(rec["onset_in_clip"], len(y) / SR, note_m, _cut_of(film, sid)["head"],
                           int(shot.get("clip_in") or 0), fps)
            was = rec["placed"]
            same = all(abs(place[k] - was[k]) < 1e-6 for k in ("vo_at", "pad_s", "ratio", "trim_s")) \
                and (note_m or {}).get("sha256") == rec.get("mended_clip_sha256") and shot["vo_at"] == place["vo_at"]
            if same:
                out.append({"shot": sid, "state": "unchanged", "vo_at": place["vo_at"]})
                continue
            final = laid(y, place)
            set_shot(film_dir, work, sid, {"vo_at": place["vo_at"]}, round_no=round_no, by=by, note=note)
            part = put_part(work, rec["line"], final)
            before = put_length(work, rec["line"], sid, len(final) / SR)
            new = {k: v for k, v in rec.items() if k != "earlier"}
            new.update(placed=place, mended_clip_sha256=(note_m or {}).get("sha256"), part=part,
                       voice_json_before=before, vo_at_before=shot["vo_at"], round=round_no, by=by,
                       note=note.strip(), at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), relaid=True)
            save_record(work, sid, new)
            out.append({"shot": sid, "state": "laid again", "vo_at": place["vo_at"], "ratio": place["ratio"],
                        "mended": place["mended"], "dur": part["dur"]})
    return out


# ------------------------------------------------------------------------------------------------ the score
def missing_models() -> list:
    """What the mouth score needs and this machine has not got."""
    need = []
    if not (models_dir() / "liveportrait" / "liveportrait" / "landmark.onnx").is_file():
        need.append(f"{models_dir() / 'liveportrait/liveportrait/landmark.onnx'} (CINEMA_MODELS; studio.fetch)")
    for mod in ("cv2", "onnxruntime", "scipy"):
        try:
            __import__(mod)
        except ImportError:
            need.append(f"the {mod} module")
    return need


def _quiet_json(fn, *args) -> dict:
    """Run an eval_utils check that prints one JSON line, and read that line."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*args)
    lines = [x for x in buf.getvalue().splitlines() if x.strip().startswith("{")]
    return json.loads(lines[-1]) if lines else {}


def mouth(clip: Path, sound: Path, at: str, label: str, npy: Path) -> dict:
    """eval_utils.lipscore and lipcurve on a clip and a sound timed to it."""
    from eval_utils import lipcurve, lipscore
    score = _quiet_json(lipscore.main, str(clip), str(sound), at, label, str(npy))
    curve = _quiet_json(lipcurve.curve, str(npy), str(sound), label)
    return {"score": score, "curve": {k: curve.get(k) for k in ("best_lag", "best", "line_frames", "curve")}}


def score(film_dir, sid: str, *, at: str | None = None, native=True) -> dict:
    """The mouth against the line on the clip in place, and against the take's own voice (its native lag)."""
    import numpy as np
    film_dir, film = _film(film_dir)
    shot = _shot(film, sid)
    work, fps = work_dir(film.SLUG), film.FPS
    need = missing_models()
    if need:
        return {"shot": sid, "skipped": "the mouth score needs " + "; ".join(need)}
    face = shot.get("face") if isinstance(shot.get("face"), dict) else {}
    at = at or (",".join(f"{v:g}" for v in face["at"]) if face.get("at") else None)
    if not at:
        raise FilmError(f"{sid}: where is the face? give --at X,Y,W (fractions of the frame), or the shot's "
                        "face=dict(at=...)")
    clip = work / "clips" / f"{sid}.mp4"
    part = work / "voice" / "parts" / f"{shot['vo']}.wav"
    for p in (clip, part):
        if not p.is_file():
            raise FilmError(f"{p.relative_to(work)}: not there")
    from .journal import file_hash, probe
    cut = _cut_of(film, sid)
    onset = float(shot["vo_at"]) + cut["head"] + int(shot.get("clip_in") or 0) / fps
    length = probe(clip, "video")["duration"]
    rec = records(work).get(sid) or {}
    with tempfile.TemporaryDirectory() as tmp:
        track = Path(tmp) / "line.wav"
        y = read(part, SR)
        lead = np.zeros(int(round(onset * SR)), np.float32)
        whole = np.concatenate([lead, y])[:int(length * SR)]
        write_wav(track, np.pad(whole, (0, max(int(length * SR) - len(whole), 0))))
        out = {"shot": sid, "line": shot["vo"], "clip": {"path": f"clips/{sid}.mp4", "sha256": file_hash(clip)},
               "part": {"path": part.relative_to(work).as_posix(), "sha256": file_hash(part)},
               "onset_in_clip": round(onset, 4), "at": at, "line_seconds": round(len(y) / SR, 3),
               **mouth(clip, track, at, sid, Path(tmp) / "clip.lips.npy")}
        source = work / rec["source"]["path"] if rec.get("source") else None
        if native and source and source.is_file():
            out["native"] = mouth(source, source, at, f"{sid} own voice", Path(tmp) / "own.lips.npy")
    lag, best = out["curve"].get("best_lag"), out["curve"].get("best")
    nat = (out.get("native") or {}).get("curve", {}).get("best_lag")
    out["bar"] = {
        "lag_vs_native": None if nat is None or lag is None else lag - nat,
        "lag_within_one_frame_of_native": None if nat is None or lag is None else abs(lag - nat) <= 1,
        "corr_at_best_lag": best, "corr_at_least_0.4": None if best is None else best >= 0.4,
        "silence_motion": out["score"].get("silence_motion"),
        "note": "the bar of case/09 (Checks): the lag within a frame of the take's own; on a line long enough to "
                "rank takes (Tianmu: 7.7 s could, 2.5 s could not) a correlation of 0.4 or more; silence motion "
                "well under 1. The number ranks takes; a person watching it at full size decides"}
    out["scored_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path = work / REVIEW / f"{sid}.json"
    earlier = _json(path, {})
    if earlier:
        out["earlier"] = earlier.get("earlier", []) + [{k: v for k, v in earlier.items() if k != "earlier"}]
    from .journal import atomic_json
    atomic_json(path, out)
    out["file"] = path.relative_to(work).as_posix()
    return out


# ------------------------------------------------------------------------------------------------ command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m studio.lipsync", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def changes(p, required=True):
        p.add_argument("--round", type=int, required=required, help="the review round this belongs to")
        p.add_argument("--by", required=required, help="who decided it (owner, a reviewer, the agent)")
        p.add_argument("--note", required=required, help="why, in a sentence; quote the owner's words where they asked")

    p = sub.add_parser("phrases", help="the recorded line's phrase timings in the shot; --write keeps them")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("--write", action="store_true", help="keep them as the shot's lipsync.phrases (fixes.json)")
    changes(p, required=False)
    p = sub.add_parser("line", help="the line cut from the shot's take: its own voice, or converted")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("--voice", choices=VOICES, help="own: the take's voice; convert: said again in the speaker's own")
    p.add_argument("--job", help="the attempt to cut it from (default: the accepted take)")
    p.add_argument("--from", dest="lo", type=float, help="look for the line from here (s, in the take)")
    p.add_argument("--to", dest="hi", type=float, help="... to here")
    changes(p)
    p = sub.add_parser("remend", help="lay again the lines whose clips were mended or trimmed since")
    p.add_argument("film")
    p.add_argument("--only", nargs="*")
    changes(p)
    p = sub.add_parser("score", help="the mouth against the line (needs the landmark model)")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("--at", help="the face's position, x,y,w as fractions of the frame (default: the shot's face)")
    p.add_argument("--no-native", action="store_true", help="do not score the take with its own voice")
    a = ap.parse_args(argv)
    from .providers import scrub
    try:
        if a.cmd == "phrases":
            out = phrases(a.film, a.shot, write=a.write, round_no=a.round, by=a.by, note=a.note)
        elif a.cmd == "line":
            if (a.lo is None) != (a.hi is None):
                raise FilmError("--from and --to go together")
            out = make_line(a.film, a.shot, round_no=a.round, by=a.by, note=a.note, voice=a.voice, job=a.job,
                            window=(a.lo, a.hi) if a.lo is not None else None)
            out = {**{k: v for k, v in out.items() if k != "earlier"},
                   "next": [f"python -m studio.timeline {a.film}", f"python -m studio.lipsync score {a.film} {a.shot}"]}
        elif a.cmd == "remend":
            out = remend(a.film, only=a.only, round_no=a.round, by=a.by, note=a.note)
        else:
            out = score(a.film, a.shot, at=a.at, native=not a.no_native)
            if out.get("skipped"):
                print(f"studio.lipsync score: skipped: {out['skipped']}")
                return 0
            out = {k: v for k, v in out.items() if k != "earlier"}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    except (FilmError, OSError) as e:
        print(scrub(f"studio.lipsync: {e}"), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
