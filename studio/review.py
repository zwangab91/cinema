"""A review round's gates and verdicts, kept as records in the film's work folder (notes/review/r<N>/).

Tianmu's retake was judged in three layers, by scripts in a session's scratchpad: studio.qc's measured faults on each
clip as it landed, a Gemini model watching the clip against the shot's checklist (clipcheck.py, started by
gate_loop.sh), and the binding verdict of an eye reviewer, a person or a subagent who pulled their own frames and
wrote use, trim or retake. Here the three are studio steps that take the film as an argument, and every answer is a
record in the work folder's notes, so it goes up with every save of the work folder (docs/STORAGE.md):

    notes/review/r<N>/<SHOT>.gate.json      the gate: studio.qc's findings, the model's answer (with --look), and
                                            pass or fail
    notes/review/r<N>/<SHOT>.<NAME>.json    a verdict by NAME: use | trim | fix | retake, usable_until, problems,
                                            hints_checked, retake_note (the eye reviewers' schema)

A record written again in the same round keeps its earlier copy as notes/old/review/r<N>/<SHOT>.<NAME>.<k>.json.

Each shot's checks are data: the film-wide list below (or the film's own REVIEW_CHECKS), the lead's checks on a shot
the lead is in, and the shot's own clip_checks and key_frame_checks (S(..., clip_checks=[...]), or set with
studio.fixes). The gate and an eye reviewer read the same list.

    python -m studio.review checks films/x [--only IDs] [--json]
    python -m studio.review gate films/x --round N [--only IDs] [--look] [--watch] [--settle 30] [--work W]
    python -m studio.review verdict films/x SHOT --round N --by NAME --verdict use|trim|fix|retake \\
        [--usable-until S] [--problem TEXT ...] [--hint TEXT ...] [--note TEXT] [--from FILE]
    python -m studio.review from-site films/x --round N --edits FILE
    python -m studio.review summary films/x --round N [--only IDs] [--json]

gate --look asks a Gemini model to watch the clip (paid, cents a clip): it is booked in the film's ledger
(journal/services.json, studio.ledger) before the call and settled after it. The model's answer is a hint, never a
verdict: an eye reviewer confirms or dismisses each claim with frames. gate --watch gates each clip once it has sat
unchanged for --settle seconds, and stops when no studio.produce command is working on the film and every clip of the
chosen shots is gated (what gate_loop.sh did). summary gives the round's call per shot (any retake, then fix, then
trim, else use) and the to-do list; studio.rounds puts it in notes/ROUNDS.md.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .routes import FilmError

VERDICTS = ("use", "trim", "fix", "retake")
RANK = {"use": 0, "trim": 1, "fix": 2, "retake": 3}     # the round's call: the most work any verdict asks for
GATE = "gate"
NAME = re.compile(r"^[A-Za-z0-9_-]{1,60}$")             # a shot id or a reviewer's name, as it goes in a file name
SITE = "owner-site"                                     # who the studio site's verdicts are by (from-site)
SITE_VERDICT = {"keep": "use", "fix": "fix", "retake": "retake"}

# The film-wide checks, from Tianmu's gate (the question every clip was watched against, and the per-shot lists the
# prompt writers gave). A film replaces them with REVIEW_CHECKS: a list (every clip), or a dict with any of "clip",
# "lead" (shots the lead is in) and "key_frame".
CLIP_CHECKS = [
    "No cut, dissolve, crossfade or transition inside the clip",
    "No text, subtitles, captions, logo or watermark appears",
    "Nothing is frozen: it is not a still picture being panned, and no stretch of the clip loops or repeats",
    "Nothing appears from nothing, vanishes, duplicates, melts or changes shape; no extra or missing limbs or fingers",
    "The camera does not jolt, roll or jump",
    "The look stays live-action: never painted, CGI, anime or plastic",
]
LEAD_CHECKS = [
    "The lead keeps the face of the lead's sheet in every frame: the same person throughout, never someone else",
    "The lead's headwear, hair and beard stay as they are in the first frame",
]
KEY_FRAME_CHECKS = [
    "No text, subtitles, captions, logo or watermark",
    "Nothing out of the film's period or place",
]
LEAD_KEY_FRAME_CHECKS = ["The lead has the face of the lead's sheet"]

# The look: what the model is asked, and what a look is expected to cost. Gemini's published price for its pro model
# per million tokens (input, output), and the tokens of a video frame, of the question and of the answer: an estimate,
# booked as one. The settled amount is reckoned from the tokens the answer reports, still an estimate until a bill
# confirms it.
LOOK_MODEL = "gemini-pro-latest"
LOOK_FPS, LOOK_WIDTH = 6, 1280      # at Gemini's default of 1 fps nearly every clip reads as morphing
LOOK_PRICE = {"input_per_m": 2.0, "output_per_m": 12.0, "frame_tokens": 258, "text_tokens": 2500,
              "answer_tokens": 2000}
QUESTION = """You are the continuity supervisor and VFX reviewer of a live-action film{title}. Watch this whole clip
closely. It was generated by a video model from its first frame; the director rejects anything an audience would
notice as AI-generated or as a continuity break.

The clip was asked for with this prompt:
"{prompt}"
The edit uses the clip from 0 to {used:.2f} s; the rest is spare.

How to judge (be fair, not trigger-happy):
- You see several frames a second. Ordinary motion is NOT a problem: the camera moving (parallax makes near things slide
  faster than far ones and reveals or hides things behind them), people walking, bowing, turning or gesturing, cloth,
  hair, water, leaves, smoke and clouds moving, light shifting slowly. Distant detail that shimmers slightly is minor.
- A real problem is something that cannot happen in a real camera take: a thing that changes its shape or identity
  while you look at it, appears from nothing or vanishes without being hidden, a person whose face turns into another
  person, extra or missing limbs, a hidden cut or cross-fade, frozen or looping motion, anything out of period or
  painted-looking.
- Severity: "blocker" = an audience watching once at normal speed would clearly see it; "major" = a careful viewer
  would see it on a second viewing at normal speed; "minor" = only visible when stepping frame by frame. When unsure
  between two levels, choose the lower one and say why.

Check every one of these and say yes/no with the time in seconds:
{checks}

Also report ANY of these anywhere in 0-{used:.2f} s (give the time):
- a hidden cut, dissolve, flash or jump (the scene, framing or a person changes suddenly), or a cross-fade
- a person whose face or identity changes, turns into someone else, or a face that appears that was not in the first
  frame
- the lead losing, gaining or changing headwear, hair or beard
- objects appearing from nothing, vanishing, duplicating, melting, morphing; extra limbs or fingers; malformed figures
- more than one sun or moon; light changing direction; things floating that should not
- the motion freezing (picture held still) or looping back; the camera jolting
- anything out of the film's period or place; text, subtitles or watermarks
- the look turning painted, CGI, anime or plastic

Answer in JSON: {"checks": [{"check": "...", "ok": true/false, "at": "seconds or null", "note": "..."}],
 "problems": [{"at": seconds, "what": "...", "severity": "blocker|major|minor"}],
 "usable_until": seconds (the last moment before the first blocker or major problem, or the end),
 "verdict": "use" | "trim" (usable if cut earlier) | "retake", "why": "one sentence"}
"""


# ----------------------------------------------------------------------------------------------- where things are
def round_dir(work, round_no: int) -> Path:
    return Path(work) / "notes" / "review" / f"r{int(round_no)}"


def record_path(work, round_no: int, shot: str, who: str) -> Path:
    for word, what in ((shot, "shot id"), (who, "reviewer's name")):
        if not NAME.match(str(word)):
            raise FilmError(f"{word!r} cannot name a record: a {what} is letters, digits, _ and - only")
    return round_dir(work, round_no) / f"{shot}.{who}.json"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def write_kept(work, path: Path, text: str) -> Path:
    """Write a record of the work folder's notes, keeping what it held before as notes/old/<same path>.<k><ext>
    (CLAUDE.md: the old copy of every file a round changes). Nothing is kept or written when the text is the same."""
    work, path = Path(work), Path(path)
    if path.exists():
        old = path.read_text(encoding="utf-8")
        if old == text:
            return path
        rel = path.relative_to(work / "notes")
        k = 1
        while (work / "notes" / "old" / rel.parent / f"{path.stem}.{k}{path.suffix}").exists():
            k += 1
        keep = work / "notes" / "old" / rel.parent / f"{path.stem}.{k}{path.suffix}"
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_text(old, encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def load_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# --------------------------------------------------------------------------------------------------- the checks
def lead_in(shot: dict) -> bool:
    """Whether the film's lead is in the shot (the studio marks the lead's shots libai=True; see 14, "Tianmu-specific
    code to change before scaling")."""
    return bool(shot.get("libai"))


def _film_lists(film) -> dict:
    own = getattr(film, "REVIEW_CHECKS", None)
    lists = {"clip": CLIP_CHECKS, "lead": LEAD_CHECKS, "key_frame": KEY_FRAME_CHECKS,
             "lead_key_frame": LEAD_KEY_FRAME_CHECKS}
    if own is None:
        return lists
    if isinstance(own, (list, tuple)):
        return {"clip": list(own), "lead": [], "key_frame": lists["key_frame"], "lead_key_frame": []}
    if isinstance(own, dict) and set(own) <= set(lists):
        return {**lists, **{k: list(v) for k, v in own.items()}}
    raise FilmError("REVIEW_CHECKS must be a list of sentences, or a dict of lists under clip, lead, key_frame and "
                    "lead_key_frame")


def _merge(*lists) -> list:
    out = []
    for items in lists:
        for c in items or []:
            if not isinstance(c, str) or not c.strip():
                raise FilmError(f"a check must be a sentence, not {c!r}")
            if c.strip() not in out:
                out.append(c.strip())
    return out


def checks_for(film, shot: dict) -> dict:
    """{"clip": [...], "key_frame": [...]}: the film-wide checks, the lead's on a shot the lead is in, then the
    shot's own (clip_checks, key_frame_checks)."""
    lists = _film_lists(film)
    lead = lead_in(shot)
    return {"clip": _merge(lists["clip"], lists["lead"] if lead else [], shot.get("clip_checks")),
            "key_frame": _merge(lists["key_frame"], lists["lead_key_frame"] if lead else [],
                                shot.get("key_frame_checks"))}


def shots_of(film, only=None) -> list:
    """The film's shots in order, or the chosen ones (every id must be the film's)."""
    shots = film.all_shots()
    if not only:
        return shots
    ids = [s["id"] for s in shots]
    unknown = [i for i in only if i not in ids]
    if unknown:
        raise FilmError(f"the film has no shot {', '.join(unknown)}")
    return [s for s in shots if s["id"] in set(only)]


# ------------------------------------------------------------------------------------------------------ the clip
_SHA: dict = {}     # (path, size, mtime_ns) -> sha256, so a watch does not read every clip again on every pass


def clip_path(work, shot: str) -> Path:
    return Path(work) / "clips" / f"{shot}.mp4"


def clip_state(work, shot: str) -> dict | None:
    """The clip as it is now: path, bytes, mtime_ns, sha256; None when the shot has no clip."""
    p = clip_path(work, shot)
    try:
        st = p.stat()
    except FileNotFoundError:
        return None
    key = (str(p), st.st_size, st.st_mtime_ns)
    if key not in _SHA:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        _SHA[key] = h.hexdigest()
    return {"path": f"clips/{shot}.mp4", "bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": _SHA[key]}


def _timeline(work) -> list:
    tl = load_json(Path(work) / "timeline.json")
    return list((tl or {}).get("shots") or []) if isinstance(tl, dict) else []


def qc_shot(work, shot: str, fps: int = 24) -> tuple[list, float]:
    """studio.qc's checks on one shot's clip, as `python -m studio.qc --only` makes them for a whole film: over the
    part the cut uses (head, the shot, tail; from timeline.json) and the second after it, and the clip's opening
    against the shot before it (a replay). -> (findings, the seconds the cut uses). Without a timeline the whole clip
    is read and counted as used."""
    from . import qc
    tl = _timeline(work)
    ids = [s.get("id") for s in tl]
    s = tl[ids.index(shot)] if shot in ids else None
    clip = clip_path(work, shot)
    if s:
        need = s.get("head", 0) + s["dur"] + s.get("tail", 0)
        grey, hists = qc.read(clip, 0, need + 1.0)
        found = qc.findings(qc.measure(grey, hists), used=int(round(need * fps)), fps=fps)
        k = ids.index(shot)
        prev = tl[k - 1] if k > 0 else None
        if prev and s.get("trans", "cut") == "cut" and clip_path(work, prev["id"]).is_file():
            pneed = prev.get("head", 0) + prev["dur"] + prev.get("tail", 0)
            pgrey, _ = qc.read(clip_path(work, prev["id"]), 0, pneed + 1.0)
            r = qc.replay(pgrey[: int(round(pneed * fps))], grey[int(round(s.get("head", 0) * fps)):], fps)
            if r:
                found.append(r)
        return found, float(need)
    grey, hists = qc.read(clip)
    return qc.findings(qc.measure(grey, hists), fps=fps), round(len(grey) / fps, 3)


def qc_faults(found: list) -> list:
    """The findings that fail a clip: in the part the cut uses, and not one that is listed only to be seen (a flash)."""
    from .qc import NOT_FAULTS
    return [{"kind": f["kind"], "seconds": f.get("seconds"), "frames": f.get("frames")} for f in found
            if isinstance(f, dict) and f.get("in_cut", True) and f.get("kind") not in NOT_FAULTS]


# ------------------------------------------------------------------------------------------------------ the look
def prompt_sent(work, shot: str) -> str | None:
    """The clip's prompt as it was last sent (the newest attempt at video:<shot> in journal/attempts.json)."""
    att = load_json(Path(work) / "journal" / "attempts.json") or {}
    rows = [a for a in att.values() if isinstance(a, dict) and (a.get("request") or {}).get("id") == f"video:{shot}"]
    rows.sort(key=lambda a: a.get("created_at") or 0)
    return rows[-1]["request"].get("prompt") if rows else None


def question_for(film, shot: dict, prompt: str, used: float, checks: list, template: str | None = None) -> str:
    q = template or getattr(film, "REVIEW_QUESTION", None) or QUESTION
    title = getattr(film, "TITLE_EN", None)
    return (q.replace("{title}", f" ({title})" if title else "").replace("{prompt}", prompt or "")
            .replace("{used:.2f}", f"{used:.2f}").replace("{checks}", "\n".join(f"- {c}" for c in checks)))


def look_estimate(seconds: float, fps: int = LOOK_FPS, price: dict = LOOK_PRICE) -> float:
    tokens_in = seconds * fps * price["frame_tokens"] + price["text_tokens"]
    return round(tokens_in * price["input_per_m"] / 1e6 + price["answer_tokens"] * price["output_per_m"] / 1e6, 6)


def look_cost(usage: dict, price: dict = LOOK_PRICE) -> float | None:
    """What a look came to by the tokens its answer reports (thinking counted as output), or None if it reports none."""
    if not isinstance(usage, dict) or not usage.get("promptTokenCount"):
        return None
    out = int(usage.get("candidatesTokenCount") or 0) + int(usage.get("thoughtsTokenCount") or 0)
    return round(int(usage["promptTokenCount"]) * price["input_per_m"] / 1e6 + out * price["output_per_m"] / 1e6, 6)


def ask_model(path, question: str, *, model: str = LOOK_MODEL, fps: int = LOOK_FPS, width: int = LOOK_WIDTH):
    """One clip and a question to a Gemini model; -> (answer text, usage, the provider's response id). The request
    goes through studio.providers.Gemini, which sends the key to Gemini's own host only. A clip over 18 MB is
    re-encoded at width px first. Raises providers.NotSent when nothing left this machine (no key)."""
    from .providers import Gemini, NotSent
    client = Gemini()
    try:
        client.headers()
    except FilmError as e:
        raise NotSent(f"not sent: {e}") from None
    with tempfile.TemporaryDirectory() as tmp:
        f = str(path)
        if os.path.getsize(f) > 18e6:
            f = os.path.join(tmp, "v.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vf", f"scale={width}:-2",
                            "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-an", f], check=True)
        data = base64.b64encode(Path(f).read_bytes()).decode()
    part = {"inlineData": {"mimeType": "video/mp4", "data": data}, "videoMetadata": {"fps": fps}}
    body = {"contents": [{"role": "user", "parts": [part, {"text": question}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
    d = client.post(f"/v1beta/models/{model}:generateContent", body, timeout=600).json()
    text = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    return text, d.get("usageMetadata") or {}, d.get("responseId")


def _journal_busy(fn, *a, tries: int = 300, wait: float = 2.0, **k):
    """A ledger write, tried again (for up to ten minutes) while another command, a studio.produce step that may be
    fetching a clip, holds the journal."""
    for i in range(tries):
        try:
            return fn(*a, **k)
        except FilmError as e:
            if "another command is working" not in str(e) or i == tries - 1:
                raise
            time.sleep(wait)


def look(film, work, shot: dict, round_no: int, used: float, checks: list, *, model: str = LOOK_MODEL,
         template: str | None = None) -> dict:
    """The model watches the clip against its prompt and checks: booked in the ledger before, settled after."""
    from . import ledger
    from .providers import NotSent, Rejected, scrub
    sid = shot["id"]
    prompt = prompt_sent(work, sid) or shot.get("video") or ""
    q = question_for(film, shot, prompt, used, checks, template)
    rec = _journal_busy(ledger.book, work, kind="review", route=f"gemini:{model}", unit="gemini_usd",
                        amount=look_estimate(used), what=f"{sid}: the gate watches the clip (round {round_no})",
                        request=f"video:{sid}", by="studio.review")
    out = {"model": model, "booking": rec["id"], "estimate": rec["amount"], "prompt": prompt}
    try:
        text, usage, receipt = ask_model(clip_path(work, sid), q, model=model)
    except (NotSent, Rejected) as e:
        _journal_busy(ledger.settle, work, rec["id"], state="failed", amount=0)
        out.update(error=scrub(str(e))[:300], cost=0)
        return out
    except Exception as e:      # noqa: BLE001 - it may have been charged: the estimate stays on the books
        _journal_busy(ledger.settle, work, rec["id"], state="failed")
        out.update(error=scrub(f"{type(e).__name__}: {e}")[:300], cost=rec["amount"])
        return out
    cost = look_cost(usage)
    _journal_busy(ledger.settle, work, rec["id"], state="done", amount=cost, receipt=receipt)
    out.update(usage=usage, cost=cost if cost is not None else rec["amount"])
    try:
        out["answer"] = json.loads(text)
    except ValueError:
        out["raw"] = text[:20000]
    return out


# ------------------------------------------------------------------------------------------------------ the gate
def gate_one(film, work, shot: dict, round_no: int, *, with_look: bool = False, model: str = LOOK_MODEL,
             template: str | None = None) -> dict | None:
    """Gate one shot's clip into round N: notes/review/r<N>/<SHOT>.gate.json. None when the shot has no clip."""
    sid = shot["id"]
    clip = clip_state(work, sid)
    if clip is None:
        return None
    checks = checks_for(film, shot)["clip"]
    try:
        found, used = qc_shot(work, sid, int(getattr(film, "FPS", 24)))
        unread = None
    except Exception as e:      # noqa: BLE001 - a clip qc cannot read fails its gate; the watch goes on
        found, used, unread = [], 0.0, f"{type(e).__name__}: {str(e)[:200]}"
    faults = qc_faults(found)
    rec = {"shot": sid, "round": int(round_no), "at": now_iso(), "by": "studio.review gate", "clip": clip,
           "used_seconds": used, "checks": checks, "qc": found, "qc_faults": faults, "look": None}
    why = [f"qc: {f['kind']} at {f['seconds']}s" for f in faults]
    if unread:
        rec["qc_error"] = unread
        why.append(f"qc could not read the clip ({unread})")
        with_look = False       # nothing is paid for on a clip that cannot be read
    if with_look:
        seen = look(film, work, shot, round_no, used, checks, model=model, template=template)
        rec["look"] = seen
        answer = seen.get("answer") if isinstance(seen.get("answer"), dict) else None
        if answer is None:
            why.append("look: no readable answer" + (f" ({seen['error']})" if seen.get("error") else ""))
        elif answer.get("verdict") != "use":
            first = next((p for p in answer.get("problems") or [] if isinstance(p, dict)), None)
            why.append(f"look: {answer.get('verdict')}" + (f" ({first.get('at')}s {first.get('severity')}: "
                                                            f"{str(first.get('what'))[:160]})" if first else ""))
    rec["result"] = "fail" if why else "pass"
    rec["why"] = why
    write_kept(work, record_path(work, round_no, sid, GATE), dump(rec))
    return rec


def gate(film, work, round_no: int, only=None, *, with_look: bool = False, model: str = LOOK_MODEL,
         template: str | None = None, log=print) -> dict:
    """Gate the clips of the chosen shots (every shot with a clip when none are named). -> {shot: record}."""
    out = {}
    for shot in shots_of(film, only):
        rec = gate_one(film, work, shot, round_no, with_look=with_look, model=model, template=template)
        if rec is None:
            if only:
                log(f"{shot['id']}: no clip")
            continue
        out[shot["id"]] = rec
        answer = (rec.get("look") or {}).get("answer") or {}
        log(f"{shot['id']}: {rec['result'].upper() if rec['result'] == 'fail' else rec['result']}  "
            f"qc={[(f['kind'], f['seconds']) for f in rec['qc_faults']]}"
            + (f"  look={answer.get('verdict')} usable_until={answer.get('usable_until')}" if rec.get("look") else "")
            + (f"  | {'; '.join(rec['why'])}" if rec["why"] else ""))
    return out


def gated(work, round_no: int, shot: str) -> bool:
    """Whether the shot's clip, as it is now, has its gate in round N."""
    rec = load_json(record_path(work, round_no, shot, GATE))
    clip = clip_state(work, shot)
    if not rec or not clip:
        return False
    was = rec.get("clip") or {}
    if (was.get("bytes"), was.get("mtime_ns")) == (clip["bytes"], clip["mtime_ns"]):
        return True
    return was.get("sha256") == clip["sha256"]


def produce_busy(work, film_dir=None) -> bool:
    """Whether a studio.produce command is at work on this film: the journal's lock is held (read from /proc/locks,
    so that looking never takes the lock a run needs), or a `studio.produce run` or `drive` of this film is still
    going (a drive holds the lock only for each step)."""
    lock = Path(work) / "journal" / ".lock"
    try:
        st = lock.stat()
        dev = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
        for line in Path("/proc/locks").read_text().splitlines():
            if "FLOCK" not in line.split():
                continue
            for word in line.split():       # MAJOR:MINOR:INODE, the first two in hex
                m = re.fullmatch(r"([0-9a-f]+):([0-9a-f]+):(\d+)", word)
                if m and (int(m[1], 16), int(m[2], 16), int(m[3])) == dev:
                    return True
    except OSError:
        pass
    name = Path(film_dir).resolve().name if film_dir else None
    me = os.getpid()
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if int(proc.name) == me:
                continue
            args = (proc / "cmdline").read_bytes().decode("utf-8", "replace").split("\0")
        except (OSError, ValueError):
            continue
        if "studio.produce" in args:
            rest = args[args.index("studio.produce") + 1:]
            if rest and rest[0] in ("run", "drive") and (
                    name is None or any(Path(x).name == name for x in rest[1:] if x and not x.startswith("-"))):
                return True
    return False


def watch(film, work, round_no: int, only=None, *, settle: float = 30.0, poll: float = 30.0,
          with_look: bool = False, model: str = LOOK_MODEL, template: str | None = None, log=print,
          sleep=time.sleep, busy=None) -> dict:
    """Gate each chosen clip once it has sat unchanged for `settle` seconds; stop when no studio.produce command is
    working on the film and every chosen clip that exists is gated (gate_loop.sh)."""
    busy = busy or (lambda: produce_busy(work, getattr(film, "__dir_path__", None)))
    shots = shots_of(film, only)
    out = {}
    while True:
        waiting = []
        for shot in shots:
            sid = shot["id"]
            p = clip_path(work, sid)
            if not p.is_file() or gated(work, round_no, sid):
                continue
            if time.time() - p.stat().st_mtime < settle:
                waiting.append(sid)
                continue
            rec = gate(film, work, round_no, [sid], with_look=with_look, model=model, template=template, log=log)
            out.update(rec)
        if not waiting and not busy():
            pending = [s["id"] for s in shots if clip_path(work, s["id"]).is_file()
                       and not gated(work, round_no, s["id"])]
            if not pending:
                log(f"gate: done ({len(out)} clips gated in this watch)")
                return out
        sleep(poll)


# ---------------------------------------------------------------------------------------------------- verdicts
PROBLEM = re.compile(r"^\s*(?P<at>\d+(?:\.\d+)?)\s*s\s+(?P<sev>blocker|major|minor|note)\s*:\s*(?P<what>.+)$", re.S)


def problem(text: str) -> dict:
    """A problem as written on the command line: "2.1s major: the door snaps back" -> at, severity, what; any other
    text is kept as what."""
    m = PROBLEM.match(text or "")
    if m:
        return {"at": float(m["at"]), "severity": m["sev"], "what": m["what"].strip()}
    return {"what": (text or "").strip()}


def verdict(film, work, shot: str, round_no: int, by: str, value: str, *, usable_until=None, problems=(),
            hints_checked=(), note=None, more: dict | None = None) -> Path:
    """An eye reviewer's verdict on a shot's clip (a person's or a subagent's), in the schema Tianmu's reviewers
    wrote: verdict, usable_until, problems, hints_checked, retake_note. -> its file."""
    shots_of(film, [shot])
    if by == GATE:
        raise FilmError("'gate' is the gate's own name; a reviewer signs with another")
    if value not in VERDICTS:
        raise FilmError(f"a verdict is one of {', '.join(VERDICTS)}, not {value!r}")
    if value in ("trim", "fix", "retake") and not (note or problems):
        raise FilmError(f"a {value} needs a reason: --note or --problem")
    if usable_until is not None and (not isinstance(usable_until, (int, float)) or usable_until < 0):
        raise FilmError("--usable-until is the seconds of the clip that can be used")
    rec = {"shot": shot, "round": int(round_no), "by": by, "at": now_iso(), "verdict": value,
           "usable_until": usable_until, "problems": [p if isinstance(p, dict) else problem(p) for p in problems],
           "hints_checked": list(hints_checked), "retake_note": note or None, "clip": clip_state(work, shot)}
    rec.update(more or {})
    return write_kept(work, record_path(work, round_no, shot, by), dump(rec))


def from_site(film, work, round_no: int, edits: dict, log=print) -> list:
    """The studio site's verdicts (site/edits.json: keep, fix or retake per shot, with its note and frame marks) as
    verdicts by owner-site: keep -> use, fix -> fix, retake -> retake. -> the files written."""
    from .webapp.films import clean_edits
    e = clean_edits(edits)
    ids = {s["id"] for s in film.all_shots()}
    fps = float(getattr(film, "FPS", 24))
    out = []
    for sid, s in sorted(e["shots"].items()):
        if "verdict" not in s:
            if s.get("note"):
                log(f"{sid}: a note and no verdict on the site; not written as a verdict")
            continue
        if sid not in ids:
            log(f"{sid}: not a shot of this film; skipped")
            continue
        problems = [{"at": round(m["frame"] / fps, 3), "frame": m["frame"], "where": m["where"], "what": m["note"]}
                    for m in s.get("marks") or [] if m.get("note")]
        more = {"from": "site/edits.json"}
        proposed = {k: s[k] for k in ("still_prompt", "video_prompt") if s.get(k)}
        if proposed:
            more["proposed"] = proposed
        note = s.get("note") or (None if s["verdict"] == "keep" else f"{s['verdict']} (the site's verdict, no note)")
        out.append(verdict(film, work, sid, round_no, SITE, SITE_VERDICT[s["verdict"]], problems=problems,
                           note=note, more=more))
    return out


# ----------------------------------------------------------------------------------------------------- summary
def records(work, round_no: int) -> dict:
    """{shot: {"gate": record or None, "verdicts": {name: record}}} of round N."""
    out: dict = {}
    d = round_dir(work, round_no)
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        sid, _, who = f.name[:-5].partition(".")
        rec = load_json(f)
        if not who or not isinstance(rec, dict):
            continue
        row = out.setdefault(sid, {"gate": None, "verdicts": {}})
        if who == GATE:
            row["gate"] = rec
        else:
            row["verdicts"][who] = rec
    return out


def gate_word(rec: dict | None, clip: dict | None) -> str:
    if not rec:
        return "-"
    if clip and (rec.get("clip") or {}).get("sha256") not in (None, clip["sha256"]):
        return "stale (the clip changed since)"
    if rec.get("result") == "pass":
        return "pass"
    return "fail: " + "; ".join(rec.get("why") or [])


def call_of(verdicts: list) -> str | None:
    """The round's call on a shot: the most work any verdict asks for (retake, then fix, then trim), else use."""
    vs = [v.get("verdict") for v in verdicts if v.get("verdict") in RANK]
    return max(vs, key=RANK.get) if vs else None


def summary(film, work, round_no: int, only=None) -> dict:
    """Per shot of round N (the chosen ones, else every shot with a record in the round): the gate, every verdict and
    the call; and the to-do list."""
    recs = records(work, round_no)
    order = [s["id"] for s in film.all_shots()]
    ids = [s["id"] for s in shots_of(film, only)] if only else \
        [i for i in order if i in recs] + sorted(set(recs) - set(order))
    rows, todo = [], []
    for sid in ids:
        r = recs.get(sid, {"gate": None, "verdicts": {}})
        clip = clip_state(work, sid)
        vs = [dict(v, by=v.get("by") or who) for who, v in sorted(r["verdicts"].items())]
        call = call_of(vs)
        g = gate_word(r["gate"], clip)
        rows.append({"shot": sid, "gate": g, "clip": bool(clip), "call": call,
                     "verdicts": [{"by": v["by"], "verdict": v.get("verdict"), "usable_until": v.get("usable_until"),
                                   "note": v.get("retake_note"), "problems": len(v.get("problems") or [])}
                                  for v in vs]})
        if call in ("retake", "fix", "trim"):
            notes = [f"{v['by']}: {v.get('retake_note') or first_problem(v)}" for v in vs
                     if v.get("verdict") == call]
            todo.append({"shot": sid, "do": call, "why": notes})
        elif call is None and clip:
            todo.append({"shot": sid, "do": "review", "why": [f"gate: {g}"]})
        elif call is None:
            todo.append({"shot": sid, "do": "make the clip", "why": []})
    counts: dict = {}
    for row in rows:
        counts[row["call"] or "unreviewed"] = counts.get(row["call"] or "unreviewed", 0) + 1
    return {"film": getattr(film, "SLUG", None), "round": int(round_no), "shots": rows, "counts": counts,
            "todo": todo}


def first_problem(v: dict) -> str:
    p = next((p for p in v.get("problems") or [] if isinstance(p, dict)), None)
    return str(p.get("what"))[:200] if p else ""


def summary_lines(s: dict) -> list:
    lines = ["| Shot | Gate | Verdicts | Call |", "|---|---|---|---|"]
    for row in s["shots"]:
        vs = "; ".join(f"{v['by']}: {v['verdict']}" + (f" (until {v['usable_until']} s)"
                                                         if v.get("usable_until") is not None else "")
                       for v in row["verdicts"]) or "-"
        lines.append(f"| {row['shot']} | {row['gate'].replace('|', '/')[:200]} | {vs.replace('|', '/')} | "
                     f"{row['call'] or 'unreviewed'} |")
    return lines


def todo_lines(s: dict) -> list:
    return [f"- {t['shot']}: {t['do']}" + (f" ({'; '.join(t['why'])[:300]})" if t["why"] else "") for t in s["todo"]]


# ------------------------------------------------------------------------------------------------ command line
def main(argv=None) -> int:
    from . import load_film, work_dir
    ap = argparse.ArgumentParser(prog="python -m studio.review", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, needs_round=True):
        p.add_argument("film")
        if needs_round:
            p.add_argument("--round", type=int, required=True, help="the review round")
        p.add_argument("--work", help="the film's work folder (default: $CINEMA_WORK/<SLUG>)")

    p = sub.add_parser("checks", help="each shot's checks: the film-wide ones, the lead's, the shot's own")
    common(p, needs_round=False)
    p.add_argument("--only", nargs="*")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("gate", help="studio.qc on each clip (and with --look a model watching it): pass or fail")
    common(p)
    p.add_argument("--only", nargs="*")
    p.add_argument("--look", action="store_true", help="also ask a Gemini model to watch each clip (paid, booked)")
    p.add_argument("--model", default=LOOK_MODEL, help="the model that looks")
    p.add_argument("--question", type=Path, help="the question, with {prompt}, {used:.2f} and {checks} in it")
    p.add_argument("--watch", action="store_true", help="gate clips as they land; stop when production is done")
    p.add_argument("--settle", type=float, default=30.0, help="seconds a clip sits unchanged before it is gated")
    p.add_argument("--poll", type=float, default=30.0, help="seconds between looks at the clips (--watch)")
    p = sub.add_parser("verdict", help="an eye reviewer's verdict on one shot's clip")
    common(p)
    p.add_argument("shot")
    p.add_argument("--by", required=True, help="who: a person's or a subagent's name (letters, digits, _ -)")
    p.add_argument("--verdict", choices=VERDICTS, help="use | trim | fix | retake")
    p.add_argument("--usable-until", type=float, help="seconds of the clip that can be used")
    p.add_argument("--problem", action="append", default=[], metavar="TEXT",
                   help='a problem seen, e.g. "2.1s major: the door snaps back"; repeatable')
    p.add_argument("--hint", action="append", default=[], metavar="TEXT",
                   help="a gate hint this verdict confirmed or dismissed, and which; repeatable")
    p.add_argument("--note", help="what a retake or fix must change (the retake note)")
    p.add_argument("--from", dest="source", type=Path,
                   help="a verdict file a reviewer wrote (verdict, usable_until, problems, hints_checked, retake_note);"
                        " the options above win over it")
    p = sub.add_parser("from-site", help="the studio site's verdicts (site/edits.json) as verdicts by owner-site")
    common(p)
    p.add_argument("--edits", type=Path, required=True, help="the site's edits.json")
    p = sub.add_parser("summary", help="per shot the gate, every verdict and the call; and the to-do list")
    common(p)
    p.add_argument("--only", nargs="*")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        film = load_film(a.film)
        work = Path(a.work) if a.work else work_dir(film.SLUG)
        if a.cmd == "checks":
            out = {s["id"]: checks_for(film, s) for s in shots_of(film, a.only)}
            if a.json:
                print(json.dumps(out, ensure_ascii=False, indent=1))
            else:
                for sid, c in out.items():
                    print(f"{sid}:")
                    for kind in ("key_frame", "clip"):
                        print(f"  {kind.replace('_', ' ')}:")
                        for line in c[kind]:
                            print(f"    - {line}")
            return 0
        if a.cmd == "gate":
            template = a.question.read_text(encoding="utf-8") if a.question else None
            if a.watch:
                got = watch(film, work, a.round, a.only, settle=a.settle, poll=a.poll, with_look=a.look,
                            model=a.model, template=template)
            else:
                got = gate(film, work, a.round, a.only, with_look=a.look, model=a.model, template=template)
            bad = [k for k, r in got.items() if r["result"] != "pass"]
            print(f"{len(got)} clips gated into round {a.round}, {len(bad)} failed -> {round_dir(work, a.round)}")
            return 1 if bad else 0
        if a.cmd == "verdict":
            base = json.loads(a.source.read_text(encoding="utf-8")) if a.source else {}
            if not isinstance(base, dict):
                raise FilmError(f"{a.source}: not a verdict (a JSON object)")
            value = a.verdict or base.get("verdict")
            if value is None:
                raise FilmError("--verdict, or a --from file with one")
            path = verdict(film, work, a.shot, a.round, a.by, value,
                           usable_until=a.usable_until if a.usable_until is not None else base.get("usable_until"),
                           problems=[problem(t) for t in a.problem] or list(base.get("problems") or []),
                           hints_checked=a.hint or list(base.get("hints_checked") or []),
                           note=a.note or base.get("retake_note"),
                           more={"from": str(a.source.name)} if a.source else None)
            print(f"{a.shot}: {value} by {a.by} (round {a.round}) -> {path}")
            return 0
        if a.cmd == "from-site":
            edits = json.loads(a.edits.read_text(encoding="utf-8"))
            wrote = from_site(film, work, a.round, edits)
            print(f"{len(wrote)} verdicts by {SITE} written into round {a.round} -> {round_dir(work, a.round)}")
            return 0
        s = summary(film, work, a.round, a.only)
        if a.json:
            print(json.dumps(s, ensure_ascii=False, indent=1))
        else:
            print(f"Round {a.round} of {s['film']}: " + ", ".join(f"{k} {v}" for k, v in sorted(s["counts"].items())))
            print("\n".join(summary_lines(s)))
            if s["todo"]:
                print("\nTo do:")
                print("\n".join(todo_lines(s)))
        return 0
    except (FilmError, OSError, ValueError) as e:
        print(f"studio.review: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
