# 04 · Screenplay and shots

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you turn a poem into a film on paper (acts, shots, lines, lengths, cards, subtitles), or when you change that paper film after the owner's notes.

**In short**
- Give each shot one poem line, recited in order in the poet's own voice. Frame the poem with a short prologue and at most three spoken lines outside the poem, which say why the poem is being told.
- Write the whole film as one Python file, `films/<slug>/film.py`. Export the readable copies with `python -m studio.cli export films/<slug>`, which writes `screenplay.md`, `shots.json` and `subtitles.srt`. Export again after every patch, and check that the export shows the patch.
- Let the measured voice set each shot's length: the line plus a 1.5 s hold. Plan shots of 6–14 s. Tianmu's 62 shots ran 11 min 31 s, credits included.
- Mark a jump in time or place with a black card. Keep one place on one set. Give the film's one big gesture to one shot, and keep the last line quiet.
- Tianmu changed the finished film with a patch file (`retake.json`, built by `make_retake.py`, now in `case/scripts/retake/`), not by editing `film.py`, because its retake ran on a copy of the film. The patch was never saved as part of the film (`reference/19-scaling-playbook.md`, change 3), so a new film keeps every fix in `film.py` as data (`SKILL.md`, stage 2). Either way, keep a copy of every file you change, named `*.rNpre.*`. When a clip prompt has to change, rewrite all of it; notes appended to the end get ignored.

## Inputs and outputs

| In | Out |
|---|---|
| The poem, split into units (couplets) and parts (lines) | `films/<slug>/film.py`: the film, the single source of truth |
| The research verdicts and the bible (`case/03-research-and-ground-truth.md`) | `screenplay.md`: the film on paper, for the owner |
| The owner's brief and notes | `shots.json`: every shot with ready-to-use key-frame and clip prompts |
| Measured narration (`voice/voice.json`), once it exists | `subtitles.srt`: bilingual cues timed to the cut |
| | `work/<slug>/timeline.json`: from `python -m studio.timeline films/<slug>` |
| | For retakes: `film_patch/fixes.json`, `clip_retakes.json` and `music_fix.json`, which `make_retake.py` turns into `retake.json` |

## Method

1. **Split the poem.** Use units (couplets) and parts (lines). Tianmu has 22 units and 45 parts. Give each part an id ("5b"), the Chinese, an English line and the text the voice model reads (`tts_text`).
   - *A prose text (untested; Tianmu was a poem).* Prose has no couplets. Make a unit one scene or beat (one place, one
     action), and a part one sentence or clause short enough for one shot (see "Lengths and running time"). Keep the
     author's words; don't paraphrase them into lines. Speech quoted inside the text stays the narrator's, unless a
     shot shows the speaker's mouth: then it is a speaking shot (`case/09-lipsync-and-dialogue.md`) and counts among the
     few. Decide who tells it: the author as narrator, or a character. A
     lead who is not the author still needs the research of their own world and class
     (`case/03-research-and-ground-truth.md`, "Prose, or a lead who is not the author").
2. **Choose the frame story.** Tianmu's frame:
   - a prologue in Chang'an: the decree, then he walks out of the palace;
   - a farewell banquet in Donglu, where a friend asks when they will meet again;
   - Li Bai says “诸君，且听我一梦。” (“Friends, hear my dream.”), and the poem is his answer.
   Keep the spoken lines outside the poem to three: here they are the eunuch's decree, the friend's question and Li Bai's opening.
3. **Cut the poem into acts by its movement,** and give each act a colour script. Tianmu: 序·长安 (prologue, Chang'an), 一·传说 (the legend), 二·入梦 (into the dream), 三·惊变 (the storm), 四·仙境 (the realm of immortals), 五·梦醒 (waking), 六·留别 (farewell).
4. **Write one shot per part.** Add shots without a line only where the story needs a beat: the title, a card, B12's sunrise. Fill in the fields listed under "The shot list".
5. **Write the narration notes:**
   - a delivery note for each unit (`DELIVERY`);
   - a voice and style for each spoken line (`DIALOGUE`);
   - homophone swaps in `tts_text` for characters the voice model misreads.
6. **Write the cards, captions and glosses.** A card names a time and place. A caption gives one line of context. A gloss explains an allusion. Every on-screen text is bilingual, Chinese over English.
7. **Lay out the timeline.** Start from the nominal `dur` of each shot, then let the measured voice stretch it (see "Lengths").
8. **Export and read it.** Run `python -m studio.cli export films/<slug>` and send the owner `screenplay.md` before any paid frame.
9. **After notes, patch the film; don't rewrite it.** (Tianmu's way; a new film makes the same changes in `film.py`, see "In short".) Back up first. Change `fixes.json` (key frames and retouches), `clip_retakes.json` (clips) or `music_fix.json` (cues). Build `retake.json` and export again (see "Changing the film after notes").

## Structure: Tianmu's acts and scene groups

| Group | Act | Shots | Time in the base cut | What happens |
|---|---|---|---|---|
| P | 序·长安 | P01–P08 (8) | 0–75 s | Chang'an at dawn, the court, the decree, the gate; then the Donglu pavilion, the friend's question, Li Bai's opening line |
| TITLE | — | 1 | 75–86 s | The title |
| A | 一·传说 | A01–A08 (8) | 86–173 s | The legend: 瀛洲, 天姥 and 天台, told as a landscape |
| B | 二·入梦 | B01–B12 (12) | 173–296 s | He falls asleep, flies over Mirror Lake, climbs in Xie's clogs, sees the sunrise (B12, no line) |
| C | 三·惊变 | C01–C10 (10) | 296–401 s | Flowers, rocks, thunder; the stone doors burst open (C09–C10) |
| D | 四·仙境 | D01–D09 (9) | 401–494 s | The realm of the immortals |
| E | 五·梦醒 | E01–E07 (7) | 494–567 s | Waking, the empty room, the walk by the river |
| F | 六·留别 | F01–F07 (7) | 567–651 s | The farewell; the white deer; the last line |
| End | — | credits | 651–691 s | Credits, with the AI disclosure |

The 62 shots carry 45 poem parts, three spoken lines, the title and the beats without a line. Shots run from 6.1 s (D06, cut on a pause) to 14 s.

## The shot list

Each shot is one call to `S(...)` in `film.py`. The docstring in the file explains every field. These are the ones every film uses:

| Field | What it holds |
|---|---|
| `id`, `dur` | Shot id and nominal length in seconds |
| `still` | The key-frame prompt (see `case/06-key-frames.md`) |
| `video` | The clip prompt: what is seen and what happens |
| `motion` | What moves, appended to the clip prompt |
| `cam` | A camera preset, written out as words in the export: `push` becomes "Push In at slow speed"; others include `static` and `ped_down` |
| `grade` | The colour-grade key (Tianmu: `cold_gold`, `celestial`, …) |
| `amb`, `sfx`, `sound` | Ambience beds, spot effects (name, seconds, dB) and a sound line for the clip model |
| `vo`, `vo_at` | The poem part or dialogue key spoken over the shot, and when it starts |
| `say` | A line spoken on camera, for lip sync. `None` makes it voice-over |
| `card`, `gloss` | (Chinese, English) card text; the gloss key |
| `trans` | `cut`, `dissolve`, `dissolve_long`, `fade_in` … |
| `libai` | The lead is in the shot, so pass his reference sheet |
| `reuse` | Reuse another shot's key frame |

These fields are for the CPU 2.5D renderer of the prototype: `pose2`, `pre2`, `still2`, `strike`, `recede`, `sun`, `match2` and `face`. In round 6, `pose2` also made end frames for six clips.

The retake patch added these keys for each shot:
- `ref_lead`: who in the frame is the man in the reference image (see `case/05-characters-and-identity.md`);
- `sheet` and `fix_sheet`: which reference sheet a shot or a face retouch uses (example under "Changing the film after notes");
- `refs`: other shots' frames to pass as references (P06 was drawn from P07 and P08);
- `black`: seconds of black before the shot, for a card;
- `clip_in`: frames to skip at the start of the clip;
- `amb`: replaces the ambience beds.

`shots.json` gives each shot: id, act, start, seconds, transition, line_zh, line_en, line_at, spoken_on_camera, caption, still_prompt, reuses_still, video_prompt, camera, atmosphere, ambience and effects.

## Lengths and running time

- **The voice sets the length.** `studio/timeline.py` starts from `dur` and stretches a shot where its line needs room. The picture holds `VO_TAIL` = 1.5 s after a line ends.
- **Transitions:**
  - a dissolve overlaps the shots by 1.0 s, and `dissolve_long` by 2.2 s;
  - `fade_in` comes up from black over 2.4 s, and the shot before fades out over 1.0 s;
  - a shot that opens on black is preceded by a 1.2 s fade to black.
- **Subtitles** appear 0.12 s before the line and stay 1.1 s after it.
- **Ask the clip model for a little more than you need** (the studio asks `ceil(needed + 0.2)` s, `studio/plan.py`). End every clip prompt with "A single continuous take with no cuts, no dissolves and no transitions". *Why:* models put a cut inside long clips. The handle keeps any cut out of the part you use.
- **Anything that changes a clip's length moves everything timed to it:** lines, spot effects and `clip_in`. After the stutter mend made the clips 25/24 longer, C10's flare moved from frame 52 to 55, so `clip_in` went from 48 to 51.

| Cut | Frames at 24 fps | Length |
|---|---|---|
| Base film (the export) | — | 691.08 s (11:31) |
| v13/v14, the first GPT film | 16584 | 691.0 s |
| v17, round 5 (`tianmu.b6b0e8ee.mp4`) | 16667 | 694.5 s |
| v18, round 6 (`tianmu.6adffa40.mp4`) | 16614 | 692.25 s |
| v19/v20, round 7 (`tianmu.10e3df04.mp4`) | 16613 | 692.2 s |

## Narration and subtitles

- **One voice, first person, in poem order.** Li Bai recites; the three spoken lines have their own voices. `DIALOGUE` gives each a style note in Chinese, for example the friend: “中年文士在离别的酒席上向好友发问，声音温厚，带着不舍，语速缓慢。”
- **Homophone swaps** go in `tts_text` only: 天姥→天母, 瀛→营, 天台→天胎, 剡→善, 著→灼, 屐→机, 殷→隐. *Why:* the voice model misreads rare and polyphonic characters. The subtitles keep the real ones.
- **Bilingual subtitles,** Chinese line over English line, timed to the cut. The base export had 52 cues. The English comes from the `en` text of each part, so write it as verse, not a gloss.
- **Glosses:** 13 cards explain allusions (瀛洲, 天姥, 五岳 and 赤城, 天台, 镜湖, …). Where a gloss and a subtitle collide, move the subtitle to the top of the frame. Round 6 did this for B08 and E03 (`sub_top`).
- **Act marks** leave before the first line and stay on screen for at least 2.6 s. Round 6 set `vo_at` to 4.6 s on A01, B01, C01, D01 and F01, 4.0 s on E01, 4.9 s on C07 and 1.5 s on B11.
- **Credits** name the models, the sound licence (CC0 1.0, all 35 recordings) and the disclosure “本片画面、朗诵与配乐均由人工智能生成”. Disclose AI use in the credits and in the file metadata.

## Cards and captions

- **The opening card** is on P01: “唐 · 天宝三载　长安” / “Chang'an, capital of Tang China — 744 AD”.
- **A black card for a time jump.** The side chat [O123] found that the farewell was in Donglu, two years after Chang'an. The owner kept the compression and chose a card: “我倾向于加字幕卡，几乎零成本。” (p54). The card says “两年后　东鲁” / “Two years later — Donglu, in the east”, not “天宝五载”, because 745 vs 746 is disputed.
  - First version (v17): fade to black after P05; the card on black for about 3 s, in the opening card's style; no music of its own; M1 carries on. It replaced the P05→P06 dissolve, which had left the door studs floating as orbs.
  - The round 5 audit found the card sat low and was readable for only about 1.4 s. Round 6 made it a centred slate and lengthened the black to 4.3 s (commit `5634f77`).
  - In the patch: P06 has `trans "fade_in"`, `black 3.0` (4.3 from round 6, set in the final `make_retake.py`), `card ["两年后　东鲁","Two years later — Donglu, in the east"]`.
- **Captions carry one fact each.** P05's caption first repeated the decree; it became “他走出宫门，没有回头。” (He walked out of the palace gate and did not look back.)

<!-- media: id=card-donglu kind=stills shot=P06 before="film v14 @46.0 s" after="film v18 @48.2 s" caption="The time jump: a dissolve with floating door studs, then the black card 两年后　东鲁" -->
*Media:* [Before · film v14 · 0:46.0](../media/gen/card-donglu-before.jpg) · [After · film v18 · 0:48.2](../media/gen/card-donglu-after.jpg) — The time jump: a dissolve with floating door studs, then the black card 两年后　东鲁 <!-- media-links -->

## Scene decisions that carry over to other films

- **One place, one set.** P06–P08 are one autumn night in a pavilion outside a Donglu town, with seven male friends in futou and round-collared robes. There is no Chang'an tower, no spring willow and no court ladies. P07 looks over the speaking friend's shoulder at Li Bai, seen from behind. In round 7 the owner asked “P06和P07这是同一个亭子吗？” [O190]. P06 was redrawn with P07 and P08 as references. Flipping P06 was rejected: a flipped frame keeps P06's own set. The old cut also crossed the line. [OWN-276]
- **One big gesture per film.** B12, the sunrise in the dream, keeps the only arms-open pose. The owner on F05: “李白张开手臂销魂的表情空中闻天鸡那里已经用过一次了，又来吗？不要这么drama好不好。” [O120] [OWN-227] (Tianmu decision: the dream laughs, the waking world is quiet.)
- **The last line is quiet.** F05 (使我不得开心颜) is a medium close-up, with `say: None`, lips closed and the clip note "the line is voice-over, added in the mix". Wind moves only the cap's tails and his beard. This also removed a lip-sync shot.
- **A shot that follows another continues it; it does not restart it.** E01 replayed D09's toast [O119 #19, O182].
  - Round 6 tried skipping 30 frames under a dissolve. That still replayed the toast and left a four-eyed double image.
  - Round 7 started E01's clip on D09's last frame (frame 143, `stills/imported/D09_f143.png`), joined with a plain cut. [OWN-219, OWN-269]
- **Cut on the music.** C09 runs 13.0 s. C10 enters four frames before the doors flare (`clip_in 51`). The cut lands on the M7b hit at 12.75–13.0 s, and the stone boom comes one frame after the light starts.

## Changing the film after notes

1. Copy the file you will change to `<name>.rNpre.<ext>`, where N is the round. Tianmu kept `fixes.r2pre.json` through `fixes.r17pre.json`.
2. Edit the patch inputs:
   - `fixes.json`: key-frame text, retouches, `ref_lead`, `sheet`, `cam`, `trans`;
   - `clip_retakes.json`: clip text and motion;
   - `music_fix.json`: cues.
   The apply keys, as the final `make_retake.py` (`apply_fix`) reads them:
   - whole texts: `still`, `video`, `motion`, `sound`;
   - `add`: a sentence added to the key-frame text;
   - `replace` (key frame), `video_replace`, `motion_replace`: [old, new] pairs; the old text must be there;
   - shot settings: `grade`, `cam`, `trans`, `ref_lead`, `sheet`, `clip_in`, `amb`, `libai`, `reuse`;
   - round 6: `vo_at` and `dur` (where the line starts in the shot, the shot's length), `sub_top` (the subtitle at the
     top), `pose2` (the pose a first-last clip ends on);
   - round 7: `fix_sheet` (the retouch is a face fix and also gets a sheet: a look name such as `"dream"`, or `true`
     for the real-world sheet) and `flip` (the clip mirrored; no shot in the final `fixes.json` uses it);
   - `retouch`: collected into `RETOUCH`. It makes `<id>_fix`, an edit of the shot's key frame; once accepted it
     replaces that frame.
   A shot's note in `clip_retakes.json` is added to the end of its clip text.
   A face retouch, from the final `fixes.json` (C01, round 7 [O173]; its other keys `add`, `video` and `vo_at` left out;
   the face words in full are `FACE` in `case/05-characters-and-identity.md`):
   ```json
   "C01": {
     "fix_sheet": "dream",
     "retouch": "Li Bai's face is the face of the man in the second reference image (the character sheet), seen from this angle: a man of about 44 with a full, rounded face, … hanging to mid-chest; his topknot and wooden hairpin as they are. On both feet his wooden climbing clogs now have only one tooth: a single crosswise wooden tooth under the heel; … Everything else in the frame stays exactly as it is"
   }
   ```
   The first reference is C01's key frame and the second is `REF_libai_dream`, so "the second reference image" is the
   sheet. With `"fix_sheet": true` (F03) it is `REF_libai`.
3. Run `make_retake.py` to build `retake.json` (where the script is and what to edit in it: `reference/14-pipeline-architecture.md`, "Helper scripts"). It also holds `LIBAI`, `REF_PROMPT`, `LIBAI_PICTURE`, `STILL_LEAD`, `STILL_TAIL`, `GRADE_LINES`, gloss, shots, cues, `LIBAI_SHEETS` and `RETOUCH`.
4. The film loads it. In Tianmu, the work copy of `film.py` ends with a loader that lays `retake.json` over the base film. Cue changes can also be code: M7 split at C08 with a new M7b for C09–C10; M10's tail set to 9.5 s; M3's fade-in set to 0.6 s.
   The repository's `films/tianmu/film.py` is the base film, without that loader. Use the saved copy in the store for the retake.
5. **Rewrite the whole clip prompt.** It is built as: video text + clip note + motion + "Camera: …" + sound. *Why:* notes appended to the end were ignored, so rewrite all of it together.
6. Export, then check that the export shows the change (see "Checks").

Tianmu's four prompt writers (g1–g4) rewrote every shot's key-frame and clip text from the audit and the bible. Examples:
- g1: P07 over the shoulder; the P05 caption; the card on P06.
- g2: B01 moved to his own room, with E02–E04 matching it.
- g3: E01 starts at D09's cut.
- g4: F04's tablet lowered.

### What the owner's notes changed

| Note | Change | In |
|---|---|---|
| Side chat [O123], p53–p54: the farewell was in Donglu | Black card “两年后　东鲁”; P06–P08 one Donglu night | v15–v18 |
| “F05这个排垮了，又是lip sync的问题。可以考虑换个场景吧。” [O120] | F05 a calm voice-over close-up | v16 |
| “D09和E01过度这里不自然，感觉又返回去播放了一小段D09。” [O119 #19]; again [O182] | E01 from D09's last frame, with a cut | v19 |
| “古来万事东流水这里突然出现宫廷景象有点违和。” [O120] | E07 without the palace | v16 |
| “P06和P07这是同一个亭子吗？” [O190] | P06 redrawn from P07 and P08 | v19 |
| “洞天石扉，轰然中开 - 这个得重新拍 C07人得大一些，原来这个比例就挺好” then “说错了是C09” [O176, O177] | C09 pinned to an earlier composition, 13 s; C10 cut on the flare | v19 |
| Round 5 audit: the card is too low and too short | Centred slate, 4.3 s of black | v18 |
| Round 7 retakes of P07 and P08 (lip sync [O167–O169]) | P07 0.17 s longer, for the friend's slower line; P08 cut from 9.0 to 8.8 s so the prologue cue M1 still fits | v19 |

## Rules

- **The film file is the single source.** Never hand-edit an export. *Why:* the exports are made from `film.py`, and in Tianmu they went stale (see "What went wrong").
- **Use a card, not a dissolve, for a jump in time or place.** *Why:* the P05→P06 dissolve left door studs floating as orbs, and the jump was invisible.
- **Give a card at least 2.6 s of readable time, centred.** *Why:* the first "两年后　东鲁" was readable for only about 1.4 s.
- **Give each spoken line on camera a reason to be on camera.** Otherwise make it voice-over. *Why:* lip sync was the weakest part of every route (see the clip and lip-sync files). F05 became voice-over and lost nothing.
- **Keep the frame-story lines few and short.** Three lines carried Tianmu's whole story outside the poem.
- **When you change a shot, change its neighbours' text too.** B01's room change meant rewriting E02–E04 to match.

## Checks

- **Run the export and grep it for each patched fact.** For example, `grep -n '两年后' films/<slug>/screenplay.md`. In Tianmu, the saved `film/` export in version 20 still shows the base film's “次年秋　东鲁” card, with F05 spoken on camera. That conflicts with `CHANGES.md`, which calls `film/shots.json` the patched export. Unclear which is right. Settle it by exporting `film.py` together with `retake.json` and comparing. Until then, treat `retake.json` as the truth.
- **Check the running time and frame count** of every cut against the timeline, and log both (see the table above). The owner's player shows the last frame's index, one less than the frame count (`studio/ui/src/work/player.tsx`), which explains 16613 against 16614.
- **Check every card and act mark for readable time** (at least 2.6 s) and position.
- **Check every transition in the cut for replays and double images,** especially where a clip starts from another shot's frame.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| Door studs floating as orbs between P05 and P06 | A dissolve between two unrelated frames | A black card, faded in | Fixed in v17; centred in v18 |
| The jump to Donglu was invisible [O123] | Compression with no marker | The card “两年后　东鲁” | Owner agreed (p54) [OWN-234] |
| E01 replays D09's toast [O119 #19, O182] | E01's clip was made from D09's key frame | Start on D09's last frame; cut | Fixed in v19 [OWN-269] |
| F05 too dramatic, with poor lip sync [O120] | A second arms-open pose; a line spoken on camera | Quiet voice-over close-up | Fixed in v16 [OWN-227] |
| A clip ignored an appended note | Notes tacked onto the end of the prompt | Rewrite the whole clip prompt | Rule since round 5 |
| Exports showed the old card | Exports not re-run after the patch, or not saved | Re-export after every patch; grep for the card | Unclear (see "Checks") |

## Template for a new poem

Copy this skeleton into `films/<slug>/film.py`, fill it in, then export. The real file has the full `S(...)` docstring; keep it.

```python
TITLE_ZH, TITLE_EN, SLUG = "<诗题>", "<English title>", "<slug>"
FPS, SIZE = 24, (1920, 1080)

POEM = [  # (unit, [(part id, text, english, tts text with homophone swaps)])
    (1, [("1a", "<第一句>，", "<English verse line>", "<tts text>"),
         ("1b", "<第二句>。", "<English verse line>", "<tts text>")]),
]
DELIVERY = {1: "<how unit 1 is read: pace, mood>"}
DIALOGUE = {  # at most three lines outside the poem
    "friend": dict(text="<line>", en="<English>", voice="friend", style="<who, where, how, in Chinese>"),
}
LIBAI = "<identity text for the lead: age, face, beard, headwear rule, robe, mood>"   # from the bible
GLOSS = {"<key>": ("<中文注释>", "<English gloss>")}
ACTS = [("prologue", "序 · <地名>", "Prologue — <place>"), ("act1", "一 · <...>", "I — <...>")]
CUES = [dict(id="M1", first="P01", last="P08", bpm=56, gain=-1.5, fin=3.0, mood=[...], prompt="<period instruments only>")]

SHOTS = {
    "prologue": [
        S("P01", 9, "<key-frame prompt>", "<clip prompt>", cam="push", grade="<grade key>",
          card=("<朝代 · 年号　地名>", "<English>"), trans="fade_in",
          motion="<what moves>", sound="<sound line>"),
        S("P06", 9, "<...>", "<...>", trans="fade_in", card=("<时间跳跃>", "<English>"), libai=True),
    ],
}
CREDITS = [...]  # name the models and the sound licence; disclose AI use
```

Shot-list worksheet, one row per shot, filled in before any paid job:

| id | act | poem part / line | what is seen (one sentence) | the lead in it? | which look/sheet | head / props | camera | transition | card / gloss | length goal |
|---|---|---|---|---|---|---|---|---|---|---|
| P01 | prologue | card | <city at dawn> | no | — | — | push | fade_in | <opening card> | 9 s |

Before you send the screenplay to the owner, check:
- [ ] every poem part appears exactly once, in order;
- [ ] the frame-story lines are three or fewer;
- [ ] every time or place jump has a card;
- [ ] every scene's set is described once and reused;
- [ ] one big gesture in the film;
- [ ] every spoken-on-camera line is necessary;
- [ ] the headwear and props in each shot match the research table;
- [ ] the glosses cover every allusion an ordinary viewer would miss.

## Cost and time

- Writing the screenplay and exporting it cost nothing; only model calls cost money.
- The narration has to exist before the timeline is final, since the voice sets the lengths. Until then the export marks its timings "estimated".
- Each round's patch, export and cut took minutes of CPU. The paid part of each round was the frames and clips it asked for (see `case/06-key-frames.md` and the clip file).

## Pointers

- The repository: `studio/cli.py` (export), `studio/timeline.py` (`XFADE`, `VO_TAIL`, `BLACK_OUT`, `FADE_FROM`, `SUB_LEAD`/`SUB_TAIL`), and `films/tianmu/film.py` (the base film, 937 lines, with the `S(...)` docstring).
- `store://experiments/tianmu_full_gpt-image-2.6@20/film/`: `film.py` with the retake loader, `screenplay.md`, `shots.json`, `subtitles.srt`. The exports there are stale (see "Checks").
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/film_patch/`: `retake.json`, `make_retake.py`, `fixes.json`, `clip_retakes.json`, `music_fix.json`, and the `*.rNpre.*` copies. This is an early copy, from before round 6 (no `vo_at`, `dur`, `pose2`, `sub_top` or `fix_sheet`). The final `fixes.json` and `make_retake.py` are with the helper scripts in the review record: `reference/14-pipeline-architecture.md`, "Helper scripts".
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/bible.md`, the section "Story and timeline".
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md`: the side chat; round 7 notes and what each led to.
- Commits: `6f47abe` (black cards and fades), `5634f77` (titles), `1f5a4b1` (`clip_in`), `d7cc9f7` (`ref_lead`), `61fef75` (sheets for each look).
