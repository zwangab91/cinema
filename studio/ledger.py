"""One ledger of what a film spent: every paid call booked in the film's journal, under the route that made it.

    python -m studio.ledger show films/tianmu [--work W] [--json]
    python -m studio.ledger adopt films/tianmu [--work W] [--dry-run]
    python -m studio.ledger reconcile films/tianmu --bill BILL.csv [--provider fal|gemini] [--dry-run] [--work W]

A film's money is kept in two files of its journal (docs/MODELS.md):

    journal/spend.json      what each request of the plan (a key frame, a clip, a voice line, a cue) set aside and
                            was charged: studio.journal.Ledger, through python -m studio.produce
    journal/services.json   every paid call that makes no asset of the plan: a reviewer model watching a clip
                            (studio.review), a clip finished by a provider (studio.restore), a voice converted
                            (studio.lipsync), a trial. Booked here (``book``) before the call is sent, and settled
                            (``settle``) with what it came to

show is one view of both, and of the money a side record names that no booking holds yet ("outside the journal":
clips/restored.json, which studio.restore wrote before it booked its calls). Totals by unit, route and kind, in
dollars where the unit is a dollar unit (fal_usd, gemini_usd); what is confirmed (read off the provider's own
record) and what is still an estimate; the requests that left two machines (second sendings); takes booked on
another route than the one their attempt asked (produce import --route); and imported takes whose reported model
is not their route's, which may be booked on the wrong route. It reads, and changes nothing.

adopt books what a side record names and no booking holds: each restore in clips/restored.json (an earlier one
kept under earlier_clip too), as kind "finish" on studio.restore's route, at its price_usd, an estimate unless
the note says it was confirmed. A restore is known by its clip and the restored file's SHA-256 (``restore_key``)
or by fal's request id, so a second run books nothing.

reconcile reads a provider's bill and puts what it charged on record. The bill is a CSV file with a header line
and one line per request the provider charged:

    request_id,amount_usd,date,route,model
    b1a7e0c4-7d1e-4f0a-9d55-0c6a3c2f9e11,0.2416,2026-12-15,fal:topaz-upscale-video,Starlight Precise 2.5

    request_id   the provider's id of the request, as the journal keeps it: an attempt's job (the ticket in
                 attempts.json, its take's source_job_id, journal/receipts/), a second sending's job, a booking's
                 receipt. The column may be called job_id instead; an attempt id or a booking id (svc-...) is
                 matched too
    amount_usd   what was charged, in dollars ("$" allowed)
    date         when, YYYY-MM-DD (an ISO time that starts with the date is taken)
    route, model, provider    optional: whose line it is. A line whose provider is not the record's is not set

Lines that start with # are notes; other columns are left alone; several lines with one id are added up. Each id
that names exactly one record sets that record's amount as confirmed, in dollars: a request of the plan through
the journal's own ``charged`` (spend.json), a booking through ``settle(confirmed=True)`` (services.json), under the
journal's lock, with the bill's file, date and line numbers noted on it (``billed``). --provider keeps to the
records of fal or Gemini (route fal:..., unit fal_usd). Nothing is set from a line that names no record, more
than one, a record kept in another unit or another provider's, or a request the journal says was refused; those
lines are listed, and so are the records the bill does not name. --dry-run says what it would set.

A booking in services.json:

    {"id": "svc-...", "kind": "review"|"finish"|"voice"|"trial"|..., "route": "gemini:gemini-3.5-pro",
     "unit": "gemini_usd", "amount": 0.04, "state": "reserved"|"done"|"failed", "estimate": true,
     "confirmed": false, "what": "P07: the gate watches the clip", "request": "video:P07" (the asset it is for),
     "receipt": "<provider's request id>", "at": "...", "by": "studio.review"}

services.json is a journal file: one writer at a time (journal.lock_at; a booking waits up to WAIT seconds for its
turn, so runs side by side do not refuse each other), written whole or not at all, and merged,
not overwritten, when a version is loaded (``merge``: records are kept by id; a settled record wins over a reserved
one, a confirmed amount over an estimate).

Exit status: 0; 1 when reconcile left a line of the bill unmatched or unset; 2 when the command was refused (said in
plain words on stderr).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
import types
from contextlib import nullcontext
from datetime import date as _date
from pathlib import Path

from .journal import FOLDER, Ledger, atomic_json, is_attempt, is_spend, lock_at, reading_at
from .routes import USD_UNITS, FilmError, catalog, digest

NAME = "services.json"
KINDS = ("review", "finish", "voice", "trial", "lipsync", "other")
STATES = ("reserved", "done", "failed")
# How long a booking, a note on it or its settling waits for the journal while another run writes it. Each holds the
# journal for a moment, so runs side by side (studio.restore on different shots) take turns; a whole command that
# holds the journal longer is still waited for only this long, then refused.
WAIT = 30.0
RESTORED = "clips/restored.json"
PROVIDERS = ("fal", "gemini")
OPEN = ("reserved", "submitted", "generated_review_pending")    # set aside, and not yet settled


def path_of(work) -> Path:
    return Path(work) / FOLDER / NAME


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and 0 <= value < 1e15


def is_service(r) -> bool:
    return (isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"].startswith("svc-")
            and r.get("kind") in KINDS and isinstance(r.get("route"), str) and isinstance(r.get("unit"), str)
            and isinstance(r.get("amount"), (int, float)) and not isinstance(r.get("amount"), bool)
            and r["amount"] >= 0 and r.get("state") in STATES)


def read(work) -> list:
    p = path_of(work)
    if not p.exists():
        return []
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise FilmError(f"{p}: unreadable ({e}); not assuming nothing was spent") from None
    if not isinstance(rows, list) or not all(is_service(r) for r in rows):
        raise FilmError(f"{p}: a record without its id, kind, route, unit, amount or state; not assuming nothing "
                        "was spent")
    return rows


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _new(*, kind: str, route: str, unit: str, amount: float, what: str, request: str | None, estimate: bool,
         by: str, **more) -> dict:
    """A booking as it is first written: reserved, its amount an estimate unless said otherwise."""
    if kind not in KINDS:
        raise FilmError(f"kind must be one of {', '.join(KINDS)}, not {kind!r}")
    if not isinstance(amount, (int, float)) or isinstance(amount, bool) or amount < 0:
        raise FilmError(f"{what}: the amount must be a number of {unit}, not {amount!r}")
    return {"id": f"svc-{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{os.urandom(3).hex()}", "kind": kind,
            "route": route, "unit": unit, "amount": round(float(amount), 6), "state": "reserved",
            "estimate": bool(estimate), "confirmed": False, "what": what, "request": request, "at": _now(), "by": by,
            **more}


def book(work, *, kind: str, route: str, unit: str, amount: float, what: str, request: str | None = None,
         estimate: bool = True, by: str = "studio", locked: bool = False, **more) -> dict:
    """Set an amount aside for a paid call before it is sent. Returns the record (its id settles it)."""
    rec = _new(kind=kind, route=route, unit=unit, amount=amount, what=what, request=request, estimate=estimate, by=by,
               **more)
    with (nullcontext() if locked else lock_at(work, wait=WAIT)):
        rows = read(work)
        rows.append(rec)
        atomic_json(path_of(work), rows)
    return rec


def settle(work, rec_id: str, *, state: str = "done", amount: float | None = None, confirmed: bool = False,
           receipt: str | None = None, locked: bool = False, **more) -> dict:
    """What a booked call came to: done or failed, the amount if it is known now, the provider's request id."""
    if state not in STATES:
        raise FilmError(f"state must be one of {', '.join(STATES)}")
    if confirmed and amount is None:
        raise FilmError("a confirmed charge needs the amount that was charged")
    with (nullcontext() if locked else lock_at(work, wait=WAIT)):
        rows = read(work)
        rec = next((r for r in rows if r["id"] == rec_id), None)
        if rec is None:
            raise FilmError(f"{rec_id}: no such booking in {path_of(work)}")
        rec["state"] = state
        if amount is not None and (confirmed or not rec.get("confirmed")):
            rec["amount"] = round(float(amount), 6)
        if confirmed:
            rec.update(confirmed=True, estimate=False)
        if receipt:
            rec["receipt"] = receipt
        rec["settled_at"] = _now()
        rec.update(more)
        atomic_json(path_of(work), rows)
    return rec


def note(work, rec_id: str, *, locked: bool = False, **fields) -> dict:
    """Write something down on a booking without settling it: the provider's request id as soon as it is known,
    or why a call ended without an answer (it may still be charged, so it stays open)."""
    with (nullcontext() if locked else lock_at(work, wait=WAIT)):
        rows = read(work)
        rec = next((r for r in rows if r["id"] == rec_id), None)
        if rec is None:
            raise FilmError(f"{rec_id}: no such booking in {path_of(work)}")
        rec.update(fields)
        atomic_json(path_of(work), rows)
    return rec


def _rank(r: dict) -> tuple:
    return (r.get("state") != "reserved", bool(r.get("confirmed")), r.get("settled_at") or "")


def merge(work, saved_text: str | None, *, write: bool = True) -> dict:
    """Lay a saved version's services.json into the work folder's: every booking is kept, by id; of two records of
    one booking the settled one wins over the reserved one, and a confirmed amount over an estimate."""
    here = read(work)
    try:
        theirs = json.loads(saved_text) if saved_text else []
    except ValueError:
        raise FilmError("the saved version's journal/services.json is unreadable") from None
    if not isinstance(theirs, list) or not all(is_service(r) for r in theirs):
        raise FilmError("the saved version's journal/services.json has a record without its id, kind, route, unit, "
                        "amount or state")
    by = {r["id"]: r for r in here}
    added = 0
    for r in theirs:
        mine = by.get(r["id"])
        if mine is None:
            by[r["id"]] = r
            added += 1
        elif _rank(r) > _rank(mine):
            by[r["id"]] = r
    rows = sorted(by.values(), key=lambda r: (r.get("at") or "", r["id"]))
    if write and (added or rows != here):
        atomic_json(path_of(work), rows)
    return {"added": added, "kept": len(rows)}


# ------------------------------------------------------------------------------------------------ side records
def restore_key(clip: str, sha256: str) -> str:
    """How a restore is known in the ledger: its clip and the SHA-256 of the clip it made (clips/restored.json)."""
    return f"restore:{clip}:{sha256}"


def _restores(work) -> list:
    """Every restore clips/restored.json notes, as (clip, note): a clip restored again after a retake keeps the
    note of its earlier restore under earlier_clip, and that call was paid for too."""
    from . import restore
    try:
        notes = restore.notes(work)
    except (ValueError, OSError) as e:
        raise FilmError(f"{Path(work) / RESTORED}: unreadable ({e}); not assuming nothing was spent") from None
    out = []
    for sid, entry in (notes.items() if isinstance(notes, dict) else ()):
        for _ in range(1000):
            if not isinstance(entry, dict):
                break
            out.append((sid, entry))
            entry = entry.get("earlier_clip")
    return out


def outside(work, rows: list | None = None) -> list:
    """Money a side record names that no booking holds yet: each restore in clips/restored.json that is not in
    services.json, known by its key (``restore_key``) or by fal's request id as a booking's receipt."""
    from . import restore
    rows = read(work) if rows is None else rows
    keys = {r.get("key") for r in rows if r.get("key")}
    receipts = {r["receipt"] for r in rows if r["kind"] == "finish" and isinstance(r.get("receipt"), str)}
    out = []
    for sid, entry in _restores(work):
        sha, rid = entry.get("sha256"), entry.get("request_id")
        key = restore_key(sid, sha) if isinstance(sha, str) and sha else f"restore:{sid}:note-{digest(entry)[:16]}"
        if key in keys or (isinstance(rid, str) and rid in receipts):
            continue
        price = entry.get("price_usd")
        if not _number(price):
            seconds = entry.get("seconds")
            price = round(seconds * restore.PRICE_PER_SECOND, 4) if _number(seconds) else None
        endpoint = entry.get("endpoint") if isinstance(entry.get("endpoint"), str) else restore.ENDPOINT
        out.append({"source": RESTORED, "clip": sid, "kind": "finish", "route": restore.ROUTE, "unit": restore.UNIT,
                    "amount": price, "confirmed": entry.get("confirmed") is True and price is not None,
                    "receipt": rid if isinstance(rid, str) and rid else None, "key": key, "endpoint": endpoint,
                    "model": entry.get("model"), "seconds": entry.get("seconds"),
                    "what": f"{sid}: detail restored ({entry.get('model') or 'restorer'}), booked from {RESTORED}"})
    return out


def adopt(work, *, dry_run: bool = False, by: str = "studio.ledger adopt") -> dict:
    """Book every restore clips/restored.json names and services.json does not hold: done, at its price_usd, an
    estimate unless the note says it was confirmed. A second run books nothing."""
    booked, skipped = [], []
    with (reading_at(work) if dry_run else lock_at(work)):
        rows = read(work)
        for item in outside(work, rows):
            if item["amount"] is None:
                skipped.append({**item, "why": "no price_usd or seconds in the note: book it by hand (book)"})
                continue
            rec = _new(kind="finish", route=item["route"], unit=item["unit"], amount=item["amount"],
                       what=item["what"], request=f"video:{item['clip']}", estimate=not item["confirmed"], by=by,
                       clip=item["clip"], key=item["key"], source=RESTORED, endpoint=item["endpoint"],
                       model=item["model"], seconds=item["seconds"])
            rec.update(state="done", settled_at=rec["at"], confirmed=item["confirmed"])
            if item["receipt"]:
                rec["receipt"] = item["receipt"]
            booked.append(rec)
        if booked and not dry_run:
            atomic_json(path_of(work), rows + booked)
    return {"work": str(work), "dry_run": dry_run, "booked": booked, "skipped": skipped,
            "amounts": _units(booked)}


# ------------------------------------------------------------------------------------------------ reading the journal
def _plan_records(work) -> list:
    """journal/spend.json as it is, or a FilmError: a ledger that cannot be read is not read as nothing spent."""
    p = Path(work) / FOLDER / "spend.json"
    if not p.exists():
        return []
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise FilmError(f"{p}: unreadable ({e}); not assuming nothing was spent") from None
    if not isinstance(rows, list) or not all(is_spend(r) for r in rows):
        raise FilmError(f"{p}: a record without its attempt, unit, state or amount; not assuming nothing was spent")
    return rows


def _attempts(work) -> dict:
    p = Path(work) / FOLDER / "attempts.json"
    if not p.exists():
        return {}
    try:
        jobs = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise FilmError(f"{p}: unreadable ({e})") from None
    if not isinstance(jobs, dict) or not all(is_attempt(k, v) for k, v in jobs.items()):
        raise FilmError(f"{p}: unreadable (a record without what an attempt has to have)")
    return jobs


def _receipt_jobs(work) -> dict:
    """{attempt id: the provider's job id} from the answers saved in journal/receipts/."""
    out = {}
    for p in sorted((Path(work) / FOLDER / "receipts").glob("*.json")):
        try:
            got = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(got, dict) and isinstance(got.get("source_job_id"), str) and got["source_job_id"].strip():
            out[p.stem] = got["source_job_id"].strip()
    return out


def _round(x: float) -> float:
    return round(x + 0.0, 6)


def _units(records) -> dict:
    out = {}
    for r in records:
        if _number(r.get("amount")):
            out[r["unit"]] = _round(out.get(r["unit"], 0) + r["amount"])
    return out


def _tally(records, *keys: str, state_of=lambda r: r.get("state")) -> list:
    """Rows of amounts by the given fields (and unit): how many records, what is confirmed, what is an estimate,
    what is set aside and not yet settled, and by state."""
    rows = {}
    for r in records:
        k = tuple(r.get(key) for key in keys) + (r["unit"],)
        row = rows.setdefault(k, {**{key: r.get(key) for key in keys}, "unit": r["unit"], "records": 0,
                                  "amount": 0.0, "confirmed": 0.0, "estimated": 0.0, "open": 0.0, "states": {}})
        amount = r["amount"] if _number(r.get("amount")) else 0.0
        row["records"] += 1
        row["amount"] = _round(row["amount"] + amount)
        part = "confirmed" if r.get("confirmed") else "estimated"
        row[part] = _round(row[part] + amount)
        state = state_of(r)
        if state in OPEN:
            row["open"] = _round(row["open"] + amount)
        row["states"][state] = row["states"].get(state, 0) + 1
        if r.get("price_unknown"):
            row["unpriced"] = row.get("unpriced", 0) + 1
    return sorted(rows.values(), key=lambda row: tuple(str(row.get(k) or "") for k in (*keys, "unit")))


def _made_elsewhere(work, jobs: dict, plan: list) -> list:
    """Takes imported for a request (a handoff) whose reported model is not their route's model and whose money is
    still on the route the attempt asked: perhaps made by another route, and booked on the wrong one."""
    money = {r["attempt_id"]: r for r in plan if not r.get("second_sending_of")}
    routes = catalog()
    out = []
    for aid, job in jobs.items():
        asset, spec = job.get("asset") or {}, job["route_spec"]
        model = asset.get("reported_model") if job["state"] == "succeeded" else None
        if job.get("execution") == "api" or not isinstance(model, str) or not model.strip() or job.get("made_by"):
            continue
        native, said = spec["native_model"].lower(), model.strip().lower()
        if said.startswith(native) or native.startswith(said):
            continue
        record = money.get(aid) or {}
        if record.get("made_by"):
            continue
        maybe = [r.name for r in routes.values() if r.capability == spec["capability"]
                 and (r.native_model.lower() == said or said.startswith(r.native_model.lower()))]
        out.append({"attempt_id": aid, "request_id": job["request"]["id"], "booked_on": record.get("route"),
                    "unit": record.get("unit"), "amount": record.get("amount"), "reported_model": model,
                    "maybe_made_by": maybe,
                    "next": (f"python -m studio.produce import FILM --job {aid} --file "
                             f"{Path(work) / asset['path']} --route {maybe[0] if maybe else 'ROUTE'} "
                             "[--charged AMOUNT]")})
    return out


def report(work) -> dict:
    """Everything the film in this work folder spent, booked or not (see the module notes). Reads only."""
    with reading_at(work):
        plan, services, jobs = _plan_records(work), read(work), _attempts(work)
        side = outside(work, services)
    seconds = [r for r in plan if r.get("second_sending_of")]
    moved = [r for r in plan if r.get("made_by")]
    out = {
        "work": str(work),
        "plan": {"file": f"{FOLDER}/spend.json", "records": len(plan),
                 "by_route": _tally(plan, "route"), "by_state": _tally(plan, "state"),
                 "second_sendings": [{"id": r["attempt_id"], "request_id": r.get("request_id"),
                                      "attempt_id": r["second_sending_of"], "route": r.get("route"),
                                      "unit": r["unit"], "amount": r["amount"], "confirmed": bool(r.get("confirmed")),
                                      "state": r.get("attempt_state")} for r in seconds],
                 "booked_on_maker": [{"attempt_id": r["attempt_id"], "request_id": r.get("request_id"),
                                      "route": r.get("route"), "unit": r["unit"], "amount": r["amount"],
                                      "confirmed": bool(r.get("confirmed")), "asked": r.get("booked_from")}
                                     for r in moved]},
        "services": {"file": f"{FOLDER}/{NAME}", "records": len(services), "by_kind": _tally(services, "kind"),
                     "by_route": _tally(services, "kind", "route"),
                     "open": [{k: r.get(k) for k in ("id", "kind", "route", "unit", "amount", "what", "receipt")}
                              for r in services if r["state"] == "reserved"]},
        "outside": {"records": len(side), "items": side, "by_unit": _units(side),
                    "unpriced": sum(1 for i in side if i["amount"] is None)},
        "made_elsewhere": _made_elsewhere(work, jobs, plan),
    }
    units = {}
    for where, records in (("booked", plan + services), ("outside", [i for i in side if i["amount"] is not None])):
        for r in records:
            row = units.setdefault(r["unit"], {"booked": 0.0, "confirmed": 0.0, "estimated": 0.0, "open": 0.0,
                                               "outside": 0.0, "all": 0.0})
            row[where] = _round(row[where] + r["amount"])
            row["all"] = _round(row["all"] + r["amount"])
            if where == "booked":
                part = "confirmed" if r.get("confirmed") else "estimated"
                row[part] = _round(row[part] + r["amount"])
                if r.get("state") in OPEN:
                    row["open"] = _round(row["open"] + r["amount"])
    usd = {k: _round(sum(units[u][k] for u in units if u in USD_UNITS))
           for k in ("booked", "confirmed", "estimated", "open", "outside", "all")}
    out["totals"] = {"by_unit": dict(sorted(units.items())), "usd": usd}
    return out


# ------------------------------------------------------------------------------------------------ bills
def read_bill(path) -> list:
    """The lines of a provider's bill (see the module notes): [{"line", "id", "amount", "date", "route", "model",
    "provider"}], in the file's order. A line that cannot be read refuses the whole bill: nothing is set from half
    of one."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise FilmError(f"{path}: cannot be read ({e.strerror or e})") from None
    numbered = [(n, line) for n, line in enumerate(text.splitlines(), start=1)
                if line.strip() and not line.lstrip().startswith("#")]
    if not numbered:
        raise FilmError(f"{path}: no header line (request_id,amount_usd,date)")
    rows = list(csv.reader(io.StringIO("\n".join(line for _, line in numbered))))
    header = [h.strip().lower() for h in rows[0]]
    column = {name: header.index(name) for name in header if name}
    ident = next((column[n] for n in ("request_id", "job_id") if n in column), None)
    if ident is None or "amount_usd" not in column or "date" not in column:
        raise FilmError(f"{path}: the header must name request_id (or job_id), amount_usd and date; it names "
                        f"{', '.join(h for h in header if h) or 'nothing'}")
    lines, bad = [], []
    for (n, _), row in zip(numbered[1:], rows[1:]):
        def cell(name, at=None):
            i = column.get(name) if at is None else at
            return row[i].strip() if i is not None and i < len(row) else ""
        raw, day = cell("amount_usd").lstrip("$").replace(",", ""), cell("date")
        try:
            amount = float(raw)
            if not _number(amount):
                raise ValueError
        except ValueError:
            bad.append(f"line {n}: amount_usd {cell('amount_usd')!r} is not a number of dollars, zero or more")
            continue
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day[:10]) or (len(day) > 10 and day[10] not in "T "):
                raise ValueError
            _date.fromisoformat(day[:10])
        except ValueError:
            bad.append(f"line {n}: date {day!r} is not YYYY-MM-DD")
            continue
        route, provider = cell("route"), cell("provider").lower()
        lines.append({"line": n, "id": cell("", ident), "amount": amount, "date": day[:10], "route": route or None,
                      "model": cell("model") or None,
                      "provider": provider or (route.split(":", 1)[0].lower() if ":" in route else None)})
    if bad:
        raise FilmError(f"{path}: nothing was set, the bill has lines that cannot be read:\n  " + "\n  ".join(bad[:20]))
    return lines


def _provider(record: dict) -> str | None:
    route = record.get("route")
    return route.split(":", 1)[0] if isinstance(route, str) and ":" in route else None


def reconcile(work, bill, *, provider: str | None = None, dry_run: bool = False) -> dict:
    """Put what a provider's bill charged on record as confirmed, line by line (see the module notes)."""
    if provider is not None and provider not in PROVIDERS:
        raise FilmError(f"--provider is one of {', '.join(PROVIDERS)}")
    lines = read_bill(bill)
    groups = {}
    for line in lines:
        if line["id"]:
            g = groups.setdefault(line["id"], {"id": line["id"], "amount": 0.0, "lines": [], "dates": [],
                                               "providers": set(), "routes": set()})
            g["amount"] = _round(g["amount"] + line["amount"])
            g["lines"].append(line["line"])
            g["dates"].append(line["date"])
            if line["provider"]:
                g["providers"].add(line["provider"])
            if line["route"] or line["model"]:
                g["routes"].add(line["route"] or line["model"])
    result = {"work": str(work), "bill": str(bill), "provider": provider, "dry_run": dry_run, "set": [],
              "already": [], "unmatched_lines": [], "not_set": [], "unmatched_records": []}
    result["unmatched_lines"] += [{"id": None, "amount": x["amount"], "lines": [x["line"]], "date": x["date"],
                                   "route": x["route"] or x["model"], "why": "the line names no request"}
                                  for x in lines if not x["id"]]
    with (reading_at(work) if dry_run else lock_at(work)):
        jobs, receipts = _attempts(work), _receipt_jobs(work)
        ledger = Ledger(Path(work) / FOLDER, types.SimpleNamespace(data={"budgets": {}, "budget_usd": None}))
        services = read(work)
        side = outside(work, services)
        plan = {r["attempt_id"]: r for r in ledger.records}
        booked = {r["id"]: r for r in services}
        index = {}

        def put(job_id, ref):
            if isinstance(job_id, str) and job_id.strip() and ref not in index.setdefault(job_id.strip(), []):
                index[job_id.strip()].append(ref)

        for aid, job in jobs.items():
            for known in (aid, (job.get("ticket") or {}).get("id"), (job.get("asset") or {}).get("source_job_id"),
                          receipts.get(aid)):
                put(known, ("plan", aid))
        for r in ledger.records:
            if r.get("second_sending_of"):
                put(r["attempt_id"], ("plan", r["attempt_id"]))
                put((r.get("job") or {}).get("id"), ("plan", r["attempt_id"]))
        for r in services:
            put(r["id"], ("service", r["id"]))
            put(r.get("receipt"), ("service", r["id"]))
        for item in side:
            put(item["receipt"], ("outside", item["key"]))

        def wanted(record) -> bool:
            return record["unit"] in USD_UNITS and (provider is None or (
                _provider(record) == provider and record["unit"] == f"{provider}_usd"))

        matched = set()
        for g in groups.values():
            refs = index.get(g["id"], [])
            shown = {"id": g["id"], "amount": g["amount"], "lines": g["lines"], "date": min(g["dates"]),
                     "route": ", ".join(sorted(g["routes"])) or None}     # as the bill names it, if it does
            if not refs:
                result["unmatched_lines"].append({**shown, "why": "no request or booking in the journal has this id"})
                continue
            if len(refs) > 1:
                result["not_set"].append({**shown, "why": "more than one record has this id: "
                                          + ", ".join(f"{kind} {key}" for kind, key in refs)})
                continue
            kind, key = refs[0]
            if kind == "outside":
                result["not_set"].append({**shown, "why": f"{RESTORED} names it, and it is not booked yet: run "
                                          "python -m studio.ledger adopt first"})
                continue
            record = plan.get(key) if kind == "plan" else booked.get(key)
            if record is None:
                result["not_set"].append({**shown, "why": f"attempt {key} has no money on record yet: open the "
                                          "journal once (python -m studio.produce status) and run this again"})
                continue
            matched.add((kind, key))
            where = {"kind": kind, "record": key, "route": record.get("route"), "unit": record["unit"],
                     "request_id": record.get("request_id") if kind == "plan" else record.get("request"),
                     "before": record["amount"], "was_confirmed": bool(record.get("confirmed"))}
            said = {provider} if provider else g["providers"]       # whose bill (--provider), else whose line
            if record["unit"] not in USD_UNITS:
                why = f"it is booked in {record['unit']}, not in dollars"
            elif said and said != {_provider(record)}:
                why = (f"it is booked under {record.get('route')} ({record['unit']}); the "
                       f"{'bill' if provider else 'line'} is {'/'.join(sorted(said))}'s")
                if kind == "plan":
                    why += (": if the take was made by another route, book it there (python -m studio.produce import "
                            f"FILM --job {key} --file FILE --route ROUTE)")
            elif said and record["unit"] != f"{_provider(record)}_usd":
                why = f"it is booked in {record['unit']}, which is not {_provider(record)}'s dollars"
            elif kind == "plan" and record.get("state") == "rejected":
                why = ("the journal says the provider refused it before anything was started; look at the "
                       f"provider's record, then: python -m studio.produce reconcile FILM --job {key} --charged AMOUNT")
            else:
                why = None
            if why:
                result["not_set"].append({**shown, **where, "why": why})
                continue
            if record.get("confirmed") and abs(record["amount"] - g["amount"]) < 5e-7:
                result["already"].append({**shown, **where})
                continue
            result["set"].append({**shown, **where, "after": g["amount"]})
            if dry_run:
                continue
            billed = {"file": os.path.basename(str(bill)), "date": min(g["dates"]), "lines": g["lines"],
                      "read_at": _now()}
            if kind == "plan":
                record["billed"] = billed
                ledger.charged(key, g["amount"])
            else:
                state = "done" if record["state"] == "reserved" else record["state"]
                settle(work, key, state=state, amount=g["amount"], confirmed=True, locked=True, billed=billed)
        for kind, records in (("plan", ledger.records), ("service", services)):
            for r in records:
                key = r["attempt_id"] if kind == "plan" else r["id"]
                if (kind, key) in matched or not wanted(r) or r.get("state") == "rejected" \
                        or (r.get("state") == "failed" and not r["amount"]):
                    continue
                ids = ([(jobs.get(key, {}).get("ticket") or {}).get("id"),
                        ((jobs.get(key) or {}).get("asset") or {}).get("source_job_id"), receipts.get(key),
                        (r.get("job") or {}).get("id")] if kind == "plan" else [r.get("receipt")])
                result["unmatched_records"].append({
                    "kind": kind, "record": key, "route": r.get("route"), "unit": r["unit"], "amount": r["amount"],
                    "confirmed": bool(r.get("confirmed")), "state": r.get("state"),
                    "request_id": r.get("request_id") if kind == "plan" else r.get("request"),
                    "job": next((i for i in ids if isinstance(i, str) and i), None)})
    total = _round(sum(x["amount"] for x in lines))
    result["totals"] = {"bill": total, "lines": len(lines),
                        "set": _round(sum(x["after"] for x in result["set"])),
                        "already": _round(sum(x["amount"] for x in result["already"])),
                        "unmatched": _round(sum(x["amount"] for x in result["unmatched_lines"])),
                        "not_set": _round(sum(x["amount"] for x in result["not_set"])),
                        "records_not_on_bill": len(result["unmatched_records"])}
    return result


# ------------------------------------------------------------------------------------------------ the command
def _work_of(film: str, work: str | None) -> Path:
    if work:
        return Path(work)
    from . import work_dir
    from .store import film_slug
    folder = Path(film)
    slug = film_slug(str(folder), folder.name) if folder.is_dir() else folder.name
    return work_dir(slug)


def _count(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _f(x) -> str:
    return f"{x:,.4f}" if _number(x) else "-"


def _print_report(r: dict, out=None):
    say = lambda s="": print(s, file=out or sys.stdout)    # noqa: E731
    say(f"Work folder: {r['work']}")
    p = r["plan"]
    say(f"\nRequests of the plan ({p['file']}): {_count(p['records'], 'record')}")
    if p["by_route"]:
        say(f"  {'route':38} {'unit':22} {'n':>4} {'confirmed':>12} {'estimated':>12} {'total':>12}  states")
        for row in p["by_route"]:
            states = ", ".join(f"{k} {v}" for k, v in sorted(row["states"].items()))
            say(f"  {str(row['route']):38} {row['unit']:22} {row['records']:>4} {_f(row['confirmed']):>12} "
                f"{_f(row['estimated']):>12} {_f(row['amount']):>12}  {states}"
                + (f"; {row['unpriced']} without a price" if row.get("unpriced") else ""))
    if p["second_sendings"]:
        say(f"  sent from two machines: {len(p['second_sendings'])} (each may be charged: produce reconcile --charged)")
    if p["booked_on_maker"]:
        say(f"  booked on the route that made the take, not the one asked: {len(p['booked_on_maker'])}")
        for m in p["booked_on_maker"]:
            asked = m.get("asked") or {}
            say(f"    {m['request_id']} {m['attempt_id'][:12]}: {m['route']} {_f(m['amount'])} {m['unit']} "
                f"(asked {asked.get('route')}, {_f(asked.get('amount'))} {asked.get('unit')})")
    s = r["services"]
    say(f"\nPaid calls outside the plan ({s['file']}): {_count(s['records'], 'record')}")
    if s["by_route"]:
        say(f"  {'kind':8} {'route':38} {'unit':14} {'n':>4} {'confirmed':>12} {'estimated':>12} {'total':>12}")
        for row in s["by_route"]:
            say(f"  {row['kind']:8} {str(row['route']):38} {row['unit']:14} {row['records']:>4} "
                f"{_f(row['confirmed']):>12} {_f(row['estimated']):>12} {_f(row['amount']):>12}")
    if s["open"]:
        say(f"  still open (reserved): {len(s['open'])}")
    o = r["outside"]
    say(f"\nOutside the journal (not booked): {o['records']}")
    for item in o["items"]:
        say(f"  {item['source']} {item['clip']}: {_f(item['amount'])} {item['unit']} ({item['route']})")
    if o["records"]:
        say("  book them: python -m studio.ledger adopt FILM")
    if r["made_elsewhere"]:
        say(f"\nImported takes whose reported model is not their route's: {len(r['made_elsewhere'])}")
        for m in r["made_elsewhere"]:
            say(f"  {m['request_id']} {m['attempt_id'][:12]}: booked on {m['booked_on']}, reported "
                f"{m['reported_model']}; {m['next']}")
    t = r["totals"]
    say(f"\nTotals\n  {'unit':22} {'booked':>12} {'confirmed':>12} {'estimated':>12} {'open':>12} {'outside':>12} "
        f"{'all':>12}")
    for unit, row in t["by_unit"].items():
        say(f"  {unit:22} " + " ".join(f"{_f(row[k]):>12}" for k in ("booked", "confirmed", "estimated", "open",
                                                                       "outside", "all")))
    say(f"  {'dollars':22} " + " ".join(f"{_f(t['usd'][k]):>12}" for k in ("booked", "confirmed", "estimated",
                                                                            "open", "outside", "all")))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m studio.ledger", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    for name, text in (("show", "everything the film spent, booked or not (reads only)"),
                       ("adopt", "book the paid calls side records name (clips/restored.json)"),
                       ("reconcile", "put a provider's bill on record as confirmed charges")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("film", help="the film's folder (films/x); its SLUG names the work folder")
        cmd.add_argument("--work", help="the work folder, if not $CINEMA_WORK/<SLUG>")
        if name == "show":
            cmd.add_argument("--json", action="store_true", help="as JSON")
        else:
            cmd.add_argument("--dry-run", action="store_true", help="say what it would do; write nothing")
        if name == "reconcile":
            cmd.add_argument("--bill", type=Path, required=True, help="the bill, as CSV (see the module notes)")
            cmd.add_argument("--provider", choices=PROVIDERS, help="only that provider's records")
    a = ap.parse_args(argv)
    try:
        work = _work_of(a.film, a.work)
        if a.command == "show":
            got = report(work)
            if a.json:
                print(json.dumps(got, ensure_ascii=False, indent=1, allow_nan=False))
            else:
                _print_report(got)
            return 0
        if a.command == "adopt":
            got = adopt(work, dry_run=a.dry_run)
            print(json.dumps(got, ensure_ascii=False, indent=1, allow_nan=False))
            return 0
        got = reconcile(work, a.bill, provider=a.provider, dry_run=a.dry_run)
        print(json.dumps(got, ensure_ascii=False, indent=1, allow_nan=False))
        left = len(got["unmatched_lines"]) + len(got["not_set"])
        if left:
            print(f"studio.ledger: {left} line(s) of the bill were not set (unmatched_lines, not_set say why)",
                  file=sys.stderr)
        return 1 if left else 0
    except (FilmError, OSError, ValueError) as e:
        print(f"studio.ledger: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
