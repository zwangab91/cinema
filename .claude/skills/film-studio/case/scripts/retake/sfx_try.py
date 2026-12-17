"""Render candidate one-shots through the studio's sfx chain and tag them with AST.
python3 sfx_try.py specs.json  -> specs: [[label, wav, t0, t1, {opts}], ...]"""
import sys, json, numpy as np, soundfile as sf, torch
sys.path.insert(0, "/home/user/cinema")
from scipy.signal import resample_poly
from studio import samples, foley
from transformers import ASTFeatureExtractor, ASTForAudioClassification
M = "/dev/shm/hfast/ast"
fe = ASTFeatureExtractor.from_pretrained(M); model = ASTForAudioClassification.from_pretrained(M).eval()
lab = model.config.id2label; idx = {v: int(k) for k, v in lab.items()}; torch.set_num_threads(2)
WATCH = ["Church bell", "Bell", "Gong", "Singing bowl", "Tubular bells", "Ding", "Doorbell", "Bicycle bell", "Tuning fork",
         "Sine wave", "Chime", "Wind chime", "Jingle bell", "Explosion", "Bang", "Slam", "Door", "Thump, thud", "Wood", "Knock", "Boom"]
def render(wav, t0, t1, opt):
    x, sr = sf.read(wav, dtype="float32", always_2d=True); x = x.mean(1)
    if sr != samples.SR:
        g = np.gcd(samples.SR, sr); x = resample_poly(x, samples.SR // g, sr // g).astype(np.float32)
    x = x - x.mean(); x = x[int(t0 * samples.SR):int(t1 * samples.SR)]
    x = samples._filt(samples._rate(x, opt.get("rate", 1.0)), opt.get("hp", 30), opt.get("lp", 0))
    x = foley.fade(x, opt.get("fin", 0.004), opt.get("fout", 0.05))
    x = foley.reverb(x, opt["verb"][0], opt["verb"][1]) if "verb" in opt else foley.stereo(x)
    return x / (np.abs(x).max() + 1e-9)
def tag(y, secs=8.0):
    m = resample_poly(y.mean(1)[:int(secs * samples.SR)], 1, 3)
    with torch.no_grad():
        return torch.sigmoid(model(**fe(m, sampling_rate=16000, return_tensors="pt")).logits)[0].numpy()
out = {}
for label, wav, t0, t1, opt in json.load(open(sys.argv[1])):
    y = render(wav, t0, t1, opt); p = tag(y)
    top = ", ".join(f"{lab[int(i)]} {p[i]:.2f}" for i in np.argsort(-p)[:5])
    w = " ".join(f"{k.split(',')[0][:9]}={p[idx[k]]:.2f}" for k in WATCH if k in idx and p[idx[k]] >= 0.05)
    print(f"{label:28s} {len(y)/samples.SR:5.1f}s | {top}\n{'':36s}{w}", flush=True)
    if len(sys.argv) > 2:
        sf.write(f"{sys.argv[2]}/{label}.wav", y, samples.SR)
