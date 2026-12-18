"""Check the recitation takes, pick the best one and cut it into its lines.

For every TTS take: transcribe it (Whisper), compare what was heard with what
should have been said (syllable by syllable, in pinyin, so homophones count
as correct), keep the take with the fewest wrong syllables, then split the
unit at its pauses into the parts the shot list refers to ("5a", "5b" ...).

    python -m studio.voicecheck films/tianmu

Writes work/<slug>/voice/parts/<id>.wav (48 kHz) and voice/voice.json.

A take chosen by a person wins over the transcription: voice/choices.json, {"u05": "u05_tp1.wav"} (the studio site's
picks, written by python -m studio.webapp apply). The take is still transcribed and reported.
"""
import argparse
import json
import re
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from . import load_film, models_dir, work_dir

SR = 48000
HAN = re.compile(r"[一-鿿]")


# ------------------------------------------------------------ pronunciation
def readings(ch):
    """All toneless readings of a character; -in/-ing and -en/-eng count as the same
    (recognisers, like many speakers, do not tell them apart reliably)."""
    from pypinyin import Style, pinyin
    out = set()
    for r in pinyin(ch, style=Style.NORMAL, heteronym=True)[0]:
        out.add(r[:-1] if r.endswith(("ing", "eng")) else r)
    return out


def syllable_errors(expected, heard):
    """Edit distance between two Chinese strings, compared by sound."""
    a, b = HAN.findall(expected), HAN.findall(heard)
    ra, rb = [readings(c) for c in a], [readings(c) for c in b]
    n, m = len(a), len(b)
    d = np.zeros((n + 1, m + 1), np.int32)
    d[:, 0] = np.arange(n + 1)
    d[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            same = a[i - 1] == b[j - 1] or bool(ra[i - 1] & rb[j - 1])
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (0 if same else 1))
    return int(d[n, m]), n


# ------------------------------------------------------------ pauses
def envelope(x, sr, hop=0.01, win=0.03):
    w = int(sr * win)
    p = np.convolve(x.astype(np.float64) ** 2, np.ones(w) / w, mode="same")
    return 10 * np.log10(p[:: int(sr * hop)] + 1e-10)


def quiet_runs(db, hop=0.01, drop=26.0, min_len=0.08):
    thr = np.percentile(db, 92) - drop
    q = db < thr
    runs, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * hop >= min_len:
                runs.append((i * hop, j * hop))
            i = j
        else:
            i += 1
    return runs, thr


def find_cut(runs, target, total, slack=0.9):
    """Centre of the quiet run that best matches an expected boundary time."""
    best, score = None, -1e9
    for a, b in runs:
        if a < 0.15 or b > total - 0.15:
            continue  # leading / trailing silence
        c = (a + b) / 2
        if abs(c - target) > slack:
            continue
        s = (b - a) - 0.6 * abs(c - target)
        if s > score:
            best, score = (a, b), s
    return best


def speech_span(db, thr, a, b, hop=0.01):
    """First and last loud frame inside [a, b] seconds."""
    i0, i1 = int(a / hop), min(len(db), int(b / hop))
    loud = np.nonzero(db[i0:i1] > thr + 4)[0]
    if len(loud) == 0:
        return a, b
    return (i0 + loud[0]) * hop, (i0 + loud[-1] + 1) * hop


def cut(x, sr, a, b, pre=0.06, post=0.28):
    i0, i1 = max(0, int((a - pre) * sr)), min(len(x), int((b + post) * sr))
    y = x[i0:i1].copy()
    fi, fo = int(0.012 * sr), int(0.12 * sr)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    return y, a - i0 / sr


def stretch(y, sr, tempo):
    """Time-stretch (pitch kept) with ffmpeg's rubberband filter."""
    if abs(tempo - 1) < 0.01:
        return y
    p = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
         "-af", f"rubberband=tempo={tempo:.4f}:pitchq=quality", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-"],
        input=y.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def level(y, target_db=-20.0, peak_db=-2.0):
    """Normalise by the loud part of the signal, then cap the peak."""
    w = int(0.05 * SR)
    p = np.convolve(y.astype(np.float64) ** 2, np.ones(w) / w, mode="same")
    loud = 10 * np.log10(np.percentile(p, 90) + 1e-10)
    y = y * 10 ** ((target_db - loud) / 20)
    pk = np.abs(y).max()
    lim = 10 ** (peak_db / 20)
    if pk > lim:
        y = np.tanh(y / lim * 1.2) / np.tanh(1.2) * lim
    return y.astype(np.float32)


# ------------------------------------------------------------ choosing
def choices(voice_dir) -> dict:
    """{line: take file} that a person chose (voice/choices.json), or {}."""
    p = voice_dir / "choices.json"
    if not p.exists():
        return {}
    got = json.loads(p.read_text(encoding="utf-8"))
    return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(got, dict) else {}


def order(cands, chosen=None):
    """The takes best first: fewest wrong syllables, then the slower (longer) reading; a take a person chose
    (its file name) comes first whatever the transcription says."""
    out = sorted(cands, key=lambda c: (c["err"], -c["dur"]))
    if chosen:
        out.sort(key=lambda c: c["path"].name != chosen)
    return out


# ------------------------------------------------------------ main
def run(film, tempo_floor=0.86, target_rate=2.15, verbose=True):
    import torch
    from transformers import pipeline

    wd = work_dir(film.SLUG) / "voice"
    raw, parts_dir = wd / "raw", wd / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    asr = pipeline("automatic-speech-recognition", model=str(models_dir() / "whisper-turbo"), torch_dtype=torch.float32)
    chosen = choices(wd)

    def hear(x24):
        x16 = resample_poly(x24, 2, 3).astype(np.float32)
        try:
            r = asr({"array": x16, "sampling_rate": 16000}, return_timestamps="word",
                    generate_kwargs={"language": "zh", "task": "transcribe"})
            chars = []
            for c in r.get("chunks", []):
                t0, t1 = c["timestamp"]
                han = HAN.findall(c["text"])
                for k, ch in enumerate(han):
                    if t0 is None or t1 is None:
                        chars.append((ch, None, None))
                    else:
                        chars.append((ch, t0 + (t1 - t0) * k / len(han), t0 + (t1 - t0) * (k + 1) / len(han)))
            return r["text"], chars
        except Exception as e:  # timestamps unsupported -> plain transcript
            r = asr({"array": x16, "sampling_rate": 16000}, generate_kwargs={"language": "zh", "task": "transcribe"})
            return r["text"], []

    def best_take(prefix, expected):
        cands = []
        for p in sorted(raw.glob(f"{prefix}_t*.wav")):
            x, sr = sf.read(p, dtype="float32")
            if x.ndim > 1:
                x = x.mean(1)
            text, chars = hear(x)
            err, n = syllable_errors(expected, text)
            cands.append(dict(path=p, x=x, sr=sr, text=text, chars=chars, err=err, n=n, dur=len(x) / sr))
            if verbose:
                print(f"  {p.name}: {err}/{n} wrong  {len(x) / sr:.2f}s  heard: {text.strip()}", flush=True)
        if not cands:
            raise FileNotFoundError(f"no takes for {prefix}")
        cands = order(cands, chosen.get(prefix))
        return cands[0], cands

    out = dict(parts={}, lines={}, report=[])

    def keep(key):
        """A line cut from its shot's own take (studio.lipsync) stays as it was made, and so does its length."""
        from .lipsync import made_here
        kept = made_here(wd.parent, key)
        if kept:
            out["parts" if kept["entry"].get("unit") is not None else "lines"][key] = kept["entry"]
            if verbose:
                print(f"  {key}: kept as studio.lipsync made it from shot {kept['shot']}'s take", flush=True)
        return bool(kept)

    for unit, parts in film.POEM:
        say = "".join(p[3] for p in parts)
        if verbose:
            print(f"unit {unit}: {''.join(p[1] for p in parts)}", flush=True)
        c, cands = best_take(f"u{unit:02d}", say)
        x, sr = c["x"], c["sr"]
        total = len(x) / sr
        db = envelope(x, sr)
        runs, thr = quiet_runs(db)
        counts = [len(HAN.findall(p[3])) for p in parts]
        ncs = np.cumsum(counts)
        s0, s1 = speech_span(db, thr, 0, total)
        cuts = []
        for k in range(len(parts) - 1):
            target = s0 + (s1 - s0) * ncs[k] / ncs[-1]
            # refine the target with the recogniser's character times when they line up
            ch = c["chars"]
            if len(ch) == ncs[-1] and ch[ncs[k] - 1][2] is not None and ch[ncs[k]][1] is not None:
                target = (ch[ncs[k] - 1][2] + ch[ncs[k]][1]) / 2
            r = find_cut(runs, target, total)
            cuts.append((r[0] + r[1]) / 2 if r else target)
        edges = [0.0] + cuts + [total]
        rate = ncs[-1] / max(0.5, (s1 - s0) - sum(b - a for a, b in runs if s0 < a and b < s1))
        tempo = float(np.clip(target_rate / rate, tempo_floor, 1.0))
        for k, (pid, zh, en, psay) in enumerate(parts):
            a, b = speech_span(db, thr, edges[k], edges[k + 1])
            y, lead = cut(x, sr, a, b)
            pause_at = None
            inner = [m.start() for m in re.finditer("，", psay[:-1])]
            if inner:  # a comma inside the part: remember where the breath falls
                nb = len(HAN.findall(psay[: inner[0]]))
                tgt = a + (b - a) * nb / counts[k]
                r = find_cut([q for q in runs if a < q[0] and q[1] < b], tgt, total, slack=0.7)
                pause_at = ((r[0] + r[1]) / 2 if r else tgt) - a + lead
            y = resample_poly(y, 2, 1).astype(np.float32)  # 24k -> 48k
            y = level(stretch(y, SR, tempo))
            if keep(pid):
                continue
            sf.write(parts_dir / f"{pid}.wav", y, SR, subtype="PCM_24")
            out["parts"][pid] = dict(file=f"voice/parts/{pid}.wav", dur=round(len(y) / SR, 3), unit=unit,
                                     pause_at=None if pause_at is None else round(pause_at / tempo, 3))
        out["report"].append(dict(unit=unit, take=c["path"].name, wrong=c["err"], of=c["n"], heard=c["text"].strip(),
                                  rate=round(float(rate), 2), tempo=round(tempo, 3),
                                  others=[dict(take=o["path"].name, wrong=o["err"]) for o in cands[1:]],
                                  **({"chosen_by": "person"} if chosen.get(f"u{unit:02d}") == c["path"].name else {})))
    for key, d in film.DIALOGUE.items():
        if verbose:
            print(f"line {key}: {d['text']}", flush=True)
        if keep(key):
            continue
        c, cands = best_take(key, d["text"])
        x, sr = c["x"], c["sr"]
        db = envelope(x, sr)
        runs, thr = quiet_runs(db)
        a, b = speech_span(db, thr, 0, len(x) / sr)
        y, _ = cut(x, sr, a, b)
        y = level(resample_poly(y, 2, 1).astype(np.float32))
        sf.write(parts_dir / f"{key}.wav", y, SR, subtype="PCM_24")
        out["lines"][key] = dict(file=f"voice/parts/{key}.wav", dur=round(len(y) / SR, 3))
        out["report"].append(dict(line=key, take=c["path"].name, wrong=c["err"], of=c["n"], heard=c["text"].strip(),
                                  others=[dict(take=o["path"].name, wrong=o["err"]) for o in cands[1:]],
                                  **({"chosen_by": "person"} if chosen.get(key) == c["path"].name else {})))
    (wd / "voice.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    bad = [r for r in out["report"] if r["wrong"]]
    print(f"\n{len(out['parts'])} parts, {len(out['lines'])} lines; {len(bad)} with syllables the recogniser heard differently:")
    for r in bad:
        print("  ", r.get("unit", r.get("line")), f"{r['wrong']}/{r['of']}", r["heard"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args(argv)
    import torch
    torch.set_num_threads(a.threads)
    run(load_film(a.film))


if __name__ == "__main__":
    main()
