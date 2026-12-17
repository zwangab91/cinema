# Look and image quality

A look or image-quality issue is any frame that reads as made by a machine, or that breaks the film's agreed look:
extra people the prompt never asked for, glitter and ornament, blown highlights, over-saturated colour, fantasy
geology, mannequin extras, glowing ribbons of light, two suns, a soft clip. In Tianmu these were most of the owner's
notes on the 14 Dec key frames and a steady share of the notes on every cut after. The common causes were these:

- **GPT Image 2.6 amplifies colour and ornament words.** The act look lines, the `grade=` words in the prompt (see
  `case/11-edit-and-finishing.md`, "Grade"), such as "Blazing vermilion and gold sunrise, strong backlight and long rays" and
  "Radiant gold, pearl white and soft rainbow light, luminous haze", and the tail "highly detailed" pushed it to
  glitter, saturation and blown light. Nano Banana 3 (NB3), given the same words, stayed calmer, so the owner kept
  preferring it.
- **The style lead implied a cast.** "Cinematic film still from a live-action historical epic set in Tang dynasty
  China, photorealistic" read as "add period actors".
- **Scenery was not anchored in a real place.** The model mixed biomes (alpine snow over a red canyon) and added
  palaces.
- **Small and secondary things fail first.** Tiny diners, distant emperors and court extras came out faceless or
  wooden; a single hero drip or a glowing mist read as CGI.
- **There was no look reference and no saturation measure.** Claude's own new colour wording in later rewrites pushed
  the fairyland to about 1.8 times the approved saturation, twice.
- **The second video model gives half the detail.** Seedance 2.5 returns 1280×720 clips with about half of Gemini
  Omni's fine detail.

Prevention is taught in `case/06-key-frames.md` (restraint words, "only what is described here", real places and
materials, a look reference), `case/07-clips-and-motion.md` (no-glow clip texts, model choice, restoring soft clips) and
`case/13-automated-eval.md` (saturation and softness measures, and realism questions in every reviewer's brief). Times are
UTC. "kf vN" is a 14 Dec key-frame set of the GPT Image 2.6 film (v1 the first 83 frames, v12 the last round); "film
vN" is a saved cut (v13/v14 the first GPT Image 2.6 film, v17 round 5, v18 round 6, v19 round 7).

**Contents:** [OWN-014](#own-014) extra people · [OWN-015](#own-015) too ornate · [OWN-017](#own-017) D01 exposure ·
[OWN-018](#own-018) B10–B12b ornate · [OWN-019](#own-019) A04–A08 mountains · [OWN-020](#own-020) P06 ·
[OWN-021](#own-021) P08 moon · [OWN-023](#own-023) D07 faces · [OWN-024](#own-024) F01 · [OWN-025](#own-025) F02–F03
mountains · [OWN-028](#own-028) F06 exposure · [OWN-032](#own-032) B11–B12b · [OWN-203](#own-203) pavilion people ·
[OWN-211](#own-211) two suns · [OWN-214](#own-214) C07 anime · [OWN-222](#own-222) E04 烟霞 · [OWN-236](#own-236)
fairyland halfway · [OWN-239](#own-239) dream tension · [OWN-240](#own-240) too saturated · [OWN-243](#own-243) keep the
original dream · [OWN-271](#own-271) farewell realism · [OWN-273](#own-273) round 6 D01 · [OWN-278](#own-278) A07 blurry
· [OWN-279](#own-279) B06 drip · [OWN-280](#own-280) C04 blurry · [OWN-281](#own-281) P02 extras

### OWN-014 · GPT Image adds people the prompt doesn't have {#own-014}

**Raised** [O036] 14 Dec 06:54, [O037] 07:14, [O038] 07:16 · **Shots** TITLE, A04–A08, B02, B02b, B07, C03, C03b,
C05, C06, D02, E06 (GPT key frames) · **Status** fixed (kf v2)

**The owner's words**

> “What's your take on the scene frame quality across the 3 models?
>
> I mean some of the GPT-2.6 frames look really good. But it seems that some of them don't follow the prompt (e.g., prompt does not contain human but generated images do (see attached examples)). Also, some of the GPT-2.6 images seems TOO ornament / flamboyant.” [O036]
>
> “Do GPT and NB get different customized prompts per each scene?” [O037]
>
> “Yes, do both, including the heaven sequence tone-down. For the GPT retakes, please also try to modify/tweak the prefix of the prompt to make sure the added spectator / human issue is resolved.” [O038]

<!-- media: id=own-014-p04 kind=owner-picture file=p04_cda5a365ecc1.webp caption="The owner's example: the review page rows A05 and A06 across three models; the GPT Image 2.6 column adds robed figures in the left foreground" -->
*Media:* [the owner's picture p04](../../media/owner/p04_cda5a365ecc1.webp) — The owner's example: the review page rows A05 and A06 across three models; the GPT Image 2.6 column adds robed figures in the left foreground <!-- media-links -->

**What was wrong.** The shared prompt lead, "Cinematic film still from a live-action historical epic set in Tang
dynasty China, photorealistic", read to GPT Image 2.6 as "cast period actors", so it added spectators to landscapes.
The tail "highly detailed" invited clutter: some frames also gained foreground eaves or lanterns. The prompts had been
written for a smaller model. The answer to O037: every model got the identical prompt.

**What was tried.** A new opening, tested first on A05, A07, B02, C05 and E06, then applied to the rest.

**The fix.** kf v2 (07:34): shots without people open "Photorealistic cinematic still, Tang dynasty China. An empty shot
with no people in it: the frame shows only what is described here."; shots with people say "…only the figures
described here and no one else." "Highly detailed" became "restrained and uncluttered composition". 27 GPT frames
changed ($1.736), plus three NB3 retakes ($0.122); about 30 retakes, $1.86 in all. The owner moved on to specific
frames and did not raise added people again. The idea stays in the final template: "The frame shows only what is
described here."

**Before and after**

<!-- media: id=own-014 kind=stills shot=A05 before="kf v1" after="kf v2" caption="A05: robed spectators the prompt never asked for (kf v1) → an empty landscape, as written (kf v2)" -->
*Media:* [Before · key frames v1 · A05](../../media/gen/own-014-before.jpg) · [After · key frames v2 · A05](../../media/gen/own-014-after.jpg) — A05: robed spectators the prompt never asked for (kf v1) → an empty landscape, as written (kf v2) <!-- media-links -->
<!-- media: id=own-014-b kind=stills shot=B02 before="kf v1" after="kf v2" caption="B02: added figures (kf v1) → only what the prompt describes (kf v2)" -->
*Media:* [Before · key frames v1 · B02](../../media/gen/own-014-b-before.jpg) · [After · key frames v2 · B02](../../media/gen/own-014-b-after.jpg) — B02: added figures (kf v1) → only what the prompt describes (kf v2) <!-- media-links -->

**Caught by** the owner only, comparing three models on the review page. The recommended key-frame brief now asks
whether the picture has "nothing extra that the prompt did not ask for" (`case/13-automated-eval.md`, template A, check 5).

**Lesson.** A style lead must not imply a cast. Say "only what is described here", name every person in the frame,
and test a prompt change on a few frames before a whole round.

### OWN-015 · GPT Image frames too ornate; tone the heaven sequence down {#own-015}

**Raised** [O036] 14 Dec 06:54, [O038] 07:16 · **Shots** D02–D09 (heaven), D06, B12, P06, F04 · **Status** partly
fixed; recurs

**The owner's words**

> “Also, some of the GPT-2.6 images seems TOO ornament / flamboyant.” [O036]
>
> “Yes, do both, including the heaven sequence tone-down.” [O038]

<!-- media: id=own-015-p04 kind=owner-picture file=p04_cda5a365ecc1.webp caption="The owner's example from the same message: the three-model review page, A05 and A06" -->
*Media:* [the owner's picture p04](../../media/owner/p04_cda5a365ecc1.webp) — The owner's example from the same message: the three-model review page, A05 and A06 <!-- media-links -->

**What was wrong.** GPT Image 2.6 amplifies colour and ornament words. The act grade lines (heaven: "Radiant gold,
pearl white and soft rainbow light, luminous haze") and "highly detailed" pushed it to glitter: in D06 the tiger
playing the zither wore jewellery and robes; B12 and P06 were over-saturated; F04's composition was off.

**What was tried.** kf v2 (07:34, in the same round as [OWN-014]): the heaven colour line softened, D06 a plain real
tiger, F04's camera placed in the aisle.

**The fix.** Partial. The owner then flagged more ornate or over-exposed frames one by one: D01 ([OWN-017]), B10–B12b
([OWN-018]), F02–F03 ([OWN-025]) and F06 ([OWN-028]). Two days later the pendulum swung the other way: the retake's
fairyland felt too plain ([OWN-236]), the next try too saturated ([OWN-240]), and the film went back to the 14 Dec
fairyland frames ([OWN-243]). D01 came back once more as "so ornated and saturated" ([OWN-273]).

**Before and after**

<!-- media: id=own-015 kind=stills shot=D06 before="kf v1" after="kf v2" caption="D06: a tiger in jewellery and robes (kf v1) → a plain real tiger (kf v2)" -->
*Media:* [Before · key frames v1 · D06](../../media/gen/own-015-before.jpg) · [After · key frames v2 · D06](../../media/gen/own-015-after.jpg) — D06: a tiger in jewellery and robes (kf v1) → a plain real tiger (kf v2) <!-- media-links -->
<!-- media: id=own-015-b kind=stills shot=D02 before="kf v1" after="kf v2" caption="D02: heaven glitter (kf v1) → the softened heaven colour line (kf v2)" -->
*Media:* [Before · key frames v1 · D02](../../media/gen/own-015-b-before.jpg) · [After · key frames v2 · D02](../../media/gen/own-015-b-after.jpg) — D02: heaven glitter (kf v1) → the softened heaven colour line (kf v2) <!-- media-links -->

**Caught by** the owner only. The recommended key-frame brief now compares colour and saturation with the approved
frame and the film's look reference, and the proposed look-regression check stops a rise past its line
(`case/13-automated-eval.md`, "Bars").

**Lesson.** Set the level of colour and ornament per act with plain restraint words, and compare each act with the
reference look the owner prefers. Avoid "highly detailed" with this model.

### OWN-017 · D01 over-exposed and too blue {#own-017}

**Raised** [O039] 14 Dec 07:46, [O042] 08:20 · **Shots** D01 (GPT key frame) · **Status** fixed (kf v6); came back
on 16 Dec ([OWN-273])

**The owner's words**

> “For GPT D01, it looks a bit over-exposed.
>
> Please fix them.” [O039] (the message also covered D04, [OWN-016])
>
> “D01 (still too blue and look over exposed compared to the NB version)” [O042]

**What was wrong.** D01 shows Li Bai at the threshold of the azure void. The heaven colour line still asked for strong
blue and luminous light, which GPT Image 2.6 drew as glare.

**What was tried.**
1. kf v3 (07:48, $0.12 with D04): a balanced azure. Still too blue [O042].
2. kf v6, try 1: grey and flat; not kept.

**The fix.** kf v6, try 2 (08:33): "clearly blue but not deep, saturated or electric", a soft light-blue sky, gentle
haze, no glare. Not raised again on 14 Dec. On 16 Dec D01 came back for identity ([OWN-218], [OWN-267]) and, after a
round 6 retake, for colour ([OWN-273]).

**Before and after**

<!-- media: id=own-017 kind=stills shot=D01 before="kf v2" after="kf v3" caption="D01: over-exposed (kf v2) → a balanced azure, still too blue (kf v3)" -->
*Media:* [Before · key frames v2 · D01](../../media/gen/own-017-before.jpg) · [After · key frames v3 · D01](../../media/gen/own-017-after.jpg) — D01: over-exposed (kf v2) → a balanced azure, still too blue (kf v3) <!-- media-links -->
<!-- media: id=own-017-b kind=stills shot=D01 before="kf v5" after="kf v6" caption="D01: too blue and over-exposed (kf v5, the kf v3 take) → clearly blue but soft, no glare (kf v6)" -->
*Media:* [Before · key frames v5 · D01](../../media/gen/own-017-b-before.jpg) · [After · key frames v6 · D01](../../media/gen/own-017-b-after.jpg) — D01: too blue and over-exposed (kf v5, the kf v3 take) → clearly blue but soft, no glare (kf v6) <!-- media-links -->

**Caught by** the owner only, against the NB3 frame. Now the proposed look measure (saturation and luminance against
the approved frame and the look reference) in `case/13-automated-eval.md`.

**Lesson.** Fix exposure against the reference the owner prefers. Name the colour's limit ("not deep, saturated or
electric"), not only its hue.

### OWN-018 · B10–B12b too ornate and over-exposed again {#own-018}

**Raised** [O040], 14 Dec 07:53 · **Shots** B10 to B12b, six frames (the summit at sunrise and the heavenly rooster) ·
**Status** fixed (kf v4); B12 came back ([OWN-211])

**The owner's words**

> “GPT B10 - B12b looks too ornate / over-exposed again, and I actually preferred the NB 3 visual effect. Can you tune down the GPT versions?” [O040]

**What was wrong.** The sunrise act's colour line, "Blazing vermilion and gold sunrise, strong backlight and long rays",
pushed GPT Image 2.6 to blown highlights and ornament.

**What was tried.** kf v4, pass 1: overcorrected, pale; not kept.

**The fix.** kf v4, pass 2 (07:57): kept. Six frames changed, twelve made, $0.784. The owner's next note on these
shots asked for realism, not colour ([OWN-032]).

**Before and after**

<!-- media: id=own-018 kind=stills shot=B10 before="kf v3" after="kf v4" caption="B10: a blazing, blown-out sunrise (kf v3) → toned down (kf v4)" -->
*Media:* [Before · key frames v3 · B10](../../media/gen/own-018-before.jpg) · [After · key frames v4 · B10](../../media/gen/own-018-after.jpg) — B10: a blazing, blown-out sunrise (kf v3) → toned down (kf v4) <!-- media-links -->

**Caught by** the owner only. Now the proposed look measure in `case/13-automated-eval.md`.

**Lesson.** A colour line written for a whole act must be checked on every frame of the act. Words like "blazing" and
"long rays" are instructions to blow out the highlights.

### OWN-019 · A04–A08: the mountains are less photoreal than NB3's {#own-019}

**Raised** [O041], 14 Dec 08:05 · **Shots** A04–A08 (the Tianmu legend landscapes) · **Status** fixed (kf v5)

**The owner's words**

> “For GPT A04 - A08, I think the scenes, mountains are less photorealistic than the NB counterpart. Can you fix them?” [O041]

**What was wrong.** GPT Image 2.6 mixed terrains into fantasy geology: A06 had alpine snow over a red canyon. Nothing
in the prompts placed the mountains in a real region or a real way of photographing them.

**What was tried.** Nothing before the fix below.

**The fix.** kf v5 (08:07, five frames, $0.30): a new opening, "A real landscape photograph taken in the mountains of
eastern China, documentary and photorealistic", a realism line and a large-format landscape camera line. No further
complaint on A04–A07; A08 needed another change for its own reason ([OWN-022], in `costume-props-and-period.md`).

**Before and after**

<!-- media: id=own-019 kind=stills shot=A06 before="kf v4" after="kf v5" caption="A06: alpine snow over a red canyon (kf v4) → a real eastern-China mountain landscape (kf v5)" -->
*Media:* [Before · key frames v4 · A06](../../media/gen/own-019-before.jpg) · [After · key frames v5 · A06](../../media/gen/own-019-after.jpg) — A06: alpine snow over a red canyon (kf v4) → a real eastern-China mountain landscape (kf v5) <!-- media-links -->

**Caught by** the owner only. The recommended key-frame brief now asks "Does anything look CGI?" (template A, check 7,
in `case/13-automated-eval.md`).

**Lesson.** Anchor landscapes in a real region and a real kind of photograph, with one biome per frame.

### OWN-020 · P06 is not photoreal {#own-020}

**Raised** [O042], 14 Dec 08:20 · **Shots** P06 (the Donglu lake and pavilion at night) · **Status** fixed (kf v6); the
pavilion came back ([OWN-203])

**The owner's words**

> “Holistically review the frames again and let me know of any issues?
>
> E.g., I think the GPT scenes still have a few un-photorealistic scenes (e.g., P06, …” [O042]

(The message's other items are [OWN-021], [OWN-022], [OWN-017], [OWN-016], [OWN-023], [OWN-024] and [OWN-025]; its
request for a full review is OWN-026 in `process-and-communication.md`.)

**What was wrong.** Over-saturated and ornate: an overhanging ginkgo and maple canopy and an orange sky over a night
scene.

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33, part of the 21-frame holistic round, $1.436): a calm, natural dusk across the lake, the
canopy and orange sky removed. Not raised again on 14 Dec. In the film two days later the pavilion's tiny figures gave
it away ([OWN-203]), and round 5 found Li Bai bareheaded there ([OWN-201]).

**Before and after**

<!-- media: id=own-020 kind=stills shot=P06 before="kf v5" after="kf v6" caption="P06: an orange sky under an ornate canopy (kf v5) → a calm, natural dusk across the lake (kf v6)" -->
*Media:* [Before · key frames v5 · P06](../../media/gen/own-020-before.jpg) · [After · key frames v6 · P06](../../media/gen/own-020-after.jpg) — P06: an orange sky under an ornate canopy (kf v5) → a calm, natural dusk across the lake (kf v6) <!-- media-links -->

**Caught by** the owner only. Now the proposed look measure and the realism question in the key-frame brief
(`case/13-automated-eval.md`).

**Lesson.** Give a night exterior one natural light source and restrained colour.

### OWN-021 · P08: the moon in the cup is perfectly round {#own-021}

**Raised** [O042], 14 Dec 08:20 · **Shots** P08, P08b (Li Bai at the farewell banquet, cup in hand) · **Status** fixed
(kf v6, kept in the final film)

**The owner's words**

> “P08 - P09 (the shadow of the moon in the cup looks perfectly round, which is against the physics - the NB versions looks more realistic)” [O042]

**What was wrong.** GPT Image 2.6 drew a perfect bright disc in the wine and also put the moon in the sky. A
reflection on a liquid seen at an angle is flattened by perspective and broken by ripples. The 62-shot list has no
P09; the owner most likely meant P08 and its second pose P08b, which Claude fixed (unclear).

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33): "the moon now shows only as a small, soft, flattened glint on the wine, and there's no
moon in the sky". The final prompt (v16) keeps it: "The moon is out of frame and shows only as a small rippled
reflection on the dark wine." The same rule went into B04's lake reflection. Not raised again.

**Before and after**

<!-- media: id=own-021 kind=stills shot=P08 before="kf v5" after="kf v6" caption="P08: a perfect round moon in the cup (kf v5) → a small, flattened glint on the wine (kf v6)" -->
*Media:* [Before · key frames v5 · P08](../../media/gen/own-021-before.jpg) · [After · key frames v6 · P08](../../media/gen/own-021-after.jpg) — P08: a perfect round moon in the cup (kf v5) → a small, flattened glint on the wine (kf v6) <!-- media-links -->

**Caught by** the owner only. The recommended clip brief checks physics, and the key-frame brief asks whether anything
looks CGI (`case/13-automated-eval.md`); a reflection's optics is still a judgement for a reviewer's eye.

**Lesson.** Reflections follow optics: flattened by perspective, broken by ripples, and the source not shown twice.

### OWN-023 · D07: the faces look AI-made {#own-023}

**Raised** [O042], 14 Dec 08:20 · **Shots** D07 (the phoenix chariot) · **Status** fixed (kf v6)

**The owner's words**

> “D07 (human face look a bit AI generated)” [O042]

**What was wrong.** Smooth, idealised faces, and fantasy birds that matched them.

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33): the phoenixes as real, giant pheasant-like birds, a carved jade chariot, riders with
natural faces. Not raised again. The film's D07 is still this 14 Dec frame: when the fairyland went back to the
original frames on 16 Dec ([OWN-243]), D07 was kept unchanged.

**Before and after**

<!-- media: id=own-023 kind=stills shot=D07 before="kf v5" after="kf v6" caption="D07: smooth, idealised faces (kf v5) → riders with natural faces and real-bird phoenixes (kf v6)" -->
*Media:* [Before · key frames v5 · D07](../../media/gen/own-023-before.jpg) · [After · key frames v6 · D07](../../media/gen/own-023-after.jpg) — D07: smooth, idealised faces (kf v5) → riders with natural faces and real-bird phoenixes (kf v6) <!-- media-links -->

**Caught by** the owner only. The recommended key-frame brief asks whether faces look right and whether anything looks
CGI (`case/13-automated-eval.md`, template A, checks 3 and 7).

**Lesson.** Ask for real actors with natural skin, and ground mythical creatures in real animals.

### OWN-024 · F01 could be more photoreal {#own-024}

**Raised** [O042], 14 Dec 08:20 · **Shots** F01 (the farewell on the road) · **Status** fixed (kf v6)

**The owner's words**

> “F01 (can be more photorealistic)” [O042]

**What was wrong.** Posed, costume-bright figures and extra elements on the road.

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33): a more natural, candid farewell, muted robes, nothing extra on the road. Not raised again
on 14 Dec. F01 came back in the film for other reasons: a hidden cut (OWN-225 in `continuity-and-edit.md`) and, on
16 Dec, posed stiffness again ([OWN-271]).

**Before and after**

<!-- media: id=own-024 kind=stills shot=F01 before="kf v5" after="kf v6" caption="F01: a posed, costume-bright farewell (kf v5) → candid, muted robes, an empty road (kf v6)" -->
*Media:* [Before · key frames v5 · F01](../../media/gen/own-024-before.jpg) · [After · key frames v6 · F01](../../media/gen/own-024-after.jpg) — F01: a posed, costume-bright farewell (kf v5) → candid, muted robes, an empty road (kf v6) <!-- media-links -->

**Caught by** the owner only. The recommended briefs ask about realism explicitly (`case/13-automated-eval.md`).

**Lesson.** Candid staging and muted wardrobe read as real.

### OWN-025 · F02–F03: the mountains are not photoreal, over-exposed and ornate {#own-025}

**Raised** [O042], 14 Dec 08:20 · **Shots** F02, F02b, F03 (the white deer among green cliffs) · **Status** fixed (kf
v6)

**The owner's words**

> “F02 - F03 (mountains can be more photorealistic, looks over-exposed / too ornate again)” [O042]

**What was wrong.** Fantasy additions (a clifftop palace), a snowy alpine range out of place in eastern China, and a
deer too small to carry a rider.

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33): F02/F02b a real white deer in a real gorge, the palace removed; F03 real Huangshan-style
peaks in place of the alpine range, and a deer big enough to carry the rider. Not raised again. (The deer's size came
back in the round 5 cut; see [OWN-272].)

**Before and after**

<!-- media: id=own-025 kind=stills shot=F02 before="kf v5" after="kf v6" caption="F02: a clifftop palace and over-bright cliffs (kf v5) → a real white deer in a real gorge (kf v6)" -->
*Media:* [Before · key frames v5 · F02](../../media/gen/own-025-before.jpg) · [After · key frames v6 · F02](../../media/gen/own-025-after.jpg) — F02: a clifftop palace and over-bright cliffs (kf v5) → a real white deer in a real gorge (kf v6) <!-- media-links -->
<!-- media: id=own-025-b kind=stills shot=F03 before="kf v5" after="kf v6" caption="F03: a snowy alpine range (kf v5) → Huangshan-style peaks and a deer big enough to ride (kf v6)" -->
*Media:* [Before · key frames v5 · F03](../../media/gen/own-025-b-before.jpg) · [After · key frames v6 · F03](../../media/gen/own-025-b-after.jpg) — F03: a snowy alpine range (kf v5) → Huangshan-style peaks and a deer big enough to ride (kf v6) <!-- media-links -->

**Caught by** the owner only. Now the realism and "nothing extra" questions in the key-frame brief
(`case/13-automated-eval.md`).

**Lesson.** Keep scenery to the real mountains of the region, and check the scale of animals against their riders.

### OWN-028 · F06 over-exposed {#own-028}

**Raised** [O043], 14 Dec 08:40 · **Shots** F06 (Li Bai and the white deer on the mountain top) · **Status** fixed (kf
v7)

**The owner's words**

> “F06 seems a bit over-exposed for GPT.” [O043]

(The same message asked "What's wrong with GPT P01?", OWN-027 in `process-and-communication.md`.)

**What was wrong.** A bright sky with blown highlights.

**What was tried.** Two tries.

**The fix.** Try 2 kept (kf v7, 08:43, $0.12 with the free P01 restore). Not raised again. F06 had other problems in the
film: a second sun found by the first audit ([OWN-211]) and a scale jump (OWN-228 in `continuity-and-edit.md`).

**Before and after**

<!-- media: id=own-028 kind=stills shot=F06 before="kf v6" after="kf v7" caption="F06: a blown-out sky (kf v6) → exposure held (kf v7)" -->
*Media:* [Before · key frames v6 · F06](../../media/gen/own-028-before.jpg) · [After · key frames v7 · F06](../../media/gen/own-028-after.jpg) — F06: a blown-out sky (kf v6) → exposure held (kf v7) <!-- media-links -->

**Caught by** the owner only. Now the proposed luminance and saturation measure (`case/13-automated-eval.md`).

**Lesson.** As [OWN-017]: fix exposure against the reference the owner prefers.

### OWN-032 · B11–B12b less photoreal than NB3's {#own-032}

**Raised** [O048], 14 Dec 08:50 · **Shots** B11, B11b, B12, B12b (the heavenly rooster at sunrise) · **Status** fixed
(kf v11)

**The owner's words**

> “B11 - B12b is less photorealistic for the GPT version compared to NB 3.” [O048]

**What was wrong.** After the colour fix ([OWN-018]) the frames still looked illustrated: an ornamental rooster and
smooth skin. "Photorealistic" in the prompt did not say what real looks like.

**What was tried.** Nothing before the fix below.

**The fix.** kf v11 (08:55): a real rooster and real skin texture; $0.40 together with the C10 edit. Not raised again on
14 Dec. In the film, B12 came back with two suns ([OWN-211]).

**Before and after**

<!-- media: id=own-032 kind=stills shot=B11 before="kf v10" after="kf v11" caption="B11: an ornamental rooster, illustrated (kf v10) → a real rooster and real texture (kf v11)" -->
*Media:* [Before · key frames v10 · B11](../../media/gen/own-032-before.jpg) · [After · key frames v11 · B11](../../media/gen/own-032-after.jpg) — B11: an ornamental rooster, illustrated (kf v10) → a real rooster and real texture (kf v11) <!-- media-links -->

**Caught by** the owner only. Now the "does anything look CGI?" question in the key-frame brief
(`case/13-automated-eval.md`).

**Lesson.** Realism words must name real materials (feathers, skin, stone), not only "photorealistic".

### OWN-203 · The small people in the pavilion give the film away {#own-203}

**Raised** [O119] point 3, 16 Dec 08:38 · **Shots** P06 · **Status** fixed (v16); superseded by round 7's P06

**The owner's words**

> “3. Visual flaws with the small persons in the 亭子, making it obvious that the film is AI generated.” [O119]

(亭子: the pavilion.)

<!-- media: id=own-203-p29 kind=owner-picture file=p29_4149ecf251a4.webp caption="The owner's screenshot: P06 +6.68 s (film v14, frame 1264), a wide pavilion at night with ginkgo and maple, small figures inside; title 次年秋 东鲁" -->
*Media:* [the owner's picture p29](../../media/owner/p29_4149ecf251a4.webp) — The owner's screenshot: P06 +6.68 s (film v14, frame 1264), a wide pavilion at night with ginkgo and maple, small figures inside; title 次年秋 东鲁 <!-- media-links -->

**What was wrong.** Tiny generated figures are where image models fail: faces and hands melt at that size. The
reviewers also found that P06 and P07 showed a different place and season for what should be one scene.

**What was tried.**
1. v15: P06 and P07 became one Donglu autumn-night pavilion scene. The friends behind half-lowered bamboo blinds became
   small, still silhouettes, no faces readable.
2. `P06_fix` (GPT Image 2.6 edit): the blinds let all the way down, every head in a futou. The clip text: "The seated
   figures behind the blinds stay where they are; nobody appears or disappears." Verdict use ("begins as a soft
   back-view silhouette behind the blind").
3. Round 6: a new P06 key frame with a futou on every man (the costume rule, [OWN-201]); Omni clip, used.
4. Round 7: P06 redrawn with P07 and P08 as references, after the owner asked whether it was the same pavilion
   (OWN-276 in `continuity-and-edit.md`).

**The fix.** No small faces to fail: silhouettes behind lowered blinds. The owner did not raise the small figures
again.

**Before and after**

<!-- media: id=own-203 kind=stills shot=P06 before="film v14 +6.68s" after="film v19 +6.68s" caption="P06: tiny diners with failing faces (v14) → the round 7 pavilion, figures as soft silhouettes behind blinds (v19)" -->
*Media:* [Before · film v14 · P06 +6.7 s](../../media/gen/own-203-before.jpg) · [After · film v19 · P06 +6.7 s](../../media/gen/own-203-after.jpg) — P06: tiny diners with failing faces (v14) → the round 7 pavilion, figures as soft silhouettes behind blinds (v19) <!-- media-links -->

**Caught by** the owner only; no check existed on the delivered film. The recommended key-frame brief now asks that
background figures be "real people with faces, not mannequins or blurs" (`case/13-automated-eval.md`, template A, check 3).

**Lesson.** Keep crowds of tiny people out of focus (blinds, silhouettes, depth of field), or make them few and large.

### OWN-211 · Two suns in B12 {#own-211}

**Raised** [O119] point 11, 16 Dec 08:38 · **Shots** B12 (and F06) · **Status** fixed (v16)

**The owner's words**

> “11. B12出来两个太阳。” [O119]

(Two suns appear in B12.)

<!-- media: id=own-211-p37 kind=owner-picture file=p37_6842362f9ded.webp caption="The owner's screenshot: B12 +7.50 s (film v14), Li Bai laughing above a sea of clouds, with two suns in the sky" -->
*Media:* [the owner's picture p37](../../media/owner/p37_6842362f9ded.webp) — The owner's screenshot: B12 +7.50 s (film v14), Li Bai laughing above a sea of clouds, with two suns in the sky <!-- media-links -->

**What was wrong.** Nothing in the prompt limited the number of suns, and the v14 prompt invited one: "the sun low on
the horizon with soft visible rays", with Li Bai "arms open, head thrown back laughing". The shot came out with
two.

**What was tried.** The plan said "a single sun"; the new frame went further.

**The fix.** The new B12 key frame keeps the sun out of frame: "The sun itself is behind the camera, not in frame … no
sun disc in the sky." `B12_fix` then swapped the futou for the dream topknot. The round 1 clip was sent back for a gust
in the beard; the next take was used ("The gust is gone"). The same rule went into F06 ("exactly one sun") after the
first full-film audit's reviewer r8 found a second sun there. Not raised again.

**Before and after**

<!-- media: id=own-211 kind=stills shot=B12 before="film v14 +7.5s" after="film v19 +7.5s" caption="B12: two suns in the sky (v14) → the sun behind the camera, none in frame (v19)" -->
*Media:* [Before · film v14 · B12 +7.5 s](../../media/gen/own-211-before.jpg) · [After · film v19 · B12 +7.5 s](../../media/gen/own-211-after.jpg) — B12: two suns in the sky (v14) → the sun behind the camera, none in frame (v19) <!-- media-links -->

**Caught by** the owner in B12; the first audit's reviewer caught F06's second sun before the owner did. The
recommended briefs now ask every reviewer to check the picture against the line, including "sun count"
(`case/13-automated-eval.md`).

**Lesson.** For things that must be one (the sun, the moon), write "exactly one" or keep them out of frame, and put the
count in the reviewers' checklist.

### OWN-214 · C07 looks like anime {#own-214}

**Raised** [O119] point 14, 16 Dec 08:38 · **Shots** C07 · **Status** fixed (v16); superseded by round 7

**The owner's words**

> “14. C07这个人有点动漫感，得画的更写实。” [O119]

(The figure in C07 looks a bit like anime; it must be drawn more realistically.)

<!-- media: id=own-214-p39 kind=owner-picture file=p39_9bff4984c0f5.webp caption="The owner's screenshot: C07 +6.44 s (film v14), a tiny figure on a cliff under lightning, the mountains stylised and anime-like" -->
*Media:* [the owner's picture p39](../../media/owner/p39_9bff4984c0f5.webp) — The owner's screenshot: C07 +6.44 s (film v14), a tiny figure on a cliff under lightning, the mountains stylised and anime-like <!-- media-links -->

**What was wrong.** The old prompt asked for "a gigantic bolt of lightning … a tiny figure … dramatic", with no
reference picture. Vague epic wording gave a stylised picture.

**What was tried.**
1. v15: redrawn as a photorealistic still "shot on location", with the reference sheet; `C07_fix` for the topknot.
2. Clips: round 1 changed his headwear; round 2's bolt grew; the next take was used, its thunder checked on the
   flashes in round 5 and re-timed to the mended clip in round 6.
3. Round 7: a new frame and clip with one light and real rain, after the owner asked for more realism in C07 and C08
   (OWN-263 in `motion-and-physics.md`).

**The fix.** Photorealistic wording, the reference sheet, and natural light; then the round 7 realism pass. The owner
did not say "anime" again.

**Before and after**

<!-- media: id=own-214 kind=stills shot=C07 before="film v14 +6.44s" after="film v19 +6.44s" caption="C07: an anime-like storm (v14) → shot on location, one light, real rain (v19)" -->
*Media:* [Before · film v14 · C07 +6.4 s](../../media/gen/own-214-before.jpg) · [After · film v19 · C07 +6.4 s](../../media/gen/own-214-after.jpg) — C07: an anime-like storm (v14) → shot on location, one light, real rain (v19) <!-- media-links -->

**Caught by** the owner only. The recommended key-frame brief asks "Does anything look CGI?" (`case/13-automated-eval.md`,
template A, check 7).

**Lesson.** Ask for "photorealistic, shot on location" with natural light. Vague epic wording ("gigantic", "dramatic")
gives stylised pictures.

### OWN-222 · E04's 烟霞 is obviously AI-made {#own-222}

**Raised** [O120] bullet 1, 16 Dec 08:47 · **Shots** E04 · **Status** fixed (v16)

**The owner's words**

> “这个烟霞一眼就是AI generated。写实一点。” [O120]

(This 烟霞, yanxia, the "mist and rosy clouds" of the line 失向来之烟霞, "lost are the mists and rosy clouds of a
moment ago", is AI-generated at a glance. Make it more real.)

<!-- media: id=own-222-p45 kind=owner-picture file=p45_a4a1d6b479fc.webp caption="The owner's screenshot: E04 +3.67 s (film v14, frame 12642), Li Bai from behind at a lattice window, glowing ribbon-like light streaks over the lake; subtitle 失向来之烟霞" -->
*Media:* [the owner's picture p45](../../media/owner/p45_a4a1d6b479fc.webp) — The owner's screenshot: E04 +3.67 s (film v14, frame 12642), Li Bai from behind at a lattice window, glowing ribbon-like light streaks over the lake; subtitle 失向来之烟霞 <!-- media-links -->

**What was wrong.**
- The old clip text asked for "the ghost of rose-gold cloud appears over the lake and dissolves", and the clip
  showed glowing ribbons of light.
- The picture also contradicts the line: the clouds appear, where the line says they are lost.
- The first full-film audit (reviewer r7) found a dissolve hidden inside the clip: two ghost poets, the sun vanishing,
  warm to cold; a blocker. The machine flags had missed it, and `studio/qc.py`'s CHANGE_MIN was lowered from
  0.40 to 0.30 because of it (09:46, in the draft, before the gate's first commit `6f47abe`).

**What was tried.** Nothing before the fix below.

**The fix.** A new E04: grey dawn, the mist drifts off the lake and thins. "No sun, no coloured clouds. No glowing
lines, light ribbons or particles." A new key frame (topknot, robe unbelted) and an Omni clip, verdict use. That "no
glow" sentence went into every clip text from D01 to F07. Not raised again.

**Before and after**

<!-- media: id=own-222 kind=stills shot=E04 before="film v14 +3.67s" after="film v19 +3.67s" caption="E04: glowing ribbons of rose-gold light (v14) → grey dawn, real mist thinning off the lake (v19)" -->
*Media:* [Before · film v14 · E04 +3.7 s](../../media/gen/own-222-before.jpg) · [After · film v19 · E04 +3.7 s](../../media/gen/own-222-after.jpg) — E04: glowing ribbons of rose-gold light (v14) → grey dawn, real mist thinning off the lake (v19) <!-- media-links -->

**Caught by** the owner for the look; the audit found the hidden dissolve. Now the no-glow sentence in every clip text,
the hidden-dissolve check in `studio.qc`, and the clip reviewer's "anything fake-looking" question
(`case/13-automated-eval.md`).

**Lesson.** Ban glow, ribbons and particles by default. Show something vanishing with real weather.

### OWN-236 · The fairyland could be more magnificent: meet the earlier version halfway {#own-236}

**Raised** [O126] 16 Dec 10:24, with [O130] 10:39 · **Shots** D01–D09 · **Status** superseded ([OWN-243])

**The owner's words**

> “感觉仙境这一章可以稍微放开一些，可以更加瑰丽雄奇，有想象力一些。跟之前那个版本中和一下。你觉得呢？” [O126]
>
> “Just sent a few thoughts on the updated scene key frames. Otherwise, they look really good. After you addressed my comments, please sent the updated scene key frames for us to review. Looking forward to get the scene key frames to perfection!” [O130]

(O126: the 仙境, fairyland, chapter could open up a little: more magnificent and wondrous, more imaginative. Meet the
earlier version halfway. What do you think?)

<!-- media: id=own-236-p55 kind=owner-picture file=p55_4d622f69f82c.webp caption="The owner's reference: a strip of the earlier (14 Dec) fairyland, D01–D04" -->
*Media:* [the owner's picture p55](../../media/owner/p55_4d622f69f82c.webp) — The owner's reference: a strip of the earlier (14 Dec) fairyland, D01–D04 <!-- media-links -->
<!-- media: id=own-236-p56 kind=owner-picture file=p56_a82c3dcdb2f6.webp caption="The owner's reference: a strip of the earlier fairyland, D05–D09" -->
*Media:* [the owner's picture p56](../../media/owner/p56_a82c3dcdb2f6.webp) — The owner's reference: a strip of the earlier fairyland, D05–D09 <!-- media-links -->

**What was wrong.** Round 1 of the 16 Dec retake had rewritten every prompt for realism and the new, weary Li Bai, and
made the fairyland plainer than the 14 Dec original the owner was showing.

**What was tried.** D01–D09 were rewritten as "real but wondrous", with a new celestial grade line (round 2 and 3 key
frames). They came out over-saturated ([OWN-240]).

**The fix.** None from this direction: the film went back to the original frames ([OWN-243]). The emotional side of
the same note is [OWN-238], in `identity-and-faces.md`.

**Before and after**

No picture: the round 2 and 3 fairyland frames never reached a cut. The owner's own grid of round 2 is p58 under
[OWN-240]; the result of going back is under [OWN-243].

**Caught by** the owner only. The key-frame reviewers and the main session had approved the round 2 fairyland. The
proposed fix is a comparison with the approved look, not new wording (`case/13-automated-eval.md`).

**Lesson.** When asked to "meet the earlier version halfway", start from the earlier frames, not from new wording.

### OWN-239 · The dream scenes may be exaggerated, with tension {#own-239}

**Raised** [O129], 16 Dec 10:36 · **Shots** A04–A08, C05–C10 · **Status** partly fixed / unclear

**The owner's words**

> “另外既然是梦境 - 天姥连天向天横，势拔五岳掩赤城。
>
> 洞天石扉，訇然中开。
>
> 等等场景都可以夸张一些的，需要表现的有一些张力，不用完全写实。这一点也需要和前一个版本中和一下？” [O129]

(Also, since it is a dream, scenes such as 天姥连天向天横，势拔五岳掩赤城, "Tianmu reaches to the sky and stretches
across it, towering over the Five Peaks and hiding Chicheng", and 洞天石扉，訇然中开, "the stone doors of the grotto
heaven crash open in the middle", can be exaggerated. They need some tension and need not be fully realistic. Should
this also meet the previous version halfway?)

**What was wrong.** The retake had pushed every shot toward plain realism, including the ones whose lines are
hyperbole.

**What was tried.** A04–A08 and C05–C10 were rewritten at "dream scale" in round 3 of the key frames: huge landforms and
a tiny figure.

**The fix.** Partly. The scale went too far in at least one shot: on the round 5 cut the owner asked for C09's figure
to be bigger, "原来这个比例就挺好" (the original proportion was good), and C09 was shot again (OWN-264 in
`continuity-and-edit.md`). The owner also asked for more realism in C07 and C08 (OWN-263 in `motion-and-physics.md`).
How much of the exaggeration survives in the final film is not recorded; comparing the v14 and v15 key frames of
A04–A08 and C05–C10 (`key_frames.jpg`, and `frame_prompts.json`, which keeps each v14 prompt beside the new one) would
settle it.

**Before and after**

<!-- media: id=own-239 kind=stills shot=C09 before="film v14" after="film v17" caption="C09: the 14 Dec proportion (v14) → the dream-scale rewrite with a tiny figure, which the owner later reversed (v17)" -->
*Media:* [Before · film v14 · C09 +6.0 s](../../media/gen/own-239-before.jpg) · [After · film v17 · C09 +6.0 s](../../media/gen/own-239-after.jpg) — C09: the 14 Dec proportion (v14) → the dream-scale rewrite with a tiny figure, which the owner later reversed (v17) <!-- media-links -->

**Caught by** the owner only. Scale and stylisation are taste calls for the director (`case/13-automated-eval.md`, when to
bring in a human).

**Lesson.** "Exaggerated but real" needs an agreed reference frame before a round of rewrites. Check a change of scale
against the previously approved take.

### OWN-240 · The colour is too saturated and the scenes less pleasing {#own-240}

**Raised** [O131], 16 Dec 10:42 · **Shots** D01–D06 (round 2 fairyland) · **Status** fixed (reverted; [OWN-243])

**The owner's words**

> “Color is too saturated, and the scenes are not as aesthetically pleasing. Can we compare the version before the fix vs. the original version (before we initiate the auditing) + just swap in Li Bai's face?” [O131]

<!-- media: id=own-240-p58 kind=owner-picture file=p58_24e7d96244f0.webp caption="The owner's screenshot: the round 2 fairyland, D01–D06, a saturated golden dawn, an ornate golden palace, rainbow robes, Li Bai laughing in a futou" -->
*Media:* [the owner's picture p58](../../media/owner/p58_24e7d96244f0.webp) — The owner's screenshot: the round 2 fairyland, D01–D06, a saturated golden dawn, an ornate golden palace, rainbow robes, Li Bai laughing in a futou <!-- media-links -->
<!-- media: id=own-240-p61 kind=owner-picture file=p61_f3cac3dfa4d8.webp caption="The seven-version page the owner sent back (D03, original with only the face swapped); its list gives each version's saturation" -->
*Media:* [the owner's picture p61](../../media/owner/p61_f3cac3dfa4d8.webp) — The seven-version page the owner sent back (D03, original with only the face swapped); its list gives each version's saturation <!-- media-links -->

**What was wrong.** Measured afterwards: about 1.8 times the original's saturation (means 69–106 against 32–61; from
1.3 times on D06 to 2.8 times on D02; the 11:02 reply said 1.5 on D04). The page's own list for D03: original 47,
face swap 47, face plus futou 47, regeneration 49, round 1 61, current 100, current toned 48. The cause was Claude's
new colour wording (the celestial grade line, "rich, deep … azure", gilded, "dawn above a sea of cloud") on top of GPT
Image's own saturation, not the model alone.
The key-frame reviewers and the main session had called the chapter magnificent.

**What was tried.** A seven-version comparison page per shot (11:02): the v14 original; the original with only the face
swapped; the face swap plus the futou; a regeneration from the original prompt; round 1; the current round; and the
current round toned to the original colours.

**The fix.** The owner did not pick per shot; they asked for the original dream back ([OWN-243]), and the original
frames were kept.

**Before and after**

No picture: the round 2 frames never reached a cut. The owner's p58 is the "before"; [OWN-243] shows the frames that
replaced them in the film.

**Caught by** the owner only. Now the proposed look-regression check per shot against the approved take and the look
reference (`case/13-automated-eval.md`, "Bars"; `eval_utils/look_regression.py` since round 11, checked after the fact
on these dream frames).

**Lesson.** Measure saturation against the approved look before showing new frames, and don't add colour words to a
look the owner liked.

### OWN-243 · Keep the original dream: try a regeneration and an edit {#own-243}

**Raised** [O144] 16 Dec 11:56, with [O146] 12:08 and [O148] 12:19 · **Shots** D01–D09, E01 · **Status** fixed (v15
frames, v16 clips)

**The owner's words**

> “仙境还是要重新画吗？我还是喜欢原版的梦境，你要不用原版梦境的prompt再generate一遍？然后再试一版直接在原版梦境上做editing” [O144]
>
> “无李白的这几张就根据quality挑选更好的一张吧” [O146]
>
> “I like your recommendations, agree with all of them.” [O148]

(O144: Does the fairyland still have to be redrawn? I still like the original dream. Why not generate it again from
the original dream's prompts, and then try a version that edits the original dream directly? O146: for the frames
without Li Bai, pick the better one by quality.)

<!-- media: id=own-243-p60 kind=owner-picture file=p60_5601b5be4289.webp caption="The owner's screenshot: the review card for the new E01, Li Bai raising a cup among feather-cloaked immortals, gold-toned and saturated" -->
*Media:* [the owner's picture p60](../../media/owner/p60_5601b5be4289.webp) — The owner's screenshot: the review card for the new E01, Li Bai raising a cup among feather-cloaked immortals, gold-toned and saturated <!-- media-links -->
<!-- media: id=own-243-p61 kind=owner-picture file=p61_f3cac3dfa4d8.webp caption="The owner's screenshot: the seven-version page, D03 original with only the face swapped" -->
*Media:* [the owner's picture p61](../../media/owner/p61_f3cac3dfa4d8.webp) — The owner's screenshot: the seven-version page, D03 original with only the face swapped <!-- media-links -->
<!-- media: id=own-243-p63 kind=owner-picture file=p63_22e43e4b16a5.webp caption="The owner's screenshot: D04 and D05, original (recommended) against regenerated" -->
*Media:* [the owner's picture p63](../../media/owner/p63_22e43e4b16a5.webp) — The owner's screenshot: D04 and D05, original (recommended) against regenerated <!-- media-links -->
<!-- media: id=own-243-p64 kind=owner-picture file=p64_4231ca0477fb.webp caption="The owner's screenshot: D06, D07 and D08, original against regenerated; D07's regenerated phoenix looks like a pheasant" -->
*Media:* [the owner's picture p64](../../media/owner/p64_4231ca0477fb.webp) — The owner's screenshot: D06, D07 and D08, original against regenerated; D07's regenerated phoenix looks like a pheasant <!-- media-links -->

**What was wrong.** The retake had replaced a fairyland the owner loved. Regenerating from the original prompts did not
bring it back: the new takes came out weaker, with plainer compositions, and D07's phoenixes became pheasants.

**What was tried.** A comparison page per shot (original, edited original, regenerated), about $1 of images.

**The fix.** The picks, imported at 12:20–12:22:
- D01, D03, D09: the original v14 frame edited with GPT Image 2.6 and the dream sheet, so only Li Bai changes, then
  resized back to 1344×756 with a light unsharp mask (radius 1; 25/15/0 %). Whether such an edit leaves artefacts is
  OWN-244 in `motion-and-physics.md`.
- D02, D04–D07: the originals, unchanged.
- D08: regenerated from the original prompt, word for word.
- E01: reuses D09's frame.
- New clip texts with no glow, sparkles or particles. The original dream clips were not reused (morphs, loops, merged
  birds, sparkles).
The owner agreed [O148] and later called the chapter "very good" when Claude touched it again (OWN-285 in
`process-and-communication.md`). Tianmu decision: the fairyland keeps its 14 Dec look.

**Before and after**

<!-- media: id=own-243 kind=stills shot=D03 before="film v14" after="film v19" caption="D03: the 14 Dec frame (v14) → the same frame edited so only Li Bai changes (v19)" -->
*Media:* [Before · film v14 · D03 +4.0 s](../../media/gen/own-243-before.jpg) · [After · film v19 · D03 +4.0 s](../../media/gen/own-243-after.jpg) — D03: the 14 Dec frame (v14) → the same frame edited so only Li Bai changes (v19) <!-- media-links -->
<!-- media: id=own-243-b kind=stills shot=D08 before="film v14" after="film v17" caption="D08: the 14 Dec frame (v14) → regenerated from the original prompt word for word (v17; the round 7 change is OWN-268)" -->
*Media:* [Before · film v14 · D08 +6.0 s](../../media/gen/own-243-b-before.jpg) · [After · film v17 · D08 +6.0 s](../../media/gen/own-243-b-after.jpg) — D08: the 14 Dec frame (v14) → regenerated from the original prompt word for word (v17; the round 7 change is OWN-268) <!-- media-links -->

**Caught by** the owner only. Now the recommended rules: compare with the last approved version, lock approved shots,
and make the smallest change that fixes the fault (`case/13-automated-eval.md`, "Rules" 8 and 9; the lock list is in
`case/12-review-loop.md`).

**Lesson.** When the owner loves an earlier look, edit that exact frame minimally rather than regenerate it.

### OWN-271 · The farewell needs more realism and natural motion {#own-271}

**Raised** [O184], 16 Dec 19:46 · **Shots** F01 · **Status** fixed (v19)

**The owner's words**

> “留别这个场景 realism可以再加强一些，包括motion的自然程度” [O184]

(The 留别, liubie, parting scene could be more realistic, including how natural the motion is.)

<!-- media: id=own-271-p83 kind=owner-picture file=p83_96a8756e8f58.webp caption="The owner's screenshot: F01 +2.78 s (film v17, frame 13758), Li Bai with a bundle salutes friends in futou under autumn willows; title 六·留别; stiff and posed" -->
*Media:* [the owner's picture p83](../../media/owner/p83_96a8756e8f58.webp) — The owner's screenshot: F01 +2.78 s (film v17, frame 13758), Li Bai with a bundle salutes friends in futou under autumn willows; title 六·留别; stiff and posed <!-- media-links -->

**What was wrong.** Li Bai and his seven friends all hold the same cupped salute at the same moment, like a posed
group photograph. No check scored realism or the naturalness of motion.

**What was tried.** Nothing before the fix below.

**The fix.** A new key frame and a Seedance 2.5 clip: an unposed parting. People stand at different distances doing
different things (one bows, one grips his forearms, the old man nods, others talk), wind in the willows, real skin and
cloth. Futou, sword and bundle kept. Restored with Topaz Starlight; face checks after the restore 0.67 / 0.63 / 0.57.
Checked by eye; no further note.

**Before and after**

<!-- media: id=own-271 kind=clip shot=F01 before="film v17" after="film v19" caption="F01: a posed group in one identical salute (v17) → an unposed parting, each person doing something different (v19)" -->
*Media:* [clip](../../media/gen/own-271.mp4) · [still](../../media/gen/own-271.jpg) — F01: a posed group in one identical salute (v17) → an unposed parting, each person doing something different (v19) <!-- media-links -->
<!-- media: id=own-271-b kind=stills shot=F01 before="film v17 +2.78s" after="film v19 +2.78s" caption="F01 at the owner's moment: the posed salute (v17) → the unposed parting (v19)" -->
*Media:* [Before · film v17 · F01 +2.8 s](../../media/gen/own-271-b-before.jpg) · [After · film v19 · F01 +2.8 s](../../media/gen/own-271-b-after.jpg) — F01 at the owner's moment: the posed salute (v17) → the unposed parting (v19) <!-- media-links -->

**Caught by** the owner only. The recommended briefs now ask about realism and staging explicitly
(`case/13-automated-eval.md`, "Brief templates").

**Lesson.** Give each person in a group a different action. Identical poses read as staged.

### OWN-273 · The round 6 D01 is far worse than round 5's: ornate and saturated {#own-273}

**Raised** [O187], 16 Dec 19:49 · **Shots** D01 (the round 6 retake) · **Status** fixed (v19)

**The owner's words**

> “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.” [O187]

<!-- media: id=own-273-p85 kind=owner-picture file=p85_5497c93701ed.webp caption="The owner's screenshot: the round 6 D01 at +1.0, +3.5, +6.17 and +8.0 s, a saturated blue and orange sky, an ornate look" -->
*Media:* [the owner's picture p85](../../media/owner/p85_5497c93701ed.webp) — The owner's screenshot: the round 6 D01 at +1.0, +3.5, +6.17 and +8.0 s, a saturated blue and orange sky, an ornate look <!-- media-links -->
<!-- media: id=own-273-p86 kind=owner-picture file=p86_09fb9142fb70.webp caption="The owner's screenshot: round 5's D01 at +6.17 s, a pale sky and plain look, head thrown back laughing" -->
*Media:* [the owner's picture p86](../../media/owner/p86_09fb9142fb70.webp) — The owner's screenshot: round 5's D01 at +6.17 s, a pale sky and plain look, head thrown back laughing <!-- media-links -->

**What was wrong.** To fix the face ([OWN-267]), round 6 regenerated D01's key frame (warm gold clouds, a deep blue
sky), and the whole look changed with it. The checks compared each take with its prompt, never with the previous
approved take.

**What was tried.** Nothing before the fix below.

**The fix.** Round 7 went back to round 5's take (its key frame, and its clip text for a new Omni clip; both prompts
pinned in `production.json`) and changed only the face, with a retouch that carries the dream sheet ([OWN-267]).
Checked by eye; no further note. Claude recorded "change only what the note asks" in `notes/decisions.md` as a
standing lesson.

**Before and after**

<!-- media: id=own-273 kind=stills shot=D01 before="film v18 +6.17s" after="film v19 +6.17s" caption="D01: the ornate, saturated round 6 retake (v18) → round 5's plain look with only the face changed (v19)" -->
*Media:* [Before · film v18 · D01 +6.2 s](../../media/gen/own-273-before.jpg) · [After · film v19 · D01 +6.2 s](../../media/gen/own-273-after.jpg) — D01: the ornate, saturated round 6 retake (v18) → round 5's plain look with only the face changed (v19) <!-- media-links -->
<!-- media: id=own-273-b kind=stills shot=D01 before="film v17 +6.17s" after="film v18 +6.17s" caption="How the regression happened: round 5's D01 (v17) → the round 6 retake that changed the whole look to fix a face (v18)" -->
*Media:* [Before · film v17 · D01 +6.2 s](../../media/gen/own-273-b-before.jpg) · [After · film v18 · D01 +6.2 s](../../media/gen/own-273-b-after.jpg) — How the regression happened: round 5's D01 (v17) → the round 6 retake that changed the whole look to fix a face (v18) <!-- media-links -->

**Caught by** the owner only. Now the recommended rules: compare with the last approved take, run the look-regression
check against it, and make the smallest change that fixes the fault (`case/13-automated-eval.md`, "Bars" and "Rules" 8 and
9).

**Lesson.** Change only what the note asks. A face fix must not become a new shot.

### OWN-278 · A07 is blurry {#own-278}

**Raised** [O192], 16 Dec 20:05 · **Shots** A07, and with it every soft Seedance clip · **Status** fixed (v19)

**The owner's words**

> “这有点模糊” [O192]

(This is a bit blurry.)

<!-- media: id=own-278-p91 kind=owner-picture file=p91_f9a8991f15fe.webp caption="The owner's screenshot: A07 +1.27 s (film v18, cut frame 3757), a waterfall under a rock arch; soft" -->
*Media:* [the owner's picture p91](../../media/owner/p91_f9a8991f15fe.webp) — The owner's screenshot: A07 +1.27 s (film v18, cut frame 3757), a waterfall under a rock arch; soft <!-- media-links -->

**What was wrong.** Every Seedance 2.5 clip comes back at 1280×720 with about half the fine detail of a Gemini Omni
clip. Against each clip's own key frame: median 0.15 for Seedance against 0.28 for Omni; A07 0.09, the softest C10
0.08. The later `detail_scan.py` measure (Laplacian energy against the key frame, whole frame): Seedance 2.5 0.49–0.90
(the 13 under 0.8 at 0.49–0.73), Omni 0.59–1.07 (11 under 0.8). No softness measure existed before this note.

**What was tried.** Trials on A07 and C04, about $2.30: Topaz Proteus (A07 45 → 120 on the measure, C04 barely moved),
SeedVR2, FlashVSR and Topaz Starlight.

**The fix.** Topaz Starlight Precise 2.5 (`fal-ai/topaz/upscale/video`, factor 1, frame count unchanged), run by a new
`studio/restore.py` step that keeps the originals and writes notes (`clips/restored.json`). Thirteen Seedance clips
under 0.8 were restored: A07, B05, B08, C03, C04, C05, C08, C09, C10, D08, E06, F01, F07. Cost $3.16, plus $0.21 for a
stopped first B08 request; A07 alone $0.2408. A07's sharpness went from 3.2 to 11.3, framing and motion unchanged.
The 11 Omni clips under 0.8 were left alone and drew no softness note.
D02, F04 and the Omni clips were left as they were. The restored clips are about three times larger (A07 20 → 61 MB),
which forced memory work on the mix. No further note.

**Before and after**

<!-- media: id=own-278 kind=stills shot=A07 before="film v18 +1.27s" after="film v19 +1.27s" caption="A07: a soft Seedance clip (v18) → restored with Topaz Starlight, about 3.5 times the detail (v19)" -->
*Media:* [Before · film v18 · A07 +1.3 s](../../media/gen/own-278-before.jpg) · [After · film v19 · A07 +1.3 s](../../media/gen/own-278-after.jpg) — A07: a soft Seedance clip (v18) → restored with Topaz Starlight, about 3.5 times the detail (v19) <!-- media-links -->

**Caught by** the owner. Now `detail_scan.py` on every clip, with a look at a crop before a restore, since the ratio
also falls with depth of field or motion blur (`case/13-automated-eval.md`, "Bars" and "Softness").

**Lesson.** Measure detail per clip against its key frame, and restore by measure, not by eye.

### OWN-279 · The eave drip in B06 looks fake {#own-279}

**Raised** [O193], 16 Dec 20:06 · **Shots** B06 · **Status** fixed (v19)

**The owner's words**

> “屋顶的雨水滴的有点假了” [O193]

(The rain dripping from the roof looks a bit fake.)

<!-- media: id=own-279-p92 kind=owner-picture file=p92_b0bd2726301c.webp caption="The owner's screenshot: B06 +5.64 s (film v18, frame 5614), Li Bai from behind at the lodge door; a single large glassy drop hangs from the eave tile" -->
*Media:* [the owner's picture p92](../../media/owner/p92_b0bd2726301c.webp) — The owner's screenshot: B06 +5.64 s (film v18, frame 5614), Li Bai from behind at the lodge door; a single large glassy drop hangs from the eave tile <!-- media-links -->

**What was wrong.** The clip prompt asked for it twice: "a drop falls from the eaves". A single large hero drop in
close view reads as CGI. The re-audit of the round 6 cut (reviewer g3, 19:14–19:25, before the owner's note) had
flagged the drip, but only as a minor.

**What was tried.** Nothing before the fix below.

**The fix.** B06 re-animated from the same key frame without the drop; the eaves stay still. Omni, mended for dropped
frames. Checked by eye; no further note.

**Before and after**

<!-- media: id=own-279 kind=clip shot=B06 before="film v18" after="film v19" caption="B06: a single glassy drop falls from the eave (v18) → the same shot with still eaves (v19)" -->
*Media:* [clip](../../media/gen/own-279.mp4) · [still](../../media/gen/own-279.jpg) — B06: a single glassy drop falls from the eave (v18) → the same shot with still eaves (v19) <!-- media-links -->
<!-- media: id=own-279-b kind=stills shot=B06 before="film v18 +5.64s" after="film v19 +5.64s" caption="B06 at the owner's moment: the hanging drop (v18) → no drop (v19)" -->
*Media:* [Before · film v18 · B06 +5.6 s](../../media/gen/own-279-b-before.jpg) · [After · film v19 · B06 +5.6 s](../../media/gen/own-279-b-after.jpg) — B06 at the owner's moment: the hanging drop (v18) → no drop (v19) <!-- media-links -->

**Caught by** a reviewer first, rated too low; then the owner. The recommended clip brief now says "Something that looks
fake is at least major" (`case/13-automated-eval.md`, template B).

**Lesson.** Small hero details (a single drop) look fake in close-up. Leave them out unless they matter, and rate
"looks fake" as major.

### OWN-280 · C04 is slightly blurry {#own-280}

**Raised** [O194], 16 Dec 20:07 · **Shots** C04 · **Status** fixed (v19)

**The owner's words**

> “这里稍微有点模糊” [O194]

(This is slightly blurry here.)

<!-- media: id=own-280-p93 kind=owner-picture file=p93_47440a85d75a.webp caption="The owner's screenshot: C04 +6.75 s (film v18, frame 8137), Li Bai by a pine in the storm; slightly blurry" -->
*Media:* [the owner's picture p93](../../media/owner/p93_47440a85d75a.webp) — The owner's screenshot: C04 +6.75 s (film v18, frame 8137), Li Bai by a pine in the storm; slightly blurry <!-- media-links -->

**What was wrong.** The same cause as [OWN-278]: a Seedance 2.5 clip, with a detail ratio of 0.16 against its key
frame on the first measure (0.73 on `detail_scan.py`'s scale).

**What was tried.** C04 was one of the two trial shots for the upscalers; Topaz Proteus barely moved it.

**The fix.** Restored with Topaz Starlight, together with the other soft clips ([OWN-278]). Because a generative
restore can change a face, the face was checked again: 0.55 / 0.56 / 0.65, all above the same-person line of 0.363
([OWN-213]). No further note.

**Before and after**

<!-- media: id=own-280 kind=stills shot=C04 before="film v18 +6.75s" after="film v19 +6.75s" caption="C04: a soft Seedance clip (v18) → restored, face unchanged (v19)" -->
*Media:* [Before · film v18 · C04 +6.8 s](../../media/gen/own-280-before.jpg) · [After · film v19 · C04 +6.8 s](../../media/gen/own-280-after.jpg) — C04: a soft Seedance clip (v18) → restored, face unchanged (v19) <!-- media-links -->

**Caught by** the owner. Now `detail_scan.py` on every clip, then `idscan.py` again after any restore
(`case/13-automated-eval.md`).

**Lesson.** Re-check identity after any upscaler: generative restores can change faces.

### OWN-281 · P02 needs more photorealism: fake extras and a faceless emperor {#own-281}

**Raised** [O195] (first screenshot), 16 Dec 20:12 · **Shots** P02 · **Status** fixed (v19)

**The owner's words**

> “一开始这 photorealism可以再增强一点，背景人物有点假，远处的皇帝是无脸人？第二个截图这李白跟背景的对比度有点太强烈，人像Photoshop到背景上去的。” [O195]

(At the start, the photorealism could be stronger; the background figures look a bit fake; is the emperor in the
distance a faceless man? In the second screenshot Li Bai's contrast against the background is too strong, as if he
were photoshopped onto it. The second half is OWN-282, in `motion-and-physics.md`.)

<!-- media: id=own-281-p94 kind=owner-picture file=p94_992dfc4937d8.webp caption="The owner's screenshot: P02 +1.24 s (film v18, frame 245), a court hall with bowing officials holding tablets; the emperor tiny and faceless on the throne" -->
*Media:* [the owner's picture p94](../../media/owner/p94_992dfc4937d8.webp) — The owner's screenshot: P02 +1.24 s (film v18, frame 245), a court hall with bowing officials holding tablets; the emperor tiny and faceless on the throne <!-- media-links -->

**What was wrong.** A mannequin-like crowd of officials and a tiny, soft emperor. The prompt said "officials", and the
model drew identical figures. The owner had already flagged AI-looking extras once ([OWN-203]), but no reviewer's
checklist asked about them.

**What was tried.** Nothing before the fix below.

**The fix.** A new key frame with real, varied courtiers (ages, builds, skin, posture) and the emperor's face readable
on the dais. Re-animated on Omni and mended for dropped frames. Checked by eye; no further note.

**Before and after**

<!-- media: id=own-281 kind=stills shot=P02 before="film v18 +1.24s" after="film v19 +1.24s" caption="P02: mannequin courtiers and a faceless emperor (v18) → varied courtiers and a readable emperor (v19)" -->
*Media:* [Before · film v18 · P02 +1.2 s](../../media/gen/own-281-before.jpg) · [After · film v19 · P02 +1.2 s](../../media/gen/own-281-after.jpg) — P02: mannequin courtiers and a faceless emperor (v18) → varied courtiers and a readable emperor (v19) <!-- media-links -->

**Caught by** the owner only. The recommended briefs now ask about "AI-looking extras" in every review: "Background
figures are real people with faces, not mannequins or blurs" (`case/13-automated-eval.md`, template A, check 3).

**Lesson.** Describe extras as individuals (age, build, posture). "Officials" alone gives mannequins.
