"""The music's fader rides as the mix applies them, per 10 ms block: the line ride (DUCK_MUSIC x gate), the voice-margin
cut, and where the lines are. duck_stats.py turns them into numbers.

Catches (with duck_stats.py): pumping, i.e. the score returning to full level between lines too fast or too often (a
ride that lets go in a short pause and comes back under the next line).

How: rebuilds the mix's buses from studio.mix and studio.foley exactly as studio.mix renders them (voice with its room,
cues at their level and gain, ambience and effects), then takes studio.mix's own gate (ride over the voiced blocks)
and margin ride. The ride settings can be tried without editing studio/mix.py: environment variables LEAD, DOWN, UP,
HOLD (seconds, passed to mix.ride), SMOOTH (MARGIN_SMOOTH) and DUCKM (DUCK_MUSIC, dB).

Inputs:  the film folder (film.py); its work folder, found the studio's way ($CINEMA_WORK/<slug>): timeline.json,
         the voice parts and score/<cue>.wav. Memory: four stereo buses of the film's length (about 1 GB for 12 min).
Outputs: <out.npz> with vb (voiced blocks), gate, cut, music_ms (music RMS per block) and duck (DUCK_MUSIC); "ok
         <blocks> <voice level>" on stdout.

Run:     CINEMA_WORK=work PYTHONPATH=. python -m eval_utils.duck_curves films/tianmu checks/duck.npz
         PYTHONPATH=. python -m eval_utils.duck_stats checks/duck.npz

Status on Tianmu: used during the film to measure the pumping fix: before, 45 returns, fastest 8.7 dB/s; after
RIDE_HOLD 8 and RIDE_UP 4, 15 returns, fastest 4.7 dB/s, median ride -7.4 dB.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Mix rides").
"""
import argparse
import functools
import json
import os

import numpy as np


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("film", help="the film folder (film.py); its work folder is $CINEMA_WORK/<slug>")
    ap.add_argument("out", help="output .npz")
    a = ap.parse_args(argv)
    from studio import mix as M, foley
    from studio import load_film
    _r = M.ride
    kw = {k: float(os.environ[k.upper()]) for k in ("lead", "down", "up", "hold") if k.upper() in os.environ}
    M.ride = functools.partial(_r, **kw)
    if "SMOOTH" in os.environ: M.MARGIN_SMOOTH = float(os.environ["SMOOTH"])
    if "DUCKM" in os.environ: M.DUCK_MUSIC = float(os.environ["DUCKM"])
    film = load_film(a.film); wd = M.work_dir(film.SLUG)
    tl = json.loads((wd / "timeline.json").read_text()); n = int(tl["duration"] * M.SR) + M.SR
    vo, music, amb, sfx = (np.zeros((n, 2), np.float32) for _ in range(4))
    for v in tl["vo"]:
        if v["file"] and (wd / v["file"]).exists():
            kind, wet = M.VERB.get(v["id"], M.VERB["default"]); M.place(vo, M.with_room(M.load(wd / v["file"], mono=True), kind, wet), v["t"])
    vb = M.voiced_blocks(vo); gate_b = M.ride(vb); gate = M.spread(gate_b, n)
    for c in tl["music"]:
        p = wd / "score" / f"{c['id']}.wav"
        if not p.exists(): continue
        x = M.load(p)[:int((c["t1"] - c["t0"]) * M.SR)]; body = x[int(0.1 * len(x)):int(0.9 * len(x))]; gain = c.get("gain", 0.0)
        x = x * M.db(M.MUSIC_RMS + gain - M.rms_db(body)) * M.ramps(len(x), c["fin"], c["fout"])
        i = max(0, int(c["t0"] * M.SR)); g = gate[i:i + len(x)]
        x[:len(g)] *= M.db((M.DUCK_MUSIC - 0.5 * max(0.0, gain)) * g)[:, None]; M.place(music, x, c["t0"])
    for k, am in enumerate(tl["amb"]):
        t0, t1 = max(0.0, am["t0"] - 0.7), min(tl["duration"], am["t1"] + 0.7)
        x = foley.amb(am["name"], t1 - t0, seed=k) * M.db(M.AMB_TRIM.get(am["name"], M.AMB_TRIM["default"])); M.place(amb, x * M.ramps(len(x), 1.4, 1.4), t0)
    for k, e in enumerate(tl["sfx"]):
        x, anchor = foley.sfx(e["name"], seed=k); M.place(sfx, x * M.db(e["gain"] + M.SFX_TRIM), e["t"] - anchor)
    for bus, depth in ((amb, M.DUCK_AMB), (sfx, M.DUCK_SFX)):
        bus *= M.db(depth * gate)[:, None]
    voiced = np.abs(vo).max(1) > 0.004
    level = np.sqrt(np.mean(np.square(vo[voiced], dtype=np.float64)))
    w = 3 * M.RATE
    near = M.uniform_filter1d(M.blocks_rms(vo) * vb, w) / np.maximum(M.uniform_filter1d(vb.astype(float), w), 1e-3)
    local = np.where(M.uniform_filter1d(vb.astype(float), w) > 0.05, np.sqrt(near), level)
    cut_b = M.margin_ride(M.blocks_rms(music + amb + sfx), np.minimum(local, level), M.ride(vb))
    np.savez(a.out, vb=vb, gate=gate_b, cut=cut_b, music_ms=M.blocks_rms(music), duck=M.DUCK_MUSIC)
    print("ok", len(vb), float(level))


if __name__ == "__main__":
    main()
