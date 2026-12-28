"""Export an approved edit without rebuilding it from nominal shot durations.

Set MEASURED_EDIT in a film module to the SHA-256 of the exact UTF-8 timeline.json.
Use a studio.splice timeline, voice_estimated=false and captions in display order.
Caption at/out and all record and clip addresses are integral frames. Captions may
cross cuts or split a spoken line. A shot key identifies an appearance of an asset.
Optional per-appearance fields are description, chapter and sound.
Set caption_languages to ["zh"] for Chinese-only exports. Older timelines
retain the bilingual default, including validation of both subtitle lines.
"""
import hashlib
import json
from pathlib import Path

from .routes import FilmError


def _check(condition, message):
    if not condition:
        raise FilmError(f"Measured edit: {message}")


def _stamp(frame, fps):
    seconds, ms = divmod(round(frame * 1000 / fps), 1000)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


def _ranges(tl, frames):
    shots = tl["shots"]
    _check(isinstance(shots, list) and shots, "missing shots")
    keys = set()
    previous = 0
    for i, shot in enumerate(shots):
        key = shot["key"]
        _check(isinstance(key, str) and key.strip() and key not in keys, "missing or duplicate shot key")
        _check(isinstance(shot["id"], str) and shot["id"].strip(), f"{key}: missing source")
        keys.add(key)
        a, b = shot["record_in"], shot["record_out"]
        c, d = shot["clip_in"], shot["clip_out"]
        cut = shot["cut_frame"]
        _check(all(type(x) is int for x in (a, b, c, d, cut)), f"{key}: expected frame numbers")
        _check(0 <= a <= cut < b <= frames and 0 <= c < d and d - c == b - a, f"{key}: invalid range")
        _check(previous - a == 2 * (cut - a), f"{key}: gap or uncentred transition")
        if i:
            _check(previous <= b and shots[i - 1]["cut_frame"] < cut, f"{key}: invalid cut order")
        if i > 1:
            _check(shots[i - 2]["record_out"] <= a, f"{key}: more than two layers")
        stop = shots[i + 1]["cut_frame"] if i + 1 < len(shots) else frames
        _check(type(stop) is int and abs(shot["start"] * tl["fps"] - cut) < 1e-5 and
               abs(shot["dur"] * tl["fps"] - (stop - cut)) < 1e-5, f"{key}: inconsistent seconds")
        for field in ("description", "chapter", "sound"):
            _check(isinstance(shot.get(field, ""), str), f"{key}: invalid {field}")
        previous = b
    _check(previous == frames, "incomplete edit")
    return shots


def _texts(film, tl):
    fps, frames = tl["fps"], tl["frames"]
    _check(type(fps) is int and fps == film.FPS and fps > 0, "frame rate mismatch")
    _check(tl["size"] == list(film.SIZE), "frame size mismatch")
    _check(type(frames) is int and frames > 0 and abs(tl["duration"] - frames / fps) < 1e-6,
           "duration mismatch")
    _check(tl["voice_estimated"] is False, "unmeasured voice timing")
    shots = _ranges(tl, frames)
    languages = tl.get("caption_languages", ["zh", "en"])
    _check(languages in (["zh"], ["zh", "en"]), "unsupported caption languages")
    _check(isinstance(tl["captions"], list), "expected a caption list")
    rows = []
    srt, last = [], 0
    for n, cue in enumerate(tl["captions"], 1):
        a, b = cue["at"], cue["out"]
        _check(type(a) is int and type(b) is int and last <= a < b <= frames, f"caption {n}: invalid time")
        text = [cue[language] for language in languages]
        _check(all(isinstance(t, str) and t.strip() and t.splitlines() == [t] for t in text),
               f"caption {n}: expected one line per language")
        row = cue.copy()
        if "en" not in languages:
            row.pop("en", None)
        rows.append(row)
        srt.extend([str(n), f"{_stamp(a, fps)} --> {_stamp(b, fps)}", *text, ""])
        last = b
    meta = dict(title=film.TITLE_ZH, title_en=film.TITLE_EN, fps=fps, size=tl["size"],
                frames=frames, seconds=frames / fps, shots=shots, captions=rows)
    paper = [f"# {film.TITLE_ZH}", "", film.TITLE_EN, "",
             f"{_stamp(frames, fps)} · {film.SIZE[0]}×{film.SIZE[1]} · {fps} fps", ""]
    intro = (getattr(film, "SCREENPLAY", None) or {}).get("intro")
    if intro:
        paper.extend([intro, ""])
    j = 0
    for i, shot in enumerate(shots):
        start = shot["cut_frame"]
        stop = shots[i + 1]["cut_frame"] if i + 1 < len(shots) else frames
        if shot.get("chapter"):
            paper.extend([f"## {shot['chapter']}", ""])
        paper.extend([f"### {_stamp(start, fps)} · {shot['key']}", ""])
        for col in ("description", "sound"):
            if shot.get(col):
                paper.extend([shot[col], ""])
        while j < len(rows) and rows[j]["at"] < stop:
            cue = rows[j]
            if "en" in languages:
                paper.extend([f"> {cue['zh']}  ", f"> *{cue['en']}*", ""])
            else:
                paper.extend([f"> {cue['zh']}", ""])
            j += 1
    return {"shots.json": json.dumps(meta, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
            "screenplay.md": "\n".join(paper), "subtitles.srt": "\n".join(srt) + ("\n" if srt else "")}


def exports(film, path: Path) -> dict:
    """Read the pinned timeline once. An invalid or stale edit cannot trigger an estimated export."""
    try:
        raw = path.read_bytes()
        _check(hashlib.sha256(raw).hexdigest() == film.MEASURED_EDIT, "timeline checksum differs")
        return _texts(film, json.loads(raw.decode("utf-8")))
    except FilmError:
        raise
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise FilmError(f"Cannot export measured timeline: {exc}") from exc
