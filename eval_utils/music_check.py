"""Gemini listens to every score take against its brief and the scenes it plays under.

Catches (as hints): a take that does not fit its scene, sounds modern, turns cheerful where it should not, or has a
sound the period does not have. Use it for mood and fit only: Gemini names instruments badly, so the instrument gate
is AST (ast_tag.py).

How: for each take <cue>_<k>.wav, the question template (Tianmu's music_q.md by default) is filled with the cue's
brief ({brief}) and the shots it plays under with their times ({scene}), and Gemini (ears.ask) answers in JSON
(instruments, anachronisms, mood, fit 1-10, modern_feel 1-10, level, verdict, why). Four takes in parallel; answers
already on disk are reused. Paid: Gemini tokens (cents a take).

Inputs:  takes (default <work>/score/takes/*.wav); the work folder's timeline.json; the cue briefs and shot texts
         (--prompts: the retake's retake.json, or the studio's export films/<slug>/shots.json for the shot texts;
         --film: film.py CUES for the briefs when --prompts has none); the question template (--question).
Outputs: <out-dir>/<take>.json (default <work>/checks/music/); one line per take: verdict, fit, modern, why,
         anachronisms.

Run:     PYTHONPATH=. python -m eval_utils.music_check --work work/tianmu --film films/tianmu \
             --prompts films/tianmu/shots.json work/tianmu/score/takes/M4_s1.wav

Status on Tianmu: used during the film (the score retake rounds; it rejected 19 of 23 Lyria takes before AST became the
gate; M1_s1 scored fit 10, modern_feel 1-2). Hint only.
Pass bar: none (Gemini listening has no bar); see the playbook's checks.md (.claude/skills/film-studio/checks.md) and
the case file, .claude/skills/film-studio/case/13-automated-eval.md, "Gemini listening".
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
from pathlib import Path

from eval_utils._common import REPO, checks_dir, cue_briefs, default_work, shot_texts
from eval_utils.ears import ask

# Tianmu's question: a music supervisor for a Tang-era film about Li Bai. Edit those lines for another film.
QUESTION = Path(__file__).parent / "questions" / "music_q.md"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("takes", nargs="*", help="take files (default <work>/score/takes/*.wav)")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--prompts", help="retake.json (shots and cues) or the export shots.json (shot texts only)")
    ap.add_argument("--film", type=Path, default=REPO / "films" / "tianmu", help="film.py, for the cue briefs")
    ap.add_argument("--question", type=Path, default=QUESTION, help="template with {brief} and {scene}")
    ap.add_argument("--out-dir", help="output folder (default <work>/checks/music)")
    a = ap.parse_args(argv)
    T = json.load(open(a.work / "timeline.json"))
    shots_text = shot_texts(a.prompts)
    briefs = cue_briefs(a.prompts, a.film)
    Q = a.question.read_text()
    OUT = a.out_dir or str(checks_dir(a.work) / "music"); os.makedirs(OUT, exist_ok=True)

    def scene(cue):
        m = next(x for x in T['music'] if x['id'] == cue)
        shots = [s for s in T['shots'] if s['start'] < m['t1'] and s['start'] + s['dur'] > m['t0']]
        parts = [f"{s['id']} ({s['start'] - m['t0']:.0f}-{s['start'] + s['dur'] - m['t0']:.0f} s): " + shots_text.get(s['id'], '').split('. ')[0] for s in shots]
        return f"the cue runs {m['t1'] - m['t0']:.0f} s in the film; shots in order: " + " | ".join(parts)

    def one(path):
        take = os.path.basename(path)[:-4]
        cue = take.rsplit('_', 1)[0]
        out = f"{OUT}/{take}.json"
        if os.path.exists(out):
            return take, json.load(open(out))
        q = Q.replace('{brief}', briefs.get(cue, '')).replace('{scene}', scene(cue))
        ans = ask(path, q)
        if isinstance(ans, tuple):      # ears.ask answers (text, usage)
            ans = json.loads(ans[0])
        json.dump(ans, open(out, 'w'), ensure_ascii=False, indent=1)
        return take, ans

    paths = a.takes or sorted(glob.glob(str(a.work / 'score/takes/*.wav')))
    with cf.ThreadPoolExecutor(4) as ex:
        for fut in cf.as_completed([ex.submit(one, p) for p in paths]):
            try:
                take, ans = fut.result()
                if isinstance(ans, list):      # the model sometimes wraps its answer in a list
                    ans = ans[0]
                print(take, ans.get('verdict'), 'fit', ans.get('fit'), 'modern', ans.get('modern_feel'), '|', str(ans.get('why'))[:150],
                      '| anach:', [x.get('instrument', x) if isinstance(x, dict) else x for x in (ans.get('anachronisms') or [])][:4], flush=True)
            except Exception as e:
                print('ERR', e, flush=True)


if __name__ == "__main__":
    main()
