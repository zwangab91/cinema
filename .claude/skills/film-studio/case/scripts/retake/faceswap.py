"""Put the new Li Bai's face into an original (v14) frame and change nothing else.

    python3 faceswap.py <method nb3|gpt> <out dir> <SID:face_index> ...

For each frame: a square around his face is cut out and enlarged, an image model swaps the face in that crop (the
portrait sheet's faces as the second picture), the crop's overall colour is matched back to the original's, and
only the pixels the model changed near his head are pasted back, with a soft edge. Everything else in the frame is
the original's own pixels. Writes <out>/<SID>.png, <out>/<SID>.crop.png (the model's crop) and <out>/<SID>.json.
Keys are put on by the environment's proxy (the ones in the environment here are placeholders).
"""
import base64
import io
import json
import os
import sys
import time
import urllib.request

import cv2
import numpy as np
from PIL import Image

V14 = "/tmp/claude-0/s/793216429093/scratchpad/compare/history/full/gpt26_v14/stills/"
REF = "/dev/shm/rt/work/tianmu/stills/REF_libai.png"
FACES = "/dev/shm/rt/fs/faces_v14_id.json"
SIDE = 1024

PROMPT = ("Image 1 is a frame from a film. Replace only the face of {who} in Image 1 with the face of the man in "
          "Image 2: his facial structure, a full, rounded face with a broad nose, narrow almond-shaped eyes with lifted "
          "outer corners under level brows, fine lines at the eyes, and his long drooping black moustache hanging from "
          "the corners of his mouth and thin wispy black goatee. He is about 44. Keep his expression, mouth shape, "
          "gaze and head angle exactly as in Image 1. Keep everything else in Image 1 exactly as it is: his hair and "
          "topknot or headwear, ears, neck, clothing, hands, every other person, the background, the framing, the "
          "lighting, the colour and the film grain. Do not add Image 2's black hat. Light the new face with the same "
          "light and colour as the original face, so it belongs in the frame. Output the full edited Image 1.")


HEAD_PROMPT = ("Image 1 is a frame from a film. Change only the head of {who}: give him the face of the man in Image 2 "
               "(a full, rounded face with a broad nose, narrow almond-shaped eyes with lifted outer corners under level "
               "brows, fine lines at the eyes, about 44, his long drooping black moustache hanging from the corners of "
               "his mouth and his thin wispy black goatee), and replace his bare topknot and hairpin with the headwear of "
               "Image 2: a black soft gauze futou cap with two long soft black tails hanging down behind his head. Keep "
               "his expression, mouth shape, gaze and head angle exactly as in Image 1, the cap seen from the same angle "
               "as his head. Keep everything else in Image 1 exactly as it is: his robe, collar, sash, hands, every other "
               "person, the background, the framing, the lighting, the colour and the film grain. Light the new face and "
               "cap with the same light and colour as Image 1, so they belong in the frame. Output the full edited Image 1.")


def b64(img: Image.Image, fmt="PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, fmt)
    return base64.b64encode(buf.getvalue()).decode()


def face_ref() -> Image.Image:
    """The front and three-quarter heads of the portrait sheet, side by side."""
    sheet = Image.open(REF).convert("RGB")
    return sheet.crop((0, 90, 530, 620))


def post(url, body, headers, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def edit_nb3(crop: Image.Image, ref: Image.Image, prompt: str) -> Image.Image:
    parts = [{"text": "Image 1:"}, {"inlineData": {"mimeType": "image/png", "data": b64(crop)}},
             {"text": "Image 2:"}, {"inlineData": {"mimeType": "image/png", "data": b64(ref)}},
             {"text": prompt}]
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": "1:1", "imageSize": "1K"}}}
    out = post("https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-3:generateContent", body,
               {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for cand in out.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            blob = part.get("inlineData") or part.get("inline_data")
            if blob:
                return Image.open(io.BytesIO(base64.b64decode(blob["data"]))).convert("RGB"), out.get("usageMetadata")
    raise RuntimeError("no picture: " + json.dumps(out)[:800])


def edit_gpt(crop: Image.Image, ref: Image.Image, prompt: str) -> Image.Image:
    auth = {"Authorization": f"Key {os.environ['FAL_KEY']}", "Accept": "application/json"}
    body = {"prompt": prompt, "image_urls": ["data:image/png;base64," + b64(crop), "data:image/png;base64," + b64(ref)],
            "image_size": {"width": SIDE, "height": SIDE}, "quality": "high", "output_format": "png", "num_images": 1}
    ticket = post("https://queue.fal.run/openai/gpt-image-2.6/sunburst/edit", body, auth)
    for _ in range(120):
        if get(ticket["status_url"], auth).get("status") == "COMPLETED":
            break
        time.sleep(5)
    res = get(ticket["response_url"], auth)
    url = res["images"][0]["url"]
    with urllib.request.urlopen(url, timeout=300) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGB"), {"request_id": ticket.get("request_id")}


def box_for(frame_wh, face):
    W, H = frame_wh
    x, y, w, h = face
    side = int(min(H, W, max(5 * max(w, h), 300)))
    cx, cy = x + w / 2, y + h * 0.6                       # room for the cap above and the beard below
    left = int(min(max(cx - side / 2, 0), W - side))
    top = int(min(max(cy - side / 2, 0), H - side))
    return left, top, side


def paste_back(orig: np.ndarray, edited: np.ndarray, face_in_crop, head=False):
    """Match the edit's overall colour to the original's where it should be unchanged, then keep only what changed
    near his head, feathered."""
    s = orig.shape[0]
    x, y, w, h = face_in_crop
    region = np.zeros((s, s), np.uint8)
    if head:                                                   # the cap above and its tails behind the head, too
        cv2.ellipse(region, (int(x + w / 2), int(y + h * 0.5)), (int(w * 2.6), int(h * 2.0)), 0, 0, 360, 255, -1)
    else:
        cv2.ellipse(region, (int(x + w / 2), int(y + h * 0.85)), (int(w * 1.0), int(h * 1.45)), 0, 0, 360, 255, -1)
    lab_o = cv2.cvtColor(orig, cv2.COLOR_RGB2LAB).astype(np.float32)
    lab_e = cv2.cvtColor(edited, cv2.COLOR_RGB2LAB).astype(np.float32)
    outside = region == 0
    for c in range(3):                                         # undo any colour cast the model put on the whole crop
        mo, so = lab_o[..., c][outside].mean(), lab_o[..., c][outside].std() + 1e-3
        me, se = lab_e[..., c][outside].mean(), lab_e[..., c][outside].std() + 1e-3
        lab_e[..., c] = (lab_e[..., c] - me) * (so / se) + mo
    lab_e = np.clip(lab_e, 0, 255)
    matched = cv2.cvtColor(lab_e.astype(np.uint8), cv2.COLOR_LAB2RGB)
    diff = np.abs(lab_e - lab_o).sum(axis=2)
    diff = cv2.GaussianBlur(diff, (0, 0), max(2, s / 300))
    changed = (diff > 18).astype(np.uint8) * 255
    changed = cv2.bitwise_and(changed, region)
    k = max(3, int(w * 0.12)) | 1
    changed = cv2.morphologyEx(changed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k * 3, k * 3)))
    changed = cv2.dilate(changed, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    # the face itself always comes from the edit
    cv2.ellipse(changed, (int(x + w / 2), int(y + h / 2)), (int(w * 0.55), int(h * 0.62)), 0, 0, 360, 255, -1)
    alpha = cv2.GaussianBlur(changed.astype(np.float32) / 255, (0, 0), max(2.0, w * 0.06))[..., None]
    out = matched.astype(np.float32) * alpha + orig.astype(np.float32) * (1 - alpha)
    return np.clip(out, 0, 255).astype(np.uint8), float(alpha.mean())


def main(method, outdir, items):
    os.makedirs(outdir, exist_ok=True)
    faces = json.load(open(FACES))
    ref = face_ref()
    for item in items:
        sid, idx, who = (item.split(":", 2) + ["the man"])[:3] if item.count(":") >= 2 else (*item.split(":"), "the man in the off-white robe")
        idx = int(idx)
        face = faces[sid][idx][0]
        frame = Image.open(V14 + sid + ".png").convert("RGB")
        left, top, side = box_for(frame.size, face)
        crop = frame.crop((left, top, left + side, top + side))
        big = crop.resize((SIDE, SIDE), Image.LANCZOS)
        t0 = time.time()
        head = method.endswith("+head")
        edited, usage = (edit_nb3 if method.startswith("nb3") else edit_gpt)(big, ref, (HEAD_PROMPT if head else PROMPT).format(who=who))
        edited.save(os.path.join(outdir, sid + ".crop.png"))
        small = np.array(edited.resize((side, side), Image.LANCZOS))
        fx, fy, fw, fh = face
        merged, share = paste_back(np.array(crop), small, (fx - left, fy - top, fw, fh), head)
        out = frame.copy()
        out.paste(Image.fromarray(merged), (left, top))
        out.save(os.path.join(outdir, sid + ".png"))
        json.dump({"sid": sid, "face": face, "box": [left, top, side], "method": method, "who": who, "share": share,
                   "seconds": round(time.time() - t0, 1), "usage": usage}, open(os.path.join(outdir, sid + ".json"), "w"))
        print(sid, method, "box", (left, top, side), "pasted %.3f" % share, flush=True)


def recompose(outdir, sids):
    """Paste a saved model crop back again (after a change to the mask), with no new request."""
    for sid in sids:
        j = json.load(open(os.path.join(outdir, sid + ".json")))
        left, top, side = j["box"]
        frame = Image.open(V14 + sid + ".png").convert("RGB")
        crop = frame.crop((left, top, left + side, top + side))
        small = np.array(Image.open(os.path.join(outdir, sid + ".crop.png")).convert("RGB").resize((side, side), Image.LANCZOS))
        fx, fy, fw, fh = j["face"]
        merged, share = paste_back(np.array(crop), small, (fx - left, fy - top, fw, fh), j["method"].endswith("+head"))
        frame.paste(Image.fromarray(merged), (left, top))
        frame.save(os.path.join(outdir, sid + ".png"))
        print(sid, "recomposed", "%.3f" % share)


if __name__ == "__main__":
    if sys.argv[1] == "recompose":
        recompose(sys.argv[2], sys.argv[3:])
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3:])
