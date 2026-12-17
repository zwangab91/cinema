"""The whole-cut audit's machine flags, from frames.py's per-frame measures: hidden cuts, motion spikes, freezes,
flicker, an opening that repeats the shot before, and the lead's face drifting.

Catches (as hints for the reviewers): a cut or jump inside a shot; a warp, smear or jump (flow far above the shot's
own); a frozen picture (1.5 s or more without change); a flicker (brightness jumps and comes back within 3 frames); a
shot whose opening repeats pictures of the shot before (beyond its dissolve); a face that changes inside a shot; the
lead's face unlike his face in the other shots.

How (numbers as Tianmu ran them):
  cut or jump     hd > 0.30 or mad > 22, not within 3 frames of a shot boundary
  motion spike    flow > shot median + 12 x shot MAD + 0.6
  frozen          mad < 0.12 and flow < 0.03 for 36 frames or more
  flicker         |lum[i] - lum[i-1]| > 5 and |lum[i+2] - lum[i-1]| < 2
  repeats         in the shot's first 96 frames, more than 12 frames within 5 hash bits of a frame of the shot before
  face drift      the largest face (score > 0.85, >= 50 px) per frame; 12+ frames under 0.25 cosine to the shot's mean
  lead drift      lead shots (a pattern on the shot's briefs; Tianmu's below): median cosine of the shot's mean face to
                  the other lead shots' under 0.30
The hash missed the D09 -> E01 replay (studio.qc's replay rule caught it later).

Inputs:  frames.npz and faces.json (frames.py), shots.json (shots.py); all three default to <work>/checks/audit/.
Outputs: <out> (default beside the inputs, flags.json): {flags, poet_identity, poet_shots, faces_per_shot, similarity};
         counts and every flag on stdout. ("poet" is Tianmu's word for the lead.)

Run:     PYTHONPATH=. python -m eval_utils.flags --dir work/tianmu/checks/audit

Status on Tianmu: used during the film by all three audits (audit 1: hidden cuts B06, C01, F01, C08 (lightning), E02,
F07; motion B02, E06; repeat E07 = E06). This is audit 3's version, from the bucket's review record
(experiments/tianmu_retake_review, rounds_5_7/audit3/).
Pass bar: none of its own (hints); see the playbook's checks.md (.claude/skills/film-studio/checks.md) and the case
file, .claude/skills/film-studio/case/13-automated-eval.md, "Whole-film flags for the audit".
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from eval_utils._common import checks_dir, default_work

# Tianmu's setting: a shot is one of the lead's if its still or motion brief matches this.
TIANMU_LEAD_PATTERN = r"Li Bai|poet|scholar in|him\b|his\b"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dir", type=Path, help="folder with frames.npz, faces.json, shots.json (default <work>/checks/audit)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default folder)")
    ap.add_argument("--frames", type=Path, help="frames.npz (default <dir>/frames.npz)")
    ap.add_argument("--faces", type=Path, help="faces.json (default <dir>/faces.json)")
    ap.add_argument("--shots", type=Path, help="shots.json (default <dir>/shots.json)")
    ap.add_argument("--out", type=Path, help="flags.json (default <dir>/flags.json)")
    ap.add_argument("--lead-pattern", default=TIANMU_LEAD_PATTERN, help="regex on a shot's briefs that marks the lead's shots")
    a = ap.parse_args(argv)
    D = a.dir or checks_dir(a.work) / "audit"
    d = np.load(a.frames or D / "frames.npz"); faces = json.load(open(a.faces or D / "faces.json"))
    shots = json.load(open(a.shots or D / "shots.json"))
    mad, hd, flow, lum = d["mad"], d["hd"], d["flow"], d["lum"]; H = d["hash"]
    N = len(mad)
    starts = {s["frames"][0]: s["id"] for s in shots}

    def shot_at(i):
        best = None
        for s in shots:
            if s["frames"][0] <= i <= s["frames"][1]:
                best = s["id"]
        return best
    bounds = sorted(starts)
    near_bound = lambda i, w=3: any(abs(i - b) <= w for b in bounds)
    flags = []
    # 1 hidden cuts and jumps inside a shot
    for i in range(1, N):
        if (hd[i] > 0.30 or mad[i] > 22) and not near_bound(i):
            flags.append(dict(kind="cut or jump inside a shot", shot=shot_at(i), frame=i, hist=round(float(hd[i]), 2), mad=round(float(mad[i]), 1)))
    # 2 motion spikes (warps, smears) inside shots: flow far above the shot's own level
    for s in shots:
        a_, b = s["frames"]; f = flow[a_:b + 1]
        if len(f) < 10: continue
        med, mad_ = np.median(f), np.median(np.abs(f - np.median(f))) + 1e-3
        for k in np.where(f > med + 12 * mad_ + 0.6)[0]:
            i = a_ + int(k)
            if not near_bound(i) and not any(x.get("frame") == i for x in flags):
                flags.append(dict(kind="motion spike (warp, smear or jump)", shot=s["id"], frame=i, flow=round(float(f[k]), 2), shot_median=round(float(med), 2)))
    # 3 freezes: 1.5 s or more without change
    run = 0
    for i in range(1, N + 1):
        still = i < N and mad[i] < 0.12 and flow[i] < 0.03
        if still: run += 1
        else:
            if run >= 36:
                flags.append(dict(kind="frozen picture", shot=shot_at(i - run), frames=[i - run, i - 1], seconds=round(run / 24, 1)))
            run = 0
    # 4 flicker: brightness jumps that come back within 3 frames
    for i in range(2, N - 3):
        if abs(lum[i] - lum[i - 1]) > 5 and abs(lum[i + 2] - lum[i - 1]) < 2 and not near_bound(i):
            flags.append(dict(kind="flicker", shot=shot_at(i), frame=i, jump=round(float(lum[i] - lum[i - 1]), 1)))
    # 5 repeats: the opening of a shot shows pictures from the shot before (beyond its dissolve)
    bits = np.unpackbits(H, axis=1)
    for p, s in zip(shots, shots[1:]):
        a_, b = s["frames"][0], min(s["frames"][0] + 96, s["frames"][1])
        pa, pb = p["frames"][0], p["frames"][1] - 12
        if pb <= pa: continue
        Dm = (bits[a_:b, None, :] != bits[None, pa:pb, :]).sum(2)
        hits = np.where(Dm.min(1) <= 5)[0]
        if len(hits) > 12:
            flags.append(dict(kind="opening repeats the shot before", shot=s["id"], frames=[a_ + int(hits[0]), a_ + int(hits[-1])], matches_shot=p["id"], n_frames=int(len(hits))))
    # 6 identity: the largest face in each frame; per shot a mean feature; within-shot drift; across poet shots
    def unit(v): v = np.asarray(v, np.float32); return v / (np.linalg.norm(v) + 1e-9)
    per_shot = {}
    for s in shots:
        a_, b = s["frames"]; feats = []
        for i in range(a_, b + 1):
            fs = [x for x in faces[i] if x["s"] > 0.85 and x["b"][2] >= 50] if i < len(faces) else []
            if fs:
                big = max(fs, key=lambda x: x["b"][2] * x["b"][3]); feats.append((i, unit(big["f"]), big["b"][2]))
        per_shot[s["id"]] = feats
        if len(feats) >= 24:
            F = np.stack([f for _, f, _ in feats]); m = unit(F.mean(0)); sims = F @ m
            low = [feats[k][0] for k in np.where(sims < 0.25)[0]]
            if len(low) >= 12:
                flags.append(dict(kind="face changes within the shot (largest face unlike its own average)", shot=s["id"], frames=[low[0], low[-1]], n_frames=len(low), median_sim=round(float(np.median(sims)), 2)))
    poet = [s["id"] for s in shots if re.search(a.lead_pattern, (s["still_brief"] or "") + " " + (s["motion_brief"] or ""), re.I)]
    means = {k: unit(np.stack([f for _, f, _ in v]).mean(0)) for k, v in per_shot.items() if len(v) >= 12}
    ids = [k for k in poet if k in means]
    M = np.array([[float(means[x] @ means[y]) for y in ids] for x in ids]) if ids else np.zeros((0, 0))
    ident = {}
    for k, x in enumerate(ids):
        others = [M[k, j] for j in range(len(ids)) if j != k]
        ident[x] = dict(median_sim_to_other_poet_shots=round(float(np.median(others)), 2) if others else None, face_frames=len(per_shot[x]))
    for x, v in ident.items():
        if v["median_sim_to_other_poet_shots"] is not None and v["median_sim_to_other_poet_shots"] < 0.30:
            flags.append(dict(kind="poet's face unlike his face in the other shots", shot=x, median_sim=v["median_sim_to_other_poet_shots"]))
    out = a.out or D / "flags.json"
    json.dump(dict(flags=flags, poet_identity=ident, poet_shots=poet, faces_per_shot={k: len(v) for k, v in per_shot.items()},
                   similarity=dict(ids=ids, matrix=np.round(M, 2).tolist())), open(out, "w"), indent=1)
    print(Counter(x["kind"] for x in flags)); print("poet shots with faces:", ids)
    for x in flags: print(x)


if __name__ == "__main__":
    main()
