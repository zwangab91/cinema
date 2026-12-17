"""Put the right end credits in each delivered full film: picture, recitation and score name the models that variant used.

    python3 credits_splice.py <gpt26|nb3> [--test]

The credits page lies wholly in the 30 s part 660-690 s (frames 15840-16560), which holds nothing else that differs
between variants. That part is conformed again for each of the six variants, with the studio's own conform and the
films' settings (CRF 23, preset medium, grain 1.5), from a small work folder of its own (the variant's timeline and
the model's clips), and put in place of the part in the delivered file by stream copy: the delivered picture is the
concatenation of separately encoded parts, so both cuts fall on keyframes. Sound and everything else is copied.
--test: render the first variant's part only and write a still of its credits page.
"""
import json
import multiprocessing
import os
import pathlib
import shutil
import subprocess
import sys

S = pathlib.Path("/tmp/claude-0/s/793216429093/scratchpad")
C = S / "compare"
M = sys.argv[1]
W = C / "full" / M / "tianmu"
FILM = C / "films_full" / M / "tianmu"
D = C / "full" / "deliver"
T = C / "full" / "_credits" / M
FPS, A, B, N = 24, 15840, 16560, 16586
ML, PIC = {"gpt26": ("GPT-Image-2.6", "GPT Image 2.6"), "nb3": ("Nano-Banana-3", "Nano Banana 3")}[M]
PICTURE = f"{PIC} · Gemini Omni 1.2 Flash"
# FLUX.2 klein made the Li Bai reference portrait 8 frames were made from; Depth Anything V2 and LivePortrait made
# the three speaking shots. One row would be too wide for the page, so they have their own.
HELPERS = ["参考 · 口型", "Reference & lip sync", "FLUX.2 klein · Depth Anything V2 · LivePortrait"]
VOICE = {"qwen": ("Qwen3-TTS", "Qwen3-TTS"), "gemini": ("Gemini-3.8-Flash-TTS", "Gemini 3.8 Flash TTS")}
SCORE = {"acestep": ("ACE-Step-1.5-XL-Turbo", "ACE-Step 1.5"), "lyria3pro": ("Lyria-3-Pro", "Lyria 3 Pro"),
         "lyria35": ("Lyria-3.5", "Lyria 3.5")}
VARIANTS = [(v, s) for v in VOICE for s in SCORE]


def frames(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout
    return int(out.strip().strip(","))


def prepare(v, s):
    base = json.loads((C / "full" / "timeline_bothvoices.json").read_text())
    rows = None
    for t in base["titles"]:
        if t["kind"] == "credits":
            rows = t["args"][0]
            rows.insert([r[1] for r in rows].index("Picture") + 1, list(HELPERS))
            for r in rows:
                if r[1] == "Picture":
                    r[2] = PICTURE
                elif r[1] == "Recitation":
                    r[2] = VOICE[v][1]
                elif r[1] == "Score":
                    r[2] = SCORE[s][1]
    wd = T / f"{v}_{s}" / "tianmu"
    if wd.exists():
        shutil.rmtree(wd)
    wd.mkdir(parents=True)
    (wd / "timeline.json").write_text(json.dumps(base, ensure_ascii=False, indent=1))
    os.symlink(W / "clips", wd / "clips")
    return wd, rows


def render(job):
    v, s, wd = job
    out = wd.parent / "part.mp4"
    code = ("import sys; sys.path.insert(0, '/home/user/cinema'); from studio import load_film; from studio.edit import conform; "
            f"r = conform(load_film('{FILM}'), '{out}', ({A / FPS}, {B / FPS}), crf=23, preset='medium', grain=1.5, "
            "scale=1.0, verbose=False); print(r['missing'], r['short'])")
    env = dict(os.environ, CINEMA_WORK=str(wd.parent), CINEMA_MODELS=str(S / "models"))
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd="/home/user/cinema")
    if r.returncode:
        raise SystemExit(f"{v}_{s}: {r.stderr[-800:]}")
    n = frames(out)
    assert n == B - A, (v, s, n)
    return v, s, out, r.stdout.strip()


def splice(v, s, part):
    f = D / f"Tianmu_{ML}_Omni-1.2-Flash_{VOICE[v][0]}_{SCORE[s][0]}.mp4"
    work = part.parent
    for p in work.glob("seg_*.mp4"):
        p.unlink()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-map", "0:v", "-c", "copy", "-f", "segment",
                    "-segment_frames", f"{A},{B}", "-reset_timestamps", "1", str(work / "seg_%d.mp4")], check=True)
    segs = sorted(work.glob("seg_*.mp4"))
    got = [frames(p) for p in segs]
    assert got == [A, B - A, N - B], (f.name, got)
    (work / "list.txt").write_text(f"file '{segs[0]}'\nfile '{part}'\nfile '{segs[2]}'\n")
    pic = work / "picture.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"),
                    "-c", "copy", str(pic)], check=True)
    tmp = f.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pic), "-i", str(f), "-map", "0:v", "-map", "1:a",
                    "-c", "copy", "-map_metadata", "1", "-movflags", "+faststart", str(tmp)], check=True)
    n = frames(tmp)
    assert n == N, (f.name, n)
    tmp.replace(f)
    for p in segs + [pic]:
        p.unlink()
    return f


if __name__ == "__main__":
    jobs = []
    for v, s in VARIANTS[:1] if "--test" in sys.argv else VARIANTS:
        wd, rows = prepare(v, s)
        jobs.append((v, s, wd))
        print(v, s, [r[2] for r in rows[1:5]], flush=True)
    with multiprocessing.Pool(3) as pool:
        done = pool.map(render, jobs)
    for v, s, part, info in done:
        print(f"part {v}_{s}: {B - A} frames, missing/short: {info}", flush=True)
        if "--test" in sys.argv:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "18", "-i", str(part), "-frames:v", "1",
                            str(C / "full" / "_check" / f"credits_{M}_{v}_{s}.jpg")], check=True)
            continue
        print("spliced", splice(v, s, part).name, flush=True)
