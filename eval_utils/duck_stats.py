"""Statistics of the music's fader rides (from duck_curves.py): how deep, how often it lets go, how fast it moves.

Catches: pumping, as numbers: returns to full level (the ride crossing -2 dB upward), the fastest change in dB/s,
and how much of the lines are ridden under -3 dB.

How: total ride = DUCK_MUSIC x gate + the margin cut (dB), per 10 ms block; speeds from every 10th block (0.1 s).

Inputs:  the .npz duck_curves.py wrote.
Outputs: one line on stdout: median ride on lines, 5th percentile, returns, fastest dB/s, 99th percentile speed,
         share of lines ridden under -3 dB.

Run:     PYTHONPATH=. python -m eval_utils.duck_stats checks/duck.npz

Status on Tianmu: used during the film (before the fix: 45 returns, fastest 8.7 dB/s; after: 15 returns, fastest
4.7 dB/s, median ride -7.4 dB).
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Mix rides").
"""
import argparse

import numpy as np


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("npz", help="duck_curves.py's output")
    a = ap.parse_args(argv)
    d=np.load(a.npz); vb=d['vb']; gate=d['gate']; cut=d['cut']; duck=float(d['duck'])
    tot=duck*gate[:len(cut)] + 20*np.log10(cut+1e-9)
    up=np.diff((tot>-2).astype(int))
    sl=np.abs(np.diff(tot[::10]))*10
    # voice clarity: beds-to-voice margin can't be checked here; report ride on voiced blocks
    v=vb[:len(tot)].astype(bool)
    print(f"{a.npz.split('/')[-1]}: median ride on lines {np.median(tot[v]):.1f} dB, 5th pct {np.percentile(tot,5):.1f}, returns {int((up==1).sum())}, fastest {sl.max():.1f} dB/s, 99th pct speed {np.percentile(sl,99):.1f} dB/s, share of lines ridden < -3 dB {(tot[v]<-3).mean():.2f}")


if __name__ == "__main__":
    main()
