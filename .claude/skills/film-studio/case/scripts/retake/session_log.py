"""The session's record without tool output: the owner's messages, Claude's replies, the summaries written at each
compaction, and the subagents' final reports.   python3 session_log.py OUTDIR"""
import json, re, sys
from pathlib import Path
P = "/root/.claude/projects/-home-user-cinema/f6962f05-5f59-5402-87cf-94235f85fbe8.jsonl"
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
SCRUB = [(re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[email]"),
         (re.compile(r"ya29\.[A-Za-z0-9._-]+"), "[token]"), (re.compile(r"AIza[0-9A-Za-z_-]{20,}"), "[key]"),
         (re.compile(r"sk-[A-Za-z0-9_-]{16,}"), "[key]"), (re.compile(r"-----BEGIN [A-Z ]*KEY-----.*?-----END [A-Z ]*KEY-----", re.S), "[key]")]
REMIND = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
def clean(t):
    t = REMIND.sub("", t)
    for r, s in SCRUB:
        t = r.sub(s, t)
    return t.strip()
def texts(content):
    if isinstance(content, str):
        return [content]
    return [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
log, summaries, reports = [], [], []
seen = set()
with open(P) as f:
    for line in f:
        try:
            d = json.loads(line)
        except Exception:
            continue
        ts = (d.get("timestamp") or "")[:16].replace("T", " ")
        t = d.get("type")
        if t == "user" and not d.get("isMeta"):
            body = clean("\n".join(texts(d["message"]["content"])))
            if not body or body.startswith("[Image") or body.startswith("<task-notification"):
                continue
            if d.get("isCompactSummary"):
                summaries.append(f"## Compaction summary {len(summaries) + 1} ({ts} UTC)\n\n{body}\n")
            elif not body.startswith("<local-command") and body not in seen:
                seen.add(body); log.append(f"### Owner ({ts} UTC)\n\n{body}\n")
        elif t == "assistant":
            body = clean("\n".join(texts(d["message"].get("content") or [])))
            if body:
                log.append(f"### Claude ({ts} UTC)\n\n{body}\n")
        elif t == "attachment" and d["attachment"].get("type") == "queued_command":
            body = clean(str(d["attachment"].get("prompt") or ""))
            if body.startswith("<agent-message"):
                reports.append(f"## Subagent report ({ts} UTC)\n\n{body}\n")
            elif body and not body.startswith("<task-notification") and body not in seen:
                seen.add(body); log.append(f"### Owner, during a turn ({ts} UTC)\n\n{body}\n")
head = "# {}\n\nExtracted from the session transcript ({}); tool calls and their output left out, addresses and keys scrubbed.\n\n"
(OUT / "session_log.md").write_text(head.format("The conversation: the owner's messages and Claude's replies", "session_01BLzc1Dx67TZZa4VXiKDJVm") + "\n".join(log))
(OUT / "session_summaries.md").write_text(head.format("The summaries written at each compaction (the running record of every round)", "session_01BLzc1Dx67TZZa4VXiKDJVm") + "\n".join(summaries))
(OUT / "session_subagent_reports.md").write_text(head.format("The subagents' final reports (model output)", "session_01BLzc1Dx67TZZa4VXiKDJVm") + "\n".join(reports))
print(len(log), "messages;", len(summaries), "summaries;", len(reports), "reports")
