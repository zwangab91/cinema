"""The retake of the GPT-Image-2.6 film: a copy of the film with the new shots, in a folder of its own.

    python3 make_retake.py            # (re)writes /dev/shm/rt/film/tianmu and sets up /dev/shm/rt/work/tianmu

The film copy is films/tianmu with retake.json laid over it at the end of film.py: every shot's new key-frame and clip
text from the four prompt writers (/dev/shm/audit/retake/g1-g4.json), the director's decisions (the "两年后　东鲁" card
on black before P06; Li Bai from the classic portrait, about 44, weary; F05 in voice-over), the editor's notes from the
writers (grades, dropped effects, shared places) and the Tang-instrument score briefs. The repository is not changed.
"""
import json
import shutil
import subprocess
from pathlib import Path

REPO = Path("/home/user/cinema")
S = Path("/tmp/claude-0/s/793216429093/scratchpad")
G = Path("/dev/shm/audit/retake")
RT = Path("/dev/shm/rt")
FILM, WORK = RT / "film" / "tianmu", RT / "work" / "tianmu"
PORTRAIT = Path("/tmp/claude-0/-home-user-cinema/f6962f05-5f59-5402-87cf-94235f85fbe8/images/26.webp")
VOICE = S / "compare/fullsound/tianmu/voice_gemini"

LIBAI = ("Li Bai, the Tang dynasty poet, as a real Chinese actor of about 44, with the face of the portrait: a full, "
         "rounded face with a broad nose, narrow almond-shaped eyes with lifted outer corners under level brows, healthy "
         "but not young, fine lines at the corners of the eyes and a little grey at the temples, a long drooping black "
         "moustache that hangs from the corners of his mouth down past his chin and a thin wispy black goatee to mid-chest "
         "with a few grey strands; he wears a black soft gauze "
         "futou with two long soft tails hanging behind, a plain off-white round-collared Tang robe with a narrow black leather "
         "belt, and plain black boots; his expression calm, tired and inward, quietly proud")
REF_PROMPT = ("Photorealistic character reference sheet for a live-action film, made from the painted portrait in the reference "
              "image: the same man as a real actor, keeping the portrait's face, eyes, long drooping moustache, thin goatee, black "
              "futou with its two long trailing tails and white round-collared robe with the dark inner collar. Not gaunt, not thin-faced. {who}. Four views of the same actor on one sheet, "
              "side by side on a plain warm grey studio background: a front head-and-shoulders view, a three-quarter "
              "head-and-shoulders view, a profile head-and-shoulders view and a full-length standing figure. Soft even daylight, "
              "natural skin texture with pores and fine lines, real silk and gauze, sharp focus, 85mm lens. A photograph, not a "
              "painting or an illustration. No text, no labels, no borders.")
STILL_LEAD = ("Photorealistic film still from a live-action period film set in Tang dynasty China, shot on location. "
              "The frame shows only what is described here.")
STILL_TAIL = ("Shot on ARRI Alexa 65 with anamorphic lenses, natural film colour, fine film grain. It must look like a real "
              "photograph: real actors with natural skin texture, real materials, true-to-life light and colour, natural "
              "imperfections; not CGI, a digital painting, an illustration, anime or an AI-smooth look. No text, no watermark.")
GRADE_LINES = {
    "celestial": ("Clear early-morning light high above a sea of cloud: a low golden sun from the left rakes across the billows, "
                  "gilding their tops and leaving their shadowed sides cool violet-blue; overhead the sky deepens to a rich, dark "
                  "azure as at great altitude. Crisp, transparent air; rich, deep but true-to-life colour, as in a real photograph "
                  "taken at dawn from a high summit; no glow, bloom or milky haze."),
    "court_plain": "Cool, neutral pale daylight; still, clear air.",
    "epic_gold": "Crisp morning light, deep blue shadows and golden highlights, an immense, dreamlike scale, real air and real rock.",
    "vermilion": ("Warm natural sunrise light, the sky golden-orange near the low sun and soft blue above, natural contrast and "
                  "true-to-life saturation; one sun only, no lens flare."),
    "gold_burst": "Warm golden light against dark wet stone, natural exposure.",
}
GRADE = {"P01": "grey_gold", "P02": "neutral", "P03": "neutral", "P04": "neutral", "P05": "neutral", "A04": "grey_gold",
         "C10": "storm"}
# key frames made with other key frames as references: the same mountain, hall, room, friends and deer
REFS = {
    "A04": (["A05"], "The reference image shows Mount Tianmu from another shot of the film: it is the same mountain, with the "
                     "same long level crest, broad rounded summit dome at its left end, dark grey cliffs and thin waterfalls."),
    "A06": (["A05"], "The reference image shows Mount Tianmu from another shot of the film: it is the same mountain, with the "
                     "same long level crest, broad rounded summit dome at its left end, dark grey cliffs and thin waterfalls."),
    "A08": (["A05"], "The reference image shows Mount Tianmu from another shot of the film: the taller far peak is the same "
                     "mountain, with the same broad rounded summit dome and dark grey cliffs."),
    "C10": (["C09"], "The second reference image shows the same gate in the shot before: the same stone doors with their "
                     "dragon and cloud reliefs, the same cliff and the same wet stone landing."),
    "F04": (["P02"], "The second reference image shows the same palace hall in another shot of the film: the same columns, "
                     "bracket sets, floor and officials' dress; the people are placed as described here."),
    "E02": (["B01"], "The second reference image shows the same room at night in another shot of the film: the same timber "
                     "walls, lattice window, mat, wooden pillow, low table, bronze candlestick and celadon bowl."),
    "E03": (["B01"], "The second reference image shows the same room at night in another shot of the film: the same mat, "
                     "wooden pillow, low table, bronze candlestick and celadon bowl."),
    "E04": (["B01"], "The second reference image shows the same room at night in another shot of the film: the same timber "
                     "walls and lattice window onto the lake."),
    # round 7: the wide shot of the banquet is made from its close shots, so it is the same pavilion (owner: "P06和P07这是同一个亭子吗？")
    "P06": (["P07", "P08"], "The second and third reference images show this banquet closer: the same pavilion, its dark "
                            "posts, globe lanterns, ginkgo and maple, the lake behind the friend, and the same men."),
    "F01": (["P07"], "The second reference image shows his friends at the farewell banquet: they are the same men, with the "
                     "same faces, beards and robes."),
    "F03": (["F02"], "The second reference image shows the white deer from another shot of the film: it is the same animal."),
    "F06": (["F02"], "The second reference image shows the white deer from another shot of the film: it is the same animal."),
    "F07": (["F02"], "The second reference image shows the white deer from another shot of the film: it is the same animal."),
}
# the dream, from falling asleep to waking, bareheaded (the research and the director: 不为礼法所拘); the waking world
# keeps the futou. Made as his sheet again with this one thing changed (studio LIBAI_SHEETS); shots name it with "sheet"
LIBAI_SHEETS = {"dream": "he wears no futou and no cap: the black futou and its two hanging tails are gone in every view, and "
                         "his own black hair, a little grey at the temples, is combed up neatly and tied in a compact topknot on "
                         "the crown of his head, held by a plain wooden hairpin pushed through it sideways, with a few loose "
                         "strands at the temples, drawn correctly from each angle"}
FACE = [("a lean man of about 44", "a man of about 44 with a full, rounded face"),
        ("lean, about 44,", "about 44, a full, rounded face,"), ("about 44, lean,", "about 44, a full, rounded face,")]
SFX_DROP = {"B02": {"whoosh_soft"}, "C05": {"thunder_far"}, "E01": {"shatter"},
            # no CC0 recording of a stone chime; the stand-in read as a bicycle bell (AST), and over the river it was out of place
            "P02": {"chime_stone"}, "P04": {"chime_stone"}, "E07": {"chime_stone"},
            # the retaken P05 keeps the gate open ("nothing closes behind him"): a door boom with no door moving
            "P05": {"gate_boom"}}
# Spot effects re-timed to the retaken clips (they were timed for the first clips). Each time is read off the new cut,
# frame by frame (round 5, fs/r5_checks): the moment the cup, tooth, paw or door makes contact, the beak or jaw opens.
SFX_SET = {
    "P07": [("cup_clink", 1.37, -10)],                                    # cup set down on the table at 1.33 s (was 0.58: mid-air)   # mended clip: 25/24 later
    "B08": [("wood_knock", 5.38, -15), ("wood_knock", 8.12, -10)],        # round 6 clip (mended): the board's corner meets the stone at 5.375 s, laid flat at 8.125 s
    "B11": [("rooster", 2.45, -8), ("rooster_far", 7.6, -14)],            # beak open 2.5-4.2 s (was 0.6: before the crow); under the line now (round 6)
    "A05": [("drum_deep", 0.21, -7), ("gong", 0.25, -12)],             # 天姥连天: the hit after a quiet A04, 3 dB softer (round 6: a 13 dB step)
    "C07": [("thunder_crack", 0.29, -1), ("thunder_crack", 5.25, -5), ("thunder_crack", 7.55, -4)],   # round 7 take, mended: the flashes peak at 5.21 and 7.50 s (frames 125, 180); 0.29 is the flash cut in
    "C03": [("bear_roar", 2.6, -4), ("dragon_moan", 5.8, -5)],            # jaws open from 2.5 s to 8.7 s (was 0.5)
    "C10": [("stone_boom", 0.21, 0), ("rumble_low", 0.25, -4), ("bell_bronze", 6.5, -8)],   # round 7: the cut enters 2.0 s in; the doors part 0.17 s after it (were at 2.21 s)
    "D06": [("zither_pluck", 1.1, -8), ("zither_pluck", 3.9, -9)],        # paw on the strings at 1.1 and 3.9 s (was 1.0, 2.54)
}
BLANK = dict(pose2=None, pre2=None, still2=None, strike=None, face=None, recede=None, sun=None, match2=False, fx=[], reuse=None)
FIELDS = ("still", "video", "motion", "cam", "sound", "libai")


# the reviewers' fixes, round by round: fixes.json {shot: {"replace": [[old, new]], "add": text, "grade": name,
# "video": text, "motion": text, "cam": name, "video_replace": [[old, new]]}}
FIXFILE = Path(__file__).with_name("fixes.json")
FIXES = json.loads(FIXFILE.read_text(encoding="utf-8")) if FIXFILE.exists() else {}


CLIP_RETAKES = {k: v for k, v in json.loads((Path(__file__).with_name("clip_retakes.json")).read_text()).items()
                if not k.startswith("_")} if Path(__file__).with_name("clip_retakes.json").exists() else {}


def apply_fix(sid, p, f):
    # whole texts first, then what is added, then the replacements (which may reword an earlier round's added sentence)
    for k in ("still", "video", "motion", "sound"):
        if f.get(k):
            p[k] = f[k]
    if f.get("add"):
        p["still"] = p["still"].rstrip() + " " + f["add"]
    for field, key in (("still", "replace"), ("video", "video_replace"), ("motion", "motion_replace")):
        for a, b in f.get(key, []):
            assert a in p[field], (sid, field, a)
            p[field] = p[field].replace(a, b)
    for k in ("grade", "cam", "trans", "ref_lead", "sheet"):
        if f.get(k):
            p[k] = f[k]
    if f.get("clip_in"):  # the edit starts the clip this many frames in (the step from the key frame to the model's own picture)
        p["clip_in"] = int(f["clip_in"])
    for k in ("vo_at", "dur"):   # round 6: where the line starts in the shot, the shot's length
        if f.get(k):
            p[k] = float(f[k])
    if f.get("sub_top"):         # round 6: the line at the top of the frame (the action is at the bottom)
        p["sub_top"] = True
    if f.get("pose2"):           # round 6: the pose the clip ends on (an edit of the key frame); a first-last clip
        p["pose2"] = list(f["pose2"])
    if "amb" in f:      # ambience beds (names); a list, may be empty: recordings in place of the synthesised beds
        p["amb"] = list(f["amb"])
    if f.get("flip"):            # round 7: the clip mirrored in the edit (P06, for the pavilion scene's screen direction)
        p["flip"] = True
    if f.get("fix_sheet"):       # round 7: the retouch is a face fix and gets his sheet (a look name, or true) with the frame
        p["fix_sheet"] = f["fix_sheet"]
    for k in ("libai", "reuse"):     # may be false: the fairyland went back to its original frames (D08 without him)
        if k in f:
            p[k] = f[k]
    # the clip review's notes for a retake (own/retake/clip_retakes.json): what the new take must avoid, added to the
    # clip's prompt, so that the retake is a new request steered away from the fault the review found
    note = CLIP_RETAKES.get(sid)
    if note:
        p["video"] = p["video"].rstrip() + " " + note


def shots_patch(film_shots: dict) -> tuple[dict, dict]:
    new = {s["id"]: s for g in ("g1", "g2", "g3", "g4") for s in json.loads((G / f"{g}.json").read_text())}
    assert set(new) == set(film_shots), set(new) ^ set(film_shots)
    out, gloss = {}, {}
    for sid, n in new.items():
        old = film_shots[sid]
        p = dict(BLANK, **{k: n[k] for k in FIELDS})
        for a, b in FACE:            # his face is the portrait's, full and rounded, not the old "lean" one
            p["still"] = p["still"].replace(a, b)
        if n.get("trans"):
            p["trans"] = n["trans"]
        if "card" in n:
            p["card"] = list(n["card"]) if n["card"] else None
        if n.get("gloss"):
            key = old["gloss"] or ("yunzhijun" if sid == "D05" else sid.lower())
            gloss[key] = list(n["gloss"])
            p["gloss"] = key
        if sid in GRADE:
            p["grade"] = GRADE[sid]
        if sid in SFX_DROP:
            p["sfx"] = [x for x in old["sfx"] if x[0] not in SFX_DROP[sid]]
        if sid in SFX_SET:
            p["sfx"] = [list(x) for x in SFX_SET[sid]]
        if sid in REFS:
            p["refs"], note = REFS[sid]
            p["still"] = p["still"].rstrip() + " " + note
        apply_fix(sid, p, FIXES.get(sid, {}))
        out[sid] = p
    out["D04"]["gloss"] = None                      # 云之君 is spoken in D05: its note goes there
    out["F05"]["say"] = None                        # 使我不得开心颜 in voice-over, no lip movement
    out["P06"]["black"] = 4.3                       # the "两年后　东鲁" card stands on black between P05 and P06 (3.0
                                                    # until round 6: readable for only about 1.4 s; 4.3 keeps M1, a 81.8 s take)
    out["P06"]["trans"] = "fade_in"
    return out, gloss


def cues_patch(film) -> dict:
    briefs = {}
    exec((S / "own/review_gpt/briefs.py").read_text(), briefs)
    fix = json.loads((S / "own/retake/music_fix.json").read_text())    # round 2 of the score's briefs
    plain = set(fix.get("PLAIN", ()))       # keyword prompts that name no instrument to leave out
    return {cid: {"prompt": (fix["cues"][cid] + ("" if cid in plain else " " + fix["EXCLUDE"])) if cid in fix["cues"] else b["prompt"],
                  "bpm": b["bpm"], "key": b["key"]}
            for cid, b in briefs["CUES"].items() if cid in {c["id"] for c in film.CUES} | {"M7b"}}


PATCH = '''

# ---------------------------------------------------------------------------------------------------------------------
# The retake (written by own/retake/make_retake.py): retake.json laid over the film above.
# ---------------------------------------------------------------------------------------------------------------------
import json as _json
import pathlib as _pathlib

_R = _json.loads((_pathlib.Path(__file__).with_name("retake.json")).read_text(encoding="utf-8"))
LIBAI, REF_PROMPT, LIBAI_PICTURE = _R["LIBAI"], _R["REF_PROMPT"], _R["LIBAI_PICTURE"]
STILL_LEAD, STILL_TAIL, GRADE_LINES = _R["STILL_LEAD"], _R["STILL_TAIL"], _R["GRADE_LINES"]
GLOSS = {**GLOSS, **{k: tuple(v) for k, v in _R["gloss"].items()}}
LIBAI_SHEETS, RETOUCH = _R["LIBAI_SHEETS"], _R["RETOUCH"]
for _act in SHOTS.values():
    for _s in _act:
        _s.update(_R["shots"][_s["id"]])
        if _s["card"]:
            _s["card"] = tuple(_s["card"])
CUES = [dict(_c, **_R["cues"].get(_c["id"], {})) for _c in CUES]
# the storm's drums stop at the gate: 洞天石扉，訇然中开 (C09-C10) has a cue of its own, awe rather than battle
_i = next(_k for _k, _c in enumerate(CUES) if _c["id"] == "M7")
# (a 3 s crossfade: cut off at full level in 1.5 s, the loudest cue of the film was heard as a chop)
CUES[_i] = dict(CUES[_i], last="C08", tail=3.0, fout=3.0)
CUES.insert(_i + 1, dict(id="M7b", first="C09", last="C10", gain=1.0, fin=2.5, tail=3.0, fout=3.0,
                         mood=["mysterious and suspenseful", "heavenly and ethereal"], **_R["cues"]["M7b"]))
# the finale (M10) plays its own composed close (last chord 89 s into the piece, gone by 93.5 s) under M11's quiet
# opening, and M11's first full entry comes as that chord dies away. Faded out at 653.5-660.5, M10 lost its close and
# the two left a 3 s hole at about -50 dB before that entry (starting M11 later instead left 7 s of its quiet opening alone)
_j = next(_k for _k, _c in enumerate(CUES) if _c["id"] == "M10")
CUES[_j] = dict(CUES[_j], tail=9.5, fout=3.0)
# round 6: M3 came in over 0.03 s on the A05 cut, a 13 dB step after A04's quiet end; 0.6 s keeps the attack
_m = next(_k for _k, _c in enumerate(CUES) if _c["id"] == "M3")
CUES[_m] = dict(CUES[_m], fin=0.6)
'''


def main():
    import sys
    sys.path.insert(0, str(REPO))
    from studio import load_film
    film = load_film(REPO / "films/tianmu")
    FILM.mkdir(parents=True, exist_ok=True)
    for name in ("screenplay.md", "shots.json", "subtitles.srt"):
        shutil.copy2(REPO / "films/tianmu" / name, FILM / name)
    (FILM / "film.py").write_text((REPO / "films/tianmu/film.py").read_text(encoding="utf-8") + PATCH, encoding="utf-8")
    shots, gloss = shots_patch({s["id"]: s for s in film.all_shots()})
    data = dict(LIBAI=LIBAI, REF_PROMPT=REF_PROMPT, LIBAI_PICTURE="cast/libai.png", STILL_LEAD=STILL_LEAD,
                STILL_TAIL=STILL_TAIL, GRADE_LINES=GRADE_LINES, gloss=gloss, shots=shots, cues=cues_patch(film),
                LIBAI_SHEETS=LIBAI_SHEETS, RETOUCH={k: f["retouch"] for k, f in FIXES.items() if f.get("retouch")})
    (FILM / "retake.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    # the work folder: the portrait, the Gemini recitation, the settings
    (WORK / "cast").mkdir(parents=True, exist_ok=True)
    if not (WORK / "cast/libai.png").exists():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(PORTRAIT), str(WORK / "cast/libai.png")], check=True)
    if not (WORK / "voice").exists():
        (WORK / "voice").mkdir()
        shutil.copytree(VOICE / "parts", WORK / "voice/parts")
        shutil.copy2(VOICE / "voice.json", WORK / "voice/voice.json")
    prod = WORK / "production.json"
    if not prod.exists():
        prod.write_text(json.dumps({
            "production_approved": True,
            "image_model": "fal:gpt-image-2.6", "clip_model": "gemini:gemini-omni-1.2-flash",
            "speech_model": "gemini:gemini-3.8-flash-tts", "music_model": "gemini:lyria-3-pro-preview",
            "speech_takes": 1, "music_takes": 1,
            "budgets": {"gemini_usd": 200.0, "fal_usd": 60.0}, "budget_usd": 260.0}, indent=1) + "\n")
    print("film:", FILM, "\nwork:", WORK)


if __name__ == "__main__":
    main()
