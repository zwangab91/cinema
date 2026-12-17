"""Replace files in a backup folder that are byte-identical to the live folder's file at the same path with hard links.
Both paths keep the same bytes; media files are never rewritten in place (the journal only adds), so the link is safe.
    python3 dedup_link.py BACKUP LIVE [--dry-run]"""
import hashlib, os, sys
from pathlib import Path
bk, live = Path(sys.argv[1]), Path(sys.argv[2]); dry = "--dry-run" in sys.argv
MEDIA = {".mp4", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".flac", ".bin", ".m4a"}
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
saved = n = 0
for p in bk.rglob("*"):
    if not p.is_file() or p.is_symlink() or p.suffix.lower() not in MEDIA: continue
    q = live / p.relative_to(bk)
    if not q.is_file(): continue
    a, b = p.stat(), q.stat()
    if a.st_ino == b.st_ino or a.st_size != b.st_size: continue
    if sha(p) != sha(q): continue
    n += 1; saved += a.st_size
    if not dry:
        tmp = p.with_name(p.name + ".lnk")
        os.link(q, tmp); os.replace(tmp, p)
print(f"{'would link' if dry else 'linked'} {n} files, {saved / 2**20:.0f} MiB")
