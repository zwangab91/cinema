"""Notes for the bucket version of the retake (experiments/tianmu_full_gpt-image-2.6, the version after 14).

    python3 save_notes.py      -> /dev/shm/rt/work/tianmu/notes/  (CHANGES.md, frame_prompts.json, clip_prompts.json,
                                  the film patch and the director's decisions, contact sheets)

Text files in notes/ are kept as records of the version; pictures as files (docs/STORAGE.md).
"""
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

S = Path("/tmp/claude-0/s/793216429093/scratchpad")
W = Path("/dev/shm/rt/work/tianmu")
FILM = Path("/dev/shm/rt/film/tianmu")
V14 = S / "compare/history/full/gpt26_v14"
N = W / "notes"


def attempts_of(root):
    att = json.loads((root / "journal/attempts.json").read_text())
    acc = json.loads((root / "journal/accepted.json").read_text())
    return att, acc


def frame_prompts():
    att, acc = attempts_of(W)
    att14, acc14 = attempts_of(V14)
    out = {}
    for rid, a in sorted(acc.items()):
        if not rid.startswith("image:"):
            continue
        rec = att.get(a.get("attempt_id"), {})
        req = rec.get("request", {})
        old = att14.get((acc14.get(rid) or {}).get("attempt_id"), {}).get("request", {})
        out[rid] = {
            "prompt": req.get("prompt"),
            "references": req.get("references"),
            "settings": req.get("settings"),
            "how": ("imported (made outside the studio, see CHANGES.md)" if rec.get("execution") != "api"
                    else "made by the studio"),
            "provider_job": (rec.get("asset") or {}).get("source_job_id"),
            "file": a.get("path"),
            "sha256": a.get("sha256"),
            "v14_prompt": old.get("prompt"),
        }
    return out


def clip_prompts():
    shots = json.loads((FILM / "shots.json").read_text())["shots"]
    att, _ = attempts_of(W)
    sent = {}
    for a in att.values():
        rid = a["request"]["id"]
        if rid.startswith("video:"):
            sent[rid] = {"prompt": a["request"]["prompt"], "state": a["state"], "settings": a["request"].get("settings"),
                         "references": a["request"].get("references")}
    return {s["id"]: {"seconds": s["seconds"], "start_frame": s.get("reuses_still") or s["id"],
                      "video_prompt": s.get("video_prompt"), "sent": sent.get("video:" + s["id"])} for s in shots}


def sheet(ids, path, title_of=lambda i: i):
    tw, th, cols = 336, 189, 6
    rows = (len(ids) + cols - 1) // cols
    out = Image.new("RGB", (cols * tw, rows * (th + 22)), "white")
    d = ImageDraw.Draw(out)
    for k, i in enumerate(ids):
        p = W / "stills" / f"{i}.png"
        if not p.exists():
            continue
        x, y = (k % cols) * tw, (k // cols) * (th + 22)
        out.paste(Image.open(p).convert("RGB").resize((tw, th)), (x, y + 22))
        d.text((x + 4, y + 4), title_of(i), fill="black")
    out.save(path, quality=85)


def main():
    N.mkdir(exist_ok=True)
    (N / "frame_prompts.json").write_text(json.dumps(frame_prompts(), ensure_ascii=False, indent=1))
    (N / "clip_prompts.json").write_text(json.dumps(clip_prompts(), ensure_ascii=False, indent=1))
    film = N / "film_patch"
    film.mkdir(exist_ok=True)
    shutil.copy2(FILM / "retake.json", film / "retake.json")
    for f in sorted((S / "own/retake").glob("fixes*.json")):
        shutil.copy2(f, film / f.name)
    shutil.copy2(S / "own/retake/make_retake.py", film / "make_retake.py")
    for f in ("decisions.md", "bible.md"):
        shutil.copy2(S / "own/review_gpt" / f, N / f)
    shutil.copy2(S / "own/costume_research.md", N / "costume_research.md")
    shots = [s["id"] for s in json.loads((FILM / "shots.json").read_text())["shots"]]
    sheet([i for i in shots if (W / "stills" / f"{i}.png").exists()], N / "key_frames.jpg")
    sheet(["REF_libai", "REF_libai_dream"], N / "reference_sheets.jpg")
    print("notes:", sorted(p.name for p in N.iterdir()))


if __name__ == "__main__":
    main()
