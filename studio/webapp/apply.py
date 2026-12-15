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
                      (an ask for two takes makes them one after the other; the earlier is kept in stills/old/)
        speech        new takes of the line (u05_t2, u05_t3 ...: speech_takes for that line), each routed, with its
                      delivery (deliveries["u05_t2"]) and, for a provider's voice, voices[speaker]
        music         new takes of the cue (M3_s3 ...: music_takes), routed, with the prompt (prompts["music:M3_s3"])
        sheet         cast[<id>] = {prompt, shots}: a reference sheet image:REF_<id> (1:1), and the shots it is tagged in
                      take it as a reference picture
    and the picks and levels:
        a line's take   copied into voice/raw/ (a take from elsewhere gets a new name, u05_tp1.wav) and named in
                        voice/choices.json, which studio.voicecheck follows whatever the transcription says
        a cue's take    the same in score/takes/ and score/choices.json (studio.score choose / pick)
        a cue's level   production.json cue_gain, which studio.timeline gives the cue (and so the mix)
        a key frame, a clip or a sheet   put in its place the way the journal adopts a file: the one there is moved to
                        old/, and journal/accepted.json takes the picked file as the request's answer, so that what is
                        made from it later follows it
        tagged shots    cast[<id>]["shots"]: their key frames take the sheet as a reference when they are next made
                        (with --dependents: now)
 3. without --yes: prints the requests, their routes and estimates (studio/models.toml, the plan's own prices), the
    picks, and the total; spends nothing, keeps nothing (the pulled records are removed again)
 4. with --yes: says yes in production.json (production_approved, and budgets: what was spent so far plus --budget
    dollars, default 5), runs `python -m studio.produce run` for exactly the asked requests (and what they invalidate
    only with --dependents), then studio.voicecheck, studio.score, studio.timeline, studio.mix and studio.edit as the
    changes need (--no-render: not studio.edit), and saves the folder as the film's next version: label "Applied: ...",
    a note in notes/CHANGES.md, the asks marked done (done: the version that ran them) and the applied picks cleared
    in its site/edits.json. The go-ahead and budgets are put back as the version had them before it is saved.

An ask for one of the studio's own (local) routes is listed, not run: those steps need the machine's models
(studio.stills, studio.voice, studio.score gen, studio.motion), then `python -m studio.produce adopt`.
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
from .desk import Desk, draft_object

MAX_TAKE = 9    # studio/plan.py MAX_TAKE: a request's take, a line's or cue's takes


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
    """The asks not yet run, and the picks, levels and tags of a record (format 2)."""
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
            "tags": {xid: x["shots"] for xid, x in e["cast"].items() if x.get("shots")}}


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


def production_for(film, data: dict, private: dict, order: dict, files: set) -> tuple[dict, dict, list[str]]:
    """(production.json with the asks, levels and tags in it, {ask id: [(round, request id, take)]}, local asks
    listed). data: the plan's settings now (film.PRODUCTION with production.json over it); private: production.json;
    files: the version's files by their work-folder path."""
    from .. import plan as P
    out = json.loads(json.dumps(private))
    for key in ("overrides", "takes", "prompts", "deliveries", "cast", "cue_gain", "voices"):
        out.setdefault(key, {})
    made: dict = {}
    local: list[str] = []
    cast_now = json.loads(json.dumps(data["cast"]))
    from .. import voice as V
    lines = {j["name"]: j for j in V.jobs(film)}
    cues = {c["id"] for c in film.CUES}
    for a in order["asks"]:
        route = P.resolve(a["route"], "image" if a["kind"] == "sheet" else a["kind"])
        if route.local:
            local.append(f"ask {a['id']} ({a['kind']} {a['target']}) is for {route.name}, one of the studio's own "
                         "steps: make it on a machine with the models (studio.stills, studio.voice, studio.score gen, "
                         "studio.motion), then python -m studio.produce adopt")
            continue
        n = a.get("takes", 1)
        if a["kind"] in ("image", "video", "sheet"):
            rid = f"image:REF_{a['target']}" if a["kind"] == "sheet" else f"{a['kind']}:{a['target']}"
            if a["kind"] == "sheet":
                c = dict(cast_now.get(a["target"]) or {})
                c["prompt"] = a["prompt"]
                c["shots"] = sorted(set(c.get("shots") or []) | set(order["tags"].get(a["target"]) or []))
                cast_now[a["target"]] = out["cast"][a["target"]] = c
            take = data["takes"].get(rid) or data["takes"].get(P._group(rid)) or 1
            if a["kind"] == "sheet" and f"stills/REF_{a['target']}.png" not in files \
                    and not (data["cast"].get(a["target"]) or {}).get("prompt") and a["target"] != "libai":
                take = 0    # a new character: its sheet's first take
            if take + n > MAX_TAKE:
                raise ApplyError(f"ask {a['id']}: {rid} is at take {take}; {n} more would pass take {MAX_TAKE}")
            out["overrides"][rid] = route.name
            if a.get("prompt") and a["kind"] != "sheet":
                out["prompts"][rid] = a["prompt"]
            made[a["id"]] = [(k, rid, take + k) for k in range(1, n + 1)]
        elif a["kind"] == "speech":
            job = lines.get(a["target"])
            if job is None:
                raise ApplyError(f"ask {a['id']}: the film has no line {a['target']!r}")
            counts = _counts(out.get("speech_takes", data["speech_takes"]))
            have = max(P._takes(data, "speech_takes", a["target"]), _existing(files, "voice/raw", a["target"], "t") + 1)
            if have + n > MAX_TAKE:
                raise ApplyError(f"ask {a['id']}: {a['target']} has {have} takes; {n} more would pass {MAX_TAKE}")
            counts[a["target"]] = have + n
            out["speech_takes"] = counts
            ids = [f"speech:{a['target']}_t{k}" for k in range(have, have + n)]
            for rid in ids:
                out["overrides"][rid] = route.name
                if a.get("delivery"):
                    out["deliveries"][rid.split(":", 1)[1]] = a["delivery"]
            speaker = job["speaker"]
            if a.get("voice"):
                if data["voices"].get(speaker) not in (None, a["voice"]):
                    raise ApplyError(f"ask {a['id']}: {speaker} already speaks in {data['voices'][speaker]!r}; "
                                     f"the film keeps one provider voice for each speaker")
                out["voices"][speaker] = a["voice"]
            made[a["id"]] = [(1, rid, None) for rid in ids]
        elif a["kind"] == "music":
            if a["target"] not in cues:
                raise ApplyError(f"ask {a['id']}: the film has no cue {a['target']!r}")
            counts = _counts(out.get("music_takes", data["music_takes"]))
            have = max(P._takes(data, "music_takes", a["target"]), _existing(files, "score/takes", a["target"], "s"))
            if have + n > MAX_TAKE:
                raise ApplyError(f"ask {a['id']}: {a['target']} has {have} takes; {n} more would pass {MAX_TAKE}")
            counts[a["target"]] = have + n
            out["music_takes"] = counts
            ids = [f"music:{a['target']}_s{k}" for k in range(have + 1, have + n + 1)]
            for rid in ids:
                out["overrides"][rid] = route.name
                if a.get("prompt"):
                    out["prompts"][rid] = a["prompt"]
            made[a["id"]] = [(1, rid, None) for rid in ids]
    for cid, gain in order["gains"].items():
        if cid not in cues:
            raise ApplyError(f"the film has no cue {cid!r} to set the level of")
        out["cue_gain"][cid] = gain
    for xid, shots in order["tags"].items():
        c = dict(cast_now.get(xid) or out["cast"].get(xid) or {})
        if xid != "libai" and not c.get("prompt"):
            raise ApplyError(f"{xid} has no reference sheet to tag shots with: ask for one (a sheet ask) first")
        c["shots"] = sorted(set(c.get("shots") or []) | set(shots))
        out["cast"][xid] = c
    for key in ("overrides", "takes", "prompts", "deliveries", "cast", "cue_gain", "voices"):
        if not out[key]:
            out.pop(key)
    return out, made, local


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
            self._index = Desk(self.st).takes(self.area, self.film)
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


def _label(order: dict, made: dict, picks_done: list) -> str:
    bits = []
    n = sum(len(v) for v in made.values())
    if n:
        bits.append(f"{n} new take{'s' * (n != 1)}")
    if picks_done:
        bits.append(f"{len(picks_done)} pick{'s' * (len(picks_done) != 1)}")
    if order["gains"]:
        bits.append(f"{len(order['gains'])} cue level{'s' * (len(order['gains']) != 1)}")
    if order["tags"]:
        bits.append("shots tagged for " + ", ".join(sorted(order["tags"])))
    return "Applied: " + (", ".join(bits) or "nothing")


def apply(st: S.Store, ref: str, *, work: str | Path, draft: bool = False, budget: float | None = None,
          yes: bool = False, render: bool = True, dependents: bool = False, runner=None, made=None,
          log=print) -> dict:
    """Run a version's (or the open draft's) asks and picks; see the module notes. runner(argv, env=, log=) -> exit
    code runs a studio command (tests stand in for it); made(plan, ids) -> the ids that are now accepted.
    -> {"dryRun", "folder", "requests", "estimate", "picks", "local", "version", ...}"""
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
    if not (order["asks"] or order["picks"] or order["gains"] or order["tags"]):
        log(f"{S.ref_text(area, film, version)}{' (draft)' if draft else ''}: no asks, picks, levels or tags to run")
        return {"dryRun": not yes, "nothing": True}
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
                    "draft": draft, "locked": locked}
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
            settings, asked, local = production_for(fm, data, private, order, files)
            approval.write_text(json.dumps(settings, ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                plan = P.build(fm)
            except FilmError as e:
                raise ApplyError(f"the plan with these asks: {e}") from None
            rows, totals, unpriced = [], {}, []
            for aid, todo in asked.items():
                for rnd, rid, take in todo:
                    request = plan.request(rid)
                    price = plan.price(request)
                    route = plan.routes[request.route]
                    rows.append({"ask": aid, "request": rid, "take": take or request.take, "route": route.name,
                                 "unit": route.unit, "estimate": price, "round": rnd})
                    if price is None:
                        unpriced.append(rid)
                    else:
                        totals[route.unit] = round(totals.get(route.unit, 0) + price, 6)
            result.update(requests=rows, totals=totals, unpriced=unpriced, local=local,
                          total=round(sum(v for u, v in totals.items() if u in USD_UNITS), 6))
            picks = Picks(st, area, film, rec, log)
            found = []
            for kind, target, pick in order["picks"]:
                found.append((kind, target, pick, picks.find(kind, target, pick)))
            result["picks"] = [{"kind": k2, "target": t, "pick": p, "from": f"{r['area']}/{r['film']}@{r['version']}",
                                "file": r["rel"]} for k2, t, p, r in found]
            result["gains"], result["tags"] = order["gains"], order["tags"]
            _say_plan(result, log)
            if not yes:
                log("dry run: nothing was sent, spent or saved. Run again with --yes to make it.")
                return result
            # ---- from here on, it is made
            spent = _spent(wd)
            cap = float(stages.DEFAULT_BUDGET if budget is None else budget)
            units = sorted({r["unit"] for r in rows if r["unit"] in USD_UNITS})
            run_settings = dict(settings, production_approved=True,
                                budgets={**(settings.get("budgets") or {}),
                                         **{u: round(spent.get(u, 0) + cap, 6) for u in units}},
                                budget_usd=round(sum(spent.get(u, 0) for u in USD_UNITS) + cap, 6))
            approval.write_text(json.dumps(run_settings, ensure_ascii=False, indent=1), encoding="utf-8")
            plan = P.build(fm)
            env = {**os.environ, "CINEMA_WORK": str(base)}
            changed = {"voice": False, "music": False, "picture": False, "level": bool(order["gains"])}
            done_picks = []
            choices = {"voice": {}, "cue": {}}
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
                done_picks.append((kind, target))
            for kind, name in (("voice", "voice/choices.json"), ("cue", "score/choices.json")):
                if choices[kind]:
                    p = wd / name
                    have = json.loads(p.read_text()) if p.exists() else {}
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(json.dumps({**have, **choices[kind]}, ensure_ascii=False, indent=1))
            # the asks: the first take of every ask, then the second of those that asked for two ...
            produced, failed = [], []
            rounds = sorted({rnd for todo in asked.values() for rnd, _, _ in todo})
            for rnd in rounds:
                ids, takes = [], {}
                for todo in asked.values():
                    for r2, rid, take in todo:
                        if r2 == rnd:
                            ids.append(rid)
                            if take is not None:
                                takes[rid] = take
                if takes:
                    run_settings["takes"] = {**(run_settings.get("takes") or {}), **takes}
                    approval.write_text(json.dumps(run_settings, ensure_ascii=False, indent=1), encoding="utf-8")
                if rnd == 1 and dependents:
                    ids += [i for i in _dependents(P.build(fm), ids, order) if i not in ids]
                code = runner(["-m", "studio.produce", "run", str(film_dir), "--only", *ids,
                               "--max-new-jobs", str(len(ids))], env=env, log=log)
                if code == 2:
                    raise ApplyError("studio.produce refused the run (said above); nothing more was made, and the "
                                     f"folder is kept: {folder}")
                if code not in (0, 1):
                    raise ApplyError(f"studio.produce stopped with code {code}; the folder is kept: {folder}")
                now = set((made or _made)(P.build(fm), ids))
                produced += [i for i in ids if i in now]
                failed += [i for i in ids if i not in now]
            for rid in produced:
                cap_ = rid.split(":", 1)[0]
                changed["voice" if cap_ == "speech" else "music" if cap_ == "music" else "picture"] = True
            result.update(produced=produced, failed=failed)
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
            if render and (changed["picture"] or changed["voice"] or changed["music"] or changed["level"]):
                steps.append(["-m", "studio.edit", str(film_dir)])
            for argv in steps:
                code = runner(argv, env=env, log=log)
                if code != 0:
                    raise ApplyError(f"python {' '.join(argv[:3])} stopped with code {code}; nothing was saved. The "
                                     f"folder is kept: {folder} (python -m studio.store save saves it as it is)")
            # the go-ahead and budgets stay this machine's: the version keeps them as it had them
            final = json.loads(approval.read_text(encoding="utf-8"))
            for k2, v in before.items():
                if v is None:
                    final.pop(k2, None)
                else:
                    final[k2] = v
            approval.write_text(json.dumps(final, ensure_ascii=False, indent=1), encoding="utf-8")
            n_next = st.latest_number(area, film) + 1
            label = _label(order, {a: [x for x in v if x[1] in produced] for a, v in asked.items()}, done_picks)
            _changes_note(wd, n_next, area, film, version, order, produced, failed, done_picks, local, log)
            new_edits = _after(edits, order, asked, produced, n_next, done_picks)
            kept = S.collect(str(film_dir), str(wd), slug)
            kept.records[F.EDITS] = json.dumps(new_edits, ensure_ascii=False, indent=1)
            n = st.save(area, film, kept, by="studio.webapp apply", what=f"{label[len('Applied: '):]}, asked on the "
                        f"studio site for version {version}", label=label, carry_renders=rec.get("renders") or {},
                        commit=S.run_commit())
            if n is None:
                log("nothing changed: no version was saved")
            elif n != n_next:
                log(f"note: saved as version {n}, not {n_next} (another save came first); its asks say {n_next}")
            if n and draft and d is not None:
                try:
                    desk.put_working(draft_object(area, film), {
                        "format": 1, "kind": "draft", "state": "saved", "area": area, "film": film,
                        "base": d.get("base"), "from": d.get("from"), "savedAs": n, "saved": time.strftime(
                            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": "studio.webapp apply", "what": label}, gen)
                except Exception as e:  # noqa: BLE001 - the version is saved; the site shows the draft as stale
                    log(f"the draft was not marked saved ({type(e).__name__}); discard it on the site")
            result.update(saved=n, label=label)
            log(f"saved {S.ref_text(area, film, n)}: {label}" if n else "")
            return result
    finally:
        if not yes:
            shutil.rmtree(folder, ignore_errors=True)


def _made(plan, ids) -> list[str]:
    """The requests among ids whose answer is in place now (the journal's survey says accepted)."""
    from .. import journal as J
    with J.lock(plan.slug):
        _, states = J.Journal(plan).survey()
    return [i for i in ids if (states.get(i) or {}).get("state") in ("accepted", "unfit")]


def _dependents(plan, ids, order) -> list[str]:
    """--dependents: the key frames of the shots tagged with a sheet asked for now, and the clips of the shots whose
    key frames are made now."""
    out = []
    have = {r.id for r in plan.requests}
    for xid, shots in order["tags"].items():
        out += [f"image:{s}" for s in shots if f"image:{s}" in have]
    for i in ids + out:
        if i.startswith("image:") and not i.startswith("image:REF_"):
            v = f"video:{re.sub(r'[a-z]$', '', i[6:])}"
            if v in have:
                out.append(v)
    return list(dict.fromkeys(out))


def _after(edits: dict, order: dict, asked: dict, produced: list, n: int, picks: list) -> dict:
    """The record the new version keeps: asks that ran marked done (n), applied picks, levels and tags cleared."""
    e = F.clean_edits(edits)
    for a in e["asks"]:
        todo = asked.get(a["id"])
        if todo and any(rid in produced for _, rid, _ in todo):
            a["done"] = n
    for kind, target in picks:
        section = {"voice": "voice", "cue": "cues", "sheet": "cast"}.get(kind)
        if section:
            e[section].get(target, {}).pop("pick", None)
        else:
            e["shots"].get(target, {}).pop("still_pick" if kind == "still" else "clip_pick", None)
    for cid in order["gains"]:
        e["cues"].get(cid, {}).pop("gain", None)
    for xid in order["tags"]:
        e["cast"].get(xid, {}).pop("shots", None)
    return F.clean_edits(e)


def _changes_note(wd: Path, n: int, area, film, version, order, produced, failed, picks, local, log):
    p = wd / "notes" / "CHANGES.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"\n## Version {n}: applied from the studio site\n",
             f"Asked on {area}/{film} version {version} (python -m studio.webapp apply).\n"]
    for rid in produced:
        lines.append(f"- made {rid}")
    for rid in failed:
        lines.append(f"- asked for {rid}, not made (see studio.produce status)")
    for kind, target in picks:
        lines.append(f"- picked the {kind} take of {target}")
    for cid, g in order["gains"].items():
        lines.append(f"- {cid} level set to {g:+g} dB")
    for xid, shots in order["tags"].items():
        lines.append(f"- {xid}'s sheet tagged in {', '.join(shots)}")
    for note in local:
        lines.append(f"- not run: {note}")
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
        log(f"tag: {xid} in {', '.join(shots)}")
    for note in result["local"]:
        log("not run here: " + note)
    totals = ", ".join(f"{v:g} {u}" for u, v in result["totals"].items()) or "nothing"
    log(f"expected to cost: {totals}" + (f"; no price known for {', '.join(result['unpriced'])}"
                                         if result["unpriced"] else ""))
    if result["locked"]:
        log("the film is locked as Golden Master: --yes is refused until it is unlocked")


def main(argv=None, store: S.Store | None = None) -> int:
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
    a = ap.parse_args(argv)
    if a.budget is not None and not 0 <= a.budget <= 1000:
        print("--budget is dollars, 0 to 1000", file=sys.stderr)
        return 2
    try:
        st = store or S.open_store()
        apply(st, a.ref, work=a.work, draft=a.draft, budget=a.budget, yes=a.yes, render=a.render,
              dependents=a.dependents)
    except ApplyError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    except (S.StoreError, FilmError) as e:
        print(f"refused: {getattr(e, 'message', None) or e}", file=sys.stderr)
        return 2
    return 0


__all__ = ["ApplyError", "apply", "main", "order_of", "production_for"]
