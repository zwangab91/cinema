"""clipsheet.py out.jpg width clip.mp4 ... — one row per clip: frames at 8 %, 50 % and 92 % of its length."""
import subprocess, sys, json, io
from PIL import Image, ImageDraw
out, w = sys.argv[1], int(sys.argv[2]); clips = sys.argv[3:]
h = w * 9 // 16
sheet = Image.new("RGB", (3 * w, len(clips) * h), "black"); d = ImageDraw.Draw(sheet)
for r, c in enumerate(clips):
    dur = float(subprocess.run(["ffprobe", "-v", "0", "-show_entries", "format=duration", "-of", "csv=p=0", c], capture_output=True, text=True).stdout or 0)
    for k, f in enumerate((0.08, 0.5, 0.92)):
        png = subprocess.run(["ffmpeg", "-v", "0", "-ss", f"{dur * f:.2f}", "-i", c, "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        if png:
            sheet.paste(Image.open(io.BytesIO(png)).convert("RGB"), (k * w, r * h))
    name = c.rsplit("/", 1)[-1].rsplit(".", 1)[0] + f"  {dur:.1f}s"
    d.rectangle([0, r * h, 14 + 8 * len(name), r * h + 20], fill="black"); d.text((5, r * h + 4), name, fill="white")
sheet.save(out, quality=86)
