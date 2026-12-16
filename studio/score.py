"""Score: one ACE-Step 1.5 cue per entry in film.CUES (MIT-licensed model).

Cue lengths come from the timeline, so run ``studio.timeline`` first.

    python -m studio.score gen films/tianmu [--seeds 1 2] [--only M3 M7] [--model acestep-xl-turbo]
    python -m studio.score pick films/tianmu       # rank the takes by ear-proxy (CLAP) and copy the winners

``gen`` writes score/takes/<cue>_s<seed>.wav; ``pick`` writes score/<cue>.wav
and score/score.json with the numbers behind each choice. A take a person chose (score/choices.json, {"M3":
"M3_sp1.wav"}: the studio site's picks) is used whatever the ranking says; ``choose`` puts such choices in place
without ranking anything (no listening model needed). ``gen`` makes the takes of the film's ``local:`` music
route with that route's checkpoint, and leaves alone the takes another route makes (studio.produce); ``pick``
ranks whatever takes are there, whoever made them.
"""
import argparse
import json
import os
import shutil
import time

import numpy as np
import soundfile as sf

from . import load_film, models_dir, work_dir

# What the listening model (CLAP trained on music) is asked.  Checked against real guzheng and
# erhu recordings: instrument names are a usable signal, the genre name "Chinese music" is not.
CHINESE = ["guzheng", "erhu", "dizi bamboo flute", "pipa", "guqin", "xiao flute", "Chinese orchestra", "Chinese drums and gongs",
           "bronze bells", "suona"]
OFF = ["piano", "electric guitar", "synthesizer", "drum kit", "saxophone", "electronic dance music", "a rock band"]
SUNG = ("music with a singer singing words", "instrumental music with no singing")
MOODS = ["calm and peaceful", "sad and melancholy", "mysterious and suspenseful", "dark and ominous", "epic and triumphant",
         "fast and intense", "joyful and lively", "heavenly and ethereal", "heroic and uplifting", "tender and romantic"]


def cues(film):
    tl = json.loads((work_dir(film.SLUG) / "timeline.json").read_text())
    length = {c["id"]: c["length"] for c in tl["music"]}
    return [dict(c, seconds=length[c["id"]]) for c in film.CUES]


def takes(film, only=None, seeds=(1,), model=None, force=False):
    """[(cue, seed, checkpoint)] for the takes this step is to make: not those another route makes."""
    from . import plan
    out = work_dir(film.SLUG) / "score" / "takes"
    chosen = plan.production(film)
    todo = []
    for c in cues(film):
        for s in seeds:
            if (only and c["id"] not in only) or (not force and (out / f"{c['id']}_s{s}.wav").exists()):
                continue
            route = plan.route_for(film, f"music:{c['id']}_s{s}", chosen)
            if not route.local:
                print(f"skip {c['id']}_s{s}: made by {route.name} (python -m studio.produce)", flush=True)
                continue
            todo.append((c, s, model or route.transport["model"]))
    return todo


def gen(film, only=None, seeds=(1,), model=None, steps=8, force=False, threads=4):
    todo = takes(film, only, seeds, model, force)
    if not todo:
        return
    import torch
    from diffusers import AceStepPipeline

    torch.set_num_threads(threads)
    out = work_dir(film.SLUG) / "score" / "takes"
    out.mkdir(parents=True, exist_ok=True)
    pipe, loaded = None, None
    for c, seed, checkpoint in sorted(todo, key=lambda x: x[2]):
        if checkpoint != loaded:
            pipe = AceStepPipeline.from_pretrained(models_dir() / checkpoint, torch_dtype=torch.bfloat16)
            loaded = checkpoint
            try:
                pipe.vae.enable_tiling()
            except Exception:
                pass
        t = time.time()
        with torch.inference_mode():
            r = pipe(prompt=c["prompt"], lyrics="[Instrumental]", vocal_language="unknown", audio_duration=float(c["seconds"]),
                     num_inference_steps=steps,
                     bpm=c["bpm"], keyscale=c.get("key", film.KEY), timesignature="4",
                     generator=torch.Generator().manual_seed(1000 * seed + int(c["id"][1:])))
        a = r.audios[0].float().cpu().numpy().T
        tmp = out / f".{c['id']}_s{seed}.tmp.wav"
        sf.write(tmp, a, pipe.sample_rate, subtype="PCM_24")
        os.replace(tmp, out / f"{c['id']}_s{seed}.wav")
        print(f"{c['id']} seed {seed}: {a.shape[0] / pipe.sample_rate:.0f}s of music in {time.time() - t:.0f}s  peak {np.abs(a).max():.2f}", flush=True)


def put(src, dst):
    """Copy a take into place as a new file (written beside it, then renamed): a cue and the take it came from may
    share one file on disk, and copying over that file in place would change the take too."""
    tmp = dst.with_name(f".{dst.name}.tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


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


def choices(score_dir) -> dict:
    """{cue: take file} that a person chose (score/choices.json), or {}."""
    p = score_dir / "choices.json"
    if not p.exists():
        return {}
    got = json.loads(p.read_text(encoding="utf-8"))
    return {k: v for k, v in got.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(got, dict) else {}


def order(rows, chosen=None):
    """A cue's ranked takes, with the take a person chose first (marked chosen_by); one that was never ranked is
    put first as it is."""
    if not chosen:
        return rows
    mine = next((r for r in rows if r["take"] == chosen), None) or {"take": chosen}
    return [dict(mine, chosen_by="person")] + [r for r in rows if r["take"] != chosen]


def choose(film):
    """Put the takes a person chose in place (score/<cue>.wav) and first in score/score.json, without ranking."""
    wd = work_dir(film.SLUG) / "score"
    report = json.loads((wd / "score.json").read_text()) if (wd / "score.json").exists() else {}
    for cue, take in choices(wd).items():
        src = wd / "takes" / take
        if not src.is_file():
            print(f"{cue}: the chosen take {take} is not in score/takes", flush=True)
            continue
        put(src, wd / f"{cue}.wav")
        report[cue] = order(report.get(cue) or [], take)
    (wd / "score.json").write_text(json.dumps(report, indent=1))
    return report


def pick(film, threads=3):
    """Rank the takes of every cue by ear-proxy and copy the best one to score/<cue>.wav."""
    import torch
    from scipy.signal import resample_poly
    from transformers import ClapModel, ClapProcessor

    torch.set_num_threads(threads)
    wd = work_dir(film.SLUG) / "score"
    proc = ClapProcessor.from_pretrained(models_dir() / "clap-music")
    clap = ClapModel.from_pretrained(models_dir() / "clap-music").eval()

    def embed_text(texts):
        with torch.no_grad():
            e = clap.get_text_features(**proc(text=texts, return_tensors="pt", padding=True))
        e = e if isinstance(e, torch.Tensor) else e.pooler_output
        return torch.nn.functional.normalize(e, dim=-1)

    def embed_audio(x, sr):
        m = x.mean(1)
        if sr != 48000:
            m = resample_poly(m, 48000, sr).astype(np.float32)
        win = 48000 * 10
        chunks = [m[i:i + win] for i in range(0, max(1, len(m) - win // 2), win)]
        with torch.no_grad():
            e = clap.get_audio_features(**proc(audio=chunks, sampling_rate=48000, return_tensors="pt"))
        e = e if isinstance(e, torch.Tensor) else e.pooler_output
        return torch.nn.functional.normalize(e, dim=-1)

    labels = CHINESE + OFF
    base = embed_text([f"The sound of {x}." for x in labels] + list(SUNG))
    nc, no = len(CHINESE), len(OFF)
    moods = embed_text([f"{m} music" for m in MOODS])
    chosen = choices(wd)
    report = {}
    for c in cues(film):
        own = embed_text([c["prompt"]])
        rows = []
        for p in sorted((wd / "takes").glob(f"{c['id']}_s*.wav")):
            x, sr = sf.read(p, dtype="float32", always_2d=True)
            a = embed_audio(x, sr)
            sim = (a @ base.T).numpy()                      # windows x labels
            avg = sim.mean(0)
            top = np.argsort(-avg[:nc])[:3]
            chinese, off = float(avg[top].mean()), float(avg[nc:nc + no].max())
            sung = sim[:, nc + no] - sim[:, nc + no + 1]     # per 10 s window: > 0 means it hears a singer
            fit = float((a @ own.T).mean())
            pm = torch.softmax((a @ moods.T) * 30, -1).mean(0).numpy()      # share of each mood, averaged over the take
            mood = float(sum(pm[MOODS.index(m)] for m in c.get("mood", []))) if c.get("mood") else 0.5
            st = stats(x, sr)
            score = (chinese + 0.5 * fit + 0.4 * mood - max(0.0, off - chinese + 0.05) - 2 * max(0.0, float(sung.max()) + 0.02)
                     - (1.0 if st["silent"] > 0.25 else 0.0))
            rows.append(dict(take=p.name, score=round(score, 4), chinese=round(chinese, 3), hears=[CHINESE[i] for i in top],
                             off_style=round(off, 3), worst=OFF[int(avg[nc:nc + no].argmax())], sung_max=round(float(sung.max()), 3),
                             cue_fit=round(fit, 3), mood=round(mood, 3), feels=MOODS[int(pm.argmax())], **st))
        if not rows:
            continue
        rows.sort(key=lambda r: -r["score"])
        rows = order(rows, chosen.get(c["id"]) if (wd / "takes" / chosen.get(c["id"], "-")).is_file() else None)
        put(wd / "takes" / rows[0]["take"], wd / f"{c['id']}.wav")
        report[c["id"]] = rows
        for r in rows:
            print(c["id"], "*" if r is rows[0] else " ", r["take"], {k: r.get(k) for k in ("score", "chinese", "hears", "off_style", "worst", "sung_max", "cue_fit", "mood", "feels", "rms_db")}, flush=True)
    (wd / "score.json").write_text(json.dumps(report, indent=1))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["gen", "pick", "choose"])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int, default=[1])
    ap.add_argument("--model", help="a checkpoint folder under the models directory; default: the music route's")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    if a.cmd == "gen":
        gen(film, a.only, a.seeds, a.model, a.steps, a.force, a.threads)
    elif a.cmd == "choose":
        choose(film)
    else:
        pick(film, min(a.threads, 2))


if __name__ == "__main__":
    main()
