"""Depth maps and soft region masks for the key frames.

Depth-Anything-V2 gives the parallax geometry; CLIPSeg gives soft "sky",
"water", "person" and "falls" (waterfall) masks so that cloud drift, water
shimmer, falling water and so on stay on the right part of the picture.

    python -m studio.depth films/tianmu [--only A05 ...] [--force]
"""
import argparse

import numpy as np
from PIL import Image

from . import load_film, models_dir, work_dir

MASKS = {
    "sky": "sky and clouds",
    "water": "water surface",
    "person": "a person",
    "falls": "a waterfall",
}


def run(film, only=None, force=False):
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation, CLIPSegForImageSegmentation, CLIPSegProcessor

    wd = work_dir(film.SLUG)
    out = wd / "depth"
    out.mkdir(parents=True, exist_ok=True)
    md = models_dir()
    dp = AutoImageProcessor.from_pretrained(md / "depth-small")
    dm = AutoModelForDepthEstimation.from_pretrained(md / "depth-small").eval()
    cp = cm = None
    if (md / "clipseg").exists():
        cp = CLIPSegProcessor.from_pretrained(md / "clipseg")
        cm = CLIPSegForImageSegmentation.from_pretrained(md / "clipseg").eval()
    stills = sorted(p for p in (wd / "stills").glob("*.png") if not p.stem.startswith("REF") and not p.stem.endswith("_fix"))
    for p in stills:
        if only and p.stem not in only:
            continue
        dst = out / f"{p.stem}.npz"
        if dst.exists() and not force:
            continue
        img = Image.open(p).convert("RGB")
        with torch.no_grad():
            d = dm(**dp(images=img, return_tensors="pt")).predicted_depth[0].numpy()
        lo, hi = np.percentile(d, [0.5, 99.5])
        d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)  # 0 far .. 1 near
        d = np.asarray(Image.fromarray((d * 65535).astype(np.uint16)).resize((img.width // 2, img.height // 2), Image.BICUBIC), np.float32) / 65535
        res = {"depth": d.astype(np.float16)}
        if cm is not None:
            names = list(MASKS)
            with torch.no_grad():
                logits = cm(**cp(text=[MASKS[n] for n in names], images=[img] * len(names), padding=True, return_tensors="pt")).logits
            for n, lg in zip(names, torch.sigmoid(logits).numpy()):
                m = np.asarray(Image.fromarray((lg * 255).astype(np.uint8)).resize((img.width // 4, img.height // 4), Image.BICUBIC), np.float32) / 255
                res[n] = np.clip((m - 0.25) / 0.4, 0, 1).astype(np.float16)
        np.savez_compressed(dst, **res)
        print(p.stem, "depth", d.shape, {k: round(float(v.astype(np.float32).mean()), 3) for k, v in res.items()}, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    import torch
    torch.set_num_threads(2)
    run(load_film(a.film), a.only, a.force)


if __name__ == "__main__":
    main()
