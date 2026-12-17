"""Round 7, the owner on the new E01 frame: "Why are you modifying the 仙境 scene? Existing one is very good."
E01 keeps the fairyland exactly as it is: it starts on the last frame of D09's own clip where the cut leaves it
(clips/D09.mp4, frame 143 of 240 at 24 fps, 6.0 s), imported for image:E01, and carries on from there with a plain cut,
so the toast is not played twice (the owner's "开头又播放了D09的一小段片段") and the look is D09's. The new E01 frame made
earlier this round is dropped (kept in stills/old and the journal). Old copy: /dev/shm/rt/fs/fixes.round7_notes_e01pre.json"""
import json
from pathlib import Path
FIX = Path(__file__).with_name("fixes.json")
f = json.loads(FIX.read_text(encoding="utf-8"))
e = f["E01"]
e.pop("replace")                               # the still is now the imported frame: no wording to replace
e["video_replace"] = e["video_replace"][:-2]     # the clip asks again for what it asked before, continuing D09
e["still"] = ("The last frame of D09's clip where the cut leaves it (clips/D09.mp4, frame 143 at 24 fps): Li Bai among "
              "the immortals in the fairyland, laughing, his pale green jade cup raised, in the look of D09.")
e["trans"] = "cut"
e["video_replace"] += [["The camera moves in toward his startled face.",
                        "The camera moves in toward his startled face. Through the whole take his face keeps exactly the "
                        "first frame's full, rounded shape, his long drooping moustache and his thin goatee."]]
FIX.write_text(json.dumps(f, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("E01: from D09's last frame")
