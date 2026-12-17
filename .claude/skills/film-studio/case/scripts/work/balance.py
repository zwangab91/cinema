"""balance.py <work/slug> — voice level against the bed (music, ambience, effects) for every spoken line."""
import json, sys
import numpy as np, soundfile as sf
wd = sys.argv[1]
tl = json.load(open(f"{wd}/timeline.json"))
st = {k: sf.read(f"{wd}/mix/{k}.wav", dtype="float32", always_2d=True)[0] for k in ("vo", "music", "amb", "sfx")}
SR = 48000
def rms(x):
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
def active(x, thr=0.01):
    m = np.abs(x).max(1) > thr
    return x[m] if m.sum() > SR // 10 else x
rows = []
for v in tl["vo"]:
    a = int(v["t"] * SR); b = a + int(v.get("dur", 4.0) * SR)
    vo = active(st["vo"][a:b]); mu = st["music"][a:b]; bed = mu + st["amb"][a:b] + st["sfx"][a:b]
    rows.append((v["id"], v["t"], rms(vo), rms(mu), rms(bed)))
print("line     t    voice  music   bed   voice-music voice-bed")
for r in rows:
    print(f"{r[0]:>8s} {r[1]:6.1f} {r[2]:6.1f} {r[3]:6.1f} {r[4]:6.1f}   {r[2] - r[3]:5.1f}     {r[2] - r[4]:5.1f}")
d1 = np.array([r[2] - r[3] for r in rows]); d2 = np.array([r[2] - r[4] for r in rows])
print(f"voice above music: median {np.median(d1):.1f} dB, min {d1.min():.1f}; voice above whole bed: median {np.median(d2):.1f} dB, min {d2.min():.1f}")
# music in the clear: loudest 3 s windows of the music stem outside speech
