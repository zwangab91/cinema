"""Conform and export: clips + transitions + grain + titles -> picture, then mux the mix.

    python -m studio.edit films/tianmu                    # full film -> work/<slug>/out/<slug>.mp4
    python -m studio.edit films/tianmu --range 120 150    # a section, for checking
    python -m studio.edit films/tianmu --jobs 1           # one pass, no parts
    python -m studio.edit films/tianmu --sheet            # contact sheet of the finished film
    python -m studio.edit films/tianmu --deliver 500      # a copy of the finished film that fits under 500 MiB

Each shot is a clip in work/<slug>/clips/<id>.mp4 (from studio.motion, or any
1920x1080 clip with the same name — e.g. footage from a video model). A shot with a grade in production.json
("grade": {shot: ASC CDL}, set from the studio site) has it applied to its clip's frames as they are read. A shot
with clip_in (in the film, a whole number of frames) starts its clip that many frames in: an image-to-video model's
first frame is the key frame itself, and some models step from it to their own first picture. A shot with flip has its
clip mirrored left to right (to keep the screen direction of the shots around it).

The full film is conformed in parts of 30 s, several at a time, and the parts
are joined without re-encoding. A part is kept until something it shows changes
(part_inputs): the timeline entries of the shots seen in it, their clips, the
titles on it, or the export settings. So after replacing a clip, or changing one
shot's entry (its clip_in, grade, flip ...), only the parts that shot is seen in
are rendered again; a change of a shot's length re-renders the parts from it on,
as everything after it moves (--fresh renders everything). A part is rendered
to <k>.partial.mp4 and put in place, with its new .sig, only once it is whole:
a run that is stopped part way loses nothing it had not yet replaced.
"""
import argparse
import hashlib
import json
import math
import multiprocessing
import pathlib
import subprocess
from fractions import Fraction

import cv2
import numpy as np

from . import load_film, titles, work_dir

W, H = 1920, 1080


def sstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def cdl_tables(g):
    """An ASC CDL grade (slope, offset, power per channel; sat) as three 256-entry tables of 0-1 values: per channel,
    clamp(in * slope + offset) ^ power. The site's preview (ui/src/cdl.ts) does the same arithmetic."""
    x = np.arange(256, dtype=np.float64) / 255
    return np.stack([np.clip(x * g["slope"][c] + g["offset"][c], 0, 1) ** g["power"][c] for c in range(3)]).astype(np.float32)


def apply_cdl(frame, tables, sat):
    """An RGB uint8 frame through the grade's tables, then saturation about Rec. 709 luma."""
    if sat == 1:
        return np.stack([(tables[c][frame[..., c]] * 255 + 0.5).astype(np.uint8) for c in range(3)], axis=-1)
    f = np.stack([tables[c][frame[..., c]] for c in range(3)], axis=-1)
    y = f @ LUMA
    f = y[..., None] + sat * (f - y[..., None])
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)


class Clip:
    def __init__(self, path, grade=None, skip=0, flip=False):
        self.path = path
        self.grade = (cdl_tables(grade), float(grade.get("sat", 1.0))) if grade else None
        vf = ("hflip," if flip else "") + f"scale={W}:{H}"
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", vf, "-f", "rawvideo",
                                   "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.last = np.zeros((H, W, 3), np.uint8)
        self.short = 0
        for _ in range(skip):  # the shot's clip_in: these frames are never shown
            self.p.stdout.read(W * H * 3)

    def read(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3:
            self.last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            if self.grade:
                self.last = apply_cdl(self.last, *self.grade)
        else:
            self.short += 1  # clip ran out: hold its last frame
        return self.last

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()


class Titles:
    """Builds title layers when they are first needed and lays them over frames."""

    def __init__(self, film, events):
        self.film = film
        self.events = sorted(events, key=lambda e: e["t0"])
        self.cache = {}

    def build(self, e):
        k, a = e["kind"], e["args"]
        if k == "sub":
            lay = titles.subtitle(*a, top=bool(e.get("top")))
            if e.get("top"):  # a line at the top stands clear of a gloss on screen at the same time (top left)
                for o in self.events:
                    if o["kind"] == "gloss" and o["t0"] < e["t1"] and o["t1"] > e["t0"]:
                        g = titles.gloss(*o["args"])
                        lay["x"] = min(max(lay["x"], g["x"] + g["a"].shape[1]), W - lay["a"].shape[1])
            return [(lay, 0.0)]
        if k == "card":
            return [(titles.card(*a), 0.0)]
        if k == "slate":
            return [(titles.slate(*a), 0.0)]
        if k == "gloss":
            return [(titles.gloss(*a), 0.0)]
        if k == "act":
            return [(titles.act_header(*a), 0.0)]
        if k == "title":
            return [(lay, t_in) for lay, t_in, _ in titles.title_layers(self.film)]
        if k == "poem":
            return [(titles.poem_page(self.film), 0.0)]
        if k == "credits":
            return [(titles.credit_page([tuple(r) for r in a[0]], tuple(a[1])), 0.0)]
        if k == "end":
            return [(titles.end_mark(), 0.0)]
        raise KeyError(k)

    def draw(self, frame, t):
        for i, e in enumerate(self.events):
            if e["t0"] > t:
                break
            if t > e["t1"]:
                self.cache.pop(i, None)
                continue
            if i not in self.cache:
                self.cache[i] = self.build(e)
            out = sstep((e["t1"] - t) / e["fout"])
            for lay, t_in in self.cache[i]:
                titles.blend(frame, lay, sstep((t - e["t0"] - t_in) / e["fin"]) * out)


def grain_frames(strength, n=8):
    r = np.random.default_rng(11)
    return [np.round(cv2.GaussianBlur(r.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.6) * strength * 1.9).astype(np.int16)[..., None]
            for _ in range(n)]


def span(s, fps):
    """A timeline shot's frames: the first its clip is shown on (its head before its start), its start, and the one
    after the last its clip is shown on (its tail after its end); conform and part_inputs round them alike."""
    return (int(round((s["start"] - s["head"]) * fps)), int(round(s["start"] * fps)),
            int(round((s["start"] + s["dur"] + s["tail"]) * fps)))


def conform(film, out, t_range=None, crf=19, preset="medium", grain=1.5, scale=1.0, verbose=True):
    wd = work_dir(film.SLUG)
    tl = json.loads((wd / "timeline.json").read_text())
    fps = tl["fps"]
    n0, n1 = 0, int(round(tl["duration"] * fps))
    if t_range:
        n0, n1 = int(round(t_range[0] * fps)), min(n1, int(round(t_range[1] * fps)))
    shots = tl["shots"]
    for s in shots:
        s["f0"], s["fc"], s["f1"] = span(s, fps)
    tt = Titles(film, tl["titles"])
    G = grain_frames(grain) if grain else None
    ow, oh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    # the RGB -> YUV step is named here: left to itself ffmpeg converts with the BT.601 matrix,
    # whatever the tags below say, and a player that trusts the tags then shows red as orange
    vf = ["-vf", f"scale={ow}:{oh}:flags=lanczos+accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,format=yuv420p"]
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", *vf,
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-tune", "film", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-g", str(fps * 2), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(out)],
        stdin=subprocess.PIPE)
    active, nxt, cur, missing, short = {}, 0, 0, [], {}
    black = np.zeros((H, W, 3), np.uint8)
    for n in range(0, n1):
        t = n / fps
        while nxt < len(shots) and shots[nxt]["f0"] <= n:
            p = wd / "clips" / f"{shots[nxt]['id']}.mp4"
            if not p.exists():
                missing.append(shots[nxt]["id"])
            elif shots[nxt]["f1"] > n0:
                active[nxt] = Clip(p, shots[nxt].get("grade"), shots[nxt].get("clip_in", 0), shots[nxt].get("flip", False))
            nxt += 1
        while cur + 1 < len(shots) and shots[cur + 1]["fc"] <= n:
            cur += 1
        if n < n0:  # section render: run the clips forward to the first wanted frame
            for i in list(active):
                active[i].read()
                if n + 1 >= shots[i]["f1"]:
                    active.pop(i).close()
            continue
        got = {i: c.read() for i, c in active.items()}
        if not got:
            frame = black.copy()
        elif len(got) == 1:
            frame = next(iter(got.values())).copy()
        else:
            (i, a), (j, b) = sorted(got.items())[-2:]
            x = shots[j]["xfade"]
            w = sstep((t - (shots[j]["start"] - x / 2)) / x) if x else 1.0
            frame = cv2.addWeighted(a, 1 - w, b, w, 0)
        s = shots[cur]
        in_picture = t < s["start"] + s["dur"] + s["tail"]
        if not in_picture:
            frame = black.copy()
        if G is not None and in_picture:
            g = G[(n * 7) % len(G)]
            if (n // len(G)) % 2:
                g = g[::-1, ::-1]
            f16 = frame.astype(np.int16)
            f16 += g
            frame = np.clip(f16, 0, 255).astype(np.uint8)
        if s["fade"] and in_picture:
            colour, L = s["fade"]
            dt = t - s["start"]
            a = (math.exp(-dt / 0.1) * 0.92 if s["trans"] == "flash" else 1 - sstep(dt / L)) if dt < L else 0.0
            if a > 0.004:
                frame = cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255 if colour == "white" else 0), a, 0)
        if s["out_fade"] and in_picture:
            a = sstep((t - (s["start"] + s["dur"] - s["out_fade"][1])) / s["out_fade"][1])
            if a > 0.004:
                frame = cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255 if s["out_fade"][0] == "white" else 0), a, 0)
        tt.draw(frame, t)
        enc.stdin.write(frame.tobytes())
        for i in list(active):
            if n + 1 >= shots[i]["f1"]:
                c = active.pop(i)
                if c.short > 1:
                    short[shots[i]["id"]] = c.short
                c.close()
        if verbose and n % (fps * 30) == 0:
            print(f"  {t / 60:5.1f} min  shot {s['id']}", flush=True)
    for c in active.values():
        c.close()
    enc.stdin.close()
    enc.wait()
    if enc.returncode:
        raise RuntimeError(f"{out}: the encoder failed ({enc.returncode})")
    if missing:
        print("no clip for:", " ".join(missing))
    if short:
        print("clips shorter than the timeline (last frame held):", short)
    return dict(missing=missing, short=short, t0=n0 / fps, t1=n1 / fps)


def film_text(film, kind):
    """What a title drawn from the film itself, not from its timeline event, reads of the film: titles.title_layers
    for the main title, titles.poem_page for the poem at the end."""
    g = lambda k: getattr(film, k, None)
    if kind == "title":
        return [g("TITLE_ZH"), g("TITLE_EN"), g("SUBTITLE_EN"), g("AUTHOR_ZH"), g("AUTHOR_EN")]
    if kind == "poem":
        return [g("TITLE_ZH"), g("AUTHOR_ZH"), (g("CREDITS") or {}).get("poem_by"),
                ["".join(p[1] for p in parts) for _, parts in (g("POEM") or [])]]
    return None


def part_inputs(film, tl, wd, a, b):
    """Everything frames a to b - 1 of the film are drawn from, as conform draws them, and nothing else:

    - every shot whose clip is shown in them (from start - head to start + dur + tail), its whole timeline entry
      (start, length, head and tail, clip_in, grade, flip, cross-fade, fades) and its clip file's time and size;
    - the shot in effect at the first frame (conform's `cur`, whose fades are laid over the frame) where no clip of
      it is shown there: past its end only its end counts (the frames are black, its fades no longer apply), before
      its start (black before the film's first shot) its whole entry;
    - every title on them (subtitles, cards, glosses, the credits ...), its whole event; a subtitle at the top also
      the glosses beside it, which move it (Titles.build); the main title and the poem the film's own words
      (film_text). The timeline's "credits" (where they start, how long) is not read: the credit page is a title.

    The film's length is not here: a part's first and last frame are (part_signature), so trimming a shot leaves the
    parts before it alone. Fonts and the studio's code are not followed (--fresh after changing them)."""
    fps, shots = tl["fps"], tl["shots"]
    spans = [span(s, fps) for s in shots]
    seen = []
    for s, (f0, _, f1) in zip(shots, spans):
        if f0 < b and f1 > a:
            c = wd / "clips" / f"{s['id']}.mp4"
            st = c.stat() if c.exists() else None
            seen.append([s, [st.st_mtime_ns, st.st_size] if st else None])
    cur = 0
    while cur + 1 < len(shots) and spans[cur + 1][1] <= a:
        cur += 1
    lead = None
    if shots and not (spans[cur][0] < b and spans[cur][2] > a):
        s = shots[cur]
        over = a / fps >= s["start"] + s["dur"] + s["tail"]
        lead = {k: s[k] for k in ("id", "start", "dur", "tail")} if over else s
    events = sorted(tl["titles"], key=lambda e: e["t0"])         # the order Titles draws them in
    first, last = a / fps, (b - 1) / fps
    titled = []
    for e in events:
        if e["t0"] <= last and e["t1"] >= first:
            entry = [e]
            if e["kind"] == "sub" and e.get("top"):
                entry.append([o for o in events if o["kind"] == "gloss" and o["t0"] < e["t1"] and o["t1"] > e["t0"]])
            elif e["kind"] in ("title", "poem"):
                entry.append(film_text(film, e["kind"]))
            titled.append(entry)
    return {"shots": seen, "lead": lead, "titles": titled}


def part_signature(film, tl, wd, a, b, crf, preset, grain, scale, step):
    """The signature a part's .sig keeps: what it shows (part_inputs), where it is and the export settings."""
    settings = {"fps": tl["fps"], "size": tl.get("size")}
    settings.update(frames=[a, b], crf=crf, preset=preset, grain=grain, scale=scale, step=step)
    return hashlib.sha1(json.dumps([settings, part_inputs(film, tl, wd, a, b)], sort_keys=True,
                                   default=str).encode()).hexdigest()


def _legacy_signature(tl, wd, a, b, crf, preset, grain, scale, step):
    """A part's signature as studio.edit took it before 19 Dec 2026 (the whole timeline, then the clips seen in the
    part). A part whose .sig is this is the render of this very timeline: it is kept and signed anew, not rendered
    again."""
    fps = tl["fps"]
    seen = {k: tl.get(k) for k in ("fps", "size", "shots", "titles", "credits", "duration")}
    sig = [hashlib.sha1((json.dumps(seen, sort_keys=True) + repr((crf, preset, grain, scale, step))).encode()).hexdigest()]
    for s in tl["shots"]:
        f0, _, f1 = span(s, fps)
        if f0 < b and f1 > a:
            c = wd / "clips" / f"{s['id']}.mp4"
            st = c.stat() if c.exists() else None
            sig.append((s["id"], st.st_mtime_ns if st else 0, st.st_size if st else 0))
    return hashlib.sha1(repr(sig).encode()).hexdigest()


def plan_parts(film, out, crf=19, preset="medium", grain=1.5, scale=1.0, part=30.0, fresh=False):
    """The film's parts for conform_parts: [{k, file, sig_file, a, b (frames), sig, stale}]. A part is stale when its
    file or .sig is missing or the .sig is not its signature now; nothing on disk is changed here, but a part whose
    .sig was taken the old way, of this same timeline, is signed anew (_legacy_signature)."""
    wd = work_dir(film.SLUG)
    tl = json.loads((wd / "timeline.json").read_text())
    fps = tl["fps"]
    total, step = int(round(tl["duration"] * fps)), int(round(part * fps))
    pd = out.parent / f"{out.stem}_parts"
    plan = []
    for k, a in enumerate(range(0, total, step)):
        b = min(total, a + step)
        sig = part_signature(film, tl, wd, a, b, crf, preset, grain, scale, step)
        f, m = pd / f"{k:03d}.mp4", pd / f"{k:03d}.sig"
        had = m.read_text() if f.exists() and m.exists() else None
        if had and had != sig and not fresh and had == _legacy_signature(tl, wd, a, b, crf, preset, grain, scale, step):
            m.write_text(sig)
            had = sig
        plan.append(dict(k=k, file=f, sig_file=m, a=a, b=b, sig=sig, stale=fresh or had != sig))
    return plan


def _part(job):
    """Render one part to <k>.partial.mp4; only once it is whole does it replace the part, and its .sig follow."""
    film_path, out, t0, t1, crf, preset, grain, scale, sig_file, sig = job
    out, sig_file = pathlib.Path(out), pathlib.Path(sig_file)
    tmp = out.with_name(f"{out.stem}.partial.mp4")
    try:
        r = conform(load_film(film_path), tmp, (t0, t1), crf, preset, grain, scale, verbose=False)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    sig_file.unlink(missing_ok=True)    # stopped between here and the new .sig: no .sig, so the part is made again
    tmp.replace(out)
    sig_file.write_text(sig)
    return r


def conform_parts(film_path, film, out, crf=19, preset="medium", grain=1.5, scale=1.0, jobs=3, part=30.0, fresh=False):
    """The whole film in parts: render those that are missing or stale (plan_parts), then join them."""
    wd = work_dir(film.SLUG)
    tl = json.loads((wd / "timeline.json").read_text())
    fps = tl["fps"]
    total = int(round(tl["duration"] * fps))
    pd = out.parent / f"{out.stem}_parts"
    pd.mkdir(exist_ok=True)
    plan = plan_parts(film, out, crf, preset, grain, scale, part, fresh)
    files = [p["file"] for p in plan]
    todo = [(film_path, str(p["file"]), p["a"] / fps, p["b"] / fps, crf, preset, grain, scale, str(p["sig_file"]),
             p["sig"]) for p in plan if p["stale"]]
    for f in pd.glob("*.mp4"):          # parts past the film's end, and what a stopped run left half made
        if f not in files:
            f.unlink()
    for m in pd.glob("*.sig"):
        if m.with_suffix(".mp4") not in files:
            m.unlink()
    print(f"{len(files)} parts, {len(todo)} to render", flush=True)
    missing, short = [], {}
    if todo:
        with multiprocessing.Pool(max(1, min(jobs, len(todo)))) as pool:
            for i, r in enumerate(pool.imap_unordered(_part, todo), 1):
                missing += [x for x in r["missing"] if x not in missing]
                short.update(r["short"])
                print(f"  part {r['t0'] / 60:5.1f}–{r['t1'] / 60:4.1f} min done ({i}/{len(todo)})", flush=True)
    lst = pd / "list.txt"
    lst.write_text("".join(f"file '{f.name}'\n" for f in files))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)
    n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
                            "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip().strip(",") or 0)
    if n != total:
        raise SystemExit(f"joined picture has {n} frames, the timeline {total}")
    if missing:
        print("no clip for:", " ".join(missing))
    if short:
        print("clips shorter than the timeline (last frame held):", short)
    return dict(missing=missing, short=short, t0=0.0, t1=total / fps)


def mux(film, picture, out, t0=0.0, t1=None):
    wd = work_dir(film.SLUG)
    mix = wd / "mix" / "mix.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(picture)]
    if mix.exists():
        cmd += ["-ss", f"{t0:.3f}"] + (["-t", f"{t1 - t0:.3f}"] if t1 else []) + ["-i", str(mix), "-c:a", "aac", "-b:a", "256k"]
    cmd += ["-c:v", "copy", "-shortest", "-movflags", "+faststart",
            "-metadata", f"title={film.TITLE_ZH} — {film.TITLE_EN}", "-metadata", f"artist={film.AUTHOR_EN}",
            "-metadata", "comment=Picture, narration and score are AI-generated.", str(out)]
    subprocess.run(cmd, check=True)
    return out


def deliver(video, out, mib, preset="slow"):
    """A copy of the finished film that fits under `mib` mebibytes: the picture encoded again in two passes
    at the bitrate the size allows, the sound copied as it is."""
    def probe(sel, key):
        return subprocess.run(["ffprobe", "-v", "error", "-select_streams", sel, "-show_entries", key, "-of", "csv=p=0", str(video)],
                              capture_output=True, text=True).stdout.strip().strip(",")
    dur = float(probe("v:0", "stream=duration"))
    fps = round(Fraction(probe("v:0", "stream=r_frame_rate")))
    sound = float(probe("a:0", "stream=bit_rate") or 0)
    kbps = int((mib * 2 ** 20 * 8 * 0.975 / dur - sound) / 1000)       # 2.5 % kept back for the container and the encoder's aim
    log = pathlib.Path(out).with_suffix("")
    enc = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-c:v", "libx264", "-preset", preset, "-tune", "film",
           "-b:v", f"{kbps}k", "-x264-params", "aq-mode=3", "-g", str(fps * 2), "-pix_fmt", "yuv420p", "-passlogfile", str(log)]
    subprocess.run(enc + ["-pass", "1", "-an", "-f", "null", "-"], check=True)
    subprocess.run(enc + ["-pass", "2", "-c:a", "copy", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-map_metadata", "0", "-movflags", "+faststart", str(out)], check=True)
    for f in log.parent.glob(log.name + "-0.log*"):
        f.unlink()
    return out


def sheet(video, out, cols=6, rows=6, width=480):
    """Contact sheet: rows*cols evenly spaced frames."""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                               capture_output=True, text=True).stdout)
    n = cols * rows
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf",
                    f"fps={n / dur:.6f},scale={width}:-1,tile={cols}x{rows}", "-frames:v", "1", "-q:v", "3", str(out)], check=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--range", nargs=2, type=float)
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--grain", type=float, default=1.5)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--name")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--jobs", type=int, default=3, help="parts rendered at a time (1: the whole film in one pass)")
    ap.add_argument("--fresh", action="store_true", help="render every part again")
    ap.add_argument("--deliver", type=float, metavar="MIB", help="make a copy of the finished film that fits under this many MiB")
    a = ap.parse_args(argv)
    film = load_film(a.film)
    od = work_dir(film.SLUG) / "out"
    od.mkdir(exist_ok=True)
    name = a.name or (film.SLUG if not a.range else f"{film.SLUG}_{int(a.range[0])}-{int(a.range[1])}")
    final = od / f"{name}.mp4"
    if a.sheet:
        print(sheet(final, od / f"{name}_sheet.jpg"))
        return
    if a.deliver:
        print(deliver(final, od / f"{name}_{int(a.deliver)}mib.mp4", a.deliver))
        return
    pic = od / f"{name}_picture.mp4"
    if a.range or a.jobs <= 1:
        r = conform(film, pic, a.range, a.crf, a.preset, a.grain, a.scale)
    else:
        r = conform_parts(a.film, film, pic, a.crf, a.preset, a.grain, a.scale, a.jobs, fresh=a.fresh)
    mux(film, pic, final, r["t0"], r["t1"] if a.range else None)
    pic.unlink()
    print(final)


if __name__ == "__main__":
    main()
