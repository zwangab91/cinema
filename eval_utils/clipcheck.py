"""The Gemini gate on new clips: the studio's signal checks (studio.qc), then Gemini Pro watching each clip against its
own checklist.

Catches (as hints): frozen clips, morphs, faces that change, things that appear or vanish, a hard cut, anything on
the shot's checklist ("No cut, dissolve, crossfade or transition inside the clip", "His face stays the same man
throughout", ...). At 1 fps Gemini flags almost every clip as morphing; at 6 fps and 1280 px it still both over- and
under-flags. Never a verdict: an eye reviewer confirms or dismisses each claim with frames.

How: runs `python -m studio.qc <film> --only <IDs> --out <out>/qc.json` (with CINEMA_WORK set to the work folder's
parent), then, six clips in parallel, asks Gemini (ears.ask, fps 6, width 1280) the question template filled with the
clip's prompt as sent (the last attempt in journal/attempts.json), its used length ({used:.2f}) and its checklist
({checks}). Paid: Gemini Pro video tokens (cents a clip).

Inputs:  the work folder (clips/<ID>.mp4, timeline.json, journal/attempts.json); the film folder (for studio.qc);
         the question template (--question, default eval_utils/questions/clip_q2.md, Tianmu's, from the bucket's
         review record, experiments/tianmu_retake_review, rounds_5_7/review/); the per-shot checklists (--checks: JSON lists of
         {"id", "clip_checks": [...]}, Tianmu's were the prompt writers' g1-g4.json); --tianmu-checks adds the
         checklists Tianmu wrote by hand for D01-D09 and the round 6 shots (below).
Outputs: <out>/<ID>.json {id, used, qc, gemini} (default <work>/checks/clipcheck/, or $GATE_OUT); one line per clip:
         gemini=<verdict> usable_until=<s> qc=[faults] | problems.

Run:     PYTHONPATH=. python -m eval_utils.clipcheck --work work/tianmu --film films/tianmu \
             --checks review/g1.json review/g2.json B08 F01

Status on Tianmu: used during the film (rounds 1-6, started on each clip by gate_loop.sh). Hint only. True catches: P04
frozen, P05's doors, round 6's six first-pass failures; many false alarms (parallax read as melting); misses (TITLE's
cross-fade, A08's roll).
Pass bar: none for Gemini (hints only); studio.qc's stops and the eye verdict are in the playbook's checks.md
(.claude/skills/film-studio/checks.md); Tianmu's numbers are in the case file,
.claude/skills/film-studio/case/13-automated-eval.md, "Bars" and "Gemini watching each clip".
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_utils._common import REPO, checks_dir, default_work
from eval_utils.ears import ask

# Tianmu's question (round 2 of the gate: calibrated severity, "ordinary motion is not a problem"); it names Li Bai
# and the Tang period: edit those lines for another film.
QUESTION = Path(__file__).parent / "questions" / "clip_q2.md"

# ---- Tianmu's setting: checklists written by hand during the retake (applied with --tianmu-checks) ----------------
# the fairyland went back to its original frames (D08 regenerated from the original prompt), Li Bai in his dream look;
# their checklists follow the new clip texts (own/retake/fixes.json)
NO_CUT = "No cut, dissolve, crossfade or transition inside the clip"
KNOT = "He is bareheaded with a topknot and a wooden hairpin for the whole clip; no cap, crown, band or ribbon appears"
TIANMU_CHECKS = {
    "D01": [NO_CUT, "His face stays the same man throughout and he never turns to the camera", KNOT,
            "He laughs aloud; the breeze moves his sleeves, hem and hair together; nothing flutters on its own",
            "No sun appears, grows or vanishes in the sky", "He does not step off the edge, fly or float",
            "No glow, sparkles or particles"],
    "D02": [NO_CUT, "The waterfalls visibly fall and the clouds drift: it is not a still picture being panned",
            "One sun and one moon, which stay where they are", "The palace and terraces keep their shape",
            "No sparkles, light ribbons or particles"],
    "D03": [NO_CUT, "His face stays the same man throughout", KNOT,
            "He walks with real steps along the bridge, laughing; his feet do not slide or float",
            "No cartoon cloud swirls, ornaments, glitter or graphics appear", "The bridge and palaces keep their shape"],
    "D04": [NO_CUT, "The group moves forward through the sky on the wind, clouds streaming past; they do not just stand and pose",
            "Each face stays the same person and keeps its shape; nobody looks into the camera",
            "Every figure has the right number of hands and arms", "No glow, sparkles or particles"],
    "D05": [NO_CUT, "The procession walks forward and down; it is not a still picture being panned",
            "No double exposure, ghost limbs or doubled figures at any moment, including the last second",
            "The front figures keep their faces and instruments", "No sparkles or particles"],
    "D06": [NO_CUT, "The paw lifts and plucks; the strings visibly tremble",
            "No glowing lines, ribbons or particles stream from the zither at any moment",
            "The tiger has the same paws throughout; no paw appears or vanishes", "The background hall keeps its shape"],
    "D07": [NO_CUT, "Two separate birds in every frame: they never overlap, merge or become one bird with two heads or four wings",
            "The chariot travels and turns with the clouds moving past; it does not hang in place",
            "The two riders stay the same people", "No extra wings or heads appear"],
    "D08": [NO_CUT + "; no stretch of the clip repeats an earlier one (no loop)",
            "The crowds move a little and the banners stir: it is not a still picture being panned",
            "Distant figures do not melt into smears or clone", "The palace and stairway keep their shape"],
    "D09": [NO_CUT, "The cup is raised, drained once, then raised again and held: no repeated toasts (no loop)",
            "His face stays the same man throughout", KNOT,
            "From about 6 s to the end he holds the empty cup raised with his face clear (the hand-over pose for E01)",
            "Petals, if any, are few and real: no glowing discs, flares or particles",
            "The immortals' faces stay distinct and unchanged"],
}
# round 6 (fs/r6_checks/r6_fixes_proposal.json): the checklists follow the new clip texts
FUTOU = "He wears his black futou with its two tails for the whole clip; no bare head or topknot"
FACE = "His face stays the same man of about 44 throughout (full face, long drooping moustache, thin goatee to mid-chest)"
TIANMU_CHECKS.update({
    "P06": [NO_CUT, "Every man wears a black futou cap for the whole clip; no bare heads or topknots",
            "All the men stay seated; nobody stands, and no arm stretches, bends or grows unnaturally",
            "The cups stay on the tables", "Lantern reflections ripple on the water; the moon stays in place",
            "No leaves fly through the air"],
    "B08": [NO_CUT, "The hand draws one thin board straight up out of its groove and lays it on the stone",
            "The board keeps its size and shape; no extra teeth appear, and the groove stays as thin as the board",
            "The hand stays the same middle-aged hand with five fingers", "The camera stays still"],
    "B10": [NO_CUT, KNOT, FACE + "; he never turns to the camera",
            "Exactly one sun, which rises slowly; it does not jump, split, shrink or vanish",
            "No rainbow, lens-flare orbs or glow", "He stays on the ledge"],
    "C04": [NO_CUT, KNOT, FACE,
            "The branches above toss in the wind while his beard and moustache keep their shape and length; no strand streams out like a ribbon",
            "It stays night in dim blue-teal light: no lightning, no rain, no daylight"],
    "C08": [NO_CUT, KNOT, FACE,
            "The slabs fall fast as solid rock and break on impact, with dust after; they do not sink, melt, or slide like liquid",
            "He flinches and holds his ground; his raised arm stays one arm with one hand",
            "It stays deep night in rain; no lightning bolt appears"],
    "C10": [NO_CUT, "The doors stay shut for about two seconds, then burst open in under a second; not a slow glide",
            "The doors stay carved stone in every frame; only plain white light shows through the opening, no architecture",
            KNOT, "He stays small at the foot of the doors, seen from behind; the camera stays back",
            "Dust and chips fall downward from above"],
    "E02": [NO_CUT, "He is bareheaded with a loosened topknot and a wooden hairpin; the futou stays on the table", FACE,
            "He wakes with a start, sits up, then lets out one long sigh; he does not smile",
            "His round collar stays closed at the throat; no crossed collar appears",
            "No visible breath, smoke, glowing lines or particles"],
    "F01": [NO_CUT, FUTOU + "; his bundle and his sword stay with him", FACE,
            "Every friend stays the same person; the round-faced friend in crimson stays clean-shaven",
            "They bow and straighten in silence: mouths closed, no laughing", "Nobody walks away; every head stays below the top edge"],
    "F04": [NO_CUT, "His eyes go to the doors; he never looks into the lens",
            "He turns a quarter turn into profile and takes one step toward the doors; the camera does not circle him",
            "In profile he stays the same man of about 44: grey temple, full cheek, long moustache ends and goatee",
            "His hands hold nothing; no tablet appears", "The officials stay bowed and still", FUTOU],
    "A08": [NO_CUT, "The horizon and the summit ridge stay level: the camera does not roll or tilt",
            "Clouds pour over Tiantai's crest and stream down its slope", "Both mountains keep their shapes"],
})
TIANMU_CHECKS["D04"] = TIANMU_CHECKS["D04"] + ["The man behind the lead woman and the young man stay clean-shaven; the old man keeps his white beard"]
# ---- end of Tianmu's setting -----------------------------------------------------------------------------------


def load_checks(files, tianmu=False):
    """{shot id: {"id", "clip_checks", ...}} from the checklist files, with Tianmu's hand-written ones on top if asked."""
    G = {s["id"]: s for f in (files or []) for s in json.loads(Path(f).read_text())}
    if tianmu:
        checks = dict(TIANMU_CHECKS)
        if "E01" in G:
            checks["E01"] = [c.replace("the futou and its two tails stay on his head, black and opaque,",
                                       "his topknot and wooden hairpin stay on his head") for c in G["E01"]["clip_checks"]]
        for _sid, _c in checks.items():
            G[_sid] = dict(G.get(_sid, {"id": _sid}), clip_checks=_c)
    return G


def prompt_of(W, sid):
    att = json.loads((W / "journal/attempts.json").read_text())
    rows = [a for a in att.values() if a.get("request", {}).get("id") == f"video:{sid}"]
    rows.sort(key=lambda a: a.get("created_at") or a.get("started_at") or "")
    return rows[-1]["request"]["prompt"] if rows else ""


def qc(W, film, OUT, ids):
    env = {**os.environ, "CINEMA_WORK": str(W.parent)}
    r = subprocess.run([sys.executable, "-m", "studio.qc", str(film), "--only", *ids, "--out", str(OUT / "qc.json")],
                       capture_output=True, text=True, cwd=REPO, env=env)
    try:
        return json.loads((OUT / "qc.json").read_text())
    except Exception:
        return {"error": r.stderr[-500:]}


def watch(W, G, Q, sid, used):
    checks = "\n".join(f"- {c}" for c in G.get(sid, {}).get("clip_checks", []))
    q = Q.replace("{prompt}", prompt_of(W, sid)).replace("{used:.2f}", f"{used:.2f}").replace("{checks}", checks)
    text, _ = ask(str(W / "clips" / f"{sid}.mp4"), q, fps=6, width=1280)
    try:
        return json.loads(text)
    except ValueError:
        return {"raw": text}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--work", type=Path, default=default_work(), help="the film's work folder")
    ap.add_argument("--film", type=Path, default=REPO / "films" / "tianmu", help="the film folder, for studio.qc")
    ap.add_argument("--question", type=Path, default=QUESTION,
                    help="question template with {prompt}, {used:.2f} and {checks} (default: Tianmu's clip_q2.md)")
    ap.add_argument("--checks", nargs="*", help="JSON lists of {id, clip_checks} (Tianmu's: g1-g4.json)")
    ap.add_argument("--tianmu-checks", action="store_true", help="add Tianmu's hand-written checklists")
    ap.add_argument("--out", type=Path, help="output folder (default $GATE_OUT, else <work>/checks/clipcheck)")
    a = ap.parse_args(argv)
    W = a.work
    OUT = a.out or Path(os.environ.get("GATE_OUT") or checks_dir(W) / "clipcheck")
    G = load_checks(a.checks, a.tianmu_checks)
    Q = a.question.read_text()
    OUT.mkdir(parents=True, exist_ok=True)
    tl = {s["id"]: s for s in json.loads((W / "timeline.json").read_text())["shots"]}
    ids = [i for i in a.ids if (W / "clips" / f"{i}.mp4").exists()]
    found = qc(W, a.film, OUT, ids)
    used = {i: tl[i].get("head", 0) + tl[i]["dur"] + tl[i].get("tail", 0) for i in ids}
    with ThreadPoolExecutor(6) as pool:
        seen = dict(zip(ids, pool.map(lambda i: watch(W, G, Q, i, used[i]), ids)))
    for i in ids:
        faults = [f for f in (found.get(i) or []) if isinstance(f, dict) and f.get("kind") != "flash" and f.get("in_cut", True)]
        rec = {"id": i, "used": used[i], "qc": found.get(i), "gemini": seen[i]}
        (OUT / f"{i}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        g = seen[i]
        probs = [f"{p.get('at')}s {p.get('severity')}: {p.get('what')}" for p in g.get("problems", [])] if isinstance(g, dict) else []
        print(f"{i}: gemini={g.get('verdict') if isinstance(g, dict) else '?'} usable_until={g.get('usable_until')} "
              f"qc={[(f['kind'], f.get('seconds')) for f in faults]} | " + " ; ".join(probs)[:600], flush=True)


if __name__ == "__main__":
    main()
