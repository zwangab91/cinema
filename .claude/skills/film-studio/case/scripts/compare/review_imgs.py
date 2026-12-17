"""Web copies of every key frame for the review page: keyreview/k/<model>_<frame>.jpg (960 px wide)."""
import json, sys
from pathlib import Path
from PIL import Image
S = Path("/tmp/claude-0/s/793216429093/scratchpad")
SRC = {"klein": S / "work" / "tianmu" / "stills", "nb3": S / "compare" / "full" / "nb3" / "tianmu" / "stills",
       "gpt26": S / "compare" / "full" / "gpt26" / "tianmu" / "stills"}
rows = json.loads((S / "compare" / "keyreview" / "frames.json").read_text())
for m in sys.argv[1:]:
    made = missing = 0
    for r in rows:
        src, dst = SRC[m] / f"{r['id']}.png", S / "compare" / "keyreview" / "k" / f"{m}_{r['id']}.jpg"
        if not src.exists():
            missing += 1; continue
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            continue
        im = Image.open(src).convert("RGB")
        im.resize((960, round(960 * im.height / im.width)), Image.LANCZOS).save(dst, quality=82, optimize=True)
        made += 1
    print(m, "made", made, "missing", missing)
