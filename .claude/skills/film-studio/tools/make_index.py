"""Build case/issues/INDEX.md from the issue files, and check that every owner message is accounted for.

Usage: python3 make_index.py SKILL_DIR
Reads case/issues/<category>.md (entries headed `### OWN-NNN · title {#own-nnn}` with a **Raised** line) and
case/appendix/owner-voice.md. Writes case/issues/INDEX.md and prints the coverage check.
"""
import collections, pathlib, re, sys

SK = pathlib.Path(sys.argv[1])
ISS = SK / "case/issues"
NAMES = {
    "identity-and-faces": "Identity and faces",
    "costume-props-and-period": "Costume, props and period",
    "look-and-image-quality": "Look and image quality",
    "continuity-and-edit": "Continuity and edit",
    "motion-and-physics": "Motion and physics",
    "speech-and-sound": "Speech, lip sync and sound",
    "web-app-and-ui": "The review web app",
    "storage-and-records": "Storage and records",
    "process-and-communication": "Process and communication",
}
ORDER = list(NAMES)

entries, problems = [], []
for f in sorted(ISS.glob("*.md"), key=lambda p: ORDER.index(p.stem) if p.stem in ORDER else 99):
    if f.name == "INDEX.md":
        continue
    text = f.read_text()
    parts = re.split(r"(?m)^### (OWN-\d{3}) · (.+?)\s*\{#own-\d{3}\}\s*$", text)
    for i in range(1, len(parts), 3):
        oid, title, body = parts[i], parts[i + 1], parts[i + 2]
        raised = re.search(r"\*\*Raised\*\*\s*(.+?)(?:·\s*\*\*(?:Shots?|Area)\*\*|$)", body, re.M)
        shots = re.search(r"\*\*(?:Shots?|Area)\*\*\s*(.+?)(?:·\s*\*\*Status\*\*|$)", body, re.M)
        status = re.search(r"\*\*Status\*\*\s*(.+)$", body, re.M)
        cites = sorted(set(re.findall(r"\b(O\d{3}|QA1)\b", body)))
        when = re.search(r"(\d{1,2} Dec(?: \d{2}:\d{2})?)", raised.group(1) if raised else "")
        if not (raised and status):
            problems.append(f"{oid} in {f.name}: missing Raised or Status line")
        entries.append(dict(id=oid, title=title.strip(), file=f.stem, when=when.group(1) if when else "",
                            shots=(shots.group(1).strip(" ·") if shots else ""),
                            status=(status.group(1).strip() if status else ""), cites=cites,
                            media=len(re.findall(r"<!-- media:", body))))

ids = collections.Counter(e["id"] for e in entries)
dups = [k for k, v in ids.items() if v > 1]
voice = (SK / "case/appendix/owner-voice.md").read_text()
all_msgs = re.findall(r"(?m)^## (O\d{3}) · ", voice)
cited = set(c for e in entries for c in e["cites"])
uncited = [m for m in all_msgs if m not in cited]


def first_line(mid):
    m = re.search(rf"(?ms)^## {mid} · (.+?)\{{#.+?\}}\s*\n\n(.*?)(?=^## |\Z)", voice)
    if not m:
        return ""
    body = re.sub(r"\[!\[.*?\]\(.*?\)\]\(.*?\)|\*\[picture.*?\]\*", "[picture]", m.group(2)).strip()
    one = " ".join(body.split())
    return (one[:140] + "…") if len(one) > 140 else one


def kind(status):
    s = status.lower()
    for k in ("partly", "open", "not fixed", "superseded", "answered", "fixed", "done"):
        if k in s:
            return {"answered": "answered", "done": "fixed"}.get(k, k)
    return "other"


by_cat = collections.Counter(e["file"] for e in entries)
by_kind = collections.Counter(kind(e["status"]) for e in entries)
out = ["# Issues the owner flagged\n",
       f"Every issue the owner raised in the Tianmu session, {len(entries)} in all, from {len(all_msgs)} messages. "
       "Each links to its full entry: the owner's words and pictures, what was wrong, what was tried, the fix, "
       "before and after, which check now catches it, and the lesson. Ids run OWN-001 to OWN-054 (12–16 Dec, "
       "messages O001–O117) and OWN-201 to OWN-285 (16–17 Dec, O118–O208).\n",
       "## By category\n", "| Category | Issues |", "|---|---|"]
for c in ORDER:
    if by_cat[c]:
        out.append(f"| [{NAMES[c]}]({c}.md) | {by_cat[c]} |")
out += ["", "## By status\n", "| Status | Issues |", "|---|---|"]
for k, v in by_kind.most_common():
    out.append(f"| {k} | {v} |")
out += ["", "## Every issue\n", "| Id | When | Shots or area | Issue | Status |", "|---|---|---|---|---|"]
for e in sorted(entries, key=lambda e: e["id"]):
    t = e["title"].replace("|", "/")
    out.append(f"| [{e['id']}]({e['file']}.md#{e['id'].lower()}) | {e['when']} | {e['shots'].replace('|', '/')} "
               f"| {t} | {e['status'].replace('|', '/')} |")
out += ["", "## Messages that raised no issue\n",
        "These owner messages are not cited by any issue: requests, questions, approvals and go-aheads. "
        "They are listed so that nothing the owner said is lost; each links to the message.\n",
        "| Message | What it says |", "|---|---|"]
for m in uncited:
    out.append(f"| [{m}] | {first_line(m).replace('|', '/')} |")
(ISS / "INDEX.md").write_text("\n".join(out) + "\n")

print(f"entries {len(entries)}; files {dict(by_cat)}")
print(f"duplicates {dups}; problems {problems[:10]}")
print(f"messages {len(all_msgs)}; cited by issues {len(cited & set(all_msgs))}; not cited {len(uncited)}")
print(f"media lines {sum(e['media'] for e in entries)}; entries without media {[e['id'] for e in entries if not e['media']][:40]}")
