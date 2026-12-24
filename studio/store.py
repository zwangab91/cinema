"""A film's outputs in the bucket (docs/STORAGE.md): what is kept, versions, save, pull and verify.

The convention is the one of zwangab91/storyvid's docs/STORAGE.md, in this repository's own bucket:

    films/<id>/versions/000001.json                every save of a film, written once and never changed
    films/<id>/versions/000001/<record>            that version's records again as plain files, to read in the console
    films/<id>/media/<path>/<stem>.<hash8><ext>    what the models made, named by content: never overwritten,
                                                   kept forever (every take)
    experiments/<id>/...                           the same for a trial that is not the film (a model that was tried)
    renders/films/<id>/<path>                      what the edit assembles from those (the film, the mix): only the
                                                   latest is kept, the next save replaces it
    renders/films/<id>/<path>/<stem>.<hash8><ext>  an earlier cut kept beside the latest (save --keep-renders)

A version record is one JSON object (format 1, as storyvid's):
    {"format": 1, "area", "film", "version", "parent": {"area", "film", "version"} | null,
     "saved", "by", "what", "commit", "link", "note", "session", "layout",
     "records": {"film/film.py": text, "timeline.json": text, ...},
     "files":   {"media/stills/A01.png": {"object", "bytes", "sha256", "md5", "mtime", "generation"}},
     "renders": {"out/tianmu.mp4": {... the same}}}
and carries a short summary as object metadata, so a film's history is one listing. A version is a whole snapshot: it
lists exactly what the film was made of when it was saved, and a file that did not change keeps its object.

What is kept, for a film made here (`collect`): the film on paper (film.py and its exports, from the repository),
the small JSON the steps write and the text files of the work folder's notes/ are records, held as text in the
version; key frames, depth, flow, voice, score, acted faces, clips and the notes' pictures are files; the mix and the
rendered film are renders. Everything else in the work folder is scratch
(caches, previews, check images) and is never saved; `plan` lists it, and `save` names every scratch file it passes
over, so nothing is skipped silently.

Nothing is ever deleted or overwritten outside renders/: the code has no delete, every file and version is written
create-only, and the store's service account could not do otherwise (scripts/setup_storage.sh).

CLI (python -m studio.store):
    plan films/<id> [--manifest FILE]              what a save would hold, and what it would leave out (no access needed)
    save films/<id> --what ".." [--render REL ..]  save the film's work folder as its next version (if anything changed)
    save experiments/<id> --folder DIR --from films/<id>@N     save a plain folder as an experiment's next version
    save experiments/<id> --folder DIR --add       ... laid over the latest version: what the folder lacks is kept
    films [--area experiments]                     list films with their latest version
    history films/<id>                             every version: time, who, what
    show films/<id>[@N] [--files]                  one version's record (without the long texts)
    pull films/<id>[@N] [--renders] [--no-media]   write a version back into the work folder
    verify films/<id>[@N] [--download] [--local]   check every object of a version against its record
    readable films/<id>[@N]                        write a version's records as plain files beside it, if missing
    bucket                                         the bucket's settings and what it holds (a check of the access)
"""
from __future__ import annotations

import argparse
import ast
import base64
import concurrent.futures as cf
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

from . import ROOT, journal, work_dir
from .gcs import FAKE_BUCKET, FAKE_ENV, FAKE_TOKEN, Bucket, NotFound, PreconditionFailed, StoreError, open_bucket
from .routes import FilmError

AREAS = ("films", "experiments")
FORMAT = 1
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")
WORKERS = int(os.environ.get("CINEMA_STORE_WORKERS") or 6)  # files hashed, sent or fetched side by side
META_TEXT = 300  # characters of "what" and "note" kept in the version's object metadata
# a content-named file never changes, so whatever fetched it may keep it (storyvid serves them the same way)
MEDIA_CACHE = "private, max-age=43200, immutable"

# What a film's work folder holds, by how it is kept ("What is kept" in docs/STORAGE.md). Paths are relative to the
# work folder; a pattern matches files in exactly that folder.
FILM_RECORDS = ("film.py", "screenplay.md", "shots.json", "subtitles.srt")  # beside film.py, in the repository
# ... and every other top-level text file of the film's folder (film_records): fixes.json (studio.fixes) and any file
# film.py reads. A version must hold everything its film.py needs: Tianmu's v20 read a retake.json that was never saved.
FILM_EXPORTS = ("screenplay.md", "shots.json", "subtitles.srt")   # written from the film as loaded (studio.cli)
WORK_RECORDS = ("timeline.json", "stills/prompts.json", "stills/accepted.json", "voice/voice.json", "score/score.json",
                "mix/mix.json",
                # the takes a person chose (the studio site's picks), which win over the automatic ranking
                "voice/choices.json", "score/choices.json",
                # which models were asked for what, and what it cost (docs/MODELS.md)
                "production.json", "journal/attempts.json", "journal/spend.json", "journal/accepted.json",
                # paid calls that make no asset of the plan (reviews, finishing, voice conversion): studio.ledger
                "journal/services.json",
                # what was done to a clip after it was accepted (studio.mend, studio.restore): the journal reads these
                # to take the mended or restored clip as the accepted one, and they are the only record of it
                "clips/mended.json", "clips/restored.json",
                # where a line cut from its shot's own take came from (studio.lipsync): the only record of it
                "voice/lipsync.json")
MEDIA = ("stills/*.png", "stills/old/*.png", "depth/*.npz", "flow/*.npy", "voice/raw/*.wav", "voice/parts/*.wav",
         "score/*.wav", "score/takes/*.wav", "face/*.npy", "face/*.json", "face/*.jpg", "clips/*.mp4",
         # takes set aside when another was put in their place, and what providers returned, as it came
         "voice/raw/old/*.wav", "score/takes/old/*.wav", "clips/old/*.mp4", "journal/media/*",
         "journal/receipts/*.json", "journal/handoffs/*.json", "journal/conditioning/*.mp3",
         "journal/conditioning/*.json", "journal/answers/*.json", "journal/answers/*.sse",
         # a handoff's files in its own folder (journal/handoffs/<kind>/...), voice lines set aside, frames imported
         # from elsewhere, the cast's pictures a film names (LIBAI_PICTURE), and the mouth curves of acted clips
         "journal/handoffs/*/*", "voice/parts/old/*.wav", "stills/imported/*.png", "stills/imported/*.jpg",
         "cast/*.png", "cast/*.jpg", "cast/*.webp", "clips/*.npy")
# The journal is never written over by a version's: it is merged (journal.merge), so that what was sent from this
# folder, and what was set aside for it, stays on record whichever version is loaded.
JOURNAL = {f"{journal.FOLDER}/{name}": name for name, _ in journal.MERGED}
APPROVAL = "production.json"    # the maker's go-ahead and budgets: a load does not change the ones given here
SERVICES = "journal/services.json"  # paid calls outside the plan (studio.ledger): merged on a load, like the journal
RENDERS = ("mix/*.wav", "out/{slug}.mp4")
# A work folder's notes: what changed and why, the prompts as they were sent. Text files in notes/ (at any depth) are
# records, kept in the version and as plain files beside it; its pictures (contact sheets, before and after) are files.
NOTES = "notes/"
NOTE_MEDIA = (".jpg", ".jpeg", ".png", ".webp")
TEMP = ("mix/premaster.wav",)
TEXT = (".json", ".md", ".txt", ".py", ".srt")  # a plain folder's top-level files of these kinds are its records


def is_note(rel: str) -> bool:
    """A text file of the work folder's notes/ (kept as a record)."""
    return rel.startswith(NOTES) and rel.endswith(TEXT)


class Conflict(StoreError):
    def __init__(self, message: str):
        super().__init__(409, message)


# ---------------------------------------------------------------------------------------------- names
def check_id(area: str, film: str):
    if area not in AREAS:
        raise StoreError(400, f"area must be one of {', '.join(AREAS)}, not {area!r}")
    if not isinstance(film, str) or not ID.match(film) or ".." in film:
        raise StoreError(400, f"not a film id: {film!r} (letters, digits, _ . -)")


def parse_ref(text: str, default_area: str = "films") -> tuple[str, str, int | None]:
    """'films/tianmu@2' -> ('films', 'tianmu', 2); 'tianmu' -> (default_area, 'tianmu', None)."""
    ref, _, v = text.strip().partition("@")
    area, sep, film = ref.partition("/")
    if not sep:
        area, film = default_area, ref
    check_id(area, film)
    if v and not v.isdigit():
        raise StoreError(400, f"not a version number: {v!r}")
    return area, film, int(v) if v else None


def ref_text(area: str, film: str, version: int | None = None) -> str:
    return f"{area}/{film}" + (f"@{version}" if version else "")


def skipped(rel: str) -> bool:
    """Never saved, whatever the rules say: hidden files, temp and backup files, partial downloads, caches."""
    parts = rel.split("/")
    name = parts[-1]
    return (any(p.startswith(".") or p in ("__pycache__", "node_modules") for p in parts)
            or name.endswith((".tmp", ".bak", ".part", ".pyc", ".lock")) or ".part-" in name or ".tmp." in name)


def safe_rel(rel: str) -> str:
    norm = os.path.normpath(rel).replace(os.sep, "/")
    if not rel or norm.startswith(("../", "/")) or norm == ".." or os.path.isabs(rel) or norm != rel:
        raise StoreError(400, f"unsafe file name: {rel!r}")
    return rel


def content_object(prefix: str, rel: str, sha: str) -> str:
    """media/clips/A01.mp4 + sha -> <prefix>/media/clips/A01.1a2b3c4d.mp4"""
    d, name = rel.rsplit("/", 1) if "/" in rel else ("", rel)
    stem, ext = os.path.splitext(name)
    return f"{prefix}/{d + '/' if d else ''}{stem}.{sha[:8]}{ext}"


def render_object(area: str, film: str, rel: str) -> str:
    return f"renders/{area}/{film}/{rel}"


def version_object(area: str, film: str, n: int) -> str:
    return f"{area}/{film}/versions/{n:06d}.json"


def readable_object(area: str, film: str, n: int, key: str) -> str:
    """A record as a plain file beside its version: films/tianmu/versions/000002/film/screenplay.md"""
    return f"{area}/{film}/versions/{n:06d}/{safe_rel(key)}"


def readable_type(key: str) -> str:
    """Types a browser shows in a tab, with the charset said (the records are Chinese and English)."""
    return "application/json; charset=utf-8" if key.endswith(".json") else "text/plain; charset=utf-8"


def local_files(root: str) -> dict[str, tuple[int, float]]:
    """rel -> (bytes, mtime) for every file in the folder that could be saved (see `skipped`)."""
    out = {}
    if not os.path.isdir(root):
        return out
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("__pycache__", "node_modules"))
        for name in files:
            full = os.path.join(d, name)
            if os.path.islink(full):
                continue
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if skipped(rel):
                continue
            try:
                st = os.stat(full)
            except OSError:
                continue
            out[rel] = (st.st_size, st.st_mtime)
    return out


def hash_file(path: str) -> tuple[str, str]:
    """-> (sha256 in hex, MD5 in base64: the form Cloud Storage lists and checks)."""
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), base64.b64encode(md5.digest()).decode("ascii")


def _match(rel: str, patterns) -> bool:
    d, _, name = rel.rpartition("/")
    for p in patterns:
        pd, _, pn = p.rpartition("/")
        if (d == pd or (any(c in pd for c in "*?[") and fnmatch.fnmatchcase(d, pd))) and fnmatch.fnmatchcase(name, pn):
            return True
    return False


def _text(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def _json_ok(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def same_content(a: dict | None, b: dict | None) -> bool:
    """Two version records hold the same film: the same records, files and renders by content."""
    def shas(r, k):
        return {x: e.get("sha256") for x, e in (r.get(k) or {}).items()}
    return bool(a) and bool(b) and dict(a.get("records") or {}) == dict(b.get("records") or {}) \
        and shas(a, "files") == shas(b, "files") and shas(a, "renders") == shas(b, "renders")


# ---------------------------------------------------------------------------------------------- what is kept
class Plan:
    """What one save holds: records (key -> text), files and renders (key -> path), and the work folder's files that
    are not saved (rel, bytes)."""

    def __init__(self, layout: str):
        self.layout = layout
        self.records: dict[str, str] = {}
        self.files: dict[str, str] = {}
        self.renders: dict[str, str] = {}
        self.retained: dict[str, dict] = {}
        self.retained_version: int | None = None
        self.staged_hashes: dict[str, str] = {}
        self.scratch: list[tuple[str, int]] = []

    def paths(self):
        return {**self.files, **self.renders}

    def retain(self, area: str, film: str, latest: dict | None, pins: dict):
        """Keep named, previously archived media in a folder save without a second local copy.

        A pin has a path and a full SHA-256. Only the store supplies the actual object references.
        Validate before either half of a paired save, then recheck against the head in snapshot.
        """
        if self.layout != "folder" or not latest or latest.get("layout") != "folder":
            raise StoreError(400, "retention requires an existing folder version")
        if (not isinstance(pins, dict) or set(pins) != {"version", "files"} or
                type(pins["version"]) is not int or pins["version"] != latest["version"] or
                not isinstance(pins["files"], dict) or not pins["files"]):
            raise StoreError(409, "expected a nonempty file list pinned to the latest folder version")
        kept = {}
        local = set(self.paths()) | set(self.records)
        for key, sha in pins["files"].items():
            if (not isinstance(key, str) or "/" not in key or "\\" in key or skipped(key) or
                    not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)):
                raise StoreError(400, f"invalid file pin: {key!r}")
            name = content_object(f"{area}/{film}", safe_rel(key), sha)
            old = latest["files"].get(key)
            if not old or old["object"] != name or old["sha256"] != sha or not old.get("generation"):
                raise StoreError(409, f"{key}: pin differs from the latest folder version")
            if key in local:
                raise StoreError(409, f"{key}: retained file also present on disk")
            kept[key] = dict(old)
        if set(latest["files"]) - set(self.files) != set(kept):
            raise StoreError(409, "every missing folder file must have a pin")
        self.retained, self.retained_version = kept, latest["version"]


def collect(film_dir: str, work: str, slug: str, extra_renders=()) -> Plan:
    """A film made here: its folder in the repository and its work folder, sorted into what is kept and how.
    extra_renders: more files of the work folder to keep as renders (delivery copies, which have their own names)."""
    plan = Plan("work")
    for name in film_records(film_dir):
        text = _text(os.path.join(film_dir, name))
        if text is not None:
            plan.records["film/" + name] = text
    local = local_files(work)
    shots = None  # shot ids, to tell a shot's acted face (face/P08.npy) from the looks taken on the way to it
    tl = _text(os.path.join(work, "timeline.json"))
    if tl and _json_ok(tl):
        shots = {s.get("id") for s in json.loads(tl).get("shots") or []}
    extra = {safe_rel(r) for r in extra_renders}
    for r in sorted(extra - set(local)):
        raise StoreError(400, f"{r}: no such file in {work}")
    renders = [p.format(slug=slug) for p in RENDERS]
    # The journal's three files are read as one: never between two of them while a command is writing them
    # (docs/MODELS.md). A version saved half way through a request would say it was never answered.
    # Only read: the folder that is saved is not written to, and may be one that cannot be.
    held = contextlib.ExitStack()
    if any(rel in JOURNAL for rel in local):
        try:
            held.enter_context(journal.reading_at(work))
        except FilmError as e:
            raise StoreError(409, f"{e}") from None
        except OSError as e:
            raise StoreError(403, f"{work}: the journal's lock cannot be read ({type(e).__name__}), so it is not "
                                  "known whether a command is writing the journal; nothing was saved") from None
    with held:
        for rel in sorted(local):
            text = _text(os.path.join(work, rel)) if rel in WORK_RECORDS or is_note(rel) else None
            if text is not None and (not rel.endswith(".json") or _json_ok(text)):  # a half-written one waits
                plan.records[rel] = text
    for rel, (size, _) in sorted(local.items()):
        full = os.path.join(work, rel)
        stem = os.path.splitext(rel.rsplit("/", 1)[-1])[0]
        if rel in WORK_RECORDS or rel in plan.records:
            continue    # read above
        if rel in extra or (_match(rel, renders) and rel not in TEMP):
            plan.renders[rel] = full
        elif (_match(rel, MEDIA) and not (rel.startswith("face/") and (stem not in shots if shots else "_" in stem))) \
                or (rel.startswith(NOTES) and rel.lower().endswith(NOTE_MEDIA)):
            plan.files["media/" + rel] = full
        else:
            plan.scratch.append((rel, size))
    return plan


def film_records(film_dir: str) -> list[str]:
    """The film's records: film.py, its exports and every other top-level text file of its folder (fixes.json, a file
    film.py reads), but no temporary file (*.tmp, dot files)."""
    try:
        names = sorted(os.listdir(film_dir))
    except OSError:
        return []
    out = [n for n in names if os.path.isfile(os.path.join(film_dir, n)) and n.endswith(TEXT)
           and not n.startswith((".", "#")) and not n.endswith((".tmp", "~"))]
    return [n for n in FILM_RECORDS if n in out] + [n for n in out if n not in FILM_RECORDS]


@contextlib.contextmanager
def _work_root(work: str):
    """CINEMA_WORK set so that work_dir(<SLUG>) is this work folder, for as long as the block runs."""
    old = os.environ.get("CINEMA_WORK")
    os.environ["CINEMA_WORK"] = os.path.dirname(os.path.normpath(os.path.abspath(work)))
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("CINEMA_WORK", None)
        else:
            os.environ["CINEMA_WORK"] = old


def refresh_film(film_dir: str, work: str, *, write: bool = True, log=print) -> dict:
    """Before a save: the film's records must load on their own, and its exports must be the film as loaded.

    1. film.py and every other text file of the film's folder are copied into an empty folder and loaded there with
       their fixes (studio.load_film): a film that needs a file it does not keep beside it is refused (409), so a
       version can always be pulled and run.
    2. screenplay.md, shots.json and subtitles.srt are made again from the loaded film and the work folder's voice
       (studio.cli.export_texts) and, with write, put in the film's folder where they differ: the site reads them.
       Only when the work folder is <root>/<SLUG>, where the studio's steps look for it; otherwise they are left as
       they are and that is said.
    Returns {"slug", "exports": {name: "refreshed"|"written"|"same"}, "skipped": reason or None}."""
    import shutil
    import tempfile
    from . import cli, load_film
    if not os.path.isfile(os.path.join(film_dir, "film.py")):
        return {"slug": None, "exports": {}, "skipped": "no film.py"}
    with tempfile.TemporaryDirectory(prefix="film-alone-") as tmp:
        for name in film_records(film_dir):
            shutil.copyfile(os.path.join(film_dir, name), os.path.join(tmp, name))
        try:
            with _work_root(os.path.join(tmp, "work", "x")):
                slug = getattr(load_film(tmp), "SLUG", None)
        except Exception as e:   # noqa: BLE001 - whatever stops the film from loading stops the save
            raise StoreError(409, f"{film_dir}: the film does not load from its own records alone ({type(e).__name__}: "
                                  f"{str(e)[:300]}). Keep every file film.py reads beside it as text (fixes in "
                                  "fixes.json: python -m studio.fixes), then save again.") from None
    report = {"slug": slug, "exports": {}, "skipped": None}
    if not slug:
        report["skipped"] = "film.py names no SLUG, so it has no exports to make"
        return report
    if os.path.basename(os.path.normpath(work)) != slug:
        report["skipped"] = (f"the work folder is not named {slug!r}, so the exports were not made again from it "
                             "(python -m studio.cli export with CINEMA_WORK set)")
        log(f"[store] {report['skipped']}")
        return report
    try:
        with _work_root(work):
            texts = cli.export_texts(load_film(film_dir))
    except Exception as e:   # noqa: BLE001 - a film too unfinished to export is saved with the exports it has
        report["skipped"] = (f"the exports could not be made from the film ({type(e).__name__}: {str(e)[:200]}); "
                             "they are saved as they are on disk")
        log(f"[store] {report['skipped']}")
        return report
    for name in FILM_EXPORTS:
        path = os.path.join(film_dir, name)
        old = _text(path)
        state = "same" if old == texts[name] else "refreshed" if old is not None else "written"
        report["exports"][name] = state
        if state != "same" and write:
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                f.write(texts[name])
            os.replace(path + ".tmp", path)
    changed = [n for n, st in report["exports"].items() if st != "same"]
    if changed:
        log(f"[store] {', '.join(changed)} " + ("made again from the film as loaded" if write else
            "differ from the film as loaded (save makes them again)") +
            (" (timings estimated: the work folder has no narration)" if texts[cli.ESTIMATED] else ""))
    return report


def collect_folder(folder: str) -> Plan:
    """A plain folder, as storyvid sorts one: top-level text files are records, other top-level files renders, and
    every file in a subfolder a content-named file."""
    plan = Plan("folder")
    for rel, _ in sorted(local_files(folder).items()):
        full = os.path.join(folder, rel)
        if "/" in rel:
            plan.files[rel] = full
        elif rel.endswith(TEXT) and _text(full) is not None:
            plan.records[rel] = _text(full)
        else:
            plan.renders[rel] = full
    return plan


def local_path(rec_layout: str, key: str, kind: str, work: str, film_dir: str | None = None) -> str | None:
    """Where a version's entry lives on disk (the inverse of `collect`); None: nowhere here (the repository's
    records, unless a folder for them is given)."""
    safe_rel(key)
    if rec_layout != "work":
        return os.path.join(work, key)
    if kind == "record" and key.startswith("film/"):
        return os.path.join(film_dir, key[5:]) if film_dir else None
    if kind == "file":
        return os.path.join(work, key[6:] if key.startswith("media/") else key)
    return os.path.join(work, key)


def run_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10,
                              cwd=str(ROOT)).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


class _Progress:
    def __init__(self, log, what: str, files: int, total: int, every: float = 10.0):
        self.log, self.what, self.files, self.total, self.every = log, what, files, total, every
        self.done_files, self.done, self.t0, self.last = 0, 0, time.time(), time.time()
        self.lock = threading.Lock()

    def add(self, n: int):
        with self.lock:
            self.done += n
            if time.time() - self.last >= self.every:
                self.last = time.time()
                self._say()

    def file_done(self):
        with self.lock:
            self.done_files += 1

    def _say(self):
        dt = max(time.time() - self.t0, 1e-6)
        self.log(f"[store] {self.what}: {self.done_files}/{self.files} files, {self.done / 1e6:.0f} of "
                 f"{self.total / 1e6:.0f} MB, {self.done / 1e6 / dt:.1f} MB/s")

    def end(self):
        with self.lock:
            self._say()


# ---------------------------------------------------------------------------------------------- the store
class Store:
    def __init__(self, bucket: Bucket, log=print):
        self.b = bucket
        self.log = log
        self._records: dict[str, dict] = {}  # version object -> record (versions never change)
        self._lock = threading.Lock()

    # ---- reading
    def history(self, area: str, film: str) -> list[dict]:
        """Every version, oldest first: {"version", "object", "generation", "saved", "by", "what", ...}."""
        check_id(area, film)
        items, _ = self.b.list(f"{area}/{film}/versions/")
        out = []
        for it in items:
            m = re.search(r"/versions/(\d+)\.json$", it["name"])
            if m:
                out.append({**(it.get("metadata") or {}), "version": int(m.group(1)), "object": it["name"],
                            "generation": it.get("generation"), "size": int(it.get("size") or 0)})
        out.sort(key=lambda h: h["version"])
        return out

    def latest_number(self, area: str, film: str) -> int:
        h = self.history(area, film)
        return h[-1]["version"] if h else 0

    def record(self, area: str, film: str, version: int | None = None) -> dict | None:
        """A version's record (the latest if version is None), or None if there is none. Returns a copy."""
        check_id(area, film)
        if version is None:
            version = self.latest_number(area, film)
            if not version:
                return None
        name = version_object(area, film, version)
        with self._lock:
            rec = self._records.get(name)
        if rec is None:
            try:
                rec = self.b.read_json(name)
            except NotFound:
                return None
            with self._lock:
                self._records[name] = rec
        return json.loads(json.dumps(rec))

    def films(self, area: str = "films") -> list[str]:
        if area not in AREAS:
            raise StoreError(400, f"area must be one of {', '.join(AREAS)}")
        _, prefixes = self.b.list(f"{area}/", delimiter="/")
        return sorted(p[len(area) + 1:].rstrip("/") for p in prefixes)

    # ---- saving
    def snapshot(self, area: str, film: str, plan: Plan, base: dict | None, latest: dict | None,
                 keep_renders: bool = False, dry_run: bool = False) -> dict:
        """The plan as a record: files the base version already holds keep their objects, the rest are uploaded (a
        save that was cut short carries on from what reached the bucket). Media first, then renders."""
        check_id(area, film)
        rec = {"layout": plan.layout, "records": dict(plan.records), "files": {}, "renders": {}}
        paths = plan.paths()
        stat = {k: os.stat(p) for k, p in paths.items()}
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            hashes = dict(zip(paths, pool.map(hash_file, paths.values())))
        for key, expected in plan.staged_hashes.items():
            if key not in hashes or hashes[key][0] != expected:
                raise StoreError(409, f"{key}: staged content changed after preflight")
        have = {it["name"]: it for it in self.b.list(f"{area}/{film}/")[0]}
        have.update({it["name"]: it for it in self.b.list(f"renders/{area}/{film}/")[0]})

        if plan.retained:
            if not latest or latest["version"] != plan.retained_version or plan.layout != "folder":
                raise StoreError(409, "retained files require the pinned folder version")
            for key, old in plan.retained.items():
                it = have.get(old["object"])
                if (key in paths or key in plan.records or latest["files"].get(key) != old or
                        not it or str(it.get("generation")) != str(old["generation"]) or
                        int(it["size"]) != old["bytes"] or it.get("md5Hash") != old["md5"]):
                    raise StoreError(409, f"{key}: retained object missing, changed or in conflict")
                rec["files"][key] = old
            self.log(f"[store] retaining {len(plan.retained)} files from version {plan.retained_version}")

        def entry(key, name, generation):
            sha, md5 = hashes[key]
            return {"object": name, "generation": str(generation or ""), "bytes": stat[key].st_size, "sha256": sha,
                    "md5": md5, "mtime": stat[key].st_mtime}

        todo = []  # (key, kind, object name, create_only)
        for key in sorted(plan.files):
            sha, md5 = hashes[key]
            old = ((base or {}).get("files") or {}).get(key)
            if old and old.get("sha256") == sha:
                rec["files"][key] = old
                continue
            todo.append((key, "files", content_object(f"{area}/{film}", safe_rel(key), sha), True))
        for key in sorted(plan.renders):
            sha, md5 = hashes[key]
            old = ((latest or {}).get("renders") or {}).get(key)
            if keep_renders:
                todo.append((key, "renders", content_object(f"renders/{area}/{film}", safe_rel(key), sha), True))
            elif old and old.get("sha256") == sha and old.get("object") == render_object(area, film, key):
                rec["renders"][key] = old
            else:
                todo.append((key, "renders", render_object(area, film, safe_rel(key)), False))

        upload = []
        for key, kind, name, create_only in todo:
            it = have.get(name)
            same = it is not None and int(it.get("size") or -1) == stat[key].st_size
            if it is None:
                upload.append((key, kind, name, create_only))
            elif same and it.get("md5Hash") in ((None, hashes[key][1]) if create_only else (hashes[key][1],)):
                rec[kind][key] = entry(key, name, it.get("generation"))  # there already: saved before, or by a
            elif create_only:                                            # save that was cut short
                raise StoreError(500, f"{name} exists with other bytes; not overwriting it")
            else:
                upload.append((key, kind, name, create_only))  # a render: this one replaces the latest
        total = sum(stat[k].st_size for k, *_ in upload)
        self.log(f"[store] {ref_text(area, film)}: {len(plan.records)} records, {len(plan.files)} files, "
                 f"{len(plan.renders)} renders; to upload: {len(upload)} ({total / 1e6:.0f} MB)")
        if dry_run:
            for key, kind, name, _ in upload:
                rec[kind][key] = entry(key, name, None)
            return rec
        prog = _Progress(self.log, ref_text(area, film), len(upload), total)

        def one(item):
            key, kind, name, create_only = item
            sha, md5 = hashes[key]
            try:
                res = self.b.upload(name, path=paths[key], create_only=create_only, md5=md5, progress=prog.add,
                                    cache_control=MEDIA_CACHE if create_only else None, metadata={"sha256": sha})
            except PreconditionFailed:  # the name holds its content's hash: saved before, or by this upload's first try
                res = self.b.meta(name) or {}
                if int(res.get("size") or -1) != stat[key].st_size or res.get("md5Hash") not in (None, md5):
                    raise StoreError(500, f"{name} exists with other bytes; not overwriting it") from None
            prog.file_done()
            return key, kind, entry(key, name, res.get("generation"))

        # media before renders, large before small: the long uploads run side by side from the start
        upload.sort(key=lambda u: (u[1] != "files", -stat[u[0]].st_size))
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            for key, kind, e in pool.map(one, upload):
                rec[kind][key] = e
        if upload:
            prog.end()
        return rec

    def write_version(self, area: str, film: str, rec: dict, base_version: int, *, by: str, what: str,
                      parent: dict | None = None, commit: str | None = None, link: str | None = None,
                      note: str | None = None, session: str | None = None, exact: bool = False) -> int:
        """Write `rec` as the version after base_version, or after whatever is latest by then. exact: only as the
        version after base_version; Conflict if another save took that number first (the studio site's saves, which
        were made against that version). -> the number."""
        check_id(area, film)
        n = base_version + 1
        save_id = uuid.uuid4().hex  # in the version's metadata: a retried upload whose first try landed finds it
        for _ in range(8):
            rec.update({"format": FORMAT, "area": area, "film": film, "version": n,
                        "parent": parent if parent is not None else
                        ({"area": area, "film": film, "version": n - 1} if n > 1 else None),
                        "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": by, "what": what or "",
                        "commit": commit, "link": link, "note": note, "session": session})
            name = version_object(area, film, n)
            body = json.dumps(rec, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            try:
                self.b.upload(name, body, create_only=True, metadata={**self.summary(rec), "saveId": save_id},
                              md5=base64.b64encode(hashlib.md5(body).digest()).decode("ascii"))
            except PreconditionFailed:
                meta = self.b.meta(name)
                if meta and (meta.get("metadata") or {}).get("saveId") == save_id:
                    break  # this save landed; only its reply was lost
                if exact:
                    raise Conflict(f"{ref_text(area, film, n)} was saved by someone else a moment ago; nothing was "
                                   "written. Reload to see it.")
                n = self.latest_number(area, film) + 1
                parent = None if parent and parent.get("film") == film and parent.get("area") == area else parent
                continue
            break
        else:
            raise Conflict(f"could not find a free version number for {ref_text(area, film)}")
        with self._lock:
            self._records[name] = json.loads(json.dumps(rec))
        return n

    @staticmethod
    def summary(rec: dict) -> dict:
        p = rec.get("parent")
        entries = list((rec.get("files") or {}).values()) + list((rec.get("renders") or {}).values())
        meta = {"saved": rec.get("saved"), "by": rec.get("by"), "what": (rec.get("what") or "")[:META_TEXT],
                "parent": ref_text(p["area"], p["film"], p["version"]) if p else "",
                "commit": (rec.get("commit") or "")[:12], "link": rec.get("link") or "",
                "note": (rec.get("note") or "")[:META_TEXT], "session": (rec.get("session") or "")[:40],
                "files": len(rec.get("files") or {}), "renders": len(rec.get("renders") or {}),
                "bytes": sum(int(e.get("bytes") or 0) for e in entries),
                # saves made on the studio site (studio/webapp/desk.py): a name, and where the content came from
                "label": (rec.get("label") or "")[:META_TEXT], "restoredFrom": rec.get("restoredFrom"),
                "basedOn": rec.get("basedOn")}
        tl = (rec.get("records") or {}).get("timeline.json")
        if tl and _json_ok(tl):
            t = json.loads(tl)
            meta["shots"] = len(t.get("shots") or [])
            meta["seconds"] = t.get("duration") or ""
        return {k: v for k, v in meta.items() if v not in ("", None)}

    def save(self, area: str, film: str, plan: Plan, *, by: str, what: str, note: str | None = None,
             commit: str | None = None, link: str | None = None, session: str | None = None,
             start: dict | None = None, keep_renders: bool = False, force: bool = False,
             dry_run: bool = False, label: str | None = None, carry_renders: dict | None = None,
             add: bool = False) -> int | None:
        """Save the plan as the next version, if it differs from the latest. start: for a first version, the version
        it began from (an experiment's film): files it shares keep that version's objects, and it becomes the parent.
        label: a name for the version, as the studio site shows it ("Applied: two new takes of u05").
        carry_renders: renders of another version (key -> entry) kept in this one as they are, where the plan has
        none of that name (a version whose film was not rendered again keeps the render it had).
        add: the plan is laid over the latest version instead of replacing it: every record, file and render of the
        latest that the plan has not got is kept as it is, and nothing is dropped (a record that grows round by
        round, saved from a folder holding only what is new, without fetching the rest first).
        -> the new version, or None (nothing changed, or a dry run)."""
        if not plan.records and not plan.files:
            raise StoreError(400, "nothing to save: no records and no files")
        latest = self.record(area, film)
        if add and latest is None:
            raise StoreError(404, f"{ref_text(area, film)} has no version to add to")
        base = latest or start
        rec = self.snapshot(area, film, plan, base, latest, keep_renders=keep_renders, dry_run=dry_run)
        for key, e in (carry_renders or {}).items():
            rec["renders"].setdefault(key, e)
        if add:
            for kind in ("records", "files", "renders"):
                for key, e in sorted((latest.get(kind) or {}).items()):
                    rec[kind].setdefault(key, e)
        if dry_run:
            self.log(f"[store] dry run: nothing was written to gs://{self.b.name}")
            return None
        if latest and not force and same_content(latest, rec) and (note or None) == latest.get("note"):
            self.log(f"[store] {ref_text(area, film)}: nothing new since version {latest['version']}")
            self.readable(area, film, latest["version"])  # a save that stopped before its plain copies were written
            return None
        parent = None
        if not latest and start:
            parent = {"area": start["area"], "film": start["film"], "version": start["version"]}
        if label:
            rec["label"] = label[:META_TEXT]
        n = self.write_version(area, film, rec, latest["version"] if latest else 0, by=by, what=what, parent=parent,
                               commit=commit, link=link, note=note, session=session)
        self.log(f"[store] saved {ref_text(area, film, n)}: {what}")
        self.readable(area, film, n)
        return n

    def readable(self, area: str, film: str, version: int | None = None) -> list[str]:
        """Make sure a version's records are also there as plain files beside it (versions/000002/film/screenplay.md),
        to open in the console: the version record holds them as text inside one long JSON line. Written once and
        never changed; the version record stays the source. -> the names written now."""
        rec = self.record(area, film, version)
        if rec is None:
            raise StoreError(404, f"{ref_text(area, film, version)}: no such version")
        n = rec["version"]
        have = {it["name"]: it for it in self.b.list(f"{area}/{film}/versions/{n:06d}/")[0]}
        wrote = []
        for key, text in sorted((rec.get("records") or {}).items()):
            name = readable_object(area, film, n, key)
            body = text.encode("utf-8")
            md5 = base64.b64encode(hashlib.md5(body).digest()).decode("ascii")
            it = have.get(name)
            if it is None:
                try:
                    self.b.upload(name, body, create_only=True, md5=md5, ctype=readable_type(key),
                                  cache_control=MEDIA_CACHE,
                                  metadata={"sha256": hashlib.sha256(body).hexdigest(),
                                            "copyOf": version_object(area, film, n)})
                    wrote.append(name)
                    continue
                except PreconditionFailed:  # written a moment ago: by another save, or by this upload's first try
                    it = self.b.meta(name) or {}
            if int(it.get("size") or -1) != len(body) or it.get("md5Hash") != md5:
                raise StoreError(500, f"{name} exists with other bytes; not overwriting it")
        if wrote:
            self.log(f"[store] {ref_text(area, film, n)}: {len(wrote)} records also written as plain files under "
                     f"{area}/{film}/versions/{n:06d}/")
        return wrote

    # ---- loading
    def pull(self, area: str, film: str, work: str, version: int | None = None, renders: bool = False,
             media: bool = True, film_dir: str | None = None) -> dict | None:
        """Write a version (default: the latest) back where `collect` took it from: its records, and every file that
        is not already there with the same content. Renders only if asked (they can be rebuilt). -> the record.

        A film's journal of what models were asked (docs/MODELS.md) is not written back but merged: an attempt
        that was started from this folder stays on record, with what was set aside for it, also when an earlier
        version is loaded. And the production.json that is here is kept: it holds the go-ahead given here."""
        rec = self.record(area, film, version)
        if rec is None:
            return None
        layout = rec.get("layout") or "folder"
        os.makedirs(work, exist_ok=True)
        if layout != "work":
            return self._pull(rec, layout, area, film, work, renders, media, film_dir)
        try:
            with journal.lock_at(work):     # no command writes the journal while it is merged
                return self._pull(rec, layout, area, film, work, renders, media, film_dir)
        except FilmError as e:
            raise StoreError(409, f"{e}") from None

    def _pull(self, rec, layout, area, film, work, renders, media, film_dir) -> dict:
        records = rec.get("records") or {}
        saved = {name: records[key] for key, name in JOURNAL.items() if key in records} if layout == "work" else None
        if saved is not None:
            journal.merge(work, saved, write=False)     # both journals can be read, before anything is written
        jobs = [(k, e, "file") for k, e in (rec.get("files") or {}).items()] if media else []
        if renders:
            jobs += [(k, e, "render") for k, e in (rec.get("renders") or {}).items()]

        def one(job):
            key, e, kind = job
            path = local_path(layout, key, kind, work, film_dir)
            if not (os.path.isfile(path) and os.path.getsize(path) == e["bytes"] and hash_file(path)[0] == e["sha256"]):
                try:
                    self.b.download(e["object"], path, e.get("generation") if kind == "render" else None,
                                    size=e["bytes"])
                except NotFound:
                    if kind == "render":
                        self.log(f"[store] {key}: that render has been replaced; rebuild it from the version's files")
                        return 0
                    raise StoreError(502, f"{e['object']} is missing from the bucket") from None
                if hash_file(path)[0] != e["sha256"]:
                    os.remove(path)
                    raise StoreError(502, f"{e['object']} does not match its version record")
            if e.get("mtime"):
                os.utime(path, (e["mtime"], e["mtime"]))
            return e["bytes"]

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            total = sum(pool.map(one, jobs))
        for key, text in records.items():
            path = local_path(layout, key, "record", work, film_dir)
            if path is None or (saved is not None and key in JOURNAL):
                continue
            if layout == "work" and key == SERVICES:    # merged, never written over (studio.ledger.merge)
                from . import ledger
                got = ledger.merge(work, text)
                if got["added"]:
                    self.log(f"[store] {SERVICES}: merged, not replaced; {got['added']} bookings taken from the version")
                continue
            if saved is not None and key == APPROVAL and os.path.isfile(path):
                if _text(path) != text:
                    self.log(f"[store] {APPROVAL}: the one in {work} differs from the version's and is kept (it "
                             "holds the go-ahead and budgets given here)")
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".pull.tmp", "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(path + ".pull.tmp", path)
        if saved is not None:
            # last, when the version's files are in place: which file answers a request is read off them
            merged = journal.merge(work, saved)
            kept = merged["attempts"]["only_here"]
            if saved or kept:
                self.log(f"[store] journal: merged, not replaced. {merged['attempts']['taken']} attempts and "
                         f"{merged['accepted']['taken']} accepted files taken from the version"
                         + (f"; {kept} attempts started here that it does not have stay on record" if kept else ""))
            twice = merged["spend"]["second_sendings"]
            if twice:
                self.log(f"[store] journal: {twice} request(s) were sent from this folder and from the version's, "
                         "each not knowing of the other. Both sendings stay in the budget; `python -m studio.produce "
                         "status` lists them under sent_from_two_machines, with what settles each")
        self.log(f"[store] pulled {ref_text(area, film, rec['version'])} into {work} "
                 f"({len(jobs)} files, {total / 1e6:.1f} MB)")
        return rec

    def verify(self, area: str, film: str, version: int | None = None, download: bool = False,
               plan: Plan | None = None) -> list[str]:
        """Check a version against the bucket: every object is there with its record's size and MD5 (and, with
        download, its SHA-256, by reading every byte); a render's generation is still the one recorded. plan: also
        compare the version with what is on disk now. -> the problems found (empty: all as recorded)."""
        rec = self.record(area, film, version)
        if rec is None:
            return [f"{ref_text(area, film)} has no versions"]
        problems = []
        listed = {it["name"]: it for prefix in (f"{area}/{film}/", f"renders/{area}/{film}/")
                  for it in self.b.list(prefix)[0]}
        entries = [(k, e, "file") for k, e in sorted((rec.get("files") or {}).items())] + \
                  [(k, e, "render") for k, e in sorted((rec.get("renders") or {}).items())]

        def check(item):
            key, e, kind = item
            it = listed.get(e["object"]) or self.b.meta(e["object"])  # a parent's object lives under its own prefix
            if not it:
                return f"{key}: {e['object']} is missing"
            if kind == "render" and e.get("generation") and str(it.get("generation")) != str(e["generation"]):
                return f"{key}: {e['object']} has been replaced since this version (a later render)"
            if int(it.get("size") or -1) != e["bytes"]:
                return f"{key}: {e['object']} has {it.get('size')} bytes, the record says {e['bytes']}"
            if e.get("md5") and it.get("md5Hash") and it["md5Hash"] != e["md5"]:
                return f"{key}: {e['object']} does not match its record (MD5)"
            if download:
                sha = hashlib.sha256()
                self.b.download(e["object"], generation=it.get("generation"), size=e["bytes"], sink=sha.update)
                if sha.hexdigest() != e["sha256"]:
                    return f"{key}: {e['object']} does not match its record (SHA-256)"
            return None

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            problems += [p for p in pool.map(check, entries) if p]
        for key, text in sorted((rec.get("records") or {}).items()):  # the records' plain copies beside the version
            name, body = readable_object(area, film, rec["version"], key), text.encode("utf-8")
            it = listed.get(name)
            if not it:
                problems.append(f"{key}: its plain copy {name} is missing (store readable writes it)")
            elif int(it.get("size") or -1) != len(body) or \
                    it.get("md5Hash") != base64.b64encode(hashlib.md5(body).digest()).decode("ascii"):
                problems.append(f"{key}: its plain copy {name} differs from the record")
        if plan is not None:
            for key, text in sorted(plan.records.items()):
                if (rec.get("records") or {}).get(key) != text:
                    problems.append(f"{key}: the record differs from the one on disk")
            for key in sorted(set(rec.get("records") or {}) - set(plan.records)):
                problems.append(f"{key}: in the version, not on disk")
            for kind, here in (("files", plan.files), ("renders", plan.renders)):
                there = rec.get(kind) or {}
                kept = plan.retained if kind == "files" else {}
                for key, old in kept.items():
                    it = listed.get(old["object"])
                    if (there.get(key) != old or not it or
                            str(it.get("generation")) != str(old["generation"])):
                        problems.append(f"{key}: differs from the retained object")
                for key, path in sorted(here.items()):
                    if key not in there:
                        problems.append(f"{key}: on disk, not in the version")
                    elif os.path.getsize(path) != there[key]["bytes"] or hash_file(path)[0] != there[key]["sha256"]:
                        problems.append(f"{key}: differs from the file on disk")
                for key in sorted(set(there) - set(here) - set(kept)):
                    problems.append(f"{key}: in the version, not on disk")
        return problems


def open_store(log=print, **kw) -> Store:
    bucket = open_bucket(**kw)
    if bucket.name == FAKE_BUCKET and bucket.token == FAKE_TOKEN:
        print(f"[store] rehearsal: the stand-in bucket at {bucket.base} ({FAKE_ENV}), not the real one",
              file=sys.stderr)
    return Store(bucket, log=log)


def describe_bucket(st: Store) -> list[str]:
    """The bucket's settings in words, and what it holds: lines to print. Whatever would make it less private or
    less durable than docs/STORAGE.md says is marked with "NOT AS DOCUMENTED"."""
    b = st.b.settings()
    iam = b.get("iamConfiguration") or {}
    auto = b.get("autoclass") or {}
    soft = int((b.get("softDeletePolicy") or {}).get("retentionDurationSeconds") or 0)
    rules = (b.get("lifecycle") or {}).get("rule") or []
    pap = iam.get("publicAccessPrevention")
    ubla = bool((iam.get("uniformBucketLevelAccess") or {}).get("enabled"))

    def flag(ok: bool) -> str:
        return "" if ok else "  <- NOT AS DOCUMENTED"

    lines = [f"gs://{b.get('name')}  {str(b.get('location') or '').lower()}",
             f"public access prevention: {pap}{flag(pap == 'enforced')}",
             f"uniform bucket-level access: {'on' if ubla else 'off'}{flag(ubla)}",
             f"Autoclass: {'on, down to ' + str(auto.get('terminalStorageClass')) if auto.get('enabled') else 'off'}"
             f"{flag(bool(auto.get('enabled')) and auto.get('terminalStorageClass') == 'ARCHIVE')}",
             f"soft delete: {soft // 86400} days{flag(soft >= 30 * 86400)}",
             f"deletion rules: {len(rules)}{flag(not rules)}"]
    for area in AREAS:
        for film in st.films(area):
            h = st.history(area, film)
            if h:
                lines.append(f"{area}/{film}@{h[-1]['version']}  {h[-1].get('saved', '')}  {h[-1].get('what', '')}")
    return lines


# ---------------------------------------------------------------------------------------------- command line
def _mb(n: int) -> str:
    return f"{n / 1e6:,.1f} MB"


def film_slug(film_dir: str, default: str) -> str:
    """The film's own name, SLUG in its film.py (read, not run): the edit writes the cut as out/<SLUG>.mp4, whatever
    id the film is saved under in the bucket (experiments/tianmu_full_gpt-image-2.6 is the film tianmu)."""
    text = _text(os.path.join(film_dir, "film.py"))
    try:
        for node in ast.parse(text or "").body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SLUG" for t in node.targets) \
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and node.value.value:
                return node.value.value
    except (SyntaxError, ValueError):
        pass
    return default


def _plan_of(a, film: str) -> tuple[Plan, str]:
    if a.folder:
        return collect_folder(a.folder), a.folder
    film_dir = a.film_dir or str(ROOT / "films" / film)
    work = a.work or str(work_dir(film))
    return collect(film_dir, work, film_slug(film_dir, film), a.render or ()), work


def _print_plan(plan: Plan, where: str, area: str, film: str, manifest: str | None, log=print):
    def group(keys, paths):
        by: dict[str, list] = {}
        for k in keys:
            d = k.rsplit("/", 1)[0] if "/" in k else "."
            by.setdefault(d, []).append(os.path.getsize(paths[k]))
        return by

    log(f"{ref_text(area, film)} from {where}")
    log(f"records, kept as text in every version ({len(plan.records)}):")
    for k, text in sorted(plan.records.items()):
        log(f"  {k:<34} {len(text.encode('utf-8')):>10,} bytes")
    for title, m in (("files, named by content and kept forever", plan.files),
                     ("renders, only the latest kept", plan.renders)):
        log(f"{title} ({len(m)}, {_mb(sum(os.path.getsize(p) for p in m.values()))}):")
        for d, sizes in sorted(group(m, m).items()):
            log(f"  {d + '/':<34} {len(sizes):>4} files {_mb(sum(sizes)):>14}")
    by: dict[str, list] = {}
    for rel, size in plan.scratch:
        by.setdefault(rel.rsplit("/", 1)[0] if "/" in rel else ".", []).append(size)
    log(f"not saved: scratch ({len(plan.scratch)}, {_mb(sum(s for _, s in plan.scratch))}):")
    for d, sizes in sorted(by.items()):
        log(f"  {d + '/':<34} {len(sizes):>4} files {_mb(sum(sizes)):>14}")
    if manifest:
        rows = []
        for kind, m in (("file", plan.files), ("render", plan.renders)):
            for k, p in sorted(m.items()):
                sha, md5 = hash_file(p)
                name = content_object(f"{area}/{film}", k, sha) if kind == "file" else render_object(area, film, k)
                rows.append({"key": k, "kind": kind, "object": name, "bytes": os.path.getsize(p), "sha256": sha,
                             "md5": md5})
        out = {"area": area, "film": film, "from": where,
               "records": {k: {"bytes": len(t.encode("utf-8")), "sha256": hashlib.sha256(t.encode("utf-8")).hexdigest()}
                           for k, t in sorted(plan.records.items())},
               "objects": rows, "notSaved": [{"path": r, "bytes": s} for r, s in plan.scratch]}
        with open(manifest, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        log(f"wrote {manifest} ({len(rows)} objects)")


def main(argv=None, store: Store | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m studio.store", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def source(p):
        p.add_argument("--work", help="the film's work folder (default: $CINEMA_WORK/<id>)")
        p.add_argument("--film-dir", help="the film's folder in the repository (default: films/<id>)")
        p.add_argument("--render", action="append", metavar="REL",
                       help="another file of the work folder to keep as a render (a delivery copy); repeatable")
        p.add_argument("--folder", help="save a plain folder instead of a film's work folder")

    p = sub.add_parser("plan", help="what a save would hold and what it would leave out")
    p.add_argument("ref")
    source(p)
    p.add_argument("--manifest", help="also write every object's name, size and hashes to this JSON file")
    p = sub.add_parser("save", help="save as the next version")
    p.add_argument("ref")
    source(p)
    p.add_argument("--what", required=True, help="one line on what this version is")
    p.add_argument("--note")
    p.add_argument("--by", default=os.environ.get("CINEMA_BY") or "local")
    p.add_argument("--commit", help="the code commit that made the files (default: this checkout's HEAD)")
    p.add_argument("--link")
    p.add_argument("--session")
    p.add_argument("--from", dest="start", metavar="REF@N", help="a first version's starting point (its parent)")
    p.add_argument("--keep-renders", action="store_true",
                   help="store the renders beside the latest, named by content, instead of as the latest")
    p.add_argument("--force", action="store_true", help="save even if nothing changed")
    p.add_argument("--dry-run", action="store_true", help="read the bucket, write nothing")
    p.add_argument("--add", action="store_true",
                   help="with --folder: keep everything the latest version holds and add (or replace) the folder's "
                        "files; nothing is dropped")
    p.add_argument("--no-refresh", action="store_true",
                   help="save the film's exports as they are on disk, without making them again from the loaded film "
                        "(the film must still load from its records)")
    sub.add_parser("bucket", help="the bucket's settings and what it holds")
    p = sub.add_parser("films")
    p.add_argument("--area", default="films", choices=AREAS)
    p = sub.add_parser("history")
    p.add_argument("ref")
    p = sub.add_parser("show")
    p.add_argument("ref")
    p.add_argument("--files", action="store_true", help="list every file and render")
    p = sub.add_parser("readable", help="write a version's records as plain files beside it, if they are not there")
    p.add_argument("ref")
    p = sub.add_parser("pull", help="write a version back into the work folder")
    p.add_argument("ref")
    p.add_argument("--work")
    p.add_argument("--film-dir", help="also write the repository's records (film.py ...) into this folder")
    p.add_argument("--renders", action="store_true")
    p.add_argument("--no-media", action="store_true")
    p = sub.add_parser("verify", help="check every object of a version against its record")
    p.add_argument("ref")
    source(p)
    p.add_argument("--download", action="store_true", help="read every byte and check its SHA-256")
    p.add_argument("--local", action="store_true", help="also compare the version with the files on disk")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "plan":
            area, film, _ = parse_ref(a.ref)
            if not a.folder:
                refresh_film(a.film_dir or str(ROOT / "films" / film), a.work or str(work_dir(film)), write=False)
            plan, where = _plan_of(a, film)
            _print_plan(plan, where, area, film, a.manifest)
            return 0
        st = store or open_store()
        if a.cmd == "bucket":
            lines = describe_bucket(st)
            print("\n".join(lines))
            return 1 if any("NOT AS DOCUMENTED" in line for line in lines) else 0
        if a.cmd == "films":
            for film in st.films(a.area):
                h = st.history(a.area, film)
                print(f"{a.area}/{film}@{h[-1]['version'] if h else 0}  {h[-1].get('saved', '') if h else ''}  "
                      f"{h[-1].get('what', '') if h else ''}")
            return 0
        area, film, version = parse_ref(a.ref)
        if a.cmd == "save":
            if not a.folder:      # the film must load from its records; its exports are made again unless told not
                refresh_film(a.film_dir or str(ROOT / "films" / film), a.work or str(work_dir(film)),
                             write=not (a.dry_run or a.no_refresh))
            if a.add and not a.folder:
                raise StoreError(400, "--add saves a plain folder over the latest version: give --folder")
            plan, _ = _plan_of(a, film)
            for rel, size in plan.scratch:  # every file passed over is said, so nothing is left out unseen
                if rel in TEMP or rel.endswith("_picture.mp4") or "_picture_parts/" in rel:
                    continue    # the edit's and the mix's own intermediate files, gone once they are done
                if rel.startswith("out/") and rel.count("/") == 1 and rel.lower().endswith((".mp4", ".mov", ".webm")):
                    print(f"[store] not saved: {rel} (not the film's cut; --render {rel} keeps it)", file=sys.stderr)
                else:
                    print(f"[store] not saved: {rel} ({size:,} bytes, scratch)", file=sys.stderr)
            start = None
            if a.start:
                sa, sf, sv = parse_ref(a.start)
                start = st.record(sa, sf, sv)
                if start is None:
                    raise StoreError(404, f"{a.start}: no such version")
            n = st.save(area, film, plan, by=a.by, what=a.what, note=a.note, commit=a.commit or run_commit(),
                        link=a.link, session=a.session, start=start, keep_renders=a.keep_renders, force=a.force,
                        dry_run=a.dry_run, add=a.add)
            return 0 if n or a.dry_run else 3
        if a.cmd == "history":
            for h in st.history(area, film):
                print(f"@{h['version']}  {h.get('saved', '')}  {h.get('by', '')}  {h.get('files', '?')} files "
                      f"{int(h.get('bytes') or 0) / 1e6:,.0f} MB  {h.get('what', '')}")
            return 0
        if a.cmd == "show":
            rec = st.record(area, film, version)
            if rec is None:
                raise StoreError(404, f"{a.ref}: no such version")
            head = {k: v for k, v in rec.items() if k not in ("records", "files", "renders")}
            head["records"] = {k: len(t.encode("utf-8")) for k, t in rec["records"].items()}
            print(json.dumps(head, ensure_ascii=False, indent=1))
            for kind in ("files", "renders"):
                m = rec.get(kind) or {}
                print(f"{kind}: {len(m)}, {_mb(sum(e['bytes'] for e in m.values()))}")
                if a.files:
                    for k, e in sorted(m.items()):
                        print(f"  {e['bytes']:>12,}  {e['sha256'][:12]}  {e['object']}")
            return 0
        if a.cmd == "readable":
            wrote = st.readable(area, film, version)
            print(f"{ref_text(area, film, version)}: {len(wrote)} plain files written" if wrote else
                  f"{ref_text(area, film, version)}: its records are already there as plain files")
            return 0
        if a.cmd == "pull":
            rec = st.pull(area, film, a.work or str(work_dir(film)), version, renders=a.renders,
                          media=not a.no_media, film_dir=a.film_dir)
            if rec is None:
                raise StoreError(404, f"{a.ref}: no such version")
            return 0
        if a.cmd == "verify":
            plan = _plan_of(a, film)[0] if a.local else None
            problems = st.verify(area, film, version, download=a.download, plan=plan)
            for p in problems:
                print(p)
            print(f"{ref_text(area, film, version)}: " + (f"{len(problems)} problems" if problems else
                  "every object is in the bucket as recorded" + (", byte for byte" if a.download else "")
                  + (", and matches the files on disk" if a.local else "")))
            return 1 if problems else 0
    except StoreError as e:
        print(f"store: {e.message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
