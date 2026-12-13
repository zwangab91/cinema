"""Make a film's pictures, clips, voices and music with the models it chose (docs/MODELS.md).

    python -m studio.produce routes                       # every route the studio knows, with its limits and price evidence
    python -m studio.produce plan films/tianmu [--items]  # what the film asks of which route, and what that is expected to cost
    python -m studio.produce status films/tianmu          # where every request stands
    python -m studio.produce adopt films/tianmu           # take what the studio's own steps wrote as the answers to their requests
    python -m studio.produce prepare films/tianmu         # write the open requests to journal/requests.json
    python -m studio.produce run films/tianmu --only video:A05 [--max-new-jobs N] [--handoff]
    python -m studio.produce resume films/tianmu --job ATTEMPT
    python -m studio.produce import films/tianmu --job ATTEMPT --file FILE [--receipt FILE]
    python -m studio.produce reconcile films/tianmu --job ATTEMPT (--ticket FILE | --failed) [--charged AMOUNT]
    python -m studio.produce install films/tianmu --job ATTEMPT

plan needs nothing but the film script. Nothing is sent to a provider before the film's maker has said so in the
work folder's production.json, a price is known for the route and its unit has a budget; then ``run`` starts one
new request at a time unless told otherwise, asks after the jobs it already knows, and never sends a request twice.

--only takes request ids (video:A05), a line's or cue's takes (speech:u05, music:M3) or a whole job (image, video,
speech, music). --handoff writes the request out for a connected tool or a person instead of sending it.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import load_film
from . import plan as planning
from .journal import RECEIPT_FIELDS, Journal, Unusable, atomic_json, file_hash, inside, lock
from .plan import Plan, request_from
from .providers import Adapters, Failed, Rejected, Response
from .routes import CAPABILITIES, FilmError, Route, describe


class Engine:
    """Call with the film's journal locked. Asking after a job, importing and installing never send anything."""

    def __init__(self, plan: Plan, adapters=None):
        self.plan = plan
        self.journal = Journal(plan)
        self.adapters = adapters or Adapters(self.journal.work)

    # ---- which requests
    def select(self, only=None) -> set:
        ids = [r.id for r in self.plan.requests]
        if not only:
            return set(ids)
        out, unknown = set(), []
        for word in only:
            hits = [i for i in ids if i == word or planning._group(i) == word or i.split(":", 1)[0] == word]
            if not hits:
                unknown.append(word)
            out.update(hits)
        if unknown:
            raise FilmError(f"the film has no request {unknown}; ids look like video:A05, speech:u05, music:M3, "
                            f"or name a whole job: {', '.join(CAPABILITIES)}")
        return out

    def _row(self, request, state: dict) -> dict:
        """One request as the person sees it: where it stands and what would move it on."""
        route = self.plan.routes[request.route]
        row = {"request_id": request.id, "route": route.name, "state": state["state"]}
        for key in ("blocked_by", "detail", "attempt_id", "review_file", "refused", "in_place"):
            if key in state:
                row[key] = state[key]
        kind = state["state"]
        film = planning._film_arg(self.plan.film)
        if route.local:
            if state.get("refused"):
                row["next"] = (f"make it again ({self.plan.command(request, again=True)}), or take it as it is: "
                               f"python -m studio.produce adopt {film} --only {request.id} --force")
            elif kind == "found":
                row["next"] = f"python -m studio.produce adopt {film} --only {request.id}"
            elif kind == "missing":
                row["next"] = self.plan.command(request)
            elif kind in ("stale", "unfit"):
                row["next"] = self.plan.command(request, again=True) + f"   then: adopt --only {request.id}"
            elif kind == "changed":
                row["next"] = f"adopt --only {request.id} takes the file as it is now"
            elif kind == "lost":
                row["next"] = "bring the file back (studio.store pull) or make it again"
        else:
            if kind in ("missing", "stale", "rejected"):
                row["estimate"], row["unit"] = self.plan.price(request), route.unit
            elif kind == "unfit":
                row["next"] = f"a new take: PRODUCTION['takes'][{request.id!r}] = {request.take + 1}"
            elif kind in ("changed", "lost", "made"):
                row["next"] = f"python -m studio.produce install {film} --job {state.get('attempt_id') or self._owner(request.id)}"
            elif kind == "failed":
                row["next"] = f"a new take: PRODUCTION['takes'][{request.id!r}] = {request.take + 1}"
            elif kind == "outcome_unknown":
                attempt = state["attempt_id"]
                kept = self._kept(self.journal.jobs[attempt])
                row["next"] = f"python -m studio.produce reconcile {film} --job {attempt} (--ticket FILE | --failed)"
                if kept:    # an answer did come: what is usable in it can be taken by hand
                    row["kept_answer"] = kept.relative_to(self.journal.work).as_posix()
                    row["next"] = (f"take what is usable in the kept answer: python -m studio.produce import {film} "
                                   f"--job {attempt} --file FILE   or settle the attempt: {row['next']}")
            elif kind in ("waiting_for_asset", "review"):
                row["next"] = f"python -m studio.produce import {film} --job {state['attempt_id']} --file FILE --receipt FILE"
        return row

    def _owner(self, request_id):
        return (self.journal.slots.get(request_id) or {}).get("attempt_id", "ATTEMPT")

    def status(self, only=None) -> list:
        selected = self.select(only)
        _, states = self.journal.survey()
        return [self._row(r, states[r.id]) for r in self.plan.requests if r.id in selected]

    def adopt(self, only=None, *, force=False) -> list:
        """Take the files the studio's own steps wrote as the answers to their requests, as the film now stands."""
        selected = self.select(only)
        _, states = self.journal.survey(adopt=True, only=selected, force=force)
        return [self._row(r, states[r.id]) for r in self.plan.requests
                if r.id in selected and (states[r.id].get("adopted") or states[r.id].get("refused"))]

    def prepare(self) -> list:
        """Every open request with what it is made from and what it is expected to cost."""
        assets, states = self.journal.survey()
        pending = []
        for request in self.plan.requests:
            state = states[request.id]
            if state["state"] == "accepted":
                continue
            route = self.plan.routes[request.route]
            pending.append({"request": asdict(request), "capability": request.capability, "state": state["state"],
                            "fingerprint": state.get("fingerprint"), "execution": route.execution, "unit": route.unit,
                            "estimate": self.plan.price(request), "blocked_by": state.get("blocked_by", []),
                            "slot": self.plan.slots[request.id],
                            "references": [assets[x] for x in request.references if x in assets]})
        atomic_json(self.journal.root / "requests.json", {"film": self.plan.slug, "pending": pending})
        return pending

    # ---- results
    def _install(self, job) -> dict | None:
        _, states = self.journal.survey()
        now = states.get(job["request"]["id"], {}).get("fingerprint")
        return self.journal.install(job, now)

    def _receipt(self, job, receipt: dict):
        """A saved answer becomes the attempt's result - unless someone speaks in it, which a person has to see first."""
        if receipt.get("fingerprint") != job["id"]:
            raise FilmError("the receipt belongs to another request")
        path = inside(self.journal.work, receipt["path"])
        if not path.is_file() or file_hash(path) != receipt.get("sha256"):
            raise FilmError("the receipt's file is missing or is not the file it names")
        if job["state"] == "succeeded":
            return job["asset"]
        try:
            self.journal.check(request_from(job["request"]), path)
        except Unusable as e:
            # The provider answered and its file is kept, but the film cannot use it: only a new take asks again.
            self.journal.fail(job, str(e)[:300], receipt.get("amount"))
            return None
        if job["request"]["settings"].get("speech") and not receipt.get("synced_audio_hashes"):
            # A provider saying "done" is not a mouth that moves with the words: the clip waits to be looked at.
            job["review_file"] = receipt["path"]
            self.journal.waiting(job)
            self.journal.ledger.finish(job["id"], receipt.get("amount"), confirmed=receipt.get("confirmed", False),
                                       state="generated_review_pending")
            return None
        asset = self.journal.complete(
            job, path, reported_model=receipt.get("reported_model"), reported_revision=receipt.get("reported_revision"),
            source_job_id=receipt.get("source_job_id"), amount=receipt.get("amount"),
            confirmed=receipt.get("confirmed", False), synced_audio_hashes=receipt.get("synced_audio_hashes"),
            processing=receipt.get("processing"))
        self._install(job)
        return asset

    def _saved(self, job_id: str) -> Path:
        """Where a provider's answer to an attempt is written down once its file is saved (providers.save_output)."""
        return self.journal.root / "receipts" / f"{job_id}.json"

    def _kept(self, job) -> Path | None:
        """An answer to this attempt that arrived and could not be read, kept as it came (providers.keep)."""
        if job.get("execution") != "api":
            return None
        path = self.adapters.answer_file(request_from(job["request"]), Route(**job["route_spec"]), job)
        return path if path.is_file() else None

    def _took(self, job, output: dict):
        """What a provider answered: its job goes on record to be asked after, or its saved result is taken in."""
        if output.get("ticket"):
            self.journal.submitted(job, output["ticket"])
        else:
            self._receipt(job, output["receipt"])

    def _report(self, job) -> dict:
        row = {"attempt_id": job["id"], "request_id": job["request"]["id"], "route": job["request"]["route"],
               "state": job["state"]}
        if job.get("review_file") and job["state"] == "waiting_for_asset":
            row.update(state="review", review_file=job["review_file"])
        if job.get("error"):
            row["error"] = job["error"]
        if job["state"] == "succeeded":
            record = self.journal.slots.get(job["request"]["id"]) or {}
            row["file"] = record["path"] if record.get("attempt_id") == job["id"] else None
            row["original"] = job["asset"]["path"]
        return row

    def resume(self, job_id: str) -> dict:
        """Ask after a job that was sent, or finish taking in an answer that was already saved."""
        job = self.journal.jobs.get(job_id)
        if not job:
            raise FilmError(f"no attempt {job_id!r} in this film's journal")
        if job["state"] == "succeeded":
            self._install(job)
        elif job.get("review_file") or job["state"] in ("failed", "rejected"):
            pass    # waiting to be looked at and imported, or over
        elif self._saved(job_id).exists():
            # The provider's answer was saved, but the command ended before it was taken in: that is done now.
            self._receipt(job, json.loads(self._saved(job_id).read_text()))
        elif job["state"] in ("submitting", "outcome_unknown"):
            kept = self._kept(job)
            if not kept:
                raise FilmError(f"{job['request']['id']}: whether the request arrived is not known; look at the "
                                f"provider's own record of it, then: reconcile --job {job_id} (--ticket FILE | --failed)")
            # An answer did arrive and could not be read then. It is read again, as the studio reads such answers
            # now; nothing is sent.
            try:
                output = self.adapters.read(request_from(job["request"]), Route(**job["route_spec"]), job,
                                            Response(200, {}, kept.read_bytes()))
            except Exception as e:
                why = str(e) if isinstance(e, FilmError) else f"{type(e).__name__}: {e}"
                raise FilmError(f"{job['request']['id']}: the answer that came still cannot be read ({why[:180]}); it "
                                f"is kept as {kept.relative_to(self.journal.work).as_posix()}") from None
            self._took(job, output)
        elif job["state"] == "running" and job.get("execution") == "api":
            # A job a connected tool started is collected through that tool, then imported: never asked for here.
            request, route = request_from(job["request"]), Route(**job["route_spec"])
            try:
                receipt = self.adapters.collect(request, route, job)
            except Failed as e:
                self.journal.fail(job, str(e)[:300])
                receipt = None
            if receipt:
                self._receipt(job, receipt)
        return self._report(job)

    # ---- sending
    def run(self, only=None, *, max_new_jobs=1, handoff=False) -> list:
        selected = self.select(only)
        if type(max_new_jobs) is not int or max_new_jobs < 0:
            raise FilmError("--max-new-jobs must be a whole number, zero or more")
        assets, states = self.journal.survey()
        if self.plan.data["execution_mode"] == "unattended":
            needs = sorted({r.route for r in self.plan.requests if r.id in selected
                            and states[r.id]["state"] != "accepted"
                            and (handoff or self.plan.routes[r.route].execution != "api")})
            if needs:
                raise FilmError(f"unattended: these routes need a person, a connected tool or one of the studio's own "
                                f"steps, and their results are not in yet: {needs}. Nothing was sent")
        result, started, fresh = [], 0, True
        for request in self.plan.requests:
            if request.id not in selected:
                continue
            if not fresh:
                assets, states = self.journal.survey()
                fresh = True
            state, route = states[request.id], self.plan.routes[request.route]
            row = self._row(request, state)
            kind = state["state"]
            if kind == "accepted":
                row["state"] = "cached"
            elif route.local or kind in ("blocked", "unfit", "changed", "lost", "failed"):
                pass    # not this command's to move: the row says what would
            elif kind == "outcome_unknown" and not self._saved(state["attempt_id"]).exists() \
                    and not self._kept(self.journal.jobs[state["attempt_id"]]):
                pass    # nor this: only the provider's own record can settle it (reconcile)
            elif kind == "made":
                self.journal.install(self.journal.jobs[state["attempt_id"]], state["fingerprint"])
                row, fresh = {"request_id": request.id, "route": route.name, "state": "cached", "installed": True}, False
            elif "attempt_id" in state:
                try:
                    row = self.resume(state["attempt_id"])
                except FilmError as e:      # this job could not be asked after just now; the others still can
                    row["error"] = str(e)[:300]
                fresh = False
            elif started >= max_new_jobs:
                row["state"] = "ready"
            else:
                row = self._start(request, route, assets, handoff)
                started, fresh = started + 1, False
            result.append(row)
        self.prepare()
        return result

    def _start(self, request, route, assets, handoff) -> dict:
        """One new attempt: its intent and its price on record, then built, then sent or written out - once."""
        execution = "agent" if handoff or route.execution == "agent" else "api"
        self.journal.approved()
        if execution == "api":
            self.adapters.check_access(route)
        job = self.journal.begin(request, assets, execution=execution)
        try:
            if execution == "agent":
                return self._hand_off(request, route, job)
            built = self.adapters.build(request, route, job)
        except Exception as e:
            # Nothing has left this machine: the attempt is withdrawn and what was set aside for it released.
            self.journal.rejected(job, f"not sent: {e}"[:300])
            raise
        try:
            output = self.adapters.send(request, route, job, built)
        except Rejected as e:
            self.journal.rejected(job, str(e)[:300])
            raise
        except Exception as e:
            # Sent, and no clear answer: intent and the money set aside stay on record, and nothing is sent again.
            self.journal.uncertain(job, f"{type(e).__name__}: {e}"[:300])
            raise
        # From here on the provider has answered; a result it returned is already saved with its receipt, and is
        # taken in from there by the next run or resume if this command ends before it is.
        self._took(job, output)
        return self._report(job)

    def _hand_off(self, request, route, job) -> dict:
        """Write the request out for a connected tool or a person. Nothing is sent from here."""
        film = planning._film_arg(self.plan.film)
        spoken = {key: job["inputs"][key]["sha256"] for key in request.references if key.startswith("part:")}
        receipt = {"reported_model": None, "reported_revision": None, "source_job_id": None, "amount": None,
                   "confirmed": False}
        if spoken:      # to be filled in only once the clip has been looked at against the recording
            receipt["synced_audio_hashes"] = spoken
        payload = {
            "attempt_id": job["id"], "request": job["request"], "route": asdict(route), "execution": "agent",
            "slot": self.plan.slots[request.id], "references": job["inputs"],
            "receipt_fields": list(RECEIPT_FIELDS), "receipt": receipt,
            "import": f"python -m studio.produce import {film} --job {job['id']} --file FILE --receipt RECEIPT.json",
            "note": "Make exactly this request with the route's own tool: its prompt, its references in order, its "
                    "settings. Import the file the tool returned. Report a model name or revision only if the tool "
                    "reported one; an amount is confirmed only if it is what was actually charged. Where someone "
                    "speaks, look at the clip against the recording before importing it."}
        prepared = self.adapters.prepare(request, route, job)
        if prepared:
            payload["provider_request"] = prepared
        target = self.journal.root / "handoffs" / f"{job['id']}.json"
        atomic_json(target, payload)
        self.journal.waiting(job)
        return {"request_id": request.id, "route": route.name, "state": "waiting_for_asset",
                "attempt_id": job["id"], "handoff": str(target)}

    def import_asset(self, job_id: str, source, metadata=None) -> dict:
        """Take a file that a connected tool or a person made for an exported request."""
        job = self.journal.jobs.get(job_id)
        if not job:
            raise FilmError(f"no attempt {job_id!r}: a file is imported for a request that was exported (run --handoff)")
        if job["state"] not in ("waiting_for_asset", "running", "outcome_unknown", "succeeded"):
            raise FilmError(f"{job['request']['id']}: this attempt {job['state']}; a file for it needs a new take")
        metadata = dict(metadata or {})
        if set(metadata) - set(RECEIPT_FIELDS):
            raise FilmError(f"the receipt has fields the studio does not know: {sorted(set(metadata) - set(RECEIPT_FIELDS))}")
        if "confirmed" in metadata and type(metadata["confirmed"]) is not bool:
            raise FilmError("confirmed must be true or false")
        if metadata.get("amount") is not None:
            planning.number(metadata["amount"], "the receipt's amount")
        elif metadata.get("confirmed"):
            raise FilmError("a confirmed charge needs the amount that was charged")
        for key in ("reported_model", "reported_revision", "source_job_id"):
            if metadata.get(key) is not None and (not isinstance(metadata[key], str) or not metadata[key].strip()):
                raise FilmError(f"{key} must be text, or left out when the tool did not report it")
        source_job_id = metadata.get("source_job_id")
        if source_job_id:
            if job.get("ticket") and job["ticket"]["id"] != source_job_id:
                raise FilmError("the receipt names another job than the one on record for this attempt")
            job["ticket"] = job.get("ticket") or {"provider": job["request"]["route"].split(":")[0], "id": source_job_id}
            self.journal.save()
        self.journal.complete(job, Path(source), **metadata)
        self._install(job)
        self.prepare()
        return self._report(job)

    def reconcile(self, job_id: str, *, ticket=None, failed=False, amount=None) -> dict:
        """Settle an attempt whose outcome the studio does not know, from the provider's own record."""
        job = self.journal.jobs.get(job_id)
        if not job or job["state"] in ("succeeded", "rejected"):
            raise FilmError("only an unsettled attempt can be reconciled")
        if bool(ticket) == bool(failed):
            raise FilmError("say which: the provider's job (--ticket FILE) or that it failed (--failed)")
        if amount is not None:
            planning.number(amount, "the charged amount")
        if ticket:
            if not isinstance(ticket, dict) or ticket.get("provider") != job["request"]["route"].split(":")[0]:
                raise FilmError("the ticket is for another provider than the request's route")
            self.journal.submitted(job, ticket)
        else:
            self.journal.fail(job, job.get("error") or "reconciled as failed")
        if amount is not None:      # what the provider's own record says was charged
            self.journal.ledger.finish(job_id, amount, confirmed=True, state="failed" if failed else "submitted")
        return self._report(job)

    def install(self, job_id: str) -> dict:
        """Put a finished attempt's file (back) in its place in the work folder."""
        job = self.journal.jobs.get(job_id)
        if not job:
            raise FilmError(f"no attempt {job_id!r} in this film's journal")
        if self._install(job) is None:
            raise FilmError(f"{job['request']['id']}: the film no longer asks for exactly this; its file stays in "
                            f"{job['asset']['path'] if job.get('asset') else 'the journal'}")
        return self._report(job)


def summary(rows: list) -> dict:
    counts = {}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    return counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m studio.produce", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("routes", help="every route, its limits and its price evidence (no network)")
    for name, text in (("plan", "what the film asks of which route, and the expected cost (no network)"),
                       ("status", "where every request stands"),
                       ("adopt", "take the files the studio's own steps wrote as accepted"),
                       ("prepare", "write the open requests to journal/requests.json"),
                       ("run", "ask after known jobs; start at most --max-new-jobs new requests"),
                       ("resume", "ask after one job"), ("import", "take a file made for an exported request"),
                       ("reconcile", "settle an attempt whose outcome is not known"),
                       ("install", "put a finished attempt's file (back) in its place")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("film")
        if name == "plan":
            cmd.add_argument("--items", action="store_true", help="list every request")
        if name in ("status", "adopt", "run"):
            cmd.add_argument("--only", nargs="*", help="request ids, a line's or cue's takes, or a whole job")
        if name == "status":
            cmd.add_argument("--all", action="store_true", help="list accepted requests too")
        if name == "adopt":
            cmd.add_argument("--force", action="store_true", help="also where the studio's own records speak against it")
        if name == "run":
            cmd.add_argument("--max-new-jobs", type=int, default=1)
            cmd.add_argument("--handoff", action="store_true", help="write requests out for a connected tool instead of sending them")
        if name in ("resume", "import", "reconcile", "install"):
            cmd.add_argument("--job", required=True, help="the attempt's id")
        if name == "import":
            cmd.add_argument("--file", type=Path, required=True)
            cmd.add_argument("--receipt", type=Path)
        if name == "reconcile":
            cmd.add_argument("--ticket", type=Path)
            cmd.add_argument("--failed", action="store_true")
            cmd.add_argument("--charged", type=float)
    a = ap.parse_args(argv)
    try:
        if a.command == "routes":
            out = describe()
        else:
            plan = planning.build(load_film(a.film))
            if a.command == "plan":
                out = plan.estimate(items=a.items)
            else:
                with lock(plan.slug):
                    engine = Engine(plan)
                    if a.command == "status":
                        rows = engine.status(a.only)
                        out = {"film": plan.slug, "summary": summary(rows), "notes": plan.notes,
                               "requests": rows if a.all else [r for r in rows if r["state"] != "accepted"]}
                    elif a.command == "adopt":
                        rows = engine.adopt(a.only, force=a.force)
                        out = {"film": plan.slug, "adopted": sum(r["state"] in ("accepted", "unfit") for r in rows),
                               "requests": [r for r in rows if r["state"] != "accepted"]}
                    elif a.command == "prepare":
                        pending = engine.prepare()
                        out = {"film": plan.slug, "pending": len(pending), "file": str(engine.journal.root / "requests.json")}
                    elif a.command == "run":
                        rows = engine.run(a.only, max_new_jobs=a.max_new_jobs, handoff=a.handoff)
                        out = {"film": plan.slug, "summary": summary(rows), "spent": engine.journal.ledger.totals(),
                               "requests": [r for r in rows if r["state"] != "cached"]}
                    elif a.command == "resume":
                        out = engine.resume(a.job)
                    elif a.command == "import":
                        out = engine.import_asset(a.job, a.file, json.loads(a.receipt.read_text()) if a.receipt else None)
                    elif a.command == "reconcile":
                        out = engine.reconcile(a.job, ticket=json.loads(a.ticket.read_text()) if a.ticket else None,
                                               failed=a.failed, amount=a.charged)
                    else:
                        out = engine.install(a.job)
        print(json.dumps(out, ensure_ascii=False, indent=1, allow_nan=False))
        return 0
    except (FilmError, OSError, ValueError) as e:
        print(f"studio.produce: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
