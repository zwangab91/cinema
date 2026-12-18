"""The production stages of a version, as the studio site shows them: built from the version's records only.

    voice   every spoken line (the poem's units, then film.DIALOGUE): its text, how it is to be said, the parts of the
            cut it was split into, and its takes in this version with the transcription's word on each
    cues    every score cue: its span in the cut, level and fades, what it was asked for, and its takes with the
            listening model's ratings (score/score.json)
    cast    the characters: the lead (film.LIBAI), the speakers of film.DIALOGUE and those given a sheet
            (PRODUCTION cast); each one's reference sheet (stills/REF_<id>.png), earlier sheets, the shots whose key
            frames were drawn from it, the lines it speaks and its provider voice
    style   the film's look as text: film.py's constants, and the key-frame prompt's lead and tail in studio/stills.py
    routes  every route of studio/models.toml that a retake can be asked of, with its price
    runs    how the asks are run (python -m studio.webapp apply ...); `local` is set by the server that can run them

And for GET /api/takes: `refs`, every take file of one version by the slot it fills ("speech:u05", "image:B11").

Everything here is plain Python: it is served on Vercel, which has no numpy, PIL or torch. film.py and
studio/stills.py are read with ast (films.constants), never run, with the film's fixes laid over film.py's values
(films.film_fixes): what the studio loads. A version without a record gives an empty list.
"""
from __future__ import annotations

import os
import re
import time

from .. import ROOT
from . import films as F

STILLS_PY = ROOT / "studio" / "stills.py"
UNIT_NAME = {"gemini_usd": "$", "fal_usd": "$", "runway_credits": "credits", "local_compute_seconds": "machine time"}
PER = {"image": "image", "video": "second", "speech": "line", "music": "cue"}
DEFAULT_BUDGET = 5   # dollars, as Paperwing's per-film budget


# ------------------------------------------------------------------------------------------------ the journal
def _usd(x) -> float | None:
    return round(float(x), 6) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _when(t) -> str | None:
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    if isinstance(t, str) and t:
        return t.replace(" ", "T") + ("Z" if re.fullmatch(r"[\d-]+ [\d:]+", t) else "")
    return None


def journal_index(rec: dict) -> dict:
    """{work-folder path: what is known of the file's request}: route, cost (dollars), asked, prompt, settings, the
    request id. From the journal (attempts.json, accepted.json, spend.json) and the notes a run kept
    (notes/speech_prompts.json, notes/music_prompts.json)."""
    attempts = F.rj(rec, "journal/attempts.json")
    accepted = F.rj(rec, "journal/accepted.json")
    spend = F.rj(rec, "journal/spend.json")
    attempts = attempts if isinstance(attempts, dict) else {}
    accepted = accepted if isinstance(accepted, dict) else {}
    cost: dict = {}
    for r in spend if isinstance(spend, list) else []:
        if isinstance(r, dict) and str(r.get("unit") or "").endswith("_usd") and _usd(r.get("amount")) is not None:
            cost[r.get("attempt_id")] = round(cost.get(r.get("attempt_id"), 0) + r["amount"], 6)
    out: dict = {}

    def put(path, info):
        if isinstance(path, str) and path:
            have = out.setdefault(path, {})
            for k, v in info.items():
                if v not in (None, "", {}) and have.get(k) in (None, "", {}):
                    have[k] = v

    def of_attempt(aid, a):
        req = a.get("request") if isinstance(a.get("request"), dict) else {}
        return {"request": req.get("id"), "route": req.get("route"), "prompt": req.get("prompt"),
                "settings": req.get("settings") if isinstance(req.get("settings"), dict) else None,
                "cost": cost.get(aid), "asked": _when(a.get("created_at"))}

    for aid, a in attempts.items():
        if isinstance(a, dict):
            info = of_attempt(aid, a)
            asset = a.get("asset") if isinstance(a.get("asset"), dict) else {}
            put(asset.get("path"), info)
            put(a.get("review_file"), info)
    for rid, r in accepted.items():
        if not isinstance(r, dict):
            continue
        a = attempts.get(r.get("attempt_id") or "")
        info = of_attempt(r.get("attempt_id"), a) if isinstance(a, dict) else {}
        info = {**info, "request": rid, "route": info.get("route") or r.get("requested_route")}
        put(r.get("path"), info)
        put((r.get("original") or {}).get("path") if isinstance(r.get("original"), dict) else None, info)
    for name in ("notes/speech_prompts.json", "notes/music_prompts.json", "notes/prompts_sent.json"):
        for n in F.rj(rec, name) or []:
            if isinstance(n, dict):
                put(n.get("returned"), {"request": n.get("request"), "route": n.get("route"), "prompt": n.get("prompt"),
                                        "settings": n.get("settings") if isinstance(n.get("settings"), dict) else None,
                                        "cost": _usd(n.get("cost_usd")), "asked": _when(n.get("asked_at_utc"))})
    return out


def installed_originals(rec: dict) -> set:
    """journal/media/ files whose installed copy (voice/raw/..., score/takes/...) is in the version: shown once."""
    accepted = F.rj(rec, "journal/accepted.json")
    files = rec.get("files") or {}
    out = set()
    for r in (accepted or {}).values() if isinstance(accepted, dict) else []:
        if isinstance(r, dict) and isinstance(r.get("original"), dict) and isinstance(r.get("path"), str) \
                and ("media/" + r["path"] in files or r["path"] in files):
            out.add(r["original"].get("path"))
    return out


# ------------------------------------------------------------------------------------------------ files by slot
VOICE_RAW = re.compile(r"voice/raw/(old/)?(?P<line>[A-Za-z0-9_]+?)_t(?P<k>p?\d+)(?:\.\d+)?\.(?:wav|mp3|flac)")
VOICE_PART = re.compile(r"voice/parts/(?P<p>[A-Za-z0-9_]+)\.wav")
SCORE_TAKE = re.compile(r"score/takes/(old/)?(?P<cue>[A-Za-z0-9]+)_s(?P<k>p?\d+)(?:\.\d+)?\.(?:wav|mp3|flac)")
SCORE_CUE = re.compile(r"score/(?P<cue>[A-Za-z0-9]+)\.wav")
STILL = re.compile(r"stills/(old/)?(?P<stem>[A-Za-z0-9_]+?)(?:\.\d+)?\.(?:png|jpg|jpeg|webp)")
CLIP = re.compile(r"clips/(old/)?(?P<stem>[A-Za-z0-9_]+?)(?:\.\d+)?\.(?:mp4|webm|mov)")
RETURNED = re.compile(r"journal/media/(?P<cap>image|video|speech|music)-(?P<name>[A-Za-z0-9_]+)\.[0-9a-f]{8,64}\.\w+")


def _frame_id(stem: str) -> str:
    """stills/old/A01_1.png -> A01, B01b_twoheads -> B01b, REF_libai -> REF_libai (a sheet keeps its name)."""
    if stem.startswith("REF_"):
        return re.sub(r"_\d+$", "", stem)
    return stem.split("_", 1)[0]


def classify(rel: str) -> tuple[str, str, bool] | None:
    """(slot, take, in use) of a work-folder file, or None for a file that is no take of anything."""
    m = VOICE_RAW.fullmatch(rel)
    if m:
        return f"speech:{m['line']}", os.path.splitext(rel.rsplit("/", 1)[1])[0], False
    m = VOICE_PART.fullmatch(rel)
    if m:
        return f"part:{m['p']}", m["p"], True
    m = SCORE_TAKE.fullmatch(rel)
    if m:
        return f"music:{m['cue']}", os.path.splitext(rel.rsplit("/", 1)[1])[0], False
    m = SCORE_CUE.fullmatch(rel)
    if m:
        return f"music:{m['cue']}", m["cue"], True
    m = STILL.fullmatch(rel)
    if m:
        return f"image:{_frame_id(m['stem'])}", os.path.splitext(rel.rsplit("/", 1)[1])[0], not m.group(1)
    m = CLIP.fullmatch(rel)
    if m:
        return f"video:{m['stem'].split('_', 1)[0]}", os.path.splitext(rel.rsplit("/", 1)[1])[0], not m.group(1)
    m = RETURNED.fullmatch(rel)
    if m:
        name = m["name"]
        if m["cap"] in ("speech", "music"):
            slot = re.sub(r"_[ts]\d+$", "", name)
        else:
            slot = _frame_id(name) if m["cap"] == "image" else name
        return f"{m['cap']}:{slot}", name, False
    return None


def chosen_takes(rec: dict) -> dict:
    """{slot: take file name} the version uses: voice.json's report (the take each line's parts were cut from) and
    score.json's first take of each cue."""
    out = {}
    vj = F.rj(rec, "voice/voice.json") or {}
    for r in vj.get("report") or [] if isinstance(vj, dict) else []:
        if isinstance(r, dict) and isinstance(r.get("take"), str):
            line = f"u{r['unit']:02d}" if isinstance(r.get("unit"), int) else r.get("line")
            if line:
                out[f"speech:{line}"] = r["take"]
    sj = F.rj(rec, "score/score.json") or {}
    for cue, rows in sj.items() if isinstance(sj, dict) else []:
        if isinstance(rows, list) and rows and isinstance(rows[0], dict) and isinstance(rows[0].get("take"), str):
            out[f"music:{cue}"] = rows[0]["take"]
    return out


def refs(rec: dict) -> list[dict]:
    """Every take of the version, by slot (TakeRef in studio/ui/src/types.ts). key: the object in the bucket, which
    names the take whichever version it came from; record: its key in this version."""
    files = rec.get("files") or {}
    jinfo, shown_once = journal_index(rec), installed_originals(rec)
    chosen = chosen_takes(rec)
    shas: dict = {}
    for key, e in files.items():
        rel = key[6:] if key.startswith("media/") else key
        got = classify(rel)
        if got and got[0].startswith("music:") and SCORE_TAKE.fullmatch(rel) and not SCORE_TAKE.fullmatch(rel)[1]:
            shas.setdefault(got[0], {})[e.get("sha256")] = rel.rsplit("/", 1)[1]
    out = []
    for key, e in sorted(files.items()):
        rel = key[6:] if key.startswith("media/") else key
        got = classify(rel)
        if not got or rel in shown_once or not isinstance(e, dict) or not e.get("object"):
            continue
        slot, take, in_use = got
        name = rel.rsplit("/", 1)[1]
        if slot in chosen and not in_use:
            in_use = name == chosen[slot] and "/old/" not in rel and rel.startswith(("voice/raw/", "score/takes/"))
        if SCORE_CUE.fullmatch(rel) and e.get("sha256") in shas.get(slot, {}):
            continue        # the cue in place is a copy of one of its takes, which is shown (as chosen)
        if SCORE_TAKE.fullmatch(rel) and slot not in chosen:
            cue = files.get(f"media/score/{slot[6:]}.wav") or files.get(f"score/{slot[6:]}.wav") or {}
            in_use = bool(cue) and cue.get("sha256") == e.get("sha256") and "/old/" not in rel
        info = jinfo.get(rel) or {}
        r = {"key": e["object"], "url": F.media_link(e["object"]), "bytes": int(e.get("bytes") or 0), "slot": slot,
             "file": rel, "record": key, "area": rec.get("area"), "film": rec.get("film"),
             "version": rec.get("version"), "take": take, "chosen": bool(in_use)}
        if info.get("route"):
            r["route"] = info["route"]
        out.append(r)
    return out


# ------------------------------------------------------------------------------------------------ voice
def _poem_lines(source, fixes=None) -> list[dict]:
    poem = F.literal(source, "POEM", fixes) or []
    delivery = F.literal(source, "DELIVERY", fixes) or {}
    lines = []
    for u in poem if isinstance(poem, list) else []:
        if not (isinstance(u, (list, tuple)) and len(u) == 2 and isinstance(u[0], int) and isinstance(u[1], list)):
            continue
        unit, parts = u
        parts = [p for p in parts if isinstance(p, (list, tuple)) and len(p) >= 3]
        text = "".join(str(p[1]) for p in parts)
        say = "".join(str(p[3]) if len(p) > 3 else str(p[1]) for p in parts)
        lines.append({"id": f"u{unit:02d}", "kind": "poem", "unit": unit, "speaker": "libai", "text": text or None,
                      "say": say if say and say != text else None,
                      "en": " ".join(str(p[2]) for p in parts) or None,
                      "delivery": delivery.get(unit) or delivery.get(str(unit)) or delivery.get("default")
                      if isinstance(delivery, dict) else None,
                      "_parts": [str(p[0]) for p in parts]})
    for key, d in (F.literal(source, "DIALOGUE", fixes) or {}).items():
        if isinstance(d, dict):
            lines.append({"id": key, "kind": "dialogue", "speaker": d.get("voice") or key, "text": d.get("text"),
                          "say": None, "en": d.get("en"), "delivery": d.get("style"), "_parts": [key]})
    return lines


def voice(rec: dict, source: str | None, timeline: dict, jinfo: dict, production: dict,
          fixes: dict | None = None) -> list[dict]:
    vj = F.rj(rec, "voice/voice.json") or {}
    vj = vj if isinstance(vj, dict) else {}
    report: dict = {}
    for r in vj.get("report") or []:
        if isinstance(r, dict):
            line = f"u{r['unit']:02d}" if isinstance(r.get("unit"), int) else r.get("line")
            if isinstance(line, str):
                report[line] = r
    lines = _poem_lines(source, fixes)
    known = {ln["id"] for ln in lines}
    takes_of: dict = {}
    for key, e in (rec.get("files") or {}).items():
        rel = key[6:] if key.startswith("media/") else key
        got = classify(rel)
        if got and got[0].startswith("speech:"):
            takes_of.setdefault(got[0][7:], []).append((key, rel))
    for line in sorted(set(takes_of) - known):     # takes of a line film.py does not have (or no film.py)
        lines.append({"id": line, "kind": "poem" if re.fullmatch(r"u\d+", line) else "dialogue",
                      "speaker": "libai" if re.fullmatch(r"u\d+", line) else line, "text": None, "say": None,
                      "en": None, "delivery": None, "_parts": []})
    deliveries = production.get("deliveries") or {}
    at = {v.get("id"): v for v in timeline.get("vo") or [] if isinstance(v, dict)}
    shown_once = installed_originals(rec)
    out = []
    for ln in lines:
        lid = ln["id"]
        if isinstance(deliveries.get(lid), str):
            ln["delivery"] = deliveries[lid]
        parts = []
        for pid in ln.pop("_parts"):
            p = (vj.get("parts") or {}).get(pid) or (vj.get("lines") or {}).get(pid) or {}
            got = F.item(rec, p.get("file") or f"voice/parts/{pid}.wav") if isinstance(p, dict) else None
            if got:
                v = at.get(pid) or {}
                parts.append({"id": pid, "key": got["key"], "url": got["url"], "t": v.get("t"),
                              "dur": p.get("dur") or v.get("dur"), "shot": v.get("shot")})
        r = report.get(lid) or {}
        others = {o.get("take"): o for o in r.get("others") or [] if isinstance(o, dict)}
        takes = []
        for key, rel in sorted(takes_of.get(lid, [])):
            if rel in shown_once:
                continue
            e = (rec.get("files") or {})[key]
            name = rel.rsplit("/", 1)[1]
            t = {"key": key, "url": F.media_link(e["object"]), "bytes": int(e.get("bytes") or 0),
                 "take": os.path.splitext(name)[0], "chosen": name == r.get("take") and rel.startswith("voice/raw/")
                 and "/old/" not in rel, "from": None, "version": rec.get("version")}
            if t["chosen"]:
                t.update({k: r.get(k) for k in ("wrong", "of", "heard", "rate", "tempo")})
            elif name in others:
                t["wrong"] = others[name].get("wrong")
            info = jinfo.get(rel) or {}
            settings = info.get("settings") or {}
            t.update({"route": info.get("route"), "cost": info.get("cost"), "asked": info.get("asked"),
                      "delivery": settings.get("delivery"), "voice": settings.get("voice")})
            takes.append({k: v for k, v in t.items() if v is not None or k in ("from",)})
        takes.sort(key=lambda t: (not t["chosen"], "/old/" in t["key"], t["take"]))
        out.append({**ln, "parts": parts, "takes": takes})
    return out


# ------------------------------------------------------------------------------------------------ score
def cues(rec: dict, source: str | None, timeline: dict, jinfo: dict, fixes: dict | None = None) -> list[dict]:
    written = {c.get("id"): c for c in F.literal(source, "CUES", fixes) or [] if isinstance(c, dict)}
    key = F.literal(source, "KEY", fixes)
    sj = F.rj(rec, "score/score.json") or {}
    sj = sj if isinstance(sj, dict) else {}
    spans = [m for m in timeline.get("music") or [] if isinstance(m, dict) and m.get("id")]
    ids = [m["id"] for m in spans] + [c for c in written if c not in {m["id"] for m in spans}]
    files = rec.get("files") or {}
    shown_once = installed_originals(rec)
    out = []
    for cid in ids:
        m = next((x for x in spans if x["id"] == cid), {})
        c = written.get(cid) or {}
        rows = {r.get("take"): r for r in sj.get(cid) or [] if isinstance(r, dict)}
        first = (sj.get(cid) or [{}])[0] if isinstance(sj.get(cid), list) and sj.get(cid) else {}
        in_place = files.get(f"media/score/{cid}.wav") or files.get(f"score/{cid}.wav") or {}
        takes = []
        for k, e in sorted(files.items()):
            rel = k[6:] if k.startswith("media/") else k
            got = classify(rel)
            if not got or got[0] != f"music:{cid}" or SCORE_CUE.fullmatch(rel) or rel in shown_once:
                continue
            name = rel.rsplit("/", 1)[1]
            r = rows.get(name) or {}
            chosen = "/old/" not in rel and rel.startswith("score/takes/") and (
                name == first.get("take") if first else bool(in_place) and in_place.get("sha256") == e.get("sha256"))
            info = jinfo.get(rel) or {}
            t = {"key": k, "url": F.media_link(e["object"]), "bytes": int(e.get("bytes") or 0),
                 "take": os.path.splitext(name)[0], "chosen": chosen, "from": None, "version": rec.get("version"),
                 "route": info.get("route"), "score": r.get("score"), "hears": r.get("hears"), "feels": r.get("feels"),
                 "mood": r.get("mood"), "cueFit": r.get("cue_fit"), "chinese": r.get("chinese"),
                 "cost": info.get("cost"), "asked": info.get("asked"), "prompt": info.get("prompt")}
            takes.append({k2: v for k2, v in t.items() if v is not None or k2 == "from"})
        takes.sort(key=lambda t: (not t["chosen"], "/old/" in t["key"], -(t.get("score") or 0), t["take"]))
        mood = c.get("mood")
        out.append({"id": cid, "t0": m.get("t0", 0.0), "t1": m.get("t1", 0.0), "fin": m.get("fin", c.get("fin", 2.0)),
                    "fout": m.get("fout", c.get("fout", 3.0)), "gain": m.get("gain", c.get("gain", 0.0)),
                    "length": m.get("length", 0),
                    "mood": ", ".join(mood) if isinstance(mood, list) else mood if isinstance(mood, str) else None,
                    "prompt": c.get("prompt"), "bpm": c.get("bpm"), "key": c.get("key") or key,
                    "first": c.get("first"), "last": c.get("last"), "takes": takes})
    return out


# ------------------------------------------------------------------------------------------------ cast and style
def _sheet_users(rec: dict, frames_to_shot) -> dict:
    """{character id: shots whose accepted key frames were drawn from its sheet}, from the journal."""
    attempts, accepted = F.rj(rec, "journal/attempts.json"), F.rj(rec, "journal/accepted.json")
    if not isinstance(attempts, dict) or not isinstance(accepted, dict):
        return {}
    out: dict = {}
    for rid, r in accepted.items():
        if not (isinstance(r, dict) and rid.startswith("image:")):
            continue
        a = attempts.get(r.get("attempt_id") or "")
        req = a.get("request") if isinstance(a, dict) else None
        for ref in (req or {}).get("references") or []:
            if isinstance(ref, str) and ref.startswith("image:REF_"):
                out.setdefault(ref[len("image:REF_"):], set()).add(frames_to_shot(rid[6:]))
    return out


def cast(rec: dict, source: str | None, shots_out: list, lines: list, jinfo: dict, production: dict,
         frame_prompts: dict, fixes: dict | None = None) -> list[dict]:
    files = rec.get("files") or {}
    shot_ids = [s["id"] for s in shots_out]

    def to_shot(fid: str) -> str:
        return re.sub(r"[a-z]$", "", fid) if F.SHOT_ID.match(fid) else fid
    users = _sheet_users(rec, to_shot)
    tags = production.get("cast") or {}
    voices = production.get("voices") or {}
    ids = []
    if F.literal(source, "LIBAI", fixes) or any(k.endswith("stills/REF_libai.png") for k in files):
        ids.append("libai")
    for ln in lines:
        if ln["speaker"] not in ids:
            ids.append(ln["speaker"])
    for k in files:
        m = re.fullmatch(r"(?:media/)?stills/REF_([a-z][a-z0-9_]{0,31})\.png", k)
        if m and m.group(1) not in ids:
            ids.append(m.group(1))
    for cid in tags:
        if cid not in ids:
            ids.append(cid)
    flags = F.shot_calls(source, fixes)
    out = []
    for cid in ids:
        sheet = F.item(rec, f"stills/REF_{cid}.png")
        if sheet:
            info = frame_prompts.get(f"REF_{cid}") or jinfo.get(f"stills/REF_{cid}.png") or {}
            sheet.update({"id": f"REF_{cid}", "prompt": info.get("prompt"), "route": info.get("route"),
                          "cost": info.get("cost_usd") or info.get("cost"),
                          "asked": info.get("asked_at") or info.get("asked")})
            sheet = {k: v for k, v in sheet.items() if v is not None}
        earlier = []
        for k, e in sorted(files.items()):
            m = re.fullmatch(r"(?:media/)?stills/old/(REF_[a-z0-9_]+?)(?:_\d+)?(?:\.\d+)?\.png", k)
            if m and m.group(1) == f"REF_{cid}":
                earlier.append({"key": k, "url": F.media_link(e["object"]), "bytes": int(e.get("bytes") or 0),
                                "frame": f"REF_{cid}"})
        used = users.get(cid)
        # film.py's own: Li Bai's shots are drawn from his sheet, or from the other look one names (LIBAI_SHEETS)
        look = cid[len("libai_"):] if cid.startswith("libai_") else None
        own = {sid for sid, kw in flags.items() if kw.get("libai") and kw.get("sheet") == look} \
            if cid == "libai" or look else set()
        if used is None and (cid == "libai" or look):
            used = own
        # the shots whose key frames are drawn from the sheet in this version: PRODUCTION cast (production.json, where
        # the site's runs put them), and for Li Bai also the shots film.py draws from his (taggedByFilm, which the
        # site cannot untag)
        given = {s for s in (tags.get(cid) or {}).get("shots") or [] if isinstance(s, str)}
        tagged = [s for s in shot_ids if s in given | own] + sorted((given | own) - set(shot_ids))
        looks = F.literal(source, "LIBAI_SHEETS", fixes) if look else None
        description = (tags.get(cid) or {}).get("prompt") \
            or (F.literal(source, "LIBAI", fixes) if cid == "libai" else None) \
            or (looks.get(look) if isinstance(looks, dict) and isinstance(looks.get(look), str) else None)
        name = "Li Bai" if cid == "libai" else f"Li Bai ({look.replace('_', ' ')})" if look else \
            cid.replace("_", " ").capitalize()
        out.append({"id": cid, "name": name,
                    "description": description, "sheet": sheet, "sheets": earlier,
                    "shots": [s for s in shot_ids if s in (used or set())],
                    "tagged": tagged, "taggedByFilm": [s for s in shot_ids if s in own],
                    "lines": [ln["id"] for ln in lines if ln["speaker"] == cid],
                    "voice": voices.get(cid) if isinstance(voices.get(cid), str) else None})
    return out


# (name, label, where it goes): "use" says which prompt the text is put in, or that no step sends it (it is kept in
# film.py as a description only). The look of a key frame comes from stills.py's LEAD, GRADES and TAIL, or the film's
# own STILL_LEAD, GRADE_LINES and STILL_TAIL where it gives them (stills.look; the same for REF_LEAD and REF_PROMPT).
STYLE_FILM = (("LIBAI", "Li Bai, near", ("Written into the picture text of his shots (01), so every key frame of "
                                         "him (03) and his sheet (02) is made from it")),
              ("STYLE_VIDEO", "Clips: the look", "Starts every clip prompt (04)"),
              ("STYLE_STILL", "Key frames: the look, as described", ("Not sent: the key-frame prompts use LEAD, "
                                                                    "the shot's grade and TAIL instead")),
              ("LIBAI_FAR", "Li Bai, far", "Not sent: no shot uses it"),
              ("NEGATIVE", "What a key frame must not be", "Not sent: no step reads it"))
STYLE_CODE = (("LEAD", "Every key-frame prompt begins", "Starts every key-frame prompt (03)"),
              ("REF_LEAD", "A key frame drawn from Li Bai's sheet begins", ("Follows LEAD in his shots, which "
                                                                           "also get his sheet as a picture (03)")),
              ("TAIL", "Every key-frame prompt ends", "Ends every key-frame prompt (03)"),
              ("REF_PROMPT", "A character's reference sheet", "The prompt of a sheet (02)"))
FILM_OWN = {"LEAD": "STILL_LEAD", "REF_LEAD": "REF_LEAD", "TAIL": "STILL_TAIL", "REF_PROMPT": "REF_PROMPT"}  # stills.py


def stills_constants() -> dict:
    """studio/stills.py's prompt texts (LEAD, TAIL, GRADES ...), read without importing it (it needs numpy and PIL)."""
    try:
        return F.constants(STILLS_PY.read_text(encoding="utf-8"))
    except OSError:
        return {}


def style(rec: dict, source: str | None, fixes: dict | None = None) -> list[dict]:
    """The film's look as text, in the order a key-frame prompt is put together: each text the studio uses, the
    film's own where it gives one (STILL_LEAD over stills.py's LEAD ...), then film.py's descriptions. A film text
    the fixes set (film/fixes.json) says so (fixed)."""
    out = []
    code = stills_constants()
    fixed = set((fixes or {}).get("globals") or {}) | set((fixes or {}).get("merge") or {})

    def put(name, label, use, text, own=None):
        b = {"id": own or name, "label": label, "text": text, "source": "film" if own else "code", "use": use}
        if own in fixed:
            b["fixed"] = True
        out.append(b)

    def put_code(name, label, use):
        own = FILM_OWN[name]
        v = F.literal(source, own, fixes)
        if isinstance(v, str):      # the film's own; "" for none (a prompt that begins with the picture text)
            if v.strip():
                put(name, label, use, v, own)
            return
        v = code.get(name)
        if isinstance(v, str) and v.strip():
            put(name, label, use, v)
    for name, label, use in STYLE_CODE[:2]:
        put_code(name, label, use)
    grades = code.get("GRADES") if isinstance(code.get("GRADES"), dict) else {}
    lines = F.literal(source, "GRADE_LINES", fixes)
    lines = lines if isinstance(lines, dict) else {}
    if grades or lines:
        put("GRADES", "Colour grades a shot can name",
            "The shot's grade, after its picture text, in every key-frame prompt (03)",
            "\n".join(f"{k}: {v}" for k, v in {**grades, **lines}.items() if isinstance(v, str)),
            "GRADE_LINES" if lines else None)
    for name, label, use in STYLE_CODE[2:]:
        put_code(name, label, use)
    for name, label, use in STYLE_FILM:
        v = F.literal(source, name, fixes)
        if isinstance(v, str) and v.strip():
            put(name, label, use, v, name)
    for key, text in sorted((rec.get("records") or {}).items()):
        if key.startswith("notes/") and re.search(r"(style|look)", key.rsplit("/", 1)[1], re.I) and text.strip():
            out.append({"id": key, "label": key[6:], "text": text[:20000], "source": "note"})
    return out


# ------------------------------------------------------------------------------------------------ routes and prices
def price_text(r) -> str:
    if r.local:
        return "on this machine (no charge)"
    if r.base is None and r.per_second is None:
        return "price unknown"
    cur = UNIT_NAME.get(r.unit, r.unit)

    def money(x):
        return f"${x:g}" if cur == "$" else f"{x:g} {cur}"
    bits = []
    if r.base:
        bits.append(f"{money(r.base)} / {PER[r.capability]}")
    if r.per_second:
        bits.append(f"{money(r.per_second)} / second")
    if r.per_reference:
        bits.append(f"{money(r.per_reference)} / reference picture")
    return " + ".join(bits) or f"{money(0)}"


def runnable(route) -> bool:
    """Whether the site's runner sends a route's requests itself (studio.produce, execution "api")."""
    return route.execution == "api"


def routes() -> list[dict]:
    """Every route of the catalog (studio/models.toml), cheapest first within each job."""
    try:
        from ..routes import catalog
        cat = catalog()
    except Exception:   # noqa: BLE001 - a site without its catalog shows no routes rather than no film
        return []
    out = []
    for name, r in cat.items():
        priced = r.local or r.base is not None or r.per_second is not None
        # runnable: the site's runner (studio/webapp/apply.py) sends it itself; a local route is made by one of the
        # studio's own steps, an agent route by a connected tool or a person (studio.produce --handoff, import)
        out.append({"id": name, "kind": r.capability, "name": r.credit or r.native_model, "price": price_text(r),
                    "estimate": ({"base": r.base or 0.0, "perSecond": r.per_second or 0.0,
                                  "perReference": r.per_reference or 0.0} if priced else None),
                    "local": r.local, "runnable": runnable(r), "unit": r.unit, "execution": r.execution,
                    "maxRefs": r.max_refs,
                    "minSeconds": r.min_seconds or None, "maxSeconds": r.max_seconds or None})
    order = {k: i for i, k in enumerate(("image", "video", "speech", "music"))}
    out.sort(key=lambda x: (order.get(x["kind"], 9), not x["local"], x["id"]))
    return out


def command(area: str, film: str, version: int | None = None, draft: bool = False) -> str:
    """The command that runs a version's asks and picks on a machine with the studio (studio/webapp/apply.py)."""
    ref = f"{area}/{film}" + ("" if draft or not version else f"@{version}")
    # a dry run: copying it spends nothing; the page says to add --yes once the plan and its estimate look right
    return (f"python -m studio.webapp apply {ref}" + (" --draft" if draft else "")
            + f" --work ~/studio-runs --budget {DEFAULT_BUDGET}")


def estimate(rec: dict, edits: dict) -> dict:
    """What the asks of these edits are expected to cost, from studio/models.toml and the version's timeline: never
    from the page. Each ask: its route, how many requests, seconds and reference pictures each, and the total in
    the route's unit. A route with no price is unpriced (never zero). The runner prices them again, exactly, from
    the plan it builds (python -m studio.webapp apply without --yes)."""
    from ..routes import catalog
    cat = catalog()
    edits = F.clean_edits(edits)
    timeline = F.rj(rec, "timeline.json") or {}
    shots = {s.get("id"): s for s in timeline.get("shots") or [] if isinstance(s, dict)}
    music = {m.get("id"): m for m in timeline.get("music") or [] if isinstance(m, dict)}
    slug = F.repo_film_dir(rec.get("film") or "")
    flags = F.shot_calls(F.film_source(rec, slug), F.film_fixes(rec, slug))
    production = F.rj(rec, "production.json") or {}
    drawn = {k for k, c in ((production.get("cast") or {}) if isinstance(production, dict) else {}).items()
             if isinstance(c, dict) and c.get("prompt")} | {"libai"}
    rows, totals, unpriced, problems = [], {}, [], []
    for a in edits["asks"]:
        if a.get("done"):
            continue
        r = cat.get(a["route"])
        if r is None:
            problems.append({"id": a["id"], "why": F.ask_warning(a) or f"{a['route']} is not in studio/models.toml"})
            continue
        if a["kind"] == "sheet" and not a.get("prompt") and a["target"] not in drawn:
            problems.append({"id": a["id"], "why": f"{a['target']} has no sheet prompt yet: give the ask one"})
        seconds, refs = 0.0, 0
        target = a["target"]
        if a["kind"] == "video":
            s = shots.get(re.sub(r"[a-z]$", "", target)) or {}
            seconds = float(s.get("dur") or 0) + float(s.get("head") or 0) + float(s.get("tail") or 0)
            if r.max_seconds:
                seconds = min(r.max_seconds, max(r.min_seconds, round(seconds)))
            refs = 1
        elif a["kind"] == "music":
            seconds = float((music.get(target) or {}).get("length") or 0)
            if r.max_seconds:
                seconds = min(r.max_seconds, max(r.min_seconds, seconds))
        elif a["kind"] == "image":
            refs = 1 if (flags.get(re.sub(r"[a-z]$", "", target)) or {}).get("libai") or target[-1:].islower() else 0
        each = r.estimate(seconds, refs)
        n = a.get("takes", 1)
        row = {"id": a["id"], "kind": a["kind"], "target": target, "route": r.name, "requests": n,
               "seconds": seconds or None, "references": refs, "unit": r.unit, "local": r.local,
               "runnable": runnable(r), "each": each, "total": None if each is None else round(each * n, 6)}
        if r.local:
            row["total"] = 0.0
        elif not runnable(r):
            row["total"] = None     # not sent by the runner: no estimate counted
            rows.append(row)
            continue
        elif each is None:
            unpriced.append(a["id"])
        else:
            totals[r.unit] = round(totals.get(r.unit, 0) + row["total"], 6)
        rows.append(row)
    usd = round(sum(v for k, v in totals.items() if k.endswith("_usd")), 6)
    picks = sum(1 for x in [*edits["voice"].values(), *edits["cues"].values(), *edits["cast"].values()]
                if x.get("pick")) + sum(bool(s.get("still_pick")) + bool(s.get("clip_pick"))
                                         for s in edits["shots"].values())
    return {"asks": rows, "totals": totals, "total": usd, "unpriced": unpriced, "problems": problems, "picks": picks,
            "levels": sum(1 for c in edits["cues"].values() if "gain" in c),
            "tags": sum(1 for c in edits["cast"].values() if "shots" in c),
            "grades": sum(1 for x in edits["shots"].values() if "grade" in x)}


# ------------------------------------------------------------------------------------------------ the view
IDENTITY_GRADE = {"slope": [1.0, 1.0, 1.0], "offset": [0.0, 0.0, 0.0], "power": [1.0, 1.0, 1.0], "sat": 1.0}


def build(rec: dict, source: str | None, shots_out: list, timeline: dict, frame_prompts: dict,
          fixes: dict | None = None) -> dict:
    """The stages' part of the film view (films.build). fixes: the film's (films.film_fixes), laid over film.py."""
    production = {}
    film_production = F.literal(source, "PRODUCTION", fixes)
    overlay = F.rj(rec, "production.json")
    for layer in (film_production, overlay):
        for k, v in (layer or {}).items() if isinstance(layer, dict) else []:
            production[k] = {**production[k], **v} if isinstance(v, dict) and isinstance(production.get(k), dict) else v
    # each shot's grade in effect (production grade, an ASC CDL; studio.edit rendered the film with it)
    grades = production.get("grade") if isinstance(production.get("grade"), dict) else {}
    for s in shots_out:
        g = F._grade(grades.get(s["id"]))
        if g and g != IDENTITY_GRADE:
            s["grade"] = g
    jinfo = journal_index(rec)
    lines = voice(rec, source, timeline, jinfo, production, fixes)
    return {"voice": lines, "cues": cues(rec, source, timeline, jinfo, fixes),
            "cast": cast(rec, source, shots_out, lines, jinfo, production, frame_prompts, fixes),
            "style": style(rec, source, fixes), "routes": routes(),
            "runs": {"local": False, "command": command(rec.get("area"), rec.get("film"), rec.get("version"))}}
