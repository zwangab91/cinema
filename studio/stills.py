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
import hashlib
import json
import time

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
# another look of the lead (film.LIBAI_SHEETS, e.g. bareheaded in a dream): his sheet again with that one thing changed
SHEET_LEAD = ("The same character reference sheet as the reference image: the same actor with the same face, beard and build, "
              "the same four views, poses, background and light. Only this is different: ")
SHEET_TAIL = "A photograph, not a painting or an illustration. No text, no labels, no borders."


def look(film):
    """(lead, grades, tail) of the film's key-frame prompts: the studio's, or the film's own STILL_LEAD, STILL_TAIL and
    GRADE_LINES (a grade's line reworded, or a grade of its own) where it gives them."""
    return (getattr(film, "STILL_LEAD", LEAD), {**GRADES, **getattr(film, "GRADE_LINES", {})},
            getattr(film, "STILL_TAIL", TAIL))


def lead_lines(film) -> dict:
    """The fixed sentences about the lead in his edits and shots: {"pose": POSE_LEAD, "sheet": SHEET_LEAD, "ref":
    REF_LEAD}, the studio's (written for a bearded man) or the film's own POSE_LEAD, SHEET_LEAD and REF_LEAD where it
    gives them (a lead who is a woman, a boy, a man without a beard)."""
    return {"pose": getattr(film, "POSE_LEAD", POSE_LEAD), "sheet": getattr(film, "SHEET_LEAD", SHEET_LEAD),
            "ref": getattr(film, "REF_LEAD", REF_LEAD)}


def still_lead(film, shot) -> str:
    """How a shot's key-frame prompt begins: the shot's own "still_lead" where it has one (an empty landscape's lead in
    a film whose STILL_LEAD is written for scenes with people; "" for none), else the film's look."""
    own = shot.get("still_lead") if shot else None
    return look(film)[0] if own is None else own


def prompt_for(film, shot, which="still"):
    text = shot[which]
    _, grades, tail = look(film)
    lead = still_lead(film, shot)
    grade = grades.get(shot.get("grade", "neutral"), "")
    if shot.get("libai") and which == "still":
        ref = shot.get("ref_lead", lead_lines(film)["ref"])     # a shot's own words, e.g. when he is seen from behind
        lead = lead + " " + ref if lead else ref
    return f"{lead + ' ' if lead else ''}{text[0].upper()}{text[1:]}. {grade} {tail}"


def ref_prompt(film) -> str:
    """The lead's reference sheet prompt, "{who}" standing for film.LIBAI: the film's own REF_PROMPT (one made from
    a picture given in LIBAI_PICTURE says what to take from it), else the studio's portrait."""
    return getattr(film, "REF_PROMPT", REF_PROMPT)


def sheet_of(shot) -> str:
    """The sheet a shot of the lead is drawn from: REF_libai, or REF_libai_<look> for a shot that names one of
    film.LIBAI_SHEETS in its "sheet"."""
    return f"REF_libai_{shot['sheet']}" if shot and shot.get("sheet") else "REF_libai"


def jobs(film):
    """[(name, prompt, shot)] — one entry per image to make."""
    out = [("REF_libai", ref_prompt(film).format(who=film.LIBAI), None)]
    leads = lead_lines(film)
    for look, change in getattr(film, "LIBAI_SHEETS", {}).items():
        # his other looks: the sheet made again with one thing changed, so every shot of that look shares it
        out.append((f"REF_libai_{look}", leads["sheet"] + _cap(change) + ". " + SHEET_TAIL,
                    {"id": f"REF_libai_{look}", "edit_of": "REF_libai", "sheet_change": change}))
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
            lead = leads["pose"] if s.get("libai") and s.get("pose2") else EDIT_LEAD
            out.append((s["id"] + "b", lead + _cap(what) + ". " + POSE_TAIL, dict(s, edit_of=s["id"])))
        fix = getattr(film, "RETOUCH", {}).get(s["id"])
        if fix:
            # a correction to a frame that is otherwise right: rendered as <id>_fix.png, taken over with ``accept``
            out.append((s["id"] + "_fix", FIX_LEAD + _cap(fix) + ". " + POSE_TAIL, dict(s, edit_of=s["id"])))
    return out


def _cap(text):
    return text[0].upper() + text[1:]


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def accepted(film):
    """{shot id: note} for every correction in film.RETOUCH that has been taken over with ``accept``.

    The note is what ``accept`` wrote in stills/accepted.json. A frame corrected before that file existed is
    recognised by what was left behind: the frame it replaced in stills/old and no <id>_fix.png."""
    wd = work_dir(film.SLUG) / "stills"
    notes = json.loads((wd / "accepted.json").read_text()) if (wd / "accepted.json").exists() else {}
    out = {}
    for sid, text in getattr(film, "RETOUCH", {}).items():
        note = notes.get(sid)
        if note is not None:
            if note.get("retouch") in (None, text):  # a correction worded anew is a new correction
                out[sid] = note
        elif not (wd / f"{sid}_fix.png").exists() and any((wd / "old").glob(f"{sid}_[0-9]*.png")):
            out[sid] = {}
    return out


def accept(film, names):
    """Replace <id>.png by its corrected <id>_fix.png (the frame it replaces is kept in stills/old)."""
    wd = work_dir(film.SLUG) / "stills"
    (wd / "old").mkdir(exist_ok=True)
    notes = json.loads((wd / "accepted.json").read_text()) if (wd / "accepted.json").exists() else {}
    for n in names:
        fix, dst = wd / f"{n}_fix.png", wd / f"{n}.png"
        if not fix.exists():
            print(f"{n}: no corrected frame", flush=True)
            continue
        k = 1
        while (wd / "old" / f"{n}_{k}.png").exists():
            k += 1
        notes[n] = dict(retouch=getattr(film, "RETOUCH", {}).get(n), sha256=_sha(fix), replaced=f"stills/old/{n}_{k}.png",
                        replaced_sha256=_sha(dst) if dst.exists() else None)
        if dst.exists():
            dst.rename(wd / "old" / f"{n}_{k}.png")
        fix.rename(dst)
        (wd / "accepted.json").write_text(json.dumps(notes, ensure_ascii=False, indent=1) + "\n")
        print(f"{n}: corrected frame accepted", flush=True)


def todo(film, only=None):
    """The frames this step is to make: not those another route makes, nor a correction already taken over."""
    from . import plan
    away, done = plan.routed_elsewhere(film), accepted(film)
    out = []
    for name, prompt, shot in jobs(film):
        if only and name not in only:
            continue
        if f"image:{name}" in away:
            print(f"skip {name}: made by {away[f'image:{name}']} (python -m studio.produce)", flush=True)
        elif name.endswith("_fix") and name[:-4] in done and not (only and name in only):
            continue
        else:
            out.append((name, prompt, shot))
    return out


def encode(film, only=None):
    import torch
    from diffusers import Flux2KleinPipeline
    wd = work_dir(film.SLUG) / "stills"
    (wd / "emb").mkdir(parents=True, exist_ok=True)
    work = todo(film, only)
    if not work:
        return
    pipe = Flux2KleinPipeline.from_pretrained(models_dir() / "klein4b", transformer=None, vae=None,
                                              torch_dtype=torch.bfloat16)
    meta = {}
    for name, prompt, _ in work:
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
    import torch
    from diffusers import Flux2KleinPipeline
    from PIL import Image
    wd = work_dir(film.SLUG) / "stills"
    work = [j for j in todo(film, only) if force or not (wd / f"{j[0]}{tag}.png").exists()]
    if not work:
        return
    pipe = Flux2KleinPipeline.from_pretrained(models_dir() / "klein4b", text_encoder=None, tokenizer=None,
                                              torch_dtype=torch.bfloat16)
    ref = None
    for name, _, shot in work:
        out = wd / f"{name}{tag}.png"
        pe = torch.load(wd / "emb" / f"{name}.pt")
        kw = {}
        if shot is not None and shot.get("libai") and not shot.get("edit_of"):
            if ref is None or ref[0] != sheet_of(shot):
                r = Image.open(wd / f"{sheet_of(shot)}.png").convert("RGB")
                r.thumbnail((ref_size, ref_size))
                ref = (sheet_of(shot), r.crop((0, 0, r.width // 16 * 16, r.height // 16 * 16)))
            kw["image"] = [ref[1]]
        if shot is not None and shot.get("edit_of"):
            first = wd / f"{shot['edit_of']}.png"
            if not first.exists():
                print(f"skip {name}: {first.name} is not rendered yet", flush=True)
                continue
            f = Image.open(first).convert("RGB").resize((1024, 1024) if name.startswith("REF_") else (1024, 576),
                                                        Image.LANCZOS)
            kw["image"] = [f] + kw.get("image", [])
        w, h = (1024, 1024) if name.startswith("REF_") else size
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
    film = load_film(a.film)
    if a.cmd in ("encode", "render"):
        import torch
        torch.set_num_threads(4)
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
