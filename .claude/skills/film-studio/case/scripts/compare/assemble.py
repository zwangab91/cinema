"""Put the comparison's pieces together.

    assemble.py audio <name> <mix.wav>       cut the test minute out of a full-film mix -> out/audio_<name>.wav
    assemble.py variant <set> <anim> [audio] a set's rendered minute with a sound track -> out/<set>_<anim>.mp4
    assemble.py row <set>                    one frame set, its three animations side by side
    assemble.py grid                         every picture there is, frame sets down, animations across
"""
import subprocess, sys
from pathlib import Path

S = Path("/tmp/claude-0/s/793216429093/scratchpad")
SETS, OUT = S / "compare" / "sets", S / "compare" / "out"
T0, T1 = 413.0, 473.083
SETL = {"klein": "FLUX.2 klein 4B (current)", "nb3": "Nano Banana 3", "gpt26": "GPT Image 2.6", "flux31": "FLUX 3.1"}
ANIML = {"local": "Studio 2.5D (current)", "omni": "Gemini Omni 1.2 Flash", "seedance": "Seedance 2.5"}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, cmd)], check=True)


def audio(name, mix):
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"audio_{name}.wav"
    run(["-ss", f"{T0:.3f}", "-t", f"{T1 - T0:.3f}", "-i", mix, "-c:a", "pcm_s24le", out])
    return out


def picture(s, a):
    """A paid pass renders in its own folder sets/<set>_<anim>; the set's own folder holds the rest."""
    own = SETS / f"{s}_{a}" / "tianmu" / "out" / f"{s}_{a}.mp4"
    return own if own.exists() else SETS / s / "tianmu" / "out" / f"{s}_{a}.mp4"


def variant(s, a, sound="baseline"):
    out = OUT / (f"{s}_{a}.mp4" if sound == "baseline" else f"{s}_{a}__{sound}.mp4")
    run(["-i", picture(s, a), "-i", OUT / f"audio_{sound}.wav", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out])
    return out


def label(text, size):
    text = text.replace(":", r"\:").replace("'", "")
    return (f"drawtext=fontfile={FONT}:text='{text}':fontsize={size}:fontcolor=white:borderw=2:bordercolor=black@0.7:"
            f"x=18:y=14")


def stack(cells, cols, tile, out, sound="baseline"):
    """cells: [(file, label)] row by row. Missing files are left black."""
    w, h = tile
    ins, parts = [], []
    for k, (f, text) in enumerate(cells):
        if Path(f).exists():
            ins += ["-i", f]
        else:
            ins += ["-f", "lavfi", "-t", f"{T1 - T0:.3f}", "-i", f"color=c=0x202024:s={w}x{h}:r=24"]
            text += " (not made)"
        parts.append(f"[{k}:v]scale={w}:{h}:flags=lanczos,setsar=1,{label(text, max(16, h // 22))}[v{k}]")
    lay = "|".join(f"{(k % cols) * w}_{(k // cols) * h}" for k in range(len(cells)))
    parts.append("".join(f"[v{k}]" for k in range(len(cells))) + f"xstack=inputs={len(cells)}:layout={lay}[v]")
    n = len(cells)
    run([*ins, "-i", OUT / f"audio_{sound}.wav", "-filter_complex", ";".join(parts), "-map", "[v]", "-map", f"{n}:a:0",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24", "-c:a", "aac", "-b:a", "256k",
         "-shortest", "-movflags", "+faststart", out])
    return out


def anim_quad(a):
    """The four frame sets under one animation route, 2 x 2 at 1080p."""
    cells = [(picture(s, a), f"{SETL[s]} + {ANIML[a]}") for s in SETL]
    return stack(cells, 2, (960, 540), OUT / f"side_by_side_{a}_4sets.mp4")


def row(s):
    cells = [(picture(s, a), f"{SETL[s]} + {ANIML[a]}") for a in ANIML]
    return stack(cells, 3, (1280, 720), OUT / f"side_by_side_{s}.mp4")


def grid():
    cells = [(picture(s, a), f"{SETL[s]} + {ANIML[a]}") for s in SETL for a in ANIML]
    return stack(cells, 3, (1280, 720), OUT / "side_by_side_all.mp4")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    print({"audio": audio, "variant": variant, "row": row, "grid": grid, "quad": anim_quad}[cmd](*args))
