"""The site's run endpoint on Cloud Run (studio/webapp/hosted.py with studio/webapp/cloudrun.py): start, follow and stop
a film's run as an execution of the job, with the client stood in for (tests/test_cloudrun.py tests the client)."""
import os
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from studio.webapp import cloudrun
from studio.webapp.auth import Settings
from studio.webapp.hosted import HostedApp, make_server
from tests.test_site import RunFixtures, Site

VERCEL = {"VERCEL": "1", "STUDIO_PASSWORD": "pw", "STUDIO_SESSION_SECRET": "s" * 40, "STUDIO_READ_TOKEN": "tok"}


class FakeCloud:
    """cloudrun.CloudRun as the site uses it."""

    def __init__(self):
        self.started, self.cancelled, self.logs = [], [], []
        self.going = None
        self.now = {"state": "idle", "running": False, "version": None, "from": None, "runner": "cloud-run"}

    def state(self, area, film, *, logs=True):
        self.logs.append(logs)
        return dict(self.now)

    def start_film(self, area, film, **kw):
        if self.going:
            raise cloudrun.Busy(f"{area}/{film} is being run already ({self.going}, running)", self.going)
        self.started.append((area, film, kw))
        self.going = "cinema-apply-x1"
        self.now = {"state": "running", "running": True, "execution": self.going, "phase": "queued", "from": None,
                    "command": "python -m studio.webapp apply films/reel --draft  (Cloud Run, cinema-apply-x1)"}
        return dict(self.now)

    def cancel_film(self, area, film):
        self.cancelled.append((area, film))
        gone, self.going = self.going, None
        self.now = {**self.now, "state": "failed", "running": False, "phase": "cancelled", "cancelled": True}
        return [{"execution": gone}] if gone else []


class CloudRunEndpointTest(RunFixtures):
    def serve(self, app):
        srv = make_server(app, port=0)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        site = Site.__new__(Site)
        site.port, site.cookie = srv.server_address[1], None
        return site

    def test_start_follow_stop(self):
        cloud = FakeCloud()
        app = HostedApp(Settings(env={}, local_edit=True), store=self.st, cloud=cloud)
        self.assertIsNone(app.runs)
        site = self.serve(app)
        code, got = site.post("/api/run/films/reel", {"dryRun": True})
        self.assertEqual((code, "Nothing to run" in got["error"]), (400, True))
        self.draft(asks=[self.ask("a0001", "image", "A01")])
        code, got = site.get("/api/film/films/reel")
        self.assertEqual((got["runs"]["cloud"], got["runs"]["local"]), (True, False))
        code, got = site.get("/api/run/films/reel")
        self.assertEqual((code, got["state"], got["cloud"], got["from"], got["pending"], got["maxBudget"]),
                         (200, "idle", True, 1, 1, cloudrun.MAX_BUDGET_USD))
        self.assertEqual(got["estimate"]["total"], 0.06)
        self.assertEqual(cloud.logs, [True])           # an editor gets the log
        for bad in (0, -1, 50.01, "3", True):
            code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": bad})
            self.assertEqual(code, 400, bad)
        for field in ("dryRun", "dependents", "cancel"):
            code, _ = site.post("/api/run/films/reel", {field: "yes"})
            self.assertEqual(code, 400, field)
        self.assertEqual(cloud.started, [])
        code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 3, "dependents": True})
        self.assertEqual((code, got["state"], got["execution"], got["cloud"], got["from"]),
                         (200, "running", "cinema-apply-x1", True, 1))
        self.assertEqual(cloud.started, [("films", "reel", {"draft": True, "version": 1, "budget": 3.0, "dry_run": True,
                                                            "dependents": True})])
        code, got = site.post("/api/run/films/reel", {"dryRun": False, "budget": 2})
        self.assertEqual((code, got["running"], got["execution"]), (409, True, "cinema-apply-x1"))
        code, got = site.post("/api/run/films/reel", {"cancel": True})
        self.assertEqual((code, got["stopped"], got["cancelled"], got["running"]), (200, ["cinema-apply-x1"], True, False))
        self.assertEqual(cloud.cancelled, [("films", "reel")])
        code, got = site.post("/api/run/films/reel", {"dryRun": False})   # no budget: the default one
        self.assertEqual(code, 200)
        self.assertEqual(cloud.started[-1][2]["budget"], 5.0)
        self.assertFalse(cloud.started[-1][2]["dry_run"])
        cloud.cancel_film("films", "reel")
        self.desk.lock("films", "reel", {"locked": True})
        code, got = site.post("/api/run/films/reel", {"dryRun": False, "budget": 2})
        self.assertEqual(code, 409)
        code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 2})   # a dry run while locked
        self.assertEqual(code, 200)

    def test_only_on_vercel_once_set_up(self):
        with mock.patch.object(cloudrun, "settings", return_value={"configured": False}):
            self.assertFalse(HostedApp(Settings(env=VERCEL), store=self.st).cloud_on)
        with mock.patch.object(cloudrun, "settings", return_value={"configured": True}):
            app = HostedApp(Settings(env=VERCEL), store=self.st, work=self.tmp)
            self.assertTrue(app.cloud_on)
            self.assertIsNone(app.runs)
            local = HostedApp(Settings(env={}, local_edit=True), store=self.st, work=self.tmp)
            self.assertFalse(local.cloud_on)     # a local server with a work folder runs here
            self.assertIsNone(local.cloud)
        app = HostedApp(Settings(env=VERCEL), store=self.st, cloud=FakeCloud())
        site = self.serve(app)
        self.draft(asks=[self.ask("a0001", "image", "A01")])
        code, got = site.get("/api/run/films/reel", headers={"Authorization": "Bearer tok"})
        self.assertEqual((code, got["cloud"]), (200, True))
        self.assertEqual(app._cloud.logs, [False])    # a reader follows the run without its log
        code, got = site.get("/api/film/films/reel", headers={"Authorization": "Bearer tok"})
        self.assertFalse(got["runs"]["cloud"])          # nor is offered a run
        code, _ = site.post("/api/run/films/reel", {"dryRun": True}, headers={"Authorization": "Bearer tok"})
        self.assertIn(code, (401, 403))


    def test_a_local_run_can_remake_dependents(self):
        argvs = []

        class Proc:
            def poll(self):
                return None

        def start(argv, log):
            argvs.append(argv)
            return Proc()
        app = HostedApp(Settings(env={}, local_edit=True), store=self.st, work=self.tmp, start=start)
        self.assertFalse(app.cloud_on)
        site = self.serve(app)
        self.draft(asks=[self.ask("a0001", "image", "A01")])
        code, got = site.post("/api/run/films/reel", {"dryRun": True, "budget": 2, "dependents": True})
        self.assertEqual((code, got["state"], got["local"]), (200, "running", True))
        self.assertEqual(argvs[0][argvs[0].index("--budget"):argvs[0].index("--report")], ["--budget", "2", "--dependents"])


if __name__ == "__main__":
    unittest.main()
