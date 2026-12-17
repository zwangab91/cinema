"""Restore detail in a soft clip with a fal video upscaler, keeping its picture and motion as they are.

    python3 upscale.py <clip.mp4> <endpoint> '<json args>' <out.mp4>

Endpoints tried in round 7: fal-ai/seedvr/upscale/video (SeedVR2), fal-ai/flashvsr/upscale/video (FlashVSR),
fal-ai/topaz/upscale/video (Topaz). The clip goes to fal as a data URI; the key is put on the request by the
environment's proxy (FAL_KEY here is a placeholder). Prints the ticket and the result; writes the upscaled clip.
"""
import base64
import json
import os
import sys
import time
import urllib.request


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Key {os.environ['FAL_KEY']}", "Content-Type": "application/json",
                                          "Accept": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def main(clip, endpoint, args, out):
    body = {"video_url": "data:video/mp4;base64," + base64.b64encode(open(clip, "rb").read()).decode()}
    body.update(json.loads(args))
    ticket = call(f"https://queue.fal.run/{endpoint}", body)
    print(json.dumps({"endpoint": endpoint, "args": json.loads(args),
                      **{k: ticket.get(k) for k in ("request_id", "status_url", "response_url")}}), flush=True)
    for _ in range(360):
        status = call(ticket["status_url"])
        if status.get("status") == "COMPLETED":
            break
        time.sleep(10)
    else:
        sys.exit("not finished after an hour; ticket above")
    result = call(ticket["response_url"])
    urllib.request.urlretrieve(result["video"]["url"], out)
    print(json.dumps({"out": out, "result": {k: v for k, v in result.items() if k != "video"},
                      "video": {k: v for k, v in result["video"].items() if k != "url"}}), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
