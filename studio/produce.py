"""Make a film's pictures, clips, voices and music with the models it chose (docs/MODELS.md).

    python -m studio.produce routes                       # every route the studio knows, with its limits and price evidence
    python -m studio.produce plan films/tianmu [--items]  # what the film asks of which route, and what that is expected to cost
    python -m studio.produce status films/tianmu          # where every request stands
    python -m studio.produce adopt films/tianmu           # take what the studio's own steps wrote as the answers to their requests
    python -m studio.produce prepare films/tianmu         # write the open requests to journal/requests.json
    python -m studio.produce run films/tianmu --only video:A05 [--max-new-jobs N] [--handoff]
    python -m studio.produce resume films/tianmu --job ATTEMPT
    python -m studio.produce import films/tianmu --job ATTEMPT --file FILE [--receipt FILE] [--route NAME] [--charged AMOUNT]
    python -m studio.produce reconcile films/tianmu --job ATTEMPT [--ticket FILE | --failed] [--charged AMOUNT]
    python -m studio.produce install films/tianmu --job ATTEMPT
    python -m studio.produce drive films/tianmu --only video [--max-new-jobs N] [--every 20] [--rounds 200] [--gate N] [--look]

plan needs nothing but the film script. Nothing is sent to a provider before the film's maker has said so in the
work folder's production.json, a price is known for the route and its unit has a budget; then ``run`` starts one
new request at a time unless told otherwise, asks after the jobs it already knows, takes in an answer that is on
this machine already, and never sends a request twice.

reconcile puts on record what the provider's own pages show of an attempt: its job (--ticket, a JSON file; the job
is asked after from then on), that it failed or was never started (--failed), and what it was charged (--charged,
alone or with either; also for an attempt that has its result, and for a second sending listed under
sent_from_two_machines). import takes a file for any attempt that was started, one settled as failed included.
import --route names the route that really made the take, where that is not the attempt's (an Omni take imported
over a Seedance attempt): the attempt's money is booked on that route, in its unit, at --charged (or the receipt's
amount) or else at that route's price for the take, and the attempt says which route made it. Imported again with
the same file, only the booking changes. --charged is what the provider's own record shows, as for reconcile.
The whole film's spending, its other paid calls and its provider bills: python -m studio.ledger.

--only takes request ids (video:A05), a line's or cue's takes (speech:u05, music:M3) or a whole job (image, video,
speech, music). --handoff writes the request out for a connected tool or a person instead of sending it.

drive repeats run (every --every seconds, at most --rounds times) until no chosen row is running, ready, missing or
blocked without an error, locking the journal for each run only; with --gate N it gates each clip a run puts in
place into review round N (python -m studio.review). It ends with 0 when nothing is open and no row has an error.

One request that cannot be moved on does not stop a run: what went wrong is in its row, under "error", and the
others go on. The command ends with 0 when no row has an error, with 1 when one has, with 2 when it was refused or
could not go on (said in plain words on stderr), and with 3 for a fault of the studio's own (a traceback, with any
key taken out).
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from dataclasses import asdict
from pathlib import Path

from . import load_film
from . import plan as planning
from .journal import (RECEIPT_FIELDS, Journal, Unusable, Unwritable, atomic_json, file_hash, inside, is_receipt, lock,
                      second_hint, settle_hint)
from .plan import MAX_TAKE, Plan, prompt_as_sent, request_from
from .providers import Adapters, Failed, NotSent, Rejected, Response, scrub
from .routes import CAPABILITIES, FilmError, Route, describe, resolve


class Engine:
    """Call with the film's journal locked. Asking after a job, importing and installing never send anything."""

    def __init__(self, plan: Plan, adapters=None):
        self.plan = plan
        self.journal = Journal(plan)
        self.adapters = adapters or Adapters(self.journal.work)
        self.stray_errors = {}      # what went wrong asking after an attempt no row of the film shows (run)

    def _say(self, error) -> str:
        """An error as a row or the journal holds it: in few words, and without a key in it."""
        text = str(error) if isinstance(error, (FilmError, str)) else f"{type(error).__name__}: {error}"
        return self.adapters.clean(text)[:300]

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
        earlier = self.journal.unsettled(request.id, besides=state.get("attempt_id") or state.get("fingerprint"))
        if earlier:     # at an earlier form of this request: still open, and what was set aside for them still held
            row["earlier_attempts"] = [{"attempt_id": j["id"], "state": self._shown(j), "next": self._settles(j)}
                                       for j in earlier]
        second = self.journal.second_sendings(request.id)
        if second:      # it left two machines: a sending no attempt's record follows is still open
            row["second_sendings"] = [self._second(record) for record in second]
        if route.local:
            if state.get("unchecked"):      # not looked at: nothing is said of the file
                row["next"] = f"python -m studio.produce adopt {film} --only {request.id}"
            elif state.get("unreadable"):   # not the media the request makes: taking it as it is would not help
                row["next"] = f"make it again ({self.plan.command(request, again=True)})"
            elif state.get("refused"):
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
                refused = self.journal.jobs.get(state.get("fingerprint") or "")
                if kind == "rejected" and refused and refused.get("error"):
                    row["last_error"] = refused["error"]    # why it was not started; ``run`` sends it again
            elif kind == "unfit":
                row["next"] = self._new_take(request)
            elif kind in ("changed", "lost", "made"):
                row["next"] = f"python -m studio.produce install {film} --job {state.get('attempt_id') or self._owner(request.id)}"
            elif state.get("attempt_id") in self.journal.jobs:
                self._explain(row, self.journal.jobs[state["attempt_id"]])
        return row

    def _owner(self, request_id):
        return (self.journal.slots.get(request_id) or {}).get("attempt_id", "ATTEMPT")

    @staticmethod
    def _new_take(request) -> str:
        if request.take >= MAX_TAKE:
            return (f"this was take {request.take}, the last there is: to ask again, change the request itself "
                    "(its prompt, or what it is made from)")
        return f"a new take: PRODUCTION['takes'][{request.id!r}] = {request.take + 1}"

    def _explain(self, row: dict, job: dict) -> dict:
        """Add to an attempt's row what would move it on, where that is not this command's to do."""
        film, ident, state = planning._film_arg(self.plan.film), job["id"], job["state"]
        if state in ("submitting", "outcome_unknown"):
            if job.get("execution") == "api":
                row["next"] = f"python -m studio.produce reconcile {film} --job {ident} (--ticket FILE | --failed)"
            else:
                row["next"] = settle_hint(job)
            kept = self._kept(job)
            if self._saved(ident).exists():     # the answer is here already: nothing of the provider's is needed
                row["next"] = self._settles(job)
            elif kept:  # an answer did come: what is usable in it can be taken by hand
                row["kept_answer"] = kept.relative_to(self.journal.work).as_posix()
                row["next"] = (f"take what is usable in the kept answer: python -m studio.produce import {film} "
                               f"--job {ident} --file FILE   or settle the attempt: {row['next']}")
        elif state == "waiting_for_asset":
            row["next"] = f"python -m studio.produce import {film} --job {ident} --file FILE --receipt FILE"
        elif state == "failed":
            row["next"] = (f"{self._new_take(request_from(job['request']))}; or, if this attempt's own file can "
                           f"still be had (from the provider's pages, or journal/media), take it without asking "
                           f"again: python -m studio.produce import {film} --job {ident} --file FILE")
        return row

    def _settles(self, job: dict) -> str:
        """What settles an open attempt: what is on this machine already, before the provider's own record."""
        film, ident = planning._film_arg(self.plan.film), job["id"]
        if job.get("execution") == "api" and not job.get("review_file"):
            if self._saved(ident).exists():
                return (f"its answer is saved on this machine; it is taken in, and nothing is sent, by: "
                        f"python -m studio.produce resume {film} --job {ident}")
            kept = self._kept(job)
            if kept:
                return (f"an answer did come and is kept as {kept.relative_to(self.journal.work).as_posix()}: read "
                        f"it again (python -m studio.produce resume {film} --job {ident}), take what is usable in "
                        f"it by hand (import --job {ident} --file FILE), or give the attempt up "
                        f"(reconcile --job {ident} --failed)")
        return settle_hint(job)

    def _after_error(self, job: dict) -> str:
        """What to do about an attempt that could not be moved on just now."""
        film, ident = planning._film_arg(self.plan.film), job["id"]
        if job["state"] == "succeeded":
            return (f"its result is in ({job['asset']['path']}) and only has to be put in place: run the command "
                    f"again, or python -m studio.produce install {film} --job {ident}. Nothing is sent again")
        if job["state"] == "failed":
            return self._explain({}, job)["next"]
        if self._saved(ident).exists():
            return (f"its result is saved, and is taken in when the command is run again "
                    f"(python -m studio.produce resume {film} --job {ident}); nothing is sent again")
        if job["state"] == "running" and job.get("execution") == "api":
            return (f"ask again later (python -m studio.produce resume {film} --job {ident}); or, from the "
                    f"provider's own record, take the result by hand (import --job {ident} --file FILE) or settle "
                    f"the attempt as failed (reconcile --job {ident} --failed)")
        return self._settles(job)

    @staticmethod
    def _shown(job: dict) -> str:
        """An attempt's state as a request's row words it (journal.survey)."""
        if job["state"] == "waiting_for_asset" and job.get("review_file"):
            return "review"
        return {"succeeded": "made", "submitting": "outcome_unknown"}.get(job["state"], job["state"])

    def _strays(self, states: dict) -> list:
        """Open attempts that no row of the film shows: at an earlier form of a request (its prompt, or what it
        is made from, has changed since), or at a request the film no longer makes."""
        shown = {state.get("attempt_id") for state in states.values()}
        return [job for job in self.journal.unsettled() if job["id"] not in shown]

    def strays(self) -> list:
        """Those attempts as rows. They may still be charged, and what was set aside for them is still held."""
        _, states = self.journal.survey()
        rows = []
        for job in self._strays(states):
            row = {"attempt_id": job["id"], "request_id": job["request"]["id"], "route": job["request"]["route"],
                   "state": self._shown(job),
                   "why": "an attempt at an earlier form of this request" if job["request"]["id"] in self.plan.slots
                   else "the film no longer makes this request", "next": self._settles(job)}
            if job.get("error"):
                row["last_error"] = job["error"]
            if job["id"] in self.stray_errors:
                row["error"] = self.stray_errors[job["id"]]
            rows.append(row)
        return rows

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

    def _saved_answer(self, job_id: str) -> dict | None:
        """The saved answer to an attempt, if there is one. One that cannot be read is said so, not guessed at."""
        path = self._saved(job_id)
        if not path.exists():
            return None
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            receipt = None
        if not is_receipt(job_id, receipt):
            raise FilmError(f"{path.relative_to(self.journal.work).as_posix()}: unreadable (not the record of an "
                            f"answer saved for this attempt). The file it named may still be in journal/media: it "
                            f"can be taken by hand (import --job {job_id} --file FILE). Nothing is sent again")
        return receipt

    def _in_hand(self, job: dict) -> bool:
        """Whether the attempt's result is on this machine, saved whole, and only waits to be taken in."""
        try:
            receipt = self._saved_answer(job["id"])
            path = inside(self.journal.work, receipt["path"]) if receipt else None
            return bool(path) and path.is_file() and file_hash(path) == receipt["sha256"]
        except FilmError:
            return False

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
               "state": "outcome_unknown" if job["state"] == "submitting" else job["state"]}
        if job.get("review_file") and job["state"] == "waiting_for_asset":
            row.update(state="review", review_file=job["review_file"])
        if job.get("error"):
            row["error"] = job["error"]
        if job["state"] == "succeeded":
            record = self.journal.slots.get(job["request"]["id"]) or {}
            row["file"] = record["path"] if record.get("attempt_id") == job["id"] else None
            row["original"] = job["asset"]["path"]
        return self._explain(row, job)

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
            self._receipt(job, self._saved_answer(job_id))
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
                self.journal.fail(job, self._say(e))
                receipt = None
            except (FilmError, OSError):
                raise       # not known just now, or the disk: the job stays as it is and is asked after again
            except Exception as e:
                raise FilmError(f"{request.id}: the provider's answer about the job could not be read "
                                f"({self._say(e)[:160]}); the job stays as it is, nothing is sent again") from None
            if receipt:
                self._receipt(job, receipt)
        return self._report(job)

    # ---- sending
    def _unattended(self, selected: set, states: dict, handoff: bool):
        """With nobody there, nothing is paid for that a person would then have to finish."""
        if self.plan.data["execution_mode"] != "unattended":
            return
        waiting = [r for r in self.plan.requests if r.id in selected and states[r.id]["state"] != "accepted"]
        needs = sorted({r.route for r in waiting if handoff or self.plan.routes[r.route].execution != "api"})
        if needs:
            raise FilmError(f"unattended: these routes need a person, a connected tool or one of the studio's own "
                            f"steps, and their results are not in yet: {needs}. Nothing was sent")
        spoken = sorted(r.id for r in waiting if r.settings.get("speech"))
        if spoken:
            raise FilmError(f"unattended: someone speaks in {spoken}. Such a clip is looked at against the "
                            "recording before it is taken, and that needs a person. Nothing was sent")

    def run(self, only=None, *, max_new_jobs=1, handoff=False) -> list:
        """Ask after the jobs the journal knows, take in what is ready, and let at most ``max_new_jobs`` new
        requests leave this machine.

        One request that cannot be moved on does not stop the others: what went wrong is in its row ("error").
        Only the disk failing, or the command being stopped, ends a run early."""
        selected = self.select(only)
        if type(max_new_jobs) is not int or max_new_jobs < 0:
            raise FilmError("--max-new-jobs must be a whole number, zero or more")
        assets, states = self.journal.survey()
        self._unattended(selected, states, handoff)
        # Attempts no row shows are asked after first: what they came to is known before anything new is started.
        self.stray_errors = {}
        for job in self._strays(states):
            # ... and an answer that is on this machine already (saved, or kept unread) is taken in: nothing is sent
            waits = job["state"] == "running" or self._saved(job["id"]).exists() or self._kept(job) is not None
            if waits and job.get("execution") == "api" and not job.get("review_file") \
                    and (not only or job["request"]["id"] in selected):
                try:
                    self.resume(job["id"])
                except OSError:
                    raise
                except Exception as e:
                    self.stray_errors[job["id"]] = self._say(e)
        rows, started, stale = {}, 0, True

        def step(request, again: bool):
            nonlocal assets, states, started, stale
            if stale:
                assets, states = self.journal.survey()
                stale = False
            state, route = states[request.id], self.plan.routes[request.route]
            row, kind = self._row(request, state), state["state"]
            job = self.journal.jobs.get(state.get("attempt_id") or "")
            try:
                if kind == "accepted":
                    row["state"] = "cached"
                elif route.local or kind in ("blocked", "unfit", "changed", "lost", "failed"):
                    pass    # not this command's to move: the row says what would
                elif kind == "outcome_unknown" and not self._saved(job["id"]).exists() and not self._kept(job):
                    pass    # nor this: only the provider's own record can settle it (reconcile)
                elif kind == "made":
                    stale = True
                    self.journal.install(job, state["fingerprint"])
                    row = {"request_id": request.id, "route": route.name, "state": "cached", "installed": True}
                elif job:
                    stale = True
                    row = self.resume(job["id"])
                elif row.get("earlier_attempts"):
                    row.update(state="held", detail="an earlier attempt at this request is still open and may "
                               "still be charged; nothing new is started for it until that one is settled")
                elif row.get("second_sendings"):
                    row.update(state="held", detail="this request left two machines, and the sending this journal "
                               "does not follow is still open: it may still be charged, and may still end in the "
                               "result. Nothing new is started for it until that one is settled")
                elif started >= max_new_jobs:
                    row["state"] = "ready"
                elif kind == "rejected" and not again and self.journal.jobs[state["fingerprint"]].get("refused_by_provider"):
                    return None     # sent before and refused: its turn comes after the requests not yet tried
                else:
                    stale = True
                    row, left = self._start(request, route, assets, handoff)
                    started += left
            except OSError:
                raise
            except Exception as e:      # this one could not be moved on just now; the others still can
                stale = True
                row["error"] = self._say(e)
                if job and (self._shown(job) != row["state"] or "next" not in row):
                    # the row says where the attempt stands now - which may be further than where it stood
                    row.update(state=self._shown(job), next=self._after_error(job))
            return row

        order = [r for r in self.plan.requests if r.id in selected]
        for request in order:
            rows[request.id] = step(request, False)
        for request in order:
            if rows[request.id] is None:
                rows[request.id] = step(request, True)
        self.prepare()
        return [rows[r.id] for r in order]

    def _start(self, request, route, assets, handoff) -> tuple:
        """One new attempt: its intent and its price on record, then built, then sent or written out - once.

        Returns the attempt's row, and whether the request left this machine. What stops a request before it is on
        record (no approval, no budget, no key, an earlier attempt still open) raises, and has changed nothing."""
        execution = "agent" if handoff or route.execution == "agent" else "api"
        self.journal.approved()
        if execution == "api":
            self.adapters.check_access(route)
        job = self.journal.begin(request, assets, execution=execution)
        try:
            if execution == "agent":
                return self._hand_off(request, route, job), True
            built = self.adapters.build(request, route, job)
        except BaseException as e:
            # Nothing has left this machine: the attempt is withdrawn and what was set aside for it released.
            self.journal.rejected(job, self._say(f"not sent: {self._say(e)}"))
            if isinstance(e, OSError) or not isinstance(e, Exception):
                raise
            return self._report(job), False
        try:
            output = self.adapters.send(request, route, job, built)
        except Rejected as e:
            sent = not isinstance(e, NotSent)
            self.journal.rejected(job, self._say(e), sent=sent)
            return self._report(job), sent
        except BaseException as e:
            # Sent, and no clear answer: intent and the money set aside stay on record, and nothing is sent again.
            self.journal.uncertain(job, self._say(e))
            if isinstance(e, OSError) or not isinstance(e, Exception):
                raise
            return self._report(job), True
        # From here on the provider has answered; a result it returned is already saved with its receipt, and is
        # taken in from there by the next run or resume if this command ends before it is.
        try:
            self._took(job, output)
        except OSError:
            raise
        except Exception as e:
            row = self._report(job)
            row.update(error=self._say(e), next=self._after_error(job))
            return row, True
        return self._report(job), True

    def _hand_off(self, request, route, job) -> dict:
        """Write the request out for a connected tool or a person. Nothing is sent from here."""
        film = planning._film_arg(self.plan.film)
        spoken = {key: job["inputs"][key]["sha256"] for key in request.references if key.startswith("part:")}
        receipt = {"reported_model": None, "reported_revision": None, "source_job_id": None, "amount": None,
                   "confirmed": False}
        if spoken:      # to be filled in only once the clip has been looked at against the recording
            receipt["synced_audio_hashes"] = spoken
        payload = {
            "attempt_id": job["id"], "request": job["request"], "prompt": prompt_as_sent(request, route),
            "route": asdict(route), "execution": "agent",
            "slot": self.plan.slots[request.id], "references": job["inputs"],
            "receipt_fields": list(RECEIPT_FIELDS), "receipt": receipt,
            "import": f"python -m studio.produce import {film} --job {job['id']} --file FILE --receipt RECEIPT.json",
            "note": "Make exactly this request with the route's own tool: the words under \"prompt\" (the "
                    "request's prompt as it is to be sent), its references in order, its settings. Import the file "
                    "the tool returned. Report a model name or revision only if the tool reported one; an amount "
                    "is confirmed only if it is what was actually charged. Where someone speaks, look at the clip "
                    "against the recording before importing it."}
        prepared = self.adapters.prepare(request, route, job)
        if prepared:
            payload["provider_request"] = prepared
        target = self.journal.root / "handoffs" / f"{job['id']}.json"
        atomic_json(target, payload)
        self.journal.waiting(job)
        return {"request_id": request.id, "route": route.name, "state": "waiting_for_asset",
                "attempt_id": job["id"], "handoff": str(target)}

    def import_asset(self, job_id: str, source, metadata=None, *, route: str | None = None, charged=None) -> dict:
        """Take a file that a connected tool or a person made for an exported request.

        route: the take was made by another route than the attempt's (an Omni take imported over a Seedance
        attempt). The attempt's money is booked on that route, in its unit, at what it was charged (``charged``,
        or the receipt's amount, which is then that route's) or else at that route's price for the take; the
        attempt's record says which route made it (journal.Journal.book_on). Imported again (the same file) with
        route, only the booking changes. charged: what the provider's own record shows the take was charged,
        as reconcile --charged."""
        job = self.journal.jobs.get(job_id)
        if not job:
            raise FilmError(f"no attempt {job_id!r}: a file is imported for a request that was exported (run --handoff)")
        maker = None
        if route is not None:
            capability = job["request"]["id"].split(":", 1)[0]
            maker = self.plan.routes.get(route) or resolve(route, capability)
            if maker.capability != capability:
                raise FilmError(f"{route} makes {maker.capability}, not {capability}")
            if maker.name == job["request"]["route"] and not job.get("made_by"):
                maker = None    # the route the attempt asked: booked as it is
        if job["state"] == "rejected":
            raise FilmError(f"{job['request']['id']}: this attempt was refused before anything was started, so there "
                            "is no file of it to take; `run` sends the request again")
        if metadata is not None and not isinstance(metadata, dict):
            raise FilmError("the receipt must be one JSON object, like the \"receipt\" of the exported request")
        metadata = dict(metadata or {})
        if set(metadata) - set(RECEIPT_FIELDS):
            raise FilmError(f"the receipt has fields the studio does not know: {sorted(set(metadata) - set(RECEIPT_FIELDS))}")
        if "confirmed" in metadata and type(metadata["confirmed"]) is not bool:
            raise FilmError("confirmed must be true or false")
        if metadata.get("amount") is not None:
            planning.number(metadata["amount"], "the receipt's amount")
        elif metadata.get("confirmed"):
            raise FilmError("a confirmed charge needs the amount that was charged")
        if charged is not None:
            planning.number(charged, "the charged amount")
            if metadata.get("amount") not in (None, charged):
                raise FilmError("give the charge once: the receipt's amount and --charged differ")
        for key in ("reported_model", "reported_revision", "source_job_id"):
            if metadata.get(key) is not None and (not isinstance(metadata[key], str) or not metadata[key].strip()):
                raise FilmError(f"{key} must be text, or left out when the tool did not report it")
            if metadata.get(key) is not None and self.adapters.clean(metadata[key]) != metadata[key]:
                # written to the journal as it is given - and the journal is saved with the film
                raise FilmError(f"the receipt's {key} holds an API key, or a piece of one (eight characters in a row "
                                "of what GEMINI_API_KEY or FAL_KEY is set to). No key is put on record: take it out "
                                "of the receipt. Nothing was taken")
        source_job_id = metadata.get("source_job_id")
        if source_job_id and job.get("ticket") and job["ticket"].get("id") != source_job_id:
            raise FilmError("the receipt names another job than the one on record for this attempt")
        amount, confirmed = metadata.get("amount"), metadata.get("confirmed", False)
        if charged is not None:
            amount, confirmed = charged, True
        if maker is not None:   # the receipt's amount is the maker's, in its unit: it is booked there, not here
            if amount is None and maker.estimate() is None:
                raise FilmError(f"{maker.name}: no price is known for it; give what the take was charged "
                                "(--charged AMOUNT, or the receipt's amount). Nothing was taken")
            metadata = {k: v for k, v in metadata.items() if k not in ("amount", "confirmed")}
        self.journal.complete(job, Path(source), **metadata)
        if source_job_id and not job.get("ticket"):
            # on record only now that its file is: a file that was refused leaves nothing of its receipt behind
            made_on = (maker.name if maker else job["request"]["route"]).split(":")[0]
            self.journal.note(job, ticket={"provider": made_on, "id": source_job_id})
        if maker is not None:
            self.journal.book_on(job, maker, amount, confirmed=bool(confirmed and amount is not None))
        elif charged is not None:
            self.journal.ledger.charged(job_id, charged)
        self._install(job)
        self.prepare()
        return self._report(job)

    def sent_twice(self) -> list:
        """Sendings of a request that are not the one its attempt's record follows: the request left two machines
        (journal.merge). Each may be charged, and stays in the budget until what it came to is put on record."""
        return [self._second(record) for record in self.journal.ledger.records
                if record.get("second_sending_of") and not record.get("confirmed")]

    @staticmethod
    def _second(record: dict) -> dict:
        """A sending no attempt's record follows, as the person sees it."""
        return {"id": record["attempt_id"], "request_id": record.get("request_id"),
                "attempt_id": record["second_sending_of"], "job": (record.get("job") or {}).get("id"),
                "state": record.get("attempt_state"), "unit": record["unit"], "set_aside": record["amount"],
                "next": second_hint(record)}

    def reconcile(self, job_id: str, *, ticket=None, failed=False, amount=None) -> dict:
        """Settle an attempt from the provider's own record: its job, that it failed, or what it was charged."""
        if ticket is not None and failed:
            raise FilmError("say which: the provider's job (--ticket FILE) or that it failed (--failed), not both")
        if ticket is None and not failed and amount is None:
            raise FilmError("say what the provider's own record shows: the job (--ticket FILE), that it failed "
                            "(--failed), or what was charged (--charged AMOUNT)")
        if amount is not None:
            planning.number(amount, "the charged amount")
        job = self.journal.jobs.get(job_id)
        if not job:
            record = self.journal.ledger.record_for(job_id)
            if not record or not record.get("second_sending_of"):
                raise FilmError(f"no attempt {job_id!r} in this film's journal")
            if ticket is not None or failed:
                raise FilmError("this is a second sending of a request that left two machines: its attempt's record "
                                "follows the other one. Only what it was charged can be put on record (--charged AMOUNT)")
            self.journal.ledger.charged(job_id, amount)
            return {"id": job_id, "request_id": record.get("request_id"), "attempt_id": record["second_sending_of"],
                    "state": record.get("attempt_state"), "unit": record["unit"], "charged": record["amount"]}
        rid = job["request"]["id"]
        if job["state"] == "rejected":
            raise FilmError(f"{rid}: this attempt was refused before anything was started: nothing is owed for it, "
                            "and `run` sends the request again")
        if job["state"] == "succeeded" and (ticket is not None or failed):
            raise FilmError(f"{rid}: this attempt has its result. Only what it was charged can still be put right "
                            f"(reconcile --job {job_id} --charged AMOUNT)")
        if ticket is not None:
            if job.get("execution") != "api":
                # Nothing here could ask after a job a connected tool started: its file is what settles it.
                raise FilmError(f"{rid}: this request was written out for a connected tool or a person. Its file is "
                                f"imported (import --job {job_id} --file FILE --receipt FILE), and the tool's own "
                                "job id goes in that receipt as source_job_id")
            if job["state"] not in ("submitting", "outcome_unknown", "failed"):
                raise FilmError(f"{rid}: this attempt is {job['state'].replace('_', ' ')}, with its job on record "
                                f"already: ask after it (resume --job {job_id})")
            named = self.adapters.check_ticket(request_from(job["request"]), Route(**job["route_spec"]), ticket)
            known = (job.get("ticket") or {}).get("id")
            if known and known != named["id"]:
                # a job named by hand is this sending's own job, found again - never a second one in its place
                raise FilmError(f"{rid}: this attempt's job is on record already ({known}); another job would be "
                                "another request. To ask after the one on record again, name it")
            self.journal.submitted(job, named)
        elif failed:
            if job["state"] != "failed" and not job.get("review_file") and self._in_hand(job):
                # Its answer is on this machine, whole. That is not an attempt whose outcome nobody knows.
                raise FilmError(f"{rid}: this attempt's result is saved on this machine and only waits to be taken "
                                f"in: python -m studio.produce resume {planning._film_arg(self.plan.film)} --job "
                                f"{job_id}. If the film cannot use it, that says so and settles the attempt")
            self.journal.fail(job, job.get("error") or "reconciled as failed")
        if amount is not None:      # what the provider's own record says was charged
            self.journal.ledger.charged(job_id, amount)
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


OPEN = ("running", "ready", "missing", "blocked")    # what drive waits on, in a row without an error (drive.sh's list)


def drive(film_path, only=None, *, max_new_jobs=1, every=20.0, rounds=200, gate=None, look=False, log_file=None,
          sleep=None, say=None) -> dict:
    """``run`` again and again until no chosen request is open (running, ready, missing or blocked, without an
    error): what Tianmu's drive.sh did. The film is loaded again for each run, and the journal is locked for each run
    only, so that other commands (a gate, a status) get in between; a run that finds it held waits for the next. With
    gate=N, each clip a run puts in place is gated into review round N (studio.review: studio.qc, and with look a
    model watching it, booked). Every run's line goes to the log (default <work>/notes/logs/drive-<time>.txt, kept with
    the notes). -> the last run's report."""
    import contextlib
    import time
    from . import review, work_dir
    if gate is None and look:
        raise FilmError("--look goes with --gate N: the model watches the clips gated into round N")
    if type(rounds) is not int or rounds < 1 or every < 0:
        raise FilmError("--rounds is a whole number from 1, --every a number of seconds")
    sleep = sleep or time.sleep
    film = load_film(film_path)
    work = work_dir(film.SLUG)
    log_path = Path(log_file) if log_file else \
        work / "notes" / "logs" / f"drive-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def line(text):
        stamp = time.strftime("%H:%M:%S", time.gmtime())
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"{stamp} {text}\n")
        (say or (lambda t: print(t, file=sys.stderr, flush=True)))(f"[drive] {text}")

    def clip_mark(sid):
        p = work / "clips" / f"{sid}.mp4"
        return (p.stat().st_size, p.stat().st_mtime_ns) if p.is_file() else None

    line(f"drive {film_path} --only {' '.join(only or []) or '(all)'} --max-new-jobs {max_new_jobs}"
         + (f" --gate {gate}" + (" --look" if look else "") if gate is not None else ""))
    seen = {p.stem: clip_mark(p.stem) for p in (work / "clips").glob("*.mp4")}    # clips there before: not new
    out = {"film": None, "rounds": 0, "open": [], "errors": [], "gated": {}, "log": str(log_path)}
    for k in range(1, rounds + 1):
        film = load_film(film_path) if k > 1 else film
        plan = planning.build(film)
        out.update(film=plan.slug, rounds=k)
        with contextlib.ExitStack() as held:
            try:
                held.enter_context(lock(plan.slug))
            except FilmError:
                line(f"round {k}: another command is working on the journal; waiting")
                sleep(every)
                continue
            engine = Engine(plan)
            rows = engine.run(only, max_new_jobs=max_new_jobs)
            spent = engine.journal.ledger.totals()
        open_rows = [r["request_id"] for r in rows if r["state"] in OPEN and not r.get("error")]
        out.update(open=open_rows, errors=[{"request_id": r["request_id"], "error": r["error"]}
                                           for r in rows if r.get("error")], summary=summary(rows), spent=spent)
        line(f"round {k}: open {len(open_rows)}  {summary(rows)}  spent {spent}")
        if gate is not None:
            shots = [r["request_id"].split(":", 1)[1] for r in rows if r["request_id"].startswith("video:")]
            new = [sid for sid in shots if clip_mark(sid) is not None and clip_mark(sid) != seen.get(sid)]
            if new:
                for sid, rec in review.gate(film, work, gate, new, with_look=look, log=line).items():
                    seen[sid] = clip_mark(sid)
                    out["gated"][sid] = rec["result"]
        if not open_rows:
            break
        if k < rounds:
            sleep(every)
    line(f"drive done after {out['rounds']} runs: open {len(out['open'])}, errors {len(out['errors'])}")
    return out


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
                       ("reconcile", "settle an attempt from the provider's own record: its job, a failure, a charge"),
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
            cmd.add_argument("--route", help="the route that made the take, if not the attempt's: its money is booked there")
            cmd.add_argument("--charged", type=float, help="what the provider's record shows the take was charged")
        if name == "reconcile":
            cmd.add_argument("--ticket", type=Path, help="the provider's job, as JSON: it is asked after from now on")
            cmd.add_argument("--failed", action="store_true", help="the provider's record shows it failed, or no such job")
            cmd.add_argument("--charged", type=float, help="what the provider's record shows was charged, in the route's unit")
    cmd = sub.add_parser("drive", help="run again and again until no chosen request is open; gate each new clip")
    cmd.add_argument("film")
    cmd.add_argument("--only", nargs="*", help="request ids, a line's or cue's takes, or a whole job")
    cmd.add_argument("--max-new-jobs", type=int, default=1, help="new requests each run may start")
    cmd.add_argument("--every", type=float, default=20.0, help="seconds between runs")
    cmd.add_argument("--rounds", type=int, default=200, help="at most this many runs")
    cmd.add_argument("--gate", type=int, metavar="N", help="gate each clip a run puts in place into review round N")
    cmd.add_argument("--look", action="store_true", help="with --gate: a model watches each clip too (paid, booked)")
    cmd.add_argument("--log", type=Path, help="the drive's log (default: <work>/notes/logs/drive-<time>.txt)")
    a = ap.parse_args(argv)
    if a.command == "drive":    # a block of its own: drive locks the journal for each run only
        try:
            out = drive(a.film, a.only, max_new_jobs=a.max_new_jobs, every=a.every, rounds=a.rounds, gate=a.gate,
                        look=a.look, log_file=a.log)
        except Unwritable:
            print(scrub(traceback.format_exc()), file=sys.stderr)
            return 3
        except (FilmError, OSError, ValueError) as e:
            print(scrub(f"studio.produce: {e}"), file=sys.stderr)
            return 2
        print(json.dumps(out, ensure_ascii=False, indent=1, allow_nan=False))
        return 0 if not out["open"] and not out["errors"] else 1
    troubled = []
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
                        strays, twice = engine.strays(), engine.sent_twice()
                        if strays:
                            out["open_attempts_not_shown_above"] = strays
                        if twice:
                            out["sent_from_two_machines"] = twice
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
                        strays, twice = engine.strays(), engine.sent_twice()
                        if strays:
                            out["open_attempts_not_shown_above"] = strays
                        if twice:
                            out["sent_from_two_machines"] = twice
                        troubled = [r["request_id"] for r in rows + strays if r.get("error")]
                    elif a.command == "resume":
                        out = engine.resume(a.job)
                    elif a.command == "import":
                        out = engine.import_asset(a.job, a.file, json.loads(a.receipt.read_text()) if a.receipt else None,
                                                  route=a.route, charged=a.charged)
                    elif a.command == "reconcile":
                        ticket = json.loads(a.ticket.read_text()) if a.ticket else None
                        if a.ticket and not isinstance(ticket, dict):
                            raise FilmError("--ticket: the file has to hold the provider's job as one JSON object")
                        out = engine.reconcile(a.job, ticket=ticket, failed=a.failed, amount=a.charged)
                    else:
                        out = engine.install(a.job)
        print(json.dumps(out, ensure_ascii=False, indent=1, allow_nan=False))
        if troubled:
            print(f"studio.produce: {len(troubled)} request(s) could not be moved on ({', '.join(troubled[:6])}"
                  f"{' ...' if len(troubled) > 6 else ''}); each row says why under \"error\"", file=sys.stderr)
            return 1
        return 0
    except Unwritable:      # a fault of the studio's own, met before it reached the journal
        print(scrub(traceback.format_exc()), file=sys.stderr)
        return 3
    except (FilmError, OSError, ValueError) as e:
        print(scrub(f"studio.produce: {e}"), file=sys.stderr)
        return 2
    except Exception:       # a fault of the studio's own: said in full, but never with a key in it
        print(scrub(traceback.format_exc()), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
