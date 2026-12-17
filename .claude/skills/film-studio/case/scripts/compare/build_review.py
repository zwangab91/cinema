"""Write keyreview/index.html from the template, the frame list and the pictures that exist."""
import json
from pathlib import Path
S = Path("/tmp/claude-0/s/793216429093/scratchpad")
K = S / "compare" / "keyreview"
rows = json.loads((K / "frames.json").read_text())
have = {m: sorted(p.stem.split("_", 1)[1] for p in (K / "k").glob(f"{m}_*.jpg")) for m in ("klein", "nb3", "gpt26")}
was = {m: sorted(p.stem.split("_", 1)[1] for p in (K / "k" / "was").glob(f"{m}_*.jpg")) for m in ("klein", "nb3", "gpt26")}
data = json.dumps({"frames": rows, "have": have, "was": was}, ensure_ascii=False).replace("</", "<\\/")
t = (S / "own" / "compare" / "review_template.html").read_text().replace("__DATA__", data)
(K / "index.html").write_text(t)
print({m: len(v) for m, v in have.items()}, {m: len(v) for m, v in was.items()})
