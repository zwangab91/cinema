"""Identity of the lead in key frames: the best SFace cosine of any face in the frame against the sheets' faces.

Catches: a key frame whose lead does not look like the sheet, before money is spent on its clip.

How: each still is scaled to 1920x1080 (if it is not 1920 wide); YuNet finds every face (no size limit here), SFace
embeds it, and the best cosine of any face against any face on the sheets is printed. 0.363 is SFace's same-person
line, not a pass mark. The best face may be someone else's: a lookalike scores high here (see lookalikes.py).

Inputs:  key frames (png or jpg); the lead's sheet(s) (--sheet, repeat for each look; default <work>/stills/
         REF_libai.png, and REF_libai_dream.png when it is there; it stops when there is no lead sheet); the YuNet and
         SFace models in <CINEMA_MODELS>/opencv.
Outputs: one line per still: "<name> faces <n> best <score>"; with --out, the same as JSON {name: {faces, best}}.

Run:     PYTHONPATH=. python -m eval_utils.idstill --work work/tianmu work/tianmu/stills/D01.png work/tianmu/stills/F03.png
         PYTHONPATH=. python -m eval_utils.idstill --sheet work/<slug>/stills/REF_libai.png work/<slug>/stills/A03.png

Status on Tianmu: used in round 7 on key frames. Final frames passed by eye in the review band: D01 0.68, F03 0.64,
C01 0.55; B03 (0.34) and B05 (0.35) were kept under 0.50, by eye. Its bar was proposed after the film.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Lead identity, key frame").
"""
import argparse
import json
from pathlib import Path

import cv2

from eval_utils._common import default_work
from eval_utils.idscan import cos, faces, feat, references, sheets


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+", help="key frames")
    ap.add_argument("--sheet", action="append", help="a sheet of the lead (repeat for more; default <work>/stills/REF_libai.png, "
                                                          "and REF_libai_dream.png when it is there)")
    ap.add_argument("--work", type=Path, default=default_work(), help="where the default sheets are (stills/)")
    ap.add_argument("--out", type=Path, help="also write the scores as JSON")
    a = ap.parse_args(argv)
    refs = references(sheets(a.sheet, a.work), quiet=True)
    res = {}
    for p in a.files:
        im = cv2.imread(p); im = cv2.resize(im, (1920, 1080)) if im.shape[1] != 1920 else im
        fs = faces(im)
        best = max((max(cos(feat(im, f), r) for rs in refs.values() for r in rs) for f in fs), default=None)
        print(p.split("/")[-1], "faces", len(fs), "best", None if best is None else round(float(best), 2))
        res[p.split("/")[-1]] = {"faces": len(fs), "best": None if best is None else round(float(best), 3)}
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
