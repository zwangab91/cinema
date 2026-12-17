"""Stage every review round of a full-film work folder's key frames as a work folder of its own, with notes, ready
for `python -m studio.store save experiments/<id> --work <stage>/vNN`.

usage: python3 build_history.py <gpt26|nb3>

A version holds the frames as the owner saw them when the round ended (the review page's publish time), the takes
set aside by then (stills/old), what the provider returned for every request made by then (journal/media, with its
receipt), and notes/: CHANGES.md (the request, the reasoning, each changed frame's exact prompt before and after),
HISTORY.md (every round so far), prompts.json (the exact prompt behind every frame), takes.json (every take made so
far, kept or not), the prompt overrides as they stood, and two contact sheets. The last version is the work folder
as it is now (with the studio's journal records), plus the same notes."""
import datetime as dt
import difflib
import hashlib
import json
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/home/user/cinema")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rounds as R  # noqa: E402
from studio import load_film, stills  # noqa: E402

M = sys.argv[1]
SP = "/tmp/claude-0/s/793216429093/scratchpad"
FULL = f"{SP}/compare/full/{M}"
W = f"{FULL}/tianmu"
OWN = f"{SP}/own"
STAGE = f"{SP}/compare/history/{M}"
MODEL = {"gpt26": "GPT Image 2.6", "nb3": "Nano Banana 3"}[M]
ROUTE = {"gpt26": "fal:gpt-image-2.6", "nb3": "gemini:nano-banana-3"}[M]
EXP = {"gpt26": "tianmu_full_gpt-image-2.6", "nb3": "tianmu_full_nano-banana-3"}[M]
ROUNDS = {"gpt26": R.GPT, "nb3": R.NB3}[M]
DAY = dt.datetime(2026, 12, 14, tzinfo=dt.UTC)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def at(hms):
    h, m, s = map(int, hms.split(":"))
    return (DAY + dt.timedelta(hours=h, minutes=m, seconds=s)).timestamp()


def utc(t, fmt="%Y-%m-%d %H:%M:%S UTC"):
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime(fmt)


att = json.load(open(f"{W}/journal/attempts.json"))
spend = {e["attempt_id"]: e for e in json.load(open(f"{W}/journal/spend.json"))}
installs = json.load(open(f"{OWN}/history/installs_{M}.json"))
film = load_film("/home/user/cinema/films/tianmu")
FILM_PROMPT = {name: (prompt, shot) for name, prompt, shot in stills.jobs(film)}
for r in ROUNDS:
    r["t"] = at(r["at"])
by_slot = {}
for f in installs:
    by_slot.setdefault(f["slot"], []).append(f)
for s in by_slot.values():
    s.sort(key=lambda f: f["mtime"])
SLOTS = sorted(by_slot, key=lambda s: (list(FILM_PROMPT).index(s) if s in FILM_PROMPT else 999, s))


def state(t):
    """slot -> the install that was the frame at time t."""
    out = {}
    for slot, seq in by_slot.items():
        cur = [f for f in seq if f["mtime"] <= t]
        if cur:
            out[slot] = cur[-1]
    return out


def set_aside(t):
    cur = state(t)
    return [f for seq in by_slot.values() for f in seq if f["mtime"] <= t and f is not cur.get(f["slot"])]


def frame_of(rid):
    return rid.split(":", 1)[1].removesuffix("_fix")


def cost(aid):
    return float(spend.get(aid, {}).get("amount") or 0)


def take_line(a):
    refs = ", ".join(a["request"].get("references") or []) or "none"
    return (f"attempt `{a['id'][:12]}`, asked {utc(a['created_at'], '%H:%M:%S')} UTC ({utc(a['created_at'], '%d %b')}),"
            f" {a['request']['route']}, ${cost(a['id']):.3f}, reference images: {refs}")


def wdiff(a, b):
    aw, bw = a.split(), b.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, aw, bw, autojunk=False).get_opcodes():
        if op == "equal":
            seg = aw[i1:i2]
            out.append(" ".join(seg) if len(seg) <= 14 else " ".join(seg[:6]) + " [...] " + " ".join(seg[-6:]))
        if op in ("delete", "replace"):
            out.append("~~" + " ".join(aw[i1:i2]) + "~~")
        if op in ("insert", "replace"):
            out.append("**" + " ".join(bw[j1:j2]) + "**")
    return " ".join(out)


def quote(text):
    return "\n".join("> " + line if line else ">" for line in text.splitlines())


def snapshot(kind, k):
    """The prompt overrides (or the script that wrote them) as they stood at the end of round k: copies were taken
    just before each change, so it is the first copy taken after the round ended and before the next one did."""
    t0 = ROUNDS[k - 1]["t"]
    t1 = ROUNDS[k]["t"] if k < len(ROUNDS) else None
    if kind == "patch":
        cur, folder, prefix, ext = f"{FULL}/prompt_patch.json", FULL, "prompt_patch.", ".json"
    else:
        cur, folder, prefix, ext = f"{OWN}/compare/make_patch.py", f"{OWN}/compare", "make_patch.", ".py"
    if t1 is None:
        return cur
    cands = sorted((os.stat(f"{folder}/{n}").st_mtime, f"{folder}/{n}") for n in os.listdir(folder)
                   if n.startswith(prefix) and n.endswith(ext) and f"{folder}/{n}" != cur)
    for mt, p in cands:
        if t0 < mt <= t1:
            return p
    return None


def link(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    os.link(src, dst)


def sheet(rows, path, title):
    """rows: [(label, [(caption, image path or None)])] -> a JPEG of 384-pixel-wide frames."""
    fw, fh, lw, pad, cap = 384, 216, 120, 8, 22
    cols = max(len(r[1]) for r in rows)
    width = lw + cols * (fw + pad) + pad
    height = 50 + len(rows) * (fh + cap + pad) + pad
    im = Image.new("RGB", (width, height), (24, 24, 24))
    d = ImageDraw.Draw(im)
    f, fb = ImageFont.truetype(FONT, 15), ImageFont.truetype(FONTB, 20)
    d.text((pad, 14), title, font=fb, fill=(240, 240, 240))
    y = 50
    for label, cells in rows:
        d.text((pad, y + fh // 2 - 10), label, font=fb, fill=(240, 220, 160))
        for i, (caption, p) in enumerate(cells):
            x = lw + pad + i * (fw + pad)
            if p:
                with Image.open(p) as fr:
                    im.paste(fr.convert("RGB").resize((fw, fh), Image.LANCZOS), (x, y))
            d.text((x, y + fh + 3), caption, font=f, fill=(200, 200, 200))
        y += fh + cap + pad
    im.save(path, quality=84)


def grid(cur, path, title):
    names = SLOTS
    cols, fw, fh, cap, pad = 7, 320, 180, 20, 6
    rows = (len(names) + cols - 1) // cols
    im = Image.new("RGB", (cols * (fw + pad) + pad, 50 + rows * (fh + cap + pad)), (24, 24, 24))
    d = ImageDraw.Draw(im)
    f, fb = ImageFont.truetype(FONT, 14), ImageFont.truetype(FONTB, 20)
    d.text((pad, 14), title, font=fb, fill=(240, 240, 240))
    for i, s in enumerate(names):
        x, y = pad + (i % cols) * (fw + pad), 50 + (i // cols) * (fh + cap + pad)
        with Image.open(f"{W}/{cur[s]['rel']}") as fr:
            im.paste(fr.convert("RGB").resize((fw, fh), Image.LANCZOS), (x, y))
        d.text((x, y + fh + 2), s, font=f, fill=(220, 220, 220))
    im.save(path, quality=82)


def main():
    shutil.rmtree(STAGE, ignore_errors=True)
    history_md = []
    first_seen = {}  # file sha -> the version it first stood in
    last = len(ROUNDS)
    for k, r in enumerate(ROUNDS, 1):
        t, t_prev = r["t"], (ROUNDS[k - 2]["t"] if k > 1 else 0)
        cur, prev = state(t), (state(t_prev) if k > 1 else {})
        for s, f in cur.items():
            first_seen.setdefault(f["sha256"], k)
        made = sorted((a for a in att.values() if t_prev < a["created_at"] <= t), key=lambda a: a["created_at"])
        so_far = sorted((a for a in att.values() if a["created_at"] <= t), key=lambda a: a["created_at"])
        changed = [s for s in SLOTS if s in cur and (s not in prev or prev[s]["sha256"] != cur[s]["sha256"])]
        dst = f"{STAGE}/v{k:02d}"
        # ---- the work folder as it stood
        if k == last:
            for rel in ("production.json", "journal/attempts.json", "journal/spend.json", "journal/accepted.json",
                        "stills/accepted.json"):
                if os.path.exists(f"{W}/{rel}"):
                    link(f"{W}/{rel}", f"{dst}/{rel}")
        for rel in ("timeline.json", "voice/voice.json"):
            link(f"{W}/{rel}", f"{dst}/{rel}")
        for s, f in cur.items():
            link(f"{W}/{f['rel']}", f"{dst}/stills/{s}.png")
        for f in set_aside(t):
            assert f["rel"].startswith("stills/old/"), f
            link(f"{W}/{f['rel']}", f"{dst}/{f['rel']}")
        for a in so_far:
            link(f"{W}/{a['asset']['path']}", f"{dst}/{a['asset']['path']}")
            rp = f"journal/receipts/{a['id']}.json"
            if os.path.exists(f"{W}/{rp}"):
                link(f"{W}/{rp}", f"{dst}/{rp}")
        notes = f"{dst}/notes"
        os.makedirs(notes, exist_ok=True)
        # ---- prompts.json: the exact prompt behind every frame
        prompts = {}
        for s in SLOTS:
            f = cur.get(s)
            if f is None:
                continue
            a = att.get(f["attempt"]) if f["attempt"] else None
            e = {"file": f"stills/{s}.png", "sha256": f["sha256"], "in_this_folder_since_version": first_seen[f["sha256"]]}
            if a is None:
                e["made"] = "copied from the delivered film's work folder (the reference portrait of Li Bai)"
            else:
                req = a["request"]
                e.update(attempt_id=a["id"], asked_at=utc(a["created_at"]), route=req["route"],
                         cost_usd=cost(a["id"]), references=req.get("references") or [], prompt=req["prompt"])
                if req["id"].endswith("_fix"):
                    e["retouched"] = ("a touch-up of this frame's earlier take (the reference image 'image:" + s +
                                      "'), put in place by `studio.stills accept`; the take it corrected is in "
                                      "stills/old")
                fp = FILM_PROMPT.get(s)
                if fp is not None and not req["id"].endswith("_fix"):
                    e["same_as_the_films_own_prompt"] = req["prompt"] == fp[0]
                    if req["prompt"] != fp[0]:
                        e["films_own_prompt"] = fp[0]
            prompts[s] = e
        json.dump(prompts, open(f"{notes}/prompts.json", "w"), ensure_ascii=False, indent=1)
        # ---- takes.json: every request made so far
        cur_ids = {f["attempt"] for f in cur.values()}
        takes = []
        for a in so_far:
            rnd = next(j for j, rr in enumerate(ROUNDS, 1) if a["created_at"] <= rr["t"])
            takes.append(dict(frame=frame_of(a["request"]["id"]), request=a["request"]["id"], attempt_id=a["id"],
                              asked_at=utc(a["created_at"]), made_in_version=rnd, route=a["request"]["route"],
                              cost_usd=cost(a["id"]), references=a["request"].get("references") or [],
                              as_returned=a["asset"]["path"], in_use=a["id"] in cur_ids, prompt=a["request"]["prompt"]))
        json.dump(takes, open(f"{notes}/takes.json", "w"), ensure_ascii=False, indent=1)
        if k < last:
            json.dump({a["id"]: a for a in so_far}, open(f"{notes}/journal_attempts.json", "w"), ensure_ascii=False,
                      indent=1)
        for kind, name in (("patch", "prompt_patch.json"), ("script", "make_patch.py")):
            p = snapshot(kind, k)
            if p:
                shutil.copyfile(p, f"{notes}/{name}")
        if k == last:
            shutil.copyfile(f"{OWN}/compare/studiox.py", f"{notes}/studiox.py")
            if os.path.exists(f"{FULL}/retouch.json"):
                shutil.copyfile(f"{FULL}/retouch.json", f"{notes}/retouch.json")
        # ---- CHANGES.md
        spent = sum(cost(a["id"]) for a in made)
        L = [f"# {MODEL} key frames, version {k}: {r['title']}", "",
             f"Film: 梦游天姥吟留别 (Tianmu), the full film made with {MODEL} key frames (work folder "
             f"`compare/full/{M}`). Round ended {utc(t)} (review page version `{r['page']}`)."
             + (f" Previous: version {k - 1}." if k > 1 else ""), "",
             "## What the owner asked", ""]
        for when, words in r["asked"]:
            L += [f"{when} UTC:", "", quote(words), ""]
        L += ["## Why", "", r["why"], ""]
        if r.get("changes"):
            L += ["## What was changed in the prompts", ""] + [f"- {c}" for c in r["changes"]] + [""]
        if r.get("notes"):
            L += ["## Results", ""] + [f"- {c}" for c in r["notes"]] + [""]
        L += [f"## Requests made in this round: {len(made)}, ${spent:.3f}", ""]
        if k == 1:
            L += [f"All {len(made)} requests, one per frame (see takes.json); none was refused or repeated.", ""]
        else:
            for a in made:
                kept = "in use" if a["id"] in cur_ids else "not kept"
                L.append(f"- {frame_of(a['request']['id'])}{' (touch-up)' if a['request']['id'].endswith('_fix') else ''}"
                         f": {utc(a['created_at'], '%H:%M:%S')}, ${cost(a['id']):.3f}, {kept}")
            L.append("")
        if k > 1:
            L += [f"## Frames that changed: {len(changed)}", "",
                  "Each shows the prompt of the frame before this round and the prompt of the frame now, word for "
                  "word, and the edit between them (~~removed~~ **added**). The pictures are in "
                  "notes/changes.jpg (before, after, and takes not kept).", ""]
            for s in changed:
                f_new, f_old = cur[s], prev[s]
                a_new, a_old = att[f_new["attempt"]], att[f_old["attempt"]]
                base = None
                if a_new["request"]["id"].endswith("_fix"):
                    seq = by_slot[s]
                    base = att[seq[seq.index(f_new) - 1]["attempt"]]
                    how = (f"restored to its take of {utc(base['created_at'], '%d %b %H:%M:%S')} UTC, then touched up "
                           "(a correction of that picture, with the picture itself as the reference image)")
                elif a_new["created_at"] <= t_prev:
                    how = (f"restored: the take made {utc(a_new['created_at'], '%d %b %H:%M:%S')} UTC was put back; "
                           "no request was sent")
                else:
                    how = "retaken"
                L += [f"### {s}: {how}", "", f"- Before: {take_line(a_old)}"]
                if base is not None:
                    L += [f"- Restored (no request sent): {take_line(base)}"]
                L += [f"- Now: {take_line(a_new)}", ""]
                if a_new["id"] == a_old["id"]:
                    continue
                L += ["Prompt before:", "", quote(a_old["request"]["prompt"]), ""]
                if base is not None:
                    L += ["Prompt of the restored take (the picture that was touched up):", "",
                          quote(base["request"]["prompt"]), "", "Prompt of the touch-up:", "",
                          quote(a_new["request"]["prompt"]), ""]
                else:
                    L += ["Prompt now:", "", quote(a_new["request"]["prompt"]), ""]
                if a_new["request"]["prompt"] != a_old["request"]["prompt"] and not a_new["request"]["id"].endswith("_fix"):
                    L += ["Edit:", "", quote(wdiff(a_old["request"]["prompt"], a_new["request"]["prompt"])), ""]
                if base is None and (a_new["request"].get("references") or []) != (a_old["request"].get("references") or []):
                    L += [f"Reference images: {a_old['request'].get('references') or 'none'} -> "
                          f"{a_new['request'].get('references') or 'none'}", ""]
                for a in made:
                    if frame_of(a["request"]["id"]) == s and a["id"] not in cur_ids:
                        L += [f"Not kept: {take_line(a)}. Its prompt:", "", quote(a["request"]["prompt"]), ""]
                        if a["request"]["prompt"] != a_new["request"]["prompt"]:
                            L += ["Edit from that try to the kept one:", "",
                                  quote(wdiff(a["request"]["prompt"], a_new["request"]["prompt"])), ""]
            others = sorted({frame_of(a["request"]["id"]) for a in made} - set(changed))
            if others:
                L += [f"Frames asked for in this round but in the end unchanged: {', '.join(others)}.", ""]
        L += ["## Where things are", "",
              "- `stills/<frame>.png`: every frame as it stood at the end of this round (in the bucket: "
              "`media/stills/<frame>.<hash>.png`).",
              "- `stills/old/`: takes set aside by then, numbered in the order they were replaced.",
              "- `journal/media/`: what the model returned for every request so far, as it came (before the 16:9 "
              "crop), with its receipt in `journal/receipts/<attempt>.json`.",
              "- `notes/prompts.json`: the exact prompt, reference images, model, time and cost behind every frame; "
              "`films_own_prompt` where it differs from the film's.",
              "- `notes/takes.json`: every request so far, kept or not, with its prompt.",
              "- `notes/prompt_patch.json`: the work folder's prompt overrides as they stood "
              + ("(none yet: every frame used the film's own prompt)." if k == 1 else
                 "(copied before each change: " + ("present)." if snapshot("patch", k) else
                                                   "no copy was taken in this round, so it is not here; the exact "
                                                   "prompts in prompts.json are the record).")),
              "- `notes/make_patch.py`: the script that writes those overrides, where a copy of it from this round "
              "exists" + (" (present)." if snapshot("script", k) else " (not for this round)."),
              "- `notes/HISTORY.md`: every round up to this one.", ""]
        open(f"{notes}/CHANGES.md", "w").write("\n".join(L))
        # ---- HISTORY.md
        frames_txt = ("all " + str(len(changed)) + " frames") if k == 1 else (", ".join(changed) or "none")
        history_md.append(f"## Version {k}: {r['title']}\n\n{utc(t)} (review page `{r['page']}`). Frames changed: "
                          f"{frames_txt}. Requests: {len(made)}, ${spent:.3f}.\n\n"
                          + "\n".join(quote(f'{w} UTC: {q}') for w, q in r["asked"]) + "\n")
        total = sum(cost(a["id"]) for a in so_far)
        head = (f"# {MODEL} key frames for 梦游天姥吟留别: every review round\n\nThe film's 83 key frames (plus the "
                f"reference portrait of Li Bai) made with {MODEL} for the full film, and each round of review and "
                f"retakes on 14 December 2026, one version per round. Every version holds all the frames as they "
                f"stood; notes/CHANGES.md in each says what the owner asked, why the prompts were changed and the "
                f"exact prompts before and after. Requests so far: {len(so_far)}, ${total:.3f}.\n")
        open(f"{notes}/HISTORY.md", "w").write(head + "\n" + "\n".join(history_md))
        # ---- pictures
        if k > 1 and changed:
            rows = []
            for s in changed:
                cells = [(f"before (v{k - 1})", f"{W}/{prev[s]['rel']}"), (f"now (v{k})", f"{W}/{cur[s]['rel']}")]
                if att[cur[s]["attempt"]]["request"]["id"].endswith("_fix"):
                    seq = by_slot[s]
                    cells.append(("restored take, before touch-up", f"{W}/{seq[seq.index(cur[s]) - 1]['rel']}"))
                for a in made:
                    if frame_of(a["request"]["id"]) == s and a["id"] not in cur_ids:
                        f = next(i for i in by_slot[s] if i["attempt"] == a["id"])
                        cells.append((f"not kept, {utc(a['created_at'], '%H:%M')}", f"{W}/{f['rel']}"))
                rows.append((s, cells))
            sheet(rows, f"{notes}/changes.jpg", f"{MODEL}, version {k}: {r['title']}")
        grid(cur, f"{notes}/frames.jpg", f"{MODEL}, version {k} ({utc(t, '%d %b %H:%M UTC')}): {r['title']}")
        print(f"v{k:02d} {r['at']} changed {len(changed):2d}  made {len(made):2d}  ${spent:6.3f}  "
              f"set aside {len(set_aside(t)):3d}  takes {len(so_far)}  patch={bool(snapshot('patch', k))} "
              f"script={bool(snapshot('script', k))}")
    json.dump({"experiment": EXP, "versions": [dict(n=r["n"], title=r["title"], at=utc(r["t"]), page=r["page"])
                                               for r in ROUNDS]}, open(f"{STAGE}/versions.json", "w"), indent=1)


if __name__ == "__main__":
    main()
