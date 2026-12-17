"""Gemini as a second pair of ears and eyes: one audio, video or image file and a question, a JSON answer back.

Catches nothing by itself: its ask() is what the Gemini checks (clipcheck, mix_check, music_check, take_ears,
cue_ears, stem_check, tone_check) call. Every answer is a hint to be confirmed with frames or a measurement, never a
verdict. Dead end as a lip-sync judge.

How: audio is sent as a 128 kb/s MP3; video as it is, or re-encoded at `width` px, crf 26, if over 18 MB; temperature
0.2; JSON answer unless --text. `fps` sets how many frames a second Gemini looks at (its default is 1, too few to tell
motion from morphing: use 6 for clips). The request goes through studio.providers.Gemini, which reads GEMINI_API_KEY
(a placeholder where a proxy adds the key) and sends the key only to Gemini's own host. Paid: Gemini tokens.

Inputs:  a file (wav, flac, mp3, m4a, mp4, png) and a question (text, or a file holding it).
Outputs: the answer on stdout; the usage (tokens) on stderr.

Run:     PYTHONPATH=. python -m eval_utils.ears work/tianmu/mix/music.wav "Which instruments do you hear?" --text

Status on Tianmu: used during the film by every Gemini check. Hints only.
Pass bar: none (Gemini watches and listens have no bar); see the playbook's checks.md
(.claude/skills/film-studio/checks.md) and the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars".
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile


def media(path, tmp, width=854):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".wav", ".flac", ".mp3", ".m4a"):
        out = os.path.join(tmp, "a.mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-b:a", "128k", out], check=True)
        return "audio/mp3", out
    if os.path.getsize(path) > 18e6:
        out = os.path.join(tmp, "v.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-vf", f"scale={width}:-2", "-c:v", "libx264", "-crf", "26",
                        "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", out], check=True)
        return "video/mp4", out
    return ("video/mp4" if ext == ".mp4" else "image/png"), path


def ask(path, question, model="gemini-pro-latest", want_json=True, fps=None, width=854):
    """fps: how many frames a second Gemini looks at (its default is 1, too few to tell motion from morphing)."""
    from studio.providers import Gemini
    with tempfile.TemporaryDirectory() as tmp:
        mime, f = media(path, tmp, width)
        data = base64.b64encode(open(f, "rb").read()).decode()
    part = {"inlineData": {"mimeType": mime, "data": data}}
    if fps and mime.startswith("video"):
        part["videoMetadata"] = {"fps": fps}
    body = {"contents": [{"role": "user", "parts": [part, {"text": question}]}],
            "generationConfig": {"temperature": 0.2, **({"responseMimeType": "application/json"} if want_json else {})}}
    d = Gemini().post(f"/v1beta/models/{model}:generateContent", body, timeout=600).json()
    text = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    return text, d.get("usageMetadata", {})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file")
    ap.add_argument("question", help="the question, or a file holding it")
    ap.add_argument("--model", default="gemini-pro-latest")
    ap.add_argument("--text", action="store_true", help="answer in prose, not JSON")
    ap.add_argument("--fps", type=float, help="frames a second Gemini looks at, for a video (default: Gemini's 1)")
    ap.add_argument("--width", type=int, default=854, help="width of a re-encoded video over 18 MB")
    a = ap.parse_args()
    q = open(a.question).read() if os.path.exists(a.question) else a.question
    text, usage = ask(a.file, q, a.model, not a.text, a.fps, a.width)
    print(text)
    print(json.dumps({"usage": usage}), file=sys.stderr)
