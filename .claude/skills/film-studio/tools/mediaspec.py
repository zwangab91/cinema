"""Parse the before/after side of a media request, shared by fetch_sources.py and make_media.py.

A side names one source and, optionally, shots and a time:
  film vN            a saved cut of experiments/tianmu_full_gpt-image-2.6 (its render and timeline.json)
  proto vN           a saved cut of the CPU prototype, films/tianmu@N (also written "films/tianmu@N")
  kf vN              key frames of experiments/tianmu_full_gpt-image-2.6@N (media/stills/<SHOT>.png)
  store://<area>/<film>@<N>/<path>   one stored file (a picture or a clip)
Shots: ids such as P06, B12b, TITLE; two ids ("P06/P07", "C09→C10") mean the cut between them.
Time: "+T s" into the shot, "@T s" into the cut, "frame N", "frames A-B", "T1-T2 s" (into the cut).
Without a time: the middle of the shot (a still) or the whole shot (a clip).
"""
import re

FPS = 24
SHOT = r"(?:TITLE|CREDITS|[A-FP]\d{2}b?)"


def parse(spec, default_shot=None):
    s = (spec or "").strip()
    d = {"raw": s, "time": None, "span": None, "offset": None}
    rest = s
    if (m := re.match(r"store://([^@\s]+)/([^@/\s]+)@(\d+)/(\S+)", s)):
        d.update(src="object", area=m[1], film=m[2], n=int(m[3]), path=m[4], key="obj:" + m[0])
        rest = s[m.end():]
    elif (m := re.search(r"\bproto(?:type)?\s+v(\d+)|films/tianmu@(\d+)", s)):
        d.update(src="proto", n=int(m[1] or m[2]))
        d["key"] = f"p:v{d['n']}"
        rest = s.replace(m[0], " ")
    elif (m := re.search(r"\bv(\d+)\b", s)):
        n = int(m[1])
        if re.search(r"\bkf\b|key ?frames?", s):
            d.update(src="kf", n=n, key=f"kf:v{n}")
        else:
            d.update(src="cut", n=n, key=f"v{n}")
        rest = s.replace(m[0], " ")
    else:
        raise ValueError(f"no source in {s!r}")
    shots = re.findall(rf"(?<![\w])({SHOT})(?![\w])", rest)
    d["shots"] = shots or ([default_shot] if default_shot else [])
    if (m := re.search(r"\bframes?\s+(\d+)\s*[-–]\s*(\d+)", rest)):
        d["span"] = (int(m[1]) / FPS, (int(m[2]) + 1) / FPS)
    elif (m := re.search(r"\bframe\s+(\d+)", rest)):
        d["time"] = int(m[1]) / FPS
    elif (m := re.search(r"(?<![\w+@.])(\d+(?:\.\d+)?)\s*s?\s*[-–]\s*(\d+(?:\.\d+)?)\s*s\b", rest)):
        d["span"] = (float(m[1]), float(m[2]))
    elif (m := re.search(r"@\s*(\d+(?:\.\d+)?)\s*s", rest)):
        d["time"] = float(m[1])
    elif (m := re.search(r"\+\s*(\d+(?:\.\d+)?)\s*s", rest)):
        d["offset"] = float(m[1])
    return d
