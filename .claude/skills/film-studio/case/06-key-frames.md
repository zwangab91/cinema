# 06 · Key frames

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you write key-frame prompts, make or retake key frames, review them, or decide whether to edit a frame or draw it again.

**In short**
- Build every key-frame prompt the same way: a lead line (what kind of picture), the shot's scene, the act's grade line, then a tail (camera, realism, "No text"). Use one lead for empty scenes and another for scenes with people. Fix the lead before you fix single frames.
- Put the continuity bible into the prompt as words: the lead's identity text, his headwear for that scene, props and period rules. Pass his reference sheet as an image. Never rely on the model to remember.
- Review every frame before any clip is made. Look side by side with the old take and zoom on faces and heads. Use subagent reviewers with a fixed brief whose verdicts are pass, minor or retake. Then show the owner a page where they can flip between before and after.
- If the picture is right and one thing is wrong, **edit** it (`RETOUCH`: "The same film frame… One correction:"). If the composition, scale or light is wrong, **regenerate**. Never change what the note did not ask about.
- Measure colour as well as face. Tianmu's look-line rewrite raised dream-frame saturation 1.8× (to 69–106 from 32–61), and nothing caught it. Compare with the approved take; the identity and look-regression bars are in `case/13-automated-eval.md`, "Bars".

## Inputs and outputs

| In | Out |
|---|---|
| `shots.json` or the `still` text of each shot | `stills/<ID>.png` (accepted), `stills/old/<ID>_<k>.png` (every replaced take) |
| The bible, `LIBAI`, the sheets (`REF_libai`, `REF_libai_dream`) | `stills/accepted.json` (which retouch replaced which file, with sha256) |
| The lead, tail and grade lines (`studio/stills.py`, overridden by `STILL_LEAD`, `STILL_TAIL` and `GRADE_LINES` in the film) | `notes/frame_prompts.json`: the exact prompt, references, settings, how it was made, file and sha256 for every frame |
| Notes from the owner and the reviewers | `notes/CHANGES.md`, `changes.jpg` and `key_frames.jpg` for each saved version; the review page |

## Method

1. **Set the lead, tail and grades for the film,** before any shot text (see "Prompt anatomy").
2. **Write each shot's scene.** Name only what is in the frame: subjects, setting, light, lens. Describe props by material and shape, and name the period (see `case/03-research-and-ground-truth.md`).
3. **Add the identity and the look for the lead.** Set `libai=True`, the right `sheet` and a `ref_lead` if he is not the obvious face (see `case/05-characters-and-identity.md`).
4. **Test a new lead on the five worst frames first.** Run the rest only when those come back clean. Tianmu round v2 tested A05, A07, B02, C05 and E06.
5. **Make the frames through the studio** so the journal records every take. Tianmu ran a session script, `drive.sh`, that repeats `produce run --max-new-jobs N` every 20 s until nothing is open (how to run it: `reference/14-pipeline-architecture.md`, "Helper scripts"). Set both budget caps (`budgets.fal_usd` and `budget_usd`), since both are enforced.
6. **Review** (see "Checks"). Write each verdict down with its evidence.
7. **Fix by the smallest step.**
   - Revert to an earlier prompt (the old take comes back free from the cache).
   - Else retouch with one correction.
   - Else regenerate with a changed prompt.
   - If no model can animate a detail, edit the key still so the clip is not asked for it.
8. **Accept retouches.** Run `python -m studio.stills accept films/<slug> --only <ID>`. It swaps `<ID>_fix.png` in and keeps the old one.
9. **Save the round** with its prompts and a before/after sheet, then show the owner a flip page (改前/改后).

## Prompt anatomy

`studio/stills.py` builds every prompt as `f"{lead} {text}. {grade} {TAIL}"`.

| Part | Base studio text | Tianmu retake override |
|---|---|---|
| Lead | "Cinematic film still from a live-action historical epic set in Tang dynasty China, photorealistic." | `STILL_LEAD`: "Photorealistic film still from a live-action period film set in Tang dynasty China, shot on location. The frame shows only what is described here." |
| Grade (the look line; see `case/11-edit-and-finishing.md`, "Grade") | 18 `GRADES` (17 looks plus `neutral`, "Natural light."), e.g. celestial "Radiant gold, pearl white and soft rainbow light, luminous haze, heavenly and vast."; vermilion "Blazing vermilion and gold sunrise, strong backlight and long rays." | `GRADE_LINES`, e.g. court_plain, epic_gold and vermilion: "Warm natural sunrise light… true-to-life saturation; one sun only, no lens flare." |
| Tail | "Shot on ARRI Alexa 65 with anamorphic lenses, natural film colour, realistic textures, fine film grain, highly detailed. No text, no watermark." | `STILL_TAIL`: "…natural film colour, fine film grain. It must look like a real photograph: real actors with natural skin texture, real materials, true-to-life light and colour, natural imperfections; not CGI, a digital painting, an illustration, anime or an AI-smooth look. No text, no watermark." |

The lead's identity sits between the lead and the scene. With a sheet passed it is `REF_LEAD` ("The man in this scene is the same man as in the reference image, with the same face, hair, beard and robe.") or the shot's own `ref_lead`.

**Edit leads** (one image in, one image out):
- `FIX_LEAD`: "The same film frame as the reference image: identical framing, camera, lens, composition, people, lighting and colours. One correction:" + the fix + `POSE_TAIL`. Use it for a retouch.
- `POSE_LEAD`: "The same film frame as the first reference image a few seconds later: identical framing, camera, lens, set, background, lighting, costume and the same man. Only his pose and expression have changed." Use it for a second pose or end frame.
- `EDIT_LEAD`: "…at another moment: identical framing… Only this is different:"
- `POSE_TAIL`: "Photorealistic cinematic film still, fine film grain. No text, no watermark."
- Round 7's helper text `KEEP`: "Everything else in the frame stays exactly as it is".
- A film can override the lead, tail and grades with `STILL_LEAD`, `STILL_TAIL` and `GRADE_LINES` (`look(film)`).

**Prefixes for each model that fixed real faults** (phase 3, GPT Image 2.6):
- *Empty scenes:* "Photorealistic cinematic still, Tang dynasty China. An empty shot with no people in it: the frame shows only what is described here." plus "No people anywhere in the frame… not even tiny distant ones. No extra buildings, pavilions, eaves, banners, lanterns, curtains or branches framing the foreground." *Why:* the old lead's "live-action historical epic" made GPT cast actors. It added people to 14 frames (TITLE, A04–A08, B02, B02b, B07, C03, C05, C06, D02, E06) [OWN-014].
- *Scenes with people:* "…only the figures described here and no one else."
- *Tail:* "highly detailed" became "restrained and uncluttered composition". *Why:* GPT frames were "TOO ornament / flamboyant" [O036].
- *Landscapes* (`LEAD_LANDSCAPE`): "A real landscape photograph taken in the mountains of eastern China, documentary and photorealistic." plus a realism line (weathered granite and pines like the real Huangshan; not concept art). *Why:* "epic/immense scale" pushed GPT toward concept art [O041].
- *Wild scenes* (`LEAD_WILD`) and *sunrise* (`SUNRISE_GRADE`) followed the same pattern.
- *Heaven grade:* "soft warm daylight… gentle gold accents… rainbow only as a faint tint; no glitter, sparkles, iridescent sheen or heavy gold ornament."
- NB3 needed only the no-people line, on C05, C06 and B02b.

**Mechanics for prompts that differ by model, without touching the repo:**
- `make_patch.py` writes `prompt_patch.json` and asserts that each patched prompt differs. Its lists are `EMPTY`, `CAST`, `EDITS`, `HEAVEN`, `PLAIN`, `PEOPLE` and `SCENIC`.
- `studiox.py` applies the patch at run time. It also accepts `{"prompt": ..., "edit_of": "<ID>"}` to make one frame as an edit of another (C10 from C09b).
- Copy the patch to `prompt_patch.<tag>.json` before each change, and diff it.

<!-- media: id=o036-added-people kind=owner-picture file=p04_cda5a365ecc1.webp caption="O036: GPT frames with people the prompt did not ask for" -->
*Media:* [the owner's picture p04](../media/owner/p04_cda5a365ecc1.webp) — O036: GPT frames with people the prompt did not ask for <!-- media-links -->

## The continuity bible in the prompt

Write the bible's facts into each prompt as words, scene by scene:
- **The lead:** the `LIBAI` text, with the headwear for that scene. Real world: "black soft gauze futou with two long soft tails". Dream: "bareheaded with his black hair in a topknot held by a wooden hairpin" (the dream sheet's full change text is in `case/05-characters-and-identity.md`; which shots wear which look is in `case/03-research-and-ground-truth.md`, "Looks by shot (the on/off table)").
- **Props:** a sword at the LEFT hip on the road; no tablet; "small round shallow celadon ceramic bowl".
- **The look:** "One sun, one moon"; "Small figures are kept few and large enough to be drawn properly, or shown as soft silhouettes behind blinds, gauze or mist"; Tang dress and buildings, no Ming/Qing details; no plate glass.
- **Continuity clauses** carried across a run of shots. Round 7's `ONE_TOOTH` clause, in full (`r7_notes_patch.py`; added to the retouches of B09, B10 and C01): "On both feet his wooden climbing clogs now have only one tooth: a single crosswise wooden tooth under the heel; the front tooth under the ball of the foot is gone, so the front half of each wooden sole has nothing under it and sits low and flat, the toe end nearly touching the ground, while the heel stands raised on its one tooth. The same white cloth socks and black cloth straps." Round 7's `FACE` clause is in `case/05-characters-and-identity.md`.
- **Words to keep out:** the banned mood words, and any word that contradicts the sheet ("lean").

## Review rounds in Tianmu

### Phase 3: GPT Image 2.6 vs Nano Banana 3 (14 Dec, 06:26–09:01)

All frames were reviewed on one page: 249 frames, with klein, NB3 and GPT side by side.

| Round | Owner's note | What changed | Changed / made / cost |
|---|---|---|---|
| v1 | “can you first show me ALL the scene key frames for me to review?” [O035] | First full sets: 60 key frames, 22 second poses, 1 second key frame | GPT 84/83/$5.22; NB3 84/83/$3.676 |
| v2 | “some of them don't follow the prompt… some of the GPT-2.6 images seems TOO ornament / flamboyant.” [O036]; “try to modify/tweak the prefix of the prompt” [O038] | New leads, no-people line, uncluttered tail, heaven grade; tested on 5 frames first | GPT 27/28/$1.736; NB3 3/3/$0.122 |
| v3 | D04 identical faces; D01 over-exposed [O039] | D04: distinct ages and faces; D01: balanced exposure | 2/2/$0.12 |
| v4 | B10–B12b “too ornate / over-exposed again” [O040] | `SUNRISE_GRADE`. Try 1 overcorrected (pale); try 2 kept | 6/12/$0.784 |
| v5 | A04–A08 less photoreal than NB3 [O041] | `LEAD_LANDSCAPE` and the realism line | 5/5/$0.30 |
| v6 | “Holistically review the frames again” [O042] | 21 frames, including P08 (the moon in the cup as a soft elliptical glint, not a perfect disc), A08 (the "lean and bow" line was meant as hyperbole, not literal), D01 (try 1 grey and flat, try 2 kept), plus Claude's own finds (D09 lookalike women, E03 indoors, B08's added pagoda) | 21/23/$1.436 |
| v7 | “What's wrong with GPT P01?” [O043] | P01 reverted free (the retake should not have happened); F06: try 2 kept | 2/2/$0.12 |
| v8 | “I prefer the early version, please revert.” [O044] | B04 reverted free | 1/0/$0 |
| v9 | D06b too little motion [O045] | The tiger's paw lifted high; pixel difference 21.8 | 1/1/$0.068 |
| v10 | “D06 is too dramatic of a change.” [O046] | A moderate paw; difference 17.2 (the original was 15.6) | 1/1/$0.068 |
| v11 / NB3 v3 | “C09b and C10 should be consistent? One is no stone lion, but in C10 it suddenly appears?” [O047]; B11–B12b realism [O048] | C10 made as an edit of C09b (GPT try 1 turned the whole sky gold); a real rooster; real skin and granite | GPT 5/6/$0.40; NB3 1/1/$0.05 |
| v12 | “I still like the previous version better. Can you revert and just remove the stone lions?” [O049] | C10 back to the original (cached, free), plus a `C10_fix` retouch, then `stills accept --only C10` | 1/1/$0.068 |

At the end, GPT had 45 patched frames, and the total for all comparison and key-frame work was $158.04. The rounds were not saved as they ended. They were rebuilt afterwards from the journal (`build_history.py`, commit `779f645`) when the owner asked for the exact prompts and rationale [O050, O051] [OWN-033]. Save each round when it ends.

<!-- media: id=c10-lions kind=stills shot=C10 before="kf v11" after="kf v12" caption="C10: the original frame back, with only the stone lions retouched out" -->
*Media:* [Before · key frames v11 · C10](../media/gen/c10-lions-before.jpg) · [After · key frames v12 · C10](../media/gen/c10-lions-after.jpg) — C10: the original frame back, with only the stone lions retouched out <!-- media-links -->

### The retake: 60 frames, then three review rounds (16 Dec, 10:10–10:53)

- Four prompt writers (g1–g4) rewrote every shot from the audit and the bible: 308 issues, 275 fixed by prompts. 63 key-frame requests were planned (about $4.18). E01 and C10 were held back because they start from the clips of D09 and C09. **60 frames were made for $4.11.**
- **Round 1** (k1–k4): 22 pass, 19 minor, 21 retake. Li Bai's robe came out with a woven pattern; "plain linen, no woven or printed pattern" fixed it. Old checks that said "lean face" were overruled by the sheet.

  | Reviewer | Pass | Minor | Retake |
  |---|---|---|---|
  | k1 | 6 | 5 | 5: P04, P06, P07, P08, A02 |
  | k2 | 6 | 4 | 5: A08, B03, B04, B05, B10 |
  | k3 | 3 | 6 | 7: C07, C08, C09, D01, D04, D07, D08 |
  | k4 | 7 | 4 | 4: F01, F03, F04, F06 |

- **Round 2** (r2a, r2b, r2c):
  - P04 smiled at the gold; P06 had bare topknots and the blinds half up; the P07 crimson-robed man looked like Li Bai;
  - B04 had a white scarf; B08's tooth was in the wrong place; C04 had a heavier face and a short beard; E03's candle clashed with E02;
  - D04, D05 and D07 "slide into illustration"; D08 had two near-doubles of Li Bai.
- **Round 3** (r3): 7 pass, 4 minor, 3 retake. C08 still had the salute pose, for the third time. C09's man sat too low and too big; it was fixed by laying out the shot by objects ("fifty times a man's height"; the man about 1/9 of the frame height). F06's deer was on the wrong side.
- **The reviewer brief** (KF_BRIEF) gave each reviewer the still prompt, the clip prompt, the key-frame checks, what changed this round, the neighbouring frames, the sheet and the bible. It asked for `{id, verdict: pass|minor|retake, failures, fix}`. After O127 it also asked whether any other person resembles the lead.

### The topknot round (16 Dec, 11:34–11:52)

This applied the dress rule (`case/03-research-and-ground-truth.md`):
- **Retouched, picture kept (17):** B01 (takes off the futou, leaves it on the table), B03, B05, B06, B09, B10, B12, C01, C02, C07, P04, P06, P07, F03, F04, F07 and F06.
- **Regenerated with the dream sheet (12):** B04, B08, C04, C08, C09, C10, E01, E02, E03, E04, F01 and F06.
- The F06 sword would not move with a GPT Image 2.6 edit; NB3 moved it. The F07 sword first landed on the right and was reworded to "LEFT".
- 87 images accepted. The page "梦里梦外" showed 28 changed frames as 改前/改后, with both sheets.
- About $10 of the $60 fal cap, plus about $2 on Gemini. The v15 totals: $10.58 and 158 GPT requests.

### Rounds 6 and 7 (16 Dec evening)

- **Round 6:**
  - New frames for P06 (a futou on every man), B08, B10, C04, C08, C10, D01, E02 and F01, plus a one-man edit in D04. End frames (`pose2`) were made for six shots; B08b and C04b were each redone once.
  - Key frames and end frames together cost $1.25 (18 at $0.068–0.076, `spend_r6.txt`; ROUNDS.md says $1.70).
  - All were accepted by eye. Face scores against the mean face of the nine best shots (where good shots score 0.84–0.90) were B10 0.64, C04 0.73, C08 0.58, D01 0.76, F01 0.61 and E02 0.33 (E02 is seen from behind); against the sheets they were 0.73, 0.63, 0.55, 0.74, 0.74 and 0.42. The bars use the sheets (`case/13-automated-eval.md`, "Bars").
- **Round 7,** after the owner's round 7 notes (O167–O201, listed in `notes/owner_notes_r7.md`):
  - Wave 1: 16 frames (about $1.12): B09, B10, C01, P04, P07, C03, C07, C08, C09, D01, F03, B03–B05, P02 and E01.
  - Wave 2: P06, F01, C03b, C08b and C10.
  - Wave 3: C10b and F01b.
  - $0.068 a frame, or $0.076 for a retouch that carried the sheet (C01, C09, D01, F03; also C10 and F01 in wave 2, and $0.084 for P06 with its three references); the journal shows $1.63 for round 7's key frames.
  - E01's new frame was dropped (see "Over-saturation").

## Edit or regenerate

| Situation | Do | Tianmu evidence |
|---|---|---|
| The picture is right; one detail is wrong (a prop, the hair, a lion, a hat) | Retouch: `FIX_LEAD` + one correction; pass the sheet if a face is involved (`fix_sheet`) | C10's lions; 17 topknot retouches; the P07 Han face; `FACE` on C01, D01, F03 |
| The owner liked an earlier take | Revert the prompt; the cached take comes back free | P01 (v7), B04 (v8), C10 (v12) |
| Composition, scale, light or the wrong set | Regenerate with a changed prompt; give neighbouring frames as references if they share the place | C09 (scale), P06 redrawn from P07 and P08 [O190], P02's extras [O195] |
| Every clip model fails on one detail | Edit the key still so that detail is not asked for | D02's side falls; C04's beard (round 4) |
| A dream frame needs the new face | Whole-frame edit with the sheet, then resize and sharpen | D01, D03, D09 (`case/05-characters-and-identity.md`) |
| An edit won't move an object | Try the other model's edit with plainer wording | F06's sword: GPT failed, NB3 moved it |

**D02's side falls.**
- Problem: in the clip for D02 (sun and moon over the golden terraces), the central fall poured but the five thin side falls stayed painted still. This happened at 720p (r7, r8) and at 1080p on Seedance 2.5 (r9, $16.30).
- Claude offered options; the owner chose **"Edit side falls (Recommended)"**, quoted at about $7. This answer was given in a question box, not as a typed message (`case/appendix/owner-voice.md`, QA1).
- A GPT Image 2.6 edit of the original frame turned the side falls into cloud spilling over the terrace edges. The palace, sun, moon, rainbow and central fall were kept. Detail measured 9.49 against 9.76 before; colour was unchanged.
- The new clip (r10) was used, from `clip_in 6`.
- C04 had the same fix in round 4: the still was edited so his beard hangs straight in still air (take r9, in v16–v17). Round 6 replaced it with a new key frame and a Seedance first–last clip (v18–v20; see `case/issues/identity-and-faces.md`).
- The ladder: retake on Omni → switch to Seedance → edit the key still.

<!-- media: id=d02-sidefalls kind=stills shot=D02 before="store://experiments/tianmu_full_gpt-image-2.6@20/media/journal/handoffs/stills/D02_before.png" after="store://experiments/tianmu_full_gpt-image-2.6@20/media/journal/handoffs/stills/D02_final.png" labels="Before the edit|After the edit" caption="D02: frozen side falls edited into spilling cloud" -->
*Media:* [Before the edit · film v20 · stills/D02_before.png](../media/gen/d02-sidefalls-before.jpg) · [After the edit · film v20 · stills/D02_final.png](../media/gen/d02-sidefalls-after.jpg) — D02: frozen side falls edited into spilling cloud <!-- media-links -->

**Change only what the note asks.** Round 6 regenerated D01 from a new prompt to fix the face. The owner: “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.” [O187] [OWN-273]. Round 7 pinned round 5's image and video attempts and applied only the `FACE` retouch. Earlier, P01 was retaken for an eave the owner had not mentioned, and lost the gate, the crowds and the depth [O043].

## Over-saturation

- **What happened:**
  - The owner asked to open up the dream: “感觉仙境这一章可以稍微放开一些，可以更加瑰丽雄奇，有想象力一些。跟之前那个版本中和一下。” [O126].
  - Claude rewrote the celestial look line (the grade words in the prompt) as “Clear early-morning light high above a sea of cloud: a low golden sun from the left… rich, dark azure… rich, deep but true-to-life colour… no glow, bloom or milky haze.” The words "rich" and "deep" pushed every dream frame.
  - The owner: “Color is too saturated, and the scenes are not as aesthetically pleasing.” [O131] [OWN-240], and “As I said, the other chapters are mostly good.” [O135].
- **Measured afterwards:** mean HSV saturation, original → after the rewrite.

  | D01 | D02 | D03 | D04 | D05 | D06 | D07 | D08 | D09 |
  |---|---|---|---|---|---|---|---|---|
  | 34 → 87 | 32 → 89 | 47 → 100 | 53 → 79 | 59 → 81 | 61 → 81 | 45 → 106 | 40 → 69 | 56 → 84 |

  That is about 1.8× on average (2.8× on D02). A toned-back version measured 41/29/48/44/54/54/37/42/53. The cause was the grade wording, not the model. **No check for colour existed.**
- **The fix:** the owner preferred the original dream [O144]. D01, D03 and D09 were edited for the face only; D02 and D04–D07 kept the originals; D08 was regenerated from its original prompt word for word, with no Li Bai and no sheet (attempt 9a036d94), so the round 2 near-doubles went with him [O148] [OWN-243].
- **It came back twice.**
  - The round 6 D01 [O187].
  - In round 7, a new E01 frame with feathered capes and a deep blue sky. The owner: “Why are you modifying the 仙境scene? Existing one is very good.” [O199] [OWN-285]. It was dropped; E01 starts on D09's last frame instead.
- **Grade matching between neighbours** is a different grade: the shot grade, applied in the edit, which leaves the frame alone. Round 6's `grade_match.py` matched 15 shots and round 7 ran `grade_match_r7.py`; the method and the three meanings of "grade" are in `case/11-edit-and-finishing.md`, "Grade".

<!-- media: id=o131-saturated kind=owner-picture file=p58_24e7d96244f0.webp caption="O131: the dream frames after the grade rewrite, too saturated" -->
*Media:* [the owner's picture p58](../media/owner/p58_24e7d96244f0.webp) — O131: the dream frames after the grade rewrite, too saturated <!-- media-links -->
<!-- media: id=o199-e01 kind=owner-picture file=p96_1278e61b8c3f.webp caption="O199: a new E01 frame that changed the dream's look" -->
*Media:* [the owner's picture p96](../media/owner/p96_1278e61b8c3f.webp) — O199: a new E01 frame that changed the dream's look <!-- media-links -->

## Faults the owner found in stills

| Note | Fault | Fix | Rule |
|---|---|---|---|
| “Visual flaws with the small persons in the 亭子, making it obvious that the film is AI generated.” [O119 #3] (p29, P06) | Tiny diners drawn badly | Silhouettes behind blinds let fully down; every head in a futou (`P06_fix`) [OWN-203] | Keep small figures few and large, or as soft silhouettes behind blinds, gauze or mist |
| “发簪 on Li Bai's head is not consistently shown…” [O119 #4] (p27, p33) | A gold crown in one shot, a ribbon in another | The dream sheet with a wooden hairpin; 10 dream frames checked at head zoom: "all 10 dream topknots are correct" [OWN-204] | One sheet per look; check the head on every frame |
| “Li Bai is wearing a hat, and immediately next scene, he's not wearing a hat.” [O119 #1] (p26 → p27) | GPT added a futou on its own in P02 and B04 | Headwear written into every prompt by scene [OWN-201] | State the headwear in every shot with the lead |
| “B12出来两个太阳。” [O119 #11] | Two suns | "a single sun" [OWN-211] | One sun, one moon, stated |
| “C07这个人有点动漫感，得画的更写实。” [O119 #14] | Anime look, no reference | Redrawn realistic from the sheet; arm half-raised against the rain [OWN-214] | Pass the sheet on every shot with the lead |
| “这个烟霞一眼就是AI generated。写实一点。” [O120] (E04) | Obvious AI haze, and a dissolve hidden inside the clip | Regenerated: real pink dawn clouds fading to grey mist, in B01's room [OWN-222] | Describe weather as real weather |
| “C07人有点飘在背景上” [O175] | The figure lit differently from the background | One integrated light, real rain on him, grounded on the ledge [OWN-263] | Light the person with the scene's light |
| “背景人物有点假，远处的皇帝是无脸人？…李白跟背景的对比度有点太强烈，人像Photoshop到背景上去的。” [O195] | Mannequin extras and a faceless emperor in P02; Li Bai pasted-looking in P04 | P02: a new frame with real, varied courtiers and an emperor of about 60 with a grey beard. P04: re-lit to soft overcast gallery light [OWN-281, OWN-282] | — |
| “洞天石扉，轰然中开 - 这个得重新拍 C07人得大一些，原来这个比例就挺好” then “说错了是C09” [O176, O177] | C09's figure too small | An earlier attempt pinned (636673879a07…), given a topknot retouch [OWN-264] | Keep the attempt id of any composition the owner liked |

<!-- media: id=o119-pavilion kind=owner-picture file=p29_4149ecf251a4.webp caption="O119 #3: tiny people in the pavilion" -->
*Media:* [the owner's picture p29](../media/owner/p29_4149ecf251a4.webp) — O119 #3: tiny people in the pavilion <!-- media-links -->
<!-- media: id=p06-blinds kind=stills shot=P06 before="film v14 +2.0s" after="film v17 +2.0s" caption="P06: silhouettes behind lowered blinds" -->
*Media:* [Before · film v14 · P06 +2.0 s](../media/gen/p06-blinds-before.jpg) · [After · film v17 · P06 +2.0 s](../media/gen/p06-blinds-after.jpg) — P06: silhouettes behind lowered blinds <!-- media-links -->
<!-- media: id=o119-hairpin kind=owner-picture file=p33_56d4992084a8.webp caption="O119 #4: the hairpin drawn as a ribbon" -->
*Media:* [the owner's picture p33](../media/owner/p33_56d4992084a8.webp) — O119 #4: the hairpin drawn as a ribbon <!-- media-links -->

## Checks

**By eye, every round:**
- A side-by-side sheet of each new frame against its old take and the other model's frame.
- A zoom on faces, and on the head wherever headwear or a hairpin matters.
- `changed_shots_in_cut.jpg` and `key_frames.jpg` for the whole set.
- For second poses and end frames, the pixel difference against the first frame. NB3's second poses measured 0.6–1.5, and the D06b paw moved from 15.6 to 21.8, then down to 17.2.
- Subagent reviewers with the KF_BRIEF, whose verdicts are pass, minor or retake.

**Automatic:**
- `idstill.py`, the SFace face match, is the only automatic key-frame check that existed (its bar is in `case/13-automated-eval.md`, "Bars").
- There is no saturation, look or lookalike check. Add these (every number is in 13, Bars):

| Check | How | Threshold |
|---|---|---|
| Colour drift | The look-regression check: the new frame vs the approved take of the same shot | 13, Bars (Tianmu's rise was about +80 %) |
| Sharpness | Laplacian variance vs the approved take | Flag a drop (an edit took D01 from 117 to 69) |
| Lead identity | `idstill.py` | 13, Bars |
| Lookalikes | SFace of every other face vs the sheet | 13, Bars |
| Unasked change | Pixel difference outside the edited region, for a retouch | A whole-frame change (MAD about 10–13) means the edit redrew everything; check colour and sharpness |

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| People in empty scenes (14 frames) [O036] | "live-action historical epic" read as "cast actors" | Leads for empty and peopled scenes; the no-people line; tested on 5 first | All clean in v2 [OWN-014] |
| Ornate, flamboyant frames [O036, O040, O042] | "highly detailed", "epic", "blazing… strong backlight" | "restrained and uncluttered composition"; calmer grades | Fixed in v2–v6; it recurred with every new grade [OWN-015] |
| A first correction overshoots (B11 under a plain blue sky; D01 grey and flat; F06 milky) | Words like "moderate saturation" overcorrect | Expect two tries; keep both on the page | Try 2 kept each time |
| A needless retake (P01) [O043] | Fixing something nobody asked about | Revert free from the cache | Fixed in v7 [OWN-027] |
| Stone lions appear in C10 only [O047] | C10 drawn separately from C09b | Edit-of; then the original plus a retouch [O049] | Fixed in v12 [OWN-031] |
| Dream saturation 1.8× [O131] | Claude's grade wording | Back to the original frames; face edits only | Fixed in v15 [OWN-240, OWN-243] |
| Round 6 D01 "so ornated and saturated" [O187] | A regenerated frame to fix only the face | Pinned round 5 prompts + `FACE` | Fixed in v19 [OWN-273] |
| A new E01 frame changed the dream [O199] | Scope creep | Dropped; D09's last frame used | Fixed in v19 [OWN-285] |
| Rounds not saved as they ended | No save step | Rebuilt from the journal [O050, O051]; rule: save each round | Fixed [OWN-033] |

## Cost and time

- **Prices:**
  - GPT Image 2.6 (`fal:gpt-image-2.6`): $0.06 a frame plus $0.008 per reference image, as the journal booked it (the studio's estimate, not a provider invoice): $0.06 with none (43 requests), $0.068 with one, which includes a plain retouch (126), $0.076 with two, which includes a retouch that carries the sheet (`fix_sheet`; 31), and $0.084 with three (P06, 1).
  - Nano Banana 3 (`gemini:gemini-nano-banana-3`): about $0.04–0.05.
- **Phase 3** (12 GPT and 3 NB3 rounds, about 2.5 hours on 14 Dec): about $13 across both models' sets and retakes.
- **The retake:** 60 frames for $4.11 (16 Dec, about 10:10–10:23). The topknot round itself cost about $2.20 (31 GPT requests, $2.16, and one NB3 edit); by its end the retake had spent about $10 on fal and about $2 on Gemini. Round 6 frames and end frames cost $1.25. Round 7 frames cost $1.63.
- **Whole film:** the journal shows 202 `fal:gpt-image-2.6` requests for $13.59, out of $374.86 across all 443 requests. Key frames are cheap next to clips. Spend freely on review, not on regeneration.
- **Budget caps** stall a run silently when the overall `budget_usd` is lower than the provider cap. Raise both.

## Pointers

- The repository: `studio/stills.py` (`LEAD`, `TAIL`, `GRADES`, `FIX_LEAD`, `POSE_LEAD`, `EDIT_LEAD`, `POSE_TAIL`, `SHEET_LEAD`, `SHEET_TAIL`, `look(film)`), `python -m studio.stills accept`. `drive.sh` is a session script (14, "Helper scripts").
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/frame_prompts.json`: 81 entries (`image:<ID>`, `_fix` retouches, `REF_libai`, `REF_libai_dream`). Each holds the exact prompt, references, `settings.aspect_ratio`, `how` ("made by the studio" or "imported (made outside the studio, see CHANGES.md)"), the provider job, the file, its sha256 and the v14 prompt. For example, D01 is imported, with `image:REF_libai_dream` as its reference.
- `store://experiments/tianmu_full_gpt-image-2.6@20/notes/film_patch/retake.json`: `STILL_LEAD`, `STILL_TAIL`, `GRADE_LINES`, `RETOUCH`.
- `store://experiments/tianmu_full_gpt-image-2.6@15/`: `key_frames.jpg`, `reference_sheets.jpg`, and the v15 frames.
- Phase-3 history: `experiments/tianmu_full_gpt-image-2.6` versions 1–12 and `experiments/tianmu_full_nano-banana-3` versions 1–5. Each has `notes/CHANGES.md` (before and now prompts with a word diff), `prompts.json`, `prompt_patch.json` and `changes.jpg`.
- `store://experiments/tianmu_retake_review@5/comparisons/` (the dream edits and regenerations, saturation and sharpness pairs) and `…@5/rounds_5_7/fs/r7_fix/` (`detail_scan.json`, the final-cut checks). Audit 1 is only in `…@1/audit/`.
- Scripts (`kf_inputs.py`, `regen.py`, `dream_versions.py`, `grade_match.py`, `detail_scan.py`, `r7_notes_patch.py` and the rest), with how to run them: `reference/14-pipeline-architecture.md`, "Helper scripts".
- Commits: `779f645` (rounds rebuilt and saved), `6f47abe`, `d7cc9f7`, `61fef75`.
