"""Turn the shot list plus the measured narration into one timeline.

Shot lengths start from the nominal ``dur`` in film.py and stretch where a
spoken line needs more room; everything else (subtitles, cards, glosses,
ambience, spot effects, music cues) is placed relative to the shots.

    python -m studio.timeline films/tianmu      # writes work/<slug>/timeline.json
"""
import argparse
import json
import sys

from . import load_film, sounds, work_dir
from .routes import FilmError

XFADE = {"dissolve": 1.0, "dissolve_long": 2.2}
BLACK_OUT = 1.2       # the fade to black before a shot that opens on black
FADE_FROM = {"fade_in": ("black", 2.4), "fade_in_fast": ("black", 0.9), "white_in": ("white", 2.0), "flash": ("white", 0.4)}
DIP_OUT = {"fade_in": ("black", 1.0), "fade_in_fast": ("black", 0.5), "white_in": ("white", 1.0)}  # the shot before fades out
VO_TAIL = 1.5          # picture held after a line ends
SUB_LEAD, SUB_TAIL = 0.12, 1.1
# what the sound of a film mixed by studio.mix is made of: studio.samples' recordings and studio.foley's synthesis
SOUND_CREDIT = "Freesound 采录，每条均为 CC0 1.0 (据 FSD50K 元数据) · 程序合成"


def credit_rows(film):
    """The end credits. The poem is the film's own: film.CREDITS["poem"] where it gives one, else
    "<AUTHOR_ZH>《<TITLE_ZH>》". Picture, recitation and score name the models the film chose (studio/models.toml);
    sound is the studio's library unless film.CREDITS["sound"] says otherwise."""
    from . import plan  # plan builds on the timeline
    picture, recitation, score = plan.credit_rows(film)
    cred = getattr(film, "CREDITS", None) or {}
    return [
        ("原诗", "Poem", cred.get("poem") or f"{film.AUTHOR_ZH}《{film.TITLE_ZH}》"),
        ("画面", "Picture", picture),
        ("朗诵", "Recitation", recitation),
        ("配乐", "Score", score),
        ("音效", "Sound", cred.get("sound") or SOUND_CREDIT),
        ("英译 · 剪辑", "Translation & edit", "Claude Code"),
    ]


def load_voice(film):
    p = work_dir(film.SLUG) / "voice" / "voice.json"
    if p.exists():
        return json.loads(p.read_text())
    # no narration yet: estimate so the rest of the pipeline can be laid out
    parts = {pid: dict(file=None, dur=round(0.42 * len(d["zh"]) + 0.3, 2), pause_at=None) for pid, d in film.poem_parts().items()}
    if "17a" in parts:
        parts["17a"]["pause_at"] = 1.7
    lines = {k: dict(file=None, dur=round(0.3 * len(d["text"]) + 0.5, 2)) for k, d in film.DIALOGUE.items()}
    return dict(parts=parts, lines=lines, estimated=True)


def build(film):
    sounds.check(film)     # an ambience or effect the studio has not got stops here, not at the mix
    fps = film.FPS
    q = lambda t: round(t * fps) / fps
    voice = load_voice(film)
    poem = film.poem_parts()
    shots = film.all_shots()
    tl = dict(fps=fps, size=list(film.SIZE), shots=[], vo=[], titles=[], sfx=[], amb=[], music=[],
              voice_estimated=bool(voice.get("estimated")))
    t = 0.0
    carry = 0.0  # seconds of a spoken line still running when this shot starts
    seen_acts = set()
    acts = {a[0]: a for a in film.ACTS}
    for i, s in enumerate(shots):
        black = float(s.get("black") or 0.0)
        if black:
            # seconds of black before the shot, with its card on it ("两年后　东鲁"): the shot before fades out
            # into it, and the shot fades in after it (give it trans="fade_in")
            if tl["shots"]:
                tl["shots"][-1]["out_fade"] = ["black", BLACK_OUT]
            if s["card"]:
                tl["titles"].append(dict(kind="slate", t0=q(t + 0.4), t1=q(t + black - 0.1), fin=0.6, fout=0.6,
                                         args=list(s["card"])))
            t = q(t + black)
        dur = float(s["dur"])
        v = None
        if s["vo"]:
            v = voice["parts"].get(s["vo"]) or voice["lines"][s["vo"]]
            if s["cut_on_pause"] and v.get("pause_at"):
                dur = s["vo_at"] + v["pause_at"]  # cut in the breath; the line runs on over the next shot
                next_carry = v["dur"] - v["pause_at"]
            else:
                dur = max(dur, s["vo_at"] + v["dur"] + VO_TAIL)
                next_carry = 0.0
        else:
            next_carry = 0.0
        dur = q(max(dur, carry + VO_TAIL + 0.5))
        trans = s["trans"]
        x = XFADE.get(trans, 0.0)
        shot = dict(id=s["id"], act=s["act"], start=q(t), dur=dur, trans=trans, xfade=x, head=x / 2, tail=0.0,
                    fade=list(FADE_FROM[trans]) if trans in FADE_FROM else None, out_fade=None)
        if s.get("clip_in"):  # the clip starts this many frames in (studio.edit); absent, from its first frame
            shot["clip_in"] = int(s["clip_in"])
        if s.get("flip"):  # the clip mirrored left to right (studio.edit), for the screen direction of the scene
            shot["flip"] = True
        if tl["shots"] and x:
            tl["shots"][-1]["tail"] = x / 2
        if tl["shots"] and trans in DIP_OUT and not tl["shots"][-1]["out_fade"]:
            # a dip: the shot before goes to black (or white) before this one comes up out of it, never a hard cut to it
            tl["shots"][-1]["out_fade"] = list(DIP_OUT[trans])
        tl["shots"].append(shot)

        # narration and its subtitle
        if v:
            t0 = q(t + s["vo_at"])
            tl["vo"].append(dict(id=s["vo"], file=v["file"], t=t0, dur=v["dur"], shot=s["id"]))
            if s["vo"] in poem:
                zh, en = poem[s["vo"]]["zh"], poem[s["vo"]]["en"]
            else:
                zh, en = film.DIALOGUE[s["vo"]]["text"], film.DIALOGUE[s["vo"]]["en"]
            sub = dict(kind="sub", t0=t0 - SUB_LEAD, t1=max(t0 + v["dur"] + SUB_TAIL, t0 + 2.8), fin=0.35, fout=0.6, args=[zh, en])
            if s.get("sub_top"):  # the shot's action is at the bottom of the frame: the line goes at the top
                sub["top"] = True
            tl["titles"].append(sub)
            if s["gloss"]:
                g0 = t0 + 0.4
                tl["titles"].append(dict(kind="gloss", t0=g0, t1=min(t + dur - 0.3, g0 + 6.5), fin=0.7, fout=0.8, args=list(film.GLOSS[s["gloss"]])))
        if s["card"] and not black:
            c0 = t + 1.6
            tl["titles"].append(dict(kind="card", t0=c0, t1=min(t + dur - 0.7, c0 + 6.2), fin=0.9, fout=0.9, args=list(s["card"])))
        if s["act"] in acts and s["act"] not in seen_acts:
            seen_acts.add(s["act"])
            if s["act"] != "prologue":
                # the chapter mark leaves before the shot's first line comes up (two captions at once split the eye),
                # but stays at least 2.6 s
                a1 = t + 4.6 if not v else max(t + 3.3, min(t + 4.6, q(t + s["vo_at"]) - SUB_LEAD - 0.1))
                tl["titles"].append(dict(kind="act", t0=t + 0.7, t1=a1, fin=0.8, fout=0.9, args=[acts[s["act"]][1], acts[s["act"]][2]]))
        if s["id"] == "TITLE":
            tl["titles"].append(dict(kind="title", t0=t + 1.2, t1=t + dur - 0.6, fin=2.2, fout=1.4, args=[]))

        for name, at, gain in s["sfx"]:
            tl["sfx"].append(dict(name=name, t=q(t + at), gain=gain, shot=s["id"]))
        for name in s["amb"]:
            tl["amb"].append(dict(name=name, t0=t, t1=t + dur))
        t += dur
        carry = next_carry

    # end: the last shot fades out, then the poem and the credits on black
    last = tl["shots"][-1]
    last["out_fade"] = ["black", 3.0]
    cred = dict(film.CREDITS)
    c0 = t
    tl["credits"] = dict(t0=c0, dur=cred["dur"])
    # the page that names the models and carries the disclosure; film.CREDITS["card"] = False leaves it out, and the
    # end card follows the poem page at once (give CREDITS a "dur" about 14.5 s shorter to keep the end card's length)
    card = cred.get("card", True)
    end0 = c0 + (34.5 if card else 20.0)
    if not card and c0 + cred["dur"] - 1.0 - end0 < 2.0:
        raise FilmError(f"CREDITS: dur {cred['dur']} leaves the end card under 2 s")
    tl["titles"] += [dict(kind="poem", t0=c0 + 1.0, t1=c0 + 19.0, fin=2.0, fout=1.5, args=[])]
    if card:
        tl["titles"] += [dict(kind="credits", t0=c0 + 20.0, t1=c0 + 33.5, fin=1.5, fout=1.5,
                              args=[credit_rows(film), list(cred["disclosure"])])]
    tl["titles"] += [dict(kind="end", t0=end0, t1=c0 + cred["dur"] - 1.0, fin=1.5, fout=2.0, args=[])]
    tl["duration"] = q(c0 + cred["dur"])

    # merge ambience runs that continue across cuts
    runs = {}
    for a in tl["amb"]:
        r = runs.setdefault(a["name"], [])
        if r and abs(r[-1][1] - a["t0"]) < 1e-3:
            r[-1][1] = a["t1"]
        else:
            r.append([a["t0"], a["t1"]])
    tl["amb"] = sorted((dict(name=n, t0=a, t1=b) for n, rr in runs.items() for a, b in rr), key=lambda d: d["t0"])

    # music cues span their shots; a cue's level is film.CUES' unless the maker set another (production.json cue_gain)
    from . import plan
    prod = plan.production(film)
    levels = prod["cue_gain"]
    # a shot's colour grade (production.json grade, an ASC CDL set from the studio site) goes with it to studio.edit
    for s in tl["shots"]:
        g = prod.get("grade", {}).get(s["id"])
        if g and (g["slope"], g["offset"], g["power"], g["sat"]) != ([1, 1, 1], [0, 0, 0], [1, 1, 1], 1):
            s["grade"] = g
    start = {s["id"]: s["start"] for s in tl["shots"]}
    end = {s["id"]: s["start"] + s["dur"] for s in tl["shots"]}
    start["CREDITS"], end["CREDITS"] = tl["credits"]["t0"], tl["duration"]
    end["END"] = tl["duration"]
    for c in film.CUES:
        t0 = start[c["first"]] + c.get("at", 0.0)
        t1 = min(tl["duration"], end[c["last"]] + c.get("tail", 3.0))
        tl["music"].append(dict(id=c["id"], t0=q(t0), t1=q(t1), fin=c.get("fin", 2.0), fout=c.get("fout", 3.0),
                                gain=levels.get(c["id"], c.get("gain", 0.0)), length=int(t1 - t0 + 3)))
    return tl


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    try:
        tl = build(film)
    except FilmError as e:      # something in film.py to put right (a sound the studio has not got ...)
        print(f"studio.timeline: {e}", file=sys.stderr)
        return 2
    out = work_dir(film.SLUG) / "timeline.json"
    out.write_text(json.dumps(tl, ensure_ascii=False, indent=1))
    m, s = divmod(tl["duration"], 60)
    print(f"{out}: {len(tl['shots'])} shots, {int(m)}:{s:04.1f}" + ("  (narration lengths estimated)" if tl["voice_estimated"] else ""))
    for c in tl["music"]:
        print(f"  {c['id']}: {c['t0']:7.2f} -> {c['t1']:7.2f}  ({c['length']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
