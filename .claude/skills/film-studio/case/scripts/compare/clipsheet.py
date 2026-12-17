"""Contact sheets of a folder's Omni clips: for each shot its first, middle and last frame, in film order.
usage: clipsheet.py <model> -> compare/full/_check/<model>_clips_<n>.jpg"""
import json, subprocess, sys, os
from PIL import Image, ImageDraw
S = "/tmp/claude-0/s/793216429093/scratchpad/compare"
m = sys.argv[1]
t = json.load(open(f"{S}/full/timeline_bothvoices.json"))
ids = [s["id"] for s in t["shots"]]
W, H = 320, 180
rows = []
for sid in ids:
    f = f"{S}/full/{m}/tianmu/clips/{sid}.mp4"
    if not os.path.exists(f):
        continue
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode())
    cells = []
    for at in (0.05, dur / 2, max(0.0, dur - 0.15)):
        out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-i", f, "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        from io import BytesIO
        cells.append(Image.open(BytesIO(out)).convert("RGB"))
    rows.append((sid, dur, cells))
per = 12
for k in range(0, len(rows), per):
    chunk = rows[k:k + per]
    sheet = Image.new("RGB", (W * 3 * 2 + 10, (H + 4) * ((len(chunk) + 1) // 2)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (sid, dur, cells) in enumerate(chunk):
        x0 = (i % 2) * (W * 3 + 10); y0 = (i // 2) * (H + 4)
        for j, c in enumerate(cells):
            sheet.paste(c, (x0 + j * W, y0))
        d.rectangle([x0, y0, x0 + 110, y0 + 16], fill=(0, 0, 0)); d.text((x0 + 3, y0 + 2), f"{sid} {dur:.1f}s", fill=(255, 255, 0))
    p = f"{S}/full/_check/{m}_clips_{k // per + 1}.jpg"
    sheet.save(p, quality=80)
    print(p)
