"""Typography: bilingual subtitles, caption cards, glosses, title and credits.

Everything is rendered with Pillow into RGBA layers which the edit lays over
the picture with fades.  Fonts (all SIL OFL) live in <models>/fonts; run
``python -m studio.fetch fonts`` to download them.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import models_dir

W, H = 1920, 1080
IVORY = (250, 246, 236)
PAPER = (233, 225, 206)
GOLD = (206, 172, 110)
SEAL = (168, 36, 30)

FONTS = {
    "zh": "NotoSerifSC-Regular.ttf",
    "zh_b": "NotoSerifSC-Bold.ttf",
    "brush": "MaShanZheng-Regular.ttf",
    "en": "EBGaramond-Regular.ttf",
    "en_m": "EBGaramond-Medium.ttf",
    "en_i": "EBGaramond-Italic.ttf",
    "caps": "CormorantGaramond-Medium.ttf",
}


@lru_cache(maxsize=None)
def font(kind, size):
    return ImageFont.truetype(str(models_dir() / "fonts" / FONTS[kind]), size)


def _nice(text):
    return text.replace("'", "’").replace(" -- ", " — ")


def text_width(text, fnt, tracking=0):
    return int(sum(fnt.getlength(c) + tracking for c in text) - tracking) if text else 0


def line(text, kind, size, color=IVORY, tracking=0, max_width=None):
    """One line of text -> (RGBA PIL image with transparent background, tight to the line box)."""
    text = _nice(text)
    fnt = font(kind, size)
    w = text_width(text, fnt, tracking)
    if max_width and w > max_width:  # shrink to fit
        size = int(size * max_width / w)
        fnt = font(kind, size)
        w = text_width(text, fnt, tracking)
    asc, desc = fnt.getmetrics()
    img = Image.new("L", (w + 8, asc + desc + 8), 0)
    d = ImageDraw.Draw(img)
    x = 4.0
    for c in text:
        d.text((x, 4), c, font=fnt, fill=255)
        x += fnt.getlength(c) + tracking
    out = Image.new("RGBA", img.size, color + (0,))
    out.putalpha(img)
    return out


def stack(lines, gap=10, align="center"):
    """Stack line images vertically -> one RGBA image."""
    w = max(l.width for l in lines)
    h = sum(l.height for l in lines) + gap * (len(lines) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = 0
    for l in lines:
        x = {"center": (w - l.width) // 2, "left": 0, "right": w - l.width}[align]
        out.alpha_composite(l, (x, y))
        y += l.height + gap
    return out


def backed(img, shadow=0.8, blur=7, outline=0.6, pad=28, scrim=0.34):
    """Add a soft shadow, a thin dark edge and a faint dark haze so the text reads on any picture."""
    w, h = img.size
    canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", canvas.size, 0)
    a.paste(img.getchannel("A"), (pad, pad))
    sh = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, int(v * 1.8 * shadow)))
    ol = a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: int(v * outline))
    # the haze follows the shape of the lines rather than drawing a box
    hz = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(pad * 0.42)).point(lambda v: min(255, int(v * 2.6 * scrim)))
    dark = Image.new("RGBA", canvas.size, (8, 6, 4, 0))
    dark.putalpha(Image.fromarray(np.maximum(np.maximum(np.asarray(sh), np.asarray(ol)), np.asarray(hz))))
    canvas.alpha_composite(dark, (0, 2))
    canvas.alpha_composite(img, (pad, pad))
    return canvas


def layer(img, x, y):
    """PIL RGBA -> dict ready for blending (clipped to the frame)."""
    x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + img.width), min(H, y + img.height)
    arr = np.asarray(img.crop((x0 - x, y0 - y, x1 - x, y1 - y)), np.float32)
    return dict(x=x0, y=y0, rgb=arr[..., :3].copy(), a=(arr[..., 3:4] / 255.0).copy())


def blend(frame, lay, alpha=1.0):
    """Lay a layer over an RGB uint8 frame, in place."""
    if alpha <= 0.003:
        return
    h, w = lay["a"].shape[:2]
    roi = frame[lay["y"]:lay["y"] + h, lay["x"]:lay["x"] + w]
    a = lay["a"] * alpha
    roi[:] = (roi * (1 - a) + lay["rgb"] * a + 0.5).astype(np.uint8)


# ------------------------------------------------------------ the pieces
def subtitle(zh, en, top=False):
    """A line of the poem (or dialogue) with its translation, bottom centre (top centre where the shot's action is at
    the bottom of the frame)."""
    rows = [line(zh, "zh_b", 56, IVORY, tracking=8, max_width=1640)]
    if en:
        rows.append(line(en, "en_i", 38, PAPER, tracking=0.6, max_width=1700))
    img = backed(stack(rows, gap=6), scrim=0.46)
    return layer(img, (W - img.width) // 2, 58 - 28 if top else H - 58 - img.height + 28)


def card(zh, en):
    """A caption that sets time and place, lower centre, a little larger than a subtitle."""
    z = line(zh, "zh", 52, IVORY, tracking=14, max_width=1640)
    e = line(en, "en_m", 35, PAPER, tracking=2.0, max_width=1640)
    rule = Image.new("RGBA", (150, 2), GOLD + (230,))
    img = backed(stack([z, rule, e], gap=14))
    return layer(img, (W - img.width) // 2, H - 70 - img.height + 28)


def slate(zh, en):
    """A card on black between two scenes ("两年后　东鲁"): the card's lines, larger, in the middle of the frame, so it
    reads as a card and not as a stray subtitle."""
    z = line(zh, "zh", 64, IVORY, tracking=18, max_width=1640)
    e = line(en, "en_m", 38, PAPER, tracking=2.4, max_width=1640)
    rule = Image.new("RGBA", (180, 2), GOLD + (230,))
    img = stack([z, rule, e], gap=18)
    return layer(img, (W - img.width) // 2, (H - img.height) // 2)


def gloss(zh, en):
    """A classroom note on a classical term, top left."""
    zrows = [line(t, "zh", 33, IVORY, tracking=3) for t in zh.split("　")]
    erows = [line(t, "en_i", 27, PAPER, tracking=0.4) for t in en.split(" · ")]
    body = stack(zrows + erows, gap=4, align="left")
    img = Image.new("RGBA", (body.width + 26, body.height), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((0, 8, 3, body.height - 8), fill=GOLD + (235,))
    img.alpha_composite(body, (26, 0))
    img = backed(img, shadow=0.8, blur=6, scrim=0.5)
    return layer(img, 96 - 28, 84 - 28)


def act_header(zh, en):
    """Chapter marker, top right."""
    z = line(zh, "zh", 38, IVORY, tracking=10)
    e = line(en, "caps", 27, PAPER, tracking=3.5)
    # a darker haze than a subtitle's: the chapter mark often lands on bright sky or busy branches
    img = backed(stack([z, e], gap=6, align="right"), shadow=0.9, blur=6, scrim=0.62)
    return layer(img, W - 96 - img.width + 28, 80 - 28)


def seal(text, size=58):
    """A red name seal with the characters stacked vertically."""
    fnt = font("zh_b", size)
    pad = 14
    w, h = size + 2 * pad, len(text) * (size + 4) + 2 * pad - 4
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=10, fill=SEAL + (235,))
    for i, c in enumerate(text):
        d.text((w / 2, pad + i * (size + 4) + size / 2), c, font=fnt, fill=IVORY + (245,), anchor="mm")
    # worn edges, like a real stamp
    rng = np.random.default_rng(3)
    arr = np.asarray(img).copy()
    wear = (rng.random((h, w)) > 0.035).astype(np.float32)
    wear = np.asarray(Image.fromarray((wear * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255
    arr[..., 3] = (arr[..., 3] * np.clip(wear * 1.15, 0, 1)).astype(np.uint8)
    return Image.fromarray(arr)


def title_layers(film):
    """Main title: brush calligraphy, seal, English title.  -> [(layer, t_in, name)]"""
    t = line(film.TITLE_ZH, "brush", 196, IVORY, tracking=18)
    glow = Image.new("RGBA", (t.width + 160, t.height + 160), (0, 0, 0, 0))
    a = Image.new("L", glow.size, 0)
    a.paste(t.getchannel("A"), (80, 80))
    halo = Image.new("RGBA", glow.size, (10, 14, 24, 0))
    halo.putalpha(a.filter(ImageFilter.GaussianBlur(22)).point(lambda v: min(255, int(v * 1.5))))
    glow.alpha_composite(halo)
    glow.alpha_composite(t, (80, 80))
    x = (W - glow.width) // 2 - 40
    y = 300
    s = seal(film.AUTHOR_ZH)
    en = line(film.TITLE_EN.upper(), "caps", 46, IVORY, tracking=15)
    sub = line(f"{film.SUBTITLE_EN}  ·  {film.AUTHOR_EN}", "en_i", 34, PAPER, tracking=1.5)
    rule = Image.new("RGBA", (220, 2), GOLD + (230,))
    en_img = backed(stack([en, rule, sub], gap=18), shadow=0.65)
    return [
        (layer(glow, x, y), 0.0, "title"),
        (layer(s, x + glow.width - 70, y + glow.height - 150), 1.6, "seal"),
        (layer(en_img, (W - en_img.width) // 2, 640), 2.2, "en"),
    ]


def poem_page(film):
    """The whole poem, set in two columns, for the end of the film, under its title and a byline:
    film.CREDITS["poem_by"] where the film gives one, else "唐 · <AUTHOR_ZH>"."""
    rows = ["".join(p[1] for p in parts) for _, parts in film.POEM]
    half = (len(rows) + 1) // 2
    cols = [stack([line(r, "zh", 31, IVORY, tracking=4) for r in rows[i:i + half]], gap=14, align="left") for i in (0, half)]
    gapx = 110
    body = Image.new("RGBA", (cols[0].width + gapx + cols[1].width, max(c.height for c in cols)), (0, 0, 0, 0))
    body.alpha_composite(cols[0], (0, 0))
    body.alpha_composite(cols[1], (cols[0].width + gapx, 0))
    head = line(film.TITLE_ZH, "brush", 78, IVORY, tracking=10)
    by = line((getattr(film, "CREDITS", None) or {}).get("poem_by") or "唐 · " + film.AUTHOR_ZH, "zh", 30, GOLD,
              tracking=10)
    img = stack([head, by, Image.new("RGBA", (10, 18), (0, 0, 0, 0)), body], gap=16)
    return layer(img, (W - img.width) // 2, (H - img.height) // 2)


def credit_page(rows, note=None):
    """Role / name pairs, centred on a common axis."""
    lines_ = []
    for role_zh, role_en, name in rows:
        l = line(f"{role_zh}  {role_en}", "zh", 27, GOLD, tracking=3)
        r = line(name, "zh", 31, IVORY, tracking=2)
        lines_.append((l, r))
    lw = max(l.width for l, _ in lines_)
    rw = max(r.width for _, r in lines_)
    gap, rowh = 46, 62
    n = stack([line(note[0], "zh", 27, PAPER, tracking=4), line(note[1], "en_i", 26, PAPER, tracking=0.6)], gap=6) if note else None
    img = Image.new("RGBA", (max(lw + gap + rw, n.width if n else 0), rowh * len(lines_) + (44 + n.height if n else 0)), (0, 0, 0, 0))
    x0 = (img.width - (lw + gap + rw)) // 2
    for i, (l, r) in enumerate(lines_):
        img.alpha_composite(l, (x0 + lw - l.width, i * rowh + 4))
        img.alpha_composite(r, (x0 + lw + gap, i * rowh))
    if n:
        img.alpha_composite(n, ((img.width - n.width) // 2, rowh * len(lines_) + 44))
    return layer(img, (W - img.width) // 2, (H - img.height) // 2)


def end_mark():
    img = line("终", "brush", 120, IVORY)
    return layer(img, (W - img.width) // 2, (H - img.height) // 2 - 10)


def sample(film, out):
    """Write a contact sheet of every kind of title over mid-grey, to eyeball the typography."""
    frames = []
    def base(v=70):
        f = np.full((H, W, 3), v, np.uint8)
        f[:, W // 2:] = 200
        return f
    f = base(); p = film.poem_parts()["22a"]; blend(f, subtitle(p["zh"], p["en"])); blend(f, gloss(*film.GLOSS["wuyue"])); blend(f, act_header(film.ACTS[3][1], film.ACTS[3][2])); frames.append(f)
    f = base(); s = [s for s in film.all_shots() if s.get("card")][0]; blend(f, card(*s["card"])); frames.append(f)
    f = base(30); [blend(f, l) for l, _, _ in title_layers(film)]; frames.append(f)
    f = base(0); f[:] = 0; blend(f, poem_page(film)); frames.append(f)
    Image.fromarray(np.concatenate([np.concatenate(frames[:2], 1), np.concatenate(frames[2:], 1)], 0)).resize((1920, 1080), Image.LANCZOS).save(out, quality=90)
