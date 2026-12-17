# The review web app

These are the owner's notes on the pages Claude built for reviewing the film: the films report page (14 Dec) and the
"Cinema Studio" web app (React/Vite pages in `studio/ui`, a Python standard-library API in `studio/webapp`, deployed
on Vercel from main). Most came in one burst on 16 Dec, 04:46–07:59 UTC, when the owner first used the deployed app:
a data bug, a request to restructure it like the owner's earlier Paperwing studio, and about fifteen layout notes in
two hours. They happened for four reasons. Claude scoped the app narrowly (a review tool, not a studio) without
checking it against the reference product. It added controls nobody had asked for (Mark frame, frame marks, a sound
renders panel, an Animatic switch). It wrote one kind of record in two shapes. And it acted on words of taste
("shadow", "classic") without showing mock-ups first. The owner set two standing rules for the app: “Make sure to
balance simplicity / minimalism, don't make the tool overcomplicate / too steep of a learning curve / not useable.”
[O072] and “don't complicate the UI if their function can already be achieved without them.” [O105]. Prevention is
taught in `reference/16-review-web-app.md`. Times are UTC. Commits are in the cinema repo.

**Contents:** [OWN-036](#own-036) films report thumbnail · [OWN-037](#own-037) not like Paperwing ·
[OWN-038](#own-038) departments, kept simple · [OWN-040](#own-040) "[object Object]" · [OWN-041](#own-041) no key
frame · [OWN-042](#own-042) restructure like Paperwing · [OWN-043](#own-043) polish · [OWN-044](#own-044) "Picture
Text" repeated · [OWN-045](#own-045) review as a director · [OWN-046](#own-046) strip under the picture ·
[OWN-047](#own-047) thumbnails on lines and cues · [OWN-048](#own-048) handscroll strip · [OWN-049](#own-049)
duplicate review panel · [OWN-050](#own-050) "Mark frame", "Open shot" · [OWN-051](#own-051) strip restyles ·
[OWN-052](#own-052) Animatic tab · [OWN-053](#own-053) Sound renders panel · [OWN-054](#own-054) frame marks; review
panel place

### OWN-036 · The films report needed a thumbnail {#own-036}

**Raised** [O061] 14 Dec 16:25 (follow-up [O062] 21:03) · **Area** Films report page · **Status** fixed

**The owner's words**

> “Show me the full films in a report” [O061]

> “Add a thumbnail to the films page” [O062]

**What was wrong.** The report page for the twelve full films (2 image models × 2 voices × 3 scores) had no cover
picture, so in a list of pages it showed nothing of the film.

**What was tried.** The page (artifact `SKSoVZikRZKKLnCyzasvPW`, published 17:14) streamed the films as HLS at 720p
to fit the artifact service's 256 MiB limit. For the thumbnail, the first draft used the frame at 24 s, a court scene
with subtitles over it; Claude replaced it.

**The fix.** A 1200×630 cover (160 KB): the Mount Tianmu shot at 140 s, GPT Image 2.6 on the left and Nano Banana 3
on the right, labelled, with the title 梦游天姥吟留别. Page version `1797282293-dd3c` (21:05).

**Before and after.** Before: the films page with no cover. After: the cover described above. No owner screenshot
exists for either side.

**Caught by** the owner only.

**Lesson.** Every page that lists films shows a picture, and the picture is a clean scenic frame, not one with
subtitles burned in.

### OWN-037 · The studio app differed from Paperwing: no character sheets, no voice or score pages {#own-037}

**Raised** [O067] 15 Dec 21:34 (the request [O064] 20:00; [O065], [O066], [O068]) · **Area** Whole web app · **Status** fixed in UI; identity gap came back

**The owner's words**

> “Can you build the same web app ([address omitted]) and checkpoint saving / loading / versioning support as the
> paperwing studio (code: [address omitted]). This can help me visualize & debugging scene by scene, frame by frame.
> Please publish the code only in your own repo [address omitted] and don't mess up with the paperwing's repos.” [O064]

> “Where are we?” [O065]

> “Merge studio to main” [O066]

> “For the design of the studios, it looks a lot different from the paperwing studio. Why is that? E.g., don't we
> have a character sheet etc. to ensure character consistency across frames? why don't we have separate pages to work
> on / retake the voiceover and the score?” [O067]

> “For frame selection and retake, I kind of get the current design, because the number of frames is much much more
> than that of paperwing's. Is that why you designed it in the current layout?” [O068]

**What was wrong.** Claude read "visualize & debug" as a review tool. The first build (20:00–21:05) copied
Paperwing's checkpoints (draft, Save Version, rebase, restore, lock) but not its production stages: Library, Versions
and a Workspace with a Screening Room, a key-frame contact sheet and shot pages. A retake was only a note. Claude
called it "my scoping mistake" (21:37). O068 was right: the frame layout followed the scale (62 shots, 88 key frames,
about 16,600 film frames against Paperwing's few dozen beats; Claude told the owner 66 shots and about 7,000 frames). Before the two studies, Claude had also told the owner
three wrong facts: that key frames chain from B10 to B11, that Li Bai's portrait was used in 15 requests, and that
Paperwing has separate voice and score pages. It corrected them at 21:41–21:42.

**What was tried.** Two subagent studies, one of the cinema pipeline and one of Paperwing. Findings:
- only Li Bai had a reference portrait, used in 8 shots; the friend, eunuch, deer and rooster were text only;
- no shot was chained to another, so nothing held identity across shots;
- Paperwing has a sheet per character, passed into every key frame where that character appears, and no separate
  voice or score pages (voice is Record/Re-record on each beat's card; the score is one panel).

**The fix.** The app gained Cast & Look (character sheets and style texts) and Sound (Dialogue, Music) places in the
redesign [OWN-038], and a numbered "02 Cast & Look" step in the restructure [OWN-042]. The pipeline's identity gap
was not fixed then. It returned in the film as Li Bai's changing face [OWN-202] and was fixed in the 16 Dec retake
with the reference sheets `REF_libai` and `REF_libai_dream`. The constraint in O064 held throughout: nothing of
storyvid's or Paperwing's (repos, Vercel project, bucket, service account, identity pool) was written to.

**Before and after.** Before: a review tool with no cast or sound pages (commits before `e15bfa6`). After: Cast &
Look and Sound places (`e15bfa6`), then numbered steps (`d829b4b`).

**Caught by** the owner only.

**Lesson.** Copy the reference product's structure unless there is a stated reason not to, and study it before
describing it. Give every recurring character a sheet that goes into every shot with that character.

### OWN-038 · Hollywood-grade departments, but keep it simple {#own-038}

**Raised** [O069] 15 Dec 21:45 (follow-ups [O070]–[O073]) · **Area** Web app scope · **Status** fixed (e15bfa6); superseded by OWN-042

**The owner's words**

> “Think about what a real film studio does. We should build an "AI native web app" of whatever softwares, tools,
> IDEs, UIs, visualizations they use in their flow.” [O069]

> “I'm talking about professional Hollywood grade film studios.” [O070]

> “Will we cover ALL the departments / components in the table?” [O071]

> “Make sure to balance simplicity / minimalism, don't make the tool overcomplicate / too steep of a learning curve /
> not useable.” [O072]

> “Yes” [O073]

**What was wrong.** The app did not map to a professional workflow, and the obvious response (one page per
department) risked a tool too complex to use.

**What was tried.** Claude drew a department table (21:47): script and breakdown, art department, story and
animatic, production tracking, the "shoot" (AI models), render farm, dailies, editorial, sound, colour, finishing.
"AI-native" meant three things: every tool can send a retake to a chosen model with the price first; every take
carries an automatic check; a note can become a retake. To O071 it answered yes, with a stated depth per row; VFX
compositing and marketing were left out.

**The fix.** After O072, five places instead of about 16 tools: Watch (dailies, editorial), Shots (storyboard,
animation, tracking), Cast & Look (art, colour), Sound (dialogue, music, mix) and Queue (render farm, finishing).
Every item uses one card (`ItemCard`: the take in use, a plain status, Use another take, Retake…, folded Details) and
one `RetakeDialog` with the price on one line. Target: a newcomer does three tasks in about three clicks, checked in
the viewer. Built in two waves by helper agents; 328 tests; merged at `e15bfa6`.

**Before and after.** Before: Library / Versions / Workspace. After: five places with one card pattern. The owner
deployed it [OWN-039] and then asked for a clearer structure [OWN-042].

**Caught by** the owner only.

**Lesson.** Map the professional workflow, then show the fewest places, one pattern for every item, and count the
clicks.

### OWN-040 · "[object Object]": some versions broke the UI {#own-040}

**Raised** [O086] 16 Dec 04:46 (follow-ups [O087]–[O090]) · **Area** Library / Workspace · **Status** fixed (49dbf3a)

**The owner's words**

> “The UI is broken for some versions?” [O086]

<!-- media: id=own-040-object kind=owner-picture file=p15_eee4c62d8120.webp caption="The owner's screenshot: the Workspace for a comparison experiment shows [object Object]" -->
*Media:* [the owner's picture p15](../../media/owner/p15_eee4c62d8120.webp) — The owner's screenshot: the Workspace for a comparison experiment shows [object Object] <!-- media-links -->

> “My main concern is that some versions works fine while others not. Does it imply that there is discrepancy /
> inconsistency in the data structure across versions? E.g., some versions has prompts stored as list, some stored as
> dictionary?” [O087]

> “Deploy the fix” [O088]

> “Fixed where the data is read, not by rewriting it. --> Can we actually rewrite it? That seems a more cleaner fix?
> Then we can drop all the fixes?” [O089]

> “Keep as is” [O090]

**What was wrong.** The owner's guess was right. Of 21 kinds of JSON record, 2 had two shapes. `notes/prompts.json`
was a dict keyed by frame in the 15 key-frame versions, and a list of purchases in the 12 comparison experiments (the 11
sets and the sound comparison), written by a one-off script on 14 Dec for the comparison of 13 Dec. The server crashed at `films.py:654` (`'list' object has no attribute 'get'`) on 24
views, and the page printed the error object as "[object Object]".

**What was tried.** Reproduced offline first. The owner then asked whether to rewrite the stored data instead (O089).
Claude advised against it: saved versions are append-only, the site's account cannot overwrite them, the list shape
holds fields the dict has no place for (attempt id, returned file, settings, "bought for this set"), and a rewrite
would drop only about 20 lines. It offered a save-time shape check instead. The owner chose "Keep as is", so the
check was not built.

**The fix.** Commit `49dbf3a`: a read-time converter (`_sent_prompts`), a server `_guard` that names a crash, and
`api.ts` showing that text instead of "[object Object]". 330 tests. Deployed on O088.

**Before and after.** Before: p15, "[object Object]" on every comparison-set version. After: the same versions
open, and any future server failure is named on the page.

**Caught by** the owner only. The `_guard` now makes a crash readable; no save-time shape check exists.

**Lesson.** One shape per record type, written by one code path. Never let a one-off script write a record the app
reads.

### OWN-041 · No key frame for some versions {#own-041}

**Raised** [O091] 16 Dec 05:07 (follow-ups [O092], [O093]) · **Area** Comparison versions in the app · **Status** not fixed (owner's choice)

**The owner's words**

> “No key frame for certain versions?” [O091]

> “Not now” [O092]

> “I see, let's ignore the issue. Don't implement any fixes.” [O093]

**What was wrong.** Nothing was broken. The comparison sets cover only the test minute (6 of 62 shots, D02–D07), and
the sound-only versions hold none, so most shots have no key frame there.

**What was tried.** Claude explained this, and also built, before the owner answered, a note "This version holds key
frames or clips for 6 of its 62 shots…" with a "Show all 62" toggle (`8c420a6`, on the branch). The owner said "Not
now", then "Don't implement any fixes."

**The fix.** None, by the owner's choice. The note was reverted (`76a20f2`).

**Before and after.** No change to the app.

**Caught by** the owner only.

**Lesson.** A question may need only an answer. Answer it, offer the fix, and build only on a yes.

### OWN-042 · Restructure the UI like Paperwing; make the files' roles and the storage clear {#own-042}

**Raised** [O094] 16 Dec 05:24 · **Area** Whole web app, Files, Google Cloud panel · **Status** fixed (d829b4b)

**The owner's words**

> “I think we need to restructure the UI to provide more clarity. For paperwing, the structure is pretty clear:
>
> 1. Source Story and Story Board
> 2. Character Sheets
> 3. Scene key frames and prompt
> 4. Animated video and video generation prompt
> 5. Full video and scene reel etc. - For this page, we can more or less keep your current design of the watch page
>    since it’s more aligned with the long film setup than the paper animation.
>
> Can we similarly organize our UI like that? Feel free to customize the design for the film use case. E.g., it's
> unclear right now what roles do film.py, screenplay.md, shots.json, clip_prompts.json play, and the consumption logic
> of each text files in our current pipeline. Hopefully, our new UI can organize them in a way that makes it clear. For
> example, it's pretty clear in the paperwing case that the source story manuscript is fed into a prompt to generate
> the story board, and the visual prompt of the storyboard is used to generate the scene keyframes, which together with
> the relevant part of character sheet and the animation prompt is fed into the video generation model to generate the
> animation video per each scene. It'd be great if we can have something similar for our film studio. Finally the
> storage interface has less clarity compared to the paperwing case. Can we exactly follow the paperwing convention
> here?” [O094]

<!-- media: id=own-042-files kind=owner-picture file=p16_a112aad044ac.png caption="The owner's screenshot: a version's file list (film.py, screenplay.md, shots.json, journal, notes…) with no roles explained" -->
*Media:* [the owner's picture p16](../../media/owner/p16_a112aad044ac.png) — The owner's screenshot: a version's file list (film.py, screenplay.md, shots.json, journal, notes…) with no roles explained <!-- media-links -->
<!-- media: id=own-042-paperwing kind=owner-picture file=p17_0b9feb1cb912.webp caption="The owner's reference: Paperwing's Google Cloud Library dialog" -->
*Media:* [the owner's picture p17](../../media/owner/p17_0b9feb1cb912.webp) — The owner's reference: Paperwing's Google Cloud Library dialog <!-- media-links -->

**What was wrong.** The five places [OWN-038] hid how data flows from text to frames to clips. Nothing said which
file feeds which step, and the storage panel did not follow Paperwing. The study for this change also found that the
style constants `STYLE_STILL`, `LIBAI_FAR` and `NEGATIVE` are defined in `film.py` but never sent to any model.

**What was tried.** Two subagents ran first, one mapping Paperwing and one mapping the film pipeline.

**The fix.** Commit `d829b4b` (333 tests):
- The left rail holds six numbered steps with counts: 01 Story, 02 Cast & Look, 03 Key frames, 04 Clips, 05 Sound,
  06 Watch; below them, Queue and Files.
- Each step has a "How this step is made" panel. `film/film.py` is the only hand-written file. `screenplay.md`,
  `shots.json` and `subtitles.srt` are exports nothing reads back. `timeline.json` comes from the voice lengths, so
  Clips depends on Sound. `notes/clip_prompts.json`, `notes/prompts.json` and `journal/attempts.json` are records only.
  A key frame's prompt is LEAD + picture text + look line (`film.py` `grade`) + TAIL; a clip's is STYLE_VIDEO +
  motion + camera + sound.
- Storage follows Paperwing: a Google Cloud panel with Sync (red when there are unsynced edits), Browse and "Version N
  · time", a "Confirm & Sync to Google Cloud" step, and a "Saved Productions (N)" Library of cards (new cached
  `/api/cards`).

**Before and after.** Before: p16 (a bare file list) and the five places. After: the numbered steps and the
Paperwing-style panel (`d829b4b`; before it, `49dbf3a`). Merged to main with `e474e0e` on [O106].

**Caught by** the owner only. The unused style constants were found by Claude's study for this fix.

**Lesson.** Show in the UI which file feeds which step, in pipeline order. Check that every style or negative
constant actually reaches the model.

### OWN-043 · Hollywood-grade polish: font, layout, presentation {#own-043}

**Raised** [O095] 16 Dec 06:21 (follow-ups [O096]–[O098] 06:32) · **Area** Web app look · **Status** fixed (643ef9a, b0f01bd)

**The owner's words**

> “Can you polish the UI to make it professional hollywood-grade AI film studio software?” [O095]

> “Does the font style look good to you?” [O096]

> “Does the layout look good to you?” [O097]

> “Does the presentation of the information look good to you?” [O098]

**What was wrong.** Claude restyled the app without checking which fonts actually loaded and without reviewing the
layout on screen. The owner's three questions, sent together, asked Claude to look at its own work.

**What was tried.** `643ef9a`: a dark, neutral grading-suite theme; Archivo for interface text and Noto Serif SC for
Chinese; a slate-style header; poster frames on library cards; cinnabar red kept for live states only (unsynced,
playheads).

**The fix.** In `b0f01bd`, after looking:
- checked which fonts load; monospace only for code and file text; the smallest text made larger;
- the Google Cloud panel straight after the steps, one scroll for the rail, a slimmer slate, a compact step head;
- file panels folded by default (they were "crew paperwork on every page").

**Before and after.** Before: the light theme of `d829b4b`. After: `643ef9a`, then `b0f01bd`. Later owner
screenshots (p65, p87) show the dark theme in use.

**Caught by** the owner only.

**Lesson.** Look at screenshots, at two widths, before calling a UI polished. Check that the fonts you name are the
fonts that load.

### OWN-044 · "Picture Text" shown in several places {#own-044}

**Raised** [O099] 16 Dec 06:34 · **Area** 01 Story / 03 Key frames · **Status** fixed (b0f01bd)

**The owner's words**

> “E.g., Is it OK that the "Picture Text" got duplicated to multiple places (both 01 Story and 03 Key Frames) -
> anything that can be simplified / reorganized with no loss of information?” [O099]

**What was wrong.** The same text appeared three times: "Picture text", "Sent to the model, whole", and in 01 Story.

**What was tried.** Nothing before the fix.

**The fix.** Each text lives once, in 01 Story. Key frames and Clips show "Prompt sent" once, as one segmented view:
the Story part in full, the look folded to "…" under "Whole prompt". The duplicate thumbnail went too (`b0f01bd`).

**Before and after.** Before: `643ef9a`, the text in three blocks. After: `b0f01bd`, one segmented prompt view.

**Caught by** the owner only.

**Lesson.** Show each piece of information once, where it is used, and link to it elsewhere.

### OWN-045 · Review the product critically, as a director would {#own-045}

**Raised** [O100] 16 Dec 06:35 · **Area** Whole web app · **Status** fixed (b0f01bd)

**The owner's words**

> “Imagine you're Steven Spielberg using the tool and review critically the experiences of using the product /
> interface.” [O100]

**What was wrong.** Claude had not walked the app as its user. The walk-through, labelled as an imagined critique,
found six problems:
1. A real bug: 01 Story showed "Picture: Not written / Motion: Not written" on all 62 shots of version 14, because it
   read only one of the three places the text can live.
2. Opening a film kept the library's scroll position.
3. Under 1280 px the notes and verdict fell far below the picture.
4. The same sentence was shown three times [OWN-044].
5. File boxes were open on every step.
6. "Mark frame" was louder than Play, and the act strip was cream on the dark theme.

Two smaller ones too: clip rows showed the first frame twice, and a three-line clamp hid the "whole prompt" toggle.

**What was tried.** Nothing before the fix.

**The fix.** All of them fixed in `b0f01bd` (the test count stayed at 333). Left open: the rail's shot list sits below
the fold at 800 px high; pipeline words (Sync, Browse) remain; no J/L shuttle or shot loop.

**Before and after.** Before: `643ef9a`. After: `b0f01bd`.

**Caught by** the owner's prompt; the Story bug was found by Claude's walk-through.

**Lesson.** Walk the product end to end as its target user before shipping; a role-play review finds real bugs.

### OWN-046 · Put the strip right under the picture {#own-046}

**Raised** [O101] 16 Dec 06:52 · **Area** Watch page · **Status** fixed (7412167)

**The owner's words**

> “Shall we put the bar immediately below the screen? To facilitate scrolling?” [O101]

<!-- media: id=own-046-strip kind=owner-picture file=p18_6d5131b759de.png caption="Before: the timeline strip (62 shots · 11:31.1 · 24 fps) far from the picture, with cut-off P. P. A. labels" -->
*Media:* [the owner's picture p18](../../media/owner/p18_6d5131b759de.png) — Before: the timeline strip (62 shots · 11:31.1 · 24 fps) far from the picture, with cut-off P. P. A. labels <!-- media-links -->

**What was wrong.** The strip used to move through the cut sat far from the picture, and its shot labels were cut
off.

**What was tried.** Nothing before the fix.

**The fix.** The strip moved directly under the picture; the cut-off "P./A." labels are hidden until zoomed
(`7412167`, "Studio: the strip of the cut under the picture; shot thumbnails on lines and cues").

**Before and after.** Before: p18. After: the owner's later screenshot p65 (17:00) shows the strip directly under the
player.

<!-- media: id=own-046-after kind=owner-picture file=p65_0dbce20929d0.webp caption="After: the strip of key frames sits directly under the picture (owner's screenshot, 16 Dec 17:00)" -->
*Media:* [the owner's picture p65](../../media/owner/p65_0dbce20929d0.webp) — After: the strip of key frames sits directly under the picture (owner's screenshot, 16 Dec 17:00) <!-- media-links -->

**Caught by** the owner only.

**Lesson.** A control belongs next to what it controls.

### OWN-047 · A thumbnail on each line and cue {#own-047}

**Raised** [O102] 16 Dec 06:52 · **Area** Sound cards · **Status** fixed (7412167)

**The owner's words**

> “Add a thumbnail for each?” [O102]

<!-- media: id=own-047-card kind=owner-picture file=p19_4671f3f394eb.png caption="Before: a dialogue card (the eunuch's line 圣上有旨——赐金，放还。) with a player and buttons but no picture" -->
*Media:* [the owner's picture p19](../../media/owner/p19_4671f3f394eb.png) — Before: a dialogue card (the eunuch's line 圣上有旨——赐金，放还。) with a player and buttons but no picture <!-- media-links -->

**What was wrong.** Dialogue and music cards did not show which shot they belong to.

**What was tried.** Nothing before the fix.

**The fix.** Each dialogue line shows the shot it is heard in; each music cue shows the shot it starts over, with
"+8" for the shots after it (`7412167`).

**Before and after.** Before: p19. After: `7412167`. No later owner screenshot shows the cards.

**Caught by** the owner only.

**Lesson.** Every card about a shot shows the shot.

### OWN-048 · A handscroll (卷轴) preview strip {#own-048}

**Raised** [O103] 16 Dec 06:59 (merged on [O106] 07:07) · **Area** Watch strip · **Status** fixed (e474e0e)

**The owner's words**

> “It'd be great if here we have a 卷轴一样的 image preview，这样我知道我navigate到的是哪个scene。” [O103]
> (In English: a handscroll-like image preview, so I know which scene I've navigated to.)

<!-- media: id=own-048-cells kind=owner-picture file=p20_4b4852952f6b.png caption="Before: the strip as empty shot cells, only a tooltip (P03 · 0:18.0 · 9.00 s)" -->
*Media:* [the owner's picture p20](../../media/owner/p20_4b4852952f6b.png) — Before: the strip as empty shot cells, only a tooltip (P03 · 0:18.0 · 9.00 s) <!-- media-links -->

> “Merge to main” [O106]

**What was wrong.** The strip showed no pictures, so the owner could not see where they were in the film.

**What was tried.** Nothing before the fix.

**The fix.** A handscroll (卷轴, juanzhou, a long horizontal scroll painting) strip of key-frame thumbnails, with a
hover card giving the frame, time and length (`e474e0e`, merged on O106).

**Before and after.** Before: p20. After: p23 (the strip the owner then asked to restyle) and p65.

<!-- media: id=own-048-after kind=owner-picture file=p23_bb238d811f87.png caption="After: the handscroll strip of key-frame thumbnails (owner's screenshot, 07:14)" -->
*Media:* [the owner's picture p23](../../media/owner/p23_bb238d811f87.png) — After: the handscroll strip of key-frame thumbnails (owner's screenshot, 07:14) <!-- media-links -->

**Caught by** the owner only.

**Lesson.** Navigation through a film shows pictures, not only labels.

### OWN-049 · The bottom review panel duplicated the Verdict panel {#own-049}

**Raised** [O104] 16 Dec 07:00 · **Area** Watch review · **Status** fixed (e474e0e)

**The owner's words**

> “The bottom review pannel is duplicate to the Verdict pannel?” [O104]

<!-- media: id=own-049-dup kind=owner-picture file=p21_9a06d595ff34.png caption="Before: the Verdict panel (Keep / Fix / Retake, note, frame marks) and a separate bottom bar Review: Needs a fix" -->
*Media:* [the owner's picture p21](../../media/owner/p21_9a06d595ff34.png) — Before: the Verdict panel (Keep / Fix / Retake, note, frame marks) and a separate bottom bar Review: Needs a fix <!-- media-links -->

**What was wrong.** Two controls set the same verdict.

**What was tried.** Nothing before the fix.

**The fix.** The bottom bar was removed and the review stepper moved into the strip's header (`e474e0e`).

**Before and after.** Before: p21. After: `e474e0e`, one Verdict panel.

**Caught by** the owner only.

**Lesson.** One control per decision.

### OWN-050 · What do "Mark frame" and "Open shot" do? {#own-050}

**Raised** [O105] 16 Dec 07:01 · **Area** Watch page · **Status** fixed; superseded by OWN-054

**The owner's words**

> “What is Mark frame supposed to do? What about Open shot? What does it suppose to do? don't complicate the UI if
> their function can already be achieved without them.” [O105]

<!-- media: id=own-050-mark kind=owner-picture file=p22_6118b2443636.png caption="Before: a Mark frame 0 bar (tooltip: mark the frame on screen, then draw on it) and an Open shot button" -->
*Media:* [the owner's picture p22](../../media/owner/p22_6118b2443636.png) — Before: a Mark frame 0 bar (tooltip: mark the frame on screen, then draw on it) and an Open shot button <!-- media-links -->

**What was wrong.** Two unexplained controls. "Open shot" did what clicking the shot's name already did. "Mark frame"
(pin a note or drawing to one frame) had a loud button of its own.

**What was tried.** `e474e0e` removed Open shot and moved Mark frame into the Frame marks section's header.

**The fix.** That held until the owner asked what frame marks were for at all [OWN-054], and they were removed.

**Before and after.** Before: p22. After: `e474e0e` (Open shot gone), then `1fd0af3` (frame marks gone).

**Caught by** the owner only.

**Lesson.** Drop any control whose job another control already does. This note became a standing rule for the app.

### OWN-051 · A continuous, translucent strip; then the classic bar; then back {#own-051}

**Raised** [O107] 16 Dec 07:14 (follow-ups [O108]–[O111]) · **Area** Watch strip · **Status** reverted (a93959c = e474e0e)

**The owner's words**

> “Can you make the handscroll strip a continous bar with shadow?” [O107]

<!-- media: id=own-051-strip kind=owner-picture file=p23_bb238d811f87.png caption="The strip the owner asked to restyle: separate key-frame thumbnails with gaps" -->
*Media:* [the owner's picture p23](../../media/owner/p23_bb238d811f87.png) — The strip the owner asked to restyle: separate key-frame thumbnails with gaps <!-- media-links -->

> “by shadow i meant you can make it slightly more transparent” [O108]

> “Use your aesthetic judgement” [O109]

> “Scroll bar still does not look good. Do you still recall the "classical" version of the storyvid pipeline? I like
> the scroll bar format of its "Screen" page. Can you follow that format?” [O110]

> “This is even worse NVM revert 2 versions back, before i ask about the transparent scroll bar.” [O111]

**What was wrong.** A taste request with an ambiguous word. Claude first read "shadow" as a drop shadow; the owner
meant "slightly more transparent". Each attempt was built and deployed to the preview before the owner saw any
option.

**What was tried.**
1. `80ded2e` (07:16): the key frames on one continuous band, faded except the shot on screen. The owner: "still does
   not look good".
2. `e714e58` (07:27): the classic storyvid Screen bar, rebuilt from that repository's history. The owner: "even
   worse".
3. `a93959c` (07:28): one new commit undoing both. The UI code and the built site are byte-identical to `e474e0e`
   (same build file `index-G2E8jSKD.js`).

**The fix.** None; the strip stayed as in `e474e0e`. The wish for a continuous bar was not met.

**Before and after.** Before and after are the same strip (p23).

**Caught by** the owner only.

**Lesson.** For a matter of taste, confirm what an ambiguous word means and show two or three mock-ups before
building. Keep the last approved state one revert away.

### OWN-052 · What is the Animatic tab for? Choose it automatically {#own-052}

**Raised** [O112] 16 Dec 07:30 (follow-up [O113] 07:32) · **Area** Watch page · **Status** fixed (9cd8bcd)

**The owner's words**

> “What is the purpose of the "Animatic" tab?” [O112]

<!-- media: id=own-052-tab kind=owner-picture file=p24_d5171ce64c2f.png caption="Before: the Watch toolbar with a manual Animatic tab" -->
*Media:* [the owner's picture p24](../../media/owner/p24_d5171ce64c2f.png) — Before: the Watch toolbar with a manual Animatic tab <!-- media-links -->

> “Automatically show either the Render tab or the Animatic tab based on the existence of the clip.” [O113]

**What was wrong.** The animatic (each shot's key frame held for its length, with dialogue, music and titles) is
useful before clips exist. But a manual switch for a state the data already decides was clutter.

**What was tried.** Claude explained the tab first.

**The fix.** The switch was removed: Watch plays the render if the version has one, and otherwise the animatic, with
a line saying why (`9cd8bcd`).

**Before and after.** Before: p24. After: p65 (version 16, no render) shows the line "No render of this version yet,
so this is its animatic…"; p87 (version 17) shows "Render tianmu.mp4" playing.

<!-- media: id=own-052-animatic kind=owner-picture file=p65_0dbce20929d0.webp caption="After: no switch; a version without a render plays its animatic and says so" -->
*Media:* [the owner's picture p65](../../media/owner/p65_0dbce20929d0.webp) — After: no switch; a version without a render plays its animatic and says so <!-- media-links -->
<!-- media: id=own-052-render kind=owner-picture file=p87_91239a75bb1c.webp caption="After: a version with a render plays it (Render tianmu.mp4)" -->
*Media:* [the owner's picture p87](../../media/owner/p87_91239a75bb1c.webp) — After: a version with a render plays it (Render tianmu.mp4) <!-- media-links -->

**Caught by** the owner only.

**Lesson.** Let the app pick the mode the data already decides, and say why.

### OWN-053 · The Sound renders panel was redundant {#own-053}

**Raised** [O114] 16 Dec 07:32 · **Area** Watch page · **Status** fixed (9cd8bcd)

**The owner's words**

> “What is the purpose of the sound render tab? I can just listen to the sound by playing the video itself.” [O114]

<!-- media: id=own-053-sound kind=owner-picture file=p25_e5685d9b5d86.png caption="Before: a Sound renders panel with players for amb, mix, music, sfx and vo" -->
*Media:* [the owner's picture p25](../../media/owner/p25_e5685d9b5d86.png) — Before: a Sound renders panel with players for amb, mix, music, sfx and vo <!-- media-links -->

**What was wrong.** The panel repeated the video's own soundtrack (`mix.wav`). The stems were already listed in Files
as downloads.

**What was tried.** Nothing before the fix.

**The fix.** The panel was removed from Watch; Files still lists the stems (`9cd8bcd`).

**Before and after.** Before: p25. After: `9cd8bcd`, no panel.

**Caught by** the owner only.

**Lesson.** A review screen shows only what a reviewer uses.

### OWN-054 · Remove frame marks; review below the picture, then back to the right {#own-054}

**Raised** [O115] 16 Dec 07:34 (follow-ups [O116]–[O118]) · **Area** Watch page and shot page · **Status** fixed (1fd0af3, 86ddef4)

**The owner's words**

> “What is the frame marks doing? If we can remove them, we can put the review tab below the screen, and extend the
> screen horizontally to the right end. The larger screen can facilitate the review.” [O115]

> “Merge to main” [O116]

> “Hmm I still prefer the review bar to the right of the screen” [O117]

> “Merge to main” [O118]

**What was wrong.** Frame marks (a note or drawing pinned to one frame) were unused: nothing downstream read them.
They took space, so the picture was smaller than it could be.

**What was tried.**
1. `1fd0af3` (07:40, merged on O116): frame marks removed from the site (button, M key, red triangles, drawing, list;
   `DrawOver.tsx` deleted; marks saved earlier kept in the data). The picture went full width, with the review under
   the strip, as the owner had proposed.
2. The owner preferred the review beside the picture after all (O117).

**The fix.** `86ddef4` (07:52, merged on O118): the review in a 340 px column to the right at 1280 px and wider, and
under the strip on narrower screens.

**Before and after.** Before: `9cd8bcd` (frame marks and a smaller picture). Middle: `1fd0af3` (review below). After:
`86ddef4`, the state the owner used for the rest of the session.

**Caught by** the owner only.

**Lesson.** Before moving a panel, mock both placements. This owner wants notes beside the picture.
