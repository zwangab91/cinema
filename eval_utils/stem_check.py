"""Neutral listening of one stem of the mix (music, amb or sfx) over a window, with no instrument named in the question.

Catches (as hints): in the music stem, an instrument, an electronic sound or a voice that should not be there; in the
ambience, a layer that sounds synthetic or like a drone pad; in the effects, an event that sounds like the wrong thing
(a service bell for a temple bell). Every claim is then measured (AST, RMS) before anything changes.

How: cuts [start, start + length) out of <work>/mix/<stem>.wav and asks Gemini (ears.ask) a neutral question for that
stem, for a JSON list of instruments, layers or events with times. Paid: Gemini tokens (cents).

Inputs:  the stem name (music, amb or sfx); start and length in seconds; the work folder's mix/<stem>.wav.
Outputs: <out-dir>/stem_<stem>_<start>.json and the excerpt in <out-dir>/chunks/ (default <work>/checks/audio/, or
         $STEMCHECK_OUT); the answer (cut to 1800 characters) on stdout.

Run:     PYTHONPATH=. python -m eval_utils.stem_check sfx 40 10 --work work/tianmu

Status on Tianmu: used during the film (the mix listening rounds). Hint only.
Pass bar: none (Gemini listening has no bar); see the playbook's checks.md (.claude/skills/film-studio/checks.md) and
the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Gemini listening".
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

from eval_utils._common import checks_dir, default_work
from eval_utils.ears import ask

Q = {
    'music': "Listen to this music excerpt. List every instrument or sound source you can actually hear, with the time ranges "
             "(seconds from the start) where each is audible, and how sure you are of each (high/medium/low). Say whether any part "
             "sounds electronic or synthesized, and whether any voices or singing are present. Answer as JSON: {\"instruments\": "
             "[{\"name\": ..., \"from\": s, \"to\": s, \"confidence\": ...}], \"electronic\": [{\"at\": s, \"what\": ...}], "
             "\"voices\": [{\"at\": s, \"what\": ...}], \"summary\": ...}",
    'amb': "Listen to this ambience track from a film. Describe each layer you hear (what it sounds like in the real world), with "
           "time ranges in seconds, and whether any part sounds electronic, synthetic, musical or like a drone pad rather than a "
           "natural recording. JSON: {\"layers\": [{\"what\": ..., \"from\": s, \"to\": s, \"sounds_natural\": true/false}], \"summary\": ...}",
    'sfx': "Listen to this sound-effects track from a film. List every distinct sound event with its time in seconds and what it "
           "most sounds like in everyday terms (be literal: e.g. 'a small metal service bell', 'a large temple bell', 'a wooden "
           "knock'). JSON: {\"events\": [{\"at\": s, \"sounds_like\": ..., \"confidence\": ...}]}",
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("stem", choices=sorted(Q))
    ap.add_argument("start", type=float)
    ap.add_argument("length", type=float)
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder (mix/<stem>.wav)")
    ap.add_argument("--out-dir", help="output folder (default $STEMCHECK_OUT, else <work>/checks/audio)")
    a = ap.parse_args(argv)
    stem, s0, n = a.stem, a.start, a.length
    W = a.work
    AUD = a.out_dir or os.environ.get('STEMCHECK_OUT') or str(checks_dir(W) / "audio")
    os.makedirs(AUD + '/chunks', exist_ok=True)
    wav = AUD + f'/chunks/{stem}_{s0:.0f}.wav'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(s0), '-t', str(n), '-i', f'{W}/mix/{stem}.wav', wav], check=True)
    text, _ = ask(wav, Q[stem])
    ans = json.loads(text)
    json.dump(ans, open(AUD + f'/stem_{stem}_{s0:.0f}.json', 'w'), ensure_ascii=False, indent=1)
    print(stem, s0, json.dumps(ans, ensure_ascii=False)[:1800])


if __name__ == "__main__":
    main()
