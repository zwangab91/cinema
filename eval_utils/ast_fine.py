"""A fine AST scan of a stretch of sound: instrument classes in short windows, to find where a class peaks.

Catches: where in a take or stem a forbidden instrument (a bowed string, say) shows up, at a finer step than
ast_tag.py's 10 s windows, so the moment can be listened to or cut.

How: the AST classifier (MIT/ast-finetuned-audioset-10-10-0.4593) on windows of `win` seconds (default 5) every `hop`
seconds (default 1) from t0 to t1, mono at 16 kHz; prints the scores of nine watched classes and the top 4 labels.

Inputs:  a wav; t0 and t1 in seconds; optional window and hop; the AST model (--model, else $AST_MODEL,
         <CINEMA_MODELS>/ast, or the Hugging Face id).
Outputs: a table on stdout, one row per window.

Run:     PYTHONPATH=. python -m eval_utils.ast_fine work/tianmu/mix/music.wav 180 210 5 1

Status on Tianmu: used during the film beside ast_tag.py (named in the skill's helper scripts as "a fine scan of a
stretch"); added to eval_utils as a check although the case file's catalogue does not name it.
Pass bar: the same as ast_tag.py: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers
are in the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Score instruments").
"""
import argparse

import numpy as np

from eval_utils.ast_tag import load

C = ["Bowed string instrument", "Violin, fiddle", "Cello", "String section", "Zither", "Flute", "Harp", "Plucked string instrument", "Drum"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("wav")
    ap.add_argument("t0", type=float)
    ap.add_argument("t1", type=float)
    ap.add_argument("win", nargs="?", type=float, default=5.0)
    ap.add_argument("hop", nargs="?", type=float, default=1.0)
    ap.add_argument("--model", help="the AST model folder or id (default: $AST_MODEL, <models>/ast, or the HF id)")
    a = ap.parse_args(argv)
    import soundfile as sf
    import torch
    from scipy.signal import resample_poly
    fe, model, lab, idx = load(a.model, threads=4)
    path, t0, t1, win, hop = a.wav, a.t0, a.t1, a.win, a.hop
    x, sr = sf.read(path, always_2d=True); x = x.mean(1); x = resample_poly(x, 16000, sr) if sr != 16000 else x
    print("t      " + " ".join(c[:8] for c in C) + "  top3")
    t = t0
    while t + win <= t1 + 1e-6:
        seg = x[int(t * 16000):int((t + win) * 16000)]
        with torch.no_grad():
            p = torch.sigmoid(model(**fe(seg, sampling_rate=16000, return_tensors="pt")).logits)[0].numpy()
        top = [lab[int(i)][:14] for i in np.argsort(-p)[:4]]
        print(f"{t:6.1f} " + " ".join(f"{p[idx[c]]:8.3f}" for c in C) + "  " + ", ".join(top))
        t += hop


if __name__ == "__main__":
    main()
