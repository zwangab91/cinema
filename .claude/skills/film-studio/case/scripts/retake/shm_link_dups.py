"""Replace byte-identical copies with hard links to one archival inode (lossless; frees RAM-disk memory).
Canonical inode: a file in work/tianmu/clips/old or journal/media (never rewritten), else work/tianmu/clips (replaced
only by rename). Groups touching score/voice/stills/mix/out or read-only folders are skipped."""
import json, os, hashlib, sys, time
g = json.load(open("/dev/shm/rt/fs/r7_fix/dups_scan.json"))
log = open("/dev/shm/rt/fs/r7_fix/logs/freed_ram_r7.log", "a")
RISKY = ("/work/tianmu/score/", "/work/tianmu/voice/", "/work/tianmu/stills/", "/work/tianmu/mix/", "/work/tianmu/out/")
def sha(p):
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): d.update(b)
    return d.hexdigest()
freed = 0
log.write(f"\n{time.strftime('%H:%M:%S')} link duplicates (lossless): canonical = archival inode\n")
for x in g:
    fs = [f for f in x["files"] if os.path.exists(f)]
    if any(r in f for f in fs for r in RISKY) or any(f.startswith(("/dev/shm/audit", "/dev/shm/models_moved")) for f in fs):
        continue
    canon = next((f for f in fs if "/work/tianmu/clips/old/" in f or "/work/tianmu/journal/media/" in f), None) \
        or next((f for f in fs if "/work/tianmu/clips/" in f), None)
    if not canon: continue
    ci = os.stat(canon).st_ino
    if sha(canon) != x["sha"]: print("changed, skip", canon); continue
    done_inos = {ci}
    for f in fs:
        st = os.stat(f)
        if st.st_ino == ci: continue
        if sha(f) != x["sha"]: print("changed, skip", f); continue
        tmp = f + ".linktmp"
        os.link(canon, tmp); os.replace(tmp, f)
        if st.st_ino not in done_inos and st.st_nlink == 1: freed += st.st_size
        elif st.st_ino not in done_inos:
            # other links to the old inode may remain; counted once all of them are relinked
            freed += st.st_size if all(os.stat(o).st_ino == ci for o in fs if os.path.exists(o)) else 0
        done_inos.add(st.st_ino)
        log.write(f"  linked {f} -> {canon} ({st.st_size} B)\n")
log.write(f"  approx freed {freed/2**20:.0f} MB\n"); log.close()
print("approx freed MB", round(freed / 2**20))
