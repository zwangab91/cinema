"""Narration with Qwen3-TTS (Apache-2.0).

Runs in its own virtualenv because ``qwen-tts`` pins an older transformers:

    venv_tts/bin/python -m studio.voice films/tianmu --takes 3

Each poem unit (a couplet) is one utterance, recited by the preset voice
``Uncle_Fu`` with a per-unit delivery instruction; several takes are made and
``studio.voicecheck`` picks the best one and cuts it into its parts.
The two bit parts (eunuch, friend) are designed voices.
"""
import argparse
import time

import soundfile as sf
import torch

from . import load_film, models_dir, work_dir

SPEAKER = "Uncle_Fu"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--only", nargs="*", help="unit numbers or dialogue keys")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    torch.set_num_threads(a.threads)
    from qwen_tts import Qwen3TTSModel

    film = load_film(a.film)
    wd = work_dir(film.SLUG) / "voice" / "raw"
    wd.mkdir(parents=True, exist_ok=True)

    jobs = []  # (name, text, instruct, model kind)
    for unit, parts in film.POEM:
        text = "".join(p[3] for p in parts)
        jobs.append((f"u{unit:02d}", text, film.DELIVERY.get(unit, film.DELIVERY["default"]), "custom"))
    for key, d in film.DIALOGUE.items():
        jobs.append((key, d["text"], d["style"], "custom" if d["voice"] == "libai" else "design"))
    if a.only:
        jobs = [j for j in jobs if j[0] in a.only or j[0].lstrip("u0") in a.only]

    for kind in ("custom", "design"):
        todo = [j for j in jobs if j[3] == kind]
        if not todo:
            continue
        path = models_dir() / ("qwen-tts-custom" if kind == "custom" else "qwen-tts-design")
        model = Qwen3TTSModel.from_pretrained(str(path), device_map="cpu", dtype=torch.bfloat16)
        for name, text, instruct, _ in todo:
            for k in range(a.takes):
                out = wd / f"{name}_t{k}.wav"
                if out.exists() and not a.force:
                    continue
                torch.manual_seed(sum(map(ord, name)) * 1000 + k)
                t = time.time()
                if kind == "custom":
                    wavs, sr = model.generate_custom_voice(text=text, language="Chinese", speaker=SPEAKER, instruct=instruct)
                else:
                    wavs, sr = model.generate_voice_design(text=text, language="Chinese", instruct=instruct)
                sf.write(out, wavs[0], sr)
                print(f"{out.name} {len(wavs[0]) / sr:.2f}s audio in {time.time() - t:.0f}s", flush=True)
        del model


if __name__ == "__main__":
    main()
