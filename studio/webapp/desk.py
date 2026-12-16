"""The studio site's work on the bucket: the library, each film's versions, a version scene by scene, and the
checkpoints: drafts, Save Version, Continue from version N, Restore, Promote and Lock.

The model is zwangab91/storyvid's Paperwing Studio (paperwing/webapp/paperwing_ui.py), on this repository's store
(studio/store.py):

    a version      films/<film>/versions/<n>.json (or experiments/...), written once, never changed. What the site adds
                   to a version is its own record, site/edits.json (films.EDITS): notes on the film and on each shot,
                   a verdict per shot (keep / fix / retake), proposed prompts, and marks on single frames of the film or
                   of a shot's clip. The version's files and renders are the same objects as the version it was made
                   from: nothing is copied.
    the draft      renders/drafts/<area>/<film>.json: changes that are not a version yet. Every change on the site is
                   kept there a moment after it is made (save), each write replacing only the generation the page
                   read, so two windows never overwrite each other unseen. "state" is open (unsaved changes), saved
                   (it became version savedAs) or discarded. Its "base" is the latest version when it started; a
                   draft started from an older version (Continue from version N) also has "from": N, whose content it
                   holds.
    Save Version   the draft becomes the next version (with an optional name, "label"). If another version was saved
                   since the draft started, the site asks first: save the draft as it is (force: the content it
                   started from), or move its notes onto the newest version (rebase).
    Restore        version N's content, notes included, saved as the next version at once.
    Promote        an experiment's version becomes the next version of the film it started from: the same objects.
    Lock           renders/locks/<area>/<film>.json: a film locked as Golden Master takes no new version from the
                   site until it is unlocked (fails closed: a lock that cannot be read refuses the save).

Drafts and locks live under renders/, the one place the store's service account may replace an object
(scripts/setup_storage.sh). Nothing here deletes anything.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import threading
import time
import urllib.parse
import uuid
from concurrent.futures import ThreadPoolExecutor

from .. import store as S
from ..gcs import NotFound, PreconditionFailed, StoreError, load_config
from . import films as F
from . import stages

DRAFTS = "renders/drafts"
LOCKS = "renders/locks"
LABEL_MAX = 120
SESSION_MAX = 40
DRAFT_META = ("state", "base", "from", "saved", "by", "session", "savedAs", "kind")
# the takes index, kept in memory: each version's takes by (bucket, version object, generation), which never change,
# and each family's index by (bucket, area, film) with the versions it was made from
_REFS: dict = {}
_TAKES: dict = {}
_CACHE_LOCK = threading.Lock()
# the experiments' listing and histories, kept a short while (every takes index and family reads them; a version saved
# meanwhile shows up once they are read again)
_EXPS: dict = {}
EXPERIMENTS_TTL = 30.0      # seconds
# a takes index made from scratch reads one record per version of the family: newest first, and stops (partial) past
# these, well inside a Vercel function's 60 seconds; what it read is kept, so the next request goes on from there
TAKES_SECONDS = 25.0
TAKES_RECORDS = 400


class BadSave(Exception):
    """A refusal the site shows as it is: an HTTP status, a sentence, and fields the page acts on."""

    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def draft_object(area: str, film: str) -> str:
    S.check_id(area, film)
    return f"{DRAFTS}/{area}/{film}.json"


def lock_object(area: str, film: str) -> str:
    S.check_id(area, film)
    return f"{LOCKS}/{area}/{film}.json"


STORE_NAME = "Cinema"   # the site's name for its bucket, as Paperwing's panel says "Cloud Storage / Paperwing"
CONSOLE_BROWSER = "https://console.cloud.google.com/storage/browser/"
_CARDS: dict = {}       # (bucket, version object, generation) -> the Library card's counts (Desk.cards)


def card(view: dict) -> dict:
    """A version's counts for its Library card, from its view (films.build)."""
    shots = view.get("shots") or []
    langs = [name for name, k in (("ZH", "zh"), ("EN", "en")) if any((s.get("line") or {}).get(k) for s in shots)]
    cast = view.get("cast") or []
    # the poster: the first shot's key frame (a media link, which does not change with the version)
    poster = next((s["stills"][0].get("url") for s in shots if s.get("stills")), None)
    return {"title": view.get("title") or {}, "shots": len(shots), "poster": poster,
            "frames": sum(1 for s in shots if s.get("stills")), "clips": sum(1 for s in shots if s.get("clip")),
            "cast": len(cast), "sheets": sum(1 for c in cast if c.get("sheet")),
            "lines": len(view.get("voice") or []), "cues": len(view.get("cues") or []), "languages": langs,
            "seconds": view.get("duration") or None,
            "films": sum(1 for r in view.get("renders") or [] if r.get("kind") == "video")}


def _int(v, default=None):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _version_row(h: dict) -> dict:
    """A history entry (the version object's metadata) as the pages show it."""
    out = {"version": h["version"], "saved": h.get("saved"), "by": h.get("by"), "what": h.get("what"),
           "note": h.get("note"), "parent": h.get("parent") or None, "label": h.get("label") or None,
           "restoredFrom": _int(h.get("restoredFrom")), "basedOn": _int(h.get("basedOn")),
           "commit": h.get("commit"), "files": _int(h.get("files"), 0), "renders": _int(h.get("renders"), 0),
           "bytes": _int(h.get("bytes"), 0), "shots": _int(h.get("shots")), "seconds": h.get("seconds") or None}
    try:
        out["seconds"] = float(out["seconds"]) if out["seconds"] is not None else None
    except ValueError:
        out["seconds"] = None
    return out


def _parent_ref(text: str | None) -> dict | None:
    if not text:
        return None
    try:
        area, film, v = S.parse_ref(text)
    except StoreError:
        return None
    return {"area": area, "film": film, "version": v}


SHOT_FIELDS = ("note", "verdict", "still_prompt", "video_prompt", "still_pick", "clip_pick", "grade")
ITEM_FIELDS = {"voice": ("note", "verdict", "pick"), "cues": ("note", "verdict", "pick", "gain"),
               "cast": ("note", "verdict", "pick", "shots")}
ITEM_NAMES = {"voice": "line", "cues": "cue", "cast": "character"}


def merge_edits(start: dict, mine: dict, theirs: dict) -> tuple[dict, list[str]]:
    """Three-way merge of the site's notes: what a draft changed since `start` (the version it started from), put on
    `theirs` (a version saved since). Each field of each shot, line, cue and character, the film's and the look's
    note, each frame mark (by where, frame and render) and each ask (by its id) merges on its own: a side that left
    it as it was takes the other side's (an ask added on one side is kept; one removed on one side and left alone
    on the other is removed). When both changed the same one differently, it is a conflict, named in the list
    ('note on A02', 'ask a1b2c3'), and the draft's value stands in the result."""
    start, mine, theirs = F.clean_edits(start), F.clean_edits(mine), F.clean_edits(theirs)
    conflicts: list[str] = []

    def pick(s, m, t, name):
        if m == s:
            return t
        if t == s or t == m:
            return m
        conflicts.append(name)
        return m

    def mark_key(m: dict) -> tuple:
        return m["where"], m["frame"], m.get("render") or ""

    out: dict = {"format": 2, "film": {}, "shots": {}, "voice": {}, "cues": {}, "cast": {}, "style": {}, "asks": []}
    note = pick(start["film"].get("note"), mine["film"].get("note"), theirs["film"].get("note"), "the film's note")
    if note:
        out["film"]["note"] = note
    note = pick(start["style"].get("note"), mine["style"].get("note"), theirs["style"].get("note"), "the note on the look")
    if note:
        out["style"]["note"] = note
    a, b, c = start["shots"], mine["shots"], theirs["shots"]
    for sid in sorted(set(a) | set(b) | set(c)):
        x, y, z = a.get(sid) or {}, b.get(sid) or {}, c.get(sid) or {}
        o = {}
        for k in SHOT_FIELDS:
            v = pick(x.get(k), y.get(k), z.get(k), f"{k.replace('_', ' ')} on {sid}")
            if v:
                o[k] = v
        mx, my, mz = ({mark_key(m): m for m in d.get("marks") or []} for d in (x, y, z))
        marks = []
        for key in sorted(set(mx) | set(my) | set(mz)):
            m = pick(mx.get(key), my.get(key), mz.get(key), f"frame mark on {sid} at frame {key[1]}")
            if m:
                marks.append(m)
        if marks:
            o["marks"] = marks
        if o:
            out["shots"][sid] = o
    for section, fields in ITEM_FIELDS.items():
        a, b, c = start[section], mine[section], theirs[section]
        for iid in sorted(set(a) | set(b) | set(c)):
            x, y, z = a.get(iid) or {}, b.get(iid) or {}, c.get(iid) or {}
            o = {}
            for k in fields:
                v = pick(x.get(k), y.get(k), z.get(k), f"{k} on {ITEM_NAMES[section]} {iid}")
                if v is not None:       # an empty list of tagged shots is kept: it untags them all
                    o[k] = v
            if o:
                out[section][iid] = o
    ax, ay, az = ({q["id"]: q for q in d["asks"]} for d in (start, mine, theirs))
    for aid in sorted(set(ax) | set(ay) | set(az), key=lambda i: ((ay.get(i) or az.get(i) or ax[i])["added"], i)):
        q = pick(ax.get(aid), ay.get(aid), az.get(aid), f"ask {aid}")
        if q:
            out["asks"].append(q)
    return F.clean_edits(out), conflicts


def changes(old: dict, new: dict) -> str:
    """What a draft changed against the version it started from, in a line: 'note on P08, P09 · verdict on A03 ·
    2 frame marks on P08 · take picked for u05, M3 · 2 asks added · a note on the film'."""
    old, new = F.clean_edits(old), F.clean_edits(new)
    a, b = old["shots"], new["shots"]
    kinds = {"note": [], "verdict": [], "prompt": [], "marks": [], "pick": [], "level": [], "tags": [], "grade": []}
    marks = 0
    for sid in sorted(set(a) | set(b)):
        x, y = a.get(sid) or {}, b.get(sid) or {}
        if x.get("note") != y.get("note"):
            kinds["note"].append(sid)
        if x.get("verdict") != y.get("verdict"):
            kinds["verdict"].append(sid + (f" ({y['verdict']})" if y.get("verdict") else " (cleared)"))
        if x.get("still_prompt") != y.get("still_prompt") or x.get("video_prompt") != y.get("video_prompt"):
            kinds["prompt"].append(sid)
        if x.get("still_pick") != y.get("still_pick") or x.get("clip_pick") != y.get("clip_pick"):
            kinds["pick"].append(sid)
        if x.get("grade") != y.get("grade"):
            kinds["grade"].append(sid)
        mx, my = x.get("marks") or [], y.get("marks") or []
        if mx != my:
            kinds["marks"].append(sid)
            marks += abs(len(my) - len(mx)) or 1
    for section in ITEM_FIELDS:
        a, b = old[section], new[section]
        for iid in sorted(set(a) | set(b)):
            x, y = a.get(iid) or {}, b.get(iid) or {}
            if x.get("note") != y.get("note"):
                kinds["note"].append(iid)
            if x.get("verdict") != y.get("verdict"):
                kinds["verdict"].append(iid + (f" ({y['verdict']})" if y.get("verdict") else " (cleared)"))
            if x.get("pick") != y.get("pick"):
                kinds["pick"].append(iid)
            if x.get("gain") != y.get("gain"):
                kinds["level"].append(iid)
            if x.get("shots") != y.get("shots"):
                kinds["tags"].append(iid)

    def ids(xs):
        return ", ".join(xs[:6]) + (f" and {len(xs) - 6} more" if len(xs) > 6 else "")
    parts = []
    if kinds["note"]:
        parts.append(f"note on {ids(kinds['note'])}")
    if kinds["verdict"]:
        parts.append(f"verdict on {ids(kinds['verdict'])}")
    if kinds["prompt"]:
        parts.append(f"proposed prompt for {ids(kinds['prompt'])}")
    if kinds["marks"]:
        parts.append(f"frame marks on {ids(kinds['marks'])}")
    if kinds["pick"]:
        parts.append(f"take picked for {ids(kinds['pick'])}")
    if kinds["level"]:
        parts.append(f"level of {ids(kinds['level'])}")
    if kinds["grade"]:
        parts.append(f"grade of {ids(kinds['grade'])}")
    if kinds["tags"]:
        parts.append(f"shots tagged for {ids(kinds['tags'])}")
    ax, ay = {q["id"]: q for q in old["asks"]}, {q["id"]: q for q in new["asks"]}
    added, gone = set(ay) - set(ax), set(ax) - set(ay)
    changed = [i for i in set(ax) & set(ay) if ax[i] != ay[i]]
    for n, word in ((len(added), "added"), (len(gone), "removed"), (len(changed), "changed")):
        if n:
            parts.append(f"{n} ask{'s' * (n != 1)} {word}")
    if old["style"].get("note") != new["style"].get("note"):
        parts.append("a note on the look")
    if old["film"].get("note") != new["film"].get("note"):
        parts.append("a note on the film")
    return " · ".join(parts)[:S.META_TEXT]


class Desk:
    """Everything the site reads and writes, over one Store. `listed(area, film)` says which films the site shows
    (STUDIO_FOLDERS); `code` names the code that saves (on Vercel, the deployment's commit)."""

    def __init__(self, st: S.Store, listed=None, code: str | None = None):
        self.st = st
        self.listed = listed or (lambda area, film: True)
        self.code = code

    # ------------------------------------------------------------------ working copies (drafts, locks)
    def working(self, name: str) -> tuple[dict | None, str]:
        """A working copy and its generation, or (None, "0") if there is none."""
        meta = self.st.b.meta(name)
        if meta is None:
            return None, "0"
        gen = str(meta.get("generation"))
        try:
            return self.st.b.read_json(name, gen), gen
        except NotFound:  # replaced between the two reads
            return self.working(name)

    def put_working(self, name: str, rec: dict, generation: str | None = None) -> str:
        """Write a working copy. generation: replace only that generation ("0": only if there is none), else
        PreconditionFailed; None: whatever is there. -> its new generation."""
        body = json.dumps(rec, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        meta = {k: rec.get(k) for k in DRAFT_META}
        meta["what"] = (rec.get("what") or "")[:S.META_TEXT]
        meta = {k: str(v) for k, v in meta.items() if v not in ("", None)}
        meta["saveId"] = save_id = uuid.uuid4().hex
        try:
            res = self.st.b.upload(name, body, create_only=generation == "0", metadata=meta,
                                   if_generation=generation if generation not in (None, "0") else None,
                                   ctype="application/json", cache_control="no-store")
        except PreconditionFailed:
            got = self.st.b.meta(name) if generation is not None else None
            if got and (got.get("metadata") or {}).get("saveId") == save_id:  # it landed; its reply was lost
                return str(got.get("generation") or "")
            raise
        return str(res.get("generation") or "")

    def _listing(self, prefix: str) -> dict[str, dict]:
        items, _ = self.st.b.list(prefix)
        out = {}
        for it in items:
            m = re.search(r"/([^/]+)\.json$", it["name"])
            if m:
                meta = dict(it.get("metadata") or {})
                for k in ("base", "from", "savedAs"):
                    meta[k] = _int(meta.get(k))
                out[m.group(1)] = {**meta, "generation": str(it.get("generation") or "")}
        return out

    def drafts(self, area: str) -> dict[str, dict]:
        """film -> its draft's metadata (state, base, from, saved, what), in one listing."""
        return self._listing(f"{DRAFTS}/{area}/")

    def locks(self, area: str) -> dict[str, bool]:
        return {k: v.get("state") == "locked" for k, v in self._listing(f"{LOCKS}/{area}/").items()}

    def is_locked(self, area: str, film: str) -> bool:
        rec, _ = self.working(lock_object(area, film))
        return bool(rec and rec.get("state") == "locked")

    def refuse_if_locked(self, area: str, film: str):
        try:
            locked = self.is_locked(area, film)
        except StoreError as e:
            raise BadSave(503, f"Could not check whether {area}/{film} is locked as Golden Master ({e.message}); "
                               "nothing was saved. Try again in a minute.", locked=None)
        if locked:
            raise BadSave(409, f"{area}/{film} is locked as Golden Master: unlock it on its Versions page first.",
                          locked=True)

    def draft_of(self, area: str, film: str) -> tuple[dict | None, str]:
        """The film's open draft (None if it has no unsaved changes) and the generation a write must replace."""
        d, gen = self.working(draft_object(area, film))
        return (d if d and d.get("state") == "open" else None), gen

    # ------------------------------------------------------------------ reading
    def check(self, area: str, film: str):
        try:
            S.check_id(area, film)
        except StoreError as e:
            raise BadSave(400, e.message)
        if not self.listed(area, film):
            raise BadSave(404, f"{area}/{film} is not listed on this site")

    def library(self) -> dict:
        """Every film and experiment the site lists, with its latest version, its draft and its lock."""
        out = {}
        for area in S.AREAS:
            names = [n for n in self.st.films(area) if self.listed(area, n)]
            with ThreadPoolExecutor(max_workers=8) as ex:
                hists = dict(zip(names, ex.map(lambda n, a=area: self.st.history(a, n), names)))
            drafts, locks = self.drafts(area), self.locks(area)
            rows = []
            for n in names:
                h = hists[n]
                if not h:
                    continue
                d = drafts.get(n) or {}
                rows.append({"area": area, "film": n, "versions": len(h), "latest": _version_row(h[-1]),
                             "origin": _parent_ref(h[0].get("parent")), "locked": bool(locks.get(n)),
                             "draft": ({"base": d.get("base"), "from": d.get("from"), "saved": d.get("saved"),
                                        "what": d.get("what"), "stale": d.get("base") != h[-1]["version"]}
                                       if d.get("state") == "open" else None)})
            rows.sort(key=lambda r: r["latest"].get("saved") or "", reverse=True)
            out[area] = rows
        out["store"] = self.store_info()
        return out

    def store_info(self) -> dict:
        """Where the films are kept, as the Google Cloud panel names it: the bucket, and its page in the Google Cloud
        console (only for the bucket studio/store.json or CINEMA_STORE names: a test's or a local fake has none)."""
        b = self.st.b
        cfg = load_config() or {}
        url = None
        if cfg.get("bucket") == b.name and urllib.parse.urlsplit(getattr(b, "base", "")).netloc == "storage.googleapis.com":
            url = CONSOLE_BROWSER + urllib.parse.quote(b.name) + (
                f"?project={urllib.parse.quote(cfg['project'])}" if cfg.get("project") else "")
        return {"name": STORE_NAME, "bucket": b.name, "url": url}

    def cards(self) -> dict:
        """Each listed film's and experiment's latest version counted as the Library's cards show it: shots, key
        frames, clips, cast sheets, lines, cues, the languages of its lines, its length. Reading a version means
        reading its record and building its view (films.build), so each count is kept in this process by the version
        object and its generation: a saved version never changes. A version that cannot be counted says why."""
        jobs = [(a, n) for a in S.AREAS for n in self.st.films(a) if self.listed(a, n)]
        bucket = (getattr(self.st.b, "base", ""), self.st.b.name)

        def one(job):
            area, n = job
            try:
                h = self.st.history(area, n)
                if not h:
                    return None
                top = h[-1]
                key = (bucket, top.get("object"), top.get("generation"))
                with _CACHE_LOCK:
                    got = _CARDS.get(key)
                if got is None:
                    rec = self.st.record(area, n, top["version"])
                    if rec is None:
                        return None
                    got = card(F.build(rec, top["version"]))
                    with _CACHE_LOCK:
                        _CARDS[key] = got
                return {**got, "version": top["version"], "saved": top.get("saved")}
            except Exception as e:  # noqa: BLE001 -- one production that cannot be counted does not empty the Library
                return {"error": f"{type(e).__name__}: {e}"[:300]}
        out: dict = {a: {} for a in S.AREAS}
        with ThreadPoolExecutor(max_workers=8) as ex:
            for (area, n), c in zip(jobs, ex.map(one, jobs)):
                if c is not None:
                    out[area][n] = c
        return out

    def versions(self, area: str, film: str) -> dict:
        """A film's versions, newest first, with its draft, its lock, and the experiments that branch from it (each
        with its own versions, the version it started from, and the film versions it was promoted as). For an
        experiment: where it started, and the film versions it became."""
        self.check(area, film)
        hist = self.st.history(area, film)
        if not hist:
            raise BadSave(404, f"{area}/{film} has no versions")
        rows = [_version_row(h) for h in reversed(hist)]
        latest = hist[-1]["version"]
        exps, origin, promoted_as = [], _parent_ref(hist[0].get("parent")), []
        if area == "films":
            names = [n for n in self.st.films("experiments") if self.listed("experiments", n)]
            with ThreadPoolExecutor(max_workers=8) as ex:
                hists = dict(zip(names, ex.map(lambda n: self.st.history("experiments", n), names)))
            firsts = {n: _parent_ref(h[0].get("parent")) if h else None for n, h in hists.items()}

            def root(n, seen=()):
                p = firsts.get(n) or {}
                if p.get("area") == "films":
                    return p.get("film")
                if p.get("area") == "experiments" and p.get("film") not in seen + (n,):
                    return root(p.get("film"), seen + (n,))
                return None
            ups: dict[str, list] = {}
            for r in rows:
                p = _parent_ref(r.get("parent"))
                if p and p["area"] == "experiments":
                    ups.setdefault(p["film"], []).append({"version": r["version"], "from": p["version"]})
            for n in names:
                h = hists[n]
                if h and root(n) == film:
                    last = h[-1]["version"]
                    exps.append({"area": "experiments", "film": n, "versions": len(h), "from": firsts[n],
                                 "promotedAs": ups.get(n, []),
                                 "promoted": next((u["version"] for u in ups.get(n, []) if u["from"] == last), None),
                                 "latest": _version_row(h[-1]),
                                 "history": [_version_row(x) for x in reversed(h)]})
            exps.sort(key=lambda e: e["latest"].get("saved") or "", reverse=True)
        elif origin and origin["area"] == "films":
            try:
                for h in self.st.history("films", origin["film"]):
                    p = _parent_ref(h.get("parent"))
                    if p and p["area"] == "experiments" and p["film"] == film:
                        promoted_as.append({"version": h["version"], "from": p["version"]})
            except StoreError:
                pass
        d = self.drafts(area).get(film) or {}
        draft = None
        if d.get("state") == "open":
            draft = {"base": d.get("base"), "from": d.get("from"), "saved": d.get("saved"), "what": d.get("what"),
                     "session": d.get("session"), "stale": d.get("base") != latest}
        return {"area": area, "film": film, "latest": latest, "versions": rows, "experiments": exps,
                "origin": origin, "promotedAs": promoted_as, "draft": draft,
                "locked": self.locks(area).get(film, False)}

    # ------------------------------------------------------------------ the takes index
    def _experiments(self) -> tuple[dict, dict]:
        """({experiment: its versions}, {experiment: the version its first one started from}) of the listed ones.
        The listing and each history are kept for EXPERIMENTS_TTL seconds in this process."""
        bucket, t = (self.st.b.base, self.st.b.name), time.monotonic()
        with _CACHE_LOCK:
            hit = _EXPS.get((bucket, None))
        if hit and t - hit[0] < EXPERIMENTS_TTL:
            every = hit[1]
        else:
            every = self.st.films("experiments")
            with _CACHE_LOCK:
                _EXPS[(bucket, None)] = (t, every)
        names = [n for n in every if self.listed("experiments", n)]

        def history(n):
            with _CACHE_LOCK:
                got = _EXPS.get((bucket, n))
            if got and t - got[0] < EXPERIMENTS_TTL:
                return got[1]
            h = self.st.history("experiments", n)
            with _CACHE_LOCK:
                _EXPS[(bucket, n)] = (time.monotonic(), h)
            return h
        with ThreadPoolExecutor(max_workers=8) as ex:
            hists = dict(zip(names, ex.map(history, names)))
        return hists, {n: _parent_ref(h[0].get("parent")) if h else None for n, h in hists.items()}

    def related(self, area: str, film: str) -> dict[tuple[str, str], list[dict]]:
        """{(area, film): its versions} of a film's family, whose takes a page may pick from: for a film, itself and
        the experiments that started from it (or are named <film>_...); for an experiment, the film it started from
        and that film's family (an experiment that started from no film: itself and those named after it)."""
        self.check(area, film)
        hists, firsts = self._experiments()

        def root(n, seen=()):
            p = firsts.get(n) or {}
            if p.get("area") == "films":
                return p.get("film")
            if p.get("area") == "experiments" and p.get("film") not in seen + (n,):
                return root(p.get("film"), seen + (n,))
            return None
        top = film if area == "films" else root(film)
        out: dict = {}
        if top and self.listed("films", top):
            h = self.st.history("films", top)
            if h:
                out[("films", top)] = h
        for n, h in hists.items():
            if h and (n == film and area == "experiments" or (top and (root(n) == top or n.startswith(top + "_")))
                      or (not top and n.startswith(film + "_"))):
                out[("experiments", n)] = h
        return out

    def takes(self, area: str, film: str, *, seconds: float | None = None, records: int | None = None) -> dict:
        """Every take of every slot across the film's family (related), newest version first, each object once:
        {"slots": {"speech:u05": [TakeRef ...]}, "films": [...], "partial": bool}. Kept in memory for as long as no
        version of the family changes (their objects' generations). Made from scratch, it reads the versions newest
        first and stops after `seconds` (TAKES_SECONDS) or `records` version records read (TAKES_RECORDS): then
        "partial" is true and "missing" says how many versions were not read yet (each one read is kept, so asking
        again goes on from there)."""
        family = self.related(area, film)
        if not family:
            raise BadSave(404, f"{area}/{film} has no versions")
        sign = tuple(sorted((a, f, h["version"], str(h.get("generation"))) for (a, f), hs in family.items() for h in hs))
        key = (self.st.b.base, self.st.b.name, area, film)
        with _CACHE_LOCK:
            hit = _TAKES.get(key)
        if hit and hit[0] == sign:
            return hit[1]
        rows = [(a, f, h) for (a, f), hs in family.items() for h in hs]
        # newest first: by when each was saved, then by its object's generation (a bucket's generations grow with
        # time, so two saves in the same second still come in order)
        order = sorted(range(len(rows)), key=lambda i: (rows[i][2].get("saved") or "",
                                                        _int(rows[i][2].get("generation"), 0)), reverse=True)
        deadline = time.monotonic() + (TAKES_SECONDS if seconds is None else seconds)
        budget = [TAKES_RECORDS if records is None else records]

        def cache_key(row):
            return (self.st.b.base, self.st.b.name, row[2]["object"], str(row[2].get("generation")))

        def refs_of(row):
            ck = cache_key(row)
            with _CACHE_LOCK:
                got = _REFS.get(ck)
                if got is None:
                    if budget[0] <= 0 or time.monotonic() > deadline:
                        return None         # not read: the index is partial
                    budget[0] -= 1
            if got is None:
                a, f, h = row
                rec = self.st.record(a, f, h["version"])
                got = stages.refs(rec) if rec else []
                with _CACHE_LOCK:
                    if len(_REFS) > 4000:
                        _REFS.clear()
                    _REFS[ck] = got
            return got
        with ThreadPoolExecutor(max_workers=8) as ex:
            found = dict(zip(order, ex.map(lambda i: refs_of(rows[i]), order)))
        slots: dict = {}
        seen = set()
        missing = 0
        for i in order:
            if found[i] is None:
                missing += 1
                continue
            for r in found[i]:
                if r["key"] in seen:
                    continue
                seen.add(r["key"])
                slots.setdefault(r["slot"], []).append(r)
        index = {"slots": slots, "films": [{"area": a, "film": f, "versions": len(hs)}
                                           for (a, f), hs in sorted(family.items())],
                 "partial": bool(missing), "missing": missing}
        if not missing:
            with _CACHE_LOCK:
                _TAKES[key] = (sign, index)
        return index

    def pending(self, area: str, film: str) -> dict:
        """The film's asks and picks as a run would take them (its open draft's, else its latest version's): whether
        there is anything to run, the estimate (stages.estimate: from studio/models.toml, never from the page) and
        the command that runs them."""
        self.check(area, film)
        latest = self.st.latest_number(area, film)
        if not latest:
            raise BadSave(404, f"{area}/{film} has no versions")
        d, _ = self.draft_of(area, film)
        rec = self._record(area, film, (d.get("from") or d.get("base") or latest) if d else latest)
        edits = F.clean_edits(d.get("edits") if d else F.rj(rec, F.EDITS))
        est = stages.estimate(rec, edits)
        todo = bool(est["asks"] or est["picks"] or est["levels"] or est["tags"] or est["grades"])
        return {"draft": d is not None, "version": rec["version"], "todo": todo, "estimate": est,
                "command": stages.command(area, film, rec["version"], draft=d is not None)}

    def _record(self, area: str, film: str, version: int | None) -> dict:
        rec = self.st.record(area, film, version)
        if rec is None:
            raise BadSave(404, f"{S.ref_text(area, film, version)}: no such version")
        return rec

    def film(self, area: str, film: str, version: int | None = None) -> dict:
        """One version scene by scene (films.build). With no version: the film as it is being edited, its draft if it
        has one (the content it started from, with its notes), else its latest version."""
        self.check(area, film)
        latest = self.st.latest_number(area, film)
        if not latest:
            raise BadSave(404, f"{area}/{film} has no versions")
        d, gen = self.draft_of(area, film)
        locked = self.is_locked(area, film)
        if version is not None and not 1 <= version <= latest:
            raise BadSave(404, f"{area}/{film} has versions 1 to {latest}")
        if version is None or (version == latest and d is None):
            if d is not None:
                rec = self._record(area, film, d.get("from") or d.get("base") or latest)
                view = F.build(rec, latest, d.get("edits"))
                view["draft"] = {"base": d.get("base"), "from": d.get("from"), "saved": d.get("saved"),
                                 "what": d.get("what"), "stale": d.get("base") != latest}
            else:
                view = F.build(self._record(area, film, latest), latest)
                view["draft"] = None
            view.update({"editing": True, "draftGen": gen, "locked": locked})
            view["runs"] = {**view["runs"], "command": stages.command(area, film, latest, draft=d is not None)}
            return view
        view = F.build(self._record(area, film, version), latest)
        view.update({"editing": False, "draft": None, "draftGen": gen, "draftElsewhere": d is not None,
                     "locked": locked})
        return view

    def record_text(self, area: str, film: str, version: int | None, key: str) -> str:
        self.check(area, film)
        text = F.record_text(self._record(area, film, version), key)
        if text is None:
            raise BadSave(404, f"no record {key!r} in this version")
        return text

    def raw(self, area: str, film: str, version: int | None) -> dict:
        """The version record itself (the read token's view, for `python -m studio.webapp notes --studio`)."""
        self.check(area, film)
        return self._record(area, film, version)

    # ------------------------------------------------------------------ writes
    def _draft_now(self, area: str, film: str, gen) -> tuple[dict | None, str]:
        """The open draft and its generation, refusing a writer that read an older one (another window wrote since)."""
        d, cur = self.draft_of(area, film)
        if gen is not None and str(gen) != cur:
            raise BadSave(409, "This film's unsaved changes were changed in another window; reload to see them.",
                          conflict=True, draftGen=cur)
        return d, cur

    def _put_draft(self, area: str, film: str, draft: dict, gen: str) -> str:
        try:
            return self.put_working(draft_object(area, film), draft, gen)
        except PreconditionFailed:
            raise BadSave(409, "This film's unsaved changes were changed in another window; reload to see them.",
                          conflict=True)

    @staticmethod
    def _version_arg(v, latest: int, what: str = "version") -> int:
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= latest:
            raise BadSave(400, f"{what} must be one of the film's versions (1 to {latest})")
        return v

    def save(self, area: str, film: str, body: dict) -> dict:
        """Keep the page's notes in the film's draft (the page calls this a moment after every change). No version
        is made. body: edits, draftGen (the draft generation the page read), base (the version the page shows, when
        it has no draft yet), session."""
        self.check(area, film)
        latest = self.st.latest_number(area, film)
        if not latest:
            raise BadSave(404, f"{area}/{film} has no versions")
        d, gen = self._draft_now(area, film, body.get("draftGen"))
        if d is not None:
            base, frm = d.get("base") or latest, d.get("from")
            session = str(body.get("session") or d.get("session") or "")[:SESSION_MAX]
        else:
            base = body.get("base")
            if not isinstance(base, int) or isinstance(base, bool) or not 1 <= base <= latest:
                base = latest
            frm, session = None, str(body.get("session") or "")[:SESSION_MAX]
        # an ask that cannot be kept is left out and the page is told (warnings), and one that will not run as it
        # stands is kept and the page is told: one ask never stops the notes from being kept
        warnings = F.ask_warnings(body.get("edits"))
        edits = F.clean_edits(body.get("edits"))
        ref = F.clean_edits(F.rj(self._record(area, film, frm or base), F.EDITS))
        t = now()
        what = changes(ref, edits)
        if not what and not frm:  # back to what the version holds: nothing unsaved
            if d is not None:
                gen = self._put_draft(area, film, {**d, "state": "discarded", "saved": t,
                                                   "what": f"back to version {base}"}, gen)
            return {"area": area, "film": film, "base": base, "latest": latest, "draft": None, "draftGen": gen,
                    "changed": False, "warnings": warnings}
        if frm:
            what = f"from version {frm}" + (f"; {what}" if what else "")
        draft = {"format": 1, "kind": "draft", "state": "open", "area": area, "film": film, "base": base,
                 "from": frm, "saved": t, "by": "studio", "what": what[:S.META_TEXT], "session": session,
                 "edits": edits}
        gen = self._put_draft(area, film, draft, gen)
        return {"area": area, "film": film, "base": base, "latest": latest, "draftGen": gen, "changed": True,
                "draft": {"base": base, "from": frm, "saved": t, "what": draft["what"], "stale": base != latest},
                "warnings": warnings}

    def _write(self, area: str, film: str, content: dict, latest_rec: dict | None, edits: dict | None, *,
               base_version: int, what: str, label: str = "", session: str | None = None,
               parent: dict | None = None, extra: dict | None = None) -> int:
        """Save `content` (a version record) with these notes as the version after base_version (exactly that one)."""
        records = dict(content.get("records") or {})
        if edits is not None:
            if F.has_edits(edits) or F.EDITS in records:
                records[F.EDITS] = json.dumps(edits, ensure_ascii=False, indent=1)
        renders = dict(content.get("renders") or {})
        if latest_rec is not None:
            # a film's renders are replaced in place (renders/<area>/<film>/...): what is there now is the latest's
            for k, e in (latest_rec.get("renders") or {}).items():
                if k in renders and renders[k].get("object") == e.get("object"):
                    renders[k] = e
        rec = {"layout": content.get("layout"), "records": records, "files": dict(content.get("files") or {}),
               "renders": renders, **(extra or {})}
        if label:
            rec["label"] = label
        try:
            n = self.st.write_version(area, film, rec, base_version, by="studio", what=what, parent=parent,
                                      commit=self.code, session=session or None, exact=True)
        except S.Conflict as e:
            raise BadSave(409, e.message, latest=self.st.latest_number(area, film))
        try:
            self.st.readable(area, film, n)
        except StoreError as e:  # the version is saved; its plain copies can be written later (store readable)
            self.st.log(f"[site] {S.ref_text(area, film, n)}: plain copies not written ({e.message})")
        return n

    def commit(self, area: str, film: str, body: dict) -> dict:
        """Save Version: the draft becomes the film's next version, with an optional name (label). If a version was
        saved since the draft started: refused (stale) unless body says force (the content the draft started from,
        as it is) or rebase (its notes on the newest version's content)."""
        self.check(area, film)
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        d, gen = self._draft_now(area, film, body.get("draftGen"))
        latest = self.st.latest_number(area, film)
        if d is None:
            return {"area": area, "film": film, "version": latest, "latest": latest, "changed": False,
                    "draftGen": gen, "draft": None}
        self.refuse_if_locked(area, film)
        base, frm = d.get("base") or latest, d.get("from")
        force, rebase = bool(body.get("force")), bool(body.get("rebase"))
        if base != latest and not (force or rebase):
            raise BadSave(409, f"These notes started from version {base}, and version {latest} was saved since. "
                               f"Save them on version {base} as it was (it becomes the newest version), or move them "
                               f"onto version {latest}.", stale=True, base=base, latest=latest)
        latest_rec = self._record(area, film, latest)
        source = frm or (latest if rebase else base)
        content = latest_rec if source == latest else self._record(area, film, source)
        edits = F.clean_edits(d.get("edits"))
        if rebase and not frm and base != latest:  # the draft's changes on the newest notes, not over them
            edits = self._merged(area, film, base, latest, edits, latest_rec)
        what = changes(F.clean_edits(F.rj(content, F.EDITS)), edits) or "notes from the studio site"
        extra = {}
        if frm:
            extra["restoredFrom"] = frm
            what = f"from version {frm}" + (f"; {what}" if what != "notes from the studio site" else "")
        elif source != latest:
            extra["basedOn"] = source  # its content is that version's, not the one before it
            what = f"on version {source}: {what}"
        n = self._write(area, film, content, latest_rec, edits, base_version=latest, what=what, label=label,
                        session=d.get("session"), extra=extra)
        t = now()
        try:
            gen = self.put_working(draft_object(area, film), {
                "format": 1, "kind": "draft", "state": "saved", "area": area, "film": film, "base": base,
                "from": frm, "savedAs": n, "saved": t, "by": "studio", "what": what}, gen)
        except (PreconditionFailed, StoreError):  # the version is saved; a reload shows where the draft stands
            gen = None
        return {"area": area, "film": film, "version": n, "latest": n, "changed": True, "saved": t, "what": what,
                "label": label, "draftGen": gen, "draft": None}

    def discard(self, area: str, film: str, body: dict) -> dict:
        """Drop the draft: the film is its latest version again. The draft's object keeps the dropped notes until the
        next change replaces it (and the bucket's soft delete keeps that for 30 days)."""
        self.check(area, film)
        d, gen = self._draft_now(area, film, body.get("draftGen"))
        if d is not None:
            gen = self._put_draft(area, film, {**d, "state": "discarded", "saved": now()}, gen)
        return {"area": area, "film": film, "latest": self.st.latest_number(area, film), "draftGen": gen,
                "draft": None}

    def continue_from(self, area: str, film: str, body: dict) -> dict:
        """Continue from version N: a draft that holds version N (its content and its notes), on top of the latest.
        Save Version then makes it the newest; until then nothing changes. An open draft is replaced only when the
        body says replace."""
        self.check(area, film)
        latest = self.st.latest_number(area, film)
        v = self._version_arg(body.get("version"), latest)
        d, gen = self.draft_of(area, film)
        if d is not None and not body.get("replace"):
            raise BadSave(409, f"This film has unsaved changes ({d.get('what')}); continuing from version {v} "
                               "replaces them.", draftOpen=True, what=d.get("what"))
        if v == latest:  # the latest version is what the page edits anyway
            if d is not None:
                gen = self._put_draft(area, film, {**d, "state": "discarded", "saved": now()}, gen)
            return {"area": area, "film": film, "latest": latest, "draftGen": gen, "draft": None}
        old = self._record(area, film, v)
        t = now()
        draft = {"format": 1, "kind": "draft", "state": "open", "area": area, "film": film, "base": latest,
                 "from": v, "saved": t, "by": "studio", "what": f"from version {v}",
                 "session": str(body.get("session") or "")[:SESSION_MAX],
                 "edits": F.clean_edits(F.rj(old, F.EDITS))}
        gen = self._put_draft(area, film, draft, gen)
        return {"area": area, "film": film, "latest": latest, "draftGen": gen,
                "draft": {"base": latest, "from": v, "saved": t, "what": draft["what"], "stale": False}}

    def _merged(self, area: str, film: str, base: int, latest: int, edits: dict, latest_rec: dict | None = None) -> dict:
        """The draft's notes (begun on version `base`) merged onto version `latest`'s: refused (409) where a version
        saved since changed the same note, verdict, prompt or mark differently."""
        start = F.rj(self._record(area, film, base), F.EDITS)
        theirs = F.rj(latest_rec if latest_rec is not None else self._record(area, film, latest), F.EDITS)
        merged, conflicts = merge_edits(start, edits, theirs)
        if conflicts:
            shown = " · ".join(conflicts[:6]) + (f" and {len(conflicts) - 6} more" if len(conflicts) > 6 else "")
            raise BadSave(409, f"Version {latest} changed the same notes as this draft ({shown}). Change them here so "
                               f"they agree with version {latest}, or save on version {base} as it was.",
                          conflicts=conflicts, base=base, latest=latest)
        return merged

    def rebase(self, area: str, film: str, body: dict) -> dict:
        """Move the draft onto the newest version: its changes are merged onto that version's notes (merge_edits),
        and its base becomes the latest version. A draft continued from an older version keeps its notes whole."""
        self.check(area, film)
        d, gen = self._draft_now(area, film, body.get("draftGen"))
        latest = self.st.latest_number(area, film)
        if d is None:
            return {"area": area, "film": film, "latest": latest, "draftGen": gen, "draft": None}
        base = d.get("base") or latest
        if base != latest and not d.get("from"):
            d = {**d, "edits": self._merged(area, film, base, latest, F.clean_edits(d.get("edits")))}
        d = {**d, "base": latest, "saved": now()}
        gen = self._put_draft(area, film, d, gen)
        return {"area": area, "film": film, "latest": latest, "draftGen": gen,
                "draft": {"base": latest, "from": d.get("from"), "saved": d["saved"], "what": d.get("what"),
                          "stale": False}}

    def restore(self, area: str, film: str, body: dict) -> dict:
        """Version N, notes and all, saved as the next version at once. An open draft is left as it is (the page then
        says a version was saved since it started)."""
        self.check(area, film)
        latest = self.st.latest_number(area, film)
        v = self._version_arg(body.get("version"), latest)
        if v == latest:
            raise BadSave(400, f"version {v} is already the latest")
        self.refuse_if_locked(area, film)
        old, latest_rec = self._record(area, film, v), self._record(area, film, latest)
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        n = self._write(area, film, old, latest_rec, None, base_version=latest, what=f"restored version {v}",
                        label=label, session=str(body.get("session") or "")[:SESSION_MAX],
                        extra={"restoredFrom": v})
        return {"area": area, "film": film, "version": n, "latest": n, "changed": True}

    def promote(self, area: str, film: str, body: dict) -> dict:
        """An experiment's version (body version, default its latest) becomes the next version of the film it started
        from (or body target): the same objects, with the experiment's version as its parent."""
        self.check(area, film)
        if area != "experiments":
            raise BadSave(400, "only an experiment can be promoted")
        exp = self._record(area, film, body.get("version") if isinstance(body.get("version"), int) else None)
        v = exp["version"]
        target = body.get("target")
        if not target:
            first = self.st.history(area, film)
            p = _parent_ref(first[0].get("parent")) if first else None
            if p and p["area"] == "experiments":  # an experiment of an experiment: the film at the root
                seen = {film}
                while p and p["area"] == "experiments" and p["film"] not in seen:
                    seen.add(p["film"])
                    h = self.st.history("experiments", p["film"])
                    p = _parent_ref(h[0].get("parent")) if h else None
            target = p["film"] if p and p["area"] == "films" else None
        if not isinstance(target, str) or not target:
            raise BadSave(400, "This experiment did not start from a film: say which film it becomes the next "
                               "version of.", needTarget=True)
        self.check("films", target)
        self.refuse_if_locked("films", target)
        hist = self.st.history("films", target)
        for h in hist:
            p = _parent_ref(h.get("parent"))
            if p == {"area": area, "film": film, "version": v}:
                raise BadSave(409, f"films/{target} version {h['version']} already is {area}/{film} version {v}.",
                              promoted=h["version"])
        latest = hist[-1]["version"] if hist else 0
        what = f"promoted from {area}/{film} version {v}" + (f": {exp.get('what')}" if exp.get("what") else "")
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        n = self._write("films", target, exp, None, None, base_version=latest, what=what[:S.META_TEXT], label=label,
                        parent={"area": area, "film": film, "version": v})
        return {"area": "films", "film": target, "version": n, "latest": n, "promoted": f"{area}/{film}@{v}"}

    def lock(self, area: str, film: str, body: dict) -> dict:
        self.check(area, film)
        want = bool(body.get("locked"))
        latest = self.st.latest_number(area, film)
        self.put_working(lock_object(area, film), {
            "format": 1, "kind": "lock", "state": "locked" if want else "unlocked", "area": area, "film": film,
            "base": latest, "saved": now(), "by": "studio",
            "what": f"locked as Golden Master at version {latest}" if want else "unlocked"})
        return {"area": area, "film": film, "locked": want}


def listing(patterns: list[str]):
    """STUDIO_FOLDERS as a test: 'films/*,experiments/tianmu_*' (a bare pattern matches the film's id)."""
    if not patterns:
        return lambda area, film: True

    def listed(area, film):
        return any(fnmatch.fnmatchcase(f"{area}/{film}" if "/" in p else film, p) for p in patterns)
    return listed


def deploy_commit() -> str | None:
    return os.environ.get("VERCEL_GIT_COMMIT_SHA") or S.run_commit()


__all__ = ["BadSave", "Desk", "DRAFTS", "LOCKS", "changes", "deploy_commit", "draft_object", "listing",
           "lock_object"]
