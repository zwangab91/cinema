"""Restore a pinned film or resume an edit. Generate candidate text tracks. No cloud writes or model calls."""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

from . import ROOT, store

HOME = ROOT / "work" / "edit"
BRIEF = ROOT / "work" / "brief.md"


def settings(path):
    """Read one declarative JSON block from a local brief. Never evaluate its prose as code."""
    blocks = re.findall(r"^```json[ \t]*\n(.*?)^```[ \t]*$", path.read_text(encoding="utf-8"), re.S | re.M)
    require(len(blocks) == 1, "The brief must contain one JSON block.")
    cfg = json.loads(blocks[0])
    require(isinstance(cfg, dict), "Invalid settings.")
    require(re.fullmatch(r"[0-9a-f]{40}", cfg["base"]), "Use a full base commit.")
    require(re.fullmatch(r"[0-9a-f]{8,64}", cfg["master_prefix"]), "Invalid master checksum prefix.")
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", cfg["slug"]), "Invalid slug.")
    require(cfg["slug"] not in {"review", "reference", "film"}, "Reserved directory.")
    require(type(cfg["source_version"]) is int and cfg["source_version"] > 0, "Pin the source version.")
    require(cfg["spoken"] and len(set(cfg["spoken"])) == len(cfg["spoken"]), "Use unique dialogue IDs.")
    refs = [cfg[k] for k in ("source", "cuts", "reviews")]
    require(len(set(refs)) == 3, "Keep source, output and review stores distinct.")
    for ref in refs:
        require(ref.count("/") == 1, "Use area/name for storage references.")
        store.check_id(*ref.split("/"))
    return cfg


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def preflight(cfg):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)
    branch = git("branch", "--show-current").stdout.strip()
    print("Branch:", branch or "(unknown or detached)")
    print("Workspace:", HOME, "[live]" if (HOME / "live").exists() else "[not restored]")
    print("Free GiB:", shutil.disk_usage(ROOT).free // (1 << 30))
    print("Storage token in process:", "present" if os.getenv("CINEMA_GCS_TOKEN") else
          "absent (host authentication may still work). No network probe.")
    missing = [x for x in ("ffmpeg", "ffprobe") if not shutil.which(x)]
    print("Media tools:", ("missing " + ", ".join(missing)) if missing else "found")
    require(not (ROOT / "work").is_symlink() and not HOME.is_symlink(), "Use a local work directory.")
    require(branch and branch == cfg["branch"], "Use the branch selected in the brief.")
    require(git("merge-base", "--is-ancestor", cfg["base"], "HEAD").returncode == 0,
            "Base ancestry unavailable. Fetch the branch history if this is a shallow checkout.")
    require(all(git("check-ignore", "-q", rel).returncode == 0 for rel in
                ("work/brief.md", "work/edit/live/film/film.py")),
            "The private work tree must be ignored by git.")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def inspect_record(rec, version, baseline, cfg):
    require(rec and rec["version"] == version and rec.get("layout") == "work", "Wrong film snapshot.")
    require("film/film.py" in rec["records"], "Missing the actual film script.")
    tl = json.loads(rec["records"]["timeline.json"])
    require(tl["fps"] == cfg["fps"] and not tl.get("voice_estimated"), "Need the measured timeline at the expected frame rate.")
    master = rec.get("renders", {}).get(f"out/{cfg['slug']}.mp4")
    if baseline:
        require(master and master["sha256"].startswith(cfg["master_prefix"]), "Unexpected master.")
        stems = {f"mix/{bus}.wav" for bus in ("vo", "music", "amb", "sfx")}
        require(stems <= set(rec["renders"]), "Missing source audio stems.")
        require(abs(tl["duration"] - cfg["seconds"]) < 0.5, "Unexpected source running time.")
        require(set(cfg["required_shots"]) <= {s["id"] for s in tl["shots"]},
                "Unexpected shot map.")
    return tl


def restore(st, home, cfg, resume=None):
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
        peer = st.pull(*cfg["reviews"].split("/"), str(review), resume[1], renders=True)
        require(peer and peer["version"] == resume[1], "Missing review checkpoint.")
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
    p = cmd.add_parser("restore", help="Pull the pinned source, or name the two saved versions for recovery.")
    p.add_argument("--resume", type=int, nargs=2, metavar=("FILM", "REVIEW"))
    p = cmd.add_parser("tracks", help="Generate caption candidates from a measured timeline, no rendering")
    p.add_argument("timeline", type=Path)
    p.add_argument("output", type=Path, help="New directory under work/")
    args = parser.parse_args(argv)
    try:
        cfg = settings(BRIEF)
        preflight(cfg)
        if args.action == "restore":
            require(not (HOME / "live").exists(), "Continue the live edit. No restore needed.")
            restore(store.open_store(), HOME, cfg, args.resume)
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
