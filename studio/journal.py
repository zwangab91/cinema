"""What was asked of which model, what came back, and what it cost (docs/MODELS.md).

Everything here lives in the film's work folder, under journal/:

    attempts.json            every request that was started: its state, the provider's job, what it was made from
    spend.json               what was set aside and what was charged, in each provider's own unit
    accepted.json            which file in the work folder answers which request
    receipts/<attempt>.json  what a provider's answer was saved as
    answers/<attempt>.json   an answer that arrived and could not be read, as it came but for any key in it
                             (.sse for a stream)
    handoffs/<attempt>.json  a request written out for a connected tool or a person to make
    media/<request>.<hash16><ext>        every file a provider returned or a person imported, as it came
    conditioning/<attempt>.<recipe12>.mp3 + .json   the timed voice guide a speaking clip was made to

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
                                                (its own file, or its job found after all, can still be taken)

Intent is written before anything is sent, a provider's job id before it is asked about again. One writer at a time.

A file is held against an attempt only once it was looked at. Where the tool that would look cannot do its work
(ffprobe missing, not finishing or unable to run; a Pillow without the picture's codec) ``probe`` raises
``Unchecked``, the file is kept, and the attempt stays as it is.

attempts.json is written before spend.json. A command that ends between the two leaves them apart; the next one
to open the journal puts that right from the attempt's own record (Journal._heal). A record that lacks what the
commands go on to use is not guessed at: the journal is called unreadable (``is_attempt``, ``is_accepted``,
``is_spend``), and nothing is assumed about what was sent. The same checks are made before each of the three
files is written (``Unwritable``): the studio never leaves a journal on disk that it could not read back.

And a journal never goes back: ``merge`` lays a saved version's journal into this one without dropping an attempt
or what was set aside for it. A request that left two machines, neither knowing of the other, stays in spend.json
twice: once under its attempt, once as a record with ``second_sending_of`` (what was last heard of the other
sending), until what that sending came to is put on record.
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
from .plan import KINDS, AssetRequest, Plan, number, request_from
from .routes import CAPABILITIES, EXECUTIONS, USD_UNITS, FilmError, Route

SOURCE_MIME = {".wav": "audio/wav", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}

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


class Unchecked(FilmError):
    """A file could not be looked at just now (ffprobe is missing, did not finish or cannot run here; this Pillow
    does not read the kind of picture): that says nothing about the file."""


class Unwritable(OSError):
    """One of the journal's files was about to be written with a record its own readers refuse (``is_attempt``,
    ``is_accepted``, ``is_spend``): a fault of the studio's. It is met before the write, so what is on disk is the
    journal as it last read well, and it ends the command as a disk that cannot be written does: nothing goes on
    from a record that was never kept."""


# ------------------------------------------------------------------------------------------------ files
def _kept_readable(path: Path, unreadable) -> None:
    """Call before one of the journal's files is written, with the records its readers would refuse."""
    bad = next(iter(unreadable), None)
    if bad is not None:
        raise Unwritable(f"{path}: not written. Its record of {bad} is not one the journal could read back, and a "
                         "journal that cannot be read stops every command. The file is left as it was. This is a "
                         "fault in the studio, not in the film: nothing was lost, and nothing is sent again")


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


def atomic_bytes(path: Path, raw: bytes):
    """Write a file whole or not at all, and on the disk before anything is written that names it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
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
def lock_at(work: Path, wait: float = 0.0):
    """One command at a time writes the journal of the film in this work folder. A command is refused at once while
    another holds it; `wait` (seconds) lets a write that holds it only for a moment, such as a booking in the spend
    ledger (studio.ledger), wait its turn instead."""
    root = Path(work) / FOLDER
    root.mkdir(parents=True, exist_ok=True)
    with open(root / ".lock", "w") as f:
        until = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    raise FilmError("another command is working on this film's journal; try again when it is done") from None
                time.sleep(0.05)
        yield


@contextmanager
def reading_at(work: Path):
    """For a command that only reads the journal (studio.store plan and save): not while another is writing it.

    It holds the file the writing commands lock, opened for reading, so nothing is written to a work folder that
    is only read - one that perhaps cannot be written at all. Where there is no such file, no command has worked
    on a journal here, and there is nothing to wait for."""
    try:
        f = open(Path(work) / FOLDER / ".lock", "rb")
    except FileNotFoundError:
        yield
        return
    with f:
        try:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FilmError("another command is working on this film's journal; try again when it is done") from None
        yield


def lock(film_slug: str):
    """One command at a time writes a film's journal."""
    return lock_at(work_dir(film_slug))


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


def _ffprobe_runs() -> bool:
    """Whether ffprobe itself can run. Asked when it gave up on a file, before that is held against the file: a
    tool that cannot start (a library it needs is gone) gives up on every file the same way."""
    try:
        return subprocess.run(["ffprobe", "-version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _pillow_reads(path: Path) -> bool:
    """Whether this Pillow can read the kind of picture the file's first bytes say it is."""
    from PIL import features
    with open(path, "rb") as f:
        head = f.read(12)
    if head.startswith(b"\x89PNG"):
        return bool(features.check("zlib"))
    if head.startswith(b"\xff\xd8\xff"):
        return bool(features.check("jpg"))
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return bool(features.check("webp"))
    return True     # no kind of picture the studio takes: nothing that Pillow would be missing


def probe(path: Path, capability: str) -> dict:
    """What a file measurably is. Refuses a file that is not the kind of media the request makes.

    Unchecked, when the tool that would look at it cannot do its work just now: that is not held against the file."""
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
            try:
                readable = _pillow_reads(path)
            except Exception:
                readable = False
            if not readable:
                raise Unchecked(f"{path.name}: could not be looked at just now (the Pillow installed here does not "
                                "read this kind of picture); the file is kept, and is looked at when the command "
                                "is run again") from None
            raise FilmError(f"{path.name}: not a usable picture ({e})") from None
        return {"width": width, "height": height, "format": fmt.lower(),
                "mime_type": "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"}
    kind = "video" if capability == "video" else "audio"
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        result, stopped = None, type(e).__name__
    else:
        stopped = "stopped by a signal" if result.returncode < 0 else None
        if result.returncode > 0 and not _ffprobe_runs():
            stopped = f"it cannot run here (exit {result.returncode})"
    if stopped:     # ffprobe is not there, did not finish or cannot run: the file was not looked at, so nothing is said of it
        raise Unchecked(f"{path.name}: could not be measured just now (ffprobe: {stopped}); the file is kept, and "
                        "is measured when the command is run again")
    try:
        if result.returncode:
            raise ValueError("ffprobe cannot read it")
        info = json.loads(result.stdout.decode("utf-8", "replace"))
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
        if not is_media(capability if capability in CAPABILITIES else None, meta):
            # What is written down here is what the journal is read back by: a take too short to have a length
            # (one sample), or a stream without a size or a rate, is not media the film could use.
            raise ValueError("nothing measurable in it")
        return meta
    except (ValueError, KeyError, StopIteration, ZeroDivisionError, TypeError, AttributeError) as e:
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

    ``ready`` is called with the new file once it is complete, just before it takes its place."""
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
            ready(tmp)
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
            if not all(is_spend(record) for record in self.records):
                raise ValueError("a record without its attempt, unit, state or amount")
        except (ValueError, KeyError) as e:
            raise FilmError(f"{self.path}: unreadable ({e}); not assuming nothing was spent") from None

    def save(self):
        _kept_readable(self.path, (r.get("attempt_id", "an attempt") if isinstance(r, dict) else "an attempt"
                                   for r in self.records if not is_spend(r)))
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
        if amount is not None and (confirmed or not record.get("confirmed")):
            # what was read off the provider's own record stands until another confirmed figure replaces it
            record["amount"] = number(amount, "charged amount")
        if confirmed:
            record.update(price_is_estimate=False, confirmed=True)
        self.save()
        return record

    def restore(self, job: dict, price: float | None):
        """Set aside for an attempt that is on record without it. No budget is asked: the attempt is there."""
        request, route = job["request"], job["route_spec"]
        record = self.record_for(job["id"])
        if record is None:
            record = {"attempt_id": job["id"]}
            self.records.append(record)
        state = {"succeeded": "accepted", "failed": "failed", "running": "submitted"}.get(job["state"], "reserved")
        if job["state"] == "waiting_for_asset" and job.get("review_file"):
            state = "generated_review_pending"
        made = job.get("made_by") if isinstance(job.get("made_by"), dict) else {}
        if isinstance(made.get("route"), str) and isinstance(made.get("unit"), str):
            # its take was booked on the route that made it (Journal.book_on): there, at that route's price
            route = {**route, "name": made["route"], "unit": made["unit"],
                     "evidence_date": str(made.get("evidence_date") or ""),
                     "evidence_source": str(made.get("evidence_source") or "")}
            price = made["estimate"] if _is_number(made.get("estimate")) else None
        record.update(route=route["name"], request_id=request["id"], unit=route["unit"], amount=price or 0,
                      state=state, price_is_estimate=True, evidence_date=route.get("evidence_date", ""),
                      evidence_source=route.get("evidence_source", ""), confirmed=False, restored=True)
        if price is None:
            record["price_unknown"] = True
        if job.get("reopened"):     # how often it went on from a failure is on its money too (Journal._reopened)
            record["reopened"] = max(int(record.get("reopened", 0)), int(job["reopened"]))

    def charged(self, attempt_id, amount):
        """What the provider's own record says was charged, wherever the attempt stands."""
        record = self.record_for(attempt_id)
        if record is None:
            raise FilmError("nothing was set aside for this attempt")
        record.update(amount=number(amount, "charged amount"), price_is_estimate=False, confirmed=True)
        record.pop("price_unknown", None)
        # Counted, so that of two figures read off for one sending the later reading is known (merge, _reading):
        # a figure put right is not put wrong again by a version of an earlier day.
        record["read"] = int(record.get("read", 0)) + 1
        self.save()
        return record

    def release(self, attempt_id):
        """The provider refused the request outright: nothing was started, nothing is owed."""
        record = self.record_for(attempt_id)
        if record:
            record.update(amount=0, state="rejected")
            self.save()

    def booked_on(self, attempt_id, route: Route, amount, *, confirmed=False, asked: str, made_by: dict | None):
        """Book an attempt's money on the route that made its take (an Omni take imported over a Seedance attempt):
        in that route's unit, at ``amount``. What it was booked as under the route it asked is kept beside it
        (``booked_from``), with the evidence (``made_by``); booked on the asked route again, both go. A figure read
        off the provider's record for one unit says nothing of another: it stands only where the unit stays."""
        record = self.record_for(attempt_id)
        if record is None:
            raise FilmError("nothing was set aside for this attempt")
        first = record.get("booked_from") or {k: record.get(k) for k in ("route", "unit", "amount", "confirmed")}
        if route.name == asked:
            record.pop("booked_from", None)
            record.pop("made_by", None)
        else:
            record.update(booked_from=first, made_by=made_by)
        stays = record.get("unit") == route.unit and record.get("route") == route.name
        if confirmed or not (stays and record.get("confirmed")):
            record.update(amount=number(amount, "charged amount"), confirmed=bool(confirmed),
                          price_is_estimate=not confirmed)
            record.pop("price_unknown", None)
            if confirmed:
                record["read"] = int(record.get("read", 0)) + 1
        record.update(route=route.name, unit=route.unit, evidence_date=route.evidence_date,
                      evidence_source=route.evidence_source)
        self.save()
        return record


def _is_number(value, least=0) -> bool:
    """A number the studio's sums can take: not a truth value, not NaN, not endless - and not a whole number so
    large that no float holds it, which JSON can spell and which would end a sum with an error of its own."""
    return type(value) in (int, float) and value == value and least <= value < 1e15


def _is_count(value) -> bool:
    """A whole number of things - pixels, channels, samples in a second: one or more, and no more than fit."""
    return type(value) is int and 0 < value < 2 ** 31


def _is_hash(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def is_media(capability, media) -> bool:
    """Whether a record of what a file measurably is holds what ``probe`` writes for that kind of file."""
    if not isinstance(media, dict) or not isinstance(media.get("mime_type"), str):
        return False
    if capability == "image":
        return media.get("format") in ("png", "jpeg", "webp") and all(_is_count(media.get(k)) for k in ("width", "height"))
    if capability not in CAPABILITIES:      # a file something is made from, such as a selected recording
        return all(_is_number(media[k]) for k in ("duration", "width", "height", "fps", "sample_rate", "channels")
                   if k in media)
    if not (_is_number(media.get("duration")) and media["duration"] > 0 and isinstance(media.get("format"), str)
            and media["format"] and isinstance(media.get("codec"), (str, type(None)))):
        return False
    if capability == "video":
        return (all(_is_count(media.get(k)) for k in ("width", "height"))
                and _is_number(media.get("fps")) and type(media.get("has_audio")) is bool)
    return all(_is_count(media.get(k)) for k in ("sample_rate", "channels"))


def _is_file_record(record, capability=None) -> bool:
    """A file as the journal names one: where it is, what it holds and what it measurably is."""
    return (isinstance(record, dict) and isinstance(record.get("path"), str) and bool(record["path"])
            and _is_hash(record.get("sha256")) and is_media(capability, record.get("media")))


def is_request(saved) -> bool:
    """Whether a request as an attempt recorded it can be read back as one."""
    try:
        if not isinstance(saved, dict) or not isinstance(saved.get("references", []), (list, tuple)):
            return False
        request = request_from(saved)
    except (TypeError, KeyError, AttributeError, ValueError):
        return False
    kind, _, name = request.id.partition(":") if isinstance(request.id, str) else ("", "", "")
    ratio = request.settings.get("aspect_ratio", "16:9") if isinstance(request.settings, dict) else None
    return (kind in KINDS and bool(name) and isinstance(request.route, str) and request.route.count(":") == 1
            and isinstance(request.prompt, str) and all(isinstance(r, str) and r for r in request.references)
            and type(request.take) is int and request.take >= 1 and isinstance(request.route_version, str)
            and isinstance(ratio, str) and re.fullmatch(r"[1-9]\d{0,3}:[1-9]\d{0,3}", ratio) is not None
            and isinstance(request.settings.get("speech", []), list) and isinstance(request.ask, dict)
            and all(_is_number(request.ask[k]) for k in ("seconds", "needed") if k in request.ask))


def is_route(saved) -> bool:
    """Whether a route as an attempt recorded it can be read back as one."""
    try:
        route = Route(**saved)
    except TypeError:
        return False
    return (isinstance(route.name, str) and route.name.count(":") == 1 and route.capability in CAPABILITIES
            and route.execution in EXECUTIONS and isinstance(route.unit, str) and bool(route.unit)
            and isinstance(route.native_model, str) and isinstance(route.transport, dict)
            and isinstance(route.token_prices, dict) and all(_is_number(v) for v in route.token_prices.values())
            and all(v is None or _is_number(v) for v in (route.base, route.per_second))
            and all(_is_number(v) for v in (route.per_reference, route.min_seconds, route.max_seconds))
            and isinstance(route.evidence_date, str) and isinstance(route.evidence_source, str))


def is_attempt(key, job) -> bool:
    """Whether a record of an attempt has what the journal's readers rely on: its state, the request and the route
    as they were sent, what the request was made from, the provider's job if there is one, and its result once
    it has one. A record that does not is not guessed at: the journal is called unreadable."""
    if not (isinstance(key, str) and key and isinstance(job, dict) and job.get("id") == key
            and isinstance(job.get("state"), str) and job["state"] in STATES
            and all(type(job.get(k, 0)) is int and job.get(k, 0) >= 0 for k in ("rev", "reopened"))
            and is_request(job.get("request")) and is_route(job.get("route_spec"))):
        return False
    request, inputs = request_from(job["request"]), job.get("inputs")
    if not isinstance(inputs, dict) or not all(_is_file_record(inputs.get(k)) for k in request.references):
        return False
    asset = job.get("asset")
    if job["state"] == "succeeded" and not _is_file_record(asset, request.capability):
        return False
    return (isinstance(job.get("ticket"), (dict, type(None))) and isinstance(job.get("review_file"), (str, type(None)))
            and isinstance(job.get("rejections", []), list) and isinstance(job.get("execution", ""), str)
            and (job.get("created_at") is None or _is_number(job["created_at"]))
            and (asset is None or isinstance(asset, dict)))


def is_accepted(key, record) -> bool:
    """Whether a record of the file that answers a request has what the journal's readers rely on."""
    return (isinstance(key, str) and _is_file_record(record, key.split(":", 1)[0])
            and isinstance(record.get("fingerprint"), str) and isinstance(record.get("processing", []), list)
            and isinstance(record.get("attempt_id"), (str, type(None))))


def is_spend(record) -> bool:
    """Whether a record of money set aside has what every reader of the journal relies on."""
    amount = record.get("amount") if isinstance(record, dict) else None
    return (isinstance(record, dict) and isinstance(record.get("attempt_id"), str) and bool(record["attempt_id"])
            and isinstance(record.get("unit"), str) and bool(record["unit"]) and isinstance(record.get("state"), str)
            and _is_number(amount) and isinstance(record.get("second_sending_of"), (str, type(None)))
            and (record.get("sent_at") is None or _is_number(record["sent_at"]))
            and isinstance(record.get("job"), (dict, type(None))) and isinstance(record.get("seen", []), list)
            and all(type(v) in (bool, int) for v in record.get("seen", []))
            and all(type(record.get(k, 0)) is int and record.get(k, 0) >= 0 for k in ("reopened", "read")))


def is_receipt(key, receipt) -> bool:
    """Whether a saved answer (receipts/<attempt>.json) names its attempt and the file that was kept for it."""
    return (isinstance(receipt, dict) and receipt.get("fingerprint") == key and isinstance(receipt.get("path"), str)
            and bool(receipt["path"]) and _is_hash(receipt.get("sha256")))


def estimate_of(job: dict) -> float | None:
    """What an attempt was expected to cost when it was sent, from its own record; None when no price was known."""
    request, route = request_from(job["request"]), Route(**job["route_spec"])
    return route.estimate(request.ask.get("seconds", 0), sum(k.startswith("image:") for k in request.references))


def second_hint(record: dict) -> str:
    """What settles a sending of a request that no attempt's record follows."""
    return ("what the provider's own record shows it was charged (0 if nothing): "
            f"reconcile --job {record['attempt_id']} --charged AMOUNT. A file it made can be taken for the attempt "
            f"by hand: import --job {record['second_sending_of']} --file FILE")


def settle_hint(job: dict) -> str:
    """What settles an attempt whose outcome is still open."""
    ident = job["id"]
    if job.get("execution") != "api":       # written out for a connected tool or a person
        return f"import its file (import --job {ident} --file FILE) or give it up (reconcile --job {ident} --failed)"
    if job["state"] == "waiting_for_asset":     # generated, and waiting to be looked at
        return (f"look at the clip, then import it (import --job {ident} --file FILE --receipt FILE), or give it "
                f"up (reconcile --job {ident} --failed)")
    if job["state"] == "running":
        return (f"ask after it (resume --job {ident}), or settle it from the provider's own record "
                f"(reconcile --job {ident} --failed)")
    return f"from the provider's own record, reconcile --job {ident} (--ticket FILE | --failed)"


# ------------------------------------------------------------------------------------------------ the journal
class Journal:
    """A film's attempts, spending and accepted files. Callers hold ``lock``."""

    def __init__(self, plan: Plan):
        self.plan = plan
        self.work = work_dir(plan.slug)
        self.root = self.work / FOLDER
        self.root.mkdir(parents=True, exist_ok=True)
        self.jobs = self._read("attempts.json", {})
        if not all(is_attempt(k, v) for k, v in self.jobs.items()):
            raise FilmError(f"{self.root / 'attempts.json'}: unreadable (a record without what an attempt has to "
                            "have); not assuming nothing was sent")
        self.slots = self._read("accepted.json", {})
        if not all(is_accepted(k, v) for k, v in self.slots.items()):
            raise FilmError(f"{self.root / 'accepted.json'}: unreadable (a record without its file, its hash or "
                            "what the file measurably is); not assuming nothing was accepted")
        self.ledger = Ledger(self.root, plan)
        self.hashes = Hashes(self.work)
        self._heal()

    def _heal(self):
        """Put right what a command that ended between the journal's two files left behind.

        An attempt's own record is written first, so it is the one believed: a refused attempt owes nothing, and an
        attempt that is on record has its money set aside, whatever the budget says now."""
        records = {r["attempt_id"]: r for r in self.ledger.records}
        changed = False
        for job in self.jobs.values():
            record = records.get(job["id"])
            if job["state"] == "rejected":
                if record and (record["state"] != "rejected" or record["amount"]):
                    record.update(amount=0, state="rejected")
                    changed = True
            elif record is None or record["state"] == "rejected":
                self.ledger.restore(job, estimate_of(job))
                changed = True
        if changed:
            self.ledger.save()

    def unsettled(self, request_id: str | None = None, *, besides: str | None = None) -> list:
        """Attempts whose outcome is still open: of one request, or of all."""
        return [j for j in self.jobs.values() if j["state"] in UNRESOLVED and j["id"] != besides
                and (request_id is None or j["request"]["id"] == request_id)]

    def second_sendings(self, request_id: str) -> list:
        """What is on record of sendings of a request that no attempt's record follows (the request left two
        machines, ``merge``) and whose outcome is still open: each may still be charged, and may still end in the
        result. Like an attempt that is open, it holds a new attempt at the request back until it is settled."""
        return [r for r in self.ledger.records if r.get("second_sending_of") and r.get("request_id") == request_id
                and r.get("attempt_state") in UNRESOLVED and not r.get("confirmed")]

    def note(self, job: dict, **fields):
        """Write something down about an attempt."""
        job.update(fields)
        self._written(job)
        self.save()

    @staticmethod
    def _written(job: dict):
        """Every change to an attempt's record is counted, so that of two copies the later one can be told."""
        job["rev"] = int(job.get("rev", 0)) + 1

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
        _kept_readable(self.root / "attempts.json", (k for k, v in self.jobs.items() if not is_attempt(k, v)))
        atomic_json(self.root / "attempts.json", self.jobs)

    def save_slots(self):
        _kept_readable(self.root / "accepted.json", (k for k, v in self.slots.items() if not is_accepted(k, v)))
        atomic_json(self.root / "accepted.json", self.slots)
        self.hashes.save()

    # ---- what the work folder holds
    def _fit(self, request: AssetRequest, media: dict, *, local: bool, needed=None, held=None) -> str | None:
        """Why a take does not cover its place in the cut, or None. A clip may end `held` seconds early where the plan
        asked it to end on its last key frame under the shot's fade out: the edit holds that frame there."""
        needed = request.ask.get("needed") if needed is None else needed
        held = request.ask.get("held", 0) if held is None else held
        if needed is None or "duration" not in media:
            return None
        have = media["duration"]
        if request.capability == "video":
            frame = 1.5 / self.plan.film.FPS
            if have + frame < needed - held:
                under = f" ({held:g} s of it under the fade out)" if held else ""
                return f"the clip runs {have:.2f} s; the cut needs {needed - held:.2f} s{under}"
            if local and have > needed + frame:   # the 2.5D step paces its moves to the shot: render it to length
                return f"the clip runs {have:.2f} s; it was made for another cut, which needs {needed:.2f} s"
        elif request.capability == "music" and have + 0.05 < needed:
            return f"the take runs {have:.1f} s; the cue needs {needed:.1f} s"
        return None

    def check(self, request: AssetRequest, source: Path) -> dict:
        """What a returned file measurably is. Unusable if it is not what the request makes or is too short for the cut."""
        try:
            media = probe(source, request.capability)
        except Unchecked:
            raise           # not looked at: the attempt stays as it is, and its saved result is taken in next time
        except FilmError as e:
            raise Unusable(f"{request.id}: {e}") from None
        now = next((r for r in self.plan.requests if r.id == request.id), request)   # the cut as it is today
        problem = self._fit(request, media, local=False, needed=now.ask.get("needed"), held=now.ask.get("held", 0))
        if problem:
            raise Unusable(f"{request.id}: {problem}; not accepted")
        return media

    def _retouched(self, request: AssetRequest, record: dict, sha: str) -> bool:
        """The file in place is the accepted correction of the recorded one: a still corrected with
        studio.stills accept, or a clip given back the frame its provider dropped once a second or retimed to an
        even step (studio.mend), its detail restored (studio.restore), or both, in either order (each note names
        the file it replaced by its SHA-256, so the chain is followed from the recorded file to the file in place)."""
        if request.capability == "image":
            from . import stills
            steps = [(stills.accepted(self.plan.film).get(request.name), "retouch", "studio.stills accept")]
        elif request.capability == "video":
            from . import mend, restore
            steps = [(note, "mend", "studio.mend") for note in mend.chain(mend.notes(self.work).get(request.name))] + \
                [(restore.notes(self.work).get(request.name), "restore", "studio.restore")]
        else:
            return False
        chain, have, left = [], record["sha256"], [s for s in steps if s[0]]
        while True:
            nxt = next((s for s in left if s[0].get("replaced_sha256") == have and s[0].get("sha256")), None)
            if nxt is None:
                break
            chain.append(nxt)
            left.remove(nxt)
            have = nxt[0]["sha256"]
        if not chain or have != sha:
            return False
        for note, step, tool in chain:
            if step == "mend" and note.get("retimed"):
                step = "retime"
            detail = {"retouch": note.get("retouch")} if step == "retouch" else \
                {"gaps": len(note.get("gaps") or []), **({"swapped": note["swapped"]} if note.get("swapped") else {})} \
                if step == "mend" else \
                {k: note["retimed"].get(k) for k in ("cadence", "phase", "source_steps", "double_steps", "step",
                                                     "made_between")} if step == "retime" else \
                {k: note.get(k) for k in ("endpoint", "model", "request_id", "price_usd")}
            record.setdefault("processing", []).append(
                {"operation": step, "tool": tool, "input_path": note["replaced"], "input_sha256": note["replaced_sha256"],
                 "output_path": record["path"], "output_sha256": note["sha256"], **detail})
        record.update(sha256=sha, media=probe(self.work / record["path"], request.capability))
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
                               "media": {"mime_type": SOURCE_MIME.get(Path(relative).suffix.lower(), "audio/wav")}}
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
                problem, media = self._evidence(request, record, fingerprint), None
                try:
                    media = probe(self.work / relative, request.capability)
                except Unchecked as e:      # not looked at: nothing is said of the file
                    state.update(refused=str(e), unchecked=True)
                except FilmError as e:      # not the media the request makes
                    state.update(refused=str(e), unreadable=True)
                if media is None:
                    pass                    # the others are still taken
                elif problem and not force:
                    state["refused"] = problem
                else:
                    record = {"id": rid, "path": relative, "sha256": self.hashes.of(relative),
                              "fingerprint": fingerprint, "requested_route": request.route, "source": "local",
                              "reported_model": None, "reported_revision": None,
                              "media": media, "accepted_at": time.time()}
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
        for earlier in self.unsettled(request.id, besides=fingerprint):
            # an attempt at an earlier form of this request (its prompt or what it is made from has changed since)
            raise FilmError(f"{request.id}: an earlier attempt at it is {earlier['state'].replace('_', ' ')} and "
                            f"may still be charged; settle it first: {settle_hint(earlier)}")
        for second in self.second_sendings(request.id):
            raise FilmError(f"{request.id}: it left two machines, and the sending this journal does not follow is "
                            f"still open and may still be charged; settle it first: {second_hint(second)}")
        if request.capability == "video" and self.plan.estimated:
            raise FilmError(f"{request.id}: shot lengths are still estimates; record and measure the recitation first "
                            "(studio.voicecheck, studio.timeline)")
        if execution not in ("api", "agent"):
            raise FilmError(f"{request.id}: {execution!r} is not a way to send a request")
        route = self.plan.routes[request.route]
        job = {"id": fingerprint, "request": asdict(request), "state": "submitting", "ticket": None,
               "created_at": time.time(), "asset": None, "inputs": {key: assets[key] for key in request.references},
               "route_spec": asdict(route), "execution": execution, "rev": 1}
        if existing:
            job["rejections"] = existing.get("rejections", []) + [existing.get("error", "rejected")]
            job["rev"] = int(existing.get("rev", 0)) + 1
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

    def _reopened(self, job: dict):
        """An attempt that was settled as failed goes on after all (its job turned up, or its file did).

        What was put on record as charged for the failure no longer says what the attempt costs: its estimate is
        set aside again, unless more than that was charged already. Until the provider's own record is read off
        again (reconcile --charged), the attempt counts against the budget like any other that is under way."""
        # Counted, on the attempt and on its money, so that a copy of either from before (an earlier version,
        # another machine) is known for what it is: a failed attempt goes nowhere but on, so the record that went
        # on is the later one however often the other was written (_place), and a figure read off for the failure
        # says nothing of it any more (_void). The caller writes the attempt's record next.
        job["reopened"] = int(job.get("reopened", 0)) + 1
        record = self.ledger.record_for(job["id"])
        if not record:
            return
        record["reopened"] = max(int(record.get("reopened", 0)) + 1, job["reopened"])
        price = estimate_of(job)
        if not record.get("confirmed"):
            pass
        elif price is None:
            record.update(confirmed=False, price_is_estimate=True, price_unknown=True)
        elif record["amount"] < price:
            record.update(amount=price, confirmed=False, price_is_estimate=True)
        self.ledger.save()

    def submitted(self, job: dict, ticket: dict):
        if not isinstance(ticket, dict) or not isinstance(ticket.get("id"), str) or not ticket["id"].strip():
            raise FilmError("a provider's job is known by its id, as text; none was given")
        if job["state"] == "failed":
            self._reopened(job)     # its money first: a command that ends here leaves too much set aside, not too little
        job.update(state="running", ticket=ticket)
        job.pop("error", None)
        self._written(job)
        self.save()
        self.ledger.finish(job["id"], state="submitted")

    def waiting(self, job: dict):
        job["state"] = "waiting_for_asset"
        self._written(job)
        self.save()

    def uncertain(self, job: dict, error: str):
        """No clear answer. With a job id it can be asked about again; without one it has to be reconciled."""
        if job["state"] == "succeeded":
            return
        job.update(state="running" if job.get("ticket") else "outcome_unknown", error=error)
        self._written(job)
        self.save()

    def rejected(self, job: dict, error: str, *, sent: bool = False):
        """Refused outright (``sent``), or never sent: nothing was started, nothing is owed, and it may be sent again."""
        job.update(state="rejected", error=error, refused_by_provider=bool(sent))
        self._written(job)
        self.save()
        self.ledger.release(job["id"])

    def fail(self, job: dict, error: str, amount=None):
        """A known failure: the job failed at the provider, or what it returned cannot be used. Only a new take asks again."""
        job.update(state="failed", error=error)
        self._written(job)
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
        if job["state"] == "failed":
            self._reopened(job)
        self.ledger.finish(job["id"], amount, confirmed=confirmed)
        job.update(state="succeeded", asset=asset)
        job.pop("error", None)
        self._written(job)
        self.save()
        return asset

    def book_on(self, job: dict, route: Route, amount=None, *, confirmed=False) -> dict:
        """Book a finished attempt's money on the route that made its take, where that is not the route it asked
        (a take made elsewhere and imported over it: produce import --route). At ``amount`` where it is given,
        else at that route's price for the take as it measures (its seconds, its pictures up to what the route
        takes). The attempt's own record says so first (``made_by``), then its money moves (Ledger.booked_on).
        Booked on the asked route again, both go back to its estimate."""
        request = request_from(job["request"])
        if job["state"] != "succeeded":
            raise FilmError(f"{request.id}: only an attempt whose take is in can be booked on the route that made it")
        if route.capability != request.capability:
            raise FilmError(f"{request.id}: {route.name} makes {route.capability}, not {request.capability}")
        if confirmed and amount is None:
            raise FilmError("a confirmed charge needs the amount that was charged")
        asset = job["asset"]
        seconds = 0 if request.capability == "image" else asset["media"].get("duration", request.ask.get("seconds", 0))
        pictures = min(sum(k.startswith("image:") for k in request.references), route.max_refs)
        if route.name == request.route:
            made, price = None, estimate_of(job)      # what was set aside for it when it was asked
        else:
            price = route.estimate(seconds, pictures)
            made = {"route": route.name, "unit": route.unit, "estimate": price, "seconds": round(seconds, 3),
                    "pictures": pictures, "reported_model": asset.get("reported_model"),
                    "source_job_id": asset.get("source_job_id"), "evidence_date": route.evidence_date,
                    "evidence_source": route.evidence_source}
        if amount is None and price is None:
            raise FilmError(f"{request.id}: no price is known for {route.name}; give what the take was charged "
                            "(--charged AMOUNT)")
        if made != job.get("made_by"):
            if made is None:
                job.pop("made_by", None)
            else:
                job["made_by"] = made
            self._written(job)
            self.save()
        return self.ledger.booked_on(job["id"], route, price if amount is None else amount, confirmed=confirmed,
                                     asked=request.route, made_by=made and {**made, "at": time.time()})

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
        moved, measured = [], {}

        def ready(new):     # what was in its place is set aside only once the new file is whole and measured
            measured.update(probe(new, request.capability))
            moved.append(set_aside(target))

        done = conform(source, target, request, asset["media"], self.plan.film, ready=ready)
        record = {"id": request.id, "path": relative, "sha256": file_hash(target), "fingerprint": job["id"],
                  "requested_route": request.route, "source": "attempt", "attempt_id": job["id"],
                  "original": {"path": asset["path"], "sha256": asset["sha256"]}, "written": done,
                  "reported_model": asset.get("reported_model"), "reported_revision": asset.get("reported_revision"),
                  "source_job_id": asset.get("source_job_id"), "synced_audio_hashes": asset.get("synced_audio_hashes", {}),
                  "media": measured, "accepted_at": asset.get("accepted_at")}
        if asset.get("processing"):
            record["processing"] = asset["processing"]
        if moved and moved[0]:
            record["replaced"] = str(Path(relative).parent / moved[0])
        self.slots[request.id] = record
        self.save_slots()
        return record


# ------------------------------------------------------------------------------------------------ two journals into one
ORDER = ("submitting", "rejected", "outcome_unknown", "running", "waiting_for_asset", "failed", "succeeded")
# Of two sendings of one request, the one followed is the one more likely to end in a result the film can use.
PROMISE = ("failed", "submitting", "outcome_unknown", "running", "waiting_for_asset", "succeeded")
MERGED = (("attempts.json", dict), ("spend.json", list), ("accepted.json", dict))
SECOND = ("second_sending_of", "sent_at", "attempt_state", "job", "seen")   # what only the record of a second sending has


def _place(job: dict) -> tuple:
    """How far along a record of an attempt is.

    A result that is in is never given up for a record that is still asking; a record that says the request was
    sent (or may have been) never for one that was only refused; and one that names the provider's job never for
    one that does not know it. Any of those may simply have been written more often - every refusal, every failed
    look at a job and every answer read again is a write - and a job, once on record, is never taken off it, so
    the record without one cannot be the later word. Nor can one that has not gone on from a failure as often
    (``reopened``): a failed attempt goes nowhere else. Then how often it was written, how often refused, and
    where it stands."""
    state = job["state"]
    return (state == "succeeded", state != "rejected", isinstance(job.get("ticket"), dict), int(job.get("reopened", 0)),
            int(job.get("rev", 0)), len(job.get("rejections") or []), ORDER.index(state))


def _two_sendings(a: dict, b: dict) -> bool:
    """Whether two records of one attempt are of two sendings: the request left two machines, neither knowing of
    the other. A sending is told by when it was begun; a record that was only refused sent nothing."""
    return a["state"] != "rejected" and b["state"] != "rejected" and a.get("created_at") != b.get("created_at")


def _promise(job: dict, state: str | None = None) -> tuple:
    state = state or job["state"]
    return (PROMISE.index(state) if state in PROMISE else -1, -(job.get("created_at") or 0))    # between equals, the one sent first


def _text(record: dict) -> str:
    """A record as text. Where nothing else tells two records apart, the one that sorts later as text is kept:
    that says nothing of the records, but two machines that load each other's journal then keep the same one."""
    return json.dumps(record, sort_keys=True, ensure_ascii=False)


def _void(old: dict, new: dict) -> bool:
    """Whether what ``old`` says a sending was charged says nothing of the sending as ``new`` knows it.

    A figure is read off the provider's record for a sending as it stood then. One read off for a failure does
    not outlast the failure: once the sending has gone on (its job turned up, its file was taken - counted in
    ``reopened`` - or it simply is not failed any more), its estimate is what is set aside, on every machine and
    whichever version is loaded. A figure higher than that estimate is kept all the same: it errs on the careful
    side."""
    gone_on = int(old.get("reopened", 0)) < int(new.get("reopened", 0)) or (old["state"] == "failed" and new["state"] != "failed")
    return gone_on and old["amount"] < new["amount"]


def _reading(record: dict) -> tuple:
    """When a record's figure was read off the provider's record, as far as two records of one sending can be
    put in order: after how many times the sending went on from a failure, and as which reading (``charged``)."""
    return int(record.get("reopened", 0)), int(record.get("read", 0))


def _supersedes(old: dict, new: dict) -> bool:
    """Whether the figure ``old`` holds, read off the provider's own record, stands in place of what ``new`` says.

    Not once it is void (``_void``). Over another figure that was read off, only as the later reading. Over an
    estimate, unless the record with the estimate has been read off later than that - then the figure was known
    there, and has been put right or withdrawn since; a version of an earlier day does not bring it back. Nor
    where the two are kept in other units (a take booked on the route that made it): a figure in one unit says
    nothing of an amount in another."""
    if not old.get("confirmed") or _void(old, new) or old.get("unit") != new.get("unit"):
        return False
    if new.get("confirmed"):
        return _reading(old) > _reading(new)
    return int(old.get("read", 0)) >= int(new.get("read", 0))


def _gone_on(new: dict, old: dict | None) -> dict:
    """``new``, counted as having gone on from a failure as often as ``old`` knows its sending did - and once more
    where the figure ``old`` holds was read off for a failure that ``new`` has left behind (``_void``).

    What is known of a sending is not unlearned, whichever record its money follows, and a figure that is
    withdrawn stays withdrawn. Without the count, nothing in ``new`` would say so once its sending has failed
    again: a copy of ``old`` - a version of an earlier day, another machine's journal - would then put "read off
    as charged" back in place of what is set aside."""
    if not old:
        return new
    count = int(old.get("reopened", 0)) + bool(old.get("confirmed") and _void(old, new))
    return new if int(new.get("reopened", 0)) >= count else {**new, "reopened": count}


def _stands(a: dict, b: dict) -> dict:
    """Of two records of what one sending came to, where the attempt's own record does not say which to keep.

    A figure read off the provider's record before an estimate, where it stands in its place (``_supersedes``);
    of two such figures the later reading, then the higher. Whichever machine does the choosing, the choice is
    the same, and where nothing else decides the budget errs on the careful side."""
    if bool(a.get("confirmed")) != bool(b.get("confirmed")):
        read_off, other = (a, b) if a.get("confirmed") else (b, a)
        return _gone_on(read_off, other) if _supersedes(read_off, other) else _gone_on(other, read_off)
    kept = max(a, b, key=lambda r: (_reading(r), r["amount"], _text(r)))
    return _gone_on(kept, b if kept is a else a)


def _second_sending(job: dict, record: dict | None) -> dict:
    """What is set aside for a sending of a request that its attempt's record does not follow.

    It was sent, so it may be charged. It stays in the budget under a name of its own, with the provider's job
    where one is known, until what it came to is read off the provider's own record (reconcile --charged)."""
    if record is None:      # its money did not come with it: its estimate, as for any attempt found without
        price = estimate_of(job)
        record = {"unit": job["route_spec"]["unit"], "amount": price or 0, "state": "reserved",
                  "price_is_estimate": True, "confirmed": False, "restored": True}
        if price is None:
            record["price_unknown"] = True
        if job.get("reopened"):
            record["reopened"] = int(job["reopened"])
    ticket = job.get("ticket")
    return {**record, "attempt_id": f"{job['id']}+{job.get('created_at')!r}", "second_sending_of": job["id"],
            "sent_at": job.get("created_at"), "request_id": job["request"]["id"], "route": job["request"]["route"],
            "attempt_state": job["state"], "job": ticket if isinstance(ticket, dict) else None,
            "seen": list(_place(job))}      # how far along the record was that this was read off


def _carried(new: dict, old: dict | None) -> dict:
    """``new`` with what ``old`` knew of the same sending's cost, where that still holds.

    A figure read off the provider's own record is not replaced by an estimate, nor by an earlier reading -
    unless it was read off for a failure and the sending has gone on since: what a failure was charged says
    nothing of a job that was found after all (``_supersedes``)."""
    if old and _supersedes(old, new):
        carried = {**new, "amount": old["amount"], "confirmed": True, "price_is_estimate": False}
        carried.pop("price_unknown", None)
        for count in ("reopened", "read"):      # the figure comes with when it was read
            if count in old or count in carried:
                carried[count] = max(int(old.get(count, 0)), int(carried.get(count, 0)))
        return carried
    return _gone_on(new, old)


def _caught_up(job: dict, word: dict) -> dict:
    """A sending's own record, brought up to what was last heard of it: ``word`` is a second-sending record that
    was read off a later record of the same sending on another machine.

    A journal may follow a sending by a copy of its record from an earlier day (a version of that day was loaded)
    while it has been told since where the sending stands: its job was found, it failed. The record is not left
    behind what the journal already knew - a job on record stays on record. A result is the one thing that cannot
    be caught up with, because its file is on the machine that took it in: there the job is asked after again,
    where one is known."""
    state, ticket, seen = word.get("attempt_state"), word.get("job"), list(word.get("seen") or ())
    if len(seen) != len(_place(job)) or job["state"] == "succeeded":
        return job
    if state == "succeeded":
        if not isinstance(ticket, dict):
            return job
        state = "running"
    elif state not in UNRESOLVED and state != "failed":
        return job
    out = {**job, "state": state, "reopened": max(int(job.get("reopened", 0)), int(seen[3])),
           "rev": max(int(job.get("rev", 0)), int(seen[4]))}
    if isinstance(ticket, dict):
        out["ticket"] = ticket
    if state == "failed":
        out["error"] = job.get("error") or "failed, as another machine's journal last recorded it"
    else:
        out.pop("error", None)
    if not out["reopened"] and "reopened" not in job:
        del out["reopened"]
    return out


def _later(a: dict, b: dict) -> dict:
    """Of two records of one second sending, the one read off the later record of it (``seen``), with what the
    other knew of its cost carried over; where neither is later, the one that stands (``_stands``)."""
    seen_a, seen_b = list(a.get("seen") or ()), list(b.get("seen") or ())
    if seen_a == seen_b:
        return _stands(a, b)
    return _carried(a, b) if seen_a > seen_b else _carried(b, a)


def merge(work: Path, saved: dict, *, write: bool = True) -> dict:
    """Lay a saved version's journal into the work folder's (studio.store pull).

    A journal says what was sent and what it cost. That does not go back to an earlier day when a film's files
    do: an attempt on record here stays on record, with what was set aside for it, and an attempt only the saved
    version knows (another machine's) is added.

    Of two records of one attempt the one that is further along is kept: one whose result is in before any that
    is still open, one that says the request was sent before any that was only refused, and one that names the
    provider's job before any that does not (``_place``). The money follows the record that is kept. A charge
    read off the provider's own record is never replaced by an estimate - except one that was read off for a
    failure the attempt has since gone on from, where the higher figure stands. Of two charges read off, the
    later reading stands (``_supersedes``): a figure that was put right stays right.

    Where nothing tells two records apart (one step written on each machine in its own words; one record of the
    attempt and two of its money) the choice is made so that it comes out the same whichever machine makes it
    (``_text``, ``_stands``): two machines that load each other's journal end with the same records.

    Two records that were begun at different times are two sendings: the request left two machines. The one more
    likely to end in a result is followed (``_promise``); the other stays in spend.json under a name of its own
    (``second_sending_of``), because it may be charged as well. That record is what this journal last heard of
    the other sending: its state, its job and its money as they stood in the record it was read off (``seen``
    says how far along that was). Whenever the sending's own record is met again it is read off anew, so a job
    found after it was given up is set aside for again here too; and which sending to follow is decided by the
    latest word either journal has of each. Where the sending that is followed is known here only by an earlier
    copy of its record (a version of an earlier day was loaded), that record is brought up to the latest word
    (``_caught_up``): what a journal has learned of a sending it does not unlearn.

    Which file answers a request is taken from the saved version only where its record names the file now in
    place and the one here does not.

    ``saved`` maps attempts.json, spend.json and accepted.json to the saved version's text of each (one that is
    left out was not saved). Returns, per file, how many entries came from the saved version and how many here it
    did not have - and, for the money, how many second sendings between the two are not yet settled; with
    ``write`` off it only checks that both journals can be read."""
    work = Path(work)
    root = work / FOLDER

    def read(name, kind, text=None):
        where = str(root / name) if text is None else f"the saved version's {FOLDER}/{name}"
        try:
            if text is not None:
                value = json.loads(text)
            else:
                value = json.loads((root / name).read_text(encoding="utf-8")) if (root / name).exists() else kind()
        except ValueError:
            value = None
        entries = list(value.values()) if isinstance(value, dict) else value
        good = isinstance(value, kind) and all(isinstance(e, dict) for e in entries)
        if good and name == "attempts.json":
            good = all(is_attempt(k, v) for k, v in value.items())
        if good and name == "spend.json":
            good = all(is_spend(e) for e in entries)
        if good and name == "accepted.json":
            good = all(is_accepted(k, v) for k, v in value.items())
        if not good:
            raise FilmError(f"{where}: unreadable; the journal is left as it is, and nothing else was changed")
        return value

    mine = {name: read(name, kind) for name, kind in MERGED}
    theirs = {name: read(name, kind, saved[name]) if saved.get(name) is not None else kind() for name, kind in MERGED}

    # What either journal has heard of a sending that it does not follow: kept beside the attempt, in spend.json.
    heard = {}
    for record in mine["spend.json"] + theirs["spend.json"]:
        if record.get("second_sending_of") is not None:
            at = (record["second_sending_of"], record.get("sent_at"))
            heard[at] = _later(record, heard[at]) if at in heard else record

    def stands_at(job) -> str:
        """Where a sending stands as far as either journal knows: by its own record, or by what was read off a
        later record of it on another machine (a job found, a failure) and kept beside the attempt."""
        word = heard.get((job["id"], job.get("created_at")))
        if word and isinstance(word.get("attempt_state"), str) and list(word.get("seen") or ()) > list(_place(job)):
            return word["attempt_state"]
        return job["state"]

    jobs, taken, twice = dict(mine["attempts.json"]), set(), {}
    for key, job in theirs["attempts.json"].items():
        here = jobs.get(key)
        if here is not None and _two_sendings(here, job):
            better = (_promise(job, stands_at(job)), _text(job)) > (_promise(here, stands_at(here)), _text(here))
            twice[key] = here if better else job        # the sending that is not followed
        else:
            better = here is None or (_place(job), _text(job)) > (_place(here), _text(here))
        if better:
            jobs[key] = job
            taken.add(key)
    # A sending that is followed by an earlier copy of its record is brought up to the latest word on it.
    caught = set()
    for key, job in list(jobs.items()):
        word = heard.get((key, job.get("created_at")))
        if word is not None and job["state"] != "rejected" and list(word.get("seen") or ()) > list(_place(job)):
            jobs[key] = _caught_up(job, word)
            if jobs[key] is not job:
                caught.add(key)

    ours = {r["attempt_id"]: r for r in mine["spend.json"]}
    other = {r["attempt_id"]: r for r in theirs["spend.json"]}
    second = {}
    for key, job in twice.items():      # what was set aside for it goes with it, under its own name
        extra = _second_sending(job, (ours if key in taken else other).get(key))
        second[extra["attempt_id"]] = extra
    spend, spend_taken = [], 0
    for key in list(ours) + [k for k in other if k not in ours]:
        a, b = ours.get(key), other.get(key)
        if key in twice:                # each sending has its own money; neither figure says anything of the other
            chosen = b if key in taken else a
            if chosen is None:
                continue                # set aside again when the journal is next opened (Journal._heal)
        elif a is not None and b is not None and a.get("second_sending_of") and b.get("second_sending_of"):
            chosen = _later(a, b)       # a second sending, as each machine last heard of it
        elif a is not None and b is not None and mine["attempts.json"].get(key) == theirs["attempts.json"].get(key):
            chosen = _stands(a, b)      # one record of the attempt, two of its money
        else:
            chosen, left = (b, a) if a is None or (b is not None and key in taken) else (a, b)
            chosen = _carried(chosen, left)
        spend_taken += chosen is not a and chosen != a
        spend.append(chosen)
    at = {r["attempt_id"]: n for n, r in enumerate(spend)}
    for ident, extra in second.items():
        if ident not in at:
            spend.append(extra)
        else:       # known as a second sending before: now read off its own record again, where that is the later word
            spend[at[ident]] = _later(extra, spend[at[ident]])
    # The sending an attempt's record follows is counted under the attempt itself, not a second time.
    followed = {(key, job.get("created_at")) for key, job in jobs.items() if job["state"] != "rejected"}
    doubled = {r["second_sending_of"]: r for r in spend
               if r.get("second_sending_of") is not None and (r["second_sending_of"], r.get("sent_at")) in followed}
    spend = [r for r in spend if r.get("second_sending_of") not in doubled or doubled[r["second_sending_of"]] is not r]
    known = {r["attempt_id"] for r in spend}
    for n, record in enumerate(spend):
        extra = doubled.get(record["attempt_id"])
        if extra is None:
            continue
        if record["attempt_id"] in caught:      # what was kept beside the attempt is the later word on its money too
            later = {**{k: v for k, v in extra.items() if k not in SECOND}, "attempt_id": record["attempt_id"]}
            spend[n] = _carried(later, record)
        else:                                   # what was read off the provider's record for it stands, as above
            spend[n] = _carried(record, extra)
    # Where the attempt's own money did not come along, what was kept beside it becomes it - if it still says what
    # the attempt is: what a failure came to is not what an attempt that has gone on is set aside for (_heal does that).
    spend += [{**{k: v for k, v in extra.items() if k not in SECOND}, "attempt_id": key}
              for key, extra in doubled.items()
              if key not in known and (extra["state"] == "failed") == (jobs[key]["state"] == "failed")]

    def in_place(record) -> bool:
        try:
            path = inside(work, record["path"])
            return path.is_file() and file_hash(path) == record["sha256"]
        except (FilmError, KeyError, TypeError, OSError):
            return False

    slots, slots_taken = dict(mine["accepted.json"]), 0
    for key, record in theirs["accepted.json"].items():
        here = slots.get(key)
        if here is None or (here != record and in_place(record) and not in_place(here)):
            slots[key] = record
            slots_taken += 1

    merged = {"attempts.json": jobs, "spend.json": spend, "accepted.json": slots}
    _kept_readable(root / "attempts.json", (k for k, v in jobs.items() if not is_attempt(k, v)))
    _kept_readable(root / "spend.json", (r.get("attempt_id") for r in spend if not is_spend(r)))
    _kept_readable(root / "accepted.json", (k for k, v in slots.items() if not is_accepted(k, v)))
    if write:
        for name, _ in MERGED:
            if merged[name] != mine[name] or (name in saved and not (root / name).exists()):
                atomic_json(root / name, merged[name])
    unsettled = sum(1 for r in spend if r["attempt_id"] in second and not r.get("confirmed"))   # of those found now
    return {"attempts": {"taken": len(taken), "only_here": len(set(jobs) - set(theirs["attempts.json"]))},
            "spend": {"taken": spend_taken, "only_here": len(set(ours) - set(other)), "second_sendings": unsettled},
            "accepted": {"taken": slots_taken, "only_here": len(set(slots) - set(theirs["accepted.json"]))}}
