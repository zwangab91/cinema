"""The names a shot may give its ambience beds (amb=[...]) and its spot effects (sfx=[(name, at, gain), ...]).

    python -m studio.sounds                  # every name, and how it is made on this machine
    python -m studio.sounds films/<id>       # only the names the film uses; fails on a name the studio has not got

Every name here can be synthesised by studio.foley. Those in studio.samples' AMB and SFX are played from CC0 field
recordings instead when the recordings are on disk (python -m studio.fetch samples); when they are not, foley
synthesises them, and studio.mix says so in mix/mix.json ("synthesized"). The rest are synthesis only.

studio.timeline checks a film's names against these lists, so a name the studio has not got stops the export, the
timeline and the plan, not the mix. This module needs nothing beyond the standard library.
"""
import argparse
import sys

from .routes import FilmError

AMBIENCES = ["wind_soft", "wind_cold", "wind_high", "wind_strong", "wind_flight", "forest_roar", "sea_calm", "sea_swell",
             "water_lap", "water_heavy", "stream", "river", "waterfall_far", "waterfall_near", "rain_light", "rain_heavy",
             "night_insects", "birds_day", "birds_dawn", "birds_dawn_sparse", "room_hall", "room_warm", "room_cold",
             "wood_creak", "rumble_bed", "air_celestial"]
EFFECTS = ["drum_deep", "bell_temple", "bell_bronze", "chime_stone", "gong", "cloth_rustle", "gate_boom", "cup_clink",
           "whoosh_soft", "rumble_low", "gibbon", "wood_knock", "rooster", "rooster_far", "bear_roar", "dragon_moan",
           "rockfall", "thunder_far", "thunder_crack", "stone_boom", "zither_pluck", "phoenix_cry", "shatter", "heartbeat"]
KINDS = {"ambience": AMBIENCES, "effect": EFFECTS}
RECORDING, NOT_ON_DISK, SYNTHESIS = "recording", "recording not on disk", "synthesis only"


def check(film):
    """Refuse a shot's ambience or effect that the studio cannot make, naming every one and the names it can."""
    bad = []
    for s in film.all_shots():
        for name in s.get("amb") or ():
            if name not in AMBIENCES:
                bad.append(f"{s['id']}: ambience {name!r}")
        for e in s.get("sfx") or ():
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                bad.append(f"{s['id']}: effect {e!r} (an effect is (name, at_seconds, gain_db))")
            elif e[0] not in EFFECTS:
                bad.append(f"{s['id']}: effect {e[0]!r}")
    if bad:
        raise FilmError("sounds the studio has not got:\n  " + "\n  ".join(bad)
                        + f"\nambiences: {', '.join(AMBIENCES)}\neffects: {', '.join(EFFECTS)}"
                        + "\n(python -m studio.sounds lists which are recordings and which synthesis only)")


def made_by(kind: str, name: str) -> str:
    """How studio.foley makes this ambience or effect here: RECORDING, NOT_ON_DISK (a recording that is synthesised
    until it is fetched) or SYNTHESIS (no recording exists for it)."""
    from . import samples   # numpy and scipy
    table, have = (samples.AMB, samples.has_amb) if kind == "ambience" else (samples.SFX, samples.has_sfx)
    if name not in table:
        return SYNTHESIS
    return RECORDING if have(name) else NOT_ON_DISK


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m studio.sounds", description=__doc__.split("\n\n")[0])
    ap.add_argument("film", nargs="?", help="list only the names this film uses (and check them)")
    a = ap.parse_args(argv)
    used = None
    if a.film:
        from . import load_film
        film = load_film(a.film)
        try:
            check(film)
        except FilmError as e:
            print(e, file=sys.stderr)
            return 2
        shots = film.all_shots()
        used = {"ambience": {n for s in shots for n in s.get("amb") or ()},
                "effect": {e[0] for s in shots for e in s.get("sfx") or ()}}
    for kind, names in KINDS.items():
        print(f"{kind}s:")
        for name in names:
            if used is None or name in used[kind]:
                print(f"  {name:20s} {made_by(kind, name)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
