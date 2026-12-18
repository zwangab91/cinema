"""Run what the studio site asked for: a version's asks (retakes) and picks, saved as the film's next version.

    python -m studio.webapp apply films/tianmu[@N] --work DIR                 a dry run: what would be made, by which
                                                                             route, and what it is expected to cost
    python -m studio.webapp apply films/tianmu --draft --work DIR --budget 5 --yes [--no-render] [--dependents]

The site keeps a person's asks and picks in the version's own record (site/edits.json, studio/webapp/films.py) or in
the film's open draft (--draft). This command, on a machine with the studio:

 1. pulls the version into a new folder under DIR (never into one that exists): DIR/<area>_<film>_v<N>_<time>/,
    with the film's script in film/ and its work folder in work/<slug>/
 2. turns the asks into the work folder's production.json (studio/plan.py), key by key:
        image/video   overrides["image:B11"] = route, takes["image:B11"] = the next take, prompts["image:B11"] = prompt
                      (the written text: the plan keeps what it puts around it). A key frame, clip or sheet is one
                      request made again, so its takes are made one round after another, counted up across every ask
                      for it (two asks on B11: takes 2 and 3, each with its own route and prompt); the earlier take is
                      kept in stills/old/
        speech        new takes of the line (u05_t2, u05_t3 ...: speech_takes for that line, counted up across asks),
                      each routed, with its delivery (deliveries["u05_t2"]) and, for a provider's voice, voices[speaker]:
                      the ask's, the version's, one its family used on that route, or the route's default_voice
        music         new takes of the cue (M3_s3 ...: music_takes), routed, with the prompt (prompts["music:M3_s3"])
        sheet         cast[<id>]["prompt"]: a reference sheet image:REF_<id> (1:1)
    and the picks and levels:
        a line's take   copied into voice/raw/ (a take from elsewhere gets a new name, u05_tp1.wav) and named in
                        voice/choices.json, which studio.voicecheck follows whatever the transcription says
        a cue's take    the same in score/takes/ and score/choices.json (studio.score choose / pick)
        a cue's level   production.json cue_gain, which studio.timeline gives the cue (and so the mix)
        a shot's grade  production.json grade (an ASC CDL), which studio.timeline gives the shot and studio.edit
                        applies to its clip (no grade: the identity, kept so it replaces one set before)
        a key frame, a clip or a sheet   put in its place the way the journal adopts a file: the one there is moved to
                        old/, and journal/accepted.json takes the picked file as the request's answer, so that what is
                        made from it later follows it
        tagged shots    cast[<id>]["shots"] = the whole list the site sent (an empty one untags them all): their key
                        frames take the sheet as a reference when they are next made (with --dependents: now). Li Bai
                        keeps the shots film.py draws from his sheet whatever the list says
    An ask that cannot run as it stands (a route studio/models.toml no longer has, a provider voice no one named, a
    route too short for the cue, a key frame the film does not make ...) is skipped with a word on why; the rest run.
 3. without --yes: prints the requests, their routes and estimates (studio/models.toml, the plan's own prices), the
    picks, and the total; spends nothing, keeps nothing (the pulled records are removed again)
 4. with --yes: says yes in production.json (production_approved, and budgets: what was spent so far plus --budget
    dollars, default 5), runs `python -m studio.produce run` for exactly the asked requests (and what they invalidate
    only with --dependents), then studio.voicecheck, studio.score, studio.timeline, studio.mix and studio.edit as the
    changes need (--no-render: not studio.edit), and saves the folder as the film's next version: label "Applied: ...",
    a note in notes/CHANGES.md, the asks whose takes were all made marked done (done: the version that ran them), the
    applied picks, levels and tags cleared in its site/edits.json. The go-ahead and budgets are put back as the
    version had them (always, whatever happens) before anything is saved.
      - once studio.produce has sent anything, a later step that fails (studio.voicecheck, studio.score, studio.edit
        ...) does not lose it: the version is saved all the same, with the journal and the new takes, labelled
        "Applied: ...; render failed at <step>: <why>" (exit code 1)
      - nothing sent, picked, levelled or tagged (every ask on a route this runner does not send, or skipped): no
        version is saved ("nothing to save", exit code 0)
      - a version saved on the site while this ran: its notes are merged with this run's (desk.merge_edits), so
        nothing saved meanwhile is lost; if it changed the film's files or other records, this run is not saved and
        its folder is kept (exit code 1)
    --report FILE writes what happened as JSON (the local server's run state: studio/webapp/hosted.py).

An ask for one of the studio's own (local) routes is listed, not run: those steps need the machine's models
(studio.stills, studio.voice, studio.score gen, studio.motion), then `python -m studio.produce adopt`. So is one for a
route a connected tool or a person makes (execution "agent": studio.produce --handoff, then import). Only routes with
execution "api" are sent here (stages.routes: runnable).
Nothing here talks to a provider itself: studio.produce does, under its own gates (docs/MODELS.md).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .. import ROOT
from .. import store as S
from ..routes import USD_UNITS, FilmError
from . import films as F
from . import stages
from .desk import Desk, changes, draft_object, merge_edits

MAX_TAKE = 9    # studio/plan.py MAX_TAKE: a request's take, a line's or cue's takes
PICTURES = ("image", "video", "sheet")   # asks for a request that is made again (a take after another)
SETTINGS = ("overrides", "takes", "prompts", "deliveries", "cast", "cue_gain", "voices", "grade")


class ApplyError(Exception):
    """Something apply refuses to do, said so that the person can put it right (exit code 2)."""


# ------------------------------------------------------------------------------------------------ steps
def run_step(argv: list[str], *, env: dict, log) -> int:
    """Run one of the studio's commands (python -m studio.<step> ...) from the repository, its output into the log."""
    log("$ python " + " ".join(argv))
    p = subprocess.Popen([sys.executable, *argv], cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    for line in p.stdout:
        log("  " + line.rstrip("\n"))
    return p.wait()


@contextlib.contextmanager
def work_env(base: Path):
    """CINEMA_WORK pointed at the run's own work folder while the plan and journal are read here."""
    old = os.environ.get("CINEMA_WORK")
    os.environ["CINEMA_WORK"] = str(base)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("CINEMA_WORK", None)
        else:
            os.environ["CINEMA_WORK"] = old


# ------------------------------------------------------------------------------------------------ what was asked
def order_of(edits: dict) -> dict:
    """The asks not yet run, and the picks, levels and tags of a record (format 2). tags: {character: the whole list
    of shots the site tags with its sheet} (an empty list untags them all)."""
    e = F.clean_edits(edits)
    picks = []
    for lid, x in e["voice"].items():
        if x.get("pick"):
            picks.append(("voice", lid, x["pick"]))
    for cid, x in e["cues"].items():
        if x.get("pick"):
            picks.append(("cue", cid, x["pick"]))
    for xid, x in e["cast"].items():
        if x.get("pick"):
            picks.append(("sheet", xid, x["pick"]))
    for sid, x in e["shots"].items():
        if x.get("still_pick"):
            picks.append(("still", sid, x["still_pick"]))
        if x.get("clip_pick"):
            picks.append(("clip", sid, x["clip_pick"]))
    return {"asks": [a for a in e["asks"] if not a.get("done")], "picks": picks,
            "gains": {cid: x["gain"] for cid, x in e["cues"].items() if "gain" in x},
            "tags": {xid: x["shots"] for xid, x in e["cast"].items() if "shots" in x},
            "grades": {sid: x["grade"] for sid, x in e["shots"].items() if "grade" in x}}


def _counts(value) -> dict:
    return dict(value) if isinstance(value, dict) else {"default": value}


def _existing(files: set, folder: str, prefix: str, marker: str) -> int:
    """The highest take number of <prefix>_<marker><k> the version holds in a folder (or its old/), or -1. Read off
    the version's record, so that a dry run (which fetches no media) asks for the same takes as the run itself."""
    best = -1
    for rel in files:
        d, _, name = rel.rpartition("/")
        if d in (folder, folder + "/old"):
            m = re.match(rf"{re.escape(prefix)}_{marker}(\d+)[._]", name)
            if m:
                best = max(best, int(m.group(1)))
    return best


def production_for(film, data: dict, private: dict, order: dict, files: set, *, skip: dict | None = None,
                   voice_for=None) -> dict:
    """What a run makes of a record's asks, levels and tags. data: the plan's settings now (film.PRODUCTION with
    production.json over it); private: production.json; files: the version's files by their work-folder path.

        base      production.json with all but what is made one take after another: the lines' and cues' new takes
                  (their routes, deliveries and prompts), voices, levels, tags, the characters whose sheets are asked
        jobs      one per new take: {ask, round, rid, take, route, prompt, sheet}. A line's or cue's takes are each a
                  request of their own (u05_t2, u05_t3 ...), all in round 1. A key frame, clip or sheet is one request
                  made again: its takes come in rounds 1, 2 ..., the take counted up across every ask for it
        skipped   [{ask, why}] asks (and levels or tags: ask None) that cannot run as they stand; the rest run
        local     asks listed, not run: routes the studio's own steps, a connected tool or a person make
        notes     what was taken from elsewhere (a voice) or left as it is (a shot film.py tags)
        gains, tags   the levels and tags applied ({cue: dB}, {character: the list as the site sent it})
        redo      the shots whose key frames a --dependents run makes again: their sheet references changed, or
                  their sheet is made again now
    skip: {ask id: why} found by building the plan; voice_for(route name, speaker) -> (voice, where it is from)."""
    from .. import plan as P
    from .. import voice as V
    from ..routes import catalog
    cat = catalog()
    skip = skip or {}
    base = json.loads(json.dumps(private))
    for key in SETTINGS:
        if not isinstance(base.get(key), dict):
            base[key] = {}
    jobs: list = []
    skipped: list = []
    local: list = []
    notes: list = []
    lines = {j["name"]: j for j in V.jobs(film)}
    cues = {c["id"] for c in film.CUES}
    shot_ids = [s["id"] for s in film.all_shots()]
    known = set(P.request_ids(film, data))
    counter: dict = {}      # a request's (or a line's, a cue's) take so far, counted up across the asks
    rounds: dict = {}       # how many rounds a request is made in

    def cast_of(cid) -> dict:
        """A character's entry in effect (PRODUCTION's with production.json's over it, as plan.production lays it)."""
        return {**(data["cast"].get(cid) or {}), **(base["cast"].get(cid) or {})}

    drawn = {cid for cid in set(data["cast"]) | set(base["cast"]) if cast_of(cid).get("prompt")} | {"libai"}
    sheets_asked = set()

    def refuse(a, why):
        skipped.append({"ask": a["id"], "why": f"ask {a['id']} ({a['kind']} {a['target']}): {why}"})

    for a in order["asks"]:
        kind, target, n = a["kind"], a["target"], a.get("takes", 1)
        if a["id"] in skip:
            refuse(a, skip[a["id"]])
            continue
        route = cat.get(a["route"])
        if route is None:
            refuse(a, f"the route {a['route']!r} is not in studio/models.toml (renamed or removed): ask again with "
                      "another route")
            continue
        if route.capability != ("image" if kind == "sheet" else kind):
            refuse(a, f"{route.name} makes {route.capability}, not {kind}")
            continue
        if not stages.runnable(route):
            how = ("one of the studio's own steps: make it on a machine with the models (studio.stills, studio.voice, "
                   "studio.score gen, studio.motion), then python -m studio.produce adopt") if route.local else \
                  ("made by a connected tool or a person from an exported request (python -m studio.produce run "
                   "--handoff, then import), not sent by this runner")
            local.append(f"ask {a['id']} ({kind} {target}) is for {route.name}, {how}")
            continue
        if kind in PICTURES:
            rid = f"image:REF_{target}" if kind == "sheet" else f"{kind}:{target}"
            prompt = a.get("prompt")
            if kind == "sheet":
                if not prompt and target not in drawn:
                    refuse(a, f"{target} has no sheet yet, and a sheet is drawn from a prompt: give the ask one")
                    continue
            elif rid not in known:
                refuse(a, f"the film makes no {'key frame' if kind == 'image' else 'clip'} {target}" +
                       (" (its shot reuses another's pictures)" if kind == "image" and
                        any(s["id"] == target for s in film.all_shots()) else ""))
                continue
            if rid not in counter:
                take = data["takes"].get(rid) or data["takes"].get(P._group(rid)) or 1
                if kind == "sheet" and f"stills/REF_{target}.png" not in files and target not in drawn:
                    take = 0    # a new character: its sheet's first take
                counter[rid] = take
            if counter[rid] + n > MAX_TAKE:
                refuse(a, f"{rid} is at take {counter[rid]}; {n} more would pass take {MAX_TAKE}")
                continue
            if kind == "sheet":
                sheets_asked.add(target)
                base["cast"][target] = cast_of(target)
            for _ in range(n):
                counter[rid] += 1
                rounds[rid] = rounds.get(rid, 0) + 1
                jobs.append({"ask": a["id"], "round": rounds[rid], "rid": rid, "take": counter[rid],
                             "route": route.name, "prompt": prompt, "sheet": target if kind == "sheet" else None})
        elif kind == "speech":
            job = lines.get(target)
            if job is None:
                refuse(a, f"the film has no line {target!r}")
                continue
            speaker = job["speaker"]
            now = base["voices"].get(speaker) or data["voices"].get(speaker)
            voice = a.get("voice")
            if voice and now and voice != now:
                refuse(a, f"{speaker} already speaks in {now!r}; the film keeps one provider voice for each speaker")
                continue
            if not voice and not now:
                got = voice_for(route.name, speaker) if voice_for else None
                if not got:
                    refuse(a, f"{route.credit or route.name} needs a voice for {speaker}; none is set in this "
                              "version, in the films it is related to or in studio/models.toml: ask again with a voice")
                    continue
                voice = got[0]
                notes.append(f"ask {a['id']}: {speaker} speaks in {voice} on {route.name}, as in {got[1]}")
            key = ("speech", target)
            if key not in counter:
                counter[key] = max(P._takes(data, "speech_takes", target),
                                   _existing(files, "voice/raw", target, "t") + 1)
            have = counter[key]
            if have + n > MAX_TAKE:
                refuse(a, f"{target} has {have} takes; {n} more would pass {MAX_TAKE}")
                continue
            counter[key] = have + n
            counts = _counts(base.get("speech_takes", data["speech_takes"]))
            counts[target] = have + n
            base["speech_takes"] = counts
            if voice:
                base["voices"][speaker] = voice
            for k in range(have, have + n):
                rid = f"speech:{target}_t{k}"
                base["overrides"][rid] = route.name
                if a.get("delivery"):
                    base["deliveries"][rid.split(":", 1)[1]] = a["delivery"]
                jobs.append({"ask": a["id"], "round": 1, "rid": rid, "take": None, "route": route.name,
                             "prompt": None, "sheet": None})
        elif kind == "music":
            if target not in cues:
                refuse(a, f"the film has no cue {target!r}")
                continue
            key = ("music", target)
            if key not in counter:
                counter[key] = max(P._takes(data, "music_takes", target), _existing(files, "score/takes", target, "s"))
            have = counter[key]
            if have + n > MAX_TAKE:
                refuse(a, f"{target} has {have} takes; {n} more would pass {MAX_TAKE}")
                continue
            counter[key] = have + n
            counts = _counts(base.get("music_takes", data["music_takes"]))
            counts[target] = have + n
            base["music_takes"] = counts
            for k in range(have + 1, have + n + 1):
                rid = f"music:{target}_s{k}"
                base["overrides"][rid] = route.name
                if a.get("prompt"):
                    base["prompts"][rid] = a["prompt"]
                jobs.append({"ask": a["id"], "round": 1, "rid": rid, "take": None, "route": route.name,
                             "prompt": None, "sheet": None})
    gains = {}
    for cid, gain in order["gains"].items():
        if cid not in cues:
            skipped.append({"ask": None, "why": f"the level of {cid}: the film has no such cue"})
            continue
        base["cue_gain"][cid] = gain
        gains[cid] = gain
    grades = {}
    for sid, g in order.get("grades", {}).items():
        if sid not in shot_ids:
            skipped.append({"ask": None, "why": f"the grade of {sid}: the film has no such shot"})
            continue
        base["grade"][sid] = g
        grades[sid] = g
    # tags: the whole list in effect from now on (Li Bai keeps the shots film.py draws from his sheet)
    tags, redo = {}, set()
    own = {s["id"] for s in film.all_shots() if s.get("libai")}

    def in_effect(cid, c) -> set:
        return set(c.get("shots") or []) | (own if cid == "libai" else set())
    for xid, shots in order["tags"].items():
        c = cast_of(xid)
        if xid not in drawn and xid not in sheets_asked:
            skipped.append({"ask": None, "why": f"shots tagged for {xid}: {xid} has no reference sheet to give them; "
                                                "ask for one (a sheet ask) first. The tags stay in the notes until then"})
            continue
        unknown = sorted(set(shots) - set(shot_ids))
        if unknown:
            notes.append(f"shots tagged for {xid}: the film has no shot {', '.join(unknown)}; left out")
        before = in_effect(xid, c)
        new = set(shots) & set(shot_ids)
        if xid == "libai" and own - new:
            notes.append(f"shots tagged for libai: {', '.join(sorted(own - new))} stay drawn from Li Bai's sheet "
                         "(film.py says so); the site cannot untag them")
        new -= own if xid == "libai" else set()
        if new:
            c["shots"] = [s for s in shot_ids if s in new]
        else:
            c.pop("shots", None)
        if c or xid in ((getattr(film, "PRODUCTION", None) or {}).get("cast") or {}):
            base["cast"][xid] = c       # (an empty entry is kept only to stand over film.py's own)
        else:
            base["cast"].pop(xid, None)
        redo |= before ^ in_effect(xid, c)
        tags[xid] = shots
    for xid in sheets_asked:
        redo |= in_effect(xid, cast_of(xid))
    return {"base": base, "jobs": jobs, "skipped": skipped, "local": local, "notes": notes, "gains": gains,
            "tags": tags, "grades": grades, "redo": [s for s in shot_ids if s in redo]}


def settings_at(prep: dict, rnd: int | None = None) -> dict:
    """production.json for a round of the run (None: after the last): the base, and each key frame's, clip's or
    sheet's take, route and prompt as its latest round up to then asks."""
    out = json.loads(json.dumps(prep["base"]))
    for j in sorted(prep["jobs"], key=lambda j: j["round"]):
        if j["take"] is None or (rnd is not None and j["round"] > rnd):
            continue
        out["overrides"][j["rid"]] = j["route"]
        out["takes"][j["rid"]] = j["take"]
        if j["prompt"] and j["sheet"]:
            out["cast"][j["sheet"]] = {**(out["cast"].get(j["sheet"]) or {}), "prompt": j["prompt"]}
        elif j["prompt"]:
            out["prompts"][j["rid"]] = j["prompt"]
    for key in SETTINGS:
        if not out.get(key):
            out.pop(key, None)
    return out


def rounds_of(prep: dict) -> list[int]:
    return sorted({j["round"] for j in prep["jobs"]})


PLAN_ERROR = re.compile(r"\s*((?:image|video|speech|music):[A-Za-z0-9_]+): (.+)")


def family_voice(st: S.Store, area: str, film: str, route: str, speaker: str) -> tuple[str, str] | None:
    """A provider voice for a speaker on a route that the film's family (studio/webapp/desk.py related: the film and
    its experiments, newest first) used: its production.json (or film.py) voices where that route speaks, or a take
    made on it (journal, notes/speech_prompts.json); else the route's default_voice in studio/models.toml.
    -> (voice, where), or None."""
    from ..routes import catalog
    try:
        family = Desk(st).related(area, film)
    except Exception:   # noqa: BLE001 - no family to ask is no voice found
        family = {}
    latest = sorted(((h[-1].get("saved") or "", a, f, h[-1]["version"]) for (a, f), h in family.items() if h),
                    reverse=True)
    for _, a, f, v in latest:
        rec = st.record(a, f, v) or {}
        layer = {}
        for got in (F.literal(F.film_source(rec, None), "PRODUCTION", F.film_fixes(rec, None)),
                    F.rj(rec, "production.json")):
            for k, x in (got or {}).items() if isinstance(got, dict) else []:
                layer[k] = {**layer[k], **x} if isinstance(x, dict) and isinstance(layer.get(k), dict) else x
        voices = layer.get("voices") if isinstance(layer.get("voices"), dict) else {}
        over = layer.get("overrides") if isinstance(layer.get("overrides"), dict) else {}
        speaks = {layer.get("speech_model")} | {r for k, r in over.items() if str(k).startswith("speech:")}
        if route in speaks and isinstance(voices.get(speaker), str) and voices[speaker].strip():
            return voices[speaker], f"{a}/{f}@{v}"
        for info in stages.journal_index(rec).values():
            s = info.get("settings") or {}
            if info.get("route") == route and s.get("speaker") == speaker and isinstance(s.get("voice"), str) \
                    and s["voice"].strip():
                return s["voice"], f"{a}/{f}@{v}"
    r = catalog().get(route)
    default = r.transport.get("default_voice") if r else None
    if isinstance(default, str) and default.strip():
        return default, "studio/models.toml"
    return None


# ------------------------------------------------------------------------------------------------ picks
SLOT_OF = {"voice": "speech:{}", "cue": "music:{}", "sheet": "image:REF_{}", "clip": "video:{}"}


def _hash(path: Path) -> str:
    return S.hash_file(str(path))[0]


class Picks:
    """The takes a record picked, found: in the version itself (media/...) or anywhere in the film's family (the takes
    index, by object)."""

    def __init__(self, st: S.Store, area: str, film: str, rec: dict, log):
        self.st, self.area, self.film, self.rec, self.log = st, area, film, rec, log
        self._index = None

    def index(self) -> dict:
        if self._index is None:
            self._index = Desk(self.st).takes(self.area, self.film, seconds=float("inf"), records=10 ** 9)
        return self._index

    def find(self, kind: str, target: str, pick: str) -> dict:
        """{rel, slot, take, route, object?, sha256, area, film, version} of a pick, or ApplyError."""
        if pick.startswith("media/"):
            e = (self.rec.get("files") or {}).get(pick)
            if not e:
                raise ApplyError(f"{kind} {target}: {pick} is not a file of this version")
            rel = pick[6:]
            got = stages.classify(rel)
            ref = {"rel": rel, "slot": got[0] if got else None, "take": got[1] if got else None,
                   "sha256": e.get("sha256"), "area": self.area, "film": self.film, "version": self.rec["version"],
                   "here": True}
            ref["route"] = (stages.journal_index(self.rec).get(rel) or {}).get("route")
        else:
            hit = None
            for refs in self.index()["slots"].values():
                hit = next((r for r in refs if r["key"] == pick), None)
                if hit:
                    break
            if hit is None:
                raise ApplyError(f"{kind} {target}: {pick} is no take of {self.area}/{self.film} or its experiments")
            src = self.st.record(hit["area"], hit["film"], hit["version"]) or {}
            e = (src.get("files") or {}).get(hit["record"]) or {}
            ref = {"rel": hit["file"], "slot": hit["slot"], "take": hit.get("take"), "route": hit.get("route"),
                   "object": hit["key"], "sha256": e.get("sha256"), "bytes": e.get("bytes"), "area": hit["area"],
                   "film": hit["film"], "version": hit["version"], "here": False}
        want = SLOT_OF.get(kind, "").format(target)
        ok = ref["slot"] == want if kind != "still" else bool(ref["slot"]) and ref["slot"].startswith("image:") and \
            re.fullmatch(rf"{re.escape(target)}[a-z]?", ref["slot"][6:]) is not None
        if not ok:
            raise ApplyError(f"{kind} {target}: {pick} is a take of {ref['slot']}, not of {want or 'image:' + target}")
        if ref["rel"].startswith("journal/media/"):
            raise ApplyError(f"{kind} {target}: {pick} is a file as the provider returned it; pick the take that was put "
                             "in its place (voice/raw, score/takes, stills or clips)")
        return ref

    def fetch(self, ref: dict, work: Path, tmp: Path) -> Path:
        """The picked file on this machine: in the pulled work folder, or fetched from the bucket and checked."""
        if ref["here"]:
            path = work / ref["rel"]
            if not path.is_file():
                raise ApplyError(f"{ref['rel']} was not pulled")
            return path
        tmp.mkdir(parents=True, exist_ok=True)
        path = tmp / f"{len(list(tmp.iterdir()))}_{ref['rel'].rsplit('/', 1)[1]}"
        self.st.b.download(ref["object"], str(path), size=ref.get("bytes"))
        if ref.get("sha256") and _hash(path) != ref["sha256"]:
            path.unlink()
            raise ApplyError(f"{ref['object']} does not match its version record")
        return path


def _free(folder: Path, stem: str, marker: str, ext: str) -> str:
    k = 1
    while (folder / f"{stem}_{marker}{k}{ext}").exists() or (folder / "old" / f"{stem}_{marker}{k}{ext}").exists():
        k += 1
    return f"{stem}_{marker}{k}{ext}"


def place_take(src: Path, folder: Path, stem: str, marker: str) -> str:
    """A line's or cue's picked take in voice/raw/ or score/takes/: the take that is there with the same content, or a
    copy under a new name (u05_tp1.wav). -> its file name."""
    if src.suffix.lower() != ".wav":
        raise ApplyError(f"{src.name}: a picked take is a .wav file")
    sha = _hash(src)
    for p in sorted(folder.glob(f"{stem}_*.wav")) if folder.is_dir() else []:
        if p.resolve() == src.resolve() or _hash(p) == sha:
            return p.name
    folder.mkdir(parents=True, exist_ok=True)
    name = _free(folder, stem, marker, ".wav")
    shutil.copyfile(src, folder / name)
    return name


def place_answer(plan, rid: str, src: Path, route: str | None, picked: str, log) -> str:
    """A picked key frame, clip or sheet put in its request's place the way the journal adopts a file: the file there
    is moved to old/, and journal/accepted.json takes this one as the request's answer, with the request's
    fingerprint as it is now (what is made from it later follows it)."""
    from .. import journal as J
    slot = plan.slots.get(rid)
    if slot is None:
        raise ApplyError(f"{rid}: the film makes no such request")
    work = J.work_dir(plan.slug)
    target = work / slot
    if src.suffix.lower() != target.suffix.lower():
        raise ApplyError(f"{rid}: the picked file is a {src.suffix} file; its place takes {target.suffix}")
    with J.lock(plan.slug):
        journal = J.Journal(plan)
        assets, _ = journal.survey()
        request = plan.request(rid)
        if target.is_file() and _hash(target) == _hash(src):
            pass
        else:
            J.set_aside(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        missing = [r for r in request.references if r not in assets]
        if missing:
            log(f"  {rid}: in place; not on record as its answer while {', '.join(missing)} is not there")
            return slot
        try:
            media = J.probe(target, request.capability)
        except FilmError as e:
            raise ApplyError(f"{rid}: the picked file is not usable: {e}") from None
        journal.slots[rid] = {"id": rid, "path": slot, "sha256": journal.hashes.of(slot),
                              "fingerprint": request.fingerprint(assets), "requested_route": route or request.route,
                              "source": "pick", "reported_model": None, "reported_revision": None, "media": media,
                              "accepted_at": time.time(), "attempt_id": None, "picked": picked}
        journal.save_slots()
    return slot



# ------------------------------------------------------------------------------------------------ the run
def _spent(work: Path) -> dict:
    p = work / "journal" / "spend.json"
    try:
        records = json.loads(p.read_text()) if p.exists() else []
    except ValueError:
        raise ApplyError(f"{p}: unreadable; not assuming nothing was spent") from None
    out: dict = {}
    for r in records if isinstance(records, list) else []:
        if isinstance(r, dict) and isinstance(r.get("amount"), (int, float)):
            out[r.get("unit")] = round(out.get(r.get("unit"), 0) + r["amount"], 6)
    return out


def _journal_sign(work: Path) -> dict:
    """What the journal holds of what was sent ({file: its bytes' hash}): its attempts, spending and answers. A run
    that changed them sent something, or began to (an attempt is on record before it leaves this machine)."""
    folder = work / "journal"
    paths = [folder / n for n in ("attempts.json", "spend.json", "accepted.json")]
    paths += sorted((folder / "media").glob("*")) if (folder / "media").is_dir() else []
    return {str(p.relative_to(folder)): S.hash_file(str(p))[0] for p in paths if p.is_file()}


def _label(made_jobs: list, picks_done: list, gains: dict, tags: dict, failure: str | None = None,
           grades: dict | None = None) -> str:
    bits = []
    n = len(made_jobs)
    if n:
        bits.append(f"{n} new take{'s' * (n != 1)}")
    if picks_done:
        bits.append(f"{len(picks_done)} pick{'s' * (len(picks_done) != 1)}")
    if gains:
        bits.append(f"{len(gains)} cue level{'s' * (len(gains) != 1)}")
    if tags:
        bits.append("shots tagged for " + ", ".join(sorted(tags)))
    if grades:
        bits.append(f"{len(grades)} shot grade{'s' * (len(grades) != 1)}")
    text = "Applied: " + (", ".join(bits) or "nothing new")
    return text + (f"; {failure}" if failure else "")


def _short(e) -> str:
    text = str(getattr(e, "message", None) or e).strip().splitlines()
    return (text[-1] if text else type(e).__name__)[:200]


def _same_but_notes(a: dict, b: dict) -> bool:
    """Two version records hold the same film apart from the site's notes (site/edits.json)."""
    def records(r):
        return {k: v for k, v in (r.get("records") or {}).items() if k != F.EDITS}

    def files(r):
        return {k: e.get("sha256") or e.get("object") for k, e in (r.get("files") or {}).items()}
    return records(a) == records(b) and files(a) == files(b)


def apply(st: S.Store, ref: str, *, work: str | Path, draft: bool = False, budget: float | None = None,
          yes: bool = False, render: bool = True, dependents: bool = False, runner=None, made=None,
          log=print) -> dict:
    """Run a version's (or the open draft's) asks and picks; see the module notes. runner(argv, env=, log=) -> exit
    code runs a studio command (tests stand in for it); made(plan, ids) -> the ids that are now accepted.
    -> {"dryRun", "folder", "from" (the version run), "requests", "estimate", "picks", "local", "skipped",
        "saved" (the new version, or None), "nothing", "failedAt", "notSaved", ...}"""
    from .. import load_film
    from .. import plan as P
    runner = runner or run_step
    area, film, version = S.parse_ref(ref)
    desk = Desk(st)
    latest = st.latest_number(area, film)
    if not latest:
        raise ApplyError(f"{area}/{film} has no versions")
    d = gen = None
    if draft:
        if version:
            raise ApplyError("--draft runs the open draft; leave the version out")
        d, gen = desk.draft_of(area, film)
        if d is None:
            raise ApplyError(f"{area}/{film} has no open draft")
        if (d.get("base") or latest) != latest and not d.get("from"):
            raise ApplyError(f"the draft started from version {d.get('base')} and version {latest} was saved since: "
                             "move it onto the newest version on the site first")
        version = d.get("from") or d.get("base") or latest
        edits = F.clean_edits(d.get("edits"))
    rec = st.record(area, film, version)
    if rec is None:
        raise ApplyError(f"{S.ref_text(area, film, version)}: no such version")
    version = rec["version"]
    if not draft:
        edits = F.clean_edits(F.rj(rec, F.EDITS))
    if (rec.get("layout") or "folder") != "work":
        raise ApplyError(f"{area}/{film} version {version} is a plain folder, not a film's work folder: nothing to run")
    order = order_of(edits)
    if not (order["asks"] or order["picks"] or order["gains"] or order["tags"] or order["grades"]):
        log(f"{S.ref_text(area, film, version)}{' (draft)' if draft else ''}: no asks, picks, levels, tags or grades to run")
        return {"dryRun": not yes, "nothing": True, "from": version, "saved": None}
    locked = desk.is_locked(area, film)
    if yes and locked:
        raise ApplyError(f"{area}/{film} is locked as Golden Master: unlock it on its Versions page first")
    source = (rec.get("records") or {}).get("film/film.py")
    slug = F.literal(source, "SLUG")
    if not source or not isinstance(slug, str) or not S.ID.match(slug):
        raise ApplyError("the version has no film script (film/film.py) with a SLUG")
    root = Path(work).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    folder = root / (f"{area}_{film}_v{version}_{stamp}" if yes else f".dry_{area}_{film}_v{version}_{stamp}")
    k = 1
    while folder.exists():
        folder = folder.with_name(folder.name.split("~")[0] + f"~{k}")
        k += 1
    folder.mkdir()
    film_dir, base = folder / "film", folder / "work"
    wd = base / slug
    result: dict = {"dryRun": not yes, "folder": str(folder), "area": area, "film": film, "version": version,
                    "from": version, "draft": draft, "locked": locked, "saved": None}
    voices: dict = {}

    def voice_for(route, speaker):
        if (route, speaker) not in voices:
            voices[(route, speaker)] = family_voice(st, area, film, route, speaker)
        return voices[(route, speaker)]
    try:
        with work_env(base):
            log(f"pulling {S.ref_text(area, film, version)} into {folder}" + ("" if yes else " (records only)"))
            st.pull(area, film, str(wd), version, renders=False, media=yes, film_dir=str(film_dir))
            fm = load_film(film_dir)
            try:
                data = P.production(fm)
            except FilmError as e:
                raise ApplyError(f"the version's production settings: {e}") from None
            approval = wd / "production.json"
            private = json.loads(approval.read_text(encoding="utf-8")) if approval.exists() else {}
            before = {k2: private.get(k2) for k2 in ("production_approved", "budgets", "budget_usd")}
            files = {k[6:] if k.startswith("media/") else k for k in rec.get("files") or {}}
            # the asks one by one: one that the plan refuses (a route that cannot make it) is skipped, not the run
            skip: dict = {}
            for _ in range(len(order["asks"]) + 2):
                prep = production_for(fm, data, private, order, files, skip=skip, voice_for=voice_for)
                plans, bad, stray = {}, {}, []
                for rnd in rounds_of(prep) or [1]:
                    approval.write_text(json.dumps(settings_at(prep, rnd), ensure_ascii=False, indent=1),
                                        encoding="utf-8")
                    try:
                        plans[rnd] = P.build(fm)
                    except FilmError as e:
                        for line in str(e).splitlines()[1:] or [str(e)]:
                            m = PLAN_ERROR.fullmatch(line)
                            owners = {j["ask"] for j in prep["jobs"] if m and j["rid"] == m[1] and j["round"] == rnd}
                            for o in owners:
                                bad.setdefault(o, m[2] if m[1].split(":", 1)[0] == "music" else f"{m[1]}: {m[2]}")
                            if not owners:
                                stray.append(line.strip())
                if not bad:
                    if stray:
                        raise ApplyError("the plan with these asks: " + "; ".join(stray))
                    break
                skip.update(bad)
            settings = settings_at(prep)
            approval.write_text(json.dumps(settings, ensure_ascii=False, indent=1), encoding="utf-8")
            rows, totals, unpriced = [], {}, []
            for j in prep["jobs"]:
                plan = plans[j["round"]]
                request = plan.request(j["rid"])
                price = plan.price(request)
                route = plan.routes[request.route]
                rows.append({"ask": j["ask"], "request": j["rid"], "take": j["take"] or request.take,
                             "route": route.name, "unit": route.unit, "estimate": price, "round": j["round"]})
                if price is None:
                    unpriced.append(j["rid"])
                else:
                    totals[route.unit] = round(totals.get(route.unit, 0) + price, 6)
            result.update(requests=rows, totals=totals, unpriced=unpriced, local=prep["local"],
                          skipped=prep["skipped"], notes=prep["notes"],
                          total=round(sum(v for u, v in totals.items() if u in USD_UNITS), 6))
            picks = Picks(st, area, film, rec, log)
            found = []
            for kind, target, pick in order["picks"]:
                found.append((kind, target, pick, picks.find(kind, target, pick)))
            result["picks"] = [{"kind": k2, "target": t, "pick": p, "from": f"{r['area']}/{r['film']}@{r['version']}",
                                "file": r["rel"]} for k2, t, p, r in found]
            result["gains"], result["tags"], result["grades"] = prep["gains"], prep["tags"], prep["grades"]
            _say_plan(result, log)
            if not yes:
                log("dry run: nothing was sent, spent or saved. Run again with --yes to make it.")
                return result
            # ---- from here on, it is made
            spent = _spent(wd)
            cap = float(stages.DEFAULT_BUDGET if budget is None else budget)
            units = sorted({r["unit"] for r in rows if r["unit"] in USD_UNITS})

            def approved(s: dict) -> dict:
                return dict(s, production_approved=True,
                            budgets={**(s.get("budgets") or {}), **{u: round(spent.get(u, 0) + cap, 6) for u in units}},
                            budget_usd=round(sum(spent.get(u, 0) for u in USD_UNITS) + cap, 6))
            env = {**os.environ, "CINEMA_WORK": str(base)}
            changed = {"voice": False, "music": False, "picture": bool(prep["grades"]), "level": bool(prep["gains"]),
                       "grade": bool(prep["grades"])}
            done_picks, made_jobs, failed = [], [], []
            choices = {"voice": {}, "cue": {}}
            failure = None
            journal_before = _journal_sign(wd)
            jobs_by_round = {rnd: [j for j in prep["jobs"] if j["round"] == rnd] for rnd in rounds_of(prep)}
            try:
                approval.write_text(json.dumps(approved(settings_at(prep, 1)), ensure_ascii=False, indent=1),
                                    encoding="utf-8")
                plan = P.build(fm)
                for kind, target, pick, r in found:
                    src = picks.fetch(r, wd, folder / "picked")
                    if kind in ("voice", "cue"):
                        folder_rel, marker = ("voice/raw", "tp") if kind == "voice" else ("score/takes", "sp")
                        name = place_take(src, wd / folder_rel, target, marker)
                        choices[kind][target] = name
                        changed["voice" if kind == "voice" else "music"] = True
                        log(f"pick: {kind} {target} -> {folder_rel}/{name} (from {r['area']}/{r['film']}@{r['version']})")
                    else:
                        rid = {"still": f"image:{r['slot'][6:]}" if r["slot"] else None, "clip": f"video:{target}",
                               "sheet": f"image:REF_{target}"}[kind]
                        slot = place_answer(plan, rid, src, r.get("route"), pick, log)
                        changed["picture"] = True
                        log(f"pick: {rid} -> {slot} (from {r['area']}/{r['film']}@{r['version']})")
                    done_picks.append((kind, target, pick))
                for kind, name in (("voice", "voice/choices.json"), ("cue", "score/choices.json")):
                    if choices[kind]:
                        p = wd / name
                        have = json.loads(p.read_text()) if p.exists() else {}
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_text(json.dumps({**have, **choices[kind]}, ensure_ascii=False, indent=1))
                try:
                    # the asks: the first take of every ask, then the second of those that asked for two, or of a key
                    # frame asked for twice ... each round with its own takes, routes and prompts
                    for rnd, todo in jobs_by_round.items():
                        approval.write_text(json.dumps(approved(settings_at(prep, rnd)), ensure_ascii=False, indent=1),
                                            encoding="utf-8")
                        ids = list(dict.fromkeys(j["rid"] for j in todo))
                        if rnd == 1 and dependents:
                            ids += [i for i in _dependents(P.build(fm), ids, prep["redo"]) if i not in ids]
                        code = runner(["-m", "studio.produce", "run", str(film_dir), "--only", *ids,
                                       "--max-new-jobs", str(len(ids))], env=env, log=log)
                        if code not in (0, 1):
                            failure = ("studio.produce", "it refused the run (said above)" if code == 2 else
                                       f"it stopped with code {code}")
                            failed += [j for r2 in rounds_of(prep) if r2 >= rnd for j in jobs_by_round[r2]]
                            break
                        now = set((made or _made)(P.build(fm), ids))
                        made_jobs += [j for j in todo if j["rid"] in now]
                        failed += [j for j in todo if j["rid"] not in now]
                    produced = [j["rid"] for j in made_jobs]
                    for rid in produced:
                        cap_ = rid.split(":", 1)[0]
                        changed["voice" if cap_ == "speech" else "music" if cap_ == "music" else "picture"] = True
                    # the steps the changes need
                    steps = []
                    if changed["voice"]:
                        steps.append(["-m", "studio.voicecheck", str(film_dir)])
                    if any(r.startswith("music:") for r in produced):
                        steps.append(["-m", "studio.score", "pick", str(film_dir)])
                    elif choices["cue"]:
                        steps.append(["-m", "studio.score", "choose", str(film_dir)])
                    if changed["voice"] or changed["music"] or changed["level"]:
                        steps += [["-m", "studio.timeline", str(film_dir)], ["-m", "studio.mix", str(film_dir)]]
                    elif changed["grade"]:  # the grades reach studio.edit through the timeline
                        steps.append(["-m", "studio.timeline", str(film_dir)])
                    if render and (changed["picture"] or changed["voice"] or changed["music"] or changed["level"]):
                        steps.append(["-m", "studio.edit", str(film_dir)])
                    for argv in steps if failure is None else []:
                        code = runner(argv, env=env, log=log)
                        if code != 0:
                            step = " ".join(a2 for a2 in argv[1:3] if not a2.startswith(("/", ".")) and a2 != str(film_dir))
                            failure = (step, f"exit code {code}")
                            break
                except (ApplyError, FilmError, S.StoreError, OSError) as e:
                    failure = failure or ("the run", _short(e))
            finally:
                # the go-ahead and budgets stay this machine's: the folder and the version keep them as they were
                final = json.loads(approval.read_text(encoding="utf-8"))
                for k2, v in before.items():
                    if v is None:
                        final.pop(k2, None)
                    else:
                        final[k2] = v
                approval.write_text(json.dumps(final, ensure_ascii=False, indent=1), encoding="utf-8")
            sent = bool(made_jobs) or _journal_sign(wd) != journal_before
            produced = [j["rid"] for j in made_jobs]
            result.update(produced=produced, failed=[j["rid"] for j in failed])
            if failure:
                log(f"{failure[0]} failed: {failure[1]}")
                result["failedAt"] = f"{failure[0]}: {failure[1]}"
                if not sent:
                    raise ApplyError(f"{failure[0]} failed ({failure[1]}) before anything was sent: nothing was "
                                     f"spent or saved. The folder is kept: {folder}")
            if not (sent or done_picks or prep["gains"] or prep["tags"] or prep["grades"]):
                log("nothing to save: nothing was sent, picked, levelled or tagged" +
                    (f" ({len(prep['local'])} ask{'s' * (len(prep['local']) != 1)} for routes this runner does not "
                     "send, listed above)" if prep["local"] else "") +
                    (f"; {len(prep['skipped'])} skipped, said above" if prep["skipped"] else ""))
                result.update(nothing=True, saved=None)
                shutil.rmtree(folder, ignore_errors=True)
                result["folder"] = None
                return result
            what_failed = None
            if failure:
                what_failed = (f"render failed at {failure[0]}: {failure[1]}" if failure[0] != "studio.produce"
                               else f"stopped at studio.produce: {failure[1]}")
            return _save(st, desk, result, area=area, film=film, version=version, latest=latest, draft=draft, d=d,
                         gen=gen, edits=edits, order=order, prep=prep, made_jobs=made_jobs, failed=failed,
                         done_picks=done_picks, failure=what_failed, rec=rec, film_dir=film_dir, wd=wd, slug=slug,
                         folder=folder, log=log)
    finally:
        if not yes:
            shutil.rmtree(folder, ignore_errors=True)


def _save(st, desk, result, *, area, film, version, latest, draft, d, gen, edits, order, prep, made_jobs, failed,
          done_picks, failure, rec, film_dir, wd, slug, folder, log) -> dict:
    """Save the run's folder as the film's next version, with its notes: the run's own (edits) merged with what the
    site saved meanwhile, the asks run marked done and the picks, levels and tags applied cleared."""
    now = st.latest_number(area, film)
    merged, conflicts = edits, []
    if now != latest:
        then, newest = st.record(area, film, latest), st.record(area, film, now)
        if not (then and newest and _same_but_notes(then, newest)):
            why = (f"version {now} was saved while this ran and changed the film's files or records (not only its "
                   f"notes): this run was not saved, so as not to undo it. Its new takes and journal are kept in "
                   f"{folder}")
            log(why)
            result.update(notSaved=why, label=None)
            return result
        merged, conflicts = merge_edits(F.rj(then, F.EDITS), edits, F.rj(newest, F.EDITS))
        log(f"version {now} was saved while this ran: its notes are kept" +
            (f"; where both changed the same ({', '.join(conflicts[:6])}) this run's stand" if conflicts else ""))
    n_next = now + 1
    label = _label(made_jobs, done_picks, prep["gains"], prep["tags"], failure, prep.get("grades"))
    _changes_note(wd, n_next, area, film, version, prep, made_jobs, failed, done_picks, failure, log)
    new_edits = _after(merged, edits, prep, made_jobs, n_next, done_picks, log)
    try:    # the film loads from its own records, and its exports are the film as loaded (studio.store.refresh_film)
        S.refresh_film(str(film_dir), str(wd), log=log)
    except S.StoreError as e:
        why = f"not saved: {_short(e)}; the run's folder is kept: {folder}"
        log(why)
        result.update(notSaved=why, label=label)
        return result
    kept = S.collect(str(film_dir), str(wd), slug)
    kept.records[F.EDITS] = json.dumps(new_edits, ensure_ascii=False, indent=1)
    try:
        n = st.save(area, film, kept, by="studio.webapp apply", what=f"{label[len('Applied: '):]}, asked on the "
                    f"studio site for version {version}", label=label, carry_renders=rec.get("renders") or {},
                    commit=S.run_commit())
    except S.StoreError as e:
        why = f"the save failed ({_short(e)}): the run's folder is kept: {folder}"
        log(why)
        result.update(notSaved=why, label=label)
        return result
    if n is None:
        log("nothing changed: no version was saved")
    elif n != n_next:
        log(f"note: saved as version {n}, not {n_next} (another save came first); its asks say {n_next}")
    if n and draft and d is not None:
        _settle_draft(desk, area, film, d, gen, edits, new_edits, n, label, log)
    result.update(saved=n, label=label, conflicts=conflicts)
    log(f"saved {S.ref_text(area, film, n)}: {label}" if n else "")
    return result


def _settle_draft(desk, area, film, d, gen, edits, new_edits, n, label, log):
    """The draft the run was made from became version n. If the page changed it while the run went on, those changes
    are kept: the draft stays open, moved onto version n (its notes merged with the version's)."""
    t = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    saved = {"format": 1, "kind": "draft", "state": "saved", "area": area, "film": film, "base": d.get("base"),
             "from": d.get("from"), "savedAs": n, "saved": t, "by": "studio.webapp apply", "what": label}
    try:
        d2, gen2 = desk.draft_of(area, film)
        if d2 is None:
            return
        if gen2 == gen:
            desk.put_working(draft_object(area, film), saved, gen)
            return
        mine, conflicts = merge_edits(edits, F.clean_edits(d2.get("edits")), new_edits)
        what = changes(new_edits, mine)
        if conflicts:
            log(f"the draft was changed while this ran, in the same places ({', '.join(conflicts[:6])}): it is left "
                "as it is; move it onto the new version on the site")
            return
        if not what:
            desk.put_working(draft_object(area, film), saved, gen2)
            return
        desk.put_working(draft_object(area, film), {**d2, "base": n, "from": None, "saved": t, "what": what,
                                                    "edits": mine}, gen2)
        log(f"the draft was changed while this ran: its changes stay unsaved, on version {n} ({what})")
    except Exception as e:  # noqa: BLE001 - the version is saved; the site shows the draft as stale
        log(f"the draft was not marked saved ({type(e).__name__}); discard it on the site")


def _made(plan, ids) -> list[str]:
    """The requests among ids whose answer is in place now (the journal's survey says accepted)."""
    from .. import journal as J
    with J.lock(plan.slug):
        _, states = J.Journal(plan).survey()
    return [i for i in ids if (states.get(i) or {}).get("state") in ("accepted", "unfit")]


def _dependents(plan, ids, shots) -> list[str]:
    """--dependents: the key frames of the shots whose sheet references change now (tags) or whose sheet is made
    again now, and the clips of the shots whose key frames are made now."""
    out = []
    have = {r.id for r in plan.requests}
    out += [f"image:{s}" for s in shots if f"image:{s}" in have]
    for i in ids + out:
        if i.startswith("image:") and not i.startswith("image:REF_"):
            v = f"video:{re.sub(r'[a-z]$', '', i[6:])}"
            if v in have:
                out.append(v)
    return list(dict.fromkeys(out))


def _after(merged: dict, asked: dict, prep: dict, made_jobs: list, n: int, picks: list, log) -> dict:
    """The record the new version keeps: merged (the run's notes with what was saved meanwhile), with the asks whose
    takes were all made marked done (n); an ask some of whose takes were made stays, asking for the rest; the picks,
    levels and tags applied cleared (each only where it is still what was applied)."""
    e = F.clean_edits(merged)
    ran = {a["id"]: a for a in F.clean_edits(asked)["asks"]}
    jobs: dict = {}
    for j in prep["jobs"]:
        jobs.setdefault(j["ask"], []).append(j)
    made = {id(j) for j in made_jobs}
    for a in e["asks"]:
        todo = jobs.get(a["id"])
        if not todo or a.get("done") or a != ran.get(a["id"]):
            continue        # not run, or changed on the site while it ran: left as it is
        got = sum(1 for j in todo if id(j) in made)
        if got == len(todo):
            a["done"] = n
        elif got:
            a["takes"] = len(todo) - got
            log(f"ask {a['id']}: {got} of its {len(todo)} takes made; it stays, asking for the other {a['takes']}")
    for kind, target, pick in picks:
        section = {"voice": "voice", "cue": "cues", "sheet": "cast"}.get(kind)
        if section:
            if e[section].get(target, {}).get("pick") == pick:
                e[section][target].pop("pick")
        else:
            field = "still_pick" if kind == "still" else "clip_pick"
            if e["shots"].get(target, {}).get(field) == pick:
                e["shots"][target].pop(field)
    for cid, gain in prep["gains"].items():
        if e["cues"].get(cid, {}).get("gain") == gain:
            e["cues"][cid].pop("gain")
    for xid, shots in prep["tags"].items():
        if e["cast"].get(xid, {}).get("shots") == shots:
            e["cast"][xid].pop("shots")
    for sid, g in prep.get("grades", {}).items():
        if e["shots"].get(sid, {}).get("grade") == g:
            e["shots"][sid].pop("grade")
    return F.clean_edits(e)


def _changes_note(wd: Path, n: int, area, film, version, prep, made_jobs, failed, picks, failure, log):
    p = wd / "notes" / "CHANGES.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"\n## Version {n}: applied from the studio site\n",
             f"Asked on {area}/{film} version {version} (python -m studio.webapp apply).\n"]
    for j in made_jobs:
        lines.append(f"- made {j['rid']}" + (f" (take {j['take']})" if j["take"] else "") + f" on {j['route']}")
    for j in failed:
        lines.append(f"- asked for {j['rid']}, not made (see studio.produce status)")
    for kind, target, _ in picks:
        lines.append(f"- picked the {kind} take of {target}")
    for cid, g in prep["gains"].items():
        lines.append(f"- {cid} level set to {g:+g} dB")
    for xid, shots in prep["tags"].items():
        lines.append(f"- {xid}'s sheet tagged in {', '.join(shots) or 'no shot'}")
    for sid, g in prep.get("grades", {}).items():
        lines.append(f"- {sid} graded: slope {g['slope']}, offset {g['offset']}, power {g['power']}, sat {g['sat']}")
    for note in prep["local"]:
        lines.append(f"- not run: {note}")
    for s in prep["skipped"]:
        lines.append(f"- skipped: {s['why']}")
    if failure:
        lines.append(f"- {failure}")
    text = p.read_text(encoding="utf-8") if p.exists() else "# Changes\n"
    p.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")


def _say_plan(result: dict, log):
    log(f"{result['area']}/{result['film']} version {result['version']}" + (" (its open draft)" if result["draft"]
                                                                           else ""))
    if result["requests"]:
        log("requests:")
        for r in result["requests"]:
            est = "price unknown" if r["estimate"] is None else f"{r['estimate']:g} {r['unit']}"
            log(f"  {r['request']:<24} take {r['take']}  {r['route']:<32} {est}   (ask {r['ask']})")
    for p in result["picks"]:
        log(f"pick: {p['kind']} {p['target']} <- {p['file']} of {p['from']}")
    for cid, g in result["gains"].items():
        log(f"level: {cid} {g:+g} dB")
    for xid, shots in result["tags"].items():
        log(f"tag: {xid} in {', '.join(shots) or 'no shot (untagged)'}")
    for sid, g in (result.get("grades") or {}).items():
        log(f"grade: {sid} slope {g['slope']} offset {g['offset']} power {g['power']} sat {g['sat']}")
    for note in result["local"]:
        log("not run here: " + note)
    for s in result["skipped"]:
        log("skipped: " + s["why"])
    for note in result.get("notes") or []:
        log("note: " + note)
    totals = ", ".join(f"{v:g} {u}" for u, v in result["totals"].items()) or "nothing"
    log(f"expected to cost: {totals}" + (f"; no price known for {', '.join(result['unpriced'])}"
                                         if result["unpriced"] else ""))
    if result["locked"]:
        log("the film is locked as Golden Master: --yes is refused until it is unlocked")


def main(argv=None, store: S.Store | None = None) -> int:
    """Exit codes: 0 done (saved, nothing to save, or a dry run); 1 something was sent but the run did not end well
    (a step failed: saved all the same, or not saved, as it says); 2 refused, nothing spent."""
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio.webapp apply",
                                 description="Run a version's asks and picks from the studio site.")
    ap.add_argument("ref", help="films/<id>[@N] or experiments/<id>[@N]")
    ap.add_argument("--draft", action="store_true", help="the film's open draft instead of a version's own record")
    ap.add_argument("--work", required=True, help="the folder runs are pulled into (a new folder each time)")
    ap.add_argument("--budget", type=float, default=None, help="dollars this run may spend (default 5)")
    ap.add_argument("--yes", action="store_true", help="make it: without it, a dry run")
    ap.add_argument("--no-render", dest="render", action="store_false", help="stop before studio.edit")
    ap.add_argument("--dependents", action="store_true",
                    help="also remake what the asks invalidate (tagged shots' key frames, their clips)")
    ap.add_argument("--report", help="write what happened here as JSON (the local server's run state)")
    a = ap.parse_args(argv)
    if a.budget is not None and not 0 <= a.budget <= 1000:
        print("--budget is dollars, 0 to 1000", file=sys.stderr)
        return 2
    report: dict = {"refused": "the run stopped unexpectedly (said above)"}
    code = 1
    try:
        st = store or S.open_store()
        report = apply(st, a.ref, work=a.work, draft=a.draft, budget=a.budget, yes=a.yes, render=a.render,
                       dependents=a.dependents)
        code = 1 if report.get("failedAt") or report.get("notSaved") else 0
    except ApplyError as e:
        print(f"refused: {e}", file=sys.stderr)
        report, code = {"refused": str(e)}, 2
    except (S.StoreError, FilmError) as e:
        print(f"refused: {getattr(e, 'message', None) or e}", file=sys.stderr)
        report, code = {"refused": str(getattr(e, "message", None) or e)}, 2
    finally:
        if a.report:
            try:
                Path(a.report).write_text(json.dumps({**report, "exit": code}, ensure_ascii=False, default=str),
                                          encoding="utf-8")
            except OSError as e:
                print(f"the report was not written: {e}", file=sys.stderr)
    return code


__all__ = ["ApplyError", "apply", "family_voice", "main", "order_of", "production_for", "settings_at"]
