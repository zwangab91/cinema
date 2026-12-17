"""Key-frame sheets for the model comparison.

    sheets.py set <name>      one sheet of a set's eight key frames
    sheets.py grid            every set that has frames, side by side: one row per frame, one column per model
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

S = Path("/tmp/claude-0/s/793216429093/scratchpad")
SETS = S / "compare" / "sets"
OUT = S / "compare" / "out"
FRAMES = ["D02", "D03", "D03b", "D04", "D05", "D06", "D06b", "D07"]
WHAT = {"D02": "celestial palaces", "D03": "Li Bai, close", "D03b": "Li Bai, second pose", "D04": "lords of the clouds",
        "D05": "the procession", "D06": "tiger at the zither", "D06b": "tiger, paw raised", "D07": "phoenix chariot"}
LABEL = {"klein": "FLUX.2 klein 4B (current)", "nb3": "Nano Banana 3", "gpt26": "GPT Image 2.6", "flux31": "FLUX 3.1"}
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
PLAIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG, INK, DIM = (16, 16, 18), (236, 236, 232), (150, 150, 146)


def tile(path: Path, w: int, h: int) -> Image.Image:
    if not path.exists():
        im = Image.new("RGB", (w, h), (40, 40, 44))
        ImageDraw.Draw(im).text((w // 2, h // 2), "not made", font=ImageFont.truetype(PLAIN, 20), fill=DIM, anchor="mm")
        return im
    im = Image.open(path).convert("RGB")
    k = max(w / im.width, h / im.height)            # fill the tile, cut from the middle
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def native(path: Path) -> str:
    return "{}×{}".format(*Image.open(path).size) if path.exists() else ""


def one(name: str) -> Path:
    w, h, pad, head, cap = 640, 360, 12, 84, 34
    cols, rows = 4, 2
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, head + rows * (h + cap) + (rows + 1) * pad), BG)
    d = ImageDraw.Draw(sheet)
    d.text((pad, 18), f"Key frames: {LABEL[name]}", font=ImageFont.truetype(BOLD, 34), fill=INK)
    size = native(SETS / name / "tianmu" / "stills" / "D02.png")
    d.text((pad, 60), f"Shots D02 to D07 of the test minute · as delivered by the model{', ' + size if size else ''}",
           font=ImageFont.truetype(PLAIN, 16), fill=DIM)
    for i, f in enumerate(FRAMES):
        x = pad + (i % cols) * (w + pad)
        y = head + pad + (i // cols) * (h + cap + pad)
        sheet.paste(tile(SETS / name / "tianmu" / "stills" / f"{f}.png", w, h), (x, y))
        d.text((x, y + h + 7), f"{f}  {WHAT[f]}", font=ImageFont.truetype(PLAIN, 18), fill=INK)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"keyframes_{name}.jpg"
    sheet.save(out, quality=90)
    return out


def grid() -> Path:
    names = [n for n in LABEL if (SETS / n / "tianmu" / "stills" / "D02.png").exists()]
    w, h, pad, head, side = 480, 270, 8, 64, 150
    sheet = Image.new("RGB", (side + len(names) * (w + pad) + pad, head + len(FRAMES) * (h + pad) + pad), BG)
    d = ImageDraw.Draw(sheet)
    for j, n in enumerate(names):
        d.text((side + pad + j * (w + pad) + w // 2, head // 2), LABEL[n], font=ImageFont.truetype(BOLD, 22), fill=INK, anchor="mm")
    for i, f in enumerate(FRAMES):
        y = head + i * (h + pad)
        d.text((pad + 4, y + h // 2 - 14), f, font=ImageFont.truetype(BOLD, 24), fill=INK, anchor="lm")
        d.text((pad + 4, y + h // 2 + 14), WHAT[f], font=ImageFont.truetype(PLAIN, 13), fill=DIM, anchor="lm")
        for j, n in enumerate(names):
            sheet.paste(tile(SETS / n / "tianmu" / "stills" / f"{f}.png", w, h), (side + pad + j * (w + pad), y))
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "keyframes_all_models.jpg"
    sheet.save(out, quality=90)
    return out


if __name__ == "__main__":
    print(one(sys.argv[2]) if sys.argv[1] == "set" else grid())
