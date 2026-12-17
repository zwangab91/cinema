"""Round 7: new takes of one poem unit in the film's narration voice (Gemini TTS, voice Charon, the unit's delivery
from film.DELIVERY), optionally with a pronunciation note added to the delivery. Takes are kept, never overwritten.

    python3 revoice.py UNIT TAKES [--note "..."] [--text "..."] [--tag a]
        -> /dev/shm/rt/revoice/u<UNIT>_<tag><k>.wav (24 kHz mono) and a line per take in revoice.jsonl (usage, cost)
"""
import argparse, base64, io, json, os, re, sys, time, urllib.request, wave

sys.path.insert(0, "/home/user/cinema")
OUT = "/dev/shm/rt/revoice"
MODEL, VOICE = "gemini-3.8-flash-tts", "Charon"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def film_bits(unit):
    import importlib.util
    spec = importlib.util.spec_from_file_location("film", "/home/user/cinema/films/tianmu/film.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    parts = dict(m.POEM)[unit]
    return "".join(p[3] for p in parts), m.DELIVERY.get(unit, m.DELIVERY["default"])


def say(text, style):
    body = {"contents": [{"role": "user", "parts": [{"text": text, "speechMetadata": {"style": style}}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read())
    part = next(p for p in d["candidates"][0]["content"]["parts"] if "inlineData" in p)
    mime, raw = part["inlineData"]["mimeType"], base64.b64decode(part["inlineData"]["data"])
    if not raw.startswith(b"RIFF"):
        rate = int(re.search(r"rate=(\d+)", mime).group(1))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(raw)
        raw = buf.getvalue()
    return raw, d.get("usageMetadata", {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("unit", type=int); ap.add_argument("takes", type=int)
    ap.add_argument("--note", default=""); ap.add_argument("--text", default=None); ap.add_argument("--tag", default="r7_")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    text, style = film_bits(a.unit)
    text = a.text or text
    style = style + a.note
    for k in range(a.takes):
        path = f"{OUT}/u{a.unit:02d}_{a.tag}{k}.wav"
        if os.path.exists(path):
            print("exists", path); continue
        raw, usage = say(text, style)
        open(path, "wb").write(raw)
        out_tok = sum(x.get("tokenCount", 0) for x in usage.get("candidatesTokensDetails", []))
        cost = usage.get("promptTokenCount", 0) * 0.5e-6 + out_tok * 9e-6   # the price the studio journal recorded for this model
        rec = dict(take=os.path.basename(path), unit=a.unit, text=text, style=style, voice=VOICE, model=MODEL,
                   usage=usage, usd=round(cost, 6), at=time.strftime("%Y-%m-%d %H:%M:%S"))
        open(f"{OUT}/revoice.jsonl", "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(path, round(cost, 5), usage.get("candidatesTokenCount"))


if __name__ == "__main__":
    main()
