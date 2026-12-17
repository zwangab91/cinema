# Costume, props and period

A costume, props or period issue is anything a viewer who knows Tang China would stop at. A hat is on in one shot
and off in the next. An accessory comes and goes. A prop appears twice. An effect or a set belongs to another age
(plate glass, a Ming or Qing palace). A poetic image is drawn as literal physics. In Tianmu the common causes were
these:

- **Headwear and accessories were never written into the prompts.** GPT Image 2.6 chose them shot by shot: it added a
  幞头 (futou, the soft black cap Tang men wore in public) in some shots and a bare 发髻 (topknot) with a 发簪 (hairpin)
  in others.
- **A prop named twice was drawn twice.** "A wine gourd hanging at his belt" in the key-frame prompt and "he drinks
  from his gourd" in the clip text gave two gourds.
- **Effects and sets were not checked against the period.** A glass-shatter effect stood for a sudden waking; a vision
  of a court hall stood for the past.
- **Claude's first costume rule had no research behind it.** "Headwear, always: a black soft gauze futou" settled the
  hat question by decree, until the owner asked whether it was right for the Tang.
- **The poem's hyperbole was taken literally.** 天台四万八千丈，对此欲倒东南倾 (Tiantai, 48,000 feet high, seems to
  topple to the south-east before it) became a bent mountain.

Prevention is taught in `case/03-research-and-ground-truth.md` (a sourced dress and props study per scene type before any
frame), `case/05-characters-and-identity.md` (one reference sheet per look, passed to every shot) and
`case/08-continuity-and-coherence.md` (prop and costume continuity across shots). Times are UTC. "film vN" is a saved cut
(v13/v14 the first GPT Image 2.6 film, v17 round 5, v18 round 6, v19 round 7); "kf vN" is a 14 Dec key-frame set.

### OWN-022 · A08: the poem's hyperbole drawn as a leaning mountain {#own-022}

**Raised** [O042], 14 Dec 08:20 · **Shots** A08 (GPT key frame) · **Status** fixed (kf v6)

**The owner's words**

> “A08 (I think it's somehow influenced by the prompt of "the nearer one seeming to lean and bow toward the far taller peak", this line is meant for exaggeration, and I don't think it should be take literal, I think the NB version interprets this well)” [O042]

(This was one item in a longer message that began “Holistically review the frames again and let me know of any
issues?” [O042]; "the NB version" is the Nano Banana 3 key frame, which the owner was comparing against.)

**What was wrong.** A08 shows Tiantai before Tianmu. The prompt carried the poem's image word for word: "the nearer one
seeming to lean and bow toward the far taller peak". GPT Image 2.6 drew a mountain that actually bends, with an
overhanging cliff. The line is hyperbole (对此欲倒东南倾); Nano Banana 3 had read it as composition.

**What was tried.** Nothing before the fix below.

**The fix.** kf v6 (08:33, part of the 21-frame holistic round, $1.436): two upright granite peaks, the nearer simply
lower and smaller, no overhanging cliff. The final prompt (v16) keeps the idea as composition: Tiantai low and forested
in the left foreground, "its long slope leaning down to the right toward the great mountain". Not raised again.

**Before and after**

<!-- media: id=own-022 kind=stills shot=A08 before="kf v5" after="kf v6" caption="A08: a mountain bent toward the far peak (kf v5) → two upright peaks, the nearer one lower (kf v6)" -->
*Media:* [Before · key frames v5 · A08](../../media/gen/own-022-before.jpg) · [After · key frames v6 · A08](../../media/gen/own-022-after.jpg) — A08: a mountain bent toward the far peak (kf v5) → two upright peaks, the nearer one lower (kf v6) <!-- media-links -->

**Caught by** the owner only; no check read poem lines against key frames on 14 Dec. The recommended key-frame
reviewer brief now asks, per shot, whether the picture shows what the line says, and with nothing extra
(`case/13-automated-eval.md`, template A, check 5).

**Lesson.** Render poetic hyperbole through scale, composition and camera, never as literal physics. Keep the poem's
own figurative words out of the image prompt.

### OWN-201 · Li Bai wears a hat in one shot and not in the next {#own-201}

**Raised** [O119] point 1, 16 Dec 08:38 · **Shots** P02 → P03, and every Li Bai shot · **Status** fixed (v16; P06 in
v18)

**The owner's words**

> “1. Li Bai is wearing a hat, and immediately next scene, he's not wearing a hat.” [O119]

<!-- media: id=own-201-p26 kind=owner-picture file=p26_5c4385f80086.webp caption="The owner's screenshot: the court, Li Bai from behind in a black futou with streamers and an embroidered white robe; probably P02" -->
*Media:* [the owner's picture p26](../../media/owner/p26_5c4385f80086.webp) — The owner's screenshot: the court, Li Bai from behind in a black futou with streamers and an embroidered white robe; probably P02 <!-- media-links -->
<!-- media: id=own-201-p27 kind=owner-picture file=p27_0e37b80959d5.webp caption="The owner's screenshot: P03 +1.05 s (film v14, frame 457), Li Bai bareheaded, a topknot with a gold crown or pin" -->
*Media:* [the owner's picture p27](../../media/owner/p27_0e37b80959d5.webp) — The owner's screenshot: P03 +1.05 s (film v14, frame 457), Li Bai bareheaded, a topknot with a gold crown or pin <!-- media-links -->

**What was wrong.** The hat was never written into any prompt. GPT Image 2.6 added a futou on its own in P02 (and
B04), and drew him bareheaded in P03. Most Li Bai shots had no reference picture to hold the look. The same fault ran
through the Mirror Lake shots ([OWN-208]).

**What was tried.**
1. 08:47, Claude's call: a futou in every shot. The bible said "Headwear, always: a black soft gauze futou (软脚幞头)
   with two long soft tails hanging behind. Never a bare topknot, never a hairpin showing", carried by the new
   reference sheet REF_libai (GPT Image 2.6, from the classic portrait; [OWN-207]). 60 key frames were regenerated at
   10:10–10:14 ($4.11 with the sheet's two takes).
2. The owner asked whether that was right for the Tang ([OWN-242]). The owner's rule [O143] and the costume research
   replaced it with two looks:
   - REF_libai (futou) for reality: the court, the Donglu pavilion, the farewell;
   - REF_libai_dream (bare topknot with a plain wooden hairpin; an edit of the first sheet, so the face is the same)
     from falling asleep to waking;
   - B01 shows him taking the futou off and leaving it on the table, so the change is seen.
   The studio gained `LIBAI_SHEETS` and a per-shot `sheet` option (commit `61fef75`, 352 tests). Kept dream frames got
   hair-only edits (`*_fix` jobs, GPT Image 2.6) in the corrections round of 11:41–11:47.
3. Round 5's re-audit found P06 still showed him bareheaded at the Donglu pavilion, against the rule. Round 6 gave P06
   a new key frame with a futou on every man (film v18).

**The fix.** The two-look rule, a sheet per look, and the sheet named on every Li Bai shot. The round 7 cut check
(`changed_shots_in_cut.jpg`) confirmed "futou in the court, pavilion and farewell; topknot from the dream to waking".
The owner never raised the hat again after the rule. Tianmu decision: futou in reality, bare topknot in the dream.

**Before and after**

<!-- media: id=own-201 kind=clip shot=P03 before="film v14 P02→P03" after="film v19 P02→P03" caption="The P02→P03 cut: futou, then bareheaded (v14) → futou in both shots (v19)" -->
*Media:* [clip](../../media/gen/own-201.mp4) · [still](../../media/gen/own-201.jpg) — The P02→P03 cut: futou, then bareheaded (v14) → futou in both shots (v19) <!-- media-links -->
<!-- media: id=own-201-b kind=stills shot=P03 before="film v14 +1.05s" after="film v19 +1.05s" caption="P03: bareheaded with a gold pin (v14) → the futou of the reality look (v19)" -->
*Media:* [Before · film v14 · P03 +1.1 s](../../media/gen/own-201-b-before.jpg) · [After · film v19 · P03 +1.1 s](../../media/gen/own-201-b-after.jpg) — P03: bareheaded with a gold pin (v14) → the futou of the reality look (v19) <!-- media-links -->
<!-- media: id=own-201-c kind=stills shot=P06 before="film v17" after="film v18" caption="P06: bareheaded at the Donglu pavilion against the rule (round 5) → a futou on every man (round 6)" -->
*Media:* [Before · film v17 · P06 +4.5 s](../../media/gen/own-201-c-before.jpg) · [After · film v18 · P06 +4.5 s](../../media/gen/own-201-c-after.jpg) — P06: bareheaded at the Donglu pavilion against the rule (round 5) → a futou on every man (round 6) <!-- media-links -->

**Caught by** the owner. Since the rule, the round 5 re-audit caught P06, and the round 7 cut check looked at the
headwear of every changed shot. The recommended briefs check headwear as part of identity (key-frame template A) and
"costume and headwear" as a dimension of every full-cut audit (template C), in `case/13-automated-eval.md`.

**Lesson.** Write the costume per scene type as a rule and give each look its own reference sheet, passed to every shot
that shows the character. When the look changes on screen, show the change.

### OWN-204 · The hairpin comes and goes {#own-204}

**Raised** [O119] point 4, 16 Dec 08:38 · **Shots** every Li Bai shot (the owner's exact screenshot is unclear) ·
**Status** fixed (v15 frames, v16 clips)

**The owner's words**

> “4. 发簪 on Li Bai's head is not consistently shown. In some scenes, the 发簪 is gone, or only half of it is shown.” [O119]

<!-- media: id=own-204-p27 kind=owner-picture file=p27_0e37b80959d5.webp caption="The owner's screenshot: P03 (film v14), a gold crown or pin on the topknot" -->
*Media:* [the owner's picture p27](../../media/owner/p27_0e37b80959d5.webp) — The owner's screenshot: P03 (film v14), a gold crown or pin on the topknot <!-- media-links -->
<!-- media: id=own-204-p33 kind=owner-picture file=p33_56d4992084a8.webp caption="The owner's screenshot: B03 +2.35 s (film v14, frame 4664), flying from behind, the topknot tied with a ribbon" -->
*Media:* [the owner's picture p33](../../media/owner/p33_56d4992084a8.webp) — The owner's screenshot: B03 +2.35 s (film v14, frame 4664), flying from behind, the topknot tied with a ribbon <!-- media-links -->

**What was wrong.** Hair and headwear were left to the model shot by shot. The old reference text mentioned "a wooden
hairpin", but most shots had no reference picture, so the model gave him a gold pin and crown in P03, a ribbon in B03,
a futou in B04, and no pin at all elsewhere. Which screenshot the owner meant for this point is unclear; P03 and B03 are
the two that show the hair.

**What was tried.** First, Claude's futou-in-every-shot rule ([OWN-201]), which would have hidden the hair for good.
The owner's rule [O143] brought the topknot back for the dream.

**The fix.** One accessory, named once, in the sheet and in the prompts:
- In reality the futou covers the hair.
- In the dream the dream sheet fixes it: its change text begins "he wears no futou and no cap … tied in a compact
  topknot on the crown of his head, held by a plain wooden hairpin pushed through it sideways".
- Kept dream frames were edited hair-only, and the dream frames were checked at head zoom: "All ten dream frames now
  show the bare topknot with everything else in place" (11:43).
The round 1 clip reviewer still noted, on E02, "The wooden hairpin is a plain straight stick at 0-1.5 s" (minor; the
take was used). The owner raised it no further.

**Before and after**

<!-- media: id=own-204 kind=stills shot=B03 before="film v14 +2.35s" after="film v19 +2.35s" caption="B03: a topknot tied with a ribbon (v14) → the dream sheet's topknot and plain wooden hairpin (v19)" -->
*Media:* [Before · film v14 · B03 +2.3 s](../../media/gen/own-204-before.jpg) · [After · film v19 · B03 +2.3 s](../../media/gen/own-204-after.jpg) — B03: a topknot tied with a ribbon (v14) → the dream sheet's topknot and plain wooden hairpin (v19) <!-- media-links -->

**Caught by** the owner only. Now the sheets carry the accessory, and the dream frames were checked at head zoom
before any clip. The recommended full-cut audit has "costume and headwear" as a dimension (`case/13-automated-eval.md`).

**Lesson.** Name each accessory once, in the sheet and in the prompt, and check it in close crops of every frame.

### OWN-220 · E01: shattering glass, and the Tang had no plate glass {#own-220}

**Raised** [O119] point 20, 16 Dec 08:38 · **Shots** E01 · **Status** fixed (v16)

**The owner's words**

> “20. E01这有更好的展示忽魂悸以魄动的效果吗。唐代有玻璃吗？怎么能用玻璃碎展示呢。” [O119]

(Is there a better way to show 忽魂悸以魄动, "suddenly my soul trembles and my spirit stirs"? Did the Tang have glass?
How can the moment be shown with breaking glass?)

<!-- media: id=own-220-p43 kind=owner-picture file=p43_72284d9e4096.webp caption="The owner's screenshot: E01 +3.99 s (film v14, frame 11953), a shattering-glass effect over a shocked Li Bai, the jade cup flying; title 五·梦醒" -->
*Media:* [the owner's picture p43](../../media/owner/p43_72284d9e4096.webp) — The owner's screenshot: E01 +3.99 s (film v14, frame 11953), a shattering-glass effect over a shocked Li Bai, the jade cup flying; title 五·梦醒 <!-- media-links -->

**What was wrong.** The old E01 prompt asked for the dream to break like glass: it "fractures like a reflection in
broken water … A sharp crystalline shatter". Plate glass is out of period, so the effect broke the film's world. The
first full-film audit also found the cup rising and morphing in the same clip.

**What was tried.** Nothing before the fix below.

**The fix.** A new effect made of weather, not materials: a cold wind drives mist over the terrace, the golden light
drains, the cup drops. The clip text says "Nothing cracks or breaks", and the E01 key-frame prompt says "No glass"
(v15 frame, v16 clip). In round 7, E01 starts on D09's own last frame with the mist ([OWN-269], [OWN-270]). The
owner's later E01 notes ([O182], [O183]) were about continuity and the face, not the effect.

**Before and after**

<!-- media: id=own-220 kind=stills shot=E01 before="film v14 +3.99s" after="film v19 +3.99s" caption="E01: the dream shatters like glass (v14) → a cold wind and mist drain the dream, nothing breaks (v19)" -->
*Media:* [Before · film v14 · E01 +4.0 s](../../media/gen/own-220-before.jpg) · [After · film v19 · E01 +4.0 s](../../media/gen/own-220-after.jpg) — E01: the dream shatters like glass (v14) → a cold wind and mist drain the dream, nothing breaks (v19) <!-- media-links -->

**Caught by** the owner only. The recommended key-frame brief now has a period check: "no object, building, material
or technique from a later age (glass, Ming/Qing furniture, masts, wires)" (`case/13-automated-eval.md`, template A, check
4), backed by the research file (`case/03-research-and-ground-truth.md`).

**Lesson.** Check every visual effect against the period's materials. Show a supernatural change with light, wind and
mist, which every age has.

### OWN-224 · E07: a palace appears on the river {#own-224}

**Raised** [O120] bullet 3, 16 Dec 08:47 · **Shots** E07 · **Status** fixed (v16)

**The owner's words**

> “古来万事东流水这里突然出现宫廷景象有点违和。” [O120]

(At 古来万事东流水, "since ancient times all things flow east like the water", a court scene suddenly appears, and it
feels out of place.)

<!-- media: id=own-224-p47 kind=owner-picture file=p47_e9cac6d3bc85.webp caption="The owner's screenshot: E07 +4.08 s (film v14, frame 13516), a palace and bowing courtiers set on the water, with petals" -->
*Media:* [the owner's picture p47](../../media/owner/p47_e9cac6d3bc85.webp) — The owner's screenshot: E07 +4.08 s (film v14, frame 13516), a palace and bowing courtiers set on the water, with petals <!-- media-links -->

**What was wrong.** The old clip text asked for a vision: "the memory of the throne hall appears … rippling in the
water". The first full-film audit (16 Dec 09:04 onward) added that the palace is Ming or Qing in style, not Tang, and
that a golden CGI swoosh carried from E07 into F01.

**What was tried.**
1. v15/v16: the river flows past a row of weathered stone column bases from a vanished palace. The clip text says "No
   palace, no figures, no reflection or vision appears on the water"; leaves drift and never rise.
2. The round 1 clip was sent back (a yellow leaf appeared from nothing); the next take was used.
3. The stone chime planned over the river was dropped in the sound round.

**The fix.** The past shown as what remains: ruined column bases by the river, no vision. Not raised again.

**Before and after**

<!-- media: id=own-224 kind=stills shot=E07 before="film v14 +4.08s" after="film v19 +4.08s" caption="E07: a Ming-style palace and courtiers on the water (v14) → the river past the stone bases of a vanished palace (v19)" -->
*Media:* [Before · film v14 · E07 +4.1 s](../../media/gen/own-224-before.jpg) · [After · film v19 · E07 +4.1 s](../../media/gen/own-224-after.jpg) — E07: a Ming-style palace and courtiers on the water (v14) → the river past the stone bases of a vanished palace (v19) <!-- media-links -->

**Caught by** the owner; the first full-film audit then confirmed it and found the Ming or Qing style, as it did the
Ming or Qing dress and furniture in the E02–E04 sets. The recommended key-frame brief now checks period (template A,
check 4) and that the picture shows the line (check 5), in `case/13-automated-eval.md`.

**Lesson.** Show the past as what remains (ruins, an empty seat), not as a vision laid over the scene. Check
architecture against the dynasty as carefully as dress.

### OWN-229 · F07: two wine gourds, and the thrown one floats away {#own-229}

**Raised** [O120] bullet 8, 16 Dec 08:47 · **Shots** F07 (and the gourd in F01, F03, F06) · **Status** fixed (v16)

**The owner's words**

> “F07咋有两个酒壶。扔酒壶的时候酒壶跟会飞一样飘走了。” [O120]

(Why are there two wine gourds in F07? When he throws the gourd, it floats away as if it could fly.)

<!-- media: id=own-229-p51 kind=owner-picture file=p51_39d112a731f7.webp caption="The owner's screenshot: F07 +3.70 s (film v14, frame 15450), Li Bai drinks from a gourd beside a white stag while another gourd hangs at his hip" -->
*Media:* [the owner's picture p51](../../media/owner/p51_39d112a731f7.webp) — The owner's screenshot: F07 +3.70 s (film v14, frame 15450), Li Bai drinks from a gourd beside a white stag while another gourd hangs at his hip <!-- media-links -->

**What was wrong.** The gourd was named twice: "a wine gourd hanging at his belt" in the key-frame prompt, and "He
drinks from his gourd, tosses his sleeve" in the clip text. The key frame had one, at the hip; the video model put a
second in his hand. The video model then animated the throw without weight, so the gourd drifted off. The costume
research ([OWN-242]) later found the gourd has no source at all; a sword on the road does (学剑来山东, "I came to
Shandong to learn the sword").

**What was tried.**
1. First plan: one gourd and no throw.
2. After the research: no gourd. `F07_fix` (GPT Image 2.6 edit) removed it and put a sword at his left hip; the same
   swap in F01, F03 and F06. (F06's sword would not move with a GPT Image edit, so Nano Banana 3 moved it to the left
   hip.)
3. Clip: he walks away beside the deer and never drinks or throws. The Omni round 1 take had a hidden jump, and the next
   Omni take (reviewed in round 3) had another, eight frames earlier; the shot went to Seedance 2.5, and that take is
   used, with a lens-flare artefact noted. Mended for dropped frames and restored (Topaz Starlight) in round 7.

**The fix.** One prop, written once: a sword at the left hip, the same in F01, F03, F06 and F07, and no action that
needs a thrown object to fly. Not raised again.

**Before and after**

<!-- media: id=own-229 kind=stills shot=F07 before="film v14 +3.70s" after="film v19 +3.70s" caption="F07: two gourds, one at the hip and one at his mouth (v14) → one sword at the left hip, no gourd (v19)" -->
*Media:* [Before · film v14 · F07 +3.7 s](../../media/gen/own-229-before.jpg) · [After · film v19 · F07 +3.7 s](../../media/gen/own-229-after.jpg) — F07: two gourds, one at the hip and one at his mouth (v14) → one sword at the left hip, no gourd (v19) <!-- media-links -->
<!-- media: id=own-229-clip kind=clip shot=F07 before="film v14" after="film v19" caption="F07 in motion: the thrown gourd floats away (v14) → he walks off beside the deer and throws nothing (v19)" -->
*Media:* [clip](../../media/gen/own-229-clip.mp4) · [still](../../media/gen/own-229-clip.jpg) — F07 in motion: the thrown gourd floats away (v14) → he walks off beside the deer and throws nothing (v19) <!-- media-links -->

**Caught by** the owner only. The recommended briefs in `case/13-automated-eval.md` now cover both halves: the full-cut
audit checks "the same number of props" across the shots of a scene, and the clip reviewer checks physics ("falling
things fall").

**Lesson.** One prop, one mention. A prop that both hangs and is used gets drawn twice. Check every prop against the
period research, not only its look.

### OWN-242 · Is the futou right for the Tang? Research the dress by scene {#own-242}

**Raised** [O137] to [O143], 16 Dec 10:56–11:24, with [O148] 12:19 · **Shots** every shot's costume · **Status** fixed
(rule and research; v15 frames)

**The owner's words**

> “Does Li Bai always wwear the futou, is this the correct setup?” [O137]
>
> “per Tang's convention?” [O138]
>
> (a picture only) [O139]
>
> “Do some research on不同场景的装扮” [O140]
>
> “符合时代特征，李白当时的处境，和现实vs.梦境，在不同场合(朝堂 vs. 和友人相聚 vs. 别的场景)” [O141]
>
> “How's the subagent research going?” [O142]
>
> “Yeah my current thoughts are: 现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻，就像原版仙境那样，正好是“不为礼法所拘”的李白。Otherwise (e.g., the Li Bai's clothes etc.) already looks good. Let's see if the subagent research agrees with this.” [O143]
>
> “I like your recommendations, agree with all of them.” [O148]

(O140–O141: research the dress for each kind of scene, to fit the period, Li Bai's situation at the time, reality
against dream, and the occasion: court, with friends, elsewhere. O143: in reality (the court, the Donglu pavilion, the
farewell) he wears the futou; in the dream, from falling asleep to waking, his topknot shows, as in the original
fairyland, which is exactly the Li Bai who is 不为礼法所拘, "not bound by ritual and convention". O148 answered
Claude's recommendations on both the costume and the fairyland frames.)

<!-- media: id=own-242-p59 kind=owner-picture file=p59_c37e17f43cf5.png caption="The owner's screenshot of another AI's answer: Li Bai ordained a Daoist in 744, with a lotus crown, Daoist robe, crane-feather cloak, sword and gourd" -->
*Media:* [the owner's picture p59](../../media/owner/p59_c37e17f43cf5.png) — The owner's screenshot of another AI's answer: Li Bai ordained a Daoist in 744, with a lotus crown, Daoist robe, crane-feather cloak, sword and gourd <!-- media-links -->

**What was wrong.** Claude's "futou in every shot" rule ([OWN-201]) had settled the hat by decree, with no period
research behind it. The owner's screenshot (O139) offered the opposite claim, from another AI, that after his
ordination Li Bai dropped the futou for Daoist dress.

**What was tried.**
1. Claude's first answer (11:02): the futou was a Tang man's standard headwear in public, tied over a topknot, and
   Li Bai wrote about taking his off in the mountains.
2. A research subagent wrote `notes/costume_research.md` (report 11:25–11:29), labelling each item documented,
   inferred or a creative choice. Its findings:
   - He was ordained at home in 744, at 齐州紫极宫. The Tang code returned any ordained Daoist found in lay clothes,
     riding a horse or drunk ("服俗衣…乘大馬、酒醉") to lay life; Li Bai went on drinking and riding, so in practice
     he lived as a layman. No source says he gave up the futou.
   - His only recorded Daoist dress is ritual dress he owned (Wei Hao's preface: "有青綺冠帔一副").
   - The futou fits every rank ("折上巾，烏皮六合靴，貴賤通用").
   - The ornate lotus crown is a Ming form, so none.
   - A sword is documented ("學劍來山東"); the gourd has no source.
   - No court tablet for him: he held no office (卿是布衣).
   - The other AI's claims: dropping the futou, no basis; the crane-feather cloak, a later image; the cape, ritual
     only.

**The fix.** The owner's rule, confirmed by the research and adopted in `notes/decisions.md` ("dress, reality and
dream"):
- futou in the court, at the Donglu pavilion and at the farewell;
- in B01, before sleep, the futou is off and lies on the table (the frame shows it already off, not the taking off);
- from sleep to waking (B to D, E01–E04), a bare topknot with a wooden hairpin;
- on waking (E02–E04), the topknot a little loosened by sleep but still pinned, robe unbelted, futou and belt on the
  table (E03 shows only his hand); E05, walking out, wears the futou;
- the same plain off-white round-collared robe throughout; no lotus crown;
- swords in place of gourds in F01, F03, F06 and F07, all on the left hip ([OWN-229]);
- an ivory tablet that the retake had given him in F04 was removed, hands in his sleeves (12:00), matching P03, where
  he holds none. The tablets in P02 are the officials', not his. The report gives ivory from the fifth rank up and
  bamboo or wood below, so the green-robed officials should hold bamboo; that change was skipped, because their
  tablets are tiny and a P02 retouch would cascade into F04. Round 7's redrawn P02 [O195] still gives every official
  an ivory tablet: a known slip.
Which shots got which look in the final film: `case/03-research-and-ground-truth.md`, "Looks by shot". Built as two sheets
with `LIBAI_SHEETS` (commit `61fef75`) and shown on the page "梦里梦外 · 本轮关键帧" (dream and
waking: this round's key frames; 28 changed frames, before and after). Tianmu decision: the topknot is the free Li Bai
of the dream.

**Before and after**

<!-- media: id=own-242 kind=stills shot=F06 before="film v14" after="film v19" caption="F06: the 14 Dec film (v14) → the dress rule applied on the road: futou, plain robe, a sword at the left hip (v19)" -->
*Media:* [Before · film v14 · F06 +7.0 s](../../media/gen/own-242-before.jpg) · [After · film v19 · F06 +7.0 s](../../media/gen/own-242-after.jpg) — F06: the 14 Dec film (v14) → the dress rule applied on the road: futou, plain robe, a sword at the left hip (v19) <!-- media-links -->

**Caught by** the owner, who questioned the rule. Nothing can check period dress without the research; the research
file, with each item labelled documented, inferred or creative, is now a step before any frame
(`case/03-research-and-ground-truth.md`).

**Lesson.** Settle period dress with a sourced study per scene type before any frame. The owner's hypothesis plus
research beats either alone, and a decree without research is a guess.
