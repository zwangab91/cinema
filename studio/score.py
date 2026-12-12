"""Score: one ACE-Step 1.5 cue per entry in film.CUES (MIT-licensed model).

Cue lengths come from the timeline, so run ``studio.timeline`` first.

    python -m studio.score gen films/tianmu [--seeds 1 2] [--only M3 M7] [--model acestep-xl-turbo]
    python -m studio.score pick films/tianmu       # rank the takes (CLAP) and copy the winners

``gen`` writes score/takes/<cue>_s<seed>.wav; ``pick`` writes score/<cue>.wav
and score/score.json with the numbers behind each choice.
"""
import argparse
import json
import shutil
import time

import numpy as np
import soundfile as sf

from . import load_film, models_dir, work_dir

WANT = ["traditional Chinese orchestral film music", "guzheng, erhu, dizi bamboo flute and pipa", "cinematic instrumental soundtrack"]
AVOID = ["a pop song with a singer", "electronic dance music with synthesizers", "rock band with electric guitar and drum kit",
         "speech, a person talking", "noise and distortion"]


def cues(film):
    tl = json.loads((work_dir(film.SLUG) / "timeline.json").read_text())
    length = {c["id"]: c["length"] for c in tl["music"]}
    return [dict(c, seconds=length[c["id"]]) for c in film.CUES]


def gen(film, only=None, seeds=(1,), model="acestep-xl-turbo", steps=8, force=False, threads=4):
    import torch
    from diffusers import AceStepPipeline

    torch.set_num_threads(threads)
    out = work_dir(film.SLUG) / "score" / "takes"
    out.mkdir(parents=True, exist_ok=True)
    todo = [(c, s) for c in cues(film) if not only or c["id"] in only for s in seeds
            if force or not (out / f"{c['id']}_s{s}.wav").exists()]
    if not todo:
        return
    pipe = AceStepPipeline.from_pretrained(models_dir() / model, torch_dtype=torch.bfloat16)
    try:
        pipe.vae.enable_tiling()
    except Exception:
        pass
    for c, seed in todo:
        t = time.time()
        with torch.inference_mode():
            r = pipe(prompt=c["prompt"], lyrics="[Instrumental]", audio_duration=float(c["seconds"]), num_inference_steps=steps,
                     bpm=c["bpm"], keyscale=c.get("key", film.KEY), timesignature="4",
                     generator=torch.Generator().manual_seed(1000 * seed + int(c["id"][1:])))
        a = r.audios[0].float().cpu().numpy().T
        sf.write(out / f"{c['id']}_s{seed}.wav", a, pipe.sample_rate, subtype="PCM_24")
        print(f"{c['id']} seed {seed}: {a.shape[0] / pipe.sample_rate:.0f}s of music in {time.time() - t:.0f}s  peak {np.abs(a).max():.2f}", flush=True)


def stats(x, sr):
    """Cheap sanity numbers: level, silence, brightness."""
    m = x.mean(1)
    w = int(0.4 * sr)
    fr = m[: len(m) // w * w].reshape(-1, w)
    r = 10 * np.log10((fr ** 2).mean(1) + 1e-12)
    spec = np.abs(np.fft.rfft(m[: min(len(m), sr * 60)] * 1.0))
    f = np.fft.rfftfreq(min(len(m), sr * 60), 1 / sr)
    return dict(rms_db=round(float(10 * np.log10((m ** 2).mean() + 1e-12)), 1), silent=round(float((r < -55).mean()), 3),
                dynamic_db=round(float(np.percentile(r, 95) - np.percentile(r, 10)), 1),
                centroid_hz=int((spec * f).sum() / (spec.sum() + 1e-9)), clipped=round(float((np.abs(x) > 0.999).mean()), 5))


def pick(film, threads=2):
    import torch
    from scipy.signal import resample_poly
    from transformers import ClapModel, ClapProcessor

    torch.set_num_threads(threads)
    wd = work_dir(film.SLUG) / "score"
    proc = ClapProcessor.from_pretrained(models_dir() / "clap")
    clap = ClapModel.from_pretrained(models_dir() / "clap").eval()

    def embed_text(texts):
        with torch.no_grad():
            e = clap.get_text_features(**proc(text=texts, return_tensors="pt", padding=True))
        e = e if isinstance(e, torch.Tensor) else e.pooler_output
        return torch.nn.functional.normalize(e, dim=-1)

    def embed_audio(x, sr):
        m = x.mean(1)
        if sr != 48000:
            m = resample_poly(m, 48000, sr)
        win = 48000 * 10
        chunks = [m[i:i + win] for i in range(0, max(1, len(m) - win // 2), win)]
        with torch.no_grad():
            e = clap.get_audio_features(**proc(audio=chunks, sampling_rate=48000, return_tensors="pt"))
        e = e if isinstance(e, torch.Tensor) else e.pooler_output
        return torch.nn.functional.normalize(e, dim=-1)

    base = embed_text(WANT + AVOID)
    report = {}
    for c in cues(film):
        own = embed_text([c["prompt"]])
        rows = []
        for p in sorted((wd / "takes").glob(f"{c['id']}_s*.wav")):
            x, sr = sf.read(p, dtype="float32", always_2d=True)
            a = embed_audio(x, sr)
            sim = (a @ base.T).mean(0).numpy()
            want, avoid = float(sim[: len(WANT)].mean()), float(sim[len(WANT):].max())
            fit = float((a @ own.T).mean())
            st = stats(x, sr)
            score = want + fit - avoid - (1.0 if st["silent"] > 0.25 else 0.0)
            rows.append(dict(take=p.name, score=round(score, 4), chinese_orchestral=round(want, 4), cue_fit=round(fit, 4),
                             off_style=round(avoid, 4), worst=(WANT + AVOID)[len(WANT) + int(sim[len(WANT):].argmax())], **st))
        if not rows:
            continue
        rows.sort(key=lambda r: -r["score"])
        shutil.copyfile(wd / "takes" / rows[0]["take"], wd / f"{c['id']}.wav")
        report[c["id"]] = rows
        print(c["id"], "->", rows[0]["take"], {k: rows[0][k] for k in ("score", "chinese_orchestral", "cue_fit", "off_style", "rms_db", "silent")}, flush=True)
    (wd / "score.json").write_text(json.dumps(report, indent=1))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["gen", "pick"])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int, default=[1])
    ap.add_argument("--model", default="acestep-xl-turbo")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    if a.cmd == "gen":
        gen(film, a.only, a.seeds, a.model, a.steps, a.force, a.threads)
    else:
        pick(film, min(a.threads, 2))


if __name__ == "__main__":
    main()
