"""Sound mix: narration, score, ambience and spot effects -> one stereo track.

    python -m studio.mix films/tianmu

Reads work/<slug>/timeline.json, voice/parts/*.wav and score/<cue>.wav;
writes mix/{vo,music,amb,sfx}.wav stems and mix/mix.wav (48 kHz, -16 LUFS).
"""
import argparse
import json
import re
import subprocess

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import fftconvolve, resample_poly

from . import foley, load_film, sounds, work_dir

SR = 48000
db = lambda x: 10 ** (x / 20)

# ambience beds come out of foley.amb at about -22 dBFS RMS; these trims seat them under the voice
AMB_TRIM = {"default": -10, "rain_heavy": -5, "rain_light": -9, "wind_strong": -6, "wind_high": -9, "waterfall_near": -5,
            "forest_roar": -6, "rumble_bed": -5, "water_heavy": -7, "sea_swell": -7, "air_celestial": -9,
            "room_hall": -15, "room_warm": -16, "room_cold": -16, "night_insects": -13, "wind_flight": -7}
SFX_TRIM = -6.0
MUSIC_RMS = -30.0      # dBFS, per cue before its own gain: about 2 dB under the recitation, so that riding
                       # it under a line takes a few dB, not 12
# under a spoken line the beds are ridden down the way a mixer rides a fader: a few dB, slowly, starting ahead of the
# first word and held through the short pauses inside a passage. A deep, quick duck (it was 12 dB in about half a second)
# makes the score pump up and down with every line.
DUCK_MUSIC, DUCK_AMB, DUCK_SFX = -4.0, -5.0, -10.0
# Pauses inside a recited passage run 4.5-8 s; bridged only up to 4.5 s, the score swelled back in every one (45 rides
# up and down in the Tianmu film, up to 9 dB a second, heard as pumping). Held through 8 s and moved more slowly, it
# comes up between passages only (15), at under 5 dB a second, with the lines as clear as before.
RIDE_LEAD, RIDE_DOWN, RIDE_UP, RIDE_HOLD = 2.0, 2.0, 4.0, 8.0   # seconds: ahead of a line, down, back up, pauses bridged
# ... and however loud the scene, everything else together stays at least this far under a spoken line, as a slow ride too
VOICE_MARGIN, MARGIN_MAX_CUT, MARGIN_SMOOTH = 7.0, -8.0, 3.0
RATE = 100   # Hz: the fader rides are worked out at this rate and spread over the samples
# The eunuch's edict had a 2.6 s hall 6 dB wetter than the narrator's; the owner heard it as an echo ("Why 公公's voice
# has an echo / is so hollow?"), so it sits in a short room, well under the voice.
VERB = {"default": ("hall", -15.0), "eunuch": ("room", -20.0), "friend": ("room", -11.0), "libai_intro": ("room", -11.0)}


def rms_db(x):
    return 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)


def load(path, mono=False):
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    if sr != SR:
        g = np.gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g, axis=0).astype(np.float32)
    if mono:
        return x.mean(1)
    return x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, 1)


def place(bus, x, t):
    """Add stereo x into the bus at time t (seconds), clipping at the ends."""
    i = int(round(t * SR))
    a, b = max(0, i), min(len(bus), i + len(x))
    if b > a:
        bus[a:b] += x[a - i:b - i]


def ramps(n, fin, fout):
    w = np.ones(n, np.float32)
    a, b = min(n // 2, int(fin * SR)), min(n // 2, int(fout * SR))
    if a > 1:
        w[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b > 1:
        w[-b:] = np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return w[:, None]


def with_room(mono, kind, wet_db):
    """Dry voice in the centre plus a measured amount of room."""
    ir = foley.impulse(kind)
    wet = np.stack([fftconvolve(mono, ir[:, c]) for c in (0, 1)], 1).astype(np.float32)
    out = np.zeros_like(wet)
    out[: len(mono)] += mono[:, None] * 0.7071
    k = db(wet_db) * np.sqrt(np.mean(mono ** 2) + 1e-12) / np.sqrt(np.mean(wet[: len(mono)] ** 2) + 1e-12)
    return out + wet * k * 0.7071


def limiter_gain(x, ceiling_db=-1.5, look=0.005):
    """The limiter's gain for each sample of a stereo bus (apply it as x * g[:, None])."""
    pk = np.maximum(np.abs(x[:, 0]), np.abs(x[:, 1]))
    n = int(look * SR) | 1
    env = uniform_filter1d(maximum_filter1d(pk, 2 * n + 1), n)
    del pk
    return np.minimum(1.0, db(ceiling_db) / (env + 1e-9)).astype(np.float32)


def limiter(x, ceiling_db=-1.5, look=0.005):
    return x * limiter_gain(x, ceiling_db, look)[:, None]


def write_stem(path, bus):
    """A bus as 16-bit PCM, clipped at full scale, a minute at a time (no clipped copy of the whole bus)."""
    step = 60 * SR
    with sf.SoundFile(path, "w", SR, bus.shape[1], "PCM_16") as f:
        for a in range(0, len(bus), step):
            f.write(np.clip(bus[a:a + step], -1, 1))


def live_rms_db(bus, floor=1e-4):
    """RMS (dB) of the samples where the bus is not silent, a minute at a time; -120 if it is silent throughout."""
    step, total, count = 60 * SR, 0.0, 0
    for a in range(0, len(bus), step):
        x = bus[a:a + step]
        x = x[np.abs(x).max(1) > floor]
        total += float(np.sum(np.square(x, dtype=np.float64)))
        count += x.size
    return round(float(10 * np.log10(total / count + 1e-12)), 1) if count else -120.0


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    lra = re.search(r"LRA:\s+(-?[\d.]+) LU", tail)
    pk = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return float(i.group(1)), float(lra.group(1)) if lra else None, float(pk.group(1)) if pk else None


def voiced_blocks(vo, floor=0.004):
    """Whether anyone speaks in each 1/RATE s block of the voice bus."""
    a = np.abs(vo).max(1)
    k = SR // RATE
    m = len(a) // k
    out = np.zeros(m + 1, bool)
    out[:m] = a[: m * k].reshape(m, k).max(1) > floor
    return out


def blocks_rms(*buses):
    """Mean square of each 1/RATE s block of a stereo bus, or of the sum of several (a minute at a time: the whole
    bus squared in float64 would need about 500 MB for a 12-minute film, and each sum another 270 MB)."""
    k = SR // RATE
    m = len(buses[0]) // k
    ms = np.zeros(m + 1)
    step = 60 * RATE
    for a in range(0, m, step):
        b = min(m, a + step)
        x = buses[0][a * k:b * k]
        for other in buses[1:]:
            x = x + other[a * k:b * k]
        ms[a:b] = np.mean(np.square(x, dtype=np.float64), axis=1).reshape(b - a, k).mean(1)
    return ms


def ride(voiced, lead=RIDE_LEAD, down=RIDE_DOWN, up=RIDE_UP, hold=RIDE_HOLD):
    """A fader ride (0 = open, 1 = fully down) from blocks where someone speaks: pauses shorter than `hold` are bridged,
    the ride starts `lead` s ahead of the first word, goes down in `down` s and comes back in `up` s, in straight lines
    (in dB, as the gain is db(depth * ride))."""
    v = voiced.astype(np.uint8)
    k = int(hold * RATE)
    if k > 1:   # close the gaps: grow every voiced run by hold/2 each side, then shrink it back
        v = 1 - maximum_filter1d(1 - maximum_filter1d(v, k, mode="constant", cval=0), k, mode="constant", cval=1)
    want = v.astype(bool)
    lead_n = int(lead * RATE)
    if lead_n:
        ahead = np.zeros_like(want)
        ahead[:-lead_n] = want[lead_n:]
        want = want | ahead
    out = np.empty(len(want), np.float32)
    y, step_down, step_up = 0.0, 1.0 / max(1.0, down * RATE), 1.0 / max(1.0, up * RATE)
    for i, w in enumerate(want):
        y = min(1.0, y + step_down) if w else max(0.0, y - step_up)
        out[i] = y
    return out


def margin_ride(bed_ms, level, rode):
    """Gain over the beds that keeps them VOICE_MARGIN dB under a voice at `level` (RMS, one number or one per block)
    while someone speaks."""
    w = int(MARGIN_SMOOTH * RATE)
    env = np.sqrt(maximum_filter1d(uniform_filter1d(bed_ms, w), w) + 1e-12)
    cut_db = 20 * np.log10(np.clip(level * db(-VOICE_MARGIN) / env, db(MARGIN_MAX_CUT), 1.0))
    return db(uniform_filter1d(cut_db * rode[: len(cut_db)], w)).astype(np.float32)


def spread(blocks, n):
    """Per-block values -> per-sample values (n samples), in straight lines between block centres (a minute at a time,
    to keep memory down)."""
    k = SR // RATE
    xp = np.arange(len(blocks)) * k + k / 2
    out = np.empty(n, np.float32)
    step = 60 * SR
    for a in range(0, n, step):
        b = min(n, a + step)
        out[a:b] = np.interp(np.arange(a, b, dtype=np.float64), xp, blocks)
    return out


def synthesized(tl) -> dict:
    """{"ambiences": {name: why}, "effects": {name: why}} for every bed and effect of the timeline that studio.foley
    synthesised instead of playing a recording: why is "synthesis only" (no recording exists for it) or "recording
    not on disk" (python -m studio.fetch samples), the second also said as the mix is made."""
    out = {"ambiences": {}, "effects": {}}
    for kind, key, names in (("ambience", "ambiences", [a["name"] for a in tl["amb"]]),
                             ("effect", "effects", [e["name"] for e in tl["sfx"]])):
        for name in dict.fromkeys(names):
            how = sounds.made_by(kind, name)
            if how != sounds.RECORDING:
                out[key][name] = how
    lost = sorted(n for d in out.values() for n, how in d.items() if how == sounds.NOT_ON_DISK)
    if lost:
        print(f"synthesized, the recording not on disk (python -m studio.fetch samples): {', '.join(lost)}", flush=True)
    return out


def render(film, target=-16.0):
    wd = work_dir(film.SLUG)
    tl = json.loads((wd / "timeline.json").read_text())
    out = wd / "mix"
    out.mkdir(exist_ok=True)
    n = int(tl["duration"] * SR) + SR
    vo, music, amb, sfx = (np.zeros((n, 2), np.float32) for _ in range(4))
    missing = []

    for v in tl["vo"]:
        if not v["file"] or not (wd / v["file"]).exists():
            missing.append(f"voice {v['id']}")
            continue
        kind, wet = VERB.get(v["id"], VERB["default"])
        place(vo, with_room(load(wd / v["file"], mono=True), kind, wet), v["t"])

    # where someone speaks: a slow fader ride that starts ahead of the first word and holds through short pauses
    gate = spread(ride(voiced_blocks(vo)), n)

    for c in tl["music"]:
        p = wd / "score" / f"{c['id']}.wav"
        if not p.exists():
            missing.append(f"cue {c['id']}")
            continue
        x = load(p)
        want = int((c["t1"] - c["t0"]) * SR)
        x = x[:want]
        body = x[int(0.1 * len(x)):int(0.9 * len(x))]
        gain = c.get("gain", 0.0)
        x = x * db(MUSIC_RMS + gain - rms_db(body)) * ramps(len(x), c["fin"], c["fout"])
        i = max(0, int(c["t0"] * SR))
        g = gate[i:i + len(x)]
        x[:len(g)] *= db((DUCK_MUSIC - 0.5 * max(0.0, gain)) * g)[:, None]     # a louder cue is ridden a little further down
        place(music, x, c["t0"])

    for k, a in enumerate(tl["amb"]):
        lead = 0.7
        t0, t1 = max(0.0, a["t0"] - lead), min(tl["duration"], a["t1"] + lead)
        x = foley.amb(a["name"], t1 - t0, seed=k) * db(AMB_TRIM.get(a["name"], AMB_TRIM["default"]))
        place(amb, x * ramps(len(x), 1.4, 1.4), t0)

    for k, e in enumerate(tl["sfx"]):
        x, anchor = foley.sfx(e["name"], seed=k)
        place(sfx, x * db(e["gain"] + SFX_TRIM), e["t"] - anchor)

    for bus, depth in ((amb, DUCK_AMB), (sfx, DUCK_SFX)):
        bus *= db(depth * gate)[:, None]

    # a ceiling over the beds while someone speaks (storm, drums, thunder): the level of music + ambience + effects
    # against the level of the voice itself, turned down only by what is missing from the margin, and ridden slowly
    # (a 3 s level, smoothed over 3 s) so that it follows the scene, not each drum hit or line
    voiced = np.abs(vo).max(1) > 0.004
    if voiced.any():
        level = np.sqrt(np.mean(np.square(vo[voiced], dtype=np.float64)))
        vb = voiced_blocks(vo)
        # the level of the line being spoken (over about 3 s), so that a softly spoken line is kept clear as well
        w = 3 * RATE
        near = uniform_filter1d(blocks_rms(vo) * vb, w) / np.maximum(uniform_filter1d(vb.astype(float), w), 1e-3)
        local = np.where(uniform_filter1d(vb.astype(float), w) > 0.05, np.sqrt(near), level)
        cut = spread(margin_ride(blocks_rms(music, amb, sfx), np.minimum(local, level), ride(vb)), n)[:, None]
        music *= cut
        amb *= cut
        sfx *= cut
        del cut

    # each bus is written as a stem, then added into the master and let go: the master is summed in place in the
    # voice bus (the same order as vo + music + amb + sfx), so at most the four buses are held at once (each is ~270 MB
    # for a 12-minute film, and the stems, the premaster and the master are written to the same memory-backed folder)
    buses = {"vo": vo, "music": music, "amb": amb, "sfx": sfx}
    del vo, music, amb, sfx, gate
    stems, total = {}, None
    for name in ("vo", "music", "amb", "sfx"):
        bus = buses.pop(name)
        write_stem(out / f"{name}.wav", bus)
        stems[name] = live_rms_db(bus)
        if total is None:
            total = bus
        else:
            total += bus
        del bus
    total *= ramps(len(total), 0.0, 2.0)
    # the premaster (to measure the loudness) is limited as it is written, a minute at a time, and the master is
    # scaled and limited in place: no second or third copy of the mix is held
    tmp, step = out / "premaster.wav", 60 * SR
    g = limiter_gain(total, -1.0)
    with sf.SoundFile(tmp, "w", SR, 2, "FLOAT") as f:
        for a in range(0, len(total), step):
            f.write(total[a:a + step] * g[a:a + step, None])
    del g
    i, lra, pk = lufs(tmp)
    tmp.unlink()
    total *= db(target - i)
    total *= limiter_gain(total, -2.5)[:, None]     # sample peak; leaves about 1 dB for inter-sample peaks
    sf.write(out / "mix.wav", total, SR, subtype="PCM_24")
    i2, lra2, pk2 = lufs(out / "mix.wav")
    report = dict(integrated_lufs=i2, loudness_range=lra2, peak_dbfs=pk2, missing=missing, stems=stems,
                  synthesized=synthesized(tl))
    (out / "mix.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    a = ap.parse_args(argv)
    render(load_film(a.film))


if __name__ == "__main__":
    main()
