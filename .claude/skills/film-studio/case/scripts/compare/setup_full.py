"""Whole-film key frames from the new image models, in folders of their own: compare/full/<model>/tianmu.
Starts from the comparison set (its 8 test frames are kept), never touches the film's own folder."""
import json, shutil, sys
from pathlib import Path

S = Path("/tmp/claude-0/s/793216429093/scratchpad")
C = S / "compare"
ROUTE = {"nb3": "gemini:gemini-nano-banana-3", "gpt26": "fal:gpt-image-2.6"}
BUDGET = {"nb3": {"gemini_usd": 4.2, "fal_usd": 0.0}, "gpt26": {"gemini_usd": 0.0, "fal_usd": 6.2}}


def frames():
    """Every key frame of the film but the reference portrait and the current model's touch-up edits."""
    plan = json.loads((C / "_plan_klein_seedance.json").read_text())
    return [i["id"] for i in plan["items"] if i["id"].startswith("image:") and i["id"] != "image:REF_libai"
            and not i["id"].endswith("_fix")]


def setup(name, approved=False):
    src, dst = C / "sets" / name / "tianmu", C / "full" / name / "tianmu"
    for d in ("stills", "journal", "voice"):
        if not (dst / d).exists():
            shutil.copytree(src / d, dst / d, ignore=shutil.ignore_patterns("old"))
    shutil.copy2(src / "timeline.json", dst / "timeline.json")
    b = BUDGET[name]
    prod = {"production_approved": approved, "overrides": {f: ROUTE[name] for f in frames()}, "budgets": b,
            "budget_usd": round(b["gemini_usd"] + b["fal_usd"], 2)}
    (dst / "production.json").write_text(json.dumps(prod, indent=1) + "\n")
    print(name, "->", dst, len(prod["overrides"]), "frames", "approved" if approved else "not approved")


if __name__ == "__main__":
    if sys.argv[1] == "frames":
        print(" ".join(frames()))
    else:
        setup(sys.argv[1], "--approve" in sys.argv)
