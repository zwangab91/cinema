"""Check the edit environment, restore a film and generate candidate text tracks. No model calls.

Only check-storage --verify-write creates small, fixed storage markers. It never replaces existing objects.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

from . import ROOT, gcs, store

HOME = ROOT / "work" / "edit"
BRIEF = ROOT / "work" / "brief.md"
EDIT_REFS = ("source", "cuts", "reviews")


def settings(path):
    """Read one declarative JSON block from a local brief. Never evaluate its prose as code."""
    blocks = re.findall(r"^```json[ \t]*\n(.*?)^```[ \t]*$", path.read_text(encoding="utf-8"), re.S | re.M)
    require(len(blocks) == 1, "The brief must contain one JSON block.")
    cfg = json.loads(blocks[0])
    require(isinstance(cfg, dict), "Invalid settings.")
    require(re.fullmatch(r"[0-9a-f]{40}", cfg["base"]), "Use a full base commit.")
    lock = cfg.get("source_lock", "checksum")
    require(lock in ("checksum", "version-record"), "Unknown source lock.")
    if lock == "version-record":
        require("master_prefix" not in cfg and "seconds" not in cfg,
                "A version record supplies its own checksum and duration.")
    else:
        require(re.fullmatch(r"[0-9a-f]{8,64}", cfg.get("master_prefix", "")), "Invalid master checksum prefix.")
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", cfg["slug"]), "Invalid slug.")
    require(cfg["slug"] not in {"review", "reference", "film"}, "Reserved directory.")
    require(type(cfg["source_version"]) is int and cfg["source_version"] > 0, "Pin the source version.")
    require(cfg["spoken"] and len(set(cfg["spoken"])) == len(cfg["spoken"]), "Use unique dialogue IDs.")
    refs = [cfg[k] for k in EDIT_REFS]
    require(len(set(refs)) == len(EDIT_REFS), "Keep source, output and review stores distinct.")
    for ref in refs:
        require(ref.count("/") == 1, "Use area/name for storage references.")
        store.check_id(*ref.split("/"))
    return cfg


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def edit_key(cfg):
    return {k: cfg[k] for k in ("branch", "slug", "source", "source_version", "cuts", "reviews")}


def check_origin(origin, cfg):
    require(origin.get("edit") == edit_key(cfg) and
            re.fullmatch(r"[0-9a-f]{64}", origin.get("master_sha256", "")),
            "This workspace or checkpoint belongs to another edit or lacks a verified source.")


def live_origin(live, cfg):
    record = live / cfg["slug"] / "notes/edit-origin.json"
    review = live / "review/edit-origin.json"
    require(not live.is_symlink() and record.is_file() and review.is_file(), "Missing live edit provenance.")
    origin = read_json(record)
    check_origin(origin, cfg)
    require(read_json(review) == origin, "Film and review origins differ.")
    return origin


def preflight(cfg):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)
    branch = git("branch", "--show-current").stdout.strip()
    print("Branch:", branch or "(unknown or detached)")
    print("Workspace:", HOME, "[live]" if (HOME / "live").exists() else "[not restored]")
    print("Free GiB:", shutil.disk_usage(ROOT).free // (1 << 30))
    if os.getenv("CINEMA_GCS_AUTH") == "codex-oidc":
        print("Storage: Codex OIDC selected. No network probe.")
        require(shutil.which("gcloud"), "Activate the prepared cloud edit environment to use gcloud.")
    else:
        print("Storage: default authentication. No network probe.")
    missing = [x for x in ("ffmpeg", "ffprobe") if not shutil.which(x)]
    print("Media tools:", ("missing " + ", ".join(missing)) if missing else "found")
    require(not (ROOT / "work").is_symlink() and not HOME.is_symlink(), "Use a local work directory.")
    require(branch and branch == cfg["branch"], "Use the branch selected in the brief.")
    require(git("merge-base", "--is-ancestor", cfg["base"], "HEAD").returncode == 0,
            "Base ancestry unavailable. Fetch the branch history if this is a shallow checkout.")
    require(all(git("check-ignore", "-q", rel).returncode == 0 for rel in
                ("work/brief.md", "work/edit/live/film/film.py")),
            "The private work tree must be ignored by git.")
    if cfg.get("source_lock") == "version-record" and (HOME / "live").exists():
        live_origin(HOME / "live", cfg)


def check_save(film_dir, work, review_folder, ref, review_ref, keep_renders):
    """Reject a stale cloud checkout or exchanged destinations before either save starts."""
    cfg = settings(BRIEF)
    preflight(cfg)
    require((ref, review_ref) == (cfg["cuts"], cfg["reviews"]), "Use the two destinations in the brief, in order.")
    require(keep_renders, "Use --keep-renders for both cloud saves.")
    live = HOME / "live"
    for actual, name in ((film_dir, "film"), (work, cfg["slug"]), (review_folder, "review")):
        expected = live / name
        require(expected.is_dir() and Path(actual).resolve() == expected, "Use the active cloud edit directories.")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def inspect_record(rec, version, baseline, cfg):
    require(rec, f"Pinned film snapshot @{version} unavailable. No other version substituted.")
    require(rec["version"] == version and rec.get("layout") == "work", "Wrong film snapshot.")
    require("film/film.py" in rec["records"], "Missing the actual film script.")
    tl = json.loads(rec["records"]["timeline.json"])
    require(tl["fps"] == cfg["fps"] and not tl.get("voice_estimated"), "Need the measured timeline at the expected frame rate.")
    master = rec.get("renders", {}).get(f"out/{cfg['slug']}.mp4")
    if baseline:
        require(master, "Missing source master.")
        stems = {f"mix/{bus}.wav" for bus in ("vo", "music", "amb", "sfx")}
        require(stems <= set(rec["renders"]), "Missing source audio stems.")
        if cfg.get("source_lock") == "version-record":
            require((rec.get("area"), rec.get("film")) == tuple(cfg["source"].split("/"))
                    and version == cfg["source_version"], "Wrong source archive or version.")
            require(math.isfinite(tl["duration"]) and tl["duration"] > 0, "Invalid source duration.")
            for key in stems | {f"out/{cfg['slug']}.mp4"}:
                item = rec["renders"][key]
                require(item["object"].startswith("renders/" + cfg["source"] + "/") and
                        re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", "")) and
                        re.fullmatch(r"[1-9][0-9]*", str(item.get("generation", ""))) and item["bytes"] > 0,
                        "Incomplete or out-of-scope source render.")
        else:
            require(master["sha256"].startswith(cfg["master_prefix"]), "Unexpected master.")
            require(abs(tl["duration"] - cfg["seconds"]) < 0.5, "Unexpected source running time.")
        require(tl["shots"] and set(cfg["required_shots"]) <= {s["id"] for s in tl["shots"]},
                "Unexpected shot map.")
    return tl


def _probe_records(st, area, allowed):
    """Yield one existing, immutable record per archive, without reading its contents."""
    for film in st.films(area):
        if f"{area}/{film}" in allowed:
            continue
        # A nonexistent object can return 404 even to a restricted principal. A prefix
        # match alone does not establish that the requested record exists.
        name = store.version_object(area, film, 1)
        items, _ = st.b.list(name)
        if any(item["name"] == name for item in items):
            yield name


def check_identity(bucket, cfg=None):
    """Require a successful listing and a 403 on metadata for a listed, immutable record."""
    require(isinstance(bucket.token, gcs.CodexToken), "Select Codex OIDC before checking storage.")
    allowed = {cfg[k] for k in EDIT_REFS} if cfg is not None else set()
    st = store.Store(bucket)
    denied = False
    readable = 0
    for area in store.AREAS:
        for name in _probe_records(st, area, allowed):
            try:
                meta = bucket.meta(name)
            except gcs.Denied as e:
                if e.status != 403:
                    raise
                denied = True
                break  # Sample one unrelated archive per populated area.
            require(meta is not None, "Probe record disappeared. Retry the storage check.")
            # Without a brief the first archives may be the three legitimate edit paths.
            readable += 1
            require(cfg is None and readable <= len(EDIT_REFS),
                    "Unexpected read access outside the edit. Check the identity and bucket roles.")
        if denied and cfg is None:
            break
    require(denied, "No listed record confirmed a read denial. Check the bucket contents and IAM scope.")
    print("Storage listing allowed and metadata access denied for a listed record.")


def check_storage(st, cfg, verify_write=False):
    """Verify the source and destination access without restoring media or printing private identifiers."""
    bucket = st.b
    check_identity(bucket, cfg)
    version = cfg["source_version"]
    record = st.record(*cfg["source"].split("/"), version)
    inspect_record(record, version, True, cfg)
    for path in [f"out/{cfg['slug']}.mp4", *(f"mix/{bus}.wav" for bus in ("vo", "music", "amb", "sfx"))]:
        item = record["renders"][path]
        meta = bucket.meta(item["object"])
        require(meta and int(meta["size"]) == item["bytes"], "Source render unavailable or wrong size.")
        if item.get("generation"):
            require(str(meta.get("generation")) == str(item["generation"]), "Source generation changed.")
        digest = (meta.get("metadata") or {}).get("sha256")
        if digest is not None:
            require(digest == item.get("sha256"), "Source checksum metadata changed.")
    for ref in (cfg["cuts"], cfg["reviews"]):
        st.latest_number(*ref.split("/"))
    print("Source record, master and stem metadata, and destination listing passed.")
    if verify_write:
        marker = b"Cloud edit storage check v1\n"
        for ref in (cfg["cuts"], cfg["reviews"]):
            name = ref + "/checks/oidc-v1.txt"
            try:
                bucket.upload(name, data=marker, create_only=True)
            except gcs.PreconditionFailed:
                print("An existing marker was preserved. This path will be read back only.")
            require(bucket.read(name) == marker, "Unexpected storage marker. No overwrite attempted.")
        print("Both storage markers verified.")


def link_originals(wd, review, film_record, review_record):
    """Seed the second pull only for identical, immutable camera originals on the same disk.

    The regular store pull checks the files again. The two names share bytes and file attributes.
    Treat both as read-only and replace a clip by atomic rename.
    """
    originals = {}
    for key, entry in film_record.get("files", {}).items():
        if re.fullmatch(r"media/clips/[a-zA-Z0-9_-]+\.mp4", key):
            originals[(entry["sha256"], entry["bytes"])] = wd / key[6:]
    linked = 0
    require(wd.resolve() == wd.absolute() and review.resolve() == review.absolute(), "Unsafe media root.")
    for key, entry in review_record.get("files", {}).items():
        if not re.fullmatch(r"rushes/[a-zA-Z0-9_-]+/original\.mp4", key):
            continue
        src = originals.get((entry["sha256"], entry["bytes"]))
        if src is None:
            continue
        dst = review / key
        require(src.resolve() == src.absolute() and dst.resolve() == dst.absolute(), "Unsafe media path.")
        if dst.exists():
            continue
        require(src.is_file() and src.stat().st_size == entry["bytes"]
                and store.hash_file(src)[0] == entry["sha256"], "Source changed during staging.")
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            continue
        linked += 1
    return linked


def restore(st, home, cfg, resume=None, *, link_media=False):
    """Pull into a retryable staging tree. Never overlay a live edit, even after an interruption."""
    live = home / "live"
    master = f"out/{cfg['slug']}.mp4"
    require(not live.is_symlink() and not live.exists(), "A live edit exists. Continue it in place. Do not restore over it.")
    require(resume is None or (len(resume) == 2 and min(resume) > 0), "Supply both saved version numbers.")
    ref, version = (cfg["cuts"], resume[0]) if resume else (cfg["source"], cfg["source_version"])
    area, film_id = ref.split("/")
    record = st.record(area, film_id, version)
    tl = inspect_record(record, version, resume is None, cfg)
    label = "resume-%d-%d" % tuple(resume) if resume else "source-%d" % version
    pinned = cfg.get("source_lock") == "version-record"
    require(not link_media or (resume and pinned), "Linking camera originals needs a pinned resume.")
    if pinned:
        if resume:
            peer = st.record(*cfg["reviews"].split("/"), resume[1])
            require(peer and peer.get("layout") == "folder" and peer.get("version") == resume[1],
                    "Missing review checkpoint.")
            origin = json.loads(record["records"].get("notes/edit-origin.json", "{}"))
            check_origin(origin, cfg)
            require(json.loads(peer["records"].get("edit-origin.json", "{}")) == origin,
                    "Film and review origins differ.")
        else:
            origin = {"edit": edit_key(cfg), "master_sha256": record["renders"][master]["sha256"],
                      "generation": record["renders"][master]["generation"], "duration": tl["duration"],
                      "commit": record.get("commit")}
        # Interrupted pulls may reuse verified files only within the very same edit.
        label += "-" + hashlib.sha256(json.dumps(origin, sort_keys=True).encode()).hexdigest()[:16]
    stage = home / (cfg["slug"] + "-" + label)
    require(not stage.is_symlink(), "Unsafe staging directory.")
    film, wd, review = stage / "film", stage / cfg["slug"], stage / "review"
    for folder in (film, wd, review):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Store.pull checks downloaded files against the record, reusing any complete files on retry.
    got = st.pull(area, film_id, str(wd), version, renders=True, film_dir=str(film))
    require(got and got["version"] == version, "Snapshot unavailable.")
    missing = [k for k in record.get("renders", {}) if not (wd / k).is_file()]
    require(not missing, f"Missing stored renders: {missing}")
    require(read_json(wd / "timeline.json") == tl, "Timeline mismatch.")
    for shot in tl["shots"]:
        rel = 'clips/' + shot["id"] + '.mp4'
        require((wd / rel).is_file(), "Missing " + rel)
    if resume:
        if link_media:
            link_originals(wd, review, record, peer)
        peer = st.pull(*cfg["reviews"].split("/"), str(review), resume[1], renders=True)
        require(peer and peer["version"] == resume[1], "Missing review checkpoint.")
    if pinned:
        if not resume:
            require(store.hash_file(wd / master)[0] == origin["master_sha256"], "Source master checksum mismatch.")
            write_json(wd / "notes/edit-origin.json", origin)
            write_json(review / "edit-origin.json", origin)
        require(live_origin(stage, cfg) == origin, "Unexpected restored source.")
    # Never promote a prior project's spending permission into this session.
    settings = wd / "production.json"
    config = read_json(settings) if settings.exists() else {}
    config.update(production_approved=False, budgets={}, budget_usd=0)
    write_json(settings, config)
    source = {"ref": f"{ref}@{version}", "review": f"{cfg['reviews']}@{resume[1]}" if resume else None,
              "master_sha256": record.get("renders", {}).get(master, {}).get("sha256"),
              "duration": tl["duration"], "shots": len(tl["shots"])}
    if not resume:
        # Keep the source separate from newly rendered exports.
        (stage / "reference").mkdir(exist_ok=True)
        shutil.copy2(wd / "timeline.json", stage / "reference/source.json")
        (wd / master).replace(stage / "reference/source.mp4")
    write_json(stage / "restored.json", source)
    stage.rename(live)
    return source


def stamp(t, ass=False):
    scale = 100 if ass else 1000
    total, frac = divmod(round(t * scale), scale)
    h, r = divmod(total, 3600)
    m, s = divmod(r, 60)
    if ass:
        return f"{h}:{m:02}:{s:02}.{frac:02}"
    return f"{h:02}:{m:02}:{s:02},{frac:03}"


def caption_plan(tl, cfg):
    """Create the cinema overlay list and timed text without changing the edit or the study edition."""
    voices = sorted(tl["vo"], key=lambda v: v["t"])
    subs = sorted((t for t in tl["titles"] if t["kind"] == "sub"), key=lambda t: t["t0"])
    require([v["id"] for v in voices] == cfg["spoken"], "Missing, duplicated or reordered recitation/dialogue.")
    require(len(subs) == len(voices), "Expected one source subtitle per recorded phrase.")
    overlay, cues = [], []
    for event in tl["titles"]:
        kind = event["kind"]
        if kind in {"act", "gloss", "poem", "end", "sub"}:
            continue
        event = copy.deepcopy(event)
        if kind == "card":
            zh = event["args"][0]
            for keyword, replacement in cfg["cards"]:
                if keyword in zh:
                    if replacement is not None:
                        event["args"] = replacement
                    break
            else:
                continue
        overlay.append(event)
    for i, (v, sub) in enumerate(zip(voices, subs)):
        a, b = sub["t0"], sub["t1"]
        require(math.isfinite(a) and math.isfinite(b) and 0 <= a <= v["t"] < b <= tl["duration"],
                "Check caption timing for " + v["id"])
        if i + 1 < len(subs):
            b = min(b, subs[i + 1]["t0"])
        require(b > a and b + 0.04 >= v["t"] + v["dur"], "Retiming clips speech at " + v["id"])
        zh, en = sub["args"]
        cues.append((a, b, zh, cfg["english"].get(v["id"], en),
                     v["id"] in cfg["top"] or sub.get("top", False)))
    return overlay, cues


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Read,Noto Serif SC,58,&H00F0F6FA,&H00FFFFFF,&H50101010,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,115,115,70,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def tracks(tl, dest, cfg):
    overlay, cues = caption_plan(tl, cfg)
    dest.mkdir(parents=True, exist_ok=False)
    write_json(dest / "cinema-titles.json", overlay)
    write_json(dest / "study-titles.json", tl["titles"])
    for lang in ("zh", "en", "zh-en"):
        srt, ass = [], [HEADER]
        for i, (a, b, zh, en, top) in enumerate(cues, 1):
            lines = [zh] if lang == "zh" else [en] if lang == "en" else [zh, en]
            srt.append(f"{i}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(lines) + "\n\n")
            pos = r"{\an8}" if top else ""
            english = r"{\fnEB Garamond\fs49}" + en
            body = zh if lang == "zh" else english if lang == "en" else zh + r"\N" + english
            ass.append(f"Dialogue: 0,{stamp(a, True)},{stamp(b, True)},Read,,0,0,0,,{pos}{body}\n")
        for ext, rows in (("ass", ass), ("srt", srt)):
            (dest / f"{cfg['slug']}.{lang}.{ext}").write_text("".join(rows), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    cmd.add_parser("doctor", help="Local checks only")
    cmd.add_parser("check-identity", help="Check scoped cloud access without a private brief or any writes")
    p = cmd.add_parser("check-storage", help="Read the pinned record and metadata. Check restricted access.")
    p.add_argument("--verify-write", action="store_true", help="Create and verify small, fixed destination markers")
    p = cmd.add_parser("restore", help="Pull the pinned source, or name the two saved versions for recovery.")
    p.add_argument("--resume", type=int, nargs=2, metavar=("FILM", "REVIEW"))
    p.add_argument("--link-media", action="store_true",
                   help="On pinned resume, hard-link identical clip and review camera originals. Keep them read-only.")
    p = cmd.add_parser("tracks", help="Generate caption candidates from a measured timeline, no rendering")
    p.add_argument("timeline", type=Path)
    p.add_argument("output", type=Path, help="New directory under work/")
    args = parser.parse_args(argv)
    try:
        if args.action == "check-identity":
            require(os.getenv("CINEMA_GCS_AUTH") == "codex-oidc", "Activate the cloud OIDC environment first.")
            check_identity(gcs.open_bucket())
            return 0
        cfg = settings(BRIEF)
        preflight(cfg)
        if args.action == "check-storage":
            require(os.getenv("CINEMA_GCS_AUTH") == "codex-oidc", "Activate the cloud OIDC environment first.")
            check_storage(store.open_store(), cfg, args.verify_write)
        elif args.action == "restore":
            require(not (HOME / "live").exists(), "Continue the live edit. No restore needed.")
            if cfg.get("source_lock") == "version-record":
                require(os.getenv("CINEMA_GCS_AUTH") == "codex-oidc", "Activate the cloud OIDC environment first.")
            st = store.open_store()
            if not args.resume and cfg.get("source_lock") == "version-record":
                check_storage(st, cfg)
            restore(st, HOME, cfg, args.resume, link_media=args.link_media)
            print("Restored into", HOME / "live")
        elif args.action == "tracks":
            require(args.output.resolve().is_relative_to((ROOT / "work").resolve()), "Use an ignored work/ destination.")
            tl = read_json(args.timeline)
            require(not tl.get("voice_estimated"), "Use a measured timeline.")
            tracks(tl, args.output, cfg)
            print("Candidates only. Conform picture, mix, end timing and subtitles together before delivery.")
    except store.StoreError as e:
        print(f"Storage error {e.status}. Check scoped storage access and retry. No live edit replaced.", file=sys.stderr)
        return 1
    except (ValueError, OSError, KeyError) as e:
        print(f"Edit session: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
