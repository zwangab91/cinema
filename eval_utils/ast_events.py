"""Sound effects: AST's top AudioSet labels for a sound event at given times.

Catches: a library effect that does not sound like what it is meant to be (Tianmu's temple bell read as "Tuning fork /
Sine wave"; the gate boom as "Bang / Explosion"). The top label should be in the intended family.

How: for each time t, the AST classifier (MIT/ast-finetuned-audioset-10-10-0.4593) on the stretch [t, t + len) of the
file, mono at 16 kHz; prints the top 6 labels with their sigmoid scores.

Inputs:  a wav (an effect, or the effects stem); the length of each stretch in seconds; one or more start times;
         the AST model (--model, else $AST_MODEL, <CINEMA_MODELS>/ast, or the Hugging Face id).
Outputs: one line per time on stdout: "t  label score, label score, ...".

Run:     PYTHONPATH=. python -m eval_utils.ast_events work/tianmu/mix/sfx.wav 2.0 42.5 253.6

Status on Tianmu: used during the film on the effects (after the fix: the bells Church bell .54-.78; the gate
Bang .09 / Door .06, was Bang .31 / Explosion .16). No numeric pass mark was set.
Pass bar: the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row "Sound effects") and "Sound effects".
"""
import argparse

import numpy as np

from eval_utils.ast_tag import load


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("wav")
    ap.add_argument("len", type=float, help="seconds of sound to classify at each time")
    ap.add_argument("times", nargs="+", type=float)
    ap.add_argument("--model", help="the AST model folder or id (default: $AST_MODEL, <models>/ast, or the HF id)")
    a = ap.parse_args(argv)
    import soundfile as sf
    import torch
    from scipy.signal import resample_poly
    fe, model, lab, _ = load(a.model, threads=2)
    path, n = a.wav, a.len
    info = sf.info(path); sr = info.samplerate
    for t in a.times:
        x, _ = sf.read(path, start=int(t * sr), frames=int(n * sr), always_2d=True)
        x = resample_poly(x.mean(1), 16000, sr)
        with torch.no_grad():
            p = torch.sigmoid(model(**fe(x, sampling_rate=16000, return_tensors="pt")).logits)[0].numpy()
        print(f"{t:7.1f}  " + ", ".join(f"{lab[int(i)]} {p[i]:.2f}" for i in np.argsort(-p)[:6]))


if __name__ == "__main__":
    main()
