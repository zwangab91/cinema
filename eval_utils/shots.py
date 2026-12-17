"""The whole-cut audit's shot table: one row per shot with its cut times and frames, the line on screen, and what was
asked for (the key-frame and clip prompts as sent).

Catches nothing by itself: it is the input every other audit tool reads (frames per shot), and the reviewers' table.

How: reads the film (film.py, all_shots()), the work folder's timeline.json and the journal (accepted.json,
attempts.json). Frames are [round(start * 24), round(end * 24) - 1] in the cut.

Inputs:  --film (default films/tianmu), --work (timeline.json, journal/).
Outputs: <out> (default <work>/checks/audit/shots.json): a list of {id, act, start, end, frames, transition_in, head,
         tail, on_screen_text, li_bai_speaks, voice_line, still_brief, second_pose_brief, motion_brief,
         keyframe_prompt_sent, second_keyframe_prompt_sent, clip_prompt_sent}; counts on stdout.
         (li_bai_speaks is the shot's `say` field: the name is Tianmu's.)

Run:     PYTHONPATH=. python -m eval_utils.shots --film films/tianmu --work work/tianmu

Status on Tianmu: used during the film by all three every-frame audits (this is audit 3's version, from the bucket's
review record, experiments/tianmu_retake_review, rounds_5_7/audit3/).
Pass bar: none of its own; the audit's is in the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's
numbers are in the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" ("Audit pass bars").
"""
import argparse
import json
from pathlib import Path

import studio
from eval_utils._common import REPO, checks_dir, default_work


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--film", type=Path, default=REPO / "films" / "tianmu", help="the film folder (film.py)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--out", type=Path, help="output (default <work>/checks/audit/shots.json)")
    a = ap.parse_args(argv)
    G = a.work
    f = studio.load_film(a.film)
    tl = json.load(open(f"{G}/timeline.json"))
    shots = {s["id"]: s for s in f.all_shots()}
    acc = json.load(open(f"{G}/journal/accepted.json"))
    attempts = json.load(open(f"{G}/journal/attempts.json"))
    if isinstance(attempts, dict):
        attempts = attempts.get("attempts") or list(attempts.values())
    by_id = {a_.get("attempt_id") or a_.get("id"): a_ for a_ in attempts if isinstance(a_, dict)}

    def asked(req):
        x = acc.get(req) if isinstance(acc, dict) else None
        if not x:
            return None
        aid = (x.get("attempt_id") or x.get("fingerprint")) if isinstance(x, dict) else x
        r = (by_id.get(aid) or {}).get("request") or {}
        return r.get("prompt") or r.get("text")

    out = []
    for s in tl["shots"]:
        sh = shots.get(s["id"], {})
        t0, t1 = s["start"], s["start"] + s["dur"]
        subs = [t["args"] for t in tl["titles"] if t["t0"] < t1 and t["t1"] > t0]
        out.append(dict(id=s["id"], act=s["act"], start=round(t0, 3), end=round(t1, 3), frames=[round(t0 * 24), round(t1 * 24) - 1],
                        transition_in=s["trans"], head=s.get("head"), tail=s.get("tail"),
                        on_screen_text=subs, li_bai_speaks=sh.get("say"), voice_line=sh.get("vo"),
                        still_brief=sh.get("still"), second_pose_brief=sh.get("still2"), motion_brief=sh.get("motion"),
                        keyframe_prompt_sent=asked(f"image:{s['id']}"), second_keyframe_prompt_sent=asked(f"image:{s['id']}b"), clip_prompt_sent=asked(f"video:{s['id']}") or asked(f"clip:{s['id']}")))
    out_p = a.out or checks_dir(G) / "audit" / "shots.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1)
    print(len(out), "shots;", sum(1 for o in out if o["keyframe_prompt_sent"]), "with key-frame prompts;", sum(1 for o in out if o["clip_prompt_sent"]), "with clip prompts")
    print(list(acc)[:8] if isinstance(acc, dict) else type(acc))


if __name__ == "__main__":
    main()
