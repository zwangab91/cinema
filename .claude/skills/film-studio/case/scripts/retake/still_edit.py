"""Edit one key frame in place with GPT Image 2.6 on fal (the same model, size and quality as the key frames):
only what the prompt names changes.

    python3 still_edit.py <SID> <input png> <prompt file> <out dir>

Writes <out dir>/<SID>_edit.png (as fal returned it), <SID>_edit.json (endpoint, prompt, input hash, fal request id)
and <SID>_final.png: centre-cropped from 1344x768 to the key frames' 1344x756 (6 rows off the top and the bottom,
no resampling).
"""
import hashlib
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from dream_versions import data_url, run  # noqa: E402  (the fal queue calls used for the fairyland edits)
from PIL import Image  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(sid, src, prompt_file, outdir):
    os.makedirs(outdir, exist_ok=True)
    prompt = open(prompt_file).read().strip()
    body = {"image_size": {"width": 1344, "height": 768}, "quality": "high", "output_format": "png", "num_images": 1,
            "prompt": prompt, "image_urls": [data_url(src)]}
    rid, url = run("edit", body)
    raw = os.path.join(outdir, f"{sid}_edit.png")
    urllib.request.urlretrieve(url, raw)
    im = Image.open(raw).convert("RGB")
    w, h = im.size
    top = (h - 756) // 2
    final = os.path.join(outdir, f"{sid}_final.png")
    im.crop((0, top, w, top + 756)).save(final)
    rec = {"sid": sid, "endpoint": "openai/gpt-image-2.6/sunburst/edit", "request_id": rid, "prompt": prompt,
           "input": src, "input_sha256": sha(src), "raw": raw, "raw_sha256": sha(raw), "raw_size": [w, h],
           "final": final, "final_sha256": sha(final), "crop": [0, top, w, top + 756]}
    json.dump(rec, open(os.path.join(outdir, f"{sid}_edit.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
