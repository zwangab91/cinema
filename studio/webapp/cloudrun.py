"""The site's asks and picks, run on Google Cloud Run (docs/CLOUD_RUN.md): start a run, follow it, stop it.

The job (made by scripts/setup_cloud_run.sh; "cinema-apply" unless studio/store.json's "cloudRun" says otherwise) runs
studio/webapp/job.py from an image of this repository (cloudrun/Dockerfile): one `python -m studio.webapp apply` for
one film. A run's inputs are environment overrides of one execution, and nothing else:

    FILM         <area>/<film>[@N]: area films or experiments; @N runs that version's own asks (leave it out with DRAFT)
    DRAFT        true: the film's open draft (apply --draft)
    DRY_RUN      false to spend; anything else, or nothing, is a dry run (the plan and its estimate: nothing is sent,
                 spent or saved)
    BUDGET_USD   the most this run may spend, in dollars: above 0, at most MAX_BUDGET_USD; required unless a dry run
    DEPENDENTS   true: also remake what the asks invalidate (apply --dependents)

The image, the service account, the provider keys (Secret Manager), the entry point and its arguments are the job's
own: this module never sends anything else, and the job checks the inputs again (check_inputs) before it runs. The job
saves what happened as renders/runs/<area>/<film>/<execution>.json in the bucket (apply's --report, with the exit
code), and its output goes to Cloud Logging.

Who may start one: the storage service account (the site's identity on Vercel, through the bucket's keyless sign-in)
holds roles/run.jobsExecutorWithOverrides on this job only, and roles/run.viewer and roles/logging.viewer to follow
runs. Standard library only, so the Vercel function can import it.

    python -m studio.webapp.cloudrun start films/tianmu[@N] [--draft] [--budget USD --yes] [--dependents] [--check]
    python -m studio.webapp.cloudrun state films/tianmu
    python -m studio.webapp.cloudrun list | status EXECUTION | logs EXECUTION [--since TIME] | cancel EXECUTION

From Cloud Shell: CINEMA_GCS_TOKEN=$(gcloud auth print-access-token) python -m studio.webapp.cloudrun ...
"""
from __future__ import annotations

import argparse
import calendar
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from ..gcs import (
    VERCEL_TOKEN,
    Federated,
    MetadataToken,
    NotFound,
    StoreError,
    _message,
    load_config,
    on_cloud_run,
)

RUN_API = "https://run.googleapis.com/v2"
LOGGING_API = "https://logging.googleapis.com/v2"
CONSOLE = "https://console.cloud.google.com"
DEFAULTS = {"region": "us-east1", "job": "cinema-apply"}
INPUTS = ("FILM", "DRAFT", "DRY_RUN", "BUDGET_USD", "DEPENDENTS")  # the only environment a run may set
MAX_BUDGET_USD = 50.0      # the most one run may be given to spend
REPORTS = "renders/runs"   # <area>/<film>/<execution>.json: what each run did (the job writes it, the site reads it)
LOG_TAIL = 200             # log lines the site is sent
LOG_DAYS = 7               # how far back a log is looked for when no start is given
AREAS = ("films", "experiments")
REF = re.compile(r"(films|experiments)/([A-Za-z0-9][A-Za-z0-9_.-]{0,100})(?:@([1-9][0-9]{0,5}))?")
EXECUTION = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
PROJECT = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
REGION = re.compile(r"[a-z]+-[a-z]+[0-9]{1,2}")
JOB = re.compile(r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
BUDGET_TEXT = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6})?")
STAMP = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(\.[0-9]{1,9})?Z")
TRUE, FALSE = ("true", "1", "yes", "on"), ("false", "0", "no", "off")


class InputError(StoreError, ValueError):
    """A run's inputs are not what the job takes: said so that the person can put them right (400)."""

    def __init__(self, message: str):
        StoreError.__init__(self, 400, message)


class Busy(StoreError):
    """The film has a run going already (409)."""

    def __init__(self, message: str, execution: str | None = None):
        super().__init__(409, message)
        self.execution = execution


# ---------------------------------------------------------------------------------------------- settings
def settings(cfg: dict | None = None) -> dict:
    """studio/store.json's "cloudRun" section (scripts/setup_cloud_run.sh prints it), with defaults and the project.
    configured: the section is there and the project is known (else the site offers no Cloud Run runs)."""
    cfg = cfg if cfg is not None else (load_config() or {})
    section = cfg.get("cloudRun") if isinstance(cfg.get("cloudRun"), dict) else {}
    cr = {**DEFAULTS, **{k: v for k, v in section.items() if isinstance(v, str) and v}}
    cr["project"] = cfg.get("project") or None
    cr["configured"] = bool(section) and bool(cr["project"])
    return cr


def execution_link(cr: dict, execution: str) -> str:
    """The execution's page in the Cloud console (its tasks, its logs)."""
    return f"{CONSOLE}/run/jobs/executions/details/{cr['region']}/{execution}/tasks?project={cr['project']}"


# ---------------------------------------------------------------------------------------------- inputs
def _show(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def _flag(name: str, value, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in TRUE:
        return True
    if isinstance(value, str) and value.lower() in FALSE:
        return False
    raise InputError(f"{name} must be true or false, not {_show(value)}")


def _budget(value, required: bool) -> str:
    if value is None or value == "":
        if required:
            raise InputError(f"BUDGET_USD is needed for a run that spends (DRY_RUN=false): the most it may spend, in "
                             f"dollars, above 0 and at most {MAX_BUDGET_USD:g}")
        return ""
    if isinstance(value, bool):
        usd = math.nan
    elif isinstance(value, (int, float)) or isinstance(value, str) and BUDGET_TEXT.fullmatch(value):
        usd = float(value)
    else:
        usd = math.nan
    if not math.isfinite(usd) or not 0 < round(usd, 2) <= MAX_BUDGET_USD:
        raise InputError(f"BUDGET_USD is dollars, above 0 and at most {MAX_BUDGET_USD:g} (e.g. 5 or 12.50), "
                         f"not {_show(value)}")
    return f"{round(usd, 2):.2f}"


def check_inputs(values) -> dict:
    """A run's inputs, checked as strictly as the job checks them: the site before it starts a run, the job before it
    runs anything. `values`: a mapping (a run's inputs, or the job's whole environment: only INPUTS are read).
    -> the inputs as the job is given them (every one a string); raises InputError with a sentence to act on."""
    film = values.get("FILM")
    if film is None or film == "":
        raise InputError("FILM is needed: films/<id> or experiments/<id>, with @<version> to run that version's own "
                         "asks (e.g. films/tianmu or films/tianmu@3)")
    m = REF.fullmatch(film) if isinstance(film, str) else None
    if m is None or ".." in film:
        raise InputError("FILM must be films/<id> or experiments/<id>, optionally with @<version>; an id is letters, "
                         f"digits, _ . - and starts with a letter or digit. Not {_show(film)}")
    draft = _flag("DRAFT", values.get("DRAFT"))
    if draft and m[3]:
        raise InputError("DRAFT runs the film's open draft: give FILM without @<version>")
    dry = _flag("DRY_RUN", values.get("DRY_RUN"), default=True)
    budget = _budget(values.get("BUDGET_USD"), required=not dry)
    dependents = _flag("DEPENDENTS", values.get("DEPENDENTS"))
    yes = {True: "true", False: "false"}
    return {"FILM": film, "DRAFT": yes[draft], "DRY_RUN": yes[dry], "BUDGET_USD": budget, "DEPENDENTS": yes[dependents]}


def inputs_for(area: str, film: str, *, version: int | None = None, draft: bool = False, budget=None,
               dry_run: bool = True, dependents: bool = False) -> dict:
    """A run's inputs from the site's terms (desk.pending: draft, version), checked."""
    if version is not None and (isinstance(version, bool) or not isinstance(version, int)):
        raise InputError(f"a version is a whole number, not {_show(version)}")
    ref = f"{area}/{film}" + ("" if draft or not version else f"@{version}")
    return check_inputs({"FILM": ref, "DRAFT": draft, "DRY_RUN": dry_run,
                         "BUDGET_USD": "" if budget is None else budget, "DEPENDENTS": dependents})


def target(inputs: dict) -> tuple[str, str, int | None]:
    """(area, film, version or None) of checked inputs."""
    m = REF.fullmatch(inputs["FILM"])
    return m[1], m[2], int(m[3]) if m[3] else None


def command(inputs: dict, work: str, report: str | None = None) -> list[str]:
    """The apply command line the job runs (after `python`) for these inputs. FILM always starts with films/ or
    experiments/, so no input can become an option of its own."""
    i = check_inputs(inputs)
    argv = ["-m", "studio.webapp", "apply", i["FILM"]]
    if i["DRAFT"] == "true":
        argv.append("--draft")
    argv += ["--work", work]
    if i["BUDGET_USD"]:
        argv += ["--budget", i["BUDGET_USD"]]
    if i["DRY_RUN"] == "false":
        argv.append("--yes")
    if i["DEPENDENTS"] == "true":
        argv.append("--dependents")
    if report:
        argv += ["--report", report]
    return argv


def report_name(area: str, film: str, execution: str) -> str:
    check_execution(execution)
    if area not in AREAS or not REF.fullmatch(f"{area}/{film}") or ".." in film:
        raise InputError(f"not a film: {_show(f'{area}/{film}')}")
    return f"{REPORTS}/{area}/{film}/{execution}.json"


def read_report(bucket, area: str, film: str, execution: str) -> dict | None:
    """What a run did, as the job saved it (None: not saved, or not yet)."""
    try:
        got = bucket.read_json(report_name(area, film, execution))
    except NotFound:
        return None
    return got if isinstance(got, dict) else None


def check_execution(execution) -> str:
    if not isinstance(execution, str) or not EXECUTION.fullmatch(execution):
        raise InputError(f"not an execution name: {_show(execution)}")
    return execution


def _epoch(text) -> float | None:
    """Google's RFC 3339 time (UTC, nanoseconds) -> seconds since 1970, to the microsecond."""
    m = STAMP.fullmatch(text) if isinstance(text, str) else None
    if not m:
        return None
    whole = calendar.timegm(time.strptime(m[1], "%Y-%m-%dT%H:%M:%S"))
    return whole + (float("0" + m[2][:7]) if m[2] else 0.0)


def _iso(text) -> str | None:
    """Google's time as the site writes times: 2026-12-15T10:00:00Z."""
    m = STAMP.fullmatch(text) if isinstance(text, str) else None
    return f"{m[1]}Z" if m else None


# ---------------------------------------------------------------------------------------------- HTTP
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):  # Google's APIs do not redirect; the token never follows one elsewhere
        return None


_OPENER = urllib.request.build_opener(_NoRedirect())


def _http(method: str, url: str, headers: dict, data: bytes | None, timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read() or b""
        except (OSError, http.client.HTTPException):
            return e.code, b""
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        raise StoreError(502, f"could not reach Google: {e}") from None


def default_token(cfg: dict, env=None):
    """The sign-in that fits where this runs: CINEMA_GCS_TOKEN (Cloud Shell: gcloud auth print-access-token); the
    site's keyless sign-in on Vercel (the storage account); the job's own account on Cloud Run; else None. On the
    site, pass the bucket's token instead (CloudRun(bucket=...)), so both share one."""
    env = os.environ if env is None else env
    token = (env.get("CINEMA_GCS_TOKEN") or "").strip()
    if token:
        return token
    if env.get("VERCEL"):
        return Federated(cfg, VERCEL_TOKEN)
    if on_cloud_run(env):
        return MetadataToken()
    return None


# ---------------------------------------------------------------------------------------------- the API
class CloudRun:
    """The job's executions through the Cloud Run Admin API (v2), their logs through Cloud Logging, and their reports
    in the bucket. token: an access token or a function returning one; bucket: the site's Bucket (its token is used
    when none is given; reports are read from it); http(method, url, headers, data, timeout) -> (status, body)
    stands in for the network in tests. region/job: what to use instead of studio/store.json's "cloudRun" (the job
    itself knows them from Cloud Run)."""

    def __init__(self, cfg: dict | None = None, *, token=None, bucket=None, http=None, region: str | None = None,
                 job: str | None = None, timeout: float = 15.0, retries: int = 2, sleep=time.sleep, env=None,
                 clock=time.time):
        self.cfg = cfg if cfg is not None else (load_config(env=env) or {})
        self.cr = settings(self.cfg)
        if region or job:
            self.cr.update({k: v for k, v in (("region", region), ("job", job)) if v})
            self.cr["configured"] = bool(self.cr["project"])
        if not self.cr["configured"]:
            raise StoreError(500, "Runs on Cloud Run are not set up: the owner runs scripts/setup_cloud_run.sh once "
                                  "and adds the \"cloudRun\" line it prints to studio/store.json (docs/CLOUD_RUN.md)")
        for key, shape in (("project", PROJECT), ("region", REGION), ("job", JOB)):
            if not isinstance(self.cr.get(key), str) or not shape.fullmatch(self.cr[key]):
                raise StoreError(500, f"studio/store.json: {_show(self.cr.get(key))} is not a Cloud Run {key} name")
        self.bucket = bucket
        if token is None and bucket is not None:
            token = bucket.token
        self.token = token if token is not None else default_token(self.cfg, env)
        self.http = http or _http
        self.timeout, self.retries, self.sleep, self.clock = timeout, retries, sleep, clock

    @property
    def job_path(self) -> str:
        return f"projects/{self.cr['project']}/locations/{self.cr['region']}/jobs/{self.cr['job']}"

    def _bearer(self) -> str:
        token = self.token() if callable(self.token) else self.token
        if not token:
            raise StoreError(401, "no Google sign-in for Cloud Run: on the site it is the bucket's keyless sign-in; "
                                  "in Cloud Shell, CINEMA_GCS_TOKEN=$(gcloud auth print-access-token)")
        return token

    def _refusal(self, status: int, body: bytes, what: str) -> StoreError:
        msg = _message(status, body)
        if status == 401:
            return StoreError(401, f"{what} refused the sign-in ({msg}): the token is missing or has expired")
        if status == 403:
            return StoreError(403, f"{what}: this account may not do that ({msg}). scripts/setup_cloud_run.sh gives "
                                   "the site's storage account roles/run.jobsExecutorWithOverrides on the job and "
                                   "roles/run.viewer and roles/logging.viewer; run it again if one is missing")
        if status == 404:
            return StoreError(404, f"{what}: not found ({msg}). Is there a job {self.cr['job']} in {self.cr['region']}"
                                   f" of {self.cr['project']}? scripts/setup_cloud_run.sh makes it, and the "
                                   "\"cloudRun\" line in studio/store.json names it")
        if status == 429:
            return StoreError(429, f"{what} is busy (Google's quota, {msg}): try again in a minute")
        return StoreError(status if status in (400, 409) else 502, f"{what}: {msg}")

    def _call(self, method: str, url: str, *, params: dict | None = None, body: dict | None = None,
              retry: bool = True, what: str = "Cloud Run") -> dict:
        """One API call, tried again on a dropped connection, 429 or 5xx only when `retry` (never for a call that
        starts a run: starting one twice would pay twice)."""
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = None if body is None else json.dumps(body).encode("utf-8")
        last = None
        for attempt in range(1 + (self.retries if retry else 0)):
            headers = {"Authorization": f"Bearer {self._bearer()}"}
            if data is not None:
                headers["Content-Type"] = "application/json"
            try:
                status, raw = self.http(method, url, headers, data, self.timeout)
            except StoreError as e:
                last = StoreError(502, f"{what} did not answer ({e.message})")
                if retry:
                    self.sleep(0.5 * 2 ** attempt)
                continue
            if status == 200:
                try:
                    return json.loads(raw.decode("utf-8")) if raw.strip() else {}
                except (ValueError, UnicodeDecodeError):
                    raise StoreError(502, f"{what} answered with something that is not JSON") from None
            last = self._refusal(status, raw, what)
            if retry and (status == 429 or status >= 500):
                self.sleep(0.5 * 2 ** attempt)
                continue
            raise last
        raise last or StoreError(502, f"{what} did not answer")

    # ---- executions
    def start(self, inputs: dict) -> dict:
        """Start one execution with these inputs (only INPUTS; checked first). -> the execution, as status() gives
        it. Not tried again if no answer comes: the run may have started, and the site's Runs page tells."""
        stray = sorted(k for k in inputs if k not in INPUTS)
        if stray:
            raise InputError(f"not an input of the job: {', '.join(_show(k) for k in stray)} "
                             f"(it takes {', '.join(INPUTS)})")
        inputs = check_inputs(inputs)
        env = [{"name": k, "value": inputs[k]} for k in INPUTS]
        try:
            op = self._call("POST", f"{RUN_API}/{self.job_path}:run", retry=False, what="Cloud Run",
                            body={"overrides": {"containerOverrides": [{"env": env}], "taskCount": 1}})
        except StoreError as e:
            if e.status == 502:
                raise StoreError(502, f"{e.message}. The run may or may not have started: look at the film's runs "
                                      "before starting it again") from None
            raise
        meta = op.get("metadata") if isinstance(op.get("metadata"), dict) else {}
        if not str(meta.get("name") or "").rsplit("/", 1)[-1]:
            raise StoreError(502, "Cloud Run started the job but did not name the execution: look at the film's runs")
        return self.view(meta, inputs)

    def status(self, execution: str) -> dict:
        check_execution(execution)
        return self.view(self._call("GET", f"{RUN_API}/{self.job_path}/executions/{execution}"))

    def list(self, limit: int = 20) -> list[dict]:
        """The job's newest executions (Cloud Run lists them newest first), as status() gives them."""
        out: list = []
        token = None
        while len(out) < limit:
            params = {"pageSize": str(min(100, limit - len(out)))}
            if token:
                params["pageToken"] = token
            b = self._call("GET", f"{RUN_API}/{self.job_path}/executions", params=params)
            out += [self.view(e) for e in b.get("executions") or [] if isinstance(e, dict)]
            token = b.get("nextPageToken")
            if not token:
                break
        return out[:limit]

    def cancel(self, execution: str) -> dict:
        """Stop an execution: Cloud Run sends the job SIGTERM, which stops apply (docs/CLOUD_RUN.md, Stopping)."""
        check_execution(execution)
        self._call("POST", f"{RUN_API}/{self.job_path}/executions/{execution}:cancel", body={})
        return self.status(execution)

    def active(self, area: str, film: str, *, paid_only: bool = False, limit: int = 50) -> list[dict]:
        """Executions of this film not finished yet, newest first (paid_only: leaving out dry runs)."""
        return [e for e in self.list(limit) if e["running"] and (e["area"], e["id"]) == (area, film)
                and not (paid_only and e["dryRun"])]

    def logs(self, execution: str, since: str | None = None, limit: int = LOG_TAIL) -> dict:
        """An execution's log, from Cloud Logging (a few seconds behind the run). since: a time an earlier call gave
        as `until`: the lines after it, oldest first; without it, the last `limit` lines.
        -> {"lines": [...], "until": the newest line's time (for the next call), "more": more lines after these}"""
        check_execution(execution)
        if since is not None and (not isinstance(since, str) or not STAMP.fullmatch(since)):
            raise InputError("since is a time as Cloud Logging writes it (2026-12-15T10:00:00.123Z), "
                             f"not {_show(since)}")
        flt = (f'resource.type="cloud_run_job" AND resource.labels.job_name="{self.cr["job"]}" AND '
               f'labels."run.googleapis.com/execution_name"="{execution}"')
        if since:
            flt += f' AND timestamp>"{since}"'
        else:
            flt += ' AND timestamp>="' + time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                        time.gmtime(self.clock() - LOG_DAYS * 86400)) + '"'
        b = self._call("POST", f"{LOGGING_API}/entries:list", what="Cloud Logging", body={
            "resourceNames": [f"projects/{self.cr['project']}"], "filter": flt,
            "orderBy": "timestamp asc" if since else "timestamp desc", "pageSize": max(1, min(1000, int(limit)))})
        entries = [e for e in b.get("entries") or [] if isinstance(e, dict)]
        if not since:
            entries.reverse()
        lines, until = [], since
        for e in entries:
            text = e.get("textPayload")
            if text is None and isinstance(e.get("jsonPayload"), dict):
                text = e["jsonPayload"].get("message") or json.dumps(e["jsonPayload"], ensure_ascii=False)
            if text is not None:
                lines += str(text).rstrip("\n").split("\n")
            if isinstance(e.get("timestamp"), str) and STAMP.fullmatch(e["timestamp"]):
                until = e["timestamp"]
        return {"lines": lines[-max(1, int(limit)):] if not since else lines, "until": until,
                "more": bool(since and b.get("nextPageToken"))}

    def view(self, e: dict, inputs: dict | None = None) -> dict:
        """An execution as the site follows it, with its inputs (those it was started with)."""
        execution = str(e.get("name") or "").rsplit("/", 1)[-1]
        if inputs is None:
            inputs = {}
            for c in ((e.get("template") or {}).get("containers") or [])[:1]:
                inputs = {v["name"]: v.get("value", "") for v in c.get("env") or []
                          if isinstance(v, dict) and v.get("name") in INPUTS}
        try:
            inputs = check_inputs(inputs)
            area, film, version = target(inputs)
        except InputError:  # not a run this module started (the job run by hand without inputs, say)
            inputs, area, film, version = {}, None, None, None
        finished = _iso(e.get("completionTime"))
        tasks = int(e.get("taskCount") or 1)
        if finished:
            status = ("succeeded" if int(e.get("succeededCount") or 0) >= tasks else
                      "cancelled" if int(e.get("cancelledCount") or 0) else "failed")
        else:
            status = "running" if e.get("startTime") or int(e.get("runningCount") or 0) else "queued"
        failed = next((c.get("message") for c in e.get("conditions") or [] if isinstance(c, dict)
                       and c.get("type") == "Completed" and c.get("state") == "CONDITION_FAILED"), None)
        budget = inputs.get("BUDGET_USD")
        return {"execution": execution, "runner": "cloud-run", "film": inputs.get("FILM"), "area": area, "id": film,
                "version": version, "draft": inputs.get("DRAFT") == "true", "dryRun": inputs.get("DRY_RUN") != "false",
                "budget": float(budget) if budget else None, "dependents": inputs.get("DEPENDENTS") == "true",
                "status": status, "running": not finished, "created": _iso(e.get("createTime")),
                "started": _iso(e.get("startTime")), "finished": finished, "message": failed,
                "url": execution_link(self.cr, execution) if execution else None,
                "order": (_epoch(e.get("createTime")) or 0.0, execution)}

    # ---- the site's terms (hosted.py: the Runs page)
    def report(self, area: str, film: str, execution: str) -> dict | None:
        return read_report(self.bucket, area, film, execution) if self.bucket is not None else None

    def state(self, area: str, film: str, *, logs: bool = True) -> dict:
        """The film's newest run, in the shape of the local runner's (hosted.Runs.state): state (idle | running |
        done | failed), running, exit, started, finished, dryRun, command, log, from, version (the version it saved),
        nothing, label, skipped, notRun, failedAt, notSaved, refused; and execution, url, phase (queued | running |
        succeeded | failed | cancelled), message (Cloud Run's word on a failure), budget."""
        runs = [e for e in self.list(50) if (e["area"], e["id"]) == (area, film)]
        if not runs:
            return {"state": "idle", "running": False, "version": None, "from": None, "runner": "cloud-run"}
        e = runs[0]
        report = (self.report(area, film, e["execution"]) or {}) if not e["running"] else {}
        log = self.logs(e["execution"])["lines"] if logs else []
        return self._state_of(e, report, log)

    def _state_of(self, e: dict, report: dict, log: list) -> dict:
        code = report.get("exit")
        if not isinstance(code, int) or isinstance(code, bool):
            code = None if e["running"] else 0 if e["status"] == "succeeded" else 1
        saved = report.get("saved")
        refused = report.get("refused")
        if not refused and not report and e["status"] in ("failed", "cancelled"):
            refused = e["message"] or f"the execution {e['status']} before it saved its report (see its log)"
        shown = ["python", "-m", "studio.webapp", "apply", e["film"] or "?"] + (["--draft"] if e["draft"] else []) \
            + (["--budget", f"{e['budget']:g}"] if e["budget"] else []) + ([] if e["dryRun"] else ["--yes"]) \
            + (["--dependents"] if e["dependents"] else [])
        return {"state": "running" if e["running"] else "done" if code == 0 else "failed", "running": e["running"],
                "exit": code, "started": e["started"] or e["created"], "finished": e["finished"], "dryRun": e["dryRun"],
                "command": " ".join(shown) + f"  (Cloud Run, {e['execution']})", "log": log,
                "from": report.get("from") if isinstance(report.get("from"), int) else e["version"],
                "version": saved if isinstance(saved, int) and not isinstance(saved, bool) else None,
                "nothing": bool(report.get("nothing")), "label": report.get("label"),
                "skipped": [x for x in report.get("skipped") or [] if isinstance(x, dict)],
                "notRun": [x for x in report.get("local") or [] if isinstance(x, str)],
                "failedAt": report.get("failedAt"), "notSaved": report.get("notSaved"), "refused": refused,
                "cancelled": e["status"] == "cancelled" or bool(report.get("cancelled")),
                "runner": "cloud-run", "execution": e["execution"], "url": e["url"], "phase": e["status"],
                "message": e["message"], "budget": e["budget"]}

    def start_film(self, area: str, film: str, *, draft: bool, version: int, budget=None, dry_run: bool = True,
                   dependents: bool = False) -> dict:
        """Start the film's run as the site asks for it (desk.pending's draft and version), one run per film at a
        time (Busy while one is going, dry or not). -> the run's state, as state() gives it."""
        going = self.active(area, film)
        if going:
            raise Busy(f"{area}/{film} is being run already ({going[0]['execution']}, {going[0]['status']}); wait "
                       "for it to finish, or stop it", going[0]["execution"])
        e = self.start(inputs_for(area, film, version=None if draft else version, draft=draft, budget=budget,
                                  dry_run=dry_run, dependents=dependents))
        return self._state_of(e, {}, [])

    def cancel_film(self, area: str, film: str) -> list[dict]:
        """Stop every run of the film that is going. -> those executions, as they are now."""
        return [self.cancel(e["execution"]) for e in self.active(area, film)]


# ---------------------------------------------------------------------------------------------- command line
def _line(e: dict) -> str:
    what = e["film"] or "(no inputs)"
    what += " (draft)" if e["draft"] else ""
    what += " dry run" if e["dryRun"] else f" up to ${e['budget']:g}" if e["budget"] else ""
    return f"{e['execution']:<28} {e['status']:<10} {e['created'] or '-':<21} {what}"


def main(argv=None, cloud: CloudRun | None = None, out=print) -> int:
    ap = argparse.ArgumentParser(prog="python -m studio.webapp.cloudrun", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="start a run of a film's asks and picks on Cloud Run (a dry run without --yes)")
    s.add_argument("ref", help="films/<id>[@N] or experiments/<id>[@N]")
    s.add_argument("--draft", action="store_true", help="the film's open draft")
    s.add_argument("--budget", default="", help=f"dollars the run may spend (at most {MAX_BUDGET_USD:g})")
    s.add_argument("--yes", action="store_true", help="spend: without it, a dry run")
    s.add_argument("--dependents", action="store_true", help="also remake what the asks invalidate")
    s.add_argument("--check", action="store_true", help="check the inputs and print the command; start nothing")
    s = sub.add_parser("state", help="a film's newest run, as the site shows it")
    s.add_argument("ref")
    s = sub.add_parser("list")
    s.add_argument("--limit", type=int, default=20)
    for name in ("status", "logs", "cancel"):
        s = sub.add_parser(name)
        s.add_argument("execution")
        if name == "logs":
            s.add_argument("--since", default=None)
            s.add_argument("--tail", type=int, default=LOG_TAIL)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "start":
            inputs = check_inputs({"FILM": a.ref, "DRAFT": a.draft, "DRY_RUN": not a.yes, "BUDGET_USD": a.budget,
                                   "DEPENDENTS": a.dependents})
            if a.check:
                out("ok: python " + " ".join(command(inputs, "<run folder>")))
                return 0
            cloud = cloud or CloudRun()
            e = cloud.start(inputs)
            out(f"started {e['execution']}\n  {e['url']}")
            return 0
        cloud = cloud or CloudRun()
        if a.cmd == "state":
            m = REF.fullmatch(a.ref)
            if not m or m[3]:
                raise InputError("give the film as films/<id> or experiments/<id>")
            out(json.dumps(cloud.state(m[1], m[2]), indent=1, ensure_ascii=False))
        elif a.cmd == "list":
            for e in cloud.list(a.limit):
                out(_line(e))
        elif a.cmd == "status":
            e = cloud.status(a.execution)
            out(_line(e))
            out(f"  {e['url']}" + (f"\n  {e['message']}" if e["message"] else ""))
            return 0 if e["status"] in ("queued", "running", "succeeded") else 1
        elif a.cmd == "logs":
            for line in cloud.logs(a.execution, a.since, a.tail)["lines"]:
                out(line)
        elif a.cmd == "cancel":
            out(_line(cloud.cancel(a.execution)))
    except StoreError as e:
        print(f"[cloudrun] {e.message}", file=sys.stderr)
        return 2 if isinstance(e, InputError) else 1
    return 0


__all__ = [
    "INPUTS",
    "MAX_BUDGET_USD",
    "Busy",
    "CloudRun",
    "InputError",
    "check_inputs",
    "command",
    "default_token",
    "execution_link",
    "inputs_for",
    "read_report",
    "report_name",
    "settings",
    "target",
]


if __name__ == "__main__":
    sys.exit(main())
