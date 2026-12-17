"""Music era by CLAP: each score cue scored against text labels (traditional Chinese, Western orchestra, piano, synth,
drum kit, choir, erhu, trailer brass, folk dance). ABANDONED on Tianmu: a dead end, kept for the record.

Catches (meant to): an anachronistic score. Why abandoned: CLAP "labels nearly everything 'erhu solo'" (the
music-tuned CLAP, laion/larger_clap_music_and_speech); its first run also crashed on `.norm` (fixed here, as audit 1
fixed it, by taking pooler_output). The instrument gate is AST (ast_tag.py); Gemini listening is for mood and fit only.

How: CLAP text features of the labels; for each cue, 10 s windows with a 5 s hop at 48 kHz, softmax(100 x cosine)
over the labels, averaged over the windows; the top 4 labels per cue.

Inputs:  score cue files (wav), or folders of them (M*.wav inside each); the CLAP model (--model, default
         <CINEMA_MODELS>/clap-music); the labels (Tianmu's below).
Outputs: --out JSON (default <work>/checks/audit/music_era.json): {"<folder>/<cue>": {label: p, ...}}, and one line
         per cue on stdout. With --merge-into audio.json, its "music_era" key is set there instead, as audit 1 did.

Run:     PYTHONPATH=. python -m eval_utils.music_era work/tianmu/score/M4.wav

Status on Tianmu: abandoned (audit 1's music_era.py, the fixed re-run of audio.py's CLAP part; from the bucket's review
record, experiments/tianmu_retake_review@1, audit/). Do not use it as a gate.
Pass bar: none; the score-instrument bar is AST's, in the playbook's checks.md (.claude/skills/film-studio/checks.md);
see the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Music instruments: AST (`ast_tag.py`); CLAP
abandoned".
"""
import argparse
import glob
import json
import os
from pathlib import Path

import numpy as np

from eval_utils._common import checks_dir, default_work, models_dir

# Tianmu's setting: the era labels audit 1 asked CLAP about.
TIANMU_LABELS = ["traditional Chinese music played on guqin, pipa, guzheng and bamboo flute", "Western symphony orchestra with violin and cello sections",
                 "solo piano", "synthesizer and electronic sounds", "modern drum kit and a pop beat", "a choir singing", "erhu solo",
                 "big cinematic epic trailer music with brass", "Chinese folk dance music, cheerful and fast"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("inputs", nargs="+", help="cue wavs, or folders holding M*.wav")
    ap.add_argument("--model", help="the CLAP model folder (default <CINEMA_MODELS>/clap-music)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default output)")
    ap.add_argument("--out", type=Path, help="output JSON (default <work>/checks/audit/music_era.json)")
    ap.add_argument("--merge-into", type=Path, help="an audio.json to add the results to under 'music_era'")
    a = ap.parse_args(argv)
    import soundfile as sf
    import torch
    from scipy.signal import resample_poly
    from transformers import ClapModel, ClapProcessor

    def vec(o):
        return o if torch.is_tensor(o) else o.pooler_output
    M = a.model or str(models_dir() / "clap-music")
    proc = ClapProcessor.from_pretrained(M); clap = ClapModel.from_pretrained(M).eval()
    labels = TIANMU_LABELS
    with torch.no_grad():
        tf = vec(clap.get_text_features(**proc(text=labels, return_tensors="pt", padding=True))); tf = tf / tf.norm(dim=-1, keepdim=True)
    files = []
    for x in a.inputs:
        files += sorted(glob.glob(os.path.join(x, "M*.wav"))) if os.path.isdir(x) else [x]
    music = {}
    for m in files:
        sc = os.path.basename(os.path.dirname(os.path.abspath(m)))
        x, sr = sf.read(m, dtype="float32", always_2d=True); y = resample_poly(x.mean(1), 48000, sr) if sr != 48000 else x.mean(1)
        probs = []
        for s0 in range(0, max(1, len(y) - 480000), 240000):
            seg = y[s0:s0 + 480000]
            with torch.no_grad():
                af = vec(clap.get_audio_features(**proc(audio=[seg], sampling_rate=48000, return_tensors="pt"))); af = af / af.norm(dim=-1, keepdim=True)
            probs.append(torch.softmax(100 * af @ tf.T, -1)[0].numpy())
        p = np.mean(probs, 0)
        key = f"{sc}/{os.path.basename(m)[:-4]}"
        music[key] = {labels[i].split(' ')[0] + ' ' + labels[i].split(' ')[1] + '…': round(float(p[i]), 2) for i in np.argsort(-p)[:4]}
        print(sc, os.path.basename(m), music[key], flush=True)
    if a.merge_into:
        out = json.load(open(a.merge_into)); out["music_era"] = music
        json.dump(out, open(a.merge_into, "w"), ensure_ascii=False, indent=1)
    else:
        out_p = a.out or checks_dir(a.work) / "audit" / "music_era.json"
        out_p.parent.mkdir(parents=True, exist_ok=True)
        json.dump(music, open(out_p, "w"), ensure_ascii=False, indent=1)
    print("AUDIO DONE", flush=True)


if __name__ == "__main__":
    main()
