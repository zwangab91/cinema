"""One timeline that serves both voices: each subtitle stays up until 1.1 s after the longer of the two readings of its line.

    python3 both_timeline.py [--check]   -> compare/full/timeline_bothvoices.json

Reads the delivered film's timeline (work/tianmu/timeline.json, read only) and the voice parts of each voice
(compare/fullsound/tianmu/voice_qwen/parts, voice_gemini/parts), measured from the wav files themselves.
Only subtitle ends move; a subtitle never runs into the next one (it stops 0.05 s before it).
--check: compare with the file already written and print the differences, write nothing.
"""
import json
import pathlib
import sys

import os

import soundfile as sf

S = pathlib.Path("/tmp/claude-0/s/793216429093/scratchpad")
BASE = S / "work/tianmu/timeline.json"
A = S / "compare/fullsound/tianmu"
OUT = S / "compare/full/timeline_bothvoices.json"
HOLD, GAP = 1.1, 0.05
GEM = pathlib.Path(os.environ.get("GEMINI_PARTS", A / "voice_gemini/parts"))


def dur(p):
    i = sf.info(str(p))
    return i.frames / i.samplerate


tl = json.loads(BASE.read_text())
subs = [t for t in tl["titles"] if t["kind"] == "sub"]
assert len(subs) == len(tl["vo"]), (len(subs), len(tl["vo"]))
moved, capped = [], []
for k, (s, v) in enumerate(zip(subs, tl["vo"])):
    assert abs(s["t0"] - (v["t"] - 0.12)) < 0.01, (k, s["t0"], v["t"])
    name = pathlib.Path(v["file"]).name
    dq, dg = dur(A / "voice_qwen/parts" / name), dur(GEM / name)
    want = max(s["t1"], v["t"] + max(dq, dg) + HOLD)
    if k + 1 < len(subs) and want > subs[k + 1]["t0"] - GAP:
        capped.append((v["id"], round(want - (subs[k + 1]["t0"] - GAP), 2)))
        want = subs[k + 1]["t0"] - GAP
    if want != s["t1"]:
        moved.append((v["id"], round(want - s["t1"], 2)))
        s["t1"] = want

if "--check" in sys.argv:
    old = json.loads(OUT.read_text())
    os_ = [t for t in old["titles"] if t["kind"] == "sub"]
    diff = [(v["id"], round(o["t1"], 3), round(n["t1"], 3)) for v, o, n in zip(tl["vo"], os_, subs) if abs(o["t1"] - n["t1"]) > 1e-6]
    rest = {k: tl[k] == old[k] for k in tl if k != "titles"}
    others = [t for t in tl["titles"] if t["kind"] != "sub"] == [t for t in old["titles"] if t["kind"] != "sub"]
    print("differences in subtitle ends:", diff or "none")
    print("everything else the same:", all(rest.values()) and others, {k: v for k, v in rest.items() if not v})
    sys.exit(0)

tmp = OUT.with_suffix(".tmp")
tmp.write_text(json.dumps(tl, ensure_ascii=False, indent=1))
tmp.replace(OUT)
print(f"{len(moved)} subtitle ends moved later (s): {moved}")
print("held short by the next subtitle:", capped or "none")
print(OUT)
