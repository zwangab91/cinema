"""notes/ROUNDS.md: the clip and sound rounds after version 15 -- the narrative (rounds_head.md) and, generated from the
reviewer's verdict files, every clip verdict per shot and round.   python3 round_log.py"""
import json, re
from pathlib import Path
EYE = Path("/dev/shm/rt/review/eye")
W = Path("/dev/shm/rt/work/tianmu")
HEAD = Path(__file__).with_name("rounds_head.md")

def short(p):
    t = re.sub(r"\s+", " ", (p.get("what") or "")).strip()
    s = re.split(r"(?<=[.;])\s", t)[0]
    return (s[:150] + "…") if len(s) > 150 else s

def load(f):
    try:
        return json.loads(f.read_text())
    except Exception:
        return None

rows = {}
for d in ("round1", "round2", "round3", "round4"):
    for f in sorted((EYE / d).glob("*.json")):
        v = load(f)
        if not v:
            continue
        sid = f.stem.split("_")[0]
        tag = d + ("" if "_" not in f.stem else " " + f.stem.split("_", 1)[1])
        rows.setdefault(sid, []).append((tag, v))
for f in sorted(EYE.glob("*.json")):
    v = load(f)
    if v and "verdict" in v:
        rows.setdefault(f.stem, []).append(("current", v))

spend = json.loads((W / "journal/spend.json").read_text())
by = {}
for s in spend:
    r = by.setdefault(s["route"], [0, 0.0]); r[0] += 1; r[1] += float(s.get("amount") or 0)

out = [HEAD.read_text().rstrip(), "", "## Spend recorded in the journal (estimates; providers' bills not confirmed)", "",
       "| Route | Requests | USD |", "|---|---|---|"]
out += [f"| `{k}` | {n} | {a:.2f} |" for k, (n, a) in sorted(by.items())]
out += [f"| total | {sum(n for n, _ in by.values())} | {sum(a for _, a in by.values()):.2f} |", "",
        "## Every clip verdict, shot by shot", "",
        "The reviewer's verdict files are in the companion experiment (`clip_round/eye/`), with the frames and "
        "measurements each verdict cites. `round1` is the first Omni take of every shot that was flagged; `current` is the take in the film.",
        "", "| Shot | Round | Verdict | Used s | clip_in | First problem |", "|---|---|---|---|---|---|"]
for sid in sorted(rows):
    for tag, v in rows[sid]:
        probs = v.get("problems") or []
        major = [p for p in probs if p.get("severity") not in ("minor", "note")] or probs
        first = short(major[0]) if major else ""
        out.append(f"| {sid} | {tag} | {v.get('verdict', '')} | {v.get('used', '')} | {v.get('clip_in', '')} | "
                   f"{first.replace('|', '/')} |")
(W / "notes/ROUNDS.md").write_text("\n".join(out) + "\n")
print("ROUNDS.md", len(out), "lines;", len(rows), "shots")
