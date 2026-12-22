"""Write a stereo print master and four post-fader stems that sum exactly.

All inputs are full-length 48 kHz floating-point pairs. The same gain
envelope applies to both channels of every stem. Independent sample peaks
also constrain the gain so phase cancellation cannot hide a clipped stem.
A four-times oversampled envelope estimates intersample peaks. Always
measure lossy derivatives separately after encoding.
"""
from __future__ import annotations

from contextlib import ExitStack
import math
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import resample_poly

RATE = 48000
STEMS = ("vo", "music", "amb", "sfx")
BLOCK = RATE * 5


def _validate(tracks):
    if set(tracks) != set(STEMS):
        raise ValueError("expected four named stereo stems")
    if any(not isinstance(x, np.ndarray) or x.ndim != 2 for x in tracks.values()):
        raise ValueError("expected two-dimensional arrays")
    n = len(tracks[STEMS[0]])
    for name in STEMS:
        x = tracks[name]
        if x.shape != (n, 2) or x.dtype.kind != "f" or not np.isfinite(x).all() or n < RATE:
            raise ValueError(f"invalid or misaligned stem {name}")
    return n


def _peaks(x):
    """One maximum per source sample. Include sinc filter support at block edges."""
    out = np.empty(len(x), dtype=np.float32)
    for start in range(0, len(x), BLOCK):
        end = min(len(x), start + BLOCK)
        a = max(0, start - 32)
        y = resample_poly(x[a:end + 32], 4, 1, axis=0)
        y = y[(start - a) * 4:(end - a) * 4]
        out[start:end] = np.abs(y).reshape(-1, 8).max(axis=1)
    return out


def _gain(peaks, boost, ceiling):
    """6 ms attack, 65 ms release. Smooth only over samples protected by the held peak."""
    if not (math.isfinite(boost) and -90 <= boost <= 60 and -30 <= ceiling <= -0.1):
        raise ValueError("unreasonable master gain or ceiling")
    attack, release = round(RATE * .006), round(RATE * .065)
    size = 1 + attack + release
    limit = 10 ** (ceiling / 20)
    window = maximum_filter1d(peaks, size, origin=(release - attack) // 2, mode="nearest")
    np.maximum(window, 1e-15, out=window)
    g = np.minimum(10 ** (boost / 20), limit / window)
    # Average the held gain across the reverse window. All values contributing to
    # g[i] then include peak i, including at a block or program boundary.
    for _ in range(2):
        g = uniform_filter1d(g, size // 2 + 1, origin=(attack - release) // 4, mode="nearest")
    return g


def measure(path):
    """Integrated LUFS, loudness range and true peak from the first audio stream."""
    run = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(path),
                          "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True, check=True)
    tail = run.stderr.rsplit("Summary:", 1)[-1]

    def value(label, units):
        m = re.search(rf"\b{label}:\s+(-?\d+(?:\.\d+)?|-inf) {units}\b", tail)
        if not m:
            raise ValueError(f"missing {label} measurement")
        return float(m.group(1))

    return {"lufs": value("I", "LUFS"), "lra": value("LRA", "LU"), "dbtp": value("Peak", "dBFS")}


def _write(tracks, gain, out, seed):
    rng = np.random.default_rng(seed)
    scale = 1 << 23
    with ExitStack() as st:
        writers = {k: st.enter_context(sf.SoundFile(out / f"{k}.wav", "x", RATE, 2, "PCM_24"))
                   for k in (*STEMS, "mix")}
        for i in range(0, len(gain), BLOCK):
            ix = slice(i, i + BLOCK)
            total = np.zeros((len(gain[ix]), 2), dtype=np.int32)
            for k in STEMS:
                x = tracks[k][ix].astype(np.float64) * gain[ix, None]
                # TPDF on active samples. Maintain exact silence on empty tracks and handles.
                d = rng.random(x.shape) - rng.random(x.shape)
                pcm = np.rint(x * scale + np.where(x == 0, 0, d)).astype(np.int32)
                if pcm.min() < -scale or pcm.max() >= scale:
                    raise ValueError(f"stem overload in {k}")
                total += pcm
                writers[k].write(pcm << 8)
            if total.min() < -scale or total.max() >= scale:
                raise ValueError("mix overload")
            writers["mix"].write(total << 8)


def verify(out):
    """Re-read the PCM and reject any length difference, clipping or nonzero null residual."""
    out = Path(out)
    with ExitStack() as st:
        readers = {k: st.enter_context(sf.SoundFile(out / f"{k}.wav")) for k in (*STEMS, "mix")}
        n = len(readers["mix"])
        if n == 0 or any((len(f), f.channels, f.samplerate, f.subtype) != (n, 2, RATE, "PCM_24")
                         for f in readers.values()):
            raise ValueError("invalid stem print format or duration")
        for start in range(0, n, BLOCK):
            size = min(n - start, BLOCK)
            y = {k: f.read(size, dtype="int32").astype(np.int64) for k, f in readers.items()}
            if any(len(v) != size or v.min() <= -2147483648 or v.max() >= 2147483392 for v in y.values()):
                raise ValueError("clipped or short PCM")
            if not np.array_equal(sum(y[k] for k in STEMS), y["mix"]):
                raise ValueError(f"nonzero stem residual in block at {start}")
        return n


def print_master(tracks, out, *, target=-16.0, ceiling=-2.0, seed=0):
    """Print to an unused folder. Returns the measurements for the files actually written."""
    n = _validate(tracks)
    if not math.isfinite(target) or not -48 <= target <= -8:
        raise ValueError("invalid loudness target")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    mix = sum(tracks[k] for k in STEMS)
    peaks = _peaks(mix)
    if not np.isfinite(peaks).all() or peaks.max() < 1e-6:
        raise ValueError("invalid or silent mix")
    for k in STEMS:
        peaks = np.maximum(peaks, _peaks(tracks[k]))
    # Float intermediates contain no dither and stay out of the delivery.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        probe = Path(tmp) / "reference.wav"
        sf.write(probe, mix, RATE, subtype="FLOAT")
        before = measure(probe)
        boost = target - before["lufs"]
        for _ in range(6):
            g = _gain(peaks, boost, ceiling)
            sf.write(probe, mix * g[:, None], RATE, subtype="FLOAT")
            measured = measure(probe)
            error = target - measured["lufs"]
            if abs(error) <= .11:
                break
            boost += error
        else:
            raise ValueError("cannot reach the target cleanly with these peak constraints")
    _write(tracks, g, out, seed)
    samples = verify(out)
    after = measure(out / "mix.wav")
    if samples != n or after["dbtp"] > ceiling + .25 or abs(after["lufs"] - target) > .25:
        raise ValueError(f"master failed validation {after}")
    return {"samples": n, "rate": RATE, "channels": 2, "bits": 24, "null_lsb": 0,
            "before": before, "after": after, "gain_db": round(boost, 3),
            "max_reduction_db": round(boost - 20 * math.log10(float(g.min())), 3),
            "limited_percent": round(float(np.mean(g < 10 ** ((boost - .01) / 20))) * 100, 3)}
