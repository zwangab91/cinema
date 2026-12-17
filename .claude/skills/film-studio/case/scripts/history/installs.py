"""Every frame file a full-film work folder has held (stills/ and stills/old/), in install order, each matched to
the journal attempt that made it. usage: installs.py <model> -> writes installs_<model>.json"""
import hashlib, json, os, re, sys
from PIL import Image
import numpy as np
S = "/tmp/claude-0/s/793216429093/scratchpad/compare/full"
m = sys.argv[1]
W = f"{S}/{m}/tianmu"
att = json.load(open(f"{W}/journal/attempts.json"))
acc = json.load(open(f"{W}/journal/accepted.json"))

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def thumb(p):
    im = Image.open(p).convert("RGB")
    w, h = im.size
    # the installed frame is the provider's picture cropped to 16:9 around its centre
    th = round(w * 9 / 16)
    if h > th:
        top = (h - th) // 2
        im = im.crop((0, top, w, top + th))
    return np.asarray(im.resize((96, 54), Image.BILINEAR), dtype=np.float32)

files = []
for d in ("stills", "stills/old"):
    for name in sorted(os.listdir(f"{W}/{d}")):
        if not name.endswith(".png"):
            continue
        mm = re.match(r"^(.+?)(?:\.(\d+)|_(\d+))?\.png$", name)
        slot = mm.group(1)
        p = f"{W}/{d}/{name}"
        files.append(dict(slot=slot, rel=f"{d}/{name}", mtime=os.stat(p).st_mtime, sha256=sha(p),
                          retouch_replaced=bool(mm.group(3))))
cache = {}
for f in files:
    cands = [a for a in att.values() if a["request"]["id"] in (f"image:{f['slot']}", f"image:{f['slot']}_fix")
             and a.get("asset", {}).get("path")]
    best = None
    t = thumb(f"{W}/{f['rel']}")
    for a in cands:
        ap = f"{W}/{a['asset']['path']}"
        if ap not in cache:
            cache[ap] = thumb(ap)
        d = float(np.abs(cache[ap] - t).mean())
        if best is None or d < best[0]:
            best = (d, a["id"])
    f["attempt"] = best[1] if best else None
    f["match_diff"] = round(best[0], 2) if best else None
files.sort(key=lambda f: (f["slot"], f["mtime"]))
json.dump(files, open(f"/tmp/claude-0/s/793216429093/scratchpad/own/history/installs_{m}.json", "w"), indent=1)
bad = [f for f in files if f["match_diff"] is None or f["match_diff"] > 1.5]
print(m, len(files), "files;", len({f["slot"] for f in files}), "slots; unmatched or loose:",
      [(f["rel"], f["match_diff"]) for f in bad])
# the current file of each slot must be the journal's accepted one
cur = {f["slot"]: f for f in files if f["rel"].startswith("stills/") and not f["rel"].startswith("stills/old/")}
mis = [s for s, f in cur.items() if acc.get(f"image:{s}", {}).get("sha256") not in (None, f["sha256"])]
print("current files that differ from the journal:", mis)
