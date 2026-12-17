"""Fetch what the media requests need from the cinema bucket and write sources.json for make_media.py.

Usage (from the repo root): PYTHONPATH=. python3 .claude/skills/film-studio/tools/fetch_sources.py SKILL_DIR CACHE_DIR
Sides are parsed by mediaspec.parse. For "film vN": the version's timeline and its cut. Versions 13 and 14 hold three
cuts each; the ACE-Step one is used (the owner watched that one, O119 point 12). v16's cut was not saved: a request for
it uses v17's cut (round 5 made no new clips) and the label says so. Other versions without a cut are reported, not
replaced. "proto vN": films/tianmu@N. "kf vN": key frames. "store://...": that file.
"""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import studio.store as S
from mediaspec import parse

SKILL, CACHE = map(pathlib.Path, sys.argv[1:3])
CACHE.mkdir(parents=True, exist_ok=True)
(CACHE / "obj").mkdir(exist_ok=True)
FILM = ("experiments", "tianmu_full_gpt-image-2.6")
FALLBACK = {16: 17}
st = S.open_store(log=lambda *a: None)
b = st.b

need = {}
for md in SKILL.rglob("*.md"):
    for m in re.finditer(r"(?m)^<!--\s*media:(.*?)-->\s*$", md.read_text()):
        a = {k: v1 or v2 for k, v1, v2 in re.findall(r'(\w+)=(?:"([^"]*)"|(\S+))', m.group(1))}
        if a.get("kind") == "owner-picture":
            continue
        for key in ("before", "after", "at"):
            if not a.get(key):
                continue
            try:
                d = parse(a[key], a.get("shot"))
            except ValueError as e:
                print(f"{a.get('id')}: {e}")
                continue
            need.setdefault(d["key"], {"d": d, "shots": set()})["shots"].update(d["shots"])

sources = json.loads((CACHE / "sources.json").read_text()) if (CACHE / "sources.json").exists() else {}
for k in ("v11", "v12"):            # earlier wrong fallbacks to v13
    sources.pop(k, None)


def get(entry, dest):
    dest = pathlib.Path(dest)
    if not dest.exists() or dest.stat().st_size != entry["bytes"]:
        print(f"downloading {entry['object'].split('/')[-1]} ({entry['bytes'] / 1e6:.1f} MB) -> {dest.name}", flush=True)
        b.download(entry["object"], str(dest), entry.get("generation"), size=entry["bytes"])
    return str(dest)


def cut_of(area, film, n):
    rec = st.record(area, film, n)
    if rec is None:
        return None, None
    pick = None
    for k, e in (rec.get("renders") or {}).items():
        if not k.endswith(".mp4"):
            continue
        if n in (13, 14) and film.startswith("tianmu_full"):
            if "ACE-Step" in k:
                pick = (k, e)
        elif k == "out/tianmu.mp4" or (k.startswith("out/") and "mix" not in k and pick is None):
            pick = (k, e)
    return rec, pick


for key, item in sorted(need.items()):
    d = item["d"]
    if d["src"] in ("cut", "proto"):
        if key in sources and pathlib.Path(sources[key].get("cut", "")).exists():
            continue
        area, film = FILM if d["src"] == "cut" else ("films", "tianmu")
        use = FALLBACK.get(d["n"], d["n"]) if d["src"] == "cut" else d["n"]
        rec, pick = cut_of(area, film, use)
        if pick is None:
            print(f"{key}: no cut saved")
            continue
        tag = f"{'p' if d['src'] == 'proto' else 'v'}{use}"
        tl = CACHE / f"{tag}.timeline.json"
        tl.write_text(rec["records"]["timeline.json"])
        sources[key] = {"cut": get(pick[1], CACHE / f"{tag}.mp4"), "timeline": str(tl), "version": use,
                        "src": d["src"]}
        if use != d["n"]:
            sources[key]["note"] = f"v{d['n']}'s cut was not saved; v{use} has the same clips"
    elif d["src"] == "kf":
        rec = st.record(*FILM, d["n"])
        folder = CACHE / f"kf{d['n']}"
        folder.mkdir(exist_ok=True)
        files = (rec or {}).get("files") or {}
        for shot in sorted(s for s in item["shots"] if s):
            e = files.get(f"media/stills/{shot}.png") or files.get(f"stills/{shot}.png")
            if not e:
                print(f"kf v{d['n']}: no media/stills/{shot}.png")
                continue
            get(e, folder / f"{shot}.png")
        sources[key] = {"dir": str(folder)}
    elif d["src"] == "object":
        if key in sources and pathlib.Path(sources[key]["file"]).exists():
            continue
        rec = st.record(d["area"], d["film"], d["n"])
        if rec is None:
            print(f"{key}: no such version")
            continue
        p, e = d["path"], None
        for table in ("files", "renders"):
            t = rec.get(table) or {}
            e = t.get(p) or t.get("media/" + p) or (t.get(p[len("media/"):]) if p.startswith("media/") else None)
            if e:
                break
        if not e:
            print(f"{key}: {p} is not in that version")
            continue
        name = re.sub(r"[^\w.-]+", "_", f"{d['film']}@{d['n']}_{p}")
        sources[key] = {"file": get(e, CACHE / "obj" / name)}

(CACHE / "sources.json").write_text(json.dumps(sources, indent=1))
print("sources:", ", ".join(sorted(sources)))
