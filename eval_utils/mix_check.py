"""Gemini listens to the finished mix a minute at a time, told what is on screen and what should be heard.

Catches (as hints): music pumping; a line hard to understand, clipped or doubled; recitation that does not match the
caption; anachronistic or ill-fitting music; abrupt cuts, level jumps, holes, clicks; wrong, loud, mistimed or
repetitive effects. Of about 15 claims on Tianmu's mix8, three were real: measure every claim (AST, Whisper, RMS holes,
cue joins, pump.py) before changing anything.

How: the mix in pieces of 62 s every 58 s; a piece never ends inside a spoken line (it is stretched to the line's end
+ 0.5 s, after a false "cut word" at a piece boundary). Each piece goes to Gemini (ears.ask) with the shots on screen,
caption times and texts, the cues, and the effects with times. Problems come back with a kind (pumping,
intelligibility, recitation, music_era, music_fit, edit, level, sfx, other) and a severity ("blocker = clearly heard by
anyone on one viewing; major = a careful listener would notice; minor = barely noticeable"). Four pieces in parallel;
answers on disk are reused. Paid: Gemini tokens (cents a piece).

Inputs:  the work folder's mix/mix.wav (or --mix) and timeline.json; shot texts (--prompts: the retake's retake.json or
         the studio's export films/<slug>/shots.json; without it the shots are listed by id and time only); the
         question (Tianmu's below, or --question FILE with {a}, {b}, {shots}, {lines}, {cues}, {sfx}).
Outputs: <out-dir>/mix_<n>.json and the pieces in <out-dir>/chunks/ (default <work>/checks/audio/, or $MIXCHECK_OUT);
         every blocker and major on stdout, with its time in the film, and what was heard.

Run:     PYTHONPATH=. python -m eval_utils.mix_check --work work/tianmu --prompts films/tianmu/shots.json 0 1 2

Status on Tianmu: used during the film (the mix listening rounds). Hint only. Real catches: pumping, the cue join at
380 s, a -50 dB hole at 652 s, the missing gate boom at 42.5 s.
Pass bar: none (Gemini listening has no bar); see the playbook's checks.md (.claude/skills/film-studio/checks.md) and
the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Gemini listening".
"""
import argparse
import concurrent.futures as cf
import json
import os
import subprocess
from pathlib import Path

from eval_utils._common import checks_dir, default_work, shot_texts
from eval_utils.ears import ask

LEN, STEP = 62.0, 58.0

# Tianmu's setting: the question names the film, its poem and its period instruments. A new film passes --question.
TIANMU_QUESTION = """You are the re-recording mixer and dialogue editor on a live-action short film set in Tang dynasty China (Li Bai's poem
梦游天姥吟留别, recited in Mandarin by one male voice, with a few spoken lines by other characters). This audio is the finished
mix of the film from {a:.1f} s to {b:.1f} s. Times below are seconds from the START OF THIS EXCERPT.

What is on screen, in order: {shots}
Voice lines and their captions (start time, caption text): {lines}
Music cues playing (cue: start-end in this excerpt; the score must sound like Tang-era Chinese instruments only — guqin, pipa,
xiao, dizi, sheng, bianzhong bells, bianqing chimes, paiban clappers, frame drums, tanggu drums, gongs — no erhu, no Western
strings, piano, choir, synth or drum kit): {cues}
Sound effects placed (name @ time): {sfx}

Listen to the whole excerpt carefully, twice if needed, and report every problem a demanding director would hear on one viewing:
- music pumping: the score dipping sharply just before a line and swelling back after it, or surging under a line;
- the voice hard to understand under music or effects, or a line clipped, cut off, doubled, distorted, or starting mid-word;
- recitation that does not match the caption text (wrong or missing words, a clearly wrong tone or pronunciation);
- music that is anachronistic (instruments listed as forbidden above), sounds modern, or does not suit the scene;
- abrupt music cuts, jumps in level, dropouts or holes of silence that feel unintended, clicks, pops or distortion;
- sound effects that are anachronistic, wrong for the picture, too loud, mistimed or repetitive.
Be concrete and sceptical; do not praise. Answer as JSON:
{{"problems": [{{"at": seconds from excerpt start, "kind": "pumping|intelligibility|recitation|music_era|music_fit|edit|level|sfx|other",
  "severity": "blocker|major|minor", "what": "..."}}],
 "music_heard": "instruments you actually hear", "overall": "one sentence"}}
blocker = clearly heard by anyone on one viewing; major = a careful listener would notice; minor = barely noticeable."""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("chunks", nargs="*", type=int, help="piece numbers (default: all)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--mix", help="the mix (default <work>/mix/mix.wav)")
    ap.add_argument("--prompts", help="retake.json or the export shots.json, for what each shot shows")
    ap.add_argument("--question", type=Path, help="question template (default: Tianmu's, above)")
    ap.add_argument("--out-dir", help="output folder (default $MIXCHECK_OUT, else <work>/checks/audio)")
    a = ap.parse_args(argv)
    W = a.work
    T = json.load(open(W / "timeline.json"))
    R = shot_texts(a.prompts)
    Q = a.question.read_text() if a.question else TIANMU_QUESTION
    MIX = a.mix or f'{W}/mix/mix.wav'
    OUT = a.out_dir or os.environ.get('MIXCHECK_OUT') or str(checks_dir(W) / "audio")
    os.makedirs(f'{OUT}/chunks', exist_ok=True)

    def ctx(s0, s1):
        shots = [f"{s['id']} ({max(0, s['start'] - s0):.0f}-{min(s1, s['start'] + s['dur']) - s0:.0f} s): " + R.get(s['id'], '').split('. ')[0][:140]
                 for s in T['shots'] if s['start'] < s1 and s['start'] + s['dur'] > s0]
        lines = [f"{t['t0'] - s0:.1f} s: {t['args'][0]}" for t in T['titles'] if t['kind'] == 'sub' and s0 <= t['t0'] < s1]
        cues = [f"{m['id']}: {max(0, m['t0'] - s0):.0f}-{min(s1, m['t1']) - s0:.0f} s" for m in T['music'] if m['t0'] < s1 and m['t1'] > s0]
        sfx = [f"{x.get('name') or x.get('id') or x.get('file', '?')}@{x['t'] - s0:.1f}" for x in T.get('sfx', []) if s0 <= x.get('t', -1) < s1]
        return dict(shots=' | '.join(shots) or 'none', lines='; '.join(lines) or 'none (no recitation here)',
                    cues='; '.join(cues) or 'none', sfx=', '.join(sfx[:40]) or 'none')

    def one(n):
        s0 = n * STEP; s1 = min(T['duration'], s0 + LEN)
        for v in T['vo']:    # never end a piece inside a spoken line: the listener hears the cut as the film's
            if v['t'] < s1 < v['t'] + v['dur'] + 0.3:
                s1 = min(T['duration'], v['t'] + v['dur'] + 0.5)
        out = f'{OUT}/mix_{n:02d}.json'
        if os.path.exists(out):
            return n, s0, json.load(open(out))
        wav = f'{OUT}/chunks/mix_{n:02d}.wav'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(s0), '-t', str(s1 - s0), '-i', MIX, wav], check=True)
        text, _ = ask(wav, Q.format(a=s0, b=s1, **ctx(s0, s1)))
        ans = json.loads(text)
        if isinstance(ans, list):
            ans = ans[0]
        ans['_window'] = [s0, s1]
        json.dump(ans, open(out, 'w'), ensure_ascii=False, indent=1)
        return n, s0, ans

    nums = a.chunks or list(range(int(T['duration'] // STEP) + 1))
    with cf.ThreadPoolExecutor(4) as ex:
        for fut in cf.as_completed([ex.submit(one, n) for n in nums]):
            try:
                n, s0, ans = fut.result()
                for p in ans.get('problems', []):
                    if p.get('severity') in ('blocker', 'major'):
                        print(f"[{n:02d}] {s0 + float(p.get('at', 0)):7.1f}s {p.get('severity'):7s} {p.get('kind'):15s} {p.get('what')}", flush=True)
                print(f"[{n:02d}] heard: {ans.get('music_heard')} | {ans.get('overall')}", flush=True)
            except Exception as e:
                print('ERR', e, flush=True)


if __name__ == "__main__":
    main()
