"""The whole-cut audit's recitation checks: each spoken line transcribed (Whisper) and compared with the script, and
each caption checked against the voice timing.

Catches: a misread, missing or extra character in a recited line (character error rate against the script, or against
its respelled TTS text); a caption that starts late, ends early or does not match its line. Whisper hears homophones
as right and cannot hear tones: pinyin_check.py adds tones to what this writes. studio/voicecheck.py does the same
comparison per take when the voice is made; this is the audit's check on the cut's lines.

How: (1) Whisper (<CINEMA_MODELS>/whisper-turbo, fp32 on CPU) transcribes each line of timeline.json "vo" in Chinese;
Traditional output is converted to Simplified when opencc is installed; CER = edit distance over Han characters,
the smaller of the CER against the script text and against its TTS respelling. (2) For each line, the caption with the
most shared characters (nearest in time on a tie) gives starts_late = caption start - voice start, ends_early = voice
end - caption end, and whether its text matches. Audit 1 had a third part, music era by CLAP: it is music_era.py.

Inputs:  the film (film.py: POEM, DIALOGUE), the work folder's timeline.json and the voice files it names;
         the Whisper model (--whisper, default <CINEMA_MODELS>/whisper-turbo, about 1.6 GB).
Outputs: <out> (default <work>/checks/audit/audio.json): {transcripts: [{id, shot, t, script, heard, cer}],
         captions: [{id, voice, caption, caption_text, starts_late, ends_early, text_matches}]}; one line per line.

Run:     PYTHONPATH=. python -m eval_utils.audio --film films/tianmu --work work/tianmu [--only 5b 6a]

Status on Tianmu: used during the film (audit 1, and its captions and transcripts fed the reviewers). This is audit 1's
version (the only one), from the bucket's review record (experiments/tianmu_retake_review@1, audit/), without its CLAP
part. Needs the Whisper model on disk (it is not fetched); when eval_utils was made it was checked with --help only.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md, "Recitation"); Tianmu's numbers are in the
case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Recitation") and "Recitation".
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

import numpy as np

import studio
from eval_utils._common import REPO, checks_dir, default_work, models_dir

strip = lambda s: re.sub(r"[^一-鿿]", "", unicodedata.normalize("NFKC", s))


def cer(a, b):
    a, b = strip(a), strip(b)
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[len(b)] / max(1, len(b))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--film", type=Path, default=REPO / "films" / "tianmu", help="the film folder (film.py)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the work folder: timeline.json and voice files")
    ap.add_argument("--whisper", help="the Whisper model folder (default <CINEMA_MODELS>/whisper-turbo)")
    ap.add_argument("--only", nargs="*", help="only these line ids")
    ap.add_argument("--out", type=Path, help="output (default <work>/checks/audit/audio.json)")
    a = ap.parse_args(argv)
    import soundfile as sf
    W = a.work
    f = studio.load_film(a.film)
    tl = json.load(open(W / "timeline.json"))
    vo = [v for v in tl["vo"] if not a.only or v["id"] in a.only]
    out_p = a.out or checks_dir(W) / "audit" / "audio.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out = {}
    text = {}
    for _, lines in f.POEM:
        for l in lines:
            text[l[0]] = (l[1], l[3] if len(l) > 3 else l[1])
    for k, v in f.DIALOGUE.items():
        text[k] = (v["text"], v["text"])
    # (1) transcripts
    import torch
    from transformers import pipeline
    from scipy.signal import resample_poly
    asr = pipeline("automatic-speech-recognition", model=a.whisper or str(models_dir() / "whisper-turbo"),
                   torch_dtype=torch.float32, device="cpu")
    rows = []
    for v in vo:
        x, sr = sf.read(f"{W}/{v['file']}", dtype="float32", always_2d=True)
        y = resample_poly(x.mean(1), 16000, sr) if sr != 16000 else x.mean(1)
        hyp = asr({"raw": y, "sampling_rate": 16000}, generate_kwargs={"language": "zh", "task": "transcribe"})["text"]
        ref, alt = text.get(v["id"], ("", ""))
        try:
            from opencc import OpenCC
            hyp_s = OpenCC("t2s").convert(hyp)
        except Exception:
            hyp_s = hyp
        rows.append(dict(id=v["id"], shot=v.get("shot"), t=round(v["t"], 2), script=ref, heard=hyp_s, cer=round(min(cer(hyp_s, ref), cer(hyp_s, alt)), 2)))
        print(rows[-1], flush=True)
    out["transcripts"] = rows
    # (2) captions against voice
    caps = [t for t in tl["titles"] if t["kind"] == "sub"]
    cap_rows = []
    for v in vo:
        ref = strip(text.get(v["id"], ("",))[0])
        best = max(caps, key=lambda c: len(set(strip(c["args"][0])) & set(ref)) - abs(c["t0"] - v["t"]) * 0.01, default=None)
        if best is None:
            continue
        s0, s1 = v["t"], v["t"] + v["dur"]
        cap_rows.append(dict(id=v["id"], voice=[round(s0, 2), round(s1, 2)], caption=[round(best["t0"], 2), round(best["t1"], 2)],
                             caption_text=best["args"][0], starts_late=round(best["t0"] - s0, 2), ends_early=round(s1 - best["t1"], 2),
                             text_matches=strip(best["args"][0]) == ref))
    out["captions"] = cap_rows
    json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1)
    print("TRANSCRIPTS DONE", flush=True)


if __name__ == "__main__":
    main()
