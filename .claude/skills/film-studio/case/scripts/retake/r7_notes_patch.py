"""Round 7: the owner's 22 notes written into fixes.json (old copy: /dev/shm/rt/fs/fixes.round7_notes_pre.json).

Each change answers one note (notes/owner_notes_r7.md); nothing else in a shot is touched ("change only what the note
asks", the lesson of D01). Run once: python3 r7_notes_patch.py
"""
import json
from pathlib import Path


class Text(str):
    """str.replace that fails when the text to replace is not there"""
    def replace(self, a, b, *n):
        assert a in self, a[:80]
        return Text(str.replace(self, a, b, *n))

FIX = Path(__file__).with_name("fixes.json")
f = json.loads(FIX.read_text(encoding="utf-8"))

KEEP = "Everything else in the frame stays exactly as it is"
# 谢公屐: B08 draws the front tooth for the climb (上山则去前齿), so from B09 on each clog stands on the heel tooth alone
ONE_TOOTH = ("On both feet his wooden climbing clogs now have only one tooth: a single crosswise wooden tooth under the "
             "heel; the front tooth under the ball of the foot is gone, so the front half of each wooden sole has nothing "
             "under it and sits low and flat, the toe end nearly touching the ground, while the heel stands raised on its "
             "one tooth. The same white cloth socks and black cloth straps")
FACE = ("Li Bai's face is the face of the man in the second reference image (the character sheet), seen from this "
        "angle: a man of about 44 with a full, rounded face, broad soft cheeks, a broad nose and narrow almond eyes, fine "
        "lines at the eyes and a little grey at the temples, a long, thin drooping moustache whose two ends hang below "
        "his chin, and a thin, sparse, wispy goatee of long straight hairs hanging to mid-chest")

# 17: clogs. B09: an edit of the frame in place.
f["B09"]["retouch"] = ONE_TOOTH + ". " + KEEP

# 3 + 17: B10. The arm stretched back to the rock comes to rest; the clogs as above. The clip no longer asks for a hand
# on the rock.
f["B10"]["retouch"] = ("The arm that reaches back to touch the rock face behind him now hangs relaxed at his side, the "
                       "hand loose by his thigh, the wide sleeve falling naturally; he stands at ease. " + ONE_TOOTH +
                       ". His face, the light, the sun, the sea and everything else in the frame stay exactly as they are")
f["B10"]["video"] = Text(f["B10"]["video"]).replace("stands in profile on the ledge, one hand on the rock,",
                                              "stands at ease in profile on the ledge, his arms relaxed at his sides,")

# 4 + 17: C01, his face from the dream sheet, and the clogs.
f["C01"]["retouch"] = FACE + "; his topknot and wooden hairpin as they are. " + ONE_TOOTH + ". " + KEEP
f["C01"]["fix_sheet"] = "dream"

# 19: B06, the eave drip goes; the eaves stay still.
f["B06"]["video_replace"] = f["B06"].get("video_replace", []) + [["Mist threads through the bamboo; a drop falls from the eaves.",
                                                                  "Mist threads through the bamboo; the eaves stay still."]]
f["B06"]["motion_replace"] = [["mist drifts through the bamboo; a drop falls from the eaves.",
                               "mist drifts through the bamboo."]]

# 22: P04 re-lit, so he sits in the gallery's own light.
f["P04"]["retouch"] = ("Li Bai is lit by the same soft, diffuse overcast daylight as the gallery and the man with the "
                       "tray: soft, low-contrast light from the open courtyard at the left, gentle shadows on his face "
                       "and robe, no bright frontal light; his off-white robe a little dimmer and greyer in the shade of "
                       "the eaves, the same exposure, colour, softness and slight depth of field as the scene around him, "
                       "his edges as soft as the eunuch's, so he stands naturally in the gallery. His pose, face, "
                       "expression and size, and everything else in the frame, stay exactly as they are")

# 21: P02, a real court and an emperor whose face can be read.
f["P02"]["add"] = ("His robe is plain undyed off-white linen with no woven or printed pattern. Outside the doors only "
                   "blossoming trees and a plain timber railing; no stone balustrade. The officials are real men, real "
                   "extras on a real set, each one different: ages from thirty to seventy, thin and stout, some with "
                   "grey beards, some clean-shaven, weathered skin, robes creased and hanging differently, their bows a "
                   "little uneven, some deeper, some shallower; no two alike, nothing doll-like or mannequin-like. At "
                   "the far end, on a low raised dais (a platform, not a chair) at the centre of the far wall, the "
                   "emperor sits upright in an ochre-yellow round-collared robe and black futou, a man of about sixty "
                   "with a grey beard, his face lit by the daylight and clearly readable even at this distance: eyes, "
                   "nose, mouth and beard plain to see.")
f["P02"]["replace"] = [["the far rows soft in haze", "the far rows a little softer but clear"]]

# 9: D01, round 5's frame and clip (production.json prompts pin both to the exact texts sent then); only his face is
# corrected on the frame, from the dream sheet.
f["D01"]["retouch"] = FACE + "; his topknot and hairpin, his pose, robe and the light as they are. " + KEEP
f["D01"]["fix_sheet"] = "dream"

# 7: C09, the earlier composition the owner showed (attempt 636673879a07, made with REF_libai; prompt pinned in
# production.json), then the futou turned into the dream topknot.
f["C09"].pop("sheet", None)
f["C09"]["retouch"] = ("Li Bai, seen from behind, wears no futou and no cap: the black futou and its two hanging tails are "
                       "gone, and his own black hair is combed up and tied in a compact topknot on the crown of his head, "
                       "held by a plain wooden hairpin pushed through it sideways, as on the second reference image. His "
                       "size, place, pose and robe, the doors, the cliff and the light, and " + KEEP[0].lower() + KEEP[1:])
f["C09"]["fix_sheet"] = "dream"

# 8 (with 7): C10 opens in the same, earlier composition.
f["C10"]["still"] = (
    "Night after the storm, the same gate as the shot before, seen from the same side with the camera a little closer: "
    "two colossal stone doors set deep in a rough-hewn frame under a rock overhang at the foot of a sheer granite cliff, "
    "the cliff and the overhang framing them, carved in worn low relief with coiling dragons and cloud scrolls exactly "
    "as in the shot before; wet, dark grey, lichened; the two leaves of exactly equal width. The doors are still shut; "
    "down the narrow seam between them, at the exact centre of the gate, runs a thin line of warm golden light. Li Bai "
    "stands on the broad wet stone landing before the left door leaf, seen from behind, left of centre, full figure "
    "about a third of the frame's height, looking up at the doors; bareheaded, his black hair tied up in a compact "
    "topknot held by a plain wooden hairpin, in his plain off-white round-collared robe, still damp from the storm, a "
    "narrow black leather belt and black boots. The bottom quarter of the frame is empty wet stone landing with the "
    "long reflection of the seam of light. Dust hangs in the air; dim cold blue light. No open doors, no gold or bronze "
    "doors, no waterfalls, no golden clouds, no sword, no other figures. The second reference image shows the same gate "
    "in the shot before: the same stone doors with the same dragon and cloud reliefs and leaf widths, the same cliff, "
    "the same overhang and the same wet stone landing, with him standing before the doors.")
f["C10"]["video"] = (Text(f["C10"]["video"]).replace("Li Bai, small, seen from behind,", "Li Bai, seen from behind,")
                     .replace("titanic carved stone doors", "the colossal carved stone doors under the rock overhang")
                     .replace("he stays at their foot, small against them;", "he stays where he stands, dwarfed by them;"))
f["C10"]["pose2"][0] = Text(f["C10"]["pose2"][0]).replace("around his small dark figure", "around his dark figure")

# 11 + 12: E01, its own key frame (no more D09's frame and toast at its head), his face from the dream sheet.
f["E01"]["reuse"] = False
f["E01"].pop("clip_in", None)
f["E01"]["replace"] = f["E01"].get("replace", []) + [
    ["raising a pale green jade cup just above eye level in his right hand, his eyes shining, a restrained quiet smile "
     "under his moustache.",
     "holding a pale green jade cup at chest height in his right hand; his smile is just fading as he looks up and to the "
     "side, as if at a cold wind rising. His face is exactly the face on the reference sheet: a man of about 44 with a "
     "full, rounded face, broad soft cheeks, a broad nose and narrow almond eyes, a little grey at the temples."]]
f["E01"]["video_replace"] = f["E01"].get("video_replace", []) + [
    ["Continuing from the first frame: Li Bai among the immortals, his jade cup raised.",
     "Li Bai among the immortals, his jade cup at his chest."],
    ["His laughter breaks off and his face turns to alarm,", "His smile is gone and his face turns to alarm,"]]

# 14: F03, his face (the sword retouch is already in the frame); the frame is edited, nothing else changes.
f["F03"]["retouch"] = FACE + ", as much of it as this angle shows; his futou, bundle, sword, the deer and " + KEEP[0].lower() + KEEP[1:]
f["F03"]["fix_sheet"] = True

# 15: P07, the friend's face: a Han Chinese scholar. The lip sync is redone from this frame.
f["P07"]["retouch"] = ("The friend in dark blue at the left, raising the cup, has a clearly Han Chinese face: a man of "
                       "about fifty from northern China with a broad, flat face, high flat cheekbones, a low, broad nose "
                       "bridge and a rounded nose tip, narrow single-lidded dark eyes set shallow under a smooth brow, "
                       "warm light-olive skin; his short, full, square-cut black-and-grey beard, his sad and gentle "
                       "look, his pose, cup, robe and futou as they are. " + KEEP)

# 16: P06, the wide shot of the same pavilion as P07 and P08: their globe lanterns, ginkgo, maple, floor seating and the
# lake behind the friend, Li Bai at the right with his back to us (P07's side of the line). Made with P07 and P08 as
# references (make_retake REFS).
f["P06"]["still"] = (
    "An autumn night in Donglu, outside a country town. A wide shot from the landward side, a little above eye level, "
    "of an open timber pavilion in Tang style standing at the edge of a broad lake: a low, broad hipped roof of plain "
    "grey tiles on dark unpainted wooden posts, open on all sides. Beyond it the dark lake stretches to low hills on the "
    "far shore; one full moon hangs over the hills at the upper left, deep blue night sky, a few stars, moonlight lying "
    "on the water. A big golden ginkgo arches over the pavilion's roof, its lowest leaves lit warm by the lanterns, and "
    "a red maple stands at the right; dry reeds along the shore. Under the eaves hang large round paper lanterns "
    "glowing warm orange, the same globe lanterns as in the reference images, and they light the inside warmly. "
    "Inside, the friends sit on mats on the floor around low lacquer tables, no chairs: at the centre the friend in "
    "dark blue sits facing the camera across a low table from Li Bai, who sits at the right of the table with his back "
    "to us, the one figure in off-white; behind the friend sit the white-bearded elder in brown and a round-faced man "
    "in dull crimson; three or four more friends in muted green and grey sit further left. Every man wears the black "
    "soft futou with its two soft tails, every robe a round collar. At this distance the men are small, warm-lit "
    "figures whose faces cannot be made out; celadon ewers and bowls stand on the tables. No women, no servants, no one "
    "standing, no lights or buildings on the hills, no falling leaves, no floodlit trees. The second and third "
    "reference images show this banquet closer: the same pavilion, its dark posts, globe lanterns, ginkgo and maple, "
    "the lake behind the friend, and the same men in the same robes.")
f["P06"]["video"] = (
    "An autumn night: the open, lantern-lit pavilion stands at the edge of the lake under the golden ginkgo, the dark "
    "water and the moonlit hills beyond it. The globe lanterns sway very slightly and their light flickers softly; a "
    "thin mist drifts low over the lake; the ginkgo's leaves stir in a faint breeze. Inside, the friends stay seated on "
    "the floor at the low tables; the friend in dark blue talks quietly to Li Bai, who sits with his back to us at the "
    "right, and now and then one of the others tilts his head or lifts a cup. Every man keeps his black futou and his "
    "place. The moon stays fixed. No leaves fly through the air. A single continuous take with no cuts, no dissolves "
    "and no transitions.")
f["P06"]["motion"] = "The lanterns flicker, mist drifts on the lake and the ginkgo stirs; the friends talk quietly at the tables."
f["P06"].pop("flip", None)

# 2: B03-B05, a carefree drift on the wind (御风而行) in place of the "Superman" dive: upright, loose, serene.
DRIFT = ("drifts on the night wind as if standing on the air, his body upright and leaning back a little, completely at "
         "ease: one hand resting lightly at his belt, the other arm hanging loose, both wide sleeves and the hem of his "
         "robe floating and billowing softly around him, his feet together hanging naturally below him, toes pointing "
         "down; his face calm and content, eyes half closed with quiet pleasure, the faint start of a smile under his "
         "moustache, like a man carried along in a pleasant dream")
f["B03"] = {**{k: v for k, v in f["B03"].items() if k not in ("retouch", "replace", "add", "video_replace", "motion_replace")}, "sheet": "dream",
            "still": (
    "Night above Mirror Lake. Seen from behind and a little to the side, a little above, Li Bai, bareheaded, his black "
    "hair tied up in a compact topknot held by a plain wooden hairpin, in his plain off-white round-collared robe, a "
    "narrow black leather belt and black boots, " + DRIFT + ". A full man's height of open air (about two metres) lies "
    "between his boots and the calm water. He fills about a third of the frame height, left of centre. Ahead, upper "
    "right, the full moon hangs low over dark hills on the far shore, small, about one-fiftieth of the frame width, "
    "softened by thin haze. The moon is the only light on him: his back and robe in deep blue shadow, with only a thin "
    "silver rim along his shoulders, sleeves and topknot. A broken path of moonlight runs across the rippled water "
    "toward him; directly beneath him lies his dark reflection, broken by the ripples. Exactly one moon. No ribbons, no "
    "scarf, no loose hair, no glow, no arms stretched forward or back."),
            "video": (
    "Night. Seen from behind, Li Bai, bareheaded, his hair in a topknot, in his white robe, drifts slowly forward toward "
    "the low full moon about a man's height above the water, upright and at ease, one hand at his belt, the other arm "
    "loose, as if the wind carries him. The camera follows at his speed, so he stays the same size while the ripples "
    "slide past beneath him and the far hills draw slowly nearer. His sleeves and robe hem float and billow softly; he "
    "sways a little with the wind and turns his head slightly to take in the lake, serene. He never stretches his arms "
    "out, never dives forward and never touches the water. A single continuous take with no cuts, no dissolves and no "
    "transitions."),
            "motion": "He drifts forward upright and at ease above the water; his sleeves and robe float softly; the ripples slide past below."}
f["B04"] = {**{k: v for k, v in f["B04"].items() if k not in ("retouch",)}, "sheet": "dream"}
b04 = f["B04"]
b04["replace"] = b04.get("replace", []) + [
    ["body inclined forward, arms loosely back along his sides, sleeves and robe hem streaming behind.", DRIFT + "."],
    ["His face, in profile, looks down at the water in quiet astonishment, mouth closed:",
     "His face, in profile, looks down at the water with quiet wonder and pleasure:"]]
b04["video_replace"] = b04.get("video_replace", []) + [
    ["glides from left to right just above the water, body inclined forward, arms loosely back, looking down in quiet wonder.",
     "drifts from left to right just above the water, upright and at ease, one hand at his belt, the other arm loose, his "
     "sleeves floating softly, looking down at the moon's reflection with quiet pleasure."],
    ["never spreads his arms and never lifts his chin.", "never stretches his arms out and never dives forward."]]
f["B05"] = {**{k: v for k, v in f["B05"].items() if k not in ("retouch",)}, "sheet": "dream"}
b05 = f["B05"]
b05["replace"] = b05.get("replace", []) + [
    ["in his black futou and white round-collared robe (opaque cloth), with a black leather belt and black boots, the two "
     "black futou tails streaming behind, his body inclined well forward, almost horizontal (about 30 degrees up from "
     "level), legs straight and together, trailing behind him with the boot toes pointing back, never upright and never "
     "with feet hanging down, arms relaxed at his sides.",
     "bareheaded, his black hair tied up in a compact topknot held by a plain wooden hairpin, in his white "
     "round-collared robe (opaque cloth), with a black leather belt and black boots; he " + DRIFT + "."],
    ["along his shoulders, sleeves, futou and its tails;", "along his shoulders, sleeves and topknot;"]]
b05["video_replace"] = b05.get("video_replace", []) + [
    ["flies up the valley above the winding stream, leaning far forward on the wind at exactly the angle he has in the "
     "first frame, his legs trailing behind him and his arms relaxed at his sides. He holds that same flying pose for the "
     "whole shot: he never swings upright, never stands, never walks and never touches the water.",
     "drifts up the valley above the winding stream, upright and at ease as in the first frame, one hand at his belt, the "
     "other arm loose, his sleeves floating softly, carried by the wind like a man in a pleasant dream. He keeps that "
     "relaxed, upright pose for the whole shot: he never dives forward, never stretches his arms out, never walks and "
     "never touches the water."]]
b05["motion_replace"] = b05.get("motion_replace", []) + [
    ["He flies on up the valley at a constant height above the water, leaning forward at the same angle the whole time;",
     "He drifts on up the valley at a constant height above the water, upright and at ease the whole time;"]]

# 5: C03, the dragon seen in the pool, held to what the models can keep steady (a first-last clip, little motion).
f["C03"]["retouch"] = ("In the black pool in the foreground, just beneath the dark surface, a huge Chinese dragon is "
                       "half seen: long, dark, scaled coils curve through the water, and its head, with a long snout, "
                       "two backswept antlers and long whiskers, lies just under the surface near the falls, its one "
                       "visible eye a dull amber glint; the water's sheen swells over its back and spray falls on it. "
                       "Real water and a real-looking creature, mostly hidden. The bear, the waterfall, the light and " +
                       KEEP[0].lower() + KEEP[1:])
f["C03"]["pose2"] = ["the dragon's coils have turned a little in the pool and its head has risen just to the surface: "
                     "the top of its head, its antlers and its snout break the water, which streams and foams around "
                     "them, its jaws parted as it roars; most of its body stays under the dark water. The bear on the "
                     "ledge has lifted its head and roars. The waterfall, the gorge and the camera are exactly as before",
                     5.0]
f["C03"]["video"] = (
    "Night in the rock gorge beside the waterfall. The black bear on the ledge lifts its head and roars, its mouth "
    "opening wide and closing again. In the black pool the dragon's dark coils turn slowly beneath the surface, and its "
    "head rises just to the surface, its antlers and snout breaking the water, which foams and streams around them, its "
    "jaws parting in a roar; it never climbs out of the water, and its shape stays the same from the first frame to the "
    "last. The waterfall pours steadily into the pool; spray falls and mist drifts over the water. The camera stays "
    "still. A single continuous take with no cuts, no dissolves and no transitions.")
f["C03"]["motion"] = "The bear roars; in the pool the dragon's coils turn and its head rises to the surface, roaring; the falls pour on."
f["C03"]["cam"] = "static"

# 6: C07, one light for him and the storm, real rain on him.
f["C07"]["retouch"] = ("Li Bai is lit by the storm itself, as dark as the rocks around him: almost a silhouette "
                       "against the bright clouds, only a thin cold blue-white rim from the hidden flash along his "
                       "shoulders, topknot and raised arm. His robe is soaked through, dull and dark grey, heavy and "
                       "clinging to his back and legs. Rain falls on him and bounces off his shoulders, water streams "
                       "off his sleeve and hem, rain splashes on the wet rock at his feet, and rain streaks pass between "
                       "him and the camera, as everywhere in the frame. His pose, size, place and topknot, the peaks, "
                       "the clouds and " + KEEP[0].lower() + KEEP[1:])
f["C07"]["video"] = Text(f["C07"]["video"]).replace(
    "Rain sweeps sideways across the frame and the clouds churn.",
    "Rain sweeps sideways across the frame and onto him, bouncing off his shoulders and splashing on the rock at his "
    "feet; water runs off his soaked robe; the clouds churn. He stays as dark as the rocks, lit only at the edges.")

# 6: C08, real rain and real-scale motion.
f["C08"]["retouch"] = ("The rain is real heavy rain: thin fast streaks of different lengths, some soft and out of focus "
                       "near the camera, water running down his face and dripping from his beard and sleeve, splashes "
                       "bouncing off the boulder and his shoulders. His robe is soaked matte linen, dark and heavy, "
                       "with no gloss or plastic sheen. His face, pose, the landslide and " + KEEP[0].lower() + KEEP[1:])
f["C08"]["video"] = (Text(f["C08"]["video"])
    .replace("From the first second the three great slabs tip outward off the crest and fall, faster and faster, down "
             "the face of the far ridge; within two to three seconds they crash onto the slopes below",
             "From the first second the three great slabs, each the size of a temple hall and far away, tip outward off "
             "the crest and fall down the face of the far ridge at the slow, heavy pace of huge things seen from afar, "
             "taking about four seconds to reach the slopes below, where they crash")
    .replace("He reacts: he flinches at the first impact, sways a little and steadies himself with his braced hand, "
             "breathing hard, his squint tightening, arm still raised, mouth shut.",
             "He reacts as a real man would, small and natural: at the first impact he turns his face a little away "
             "from the gusts, blinks against the rain and grit, shifts his footing and keeps his hand braced on the "
             "boulder, breathing hard, arm still raised, mouth shut.")
    .replace("The light stays dark, cold and even.",
             "Heavy real rain falls the whole time, streaking past and splashing on the rock, his robe and his beard. "
             "The light stays dark, cold and even."))
f["C08"]["motion"] = ("The far slabs topple slowly at their real scale and break on the slopes, raising a wall of dust; "
                      "rain pours on him; he turns his face a little from the gusts and keeps his footing.")

# 10: D08, the same original frame (the owner's preferred fairyland); only the motion comes alive.
f["D08"]["video"] = (
    "A vast celestial court: countless immortals in silk robes on tier after tier of cloud terraces, a broad golden "
    "stairway climbing through the middle to a palace on the clouds. The court is alive and festive: on the stairway "
    "the immortals climb at their own pace, some pausing to turn and speak to those behind; on the terraces they turn "
    "their heads, bow to one another, raise a sleeve in greeting, stroll in twos and threes, and their long silk "
    "sleeves and sashes ripple and float in the breeze; tall silk banners wave; clouds drift between the terraces. "
    "Every figure moves a little, each in its own way and at its own time; nobody stands frozen. The camera pulls back "
    "slowly to show more and more of the court. Real light and real materials: no glow, no sparkles, no particles, no "
    "light ribbons, no graphics. A single continuous take with no cuts, no dissolves and no transitions.")
f["D08"]["motion"] = ("The immortals climb, turn, bow and greet one another, sleeves and sashes floating in the breeze; "
                      "banners wave; the camera pulls back over the court.")

# 13: F01, a natural, unposed parting (the friends from P07, which is retouched first).
f["F01"]["still"] = Text(f["F01"]["still"]).replace(
    "he bows a little from the waist toward his friends, hands clasped before his chest, his eyes on them,",
    "the friend in dark blue from the banquet has stepped up close and holds Li Bai's forearms in both hands, and Li "
    "Bai looks at him,").replace("At right, returning the bow, his seven friends", "At right, his seven friends")
f["F01"]["add"] = ("The parting is natural and unposed, like a moment caught by a handheld camera: the friends stand at "
                   "different distances and each does something different, nobody in the same pose and nobody lined "
                   "up: besides the friend in dark blue holding Li Bai's forearms, the white-bearded elder in brown "
                   "stands a step back nodding slowly, the round-faced clean-shaven man in dull crimson half raises a "
                   "hand, two of the others talk quietly to each other, and one bows alone with clasped hands. Real "
                   "skin, real creased and dusty cloth, the wind lifting the willow branches, the futou tails and the "
                   "sleeves; natural autumn morning light.")
f["F01"]["pose2"] = ["the friend in dark blue has let go of Li Bai's forearms and stepped back half a pace; Li Bai, "
                     "upright again, raises his clasped hands toward his friends in a last small salute, his face "
                     "weary and moved; the elder nods, the man in crimson lowers his hand, the two talking have turned "
                     "toward him, and the one who bowed straightens. Every man keeps his own face, beard, futou and robe "
                     "exactly as before; Li Bai keeps his full face, long drooping moustache and thin goatee, his "
                     "bundle and his sword, and the round-faced friend in dull crimson stays clean-shaven", 6.0]
f["F01"]["video"] = (
    "Morning on the riverside road under autumn willows, low golden sun from the left, a gentle handheld camera. Li "
    "Bai, in his black futou with two tails, plain off-white round-collared robe and narrow black belt, his grey cloth "
    "bundle on his back and his sword at his hip, stands with his friends at the moment of parting. The friend in dark "
    "blue holds his forearms and looks into his face, then lets go and steps back; Li Bai raises his clasped hands to "
    "them all in a small last salute. Around them each friend moves in his own way and his own time: the elder nods "
    "slowly, the man in crimson half raises a hand and lowers it, two talk quietly and turn toward him, one bows and "
    "straightens. Natural, unhurried, restrained movement; faces gently sad, mouths closed. Each man keeps his own face, "
    "beard and robe throughout: Li Bai keeps his full, rounded face, his long drooping moustache and his thin goatee to "
    "mid-chest, and the round-faced friend in dull crimson stays clean-shaven. Nobody walks away. Willow branches, "
    "sleeves and futou tails stir in the breeze; every head stays well below the top edge of the frame. No glowing "
    "lines, light ribbons or particles. A single continuous take with no cuts, no dissolves and no transitions.")
f["F01"]["motion"] = ("The friend in dark blue lets go of his forearms and steps back; Li Bai raises his clasped hands "
                      "in a last salute; the others nod, wave, talk and bow, each in his own way; willows sway.")

FIX.write_text(json.dumps(f, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("fixes.json written:", len(f), "shots")
