"""Scratch work folders for the model comparison (shots D02-D07). Copies only; the film's own work folder is read."""
import json, shutil, sys
from pathlib import Path

S = Path("/tmp/claude-0/s/793216429093/scratchpad")
REAL = S / "work" / "tianmu"
COMPARE = S / "compare"
SHOTS = ["D02", "D03", "D04", "D05", "D06", "D07"]
FRAMES = ["D02", "D03", "D03b", "D04", "D05", "D06", "D06b", "D07"]
IMAGE = {"klein": None, "nb3": "gemini:gemini-nano-banana-3", "gpt26": "fal:gpt-image-2.6", "flux31": "fal:flux-3.1"}
BUDGETS = {"klein": {"gemini_usd": 4.75, "fal_usd": 31.23}, "nb3": {"gemini_usd": 5.15, "fal_usd": 31.23},
           "gpt26": {"gemini_usd": 4.75, "fal_usd": 31.73}, "flux31": {"gemini_usd": 4.75, "fal_usd": 31.47}}


def copy(src: Path, dst: Path):
    if not src.exists():
        print("  missing in the film's folder:", src.relative_to(REAL)); return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)


def production(name, video=None, approved=False):
    over = {f"image:{f}": IMAGE[name] for f in FRAMES} if IMAGE[name] else {}
    if video:
        over.update({f"video:{s}": video for s in SHOTS})
    b = BUDGETS[name]
    return {"production_approved": approved, "overrides": over, "budgets": b,
            "budget_usd": round(b["gemini_usd"] + b["fal_usd"], 2)}


def main():
    for name in IMAGE:
        w = COMPARE / "sets" / name / "tianmu"
        for rel in ("timeline.json", "voice/voice.json", "stills/REF_libai.png", "stills/accepted.json",
                    "journal/accepted.json"):
            copy(REAL / rel, w / rel)
        for d in ("clips", "depth", "face", "out"):
            (w / d).mkdir(parents=True, exist_ok=True)
        if name == "klein":
            for f in FRAMES:
                copy(REAL / "stills" / f"{f}.png", w / "stills" / f"{f}.png")
            for s in SHOTS:
                copy(REAL / "clips" / f"{s}.mp4", w / "clips" / f"{s}.mp4")
            for f in FRAMES:
                copy(REAL / "depth" / f"{f}.npz", w / "depth" / f"{f}.npz")
            for ext in ("npy", "json"):
                copy(REAL / "face" / f"D03.{ext}", w / "face" / f"D03.{ext}")
        p = w / "production.json"
        if not p.exists():
            p.write_text(json.dumps(production(name), indent=1) + "\n")
        print(name, "->", w)


VIDEO = {"local": None, "omni": "gemini:gemini-omni-1.2-flash", "seedance": "fal:seedance-2.5"}


def set_pass(name, which, approved):
    """Write a set's production.json for one animation pass."""
    p = COMPARE / "sets" / name / "tianmu" / "production.json"
    p.write_text(json.dumps(production(name, VIDEO[which], approved), indent=1) + "\n")
    print(name, which, "approved" if approved else "not approved")


def fork(name, which, approved):
    """A folder of its own for one paid animation pass, so it never touches the set's other clips:
    sets/<name>_<which>/tianmu with the set's key frames, journal, timeline and voice."""
    src = COMPARE / "sets" / name / "tianmu"
    dst = COMPARE / "sets" / f"{name}_{which}" / "tianmu"
    for d in ("stills", "journal", "voice"):
        if not (dst / d).exists():
            shutil.copytree(src / d, dst / d, ignore=shutil.ignore_patterns("old"))
    copy(src / "timeline.json", dst / "timeline.json") if False else shutil.copy2(src / "timeline.json", dst / "timeline.json")
    for d in ("clips", "depth", "face", "out"):
        (dst / d).mkdir(parents=True, exist_ok=True)
    (dst / "production.json").write_text(json.dumps(production(name, VIDEO[which], approved), indent=1) + "\n")
    print(name, which, "->", dst, "approved" if approved else "not approved")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fork":
        fork(sys.argv[2], sys.argv[3], "--approve" in sys.argv)
    elif len(sys.argv) > 1 and sys.argv[1] == "pass":
        set_pass(sys.argv[2], sys.argv[3], "--approve" in sys.argv)
    else:
        main()
