"""Runs on Cloud Run (studio/webapp/cloudrun.py, studio/webapp/job.py, the metadata token in studio/gcs.py), offline:
every call to Google goes to a stand-in.

    python -m unittest tests.test_cloudrun
"""
from __future__ import annotations

import calendar
import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio import gcs as G
from studio.webapp import cloudrun as C
from studio.webapp import job as J

ROOT = Path(__file__).resolve().parent.parent
CFG = {"project": "test-project-1", "projectNumber": "123", "bucket": "test-bucket", "pool": "cinema",
       "serviceAccount": "store@test-project-1.iam.gserviceaccount.com",
       "cloudRun": {"region": "us-east1", "job": "cinema-apply"}}
JOB_PATH = "projects/test-project-1/locations/us-east1/jobs/cinema-apply"
NOW = calendar.timegm((2026, 12, 15, 12, 0, 0))  # the tests' clock


class FakeHTTP:
    """Google's APIs as far as these tests need them: answers queued per (method, URL prefix), every request kept."""

    def __init__(self):
        self.requests: list[dict] = []
        self.answers: list[tuple] = []

    def answer(self, method: str, url_part: str, status: int = 200, body=None, fail: bool = False):
        self.answers.append((method, url_part, status, body, fail))

    def __call__(self, method, url, headers, data, timeout):
        self.requests.append({"method": method, "url": url, "headers": dict(headers),
                              "body": json.loads(data) if data else None})
        for i, (m, part, status, body, fail) in enumerate(self.answers):
            if m == method and part in url:
                del self.answers[i]
                if fail:
                    raise G.StoreError(502, "connection reset")
                raw = body if isinstance(body, bytes) else json.dumps(body if body is not None else {}).encode()
                return status, raw
        raise AssertionError(f"unexpected request: {method} {url}")


class FakeBucket:
    """Reports in a bucket: read_json and create-only upload."""

    def __init__(self, objects: dict | None = None):
        self.name = "test-bucket"
        self.token = "bucket-token"
        self.objects = dict(objects or {})
        self.uploads: list[tuple] = []

    def read_json(self, name, generation=None):
        if name not in self.objects:
            raise G.NotFound()
        return json.loads(self.objects[name])

    def upload(self, name, data=None, path=None, *, create_only=True, ctype=None, **kw):
        if create_only and name in self.objects:
            raise G.PreconditionFailed()
        self.objects[name] = data
        self.uploads.append((name, json.loads(data), create_only, ctype))
        return {"name": name}


def execution(name: str, film: str = "films/tianmu", *, dry: bool = False, budget: str = "5.00", draft: bool = False,
              created: str = "2026-12-15T10:00:00.100000Z", started: str | None = "2026-12-15T10:00:05Z",
              finished: str | None = None, succeeded: int = 0, failed: int = 0, cancelled: int = 0,
              message: str | None = None, env: list | None = None) -> dict:
    """An execution as Cloud Run's v2 API writes it."""
    if env is None:
        env = [{"name": "FILM", "value": film}, {"name": "DRAFT", "value": "true" if draft else "false"},
               {"name": "DRY_RUN", "value": "true" if dry else "false"}, {"name": "BUDGET_USD", "value": budget},
               {"name": "DEPENDENTS", "value": "false"},
               {"name": "GEMINI_API_KEY", "valueSource": {"secretKeyRef": {"secret": "cinema-gemini-key"}}}]
    e = {"name": f"{JOB_PATH}/executions/{name}", "createTime": created, "taskCount": 1,
         "template": {"containers": [{"image": "img", "env": env}]},
         "succeededCount": succeeded, "failedCount": failed, "cancelledCount": cancelled}
    if started:
        e["startTime"] = started
    if finished:
        e["completionTime"] = finished
    if message:
        e["conditions"] = [{"type": "Completed", "state": "CONDITION_FAILED", "message": message}]
    if not finished and started:
        e["runningCount"] = 1
    return e


def cloud(http=None, bucket=None, **kw) -> C.CloudRun:
    return C.CloudRun(CFG, token="test-token", http=http or FakeHTTP(), bucket=bucket, sleep=lambda s: None,
                      clock=lambda: float(NOW), **kw)


# ---------------------------------------------------------------------------------------------- inputs
class InputsTest(unittest.TestCase):
    def test_good_inputs_are_normalized(self):
        self.assertEqual(C.check_inputs({"FILM": "films/tianmu"}),
                         {"FILM": "films/tianmu", "DRAFT": "false", "DRY_RUN": "true", "BUDGET_USD": "",
                          "DEPENDENTS": "false"})
        got = C.check_inputs({"FILM": "experiments/tianmu-r2_b.3@12", "DRY_RUN": "false", "BUDGET_USD": "12.5",
                              "DEPENDENTS": "TRUE"})
        self.assertEqual(got, {"FILM": "experiments/tianmu-r2_b.3@12", "DRAFT": "false", "DRY_RUN": "false",
                               "BUDGET_USD": "12.50", "DEPENDENTS": "true"})
        self.assertEqual(C.check_inputs({"FILM": "films/t", "DRAFT": True, "DRY_RUN": False, "BUDGET_USD": 50})
                         ["BUDGET_USD"], "50.00")
        self.assertEqual(C.check_inputs({"FILM": "films/t", "DRY_RUN": "0", "BUDGET_USD": 0.5})["DRY_RUN"], "false")
        # the job reads its whole environment: everything but the inputs is left alone
        env = {**os.environ, "FILM": "films/t", "PYTHONPATH": "/x", "CINEMA_GCS_TOKEN": "t"}
        self.assertEqual(set(C.check_inputs(env)), set(C.INPUTS))

    def test_bad_films_are_refused(self):
        bad = ["", None, "tianmu", "films", "films/", "renders/tianmu", "Films/tianmu", "films/../tianmu",
               "films/..", "films/a..b", "films/.hidden", "films/-x", "films/x/y", "films/x@0", "films/x@01",
               "films/x@", "films/x@abc", "films/x@1234567", "films/x\n", "films/x\n--yes", "films/x --yes",
               " films/x", "films/x;rm -rf /", "films/x$(id)", "films/x`id`", "films/tiänmu", "films/x\x00",
               "films/" + "a" * 102, 123, ["films/x"], b"films/x"]
        for film in bad:
            with self.subTest(film=film):
                with self.assertRaises(C.InputError) as cm:
                    C.check_inputs({"FILM": film})
                self.assertEqual(cm.exception.status, 400)
                self.assertIsInstance(cm.exception, ValueError)
                self.assertIn("FILM", cm.exception.message)

    def test_a_draft_is_the_film_without_a_version(self):
        with self.assertRaisesRegex(C.InputError, "without @<version>"):
            C.check_inputs({"FILM": "films/t@3", "DRAFT": "true"})

    def test_a_run_that_spends_needs_a_budget_within_bounds(self):
        with self.assertRaisesRegex(C.InputError, "BUDGET_USD is needed"):
            C.check_inputs({"FILM": "films/t", "DRY_RUN": "false"})
        for budget in ("0", 0, 0.001, -1, "-1", "50.01", 51, "1e2", "nan", float("nan"), float("inf"), "inf", True,
                       "5 ", " 5", "$5", "5,00", "5\n", "0x10", [5]):
            with self.subTest(budget=budget):
                with self.assertRaisesRegex(C.InputError, "BUDGET_USD"):
                    C.check_inputs({"FILM": "films/t", "DRY_RUN": "false", "BUDGET_USD": budget})
        # a dry run needs none, but one that is given is checked all the same
        self.assertEqual(C.check_inputs({"FILM": "films/t"})["BUDGET_USD"], "")
        with self.assertRaises(C.InputError):
            C.check_inputs({"FILM": "films/t", "BUDGET_USD": "500"})

    def test_flags_are_true_or_false(self):
        for name in ("DRAFT", "DRY_RUN", "DEPENDENTS"):
            for value in ("maybe", "2", "true\n", "y", 1.5):
                with self.subTest(name=name, value=value):
                    with self.assertRaisesRegex(C.InputError, name):
                        C.check_inputs({"FILM": "films/t", name: value})
        # nothing (or an empty value) for DRY_RUN is a dry run
        self.assertEqual(C.check_inputs({"FILM": "films/t", "DRY_RUN": ""})["DRY_RUN"], "true")

    def test_inputs_for_the_site(self):
        self.assertEqual(C.inputs_for("films", "t", version=4, budget=5, dry_run=False)["FILM"], "films/t@4")
        self.assertEqual(C.inputs_for("films", "t", version=4, draft=True)["FILM"], "films/t")
        with self.assertRaises(C.InputError):
            C.inputs_for("films", "t", version="4; rm")
        with self.assertRaises(C.InputError):
            C.inputs_for("renders", "t")

    def test_the_command_has_no_room_for_an_option(self):
        i = C.check_inputs({"FILM": "films/t", "DRAFT": "true", "DRY_RUN": "false", "BUDGET_USD": "5",
                            "DEPENDENTS": "true"})
        self.assertEqual(C.command(i, "/w", "/w/r.json"),
                         ["-m", "studio.webapp", "apply", "films/t", "--draft", "--work", "/w", "--budget", "5.00",
                          "--yes", "--dependents", "--report", "/w/r.json"])
        self.assertEqual(C.command({"FILM": "films/t@2"}, "/w"),
                         ["-m", "studio.webapp", "apply", "films/t@2", "--work", "/w"])
        with self.assertRaises(C.InputError):
            C.command({"FILM": "--yes"}, "/w")

    def test_report_names(self):
        self.assertEqual(C.report_name("films", "t", "cinema-apply-x7k2p"),
                         "renders/runs/films/t/cinema-apply-x7k2p.json")
        for area, film, ex in (("films", "../t", "e"), ("films", "t", "../e"), ("films", "t", "E"), ("x", "t", "e"),
                               ("films", "t", "e\n")):
            with self.subTest(area=area, film=film, ex=ex):
                with self.assertRaises(C.InputError):
                    C.report_name(area, film, ex)


# ---------------------------------------------------------------------------------------------- the API
class SettingsTest(unittest.TestCase):
    def test_settings(self):
        self.assertFalse(C.settings({"project": "test-project-1"})["configured"])
        self.assertFalse(C.settings({"cloudRun": {"job": "j"}})["configured"])
        cr = C.settings({"project": "test-project-1", "cloudRun": {"job": "other-job"}})
        self.assertEqual((cr["configured"], cr["region"], cr["job"]), (True, "us-east1", "other-job"))

    def test_not_set_up_or_badly_named(self):
        with self.assertRaisesRegex(G.StoreError, "setup_cloud_run.sh"):
            C.CloudRun({"project": "test-project-1"}, token="t", http=FakeHTTP())
        for section in ({"region": "us-east1/../x"}, {"job": "Job With Spaces"}, {"region": "us-east1?x=1"}):
            with self.subTest(section=section):
                with self.assertRaises(G.StoreError):
                    C.CloudRun({"project": "test-project-1", "cloudRun": section}, token="t", http=FakeHTTP())
        with self.assertRaises(G.StoreError):
            C.CloudRun({**CFG, "project": "x/../y"}, token="t", http=FakeHTTP())

    def test_the_job_knows_where_it_runs(self):
        c = C.CloudRun({"project": "test-project-1"}, token="t", http=FakeHTTP(), region="europe-west4",
                       job="cinema-apply")
        self.assertEqual(c.job_path, "projects/test-project-1/locations/europe-west4/jobs/cinema-apply")

    def test_no_sign_in(self):
        c = C.CloudRun(CFG, http=FakeHTTP(), env={})
        with self.assertRaisesRegex(G.StoreError, "no Google sign-in"):
            c.status("cinema-apply-x")

    def test_the_sign_in_follows_where_it_runs(self):
        self.assertEqual(C.default_token(CFG, {"CINEMA_GCS_TOKEN": " tok "}), "tok")
        self.assertIsInstance(C.default_token(CFG, {"VERCEL": "1"}), G.Federated)
        self.assertIsInstance(C.default_token(CFG, {"CLOUD_RUN_JOB": "cinema-apply"}), G.MetadataToken)
        self.assertIsNone(C.default_token(CFG, {}))
        b = FakeBucket()
        self.assertEqual(C.CloudRun(CFG, bucket=b, http=FakeHTTP()).token, "bucket-token")


class StartTest(unittest.TestCase):
    def test_start_sends_only_the_inputs(self):
        http = FakeHTTP()
        http.answer("POST", ":run", body={"name": "projects/test-project-1/locations/us-east1/operations/op1",
                                          "metadata": {"name": f"{JOB_PATH}/executions/cinema-apply-ab12c",
                                                       "createTime": "2026-12-15T10:00:00.5Z"}})
        e = cloud(http).start({"FILM": "films/tianmu", "DRY_RUN": False, "BUDGET_USD": 5, "DRAFT": True})
        (req,) = http.requests
        self.assertEqual(req["method"], "POST")
        self.assertEqual(req["url"], f"https://run.googleapis.com/v2/{JOB_PATH}:run")
        self.assertEqual(req["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(set(req["body"]), {"overrides"})
        self.assertEqual(set(req["body"]["overrides"]), {"containerOverrides", "taskCount"})
        self.assertEqual(req["body"]["overrides"]["taskCount"], 1)
        (over,) = req["body"]["overrides"]["containerOverrides"]
        self.assertEqual(set(over), {"env"})  # no args, no name: the entry point and image are the job's
        self.assertEqual(over["env"], [{"name": "FILM", "value": "films/tianmu"}, {"name": "DRAFT", "value": "true"},
                                       {"name": "DRY_RUN", "value": "false"}, {"name": "BUDGET_USD", "value": "5.00"},
                                       {"name": "DEPENDENTS", "value": "false"}])
        self.assertEqual((e["execution"], e["film"], e["dryRun"], e["budget"], e["draft"], e["status"]),
                         ("cinema-apply-ab12c", "films/tianmu", False, 5.0, True, "queued"))
        self.assertEqual(e["created"], "2026-12-15T10:00:00Z")
        self.assertIn("/run/jobs/executions/details/us-east1/cinema-apply-ab12c/", e["url"])

    def test_nothing_else_can_be_set(self):
        http = FakeHTTP()
        for extra in ({"GEMINI_API_KEY": "k"}, {"PYTHONPATH": "/tmp"}, {"args": ["--yes"]}, {"film": "films/t"},
                      {"CINEMA_STORE": "{}"}, {"LD_PRELOAD": "/x.so"}):
            with self.subTest(extra=extra):
                with self.assertRaisesRegex(C.InputError, "not an input of the job"):
                    cloud(http).start({"FILM": "films/t", **extra})
        with self.assertRaises(C.InputError):
            cloud(http).start({"FILM": "films/t\n--yes"})
        with self.assertRaises(C.InputError):
            cloud(http).start({"FILM": "films/t", "DRY_RUN": "false"})  # no budget
        self.assertEqual(http.requests, [])

    def test_a_start_is_never_sent_twice(self):
        for kind in ("503", "drop"):
            with self.subTest(kind=kind):
                http = FakeHTTP()
                if kind == "503":
                    http.answer("POST", ":run", 503, {"error": {"message": "backend error"}})
                else:
                    http.answer("POST", ":run", fail=True)
                with self.assertRaisesRegex(G.StoreError, "may or may not have started"):
                    cloud(http).start({"FILM": "films/t"})
                self.assertEqual(len(http.requests), 1)

    def test_refusals_say_what_to_do(self):
        http = FakeHTTP()
        http.answer("POST", ":run", 403, {"error": {"message": "Permission 'run.jobs.runWithOverrides' denied"}})
        with self.assertRaises(G.StoreError) as cm:
            cloud(http).start({"FILM": "films/t"})
        self.assertEqual(cm.exception.status, 403)
        self.assertIn("roles/run.jobsExecutorWithOverrides", cm.exception.message)
        self.assertIn("runWithOverrides", cm.exception.message)
        http.answer("GET", "/executions/cinema-apply-x", 404, {"error": {"message": "not found"}})
        with self.assertRaisesRegex(G.StoreError, "setup_cloud_run.sh") as cm:
            cloud(http).status("cinema-apply-x")
        self.assertEqual(cm.exception.status, 404)

    def test_film_runs_one_at_a_time(self):
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [execution("cinema-apply-old", dry=True)]})
        with self.assertRaises(C.Busy) as cm:
            cloud(http).start_film("films", "tianmu", draft=False, version=3, budget=5, dry_run=False)
        self.assertEqual((cm.exception.status, cm.exception.execution), (409, "cinema-apply-old"))
        self.assertEqual([r["method"] for r in http.requests], ["GET"])

    def test_start_film(self):
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [
            execution("cinema-apply-done", finished="2026-12-15T09:00:00Z", succeeded=1),
            execution("cinema-apply-other", film="films/other")]})
        http.answer("POST", ":run", body={"metadata": {"name": f"{JOB_PATH}/executions/cinema-apply-new",
                                                       "createTime": "2026-12-15T10:00:00Z"}})
        st = cloud(http).start_film("films", "tianmu", draft=False, version=3, budget=5, dry_run=False)
        env = {v["name"]: v["value"] for v in http.requests[-1]["body"]["overrides"]["containerOverrides"][0]["env"]}
        self.assertEqual((env["FILM"], env["DRY_RUN"], env["BUDGET_USD"]), ("films/tianmu@3", "false", "5.00"))
        self.assertEqual((st["state"], st["running"], st["execution"], st["from"], st["dryRun"]),
                         ("running", True, "cinema-apply-new", 3, False))
        self.assertIn("apply films/tianmu@3 --budget 5 --yes", st["command"])
        http.answer("GET", "/executions?", body={})
        http.answer("POST", ":run", body={"metadata": {"name": f"{JOB_PATH}/executions/cinema-apply-new2"}})
        cloud(http).start_film("films", "tianmu", draft=True, version=3)
        env = {v["name"]: v["value"] for v in http.requests[-1]["body"]["overrides"]["containerOverrides"][0]["env"]}
        self.assertEqual((env["FILM"], env["DRAFT"], env["DRY_RUN"]), ("films/tianmu", "true", "true"))


class FollowTest(unittest.TestCase):
    def test_status(self):
        cases = [
            (execution("e1", started=None), "queued", True),
            (execution("e2"), "running", True),
            (execution("e3", finished="2026-12-15T10:30:00.123456789Z", succeeded=1), "succeeded", False),
            (execution("e4", finished="2026-12-15T10:30:00Z", failed=1, message="Task failed: exit code 2"),
             "failed", False),
            (execution("e5", finished="2026-12-15T10:30:00Z", cancelled=1), "cancelled", False),
        ]
        for raw, status, running in cases:
            with self.subTest(status=status):
                http = FakeHTTP()
                http.answer("GET", f"/executions/{raw['name'].rsplit('/', 1)[-1]}", body=raw)
                e = cloud(http).status(raw["name"].rsplit("/", 1)[-1])
                self.assertEqual((e["status"], e["running"]), (status, running))
                self.assertEqual((e["area"], e["id"], e["version"], e["budget"]), ("films", "tianmu", None, 5.0))
        self.assertEqual(e["finished"], "2026-12-15T10:30:00Z")
        http = FakeHTTP()
        http.answer("GET", "/executions/e4", body=cases[3][0])
        self.assertEqual(cloud(http).status("e4")["message"], "Task failed: exit code 2")
        for bad in ("../x", "E1", "e1\n", "e1?x=1", ""):
            with self.subTest(bad=bad), self.assertRaises(C.InputError):
                cloud(FakeHTTP()).status(bad)

    def test_an_execution_without_inputs_is_nobodys(self):
        http = FakeHTTP()
        http.answer("GET", "/executions/e9", body=execution("e9", env=[{"name": "FILM", "value": "films/x\n--yes"}]))
        e = cloud(http).status("e9")
        self.assertEqual((e["film"], e["area"], e["id"]), (None, None, None))

    def test_list_reads_every_page_up_to_the_limit(self):
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [execution("a1"), execution("a2")],
                                                 "nextPageToken": "p2"})
        http.answer("GET", "pageToken=p2", body={"executions": [execution("a3")]})
        got = cloud(http).list(5)
        self.assertEqual([e["execution"] for e in got], ["a1", "a2", "a3"])
        self.assertIn("pageSize=5", http.requests[0]["url"])

    def test_reads_are_tried_again(self):
        http = FakeHTTP()
        http.answer("GET", "/executions/e2", 503, {"error": {"message": "unavailable"}})
        http.answer("GET", "/executions/e2", fail=True)
        http.answer("GET", "/executions/e2", body=execution("e2"))
        self.assertEqual(cloud(http).status("e2")["status"], "running")
        self.assertEqual(len(http.requests), 3)

    def test_logs(self):
        http = FakeHTTP()
        http.answer("POST", "entries:list", body={"entries": [
            {"textPayload": "saved version 5\n", "timestamp": "2026-12-15T10:02:00.000000002Z"},
            {"jsonPayload": {"message": "made image:B11 take 2"}, "timestamp": "2026-12-15T10:01:00Z"},
            {"textPayload": "pulling films/tianmu@4\nrecords only", "timestamp": "2026-12-15T10:00:00Z"}]})
        got = cloud(http).logs("cinema-apply-ab12c")
        self.assertEqual(got["lines"], ["pulling films/tianmu@4", "records only", "made image:B11 take 2",
                                        "saved version 5"])
        self.assertEqual(got["until"], "2026-12-15T10:02:00.000000002Z")
        (req,) = http.requests
        self.assertEqual(req["url"], "https://logging.googleapis.com/v2/entries:list")
        b = req["body"]
        self.assertEqual(b["resourceNames"], ["projects/test-project-1"])
        self.assertEqual(b["orderBy"], "timestamp desc")
        self.assertIn('resource.labels.job_name="cinema-apply"', b["filter"])
        self.assertIn('labels."run.googleapis.com/execution_name"="cinema-apply-ab12c"', b["filter"])
        self.assertIn('timestamp>="2026-12-08T', b["filter"])  # a week before the (fake) clock
        # what came after
        http.answer("POST", "entries:list", body={"entries": [{"textPayload": "done", "timestamp":
                                                               "2026-12-15T10:03:00Z"}], "nextPageToken": "n"})
        got = cloud(http).logs("cinema-apply-ab12c", since="2026-12-15T10:02:00.000000002Z")
        self.assertEqual(got, {"lines": ["done"], "until": "2026-12-15T10:03:00Z", "more": True})
        self.assertEqual(http.requests[-1]["body"]["orderBy"], "timestamp asc")
        self.assertIn('timestamp>"2026-12-15T10:02:00.000000002Z"', http.requests[-1]["body"]["filter"])
        for bad in ('2026-12-15T10:00:00Z" OR "1"="1', "yesterday", "2026-12-15 10:00:00"):
            with self.subTest(since=bad):
                with self.assertRaisesRegex(C.InputError, "since"):
                    cloud(FakeHTTP()).logs("cinema-apply-ab12c", since=bad)

    def test_state_of_a_film(self):
        # no run yet
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [execution("x1", film="films/other")]})
        self.assertEqual(cloud(http).state("films", "tianmu")["state"], "idle")
        # done: the report in the bucket says what it saved
        report = {"from": 4, "saved": 5, "label": "Applied: 2 new takes", "skipped": [{"ask": "a3", "why": "no voice"}],
                  "local": ["a4: local route"], "exit": 0, "execution": "d1"}
        b = FakeBucket({"renders/runs/films/tianmu/d1.json": json.dumps(report)})
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [
            execution("d1", film="films/tianmu", draft=True, finished="2026-12-15T10:30:00Z", succeeded=1)]})
        http.answer("POST", "entries:list", body={"entries": [{"textPayload": "saved version 5",
                                                               "timestamp": "2026-12-15T10:29:00Z"}]})
        st = cloud(http, bucket=b).state("films", "tianmu")
        self.assertEqual((st["state"], st["exit"], st["version"], st["from"], st["label"], st["log"]),
                         ("done", 0, 5, 4, "Applied: 2 new takes", ["saved version 5"]))
        self.assertEqual((st["skipped"], st["notRun"], st["phase"], st["execution"]),
                         ([{"ask": "a3", "why": "no voice"}], ["a4: local route"], "succeeded", "d1"))
        self.assertIn("--draft", st["command"])
        # failed before it wrote a report: Cloud Run's word on it
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [
            execution("f1", finished="2026-12-15T10:30:00Z", failed=1, message="Memory limit of 16 GiB exceeded")]})
        st = cloud(http, bucket=FakeBucket()).state("films", "tianmu", logs=False)
        self.assertEqual((st["state"], st["exit"], st["refused"], st["log"]),
                         ("failed", 1, "Memory limit of 16 GiB exceeded", []))
        # cancelled
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [
            execution("c1", finished="2026-12-15T10:30:00Z", cancelled=1)]})
        st = cloud(http, bucket=FakeBucket()).state("films", "tianmu", logs=False)
        self.assertEqual((st["state"], st["cancelled"], st["phase"]), ("failed", True, "cancelled"))

    def test_cancel_film(self):
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [execution("r1"), execution("r0", film="films/x")]})
        http.answer("POST", "/executions/r1:cancel", body={"name": "op"})
        http.answer("GET", "/executions/r1", body=execution("r1", finished="2026-12-15T10:30:00Z", cancelled=1))
        got = cloud(http).cancel_film("films", "tianmu")
        self.assertEqual([(e["execution"], e["status"]) for e in got], [("r1", "cancelled")])
        self.assertEqual([r["method"] for r in http.requests], ["GET", "POST", "GET"])

    def test_command_line(self):
        out: list = []
        self.assertEqual(C.main(["start", "films/tianmu", "--draft", "--budget", "5", "--yes", "--check"],
                                out=out.append), 0)
        self.assertIn("apply films/tianmu --draft --work <run folder> --budget 5.00 --yes", out[-1])
        with mock.patch("sys.stderr"):
            self.assertEqual(C.main(["start", "films/tianmu", "--yes", "--check"], out=out.append), 2)
        http = FakeHTTP()
        http.answer("GET", "/executions?", body={"executions": [execution("cinema-apply-q1")]})
        self.assertEqual(C.main(["list"], cloud=cloud(http), out=out.append), 0)
        self.assertTrue(out[-1].startswith("cinema-apply-q1"))


# ---------------------------------------------------------------------------------------------- the metadata token
class MetadataTest(unittest.TestCase):
    def fake(self, answers: dict):
        calls: list = []

        def get(url):
            calls.append(url)
            status, body = answers[url.rsplit("/v1/", 1)[1]]
            return status, body.encode() if isinstance(body, str) else body
        return get, calls

    def test_token_is_kept_until_near_its_end(self):
        now = [1000.0]
        get, calls = self.fake({"instance/service-accounts/default/token":
                                (200, '{"access_token": "ya29.one", "expires_in": 3599, "token_type": "Bearer"}')})
        md = G.MetadataToken(get=get, clock=lambda: now[0])
        self.assertEqual(md(), "ya29.one")
        now[0] += 3000
        self.assertEqual(md(), "ya29.one")
        self.assertEqual(len(calls), 1)
        now[0] += 400  # within five minutes of its end: a new one
        md()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], "http://metadata.google.internal/computeMetadata/v1/"
                                   "instance/service-accounts/default/token")

    def test_refusals(self):
        get, _ = self.fake({"instance/service-accounts/default/token": (404, "not found"),
                            "instance/service-accounts/default/email": (200, "default")})
        md = G.MetadataToken(get=get)
        with self.assertRaises(G.Denied):
            md()
        with self.assertRaisesRegex(G.StoreError, "no service account"):
            md.email()
        get, _ = self.fake({"instance/service-accounts/default/token": (200, "{not json")})
        with self.assertRaisesRegex(G.StoreError, "not understood"):
            G.MetadataToken(get=get)()

    def test_signs_as_the_jobs_own_account(self):
        get, _ = self.fake({"instance/service-accounts/default/token": (200, '{"access_token": "ya29.t", '
                                                                             '"expires_in": 3600}'),
                            "instance/service-accounts/default/email":
                                (200, "cinema-run@test-project-1.iam.gserviceaccount.com\n")})
        md = G.MetadataToken(get=get)
        sent = []

        def post(url, *, form=None, body=None, token=None, timeout=20.0):
            sent.append((url, body, token))
            return 200, json.dumps({"signedBlob": "c2ln"}).encode()
        with mock.patch.object(G, "_post", post):
            self.assertEqual(md.sign(b"to sign"), b"sig")
        ((url, body, token),) = sent
        self.assertEqual(url, "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
                              "cinema-run@test-project-1.iam.gserviceaccount.com:signBlob")
        self.assertEqual((body, token), ({"payload": "dG8gc2lnbg=="}, "ya29.t"))

    def test_open_bucket_on_cloud_run(self):
        cfg = {"bucket": "test-bucket", "serviceAccount": "store@test-project-1.iam.gserviceaccount.com"}
        get, _ = self.fake({"instance/service-accounts/default/email":
                            (200, "run@test-project-1.iam.gserviceaccount.com")})
        md = G.MetadataToken(get=get)
        b = G.open_bucket(cfg, env={"CLOUD_RUN_JOB": "cinema-apply"}, metadata=md)
        self.assertIs(b.token, md)
        self.assertEqual(b.service_account, "run@test-project-1.iam.gserviceaccount.com")
        self.assertIsNotNone(b.signer)
        b = G.open_bucket(cfg, env={"K_SERVICE": "svc"}, metadata=md)
        self.assertIs(b.token, md)
        # no account from the metadata server: storage still tries, links are refused
        get, _ = self.fake({"instance/service-accounts/default/email": (500, "")})
        b = G.open_bucket(cfg, env={"CLOUD_RUN_JOB": "j"}, metadata=G.MetadataToken(get=get))
        self.assertEqual((b.signer, b.service_account), (None, None))
        # what was there before is as it was: a token given wins, and elsewhere no token is sent
        b = G.open_bucket(cfg, env={"CLOUD_RUN_JOB": "j", "CINEMA_GCS_TOKEN": "tok"}, metadata=md)
        self.assertEqual(b.token, "tok")
        b = G.open_bucket(cfg, env={})
        self.assertIsNone(b.token)
        self.assertEqual(b.service_account, cfg["serviceAccount"])
        self.assertFalse(G.on_cloud_run({}))

    def test_metadata_requests_carry_the_header(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers.get("Metadata-Flavor")))
                body = b'{"access_token": "ya29.h", "expires_in": 100}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/computeMetadata/v1"
        with mock.patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9"}):
            self.assertEqual(G.MetadataToken(base=base)(), "ya29.h")  # never through a proxy
        self.assertEqual(seen, [("/computeMetadata/v1/instance/service-accounts/default/token", "Google")])


# ---------------------------------------------------------------------------------------------- the job
class JobTest(unittest.TestCase):
    ENV = {"CLOUD_RUN_JOB": "cinema-apply", "CLOUD_RUN_EXECUTION": "cinema-apply-me", "PATH": "/usr/bin",
           "GEMINI_API_KEY": "gem-key", "FAL_KEY": "fal-key", "CINEMA_MODELS": "/opt/cinema/models",
           "CINEMA_COMMIT": "0123456789abcdef", "PYTHONPATH": "/evil", "LD_PRELOAD": "/evil.so",
           "CINEMA_GCS_TOKEN": "someone-elses", "CINEMA_STORE": '{"bucket": "elsewhere"}', "HOME": "/root"}

    def run_job(self, inputs: dict, *, report: dict | None = None, code: int = 0, others=(), bucket=None,
                cloud_fails=False):
        calls: list = []

        def runner(argv, env):
            calls.append((argv, env))
            if report is not None:
                Path(argv[argv.index("--report") + 1]).write_text(json.dumps(report), encoding="utf-8")
            return code
        http = FakeHTTP()
        if cloud_fails:
            http.answer("GET", "/executions?", 403, {"error": {"message": "denied"}})
        else:
            http.answer("GET", "/executions?", body={"executions": list(others)})
        lines: list = []
        bucket = bucket or FakeBucket()
        got = J.main([], {**self.ENV, **inputs}, runner=runner, bucket=bucket,
                     cloud=C.CloudRun(CFG, token="t", http=http, sleep=lambda s: None), log=lines.append)
        return got, calls, bucket, lines

    def test_a_run_and_its_report(self):
        report = {"from": 4, "saved": 5, "label": "Applied: 1 new take", "exit": 0}
        code, calls, bucket, lines = self.run_job({"FILM": "films/tianmu", "DRY_RUN": "false", "BUDGET_USD": "5"},
                                                  report=report)
        self.assertEqual(code, 0)
        ((argv, env),) = calls
        self.assertEqual(argv[:4], ["-m", "studio.webapp", "apply", "films/tianmu"])
        self.assertEqual(argv[argv.index("--budget") + 1], "5.00")
        self.assertIn("--yes", argv)
        self.assertNotIn("--draft", argv)
        work = argv[argv.index("--work") + 1]
        self.assertFalse(os.path.exists(work))  # cleared away after the run
        # apply's environment: the keys and paths, nothing an override could add
        self.assertEqual((env["GEMINI_API_KEY"], env["FAL_KEY"], env["CINEMA_MODELS"]),
                         ("gem-key", "fal-key", "/opt/cinema/models"))
        for name in ("PYTHONPATH", "LD_PRELOAD", "CINEMA_GCS_TOKEN", "CINEMA_STORE", "FILM", "BUDGET_USD", "DRY_RUN"):
            self.assertNotIn(name, env)
        self.assertEqual((env["PYTHONUNBUFFERED"], env["HF_HUB_OFFLINE"]), ("1", "1"))
        ((name, saved, create_only, ctype),) = bucket.uploads
        self.assertEqual((name, create_only, ctype),
                         ("renders/runs/films/tianmu/cinema-apply-me.json", True, "application/json"))
        self.assertEqual((saved["saved"], saved["exit"], saved["execution"], saved["commit"]),
                         (5, 0, "cinema-apply-me", "0123456789abcdef"))
        self.assertEqual(saved["inputs"]["FILM"], "films/tianmu")
        self.assertTrue(any("spending at most $5.00" in line for line in lines))

    def test_a_dry_run_of_a_draft(self):
        code, calls, bucket, _ = self.run_job({"FILM": "experiments/t-2", "DRAFT": "true"},
                                              report={"dryRun": True, "exit": 0},
                                              others=[execution("cinema-apply-busy", film="experiments/t-2",
                                                                created="2026-12-15T09:00:00Z")])
        self.assertEqual(code, 0)
        ((argv, _env),) = calls
        self.assertIn("--draft", argv)
        self.assertNotIn("--yes", argv)
        self.assertNotIn("--budget", argv)
        self.assertEqual(bucket.uploads[0][0], "renders/runs/experiments/t-2/cinema-apply-me.json")

    def test_the_exit_code_is_apply_s(self):
        code, _, bucket, _ = self.run_job({"FILM": "films/t", "DRY_RUN": "false", "BUDGET_USD": "5"},
                                          report={"failedAt": "studio.voicecheck: exit code 1", "exit": 1}, code=1)
        self.assertEqual(code, 1)
        self.assertEqual(bucket.uploads[0][1]["failedAt"], "studio.voicecheck: exit code 1")
        code, _, bucket, _ = self.run_job({"FILM": "films/t"}, code=2)  # no report written
        self.assertEqual(code, 2)
        self.assertIn("before it wrote its report", bucket.uploads[0][1]["refused"])

    def test_a_stopped_run(self):
        code, _, bucket, _ = self.run_job({"FILM": "films/t", "DRY_RUN": "false", "BUDGET_USD": "5"}, code=-15)
        self.assertEqual(code, 1)
        saved = bucket.uploads[0][1]
        self.assertTrue(saved["cancelled"])
        self.assertIn("signal 15", saved["notSaved"])

    def test_bad_inputs_run_nothing(self):
        for inputs in ({}, {"FILM": "films/t\n--yes"}, {"FILM": "films/../t"}, {"FILM": "films/t", "DRY_RUN": "false"},
                       {"FILM": "films/t", "DRY_RUN": "false", "BUDGET_USD": "500"},
                       {"FILM": "films/t@2", "DRAFT": "true"}):
            with self.subTest(inputs=inputs):
                code, calls, bucket, lines = self.run_job(inputs)
                self.assertEqual((code, calls), (2, []))
                self.assertTrue(lines[0].startswith("refused: "))
        # the film itself is fine: the refusal is kept where the site looks
        code, _, bucket, _ = self.run_job({"FILM": "films/t", "DRY_RUN": "false"})
        self.assertEqual(bucket.uploads[0][0], "renders/runs/films/t/cinema-apply-me.json")
        self.assertEqual(bucket.uploads[0][1]["exit"], 2)
        # and the job takes no arguments at all
        self.assertEqual(J.main(["--yes"], {**self.ENV, "FILM": "films/t"}, runner=lambda a, e: 0,
                                bucket=FakeBucket(), log=lambda m: None), 2)

    def test_two_paid_runs_of_one_film(self):
        mine = execution("cinema-apply-me", created="2026-12-15T10:00:00.200000Z")
        earlier = execution("cinema-apply-aaa", created="2026-12-15T10:00:00.100000Z")
        later = execution("cinema-apply-zzz", created="2026-12-15T10:00:00.300000Z")
        dry = execution("cinema-apply-dry", dry=True, created="2026-12-15T09:00:00Z")
        other_film = execution("cinema-apply-oth", film="films/other", created="2026-12-15T09:00:00Z")
        done = execution("cinema-apply-old", created="2026-12-15T09:00:00Z", finished="2026-12-15T09:30:00Z",
                         succeeded=1)
        paid = {"FILM": "films/tianmu", "DRY_RUN": "false", "BUDGET_USD": "5"}
        code, calls, bucket, _ = self.run_job(paid, others=[later, mine, earlier])
        self.assertEqual((code, calls), (2, []))
        self.assertIn("cinema-apply-aaa", bucket.uploads[0][1]["refused"])
        code, calls, _, _ = self.run_job(paid, report={"exit": 0}, others=[later, mine, dry, other_film, done])
        self.assertEqual((code, len(calls)), (0, 1))
        # same start time: the name decides, the same way in both executions
        twin = execution("cinema-apply-abc", created="2026-12-15T10:00:00.200000Z")
        code, calls, _, _ = self.run_job(paid, others=[mine, twin])
        self.assertEqual((code, calls), (2, []))
        # cannot see the executions: say so and go on (the site checks too)
        code, calls, _, lines = self.run_job(paid, report={"exit": 0}, cloud_fails=True)
        self.assertEqual((code, len(calls)), (0, 1))
        self.assertTrue(any("could not see the job's other executions" in line for line in lines))

    def test_a_report_that_cannot_be_saved_does_not_change_the_exit_code(self):
        class Broken(FakeBucket):
            def upload(self, *a, **kw):
                raise G.StoreError(503, "bucket down")
        code, _, _, lines = self.run_job({"FILM": "films/t"}, report={"exit": 0}, bucket=Broken())
        self.assertEqual(code, 0)
        self.assertTrue(any("the report was not saved: bucket down" in line for line in lines))

    def test_run_apply_passes_the_exit_code_on(self):
        env = J.child_env({"PATH": os.environ.get("PATH", "")})
        self.assertEqual(J.run_apply(["-c", "import sys; sys.exit(3)"], env), 3)

    def test_region_here(self):
        self.assertEqual(J.region_here({}, lambda url: (200, b"projects/123/regions/europe-west4")), "europe-west4")

        def down(url):
            raise G.StoreError(502, "no metadata server")
        self.assertEqual(J.region_here(CFG, down), "us-east1")
        self.assertIsNone(J.region_here({}, down))


# ---------------------------------------------------------------------------------------------- the files around it
class FilesTest(unittest.TestCase):
    def test_setup_script_parses(self):
        r = subprocess.run(["bash", "-n", str(ROOT / "scripts" / "setup_cloud_run.sh")], capture_output=True,
                           text=True, timeout=30, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_image_runs_the_job(self):
        text = (ROOT / "cloudrun" / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('ENTRYPOINT ["python", "-E", "-u", "-m", "studio.webapp.job"]', text)
        ignore = [line.strip() for line in (ROOT / "cloudrun" / "Dockerfile.dockerignore").read_text(
            encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
        for kept in ("studio", "films", ".git"):
            self.assertNotIn(kept, ignore)

    def test_the_site_can_import_the_client(self):
        """The Vercel function has the standard library only."""
        code = ("import sys, studio.webapp.cloudrun; "
                "bad = [m for m in ('numpy', 'cv2', 'PIL', 'torch', 'requests') if m in sys.modules]; "
                "sys.exit(1 if bad else 0)")
        r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
