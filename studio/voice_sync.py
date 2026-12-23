"""Measure a spoken entrance against its picture cut and caption.

Supply an independently marked reference starting on the first phoneme,
without the recording's lead-in. Measure the final decoded sound in the
same sample clock. A positive offset means a late entrance. This checks
timing only. It cannot judge pronunciation or the choice of picture.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping

import numpy as np
from scipy.signal import correlate


@dataclass(frozen=True)
class Entrance:
    cue: str
    shot: str
    frame: int
    target: int
    voice_offset: int
    caption_offset: int
    measured_offset: int
    correlation: float


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _mono(x):
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 2 and a.shape[1] in (1, 2):
        a = a.mean(axis=1)
    if a.ndim != 1 or len(a) < 2 or not np.isfinite(a).all():
        raise ValueError("need finite mono or stereo audio")
    return a


def locate(render, reference, target: int, radius: int):
    """Return (sample, normalized correlation) within +/- radius, inclusive.

    Both inputs must have the same sample rate. Only complete reference
    windows are considered. Local normalization removes gain and DC bias.
    Equal peaks within 1e-10 prefer the earliest match. Listen to any low-confidence result.
    """
    _integer(radius, "radius")
    _integer(target, "target")
    ref = _mono(reference)
    if target >= len(render):
        raise ValueError("target outside the render")
    start = max(0, target - radius)
    audio = _mono(render[start:target + radius + len(ref)])
    if len(audio) < len(ref):
        raise ValueError("no complete reference window")
    if np.ptp(ref) == 0:
        raise ValueError("silent reference")
    ref = ref - ref.mean()
    ref /= np.linalg.norm(ref)
    # Subtract DC before accumulating moments to avoid cancellation.
    audio = audio - audio.mean()
    n = len(ref)

    def rolling(values):
        prefix = np.r_[0., np.cumsum(values)]
        return prefix[n:] - prefix[:-n]

    squares = rolling(audio ** 2)
    energy = squares - rolling(audio) ** 2 / n
    valid = energy > max(0., float(squares.max()) * 1e-10)
    if not valid.any():
        raise ValueError("silent search region")
    scores = np.full(len(energy), -np.inf)
    scores[valid] = correlate(audio, ref, mode="valid")[valid] / np.sqrt(energy[valid])
    np.clip(scores, -1., 1., out=scores, where=valid)
    index = int(np.argmax(scores >= scores.max() - 1e-10))
    return start + index, float(scores[index])


def _index(rows, key):
    result = {}
    for row in rows:
        name = row[key]
        if not isinstance(name, str) or not name or name in result:
            raise ValueError(f"missing or duplicate {key}: {name!r}")
        result[name] = row
    return result


def measure(timeline, captions, anchors: Mapping[str, str], render, references,
            *, rate: int, radius: int) -> list[Entrance]:
    """Compare selected voice IDs to individual shot keys in a splice timeline.

    The caption field 'at' is a frame number. For split cues the earliest
    caption counts. Audio offsets are measured in samples, caption offsets
    in frames. Anchors and references must cover exactly the same cues.
    The caller decides which offsets and correlation scores are acceptable.
    """
    fps = _integer(timeline["fps"], "fps", 1)
    frames = _integer(timeline["frames"], "frames", 1)
    _integer(rate, "rate", 1)
    if not anchors or set(anchors) != set(references):
        raise ValueError("expected a reference for each anchor")
    if len({*anchors.values()}) != len(anchors):
        raise ValueError("expected distinct shot keys")
    shots = _index(timeline["shots"], "key")
    voices = _index(timeline["vo"], "id")
    first = {}
    for row in captions:
        cue = row["id"]
        if cue in anchors:
            at = _integer(row["at"], "caption frame")
            if at >= frames:
                raise ValueError(f"{cue}: caption outside the picture")
            first[cue] = min(first.get(cue, at), at)
    rows = []
    for cue, key in anchors.items():
        if key not in shots or cue not in voices or cue not in first:
            raise ValueError(f"{cue}: missing picture, voice or caption")
        frame = _integer(shots[key]["cut_frame"], "cut frame")
        if frame >= frames:
            raise ValueError(f"{key}: cut outside the picture")
        target = round(Fraction(frame * rate, fps))
        planned = _integer(voices[cue]["sample"], "voice sample")
        if planned >= len(render):
            raise ValueError(f"{cue}: voice outside the render")
        sample, score = locate(render, references[cue], target, radius)
        rows.append(Entrance(cue, key, frame, target, planned - target,
                             first[cue] - frame, sample - target, score))
    return rows
