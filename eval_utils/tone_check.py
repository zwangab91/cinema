"""Tones of a recited line: Gemini transcribes a voice part in pinyin with tone marks, several times.

Catches (as hints): a syllable said with the wrong tone (Whisper with pinyin, studio/voicecheck.py and pinyin_check.py,
is blind to tones it guesses itself and to homophones). Ask several times: an answer that changes between asks is not
evidence; confirm a suspect by listening or by the pitch.

How: Gemini (ears.ask) is asked for the line in Hanyu Pinyin with tone marks "exactly as pronounced (not as a dictionary
would have it)", with the hanzi and the syllables it is unsure of. Paid: Gemini tokens (cents an ask).

Inputs:  voice parts by name (read from <work>/voice/parts/<part>.wav) or audio files given by path.
Outputs: one line per ask on stdout: part, ask number, pinyin, hanzi, unsure.

Run:     PYTHONPATH=. python -m eval_utils.tone_check --work work/tianmu 13a 17a 18a

Status on Tianmu: used during the film (round 7, on suspect syllables). Hint only. This merges tone_check.py (parts,
3 asks) and tone_check2.py (any file, 2 asks): --asks sets the number (default 3).
Pass bar: the recitation bar is in the playbook's checks.md (.claude/skills/film-studio/checks.md, "Recitation");
Tianmu's numbers are in the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" (row
"Recitation") and .claude/skills/film-studio/case/10-voice-music-sound.md.
"""
import argparse
import json
import os
from pathlib import Path

from eval_utils._common import default_work
from eval_utils.ears import ask

Q = ("This is a short excerpt of a man reciting a line of classical Chinese poetry in Mandarin. Transcribe exactly what he "
     "says, syllable by syllable, in Hanyu Pinyin with tone marks, exactly as pronounced (not as a dictionary would have it): "
     "if a syllable is said with a rising pitch write the second tone even if the character is usually first tone. "
     "Answer as JSON: {\"pinyin\": [\"...\", ...], \"hanzi\": \"...\", \"unsure\": [\"syllables you are unsure of\"]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("parts", nargs="+", help="voice part names (voice/parts/<name>.wav) or audio files")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--asks", type=int, default=3, help="how many times to ask per part (default 3)")
    a = ap.parse_args(argv)
    for part in a.parts:
        path = part if os.path.exists(part) else f"{a.work}/voice/parts/{part}.wav"
        name = os.path.basename(part) if os.path.exists(part) else part
        for k in range(a.asks):
            text, _ = ask(path, Q)
            try:
                d = json.loads(text); print(name, k, " ".join(d.get("pinyin", [])), d.get("hanzi"), d.get("unsure"))
            except Exception:
                print(name, k, text[:200])


if __name__ == "__main__":
    main()
