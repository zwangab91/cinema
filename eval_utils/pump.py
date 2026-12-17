"""Music pumping, holes and jumps in a mix, measured around every voice line.

Catches: pumping (the score dipping sharply just before a line and swelling back after it); holes (the whole mix
nearly silent for 1.5 s or more, not meant); jumps (the music's level changing by more than 12 dB within half a second
outside a fade). Gemini's listening (mix_check.py) reports these as claims; this measures them.

How: RMS envelopes in 50 ms blocks (dBFS) of the music stem, the mix and the voice stem. Per line (timeline.json "vo",
at t): music_before = median music level from t-2.5 to t-0.75 s, music_just_before = t-0.6 to t-0.05 s, music_under
= t+0.2 to t+1.2 s, and the same for the mix; dip_before = music_before - music_just_before (pumping);
duck = music_before - music_under. Holes: 1.5 s or more of the mix under -45 dBFS. Jumps: the music's 6-block
smoothed level changing by more than 12 dB over 10 blocks (0.5 s), both sides above -60 dBFS.

Inputs:  the work folder's timeline.json and mix/music.wav, mix/mix.wav, mix/vo.wav.
Outputs: <out> (default <work>/checks/audio/pump.json): {lines, worst_dips, holes, jumps}; a summary on stdout.

Run:     PYTHONPATH=. python -m eval_utils.pump --work work/tianmu

Status on Tianmu: used during the film (audit 2's audio pass, on the round 5 mix); the mix rides were then fixed and
measured with duck_curves.py / duck_stats.py. From the bucket's review record (experiments/tianmu_retake_review,
clip_round/audit2/audio/); not named in the case file's catalogue, added here as the measured side of "Cue joins" and
"Mix rides".
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (rows "Mix rides" and "Cue joins").
"""
import argparse
import json
from pathlib import Path

import numpy as np

from eval_utils._common import checks_dir, default_work


def env(path, blk=0.05):
    import soundfile as sf
    x, sr = sf.read(path, dtype="float32", always_2d=True); x = x.mean(1)
    n = int(sr * blk); m = len(x) // n
    return 20 * np.log10(np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1)) + 1e-6), blk


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (timeline.json, mix/)")
    ap.add_argument("--out", type=Path, help="output JSON (default <work>/checks/audio/pump.json)")
    a = ap.parse_args(argv)
    W = a.work
    tl = json.load(open(f"{W}/timeline.json"))
    mus, b = env(f"{W}/mix/music.wav"); mix, _ = env(f"{W}/mix/mix.wav"); vo, _ = env(f"{W}/mix/vo.wav")

    def lv(e, s0, s1):
        s0, s1 = max(0, int(s0 / b)), max(int(s0 / b) + 1, int(s1 / b)); return float(np.median(e[s0:s1]))
    rows = []
    for v in tl["vo"]:
        t = v["t"]
        r = dict(id=v["id"], t=round(t, 2), music_before=round(lv(mus, t - 2.5, t - 0.75), 1), music_just_before=round(lv(mus, t - 0.6, t - 0.05), 1),
                 music_under=round(lv(mus, t + 0.2, t + 1.2), 1), mix_before=round(lv(mix, t - 2.5, t - 0.75), 1), mix_under=round(lv(mix, t + 0.2, t + 1.2), 1))
        r["dip_before"] = round(r["music_before"] - r["music_just_before"], 1); r["duck"] = round(r["music_before"] - r["music_under"], 1)
        rows.append(r)
    # holes: stretches of >=1.5 s where the full mix is below -45 dBFS (not at the very start/end)
    holes = []; quiet = mix < -45; i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if (j - i) * b >= 1.5: holes.append([round(i * b, 2), round(j * b, 2)])
            i = j
        else: i += 1
    # jumps: music level change of > 12 dB within 0.5 s outside voice lines
    jumps = []
    sm = np.convolve(mus, np.ones(6) / 6, mode="same")
    for k in range(10, len(sm) - 10):
        if abs(sm[k + 10] - sm[k]) > 12 and sm[k] > -60 and sm[k + 10] > -60: jumps.append(round(k * b, 2))
    out = dict(lines=rows, worst_dips=sorted(rows, key=lambda r: -r["dip_before"])[:8], holes=holes, jumps=jumps[:40])
    out_p = a.out or checks_dir(W) / "audio" / "pump.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(out_p, "w"), indent=1)
    print("lines", len(rows), "dip_before >3 dB:", sum(r["dip_before"] > 3 for r in rows), "max dip", max(r["dip_before"] for r in rows))
    print("duck under voice (median, max):", float(np.median([r["duck"] for r in rows])), max(r["duck"] for r in rows))
    for r in out["worst_dips"][:6]: print(r)
    print("holes", holes); print("jumps", out["jumps"][:20])


if __name__ == "__main__":
    main()
