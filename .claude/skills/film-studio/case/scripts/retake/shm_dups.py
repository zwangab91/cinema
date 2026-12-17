"""Find files under the given roots with the same bytes but separate inodes (so each copy costs RAM)."""
import os, sys, hashlib, collections, json
roots = sys.argv[1:]
by_size = collections.defaultdict(list)
for r in roots:
    for dp, dn, fn in os.walk(r):
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.islink(p): continue
            st = os.lstat(p)
            if st.st_size >= 1 << 20: by_size[st.st_size].append((p, st.st_ino))
groups = []
for size, items in by_size.items():
    if len({i for _, i in items}) < 2: continue
    h = collections.defaultdict(list)
    for p, i in items:
        d = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 22), b""): d.update(b)
        h[d.hexdigest()].append((p, i))
    for digest, its in h.items():
        inos = {i for _, i in its}
        if len(inos) > 1: groups.append(dict(size=size, sha=digest, files=[p for p, _ in its], extra_mb=round(size*(len(inos)-1)/2**20, 1)))
groups.sort(key=lambda g: -g["extra_mb"])
print("reclaimable MB", round(sum(g["extra_mb"] for g in groups)))
json.dump(groups, open(os.environ.get("OUT", "/dev/null"), "w"), indent=1)
for g in groups[:15]: print(g["extra_mb"], g["files"][:3])
