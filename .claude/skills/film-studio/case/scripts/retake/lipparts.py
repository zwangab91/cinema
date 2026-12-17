"""Round 7 lip sync: the two spoken lines, made to follow the Omni clips whose mouths speak them.

- friend (P07): Omni's own voice from omni_P07r7b.mp4. It says exactly our words (checked by transcription), in a
  real-sounding middle-aged voice; our recorded friend speaks 30-50% slower than any Omni take, so fitting his
  recording would rush it. The friend is heard only in P07. Cut from the clip at the line's place in the shot
  (1.583 s, where the cut lays the line), a mild denoise, and the crickets and fire between phrases held 30 dB down
  (the mix lays the pavilion's own ambience); its speech loudness matched to the old friend line.
- libai_intro (P08): our Li Bai recording (the narration's voice), re-timed onto omni_P08r7b.mp4 by lipfit.py
  (phrase starts on Omni's, an even pace within each phrase, tempo 1.0-1.25, pitch and formants kept); its first
  8 ms trimmed so it starts at 2.208 s in the clip, where the cut lays the line.

    python3 lipparts.py      -> /dev/shm/rt/fs/r7_lip/parts/{friend,libai_intro}.wav and parts.json
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from lipfit import load, phrases  # noqa: E402

R = Path("/dev/shm/rt/fs/r7_lip")
OUT = R / "parts"
WORK = Path("/dev/shm/rt/work/tianmu")
SR = 48000


def write(path, y):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def speech_rms(y, spans, sr=SR):
    seg = np.concatenate([y[int(a * sr):int(b * sr)] for a, b in spans])
    return float(np.sqrt(np.mean(seg ** 2)))


def friend():
    start, end = 1.583, 9.30
    clip = R / "omni_P07r7b.mp4"
    tmp = OUT / "friend_raw.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-vn", "-ac", "1", "-ar", str(SR),
                    "-af", f"atrim={start}:{end},asetpts=PTS-STARTPTS,highpass=f=70,afftdn=nr=10:nf=-45", str(tmp)], check=True)
    y = load(tmp, SR)
    spans = [(max(a - 0.08, 0), b + 0.12) for a, b in phrases(load(tmp))]
    gain = np.full(len(y), 10 ** (-30 / 20), np.float32)
    ramp = int(0.06 * SR)
    for a, b in spans:
        i0, i1 = int(a * SR), min(int(b * SR), len(y))
        gain[i0:i1] = 1.0
        lo = max(i0 - ramp, 0)
        gain[lo:i0] = np.maximum(gain[lo:i0], np.linspace(10 ** (-30 / 20), 1, i0 - lo))
        hi = min(i1 + ramp, len(y))
        gain[i1:hi] = np.maximum(gain[i1:hi], np.linspace(1, 10 ** (-30 / 20), hi - i1))
    y = y * gain
    old = load(WORK / "voice/parts/friend.wav", SR)
    old_spans = phrases(load(WORK / "voice/parts/friend.wav"))
    k = speech_rms(old, old_spans) / speech_rms(y, spans)
    y = y * k
    fade = int(0.03 * SR)
    y[-fade:] *= np.linspace(1, 0, fade)
    write(OUT / "friend.wav", y)
    return {"source": str(clip), "from_s": start, "to_s": end, "phrases": [[round(a, 3), round(b, 3)] for a, b in spans],
            "gain_to_match_old_line": round(k, 3), "length": round(len(y) / SR, 3)}


def libai_intro():
    fit = R / "P08b_fit.wav"
    report = json.loads((R / "P08b_fit.json").read_text())
    trim = round(2.208 - report["lay_at"], 3)
    y = load(fit, SR)[int(trim * SR):]
    write(OUT / "libai_intro.wav", y)
    return {"source": str(fit), "fit": report, "trimmed_s": trim, "length": round(len(y) / SR, 3)}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    out = {"friend": friend(), "libai_intro": libai_intro()}
    (OUT / "parts.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "fit"} for k, v in out.items()}, ensure_ascii=False))
