"""Render the before/after media that the skill's markdown asks for.

Each request is an HTML comment on its own line in a markdown file, for example
  <!-- media: id=p06-futou kind=stills shot=P06 before="film v17 +2.0s" after="film v19 +2.0s" caption="..." -->
Kinds:
  stills    one frame from each side -> media/gen/<id>-before.jpg and <id>-after.jpg
  still     one frame (`at=`, else after, else before) -> media/gen/<id>.jpg
  clip      both sides side by side, with the after side's sound -> media/gen/<id>.mp4 (+ .jpg poster)
  clip-seq  both sides one after the other, each with its own sound (lip sync, sound) -> <id>.mp4
  owner-picture   nothing to render (the page shows media/owner/<file>)
Sides are parsed by mediaspec.parse (film vN, proto vN, kf vN, store://...; shots; +T s, @T s, frame N, T1-T2 s).
Every label names the version actually shown.

Usage: python3 make_media.py SKILL_DIR SOURCES_JSON [--only ID ...] [--list] [--force]
"""
import json, pathlib, re, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from mediaspec import parse

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SKILL = pathlib.Path(sys.argv[1])
SOURCES = json.loads(pathlib.Path(sys.argv[2]).read_text())
ONLY = set(a for a in sys.argv[sys.argv.index("--only") + 1:] if not a.startswith("--")) if "--only" in sys.argv else None
FORCE = "--force" in sys.argv
GEN = SKILL / "media/gen"
GEN.mkdir(parents=True, exist_ok=True)


def requests():
    for md in sorted(SKILL.rglob("*.md")):
        for m in re.finditer(r"(?m)^<!--\s*media:(.*?)-->\s*$", md.read_text()):
            a = {k: v1 or v2 for k, v1, v2 in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(1))}
            a["_file"] = str(md.relative_to(SKILL))
            yield a


TL = {}


def span_of(key, shot):
    if key not in TL:
        TL[key] = {s["id"]: (s["start"], s["dur"]) for s in json.loads(pathlib.Path(SOURCES[key]["timeline"]).read_text())["shots"]}
    if shot not in TL[key]:
        raise KeyError(f"{shot} is not in {key}'s timeline")
    return TL[key][shot]


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def resolve(spec, shot):
    """-> dict(kind='img'|'vid', path, t (a frame time), t0, dur (a clip span), label)."""
    d = parse(spec, shot)
    src = SOURCES.get(d["key"])
    if src is None:
        raise KeyError(f"{d['key']} was not fetched")
    shots = d["shots"]
    if d["src"] == "kf":
        s = shots[0]
        return {"kind": "img", "path": str(pathlib.Path(src["dir"]) / f"{s}.png"), "label": f"key frames v{d['n']} · {s}"}
    if d["src"] == "object":
        f = src["file"]
        name = "/".join(d["path"].split("/")[-2:])
        lab = f"{d['film'].replace('tianmu_full_gpt-image-2.6', 'film')} v{d['n']} · {name}"
        if not f.endswith(".mp4"):
            return {"kind": "img", "path": f, "label": lab}
        total = duration(f)
        t0, dur = (d["span"][0], d["span"][1] - d["span"][0]) if d["span"] else (0.0, total)
        t = d["offset"] if d["offset"] is not None else (d["time"] if d["time"] is not None else t0 + dur / 2)
        return {"kind": "vid", "path": f, "t": t, "t0": t0, "dur": dur, "label": lab}
    name = f"{'prototype' if d['src'] == 'proto' else 'film'} v{src['version']}"
    if src.get("note"):
        name += f" (v{d['n']} not saved; same clips)"
    if len(shots) >= 2:                                   # the cut between two shots
        b0, bd = span_of(d["key"], shots[-1])
        t0, dur = b0 - 2.0, 4.0
        t = b0 + (d["offset"] if d["offset"] is not None else 0.25)
        lab = f"{name} · {shots[0]}→{shots[-1]}"
    elif d["time"] is not None or d["span"]:
        if d["span"]:
            t0, dur = d["span"][0], max(d["span"][1] - d["span"][0], 1 / 24)
            t = t0 + dur / 2
            if dur < 1.5:                                 # a few frames: show them with a little context
                t0, dur = t - 1.0, 2.0
        else:
            t = d["time"]
            t0, dur = t - 1.5, 3.0
        lab = f"{name} · {t // 60:.0f}:{t % 60:04.1f}"
        if shots and shots[0] and shots[0] != shot:
            lab += f" · {shots[0]}"
    else:
        s = shots[0]
        start, sdur = span_of(d["key"], s)
        t0, dur = start, sdur
        t = start + (d["offset"] if d["offset"] is not None else sdur / 2)
        lab = f"{name} · {s} +{t - start:.1f} s"
    return {"kind": "vid", "path": src["cut"], "t": max(t, 0), "t0": max(t0, 0), "dur": dur, "label": lab}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])


def label(text):
    text = text.replace("\\", "").replace(":", r"\:").replace("'", "").replace("%", r"\%")
    return (f"drawtext=fontfile={FONT}:text='{text}':x=12:y=12:fontsize=24:fontcolor=white:"
            "box=1:boxcolor=black@0.6:boxborderw=8")


LABELS_FILE = GEN / "labels.json"
LABELS = json.loads(LABELS_FILE.read_text()) if LABELS_FILE.exists() else {}


def prefixes(a):
    if a.get("labels") and "|" in a["labels"]:
        b, c = a["labels"].split("|", 1)
        return b.strip() + " · ", c.strip() + " · "
    return "Before · ", "After · "


def frame(side, dest, prefix):
    vf = f"scale=1280:-2,{label(prefix + side['label'])}"
    if side["kind"] == "img":
        run(["ffmpeg", "-loglevel", "error", "-y", "-i", side["path"], "-vf", vf, "-q:v", "3", str(dest)])
    else:
        run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{side['t']:.3f}", "-i", side["path"],
             "-frames:v", "1", "-vf", vf, "-q:v", "3", str(dest)])


def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                        path], capture_output=True, text=True)
    return bool(r.stdout.strip())


def inputs(side, dur):
    """-> (ffmpeg input args, number of inputs, whether the first input lacks sound and a silent one follows)."""
    if side["kind"] == "img":
        return ["-loop", "1", "-t", f"{dur:.3f}", "-i", side["path"],
                "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"], 2
    args = ["-ss", f"{side['t0']:.3f}", "-t", f"{side['dur']:.3f}", "-i", side["path"]]
    if has_audio(side["path"]):
        return args, 1
    return args + ["-f", "lavfi", "-t", f"{side['dur']:.3f}", "-i", "anullsrc=r=48000:cl=stereo"], 2


def clip(a, dest, seq):
    B, A = resolve(a["before"], a.get("shot")), resolve(a["after"], a.get("shot"))
    db = B.get("dur") or A.get("dur") or 4.0
    da = A.get("dur") or db
    ib, nb = inputs(B, db)
    ia, na = inputs(A, da)
    vb, ab = "0:v", ("1:a" if nb == 2 else "0:a")
    va, aa = f"{nb}:v", (f"{nb + 1}:a" if na == 2 else f"{nb}:a")
    pb, pa = prefixes(a)
    lb, la = pb + B["label"], pa + A["label"]
    LABELS[a["id"]] = {"before": lb, "after": la}
    if seq:
        w, h = 960, 540
        f = (f"[{vb}]scale={w}:{h},setsar=1,fps=24,format=yuv420p,{label(lb)}[v0];"
             f"[{va}]scale={w}:{h},setsar=1,fps=24,format=yuv420p,{label(la)}[v1];"
             f"[{ab}]aresample=48000,aformat=channel_layouts=stereo[a0];[{aa}]aresample=48000,aformat=channel_layouts=stereo[a1];"
             "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    else:
        w, h, d = 640, 360, max(db, da)
        f = (f"[{vb}]scale={w}:{h},setsar=1,fps=24,tpad=stop_mode=clone:stop_duration={d - db + 0.05:.2f},{label(lb)}[v0];"
             f"[{va}]scale={w}:{h},setsar=1,fps=24,tpad=stop_mode=clone:stop_duration={d - da + 0.05:.2f},{label(la)}[v1];"
             f"[v0][v1]hstack=inputs=2[v];[{aa}]aresample=48000,apad[a]")
    cmd = ["ffmpeg", "-loglevel", "error", "-y", *ib, *ia, "-filter_complex", f, "-map", "[v]", "-map", "[a]"]
    if not seq:
        cmd += ["-t", f"{max(db, da):.3f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-b:a", "96k", "-movflags", "+faststart", str(dest)]
    run(cmd)
    run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", str(dest), "-frames:v", "1", "-q:v", "4",
         str(dest.with_suffix(".jpg"))])


def main():
    reqs = list(requests())
    if "--list" in sys.argv:
        for a in reqs:
            if a.get("kind") != "owner-picture":
                print(a.get("id"), a.get("kind"), a.get("shot"), "|", a.get("before"), "|", a.get("after"), "|",
                      a.get("at"), a["_file"])
        return
    done, skipped, failed = 0, 0, []
    for a in reqs:
        mid, kind = a.get("id"), a.get("kind")
        if ONLY and mid not in ONLY or kind == "owner-picture":
            continue
        out = {"stills": GEN / f"{mid}-after.jpg", "still": GEN / f"{mid}.jpg"}.get(kind, GEN / f"{mid}.mp4")
        if out.exists() and not FORCE and not ONLY:
            skipped += 1
            continue
        try:
            if kind == "stills":
                pb, pa = prefixes(a)
                B, A = resolve(a["before"], a.get("shot")), resolve(a["after"], a.get("shot"))
                frame(B, GEN / f"{mid}-before.jpg", pb)
                frame(A, GEN / f"{mid}-after.jpg", pa)
                LABELS[mid] = {"before": pb + B["label"], "after": pa + A["label"]}
            elif kind == "still":
                S1 = resolve(a.get("at") or a.get("after") or a.get("before"), a.get("shot"))
                frame(S1, GEN / f"{mid}.jpg", "")
                LABELS[mid] = {"at": S1["label"]}
            elif kind in ("clip", "clip-seq"):
                clip(a, GEN / f"{mid}.mp4", kind == "clip-seq" or a.get("audio") == "yes")
            else:
                raise ValueError(f"unknown kind {kind}")
            done += 1
        except Exception as e:  # keep going; report every failure at the end
            failed.append((mid, a["_file"], str(e)[:300]))
    LABELS_FILE.write_text(json.dumps(LABELS, indent=1, ensure_ascii=False))
    print(f"rendered {done}; already there {skipped}; failed {len(failed)}")
    for f in failed:
        print("FAILED", *f)


main()
