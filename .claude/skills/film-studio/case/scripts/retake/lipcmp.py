"""Round 7 lip-sync comparison for the two speaking shots, P07 (the friend) and P08 (Li Bai).

The owner: "Visual flaw: The lipsync is still far from realistic", then "We can have 3 versions: Gemini Omni 1.2
Flash, Seedance 2.5, OmniHuman."

What exists: Seedance 2.5 reference-to-video, made with the line as a timed audio guide (@Audio1), then LatentSync on
fal over its 720p frames. This script makes the others:

  omni       Gemini Omni 1.2 Flash from the key frame. It takes no voice recording, so it speaks the line itself, in
             its own voice; the mouth follows that voice. Its sound is kept.
  omnihuman  OmniHuman 1.5 (fal-ai/bytedance/omnihuman/v1.5) from the key frame and the timed line: the same track
             the clip is cut to. For P07 a box mask over the friend says who speaks.
  sync3      sync-3 (fal-ai/sync-lipsync/v3) over the Seedance take as it came (before LatentSync), with the timed line.

    python3 lipcmp.py track            # the timed tracks
    python3 lipcmp.py submit <engine> <shot>
    python3 lipcmp.py collect          # waits for every open job, downloads, writes receipts

Everything is kept in OUT (receipts.json holds every request without media, every answer and cost basis).
"""
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user/cinema")
from studio.providers import Fal, Gemini, output_media  # noqa: E402

WORK = Path("/dev/shm/rt/work/tianmu")
OUT = Path("/dev/shm/rt/lipcmp")
RECEIPTS = OUT / "receipts.json"

SHOTS = {
    "P07": {"still": "stills/P07.png", "line": "voice/parts/friend.wav", "offset": 1.583, "seconds": 11.5,
            "seedance": "journal/media/video-P07.8299ba36794ba6a5.mp4", "omni_seconds": 12,
            # box over the friend at the left (frame 1344x756): head, beard, hands; not the elder behind him
            "mask": (42, 14, 553, 756),
            "text": "太白兄，此去吴越，山高水远，何日再会？"},
    "P08": {"still": "stills/P08.png", "line": "voice/parts/libai_intro.wav", "offset": 2.208, "seconds": 9.583,
            "seedance": "journal/media/video-P08.f56ec82086fb6823.mp4", "omni_seconds": 10, "mask": None,
            "text": "诸君，且听我一梦。"},
}

OMNI_PROMPT = {
    "P07": ("Live-action, cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic lens, film "
            "grain. Over Li Bai's shoulder (his back to the camera, still; he never turns), his friend in dark blue, "
            "the thin long-faced man of about fifty at the left, holds his celadon bowl, leans a little toward Li Bai "
            "and, starting at about 1.5 seconds, says in Mandarin Chinese, slowly, sadly and gently, in a low, "
            "weathered male voice: \"太白兄，此去吴越，山高水远，何日再会？\" His lips, jaw and cheeks form every "
            "syllable naturally, with real teeth and tongue, small breaths between phrases. When he has finished he "
            "closes his mouth and waits, eyes on Li Bai. Only he speaks. Behind him the white-bearded elder slowly "
            "lowers his cup and the stout man in crimson listens, both silent with mouths closed; lantern light "
            "flickers on their faces. A single continuous take with no cuts. Camera: static. Sound: only his voice, "
            "crickets outside and the quiet pavilion; no music. No subtitles, no captions and no on-screen text of any kind."),
    "P08": ("Live-action, cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic lens, film "
            "grain. Close-up of Li Bai, about forty-four, holding the small celadon bowl in the lantern-lit pavilion. "
            "For the first two seconds he looks down into the wine, where the moon's reflection trembles; then he "
            "lifts his eyes to his friends just left of the camera and says quietly in Mandarin Chinese, in a deep, "
            "calm, slightly hoarse male voice, two words, a brief pause, then the rest: \"诸君，且听我一梦。\" His "
            "lips, jaw and cheeks form every syllable naturally, a small rueful half-smile. Then he is silent, mouth "
            "calmly closed. He keeps exactly the face, futou, long thin goatee and drooping moustache of the picture "
            "in every frame. A single continuous take with no cuts. Camera: static. Sound: only his voice, crickets "
            "and the quiet pavilion; no music. No subtitles, no captions and no on-screen text of any kind."),
}

OMNIHUMAN_PROMPT = {
    "P07": ("The thin man in dark blue at the left speaks gently and sadly to the man whose back is to the camera; "
            "small natural head and hand movements; the others stay silent. Static camera, lantern-lit night pavilion."),
    "P08": ("He looks down into the bowl, then lifts his eyes to his friends just left of the camera and speaks quietly "
            "with a small rueful half-smile; calm, small natural movements. Static camera, lantern-lit night pavilion."),
}


def load():
    return json.loads(RECEIPTS.read_text()) if RECEIPTS.exists() else {}


def save(data):
    RECEIPTS.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def track(shot):
    s = SHOTS[shot]
    out = OUT / f"{shot}_track.wav"
    if not out.exists():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", f"{s['seconds']:.3f}", "-i",
                        "anullsrc=r=48000:cl=mono", "-i", str(WORK / s["line"]), "-filter_complex",
                        f"[1]aresample=48000,adelay={int(round(s['offset'] * 1000))}[l];[0][l]amix=inputs=2:normalize=0,"
                        f"atrim=0:{s['seconds']:.3f}", "-ac", "1", "-ar", "48000", str(out)], check=True)
    return out


def mask(shot):
    box = SHOTS[shot]["mask"]
    if not box:
        return None
    from PIL import Image, ImageDraw
    out = OUT / f"{shot}_mask.png"
    im = Image.new("L", (1344, 756), 0)
    ImageDraw.Draw(im).rectangle(box, fill=255)
    im.save(out)
    return out


def uri(path, mime):
    return f"data:{mime};base64,{base64.b64encode(Path(path).read_bytes()).decode()}"


def hosted(fal, path, kind):
    """A public fal address for a local file (sync-3 fetches its inputs itself and takes no data URI): run through
    fal's own ffmpeg tools, which do take one. Audio: loudnorm (the level changes, the timing does not)."""
    if kind == "audio":
        ticket = fal.ticket(fal.submit("fal-ai/ffmpeg-api/loudnorm", {"audio_url": uri(path, "audio/wav")}))
        key = "audio"
    else:
        ticket = fal.ticket(fal.submit("fal-ai/ffmpeg-api/merge-audio-video",
                                       {"video_url": uri(path, "video/mp4"),
                                        "audio_url": uri(OUT / f"{Path(path).name.split('.')[0][6:]}_track.wav", "audio/wav")}))
        key = "video"
    for _ in range(120):
        result = fal.wait(ticket)
        if result is not None:
            return result[key]["url"], ticket["request_id"]
        time.sleep(5)
    raise SystemExit("hosting did not finish")


def submit(engine, shot):
    s = SHOTS[shot]
    data = load()
    name = f"{engine}_{shot}" + (os.environ.get("TAKE") or "")
    if name in data and data[name].get("ticket") and not data[name].get("failed"):
        print(name, "already sent", data[name]["ticket"].get("request_id") or data[name]["ticket"].get("id"))
        return
    rec = {"engine": engine, "shot": shot, "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if engine == "omni":
        g = Gemini()
        raw = (WORK / s["still"]).read_bytes()
        body = {"model": "gemini-omni-1.2-flash",
                "input": [{"type": "image", "mime_type": "image/png", "data": base64.b64encode(raw).decode()},
                          {"type": "text", "text": OMNI_PROMPT[shot]}],
                "background": False, "store": True, "stream": False,
                "response_format": {"type": "video", "aspect_ratio": "16:9", "duration": f"{s['omni_seconds']}s",
                                    "resolution": "720p"}}
        rec["request"] = {**body, "input": [{"type": "image", "path": s["still"]}, body["input"][1]]}
        response = g.post("/v1beta/interactions", body, timeout=900)
        answer = response.json()
        block = output_media(answer, "video")
        rec["answer"] = {k: v for k, v in answer.items() if k not in ("outputs", "output", "input", "steps")}
        rec["ticket"] = {"id": answer.get("id")}
        if block:
            raw = base64.b64decode(block["data"]) if block.get("data") else g.fetch(block["uri"])
            out = OUT / f"{name}.mp4"
            out.write_bytes(raw)
            rec["out"] = str(out)
        data[name] = rec
        save(data)
        print(name, "done" if rec.get("out") else "no video in the answer", json.dumps(rec["answer"])[:400])
        return
    fal = Fal()
    if engine == "omnihuman":
        # OmniHuman fetches its audio itself and takes no data URI for it: the hosted copy of the same track
        hosted_audio = (data.get(f"sync3_{shot}", {}).get("hosting") or {}).get("audio") or hosted(fal, track(shot), "audio")
        rec["hosting"] = {"audio": list(hosted_audio)}
        body = {"image_url": uri(WORK / s["still"], "image/png"), "audio_url": hosted_audio[0],
                "prompt": OMNIHUMAN_PROMPT[shot], "resolution": "1080p", "turbo_mode": False}
        m = mask(shot)
        if m:
            body["mask_url"] = uri(m, "image/png")
        endpoint = "fal-ai/bytedance/omnihuman/v1.5"
    elif engine == "sync3":
        video, vjob = hosted(fal, WORK / s["seedance"], "video")
        audio, ajob = hosted(fal, track(shot), "audio")
        rec["hosting"] = {"video": [video, vjob], "audio": [audio, ajob]}
        body = {"video_url": video, "audio_url": audio, "sync_mode": "cut_off"}
        endpoint = "fal-ai/sync-lipsync/v3"
    else:
        raise SystemExit("engine: omni, omnihuman or sync3")
    rec["endpoint"] = endpoint
    rec["request"] = {k: (v if not str(v).startswith("data:") else f"<data URI {len(v)} chars>") for k, v in body.items()}
    ticket = fal.ticket(fal.submit(endpoint, body))
    rec["ticket"] = {k: ticket.get(k) for k in ("request_id", "status_url", "response_url")}
    data[name] = rec
    save(data)
    print(name, "sent", ticket["request_id"])


def collect():
    fal = Fal()
    data = load()
    for name, rec in list(data.items()):
        if not isinstance(rec, dict) or rec.get("out") or rec["engine"] == "omni":
            continue
        if rec.get("failed"):
            continue
        for _ in range(240):
            try:
                result = fal.wait(rec["ticket"])
            except Exception as e:       # kept as it happened; the shot can be sent again
                rec["failed"] = str(e)[:600]
                data.setdefault("_failed", []).append({**rec})
                save(data)
                print(name, "failed", rec["failed"][:200])
                result = None
                break
            if result is not None:
                break
            time.sleep(10)
        else:
            print(name, "still running")
            continue
        if result is None:
            continue
        raw, kind = fal.download(result["video"]["url"])
        out = OUT / f"{name}.mp4"
        out.write_bytes(raw)
        rec["out"] = str(out)
        rec["answer"] = {k: v for k, v in result.items() if k != "video"}
        rec["done_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        save(data)
        print(name, "saved", out, rec["answer"])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "track":
        for shot in SHOTS:
            print(track(shot))
    elif sys.argv[1] == "submit":
        submit(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "collect":
        collect()
