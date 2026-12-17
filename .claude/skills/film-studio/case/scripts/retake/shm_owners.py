import os, sys, collections
root = "/dev/shm"
ino = {}
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try: st = os.lstat(p)
        except OSError: continue
        if not os.path.isfile(p) or os.path.islink(p): continue
        rel = os.path.relpath(p, root).split(os.sep)
        key = "/".join(rel[:3]) if rel[0] == "rt" and len(rel) > 3 else "/".join(rel[:2]) if len(rel) > 2 else rel[0]
        e = ino.setdefault((st.st_dev, st.st_ino), [st.st_size, set()])
        e[1].add(key)
excl = collections.Counter(); shared = collections.Counter()
for size, owners in ino.values():
    if len(owners) == 1: excl[next(iter(owners))] += size
    else:
        for o in owners: shared[o] += size
print("total unique MB", sum(s for s, _ in ino.values()) // 2**20)
for k, v in excl.most_common(25): print(f"{v/2**20:8.0f} MB only  {k}   (+{shared[k]/2**20:.0f} MB shared)")
