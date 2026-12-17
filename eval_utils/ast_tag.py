"""The instrument gate: AudioSet instrument classes over time with AST, for a score that must use period instruments.

Catches: a score take with instruments the film forbids (for Tianmu, a Tang-era score: no bowed strings, orchestra,
brass, synth, choir, singing, piano or organ). Gemini as an instrument namer was a dead end and CLAP labelled nearly
everything "erhu solo"; this is the gate.

How: the AST AudioSet classifier (MIT/ast-finetuned-audioset-10-10-0.4593) on 10 s windows with a 5 s hop (mono, 16 kHz;
windows under 3 s are dropped); sigmoid scores. Per file: the peak of each watched class, the windows where a BAD class
reaches its threshold ("hits"), and how often each label is in a window's top 5. A file with any hit is FLAG.

Inputs:  wav files; the AST model (--model, else $AST_MODEL, <CINEMA_MODELS>/ast, or the Hugging Face id, about 350 MB
         fetched once); the forbidden classes and thresholds (--bad FILE: JSON {class: threshold}; default Tianmu's).
Outputs: <out-dir>/<name>.json {file, peak, hits, top5_counts, windows} (default <work>/checks/ast/); one line per file:
         FLAG or CLEAN, hits/windows, the peaks of the key classes.

Run:     PYTHONPATH=. python -m eval_utils.ast_tag work/tianmu/score/takes/M4_s1.wav --work work/tianmu

Status on Tianmu: used during the film as the instrument gate (after Gemini listening rejected 19 of 23 Lyria takes).
Calibrated on 61 labelled real instruments: guqin, guzheng, pipa and konghou score about 0.01 on bowed classes;
erhu/huqin score Violin 0.2-0.7. M4 peaked at bowed .141 and was accepted after a spectrogram.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Score instruments") and "Music instruments".
"""
import argparse
import json
import os
from pathlib import Path

import numpy as np

from eval_utils._common import ast_model, checks_dir, default_work

WATCH = ["Bowed string instrument", "String section", "Violin, fiddle", "Cello", "Double bass", "Orchestra",
         "Brass instrument", "French horn", "Trumpet", "Synthesizer", "Electronic music", "Ambient music", "Choir",
         "Singing", "Piano", "Organ", "Harp", "Zither", "Plucked string instrument", "Guitar", "Flute",
         "Wind instrument, woodwind instrument", "Drum", "Gong", "Bell", "Chime", "Music of Asia", "Traditional music"]
# Tianmu's setting: the classes a Tang-era score must not have, and the score at which each counts (calibrated on 61
# labelled real instruments). A film with another palette passes --bad.
TIANMU_BAD = {"Bowed string instrument": .15, "String section": .15, "Violin, fiddle": .15, "Cello": .1, "Double bass": .1,
              "Orchestra": .2, "Brass instrument": .15, "French horn": .1, "Synthesizer": .15, "Electronic music": .2,
              "Choir": .15, "Singing": .2, "Piano": .2, "Organ": .15}


def load(model_path=None, threads=4):
    """The AST feature extractor, model, labels and label index."""
    import torch
    from transformers import ASTFeatureExtractor, ASTForAudioClassification
    M = model_path or ast_model()
    fe = ASTFeatureExtractor.from_pretrained(M)
    model = ASTForAudioClassification.from_pretrained(M).eval()
    lab = model.config.id2label
    idx = {v: int(k) for k, v in lab.items()}
    torch.set_num_threads(threads)
    return fe, model, lab, idx


def tag(path, fe, model, win=10.0, hop=5.0):
    import soundfile as sf
    import torch
    from scipy.signal import resample_poly
    x, sr = sf.read(path, always_2d=True)
    x = x.mean(1)
    x = resample_poly(x, 16000, sr) if sr != 16000 else x
    n, w, h = len(x), int(win * 16000), int(hop * 16000)
    rows = []
    for s in range(0, max(1, n - w + h), h):
        seg = x[s:s + w]
        if len(seg) < 16000 * 3:
            break
        inp = fe(seg, sampling_rate=16000, return_tensors="pt")
        with torch.no_grad():
            p = torch.sigmoid(model(**inp).logits)[0].numpy()
        rows.append((s / 16000, p))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("wavs", nargs="+")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (for the default output)")
    ap.add_argument("--out-dir", type=Path, help="where the JSON goes (default <work>/checks/ast)")
    ap.add_argument("--model", help="the AST model folder or id (default: $AST_MODEL, <models>/ast, or the HF id)")
    ap.add_argument("--bad", type=Path, help="JSON {class: threshold} of forbidden classes (default: Tianmu's)")
    a = ap.parse_args(argv)
    BAD = json.loads(a.bad.read_text()) if a.bad else TIANMU_BAD
    OUT = a.out_dir or checks_dir(a.work) / "ast"
    os.makedirs(OUT, exist_ok=True)
    fe, model, lab, idx = load(a.model)
    for path in a.wavs:
        rows = tag(path, fe, model)
        name = os.path.basename(os.path.dirname(path)) + "_" + os.path.basename(path) if "old" in path else os.path.basename(path)
        peak = {c: round(float(max(p[idx[c]] for _, p in rows)), 3) for c in WATCH if c in idx}
        hits = []
        for t, p in rows:
            bad = {c: round(float(p[idx[c]]), 2) for c, th in BAD.items() if c in idx and p[idx[c]] >= th}
            if bad:
                hits.append({"t": t, **bad})
        top = {}
        for t, p in rows:
            for i in np.argsort(-p)[:5]:
                top[lab[int(i)]] = top.get(lab[int(i)], 0) + 1
        json.dump({"file": path, "peak": peak, "hits": hits, "top5_counts": top, "windows": len(rows)},
                  open(f"{OUT}/{name}.json", "w"), indent=1)
        flag = "FLAG " if hits else "CLEAN"
        keys = ["Bowed string instrument", "String section", "Violin, fiddle", "Cello", "Orchestra", "Synthesizer", "Choir", "Zither", "Flute", "Plucked string instrument"]
        print(flag, name, f"{len(hits)}/{len(rows)}w", " ".join(f"{k.split(',')[0][:10]}={peak.get(k)}" for k in keys), flush=True)


if __name__ == "__main__":
    main()
