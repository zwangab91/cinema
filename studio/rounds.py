"""A film's review rounds as records: each round's head, the round log notes/ROUNDS.md, the secrets scan, the
conversation record, and each round's two saves with their checks (CLAUDE.md, "Goal loops").

Tianmu kept its rounds with scripts in a session's scratchpad (round_log.py, session_log.py, retake_saves20.py,
save_when_token20.sh), each with its paths, refs and version numbers written in. Here they take the film as an
argument, and everything they write is a text file of the work folder's notes, so it goes up with every save:

    notes/rounds/r<N>.md            the round's head, written by hand: what it is for, the owner's words, decisions
    notes/rounds/r<N>.json          when it started (its window for the spend), its title
    notes/rounds/r<N>.saved.json    the round's two versions and their verify results (goes up with the next save)
    notes/ROUNDS.md                 the log, made again from all of the above, the fixes and the verdicts
    notes/old/ROUNDS.r<N>pre.md     the log as it was before round N first made it again

    python -m studio.rounds start films/x --round N [--work W] [--title TEXT]
    python -m studio.rounds log films/x [--round N] [--work W]
    python -m studio.rounds scan PATH... [--pattern REGEX ...]
    python -m studio.rounds session --transcript FILE.jsonl --out DIR [--session ID]
    python -m studio.rounds save films/x --round N --ref AREA/ID --review-folder DIR --review-ref AREA/ID2 \\
        --what TEXT [--review-what TEXT] [--note TEXT] [--by NAME] [--link URL] [--review-link URL] \\
        [--session ID] [--transcript FILE.jsonl] [--work W] [--keep-renders] [--render REL ...] \\
        [--retain-review FILE.json] [--staged-media FILE.json] [--rehearse] [--dry-run]
    python -m studio.rounds check films/x [--work W]

log puts together, per round: its head; the fixes made in it (the film's fixes.json log, studio.fixes); its gates
and verdicts, the call per shot and the to-do list (studio.review); what was spent in it (the journal's spend.json,
placed in the round by each attempt's created_at, and the paid calls outside the plan in services.json, by route and
unit, estimates apart from confirmed charges); and what was saved. Then the totals over every round.

save does the round's end in order: the log made again; the film's exports made again (store.refresh_film); the
secrets scan of every record and text file of both saves (any hit stops it, and nothing is saved); the work folder
saved, then the review folder (the companion record: verdict evidence, old copies, scripts, logs, the conversation
record); verify --download on both, each also compared with what is on disk; then r<N>.saved.json. --rehearse does all
of it against the offline stand-in bucket (tests/gcs_fake.py) and writes r<N>.rehearsal.json instead; --dry-run
reads the real bucket and writes nothing there.

check is the end-of-round list: the secrets scan of the work folder's notes and the film's folder, the film loads
with its fixes, notes/ROUNDS.md is current, and the docs check (tests/test_docs.py) where there is one.
"""
from __future__ import annotations

import argparse
import calendar
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from . import ROOT
from .review import dump, load_json, now_iso, write_kept
from .routes import FilmError

ROUND_FILE = re.compile(r"^r(\d+)\.json$")
BINARY = (".mp4", ".mov", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".wav", ".mp3", ".flac", ".ogg",
          ".m4a", ".npz", ".npy", ".onnx", ".pt", ".safetensors", ".zip", ".gz")
SCAN_MAX = 64 << 20       # a text file larger than this is not read by the scan (it says so)

# The secrets scan (CLAUDE.md; .claude/skills/film-studio/reference/17-operations-and-safety.md, "The secrets scan").
# Written with brackets so that this file does not match itself; the brackets do not change what they match. "sk-"
# is matched at the start of a word only ("task-notification" is not a key) and with - and _ after it (sk-proj-...).
# A token, a key and an address are matched by their shape, not by their prefix alone: a round's notes and its
# conversation record quote the scan itself ("grep for ya29., AIza, gmail.com"), and that is not a secret. Anything
# longer than a few characters after the prefix is caught, which is shorter than any real token or key (and shorter
# than what the scrub below takes out, so what the scrub misses the scan still stops).
PATTERNS = (
    ("a Google access token", r"y[a]29\.[A-Za-z0-9_-]{4}"),
    ("a Google API key", r"A[I]za[0-9A-Za-z_-]{4}"),
    ("a secret key", r"\bs[k]-[A-Za-z0-9_-]{8}"),
    ("a private key", r"BEGI[N] [A-Z ]*KEY"),
    ("an email address", r"[A-Za-z0-9._%+-]@g[m]ail\.com"),
    ("a path into the home folder", r"/ro[o]t/"),
    ("a cloud project id", r"gen-lang-clien[t]"),
)
# The conversation record's scrubs: every address, key and token, the project id, paths into the home folder.
SCRUBS = (
    (r"-----BEGI[N] [A-Z ]*KEY-----.*?-----EN[D] [A-Z ]*KEY-----", "[key]"),
    (r"BEGI[N] [A-Z ]*KEY", "[key]"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[email]"),
    (r"y[a]29\.[A-Za-z0-9._-]+", "[token]"),
    (r"A[I]za[0-9A-Za-z_-]{10,}", "[key]"),
    (r"\bs[k]-[A-Za-z0-9_-]{8,}", "[key]"),
    (r"gen-lang-clien[t][A-Za-z0-9-]*", "[project]"),
    (r"/ro[o]t/\S*", "[path]"),
)
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


# ------------------------------------------------------------------------------------------------- the rounds
def rounds_dir(work) -> Path:
    return Path(work) / "notes" / "rounds"


def head_template(round_no: int, title: str | None) -> str:
    day = time.strftime('%d %b %Y', time.gmtime())
    return (f"## Round {round_no}: {title or '<what the round is for>'} ({day})\n\n"
            "- Asked by: <the owner's words, quoted, with [Oxxx]>, or the check that started it\n"
            "- What it is for: <...>\n"
            "- Checks and what each found: <check>: <finding>; evidence <file, frames or number>\n"
            "- Decisions: <who decided what>, the owner's words quoted (also in notes/decisions.md)\n"
            "- Still to do: <open items>\n")


def start(film, work, round_no: int, title: str | None = None) -> dict:
    """Open round N: its head to fill in (notes/rounds/r<N>.md) and its start (r<N>.json, the spend's window)."""
    d = rounds_dir(work)
    meta = d / f"r{int(round_no)}.json"
    if meta.exists():
        raise FilmError(f"round {round_no} was started already ({meta}); edit its head, r{round_no}.md")
    d.mkdir(parents=True, exist_ok=True)
    t = time.time()
    rec = {"round": int(round_no), "film": getattr(film, "SLUG", None), "title": title, "started": round(t, 3),
           "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))}
    head = d / f"r{int(round_no)}.md"
    if not head.exists():
        head.write_text(head_template(round_no, title), encoding="utf-8")
    meta.write_text(dump(rec), encoding="utf-8")
    decisions = Path(work) / "notes" / "decisions.md"
    if not decisions.exists():
        decisions.write_text("# Decisions\n\nWho decided what, round by round, with the owner's words quoted.\n",
                             encoding="utf-8")
    return rec


def known_rounds(work, fix_log=()) -> list:
    """Every round with a record: started, with gates or verdicts, or with fixes in the film's log."""
    found = set()
    d = rounds_dir(work)
    for f in d.glob("r*.json") if d.is_dir() else []:
        m = ROUND_FILE.match(f.name)
        if m:
            found.add(int(m[1]))
    r = Path(work) / "notes" / "review"
    for f in r.glob("r*") if r.is_dir() else []:
        if f.is_dir() and f.name[1:].isdigit():
            found.add(int(f.name[1:]))
    found.update(int(e["round"]) for e in fix_log if isinstance(e.get("round"), int))
    return sorted(found)


def _epoch(text) -> float | None:
    try:
        return float(calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def windows(work, numbers: list) -> dict:
    """{round: (start, end or None)}: from its start to the next round's start; None where a round was never started."""
    starts = {}
    for n in numbers:
        meta = load_json(rounds_dir(work) / f"r{n}.json") or {}
        t = meta.get("started") if isinstance(meta.get("started"), (int, float)) else _epoch(meta.get("started_at"))
        if t is not None:
            starts[n] = float(t)
    ordered = sorted(starts.items(), key=lambda x: x[1])
    out = {}
    for k, (n, t) in enumerate(ordered):
        out[n] = (t, ordered[k + 1][1] if k + 1 < len(ordered) else None)
    return out


# ----------------------------------------------------------------------------------------------------- spend
def spend(work) -> dict:
    """What the journal holds, each with its time: the plan's requests (spend.json, placed by their attempt's
    created_at) and the paid calls outside the plan (services.json)."""
    from . import ledger
    j = Path(work) / "journal"
    att = load_json(j / "attempts.json") or {}
    plan = []
    for r in load_json(j / "spend.json") or []:
        if not isinstance(r, dict):
            continue
        t = (att.get(r.get("attempt_id")) or {}).get("created_at") if isinstance(att, dict) else None
        if t is None:
            t = r.get("sent_at")
        plan.append({"at": t, "route": r.get("route") or "?", "unit": r.get("unit") or "?",
                     "amount": float(r.get("amount") or 0), "confirmed": bool(r.get("confirmed")),
                     "state": r.get("state")})
    services = [{"at": _epoch(s.get("at")), "kind": s["kind"], "route": s["route"], "unit": s["unit"],
                 "amount": float(s["amount"]), "confirmed": bool(s.get("confirmed")), "state": s["state"]}
                for s in ledger.read(work)]
    return {"plan": plan, "services": services}


def _group(rows, keys) -> list:
    by: dict = {}
    for r in rows:
        g = by.setdefault(tuple(r[k] for k in keys), {"n": 0, "estimated": 0.0, "confirmed": 0.0})
        g["n"] += 1
        g["confirmed" if r["confirmed"] else "estimated"] += r["amount"]
    return sorted(by.items())


def _within(rows, t0, t1) -> list:
    return [r for r in rows if r["at"] is not None and r["at"] >= t0 and (t1 is None or r["at"] < t1)]


def _units(rows) -> str:
    tot: dict = {}
    for r in rows:
        tot[r["unit"]] = tot.get(r["unit"], 0.0) + r["amount"]
    return ", ".join(f"{v:.2f} {k}" for k, v in sorted(tot.items())) or "nothing"


def spend_lines(plan_rows, service_rows) -> list:
    lines = []
    if plan_rows:
        lines += ["| Route | Unit | Requests | Estimated | Confirmed |", "|---|---|---|---|---|"]
        lines += [f"| `{r}` | {u} | {g['n']} | {g['estimated']:.2f} | {g['confirmed']:.2f} |"
                  for (r, u), g in _group(plan_rows, ("route", "unit"))]
    else:
        lines.append("No request of the plan was started.")
    if service_rows:
        lines += ["", "Paid calls outside the plan (journal/services.json):", "",
                  "| Kind | Route | Unit | Calls | Estimated | Confirmed |", "|---|---|---|---|---|---|"]
        lines += [f"| {k} | `{r}` | {u} | {g['n']} | {g['estimated']:.2f} | {g['confirmed']:.2f} |"
                  for (k, r, u), g in _group(service_rows, ("kind", "route", "unit"))]
    lines += ["", f"Total: {_units(plan_rows + service_rows)} (estimates unless confirmed by a provider's record)."]
    return lines


# ------------------------------------------------------------------------------------------------- the round log
def _change_words(e: dict) -> str:
    """A fix's change in a few words: which fields it sets, appends to or replaces."""
    ch = e.get("change") or {}
    if "new_cue" in ch:
        n = ch.get("new_cue") or {}
        return f"new cue after {n.get('after')}"
    before, after = ch.get("before"), ch.get("after")
    target = e.get("target") or ""
    if target.startswith(("value:", "merge:")):
        if isinstance(after, dict) and target.startswith("merge:"):
            new = sorted(k for k in after if not isinstance(before, dict) or before.get(k) != after[k])
            return "entries " + ", ".join(new) if new else "entries unchanged"
        return "value replaced"
    words = []
    b, a = before if isinstance(before, dict) else {}, after if isinstance(after, dict) else {}
    for part in ("set", "append", "replace"):
        x, y = b.get(part) or {}, a.get(part) or {}
        changed = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
        if changed:
            words.append(f"{part} " + ", ".join(changed))
    return "; ".join(words) or "no change"


def build_log(film, film_dir, work) -> str:
    """notes/ROUNDS.md, made from the heads, the fixes' log, the verdicts and the journal."""
    from . import fixes, review
    data = fixes.read(film_dir) or {}
    fix_log = [e for e in data.get("log") or [] if isinstance(e, dict)]
    numbers = known_rounds(work, fix_log)
    wins = windows(work, numbers)
    money = spend(work)
    title = getattr(film, "TITLE_EN", None) or getattr(film, "SLUG", "")
    out = [f"# Rounds: {title}", "",
           "Made by `python -m studio.rounds log` from the round heads (`notes/rounds/r<N>.md`, written by hand), the "
           "film's fixes (`fixes.json`, its log), the gates and verdicts (`notes/review/r<N>/`) and the journal "
           "(`journal/spend.json`, `journal/attempts.json`, `journal/services.json`). Edit the heads, not this file. "
           "The decisions, with the owner's words: `notes/decisions.md`.", ""]
    for n in numbers:
        head = rounds_dir(work) / f"r{n}.md"
        out.append(head.read_text(encoding="utf-8").rstrip() if head.exists() else
                   f"## Round {n}\n\n(No head: `python -m studio.rounds start {film_dir} --round {n}`.)")
        out += ["", f"### Fixes made in round {n} (fixes.json)", ""]
        mine = [e for e in fix_log if e.get("round") == n]
        if mine:
            out += ["| Target | By | Change | Note |", "|---|---|---|---|"]
            out += [f"| {e.get('target')} | {e.get('by')} | {_change_words(e)} | "
                    f"{str(e.get('note') or '').replace('|', '/')} |" for e in mine]
        else:
            out.append("None on record.")
        s = review.summary(film, work, n)
        out += ["", f"### Gates and verdicts in round {n} (notes/review/r{n}/)", ""]
        if s["shots"]:
            out += review.summary_lines(s)
            out += ["", "Calls: " + ", ".join(f"{k} {v}" for k, v in sorted(s["counts"].items())) + "."]
            if s["todo"]:
                out += ["", "To do:", ""] + review.todo_lines(s)
        else:
            out.append("None on record.")
        if n in wins:
            t0, t1 = wins[n]
            span = (f"from {time.strftime('%Y-%m-%d %H:%M', time.gmtime(t0))} UTC" +
                    (f" to {time.strftime('%Y-%m-%d %H:%M', time.gmtime(t1))} UTC" if t1 else ", still open"))
            out += ["", f"### Spend in round {n} ({span})", ""]
            out += spend_lines(_within(money["plan"], t0, t1), _within(money["services"], t0, t1))
        else:
            out += ["", f"### Spend in round {n}", "", "Not placed: the round was never started, so it has no window."]
        saved = load_json(rounds_dir(work) / f"r{n}.saved.json")
        out += ["", f"### Saved in round {n}", ""]
        if isinstance(saved, dict):
            for part in ("work", "review"):
                p = saved.get(part) or {}
                v = p.get("verify")
                out.append(f"- {p.get('ref')}: " + ("verify --download clean" if v == [] else
                                                     f"verify: {len(v)} problems" if isinstance(v, list) else
                                                     "not verified"))
        else:
            out.append("Not saved yet (`python -m studio.rounds save`).")
        out.append("")
    placed = [r for r in money["plan"] if r["at"] is not None]
    out += ["## Totals (every round, and what no round's window holds)", ""]
    out += spend_lines(money["plan"], money["services"])
    unplaced = len(money["plan"]) - len(placed)
    if unplaced:
        out += ["", f"{unplaced} spend records have no time (no attempt on record): counted in the totals only."]
    return "\n".join(out).rstrip() + "\n"


def write_log(film, film_dir, work, round_no: int | None = None) -> Path:
    """Make notes/ROUNDS.md again, keeping the old one as notes/old/ROUNDS.r<N>pre.md the first time round N does."""
    from . import fixes
    text = build_log(film, film_dir, work)
    path = Path(work) / "notes" / "ROUNDS.md"
    if round_no is None:
        numbers = known_rounds(work, (fixes.read(film_dir) or {}).get("log") or [])
        round_no = numbers[-1] if numbers else 0
    if path.exists() and path.read_text(encoding="utf-8") != text:
        old = Path(work) / "notes" / "old" / f"ROUNDS.r{int(round_no)}pre.md"
        if not old.exists():
            old.parent.mkdir(parents=True, exist_ok=True)
            old.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".ROUNDS.md.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


# ----------------------------------------------------------------------------------------------- the secrets scan
def project_id() -> str | None:
    """The cloud project's id, read from studio/store.json (or CINEMA_STORE), so that it is never written here."""
    for text in (os.environ.get("CINEMA_STORE"),):
        try:
            cfg = json.loads(text) if text else None
        except ValueError:
            cfg = None
        if isinstance(cfg, dict) and cfg.get("project"):
            return str(cfg["project"])
    cfg = load_json(ROOT / "studio" / "store.json")
    return str(cfg["project"]) if isinstance(cfg, dict) and cfg.get("project") else None


def patterns(extra=()) -> list:
    out = [(name, re.compile(p)) for name, p in PATTERNS]
    pid = project_id()
    if pid:
        out.append(("the project id", re.compile(re.escape(pid))))
    out += [("a pattern given", re.compile(p)) for p in extra]
    return out


def mask(name: str, hit: str) -> str:
    if name == "the project id":
        return "[the project id]"
    return hit[:4] + "..." + f"[{max(0, len(hit) - 4)} characters masked]"


def scan_text(text: str, where: str, pats=None) -> list:
    """[(where, line, what, masked hit)] for every pattern found in a text."""
    pats = pats if pats is not None else patterns()
    hits = []
    for k, line in enumerate(text.splitlines(), 1):
        for name, rx in pats:
            for m in rx.finditer(line):
                hits.append((where, k, name, mask(name, m.group(0))))
    return hits


def read_text(path) -> str | None:
    """A file's text as the scan reads it; None for a binary file (a NUL in its first 8 KB, or a media name)."""
    p = Path(path)
    if p.suffix.lower() in BINARY:
        return None
    try:
        if p.stat().st_size > SCAN_MAX:
            return None
        raw = p.read_bytes()
    except OSError:
        return None
    if b"\0" in raw[:8192]:
        return None
    return raw.decode("utf-8", "replace")


def scan_paths(paths, extra=(), log=None) -> list:
    """The secrets scan of files and folders (every text file in them, at any depth)."""
    pats = patterns(extra)
    hits = []
    for p in map(Path, paths):
        files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file() and not f.is_symlink()) \
            if p.is_dir() else []
        if not p.exists() and log:
            log(f"scan: {p}: no such file or folder")
        for f in files:
            if f.stat().st_size > SCAN_MAX and f.suffix.lower() not in BINARY and log:
                log(f"scan: {f}: over {SCAN_MAX >> 20} MB, not read")
            text = read_text(f)
            if text is not None:
                hits += scan_text(text, str(f), pats)
    return hits


def scan_plan(plan, label: str, extra=()) -> list:
    """The secrets scan of everything a save would hold: its records, and every text file among its files."""
    pats = patterns(extra)
    hits = []
    for key, text in sorted(plan.records.items()):
        hits += scan_text(text, f"{label}:{key}", pats)
    for key, path in sorted(plan.paths().items()):
        text = read_text(path)
        if text is not None:
            hits += scan_text(text, f"{label}:{key}", pats)
    return hits


def say_hits(hits, log=print):
    for where, line, name, masked in hits:
        log(f"{where}:{line}: {name}: {masked}")


# --------------------------------------------------------------------------------------- the conversation record
def scrub(text: str, project: str | None = None) -> str:
    text = REMINDER.sub("", text)
    for p, to in SCRUBS:
        text = re.sub(p, to, text, flags=re.S)
    if project:
        text = text.replace(project, "[project]")
    return text.strip()


def _texts(content) -> list:
    """The text of a message; a picture in it is named, never copied (its bytes are not text, and a screenshot can
    show what must not be saved)."""
    if isinstance(content, str):
        return [content]
    out = []
    for b in content or []:
        if isinstance(b, dict) and b.get("type") == "text":
            out.append(b.get("text", ""))
        elif isinstance(b, dict) and b.get("type") in ("image", "document"):
            out.append(f"[{b['type']} pasted: not copied here]")
    return out


def session_record(transcript, out_dir, session: str | None = None) -> dict:
    """The conversation record from a session transcript (JSON lines): the owner's messages and the replies
    (session_log.md), the summaries written at each compaction (session_summaries.md) and the subagents' final
    reports (session_subagent_reports.md). No tool call or tool output; addresses, keys, tokens, the project id and
    paths into the home folder scrubbed. -> counts, and what the scan still finds in it."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    project = project_id()
    log, summaries, reports, seen = [], [], [], set()
    with open(transcript, encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            ts = str(d.get("timestamp") or "")[:16].replace("T", " ")
            kind = d.get("type")
            if kind == "user" and not d.get("isMeta"):
                body = scrub("\n".join(_texts((d.get("message") or {}).get("content"))), project)
                if not body or body.startswith(("[Image", "<task-notification", "<local-command")):
                    continue
                if d.get("isCompactSummary"):
                    summaries.append(f"## Compaction summary {len(summaries) + 1} ({ts} UTC)\n\n{body}\n")
                elif body not in seen:
                    seen.add(body)
                    log.append(f"### Owner ({ts} UTC)\n\n{body}\n")
            elif kind == "assistant":
                body = scrub("\n".join(_texts((d.get("message") or {}).get("content"))), project)
                if body:
                    log.append(f"### Claude ({ts} UTC)\n\n{body}\n")
            elif kind == "attachment" and (d.get("attachment") or {}).get("type") == "queued_command":
                body = scrub("\n".join(_texts(d["attachment"].get("prompt") or "")), project)
                if body.startswith("<agent-message"):
                    reports.append(f"## Subagent report ({ts} UTC)\n\n{body}\n")
                elif body and not body.startswith("<task-notification") and body not in seen:
                    seen.add(body)
                    log.append(f"### Owner, during a turn ({ts} UTC)\n\n{body}\n")
    src = f"session {session}" if session else "the session transcript"
    head = ("# {}\n\nExtracted from " + src + "; tool calls and their output left out, addresses, keys and paths "
            "scrubbed (python -m studio.rounds session).\n\n")
    files = {"session_log.md": ("The conversation: the owner's messages and Claude's replies", log),
             "session_summaries.md": ("The summaries written at each compaction", summaries),
             "session_subagent_reports.md": ("The subagents' final reports (model output)", reports)}
    for name, (title, parts) in files.items():
        (out / name).write_text(head.format(title) + "\n".join(parts), encoding="utf-8")
    return {"messages": len(log), "summaries": len(summaries), "reports": len(reports),
            "hits": scan_paths([out / n for n in files])}


# ------------------------------------------------------------------------------------------------- the saves
def fake_store(log=print):
    """The offline stand-in bucket (tests/gcs_fake.py), started in this process, and a store on it."""
    from .gcs import Bucket
    from .store import Store
    path = ROOT / "tests" / "gcs_fake.py"
    if not path.is_file():
        raise FilmError("--rehearse needs the stand-in bucket, tests/gcs_fake.py, in this checkout")
    spec = importlib.util.spec_from_file_location("gcs_fake", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fake = mod.Fake().start()
    log(f"[rounds] rehearsal: the stand-in bucket at {fake.base}, not the real one")
    return fake, Store(Bucket(fake.bucket, token=fake.token, base=fake.base, backoff=0), log=log)


def _ref(text: str) -> tuple:
    from .store import parse_ref
    area, film, v = parse_ref(text)
    if v is not None:
        raise FilmError(f"{text}: a save makes the next version; give the ref without @N")
    return area, film


def stage_media(work, review, manifest: Path) -> dict:
    """Read pinned new media from a separate disk without replacing the live files.

    The two ordinary plans still drive scanning, upload, download verification and restore.
    Check every entry before saving either version. Snapshot checks the hashes again.
    """
    from . import store as S
    root = manifest.resolve().parent
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise FilmError("staged media requires a nonempty list")
    counts = {"clip": 0, "review": 0, "render": 0}
    for entry in entries:
        if not isinstance(entry, dict) or not all(isinstance(v, str) for v in entry.values()):
            raise FilmError("expected a staged media entry with string fields")
        group, key = entry.get("group"), entry.get("key", "")
        render = group == "render"
        fields = {"group", "key", "sha256"} | ({"previous"} if render else set())
        if (group not in counts or set(entry) != fields or "/" not in key or "\\" in key or
                S.skipped(key) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise FilmError(f"invalid staged media entry: {key!r}")
        source = root / group / S.safe_rel(key)
        plan = review if group == "review" else work
        if (source != source.resolve() or not source.is_file() or not source.stat().st_size or
                key in plan.staged_hashes):
            raise FilmError(f"{key}: expected one regular staged file")
        if render:
            if (key not in work.renders or not key.endswith((".mp4", ".wav")) or
                    S.hash_file(work.renders[key])[0] != entry["previous"]):
                raise FilmError(f"{key}: previous render missing or changed")
        else:
            if (key in plan.files or key in plan.renders or key in plan.records or
                    (group == "clip" and not re.fullmatch(r"media/clips/[^/]+\.mp4", key)) or
                    not key.endswith((".mp4", ".wav", ".m4a", ".zip"))):
                raise FilmError(f"{key}: expected a new clip or nested review asset")
        if S.hash_file(str(source))[0] != entry["sha256"]:
            raise FilmError(f"{key}: staged SHA-256 mismatch")
        target = plan.renders if render else plan.files
        target[key] = str(source)
        plan.staged_hashes[key] = entry["sha256"]
        counts[group] += 1
    return counts


def save_round(film, film_dir, work, round_no: int, *, ref: str, review_folder, review_ref: str, what: str,
               review_what: str | None = None, note: str | None = None, by: str = "local", link: str | None = None,
               review_link: str | None = None, session: str | None = None, transcript=None,
               keep_renders: bool = False, rehearse: bool = False, dry_run: bool = False, store=None,
               extra_renders=(), retain_review=None, staged_media=None, log=print) -> tuple[int, dict]:
    """Round N's two saves with their checks (the module's notes). -> (exit code, report)."""
    from . import store as S
    area, film_id = _ref(ref)
    area2, review_id = _ref(review_ref)
    if os.getenv("CINEMA_GCS_AUTH") == "codex-oidc" and not rehearse and store is None:
        from .edit_session import check_save
        check_save(film_dir, work, review_folder, ref, review_ref, keep_renders)
    review_folder = Path(review_folder)
    if not review_folder.is_dir():
        raise FilmError(f"{review_folder}: no such folder (the companion review record)")
    report = {"round": int(round_no), "at": now_iso(), "rehearsal": bool(rehearse), "dry_run": bool(dry_run)}
    if transcript:
        got = session_record(transcript, review_folder / "session", session)
        log(f"[rounds] conversation record: {got['messages']} messages, {got['summaries']} summaries, "
            f"{got['reports']} reports -> {review_folder / 'session'}")
    path = write_log(film, film_dir, work, round_no)
    log(f"[rounds] {path} made again")
    try:
        S.refresh_film(str(film_dir), str(work), write=not dry_run, log=log)
    except S.StoreError as e:
        raise FilmError(e.message) from None
    plan = S.collect(str(film_dir), str(work), S.film_slug(str(film_dir), film_id), extra_renders=extra_renders)
    plan2 = S.collect_folder(str(review_folder))
    if staged_media is not None:
        if not keep_renders:
            raise FilmError("--staged-media requires --keep-renders")
        report["staged_media"] = stage_media(plan, plan2, Path(staged_media))
    hits = scan_plan(plan, ref) + scan_plan(plan2, review_ref)
    report["scan"] = len(hits)
    if hits:
        say_hits(hits, log)
        log(f"[rounds] STOP: the secrets scan found {len(hits)} hits; nothing was saved")
        return 1, report
    log(f"[rounds] secrets scan: clean ({len(plan.records) + len(plan2.records)} records, "
        f"{len(plan.paths()) + len(plan2.paths())} files)")
    fake = None
    if rehearse and store is None:
        fake, store = fake_store(log)
    try:
        st = store or S.open_store(log=log)
        if retain_review is not None:
            pins = json.loads(Path(retain_review).read_text(encoding="utf-8"))
            plan2.retain(area2, review_id, st.record(area2, review_id), pins)
            report["retained_review"] = {"version": plan2.retained_version, "files": len(plan2.retained)}
        common = dict(by=by, commit=S.run_commit(), session=session, dry_run=dry_run)
        parts = (("work", area, film_id, plan, dict(what=what, note=note, link=link, keep_renders=keep_renders)),
                 ("review", area2, review_id, plan2, dict(what=review_what or what, link=review_link,
                                                         keep_renders=keep_renders)))
        code = 0
        for part, ar, fid, pl, kw in parts:
            n = st.save(ar, fid, pl, **common, **kw)
            new = n is not None
            if n is None and not dry_run:
                n = st.latest_number(ar, fid)
            entry = {"ref": S.ref_text(ar, fid, n), "version": n, "new": new}
            if not dry_run:
                problems = st.verify(ar, fid, n, download=True, plan=pl)
                entry["verify"] = problems
                for p in problems:
                    log(f"[rounds] {entry['ref']}: {p}")
                code = code or (1 if problems else 0)
                compared = "disk and retained objects" if pl.retained else "disk"
                log(f"[rounds] verify --download {entry['ref']}: " + (f"{len(problems)} problems" if problems else
                    f"every object as recorded, byte for byte, compared with {compared}"))
            report[part] = entry
    finally:
        if fake is not None:
            fake.stop()
    if not dry_run:
        name = f"r{int(round_no)}.{'rehearsal' if rehearse else 'saved'}.json"
        write_kept(work, rounds_dir(work) / name, dump(report))
        log(f"[rounds] round {round_no}: {report['work']['ref']} and {report['review']['ref']}"
            + (" (rehearsal)" if rehearse else "")
            + f"; recorded in notes/rounds/{name} (it goes up with the next save)")
    return code, report


# ------------------------------------------------------------------------------------------------- end of round
def check(film_dir, work, log=print) -> list:
    """The end-of-round checks: -> [(what, ok, detail)]."""
    from . import load_film
    out = []
    hits = scan_paths([Path(work) / "notes", Path(film_dir)])
    say_hits(hits, log)
    out.append(("the secrets scan of the work folder's notes and the film's folder", not hits,
                f"{len(hits)} hits" if hits else "clean"))
    film = None
    try:
        film = load_film(film_dir)
        out.append(("the film loads with its fixes", True, getattr(film, "SLUG", "")))
    except Exception as e:      # noqa: BLE001 - whatever stops the load is the finding
        out.append(("the film loads with its fixes", False, f"{type(e).__name__}: {str(e)[:300]}"))
    if film is not None:
        from . import fixes
        path = Path(work) / "notes" / "ROUNDS.md"
        try:
            if not path.exists() and not known_rounds(work, (fixes.read(film_dir) or {}).get("log") or []):
                out.append(("notes/ROUNDS.md is current", True, "no round on record yet"))
            else:
                fresh = build_log(film, film_dir, work)
                ok = path.exists() and path.read_text(encoding="utf-8") == fresh
                out.append(("notes/ROUNDS.md is current", ok, "yes" if ok else
                            f"made again differs (python -m studio.rounds log {film_dir})"))
        except Exception as e:  # noqa: BLE001
            out.append(("notes/ROUNDS.md is current", False, f"{type(e).__name__}: {str(e)[:300]}"))
    docs = ROOT / "tests" / "test_docs.py"
    if docs.is_file():
        runner = ["-m", "pytest", "-q", "-p", "no:cacheprovider", str(docs)] \
            if importlib.util.find_spec("pytest") else ["-m", "unittest", "tests.test_docs"]
        r = subprocess.run([sys.executable, *runner], cwd=ROOT, capture_output=True, text=True, timeout=600)
        tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
        out.append(("the docs check (tests/test_docs.py)", r.returncode == 0, tail[0][:300]))
    else:
        out.append(("the docs check (tests/test_docs.py)", True, "not in this checkout; skipped"))
    return out


# ------------------------------------------------------------------------------------------------ command line
def main(argv=None) -> int:
    from . import load_film, work_dir
    ap = argparse.ArgumentParser(prog="python -m studio.rounds", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def film_args(p):
        p.add_argument("film")
        p.add_argument("--work", help="the film's work folder (default: $CINEMA_WORK/<SLUG>)")

    p = sub.add_parser("start", help="open a round: its head to fill in, and its start")
    film_args(p)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--title", help="what the round is for, in a few words")
    p = sub.add_parser("log", help="make notes/ROUNDS.md again from every round")
    film_args(p)
    p.add_argument("--round", type=int, help="the round this belongs to (for the old copy; default: the latest)")
    p = sub.add_parser("scan", help="the secrets scan of files and folders (exit 1 on any hit)")
    p.add_argument("paths", nargs="+")
    p.add_argument("--pattern", action="append", default=[], help="another regular expression to look for")
    p = sub.add_parser("session", help="the conversation record from a session transcript")
    p.add_argument("--transcript", type=Path, required=True, help="the session's transcript (JSON lines)")
    p.add_argument("--out", type=Path, required=True, help="the folder to write it in (in the review folder)")
    p.add_argument("--session", help="the session's id, named in the record's heads")
    p = sub.add_parser("save", help="the round's two saves, the secrets scan and verify --download on both")
    film_args(p)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--ref", required=True, help="where the work folder goes: AREA/ID (films/x, experiments/x)")
    p.add_argument("--review-folder", type=Path, required=True, help="the companion review record, a plain folder")
    p.add_argument("--review-ref", required=True, help="where it goes: AREA/ID (experiments/x_review)")
    p.add_argument("--retain-review", type=Path, help="JSON pinning archived review files absent locally "
                   "by latest version and full SHA-256")
    p.add_argument("--staged-media", type=Path, help="manifest of new media on a temporary volume "
                   "(requires --keep-renders)")
    p.add_argument("--what", required=True, help="one line on what this version is")
    p.add_argument("--review-what", help="the same for the review record (default: --what)")
    p.add_argument("--note", help="the owner's words, or what else a reader of the version should know")
    p.add_argument("--by", default=os.environ.get("CINEMA_BY") or "local")
    p.add_argument("--link", help="a page about this version")
    p.add_argument("--review-link")
    p.add_argument("--session", help="the session's id")
    p.add_argument("--transcript", type=Path, help="write the conversation record from it into <review folder>/session")
    p.add_argument("--keep-renders", action="store_true", help="keep the earlier cut beside the new one")
    p.add_argument("--render", action="append", metavar="REL", default=[],
                   help="include another delivery file relative to the work folder (repeat for each file)")
    p.add_argument("--rehearse", action="store_true", help="all of it against the offline stand-in bucket")
    p.add_argument("--dry-run", action="store_true", help="read the real bucket, write nothing there")
    p = sub.add_parser("check", help="the end-of-round checks")
    film_args(p)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "scan":
            hits = scan_paths(a.paths, a.pattern, log=lambda m: print(m, file=sys.stderr))
            say_hits(hits)
            print(f"secrets scan: {len(hits)} hits" if hits else "secrets scan: clean", file=sys.stderr)
            return 1 if hits else 0
        if a.cmd == "session":
            got = session_record(a.transcript, a.out, a.session)
            say_hits(got["hits"])
            print(f"{got['messages']} messages, {got['summaries']} summaries, {got['reports']} reports -> {a.out}"
                  + (f"; the scan still finds {len(got['hits'])} hits: do not save it" if got["hits"] else
                     "; secrets scan clean"))
            return 1 if got["hits"] else 0
        film_dir = Path(a.film)
        if film_dir.is_file():
            film_dir = film_dir.parent
        if a.cmd == "check":
            from . import load_film as _lf
            try:
                slug = _lf(film_dir).SLUG
            except Exception:   # noqa: BLE001 - the check itself says why the film does not load
                slug = film_dir.name
            work = Path(a.work) if a.work else work_dir(slug)
            results = check(film_dir, work)
            for what, ok, detail in results:
                print(f"{'ok  ' if ok else 'FAIL'}  {what}: {detail}")
            return 0 if all(ok for _, ok, _ in results) else 1
        film = load_film(film_dir)
        work = Path(a.work) if a.work else work_dir(film.SLUG)
        if a.cmd == "start":
            rec = start(film, work, a.round, a.title)
            head = rounds_dir(work) / f"r{a.round}.md"
            print(f"round {a.round} started {rec['started_at']}; fill in its head: {head}")
            return 0
        if a.cmd == "log":
            print(f"{write_log(film, film_dir, work, a.round)} made again")
            return 0
        code, _ = save_round(film, film_dir, work, a.round, ref=a.ref, review_folder=a.review_folder,
                             review_ref=a.review_ref, what=a.what, review_what=a.review_what, note=a.note, by=a.by,
                             link=a.link, review_link=a.review_link, session=a.session, transcript=a.transcript,
                             keep_renders=a.keep_renders, extra_renders=a.render, retain_review=a.retain_review,
                             staged_media=a.staged_media, rehearse=a.rehearse, dry_run=a.dry_run)
        return code
    except FilmError as e:
        print(f"studio.rounds: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"studio.rounds: {e}", file=sys.stderr)
        return 2
    except Exception as e:      # noqa: BLE001 - a store error carries its message
        message = getattr(e, "message", None)
        if message:
            print(f"studio.rounds: {message}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
