"""Write the receipt for a speaking clip that was lip-synced after it was generated, then import it.

    python3 import_synced.py <shot> <attempt id> <lipsync job id> [--dry]

The chain on record: the clip fal made and the studio kept for review (journal/media/...) -> LatentSync on fal
(journal/handoffs/lipsync/<shot>_sync.mp4, 25 fps as LatentSync returns it) -> the same frames put back on the
film's 24 fps clock by timestamp (<shot>_sync24.mp4), which is the file imported. The receipt names the voice part
the mouth now follows (synced_audio_hashes), as the studio asks of every clip in which someone speaks.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

W = Path("/dev/shm/rt/work/tianmu")
# shots whose first frames were taken back from the clip fal made: LatentSync opened the mouth there, in silence
RESTORED = {"P08": "ffmpeg: frames 0-2 from the clip fal made (LatentSync opened the mouth in them, before the line), "
                   "the rest LatentSync's frames put on the 24 fps clock by timestamp (-vf fps=24)"}
RT = "/tmp/claude-0/s/793216429093/scratchpad/own/retake/rt.sh"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(shot, attempt, lipsync_job, dry=False):
    jobs = json.loads((W / "journal/attempts.json").read_text())
    jobs = jobs if isinstance(jobs, list) else jobs.get("attempts", list(jobs.values()))
    job = next(j for j in jobs if isinstance(j, dict) and j.get("id") == attempt)
    review = job["review_file"]
    parts = {k: v for k, v in job["inputs"].items() if k.startswith("part:")}
    synced = W / f"journal/handoffs/lipsync/{shot}_sync.mp4"
    final = W / f"journal/handoffs/lipsync/{shot}_sync24.mp4"
    refs = [{"path": v["path"], "sha256": v["sha256"]} for v in parts.values()]
    for r in refs:
        assert sha(W / r["path"]) == r["sha256"], f"{r['path']} changed since the clip was asked for"
    steps = [
        {"operation": "lip_sync", "tool": "own/retake/lipsync.py (LatentSync on fal, the line laid at its place in a "
         "silent track the clip's length)", "endpoint_id": "fal-ai/latentsync", "provider_job_id": lipsync_job,
         "input_path": review, "input_sha256": sha(W / review),
         "output_path": str(synced.relative_to(W)), "output_sha256": sha(synced), "references": refs},
        {"operation": "retime", "tool": "ffmpeg -vf fps=24 (LatentSync answers at 25 fps; frames kept on their "
         "timestamps, so the mouth stays on the line)", "input_path": str(synced.relative_to(W)),
         "input_sha256": sha(synced), "output_path": str(final.relative_to(W)), "output_sha256": sha(final)},
    ]
    if shot in RESTORED:
        steps[1]["tool"] = RESTORED[shot]
        steps[1]["references"] = [{"path": review, "sha256": sha(W / review)}]
    receipt = {"source_job_id": (job.get("ticket") or {}).get("id"),
               "synced_audio_hashes": {k: v["sha256"] for k, v in parts.items()}, "processing": steps}
    out = W / f"journal/handoffs/lipsync/{shot}_receipt.json"
    out.write_text(json.dumps(receipt, indent=1))
    print(json.dumps(receipt, indent=1))
    if not dry:
        subprocess.run(["bash", RT, "produce", "import", "/dev/shm/rt/film/tianmu", "--job", attempt,
                        "--file", str(final), "--receipt", str(out)], check=True)


if __name__ == "__main__":
    main(*sys.argv[1:4], dry="--dry" in sys.argv)
