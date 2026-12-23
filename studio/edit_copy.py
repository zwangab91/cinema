"""Retrieve delivery files or an explicit rebuild set in isolation from the active cloud edit.

Use only with independently verified pairs from the same round. No generation, local production
authority, remote writes, activation as a live tree or execution of downloaded code.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from . import edit_session as edit, store
from .edit_session import require


def pair(st, cfg, versions):
    require(cfg.get("source_lock") == "version-record" and len(versions) == 2
            and all(type(n) is int and n > 0 for n in versions), "Use a pinned edit and two positive versions.")
    records = []
    for key, layout, version in zip(("cuts", "reviews"), ("work", "folder"), versions):
        area, name = cfg[key].split("/")
        rec = st.record(area, name, version)
        require(rec and (rec.get("area"), rec.get("film"), rec.get("version"), rec.get("layout")) ==
                (area, name, version, layout), "Missing or wrong checkpoint.")
        records.append(rec)
    film, review = records
    edit.inspect_record(film, versions[0], False, cfg)
    origin = json.loads(film["records"]["notes/edit-origin.json"])
    edit.check_origin(origin, cfg)
    require(json.loads(review["records"]["edit-origin.json"]) == origin, "Origins differ.")
    require(re.fullmatch("[0-9a-f]{40}", film.get("commit") or "") and film["commit"] == review.get("commit"),
            "Missing or mismatched commit.")
    require(re.match(r"R[1-9][0-9]* ", film.get("what") or "") and film["what"] == review.get("what"),
            "Use a pair with the same round label.")
    return film, review


def selection(cfg, film, review, inputs):
    """Map explicit record keys to the same local names as a full pull. Never take paths from object names."""
    if inputs:
        sets = json.loads(film["records"]["notes/rebuild.json"])
        require(isinstance(sets, dict) and set(sets) == {"cuts", "reviews"}, "Missing rebuild lists.")
    else:
        keys = [k for k in film["renders"] if k.startswith(("out/", "mix/"))]
        require(f"out/{cfg['slug']}.mp4" in keys, "Missing delivery master.")
        sets = {"cuts": {"renders": keys}, "reviews": {}}
    jobs = {}
    for side, rec in (("cuts", film), ("reviews", review)):
        groups = sets[side]
        require(isinstance(groups, dict) and set(groups) <= {"records", "files", "renders"}, "Bad section.")
        for group, keys in groups.items():
            require(isinstance(keys, list), "Expected a list of saved keys.")
            for key in keys:
                store.safe_rel(key)
                require(not store.skipped(key) and "\\" not in key and "\x00" not in key, "Unsafe key.")
                name = store.local_path(rec["layout"], key, group[:-1],
                                        cfg["slug"] if side == "cuts" else "review", "film")
                require(name not in jobs and name != cfg["slug"] + "/production.json",
                        "Duplicate path or production settings.")
                item = rec[group][key]
                if group == "records":
                    data = item.encode("utf-8")
                    jobs[name] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), data=data)
                else:
                    prefix = ("renders/" if group == "renders" else "") + cfg[side]
                    require(re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) and
                            type(item["bytes"]) is int and item["bytes"] >= 0 and
                            re.fullmatch(r"[1-9][0-9]*", str(item["generation"])) and
                            item["object"] == store.content_object(prefix, key, item["sha256"]),
                            "Expected a pinned content object under the selected checkpoint.")
                    jobs[name] = {k: item[k] for k in ("sha256", "bytes", "object", "generation")}
    if inputs:
        require({cfg["slug"] + "/notes/edit-origin.json", "review/edit-origin.json"} <= jobs.keys(),
                "Keep both origins in the rebuild set.")
    return jobs


def retrieve(st, home, cfg, versions, *, inputs=False, plan_only=False):
    film, review = pair(st, cfg, versions)
    jobs = selection(cfg, film, review, inputs)
    fingerprint = hashlib.sha256(json.dumps([film, review], sort_keys=True).encode()).hexdigest()
    tag = "inputs" if inputs else "delivery"
    root = home / f"{tag}-{versions[0]}-{versions[1]}-{fingerprint[:16]}"
    require(root.absolute() == root.resolve(), "Unsafe copy root.")
    total = sum(s["bytes"] for s in jobs.values())
    st.log(f"{film['what']} / {film['commit']} / {len(jobs)} entries / {total} bytes")
    if plan_only:
        return root
    root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def fetch(row):
        name, entry = row
        path = root / name
        require(path.resolve() == path.absolute() and path.is_relative_to(root), "Unsafe destination.")
        if path.exists():
            require(path.is_file() and path.stat().st_size == entry["bytes"] and
                    store.hash_file(path)[0] == entry["sha256"], "Existing file differs. Inspect the copy.")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            scratch = Path(tmp) / "content"
            if "data" in entry:
                scratch.write_bytes(entry["data"])
            else:
                st.b.download(entry["object"], str(scratch), generation=entry["generation"], size=entry["bytes"])
            require(scratch.stat().st_size == entry["bytes"] and store.hash_file(scratch)[0] == entry["sha256"],
                    "Downloaded content differs.")
            os.link(scratch, path)  # exclusive even if two processes finish together

    with concurrent.futures.ThreadPoolExecutor(store.WORKERS) as pool:
        list(pool.map(fetch, jobs.items()))
    return root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("film", type=int)
    parser.add_argument("review", type=int)
    parser.add_argument("--inputs", action="store_true", help="Use the private notes/rebuild.json selection.")
    parser.add_argument("--plan", action="store_true", help="Check the pair and print sizes without writing files.")
    args = parser.parse_args(argv)
    try:
        cfg = edit.settings(edit.BRIEF)
        edit.preflight(cfg)
        require(os.getenv("CINEMA_GCS_AUTH") == "codex-oidc", "Activate the cloud OIDC environment first.")
        root = retrieve(store.open_store(), edit.HOME, cfg, (args.film, args.review),
                        inputs=args.inputs, plan_only=args.plan)
        print("Planned" if args.plan else "Verified", root)
    except store.StoreError as e:
        print(f"Storage error {e.status}. Check access before retrying.", file=sys.stderr)
        return 1
    except (OSError, KeyError, ValueError, TypeError) as e:
        print(f"Edit copy: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
