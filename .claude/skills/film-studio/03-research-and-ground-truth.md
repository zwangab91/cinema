# 03 · Research and ground truth

> **Read this when** you start a new poem and need to know what the poet wore, carried and looked like in each scene, and what his world looked like, before you write a single prompt.

**In short**
- Do the research before the first key frame. List the questions for each scene group: headwear, hair, robe, colour, belt, shoes, hand props, age, mood, buildings, vessels and lights. Answer each from sources, not from memory or from a costume drama.
- Rank sources in this order: primary texts, quoted in the original; dated objects and paintings; scholarship; encyclopedias, used only as leads. Never treat another AI's answer or a TV drama as evidence. Test them item by item.
- Label every finding 【史载】 (documented), 【推断】 (inferred from period rules) or 【艺术】 (a creative choice). Write them to `notes/costume_research.md`.
- Turn the verdicts into three things: the continuity bible (`notes/bible.md`), fixed prompt sentences for each scene group, and an on/off table for anything that changes (a cap, a sword).
- Bring the owner's own idea to the research as a hypothesis to check. The owner decides. Record their words verbatim in `notes/decisions.md`.
- Audit every frame and clip for anachronisms: glass, later dynasties' dress, signs, modern objects. Never ask a model to draw writing.

## Inputs and outputs

| In | Out |
|---|---|
| The poem, its date and the poet's biography | `notes/costume_research.md`: the report, with labelled findings, sources, a table by scene and open questions |
| The owner's notes and the pictures they point to (Tianmu: the classic portrait, p32) | `notes/bible.md`: the subject's age, mood, face, headwear by scene, beard, robe and props; the "Look" rules for the era; "Story and timeline" |
| Any claims from elsewhere (Tianmu: another AI's answer, p59) | `notes/decisions.md`: the owner's ruling, quoted |
| | Prompt rules in the film patch: the identity text (`LIBAI`), costume sentences by scene group, banned words, and `RETOUCH` fixes for props |

## Method

1. **Date the poem and place the poet.** Tianmu: the poem dates from 745–746, when Li Bai left 东鲁 (Donglu, his home in Shandong) for 吴越 (Wu-Yue, the south-east). He had been sent away from court in spring 744: 赐金放还 (cì jīn fàng huán, "given gold and sent home"). That makes him about 44–45. His mood, as the owner and the research put it, is 失意而不失傲骨 ("disappointed, but his pride unbroken").
2. **List the questions by scene group.** For each group, ask what is on his head, what he wears, what colour it is, what is at his belt, what is on his feet and what he holds. Also ask about the buildings, furniture, vessels and lights. Tianmu's groups were court (P02–P05), the Donglu banquet (P06–P08), falling asleep (B01), the dream (B03–D09), waking (E01–E04), the morning walk (E05) and the farewell on the road (F01–F07).
3. **Search the primary texts first.** These are dynastic histories, the treatises on dress (舆服志, 车服志), legal codes, religious dress codes, and the poet's own poems and those of his friends. Read them in the original (Tianmu used Wikisource) and quote the line.
4. **Cross-check.** Compare editions (《宋书》 has 木履 where 《南史》 has 屐). Check each claim against a period rule. Mark anything that rests on an encyclopedia or a news story as secondary.
5. **Label each finding** 【史载】, 【推断】 or 【艺术】, and give the reason for every 【艺术】 choice.
6. **Test outside claims one by one.** Give a verdict and the evidence for each (see "Testing another AI's answer" below).
7. **Write the report** in the shape of Tianmu's `costume_research.md`:
   - the verdict on the owner's hypothesis;
   - a one-page summary;
   - four axes: the era's rules, the poet's situation, reality vs dream, and occasion;
   - a master table by scene group;
   - the outside claims tested;
   - English costume sentences of 40–70 words per scene group;
   - continuity and colour;
   - open questions;
   - sources.
8. **Compare the report with the owner's hypothesis.** Say plainly where it agrees and where it corrects. The owner rules, and you record the ruling verbatim in `decisions.md`.
9. **Write the result into the bible and the prompts.** Add the headwear rule with exact shot ranges, the props, the colours to avoid and the banned words. Make one reference sheet for each look (see `05-characters-and-identity.md`).
10. **Apply it to the frames.** Retouch the frames whose picture is right; regenerate the ones whose picture is wrong (see `06-key-frames.md`). Check every changed frame at head zoom.
11. **Change the base prompt as well as the retouch.** Otherwise the next regeneration brings the old prop back (see "What went wrong").
12. **Audit every frame and clip for anachronisms** before the owner sees them (see the audit table below).

## Sources: what to trust

| Kind | Tianmu examples | Use it for | Weight |
|---|---|---|---|
| Primary texts | 《旧唐书·舆服志》, 《新唐书·车服志》, 《唐六典》; 魏颢《李翰林集序》, 李阳冰《草堂集序》; Li Bai's and Du Fu's poems; 《宋书·谢灵运传》; the Daoist dress codes 张万福《三洞法服科戒文》 and 《科戒营始》 | What was worn, by whom, when; what he did | Highest. Quote the original line |
| Dated objects and paintings | A Tang Daoist statue in the Museum of Fine Arts Boston (via 中新网 2019) | Shapes, such as the hairpin's direction (子午簪 vs 卯酉簪) | High, if the date is sure |
| Scholarship | 傅璇琮 (the dating of the dismissal); 陈伟强, 清华学报 2022 | Dates and readings | Good; note any disagreement |
| Encyclopedias and news | Wikipedia "Futou" and "Yuanlingshan"; 中新网 2016 | Leads to the primary texts | Secondary; label it |
| Later portraits | The classic portrait the owner chose (p32) | The accepted face | It shows how he is imagined, not what he wore. No reliable likeness of Li Bai survives |
| Costume dramas, games, other AIs | The other AI's answer (p59) | Nothing until tested | None |

<!-- media: id=o139-other-ai kind=owner-picture file=p59_c37e17f43cf5.png caption="The other AI's answer the owner pasted: lotus crown, crane cloak, sword and gourd" -->
*Media:* [the owner's picture p59](media/owner/p59_c37e17f43cf5.png) — The other AI's answer the owner pasted: lotus crown, crane cloak, sword and gourd <!-- media-links -->
<!-- media: id=o119-portrait kind=owner-picture file=p32_15c565afe84d.webp caption="The classic portrait the owner asked to be made real [O119 #7]" -->
*Media:* [the owner's picture p32](media/owner/p32_15c565afe84d.webp) — The classic portrait the owner asked to be made real [O119 #7] <!-- media-links -->

## The Tianmu case

### How it started

The owner asked during the face-swap work: “Does Li Bai always wwear the futou, is this the correct setup?” [O137], “per Tang's convention?” [O138]. They then pasted another AI's answer [O139]. It said that after his 744 ordination he gave up the 幞头 (futou, the soft black cap every Tang man wore) for a lotus crown, a Daoist robe (道褐) and a crane-feather cloak (鹤氅), with a sword and a gourd. The owner asked for research: “Do some research on不同场景的装扮” [O140], “符合时代特征，李白当时的处境，和现实vs.梦境，在不同场合(朝堂 vs. 和友人相聚 vs. 别的场景)” [O141]. A research subagent started at about 11:00 on 16 Dec. While it worked, the owner gave their own rule:

> “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻，就像原版仙境那样，正好是“不为礼法所拘”的李白。Otherwise (e.g., the Li Bai's clothes etc.) already looks good. Let's see if the subagent research agrees with this.” [O143]

(Futou in the real scenes: at court, in the Donglu pavilion and at the farewell. In the dream, from sleep to waking, a bare 发髻 (topknot), as in the original dream frames: the Li Bai "not bound by ritual and law".) This is a Tianmu decision.

The report arrived by 11:29. Its verdict was 基本同意，并作四点小修正: it agreed, with four small corrections.

### The four corrections

1. **He does not sleep in the cap.** E02 took the futou off. The support is his own line “脫巾挂石壁，露頂洒松風” (I hang my cap on the rock wall and bare my head to the pine wind), Du Fu on Zhang Xu, “脫帽露頂王公前”, and the Daoist rule “寢息休暇，當脫法服” (take off ritual dress to sleep).
2. **He holds no court tablet (笏).** He had no rank: “卿是布衣” (you are a commoner; 李阳冰), “俗傳白衣入翰林” (《雍录》). Commoners wore white: “庶人以白” (《新唐书·车服志》).
3. **On the road he carries a sword, not a gourd.** “學劍來山東” (I came to Shandong to learn the sword; his own poem), and 崔宗之 writes that he had “袖有匕首劍”. The gourd is 【艺术】 with no basis: his poems name 壶 (a pot), 杓 (a ladle), 铛 (a warming pan), 樽 (a wine vessel) and 杯 (a cup). A small wine pot fits better.
4. **No lotus crown (莲花冠).** The Tang “冠象蓮花” was ritual dress for higher ordination ranks. The ornate crown with a crosswise 卯酉簪 hairpin is Ming–Qing. At most he might wear a plain deep blue-green cape (帔), from 魏颢: “曾受道籙於齊，有青綺冠帔一副” (he had a set of blue silk crown and cape). That was ritual dress he owned.

### What else the report settled

- **Ordination.** He was ordained at home in 744 at 齐州紫极宫, not as a monk. 《唐六典》 returns to lay life any Daoist who was “服俗衣及羅綾、乘大馬、酒醉”, and Li Bai went on drinking and riding. No source says he gave up the futou. Everyone wore it: “其折上巾，烏皮六合靴，貴賤通用” (《旧唐书·舆服志》). In the early Tianbao years its tails were soft.
- **Robe and kit.**
  - Robe: a round-collared robe (圆领袍) suits every scene.
  - Belt: narrow black leather with iron plaques (“庶人並銅鐵帶”).
  - Boots: black leather. He wore boots at court; that is the story of Gao Lishi pulling them off.
  - Hairpin: “牙角、竹玉” (《科戒营始》), so wood or horn is right.
- **Colours to avoid on him.** 紫, 绯, 绿 and 青 (purple, crimson, green and blue: the rank colours), 黄 or 赭黄 (yellow or ochre: the emperor's), and 缁 (black-brown: a monk's). Use ivory or undyed off-white.
- **谢公屐 (Xie Lingyun's mountain clogs).** “上山則去前齒，下山去其後齒” (going uphill he took out the front tooth, downhill the back one; 《宋书》). The B08 close-up of a hand drawing out the front tooth matches this.
- **Age and face.** He was about 45: “秋髮已種種” (my autumn hair is thin; he was grey at the temples). His eyes were “眸子炯然” (魏颢) and “雙眸光照人” (崔宗之).
- **Season.** The dismissal was in spring 744 (傅璇琮). The snow in P01 and P05 is poetic licence, a Tianmu decision that was kept.

### Testing another AI's answer

| Claim | Verdict | Basis |
|---|---|---|
| Gave up the futou after ordination | No basis | Ordained at home; went on with lay life |
| Topknot with a wooden or jade pin | Partly right | Only in private and in the dream |
| Lotus crown | Partly right; the form is anachronistic | Tang form was ritual and ranked; the familiar form is Ming–Qing |
| 道褐 (Daoist robe) | Partly right | Ritual dress only |
| 鹤氅 (crane-feather cloak) | A later image | A Song–Ming form |
| 帔 (cape) | Documented, but ritual | 魏颢's 青綺冠帔 |
| Sword | Documented | “學劍來山東”; 崔宗之 |
| Gourd | No basis | His poems name 壶, 杓, 铛, 樽 and 杯 |
| “黄冠” (yellow crown) | A general term | His crown and cape were 青 (blue-green) |

### The on/off table (Tianmu decision, after the report)

| Shots | Head |
|---|---|
| P02–P08, F04, E07 | Futou on |
| B01 | Takes the futou off and sets it on the table, an empty cap as a visual signal |
| B03–D09 | Bare topknot, plain wooden hairpin |
| E01–E04 | Topknot half loose, robe unbelted; futou and belt on the table |
| E05, F01–F07 | Futou on |

The owner agreed with all of it: “I like your recommendations, agree with all of them.” [O148]

### How the verdicts became rules

The bible's first headwear rule was Claude's own guess, written at about 09:30 before any research: “He always wears a black soft futou with two tails, so no hairpin ever shows.” O143 and the report replaced it with this bible text:

> “awake, at court, in the Donglu pavilion and on the road (P01-P08, B01 until he sets the cap on the table, E05-E07, F01-F07), a black soft gauze futou (软脚幞头) with two long soft tails hanging behind. In the dream, from falling asleep to waking (B01 after the cap comes off, through E01-E04), bareheaded: a small topknot held by a plain wooden hairpin, the Li Bai "不为礼法所拘" (costume_research.md agrees). Each look has its own reference sheet (REF_libai, REF_libai_dream).”

The robe rule became “an off-white round-collared Tang robe (圆领袍), plain, with a black leather belt; plain black boots. He holds no court tablet (卿是布衣). On the road (F01, F03, F06, F07) a plain Tang straight sword in a dark lacquered scabbard at his left hip … no gourd. No sword in the dream.”

These changes were applied to frames between 11:39 and 12:00 on 16 Dec:
- B01: he takes the cap off and leaves it on the table.
- B through D and E01–E04: a topknot with a wooden hairpin.
- E05 keeps the futou.
- F01, F03, F06 and F07: swords replace the gourds, all at the left hip.
  - The F06 sword would not move with a GPT Image 2.6 edit; an NB3 edit moved it.
  - The F07 sword first landed on the right and was reworded to “LEFT”.
- F04: the ivory tablet was removed and his hands went into his sleeves. This was Claude's call, from the research and from P03's continuity.
- P02's bamboo tablets were left alone.
- The lotus crown was never used.

The optional blue-green cape: unclear. No record says it was tried. The final frames and the bible do not mention it.

<!-- media: id=b01-cap-table kind=stills shot=B01 before="film v14 +3.0s" after="film v17 +3.0s" caption="B01: the futou comes off and stays on the table, the line between reality and dream" -->
*Media:* [Before · film v14 · B01 +3.0 s](media/gen/b01-cap-table-before.jpg) · [After · film v17 · B01 +3.0 s](media/gen/b01-cap-table-after.jpg) — B01: the futou comes off and stays on the table, the line between reality and dream <!-- media-links -->
<!-- media: id=f06-sword kind=stills shot=F06 before="film v14 +2.0s" after="film v17 +2.0s" caption="F06: the gourd replaced by a sword at the left hip" -->
*Media:* [Before · film v14 · F06 +2.0 s](media/gen/f06-sword-before.jpg) · [After · film v17 · F06 +2.0 s](media/gen/f06-sword-after.jpg) — F06: the gourd replaced by a sword at the left hip <!-- media-links -->

## The owner's refinements, quoted

The owner overruled or sharpened the research and the first drafts many times. Each row is a Tianmu decision unless it says otherwise.

| Id | The owner's words | What it changed |
|---|---|---|
| O119 #7 | “李白写梦游天姥吟留别的时候43-44岁了。…不要把他画的这么踌躇满志好不好。李白的形象可不可以多参考一下这张经典画像，就照着这个形象变成真人吧。” | He became about 44, weary and inward rather than triumphant, with the portrait's face. The new reference sheets followed [OWN-207] |
| O119 #1, #8 | “Li Bai is wearing a hat, and immediately next scene, he's not wearing a hat.” / “不过我不确定要不要戴着帽子。你自己想一下。要带的话前后两个scene都得带吧。总之要consitent / coherent。” | The general rule: headwear follows a written rule with shot ranges [OWN-201, OWN-208] |
| O119 #4 | “发簪 on Li Bai's head is not consistently shown. In some scenes, the 发簪 is gone, or only half of it is shown.” | The dream sheet has a plain wooden hairpin; in reality the futou covers the hair [OWN-204] |
| O143 | “现实场景…戴幞头；梦里（从入睡到醒来）露出发髻” | The headwear rule above [OWN-242] |
| O128 | “现在这版的仙境那一个章节的人物感情太收敛了，放开一点好吧 - 这是“五花马，千金裘，呼儿将出换美酒，与尔同消万古愁”的李白” | In the dream he is the Li Bai of 将进酒 (Bring in the Wine). He laughs in D01, D03, D08 and D09, but without flinging his arms wide [OWN-238] |
| O120 (F05) | “李白张开手臂销魂的表情空中闻天鸡那里已经用过一次了，又来吗？不要这么drama好不好。feel free to反驳我，maybe李白就是这么销魂。。。” | B12 keeps the only big gesture; F05 became a calm voice-over close-up [OWN-227] |
| O129 | “既然是梦境…等等场景都可以夸张一些的，需要表现的有一些张力，不用完全写实。这一点也需要和前一个版本中和一下？” | Dream landscapes may be exaggerated. How much of this survived the return to the original dream frames is unclear; an owner review of A04–A08 and C05–C10 would settle it [OWN-239] |
| O119 #20 | “唐代有玻璃吗？怎么能用玻璃碎展示呢。” | No glass in the Tang world: E01 became a cup slipping and a ripple, and later reused D09 [OWN-220] |
| O120 | “古来万事东流水这里突然出现宫廷景象有点违和。” | E07 lost its palace [OWN-224] |
| O120 | “配音的时候考虑一下时代问题。别用太现代的音乐？” | Tang instruments only (see the sound files) [OWN-231] |
| O191 | “谢公屐这里抽掉了一根木板，后面的scene就应该只有一个木板对吧？” | B09, B10 and C01 got a one-tooth clause; this was checked on B09 and B10 [OWN-277] |
| O189 | “这个友人看着有点像外国人 有点出戏” | The P07 friend was retouched to a plainly Han Chinese face [OWN-275] |
| O195 | “背景人物有点假，远处的皇帝是无脸人？” | P02 was redrawn with fewer, larger extras [OWN-281] |
| O190 | “P06和P07这是同一个亭子吗？” | P06 was redrawn from P07 and P08 as references [OWN-276] |

<!-- media: id=o191-clog kind=owner-picture file=p90_148208ee6411.webp caption="O191: one clog tooth pulled in B08, so later shots must show one" -->
*Media:* [the owner's picture p90](media/owner/p90_148208ee6411.webp) — O191: one clog tooth pulled in B08, so later shots must show one <!-- media-links -->
<!-- media: id=b09-one-tooth kind=stills shot=B09 before="film v18 +3.0s" after="film v19 +3.0s" caption="B09: one tooth under the heel after O191" -->
*Media:* [Before · film v18 · B09 +3.0 s](media/gen/b09-one-tooth-before.jpg) · [After · film v19 · B09 +3.0 s](media/gen/b09-one-tooth-after.jpg) — B09: one tooth under the heel after O191 <!-- media-links -->

## The side chat [O123]

The owner also discussed Li Bai's look with another Claude, in a separate chat, and asked: “一个关于李白形象改动的discussion in the side chat, 你也记录下来哈” [O123]. They pasted two screenshots:
- **p53** holds the owner's point 7 and the side chat's reply in Chinese:
  - he is 44–45;
  - he should look weary and inward, not "proud defiant radiant";
  - the portrait is the canonical face;
  - a realistic reference sheet is needed;
  - the timeline has a problem: the farewell was in Donglu, not Chang'an, so a title card is suggested.
- **p54** holds the owner's answers: “可以保留这种戏剧性的压缩 --> 可以的。我倾向于加字幕卡，几乎零成本。 --> 赞同”. Keep the dramatic compression, and add a title card.

Both are recorded as the first section of `decisions.md`, and they led to the "两年后　东鲁" card (see `04-screenplay-and-shots.md`). **Only these two pictures survive.** The rest of the side chat was never pasted in, and no other copy exists. When the owner mentions a discussion held elsewhere, ask them to paste its conclusions, then record them verbatim the same day.

<!-- media: id=o123-side-chat-1 kind=owner-picture file=p53_f636664e274f.webp caption="Side chat, part 1: age, mood, portrait, title card" -->
*Media:* [the owner's picture p53](media/owner/p53_f636664e274f.webp) — Side chat, part 1: age, mood, portrait, title card <!-- media-links -->
<!-- media: id=o123-side-chat-2 kind=owner-picture file=p54_806355b48a1a.png caption="Side chat, part 2: the owner agrees to the card" -->
*Media:* [the owner's picture p54](media/owner/p54_806355b48a1a.png) — Side chat, part 2: the owner agrees to the card <!-- media-links -->

## Rules

- **Research before the first prompt, not after the first film.** *Why:* Tianmu's bible began with Claude's guess (“always wears a black soft futou”). Fixing it took a whole frame round: 17 frames retouched and 12 regenerated, for about $10 on fal plus about $2 on Gemini.
- **Label every finding and quote the source.** *Why:* it let the owner accept the four corrections at once [O148]. It also showed which choices (the dream topknot, the E05 cap) were creative and could be changed freely.
- **Separate reality and the dream by a visible rule.** Here the cap was on or off, with the empty cap on the table as the signal. *Why:* the audience reads the change of world, and the identity anchors (face, beard, robe) stay the same.
- **Never ask a model for writing.** No plaques, signs or seals with text. *Why:* B06's plaque came out garbled; the 李白 seal came out in a printed font.
- **Name period objects by material and shape, and describe unfamiliar ones physically.** *Why:* "wine cups" gave stemmed glassware and cups with handles in P07, P08, B01 and E03; "small round shallow celadon ceramic bowl" fixed it. The tiger's zither in D06 (the poem's 瑟) came out as a guitar until it was described as an object.
- **Read place names as places.** *Why:* 赤城 (Red Wall, a crag) was drawn as a red Great Wall in A06.
- **When research changes a prop, change the base prompt too, not only the retouch.** *Why:* see the gourd below.
- **Keep a poet's era consistent across the cast.** Courtiers, eunuchs and extras need the same audit as the lead. *Why:* P02/P03 showed Ming/Qing court dress and the P04 eunuch wore a Ming cap.

## Anachronism audit: what Tianmu caught

The first nine rows come from the 12 Dec CPU prototype (FLUX.2 klein frames, items K1–K16 in its notes). The rest come from the 16 Dec audit of the first GPT film by nine subagent reviewers (273 issues). Every model made the same kind of mistake: it filled any gap in the prompt with a modern default.

| Shot | Fault | Fix (prompt words used) |
|---|---|---|
| P07, P08, B01, E03 | Stemmed wine glasses, glass tumblers, a cup with a handle | "small round shallow celadon ceramic wine bowl", "bronze wine ewer" |
| A01 | A kerosene storm lantern; after a re-roll, sailors in modern caps | "glowing round paper lantern on a bamboo frame"; then an edit: bareheaded, "grey hair tied up in a small topknot wrapped in a strip of dark cloth" |
| A06 | 赤城 (Red Wall, a place name) drawn as a red Great Wall | "a long natural escarpment of bare red sandstone rock, sheer crimson cliffs" |
| B06 | A plaque with garbled characters | "plain bare weathered timber over the open doorway"; rule: never ask for signs |
| D06 | The tiger holds a guitar-like lute, and has two heads | Describe it: "a very long flat rectangular wooden Chinese zither with many strings and small bridges that lies horizontally on a low stand" |
| B08 | 谢公屐 teeth drawn as fangs | "flat wooden board sandals with cloth thong on two upright crosswise wooden slats" |
| E03 | A modern cushion and a candle like a cigarette | "rectangular wooden headrest pillow", "woven bamboo sleeping mat", "short burnt-out white candle in a small bronze candlestick" |
| F01 | Kimono-like dress; a canvas rucksack | "round-collared Tang robes and black futou gauze hats"; "a cloth-wrapped bundle tied across his back" |
| P03 | Bowing officials carrying pole weapons | "with empty hands clasped in their sleeves" |
| P02/P03, P04 | Ming/Qing court dress; the eunuch in a Ming cap | Tang dress named in the rewritten prompts (v15) |
| P01 | Snow, though the dismissal was in spring | Kept as poetic licence (Tianmu decision) |
| E05 | A radio mast | Frame remade in v15 |
| E07 | A palace on the river [O120] | Palace taken out (v16) |
| E01 | Shattering glass [O119 #20] | A cup slip and a ripple; later D09's last frame |
| End seal | 李白 in a printed font | Unclear: the notes do not record the fix. Check the credits in film v19 |

## Checks

- **By eye, at head zoom, on every frame with the lead.** After the topknot round, all 10 dream topknots were checked and were correct.
- **Props across a cut.** Check the shots after a prop changes. The O191 one-tooth fix was confirmed on B09 and B10 (`r7_fix/restore/feet_check.jpg`). C01's clogs are too small to read in the clip, so it was not confirmed.
- **Reviewer briefs carry the bible.** The subagent reviewers checked each key frame against the bible's costume and look rules (see `06-key-frames.md`).
- **No automatic costume or anachronism check exists.** All of it was done by eye. Treat it as a review step, not a measurement.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Hat on in one shot, off in the next (P02→P03, B03–B05) [O119 #1, #8] | No headwear rule; GPT added a futou on its own in P02 and B04 | The on/off table, written into the bible and every prompt | Fixed in v16 [OWN-201] |
| Hairpin missing or half drawn [O119 #4] | The look was not pinned; it came out as a gold crown in p27 and a ribbon in p33 | The dream sheet with a wooden hairpin | 10 of 10 dream topknots correct [OWN-204] |
| Li Bai triumphant and too young [O119 #7] | Prompt words "bright lively eyes", "proud defiant radiant face" | Words banned; the portrait sheet; age about 44 | Fixed in v15–v16 [OWN-207] |
| The gourd can come back | The F03 and F07 key-frame text in `retake.json` still says "one small gourd at his belt, no sword"; the sword lives only in a `RETOUCH` fix | Change the base text when the research changes a prop | Still open in the patch: regenerating F03 or F07 from text would bring the gourd back |
| Glass in a Tang scene [O119 #20] | The prompt asked for shattering to show the shock | A cup slipping and a ripple | Fixed in v16 [OWN-220] |
| Lost side-chat reasoning [O123] | It happened in another chat | Two screenshots recorded | Only p53 and p54 survive |

<!-- media: id=o119-hat kind=owner-picture file=p26_5c4385f80086.webp caption="O119 #1: hat on in P02" -->
*Media:* [the owner's picture p26](media/owner/p26_5c4385f80086.webp) — O119 #1: hat on in P02 <!-- media-links -->
<!-- media: id=o119-hat-2 kind=owner-picture file=p27_0e37b80959d5.webp caption="O119 #1 and #4: hat off and the hairpin as a gold crown in P03" -->
*Media:* [the owner's picture p27](media/owner/p27_0e37b80959d5.webp) — O119 #1 and #4: hat off and the hairpin as a gold crown in P03 <!-- media-links -->

## Cost and time

- **Research:** one research subagent, about half an hour of text work (11:00 to 11:29 on 16 Dec), with no paid image jobs.
- **Applying it:** the topknot round (11:34–11:52) retouched 17 frames and regenerated 12. It cost about $10 of a $60 fal cap, plus about $2 on Gemini. Each GPT Image 2.6 request is $0.06, plus $0.008 per reference image.
- **Later fixes:** a Han Chinese face for the friend and the one-tooth clogs came in round 7, at about $0.068 a frame.

## Research checklist for a new poem

- [ ] Date the poem and the events it frames. Note where scholars disagree, and choose card wording that avoids the disputed year (Tianmu: "两年后", not "天宝五载").
- [ ] Write one line on the poet's situation and mood, with his age at the time.
- [ ] Pick the face reference with the owner, a portrait or a description, and say plainly that it is an accepted image, not a likeness.
- [ ] For each scene group, answer: head, hair, robe cut, robe colour, belt, shoes, what is held, what is carried.
- [ ] Check rank colours and sumptuary rules. Give a commoner no badge of office.
- [ ] Decide what changes between worlds (reality vs dream, court vs road) and make the change visible.
- [ ] Find a primary source for every prop. Replace any prop that has none.
- [ ] Check buildings, furniture, vessels, lighting and transport for the period. List the later forms to avoid (for Tang: Ming/Qing dress and crowns, glass, stemmed cups).
- [ ] Test every outside claim (other AIs, dramas) item by item.
- [ ] Label every finding 【史载】, 【推断】 or 【艺术】, and list the open questions.
- [ ] Write `notes/costume_research.md`, then the bible's subject and "Look" sections, the on/off table and the English costume sentences.
- [ ] Put the banned words in the bible: those that pulled the wrong age or mood.
- [ ] Get the owner's ruling and quote it in `decisions.md`.
- [ ] After each frame round, check every frame with the lead at head zoom, and check props across every cut where they change.

## Still open (Tianmu)

- His ordination rank, and so which Daoist dress he could wear: unclear (no source settles it).
- The shape of his 青綺冠 (blue silk crown): unclear.
- The 宫锦袍 (court brocade robe) belongs to 753–754, not this film.
- How the clogs were tied: inferred, not documented.
- The dates of several of his poems used as evidence.
- Whether the optional cape was ever tried: unclear; no record of it.

## Pointers

- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/costume_research.md`: the report, in Chinese, 253 lines. Its sections ★, 0–8 are a good template. A copy is in the companion review record.
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/bible.md`: "Li Bai, every shot he is in", "Story and timeline", "Look".
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md`: the side-chat section and "2026-12-16 — dress, reality and dream (director)".
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/film_patch/retake.json`: `LIBAI`, `RETOUCH` (the sword fixes).
- `store://experiments/tianmu_retake_review@5/r7_fix/restore/feet_check.jpg`: the clog check.
- Issues: OWN-201, OWN-204, OWN-207, OWN-220, OWN-224, OWN-234, OWN-242, OWN-277.
