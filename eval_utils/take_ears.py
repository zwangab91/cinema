"""Neutral instrument listening of score takes, twice per take, with no instrument named in the question.

Catches (as hints): a take with a bowed, keyboard, electronic or sung source (the ones a Tang-era score must not
have). A take is CLEAN only when neither listening names one. Gemini names instruments badly (it says "erhu" on plucked
music, calls a sheng "cello" or "synth"): AST (ast_tag.py) is the gate; this is a second opinion.

How: Gemini (ears.ask) is asked twice per file for every instrument it hears, with how it sounds (plucked, bowed,
blown, struck, sung, electronic); each answer is checked against the BAD pattern, except a sheng or mouth organ.
Paid: Gemini tokens (cents a take). Answers already on disk are reused.

Inputs:  wav files (score takes).
Outputs: <out-dir>/<name>_<k>.json, k = 1, 2 (default <work>/checks/audio/ears/; a file under an old/ folder is named
         old_<name>); one line per take: CLEAN or flag, each listening's instruments, the flagged ones in <...>.

Run:     PYTHONPATH=. python -m eval_utils.take_ears work/tianmu/score/takes/M4_s1.wav --work work/tianmu

Status on Tianmu: used during the film (score rounds). Hint only.
Pass bar: none (Gemini listening has no bar); the instrument bar is AST's, in the playbook's checks.md
(.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Gemini listening" and "Music instruments".
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
from pathlib import Path

from eval_utils._common import checks_dir, default_work
from eval_utils.ears import ask

Q = ("Listen to this piece of music. List every instrument you can actually hear, with time ranges in seconds and your "
     "confidence (high/medium/low). Describe how each sounds (plucked, bowed, blown, struck, sung, electronic). JSON: "
     "{\"instruments\": [{\"name\": ..., \"how\": ..., \"from\": s, \"to\": s, \"confidence\": ...}], \"summary\": ...}")
# Tianmu's setting: the sources a Tang-era score must not have (the sheng and mouth organ are allowed, below).
BAD = re.compile(r"bow|erhu|cello|violin|viola|fiddle|string section|strings|synth|electronic|piano|keyboard|choir|vocal|voice|sung|sing|organ\b|pad", re.I)
ALLOWED = re.compile(r"sheng|mouth organ", re.I)


def name(p):
    return ("old_" if "/old/" in p else "") + os.path.basename(p)[:-4]


def one(D, p, k):
    out = f"{D}/{name(p)}_{k}.json"
    if not os.path.exists(out):
        text, _ = ask(p, Q)
        a = json.loads(text); a = a[0] if isinstance(a, list) else a
        json.dump(a, open(out, "w"), ensure_ascii=False, indent=1)
    return name(p), k, json.load(open(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("wavs", nargs="+")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default output)")
    ap.add_argument("--out-dir", help="output folder (default <work>/checks/audio/ears)")
    a = ap.parse_args(argv)
    D = a.out_dir or str(checks_dir(a.work) / "audio" / "ears"); os.makedirs(D, exist_ok=True)
    paths = a.wavs
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda j: one(D, *j), [(p, k) for p in paths for k in (1, 2)]))
    by = {}
    for n, k, ans in res:
        flags = [f"{i.get('name')}[{i.get('how')}]" for i in ans.get("instruments", []) if BAD.search(f"{i.get('name')} {i.get('how')}")
                 and not ALLOWED.search(str(i.get('name')))]
        by.setdefault(n, []).append((k, flags, [i.get('name') for i in ans.get("instruments", [])]))
    for n in sorted(by):
        clean = all(not f for _, f, _ in by[n])
        print(("CLEAN " if clean else "flag  ") + n, " || ".join(f"{k}: {', '.join(names)}" + (f"  <{', '.join(f)}>" if f else "") for k, f, names in sorted(by[n])), flush=True)


if __name__ == "__main__":
    main()
