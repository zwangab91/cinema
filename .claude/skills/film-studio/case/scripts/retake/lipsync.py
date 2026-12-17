"""Lip-sync a finished clip to its recorded line on fal: LatentSync (fal-ai/latentsync) by default; LIPSYNC_ENDPOINT
picks another endpoint (Sync Lipsync 2 Pro, fal-ai/sync-lipsync/v2/pro, takes only public addresses, not data URIs).

    python3 lipsync.py <clip.mp4> <line.wav> <offset seconds in the clip> <out.mp4>

The line is laid at its place in a silent track the clip's own length, so the mouth moves only while the line is
heard; the clip and the track go to fal as data URIs. The key is put on the request by the environment's proxy
(FAL_KEY here is a placeholder). Prints the ticket and the cost basis; writes the synced clip.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ENDPOINT = os.environ.get("LIPSYNC_ENDPOINT", "fal-ai/latentsync")


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json",
                                          "Accept": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def data_uri(path, mime):
    return f"data:{mime};base64,{base64.b64encode(open(path, 'rb').read()).decode()}"


def main(clip, line, offset, out):
    offset = float(offset)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", clip]))
    with tempfile.TemporaryDirectory() as tmp:
        track = os.path.join(tmp, "track.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=mono",
                        "-i", line, "-filter_complex", f"[1]adelay={int(offset * 1000)}[l];[0][l]amix=inputs=2:normalize=0,atrim=0:{dur:.3f}",
                        "-ac", "1", "-ar", "48000", track], check=True)
        body = {"video_url": data_uri(clip, "video/mp4"), "audio_url": data_uri(track, "audio/wav")}
        if "sync-lipsync" in ENDPOINT:
            body["sync_mode"] = "cut_off"
        ticket = call(f"https://queue.fal.run/{ENDPOINT}", body)
        print(json.dumps({k: ticket.get(k) for k in ("request_id", "status_url", "response_url")}), flush=True)
        for _ in range(240):
            status = call(ticket["status_url"])
            if status.get("status") == "COMPLETED":
                break
            time.sleep(10)
        else:
            sys.exit("not finished after 40 minutes; ticket above")
        result = call(ticket["response_url"])
        url = result["video"]["url"]
        urllib.request.urlretrieve(url, out)
        print(json.dumps({"out": out, "seconds": dur, "result": {k: v for k, v in result.items() if k != "video"}}))


if __name__ == "__main__":
    main(*sys.argv[1:5])
