"""Round 7 lip-sync test of the owner's idea (keep Omni's own timing, give the line Li Bai's voice): convert the
voice of Omni's own reading of P08 to the narration voice with fal-ai/chatterbox/speech-to-speech.

    python3 vc_try.py <source.wav> <target_voice.wav> <out.wav>
"""
import base64, json, sys, time, urllib.request
src, tgt, out = sys.argv[1:4]
uri = lambda p: "data:audio/wav;base64," + base64.b64encode(open(p, "rb").read()).decode()
M = "https://queue.fal.run/fal-ai/chatterbox/speech-to-speech"
def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    return json.loads(urllib.request.urlopen(req, timeout=120).read())
job = call(M, {"source_audio_url": uri(src), "target_voice_audio_url": uri(tgt)})
print("request", job.get("request_id"))
for _ in range(120):
    st = call(job["status_url"])
    if st.get("status") == "COMPLETED":
        break
    time.sleep(3)
res = call(job["response_url"])
print(json.dumps(res)[:400])
a = res.get("audio") or {}
url = a.get("url") if isinstance(a, dict) else a
urllib.request.urlretrieve(url, out)
json.dump({"model": "fal-ai/chatterbox/speech-to-speech", "request_id": job.get("request_id"), "result": res},
          open(out + ".json", "w"), indent=1)
print("saved", out)
