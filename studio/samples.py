"""Field recordings and instrument samples for the sound design.

Every recording here is CC0 (public-domain dedication): Freesound uploads as
redistributed, with per-clip licence metadata, in the FSD50K dataset.

    python -m studio.fetch samples      # -> <models>/samples/<key>.wav

``foley.amb`` and ``foley.sfx`` ask this module first and fall back to their
own synthesis when a recording is not on disk, so the film still builds with
no downloads at all.
"""
from fractions import Fraction
from functools import lru_cache

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

from . import models_dir

SR = 48000
REPO = "Fhrozen/FSD50k"      # FSD50K on the Hugging Face Hub, one wav per Freesound id

# key: (Freesound id, FSD50K split, title, uploader) — all CC0 1.0
SOURCES = {
    "wind_breeze": (407013, "dev", "Wind_Arctic_Storm_Breeze-001.wav", "erothebest"),
    "wind_howl": (407010, "dev", "Wind_Arctic_Storm_Breeze-004.wav", "erothebest"),
    "wind_low": (327771, "dev", "Wind_Heulen_Wind howling_2.mp3", "Jeffreys2"),
    "leaves": (347557, "eval", "Rustling leaves", "Kinoton"),
    "sea": (404684, "eval", "Ocean Crete .wav", "johnderekbishop"),
    "sea_night": (400660, "eval", "The Black Sea - waves' rustle", "tomattka"),
    "lake": (376796, "dev", "Gentle Waves - Quiet Beach 2", "amholma"),
    "creek": (361309, "dev", "Water_creek_fast_SilverFalls_May2016.aiff", "marcuspun"),
    "river": (420557, "dev", "River_02.wav", "MarcMatthewsMusic"),
    "rapids": (349071, "dev", "Water Flowing Through Distant Rapids 1", "Yoyodaman234"),
    "waterfall": (383732, "eval", "Huge Waterfall", "deleted_user_7146007"),
    "rain_trees": (328995, "dev", "Rain in Discovery Park Seattle WA USA Nov 2015.ogg", "davenatale"),
    "rain": (395937, "dev", "rain01.wav", "BlindRainGames"),
    "crickets": (220281, "dev", "Crickets.wav", "michaeljblake"),
    "cricket_solo": (317445, "eval", "Cricket 2.wav", "nigelcoop"),
    "birds": (398736, "dev", "birds 01.wav", "Anthousai"),
    "chorus": (431895, "dev", "Evening Chorus.m4a", "zoefitzgerald"),
    "birds_far": (427435, "eval", "Birds_Outside_2_SR.wav", "Cribbler"),
    "rooster": (371881, "dev", "161229-Four-Rooster-Calls-Bali.mp3", "Oxlaey"),
    "gong_wuhan": (240382, "eval", "Chinese Gong, finish Session 2014-06-10-29,143", "the_very_Real_Horst"),
    "bell_funeral": (329324, "eval", "funeral bell-cloche funèbre.wav", "aoristos"),
    "chime": (185822, "eval", "Single chime", "LloydEvans09"),
    "saucers": (391496, "eval", "Two Saucers 170504_1507.wav", "megashroom"),
    "steps_stone": (258004, "dev", "Walking down the mountain river (steps stones)", "DallasBass"),
    "door_heavy": (367221, "dev", "Heavy_wooden_door_close_mansion.wav", "elliottmoo"),
    "lion": (270383, "dev", "lion_growls.wav", "stratcat322"),
    "dragon": (185069, "dev", "dragonroar.wav", "juryduty"),
    "timpani": (24825, "dev", "timp64_D#_p5.flac", "spt3125"),
    "thunder_hit": (186907, "dev", "Lightning_direct_hit-Rowy101.wav", "Rowy101"),
    "thunder_peal": (243778, "dev", "peal of thunder close", "bastipictures"),
    "thunder_clap": (240228, "eval", "Thunder clap # 3.wav", "the_yura"),
    "thunder_far": (434352, "dev", "2 distant thunder claps.wav", "mattoad"),
    "cranes": (424137, "dev", "Cranes 2.wav", "straget"),
    "glass": (343756, "eval", "Glass_Smash.wav", "Brokenphono"),
    "collapse": (366090, "dev", "Tectonic Plates Collide", "benjaminharveydesign"),
}

# ambience name -> layers of (source, gain dB, high-pass Hz, low-pass Hz or 0, playback rate)
AMB = {
    "wind_soft": [("wind_breeze", 0, 90, 5000, 1.0)],
    "wind_cold": [("wind_howl", 0, 110, 0, 1.0), ("wind_breeze", -5, 200, 0, 1.12)],
    "wind_high": [("wind_howl", 0, 80, 0, 0.94), ("wind_low", -7, 45, 500, 1.0)],
    "wind_strong": [("wind_howl", 0, 60, 0, 0.82), ("wind_low", -2, 40, 700, 1.0), ("leaves", -9, 400, 0, 1.0)],
    "wind_flight": [("wind_breeze", 0, 160, 0, 1.25), ("wind_howl", -5, 220, 0, 1.1)],
    "forest_roar": [("wind_howl", 0, 90, 0, 0.88), ("leaves", -6, 300, 0, 1.0), ("wind_low", -6, 40, 600, 1.0)],
    "sea_calm": [("sea", 0, 70, 0, 1.0)],
    "sea_swell": [("sea", 0, 45, 3200, 0.8), ("wind_low", -10, 40, 300, 1.0)],
    "water_lap": [("lake", 0, 160, 6000, 1.0)],
    "water_heavy": [("sea_night", 0, 40, 1300, 0.7), ("wind_low", -8, 40, 300, 1.0)],
    "stream": [("creek", 0, 130, 0, 1.0)],
    "river": [("river", 0, 90, 0, 1.0)],
    "waterfall_far": [("rapids", 0, 90, 2600, 0.9)],
    "waterfall_near": [("waterfall", 0, 45, 0, 1.0)],
    "rain_light": [("rain_trees", 0, 220, 0, 1.0)],
    "rain_heavy": [("rain", 0, 80, 0, 1.0), ("rain_trees", -8, 150, 0, 0.9)],
    "night_insects": [("crickets", 0, 900, 0, 1.0), ("cricket_solo", -12, 1800, 0, 1.0)],
    "birds_day": [("birds", 0, 400, 0, 1.0)],
    "birds_dawn": [("chorus", 0, 600, 0, 1.0)],
    "birds_dawn_sparse": [("birds_far", 0, 700, 5500, 1.0)],
}

_STEPS = (3.77, 4.51, 5.18, 5.64, 6.17, 6.71, 7.68, 8.11)
# effect name -> variants of (source, start s, end s, options); the seed picks the variant
#   options: rate (playback speed), hp/lp (Hz), verb=(space, wet), fin/fout (fades, s), anchor (s into the sound)
SFX = {
    "rooster": [("rooster", 0.75, 2.65, dict(verb=("valley", 0.22)))],
    "rooster_far": [("rooster", 5.30, 6.90, dict(lp=3200, verb=("valley", 0.45)))],
    "gong": [("gong_wuhan", 13.40, 26.5, dict(fout=5.0, verb=("hall", 0.2)))],
    # a large bronze bell, struck once and left to hum (pitched down: a smaller bell or a bowl reads as a doorbell)
    "bell_temple": [("bell_funeral", 21.75, 28.9, dict(rate=0.7, fout=2.0, verb=("valley", 0.4)))],
    "bell_bronze": [("bell_funeral", 14.7, 21.6, dict(rate=r, fout=2.0, verb=("hall", 0.35))) for r in (0.8, 0.7, 0.9)],
    "chime_stone": [("chime", 0.03, 4.3, dict(rate=r, fout=0.6, verb=("hall", 0.4))) for r in (1.0, 0.89, 1.19)],
    "gate_boom": [("door_heavy", 0.2, 3.1, dict(rate=0.9, lp=5000, fout=0.6, verb=("valley", 0.3), anchor=0.8))],
    "cup_clink": [("saucers", 2.0, 2.85, dict(fout=0.2, verb=("room", 0.2)))],
    "wood_knock": [("steps_stone", t - 0.03, t + 0.36, dict(fout=0.08, verb=("room", 0.15))) for t in _STEPS],
    "bear_roar": [("lion", 0.30, 4.70, dict(rate=0.86, fout=0.3, verb=("valley", 0.4), anchor=0.1))],
    "dragon_moan": [("dragon", 11.2, 14.0, dict(rate=0.72, fin=0.05, fout=0.4, verb=("cave", 0.55), anchor=0.5))],
    "drum_deep": [("timpani", 15.97, 22.5, dict(rate=0.75, lp=1800, fout=2.0, verb=("hall", 0.3)))],
    "thunder_crack": [("thunder_hit", 5.25, 13.5, dict(fout=3.0, anchor=0.08)),
                      ("thunder_peal", 0.20, 9.5, dict(fout=3.0, anchor=0.15)),
                      ("thunder_clap", 1.90, 11.5, dict(fout=3.0, anchor=0.15))],
    "thunder_far": [("thunder_far", 4.6, 13.8, dict(lp=1600, fin=0.3, fout=3.0, anchor=0.5))],
    "phoenix_cry": [("cranes", 4.10, 5.90, dict(hp=500, fin=0.12, fout=0.3, verb=("valley", 0.6)))],
    "shatter": [("glass", 10.85, 12.0, dict(hp=700, fout=0.2, verb=("hall", 0.3)))],
    "rockfall": [("collapse", 0.0, 8.6, dict(fout=2.5, verb=("valley", 0.3), anchor=0.3))],
}


def path(key):
    return models_dir() / "samples" / f"{key}.wav"


@lru_cache(maxsize=64)
def load(key):
    """Mono float32 at 48 kHz, DC removed; None when the recording is not on disk."""
    import soundfile as sf
    p = path(key)
    if not p.exists():
        return None
    x, sr = sf.read(p, dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        g = np.gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x - x.mean()


def _filt(x, hp=0, lp=0):
    if hp:
        x = sosfiltfilt(butter(2, hp, "highpass", fs=SR, output="sos"), x)
    if lp:
        x = sosfiltfilt(butter(2, lp, "lowpass", fs=SR, output="sos"), x)
    return np.asarray(x, np.float32)


def _rate(x, rate):
    """Tape-speed change: rate < 1 plays slower and lower."""
    if abs(rate - 1.0) < 1e-3:
        return x
    f = Fraction(1.0 / rate).limit_denominator(60)
    return resample_poly(x, f.numerator, f.denominator).astype(np.float32)


def _seamless(x, cf=2.0):
    """Fold the end of a recording into its start so that it repeats without a seam."""
    c = int(min(cf * SR, len(x) // 4))
    w = np.sin(np.linspace(0, np.pi / 2, c, dtype=np.float32))
    y = x[:len(x) - c].copy()
    y[:c] = x[:c] * w + x[len(x) - c:] * w[::-1]
    return y


def _bed(y, n, rng, grain=9.0, cf=2.5):
    """n samples woven from long overlapping stretches taken at random places, so nothing repeats on a beat."""
    g = int(min(grain * SR, len(y) * 0.8))
    c = int(min(cf * SR, g // 3))
    w = np.ones(g, np.float32)
    w[:c] = np.sin(np.linspace(0, np.pi / 2, c, dtype=np.float32))
    w[-c:] = w[:c][::-1]
    out = np.zeros(n + g, np.float32)
    i = 0
    while i < n:
        s = int(rng.integers(0, len(y)))
        out[i:i + g] += np.take(y, np.arange(s, s + g), mode="wrap") * w
        i += g - c
    return out[:n]


# recordings with drops landing on or beside the microphone: single ticks far above the rain around them
TICKS = {"rain", "rain_trees"}


def _tame(x, over=8.0, to=4.0, gap=0.002, span=0.010):
    """Pull stray ticks down toward the sound around them.

    A tick is a burst a fraction of a millisecond long that stands more than `over` times above the
    mean level of the 10 ms on either side of it; it is brought down to `to` times that level, which
    keeps it as a drop among the others instead of the loudest sample in the film.
    """
    from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
    a = np.abs(x).astype(np.float64)
    k, g = int(span * SR), int(gap * SR)
    m = uniform_filter1d(a, k, mode="nearest")
    ref = 0.5 * (np.roll(m, g + k // 2) + np.roll(m, -(g + k // 2))) + 1e-9     # either side, the tick itself left out
    pk = maximum_filter1d(a, 2 * g)
    gain = np.where(pk > over * ref, to * ref / pk, 1.0)
    gain = uniform_filter1d(minimum_filter1d(gain, g), g)
    return (x * gain).astype(np.float32)


def has_amb(name):
    return name in AMB and all(path(k).exists() for k, *_ in AMB[name])


def _level(x, loud=0.105, peak=0.9):
    """Seat a bed by its loud moments, not its average: steady noise lands near -22 dBFS RMS,
    while sparse sounds (birdsong, lapping) keep their quiet gaps instead of being pumped up."""
    m = np.abs(x).max(1)
    hop = SR // 20
    st = np.sqrt(np.mean(m[: len(m) // hop * hop].reshape(-1, hop) ** 2, axis=1) + 1e-12)
    x = x * (loud / (np.percentile(st, 95) + 1e-9))
    pk = np.abs(x).max()
    if pk > peak:                              # rare spikes: soft-limit rather than turn the whole bed down
        x = peak * np.tanh(x / peak)
    return x.astype(np.float32)


def amb(name, seconds, seed=0):
    """Stereo bed of the given length built from real recordings, levelled like the synthetic beds."""
    n = int(seconds * SR)
    rng = np.random.default_rng(seed * 7919 + len(name))
    out = np.zeros((n, 2), np.float32)
    for key, gain, hp, lp, rate in AMB[name]:
        x = _filt(_rate(load(key), rate), hp, lp)
        head = int(0.3 * SR)                   # skip handling noise at the very start and end
        x = x[head:len(x) - head] if len(x) > 6 * head else x
        if key in TICKS:
            x = _tame(x)
        x = _seamless(x / (np.sqrt(np.mean(x ** 2)) + 1e-9))
        a = _bed(x, n, rng)
        b = _bed(x, n, rng)                    # a second, unrelated pass of the same place widens the bed
        g = 10 ** (gain / 20)
        out[:, 0] += g * (a + 0.45 * b)
        out[:, 1] += g * (b + 0.45 * a)
    return _level(out)


def has_sfx(name):
    return name in SFX and all(path(v[0]).exists() for v in SFX[name])


def sfx(name, seed=0):
    """(stereo one-shot peaking at 1.0, anchor seconds) cut from a real recording."""
    from . import foley
    key, t0, t1, opt = SFX[name][seed % len(SFX[name])]
    x = load(key)[int(max(0.0, t0) * SR):int(t1 * SR)]
    x = _filt(_rate(x, opt.get("rate", 1.0)), opt.get("hp", 30), opt.get("lp", 0))
    x = foley.fade(x, opt.get("fin", 0.004), opt.get("fout", 0.05))
    if "verb" in opt:
        x = foley.reverb(x, opt["verb"][0], opt["verb"][1])
    else:
        x = foley.stereo(x)
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32), opt.get("anchor", 0.0) / opt.get("rate", 1.0)


def fetch():
    """Download the recordings (about 60 MB) from the FSD50K mirror on the Hugging Face Hub."""
    import shutil
    from huggingface_hub import hf_hub_download
    out = models_dir() / "samples"
    out.mkdir(parents=True, exist_ok=True)
    for key, (fid, split, _, _) in SOURCES.items():
        if path(key).exists():
            continue
        p = hf_hub_download(REPO, f"clips/{split}/{fid}.wav", repo_type="dataset")
        shutil.copyfile(p, path(key))
        print("sample", key, "<-", f"freesound.org/s/{fid}", flush=True)


def credits():
    """Markdown table of the recordings, for the README."""
    rows = ["| Sound | Recording | Uploader | Source | Licence |", "|---|---|---|---|---|"]
    for key, (fid, _, title, who) in SOURCES.items():
        rows.append(f"| `{key}` | {title} | {who} | https://freesound.org/s/{fid}/ | CC0 1.0 |")
    return "\n".join(rows)


if __name__ == "__main__":
    print(credits())
