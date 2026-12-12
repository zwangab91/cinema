"""Exports for people and for other tools.

    python -m studio.cli export films/tianmu

Writes next to film.py:
    screenplay.md    the film on paper: acts, shots, lines, sound
    shots.json       every shot with ready-to-use prompts for a video model
    subtitles.srt    bilingual subtitles timed to the finished cut (needs a timeline)
"""
import argparse
import json

from . import load_film, timeline, work_dir

CAMERA = {
    "push": "Push In at slow speed", "push_slow": "Push In with small amplitude at slow speed", "pull": "Pull Out at slow speed",
    "pull_big": "Pull Out with large amplitude, rising", "truck_l": "Truck Left at slow speed", "truck_r": "Truck Right at slow speed",
    "ped_up": "Pedestal Up at slow speed", "ped_down": "Pedestal Down at slow speed", "tilt_up": "Tilt Up at slow speed",
    "arc_l": "Arc Shot to the left with small amplitude", "arc_r": "Arc Shot to the right with small amplitude",
    "roll_cw": "Roll clockwise with small amplitude", "handheld": "Handheld, with small-amplitude Shake", "static": "Static",
}


def video_prompt(film, s):
    """A complete prompt for a text/image-to-video model (MiniMax H3, Veo, Wan ...)."""
    bits = [film.STYLE_VIDEO + ".", s["video"]]
    if s["motion"]:
        bits.append(s["motion"])
    bits.append(f"Camera: {CAMERA.get(s['cam'], s['cam'])}.")
    if s["sound"]:
        bits.append(f"Sound: {s['sound']}")
    return " ".join(bits)


def stamp(t):
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)) % 1000:03d}"


def export(film):
    d = film.__dir_path__
    tl = timeline.build(film)
    at = {s["id"]: s for s in tl["shots"]}
    poem = film.poem_parts()
    acts = {a[0]: a for a in film.ACTS}

    shots = []
    for s in film.all_shots():
        line = poem.get(s["vo"]) or film.DIALOGUE.get(s["vo"]) or {}
        shots.append(dict(
            id=s["id"], act=s["act"], start=at[s["id"]]["start"], seconds=at[s["id"]]["dur"], transition=s["trans"],
            line_zh=line.get("zh") or line.get("text"), line_en=line.get("en"), line_at=s["vo_at"] if s["vo"] else None,
            spoken_on_camera=list(s["say"]) if s["say"] else None, caption=list(s["card"]) if s["card"] else None,
            still_prompt=s["still"] or None, reuses_still=s["reuse"], video_prompt=video_prompt(film, s), camera=s["cam"],
            atmosphere=s["fx"], ambience=s["amb"], effects=[list(e) for e in s["sfx"]]))
    (d / "shots.json").write_text(json.dumps(dict(title=film.TITLE_ZH, title_en=film.TITLE_EN, fps=film.FPS, size=list(film.SIZE),
                                                  seconds=tl["duration"], shots=shots), ensure_ascii=False, indent=1) + "\n")

    m, sec = divmod(tl["duration"], 60)
    md = [f"# {film.TITLE_ZH}", "", f"**{film.TITLE_EN} — {film.SUBTITLE_EN}**  ", f"{film.AUTHOR_ZH} · {film.AUTHOR_EN}", "",
          f"Running time {int(m)}:{int(sec):02d} · {len(shots)} shots · {film.SIZE[0]}×{film.SIZE[1]} at {film.FPS} fps", "",
          "Every line of the poem is recited once, in order, over the shot that pictures it. "
          "The prologue and the three spoken lines outside the poem set the scene: Li Bai, dismissed from the court in 744, "
          "tells the dream to friends at a farewell banquet the following year.", ""]
    last = None
    for s, x in zip(film.all_shots(), shots):
        if s["act"] != last:
            last = s["act"]
            head = f"{acts[last][1]} — {acts[last][2]}" if last in acts else "片名 — Title"
            md += ["", f"## {head}", ""]
        t = x["start"]
        md.append(f"### {s['id']} · {int(t // 60)}:{t % 60:04.1f} · {x['seconds']:.1f} s")
        if x["line_zh"]:
            who = {"eunuch": "宦官 Eunuch: ", "friend": "友人 Friend: ", "libai_intro": "李白 Li Bai: "}.get(s["vo"], "")
            md += ["", f"> {who}**{x['line_zh']}**  ", f"> *{x['line_en']}*"]
        if x["caption"]:
            md += ["", f"Caption: {x['caption'][0]} — {x['caption'][1]}"]
        md += ["", s["video"]]
        if s["motion"]:
            md.append(f"*Movement:* {s['motion']}  ")
        md.append(f"*Camera:* {CAMERA.get(s['cam'], s['cam'])}. *Sound:* {s['sound']}")
        md.append("")
    md += ["", "## Music cues", "", "| Cue | From | To | Tempo | Brief |", "|---|---|---|---|---|"]
    for c in film.CUES:
        md.append(f"| {c['id']} | {c['first']} | {c['last']} | {c['bpm']} bpm | {c['prompt']} |")
    (d / "screenplay.md").write_text("\n".join(md) + "\n")

    srt, k = [], 1
    for e in sorted(tl["titles"], key=lambda e: e["t0"]):
        if e["kind"] in ("sub", "card"):
            srt += [str(k), f"{stamp(max(0, e['t0']))} --> {stamp(e['t1'])}", e["args"][0], e["args"][1], ""]
            k += 1
    (d / "subtitles.srt").write_text("\n".join(srt))
    print(f"wrote screenplay.md, shots.json, subtitles.srt in {d}" + ("  (timings estimated: no narration yet)" if tl["voice_estimated"] else ""))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export"])
    ap.add_argument("film")
    a = ap.parse_args(argv)
    export(load_film(a.film))


if __name__ == "__main__":
    main()
