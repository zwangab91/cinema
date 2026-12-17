"""Cut the finished film into parts small enough for the Google Drive connector (about 7 MB a file), each a playable MP4.

    python3 drive_parts.py MASTER OUTDIR PARTS [--codec h264|hevc] [--mb 5.85] [--only 3]

Parts begin and end on hard cuts of the edit, as evenly long as those allow.  Each is encoded in two passes to its size."""
import argparse, json, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("master"); ap.add_argument("outdir"); ap.add_argument("parts", type=int)
ap.add_argument("--codec", default="h264"); ap.add_argument("--mb", type=float, default=5.85)
ap.add_argument("--height", type=int, default=720); ap.add_argument("--only", type=int, nargs="*")
ap.add_argument("--timeline", default="/tmp/claude-0/s/793216429093/scratchpad/work/tianmu/timeline.json")
a = ap.parse_args()
tl = json.load(open(a.timeline))
D, sh = tl["duration"], tl["shots"]
allowed = [0.0] + [s["start"] for s in sh[1:] if s["trans"] == "cut"] + [D]
n, N, INF = len(allowed), a.parts, 1e9
f = [[INF] * n for _ in range(N + 1)]
back = [[0] * n for _ in range(N + 1)]
f[0][0] = 0
for k in range(1, N + 1):
    for j in range(1, n):
        for i in range(j):
            if f[k - 1][i] < INF:
                v = max(f[k - 1][i], allowed[j] - allowed[i])
                if v < f[k][j]:
                    f[k][j], back[k][j] = v, i
cuts, j = [D], n - 1
for k in range(N, 0, -1):
    j = back[k][j]
    cuts.append(allowed[j])
cuts = cuts[::-1]
out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
audio = 96_000
manifest = []
for i in range(N):
    t0, t1 = cuts[i], cuts[i + 1]
    d = t1 - t0
    name = f"Dream_Journey_to_Mount_Tianmu_part_{i + 1:02d}_of_{N:02d}.mp4"
    p = out / name
    manifest.append(dict(part=i + 1, start=round(t0, 3), end=round(t1, 3), file=name))
    if a.only and (i + 1) not in a.only:
        continue
    video = int((a.mb * 1e6 * 8 - audio * d) / d * 0.985)          # a little is the container's
    vf = f"scale=-2:{a.height}:flags=lanczos,hqdn3d=1.2:1.0:3:2.5"   # the grain of the master costs more bits than a part this small has
    fade = f"afade=t=in:st=0:d=0.03,afade=t=out:st={d - 0.03:.3f}:d=0.03"
    base = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t0:.4f}", "-t", f"{d:.4f}", "-i", a.master, "-vf", vf]
    if a.codec == "hevc":
        enc = ["-c:v", "libx265", "-preset", "slow", "-b:v", str(video), "-tag:v", "hvc1"]
        p1 = enc + ["-x265-params", f"pass=1:stats={p}.log:log-level=error"]
        p2 = enc + ["-x265-params", f"pass=2:stats={p}.log:log-level=error"]
    else:
        enc = ["-c:v", "libx264", "-preset", "slower", "-profile:v", "high", "-b:v", str(video), "-passlogfile", f"{p}.log"]
        p1, p2 = enc + ["-pass", "1"], enc + ["-pass", "2"]
    col = ["-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    subprocess.run(base + p1 + col + ["-an", "-f", "null", "/dev/null"], check=True)
    subprocess.run(base + ["-af", fade] + p2 + col + ["-c:a", "aac", "-b:a", str(audio), "-ac", "2", "-movflags", "+faststart", str(p)], check=True)
    for q in out.glob(name + ".log*"):
        q.unlink()
    size = p.stat().st_size
    manifest[-1]["bytes"] = size
    print(f"part {i + 1:2d}  {t0:7.2f} -> {t1:7.2f}  {d:5.1f} s  video {video / 1000:.0f} kbit/s  {size / 1e6:.2f} MB", flush=True)
    if size > 6.0e6:
        print("   over 6 MB", flush=True)
(out / "parts.json").write_text(json.dumps(manifest, indent=1))
