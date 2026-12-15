"""The Cloud Run job's entry point (docs/CLOUD_RUN.md): one `python -m studio.webapp apply` of one film, for the site.

    python -E -u -m studio.webapp.job          the image's entry point (cloudrun/Dockerfile); it takes no arguments

Its inputs are the execution's environment overrides (studio/webapp/cloudrun.py: FILM, DRAFT, DRY_RUN, BUDGET_USD,
DEPENDENTS), checked here again as strictly as the site checks them before it starts a run. Then:
 1. a run that spends steps aside while an earlier execution of the job is spending on the same film. The site
    refuses a second run itself; this covers two presses at once: of two runs started together, the later one stops
    before it spends anything. If the job cannot list its executions, it says so and goes on;
 2. apply runs in a subprocess, in a new work folder, with an environment of its own: the provider keys, the paths
    and Cloud Run's own variables, and nothing else (no override reaches it). Its output goes straight into the job's,
    which Cloud Logging keeps;
 3. what it did (its --report, with the exit code, the execution and the inputs) is saved in the bucket as
    renders/runs/<area>/<film>/<execution>.json, which the site reads;
 4. the job ends with apply's exit code: 0 done (saved, nothing to save, or a dry run), 1 sent but not ended well,
    2 refused (nothing spent). Cancelling the execution stops apply (the job passes SIGTERM on), and the report says
    so: what apply had made by then is not saved (docs/CLOUD_RUN.md, "Stopping a run").
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .. import ROOT
from ..gcs import (
    METADATA,
    PreconditionFailed,
    StoreError,
    _metadata_get,
    load_config,
    on_cloud_run,
    open_bucket,
)
from .cloudrun import (
    EXECUTION,
    REF,
    CloudRun,
    InputError,
    check_inputs,
    command,
    report_name,
    target,
)

# What apply and the steps it runs are given of the job's environment: the provider keys (Secret Manager), the paths,
# where the models are, the commit the image was built from, and Cloud Run's own variables. Nothing else.
KEEP = ("PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR", "CINEMA_MODELS", "CINEMA_COMMIT", "GEMINI_API_KEY", "FAL_KEY",
        "CLOUD_RUN_JOB", "CLOUD_RUN_EXECUTION", "CLOUD_RUN_TASK_INDEX", "CLOUD_RUN_TASK_ATTEMPT",
        "CLOUD_RUN_TASK_COUNT")


def child_env(env) -> dict:
    """The environment apply runs in (see KEEP): unbuffered, so its lines reach the log as they come, and with the
    models' hub offline (every model is in the image)."""
    out = {k: env[k] for k in KEEP if env.get(k)}
    out.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    out.update({"PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1"})
    return out


def run_apply(argv: list[str], env: dict, cwd: Path = ROOT) -> int:
    """Run `python <argv>` from the repository, its output straight into the job's. SIGTERM (a cancelled execution,
    or its time running out) is passed on to it. -> its exit code (negative: the signal that stopped it)."""
    proc = subprocess.Popen([sys.executable, *argv], cwd=str(cwd), env=env, stdin=subprocess.DEVNULL)

    def stop(signum, _frame):
        print(f"stopping apply: signal {signum} (the execution was cancelled, or its time ran out)", flush=True)
        try:
            proc.send_signal(signal.SIGTERM)
        except OSError:
            pass
    try:
        old = signal.signal(signal.SIGTERM, stop)
    except ValueError:  # not the main thread
        old = None
    try:
        return proc.wait()
    finally:
        if old is not None:
            signal.signal(signal.SIGTERM, old)


def region_here(cfg: dict, get=None) -> str | None:
    """The region this job runs in: the metadata server's word, else studio/store.json's "cloudRun"."""
    try:
        status, body = (get or _metadata_get)(f"{METADATA}/instance/region")
        if status == 200:
            return body.decode("utf-8", "replace").strip().rsplit("/", 1)[-1] or None
    except StoreError:
        pass
    section = cfg.get("cloudRun") if isinstance(cfg.get("cloudRun"), dict) else {}
    return section.get("region") or None


def earlier_runs(cloud: CloudRun, area: str, film: str, execution: str) -> list[dict]:
    """Executions of the job that are spending on this film and were started before this one (of two started
    together, each sees the other: the later one, by start time and then by name, is the one that stops)."""
    mine, others = None, []
    for e in cloud.list(50):
        if e["execution"] == execution:
            mine = e
        elif e["running"] and not e["dryRun"] and (e["area"], e["id"]) == (area, film):
            others.append(e)
    if mine is None:  # this execution is not listed (yet): every other one counts
        return others
    return [e for e in others if e["order"] < mine["order"]]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def main(argv=None, env=None, *, runner=None, bucket=None, cloud=None, get=None, log=None) -> int:
    """runner(argv, env) -> exit code runs apply (tests stand in for it, as for bucket, cloud and get)."""
    env = dict(os.environ if env is None else env)
    argv = sys.argv[1:] if argv is None else list(argv)
    say = log or (lambda m: print(m, flush=True))
    if argv:
        say("refused: this job takes no arguments; a run's inputs are its environment (FILM, DRAFT, DRY_RUN, "
            "BUDGET_USD, DEPENDENTS: docs/CLOUD_RUN.md)")
        return 2
    execution = env.get("CLOUD_RUN_EXECUTION") or ""
    if not EXECUTION.fullmatch(execution):
        execution = "local-" + time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    safe = child_env(env)
    opened: list = [bucket]

    def store():
        if opened[0] is None:
            opened[0] = open_bucket(env=safe)  # never CINEMA_GCS_TOKEN or CINEMA_STORE from an override
        return opened[0]

    def save(area: str, film: str, report: dict):
        name = report_name(area, film, execution)
        try:
            b = store()
            b.upload(name, data=json.dumps(report, ensure_ascii=False, indent=1, default=str).encode("utf-8"),
                     create_only=True, ctype="application/json")
            say(f"report saved: gs://{b.name}/{name}")
        except PreconditionFailed:
            say(f"a report of this execution is there already: gs://{store().name}/{name}")
        except (StoreError, OSError) as e:
            say(f"the report was not saved: {getattr(e, 'message', None) or e}")

    try:
        inputs = check_inputs(env)
    except InputError as e:
        say(f"refused: {e.message}")
        m = REF.fullmatch(env.get("FILM") or "")
        if m and ".." not in m[0]:
            save(m[1], m[2], {"refused": e.message, "exit": 2, "execution": execution, "finished": _now()})
        return 2
    area, film, _ = target(inputs)
    dry = inputs["DRY_RUN"] == "true"
    say(f"cinema-apply {execution}: {inputs['FILM']}" + (" (its open draft)" if inputs["DRAFT"] == "true" else "")
        + (", a dry run" if dry else f", spending at most ${inputs['BUDGET_USD']}")
        + (", with what the asks invalidate" if inputs["DEPENDENTS"] == "true" else "")
        + (f"; code {env['CINEMA_COMMIT'][:12]}" if env.get("CINEMA_COMMIT") else ""))
    base = {"execution": execution, "inputs": inputs, "commit": env.get("CINEMA_COMMIT") or None, "started": _now()}

    if not dry and (cloud is not None or on_cloud_run(env)):
        try:
            if cloud is None:
                cfg = load_config(env=safe) or {}
                cloud = CloudRun(cfg, token=store().token, region=region_here(cfg, get), job=env.get("CLOUD_RUN_JOB"))
            earlier = earlier_runs(cloud, area, film, execution)
        except StoreError as e:
            say(f"could not see the job's other executions ({e.message}); going on (the site refuses a second run "
                "of a film itself)")
            earlier = []
        if earlier:
            why = (f"{area}/{film} is being run already by {earlier[0]['execution']} (started "
                   f"{earlier[0]['created']}): this run stopped before it spent anything")
            say(f"refused: {why}")
            save(area, film, {**base, "refused": why, "exit": 2, "finished": _now()})
            return 2

    root = Path(tempfile.mkdtemp(prefix="cinema-run-"))
    report_path = root / "report.json"
    try:
        argv = command(inputs, str(root / "work"), str(report_path))
        say("$ python " + " ".join(argv))
        code = (runner or run_apply)(argv, safe)
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report = None
        if not isinstance(report, dict):
            report = {"refused": "the run stopped before it wrote its report (see its log)"}
        if code < 0:
            report.setdefault("notSaved", f"apply was stopped (signal {-code}): the execution was cancelled or its "
                                          "time ran out, and what it had made was not saved")
            report["cancelled"] = True
            code = 1
        save(area, film, {**report, **base, "exit": code, "finished": _now()})
    finally:
        shutil.rmtree(root, ignore_errors=True)
    say(f"done: exit code {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
