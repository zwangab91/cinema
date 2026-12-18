"""Restore the detail of clips that came back soft, with a video restoration model on fal.

Image-to-video providers hand over 720p clips, and some keep little of their key frame's fine detail: measured
against its own key frame, a Seedance 2.5 clip keeps about half of what a Gemini Omni clip keeps. The edit scales
every clip to 1080p, so a soft clip stays soft. `restore` sends the clip in place (clips/<id>.mp4, after any mend)
to a restoration model at the same size, frame count and rate, and takes back the same shot with its detail
restored: the picture, the motion and the timing are unchanged.

    python -m studio.restore films/tianmu --only A07 C04 [--model "Starlight Precise 2.5"] [--dry-run]

The clip it replaced is kept as clips/old/<id>.<n>.mp4 and the step is noted in clips/restored.json (endpoint, model,
fal's request id, seconds and price), which the journal reads to take the restored clip as the accepted one
(studio.journal). A clip whose note says it is the file in place is left alone; a clip retaken since is restored
again. The fal key is FAL_KEY. Price: $0.02 a second of output up to 1080p (fal's Topaz video upscale, by its page).
Runs on different shots may go side by side: each note is added under a lock to the notes as they stand.

Every call is paid for, so each is booked in the film's journal (journal/services.json, studio.ledger) before it is
sent: kind "finish", route fal:topaz-upscale-video, at its price as an estimate. fal's request id goes on the booking
as soon as fal names it. Then it is settled: done (the restored clip was taken); failed with what it was charged
(the clip came back another length, and was not taken); failed with nothing owed (fal refused the request, or said
its job failed). Runs side by side take turns on the ledger (studio.ledger.WAIT); once fal has a job, a ledger kept
busy past that leaves the booking open rather than losing the paid clip. A call that ended with no answer stays open,
with its request id, for fal's bill to settle (python -m studio.ledger reconcile). Clips restored before the calls
were booked: python -m studio.ledger adopt.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import subprocess
import time
from pathlib import Path

from . import ledger, load_film, work_dir
from .routes import FilmError

ENDPOINT = "fal-ai/topaz/upscale/video"
MODEL = "Starlight Precise 2.5"      # Topaz's diffusion restorer: the sharpest of those tried, steady frame to frame
PRICE_PER_SECOND = 0.02              # fal's price for output from 720p up to 1080p
ROUTE, UNIT = "fal:topaz-upscale-video", "fal_usd"    # what each call is booked under (studio.ledger)


def _sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _probe(path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_read_packets", "-show_entries", "format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    s = data["streams"][0]
    return {"width": int(s["width"]), "height": int(s["height"]), "fps": s["r_frame_rate"],
            "frames": int(s["nb_read_packets"]), "seconds": float(data["format"]["duration"])}


def notes(work) -> dict:
    """{shot id: note} of every clip restored in this work folder (clips/restored.json)."""
    p = Path(work) / "clips" / "restored.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _restore(fal, src: Path, model: str, log, named=lambda request_id: None) -> tuple[bytes, dict]:
    ticket = fal.ticket(fal.submit(ENDPOINT, {"video_url": fal.upload(src.read_bytes(), "video/mp4"), "model": model,
                                              "upscale_factor": 1, "H264_output": True}))
    named(ticket["request_id"])
    log(f"  fal request {ticket['request_id']}")
    for _ in range(720):
        result = fal.wait(ticket)
        if result is not None:
            break
        time.sleep(10)
    else:
        raise TimeoutError(f"not finished after two hours: fal request {ticket['request_id']}")
    raw, _ = fal.download(result["video"]["url"])
    return raw, {"request_id": ticket["request_id"]}


def run(film, only=None, model=MODEL, dry_run=False, log=print, fal=None) -> dict:
    """Restore the named shots' clips (all of them if only is None). Returns {shot id: note} of what it restored."""
    wd = work_dir(film.SLUG)
    clips, done = wd / "clips", notes(wd)
    restored = {}
    if not dry_run and fal is None:
        from .providers import Fal
        fal = Fal()
    for s in film.all_shots():
        sid = s["id"]
        p = clips / f"{sid}.mp4"
        if (only and sid not in only) or not p.exists():
            continue
        if sid in done and done[sid].get("sha256") == _sha(p):
            log(f"{sid}: restored already")
            continue
        before = _probe(p)
        log(f"{sid}: {before['frames']} frames, {before['seconds']:.2f} s, about ${before['seconds'] * PRICE_PER_SECOND:.2f}")
        if dry_run:
            restored[sid] = {"seconds": before["seconds"]}
            continue
        sha_before = _sha(p)
        booking = ledger.book(wd, kind="finish", route=ROUTE, unit=UNIT,
                              amount=round(before["seconds"] * PRICE_PER_SECOND, 4),
                              what=f"{sid}: detail restored ({model})", request=f"video:{sid}", by="studio.restore",
                              clip=sid, endpoint=ENDPOINT, model=model, seconds=round(before["seconds"], 3),
                              input_sha256=sha_before)
        def named(request_id, booking=booking["id"]):
            try:
                ledger.note(wd, booking, receipt=request_id)
            except FilmError as e:      # fal has the job and will charge for it: wait for the clip all the same
                log(f"  the booking did not take fal's request id ({e}); it is the one above")

        try:
            raw, job = _restore(fal, p, model, log, named=named)
        except Exception as e:
            _unanswered(wd, booking["id"], e)
            raise
        tmp = clips / f".{sid}.restore.mp4"
        tmp.write_bytes(raw)
        after = _probe(tmp)
        if (after["frames"], after["fps"]) != (before["frames"], before["fps"]):
            tmp.unlink()
            log(f"{sid}: came back with {after['frames']} frames at {after['fps']} (was {before['frames']} at "
                f"{before['fps']}); not taken")
            # fal made it, so fal charged for it: what was set aside stands
            _settle(wd, booking["id"], sid, log, state="failed", receipt=job["request_id"],
                    error=f"came back with {after['frames']} frames at {after['fps']}; not taken")
            continue
        (clips / "old").mkdir(exist_ok=True)
        k = 1
        while (clips / "old" / f"{sid}.{k}.mp4").exists():
            k += 1
        old = clips / "old" / f"{sid}.{k}.mp4"
        p.rename(old)
        tmp.rename(p)
        note = {"replaced": f"clips/old/{old.name}", "replaced_sha256": sha_before, "sha256": _sha(p),
                "endpoint": ENDPOINT, "model": model, "upscale_factor": 1, **job, "frames": after["frames"],
                "seconds": round(before["seconds"], 3), "price_usd": round(before["seconds"] * PRICE_PER_SECOND, 4)}
        # read the notes again under a lock before adding this one: another run may have restored other clips since
        with open(clips / ".restored.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            done = notes(wd)
            if sid in done:   # a restore of an earlier clip of this shot (the clip has been retaken since)
                note["earlier_clip"] = done[sid]
            done[sid] = restored[sid] = note
            tmp_notes = clips / ".restored.json.tmp"
            tmp_notes.write_text(json.dumps(done, indent=1) + "\n")
            tmp_notes.replace(clips / "restored.json")
        _settle(wd, booking["id"], sid, log, state="done", receipt=job["request_id"],
                key=ledger.restore_key(sid, note["sha256"]), sha256=note["sha256"])
        log(f"{sid}: restored ({after['width']}x{after['height']}, {after['frames']} frames; was kept as {note['replaced']})")
    return restored


def _settle(work, booking: str, sid: str, log, **how):
    """Settle a call fal has answered. The clip is in hand (taken or not) and fal has charged for it, so a ledger
    another run keeps busy past ledger.WAIT leaves the booking open, for reconcile to settle, rather than stopping the
    run before the other shots."""
    try:
        ledger.settle(work, booking, **how)
    except FilmError as e:
        log(f"{sid}: its booking is still open ({e}); python -m studio.ledger reconcile settles it from fal's bill")


def _unanswered(work, booking: str, error: Exception):
    """Settle the booking of a call that ended without a clip. fal refused it, or said its job failed: nothing is
    owed. Anything else (no answer, an answer that could not be read): it may still be charged, so the booking stays
    open, with why, for fal's bill to settle (python -m studio.ledger reconcile)."""
    from .providers import Failed, Rejected, scrub
    why = scrub(f"{type(error).__name__}: {error}")[:300]
    if isinstance(error, (Rejected, Failed)):
        ledger.settle(work, booking, state="failed", amount=0, error=why)
    else:
        ledger.note(work, booking, error=why)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("film")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--dry-run", action="store_true", help="say what it would restore and its price; change nothing")
    a = ap.parse_args(argv)
    run(load_film(a.film), a.only, a.model, a.dry_run)


if __name__ == "__main__":
    main()
