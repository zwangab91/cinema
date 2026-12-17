"""Compare the new master with the first one: the stream facts, the sound, and frame by frame where the picture differs."""
import json, subprocess, sys, hashlib, re
from pathlib import Path
wd = Path("/tmp/claude-0/s/793216429093/scratchpad/work/tianmu")
a, b = str(wd / "out/tianmu_v1.mp4"), str(wd / "out/tianmu.mp4")
def probe(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-show_format", "-of", "json", p], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    au = next(s for s in j["streams"] if s["codec_type"] == "audio")
    return dict(size=int(j["format"]["size"]), dur=float(j["format"]["duration"]), frames=int(v["nb_read_packets"]), wh=(v["width"], v["height"]), fps=v["r_frame_rate"],
                pix=v["pix_fmt"], prim=v.get("color_primaries"), trc=v.get("color_transfer"), mat=v.get("color_space"), rng=v.get("color_range"),
                acodec=au["codec_name"], sr=au["sample_rate"], ch=au["channels"], apackets=int(au["nb_read_packets"]))
pa, pb = probe(a), probe(b)
print("first master:", pa)
print("new master:  ", pb)
def audio_md5(p):
    h = hashlib.md5()
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-i", p, "-vn", "-f", "s16le", "-"], stdout=subprocess.PIPE)
    n = 0
    while True:
        buf = pr.stdout.read(1 << 20)
        if not buf:
            break
        h.update(buf); n += len(buf)
    return h.hexdigest(), n
ma, mb = audio_md5(a), audio_md5(b)
print("sound, decoded: first", ma, " new", mb, " identical:", ma == mb)
stats = wd / "out/psnr_v1_v2.log"
subprocess.run(["ffmpeg", "-v", "error", "-i", b, "-i", a, "-lavfi", f"[0:v][1:v]psnr=stats_file={stats}", "-an", "-f", "null", "-"], check=True)
tl = json.loads((wd / "timeline.json").read_text())
fps = tl["fps"]
ps = []
for line in stats.read_text().splitlines():
    m = re.search(r"n:(\d+).*psnr_avg:(\S+)", line)
    ps.append(float("inf") if m.group(2) == "inf" else float(m.group(2)))
print("frames compared:", len(ps))
changed = {"P03", "P08", "D03", "D09", "E01", "F05"}
worst_same, rows = float("inf"), []
for s in tl["shots"]:
    i0, i1 = int(round(s["start"] * fps)), int(round((s["start"] + s["dur"]) * fps))
    seg = ps[i0:i1]
    lo = min(seg)
    rows.append((s["id"], lo, sum(1 for v in seg if v < 60)))
    if s["id"] not in changed:
        worst_same = min(worst_same, lo)
end = int(round((tl["shots"][-1]["start"] + tl["shots"][-1]["dur"]) * fps))
print("shots meant to change:", [(i, round(lo, 1), n) for i, lo, n in rows if i in changed])
print("other shots with any frame under 60 dB:", [(i, round(lo, 1), n) for i, lo, n in rows if i not in changed and n])
print("lowest PSNR in a shot not meant to change: %.1f dB" % worst_same)
tail = ps[end:]
print("after the last shot (%d frames): lowest %.1f dB, frames under 60 dB: %d" % (len(tail), min(tail) if tail else float("nan"), sum(1 for v in tail if v < 60)))
