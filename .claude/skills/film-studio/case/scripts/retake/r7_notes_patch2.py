"""Round 7, after the first key frames: B05's new frame shows him from the front, eyes half closed (kept: it suits the
dream), so its clip is asked to match it. Old copy: /dev/shm/rt/fs/fixes.round7_notes_b05pre.json"""
import json
from pathlib import Path
FIX = Path(__file__).with_name("fixes.json")
f = json.loads(FIX.read_text(encoding="utf-8"))
f["B05"]["video_replace"] += [
    ["Seen from behind, Li Bai", "Facing the camera, Li Bai"],
    ["drifts up the valley above the winding stream,", "drifts slowly along the gorge toward the camera above the winding stream,"],
    ["The camera flies along behind him at exactly his speed,", "The camera drifts backward ahead of him at exactly his speed,"],
    ["His sleeves and robe hem flutter out behind him;", "His eyes stay half closed and his face serene; his sleeves and robe hem float softly around him;"]]
f["B05"]["motion_replace"] += [["He drifts on up the valley", "He drifts on along the valley toward the camera"]]
FIX.write_text(json.dumps(f, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("B05 clip text matched to its frame")
