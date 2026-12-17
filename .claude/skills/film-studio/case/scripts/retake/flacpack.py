"""Pack WAV files as FLAC for a while to free RAM-disk memory, and restore them byte for byte.

    python3 flacpack.py pack   <manifest.json> <wav> [<wav> ...]
    python3 flacpack.py unpack <manifest.json>

pack: for each file (names that share one file on disk are packed once and come back as shared names), keep the
bytes before and after the sample data as they are, store the samples as FLAC beside the first name (a hidden
.<name>.flacpack file, which a save skips), rebuild the file from the two and compare its SHA-256 with the
original's; only then are the original names removed. unpack: rebuild each file, check its SHA-256 against the
manifest, put it back under every name it had, and remove the FLAC.
"""
import hashlib
import json
import os
import struct
import sys

import numpy as np
import soundfile as sf


def sha(b):
    return hashlib.sha256(b).hexdigest()


def data_chunk(raw):
    """Offset and size of the WAV data chunk's payload."""
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE", "not a RIFF/WAVE file"
    i = 12
    while i + 8 <= len(raw):
        cid, size = raw[i:i + 4], struct.unpack("<I", raw[i + 4:i + 8])[0]
        if cid == b"data":
            return i + 8, size
        i += 8 + size + (size & 1)
    raise ValueError("no data chunk")


def samples_to_bytes(a, width):
    """int16 or left-justified int32 samples (frames x channels) -> little-endian PCM bytes of `width` bytes."""
    if width == 2:
        return a.astype("<i2").tobytes()
    if width == 3:
        b = (a.astype(np.int32) >> 8).astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3]
        return b.tobytes()
    raise ValueError(f"unsupported sample width {width}")


def rebuild(entry, flac_path):
    a, _ = sf.read(flac_path, dtype="int16" if entry["width"] == 2 else "int32", always_2d=True)
    head = bytes.fromhex(entry["head"])
    tail = bytes.fromhex(entry["tail"])
    return head + samples_to_bytes(a, entry["width"]) + tail


def pack(manifest, paths):
    entries = json.load(open(manifest)) if os.path.exists(manifest) else []
    groups = {}
    for p in paths:
        groups.setdefault(os.stat(p).st_ino, []).append(os.path.abspath(p))
    for names in groups.values():
        names.sort()
        raw = open(names[0], "rb").read()
        digest = sha(raw)
        info = sf.info(names[0])
        width = {"PCM_16": 2, "PCM_24": 3}.get(info.subtype)
        if width is None:
            print("skip (not 16/24-bit PCM):", names[0], info.subtype)
            continue
        off, size = data_chunk(raw)
        entry = dict(names=names, sha256=digest, bytes=len(raw), width=width, samplerate=info.samplerate,
                     channels=info.channels, head=raw[:off].hex(), tail=raw[off + size:].hex())
        a, _ = sf.read(names[0], dtype="int16" if width == 2 else "int32", always_2d=True)
        d, b = os.path.split(names[0])
        flac = os.path.join(d, f".{b}.flacpack")
        sf.write(flac, a, info.samplerate, format="FLAC", subtype="PCM_16" if width == 2 else "PCM_24")
        del a
        if sha(rebuild(entry, flac)) != digest:
            os.remove(flac)
            print("round trip differs, left as it is:", names[0])
            continue
        entry["flac"] = flac
        entry["flac_bytes"] = os.path.getsize(flac)
        entries.append(entry)
        tmp = manifest + ".tmp"
        json.dump(entries, open(tmp, "w"), indent=1)
        os.replace(tmp, manifest)
        for n in names:
            os.remove(n)
        print(f"packed {names[0]} (+{len(names) - 1} shared name): {len(raw) / 2**20:.0f} MB -> "
              f"{entry['flac_bytes'] / 2**20:.0f} MB", flush=True)


def unpack(manifest):
    entries = json.load(open(manifest))
    left = []
    for e in entries:
        if not os.path.exists(e["flac"]):
            left.append(e)
            continue
        raw = rebuild(e, e["flac"])
        if sha(raw) != e["sha256"]:
            print("DIFFERS, FLAC kept:", e["names"][0])
            left.append(e)
            continue
        first = e["names"][0]
        tmp = os.path.join(os.path.dirname(first), f".{os.path.basename(first)}.unpack.tmp")
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, first)
        for n in e["names"][1:]:
            t = os.path.join(os.path.dirname(n), f".{os.path.basename(n)}.unpack.tmp")
            os.link(first, t)
            os.replace(t, n)
        os.remove(e["flac"])
        print("restored", first, f"(+{len(e['names']) - 1} shared name), sha256 matches", flush=True)
    json.dump(left, open(manifest + ".left", "w"), indent=1)
    print(f"{len(entries) - len(left)} restored, {len(left)} left")


if __name__ == "__main__":
    if sys.argv[1] == "pack":
        pack(sys.argv[2], sys.argv[3:])
    elif sys.argv[1] == "unpack":
        unpack(sys.argv[2])
