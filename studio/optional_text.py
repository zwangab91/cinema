"""Copy a fast-start MP4 with every non-forced mov_text subtitle initially off.

Some MP4 muxers enable the first subtitle even with explicit zero dispositions.
Change only the track_enabled bit in each subtitle track header. Media, edit
lists, interleaving and chapter references retain their exact byte offsets.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
from struct import unpack_from
import subprocess
import tempfile


def _boxes(data, start, stop):
    while start < stop:
        if stop - start < 8:
            raise ValueError("Truncated MP4 box")
        size, kind = unpack_from(">I4s", data, start)
        header = 8
        if size == 1:
            if stop - start < 16:
                raise ValueError("Truncated extended size")
            size = unpack_from(">Q", data, start + 8)[0]
            header = 16
        if not header <= size <= stop - start:
            raise ValueError("Invalid or unbounded MP4 box")
        yield kind, start + header, start + size
        start += size


def _offsets(movie, ids):
    """Find the low flags byte of each selected tkhd within a moov payload."""
    offsets = {}
    for kind, a, b in _boxes(movie, 0, len(movie)):
        if kind != b"trak":
            continue
        headers = [(i, j) for box, i, j in _boxes(movie, a, b) if box == b"tkhd"]
        if len(headers) != 1:
            raise ValueError("Expected one header per MP4 track")
        i, j = headers[0]
        if j - i < 4 or movie[i] not in (0, 1):
            raise ValueError("Invalid MP4 track header")
        version = movie[i]
        if j - i < (96 if version else 84):
            raise ValueError("Truncated MP4 track header")
        track = unpack_from(">I", movie, i + (20 if version else 12))[0]
        if track in offsets or track == 0:
            raise ValueError("Invalid or duplicate MP4 track ID")
        offsets[track] = i + 3
    if not ids or not ids <= offsets.keys():
        raise ValueError("Missing MP4 subtitle track")
    return {k: offsets[k] for k in sorted(ids)}


def _copy(src, dst, ids):
    for _ in range(32):
        header = src.read(8)
        if len(header) != 8:
            break
        size, kind = unpack_from(">I4s", header)
        if not 8 <= size <= 64 * 1024**2 or kind == b"mdat":
            break
        body = bytearray(src.read(size - 8))
        if len(body) != size - 8:
            raise ValueError("Truncated top-level MP4 box")
        dst.write(header)
        if kind == b"moov":
            for i in _offsets(body, ids).values():
                body[i] &= 0xfe
            dst.write(body)
            shutil.copyfileobj(src, dst, 1024**2)
            return
        dst.write(body)
    raise ValueError("Expected a fast-start MP4 with a bounded moov before media")


def _probe(path):
    info = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-show_entries", "stream=index,id,codec_type,codec_name,nb_frames,duration:"
        "stream_tags=language,handler_name:stream_disposition", "-of", "json", str(path),
    ])
    return json.loads(info)["streams"]


def optional_copy(source, output):
    """Create a new file and verify all stream metadata before publishing it."""
    source = Path(source).resolve(strict=True)
    output = Path(output).absolute()
    if not source.is_file():
        raise ValueError("Expected a local MP4 file")
    if os.path.lexists(output):
        raise FileExistsError(output)
    expected = _probe(source)
    ids = set()
    for row in expected:
        if row["codec_type"] != "subtitle" or row["codec_name"] != "mov_text":
            continue
        flags = row["disposition"]
        if flags["forced"]:
            continue
        ids.add(int(row["id"], 0))
        flags["default"] = 0
    if not ids:
        raise ValueError("No optional mov_text subtitles")
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        candidate = Path(work) / "copy.mp4"
        with source.open("rb") as src, candidate.open("xb") as dst:
            _copy(src, dst, ids)
        if source.stat().st_size != candidate.stat().st_size or _probe(candidate) != expected:
            raise ValueError("Stream metadata changed or subtitle defaults did not clear")
        os.link(candidate, output)
    return sorted(ids)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print("Optional subtitle track IDs", optional_copy(args.source, args.output))
