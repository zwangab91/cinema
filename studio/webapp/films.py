"""A version's record as the studio site shows it: the film scene by scene and shot by shot.

A version (studio/store.py) holds the film on paper (film/film.py, film/shots.json), the cut's timeline
(timeline.json), the prompts as they were sent (notes/prompts.json for key frames, notes/clip_prompts.json for clips,
stills/prompts.json; for a run made through the model routes, the requests in journal/attempts.json), and every file by its key: key frames (media/stills/P08.png), clips (media/clips/P08.mp4), voice
parts, scores, and the renders (out/<film>.mp4, mixes/.../mix.flac). This module turns that into one JSON document for
the pages (studio/ui/src/types.ts, FilmView):

    acts    the film's acts with their times in the cut
    shots   each shot: its time in the cut, the poem line, the caption, the camera; its key frame (and the shot's other
            frames, such as a second pose), with the prompt that made it, the model and the cost; the takes set aside;
            its clip with its prompt; the voice parts heard in it; the site's notes on it (edits)
    renders the delivered films and mixes; notes: the version's notes (CHANGES.md ...); records: every record's name

Nothing is signed here: every media file is a link to /api/media/<object>, which the API answers with a signed link
(on Vercel) or the bytes (locally). Records written by older code, or a key-frame round without clips, give what they
have: a shot with no clip has clip None.
"""
from __future__ import annotations

import ast
import json
import os
import re
import time
import urllib.parse

from .. import ROOT

EDITS = "site/edits.json"  # the site's own record in a version: notes, verdicts, proposed prompts, frame marks
FILMS_DIR = ROOT / "films"
TEXT_NOTES = (".md", ".txt", ".json", ".py", ".srt")
IMAGE = (".png", ".jpg", ".jpeg", ".webp")
VIDEO = (".mp4", ".webm", ".mov")
AUDIO = (".wav", ".flac", ".mp3", ".m4a")
VERDICTS = ("keep", "fix", "retake")
SHOT_ID = re.compile(r"^[A-Z]{1,3}\d{2}[a-z]?$")


def media_link(obj: str) -> str:
    return "/api/media/" + urllib.parse.quote(obj, safe="/~-_.")


def rj(rec: dict, key: str):
    """A record parsed as JSON, or None."""
    text = (rec.get("records") or {}).get(key)
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def entry(rec: dict, rel: str) -> tuple[str, dict] | None:
    """A file or render of the version by the path it had in the work folder (stills/P08.png): (key, entry)."""
    files, renders = rec.get("files") or {}, rec.get("renders") or {}
    for key in ("media/" + rel, rel):
        if key in files:
            return key, files[key]
        if key in renders:
            return key, renders[key]
    return None


def item(rec: dict, rel: str, **more) -> dict | None:
    got = entry(rec, rel)
    if not got:
        return None
    key, e = got
    return {"key": key, "url": media_link(e["object"]), "bytes": int(e.get("bytes") or 0), **more}


def repo_film_dir(film: str) -> str | None:
    """The film in this repository a bucket folder belongs to: films/tianmu for tianmu or tianmu_full_nano-banana-3."""
    if not FILMS_DIR.is_dir():
        return None
    for d in sorted(os.listdir(FILMS_DIR), key=len, reverse=True):
        if (film == d or film.startswith(d + "_")) and (FILMS_DIR / d / "film.py").exists():
            return d
    return None


def _repo_json(slug: str | None, name: str):
    if not slug:
        return None
    try:
        with open(FILMS_DIR / slug / name, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def literal(source: str | None, name: str):
    """The value of a top-level `NAME = <literal>` in a film.py, read without running it (or None)."""
    if not source:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            try:
                return ast.literal_eval(node.value)
            except ValueError:
                return None
    return None


def film_source(rec: dict, slug: str | None) -> str | None:
    text = (rec.get("records") or {}).get("film/film.py")
    if text:
        return text
    if slug:
        try:
            return (FILMS_DIR / slug / "film.py").read_text(encoding="utf-8")
        except OSError:
            return None
    return None


def clean_edits(e) -> dict:
    """The site's edits, as kept: only known fields, of the right kinds and sizes (a draft is the browser's word)."""
    out: dict = {"format": 1, "shots": {}, "film": {}}
    if not isinstance(e, dict):
        return out
    film = e.get("film") if isinstance(e.get("film"), dict) else {}
    if isinstance(film.get("note"), str) and film["note"].strip():
        out["film"]["note"] = film["note"][:20000]
    for sid, s in list((e.get("shots") or {}).items())[:400] if isinstance(e.get("shots"), dict) else []:
        if not (isinstance(sid, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", sid) and isinstance(s, dict)):
            continue
        o: dict = {}
        for k, cap in (("note", 20000), ("still_prompt", 8000), ("video_prompt", 8000)):
            if isinstance(s.get(k), str) and s[k].strip():
                o[k] = s[k][:cap]
        if s.get("verdict") in VERDICTS:
            o["verdict"] = s["verdict"]
        marks = []
        for m in (s.get("marks") or [])[:200] if isinstance(s.get("marks"), list) else []:
            if not isinstance(m, dict) or not isinstance(m.get("frame"), int) or m["frame"] < 0:
                continue
            mk = {"frame": m["frame"], "where": m.get("where") if m.get("where") in ("film", "clip") else "film",
                  "note": (m.get("note") or "")[:4000] if isinstance(m.get("note"), str) else ""}
            if isinstance(m.get("render"), str):
                mk["render"] = m["render"][:300]
            marks.append(mk)
        if marks:
            o["marks"] = sorted(marks, key=lambda m: (m["where"], m["frame"]))
        if o:
            out["shots"][sid] = o
    return out


def edits_summary(e: dict) -> dict:
    shots = (e or {}).get("shots") or {}
    return {"shots": len(shots),
            "notes": sum(1 for s in shots.values() if s.get("note")),
            "prompts": sum(1 for s in shots.values() if s.get("still_prompt") or s.get("video_prompt")),
            "verdicts": {v: sum(1 for s in shots.values() if s.get("verdict") == v) for v in VERDICTS},
            "marks": sum(len(s.get("marks") or []) for s in shots.values()),
            "film_note": bool(((e or {}).get("film") or {}).get("note"))}


def describe_edits(e: dict) -> str:
    """'Notes on 3 shots, 2 proposed prompts, 1 to retake, 4 frame marks' (what Save Version says changed)."""
    s = edits_summary(e)
    parts = []
    if s["notes"]:
        parts.append(f"notes on {s['notes']} shot{'s' * (s['notes'] != 1)}")
    if s["prompts"]:
        parts.append(f"{s['prompts']} proposed prompt{'s' * (s['prompts'] != 1)}")
    for v in VERDICTS:
        n = s["verdicts"][v]
        if n:
            parts.append(f"{n} to {v}" if v != "keep" else f"{n} kept")
    if s["marks"]:
        parts.append(f"{s['marks']} frame mark{'s' * (s['marks'] != 1)}")
    if s["film_note"]:
        parts.append("a note on the film")
    return (", ".join(parts) or "no notes").capitalize()


def _acts(source: str | None, shots: list[dict]) -> list[dict]:
    names = {}
    for a in literal(source, "ACTS") or []:
        if isinstance(a, (list, tuple)) and len(a) >= 3:
            names[a[0]] = (a[1], a[2])
    out, seen = [], {}
    for s in shots:
        a = s.get("act") or ""
        if a not in seen:
            zh, en = names.get(a, ("", a.capitalize()))
            if a == "title" and not names.get(a):
                zh, en = "片名", "Title"
            seen[a] = {"id": a, "zh": zh, "en": en, "start": s["start"], "end": s["start"] + s["dur"], "shots": []}
            out.append(seen[a])
        act = seen[a]
        act["end"] = max(act["end"], s["start"] + s["dur"])
        act["shots"].append(s["id"])
    return out


def _journal_prompts(rec: dict) -> dict:
    """Key frames made through the model routes (studio/models): each accepted image's request, from the journal.

    A run that kept no notes/prompts.json (the comparison experiments) still has the exact prompt it sent there:
    journal/accepted.json names the attempt each key frame came from, journal/attempts.json holds its request."""
    accepted, attempts = rj(rec, "journal/accepted.json"), rj(rec, "journal/attempts.json")
    if not isinstance(accepted, dict) or not isinstance(attempts, dict):
        return {}
    out = {}
    for key, a in accepted.items():
        if not (isinstance(a, dict) and key.startswith("image:")):
            continue
        at = attempts.get(a.get("attempt_id") or "")
        req = at.get("request") if isinstance(at, dict) else None
        if not isinstance(req, dict) or not req.get("prompt"):
            continue
        made = at.get("created_at")
        out[key[len("image:"):]] = {
            "prompt": req["prompt"], "route": req.get("route") or a.get("requested_route"),
            "references": [r.removeprefix("image:") for r in req.get("references") or [] if isinstance(r, str)],
            "asked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(made)) if isinstance(made, (int, float)) else None}
    touched = rj(rec, "stills/accepted.json")   # a key frame edited after it was made (studio.models retouch)
    for fid, t in (touched.items() if isinstance(touched, dict) else []):
        if fid in out and isinstance(t, dict) and isinstance(t.get("retouch"), str):
            out[fid]["made"] = "then retouched: " + t["retouch"]
    return out


def build(rec: dict, latest: int | None = None, edits: dict | None = None) -> dict:
    """The film view of one version (see the module notes)."""
    area, film, version = rec.get("area"), rec.get("film"), rec.get("version")
    slug = repo_film_dir(film or "")
    paper = rj(rec, "film/shots.json") or _repo_json(slug, "shots.json") or {}
    timeline = rj(rec, "timeline.json") or {}
    source = film_source(rec, slug)
    fps = int(timeline.get("fps") or paper.get("fps") or 24)
    size = timeline.get("size") or paper.get("size") or [1920, 1080]
    by_id = {s["id"]: s for s in paper.get("shots") or [] if isinstance(s, dict) and s.get("id")}
    cut = [s for s in timeline.get("shots") or [] if isinstance(s, dict) and s.get("id")]
    order = cut or list(by_id.values())
    files = rec.get("files") or {}

    # the prompts as they were sent
    sent = rj(rec, "notes/prompts.json") or {}
    still_prompts = rj(rec, "stills/prompts.json") or {}
    journal_sent = _journal_prompts(rec)
    clip_sent: dict = {}
    for c in rj(rec, "notes/clip_prompts.json") or []:
        if isinstance(c, dict) and c.get("shot"):
            clip_sent[c["shot"]] = c
    takes: dict = {}
    for t in rj(rec, "notes/takes.json") or []:
        if isinstance(t, dict) and t.get("frame"):
            takes.setdefault(t["frame"], []).append(t)
    vo_by_shot: dict = {}
    for v in timeline.get("vo") or []:
        if isinstance(v, dict) and v.get("shot"):
            vo_by_shot.setdefault(v["shot"], []).append(v)

    # every key frame of the version, by the shot it belongs to (P08, and P08b: a second pose)
    frames_of: dict = {}
    for key in files:
        m = re.fullmatch(r"(?:media/)?stills/([A-Za-z0-9_]+)\.(png|jpg|jpeg|webp)", key)
        if m:
            fid = m.group(1)
            sid = re.sub(r"[a-z]$", "", fid) if SHOT_ID.match(fid) else fid
            frames_of.setdefault(sid, []).append(fid)

    def frame(fid: str, shot: dict) -> dict | None:
        got = None
        for ext in IMAGE:
            got = item(rec, f"stills/{fid}{ext}")
            if got:
                break
        if not got:
            return None
        info = sent.get(fid) if isinstance(sent.get(fid), dict) else journal_sent.get(fid) or {}
        sp = still_prompts.get(fid) if isinstance(still_prompts, dict) else None
        prompt = info.get("prompt") or (sp.get("prompt") if isinstance(sp, dict) else sp if isinstance(sp, str)
                                         else None)
        got.update({"id": fid, "prompt": prompt, "written": shot.get("still_prompt") if fid == shot.get("id") else None,
                    "route": info.get("route"), "cost": info.get("cost_usd"), "asked": info.get("asked_at"),
                    "since": info.get("in_this_folder_since_version"), "references": info.get("references") or [],
                    "made": info.get("made")})
        return {k: v for k, v in got.items() if v not in (None, [], "")}

    shots_out = []
    t = 0.0
    for s in order:
        sid = s["id"]
        p = by_id.get(sid, {})
        start = float(s.get("start", t) or 0.0)
        dur = float(s.get("dur") or s.get("seconds") or p.get("seconds") or 0.0)
        t = start + dur
        own = sorted(frames_of.get(sid, []), key=lambda f: (len(f), f))
        reuse = p.get("reuses_still")
        stills = [x for x in (frame(f, p) for f in own) if x]
        if not stills and reuse:
            stills = [x for x in (frame(f, p) for f in sorted(frames_of.get(reuse, []))) if x]
            for x in stills:
                x["reused"] = reuse
        clip = item(rec, f"clips/{sid}.mp4")
        c = clip_sent.get(sid) or {}
        if clip:
            clip.update({"prompt": c.get("prompt"), "written": p.get("video_prompt"), "route": c.get("route"),
                         "cost": c.get("cost_usd"), "seconds": c.get("seconds_asked"), "settings": c.get("settings"),
                         "asked": c.get("asked_at_utc"), "startFrame": (c.get("start_frame") or {}).get("id")})
            clip = {k: v for k, v in clip.items() if v not in (None, "", {})}
        voice = []
        for v in vo_by_shot.get(sid, []):
            got = item(rec, v.get("file") or f"voice/parts/{v.get('id')}.wav")
            if got:
                voice.append({**got, "id": v.get("id"), "t": v.get("t"), "dur": v.get("dur")})
        set_aside = []
        for tk in takes.get(sid, []) + [x for f in own if f != sid for x in takes.get(f, [])]:
            got = item(rec, tk["as_returned"]) if tk.get("as_returned") and not tk.get("in_use") else None
            if got:
                got.update({"frame": tk.get("frame"), "prompt": tk.get("prompt"), "route": tk.get("route"),
                            "cost": tk.get("cost_usd"), "asked": tk.get("asked_at"), "version": tk.get("made_in_version")})
                set_aside.append(got)
        shots_out.append({
            "id": sid, "act": s.get("act") or p.get("act") or "", "start": round(start, 4), "dur": round(dur, 4),
            "transition": s.get("trans") or p.get("transition"), "line": {"zh": p.get("line_zh"), "en": p.get("line_en"),
                                                                         "at": p.get("line_at")},
            "caption": p.get("caption"), "camera": p.get("camera"), "spoken": p.get("spoken_on_camera"),
            "atmosphere": p.get("atmosphere") or [], "ambience": p.get("ambience") or [],
            "effects": p.get("effects") or [], "stills": stills, "takes": set_aside, "clip": clip, "voice": voice})

    renders = []
    for key, e in sorted((rec.get("renders") or {}).items()):
        ext = os.path.splitext(key)[1].lower()
        kind = "video" if ext in VIDEO else "audio" if ext in AUDIO else "other"
        if kind != "other":
            renders.append({"key": key, "url": media_link(e["object"]), "bytes": int(e.get("bytes") or 0),
                            "kind": kind, "name": os.path.basename(key) if not key.endswith("/mix.flac")
                            else key.split("/")[-2]})
    notes = []
    for key in sorted(k for k in (rec.get("records") or {}) if k.startswith("notes/")):
        notes.append({"key": key, "kind": "text", "bytes": len(rec["records"][key].encode("utf-8"))})
    for key, e in sorted(files.items()):
        if key.startswith(("media/notes/", "notes/")) and key.lower().endswith(IMAGE):
            notes.append({"key": key, "kind": "image", "url": media_link(e["object"]), "bytes": int(e.get("bytes") or 0)})
    records = [{"key": k, "bytes": len(v.encode("utf-8"))} for k, v in sorted((rec.get("records") or {}).items())]
    edits = clean_edits(edits if edits is not None else rj(rec, EDITS))
    music = [{k: m.get(k) for k in ("id", "t0", "t1")} for m in timeline.get("music") or [] if isinstance(m, dict)]
    titles = []
    for x in timeline.get("titles") or []:
        if isinstance(x, dict):
            titles.append({"kind": x.get("kind"), "t0": x.get("t0"), "t1": x.get("t1"),
                           "text": [a for a in x.get("args") or [] if isinstance(a, str)][:3]})
    p = rec.get("parent")
    return {
        "key": f"{area}/{film}", "area": area, "film": film, "version": version, "latest": latest or version,
        "meta": {"saved": rec.get("saved"), "by": rec.get("by"), "what": rec.get("what"), "note": rec.get("note"),
                 "commit": rec.get("commit"), "link": rec.get("link"), "session": rec.get("session"),
                 "parent": f"{p['area']}/{p['film']}@{p['version']}" if p else None, "label": rec.get("label"),
                 "restoredFrom": rec.get("restoredFrom"), "basedOn": rec.get("basedOn"),
                 "files": len(files), "renders": len(rec.get("renders") or {}),
                 "bytes": sum(int(e.get("bytes") or 0) for e in list(files.values()) +
                              list((rec.get("renders") or {}).values()))},
        "title": {"zh": paper.get("title") or literal(source, "TITLE_ZH"),
                  "en": paper.get("title_en") or literal(source, "TITLE_EN")},
        "fps": fps, "size": size,
        "duration": float(timeline.get("duration") or paper.get("seconds") or t),
        "acts": _acts(source, shots_out), "shots": shots_out, "music": music, "titles": titles,
        "renders": renders, "notes": notes, "records": records, "edits": edits, "repoFilm": slug,
    }


def record_text(rec: dict, key: str) -> str | None:
    return (rec.get("records") or {}).get(key)
