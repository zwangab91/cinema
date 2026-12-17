"""Compact view of a studio.produce JSON answer read from stdin: rows for the test minute only."""
import json, sys
want = set(sys.argv[1:])
d = json.load(sys.stdin)
rows = d.get("items") or d.get("requests") or []
def keep(r):
    i = r.get("id") or r.get("request_id") or ""
    n = i.split(":", 1)[1] if ":" in i else i
    return any(n == w or n.startswith(w) for w in want) if want else True
for k in ("summary", "totals", "spent", "notes", "lengths_estimated", "production_approved", "budgets", "budget_usd", "unpriced", "adopted"):
    if k in d and d[k] not in ([], {}, None):
        print(f"{k}: {json.dumps(d[k], ensure_ascii=False)}")
for r in rows:
    if keep(r):
        i = r.get("id") or r.get("request_id")
        bits = [f"{i:14s}", r.get("route", ""), r.get("state", "")]
        for k in ("estimate", "seconds", "references", "blocked_by", "detail", "error", "last_error", "next", "attempt_id", "file"):
            if r.get(k) not in (None, "", [], 0):
                v = r[k]
                bits.append(f"{k}={json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v[:150]}")
        print("  " + "  ".join(b for b in bits if b))
for k in ("open_attempts_not_shown_above", "sent_from_two_machines"):
    if d.get(k):
        print(k, json.dumps(d[k], ensure_ascii=False)[:1500])
