"""Regenerate an original (v14) frame from its own prompt, with the new Li Bai portrait as the reference.

    python3 regen.py <out dir> <SID> ...

The prompt is the original frame's, word for word, except that the old description of Li Bai is replaced by the new
one (without its fixed expression: each shot gives his own) and the reference sentence is added where the original
had no reference. Same model and size as the original (GPT Image 2.6 edit on fal, 1344x768, high).
"""
import base64
import json
import os
import sys
import time
import urllib.request

V14 = "/tmp/claude-0/s/793216429093/scratchpad/compare/history/full/gpt26_v14/"
REF = "/dev/shm/rt/work/tianmu/stills/REF_libai.png"
RETAKE = "/dev/shm/rt/film/tianmu/retake.json"
OLD_LIBAI = ("Li Bai, a lean 45-year-old Chinese man of the Tang dynasty with high cheekbones and bright, lively eyes, "
             "black hair tied in a topknot with a wooden hairpin and a few loose strands, a thin mustache and a long, thin, "
             "wispy black goatee reaching his chest, wearing a layered Tang dynasty scholar's robe of off-white silk with a "
             "crossed collar, very wide flowing sleeves and a pale grey-blue sash")
REF_LEAD = "The man in this scene is the same man as in the reference image, with the same face, hair, beard and robe."
OTHERS = " Every other figure in the scene is a different person who looks nothing like him."
FAR = ("Li Bai, a Chinese poet of about 44 in a plain off-white round-collared Tang robe and a black soft gauze futou "
       "with two long soft tails,")


def prompt_for(sid):
    acc = json.load(open(V14 + "journal/accepted.json"))
    att = json.load(open(V14 + "journal/attempts.json"))
    p = att[acc["image:" + sid]["attempt_id"]]["request"]["prompt"]
    new = json.load(open(RETAKE))["LIBAI"].split("; his expression")[0]
    if OLD_LIBAI in p:
        p = p.replace(OLD_LIBAI, new)
    elif "a poet in white robes" in p:
        p = p.replace("a poet in white robes", FAR, 1)
    else:
        raise SystemExit(f"{sid}: no description of Li Bai to replace")
    lead = "The frame shows only the figures described here and no one else."
    if REF_LEAD not in p:
        p = p.replace(lead, lead + " " + REF_LEAD, 1)
    if sid in ("D09",):
        p = p.replace(REF_LEAD, REF_LEAD + OTHERS, 1)
    return p


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json",
                                          "Accept": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def main(outdir, sids):
    os.makedirs(outdir, exist_ok=True)
    ref = "data:image/png;base64," + base64.b64encode(open(REF, "rb").read()).decode()
    for sid in sids:
        p = prompt_for(sid)
        body = {"prompt": p, "image_urls": [ref], "image_size": {"width": 1344, "height": 768}, "quality": "high",
                "output_format": "png", "num_images": 1}
        ticket = call("https://queue.fal.run/openai/gpt-image-2.6/sunburst/edit", body)
        for _ in range(120):
            if call(ticket["status_url"]).get("status") == "COMPLETED":
                break
            time.sleep(5)
        res = call(ticket["response_url"])
        urllib.request.urlretrieve(res["images"][0]["url"], os.path.join(outdir, sid + ".png"))
        json.dump({"sid": sid, "prompt": p, "request_id": ticket.get("request_id")}, open(os.path.join(outdir, sid + ".json"), "w"),
                  ensure_ascii=False, indent=1)
        print(sid, "done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
