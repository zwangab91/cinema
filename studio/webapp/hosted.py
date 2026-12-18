"""The studio site's API: one handler for the Vercel function (api/studio.py) and for the local server
(python -m studio.webapp), the way zwangab91/storyvid's paperwing/webapp/hosted.py serves Paperwing Studio.

    GET  /api/me                                  who is signed in and what they may do
    GET  /api/library                             the films and experiments, each with its latest version and draft
    GET  /api/versions/<area>/<film>              its versions, draft, lock, experiments (the Versions page)
    GET  /api/film/<area>/<film>[?version=N]      a version scene by scene (no version: as it is being edited)
    GET  /api/record/<area>/<film>?key=K[&version=N]   one record's text
    GET  /api/raw/<area>/<film>[?version=N]       the version record itself (for machines with the read token)
    GET  /api/media/<object>                      a file of a version: a signed link (Vercel) or its bytes (here)
    GET  /api/takes/<area>/<film>[?slot=S|kind=K]  every take of every slot across the film and its experiments
    GET  /api/run/<area>/<film>                   the film's asks and picks: their estimate, the command that runs them,
                                                  and the run's state and log: on a local server started with --work
                                                  (its subprocess), or on Vercel once Cloud Run is set up (the job's
                                                  newest execution for the film, docs/CLOUD_RUN.md)
    POST /api/run/<area>/<film> {budget, dryRun, dependents?}   run them: here (python -m studio.webapp apply, in a
                                                  subprocess), or on Vercel as a Cloud Run execution (budget above 0,
                                                  at most cloudrun.MAX_BUDGET_USD); {cancel: true} stops a Cloud Run
                                                  run. Otherwise 501 with the command to run instead. With no
                                                  STUDIO_PASSWORD, only from this machine (403 otherwise)
    POST /api/login {password} · /api/logout
    POST /api/<act>/<area>/<film>                 save (the draft) · commit (Save Version) · discard · continue
                                                  (from version N) · rebase · restore · promote · lock

Writes and sign-ins come only from the site's own pages: JSON bodies, and an Origin naming this host. On Vercel the
pages are static files (studio/ui/dist) behind middleware.ts, and vercel.json sends /api/* here with ?__p=<path>.
"""
from __future__ import annotations

import collections
import ipaddress
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .. import ROOT
from .. import gcs as G
from .. import store as S
from . import cloudrun, stages
from .auth import COOKIE, SESSION_SECONDS, Auth, Settings
from .desk import BadSave, Desk, deploy_commit, listing

UI_DIST = str(ROOT / "studio" / "ui" / "dist")
SITE = "studio"  # the pages' folder: /studio/
MEDIA_AREAS = ("films/", "experiments/", "renders/films/", "renders/experiments/")
MEDIA_CHUNK = 8 * 1024 * 1024  # bytes per answer to a ranged read here (a browser asks for the rest)
LINK_CACHE = "private, max-age=3600"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
         ".jpg": "image/jpeg", ".ico": "image/x-icon", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8",
         ".webmanifest": "application/manifest+json"}
WRITES = {"save": "save", "commit": "commit", "discard": "discard", "continue": "continue_from", "rebase": "rebase",
          "restore": "restore", "promote": "promote", "lock": "lock"}


class BadRequest(Exception):
    pass


LOG_TAIL = 200          # lines of a run's log the page is sent
RUNS_DIR = ".runs"      # under the work folder: each run's log


def spawn(argv: list[str], log_path: Path):
    """Start a run (python -m studio.webapp apply ...) from the repository, its output into a log file."""
    with open(log_path, "ab") as log:
        return subprocess.Popen([sys.executable, *argv], cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True)


class Runs:
    """The asks and picks run on this machine (a local server started with --work DIR): one run per film at a time,
    each a subprocess of python -m studio.webapp apply, with its log under DIR/.runs/. start: a function (argv,
    log path) -> a process (poll(), returncode), which tests stand in for."""

    def __init__(self, work: str | Path, start=None):
        self.work = Path(work).expanduser().resolve()
        self.start_process = start or spawn
        self._runs: dict = {}
        self._lock = threading.Lock()

    def state(self, area: str, film: str) -> dict:
        """The film's run: state (idle | running | done | failed), exit, started, finished, dryRun, command, log
        (its last lines), from (the version it runs), version (the version it saved: set only once it has
        finished and saved one), and from its report: nothing (nothing to save), skipped ([{ask, why}]: asks it
        could not run), notRun (asks for routes it does not send), failedAt (the step that failed), notSaved (why
        what it made was not saved), refused (why it did nothing), label (the saved version's)."""
        with self._lock:
            r = self._runs.get((area, film))
        if r is None:
            return {"state": "idle", "running": False, "version": None, "from": None}
        code = r["proc"].poll()
        if code is not None and r.get("finished") is None:
            r["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        tail: collections.deque = collections.deque(maxlen=LOG_TAIL)
        try:
            with open(r["log"], encoding="utf-8", errors="replace") as fh:
                tail.extend(line.rstrip("\n") for line in fh)
        except OSError:
            pass
        report: dict = {}
        if code is not None:
            try:
                with open(r["report"], encoding="utf-8") as fh:
                    got = json.load(fh)
                report = got if isinstance(got, dict) else {}
            except (OSError, ValueError, KeyError):
                pass
        saved = report.get("saved")
        return {"state": "running" if code is None else "done" if code == 0 else "failed", "running": code is None,
                "exit": code, "started": r["started"], "finished": r.get("finished"), "dryRun": r["dryRun"],
                "command": r["command"], "log": list(tail), "from": r.get("from"),
                "version": saved if isinstance(saved, int) and not isinstance(saved, bool) else None,
                "nothing": bool(report.get("nothing")), "label": report.get("label"),
                "skipped": [x for x in report.get("skipped") or [] if isinstance(x, dict)],
                "notRun": [x for x in report.get("local") or [] if isinstance(x, str)],
                "failedAt": report.get("failedAt"), "notSaved": report.get("notSaved"),
                "refused": report.get("refused")}

    def start(self, area: str, film: str, *, draft: bool, version: int, budget: float, dry_run: bool,
              dependents: bool = False) -> dict:
        with self._lock:
            r = self._runs.get((area, film))
            if r is not None and r["proc"].poll() is None:
                raise BadSave(409, f"{area}/{film} is being run already; wait for it to finish.", running=True)
            ref = f"{area}/{film}" + ("" if draft else f"@{version}")
            logs = self.work / RUNS_DIR
            logs.mkdir(parents=True, exist_ok=True)
            started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            log = logs / f"{area}_{film}_{started.replace(':', '')}.log"
            report = log.with_suffix(".json")
            argv = ["-m", "studio.webapp", "apply", ref, *(["--draft"] if draft else []), "--work", str(self.work),
                    "--budget", f"{budget:g}", *([] if dry_run else ["--yes"]),
                    *(["--dependents"] if dependents else []), "--report", str(report)]
            proc = self.start_process(argv, log)
            self._runs[(area, film)] = {"proc": proc, "log": str(log), "report": str(report), "started": started,
                                        "dryRun": dry_run, "from": version, "command": "python " + " ".join(argv)}
        return self.state(area, film)


class HostedApp:
    """The site's settings, sign-in and store, made once per process (a warm Vercel function keeps them). work: the
    folder a local server runs asks in (python -m studio.webapp --edit --work DIR); none on Vercel."""

    def __init__(self, settings: Settings | None = None, store: S.Store | None = None, local_edit: bool = False,
                 work: str | Path | None = None, start=None, cloud=None):
        self.s = settings or Settings(local_edit=local_edit)
        self.auth = Auth(self.s)
        self._st = store
        self._lock = threading.Lock()
        self.listed = listing(self.s.folders)
        self.runs = Runs(work, start) if work and not self.s.on_vercel else None
        # Cloud Run (docs/CLOUD_RUN.md): on Vercel, once studio/store.json has its "cloudRun" line; or one given (tests)
        self._cloud = cloud
        self.cloud_on = cloud is not None or (self.s.on_vercel and self.runs is None
                                              and cloudrun.settings()["configured"])

    @property
    def cloud(self):
        """The Cloud Run client (made on first use, with the bucket's sign-in), or None where runs are not made there."""
        if not self.cloud_on:
            return None
        if self._cloud is None:
            bucket = self.st.b
            with self._lock:
                if self._cloud is None:
                    self._cloud = cloudrun.CloudRun(bucket=bucket)
        return self._cloud

    @property
    def st(self) -> S.Store:
        with self._lock:
            if self._st is None:
                self._st = S.open_store(log=lambda m: print(m, file=sys.stderr, flush=True))
            return self._st

    @property
    def desk(self) -> Desk:
        return Desk(self.st, self.listed, deploy_commit())

    def me(self, role: str | None) -> dict:
        return {"role": role, "canRead": self.auth.can_read(role), "canEdit": self.auth.can_edit(role),
                "readOnly": self.auth.read_only_reason(role), "signIn": not self.s.open,
                "viewPassword": bool(self.s.view_password), "bucket": self.st.b.name if self._st or role else None,
                "store": self.desk.store_info() if role and self.auth.can_read(role) else None,
                "vercel": self.s.on_vercel}


_PREVIEW: list | None = None


def SITE_HEADERS() -> list[tuple[str, str]]:
    """The headers vercel.json gives every path (read once), for the local server."""
    global _PREVIEW
    if _PREVIEW is None:
        out = []
        try:
            with open(ROOT / "vercel.json", encoding="utf-8") as fh:
                for rule in json.load(fh).get("headers") or []:
                    if rule.get("source") == "/(.*)":
                        out += [(h["key"], h["value"]) for h in rule.get("headers") or []]
        except (OSError, ValueError, KeyError):
            out = [("X-Content-Type-Options", "nosniff")]
        _PREVIEW = out
    return _PREVIEW


_APP: HostedApp | None = None
_APP_LOCK = threading.Lock()


def get_app() -> HostedApp:
    global _APP
    with _APP_LOCK:
        if _APP is None:
            _APP = HostedApp()
        return _APP


def _loopback(host: str) -> bool:
    name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
    return name in ("127.0.0.1", "localhost", "[::1]")


def media_name(parts: list[str]) -> str | None:
    """The bucket object a /api/media/ path names, if the site may hand it out: a file or render of a film or an
    experiment (not drafts, locks or anything else in the bucket)."""
    name = "/".join(parts)
    if not name.startswith(MEDIA_AREAS) or len(name) > 1024:
        return None
    if any(p in ("", ".", "..") for p in name.split("/")) or not re.fullmatch(r"[A-Za-z0-9_./~@+=,-]+", name):
        return None
    return name


def media_film(name: str) -> tuple[str, str]:
    bits = name.split("/")
    return (bits[1], bits[2]) if bits[0] == "renders" else (bits[0], bits[1])


class HostedHandler(BaseHTTPRequestHandler):
    server_version = "CinemaStudio/1"
    protocol_version = "HTTP/1.1"
    app: HostedApp | None = None   # set on a subclass by make_handler; else the process-wide app
    serve_pages = False            # the local server serves the pages too; on Vercel the CDN does

    def log_message(self, fmt, *args):
        if os.environ.get("STUDIO_VERBOSE"):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    @property
    def A(self) -> HostedApp:
        return self.app or get_app()

    # ------------------------------------------------------------------ helpers
    def _headers(self, code: int, ctype: str, length: int | None, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if length is not None:
            self.send_header("Content-Length", str(length))
        extra = extra or {}
        if "Cache-Control" not in extra:
            self.send_header("Cache-Control", "no-store")
        site = dict(SITE_HEADERS()) if self.serve_pages else {"X-Content-Type-Options": "nosniff"}
        for k, v in {**site, **extra}.items():
            self.send_header(k, v)
        self.end_headers()

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self._headers(code, ctype, len(body), extra)
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, obj, extra: dict | None = None):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), TYPES[".json"], extra)

    def _error(self, code: int, msg: str, **more):
        self._json(code, {"error": msg, **{k: v for k, v in more.items() if v is not None}})

    def _route(self):
        G.VERCEL_TOKEN.offer(self.headers.get("x-vercel-oidc-token"))  # the function's identity for the bucket
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        path = u.path
        if "__p" in q and path.rstrip("/") in ("/api/studio", "/api/studio.py"):
            path = "/api/" + q.pop("__p")[0]  # vercel.json rewrites /api/<path> to the function with ?__p=<path>
        parts = [urllib.parse.unquote(p) for p in path.split("/") if p]
        return parts, q

    def _host(self) -> str:
        return (self.headers.get("Host") or "").strip().lower()

    def _client(self) -> str:
        """Who is signing in, for the limiter: on Vercel the address its edge puts first in X-Forwarded-For (it
        replaces what the browser sent); on this machine the socket's peer, as anyone could send those headers."""
        xff = self.headers.get("X-Forwarded-For") if self.A.s.on_vercel else None
        return (xff.split(",")[0].strip() if xff else "") or self.client_address[0]

    def _length(self) -> int:
        """The body's Content-Length: plain digits, at most 2 MB. Anything else is refused and the connection closed
        (a negative or garbled length would read to the end of the stream)."""
        raw = (self.headers.get("Content-Length") or "0").strip()
        if not raw.isdigit() or int(raw) > 2_000_000:
            self.close_connection = True
            raise BadRequest("request too large" if raw.isdigit() else "bad Content-Length")
        return int(raw)

    def _host_refusal(self) -> str | None:
        """On this machine, answer only requests addressed to it (a page elsewhere can point its own name at
        127.0.0.1, DNS rebinding, and read through the visitor's browser). On Vercel the platform routes by host."""
        if self.A.s.on_vercel:
            return None
        host = self._host()
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0][1:]
        try:
            ipaddress.ip_address(name)  # an address, not a name another site's DNS could point here
            return None
        except ValueError:
            pass
        if _loopback(host):
            return None
        return "this site answers only at its own address (127.0.0.1, localhost or this machine's IP address)"

    def _role(self) -> str | None:
        return self.A.auth.role_of(self.headers.get("Cookie"), self.headers.get("Authorization"), self.command)

    def _write_refusal(self) -> str | None:
        """Writes and sign-ins come only from this site's own pages: JSON (so another site needs a CORS preflight,
        which is never granted) and an Origin naming this host (browsers send Origin on every POST)."""
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return "send JSON (Content-Type: application/json)"
        origin = (self.headers.get("Origin") or "").strip().lower()
        hosts = {h for h in (self._host(), (self.headers.get("X-Forwarded-Host") or "").strip().lower()) if h}
        if not origin:
            return "missing Origin header"
        o = urllib.parse.urlsplit(origin)
        if o.netloc not in hosts or o.scheme not in ("https", "http") or (
                o.scheme == "http" and not _loopback(o.netloc)):
            return "cross-origin request refused"
        site = self.headers.get("Sec-Fetch-Site")
        if site and site not in ("same-origin", "none"):
            return "cross-site request refused"
        return None

    def _drain(self):
        """Read and drop a body nothing read: a kept-alive connection parses the next request right after it."""
        if getattr(self, "_unread", False):
            self._unread = False
            try:
                n = self._length()
            except BadRequest:
                return
            if n:
                self.rfile.read(n)

    def _body(self) -> dict:
        self._unread = False
        n = self._length()
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            raise BadRequest("body is not JSON")
        if not isinstance(data, dict):
            raise BadRequest("body must be a JSON object")
        return data

    def _cookie(self, value: str, max_age: int) -> str:
        secure = "" if _loopback(self._host()) else "; Secure"  # browsers keep Secure cookies only over https
        return f"{COOKIE}={value}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Strict{secure}"

    def _page(self, parts):
        """The local server's pages, laid out as on Vercel: studio/ui/dist (bash scripts/build_site.sh), with /
        opening /studio/. A path under /studio/ that is not a file is the app's own route: its index.html."""
        if not parts:
            return self._send(302, b"", "text/plain", {"Location": f"/{SITE}/"})
        index = os.path.join(UI_DIST, SITE, "index.html")
        if not os.path.isfile(index):
            return self._error(404, "the pages are not built: run bash scripts/build_site.sh")
        name = "/".join(parts)
        if any("/" in p or p in (".", "..") for p in parts) or not re.fullmatch(r"[A-Za-z0-9_./~@-]+", name):
            return self._error(404, "not found")  # an encoded slash (%2F) or a dot segment names nothing here
        path = os.path.realpath(os.path.join(UI_DIST, name))
        if not path.startswith(os.path.realpath(UI_DIST) + os.sep):
            return self._error(404, "not found")
        if os.path.isdir(path):
            if not urllib.parse.urlsplit(self.path).path.endswith("/"):
                return self._send(302, b"", "text/plain", {"Location": f"/{name}/"})
            path = os.path.join(path, "index.html")
        if not os.path.isfile(path):
            if parts[0] != SITE or "." in parts[-1]:
                return self._error(404, "not found")
            path = index
        with open(path, "rb") as fh:
            body = fh.read()
        cache = {"Cache-Control": "public, max-age=31536000, immutable"} if "/assets/" in path else None
        return self._send(200, body, TYPES.get(os.path.splitext(path)[1], "application/octet-stream"), cache)

    def _guard(self, fn, *args):
        try:
            return fn(*args)
        except BadSave as e:
            return self._error(e.status, e.message, **e.extra)
        except BadRequest as e:
            return self._error(400, str(e))
        except G.StoreError as e:  # the bucket: Conflict 409, NotFound 404, a refusal 401/403, otherwise 502
            return self._error(e.status if e.status in (400, 401, 403, 404, 409) else 502, e.message)
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as e:  # noqa: BLE001 -- a bug: name it on the page and in the log, not drop the request
            traceback.print_exc(file=sys.stderr)
            tb = traceback.extract_tb(e.__traceback__)
            at = next((f"{Path(f.filename).name}:{f.lineno}" for f in reversed(tb) if "/studio/" in f.filename), "")
            return self._error(500, f"The studio's server failed on this request: {type(e).__name__}: {e}"
                                    + (f" ({at})" if at else "") + ". Please report it.")

    # ------------------------------------------------------------------ GET
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        why = self._host_refusal()
        if why:
            return self._error(421, why)
        parts, q = self._route()
        if self.serve_pages and parts[:1] != ["api"]:
            return self._page(parts)
        if not parts or parts[0] != "api":
            return self._error(404, "not found")
        return self._guard(self._get, parts[1:], q)

    @staticmethod
    def _version(q) -> int | None:
        v = (q.get("version") or [None])[0]
        if v in (None, "", "latest"):
            return None
        if not str(v).isdigit():
            raise BadRequest("version must be a number")
        return int(v)

    def _get(self, parts, q):
        app, role = self.A, self._role()
        if parts == ["me"]:
            return self._json(200, app.me(role))
        if not app.auth.can_read(role):
            if self.A.auth.bearer(self.headers.get("Authorization")) is False:
                return self._error(401, "that token is not this site's read token")
            return self._error(401, app.auth.read_only_reason(None) if app.s.open else "Sign in to open the studio.",
                               login=not app.s.open)
        desk = app.desk
        if parts == ["library"]:
            return self._json(200, desk.library())
        if parts == ["cards"]:
            return self._json(200, desk.cards())
        if parts[:1] == ["media"] and len(parts) > 1:
            return self._media(parts[1:])
        if len(parts) == 3 and parts[0] in ("versions", "film", "record", "raw", "takes", "run"):
            area, film = parts[1], parts[2]
            if parts[0] == "versions":
                return self._json(200, desk.versions(area, film))
            if parts[0] == "film":
                view = desk.film(area, film, self._version(q))
                # local, cloud: whether this person may run the asks here or on the Cloud Run job. runner: what runs
                # them on this site, whoever asks ("local", "cloud", or None: nothing does, and the Queue gives the
                # command to run on a computer with the studio). hosted: the site on Vercel, where runs are turned on
                # by setting up the Cloud Run job (docs/CLOUD_RUN.md); here, by starting with --work DIR
                view["runs"] = {**view["runs"], "local": bool(app.runs) and app.auth.can_edit(role),
                                "cloud": app.cloud_on and app.auth.can_edit(role),
                                "runner": "local" if app.runs else "cloud" if app.cloud_on else None,
                                "hosted": app.s.on_vercel}
                if app.runs and view.get("editing"):
                    view["runs"]["command"] = self._command(desk, area, film)
                return self._json(200, view)
            if parts[0] == "takes":
                return self._json(200, self._takes(desk.takes(area, film), q))
            if parts[0] == "run":
                return self._run_state(desk, area, film)
            if parts[0] == "raw":
                return self._json(200, desk.raw(area, film, self._version(q)))
            key = (q.get("key") or [""])[0]
            if not key:
                raise BadRequest("say which record: ?key=")
            text = desk.record_text(area, film, self._version(q), key)
            ctype = TYPES[".json"] if key.endswith(".json") else "text/plain; charset=utf-8"
            return self._send(200, text.encode("utf-8"), ctype)
        return self._error(404, "not found")

    @staticmethod
    def _takes(index: dict, q) -> dict:
        """The takes index, or the part of it a page asked for: ?slot=speech:u05 (repeatable) or ?kind=speech."""
        slots, kinds = q.get("slot") or [], q.get("kind") or []
        if not slots and not kinds:
            return index
        got = {k: v for k, v in index["slots"].items() if k in slots or k.split(":", 1)[0] in kinds}
        return {**index, "slots": got}

    def _command(self, desk: Desk, area: str, film: str) -> str:
        p = desk.pending(area, film)
        if not self.A.runs:
            return p["command"]
        ref = f"{area}/{film}" + ("" if p["draft"] else f"@{p['version']}")
        return (f"python -m studio.webapp apply {ref}" + (" --draft" if p["draft"] else "") +
                f" --work {self.A.runs.work} --budget {stages.DEFAULT_BUDGET}")  # a dry run until --yes is added

    def _run_state(self, desk: Desk, area: str, film: str):
        p = desk.pending(area, film)
        if self.A.cloud_on:
            # the log only to editors (Cloud Logging's reads are a quota the project shares)
            state = self.A.cloud.state(area, film, logs=self.A.auth.can_edit(self._role()))
            return self._json(200, self._cloud_state(state, p))
        if not self.A.runs:
            why = ("Runs are not made on the hosted site (they need the studio's machine and its keys)"
                   if self.A.s.on_vercel else "This studio was started without a work folder (--work DIR)")
            return self._error(501, f"{why}: run the command on a machine with the studio.", command=p["command"],
                               estimate=p["estimate"], local=False)
        state = self.A.runs.state(area, film)
        return self._json(200, {**state, "local": True, "estimate": p["estimate"],
                                "command": state.get("command") or self._command(desk, area, film),
                                "draft": p["draft"], "from": state.get("from") or p["version"],
                                "pending": p["version"]})

    @staticmethod
    def _cloud_state(state: dict, p: dict) -> dict:
        return {**state, "local": False, "cloud": True, "estimate": p["estimate"], "draft": p["draft"],
                "pending": p["version"], "from": state.get("from") or p["version"],
                "command": state.get("command") or p["command"], "maxBudget": cloudrun.MAX_BUDGET_USD}

    def _run(self, area: str, film: str):
        app, desk = self.A, self.A.desk
        body = self._body()
        p = desk.pending(area, film)
        if app.cloud_on:
            return self._cloud_run(area, film, body, p)
        if not app.runs:
            why = ("Runs are not made on the hosted site (they need the studio's machine and its keys)"
                   if app.s.on_vercel else "This studio was started without a work folder (--work DIR)")
            return self._error(501, f"{why}: run the command on a machine with the studio.", command=p["command"],
                               estimate=p["estimate"], local=False)
        budget = body.get("budget", stages.DEFAULT_BUDGET)
        if budget is None:
            budget = stages.DEFAULT_BUDGET
        if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 <= budget <= 1000:
            raise BadRequest("budget is dollars, 0 to 1000")
        dry = body.get("dryRun", True)
        if not isinstance(dry, bool):
            raise BadRequest("dryRun is true or false")
        dependents = body.get("dependents", False)
        if not isinstance(dependents, bool):
            raise BadRequest("dependents is true or false")
        why = self._run_refusal()
        if why:
            return self._error(403, why, local=True)
        if not dry:
            desk.refuse_if_locked(area, film)
        if not p["todo"]:
            raise BadSave(400, "Nothing to run: this film's notes have no asks, picks, levels, tags or grades.")
        state = app.runs.start(area, film, draft=p["draft"], version=p["version"], budget=float(budget),
                               dry_run=dry, dependents=dependents)
        return self._json(200, {**state, "local": True, "estimate": p["estimate"], "draft": p["draft"],
                                "pending": p["version"]})

    def _cloud_run(self, area: str, film: str, body: dict, p: dict):
        """Start (or, with {cancel: true}, stop) the film's run as a Cloud Run execution."""
        app, desk = self.A, self.A.desk
        cancel = body.get("cancel", False)
        if not isinstance(cancel, bool):
            raise BadRequest("cancel is true or false")
        if cancel:
            stopped = app.cloud.cancel_film(area, film)
            state = app.cloud.state(area, film, logs=False)
            return self._json(200, {**self._cloud_state(state, p), "stopped": [e.get("execution") for e in stopped]})
        dry = body.get("dryRun", True)
        if not isinstance(dry, bool):
            raise BadRequest("dryRun is true or false")
        dependents = body.get("dependents", False)
        if not isinstance(dependents, bool):
            raise BadRequest("dependents is true or false")
        budget = body.get("budget")
        if budget is None:
            budget = stages.DEFAULT_BUDGET
        top = cloudrun.MAX_BUDGET_USD
        if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= top:
            raise BadRequest(f"budget is dollars, above 0 and at most {top:g} for a run on Cloud Run")
        why = self._run_refusal()
        if why:
            return self._error(403, why, cloud=True)
        if not dry:
            desk.refuse_if_locked(area, film)
        if not p["todo"]:
            raise BadSave(400, "Nothing to run: this film's notes have no asks, picks, levels, tags or grades.")
        try:
            state = app.cloud.start_film(area, film, draft=p["draft"], version=p["version"], budget=float(budget),
                                         dry_run=dry, dependents=dependents)
        except cloudrun.Busy as e:
            return self._error(409, e.message, running=True, execution=e.execution, cloud=True)
        return self._json(200, self._cloud_state(state, p))

    def _run_refusal(self) -> str | None:
        """A run spends the owner's money: with no studio password (STUDIO_PASSWORD), every visitor of this local
        server may edit, and Host and Origin are only what a client says they are. So a run is then started only by
        this machine itself: the socket's peer must be a loopback address."""
        if self.A.s.edit_password:
            return None
        try:
            ip = ipaddress.ip_address(self.client_address[0].split("%", 1)[0])
        except (ValueError, IndexError, TypeError, AttributeError):
            return "set STUDIO_PASSWORD to run from another machine"
        if ip.is_loopback or (getattr(ip, "ipv4_mapped", None) and ip.ipv4_mapped.is_loopback):
            return None
        return ("Runs spend money: with no studio password set, only this machine can start one. Set "
                "STUDIO_PASSWORD to run from another machine.")

    def _media(self, parts):
        name = media_name(parts)
        if not name:
            return self._error(404, "not a file of a film")
        area, film = media_film(name)
        if not self.A.listed(area, film):
            return self._error(404, "not a file of a film on this site")
        b = self.A.st.b
        if b.signer and b.service_account and (self.A.s.on_vercel or os.environ.get("STUDIO_MEDIA_LINKS")):
            return self._send(302, b"", "text/plain", {"Location": b.signed_url(name), "Cache-Control": LINK_CACHE})
        cache = "private, max-age=300" if name.startswith("renders/") else "private, max-age=43200"
        rng = self.headers.get("Range") or ""
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", rng.strip())
        if m:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start + MEDIA_CHUNK - 1
            if end < start:
                return self._send(416, b"", "text/plain", {"Content-Range": "bytes */*"})
            end = min(end, start + MEDIA_CHUNK - 1)
            try:
                status, total, body, ctype = b.read_range(name, start, end)
            except G.StoreError as e:
                if e.status == 416:
                    return self._send(416, b"", "text/plain", {"Content-Range": "bytes */*"})
                raise
            extra = {"Accept-Ranges": "bytes", "Cache-Control": cache}
            if status == 206:
                extra["Content-Range"] = f"bytes {start}-{start + len(body) - 1}/{total}"
            return self._send(status, body, ctype, extra)
        meta = b.meta(name)
        if meta is None:
            return self._error(404, "no such file")
        size = int(meta.get("size") or 0)
        self._headers(200, meta.get("contentType") or G.content_type(name), size,
                      {"Accept-Ranges": "bytes", "Cache-Control": cache})
        if self.command != "HEAD":
            b.download(name, size=size, generation=meta.get("generation"), sink=self.wfile.write)

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        self._unread = True
        try:
            return self._post()
        finally:
            self._drain()

    def _post(self):
        why = self._host_refusal()
        if why:
            return self._error(421, why)
        parts, _ = self._route()
        why = self._write_refusal()
        if why:
            return self._error(403, why)
        app, role = self.A, self._role()
        if parts == ["api", "login"]:
            return self._guard(self._login)
        if parts == ["api", "logout"]:
            return self._json(200, {"ok": True}, {"Set-Cookie": self._cookie("", 0)})
        if len(parts) != 4 or parts[0] != "api" or (parts[1] not in WRITES and parts[1] != "run"):
            return self._error(404, "not found")
        if not app.auth.can_edit(role):
            return self._error(403 if role else 401, app.auth.read_only_reason(role) or "not allowed",
                               login=not role and not app.s.open)
        if parts[1] == "run":
            return self._guard(self._run, parts[2], parts[3])
        act, area, film = WRITES[parts[1]], parts[2], parts[3]
        return self._guard(lambda: self._json(200, getattr(app.desk, act)(area, film, self._body())))

    def _login(self):
        app, client = self.A, self._client()
        if app.s.open:
            return self._error(400, "This site has no password to sign in with.")
        if not app.s.signs_in:
            return self._error(503, app.auth.read_only_reason(None))
        wait = app.auth.wait_for(client)
        if wait:
            return self._json(429, {"error": f"Too many failed sign-ins; try again in {max(1, wait // 60)} min."},
                              {"Retry-After": str(wait)})
        body = self._body()
        password = body.get("password")
        role = app.auth.check(password) if isinstance(password, str) and 0 < len(password) <= 1000 else None
        if not role:
            app.auth.failed(client)
            time.sleep(app.auth.fail_delay())
            return self._error(401, "That password is not right.")
        app.auth.succeeded(client, role)
        return self._json(200, {"ok": True, "me": app.me(role)},
                          {"Set-Cookie": self._cookie(app.auth.token(role), SESSION_SECONDS)})


def make_handler(app: HostedApp | None = None, serve_pages: bool = False):
    return type("BoundHostedHandler", (HostedHandler,), {"app": app, "serve_pages": serve_pages})


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def make_server(app: HostedApp | None = None, host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    app = app or HostedApp()
    srv = _Server((host, port), make_handler(app, serve_pages=True))
    srv.app = app  # type: ignore[attr-defined]
    return srv


def serve(app: HostedApp | None = None, host: str = "127.0.0.1", port: int = 8766):
    srv = make_server(app, host, port)
    app = srv.app  # type: ignore[attr-defined]
    print(f"Cinema studio over gs://{app.st.b.name}", flush=True)
    print(f"  http://{host if host not in ('0.0.0.0', '') else '127.0.0.1'}:{srv.server_address[1]}/{SITE}/",
          flush=True)
    print("  " + (app.auth.read_only_reason("edit" if app.s.local_edit else None) or "edits: allowed"), flush=True)
    try:
        srv.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


__all__ = ["HostedApp", "HostedHandler", "get_app", "make_handler", "make_server", "media_name", "serve"]
