"""What was asked of which model, what came back, and what it cost (docs/MODELS.md).

Everything here lives in the film's work folder, under journal/:

    attempts.json            every request that was started: its state, the provider's job, what it was made from
    spend.json               what was set aside and what was charged, in each provider's own unit
    accepted.json            which file in the work folder answers which request
    receipts/<attempt>.json  what a provider's answer was saved as
    handoffs/<attempt>.json  a request written out for a connected tool or a person to make
    media/<request>.<hash16><ext>        every file a provider returned or a person imported, as it came
    conditioning/<attempt>.mp3 + .json   the timed voice guide a speaking clip was made to

A request's place in the work folder (stills/A05.png, clips/A05.mp4 ...) holds the take the film uses. A provider's
file is kept as it came in media/ and written into that place in the form the studio's steps read (a PNG, a 24 kHz
voice take, a clip at the film's size and frame rate, without sound). A file that was in the place is moved to old/
beside it (as <name>.<k>.<ext>), never deleted. What the studio's own steps write there is taken into the journal
with ``adopt``.

States of an attempt (a request that was started):

    submitting -> running -> succeeded          sent, the provider's job is known, its result is saved
    submitting -> outcome_unknown               no answer came back: reconcile it, nothing is sent again
    submitting -> rejected                      refused outright, or never sent: nothing started, it may be sent again
    waiting_for_asset -> succeeded              handed to a connected tool or a person; their file was imported
    running -> waiting_for_asset -> succeeded   a clip someone speaks in: generated, then looked at, then imported
    failed                                      the job failed, or its result cannot be used: only a new take asks again

Intent is written before anything is sent, a provider's job id before it is asked about again. One writer at a time.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from . import work_dir
from .plan import AssetRequest, Plan, number, request_from
from .routes import USD_UNITS, FilmError, Route

FOLDER = "journal"
STATES = {"submitting", "outcome_unknown", "failed", "rejected", "waiting_for_asset", "running", "succeeded"}
UNRESOLVED = ("submitting", "outcome_unknown", "running", "waiting_for_asset")
RECEIPT_FIELDS = ("reported_model", "reported_revision", "source_job_id", "amount", "confirmed",
                  "synced_audio_hashes", "processing")
EXTENSIONS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "video/mp4": ".mp4",
              "video/webm": ".webm", "video/quicktime": ".mov", "audio/wav": ".wav", "audio/x-wav": ".wav",
              "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/flac": ".flac", "audio/ogg": ".ogg"}
VOICE_RATE = 24000    # studio.voicecheck reads takes at this rate, mono


class Unusable(FilmError):
    """A returned file is not the kind of media that was asked for, or does not cover its place in the cut."""


# ------------------------------------------------------------------------------------------------ files
def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=1, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def inside(root: Path, relative: str) -> Path:
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if path == root or not path.is_relative_to(root):
        raise FilmError(f"{relative}: not a file inside the film's work folder")
    return path


@contextmanager
def lock(film_slug: str):
    """One command at a time writes a film's journal."""
    root = work_dir(film_slug) / FOLDER
    root.mkdir(parents=True, exist_ok=True)
    with open(root / ".lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FilmError("another command is working on this film's journal; try again when it is done") from None
        yield


class Hashes:
    """SHA-256 of files in the work folder, remembered for as long as a file's size and time stay the same.

    A file written in the two seconds before it was read is read again next time: its time stamp could not yet
    tell it from a later rewrite of the same size."""
    SETTLED = 2_000_000_000     # nanoseconds

    def __init__(self, work: Path):
        self.work, self.path, self.dirty = work, work / FOLDER / "hashes.json", False
        try:
            self.seen = json.loads(self.path.read_text()) if self.path.exists() else {}
            if not isinstance(self.seen, dict):
                self.seen = {}
        except ValueError:
            self.seen = {}

    def of(self, relative: str) -> str:
        st = (self.work / relative).stat()
        known = self.seen.get(relative)
        if isinstance(known, list) and len(known) == 4 and known[:2] == [st.st_size, st.st_mtime_ns] \
                and known[3] - st.st_mtime_ns > self.SETTLED:
            return known[2]
        sha = file_hash(self.work / relative)
        self.seen[relative] = [st.st_size, st.st_mtime_ns, sha, time.time_ns()]
        self.dirty = True
        return sha

    def save(self):
        if self.dirty:
            atomic_json(self.path, self.seen)
            self.dirty = False


def probe(path: Path, capability: str) -> dict:
    """What a file measurably is. Refuses a file that is not the kind of media the request makes."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        raise FilmError(f"{path.name}: missing or empty")
    if capability == "image":
        from PIL import Image
        try:
            with Image.open(path) as im:
                width, height, fmt = im.width, im.height, im.format
                im.verify()
            if width < 16 or height < 16 or fmt not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("not a PNG, JPEG or WebP picture of at least 16 pixels")
        except Exception as e:
            raise FilmError(f"{path.name}: not a usable picture ({e})") from None
        return {"width": width, "height": height, "format": fmt.lower(),
                "mime_type": "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"}
    kind = "video" if capability == "video" else "audio"
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                capture_output=True, text=True, check=True, timeout=60)
        info = json.loads(result.stdout)
        stream = next(s for s in info["streams"] if s.get("codec_type") == kind)
        duration = float(stream.get("duration") or info["format"]["duration"])
        if not 0 < duration < 86400:
            raise ValueError("no sensible duration")
        fmt = info["format"]["format_name"]
        meta = {"duration": round(duration, 4), "codec": stream.get("codec_name"), "format": fmt}
        if kind == "video":
            num, den = stream["avg_frame_rate"].split("/")
            meta.update(width=int(stream["width"]), height=int(stream["height"]), fps=round(float(num) / float(den), 4),
                        has_audio=any(s.get("codec_type") == "audio" for s in info["streams"]),
                        mime_type="video/webm" if "webm" in fmt else "video/mp4")
        else:
            meta.update(sample_rate=int(stream["sample_rate"]), channels=int(stream["channels"]),
                        mime_type={"wav": "audio/wav", "mp3": "audio/mpeg", "flac": "audio/flac",
                                   "ogg": "audio/ogg"}.get(fmt, "audio/" + fmt.split(",")[0]))
        return meta
    except (subprocess.SubprocessError, ValueError, KeyError, StopIteration, ZeroDivisionError, OSError) as e:
        raise FilmError(f"{path.name}: not usable {kind} ({type(e).__name__})") from None


def extension(path: Path, capability: str, media: dict) -> str:
    """The file's real container, whatever it was called."""
    if capability == "image":
        return {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}[media["format"]]
    fmt = media["format"]
    known = {"wav": ".wav", "mp3": ".mp3", "flac": ".flac", "ogg": ".ogg"}.get(fmt)
    return known or (".webm" if "webm" in fmt else ".mp4" if "mp4" in fmt else ".mka")


def validate_processing(root: Path, source: Path, steps, *, original=None) -> list:
    """Check the record of what was done to a clip after it was generated (lip sync, a replaced sound track ...).

    Each step names its input and output files in the work folder with their SHA-256; the chain has to start at
    the file that was kept for review and end at the file being imported. The record describes work that was
    done elsewhere: nothing here runs it."""
    if steps is None:
        steps = []
    if not isinstance(steps, list):
        raise FilmError("processing must be a list of steps")
    final = file_hash(source)
    previous = file_hash(inside(root, original)) if original else None
    if not steps:
        if previous and previous != final:
            raise FilmError("the imported file differs from the one kept for review: say what was done to it (processing)")
        return []
    required = {"operation", "tool", "input_path", "input_sha256", "output_path", "output_sha256"}
    allowed = required | {"endpoint_id", "provider_job_id", "references"}

    def checked(path, sha):
        if not isinstance(path, str) or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise FilmError("processing: every file needs its path in the work folder and its SHA-256")
        if file_hash(inside(root, path)) != sha:
            raise FilmError(f"processing: {path} is not the file its SHA-256 names")

    for step in steps:
        if not isinstance(step, dict) or set(step) - allowed or required - set(step):
            raise FilmError(f"processing: a step needs {sorted(required)}")
        for key in ("operation", "tool", "endpoint_id", "provider_job_id"):
            if key in step and (not isinstance(step[key], str) or not step[key].strip()):
                raise FilmError(f"processing.{key} must be text")
        checked(step["input_path"], step["input_sha256"])
        checked(step["output_path"], step["output_sha256"])
        if previous and step["input_sha256"] != previous:
            raise FilmError("processing: the steps do not follow one another from the file kept for review")
        references = step.get("references", [])
        if not isinstance(references, list):
            raise FilmError("processing.references must be a list")
        for ref in references:
            if not isinstance(ref, dict) or set(ref) != {"path", "sha256"}:
                raise FilmError("processing.references: each needs path and sha256")
            checked(ref["path"], ref["sha256"])
        previous = step["output_sha256"]
    if previous != final:
        raise FilmError("processing: the steps do not end at the imported file")
    return json.loads(json.dumps(steps))


# ------------------------------------------------------------------------------------------------ into the work folder
def _ffmpeg(args, what):
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, check=True, timeout=1800)
    except (subprocess.SubprocessError, OSError) as e:
        detail = getattr(e, "stderr", b"") or b""
        raise FilmError(f"{what} failed: {detail.decode(errors='replace').strip()[-300:] or type(e).__name__}") from None


def conform(source: Path, target: Path, request: AssetRequest, media: dict, film, *, ready=None) -> dict:
    """Write a provider's file where the studio's steps read it, in the form they read. Returns what was done.

    ``ready`` is called once the new file is complete, just before it takes its place."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.tmp{target.suffix}")
    capability = request.capability
    try:
        if capability == "image":
            from PIL import Image
            w, h = (int(x) for x in request.settings.get("aspect_ratio", "16:9").split(":"))
            fits = abs(media["width"] / media["height"] - w / h) <= 0.01 * w / h
            if media["format"] == "png" and fits:
                shutil.copyfile(source, tmp)
                done = {"as": "it came"}
            else:
                with Image.open(source) as im:
                    im = im.convert("RGB")
                    if not fits:   # cut to the film's shape from the middle; nothing is stretched
                        cw, ch = min(im.width, round(im.height * w / h)), min(im.height, round(im.width * h / w))
                        left, top = (im.width - cw) // 2, (im.height - ch) // 2
                        im = im.crop((left, top, left + cw, top + ch))
                    im.save(tmp, "PNG")
                    done = {"as": "png", "size": [im.width, im.height], "cropped": not fits}
        elif capability == "speech":
            if (media["format"], media["codec"], media["sample_rate"], media["channels"]) == ("wav", "pcm_s16le", VOICE_RATE, 1):
                shutil.copyfile(source, tmp)
                done = {"as": "it came"}
            else:
                _ffmpeg(["-i", str(source), "-vn", "-ac", "1", "-ar", str(VOICE_RATE), "-c:a", "pcm_s16le", str(tmp)],
                        f"{request.id}: writing the take as a {VOICE_RATE} Hz mono WAV")
                done = {"as": "wav", "sample_rate": VOICE_RATE, "channels": 1}
        elif capability == "music":
            if media["format"] == "wav":
                shutil.copyfile(source, tmp)
                done = {"as": "it came"}
            else:
                _ffmpeg(["-i", str(source), "-vn", "-c:a", "pcm_s24le", str(tmp)], f"{request.id}: writing the take as a WAV")
                done = {"as": "wav", "sample_rate": media["sample_rate"], "channels": media["channels"]}
        else:
            w, h = film.SIZE
            same = (media["width"], media["height"]) == (w, h) and abs(media["fps"] - film.FPS) < 0.01
            if same and not media["has_audio"] and media["codec"] == "h264" and "mp4" in media["format"]:
                shutil.copyfile(source, tmp)
                done = {"as": "it came"}
            else:   # the film's size and frame rate, no sound; frames are dropped or repeated, never sped up
                _ffmpeg(["-i", str(source), "-an", "-vf",
                         f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},fps={film.FPS}",
                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "13", "-pix_fmt", "yuv420p", str(tmp)],
                        f"{request.id}: writing the clip at the film's size and frame rate")
                done = {"as": "mp4", "size": [w, h], "fps": film.FPS, "sound": False}
        if ready:
            ready()
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()
    return done


def set_aside(path: Path) -> str | None:
    """Move a file to old/ beside it under a free name; nothing in the work folder is deleted or overwritten.

    The name is <stem>.<k><ext>: not the <stem>_<k> that ``studio.stills accept`` gives the frame a correction
    replaced, which the studio reads as "this frame's correction was taken over"."""
    if not path.exists():
        return None
    old = path.parent / "old"
    old.mkdir(exist_ok=True)
    k = 1
    while (old / f"{path.stem}.{k}{path.suffix}").exists():
        k += 1
    path.rename(old / f"{path.stem}.{k}{path.suffix}")
    return f"old/{path.stem}.{k}{path.suffix}"


# ------------------------------------------------------------------------------------------------ money
class Ledger:
    """One spend.json: what was set aside before each request and what it came to, each in its own unit."""

    def __init__(self, root: Path, plan: Plan):
        self.path = root / "spend.json"
        self.budget_usd = plan.data.get("budget_usd")
        self.limits = plan.data["budgets"]
        try:
            self.records = json.loads(self.path.read_text()) if self.path.exists() else []
            if not isinstance(self.records, list):
                raise ValueError("not a list")
            for record in self.records:
                if not isinstance(record, dict) or not record.get("unit") or not record.get("attempt_id"):
                    raise ValueError("a record without unit or attempt")
                number(record["amount"], "recorded amount")
        except (ValueError, KeyError) as e:
            raise FilmError(f"{self.path}: unreadable ({e}); not assuming nothing was spent") from None

    def save(self):
        atomic_json(self.path, self.records)

    def totals(self) -> dict:
        totals = {}
        for record in self.records:
            totals[record["unit"]] = round(totals.get(record["unit"], 0) + record["amount"], 6)
        return totals

    def record_for(self, attempt_id):
        return next((r for r in self.records if r.get("attempt_id") == attempt_id), None)

    def reserve(self, request: AssetRequest, route: Route, attempt_id: str, price: float | None) -> dict:
        if price is None:
            raise FilmError(f"{request.id}: no price is known for {route.name}; give a dated quote in "
                            f"production.json: \"prices\": {{\"{route.name}\": {{...}}}}")
        cap = self.limits.get(route.unit)
        if cap is None:
            raise FilmError(f"{request.id}: no budget for {route.unit}; set \"budgets\": {{\"{route.unit}\": ...}} in production.json")
        totals = self.totals()
        if totals.get(route.unit, 0) + price > cap + 1e-9:
            raise FilmError(f"{request.id} ({price:g}) would take {route.unit} past its budget of {cap:g} "
                            f"({totals.get(route.unit, 0):g} set aside or spent)")
        usd = price if route.unit in USD_UNITS else 0
        spent_usd = sum(totals.get(unit, 0) for unit in USD_UNITS)
        if self.budget_usd is not None and spent_usd + usd > self.budget_usd + 1e-9:
            raise FilmError(f"{request.id} ({price:g}) would take dollars past budget_usd of {self.budget_usd:g}")
        record = self.record_for(attempt_id)
        if record and record["state"] != "rejected":
            raise FilmError(f"{request.id}: this attempt already has money set aside")
        if record is None:
            record = {"attempt_id": attempt_id}
            self.records.append(record)
        record.update(route=route.name, request_id=request.id, unit=route.unit, amount=price, state="reserved",
                      price_is_estimate=route.price_is_estimate, evidence_date=route.evidence_date,
                      evidence_source=route.evidence_source, confirmed=False)
        self.save()
        return record

    def finish(self, attempt_id, amount=None, *, confirmed=False, state="accepted"):
        record = self.record_for(attempt_id)
        if record is None:
            raise FilmError("nothing was set aside for this attempt")
        if confirmed and amount is None:
            raise FilmError("a confirmed charge needs the amount that was charged")
        record["state"] = state
        if amount is not None:
            record["amount"] = number(amount, "charged amount")
        if confirmed:
            record.update(price_is_estimate=False, confirmed=True)
        self.save()
        return record

    def release(self, attempt_id):
        """The provider refused the request outright: nothing was started, nothing is owed."""
        record = self.record_for(attempt_id)
        if record:
            record.update(amount=0, state="rejected")
            self.save()


# ------------------------------------------------------------------------------------------------ the journal
class Journal:
    """A film's attempts, spending and accepted files. Callers hold ``lock``."""

    def __init__(self, plan: Plan):
        self.plan = plan
        self.work = work_dir(plan.slug)
        self.root = self.work / FOLDER
        self.root.mkdir(parents=True, exist_ok=True)
        self.jobs = self._read("attempts.json", {})
        if any(not isinstance(v, dict) or v.get("id") != k or v.get("state") not in STATES for k, v in self.jobs.items()):
            raise FilmError(f"{self.root / 'attempts.json'}: unreadable; not assuming nothing was sent")
        self.slots = self._read("accepted.json", {})
        self.ledger = Ledger(self.root, plan)
        self.hashes = Hashes(self.work)

    def _read(self, name, empty):
        path = self.root / name
        try:
            value = json.loads(path.read_text()) if path.exists() else empty
        except ValueError:
            value = None
        if not isinstance(value, dict):
            raise FilmError(f"{path}: unreadable; not assuming it was empty")
        return value

    def save(self):
        atomic_json(self.root / "attempts.json", self.jobs)

    def save_slots(self):
        atomic_json(self.root / "accepted.json", self.slots)
        self.hashes.save()

    # ---- what the work folder holds
    def _fit(self, request: AssetRequest, media: dict, *, local: bool, needed=None) -> str | None:
        """Why a take does not cover its place in the cut, or None."""
        needed = request.ask.get("needed") if needed is None else needed
        if needed is None or "duration" not in media:
            return None
        have = media["duration"]
        if request.capability == "video":
            frame = 1.5 / self.plan.film.FPS
            if have + frame < needed:
                return f"the clip runs {have:.2f} s; the cut needs {needed:.2f} s"
            if local and have > needed + frame:   # the 2.5D step paces its moves to the shot: render it to length
                return f"the clip runs {have:.2f} s; it was made for another cut, which needs {needed:.2f} s"
        elif request.capability == "music" and have + 0.05 < needed:
            return f"the take runs {have:.1f} s; the cue needs {needed:.1f} s"
        return None

    def check(self, request: AssetRequest, source: Path) -> dict:
        """What a returned file measurably is. Unusable if it is not what the request makes or is too short for the cut."""
        try:
            media = probe(source, request.capability)
        except FilmError as e:
            raise Unusable(f"{request.id}: {e}") from None
        now = next((r for r in self.plan.requests if r.id == request.id), request)   # the cut as it is today
        problem = self._fit(request, media, local=False, needed=now.ask.get("needed"))
        if problem:
            raise Unusable(f"{request.id}: {problem}; not accepted")
        return media

    def _retouched(self, request: AssetRequest, record: dict, sha: str) -> bool:
        """The frame in place is the accepted correction of the recorded one (studio.stills accept)."""
        if request.capability != "image":
            return False
        from . import stills
        note = stills.accepted(self.plan.film).get(request.name)
        if not note or note.get("sha256") != sha or note.get("replaced_sha256") != record["sha256"]:
            return False
        record.setdefault("processing", []).append(
            {"operation": "retouch", "tool": "studio.stills accept", "input_path": note["replaced"],
             "input_sha256": record["sha256"], "output_path": record["path"], "output_sha256": sha,
             "retouch": note.get("retouch")})
        record.update(sha256=sha, media=probe(self.work / record["path"], "image"))
        return True

    def _evidence(self, request: AssetRequest, record: dict | None, fingerprint: str) -> str | None:
        """What the studio's own records say against taking the file in place for this request."""
        relative = self.plan.slots[request.id]
        if record and record.get("fingerprint") != fingerprint and record.get("sha256") == self.hashes.of(relative):
            return (f"{relative} is still the file taken for an earlier form of this request (the request or "
                    "something it is made from has changed since): make it again")
        if request.capability == "image":
            prompts = self.work / "stills" / "prompts.json"
            if prompts.exists():
                made_from = json.loads(prompts.read_text()).get(request.name)
                if made_from is not None and made_from != request.prompt:
                    return "stills/prompts.json: the frame was encoded from another prompt than the film has now"
        return None

    def survey(self, *, adopt=False, only=None, force=False) -> tuple[dict, dict]:
        """(assets, states): the files requests can be made from, and where every request stands.

        accepted           the file in place answers the request as the film has it
        unfit              ... but its length no longer suits its place in the cut
        found              a file is in place that the journal knows nothing of (adopt it)
        stale              the file in place answers an earlier form of the request
        changed, lost      the accepted file was replaced by another, or is gone (adopt, install or store pull)
        made               an attempt succeeded but its file is not in place (install)
        missing            nothing yet
        blocked            something it is made from is not accepted
        waiting_for_asset, review, running, outcome_unknown, failed, rejected     its attempt (see the module notes)

        With adopt, files the studio's own steps wrote are taken as accepted on the way."""
        assets, states, changed = {}, {}, False
        for key, relative in self.plan.sources.items():
            if (self.work / relative).is_file():
                assets[key] = {"id": key, "path": relative, "sha256": self.hashes.of(relative),
                               "media": {"mime_type": "audio/wav"}}
        for request in self.plan.requests:
            rid, relative = request.id, self.plan.slots[request.id]
            route = self.plan.routes[request.route]
            missing = [r for r in request.references if r not in assets]
            if missing:
                states[rid] = {"state": "blocked", "blocked_by": missing}
                continue
            fingerprint = request.fingerprint(assets)
            record, here = self.slots.get(rid), (self.work / relative).is_file()
            state = {"fingerprint": fingerprint}
            current = bool(record) and record.get("fingerprint") == fingerprint
            if current and not here:
                state["state"] = "lost"
            elif current:
                sha = self.hashes.of(relative)
                if sha != record["sha256"] and self._retouched(request, record, sha):
                    changed = True
                state["state"] = "accepted" if sha == record["sha256"] else "changed"
            else:
                job = self.jobs.get(fingerprint)
                if job and job["state"] != "rejected":
                    state["state"] = {"succeeded": "made", "submitting": "outcome_unknown"}.get(job["state"], job["state"])
                    if job["state"] == "waiting_for_asset" and job.get("review_file"):
                        state.update(state="review", review_file=job["review_file"])
                    state["attempt_id"] = job["id"]
                elif here and route.local:
                    state["state"] = "stale" if record else "found"
                else:
                    state["state"] = "rejected" if job else "missing"
                    if here:
                        state["in_place"] = "a file made otherwise; it is kept in old/ when the request's own arrives"
            wanted = adopt and route.local and here and state["state"] in ("found", "stale", "changed") \
                and (not only or rid in only)
            if wanted:
                problem = self._evidence(request, record, fingerprint)
                if problem and not force:
                    state["refused"] = problem
                else:
                    record = {"id": rid, "path": relative, "sha256": self.hashes.of(relative),
                              "fingerprint": fingerprint, "requested_route": request.route, "source": "local",
                              "reported_model": None, "reported_revision": None,
                              "media": probe(self.work / relative, request.capability), "accepted_at": time.time()}
                    if problem:     # taken on the person's word; the record says what spoke against it
                        record["taken_despite"] = problem
                    self.slots[rid] = record
                    state.update(state="accepted", adopted=True)
                    changed = True
            if state["state"] == "accepted":
                problem = self._fit(request, record["media"], local=route.local)
                if problem:
                    state.update(state="unfit", detail=problem)
                assets[rid] = record
            states[rid] = state
        if changed:
            self.save_slots()
        else:
            self.hashes.save()
        return assets, states

    # ---- attempts
    def approved(self):
        if not self.plan.data["production_approved"]:
            raise FilmError("Nothing is sent to a provider until the film's maker says so: "
                            "\"production_approved\": true in the work folder's production.json")

    def begin(self, request: AssetRequest, assets: dict, *, execution: str) -> dict:
        fingerprint = request.fingerprint(assets)
        existing = self.jobs.get(fingerprint)
        if existing:
            if existing["state"] in ("submitting", "outcome_unknown"):
                raise FilmError(f"{request.id}: an earlier submission got no answer; reconcile it before anything is sent again")
            if existing["state"] == "failed":
                raise FilmError(f"{request.id}: its attempt failed; a new attempt needs a new take "
                                f"(PRODUCTION['takes'][{request.id!r}] = {request.take + 1})")
            if existing["state"] != "rejected":     # under way or over: asked after, never started a second time
                raise FilmError(f"{request.id}: its attempt is already {existing['state'].replace('_', ' ')}; ask after "
                                f"it (resume --job {existing['id']}), it is not sent again")
        self.approved()
        if any(j["request"]["id"] == request.id and j["state"] in ("submitting", "outcome_unknown", "running")
               for j in self.jobs.values()):
            raise FilmError(f"{request.id}: an earlier attempt is unresolved; resume or reconcile it first")
        if request.capability == "video" and self.plan.estimated:
            raise FilmError(f"{request.id}: shot lengths are still estimates; record and measure the recitation first "
                            "(studio.voicecheck, studio.timeline)")
        if execution not in ("api", "agent"):
            raise FilmError(f"{request.id}: {execution!r} is not a way to send a request")
        route = self.plan.routes[request.route]
        job = {"id": fingerprint, "request": asdict(request), "state": "submitting", "ticket": None,
               "created_at": time.time(), "asset": None, "inputs": {key: assets[key] for key in request.references},
               "route_spec": asdict(route), "execution": execution}
        if existing:
            job["rejections"] = existing.get("rejections", []) + [existing.get("error", "rejected")]
        # Intent first: a crash from here on leaves a record that stops a blind repeat.
        self.jobs[fingerprint] = job
        self.save()
        try:
            self.ledger.reserve(request, route, fingerprint, self.plan.price(request))
        except Exception:
            if existing:
                self.jobs[fingerprint] = existing
            else:
                del self.jobs[fingerprint]
            self.save()
            raise
        return job

    def submitted(self, job: dict, ticket: dict):
        if not isinstance(ticket, dict) or not ticket.get("id"):
            raise FilmError("a provider's job is known by its id; none was given")
        job.update(state="running", ticket=ticket)
        job.pop("error", None)
        self.save()
        self.ledger.finish(job["id"], state="submitted")

    def waiting(self, job: dict):
        job["state"] = "waiting_for_asset"
        self.save()

    def uncertain(self, job: dict, error: str):
        """No clear answer. With a job id it can be asked about again; without one it has to be reconciled."""
        if job["state"] == "succeeded":
            return
        job.update(state="running" if job.get("ticket") else "outcome_unknown", error=error)
        self.save()

    def rejected(self, job: dict, error: str):
        """Refused outright, or never sent: nothing was started, nothing is owed, and it may be sent again."""
        job.update(state="rejected", error=error)
        self.save()
        self.ledger.release(job["id"])

    def fail(self, job: dict, error: str, amount=None):
        """A known failure: the job failed at the provider, or what it returned cannot be used. Only a new take asks again."""
        job.update(state="failed", error=error)
        self.save()
        if self.ledger.record_for(job["id"]):
            self.ledger.finish(job["id"], amount, state="failed")

    def complete(self, job: dict, source: Path, *, reported_model=None, reported_revision=None, source_job_id=None,
                 amount=None, confirmed=False, synced_audio_hashes=None, processing=None) -> dict:
        """Take a file as the attempt's result: measured, checked against what was asked, kept as it came."""
        request = request_from(job["request"])
        source = Path(source)
        if job["state"] == "succeeded":
            if file_hash(source) != job["asset"]["sha256"]:
                raise FilmError(f"{request.id}: this attempt already has another result; a different file needs a new take")
            return job["asset"]
        if request.fingerprint(job["inputs"]) != job["id"]:
            raise FilmError(f"{request.id}: the attempt's record no longer matches what it was made from")
        spoken = {key: job["inputs"][key]["sha256"] for key in request.references if key.startswith("part:")}
        if not spoken and synced_audio_hashes:
            raise FilmError(f"{request.id}: nobody speaks on camera in this request, but its receipt names a recording "
                            "it was made to (synced_audio_hashes); that receipt belongs to another request")
        if spoken and synced_audio_hashes != spoken:
            raise FilmError(f"{request.id}: someone speaks in this clip; its receipt has to name the recording it was "
                            f"made to, after the clip was looked at: \"synced_audio_hashes\": {json.dumps(spoken)}")
        finishing = validate_processing(self.work, source, processing, original=job.get("review_file"))
        media = self.check(request, source)
        if confirmed and amount is None:
            raise FilmError("a confirmed charge needs the amount that was charged")
        sha = file_hash(source)
        relative = f"{FOLDER}/media/{request.id.replace(':', '-')}.{sha[:16]}{extension(source, request.capability, media)}"
        target = self.work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            fd, tmp = tempfile.mkstemp(prefix=".asset-", dir=target.parent)
            os.close(fd)
            try:
                shutil.copyfile(source, tmp)
                if file_hash(Path(tmp)) != sha:
                    raise FilmError("the file changed while it was being copied")
                os.replace(tmp, target)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        elif file_hash(target) != sha:
            raise FilmError(f"{relative} holds other bytes than its name says")
        ticket = job.get("ticket") or {}
        asset = {"id": request.id, "path": relative, "sha256": sha, "fingerprint": job["id"],
                 "requested_route": request.route, "reported_model": reported_model,
                 "reported_revision": reported_revision, "source_job_id": source_job_id or ticket.get("id"),
                 "requested_settings": {**request.settings, **request.ask},
                 "effective_settings": {k: media[k] for k in ("width", "height", "fps", "duration", "sample_rate", "channels") if k in media},
                 "media": media, "synced_audio_hashes": synced_audio_hashes or {}, "accepted_at": time.time()}
        if finishing:
            asset["processing"] = finishing
        self.ledger.finish(job["id"], amount, confirmed=confirmed)
        job.update(state="succeeded", asset=asset)
        job.pop("error", None)
        self.save()
        return asset

    def install(self, job: dict, fingerprint_now: str | None) -> dict | None:
        """Put a finished attempt's file in its place in the work folder, if the film still asks for exactly it."""
        if job["state"] != "succeeded":
            raise FilmError("only a finished attempt has a file to put in place")
        request = request_from(job["request"])
        if fingerprint_now != job["id"] or request.id not in self.plan.slots:
            return None     # the film has moved on: the result is kept, and used if the film comes back to it
        asset, relative = job["asset"], self.plan.slots[request.id]
        source, target = inside(self.work, asset["path"]), self.work / relative
        if not source.is_file() or file_hash(source) != asset["sha256"]:
            raise FilmError(f"{asset['path']} is missing or changed; bring it back (studio.store pull), nothing is made again")
        record = self.slots.get(request.id)
        if record and record.get("attempt_id") == job["id"] and target.is_file() and file_hash(target) == record["sha256"]:
            return record
        moved = []      # what was in its place is set aside only once the new file is whole
        done = conform(source, target, request, asset["media"], self.plan.film, ready=lambda: moved.append(set_aside(target)))
        record = {"id": request.id, "path": relative, "sha256": file_hash(target), "fingerprint": job["id"],
                  "requested_route": request.route, "source": "attempt", "attempt_id": job["id"],
                  "original": {"path": asset["path"], "sha256": asset["sha256"]}, "written": done,
                  "reported_model": asset.get("reported_model"), "reported_revision": asset.get("reported_revision"),
                  "source_job_id": asset.get("source_job_id"), "synced_audio_hashes": asset.get("synced_audio_hashes", {}),
                  "media": probe(target, request.capability), "accepted_at": asset.get("accepted_at")}
        if asset.get("processing"):
            record["processing"] = asset["processing"]
        if moved and moved[0]:
            record["replaced"] = str(Path(relative).parent / moved[0])
        self.slots[request.id] = record
        self.save_slots()
        return record
