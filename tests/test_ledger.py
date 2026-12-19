"""studio.ledger: one ledger of a film's spending, offline (studio/ledger.py; produce import --route; journal).

    python -m unittest tests.test_ledger

Nothing leaves the machine: the film is tests/demo_film.py in a work folder of its own (tests.test_models.Studio),
the takes made elsewhere are clips and pictures made here, and a provider's bill is a CSV file written by the test.
"""
from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio import journal as journaling  # noqa: E402
from studio import ledger, restore  # noqa: E402
from studio.journal import Journal, file_hash, lock  # noqa: E402
from studio.routes import FilmError  # noqa: E402
from tests import test_models as tm  # noqa: E402
from tests.test_models import QUOTE, Studio, clip, picture  # noqa: E402

OMNI, REFERENCE, FLUX = "gemini:gemini-omni-1.2-flash", "fal:seedance-2.5-reference", "fal:flux-3.1"


def setUpModule():
    """test_models removes the media it made once its own tests are done; run after it in one process, make them
    again."""
    if not Path(tm._made.name).is_dir():
        tm._made = tempfile.TemporaryDirectory()
    for name, path in list(tm._cache.items()):
        if not Path(path).exists():
            del tm._cache[name]


def restored_note(sid, sha, *, request_id, seconds, earlier=None) -> dict:
    """A note as studio.restore writes one in clips/restored.json."""
    note = {"replaced": f"clips/old/{sid}.1.mp4", "replaced_sha256": "1" * 64, "sha256": sha,
            "endpoint": restore.ENDPOINT, "model": restore.MODEL, "upscale_factor": 1, "request_id": request_id,
            "frames": int(seconds * 24), "seconds": seconds, "price_usd": round(seconds * restore.PRICE_PER_SECOND, 4)}
    if earlier:
        note["earlier_clip"] = earlier
    return note


class Base(Studio):
    def show(self) -> dict:
        return ledger.report(self.work)

    def services(self) -> list:
        return ledger.read(self.work)

    def cli(self, *argv):
        """python -m studio.ledger ...: (exit code, what it printed, what it said on stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ledger.main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()


# ------------------------------------------------------------------------------------------------ side records
class SideRecords(Base):
    def setUp(self):
        super().setUp()
        earlier = restored_note("C04", "c" * 64, request_id="req-c1", seconds=5.0)
        self.put(ledger.RESTORED, json.dumps({
            "A07": restored_note("A07", "a" * 64, request_id="req-a", seconds=6.0),
            "C04": restored_note("C04", "d" * 64, request_id="req-c2", seconds=5.5, earlier=earlier)}, indent=1))

    def test_money_outside_the_journal_is_shown_then_booked_once(self):
        seen = self.show()
        self.assertEqual(seen["outside"]["records"], 3)     # C04 was restored twice: both calls were paid for
        self.assertEqual(seen["outside"]["by_unit"], {"fal_usd": 0.33})
        self.assertEqual(seen["totals"]["by_unit"]["fal_usd"]["outside"], 0.33)
        self.assertEqual(seen["totals"]["usd"], {"booked": 0, "confirmed": 0, "estimated": 0, "open": 0,
                                                 "outside": 0.33, "all": 0.33})
        self.assertEqual({(i["clip"], i["receipt"]) for i in seen["outside"]["items"]},
                         {("A07", "req-a"), ("C04", "req-c2"), ("C04", "req-c1")})

        dry = ledger.adopt(self.work, dry_run=True)
        self.assertEqual(len(dry["booked"]), 3)
        self.assertFalse(ledger.path_of(self.work).exists())

        done = ledger.adopt(self.work)
        self.assertEqual((len(done["booked"]), done["amounts"]), (3, {"fal_usd": 0.33}))
        rows = self.services()
        self.assertEqual({(r["kind"], r["route"], r["unit"], r["state"], r["estimate"], r["confirmed"]) for r in rows},
                         {("finish", restore.ROUTE, "fal_usd", "done", True, False)})
        a07 = next(r for r in rows if r["clip"] == "A07")
        self.assertEqual((a07["amount"], a07["receipt"], a07["request"], a07["key"], a07["source"]),
                         (0.12, "req-a", "video:A07", ledger.restore_key("A07", "a" * 64), ledger.RESTORED))
        self.assertEqual(ledger.adopt(self.work)["booked"], [])       # a second run books nothing
        self.assertEqual(len(self.services()), 3)
        seen = self.show()
        self.assertEqual(seen["outside"]["records"], 0)
        self.assertEqual(seen["totals"]["usd"]["booked"], 0.33)
        self.assertEqual(seen["totals"]["usd"]["estimated"], 0.33)
        [finish] = seen["services"]["by_kind"]
        self.assertEqual((finish["kind"], finish["records"], finish["amount"]), ("finish", 3, 0.33))

    def test_a_restore_booked_by_studio_restore_is_not_booked_again(self):
        # booked by the restorer itself, as it now does: known by fal's request id ...
        ledger.settle(self.work, ledger.book(self.work, kind="finish", route=restore.ROUTE, unit="fal_usd",
                                             amount=0.12, what="A07")["id"], receipt="req-a")
        # ... or by its key, without the request id
        ledger.settle(self.work, ledger.book(self.work, kind="finish", route=restore.ROUTE, unit="fal_usd",
                                             amount=0.11, what="C04")["id"],
                      key=ledger.restore_key("C04", "d" * 64))
        self.assertEqual([i["receipt"] for i in ledger.outside(self.work)], ["req-c1"])
        self.assertEqual([r["receipt"] for r in ledger.adopt(self.work)["booked"]], ["req-c1"])

    def test_a_note_without_a_price_is_left_and_said(self):
        note = restored_note("B05", "b" * 64, request_id="req-b", seconds=4.0)
        del note["price_usd"], note["seconds"]
        self.put(ledger.RESTORED, json.dumps({"B05": note}))
        self.assertIsNone(self.show()["outside"]["items"][0]["amount"])
        got = ledger.adopt(self.work)
        self.assertEqual((got["booked"], [s["clip"] for s in got["skipped"]]), ([], ["B05"]))

    def test_an_unreadable_side_record_is_not_read_as_nothing(self):
        self.put(ledger.RESTORED, "{ not json")
        with self.assertRaises(FilmError):
            self.show()
        with self.assertRaises(FilmError):
            ledger.adopt(self.work)

    def test_the_command_line(self):
        code, out, err = self.cli("show", self.film_dir)        # the work folder from the film's SLUG
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Outside the journal (not booked): 3", out)
        self.assertIn("python -m studio.ledger adopt", out)
        code, out, _ = self.cli("show", self.film_dir, "--work", self.work, "--json")
        self.assertEqual((code, json.loads(out)["outside"]["records"]), (0, 3))
        code, out, _ = self.cli("adopt", self.film_dir, "--dry-run")
        self.assertEqual((code, len(json.loads(out)["booked"]), ledger.path_of(self.work).exists()), (0, 3, False))
        code, out, _ = self.cli("adopt", self.film_dir)
        self.assertEqual((code, len(json.loads(out)["booked"]), len(self.services())), (0, 3, 3))
        self.put("journal/services.json", "[{}]")
        code, out, err = self.cli("show", self.film_dir)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("not assuming nothing was spent", err)


# ------------------------------------------------------------------------------------------------ imports
class Imported(Base):
    """A speaking clip handed off on the Seedance reference route, and made by Omni (Tianmu's P07 and P08)."""

    def setUp(self):
        super().setUp()
        self.choose(overrides={"video:A03": REFERENCE})
        self.allow(budgets={"fal_usd": 50}, prices={REFERENCE: {"per_second": 0.5, **QUOTE}})
        self.local()
        row = self.run_("video:A03", handoff=True)["video:A03"]
        self.assertEqual(row["state"], "waiting_for_asset")
        self.attempt = row["attempt_id"]
        self.asked = self.spend()["video:A03"]
        self.recording = {"part:libai_intro": file_hash(self.work / "voice/parts/libai_intro.wav")}
        self.take = self.put("incoming/omni.mp4", clip(7, (1280, 720), 24, sound=True))

    def imported(self, receipt=None, **kw):
        return self.do("import_asset", self.attempt, self.take,
                       {"synced_audio_hashes": self.recording, **(receipt or {})}, **kw)

    def seconds(self) -> float:
        return self.saved("attempts.json")[self.attempt]["asset"]["media"]["duration"]

    def test_a_take_is_booked_on_the_route_that_made_it(self):
        self.assertEqual((self.asked["route"], self.asked["unit"], self.asked["state"]), (REFERENCE, "fal_usd", "reserved"))
        done = self.imported({"reported_model": "gemini-omni-1.2-flash", "source_job_id": "omni-1"}, route=OMNI)
        self.assertEqual((done["state"], done["file"]), ("succeeded", "clips/A03.mp4"))
        spent = self.spend()["video:A03"]
        price = round(0.069504 * self.seconds(), 6)
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"], spent["state"]),
                         (OMNI, "gemini_usd", price, False, "accepted"))
        self.assertEqual(spent["booked_from"], {"route": REFERENCE, "unit": "fal_usd", "amount": self.asked["amount"],
                                                "confirmed": False})
        self.assertEqual((spent["made_by"]["route"], spent["made_by"]["reported_model"], spent["made_by"]["source_job_id"]),
                         (OMNI, "gemini-omni-1.2-flash", "omni-1"))
        job = self.saved("attempts.json")[self.attempt]
        self.assertEqual((job["made_by"]["route"], job["made_by"]["unit"], job["made_by"]["estimate"]),
                         (OMNI, "gemini_usd", price))
        self.assertEqual(job["request"]["route"], REFERENCE)        # what was asked stays what was asked
        self.assertEqual(job["ticket"], {"provider": "gemini", "id": "omni-1"})
        self.assertEqual(self.engine().journal.ledger.totals(), {"gemini_usd": price})     # nothing left on fal
        seen = self.show()
        [moved] = seen["plan"]["booked_on_maker"]
        self.assertEqual((moved["route"], moved["asked"]["route"]), (OMNI, REFERENCE))
        self.assertEqual(seen["made_elsewhere"], [])
        self.assertEqual(self.http.calls, [])

        # the bill comes: imported again, the same file, with what it was charged
        self.imported(route=OMNI, charged=0.49)
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["unit"], spent["amount"], spent["confirmed"], spent["price_is_estimate"]),
                         ("gemini_usd", 0.49, True, False))
        self.assertEqual(spent["booked_from"]["route"], REFERENCE)
        self.imported(route=OMNI)                   # an estimate does not replace what was read off
        self.assertEqual((self.spend()["video:A03"]["amount"], self.spend()["video:A03"]["confirmed"]), (0.49, True))

        # booked on the route it asked again: back to that route's estimate, and nothing of the move is left
        self.imported(route=REFERENCE)
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"]),
                         (REFERENCE, "fal_usd", self.asked["amount"], False))
        self.assertNotIn("made_by", spent)
        self.assertNotIn("booked_from", spent)
        self.assertNotIn("made_by", self.saved("attempts.json")[self.attempt])

    def test_the_receipts_amount_is_the_makers(self):
        self.imported({"amount": 0.5, "confirmed": True}, route=OMNI)
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["unit"], spent["amount"], spent["confirmed"]), ("gemini_usd", 0.5, True))
        self.assertEqual(spent["booked_from"]["amount"], self.asked["amount"])

    def test_without_a_route_nothing_changes_from_before(self):
        self.imported({"amount": 3.5})
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"]), (REFERENCE, "fal_usd", 3.5, False))
        self.assertNotIn("made_by", spent)
        self.imported(route=REFERENCE)              # its own route, named: the same
        self.assertEqual(self.spend()["video:A03"], spent)
        self.imported(charged=3.25)                 # what the provider's record shows, as reconcile --charged
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["unit"], spent["amount"], spent["confirmed"]), ("fal_usd", 3.25, True))

    def test_what_is_refused(self):
        before = (self.saved("attempts.json"), self.saved("spend.json"))
        for receipt, kw, needle in (
                (None, {"route": "fal:flux-3.1"}, "is not a registered video route"),       # makes pictures
                (None, {"route": "gemini:no-such-model"}, "is not a registered video route"),
                ({"amount": 0.4}, {"route": OMNI, "charged": 0.5}, "give the charge once"),
                (None, {"route": OMNI, "charged": -1}, "charged amount")):
            with self.subTest(needle=needle):
                with self.assertRaises(FilmError) as caught:
                    self.imported(receipt, **kw)
                self.assertIn(needle, str(caught.exception))
                self.assertEqual((self.saved("attempts.json"), self.saved("spend.json")), before)

    def test_a_maker_without_a_price_needs_the_charge(self):
        # Runway's Seedance has no price in the catalog: a take booked on it says what it was charged
        before = (self.saved("attempts.json"), self.saved("spend.json"))
        with self.assertRaises(FilmError) as caught:
            self.imported(route="runway:seedance-2.5")
        self.assertIn("runway:seedance-2.5: no price is known for it", str(caught.exception))
        self.assertEqual((self.saved("attempts.json"), self.saved("spend.json")), before)     # nothing was taken
        self.imported(route="runway:seedance-2.5", charged=84)
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"]),
                         ("runway:seedance-2.5", "runway_credits", 84, True))
        with lock(self.film.SLUG):                  # nor does the journal price it by itself
            journal = Journal(self.plan())
            unpriced = dataclasses.replace(journal.plan.routes[REFERENCE], name="fal:unpriced", per_second=None)
            with self.assertRaises(FilmError) as caught:
                journal.book_on(journal.jobs[self.attempt], unpriced, None)
            self.assertIn("no price is known for fal:unpriced", str(caught.exception))

    def test_money_lost_from_spend_json_comes_back_on_the_maker(self):
        self.imported(route=OMNI)
        price = self.spend()["video:A03"]["amount"]
        self.put("journal/spend.json", json.dumps([r for r in self.saved("spend.json") if r["attempt_id"] != self.attempt]))
        with lock(self.film.SLUG):
            Journal(self.plan())                    # opening the journal puts it right from the attempt's record
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["restored"]), (OMNI, "gemini_usd", price, True))

    def test_a_charge_in_another_unit_is_not_carried_into_the_makers(self):
        before = {name: (self.work / "journal" / name).read_text() for name in ("attempts.json", "spend.json", "accepted.json")}
        self.imported(route=OMNI)
        moved = self.spend()["video:A03"]
        # another machine read the Seedance estimate off as charged, before the take was booked on its maker
        theirs = json.loads(before["spend.json"])
        for r in theirs:
            if r["attempt_id"] == self.attempt:
                r.update(amount=3.2, confirmed=True, price_is_estimate=False, read=1)
        journaling.merge(self.work, {**before, "spend.json": json.dumps(theirs)})
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"]),
                         (OMNI, "gemini_usd", moved["amount"], False))

    def test_a_take_reported_by_another_model_is_shown_until_it_is_booked_on_its_maker(self):
        self.imported({"reported_model": "gemini-omni-1.2-flash"})
        [doubt] = self.show()["made_elsewhere"]
        self.assertEqual((doubt["attempt_id"], doubt["booked_on"], doubt["maybe_made_by"]), (self.attempt, REFERENCE, [OMNI, OMNI + "-1080p"]))   # the same model at two resolutions
        self.assertIn(f"--job {self.attempt}", doubt["next"])
        self.assertIn(f"--route {OMNI}", doubt["next"])
        code, out, _ = self.cli("show", self.film_dir)
        self.assertIn("reported model is not their route's: 1", out)
        self.imported(route=OMNI)
        self.assertEqual(self.show()["made_elsewhere"], [])

    def test_the_command_line(self):
        self.write(overrides={"video:A03": REFERENCE})     # the same choice, in the film's script the command reads
        receipt = self.put("incoming/receipt.json", json.dumps({"synced_audio_hashes": self.recording,
                                                                "source_job_id": "omni-7"}))
        code, out, err = self.call("import", self.film_dir, "--job", self.attempt, "--file", self.take,
                                   "--receipt", receipt, "--route", OMNI, "--charged", "0.48")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out["state"], "succeeded")
        spent = self.spend()["video:A03"]
        self.assertEqual((spent["route"], spent["unit"], spent["amount"], spent["confirmed"]), (OMNI, "gemini_usd", 0.48, True))
        code, out, err = self.call("import", self.film_dir, "--job", self.attempt, "--file", self.take, "--route", "local:studio-2.5d-x")
        self.assertEqual((code, out), (2, None))
        self.assertIn("is not a registered video route", err)


# ------------------------------------------------------------------------------------------------ bills
BILL = """# fal's usage, as exported for the film
request_id,amount_usd,date,route,model
fal-req-1,0.031,2026-12-15,fal:flux-3.1,
fal-req-2,0.02,2026-12-15,,
fal-req-2,$0.01,2026-12-16T10:00:00Z,,
req-9,0.30,2026-12-15,fal:topaz-upscale-video,Starlight Precise 2.5
req-old,0.24,2026-12-14,,
gm-1,0.04,2026-12-15,gemini:gemini-3.5-pro,
nobody,1.00,2026-12-15,,
,0.50,2026-12-15,,
"""


class Bills(Base):
    def setUp(self):
        super().setUp()
        self.choose(image_model=FLUX)
        self.allow(budgets={"fal_usd": 5})
        made = {}
        for n, rid in enumerate(("image:REF_libai", "image:A01"), start=1):       # made by a connected tool
            row = self.run_(rid, handoff=True)[rid]
            self.do("import_asset", row["attempt_id"], self.put(f"incoming/{n}.png", picture(rid, (1024, 576))),
                    {"source_job_id": f"fal-req-{n}", "amount": 0.03})
            made[rid] = row["attempt_id"]
        self.waiting = self.run_("image:A05", handoff=True)["image:A05"]["attempt_id"]     # still with the tool
        self.made = made
        self.review = ledger.book(self.work, kind="review", route="gemini:gemini-3.5-pro", unit="gemini_usd",
                                  amount=0.05, what="A01: the gate looks at the frame", request="image:A01")
        ledger.settle(self.work, self.review["id"], receipt="gm-1")
        self.finish = ledger.book(self.work, kind="finish", route=restore.ROUTE, unit="fal_usd", amount=0.24,
                                  what="A07: detail restored")
        ledger.note(self.work, self.finish["id"], receipt="req-9")      # sent; no answer yet
        self.put(ledger.RESTORED, json.dumps({"A09": restored_note("A09", "9" * 64, request_id="req-old", seconds=12.0)}))
        self.bill = self.put("bills/fal-2026-12.csv", BILL)

    def files(self):
        return {name: (self.work / "journal" / name).read_bytes() for name in ("spend.json", "services.json")}

    def test_a_bill_confirms_what_it_names_and_says_what_it_does_not(self):
        before = self.files()
        dry = ledger.reconcile(self.work, self.bill, provider="fal", dry_run=True)
        self.assertEqual(self.files(), before)
        got = ledger.reconcile(self.work, self.bill, provider="fal")
        self.assertEqual({k: v for k, v in dry.items() if k != "dry_run"}, {k: v for k, v in got.items() if k != "dry_run"})

        self.assertEqual({(s["kind"], s["id"], s["after"]) for s in got["set"]},
                         {("plan", "fal-req-1", 0.031), ("plan", "fal-req-2", 0.03), ("service", "req-9", 0.3)})
        two = next(s for s in got["set"] if s["id"] == "fal-req-2")
        self.assertEqual((two["lines"], two["date"], two["record"]), ([4, 5], "2026-12-15", self.made["image:A01"]))
        why = {x["id"]: x["why"] for x in got["not_set"]}
        self.assertEqual(set(why), {"req-old", "gm-1"})
        self.assertTrue(why["req-old"].startswith("clips/restored.json names it, and it is not booked yet"))
        self.assertTrue(why["gm-1"].startswith("it is booked under gemini:gemini-3.5-pro (gemini_usd); the bill is fal's"))
        self.assertEqual({(tuple(x["lines"]), x["id"]) for x in got["unmatched_lines"]}, {((9,), "nobody"), ((10,), None)})
        [left] = got["unmatched_records"]           # handed off, nothing back yet, and no job on record
        self.assertEqual((left["record"], left["request_id"], left["state"], left["job"]),
                         (self.waiting, "image:A05", "reserved", None))
        self.assertEqual(got["totals"], {"bill": 2.141, "lines": 8, "set": 0.361, "already": 0, "unmatched": 1.5,
                                         "not_set": 0.28, "records_not_on_bill": 1})

        spent = self.spend()["image:REF_libai"]
        self.assertEqual((spent["amount"], spent["confirmed"], spent["price_is_estimate"], spent["read"]), (0.031, True, False, 1))
        self.assertEqual((spent["billed"]["file"], spent["billed"]["lines"], spent["billed"]["date"]),
                         ("fal-2026-12.csv", [3], "2026-12-15"))
        finish = next(r for r in self.services() if r["id"] == self.finish["id"])
        self.assertEqual((finish["state"], finish["amount"], finish["confirmed"], finish["estimate"]), ("done", 0.3, True, False))
        review = next(r for r in self.services() if r["id"] == self.review["id"])
        self.assertEqual((review["amount"], review["confirmed"]), (0.05, False))       # another provider's
        usd = self.show()["totals"]["usd"]
        self.assertEqual((usd["confirmed"], usd["outside"]), (0.361, 0.24))

        again = ledger.reconcile(self.work, self.bill, provider="fal")      # read twice: nothing changes
        self.assertEqual((again["set"], len(again["already"])), ([], 3))
        self.assertEqual(self.spend()["image:REF_libai"]["read"], 1)

    def test_another_providers_bill(self):
        bill = self.put("bills/gemini.csv", "job_id,amount_usd,date\ngm-1,0.06,2026-12-15\nfal-req-1,0.03,2026-12-15\n")
        got = ledger.reconcile(self.work, bill, provider="gemini")
        self.assertEqual([(s["id"], s["after"]) for s in got["set"]], [("gm-1", 0.06)])
        self.assertEqual([x["id"] for x in got["not_set"]], ["fal-req-1"])
        self.assertIn("python -m studio.produce import", got["not_set"][0]["why"])     # booked on the wrong route?
        self.assertEqual(got["unmatched_records"], [])
        review = next(r for r in self.services() if r["id"] == self.review["id"])
        self.assertEqual((review["state"], review["amount"], review["confirmed"]), ("done", 0.06, True))
        self.assertFalse(self.spend()["image:REF_libai"]["confirmed"])

    def test_an_id_on_two_records_and_a_take_booked_in_other_units(self):
        ledger.book(self.work, kind="trial", route="fal:flux-3.1", unit="fal_usd", amount=0.03, what="a trial",
                    receipt="fal-req-1")
        ledger.book(self.work, kind="trial", route="fal:x", unit="runway_credits", amount=3, what="a trial",
                    receipt="credits-1")
        bill = self.put("bills/b.csv", "request_id,amount_usd,date\nfal-req-1,0.03,2026-12-15\ncredits-1,1,2026-12-15\n")
        got = ledger.reconcile(self.work, bill)
        self.assertEqual(got["set"], [])
        why = {x["id"]: x["why"] for x in got["not_set"]}
        self.assertTrue(why["fal-req-1"].startswith("more than one record has this id"))
        self.assertEqual(why["credits-1"], "it is booked in runway_credits, not in dollars")
        self.assertEqual(len(why), 2)

    def test_a_bill_that_cannot_be_read_sets_nothing(self):
        before = self.files()
        for text, needle in (("id,amount,date\nx,1,2026-12-15\n", "the header must name request_id"),
                             ("request_id,amount_usd,date\nfal-req-1,a lot,2026-12-15\n", "line 2: amount_usd"),
                             ("request_id,amount_usd,date\nfal-req-1,-1,2026-12-15\n", "line 2: amount_usd"),
                             ("request_id,amount_usd,date\nfal-req-1,0.1,15/12/2026\n", "line 2: date"),
                             ("# nothing\n", "no header line")):
            with self.subTest(needle=needle):
                with self.assertRaises(FilmError) as caught:
                    ledger.reconcile(self.work, self.put("bills/bad.csv", text))
                self.assertIn(needle, str(caught.exception))
                self.assertEqual(self.files(), before)
        with self.assertRaises(FilmError):
            ledger.reconcile(self.work, self.bill, provider="runway")

    def test_the_command_line(self):
        code, out, err = self.cli("reconcile", self.film_dir, "--bill", self.bill, "--provider", "fal", "--dry-run")
        self.assertEqual((code, len(json.loads(out)["set"])), (1, 3))     # lines left unmatched: said, and 1
        self.assertIn("were not set", err)
        self.assertFalse(self.spend()["image:REF_libai"]["confirmed"])
        good = self.put("bills/good.csv", "request_id,amount_usd,date\nfal-req-1,0.031,2026-12-15\n")
        code, out, err = self.cli("reconcile", self.film_dir, "--work", self.work, "--bill", good)
        self.assertEqual((code, err, json.loads(out)["set"][0]["after"]), (0, "", 0.031))
        self.assertTrue(self.spend()["image:REF_libai"]["confirmed"])
        code, out, _ = self.cli("show", self.film_dir)
        self.assertIn("fal:flux-3.1", out)
        self.assertIn("dollars", out)


if __name__ == "__main__":
    unittest.main()
