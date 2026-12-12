"""Photoreal key frames with FLUX.2 klein 4B (Apache-2.0), on CPU.

The text encoder (Qwen3 4B) and the image transformer do not fit in 16 GB of
RAM together, so the work is split into two processes:

    python -m studio.stills encode films/tianmu     # prompts -> embeddings
    python -m studio.stills render films/tianmu     # embeddings -> PNG
    python -m studio.stills accept films/tianmu --only A03   # take over a corrected frame (film.RETOUCH)

On a 4-core Sapphire Rapids VM (AMX bf16) one 1536x864 frame takes ~2.5 min.
Shots flagged ``libai`` are conditioned on a character reference image so the
lead keeps the same face from shot to shot.
"""
import argparse
import gc
import json
import sys
import time

import torch

from . import load_film, models_dir, work_dir

LEAD = "Cinematic film still from a live-action historical epic set in Tang dynasty China, photorealistic."
TAIL = ("Shot on ARRI Alexa 65 with anamorphic lenses, natural film colour, realistic textures, "
        "fine film grain, highly detailed. No text, no watermark.")
GRADES = {
    "neutral": "Natural light.",
    "cold_gold": "Cold winter palette of steel blue and pale gold, low hard sunlight, visible breath of mist.",
    "amber_night": "Warm amber lantern light against deep blue night.",
    "sea_night": "Blue-black night, a warm lantern glow, drifting fog.",
    "sea_grey": "Muted grey-blue palette, soft diffuse foggy light.",
    "warm_gold": "Warm golden-hour light with soft haze.",
    "rose_gold": "Rose and gold sunset palette, glowing clouds.",
    "epic_gold": "Crisp morning light, deep blue shadows and golden highlights, immense scale.",
    "moon_blue": "Silver-blue moonlight, deep indigo shadows, dreamlike stillness.",
    "dawn_jade": "Cool jade-green and blue pre-dawn light, soft mist.",
    "vermilion": "Blazing vermilion and gold sunrise, strong backlight and long rays.",
    "storm": "Black-green storm palette, hard contrast, cold eerie light.",
    "gold_burst": "Blinding golden light against dark wet stone.",
    "celestial": "Radiant gold, pearl white and soft rainbow light, luminous haze, heavenly and vast.",
    "grey_dawn": "Cold desaturated grey-blue dawn light, low contrast, quiet.",
    "grey_gold": "Pale grey dawn warming to soft gold on the horizon.",
    "clear_gold": "Clear golden morning light, blue sky, crisp air.",
    "jade_gold": "Lush jade green with warm golden sunbeams.",
}
REF_PROMPT = ("Photorealistic character reference portrait for a film. Head-and-shoulders portrait of {who}. "
              "He faces the camera in a three-quarter view with a calm, proud, slightly amused expression. "
              "Soft neutral daylight, plain warm grey studio background, sharp focus, natural skin texture, 85mm lens.")
POSE_LEAD = ("The same film frame as the first reference image a few seconds later: identical framing, camera, lens, set, background, "
             "lighting, costume and the same man. Only his pose and expression have changed. ")
EDIT_LEAD = ("The same film frame as the reference image at another moment: identical framing, camera, lens, set and composition. "
             "Only this is different: ")
FIX_LEAD = ("The same film frame as the reference image: identical framing, camera, lens, composition, people, lighting and colours. "
            "One correction: ")
POSE_TAIL = "Photorealistic cinematic film still, fine film grain. No text, no watermark."
REF_LEAD = "The man in this scene is the same man as in the reference image, with the same face, hair, beard and robe. "


def prompt_for(film, shot, which="still"):
    text = shot[which]
    grade = GRADES.get(shot.get("grade", "neutral"), "")
    lead = LEAD
    if shot.get("libai") and which == "still":
        lead = LEAD + " " + REF_LEAD
    return f"{lead} {text[0].upper()}{text[1:]}. {grade} {TAIL}"


def jobs(film):
    """[(name, prompt, shot)] — one entry per image to make."""
    out = [("REF_libai", REF_PROMPT.format(who=film.LIBAI), None)]
    for s in film.all_shots():
        if s.get("reuse") or not s["still"]:
            continue
        out.append((s["id"], prompt_for(film, s), s))
        if s.get("still2"):
            s2 = dict(s, still=s["still2"], libai=False)
            out.append((s["id"] + "b", prompt_for(film, s2), s2))
        elif s.get("pose2") or s.get("pre2") or s.get("strike"):
            # the same frame again with one thing changed: an edit, conditioned on the first frame
            what = s["pose2"][0] if s.get("pose2") else s["pre2"][0] if s.get("pre2") else s["strike"]
            lead = POSE_LEAD if s.get("libai") and s.get("pose2") else EDIT_LEAD
            out.append((s["id"] + "b", lead + _cap(what) + ". " + POSE_TAIL, dict(s, edit_of=s["id"])))
        fix = getattr(film, "RETOUCH", {}).get(s["id"])
        if fix:
            # a correction to a frame that is otherwise right: rendered as <id>_fix.png, taken over with ``accept``
            out.append((s["id"] + "_fix", FIX_LEAD + _cap(fix) + ". " + POSE_TAIL, dict(s, edit_of=s["id"])))
    return out


def _cap(text):
    return text[0].upper() + text[1:]


def accept(film, names):
    """Replace <id>.png by its corrected <id>_fix.png (the frame it replaces is kept in stills/old)."""
    wd = work_dir(film.SLUG) / "stills"
    (wd / "old").mkdir(exist_ok=True)
    for n in names:
        fix, dst = wd / f"{n}_fix.png", wd / f"{n}.png"
        if not fix.exists():
            print(f"{n}: no corrected frame", flush=True)
            continue
        k = 1
        while (wd / "old" / f"{n}_{k}.png").exists():
            k += 1
        dst.rename(wd / "old" / f"{n}_{k}.png")
        fix.rename(dst)
        print(f"{n}: corrected frame accepted", flush=True)


def encode(film, only=None):
    from diffusers import Flux2KleinPipeline
    wd = work_dir(film.SLUG) / "stills"
    (wd / "emb").mkdir(parents=True, exist_ok=True)
    pipe = Flux2KleinPipeline.from_pretrained(models_dir() / "klein4b", transformer=None, vae=None,
                                              torch_dtype=torch.bfloat16)
    meta = {}
    for name, prompt, _ in jobs(film):
        if only and name not in only:
            continue
        t = time.time()
        with torch.inference_mode():
            pe = pipe.encode_prompt(prompt=prompt, device="cpu", num_images_per_prompt=1, max_sequence_length=512)[0]
        torch.save(pe.to(torch.bfloat16), wd / "emb" / f"{name}.pt")
        meta[name] = prompt
        print(f"encoded {name} {time.time() - t:.1f}s", flush=True)
    old = {}
    if (wd / "prompts.json").exists():
        old = json.loads((wd / "prompts.json").read_text())
    old.update(meta)
    (wd / "prompts.json").write_text(json.dumps(old, ensure_ascii=False, indent=1))


def render(film, only=None, size=(1536, 864), steps=4, seed=0, force=False, tag="", ref_size=640):
    from diffusers import Flux2KleinPipeline
    from PIL import Image
    wd = work_dir(film.SLUG) / "stills"
    pipe = Flux2KleinPipeline.from_pretrained(models_dir() / "klein4b", text_encoder=None, tokenizer=None,
                                              torch_dtype=torch.bfloat16)
    ref = None
    for name, _, shot in jobs(film):
        if only and name not in only:
            continue
        out = wd / f"{name}{tag}.png"
        if out.exists() and not force:
            continue
        pe = torch.load(wd / "emb" / f"{name}.pt")
        kw = {}
        if shot is not None and shot.get("libai") and not shot.get("edit_of"):
            if ref is None:
                r = Image.open(wd / "REF_libai.png").convert("RGB")
                r.thumbnail((ref_size, ref_size))
                ref = r.crop((0, 0, r.width // 16 * 16, r.height // 16 * 16))
            kw["image"] = [ref]
        if shot is not None and shot.get("edit_of"):
            first = wd / f"{shot['edit_of']}.png"
            if not first.exists():
                print(f"skip {name}: {first.name} is not rendered yet", flush=True)
                continue
            f = Image.open(first).convert("RGB").resize((1024, 576), Image.LANCZOS)
            kw["image"] = [f] + kw.get("image", [])
        w, h = size if name != "REF_libai" else (1024, 1024)
        t = time.time()
        with torch.inference_mode():
            img = pipe(prompt_embeds=pe, width=w, height=h, num_inference_steps=steps, guidance_scale=1.0,
                       generator=torch.Generator().manual_seed(seed + (hash(name) % 1000 if False else 0)), **kw).images[0]
        img.save(out)
        print(f"rendered {out.name} {time.time() - t:.0f}s", flush=True)
        gc.collect()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["encode", "render", "list", "accept"])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--size", default="1536x864")
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    torch.set_num_threads(4)
    film = load_film(a.film)
    if a.cmd == "list":
        for name, prompt, _ in jobs(film):
            print(name, "::", prompt, "\n")
    elif a.cmd == "encode":
        encode(film, a.only)
    elif a.cmd == "accept":
        accept(film, a.only or [])
    else:
        w, h = map(int, a.size.split("x"))
        render(film, a.only, (w, h), a.steps, a.seed, a.force, a.tag)


if __name__ == "__main__":
    main()
