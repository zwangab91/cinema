"""Add version 19's and review record version 4's rows to docs/STORAGE.md (after verify --download)."""
p = "/home/user/cinema/docs/STORAGE.md"
s = open(p).read()
lines = s.split("\n")
i18 = next(i for i, l in enumerate(lines) if l.startswith("| `experiments/tianmu_full_gpt-image-2.6` | 18:"))
row19 = ("| `experiments/tianmu_full_gpt-image-2.6` | 19: the round 7 cut (16 December), made from the owner's notes after the "
         "pause: lip sync for P07 and P08; Li Bai's body language in B03-B05 and B10; C03's dragon; C07-C08 realism; C09 "
         "and C10 reshot; Li Bai's face in C01, D01, E01, F01 and F03; D08's immortals; E01's continuity; the friend's face "
         "and one pavilion for P06-P08; one-tooth clogs after B08; detail restored in 13 clips; B06's drip; P02 and P04 "
         "realism; mix22 | 59 records; 1,443 files; 6 renders; 269 files (3,770 MB) uploaded, saved with "
         "`--keep-renders`: the cut `out/tianmu.mp4` (16,613 frames, 11:32.21, 896 MB, "
         "`renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.10e3df04.mp4`), the mix and its four stems. The "
         "first version with `clips/mended.json`, `clips/restored.json`, `cast/libai.png` and the handoff folders, which "
         "the store passed over before (see above). `verify --download`: clean |")
assert not any(l.startswith("| `experiments/tianmu_full_gpt-image-2.6` | 19:") for l in lines)
lines.insert(i18 + 1, row19)
i3 = next(i for i, l in enumerate(lines) if l.startswith("| `experiments/tianmu_retake_review` | 3:"))
row4 = ("| `experiments/tianmu_retake_review` | 4: version 3 plus round 7 (the owner's notes): every fix's evidence, the "
        "lip-sync work, the softness trials and the restore, the checks on the new cut, the copy of every changed file "
        "from before each change, every run log (the mixer's memory work included), the scripts, the 36 work files the "
        "store passed over before (`rounds_5_7/work_extras/`), the owner's pasted pictures (`session/owner_images/`) and "
        "the session record to this cut | companion of version 19; 8,989 files, 830 of them new (1,374 MB). "
        "`verify --download`: clean |")
assert not any(l.startswith("| `experiments/tianmu_retake_review` | 4:") for l in lines)
lines.insert(i3 + 1, row4)
open(p, "w").write("\n".join(lines))
print("rows added")
