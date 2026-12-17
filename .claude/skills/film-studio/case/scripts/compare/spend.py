"""Actual spend of the comparison: every journal's spend.json under compare/, counted once per attempt."""
import json, sys
from pathlib import Path
C = Path("/tmp/claude-0/s/793216429093/scratchpad/compare")
seen = {}
for p in sorted(C.glob("**/journal/spend.json")):
    for r in json.loads(p.read_text()):
        if r.get("state") in ("accepted", "spent", "charged", "succeeded") or r.get("amount"):
            seen.setdefault(r["attempt_id"], (p.parts[-4] if p.parts[-4] != "compare" else "audio", r))
by = {}
for aid, (where, r) in seen.items():
    key = (r["route"], r["request_id"].split(":")[0])
    by.setdefault(r["route"], 0.0); by[r["route"]] += r["amount"]
states = sorted({r["state"] for _, r in seen.values()})
tot = sum(by.values())
for k, v in sorted(by.items()): print(f"  {k:34s} ${v:7.3f}")
print(f"  {'TOTAL':34s} ${tot:7.3f}   (states seen: {states})")
