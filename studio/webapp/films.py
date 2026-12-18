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
    voice, cues, cast, style, routes, runs
            the production stages (studio/webapp/stages.py): every spoken line with its takes, every score cue with
            its takes and ratings, the characters and their reference sheets, the film's look as text, the model
            routes a retake can be asked of with their prices, and how asks are run

Nothing is signed here: every media file is a link to /api/media/<object>, which the API answers with a signed link
(on Vercel) or the bytes (locally). Records written by older code, or a key-frame round without clips, give what they
have: a shot with no clip has clip None.

film.py is read, never run (`constants`, `shot_calls`), and the film's fixes (film/fixes.json, studio/fixes.py) are
laid over what is read (`film_fixes`, then `literal` and `shot_calls` with fixes=): the site shows the film as the
studio loads it, not as its film.py alone writes it.
"""
from __future__ import annotations

import ast
import copy
import functools
import json
import os
import re
import time
import urllib.parse

from .. import ROOT
from .. import fixes as FIXES
from ..routes import FilmError

EDITS = "site/edits.json"  # the site's own record in a version: notes, verdicts, proposed prompts, frame marks,
#                            picks of takes, cue levels, character tags, and asks (retakes to run: studio/webapp/apply.py)
FIXES_RECORD = "film/" + FIXES.NAME     # the film's fixes, saved with film.py since they were made data
FILMS_DIR = ROOT / "films"
TEXT_NOTES = (".md", ".txt", ".json", ".py", ".srt")
IMAGE = (".png", ".jpg", ".jpeg", ".webp")
VIDEO = (".mp4", ".webm", ".mov")
AUDIO = (".wav", ".flac", ".mp3", ".m4a")
VERDICTS = ("keep", "fix", "retake")
SHOT_ID = re.compile(r"^[A-Z]{1,3}\d{2}[a-z]?$")
TEXT_MAX = 4000                     # a text field of the record's newer sections (voice, cues, cast, style, asks)
ITEM_ID = re.compile(r"[A-Za-z0-9_.-]{1,40}")
ASK_ID = re.compile(r"a[0-9a-z]{4,16}")
ASK_KINDS = ("image", "video", "speech", "music", "sheet")
ASK_TARGET = {"image": re.compile(r"[A-Za-z0-9_]{1,40}"), "video": re.compile(r"[A-Za-z0-9_]{1,40}"),
              "speech": re.compile(r"[a-z0-9_]{1,40}"), "music": re.compile(r"[A-Za-z0-9_]{1,20}"),
              "sheet": re.compile(r"[a-z][a-z0-9_]{0,31}")}
ASK_TAKES = (1, 4)
ROUTE_NAME = re.compile(r"[a-z][a-z0-9_-]{0,30}:[A-Za-z0-9][A-Za-z0-9_.+-]{0,80}")   # provider:model
GAIN = (-24.0, 12.0)                # dB a cue's level may be set to
# a pick names a take: its object in the bucket (from the takes index), or its key in the version shown (media/...)
PICK = re.compile(r"(?:(?:films|experiments)/[A-Za-z0-9][A-Za-z0-9_.-]{0,100}/)?media/[A-Za-z0-9_][A-Za-z0-9_./-]{0,300}")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?")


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


class _NotConstant(Exception):
    pass


def _value(node, env: dict):
    """The value of a film.py expression made only of literals, earlier constants, + and dict(...): never run."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        items = []
        for e in node.elts:
            if isinstance(e, ast.Starred):
                items.extend(_value(e.value, env))
            else:
                items.append(_value(e, env))
        return items if isinstance(node, ast.List) else tuple(items) if isinstance(node, ast.Tuple) else set(items)
    if isinstance(node, ast.Dict):
        out = {}
        for k, v in zip(node.keys, node.values):
            if k is None:
                got = _value(v, env)
                if not isinstance(got, dict):
                    raise _NotConstant
                out.update(got)
            else:
                out[_value(k, env)] = _value(v, env)
        return out
    if isinstance(node, ast.Name):
        if node.id in env:
            return copy.deepcopy(env[node.id])
        if node.id in ("True", "False", "None"):
            return {"True": True, "False": False, "None": None}[node.id]
        raise _NotConstant
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _value(node.operand, env)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise _NotConstant
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _value(node.left, env), _value(node.right, env)
        numbers = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b))
        if not numbers and not (type(a) is type(b) and isinstance(a, (str, list, tuple))):
            raise _NotConstant
        out = a + b
        if not numbers and len(out) > 1_000_000:
            raise _NotConstant
        return out
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                parts.append(str(v.value))
            elif isinstance(v, ast.FormattedValue) and v.conversion == -1 and v.format_spec is None:
                got = _value(v.value, env)
                if not isinstance(got, (str, int, float)):
                    raise _NotConstant
                parts.append(str(got))
            else:
                raise _NotConstant
        return "".join(parts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and not node.args:
        out = {}
        for kw in node.keywords:
            got = _value(kw.value, env)
            if kw.arg is None:
                if not isinstance(got, dict):
                    raise _NotConstant
                out.update(got)
            else:
                out[kw.arg] = got
        return out
    raise _NotConstant


@functools.lru_cache(maxsize=16)
def constants(source: str) -> dict:
    """{name: value} of a film.py's top-level constants, read without running it: assignments of literals, of earlier
    constants, of their sums ("..." + _FILM) and of dict(...). A name whose value is anything else (a call, a
    comprehension) is left out. Shared between callers: use `literal`, which hands out copies."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}
    env: dict = {}
    for node in tree.body:
        targets, value = [], None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and isinstance(node.op, ast.Add):
            targets, value = [node.target], ast.BinOp(left=ast.Name(id=node.target.id, ctx=ast.Load()),
                                                     op=ast.Add(), right=node.value)
        for target in targets:
            names = [target] if isinstance(target, ast.Name) else list(target.elts) \
                if isinstance(target, (ast.Tuple, ast.List)) else []
            try:
                got = _value(value, env)
                if len(names) > 1 or names and not isinstance(target, ast.Name):
                    got = list(got)
                    if len(got) != len(names):
                        raise _NotConstant
                else:
                    got = [got]
                for n, v in zip(names, got):
                    if isinstance(n, ast.Name):
                        env[n.id] = v
            except (_NotConstant, TypeError, RecursionError):
                for n in names:
                    if isinstance(n, ast.Name):
                        env.pop(n.id, None)     # a value that cannot be read is unknown, not the earlier one
    return env


def literal(source: str | None, name: str, fixes: dict | None = None):
    """The value of a top-level constant of a film.py (see `constants`), read without running it, or None. fixes: the
    film's fixes (`film_fixes`), whose film-wide values are laid over film.py's, as the studio loads the film."""
    if not source:
        return None
    env = constants(source)
    if fixes:
        env = FIXES.overlay_constants(env, fixes)
    return copy.deepcopy(env.get(name))


def shot_calls(source: str | None, fixes: dict | None = None) -> dict:
    """{shot id: {keyword: value}} for every S("P08", ...) in a film.py, with the keywords whose values are
    constants (libai=True, say=(...)); read without running it. fixes: the film's fixes (`film_fixes`), each shot's
    laid over its keywords (a field set, text added or words replaced)."""
    return FIXES.overlay_shot_calls(_shot_calls(source), fixes) if fixes else _shot_calls(source)


def _shot_calls(source: str | None) -> dict:
    if not source:
        return {}
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}
    env, out = constants(source), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "S" and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            kw = {}
            for k in node.keywords:
                if k.arg:
                    try:
                        kw[k.arg] = _value(k.value, env)
                    except (_NotConstant, TypeError, RecursionError):
                        pass
            for i, name in enumerate(("dur", "still", "video"), start=1):
                if len(node.args) > i:
                    try:
                        kw[name] = _value(node.args[i], env)
                    except (_NotConstant, TypeError, RecursionError):
                        pass
            out[node.args[0].value] = kw
    return out


def film_source(rec: dict, slug: str | None) -> str | None:
    """The version's film.py (its film/film.py record), or, for a version that holds none, the repository's
    films/<slug>/film.py."""
    text = (rec.get("records") or {}).get("film/film.py")
    if text:
        return text
    if slug:
        try:
            return (FILMS_DIR / slug / "film.py").read_text(encoding="utf-8")
        except OSError:
            return None
    return None


def film_fixes(rec: dict, slug: str | None) -> dict | None:
    """The fixes the studio lays over that film.py as it loads it (studio/fixes.py), from the same place: the
    version's film/fixes.json beside its film/film.py, or, for a version that holds no film.py, the repository's
    films/<slug>/fixes.json. A version saved with its own film.py and no fixes.json had none (an older version is not
    shown with fixes made since). None where there are none, or where the file is not a fixes file (the film is then
    shown as its film.py writes it)."""
    records = rec.get("records") or {}
    if records.get("film/film.py"):
        text = records.get(FIXES_RECORD)
    elif slug:
        try:
            text = (FILMS_DIR / slug / FIXES.NAME).read_text(encoding="utf-8")
        except OSError:
            text = None
    else:
        text = None
    if not text:
        return None
    try:
        data = json.loads(text)
        FIXES.check_shape(data)
    except (ValueError, FilmError):
        return None
    return data


def _text(v, cap: int = TEXT_MAX) -> str | None:
    return v[:cap] if isinstance(v, str) and v.strip() else None


def _pick(v) -> str | None:
    return v if isinstance(v, str) and PICK.fullmatch(v) and ".." not in v and "//" not in v else None


def _item(x, extra=()) -> dict:
    """A line's, cue's or character's edits: note, verdict, pick (and a cue's gain, a character's shots)."""
    o: dict = {}
    if not isinstance(x, dict):
        return o
    if _text(x.get("note")):
        o["note"] = _text(x.get("note"))
    if x.get("verdict") in VERDICTS:
        o["verdict"] = x["verdict"]
    if _pick(x.get("pick")):
        o["pick"] = x["pick"]
    g = x.get("gain")
    if "gain" in extra and isinstance(g, (int, float)) and not isinstance(g, bool) and GAIN[0] <= g <= GAIN[1]:
        o["gain"] = round(float(g), 2)
    if "shots" in extra and isinstance(x.get("shots"), list):
        # the whole list of shots tagged with the character's sheet: an empty list is kept (it untags every shot);
        # no "shots" at all keeps the version's tags as they are
        tags = sorted({t for t in x["shots"][:400] if isinstance(t, str) and ITEM_ID.fullmatch(t)})
        if tags or not x["shots"]:
            o["shots"] = tags
    return o


def _section(raw, extra=(), pattern=ITEM_ID) -> dict:
    out = {}
    for k, x in list(raw.items())[:400] if isinstance(raw, dict) else []:
        if isinstance(k, str) and pattern.fullmatch(k):
            o = _item(x, extra)
            if o:
                out[k] = o
    return out


def ask_problem(a, routes: dict | None = None) -> str | None:
    """Why an ask cannot be kept at all (None: it can): what makes it no ask (its id, kind, target, route name, takes,
    the kind of its fields), or a route of the catalog for another job. routes: {name: capability} of the catalog
    (studio/models.toml). An ask that is kept may still not run as it stands (ask_warning): the runner says why
    and skips it, and the others run."""
    if not isinstance(a, dict):
        return "an ask is an object"
    if not isinstance(a.get("id"), str) or not ASK_ID.fullmatch(a["id"]):
        return "an ask needs an id like a1b2c3d4"
    kind, target = a.get("kind"), a.get("target")
    if kind not in ASK_KINDS:
        return f"ask {a['id']}: kind must be one of {', '.join(ASK_KINDS)}"
    if not isinstance(target, str) or not ASK_TARGET[kind].fullmatch(target):
        return f"ask {a['id']}: {target!r} is not a {kind} it can be asked for"
    if not isinstance(a.get("route"), str) or not ROUTE_NAME.fullmatch(a["route"]):
        return f"ask {a['id']}: {a.get('route')!r} is not a route name (provider:model)"
    routes = route_kinds() if routes is None else routes
    wanted = "image" if kind == "sheet" else kind
    if a.get("done") is None and routes.get(a["route"]) not in (None, wanted):
        return f"ask {a['id']}: {a['route']!r} is a route for {routes[a['route']]}, not for {wanted}"
    takes = a.get("takes", 1)
    if isinstance(takes, bool) or not isinstance(takes, int) or not ASK_TAKES[0] <= takes <= ASK_TAKES[1]:
        return f"ask {a['id']}: takes must be {ASK_TAKES[0]} to {ASK_TAKES[1]}"
    for k in ("prompt", "delivery", "note", "voice"):
        if a.get(k) is not None and (not isinstance(a[k], str) or len(a[k]) > TEXT_MAX):
            return f"ask {a['id']}: {k} must be text of at most {TEXT_MAX} characters"
    if a.get("done") is not None and (isinstance(a["done"], bool) or not isinstance(a["done"], int) or a["done"] < 1):
        return f"ask {a['id']}: done is the version that ran it"
    return None


def ask_warning(a, routes: dict | None = None) -> str | None:
    """Why a kept ask (not yet run) would not run as it stands, or None: its route is not in studio/models.toml (renamed
    or removed). It is kept as it is; the runner skips it with this, and runs the others."""
    if not isinstance(a, dict) or a.get("done"):
        return None
    routes = route_kinds() if routes is None else routes
    if routes and a.get("route") not in routes:
        return (f"ask {a.get('id')}: the route {a.get('route')!r} is not in studio/models.toml (renamed or removed); "
                "it is kept, and skipped when the asks are run: ask again with another route")
    return None


@functools.lru_cache(maxsize=1)
def route_kinds() -> dict:
    """{route name: capability} of the catalog (studio/models.toml), or {} where it cannot be read."""
    try:
        from ..routes import catalog
        return {name: r.capability for name, r in catalog().items()}
    except Exception:   # noqa: BLE001 - a site without the catalog keeps no asks rather than failing every view
        return {}


def clean_ask(a) -> dict | None:
    if ask_problem(a) is not None:
        return None
    o = {"id": a["id"], "kind": a["kind"], "target": a["target"], "route": a["route"], "takes": a.get("takes", 1),
         "added": a["added"] if isinstance(a.get("added"), str) and ISO.fullmatch(a["added"]) else ""}
    for k in ("prompt", "delivery", "note", "voice"):
        if _text(a.get(k)):
            o[k] = a[k]
    if a.get("done") is not None:
        o["done"] = a["done"]
    return o



GRADE_BOUNDS = {"slope": (0.0, 4.0), "offset": (-1.0, 1.0), "power": (0.1, 4.0)}  # plan.GRADE_BOUNDS


def _grade(g):
    """A shot's grade as the site sends it (an ASC CDL), rounded to four places; None when it is not one."""
    if not isinstance(g, dict):
        return None
    out = {}
    for key, (lo, hi) in GRADE_BOUNDS.items():
        v = g.get(key)
        if not (isinstance(v, list) and len(v) == 3 and all(_num(x) and lo <= x <= hi for x in v)):
            return None
        out[key] = [round(float(x), 4) for x in v]
    if not (_num(g.get("sat")) and 0 <= g["sat"] <= 4):
        return None
    out["sat"] = round(float(g["sat"]), 4)
    return out


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def _strokes(d):
    """A note drawn on a frame: at most 60 strokes of at most 600 points, each x, y from 0 to 1."""
    out = []
    for st in (d or [])[:60] if isinstance(d, list) else []:
        p = st.get("p") if isinstance(st, dict) else None
        if isinstance(p, list) and 2 <= len(p) <= 1200 and len(p) % 2 == 0 and all(_num(x) and 0 <= x <= 1 for x in p):
            out.append({"p": [round(float(x), 3) for x in p]})
    return out

def clean_edits(e) -> dict:
    """The site's edits, as kept (format 2): only known fields, of the right kinds and sizes (a draft is the
    browser's word). A record of format 1 (notes, verdicts, prompts and marks on shots, a note on the film) is read
    as it is: format 2 only adds sections."""
    out: dict = {"format": 2, "film": {}, "shots": {}, "voice": {}, "cues": {}, "cast": {}, "style": {}, "asks": []}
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
        for k in ("still_pick", "clip_pick"):
            if _pick(s.get(k)):
                o[k] = s[k]
        marks = []
        for m in (s.get("marks") or [])[:200] if isinstance(s.get("marks"), list) else []:
            if not isinstance(m, dict) or not isinstance(m.get("frame"), int) or m["frame"] < 0:
                continue
            mk = {"frame": m["frame"], "where": m.get("where") if m.get("where") in ("film", "clip") else "film",
                  "note": (m.get("note") or "")[:4000] if isinstance(m.get("note"), str) else ""}
            if isinstance(m.get("render"), str):
                mk["render"] = m["render"][:300]
            draw = _strokes(m.get("draw"))
            if draw:
                mk["draw"] = draw
            marks.append(mk)
        if marks:
            o["marks"] = sorted(marks, key=lambda m: (m["where"], m["frame"]))
        grade = _grade(s.get("grade"))
        if grade:
            o["grade"] = grade
        if o:
            out["shots"][sid] = o
    out["voice"] = _section(e.get("voice"))
    out["cues"] = _section(e.get("cues"), ("gain",))
    out["cast"] = _section(e.get("cast"), ("shots",), ASK_TARGET["sheet"])
    style = e.get("style") if isinstance(e.get("style"), dict) else {}
    if _text(style.get("note")):
        out["style"]["note"] = _text(style["note"])
    seen = set()
    for a in (e.get("asks") or [])[:200] if isinstance(e.get("asks"), list) else []:
        got = clean_ask(a)
        if got and got["id"] not in seen:
            seen.add(got["id"])
            out["asks"].append(got)
    return out


def ask_problems(e) -> list[str]:
    """What is wrong with the asks a page sent: each one that cannot be kept (it is left out of the draft, and the
    page is told: the rest of the draft, its notes and its other asks, is saved)."""
    asks = e.get("asks") if isinstance(e, dict) else None
    if asks is None:
        return []
    if not isinstance(asks, list):
        return ["asks must be a list: none were kept"]
    probs = [f"{p}: left out" for p in (ask_problem(a) for a in asks[:200]) if p]
    if len(asks) > 200:
        probs.append(f"at most 200 asks: the last {len(asks) - 200} were left out")
    ids = [a.get("id") for a in asks if isinstance(a, dict)]
    probs += [f"ask {i}: two asks have this id: the first is kept" for i in sorted({i for i in ids if ids.count(i) > 1 and i})]
    return probs


def ask_warnings(e) -> list[str]:
    """What a page should be told about the asks it sent: those left out (ask_problems) and those kept that will not
    run as they stand (ask_warning)."""
    asks = e.get("asks") if isinstance(e, dict) and isinstance(e.get("asks"), list) else []
    return ask_problems(e) + [w for w in (ask_warning(a) for a in asks[:200] if ask_problem(a) is None) if w]


def has_edits(e: dict) -> bool:
    """Whether the record holds anything (an empty one is not written into a version)."""
    e = clean_edits(e)
    return bool(e["shots"] or e["film"] or e["voice"] or e["cues"] or e["cast"] or e["style"] or e["asks"])


def edits_summary(e: dict) -> dict:
    e = clean_edits(e)
    shots = e["shots"]
    items = [*e["voice"].values(), *e["cues"].values(), *e["cast"].values()]
    return {"shots": len(shots),
            "notes": sum(1 for s in shots.values() if s.get("note")),
            "prompts": sum(1 for s in shots.values() if s.get("still_prompt") or s.get("video_prompt")),
            "verdicts": {v: sum(1 for s in shots.values() if s.get("verdict") == v) for v in VERDICTS},
            "marks": sum(len(s.get("marks") or []) for s in shots.values()),
            "film_note": bool(e["film"].get("note")),
            "items": len(items),
            "item_notes": sum(1 for x in items if x.get("note")) + bool(e["style"].get("note")),
            "item_verdicts": {v: sum(1 for x in items if x.get("verdict") == v) for v in VERDICTS},
            "picks": sum(1 for x in items if x.get("pick"))
            + sum(bool(s.get("still_pick")) + bool(s.get("clip_pick")) for s in shots.values()),
            "levels": sum(1 for x in e["cues"].values() if "gain" in x),
            "tags": sum(1 for x in e["cast"].values() if "shots" in x),
            "grades": sum(1 for s in shots.values() if "grade" in s),
            "asks": sum(1 for a in e["asks"] if not a.get("done")),
            "asks_done": sum(1 for a in e["asks"] if a.get("done"))}


def describe_edits(e: dict) -> str:
    """'Notes on 3 shots, 2 proposed prompts, 1 to retake, 4 frame marks, 2 picks, 3 asks' (what Save Version says
    changed)."""
    s = edits_summary(e)
    parts = []
    if s["notes"]:
        parts.append(f"notes on {s['notes']} shot{'s' * (s['notes'] != 1)}")
    if s["item_notes"]:
        parts.append(f"{s['item_notes']} note{'s' * (s['item_notes'] != 1)} on lines, cues, characters or the look")
    if s["prompts"]:
        parts.append(f"{s['prompts']} proposed prompt{'s' * (s['prompts'] != 1)}")
    for v in VERDICTS:
        n = s["verdicts"][v] + s["item_verdicts"][v]
        if n:
            parts.append(f"{n} to {v}" if v != "keep" else f"{n} kept")
    if s["marks"]:
        parts.append(f"{s['marks']} frame mark{'s' * (s['marks'] != 1)}")
    if s["picks"]:
        parts.append(f"{s['picks']} pick{'s' * (s['picks'] != 1)}")
    if s["levels"]:
        parts.append(f"{s['levels']} cue level{'s' * (s['levels'] != 1)}")
    if s["tags"]:
        parts.append(f"shots tagged for {s['tags']} character{'s' * (s['tags'] != 1)}")
    if s.get("grades"):
        parts.append(f"{s['grades']} shot grade{'s' * (s['grades'] != 1)}")
    if s["asks"]:
        parts.append(f"{s['asks']} ask{'s' * (s['asks'] != 1)} to run")
    if s["film_note"]:
        parts.append("a note on the film")
    return (", ".join(parts) or "no notes").capitalize()


def _acts(source: str | None, shots: list[dict], fixes: dict | None = None) -> list[dict]:
    names = {}
    for a in literal(source, "ACTS", fixes) or []:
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


def _sent_prompts(notes, journal: dict) -> dict:
    """notes/prompts.json by key frame: {frame: {prompt, route, cost_usd, references, ...}}.

    The film's own runs keep it in that form. The comparison experiments kept a list of the attempts they bought, each
    {"request": "image:D02", "prompt", "route", "cost_usd", "references": ["image:D06"], "state", ...}: those become
    the same form, with what the journal knows (when it was asked) filled in. Anything else reads as no notes."""
    if isinstance(notes, dict):
        return notes
    out: dict = {}
    for a in notes if isinstance(notes, list) else []:
        req = a.get("request") if isinstance(a, dict) else None
        if not (isinstance(req, str) and req.startswith("image:")) or a.get("state", "succeeded") != "succeeded":
            continue
        fid = req[len("image:"):]
        out[fid] = {**(journal.get(fid) or {}),
                    **{k: v for k, v in {"prompt": a.get("prompt"), "route": a.get("route"),
                                         "cost_usd": a.get("cost_usd"),
                                         "references": [r.removeprefix("image:") for r in a.get("references") or []
                                                        if isinstance(r, str)]}.items() if v not in (None, [])}}
    return out


def build(rec: dict, latest: int | None = None, edits: dict | None = None) -> dict:
    """The film view of one version (see the module notes)."""
    from . import stages    # it reads this module's helpers
    area, film, version = rec.get("area"), rec.get("film"), rec.get("version")
    slug = repo_film_dir(film or "")
    paper = rj(rec, "film/shots.json") or _repo_json(slug, "shots.json") or {}
    timeline = rj(rec, "timeline.json") or {}
    source = film_source(rec, slug)
    fixes = film_fixes(rec, slug)
    fps = int(timeline.get("fps") or paper.get("fps") or 24)
    size = timeline.get("size") or paper.get("size") or [1920, 1080]
    by_id = {s["id"]: s for s in paper.get("shots") or [] if isinstance(s, dict) and s.get("id")}
    cut = [s for s in timeline.get("shots") or [] if isinstance(s, dict) and s.get("id")]
    order = cut or list(by_id.values())
    files = rec.get("files") or {}

    # the prompts as they were sent
    journal_sent = _journal_prompts(rec)
    sent = _sent_prompts(rj(rec, "notes/prompts.json"), journal_sent)
    still_prompts = rj(rec, "stills/prompts.json") or {}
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
            "effects": p.get("effects") or [], "stills": stills, "takes": set_aside, "clip": clip, "voice": voice,
            # the shot's prompts as the film writes them (film/shots.json), whether or not this version made the frame
            # or the clip: what step 03 sends to an image model and step 04 to a video model
            "prompts": {k: v for k, v in (("still", p.get("still_prompt")), ("video", p.get("video_prompt")),
                                          ("reuses", reuse)) if isinstance(v, str) and v}})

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
        "title": {"zh": paper.get("title") or literal(source, "TITLE_ZH", fixes),
                  "en": paper.get("title_en") or literal(source, "TITLE_EN", fixes)},
        "fps": fps, "size": size,
        "duration": float(timeline.get("duration") or paper.get("seconds") or t),
        "acts": _acts(source, shots_out, fixes), "shots": shots_out, "music": music, "titles": titles,
        "renders": renders, "notes": notes, "records": records, "edits": edits, "repoFilm": slug,
        **stages.build(rec, source, shots_out, timeline,
                       {**journal_sent, **{k: v for k, v in sent.items() if isinstance(v, dict)}}, fixes=fixes),
    }


def record_text(rec: dict, key: str) -> str | None:
    return (rec.get("records") or {}).get(key)
