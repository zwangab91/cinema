"""Tone by pitch: the F0 contour of one syllable of a recitation (pyin) and a rough guess at its Mandarin tone.

Catches: a syllable read in the wrong tone, which the pinyin checks cannot hear. studio/voicecheck.py compares
toneless pinyin, so 春望's 胜 read shēng or shèng passes alike; Tianmu's 天台 (tiān tāi) had a 台 that rose +2.8
semitones in the cut take and sounded like tái (case/10, "Tone of a key syllable").

A hint, not a verdict. It measures a pitch curve and names the tone that curve looks like in citation form. Speech
bends tones (sandhi, a half-third before another tone, a falling line end, emotion, a drawn-out recitation), and the
syllable's span may be wrong. Confirm every result by ear before a retake, and give each reading as it should be
heard after sandhi (不 before a 4th tone is bú; a 3rd before a 3rd is a 2nd).

How:
  1. Where the syllable is. Either --at START END (seconds in the file: the best, from listening or a waveform), or
     the line's characters (--text, the film's line by its id with --film, or "text" in the readings file) and the
     character's place (--index, 0 = the first character; punctuation is not counted). Then the voiced part of the
     file is cut into one segment per character at the deepest dips of a "nucleus" curve: the loudness in dB where
     pyin hears voice, the floor where it does not, so a pause or an unvoiced consonant (s, sh, x, q, ch, t, k, p, h,
     f, c, z, zh, j) makes a boundary. Syllables that run together (m, n, l, r, y, w or a vowel at the start) may show
     no dip; the longest segment is then cut in half, and the span can be off by part of a syllable. Check the
     printed spans (or --plot) before trusting a guess, and use --at (or "at" in the readings file) for any reading
     you decide on.
  2. F0 by librosa.pyin over the whole file (60-500 Hz; 16 kHz, 64 ms frames, 10 ms hop); voiced frames only.
  3. Semitones against the speaker's reference: the median F0 of the voiced frames of the whole file, or --ref-hz.
  4. Over the syllable's voiced frames (a 5-frame median), in semitones: start = median of the first 30 %, end =
     median of the last 30 %, low = the lowest point and low_pos where it falls (0 = start, 1 = end), level = the
     median, change = end - start, fall = the highest point of the first half down to end, rise = end up from the
     lowest point of the first half (so a glide into the syllable does not hide its shape), pieces = voiced runs.
  5. The guess, the first rule that fits:
       3 dipping    low_pos 0.2-0.8 and low at least 1.5 st under both start and end
       4 falling    fall >= 3 st and fall >= rise; weak when the fall starts under -2 st (a low fall can be a
                    half-third, 3). The line is 3, not 2.5: a level syllable often drops 2-3 st as its voice ends
       2 rising     rise >= 2.5 st (Tianmu's 台 at +2.8 st was heard as tái)
       1 level high level >= +1 st
       3 level low  level <= -2 st (a half-third)
       none         level and mid (between -2 and +1 st): 1 or 3, decide by ear
     "clear" when the deciding number is 1.5 st or more past its line and the voice does not break inside the span
     (pieces = 1), else "weak". A neutral tone (5) is not guessed.

Readings file (a film's list of special readings: polyphones, archaic readings; suggested place notes/readings.json):
  a JSON list, or {"readings": [...]}, of
    {"line": "4b",          the line's id: a part id from film.POEM or a DIALOGUE id; its file is <voice-dir>/<line>.wav
     "char": "胜",          the character (checked against the line's text when the text is known)
     "index": 3,            its place in the line, 0 = the first character, punctuation not counted
     "pinyin": "shēng",     the reading as it should be heard, with its tone: "shēng" or "sheng1" (5 or none: neutral)
     "at": [1.62, 1.95],    optional: the syllable's span in the line's file, seconds (then no split is made)
     "text": "浑欲不胜簪。",  optional: the line's characters, when --film is not given
     "note": "胜 = bear, endure (shēng, not shèng)"}   optional: why this reading
  Every reading is checked in one run; each row says whether the guess agrees with the reading's tone.

Inputs:  a voice recording (wav or anything librosa reads), mono or stereo; or --readings with --voice-dir (default
         <work>/voice/parts, the studio's cut lines).
Outputs: one row per syllable on stdout; --out JSON (one syllable: an object; --readings: a list) with span, span_from
         (at | split), the segments of the split, ref_hz, the numbers of step 4, contour (time, semitones every 10 ms),
         guess, certainty, why, and with a reading its expected tone and agrees (true, false, or null for no guess);
         --plot PNG (one syllable) or --plot-dir (readings: <line>_<index>.png): the line's pitch in semitones, the
         split, the syllable shaded.

Run:     PYTHONPATH=. python -m eval_utils.tone_pitch work/<slug>/voice/parts/4b.wav --at 1.62 1.95 --expect sheng1
         PYTHONPATH=. python -m eval_utils.tone_pitch work/<slug>/voice/parts/4b.wav --text 浑欲不胜簪。 --index 3 --expect shēng
         PYTHONPATH=. python -m eval_utils.tone_pitch work/<slug>/voice/parts/4b.wav --film films/<slug> --line 4b --index 3 --plot 4b_3.png
         PYTHONPATH=. python -m eval_utils.tone_pitch --readings work/<slug>/notes/readings.json --film films/<slug> \
             --voice-dir work/<slug>/voice/parts --out work/<slug>/checks/tones.json --plot-dir work/<slug>/checks/tones

Status: new (round 12), written after Tianmu; Tianmu measured 台 by hand with pyin. The rules are rough citation-tone
shapes. Synthetic tones (tests/test_eval_tone_pitch.py) come out right. On one real recitation line, Tianmu's 4a
(天台四万八千丈, a Qwen take from the voice comparison, tones 1 1 4 4 1 1 4) the split matched the voiced syllables;
the guesses were 1, none, 1 (wrong, weak), 4 (weak), 1, none, none: no confident wrong guess, and three left to the ear.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md, "Recitation"): the contour fits the tone,
confirmed by ear; Tianmu's number is in the case file, .claude/skills/film-studio/case/10-voice-music-sound.md.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np

from eval_utils._common import default_work

SR, HOP, FRAME = 16000, 160, 1024        # 10 ms hop, 64 ms frames
FMIN, FMAX = 60.0, 500.0
HAN = re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f]")
TONE_NAMES = {1: "level high", 2: "rising", 3: "dipping or low", 4: "falling", 5: "neutral"}
MARKS = {"\u0304": 1, "\u0301": 2, "\u030c": 3, "\u0300": 4}   # combining macron, acute, caron, grave


def tone_of(pinyin):
    """The tone of one syllable of pinyin: 'shēng' or 'sheng1' -> 1; no mark (or 5, 0) -> 5 (neutral)."""
    p = pinyin.strip()
    m = re.search(r"([0-5])\s*$", p)
    if m:
        return int(m.group(1)) or 5
    for ch in unicodedata.normalize("NFD", p):
        if ch in MARKS:
            return MARKS[ch]
    return 5


def numbered(pinyin):
    """'shēng' -> 'sheng1' (plain letters, for labels; ü -> v)."""
    nfd = unicodedata.normalize("NFD", pinyin.strip()).replace("u\u0308", "v").replace("U\u0308", "V")
    bare = re.sub(r"[0-5]\s*$", "", "".join(c for c in nfd if c not in MARKS)).strip()
    return f"{bare}{tone_of(pinyin)}"


def han(text):
    """The Chinese characters of a line, punctuation and spaces dropped."""
    return HAN.findall(text or "")


def analyse(path):
    """Pitch and loudness of a whole file: {y, times, f0 (Hz, nan unvoiced), voiced, db, dur}."""
    import librosa
    y, _ = librosa.load(str(path), sr=SR, mono=True)
    if not len(y):
        raise SystemExit(f"{path}: no audio")
    f0, voiced, _ = librosa.pyin(y, fmin=FMIN, fmax=FMAX, sr=SR, frame_length=FRAME, hop_length=HOP)
    rms = librosa.feature.rms(y=y, frame_length=400, hop_length=HOP)[0]
    n = min(len(f0), len(rms))
    return {"y": y, "times": np.arange(n) * HOP / SR, "f0": f0[:n], "voiced": voiced[:n] & np.isfinite(f0[:n]),
            "db": 20 * np.log10(rms[:n] + 1e-10), "dur": len(y) / SR}


def split(a, n):
    """[(start, end)] seconds of n syllables: the speech is cut at the n - 1 deepest dips of the nucleus curve
    (loudness where voiced, the floor where not), at least 0.3 x the mean syllable apart; missing cuts halve the
    longest segment."""
    from scipy.signal import find_peaks
    db, voiced, times = a["db"], a["voiced"], a["times"]
    sm = np.convolve(np.pad(db, 2, mode="edge"), np.ones(5) / 5, mode="valid")   # 50 ms, edges not pulled to 0 dB
    speech = np.where(sm > sm.max() - 35)[0]
    if not len(speech) or n < 1:
        raise SystemExit("no speech found to split")
    lo, hi = int(speech[0]), int(speech[-1])
    floor = float(sm[lo:hi + 1].min()) - 6
    nucleus = np.where(voiced, sm, floor)[lo:hi + 1]
    min_gap = max(6, int(0.3 * (hi - lo + 1) / n))
    peaks, props = find_peaks(-nucleus, prominence=3)
    cuts = []
    for k in np.argsort(-props["prominences"]):
        p = int(peaks[k])
        if len(cuts) == n - 1:
            break
        if p >= min_gap and (hi - lo) - p >= min_gap and all(abs(p - c) >= min_gap for c in cuts):
            cuts.append(p)
    edges = sorted([0, hi - lo + 1] + cuts)
    while len(edges) < n + 1:   # too few dips: halve the longest segment
        k = int(np.argmax(np.diff(edges)))
        edges.insert(k + 1, (edges[k] + edges[k + 1]) // 2)
    return [(round(float(times[lo] + e0 * HOP / SR), 3), round(float(times[lo] + e1 * HOP / SR), 3))
            for e0, e1 in zip(edges, edges[1:])]


def contour(a, span, ref_hz):
    """[(time, semitones)] of the voiced frames in span, after a 5-frame median."""
    from scipy.signal import medfilt
    t0, t1 = span
    idx = np.where((a["times"] >= t0) & (a["times"] < t1) & a["voiced"])[0]
    if len(idx) < 5:
        return []
    st = 12 * np.log2(a["f0"][idx] / ref_hz)
    st = medfilt(st, 5) if len(st) >= 5 else st
    return [(round(float(a["times"][i]), 3), round(float(s), 2)) for i, s in zip(idx, st)]


def guess(c):
    """The numbers of a contour [(t, st)] and the tone they look like: (numbers, guess or None, certainty, why)."""
    if len(c) < 5:
        return {"voiced_frames": len(c)}, None, None, "too little voice to measure (under 50 ms)"
    st = np.array([s for _, s in c])
    k = max(2, int(round(0.3 * len(st))))
    start, end, level = float(np.median(st[:k])), float(np.median(st[-k:])), float(np.median(st))
    i = int(np.argmin(st))
    low, low_pos = float(st[i]), i / (len(st) - 1)
    change = end - start
    half = st[:max(2, (len(st) + 1) // 2)]
    peak, trough = float(half.max()), float(half.min())
    fall, rise = peak - end, end - trough
    times = np.array([t for t, _ in c])
    pieces = 1 + int((np.diff(times) > 0.035).sum())   # voice breaks of 30 ms or more inside the span
    nums = {"voiced_frames": len(c), "seconds_voiced": round(c[-1][0] - c[0][0] + HOP / SR, 3), "pieces": pieces,
            "start": round(start, 2), "end": round(end, 2), "low": round(low, 2), "low_pos": round(low_pos, 2),
            "level": round(level, 2), "change": round(change, 2), "fall": round(fall, 2), "rise": round(rise, 2)}

    def sure(margin):
        # a voice that breaks into pieces is a creaky 3rd tone or a span that holds part of the next syllable
        return "clear" if margin >= 1.5 and pieces == 1 else "weak"
    dip = min(start - low, end - low)
    if 0.2 <= low_pos <= 0.8 and dip >= 1.5:
        return nums, 3, sure(dip - 1.5), f"dips {start - low:.1f} st then rises {end - low:.1f} st (low at {low_pos:.0%})"
    if fall >= 3 and fall >= rise:
        if peak >= -2:
            return nums, 4, sure(fall - 3), f"falls {fall:.1f} st from {peak:+.1f} st"
        return nums, 4, "weak", f"falls {fall:.1f} st but from low ({peak:+.1f} st): a half-third (3) is possible"
    if rise >= 2.5:
        return nums, 2, sure(rise - 2.5), f"rises {rise:.1f} st"
    if level >= 1:
        return nums, 1, sure(level - 1), f"nearly level (change {change:+.1f} st) and high ({level:+.1f} st)"
    if level <= -2:
        return nums, 3, sure(-2 - level), f"nearly level (change {change:+.1f} st) and low ({level:+.1f} st): a half-third"
    return nums, None, "weak", f"nearly level (change {change:+.1f} st) in the middle ({level:+.1f} st): 1 or 3, decide by ear"


def ref_of(a, ref_hz=None):
    if ref_hz:
        return float(ref_hz)
    v = a["f0"][a["voiced"]]
    if not len(v):
        raise SystemExit("no voiced frames in the file: is it speech?")
    return float(np.median(v))


def measure(a, span, ref_hz, expect=None):
    """One syllable: its contour, numbers and guess, against an expected tone when given."""
    c = contour(a, span, ref_hz)
    nums, g, certainty, why = guess(c)
    row = {"span": [round(span[0], 3), round(span[1], 3)], "ref_hz": round(ref_hz, 1), **nums,
           "guess": g, "guess_name": TONE_NAMES.get(g), "certainty": certainty, "why": why, "contour": c}
    if expect is not None:
        row["expected"] = expect
        row["agrees"] = None if (g is None or expect == 5) else (g == expect)
    return row


def plot(a, row, path, title=""):
    """A small picture: the file's pitch (semitones, dots), the split (grey lines), the syllable (shaded)."""
    from PIL import Image, ImageDraw
    w, h, m = 900, 300, 40
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    dur = max(a["dur"], 1e-3)
    X = lambda t: m + (w - 2 * m) * t / dur
    Y = lambda s: h / 2 - s * (h - 2 * m) / 30          # +-15 semitones
    d.rectangle([X(row["span"][0]), m, X(row["span"][1]), h - m], fill=(255, 240, 180))
    for s in range(-12, 13, 6):
        d.line([m, Y(s), w - m, Y(s)], fill=(225, 225, 225))
        d.text((4, Y(s) - 6), f"{s:+d}", fill="grey")
    for k in range(int(dur / 0.5) + 1):
        d.line([X(k * 0.5), h - m, X(k * 0.5), h - m + 4], fill="grey")
        d.text((X(k * 0.5) - 8, h - m + 6), f"{k * 0.5:g}", fill="grey")
    for e0, _ in row.get("segments", [])[1:]:
        d.line([X(e0), m, X(e0), h - m], fill=(150, 150, 150))
    ref = row["ref_hz"]
    for t, f, v in zip(a["times"], a["f0"], a["voiced"]):
        if v:
            s = 12 * np.log2(f / ref)
            d.ellipse([X(t) - 1.5, Y(s) - 1.5, X(t) + 1.5, Y(s) + 1.5], fill=(60, 60, 200))
    for t, s in row["contour"]:
        d.ellipse([X(t) - 2.5, Y(s) - 2.5, X(t) + 2.5, Y(s) + 2.5], fill=(200, 40, 40))
    d.text((m, 8), title, fill="black")
    d.text((m, h - 14), f"seconds; semitones against {ref:.0f} Hz; guess {row['guess']} ({row['why']})",
           fill="black")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def one(path, at=None, text=None, index=None, expect=None, ref_hz=None, a=None):
    """Measure one syllable of a file: by --at span, or by splitting the line's characters."""
    a = a or analyse(path)
    ref = ref_of(a, ref_hz)
    segments = None
    if at:
        span, src = (float(at[0]), float(at[1])), "at"
    else:
        chars = han(text)
        if not chars or index is None:
            raise SystemExit("give --at START END, or the line's characters (--text or --film) and --index")
        if not 0 <= index < len(chars):
            raise SystemExit(f"--index {index} is outside the line's {len(chars)} characters")
        segments = split(a, len(chars))
        span, src = segments[index], "split"
    row = measure(a, span, ref, expect)
    row["span_from"] = src
    if segments:
        row["segments"] = segments
    return row, a


def line_texts(film_dir):
    """{line id: text} from a film's POEM parts and DIALOGUE."""
    if not film_dir:
        return {}
    import studio
    film = studio.load_film(film_dir)
    texts = {pid: text for _, parts in getattr(film, "POEM", []) for pid, text, *_ in parts}
    texts.update({k: v.get("text", "") for k, v in (getattr(film, "DIALOGUE", {}) or {}).items()})
    return texts


def load_readings(path):
    data = json.loads(Path(path).read_text())
    rows = data.get("readings", []) if isinstance(data, dict) else data
    for k, r in enumerate(rows):
        missing = [f for f in ("line", "char", "pinyin") if f not in r]
        if missing or ("index" not in r and "at" not in r):
            raise SystemExit(f"{path}: reading {k} lacks {missing or ['index or at']}: {r}")
    return rows


def check_readings(readings, voice_dir, texts, ref_hz=None, plot_dir=None):
    """Every reading in the list, one row each; files are measured once."""
    cache, out = {}, []
    for r in readings:
        f = Path(voice_dir) / f"{r['line']}.wav"
        row = {"line": r["line"], "char": r["char"], "index": r.get("index"), "pinyin": r["pinyin"], "file": str(f)}
        if r.get("note"):
            row["note"] = r["note"]
        if not f.exists():
            out.append({**row, "error": "no such file"})
            continue
        text = r.get("text") or texts.get(r["line"])
        if text and r.get("index") is not None:
            chars = han(text)
            if not 0 <= r["index"] < len(chars) or chars[r["index"]] != r["char"]:
                got = chars[r["index"]] if 0 <= r["index"] < len(chars) else "nothing"
                out.append({**row, "error": f"character {r['index']} of {text} is {got}, not {r['char']} (0 = first)"})
                continue
        if "at" not in r and not text:
            out.append({**row, "error": "no span: give \"at\", or the line's text (\"text\" or --film)"})
            continue
        if str(f) not in cache:
            cache[str(f)] = analyse(f)
        m, a = one(f, r.get("at"), text, r.get("index"), tone_of(r["pinyin"]), ref_hz, cache[str(f)])
        row.update(m)
        if plot_dir:
            p = Path(plot_dir) / f"{r['line']}_{r.get('index', 'at')}.png"
            plot(a, m, p, f"{r['line']} #{r.get('index')} {numbered(r['pinyin'])}: expected tone {tone_of(r['pinyin'])}")
            row["plot"] = str(p)
        out.append(row)
    return out


def show(row):
    if row.get("error"):
        return f"{row.get('line', ''):10s} {row.get('char', '')} {row.get('pinyin', ''):8s} ERROR {row['error']}"
    exp = row.get("expected")
    verdict = {True: "agrees", False: "DIFFERS: listen", None: "no guess: listen"}[row.get("agrees")] if exp else ""
    if exp == 5:
        verdict = "neutral: not checked"
    head = f"{row.get('line', ''):10s} {row.get('char', '')} {row.get('pinyin', ''):8s}" if "line" in row else ""
    nums = (f"start {row['start']:+.1f} end {row['end']:+.1f} low {row['low']:+.1f}@{row['low_pos']:.0%} "
            f"level {row['level']:+.1f} fall {row['fall']:.1f} rise {row['rise']:.1f}" + (f" pieces {row['pieces']}" if row['pieces'] > 1 else "")
            ) if "start" in row else f"{row['voiced_frames']} voiced frames"
    return (f"{head} span {row['span'][0]:.2f}-{row['span'][1]:.2f}s ({row['span_from']}) ref {row['ref_hz']:.0f} Hz | "
            f"{nums} | guess {row['guess']} {row['guess_name'] or ''} ({row['certainty'] or '-'}: {row['why']})"
            + (f" | expect {exp}: {verdict}" if exp else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog="A hint to confirm by ear. Readings file: see the header of eval_utils/tone_pitch.py.")
    ap.add_argument("file", nargs="?", help="a voice recording (one line)")
    ap.add_argument("--at", nargs=2, type=float, metavar=("START", "END"), help="the syllable's span in the file, seconds")
    ap.add_argument("--text", help="the line's characters (punctuation is skipped), to split the file by syllable")
    ap.add_argument("--line", help="the line's id in --film (its text is used to split)")
    ap.add_argument("--index", type=int, help="the character's place in the line, 0 = the first")
    ap.add_argument("--expect", help="the reading as it should be heard, with its tone (shēng or sheng1)")
    ap.add_argument("--readings", type=Path, help="a readings file (JSON list; see the header): check every reading")
    ap.add_argument("--voice-dir", type=Path, help="with --readings: where <line>.wav are (default <work>/voice/parts)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for --voice-dir)")
    ap.add_argument("--film", type=Path, help="the film folder: the lines' text (POEM parts and DIALOGUE)")
    ap.add_argument("--ref-hz", type=float, help="the speaker's middle pitch (default: the file's median F0)")
    ap.add_argument("--out", type=Path, help="write the rows as JSON")
    ap.add_argument("--plot", type=Path, help="one syllable: save a small PNG of the pitch")
    ap.add_argument("--plot-dir", type=Path, help="with --readings: save <line>_<index>.png for each reading")
    a = ap.parse_args(argv)
    if a.readings:
        rows = check_readings(load_readings(a.readings), a.voice_dir or a.work / "voice" / "parts",
                              line_texts(a.film), a.ref_hz, a.plot_dir)
        for r in rows:
            print(show(r))
        result = rows
    else:
        if not a.file:
            ap.error("give a voice file, or --readings")
        if a.line and not a.film:
            ap.error("--line needs --film (or give the characters with --text)")
        text = a.text or (line_texts(a.film).get(a.line) if a.line else None)
        if a.line and not text:
            raise SystemExit(f"no line {a.line} in {a.film} (POEM parts and DIALOGUE)")
        row, an = one(a.file, a.at, text, a.index, tone_of(a.expect) if a.expect else None, a.ref_hz)
        if a.expect:
            row["pinyin"] = a.expect
        print(show(row))
        if row.get("segments"):
            chars = han(text)
            print("split:", "  ".join(f"{c} {s:.2f}-{e:.2f}" for c, (s, e) in zip(chars, row["segments"])),
                  file=sys.stderr)
        if a.plot:
            plot(an, row, a.plot, f"{Path(a.file).name} {'#' + str(a.index) if a.index is not None else ''} "
                                  f"{numbered(a.expect) if a.expect else ''}")
        result = row
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
