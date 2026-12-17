"""Twelve evenly spaced frames of a clip's used part on one sheet (4 x 3, 448 px wide each), labelled with frame and time.

    python3 overview.py <out_dir> <clip.mp4> [<clip.mp4> ...] [--used N]
"""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

out = Path(sys.argv[1])
for clip in sys.argv[2:]:
    clip = Path(clip)
    n = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                                     "stream=nb_read_packets", "-of", "csv=p=0", str(clip)]).decode().strip().strip(","))
    W, H = 448, 252
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    idx = np.linspace(0, len(fr) - 1, 12).round().astype(int)
    sheet = Image.new("RGB", (4 * W, 3 * H))
    d = ImageDraw.Draw(sheet)
    for k, i in enumerate(idx):
        x, y = (k % 4) * W, (k // 4) * H
        sheet.paste(Image.fromarray(fr[i]), (x, y))
        d.rectangle([x, y, x + 110, y + 18], fill=(0, 0, 0))
        d.text((x + 4, y + 3), f"{clip.stem} f{i} {i/24:.2f}s", fill=(255, 255, 0))
    sheet.save(out / f"{clip.stem}.jpg", quality=82)
    print(out / f"{clip.stem}.jpg", len(fr))
