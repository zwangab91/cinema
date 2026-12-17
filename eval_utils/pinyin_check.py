"""Recitation with tones: what Whisper heard against the script, by pinyin WITH tones.

Catches: a wrong syllable or a wrong tone in a recited line (homophones are fine). Tianmu's suspects included 6b
剡 shàn -> shān, 13a 缺 quē -> qū, 17a 鸾 luán -> lún, 18a 魄 pò -> pū; 天姥 heard as 天母 and 著 as zhuó were false
alarms (correct readings). Whisper's own text decides the tones here, so a tone it "hears" may be its guess: confirm
by listening, or with tone_check.py.

How: both texts as pypinyin TONE3 syllables (Han characters only, neutral tone as 5); a difflib alignment; a line
whose every difference keeps the syllable and changes only the tone is TONE, else SYLLABLE. Captions from audio.py
that start more than 0.3 s late, end more than 0.2 s early or do not match are printed too.

Inputs:  audio.json (audio.py; default <work>/checks/audit/audio.json). Needs pypinyin.
Outputs: one line per line that differs ("<id> <shot> <script> heard <heard> -> TONE|SYLLABLE [diffs]"), the line
         count, and the caption problems, on stdout.

Run:     PYTHONPATH=. python -m eval_utils.pinyin_check work/tianmu/checks/audit/audio.json

Status on Tianmu: used during the film (audit 1). This is audit 1's version (the only one), from the bucket's review
record (experiments/tianmu_retake_review@1, audit/).
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md, "Recitation"); Tianmu's numbers are in the
case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Recitation") and "Recitation".
"""
import argparse
import difflib
import json
import re
from pathlib import Path

from eval_utils._common import checks_dir, default_work

han = lambda s: re.sub(r"[^一-鿿]", "", s)


def py(s):
    from pypinyin import Style, lazy_pinyin
    return lazy_pinyin(han(s), style=Style.TONE3, neutral_tone_with_five=True)


def diff(a, b):
    sm = difflib.SequenceMatcher(a=a, b=b)
    return [(op, a[i1:i2], b[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("audio_json", nargs="?", type=Path, help="audio.py's output (default <work>/checks/audit/audio.json)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default input)")
    a = ap.parse_args(argv)
    d = json.load(open(a.audio_json or checks_dir(a.work) / "audit" / "audio.json"))
    for r in d["transcripts"]:
        ref, hyp = py(r["script"]), py(r["heard"])
        dd = diff(ref, hyp)
        tone_only = all(op == "replace" and len(x) == len(y) and all(p[:-1] == q[:-1] for p, q in zip(x, y)) for op, x, y in dd)
        if dd:
            print(f"{r['id']:>12} {r['shot']:>4} {r['script']}  heard {r['heard']}  ->", "TONE" if tone_only else "SYLLABLE", dd)
    print("lines:", len(d["transcripts"]))
    for c in d.get("captions", []):
        if c["starts_late"] > 0.3 or c["ends_early"] > 0.2 or not c["text_matches"]:
            print("caption", c)


if __name__ == "__main__":
    main()
