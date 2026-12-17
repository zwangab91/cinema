"""Write prompt_patch.json for the GPT Image 2.6 and Nano Banana 3 whole-film folders.

usage: python3 make_patch.py [--show ID ...]
GPT: a new opening (no "live-action historical epic", which GPT reads as "cast period actors"), an explicit
"nothing but what is described" rule, a calmer camera line, and for the heaven sequence a restrained grade.
NB3: the film's own prompt plus one line ruling out people and added buildings.
"""
import json
import pathlib
import sys

sys.path.insert(0, "/home/user/cinema")
from studio import load_film, stills  # noqa: E402

S = pathlib.Path("/tmp/claude-0/s/793216429093/scratchpad/compare/full")
film = load_film("/home/user/cinema/films/tianmu")
jobs = {name: (prompt, shot) for name, prompt, shot in stills.jobs(film)}

EMPTY = ["B11", "TITLE", "A04", "A05", "A06", "A07", "A08", "B02", "B02b", "B07", "C03", "C05", "C06", "D02", "D06", "E06"]
CAST = ["B10", "B12", "F04", "D01", "D03", "D04", "D05", "D07", "D08", "D09", "P06", "P08", "C01", "F01", "F03", "F06"]          # B04 dropped: the user prefers its first take
EMPTY += ["F02"]
PLAIN = ["B08", "E03"]                 # P01 dropped: its first take (with a roof eave in the corner) is the stronger shot                                                        # no rule on figures, only on added framing
EDITS = ["B10b", "B11b", "B12b", "C03b", "D06b", "F04b", "D03b", "D09b", "P08b"]           # second poses of retaken frames: remade from the new frame
HEAVEN = {"D02", "D03", "D03b", "D04", "D05", "D06", "D06b", "D07", "D08", "D09", "D09b"}

LEAD_EMPTY = ("Photorealistic cinematic still, Tang dynasty China. An empty shot with no people in it: "
              "the frame shows only what is described here.")
LEAD_CAST = ("Photorealistic cinematic still, Tang dynasty China. The frame shows only the figures described here "
             "and no one else.")
RULE_EMPTY = ("No people anywhere in the frame: no figures, onlookers, travellers, monks, soldiers, riders or silhouettes, "
              "not even tiny distant ones. Nothing is added that is not described: no extra buildings, pavilions, eaves, "
              "banners, flags, lanterns, curtains or branches framing the foreground.")
RULE_CAST = ("No extra figures or onlookers beyond those described, and nothing in the foreground that is not described: "
             "no eaves, banners, lanterns or curtains framing the shot.")
TAIL = ("Shot on ARRI Alexa 65 with anamorphic lenses, natural film colour, realistic textures, fine film grain, "
        "restrained and uncluttered composition. No text, no watermark.")
HEAVEN_GRADE = ("Soft warm daylight and pearl-white cloud with gentle gold accents, natural and restrained colour; "
                "any rainbow colour is only a faint, subtle tint. Realistic materials: no glitter, sparkles, "
                "iridescent sheen, starburst flares or heavy gold ornament.")
EXTRA = {
    "D01": ("Natural, balanced exposure, as in a real photograph taken in clear air high above the clouds: a soft, light sky "
            "blue overhead that pales gently toward a hazy horizon, clearly blue but not deep, saturated or electric; the clouds far below softly "
            "shaded; the stone ledge and the poet's white robe in warm, gentle sunlight with their texture and folds clearly "
            "visible. No over-bright or glowing highlights, no sun, sunburst or glare."),
    "D04": ("Four or five deities played by real Chinese actors of different ages, men and women, some young, one a "
            "white-bearded elder, each with a distinct, natural, well-proportioned face and a calm, serene expression; no two "
            "faces alike. One is close in the foreground, the others behind at different distances, so every face is large "
            "enough to be sharp and undistorted; a composition with depth."),
    "P06": ("Seen from across the water at a middle distance: the pavilion sits on the shore with the ginkgo and maple trees "
            "beside it, not as branches hanging across the top of the frame. The sky is calm deep-blue dusk with no orange "
            "or red glow, the moon small and soft above the hills."),
    "P08": ("The moon is seen only as its reflection in the wine: a small, soft, slightly blurred highlight on the dark "
            "surface of the wine, squeezed into a narrow ellipse by the angle of the bowl and broken by faint ripples, as a "
            "real reflection looks; not a crisp round white disc, and no clouds inside the bowl. The moon itself is out of "
            "frame: behind him only dark-blue night and soft out-of-focus lantern light."),
    "D07": ("The luan phoenixes are two large, believable birds with real feather structure, like giant golden pheasants with "
            "long tails, photographed as real living animals in flight; the chariot is solid carved jade and bronze with "
            "weight and wear; its two riders are real actors with natural faces, seen at a moderate distance. Light, natural "
            "colour on the birds, not pastel or painted."),
    "D09": ("The celestial beings around him are real actors, women and men of different ages with distinct, natural faces, "
            "not lookalikes, standing at a little distance behind him; their robes carry only a faint rainbow tint."),
    "F01": ("A candid moment photographed on location: natural, slightly different bowing poses among the five men, robes of "
            "muted, worn everyday silk and linen. Nothing else on the road or the shore: no buildings, horses or other people."),
    "F02": ("The deer is a real, living white deer, photographed as a wild animal with real fur, natural proportions and "
            "weight, not a sculpture, porcelain figure or CGI creature. The cliffs and waterfalls are a real gorge of the "
            "eastern Chinese mountains: no temples, pavilions, buildings or bridges anywhere."),
    "F03": ("The white deer is a real, large, sturdy deer big enough to carry a man, with real fur and natural proportions; the "
            "rider sits naturally. The peaks are the granite peaks and pines of eastern China like the real Huangshan, with no "
            "snow-capped alpine mountains."),
    "F06": ("Balanced exposure, as in a well-exposed real photograph: the sun sits low and small, a soft warm disc "
            "rather than a glaring burst; the sea of clouds is softly shaded with visible texture, not glowing white; the "
            "summit rock and pines are in gentle natural light with their detail intact."),
    "C03": ("The dragon is clearly visible and as present in the frame as the bear: its long scaled body coils half out "
            "of the dark pool in the foreground, wet scales catching the light, its head raised from the water with glowing "
            "eyes."),
    "B04": ("He glides only a hand's breadth above the water, the hem of his robe almost touching it; his reflection lies "
            "directly beneath him on the water, mirroring him, and there is no separate dark shadow shape on the water."),
    "P01": ("Seen from high above the city in clear, crisp winter air: the Daming Palace on its high terrace stands large "
            "and sharp in the middle distance, the grid of wards and snowy roofs spreading around it in clear detail, only a "
            "light mist lying in the avenues. No roof, eave, branch or building corner in the near foreground framing the "
            "shot."),
    "B08": ("Behind the porch only a soft, out-of-focus misty garden of plain green foliage: no buildings, pagodas, "
            "pavilions, lanterns or blossoms in the background."),
    "C01": ("No temples, pavilions, buildings or bridges anywhere: only natural rock, pines, mist and the stone path. The sun "
            "itself is out of frame."),
    "E03": ("Indoors in the dim bedroom of a simple country house: behind the mat only a plain wooden wall and a paper-covered "
            "lattice window with soft grey light, no view of buildings, palaces or landscape outside. The candle is short and "
            "burnt down."),
    "B11": ("The rooster is a real, living rooster photographed in the wild, with natural red, gold and bronze plumage, real "
            "feather texture and natural proportions; not a golden statue and not metallic, glowing or CGI. It is backlit by "
            "the rising sun behind it, a warm rim of light along its feathers."),
    "B10": "The sun is a large deep-orange disc just above the sea of clouds; the colour is rich but natural, as in a real dawn.",
    "B02": "The background is soft dark bokeh only: no moon, sky, window or landscape behind the flame.",
    "D06": ("The tiger is a natural white tiger with plain fur: no jewellery, collar, harness, armour, robes or ornaments, "
            "and no pearls or gems around it. The guzheng is plain dark polished wood without gold inlay."),
    "F04": ("The camera stands in the centre aisle a few paces behind the walking man, looking toward the open doors; "
            "the throne and any emperor are out of frame and nobody stands or sits in the foreground. On both sides rows of "
            "officials kneel with their foreheads touching the floor."),
}
EDIT_RULE = {
    "B10b": "Natural, realistic pre-dawn light with balanced exposure, as in a real photograph.",
    "B11b": "Keep the same natural colour and balanced exposure as the reference image.",
    "B12b": "Keep the same natural colour and balanced exposure as the reference image.",
    "C03b": ("The bear has its mouth shut and its head lowered, silent; the dragon in the pool stays exactly as it is. "
             + RULE_EMPTY),
    "F04b": "The officials keep kneeling with their foreheads to the floor; no one stands or sits in the foreground.",
    "D06b": "The tiger stays a natural white tiger with plain fur, with no jewellery or ornaments; no people anywhere.",
    "P08b": ("The reflection in the wine stays a small, soft, elongated highlight, not a round disc, and no moon appears in "
             "the sky."),
}
EDIT_CHANGE = {
    # GPT made the film's "a little above the strings" too literally: the clip between the two frames barely moved
    "D06b": [("The tiger has raised its right front paw a little above the strings with the claws spread, about to pluck them.",
              "The tiger has lifted its right front paw about its own height above the strings, claws slightly spread, in the "
              "middle of plucking them, and its head has tipped slightly down toward the strings. Its body, its posture and "
              "its left front paw resting on the strings are unchanged.")],
}
SCENE = {
    "D01": ("A boundless open sky beyond a stone threshold, endless pale sky above and below with no ground, drifting clouds "
            "far beneath, a poet in white robes standing at the edge of a cliff looking into infinity, soft celestial light, "
            "vast emptiness."),
    # the poem's "the nearer one seeming to bow" is an impression of scale, not a bent mountain
    "A08": ("Two giant granite mountains facing each other across a sea of clouds: a nearer, lower peak in the foreground and "
            "a far taller, more majestic peak beyond it in the southeast, so the nearer one seems small and humble before it. "
            "Both are natural, upright mountains with physically plausible shapes: no overhanging, leaning or bent rock. "
            "Clouds streaming sideways between them, low morning sun, epic wide shot."),
}
REAL_PEOPLE = ("It must look like a real photograph from a live-action film shot on location with real actors: natural, "
               "well-proportioned faces with real skin texture, pores and small imperfections, natural expressions; not CGI, "
               "a digital painting, an illustration or an AI-smooth look.")
REAL_SCENE = ("It must look like an actual photograph, not a digital painting, concept art or CGI render: true-to-life colour, "
              "light and materials, natural imperfections.")
PEOPLE = {"P08", "D01", "D04", "D07", "D09", "F01", "F03", "B12"}
SCENIC = {"P06", "P01", "B08", "E03", "C03"}                 # REAL (mountain) goes to the landscape frames and C01, F02, F03
LEAD_PLAIN = "Photorealistic cinematic still, Tang dynasty China. The frame shows only what is described here."
LEAD_WILD = ("A real wildlife photograph taken in the mountains of eastern China, documentary and photorealistic. No people: "
             "the frame shows only what is described here.")
NB3_RULE = ("No people anywhere in the frame, not even tiny distant figures, and no buildings, walls, jetties or boats: "
            "only what is described.")
NB3 = ["C05", "C06", "B02b"]


def scene(shot, which="still"):
    text = shot[which]
    return text[0].upper() + text[1:] + "."


SUNRISE_GRADE = ("Warm, rich sunrise light, as in a well-exposed real dawn photograph: the sun low on the horizon with soft "
                 "visible rays, the sky glowing golden-orange around the sun and shading to warm rose and soft blue above, "
                 "sunlit clouds; the foreground rock, pines and figures crisp and clearly detailed in warm side light, with "
                 "natural contrast and true-to-life saturation. Not hazy, washed out or pale, and not a blazing red or orange "
                 "cast over the whole frame; no blown-out glare or heavy lens flare.")
LANDSCAPE = {"A04", "A05", "A06", "A07", "A08"}
LEAD_LANDSCAPE = ("A real landscape photograph taken in the mountains of eastern China, documentary and photorealistic. "
                  "An empty shot with no people in it: the frame shows only what is described here.")
REAL = ("It must look like an actual photograph of a real place, not a digital painting, concept art, fantasy matte painting "
        "or CGI render: weathered granite peaks and pines like the real Huangshan mountains, true geological scale and "
        "structure, one coherent landscape rather than a mix of different terrains, soft natural atmospheric haze that pales "
        "the distant ridges, believable light and shadow, natural imperfections.")
TAIL_LANDSCAPE = ("Large-format landscape photograph, natural colour, true-to-life detail and atmospheric perspective, "
                  "fine film grain. No text, no watermark.")
EPIC_GOLD_SOFT = "Crisp morning light, soft blue shadows and warm golden highlights, natural atmospheric haze."
GRADE_FOR = {
    "A05": EPIC_GOLD_SOFT, "A06": EPIC_GOLD_SOFT, "A07": EPIC_GOLD_SOFT, "A08": EPIC_GOLD_SOFT,
    "B10": SUNRISE_GRADE, "B11": SUNRISE_GRADE, "B12": SUNRISE_GRADE,
    "D01": ("Soft natural daylight falling from one side, light clear blue and warm white, a touch of haze, light and "
            "airy but not overexposed, true-to-life saturation."),
    "D04": ("Luminous soft light in gold and pearl tones, with delicate translucent rainbow colours in the silk robes and "
            "ribbons; graceful beauty, photographed for real: natural skin, no glitter, sparkles or heavy gold ornament."),
    "P06": "Warm lantern light against a calm deep-blue dusk, natural and restrained colour, true-to-life saturation.",
    "F02": ("Soft natural morning light with gentle sunbeams through mist, true-to-life greens, natural contrast, not "
            "overexposed or glowing."),
    "F03": "Soft clear morning light, natural colour and gentle haze, true-to-life saturation, not overexposed.",
    "F01": "Clear soft morning light, natural colour, gentle long shadows.",
    "F06": ("Clear, crisp morning light: a clear mid-blue sky deepening overhead, warm gold only near the low sun, the "
            "clouds bright but with shading and texture, natural contrast and true-to-life saturation; not hazy, milky or "
            "washed out, and no glaring sunburst."),
}
TAIL_FOR = {
    "A04": TAIL_LANDSCAPE, "A05": TAIL_LANDSCAPE, "A06": TAIL_LANDSCAPE, "A07": TAIL_LANDSCAPE, "A08": TAIL_LANDSCAPE,
    "D04": ("Shot on ARRI Alexa 65 with anamorphic lenses, natural film colour, realistic textures, fine film grain, "
            "elegant composition. No text, no watermark."),
}


def grade(shot, name):
    if name in GRADE_FOR:
        return GRADE_FOR[name]
    if name in HEAVEN:
        return HEAVEN_GRADE
    return stills.GRADES.get(shot.get("grade", "neutral"), "")


def gpt(name):
    prompt, shot = jobs[name]
    if name in EDITS:
        # the film's edit prompt, with the frame's rule added before its closing line
        rule = EDIT_RULE.get(name, "")
        if name in HEAVEN:
            rule = (rule + " Keep the same restrained colour as the reference image.").strip()
        head, tail = prompt.rsplit(stills.POSE_TAIL, 1)
        for old, new in EDIT_CHANGE.get(name, []):
            assert old in head, (name, old)
            head = head.replace(old, new)
        return f"{head.rstrip()} {rule} {stills.POSE_TAIL}".replace("  ", " ")
    lead = (LEAD_LANDSCAPE if name in LANDSCAPE else LEAD_WILD if name == "F02" else LEAD_EMPTY if name in EMPTY
            else LEAD_PLAIN if name in PLAIN else LEAD_CAST)
    if shot.get("libai"):
        lead += " " + stills.REF_LEAD.strip()
    rule = RULE_EMPTY if name in EMPTY else "" if name in PLAIN else RULE_CAST
    which = "still"
    real = " ".join(x for x in [REAL if name in LANDSCAPE | {"C01", "F02", "F03", "F06", "B11", "B12"} else "",
                                REAL_SCENE if name in SCENIC else "", REAL_PEOPLE if name in PEOPLE else ""] if x)
    parts = [lead, SCENE.get(name, scene(shot, which)), EXTRA.get(name, ""), real, rule, grade(shot, name),
             TAIL_FOR.get(name, TAIL)]
    return " ".join(p for p in parts if p)


C10_EDIT = ("The same place as the reference image a few moments later, from the same angle and a little closer: the same "
            "two colossal stone doors carved with dragons and cloud patterns, in the same sheer cliff face, have now swung "
            "wide open, and blinding golden light and luminous clouds pour out through the wide gap, rays of light cutting "
            "through the dust. The same tiny man in white robes stands before the gate, seen from behind, his white robe "
            "rim-lit against the light. Keep the same doors, carvings, cliff and stone as the reference image and add "
            "nothing beside the doors: no statues, stone lions, pillars, columns or door frames, only the bare cliff face. "
            "The storm light has given way to warm golden light from the doorway. Photorealistic cinematic film still, fine "
            "film grain. No text, no watermark.")
C10 = {"prompt": C10_EDIT, "edit_of": "C09b"}
# GPT turned the whole sky gold on the first try: keep the storm, light only from the doorway
C10_GPT = {"prompt": C10_EDIT.replace(
    "The storm light has given way to warm golden light from the doorway.",
    "The sky above the cliff stays the same dark storm sky as in the reference image and the cliff face stays in cold "
    "storm light; only the light pouring from the doorway is golden, falling on the ground, the man and the inner edges "
    "of the doors."), "edit_of": "C09b"}
assert C10_GPT["prompt"] != C10_EDIT


def nb3(name):
    prompt, _ = jobs[name]
    return prompt.replace(stills.TAIL, NB3_RULE + " " + stills.TAIL)


def main():
    out = {"gpt26": {n: gpt(n) for n in EMPTY + CAST + PLAIN + EDITS}, "nb3": {n: nb3(n) for n in NB3}}
    # GPT C10: its first take is kept (lions removed by a touch-up, retouch.json)
    out["nb3"]["C10"] = C10
    # B02b is a second key frame (still2), not an edit: its scene text is the still2 one
    assert jobs["B02b"][1]["still"].lower().startswith("an enormous luminous full moon"), jobs["B02b"][1]["still"][:60]
    for model, patch in out.items():
        for n, p in patch.items():
            assert (p["prompt"] if isinstance(p, dict) else p) != jobs[n][0], n
        (S / model / "prompt_patch.json").write_text(json.dumps(patch, ensure_ascii=False, indent=1), encoding="utf-8")
        print(model, len(patch), "frames:", " ".join(patch))
    for n in sys.argv[2:] if sys.argv[1:2] == ["--show"] else []:
        for model, patch in out.items():
            if n in patch:
                print(f"\n[{model} {n}] OLD: {jobs[n][0]}\n[{model} {n}] NEW: {patch[n]}")


main()
