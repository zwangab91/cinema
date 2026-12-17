"""Save the retake to the bucket: the film's next version and its working record.

usage: python3 retake_saves.py fake      rehearse both saves against tests/gcs_fake.py, pull each back and compare
       python3 retake_saves.py dry       read the real bucket, write nothing
       python3 retake_saves.py real      save
       python3 retake_saves.py verify    verify --download both versions
"""
import hashlib
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, "/home/user/cinema")
sys.path.insert(0, "/home/user/cinema/tests")
from studio import store as S  # noqa: E402

COMMIT = subprocess.run(["git", "-C", "/home/user/cinema", "rev-parse", "HEAD"], capture_output=True,
                        text=True).stdout.strip()
BY = "Claude Code (cloud session)"
SESSION = "session_01BLzc1Dx67TZZa4VXiKDJVm"
FILM_REF, FILM_N = "tianmu_full_gpt-image-2.6", 20
REVIEW_REF = "tianmu_retake_review"


def saves():
    common = ["--by", BY, "--commit", COMMIT, "--session", SESSION]
    return [
        (f"{FILM_REF}@{FILM_N}", ["save", f"experiments/{FILM_REF}", "--work", "/dev/shm/rt/work/tianmu",
                                  "--film-dir", "/dev/shm/rt/film/tianmu", "--keep-renders", "--what",
                                  "Version 20: version 19's cut and work unchanged, with the notes written after its save: the round 7 saves verified clean, and the decision on a longer storage token (HOURS=12 in scripts/setup_storage.sh); 16-17 Dec 2026",
                                  "--note", "notes/ROUNDS.md is the round-by-round log (round 7, its saves and the token question); notes/decisions.md has the decisions with the owner's words. out/tianmu.mp4 is the round 7 cut, the same file as version 19's (renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.10e3df04.mp4)",
                                  "--link", "https://claude.ai/artifact/JBBAJj24ogCGXdNKFTAGdf"] + common),
        (f"{REVIEW_REF}@5", ["save", f"experiments/{REVIEW_REF}", "--folder", "/dev/shm/rt/review_save5", "--what",
                             "Version 5: version 4 plus the round 7 saves' log (verify clean), the copies of the round log, decisions, storage script, its doc and the bucket client from before the longer-token change, that change's check against a stand-in gcloud, and the session record to this point; 16-17 Dec 2026",
                             "--link", "https://claude.ai/artifact/KsC59HoTWcRBsCK4GkDLh8"] + common),
    ]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rehearse():
    from gcs_fake import Fake
    from studio.gcs import Bucket
    fake = Fake().start()
    st = S.Store(Bucket(fake.bucket, token=fake.token, base=fake.base, backoff=0))
    problems = 0
    for name, argv in saves():
        assert S.main(argv, store=st) == 0, name
        ref = name.rsplit("@", 1)[0]
        n = st.latest_number("experiments", ref)
        if "--work" in argv:
            plan = S.collect(argv[argv.index("--film-dir") + 1], argv[argv.index("--work") + 1], ref, [])
        else:
            plan = S.collect_folder(argv[argv.index("--folder") + 1])
        with tempfile.TemporaryDirectory(dir="/dev/shm") as back:
            rec = st.pull("experiments", ref, back, n, renders=True)
            bad = []
            for key, path in plan.files.items():
                rel = key[6:] if key.startswith("media/") and plan.layout == "work" else key
                if not os.path.exists(f"{back}/{rel}") or sha(f"{back}/{rel}") != sha(path):
                    bad.append(rel)
            for key, text in plan.records.items():
                if key.startswith("film/") or key in S.JOURNAL:
                    if rec["records"].get(key) != text:
                        bad.append(key)
                    continue
                if not os.path.exists(f"{back}/{key}") or open(f"{back}/{key}", encoding="utf-8").read() != text:
                    bad.append(key)
            plain = [k for k in rec["records"] if S.readable_object("experiments", ref, n, k) not in fake.objects]
            v = st.verify("experiments", ref, n, download=True)
            problems += len(bad) + len(plain) + len(v)
            print(f"{name}: {len(plan.records)} records, {len(plan.files)} files; pulled back: {len(bad)} differ "
                  f"{bad[:3]}; plain copies missing: {len(plain)}; verify: {len(v)} problems", flush=True)
    total = sum(len(o["data"]) for o in fake.objects.values())
    print(f"REHEARSAL: {len(fake.objects)} objects, {total / 1e9:.2f} GB, problems: {problems}")
    fake.stop()


def main():
    mode = sys.argv[1]
    if mode == "fake":
        return rehearse()
    if mode in ("dry", "real"):
        st = S.open_store()
        for name, argv in saves():
            ref, n = name.rsplit("@", 1)
            have = st.latest_number("experiments", ref)
            if have >= int(n):
                print(f"== {name}: already saved (latest is {have})", flush=True)
                continue
            if have != int(n) - 1:
                print(f"STOP: {name}: the bucket has version {have}, expected {int(n) - 1}")
                sys.exit(4)
            print(f"== {name}", flush=True)
            rc = S.main(argv + (["--dry-run"] if mode == "dry" else []))
            if rc not in (0, 3):
                print(f"STOP: {name} returned {rc}")
                sys.exit(rc)
        return
    if mode == "verify":
        bad = sum(S.main(["verify", f"experiments/{name}", "--download"]) != 0 for name, _ in saves())
        print(f"VERIFY: {len(saves())} versions, {bad} with problems")


if __name__ == "__main__":
    main()
