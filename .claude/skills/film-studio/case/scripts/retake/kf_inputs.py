"""Write a key-frame reviewer's input: python3 kf_inputs.py <group> <IDs...> -> /dev/shm/rt/review/kf_<group>.json
For each shot: the still prompt as last sent (journal), the clip prompt, its checks (g1-g4) and its neighbours."""
import json, sys
group, ids = sys.argv[1], sys.argv[2:]
att = json.load(open('/dev/shm/rt/work/tianmu/journal/attempts.json'))
acc = json.load(open('/dev/shm/rt/work/tianmu/journal/accepted.json'))
R = json.load(open('/dev/shm/rt/film/tianmu/retake.json'))['shots']
G = {s['id']: s for g in ('g1', 'g2', 'g3', 'g4') for s in json.load(open(f'/dev/shm/audit/retake/{g}.json'))}
order = list(G)
fixes = json.load(open('/tmp/claude-0/s/793216429093/scratchpad/own/retake/fixes.json'))
out = []
for sid in ids:
    rid = f"image:{sid}"
    a = acc.get(rid) if isinstance(acc, dict) else None
    aid = a.get('attempt_id') if isinstance(a, dict) else a
    rec = att.get(aid) if aid else None
    if rec is None:   # the newest attempt of this request
        recs = [x for x in att.values() if x['request']['id'] == rid]
        rec = recs[-1] if recs else None
    i = order.index(sid)
    out.append(dict(id=sid, libai=bool(R[sid].get('libai')), still_prompt=rec['request']['prompt'] if rec else None,
                    clip_prompt=R[sid]['video'], key_frame_checks=G[sid].get('key_frame_checks'),
                    clip_checks=G[sid].get('clip_checks'), what_changed_this_round=fixes.get(sid),
                    neighbours=[order[j] for j in (i - 1, i + 1) if 0 <= j < len(order)]))
json.dump(out, open(f'/dev/shm/rt/review/kf_{group}.json', 'w'), ensure_ascii=False, indent=1)
print(group, len(out), [o['id'] for o in out if not o['still_prompt']])
