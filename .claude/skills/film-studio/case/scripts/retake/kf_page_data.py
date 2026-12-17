"""Images and data for the key-frame review page: frames/<ID>.jpg, before/<ID>.jpg and data.json."""
import importlib.util, sys, json, os, subprocess, glob
sys.path.insert(0, '/home/user/cinema')
spec = importlib.util.spec_from_file_location("film", "/dev/shm/rt/film/tianmu/film.py")
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
OUT = '/tmp/claude-0/s/793216429093/scratchpad/own/page_kf'
ST = '/dev/shm/rt/work/tianmu/stills'
os.makedirs(f'{OUT}/frames', exist_ok=True); os.makedirs(f'{OUT}/before', exist_ok=True)
lines = {vid: (zh, en) for _, group in f.POEM for vid, zh, en, *_ in group}
acts = {a: (zh, en) for a, zh, en in f.ACTS}
notes = json.load(open('/tmp/claude-0/s/793216429093/scratchpad/own/retake/page_notes.json'))
review = {}
for p in glob.glob('/dev/shm/rt/review/kf_r*_verdict.json'):
    for v in json.load(open(p)):
        review[v['id']] = v
data = []
for act, shots in f.SHOTS.items():
    for s in shots:
        sid = s['id']
        src = f'{ST}/{sid}.png'
        if not os.path.exists(src):
            continue
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', src, '-vf', 'scale=1280:-2', '-q:v', '4', f'{OUT}/frames/{sid}.jpg'], check=True)
        old = f'{ST}/old/{sid}.1.png'
        has_before = os.path.exists(old)
        if has_before:
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', old, '-vf', 'scale=960:-2', '-q:v', '5', f'{OUT}/before/{sid}.jpg'], check=True)
        if s.get('vo') and s['vo'] in lines:
            zh, en = lines[s['vo']]
        elif s.get('card'):
            zh, en = s['card'][0], s['card'][1]
        elif s.get('say') and s['say'] in f.DIALOGUE:
            zh, en = f.DIALOGUE[s['say']]['text'], f.DIALOGUE[s['say']]['en']
        else:
            zh, en = '', ''
        r = review.get(sid)
        data.append(dict(id=sid, act=act, act_zh=acts.get(act, ('片名', 'Title'))[0], act_en=acts.get(act, ('片名', 'Title'))[1],
                         zh=zh, en=en, before=has_before, note=notes.get(sid, ''),
                         review=(r or {}).get('verdict'), review_note='; '.join((r or {}).get('failures') or [])[:400]))
json.dump(data, open(f'{OUT}/data.json', 'w'), ensure_ascii=False, indent=0)
print(len(data), sum(d['before'] for d in data))
