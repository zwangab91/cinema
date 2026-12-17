"""Two new versions of the fairyland chapter (D01-D09), both with the dream look of the lead.

    python3 dream_versions.py regen <out dir> <SID> ...   the original (v14) prompt, word for word, regenerated;
                                                          where Li Bai is in it, his description is the dream look and
                                                          the dream sheet is the reference
    python3 dream_versions.py edit <out dir> <SID> ...    the original frame itself, edited: only Li Bai changes

Same model, size and quality as the original (GPT Image 2.6 on fal, high).
"""
import base64
import json
import os
import sys
import time
import urllib.request

V14 = "/tmp/claude-0/s/793216429093/scratchpad/compare/history/full/gpt26_v14/"
SHEET = "/dev/shm/rt/work/tianmu/stills/REF_libai_dream.png"
RETAKE = "/dev/shm/rt/film/tianmu/retake.json"
OLD_LIBAI = ("Li Bai, a lean 45-year-old Chinese man of the Tang dynasty with high cheekbones and bright, lively eyes, "
             "black hair tied in a topknot with a wooden hairpin and a few loose strands, a thin mustache and a long, thin, "
             "wispy black goatee reaching his chest, wearing a layered Tang dynasty scholar's robe of off-white silk with a "
             "crossed collar, very wide flowing sleeves and a pale grey-blue sash")
FUTOU = "he wears a black soft gauze futou with two long soft tails hanging behind, a plain off-white round-collared Tang robe"
KNOT = ("he is bareheaded, his own black hair combed up and tied in a compact topknot on the crown of his head, held by a plain "
        "wooden hairpin pushed through it sideways, with a few loose strands at the temples; he wears a plain off-white "
        "round-collared Tang robe with very wide flowing sleeves")
FAR = ("Li Bai, a Chinese poet of about 44, bareheaded with his black hair in a topknot held by a wooden hairpin, in a plain "
       "off-white round-collared Tang robe with wide sleeves and a narrow black belt,")
REF_LEAD = "The man in this scene is the same man as in the reference image, with the same face, hair, beard and robe."
OTHERS = " Every other figure in the scene is a different person who looks nothing like him."
LEAD = "The frame shows only the figures described here and no one else."

WHO = {"D01": "the small figure of the poet standing at the edge of the stone ledge",
       "D03": "the man walking across the bridge",
       "D09": "Li Bai, the man in the centre raising the jade cup"}
EDIT = ("Image 1 is a frame from a film. Change only {who}: make him the man of Image 2, the character reference sheet: the same "
        "face, the same long drooping moustache and thin wispy goatee, and the same hair: no cap, his own black hair, a little grey "
        "at the temples, tied in a compact topknot on the crown held by a plain wooden hairpin pushed through it sideways. Give him "
        "the same clothes as Image 2: a plain off-white round-collared Tang robe (a round neckline closing at the right shoulder, "
        "no crossed collar) with a narrow black leather belt in place of the sash. Keep his pose, gesture, expression, the way he "
        "faces, his size and his place in the frame exactly as in Image 1, with the same wide flowing sleeves moving in the same "
        "way. Everything else stays exactly as it is in Image 1: every other figure, the sky, the clouds, the architecture, the "
        "light, the colours, the grain and the composition. Image 2 is only a reference for this one man: do not copy its grey "
        "background, its studio light or its four views into the frame.")


def original(sid):
    acc = json.load(open(V14 + "journal/accepted.json"))
    att = json.load(open(V14 + "journal/attempts.json"))
    return att[acc["image:" + sid]["attempt_id"]]["request"]["prompt"]


def dream_prompt(sid):
    """The original prompt; Li Bai, where he is in it, in the dream look. None when he is not in it."""
    p = original(sid)
    new = json.load(open(RETAKE))["LIBAI"].split("; his expression")[0]
    assert FUTOU in new, "the lead's description changed"
    new = new.replace(FUTOU, KNOT)
    if OLD_LIBAI in p:
        p = p.replace(OLD_LIBAI, new)
    elif "a poet in white robes" in p:
        p = p.replace("a poet in white robes", FAR, 1)
    else:
        return None
    if REF_LEAD not in p:
        p = p.replace(LEAD, LEAD + " " + REF_LEAD, 1)
    if sid == "D09":
        p = p.replace(REF_LEAD, REF_LEAD + OTHERS, 1)
    return p


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json",
                                          "Accept": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def data_url(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()


def run(endpoint, body):
    ticket = call("https://queue.fal.run/openai/gpt-image-2.6/sunburst/" + endpoint, body)
    for _ in range(180):
        st = call(ticket["status_url"]).get("status")
        if st == "COMPLETED":
            break
        time.sleep(5)
    res = call(ticket["response_url"])
    return ticket.get("request_id"), res["images"][0]["url"]


def main(mode, outdir, sids):
    os.makedirs(outdir, exist_ok=True)
    sheet = data_url(SHEET)
    base = {"image_size": {"width": 1344, "height": 768}, "quality": "high", "output_format": "png", "num_images": 1}
    for sid in sids:
        if mode == "regen":
            p = dream_prompt(sid)
            if p is None:
                p = original(sid)
                endpoint, body = "text-to-image", dict(base, prompt=p)
            else:
                endpoint, body = "edit", dict(base, prompt=p, image_urls=[sheet])
        else:
            p = EDIT.format(who=WHO[sid])
            if sid == "D09":
                p = p.replace("every other figure,", "every other figure with its own face, looking nothing like him,")
            endpoint, body = "edit", dict(base, prompt=p, image_urls=[data_url(V14 + "stills/" + sid + ".png"), sheet])
        try:
            rid, url = run(endpoint, body)
        except Exception as e:  # one failure does not stop the rest
            print(sid, "failed", repr(e)[:300], flush=True)
            continue
        urllib.request.urlretrieve(url, os.path.join(outdir, sid + ".png"))
        json.dump({"sid": sid, "mode": mode, "endpoint": endpoint, "prompt": p, "request_id": rid},
                  open(os.path.join(outdir, sid + ".json"), "w"), ensure_ascii=False, indent=1)
        print(sid, "done", endpoint, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
