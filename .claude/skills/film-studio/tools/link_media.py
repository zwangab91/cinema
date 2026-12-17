"""Put a markdown link line under every media request whose files exist, so an agent reading the markdown can open
the pictures and clips (after `studio.store pull` brings media/ back). Idempotent: an old link line is replaced.

A link line ends with the marker <!-- media-links -->; make_html.py drops these lines because it shows the figure.
Usage: python3 link_media.py SKILL_DIR
"""
import json, pathlib, re, sys

SKILL = pathlib.Path(sys.argv[1])
GEN = SKILL / "media/gen"
LABELS = json.loads((GEN / "labels.json").read_text()) if (GEN / "labels.json").exists() else {}
REQ = re.compile(r"(?m)^(<!--\s*media:(.*?)-->)[ \t]*\n(?:.*<!-- media-links -->[ \t]*\n)?")
missing, linked = [], 0


def links(a, up):
    mid, kind = a.get("id", ""), a.get("kind")
    lab = LABELS.get(mid, {})
    if kind == "owner-picture":
        f = a.get("file", "")
        if (SKILL / "media/owner" / f).exists():
            return f"[the owner's picture {f.split('_')[0]}]({up}media/owner/{f})"
        return None
    if (GEN / f"{mid}.mp4").exists():
        return f"[clip]({up}media/gen/{mid}.mp4) · [still]({up}media/gen/{mid}.jpg)"
    if (GEN / f"{mid}-before.jpg").exists():
        b = lab.get("before", "before").replace("[", "(").replace("]", ")")
        c = lab.get("after", "after").replace("[", "(").replace("]", ")")
        return f"[{b}]({up}media/gen/{mid}-before.jpg) · [{c}]({up}media/gen/{mid}-after.jpg)"
    if (GEN / f"{mid}.jpg").exists():
        return f"[{lab.get('at', 'picture')}]({up}media/gen/{mid}.jpg)"
    return None


for md in sorted(SKILL.rglob("*.md")):
    rel = md.relative_to(SKILL)
    up = "../" * (len(rel.parts) - 1)
    text = md.read_text()

    def rep(m):
        global linked
        a = {k: v1 or v2 for k, v1, v2 in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(2))}
        line = links(a, up)
        if line is None:
            missing.append(f"{rel}: {a.get('id')}")
            return m.group(1) + "\n"
        linked += 1
        cap = a.get("caption", "")
        return f"{m.group(1)}\n*Media:* {line}{' — ' + cap if cap else ''} <!-- media-links -->\n"

    new = REQ.sub(rep, text)
    if new != text:
        md.write_text(new)
print(f"linked {linked}; without files {len(missing)}")
for x in missing:
    print("  no media:", x)
