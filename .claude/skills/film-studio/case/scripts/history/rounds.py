"""The key-frame review rounds of 14 December 2026, as they happened: what the owner asked (verbatim), why the
prompts were changed, what changed, and what came of it. Times are UTC. `page` is the version of the review page
(Tianmu key frame review) that showed the result; its time is the round's end, so a version holds the frames as the
owner saw them then.

Everything that can be read off the studio's journal (which frames changed, every prompt word for word, every take,
the cost) is not written here: build_history.py reads it from the journal and the frame files. This file holds only
what the journal cannot know: the request, the reasoning and the judgement of the results."""

FULL_FILM_REQUEST = (
    "2026-12-14 06:26",
    "For the full 10-min film, I'd like to use the following setup: For voice model, I'd like to use Qwen3-TTS "
    "(current), Gemini 3.8 Flash TTS. For score, I'd like to use ACE-Step 1.5 XL Turbo (current), Lyria 3 Pro, "
    "Lyria 3.5. For animation, I'd like to use Gemini Omni 1.2 Flash. For image generation, I'd like to use FLUX.2 "
    "klein 4B, Nano Banana 3, GPT Image 2.6. [...] Before we proceed with generating the full film, can you first show "
    "me ALL the scene key frames for me to review? I'll ask for some re-generation / retakes if some scene key frames "
    "have sub-par quality.")

FIRST_TAKES_WHY = """\
Every frame was asked for with the film's own prompt, word for word: the prompt the delivered film's FLUX.2 klein
frames were made from (films/tianmu/film.py, built by studio/stills.py). Each prompt has four parts: a shared
opening ("Cinematic film still from a live-action historical epic set in Tang dynasty China, photorealistic."), the
scene description, the act's light-and-colour line, and a shared camera line ("Shot on ARRI Alexa 65 with anamorphic
lenses ... No text, no watermark."). Sending identical prompts to every model kept the comparison fair.

- Frames with Li Bai in them were given the same reference portrait as the delivered film (REF_libai).
- A second pose (a frame whose name ends in "b") is an edit of its first frame: the first frame is the reference
  and the prompt says what changes.
- D02 to D07 were bought on 13 December for the one-minute model comparison (shots D02-D07) and reused here.
- E01 and E07 reuse other shots' frames, so they have none of their own. Three klein frames of the delivered film
  (P04, A01, A03) had touch-ups there; those touch-ups were not applied to the new models' frames."""

GPT = [
    dict(n=1, at="06:49:10", page="1797230950-5e1b", title="First takes of all 83 frames, with the film's own prompts",
         asked=[FULL_FILM_REQUEST], why=FIRST_TAKES_WHY,
         notes=["C07b, the storm right after the lightning, came out very dark; its prompt asks for 'dim blue-grey "
                "gloom'."]),
    dict(n=2, at="07:34:13", page="1797233653-ce41",
         title="No added people or set dressing (new GPT opening), heaven sequence toned down",
         asked=[("2026-12-14 06:54",
                 "What's your take on the scene frame quality across the 3 models? I mean some of the GPT-2.6 frames "
                 "look really good. But it seems that some of them don't follow the prompt (e.g., prompt does not "
                 "contain human but generated images do (see attached examples)). Also, some of the GPT-2.6 images "
                 "seems TOO ornament / flamboyant."),
                ("2026-12-14 07:14", "Do GPT and NB get different customized prompts per each scene?"),
                ("2026-12-14 07:16",
                 "Yes, do both, including the heaven sequence tone-down. For the GPT retakes, please also try to "
                 "modify/tweak the prefix of the prompt to make sure the added spectator / human issue is resolved.")],
         why="""\
GPT Image 2.6 put people into 14 frames whose prompts have none (TITLE, A04-A08, B02, B02b, B07, C03, C05, C06, D02,
E06; C03b follows C03). The cause was the prompt, not chance: every prompt opened with "Cinematic film still from a
live-action historical epic set in Tang dynasty China", which GPT read as "cast some period actors". It also kept
framing shots with eaves, lanterns, banners and curtains, and "highly detailed" in the camera line encouraged
clutter. In the heaven sequence (D02-D09) it pushed the act's "radiant gold, pearl white and soft rainbow light" to a
pink-gold glitter and rainbow sheen; D06/D06b went beyond the prompt (a tiger in gold jewellery, with pearls), and
F04/F04b swapped the composition (a large emperor in the foreground, officials no longer bowing to the floor).
Retaking with the same prompt would most likely have repeated all of it, so from here on GPT gets its own wording
for the frames that needed it. The prompts were written for klein, a small model that needs heavy style words and
takes the scene text literally; the bigger models read the same words as a creative brief.""",
         changes=[
             "New opening, replacing \"Cinematic film still from a live-action historical epic set in Tang dynasty "
             "China, photorealistic\": \"Photorealistic cinematic still, Tang dynasty China. An empty shot with no "
             "people in it: the frame shows only what is described here.\" For scenes that do have people: \"...only "
             "the figures described here and no one else.\"",
             "No-people line, for frames without people: no people anywhere in the frame, not even tiny distant "
             "ones; no extra buildings, pavilions, eaves, banners, lanterns, curtains or branches framing the "
             "foreground.",
             "Camera line: \"highly detailed\" replaced by \"restrained and uncluttered composition\".",
             "Heaven sequence (D02-D09): the act's colour line became soft warm daylight with gentle gold accents, "
             "rainbow only as a faint tint, and no glitter, sparkles, iridescent sheen or heavy gold ornament.",
             "D06: a plain white tiger with no jewellery or pearls, and a plain wooden guzheng. F04: the camera in "
             "the aisle behind the man, the emperor out of frame. B02: a plain dark background (GPT's moon came from "
             "the act's \"silver-blue moonlight\" line).",
             "The new opening was tried first on five of the worst frames (A05, A07, B02, C05, E06); all five came "
             "back clean, then the rest were retaken."],
         notes=["All 15 frames that had added people or onlookers are clean.",
                "F04/F04b: the man walks away between rows of officials kneeling with their foreheads to the floor.",
                "Heaven sequence: much calmer, warm cloud light and soft pastel ribbons; D06's tiger is a natural "
                "white tiger. D04's cloud deities all came out as men (fixed in version 3).",
                "C03: the dragon is still only a faint pair of glowing eyes in the pool (fixed in version 6)."]),
    dict(n=3, at="07:48:29", page="1797234509-38dc", title="D04 deities with distinct faces; D01 exposure balanced",
         asked=[("2026-12-14 07:46",
                 "For GPT D04, the retake version has identical human face which is absurd and is a bit too plain and "
                 "not as aesthetic as the previous version. For GPT D01, it looks a bit over-exposed. Please fix "
                 "them.")],
         why="""\
D04's retake had lost the glow and the flowing silk of the first version along with its glitter, and every deity had
the same face. D01 was over-exposed: sun glare, a rainbow flare and an ornate pavilion GPT had added on the left.""",
         changes=["D04: the deities as clearly different people (a young woman with flowers in her hair, a "
                  "white-bearded elder, middle-aged men, another young woman), with the glow and translucent rainbow "
                  "silk restored but no glitter, gold sheen or palace backdrop.",
                  "D01: balanced, natural exposure; no sun glare, flare or added buildings."],
         notes=["D04: each figure now looks like a different person; the silk flows through the frame again.",
                "D01: the sky is a deep azure fading lighter toward the horizon; clouds and robe keep their shading. "
                "It came out cooler than the warm heaven frames that follow (made lighter in version 6)."]),
    dict(n=4, at="07:57:58", page="1797235078-5f0a", title="Sunrise frames B10-B12b toned down",
         asked=[("2026-12-14 07:53",
                 "GPT B10 - B12b looks too ornate / over-exposed again, and I actually preferred the NB 3 visual "
                 "effect. Can you tune down the GPT versions?")],
         why="""\
The act's colour line, "blazing vermilion and gold sunrise, strong backlight and long rays", was pushed by GPT to a
red-orange glare. For these six frames it was replaced by a natural, balanced dawn, and they got the new opening
that rules out onlookers. The second poses (B10b, B11b, B12b) were remade from their new first frames.""",
         changes=["First pass (not kept): \"moderate saturation, no orange cast\". It overcorrected: the frames came "
                  "out pale and hazy, and B11 ended up under a plain blue sky.",
                  "Second pass (kept): a warm golden-orange sun with soft rays, a sky fading to rose and soft blue, "
                  "crisp, well-lit rock and pines."],
         notes=["Close to Nano Banana 3's look, with GPT's cleaner composition.",
                "B11/B11b: the temple GPT had added to the valley is gone. B12/B12b: Li Bai laughing in clear warm "
                "light, no red glare. B10b stays the dark pre-dawn moment its prompt describes."]),
    dict(n=5, at="08:07:30", page="1797235650-a6c8", title="Mountains A04-A08 as real landscape photographs",
         asked=[("2026-12-14 08:05",
                 "For GPT A04 - A08, I think the scenes, mountains are less photorealistic than the NB counterpart. "
                 "Can you fix them?")],
         why="""\
GPT had been mixing terrains into one picture (A06 put snow-capped alpine peaks over a Grand Canyon-style red
escarpment) and rendering them too clean, like CGI. The act's "epic / immense scale" wording pushed it toward
concept art.""",
         changes=["New opening for these five: \"A real landscape photograph taken in the mountains of eastern China, "
                  "documentary and photorealistic.\"",
                  "Realism line: it must look like an actual photograph, not a digital painting, concept art or CGI; "
                  "weathered granite and pines like the real Huangshan mountains; one coherent landscape; soft "
                  "atmospheric haze on the distant ridges; natural imperfections.",
                  "A large-format landscape photograph in place of the film-camera line; \"immense scale\" became "
                  "\"natural atmospheric haze\"."],
         notes=["A06 is one coherent scene now, with no snow peaks.",
                "A08 still showed the overhanging peak 'bowing' to the taller one (made upright in version 6)."]),
    dict(n=6, at="08:33:34", page="1797237214-e0df", title="Holistic review: 21 GPT frames made more photographic",
         asked=[("2026-12-14 08:20",
                 "Holistically review the frames again and let me know of any issues? E.g., I think the GPT scenes "
                 "still have a few un-photorealistic scenes (e.g., P06, P08 - P09 (the shadow of the moon in the cup "
                 "looks perfectly round, which is against the physics - the NB versions looks more realistic), A08 "
                 "(I think it's somehow influenced by the prompt of \"the nearer one seeming to lean and bow toward "
                 "the far taller peak\", this line is meant for exaggeration, and I don't think it should be take "
                 "literal, I think the NB version interprets this well), D01 (still too blue and look over exposed "
                 "compared to the NB version), D04 (human faces look somewhat distorted), D07 (human face look a bit "
                 "AI generated), F01 (can be more photorealistic), F02 - F03 (mountains can be more photorealistic, "
                 "looks over-exposed / too ornate again)).")],
         why="""\
All 83 frames of both models were compared side by side and zoomed in on faces and fine detail. Besides the frames
named in the request, the review found GPT problems in D09/D09b (lookalike women), P01 (a roof eave in the
foreground), B08 (an added pagoda, lanterns and blossom), C01 (an added temple, and the sun in frame), E03/E03b (the
bedroom put outdoors in front of a palace), B04 (the poet floating high above the water over an odd shadow) and
C03/C03b (the dragon of the poem line reduced to two glowing eyes). Nano Banana 3 showed no new problems; each of its
second poses makes the change it was asked for.""",
         changes=["Real-people lines for frames with people (P08, D01, D04, D07, D09, F01, F03, B12): real actors of "
                  "different ages with distinct, natural faces.",
                  "Real-scene lines for P06, P01, B08, E03, C03 and real-mountain lines for the landscapes (with C01, "
                  "F02, F03, F06, B11, B12).",
                  "P08/P08b: the moon only as a small, soft, flattened reflection on the wine; the moon itself out of "
                  "frame.",
                  "A08: the scene description rewritten as two upright granite mountains, the nearer one lower; no "
                  "bent rock (the poem's 'bowing' is a figure of speech).",
                  "D01: a soft, light sky blue, clearly blue but not deep or saturated; natural, balanced exposure.",
                  "Own light lines (no 'painterly') for D01, D04, P06, F01, F02, F03.",
                  "C03/C03b: the dragon clearly visible coiling out of the pool; in C03b only the bear changes."],
         notes=["P06: a calm, natural dusk across the lake; the overhanging canopy and orange sky are gone.",
                "P08/P08b: the moon shows only as a small, soft, flattened glint on the wine.",
                "A08: two upright granite peaks, the nearer one lower.",
                "D01: soft light-blue sky with gentle haze. The first try came out grey and flat and was not kept.",
                "D04: four or five deities with natural faces of clearly different ages; the rainbow silk stays.",
                "D07: the phoenixes look like real giant pheasants; a carved jade chariot; natural faces.",
                "F01: a natural, candid farewell with muted robes. F02/F02b: a real white deer in a real gorge, no "
                "palace on the clifftop. F03: Huangshan-style peaks and a deer big enough to carry the rider.",
                "D09/D09b: men and women of different ages. B08: plain green mist behind the sandals. C01: no temple "
                "or sun. E03/E03b: indoors with a burnt-down candle. B04: the poet skims the water with a real "
                "reflection (reverted in version 8). C03/C03b: the dragon rises from the pool facing the bear.",
                "P01 took two tries (the first hazy, with the palace too small); it was reverted in version 7.",
                "Left for the owner to judge: C05-C07's teal storm (the film's own prompt asks for it), C10's stone "
                "lions (fixed in versions 11-12), E05's lit lanterns and boat, D06b's small motion (versions 9-10)."]),
    dict(n=7, at="08:43:57", page="1797237837-27c7", title="P01 back to its first take; F06 less exposed",
         asked=[("2026-12-14 08:40", "What's wrong with GPT P01? F06 seems a bit over-exposed for GPT.")],
         why="""\
P01's only fault had been a roof eave in the bottom-left corner, which GPT added without being asked. It was lumped
in with the added people and buildings, but there it just framed the shot like a rooftop camera position, and the
retake lost the gate, the crowds and the depth for no real gain. F06 was over-exposed (a glaring sunburst).""",
         changes=["P01: the prompt override was removed, so the first take (made with the film's own prompt) was put "
                  "back. Nothing was asked for: the studio still had it.",
                  "F06: \"Clear, crisp morning light: a clear mid-blue sky ... not hazy, milky or washed out, and no "
                  "glaring sunburst\"; the sun low and small, a soft warm disc."],
         notes=["F06 first try (not kept): the glare was gone but the frame went milky and low-contrast, the same "
                "overcorrection D01 had on its first try. Second try kept: a clear mid-blue sky, a small low sun, "
                "clouds with shading and texture, natural contrast."]),
    dict(n=8, at="08:44:34", page="1797237874-ed29", title="B04 back to its first take",
         asked=[("2026-12-14 08:44", "GPT B04 - I prefer the early version, please revert.")],
         why="The owner preferred the first version of B04.",
         changes=["B04: the prompt override was removed, so the first take was put back, free."], notes=[]),
    dict(n=9, at="08:47:50", page="1797238070-4b87", title="D06b: a bigger plucking gesture (replaced in version 10)",
         asked=[("2026-12-14 08:46", "D06b (GPT) is a good flag of too little motion, can we fix?")],
         why="""\
GPT followed the second-pose instruction, "paw raised a little above the strings", too literally, so D06b barely
differed from D06 and the clip between them would hardly move.""",
         changes=["D06b: rewritten for a big gesture: the right paw high at the top of a sweeping stroke, the head "
                  "turned down to the strings, leaning into the movement; the left paw stays on the strings."],
         notes=["Measured against D06, this pose differs about 40% more than the old one. The owner found it too "
                "dramatic (version 10)."]),
    dict(n=10, at="08:49:47", page="1797238187-038b", title="D06b: a moderate plucking gesture",
         asked=[("2026-12-14 08:48", "D06 is too dramatic of a change.")],
         why="The second pose of version 9 jumped too far from D06.",
         changes=["D06b: \"The tiger has lifted its right front paw about its own height above the strings, claws "
                  "slightly spread, in the middle of plucking them, and its head has tipped slightly down toward the "
                  "strings. Its body, its posture and its left front paw resting on the strings are unchanged.\""],
         notes=["The pose sits between the two earlier ones: visible motion, no big jump."]),
    dict(n=11, at="08:55:05", page="1797238505-6f99",
         title="C10 made from C09b so the gate carries over; B11-B12b more photographic",
         asked=[("2026-12-14 08:49",
                 "C09b and C10 should be consistent? One is no stone lion, but in C10 it suddenly appears?"),
                ("2026-12-14 08:50", "B11 - B12b is less photorealistic for the GPT version compared to NB 3.")],
         why="""\
C10 had been made as a separate picture, so each model reinvented the gate: GPT added stone lions, which C09b, the
shot before it, does not have. B11's rooster looked metallic gold, and B12's Li Bai and peaks looked rendered rather
than photographed.""",
         changes=["C10 is now made as an edit of C09b (C09b is its reference image), the way second poses are made "
                  "from their first frame: the same doors and cliff, swung wide open, golden light, the same tiny man "
                  "in white, no statues, stone lions, pillars or door frames.",
                  "GPT's C10 prompt keeps C09b's storm sky; only the doorway light is golden.",
                  "B11/B11b: a real living rooster with natural plumage, backlit. B12/B12b: real-photograph lines for "
                  "the face, the linen and the granite peaks."],
         notes=["C10 first try (not kept): the lions were gone but the whole sky turned gold. Second try kept: "
                "C09b's storm sky with only the doorway glowing.",
                "B11/B11b: a real rooster with red and bronze feathers. B12/B12b: real skin and linen, real granite "
                "peaks. The sunrise colour approved in version 4 is unchanged.",
                "The owner preferred the first C10 (version 12)."]),
    dict(n=12, at="09:01:01", page="1797238861-8bef", title="C10: first take back, stone lions retouched away",
         asked=[("2026-12-14 08:55", "I still like the previous version better. Can you revert and just remove the "
                                     "stone lions?")],
         why="""\
The owner preferred the first C10 (a close view, clouds and light in the doorway) and wanted only the stone lions
gone, so that C10 follows C09b, which has none.""",
         changes=["C10's prompt override was removed, so its first take came back (byte for byte, free).",
                  "Then one touch-up of that exact picture, the studio's retouch (film.RETOUCH, here from the work "
                  "folder's retouch.json): an edit with the picture as reference that says \"The same film frame as "
                  "the reference image: identical framing, camera, lens, composition, people, lighting and colours. "
                  "One correction: ...\" and asks only for the two stone lion statues and their plinths to be gone. "
                  "`studio.stills accept` put the corrected frame in place and kept the first take in stills/old."],
         notes=["Where the lions stood is now bare, wet cliff rock with thin waterfalls, as in C09b. The doors and "
                "their dragon carvings, the clouds and light in the doorway, the figure in white and the framing are "
                "unchanged."]),
]

NB3 = [
    dict(n=1, at="06:49:10", page="1797230950-5e1b", title="First takes of all 83 frames, with the film's own prompts",
         asked=[FULL_FILM_REQUEST], why=FIRST_TAKES_WHY,
         notes=["F07b is empty, as its prompt asks ('the man and the white stag are gone')."]),
    dict(n=2, at="07:34:13", page="1797233653-ce41", title="No added people: B02b, C05, C06",
         asked=GPT[1]["asked"],
         why="""\
Nano Banana 3 follows the prompts best of the new models, with two clear slips: C05 added a fortress wall with
soldiers and C06 a boat full of men. B02b had a tiny figure on the dock.""",
         changes=["B02b, C05, C06: the line ruling out people and buildings that the scene does not describe (the "
                  "same line GPT got in this round). The rest of each prompt is the film's own."],
         notes=["C05 lost its fortress wall and soldiers, C06 its boat, B02b the figure on the dock."]),
    dict(n=3, at="08:55:05", page="1797238505-6f99", title="C10 made from C09b so the gate carries over",
         asked=[GPT[10]["asked"][0]],
         why="""\
C10 had been made as a separate picture, so Nano Banana 3 reinvented the gate: it added a carved door frame and
turned the poet's robe dark, unlike C09b, the shot before it.""",
         changes=["C10 is now made as an edit of C09b (C09b is its reference image): the same doors and cliff, swung "
                  "wide open, golden light pouring out, the same tiny man in white, no statues, stone lions, pillars "
                  "or door frames."],
         notes=["Fixed in one go: the doors swing wider, light pours out, the same white-robed poet stands in front. "
                "Reverting to the first take costs nothing if wanted."]),
]
