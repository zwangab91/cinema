"""Fit our recorded line to a clip whose mouth already speaks it (round 7 lip sync).

Gemini Omni makes the most natural mouths (lipcmp.py), but it speaks the line in its own voice. Its words are ours
(checked by transcription), so instead of redrawing the mouth, our recording's timing is moved onto Omni's:

1. Both voices are cut into phrases at their pauses (a gap of 0.25 s or more); the two must have as many phrases (or
   give the clip's phrases with --phrases). Each of our phrases is laid where Omni's starts, so a pause is a pause in
   both, whatever its length.
2. Inside a phrase the two voices are aligned by dynamic time warping on their MFCCs, read at each syllable onset of
   our recording; the phrase is played back at a tempo that changes at those onsets (ffmpeg's rubberband filter,
   pitch and formants kept), so each syllable starts where Omni's does. The last syllable keeps the phrase's mean
   tempo, so its natural tail is not squeezed into Omni's.

The voice itself is not changed; between the phrases the refitted line is silent.

    python3 lipfit.py <clip.mp4 with its own speech> <our line.wav> <out.wav> [--from S --to S]
                      [--phrases 3.04-3.47,5.41-6.65] [--report out.json]

Writes the refitted line, starting at its first phrase, and prints where in the clip to lay it (lay_at), each
phrase's tempos, and the syllable onsets before and after.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, sosfiltfilt

SR = 16000
HOP = 160          # 10 ms
OUT_SR = 48000


def load(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def band(y):
    return sosfiltfilt(butter(4, [120, 4000], btype="band", fs=SR, output="sos"), y)


def envelope(y):
    e = librosa.feature.rms(y=band(y), frame_length=400, hop_length=HOP)[0]
    return e / (e.max() + 1e-9)


def phrases(y, thr=0.06, gap=0.25, shortest=0.08):
    e = envelope(y) > thr
    runs, i = [], 0
    while i < len(e):
        if e[i]:
            j = i
            while j < len(e) and e[j]:
                j += 1
            runs.append([i * HOP / SR, j * HOP / SR])
            i = j
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] < gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [(a, b) for a, b in merged if b - a >= shortest]


def features(y):
    m = librosa.feature.mfcc(y=band(y), sr=SR, n_mfcc=20, hop_length=HOP, n_fft=512)[1:]
    m = (m - m.mean(1, keepdims=True)) / (m.std(1, keepdims=True) + 1e-9)
    d = librosa.feature.delta(m)
    e = np.log(librosa.feature.rms(y=band(y), frame_length=512, hop_length=HOP) + 1e-4)
    e = (e - e.mean()) / (e.std() + 1e-9)
    return np.vstack([m, 0.5 * d, 2.0 * e])


def path_of(ours, theirs):
    _, wp = librosa.sequence.dtw(X=features(ours), Y=features(theirs), metric="euclidean")
    return wp[::-1]


def mapped(path, t):
    f = min(int(round(t * SR / HOP)), path[-1, 0])
    return float(np.median(path[path[:, 0] == f, 1])) * HOP / SR


def onsets(y):
    o = librosa.onset.onset_detect(y=band(y), sr=SR, hop_length=HOP, units="time", backtrack=True,
                                   pre_max=3, post_max=3, delta=0.08, wait=8)
    return [float(t) for t in o]


def stretch(src_wav, start, end, anchors, tempos, tmp, name):
    """Our audio from start to end (s), played at tempos[i] from anchors[i] (s, from start)."""
    cmd = Path(tmp) / f"{name}.cmd"
    cmd.write_text("".join(f"{s:.4f} rubberband tempo {r:.4f};\n" for s, r in zip(anchors[1:], tempos[1:])) or "0 rubberband tempo 1;\n")
    out = Path(tmp) / f"{name}.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_wav), "-af",
                    f"atrim={start:.4f}:{end:.4f},asetpts=PTS-STARTPTS,aresample={OUT_SR},"
                    f"asendcmd=f={cmd},rubberband=tempo={tempos[0]:.4f}:transients=smooth:detector=soft:"
                    "phase=independent:pitchq=quality:formant=preserved:channels=together",
                    "-ac", "1", "-ar", str(OUT_SR), str(out)], check=True)
    return load(out, OUT_SR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("line")
    ap.add_argument("out")
    ap.add_argument("--from", dest="lo", type=float, default=0.0)
    ap.add_argument("--to", dest="hi", type=float, default=None)
    ap.add_argument("--phrases", help="the clip's phrases, s-s,s-s (clip time), when the pauses do not find them")
    ap.add_argument("--report")
    ap.add_argument("--lead", type=float, default=0.05, help="start each phrase this much before the clip's sound: the mouth opens first")
    ap.add_argument("--smooth", type=float, default=0.12, help="how far a syllable's tempo may stray from its phrase's mean")
    a = ap.parse_args()

    ours = load(a.line)
    clip = load(a.clip)
    hi = a.hi or len(clip) / SR
    ours_ph = phrases(ours)
    if a.phrases:
        theirs_ph = [tuple(float(x) for x in p.split("-")) for p in a.phrases.split(",")]
    else:
        theirs_ph = [(a.lo + s, a.lo + e) for s, e in phrases(clip[int(a.lo * SR):int(hi * SR)])]
    theirs_ph = [(s - a.lead, e) for s, e in theirs_ph]
    if len(ours_ph) != len(theirs_ph):
        raise SystemExit(f"phrases differ: ours {ours_ph}, the clip's {theirs_ph}; give the clip's with --phrases")

    lay_at = max(theirs_ph[0][0] - 0.04, 0)   # the file starts with its first segment, 40 ms before the first phrase
    total = theirs_ph[-1][1] - lay_at + 1.5
    out = np.zeros(int(total * OUT_SR) + OUT_SR, np.float32)
    report = {"clip": a.clip, "line": a.line, "lay_at": round(lay_at, 3), "phrases": []}
    with tempfile.TemporaryDirectory() as tmp:
        for k, ((o0, o1), (t0, t1)) in enumerate(zip(ours_ph, theirs_ph)):
            o0p, o1p = max(o0 - 0.04, 0), min(o1 + 0.04, len(ours) / SR)
            seg_ours = ours[int(o0p * SR):int(o1p * SR)]
            seg_theirs = clip[int(max(t0 - 0.04, 0) * SR):int((t1 + 0.04) * SR)]
            path = path_of(seg_ours, seg_theirs)
            syl = [t for t in onsets(seg_ours) if 0.06 < t < len(seg_ours) / SR - 0.1]
            # anchors: the phrase start, each syllable onset; the targets from the path, kept in order
            anchors, targets = [0.0], [0.0]
            for s in syl:
                t = mapped(path, s)
                if t > targets[-1] + 0.05 and s > anchors[-1] + 0.05:
                    anchors.append(s)
                    targets.append(t)
            src_len = len(seg_ours) / SR
            raw = [(s1 - s0) / (d1 - d0) for s0, s1, d0, d1 in zip(anchors, anchors[1:], targets, targets[1:])]
            mean = (anchors[-1] / targets[-1]) if len(anchors) > 1 else src_len / (len(seg_theirs) / SR)
            # an even pace: each syllable within SMOOTH of the phrase's mean tempo (the alignment is noisy at the
            # scale of one syllable, and a jumpy tempo sounds rushed); the last syllable keeps its own length, as
            # its tail (often a nasal or a fading vowel) needs no open mouth
            tempos = [min(max(r, mean * (1 - a.smooth)), mean * (1 + a.smooth)) for r in raw] + [1.0]
            tempos = [min(max(r, 0.6), 1.7) for r in tempos]
            targets = [0.0]
            for s0, s1, r in zip(anchors, anchors[1:], tempos):
                targets.append(targets[-1] + (s1 - s0) / r)
            y = stretch(a.line, o0p, o1p, anchors, tempos, tmp, f"p{k}")
            fade = int(0.015 * OUT_SR)
            y[:fade] *= np.linspace(0, 1, fade)
            y[-fade:] *= np.linspace(1, 0, fade)
            at = max(int(round((t0 - 0.04 - lay_at) * OUT_SR)), 0)   # both segments start 40 ms before their phrase
            out[at:at + len(y)] += y
            report["phrases"].append({
                "ours": [round(o0, 3), round(o1, 3)], "clip": [round(t0, 3), round(t1, 3)],
                "syllables_ours": [round(o0p + s, 3) for s in anchors],
                "syllables_clip": [round(t0 - 0.04 + t, 3) for t in targets],
                "tempos": [round(r, 3) for r in tempos], "raw_tempos": [round(r, 3) for r in raw],
                "fitted_length": round(len(y) / OUT_SR, 3), "clip_length": round(t1 - t0 + 0.08, 3)})
    end = np.max(np.nonzero(np.abs(out) > 1e-5)[0]) + int(0.05 * OUT_SR)
    out = out[:end]
    import wave
    with wave.open(a.out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(OUT_SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype("<i2").tobytes())
    report["out"] = a.out
    report["out_length"] = round(len(out) / OUT_SR, 3)
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
