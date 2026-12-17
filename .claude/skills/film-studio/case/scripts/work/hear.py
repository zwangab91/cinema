"""hear.py name[:seed] ... or wav paths — what CLAP hears."""
import sys
import numpy as np, torch, soundfile as sf
from transformers import ClapModel, ClapProcessor
from studio import foley, models_dir
torch.set_num_threads(2)
proc = ClapProcessor.from_pretrained(models_dir() / "clap"); clap = ClapModel.from_pretrained(models_dir() / "clap").eval()
LABELS = ["wind blowing", "howling wind", "wind in the trees, rustling leaves", "crickets chirping at night", "a stream babbling", "a river flowing",
          "a waterfall", "ocean waves on a beach", "water lapping gently", "birds singing in a forest", "rain falling", "heavy rain", "thunder",
          "a rooster crowing", "a large gong", "a deep temple bell", "a small bell or chime", "ceramic dishes clinking", "footsteps on stone",
          "a lion or bear growling", "a monster roaring", "a big drum hit", "cranes calling", "glass shattering", "rocks falling, rubble", "an explosion",
          "a whoosh", "a heartbeat", "a plucked string instrument", "a monkey or ape calling", "a gibbon singing", "an owl hooting", "a wolf howling",
          "a siren", "a slide whistle", "a low rumble", "a synthesizer tone", "white noise static", "an electronic beep", "people talking", "music"]
with torch.no_grad():
    te = clap.get_text_features(**proc(text=LABELS, return_tensors="pt", padding=True))
te = te if isinstance(te, torch.Tensor) else te.pooler_output
te = torch.nn.functional.normalize(te, dim=-1)
def hear(x):
    m = x.mean(1)
    chunks = [m[i:i + 480000] for i in range(0, max(1, len(m) - 240000), 480000)]
    with torch.no_grad():
        ae = clap.get_audio_features(**proc(audio=chunks, sampling_rate=48000, return_tensors="pt"))
    ae = ae if isinstance(ae, torch.Tensor) else ae.pooler_output
    sim = (torch.nn.functional.normalize(ae, dim=-1) @ te.T).mean(0).numpy()
    return ", ".join(f"{LABELS[i]} {sim[i]:.2f}" for i in np.argsort(-sim)[:4])
for a in sys.argv[1:]:
    if a.endswith(".wav"):
        x, sr = sf.read(a, dtype="float32", always_2d=True); tag = a.rsplit("/", 1)[-1]
    elif a.startswith("amb:"):
        x = foley.amb(a[4:], 20.0, seed=3); tag = a
    else:
        nm, _, sd = a.partition(":"); x, _ = foley.sfx(nm, int(sd or 0)); tag = a
    pk = np.abs(x).max(); st = np.sqrt((x ** 2).mean())
    print(f"{tag:22s} {len(x)/48000:5.1f}s pk{pk:.2f} rms{20*np.log10(st+1e-9):6.1f} | {hear(x)}", flush=True)
