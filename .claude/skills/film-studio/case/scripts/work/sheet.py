import sys
from PIL import Image, ImageDraw
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); files = sys.argv[4:]
h = w * 9 // 16
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * h), "black")
d = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS)
    x, y = (i % cols) * w, (i // cols) * h
    sheet.paste(im, (x, y))
    name = f.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    d.rectangle([x, y, x + 12 + 9 * len(name), y + 20], fill="black"); d.text((x + 5, y + 4), name, fill="white")
sheet.save(out, quality=88)
