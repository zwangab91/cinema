"""A film's fixes, kept as data beside its film.py: films/<slug>/fixes.json.

A review round changes a film in small ways: a shot's prompt reworded, a clip trimmed (clip_in) or mirrored (flip), a
spot effect moved, a cue given a longer tail, the lead's description replaced. Tianmu made those changes with a patch
written as code onto a copy of film.py and a side file the copy read (make_retake.py, retake.json); the side file was
never saved with the film, and the site could not see the patch. Here they are data in the film's own folder:

    {"format": 1,
     "globals": {"STILL_LEAD": "...", "LIBAI": "..."},        a film-wide value, replaced
     "merge":   {"GLOSS": {"d05": ["云之君", "the lords of cloud"]}},   entries added to a film-wide dict
     "shots":   {"P07": {"set": {"clip_in": 12, "flip": true},  fields replaced
                         "append": {"video": "No subtitles."},  text added at the end of a field
                         "replace": {"still": [["old words", "new words"]]}}},   words replaced in a field
     "cues":    {"M7": {"set": {"last": "C08", "tail": 3.0}}},
     "new_cues": [{"after": "M7", "cue": {"id": "M7b", ...}}],
     "log":     [{"round": 8, "at": "...", "by": "owner", "target": "shot:P07", "change": {...}, "note": "..."}]}

``studio.load_film`` lays fixes.json over the film as it loads it, so every step (stills, plan, produce, timeline, the
exports and the site's resolved shots.json) sees one film. A shot's fixes are laid in the order set, append, replace:
a replacement may reword words an append added. A replacement whose words are no longer in the field, a shot or cue
the film does not have, or a shot field the studio does not read stops the load with the reason: a fix that silently
did nothing is worse than none.

    python -m studio.fixes show films/x [--shot P07]
    python -m studio.fixes check films/x
    python -m studio.fixes shot films/x P07 --round 8 --by owner --note "..." \\
        [--set clip_in=12 --set flip=true] [--append video "No subtitles."] [--replace still "old" "new"]
    python -m studio.fixes value films/x STILL_LEAD --round 8 --by NAME --note "..." --json '"..."' [--merge]
    python -m studio.fixes cue films/x M7 --round 8 --by NAME --note "..." --set last='"C08"'
    python -m studio.fixes cue films/x M7b --round 8 --by NAME --note "..." --after M7 --json '{...}'

Every command that changes fixes.json first keeps the file as it was before the round in the work folder's
notes/old/fixes.r<N>pre.json (once per round), and adds an entry to its log; the store saves fixes.json with the film
(every text file of the film's folder is a film record) and the old copy with the notes.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
from pathlib import Path

from .routes import FilmError

NAME = "fixes.json"
FORMAT = 1
SECTIONS = ("globals", "merge", "shots", "cues", "new_cues", "log")
# fields a shot may carry beyond S()'s own (S's docstring, "more"): what the studio's steps read
EXTRA_FIELDS = ("ref_lead", "still_lead", "sheet", "fix_sheet", "refs", "clip_in", "flip", "black", "sub_top",
                "key_frame_checks", "clip_checks", "lipsync", "edit_of")
TEXT_FIELDS = ("still", "video", "motion", "sound")


def empty() -> dict:
    return {"format": FORMAT, "globals": {}, "merge": {}, "shots": {}, "cues": {}, "new_cues": [], "log": []}


def path_of(film_dir) -> Path:
    return Path(film_dir) / NAME


def read(film_dir) -> dict | None:
    """The film's fixes.json, or None if it has none."""
    p = path_of(film_dir)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise FilmError(f"{p}: not JSON ({e})") from None
    check_shape(data, p)
    return data


def check_shape(data, where="fixes.json"):
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise FilmError(f"{where}: not a fixes file of format {FORMAT}")
    unknown = set(data) - set(SECTIONS) - {"format"}
    if unknown:
        raise FilmError(f"{where}: unknown sections {sorted(unknown)} (known: {', '.join(SECTIONS)})")
    for key, kind in (("globals", dict), ("merge", dict), ("shots", dict), ("cues", dict), ("new_cues", list),
                      ("log", list)):
        if not isinstance(data.get(key, kind()), kind):
            raise FilmError(f"{where}: {key} must be a {kind.__name__}")
    for sid, f in (data.get("shots") or {}).items():
        if not isinstance(f, dict) or set(f) - {"set", "append", "replace"}:
            raise FilmError(f"{where}: shot {sid}: only set, append and replace")
        for field, pairs in (f.get("replace") or {}).items():
            if not isinstance(pairs, list) or not all(isinstance(p, list) and len(p) == 2 and
                                                      all(isinstance(x, str) for x in p) for p in pairs):
                raise FilmError(f"{where}: shot {sid}: replace.{field} must be a list of [old, new] texts")
        for field, text in (f.get("append") or {}).items():
            if not isinstance(text, str):
                raise FilmError(f"{where}: shot {sid}: append.{field} must be text")
    for cid, f in (data.get("cues") or {}).items():
        if not isinstance(f, dict) or set(f) - {"set"}:
            raise FilmError(f"{where}: cue {cid}: only set")
    for n in data.get("new_cues") or []:
        if not (isinstance(n, dict) and isinstance(n.get("cue"), dict) and n["cue"].get("id")):
            raise FilmError(f"{where}: new_cues: each needs a cue with an id (and after: the cue it follows)")


TUPLE_FIELDS = ("card", "say", "pose2", "pre2", "sun")     # written as tuples in film.py (S()'s docstring)
TUPLE_LIST_FIELDS = ("sfx",)                                # a list of (name, at, gain) tuples


def _like(base, new, field=None):
    """new in the form of the value it replaces: a tuple where the film wrote a tuple (card, say), a list of tuples
    where it wrote one (sfx), as JSON cannot say."""
    if field in TUPLE_FIELDS and isinstance(new, list):
        return tuple(new)
    if field in TUPLE_LIST_FIELDS and isinstance(new, list):
        return [tuple(x) if isinstance(x, list) else x for x in new]
    if isinstance(base, tuple) and isinstance(new, list):
        return tuple(new)
    if isinstance(base, list) and base and all(isinstance(x, tuple) for x in base) and isinstance(new, list):
        return [tuple(x) if isinstance(x, list) else x for x in new]
    return new


def _tuples(d: dict, new: dict) -> dict:
    """Entries for a film-wide dict, in the form its own entries have (GLOSS holds tuples)."""
    shape = next(iter(d.values()), None) if d else None
    return {k: _like(d.get(k, shape), v) for k, v in new.items()}


def apply_shot(sid: str, shot: dict, f: dict, *, where="fixes.json") -> dict:
    """One shot (a dict as S() made it) with its fixes laid over: set, then append, then replace."""
    allowed = set(shot) | set(EXTRA_FIELDS)
    for k, v in (f.get("set") or {}).items():
        if k not in allowed or k in ("id", "act"):
            raise FilmError(f"{where}: shot {sid}: no field {k!r} to set (S() fields, or {', '.join(EXTRA_FIELDS)})")
        shot[k] = _like(shot.get(k), copy.deepcopy(v), k)
    for k, text in (f.get("append") or {}).items():
        if k not in TEXT_FIELDS:
            raise FilmError(f"{where}: shot {sid}: append works on {', '.join(TEXT_FIELDS)}, not {k!r}")
        shot[k] = ((shot.get(k) or "").rstrip() + " " + text.strip()).strip()
    for k, pairs in (f.get("replace") or {}).items():
        if k not in TEXT_FIELDS:
            raise FilmError(f"{where}: shot {sid}: replace works on {', '.join(TEXT_FIELDS)}, not {k!r}")
        for old, new in pairs:
            if old not in (shot.get(k) or ""):
                raise FilmError(f"{where}: shot {sid}: {k} no longer holds {old[:80]!r}; the fix was written for "
                                "other words (python -m studio.fixes show)")
            shot[k] = shot[k].replace(old, new)
    return shot


def apply(film, data: dict | None = None, *, where: str | None = None):
    """Lay the fixes over a loaded film module, in place. data: the fixes (default: the film folder's fixes.json)."""
    film_dir = getattr(film, "__dir_path__", None)
    if data is None:
        data = read(film_dir) if film_dir else None
        where = where or (str(path_of(film_dir)) if film_dir else NAME)
    if not data:
        return film
    where = where or NAME
    check_shape(data, where)
    for name, value in (data.get("globals") or {}).items():
        if not name.isupper():
            raise FilmError(f"{where}: globals: {name!r} is not a film-wide name (those are written in capitals)")
        setattr(film, name, _like(getattr(film, name, None), copy.deepcopy(value)))
    for name, entries in (data.get("merge") or {}).items():
        base = getattr(film, name, None)
        if base is None:
            base = {}
        if not isinstance(base, dict) or not isinstance(entries, dict):
            raise FilmError(f"{where}: merge: {name} is not a dict in the film")
        setattr(film, name, {**base, **_tuples(base, copy.deepcopy(entries))})
    shots = (data.get("shots") or {})
    seen = set()
    for act in (getattr(film, "SHOTS", None) or {}).values():
        for s in act:
            f = shots.get(s.get("id"))
            if f:
                apply_shot(s["id"], s, f, where=where)
                seen.add(s["id"])
    missing = set(shots) - seen
    if missing:
        raise FilmError(f"{where}: no shot {', '.join(sorted(missing))} in the film")
    cues = data.get("cues") or {}
    new = data.get("new_cues") or []
    if cues or new:
        out = [dict(c) for c in getattr(film, "CUES", [])]
        ids = [c.get("id") for c in out]
        for cid, f in cues.items():
            if cid not in ids:
                if any((n.get("cue") or {}).get("id") == cid for n in new):
                    continue    # a cue this file adds, changed below
                raise FilmError(f"{where}: no cue {cid} in the film")
            out[ids.index(cid)].update(copy.deepcopy(f.get("set") or {}))
        for n in new:
            cue = dict(copy.deepcopy(n["cue"]), **copy.deepcopy((cues.get(n["cue"]["id"]) or {}).get("set") or {}))
            ids = [c.get("id") for c in out]
            if cue["id"] in ids:
                raise FilmError(f"{where}: new cue {cue['id']} is already in the film")
            after = n.get("after")
            if after is not None and after not in ids:
                raise FilmError(f"{where}: new cue {cue['id']} follows {after}, which the film does not have")
            out.insert(ids.index(after) + 1 if after is not None else len(out), cue)
        film.CUES = out
    film.__fixes__ = data
    return film


# ------------------------------------------------------------------------------------- the site's view (read only)
def overlay_constants(env: dict, data: dict | None) -> dict:
    """A film.py's constants read without running it (studio.webapp.films.constants) with the fixes' film-wide
    values laid over, so the site shows the film as the studio loads it."""
    if not data:
        return env
    out = dict(env)
    for name, value in (data.get("globals") or {}).items():
        out[name] = copy.deepcopy(value)
    for name, entries in (data.get("merge") or {}).items():
        if isinstance(out.get(name), dict) and isinstance(entries, dict):
            out[name] = {**out[name], **copy.deepcopy(entries)}
    if (data.get("cues") or data.get("new_cues")) and isinstance(out.get("CUES"), list):
        cues = [dict(c) for c in out["CUES"] if isinstance(c, dict)]
        for cid, f in (data.get("cues") or {}).items():
            for c in cues:
                if c.get("id") == cid:
                    c.update(copy.deepcopy(f.get("set") or {}))
        for n in data.get("new_cues") or []:
            ids = [c.get("id") for c in cues]
            cue = copy.deepcopy(n.get("cue") or {})
            if cue.get("id") in ids:
                continue
            at = ids.index(n["after"]) + 1 if n.get("after") in ids else len(cues)
            cues.insert(at, cue)
        out["CUES"] = cues
    return out


def overlay_shot_calls(calls: dict, data: dict | None) -> dict:
    """{shot id: S() keywords} (studio.webapp.films.shot_calls) with each shot's fixes laid over, where they can be:
    a replacement whose words are not there is skipped here (the studio refuses the film; the site still shows it)."""
    if not data:
        return calls
    out = {k: dict(v) for k, v in calls.items()}
    for sid, f in (data.get("shots") or {}).items():
        if sid not in out:
            continue
        s = out[sid]
        for k, v in (f.get("set") or {}).items():
            s[k] = copy.deepcopy(v)
        for k, text in (f.get("append") or {}).items():
            if isinstance(s.get(k, ""), str):
                s[k] = ((s.get(k) or "").rstrip() + " " + text.strip()).strip()
        for k, pairs in (f.get("replace") or {}).items():
            for old, new in pairs:
                if isinstance(s.get(k), str) and old in s[k]:
                    s[k] = s[k].replace(old, new)
    return out


# ------------------------------------------------------------------------------------------------- changing it
def keep_old(film_dir, work, round_no: int) -> Path | None:
    """The fixes as they were before round N, once: <work>/notes/old/fixes.r<N>pre.json."""
    src = path_of(film_dir)
    dst = Path(work) / "notes" / "old" / f"fixes.r{int(round_no)}pre.json"
    if dst.exists():
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding="utf-8") if src.exists() else json.dumps(empty(), indent=1) + "\n",
                   encoding="utf-8")
    return dst


def write(film_dir, data: dict):
    check_shape(data, path_of(film_dir))
    p = path_of(film_dir)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def change(film_dir, work, round_no: int, by: str, note: str, target: str, edit) -> dict:
    """Change fixes.json with edit(data), after keeping the old copy; the film must still load with the change, or
    nothing is written. Returns the new data."""
    from . import load_film
    if not note or not note.strip():
        raise FilmError("say why (--note): the round log quotes it")
    data = read(film_dir) or empty()
    before = copy.deepcopy(data)
    edit(data)
    data.setdefault("log", []).append({"round": int(round_no), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                       "by": by, "target": target, "change": _diff(before, data, target),
                                       "note": note.strip()})
    check_shape(data)
    film = load_film(film_dir, fixes=False)
    apply(film, copy.deepcopy(data))        # refuses a fix that does not fit the film, before anything is written
    keep_old(film_dir, work, round_no)
    write(film_dir, data)
    return data


def _diff(before: dict, after: dict, target: str) -> dict:
    kind, _, key = target.partition(":")
    section = {"shot": "shots", "cue": "cues", "value": "globals", "merge": "merge"}.get(kind)
    if kind == "cue" and not (before.get("cues") or {}).get(key) and not (after.get("cues") or {}).get(key):
        return {"new_cue": next((n for n in after.get("new_cues") or [] if n["cue"]["id"] == key), None)}
    if section is None:
        return {}
    a, b = (before.get(section) or {}).get(key), (after.get(section) or {}).get(key)
    return {"before": a, "after": b}


def parse_value(text: str):
    """A value given on the command line: JSON where it reads as JSON (12, true, "x", [..]), else the text itself."""
    try:
        return json.loads(text)
    except ValueError:
        return text


# ------------------------------------------------------------------------------------------------ command line
def _show(film_dir, data: dict, shot: str | None):
    from . import load_film
    base = {s["id"]: s for s in load_film(film_dir, fixes=False).all_shots()}
    film = load_film(film_dir)
    now = {s["id"]: s for s in film.all_shots()}
    for name in sorted(data.get("globals") or {}):
        if not shot:
            print(f"value {name}: replaced ({len(json.dumps(data['globals'][name], ensure_ascii=False))} characters)")
    for name, entries in sorted((data.get("merge") or {}).items()):
        if not shot:
            print(f"value {name}: {len(entries)} entries added or replaced: {', '.join(sorted(entries))}")
    for sid in sorted(data.get("shots") or {}):
        if shot and sid != shot:
            continue
        print(f"shot {sid}:")
        for k in sorted(set(base.get(sid, {})) | set(now.get(sid, {}))):
            a, b = base.get(sid, {}).get(k), now.get(sid, {}).get(k)
            if a != b:
                if isinstance(a, str) and isinstance(b, str) and len(a) + len(b) > 160:
                    print(f"  {k}: was {len(a)} characters, now {len(b)}")
                else:
                    print(f"  {k}: {a!r} -> {b!r}")
    for cid in sorted(data.get("cues") or {}):
        if not shot:
            print(f"cue {cid}: {json.dumps(data['cues'][cid].get('set'), ensure_ascii=False)}")
    for n in data.get("new_cues") or []:
        if not shot:
            print(f"cue {n['cue']['id']}: new, after {n.get('after')}")
    rounds: dict = {}
    for e in data.get("log") or []:
        if not shot or e.get("target") == f"shot:{shot}":
            rounds.setdefault(e.get("round"), []).append(e)
    for r in sorted(rounds, key=lambda x: (x is None, x)):
        print(f"round {r}: {len(rounds[r])} changes")
        for e in rounds[r]:
            print(f"  {e.get('target')}  by {e.get('by')}: {e.get('note')}")


def main(argv=None) -> int:
    from . import load_film, work_dir
    ap = argparse.ArgumentParser(prog="python -m studio.fixes", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show", help="what the fixes change, shot by shot, and the log by round")
    p.add_argument("film")
    p.add_argument("--shot")
    p = sub.add_parser("check", help="load the film with its fixes (every replacement must find its words)")
    p.add_argument("film")

    def common(p):
        p.add_argument("film")
        p.add_argument("--round", type=int, required=True, help="the review round this fix belongs to")
        p.add_argument("--by", required=True, help="who decided it (owner, a reviewer, the agent)")
        p.add_argument("--note", required=True, help="why, in a sentence; quote the owner's words where they asked")
        p.add_argument("--work", help="the film's work folder, for the old copy (default: $CINEMA_WORK/<SLUG>)")

    p = sub.add_parser("shot", help="fix one shot")
    common(p)
    p.add_argument("shot")
    p.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE",
                   help="replace a field; VALUE is JSON where it reads as JSON (12, true, [..]), else text")
    p.add_argument("--unset", action="append", default=[], metavar="FIELD", help="drop an earlier set of this field")
    p.add_argument("--append", nargs=2, action="append", default=[], metavar=("FIELD", "TEXT"))
    p.add_argument("--replace", nargs=3, action="append", default=[], metavar=("FIELD", "OLD", "NEW"))
    p = sub.add_parser("value", help="replace a film-wide value (or, with --merge, add entries to a film-wide dict)")
    common(p)
    p.add_argument("name")
    p.add_argument("--json", required=True, help="the value as JSON")
    p.add_argument("--merge", action="store_true", help="add these entries to the film's dict instead of replacing it")
    p = sub.add_parser("cue", help="change a music cue, or add one (--after)")
    common(p)
    p.add_argument("cue")
    p.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE")
    p.add_argument("--after", help="add a new cue after this one; --json gives it")
    p.add_argument("--json", help="the new cue as JSON (with --after)")
    a = ap.parse_args(argv)
    try:
        film_dir = Path(a.film)
        if film_dir.is_file():
            film_dir = film_dir.parent
        if a.cmd == "show":
            data = read(film_dir)
            if not data:
                print(f"{film_dir}: no {NAME}")
                return 0
            _show(film_dir, data, a.shot)
            return 0
        if a.cmd == "check":
            film = load_film(film_dir)
            data = getattr(film, "__fixes__", None)
            print(f"{film_dir}: loads" + (f" with {len(data.get('shots') or {})} shots, {len(data.get('globals') or {})}"
                                          f" values, {len(data.get('cues') or {}) + len(data.get('new_cues') or [])} "
                                          "cues fixed" if data else f" (no {NAME})"))
            return 0
        slug = load_film(film_dir, fixes=False).SLUG
        work = Path(a.work) if a.work else work_dir(slug)
        if a.cmd == "shot":
            def edit(d):
                f = d["shots"].setdefault(a.shot, {})
                for item in a.set:
                    k, sep, v = item.partition("=")
                    if not sep:
                        raise FilmError(f"--set {item!r}: FIELD=VALUE")
                    f.setdefault("set", {})[k] = parse_value(v)
                    if k in TEXT_FIELDS:    # the whole text replaced: earlier word changes to it are void
                        (f.get("append") or {}).pop(k, None)
                        (f.get("replace") or {}).pop(k, None)
                for k in a.unset:
                    (f.get("set") or {}).pop(k, None)
                for k, text in a.append:
                    f.setdefault("append", {})
                    f["append"][k] = ((f["append"].get(k) or "") + " " + text).strip()
                for k, old, new in a.replace:
                    f.setdefault("replace", {}).setdefault(k, []).append([old, new])
                for key in ("set", "append", "replace"):
                    if key in f and not f[key]:
                        del f[key]
                if not f:
                    del d["shots"][a.shot]
            target = f"shot:{a.shot}"
        elif a.cmd == "value":
            value = parse_value(a.json)

            def edit(d):
                if a.merge:
                    if not isinstance(value, dict):
                        raise FilmError("--merge needs a JSON object of entries")
                    d["merge"].setdefault(a.name, {}).update(value)
                else:
                    d["globals"][a.name] = value
            target = f"{'merge' if a.merge else 'value'}:{a.name}"
        else:
            def edit(d):
                if a.after is not None:
                    if not a.json:
                        raise FilmError("--after needs --json: the new cue")
                    cue = json.loads(a.json)
                    cue["id"] = a.cue
                    d["new_cues"] = [n for n in d["new_cues"] if n["cue"]["id"] != a.cue] + \
                        [{"after": a.after, "cue": cue}]
                for item in a.set:
                    k, sep, v = item.partition("=")
                    if not sep:
                        raise FilmError(f"--set {item!r}: FIELD=VALUE")
                    d["cues"].setdefault(a.cue, {}).setdefault("set", {})[k] = parse_value(v)
            target = f"cue:{a.cue}"
        data = change(film_dir, work, a.round, a.by, a.note, target, edit)
        print(f"{path_of(film_dir)}: {target} changed (round {a.round}); {len(data['log'])} changes on record; "
              f"the copy before round {a.round} is in {Path(work) / 'notes/old'}")
        return 0
    except FilmError as e:
        print(f"studio.fixes: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
