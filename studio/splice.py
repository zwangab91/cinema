"""Build a studio picture timeline from frame-accurate source ranges.

The list order is record order. Each [first, stop) includes all dissolve
handles. A dissolve of M frames consumes the last M of the previous range
and the first M of this one. Its midpoint is the editorial cut. Only
two-layer, centred dissolves are supported. Every source must have the
timeline's dimensions and frame rate. No implicit retiming or hold frames.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
from typing import Iterable, Mapping


@dataclass(frozen=True)
class Range:
    source: str
    first: int
    stop: int
    overlap: int = 0
    key: str = ""


def _integer(n, minimum, label):
    if type(n) is not int or n < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")


def probe(path: Path, fps: int, size: tuple[int, int]) -> int:
    """Check decoded timestamps as well as frame count, including variable-rate sources."""
    _integer(fps, 1, "fps")
    meta = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,time_base:frame=best_effort_timestamp", "-of", "json", str(path)
    ]))
    if not meta.get("streams") or not meta.get("frames"):
        raise ValueError(f"{path}: no decoded video")
    stream = meta["streams"][0]
    if (stream["width"], stream["height"]) != tuple(size):
        raise ValueError(f"{path}: expected dimensions {size}")
    tick = Fraction(stream["time_base"]) * fps
    frames = meta["frames"]
    base = frames[0].get("best_effort_timestamp")
    for index, record in enumerate(frames):
        pts = record.get("best_effort_timestamp")
        if pts is None or (pts - base) * tick != index:
            raise ValueError(f"{path}: expected exact {fps} fps at frame {index}")
    return len(frames)


def assemble(ranges: Iterable[Range], lengths: Mapping[str, int], *,
             fps: int, size: tuple[int, int]) -> dict:
    """Use checked source lengths to build the picture portion of a studio timeline.

    'id' still references the original clip. Each appearance has its own 'key'.
    Both source and record out points are exclusive. 'start' and 'dur' refer
    to the span between cut points, without the head and tail handles.
    """
    _integer(fps, 1, "fps")
    width, height = size
    _integer(width, 1, "width")
    _integer(height, 1, "height")
    seq = list(ranges)
    if not seq:
        raise ValueError("Empty edit")
    seen = set()
    end = 0
    shots = []
    for i, r in enumerate(seq):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", r.source):
            raise ValueError(f"Invalid clip name {r.source!r}")
        key = r.key or r.source
        if key in seen:
            raise ValueError(f"{key}: name each use of a repeated clip")
        seen.add(key)
        if r.source not in lengths:
            raise ValueError(f"{key}: no source length")
        length = lengths[r.source]
        _integer(length, 1, key)
        _integer(r.first, 0, key)
        _integer(r.stop, r.first + 1, key)
        if r.stop > length:
            raise ValueError(f"{key}: out point {r.stop} exceeds {length} frames")
        before = r.overlap
        after = seq[i + 1].overlap if i + 1 < len(seq) else 0
        _integer(before, 0, key)
        _integer(after, 0, key)
        if (i == 0 and before) or before % 2:
            raise ValueError(f"{key}: need a preceding clip and even overlap")
        n = r.stop - r.first
        if before + after > n:
            raise ValueError(f"{key}: insufficient frames for both handles")
        start = end - before
        end = start + n
        cut = start + before // 2
        duration = end - after // 2 - cut
        shots.append(dict(id=r.source, key=key, clip_in=r.first, clip_out=r.stop,
                          record_in=start, record_out=end, cut_frame=cut,
                          start=cut / fps, dur=duration / fps, head=before / (2 * fps),
                          tail=after / (2 * fps), trans="dissolve" if before else "cut",
                          xfade=before / fps, fade=None, out_fade=None))
    return dict(fps=fps, size=[width, height], frames=end, duration=end / fps,
                shots=shots, titles=[], vo=[])
