"""The studio site on this machine, and the site's notes for a terminal.

    python -m studio.webapp [--edit] [--port 8766]   the site over the bucket (studio/store.json); --edit allows saves
                                                     when no STUDIO_PASSWORD is set
    python -m studio.webapp --demo --edit            the site over an in-memory bucket holding a small made-up film
    python -m studio.webapp notes films/tianmu[@N]   the notes, verdicts, proposed prompts and frame marks the site
                                                     saved in a version (or its open draft: --draft)
    python -m studio.webapp notes ... --studio https://<site>   read them through a deployed site with
                                                     STUDIO_READ_TOKEN, when this machine has no bucket token

Build the pages first: bash scripts/build_site.sh
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

from .. import store as S
from . import films as F
from .desk import Desk
from .hosted import HostedApp, serve
from .auth import Settings


def _fmt_time(t: float, fps: int) -> str:
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:06.3f} (frame {round(t * fps)})"


def print_notes(view_edits: dict, shots: list[dict] | None, fps: int, out=print):
    e = F.clean_edits(view_edits)
    if (e.get("film") or {}).get("note"):
        out("THE FILM\n  " + e["film"]["note"].replace("\n", "\n  "))
    start = {s["id"]: s["start"] for s in shots or []}
    for sid, s in e["shots"].items():
        head = f"{sid}" + (f"  [{s['verdict']}]" if s.get("verdict") else "")
        out("\n" + head)
        if s.get("note"):
            out("  note: " + s["note"].replace("\n", "\n        "))
        for k in ("still_prompt", "video_prompt"):
            if s.get(k):
                out(f"  proposed {k.replace('_', ' ')}: " + s[k].replace("\n", "\n    "))
        for m in s.get("marks") or []:
            where = "film" if m["where"] == "film" else "clip"   # a clip's frames count from the clip's start
            at = _fmt_time(m["frame"] / fps, fps)
            out(f"  mark ({where} {at}" + (f", {m['render']}" if m.get("render") else "") + f"): {m['note']}")
    if not e["shots"] and not (e.get("film") or {}).get("note"):
        out("(no notes)")


def notes(a) -> int:
    area, film, version = S.parse_ref(a.ref)
    if a.studio:
        token = os.environ.get("STUDIO_READ_TOKEN") or ""
        q = f"?version={version}" if version else ""
        req = urllib.request.Request(f"{a.studio.rstrip('/')}/api/film/{area}/{film}{q}",
                                     headers={"Authorization": f"Bearer {token}"} if token else {})
        with urllib.request.urlopen(req, timeout=60) as r:
            view = json.loads(r.read().decode("utf-8"))
        if a.draft and not view.get("draft"):
            print("(no open draft)")
        print(f"{area}/{film} " + (f"version {view['version']}" if not view.get("draft") else
                                   f"draft on version {view['draft']['base']}"))
        print_notes(view.get("edits") or {}, view.get("shots"), int(view.get("fps") or 24))
        return 0
    st = S.open_store()
    desk = Desk(st)
    if a.draft:
        d, _ = desk.draft_of(area, film)
        if d is None:
            print("(no open draft)")
            return 0
        rec = st.record(area, film, d.get("from") or d.get("base"))
        print(f"{area}/{film} draft on version {d.get('base')}" + (f", from version {d['from']}" if d.get("from")
                                                                    else "") + f": {d.get('what')}")
        view = F.build(rec, None, d.get("edits"))
    else:
        rec = st.record(area, film, version)
        if rec is None:
            print(f"{S.ref_text(area, film, version)}: no such version", file=sys.stderr)
            return 1
        print(f"{area}/{film} version {rec['version']}: {rec.get('what')}" +
              (f"  «{rec['label']}»" if rec.get("label") else ""))
        view = F.build(rec)
    print_notes(view["edits"], view["shots"], view["fps"])
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["notes"]:
        ap = argparse.ArgumentParser(prog="python -m studio.webapp notes")
        ap.add_argument("ref", help="films/<id>[@N] or experiments/<id>[@N]")
        ap.add_argument("--draft", action="store_true", help="the open draft's notes instead of a version's")
        ap.add_argument("--studio", help="read through this deployed site (with $STUDIO_READ_TOKEN)")
        return notes(ap.parse_args(argv[1:]))
    ap = argparse.ArgumentParser(prog="python -m studio.webapp", description="The studio site on this machine.")
    ap.add_argument("--edit", action="store_true", help="allow saves with no STUDIO_PASSWORD set (this machine only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--demo", action="store_true", help="an in-memory bucket with a small made-up film")
    a = ap.parse_args(argv)
    store = None
    if a.demo:
        from .demo import fake_store
        store, _fake = fake_store(log=lambda m: print(m, file=sys.stderr))
    return serve(HostedApp(Settings(local_edit=a.edit), store=store), a.host, a.port)


if __name__ == "__main__":
    sys.exit(main())
