"""Neutral instrument listening of each chosen score cue, twice, with no instrument named in the question.

Catches (as hints): a chosen cue with an instrument the film forbids. The same question as take_ears.py, on the cues
the film uses (score/<cue>.wav) rather than the takes; this one prints the answers and leaves the judging to you.

How: Gemini (ears.ask) is asked twice per cue for every instrument it hears, how it sounds and when. Paid: Gemini
tokens (cents a cue). Answers already on disk are reused.

Inputs:  the chosen cues: files given, else <work>/<glob> (default score/M*.wav, Tianmu's cue names M1-M11).
Outputs: <out-dir>/cue_<id>_<k>.json, k = 1, 2 (default <work>/checks/audio/); one line per answer on stdout.

Run:     PYTHONPATH=. python -m eval_utils.cue_ears --work work/tianmu

Status on Tianmu: used during the film (the cue checks). Hint only.
Pass bar: none (Gemini listening has no bar); the instrument bar is AST's, in the playbook's checks.md
(.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Gemini listening".
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
from pathlib import Path

from eval_utils._common import checks_dir, default_work
from eval_utils.ears import ask
from eval_utils.take_ears import Q

TIANMU_CUE_GLOB = "score/M*.wav"   # Tianmu's setting: its cues are named M1 ... M11


def one(D, path, k):
    cid = os.path.basename(path)[:-4]
    out = f"{D}/cue_{cid}_{k}.json"
    if not os.path.exists(out):
        text, _ = ask(path, Q)
        a = json.loads(text); a = a[0] if isinstance(a, list) else a
        json.dump(a, open(out, "w"), ensure_ascii=False, indent=1)
    a = json.load(open(out))
    return cid, k, a


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cues", nargs="*", help="cue files (default: <work>/<glob>)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--glob", default=TIANMU_CUE_GLOB, help="the cues inside the work folder (default score/M*.wav)")
    ap.add_argument("--out-dir", help="output folder (default <work>/checks/audio)")
    a = ap.parse_args(argv)
    D = a.out_dir or str(checks_dir(a.work) / "audio"); os.makedirs(D, exist_ok=True)
    files = a.cues or sorted(glob.glob(str(a.work / a.glob)))
    jobs = [(p, k) for p in files for k in (1, 2)]
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda j: one(D, *j), jobs))
    for cid, k, ans in sorted(res, key=lambda r: (r[0], r[1])):
        print(cid, k, "; ".join(f"{i.get('name')} [{i.get('how')}] {i.get('from')}-{i.get('to')} {i.get('confidence')}" for i in ans.get("instruments", [])))


if __name__ == "__main__":
    main()
