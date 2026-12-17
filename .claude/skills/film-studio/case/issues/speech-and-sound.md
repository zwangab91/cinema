# Speech and sound

These issues cover the mouths of characters who speak on camera and everything the audience hears: the score, the
mix under the narration, the sound effects, and whether a delivered file carries its sound at all. In Tianmu the
causes were: the main video model, Gemini Omni 1.2 Flash, takes no audio, so the three speaking shots (P07, P08, F05)
were made by other routes (a panned still with a LivePortrait face, then Seedance with LatentSync) whose mouths did
not follow the voice; cue briefs written for an imagined mood ("joyful and lively … triumphant climax") rather than
for the scene on screen; music models that turn "ensemble" and "orchestra" prompts into Western strings, and an
exclusion list that primed the very instruments it named; effects that sounded modern (bells and a chime from
recordings too small, heard as a doorbell and a bicycle bell; a synthesised gate heard as an explosion); and a mixer that dropped the music hard under each line and, after the first fix, let it
swell back in every pause. The owner parked sound on 16 Dec at 19:15 (“Let's focus on the visual aspects right now,
and then the voiceover and score?” [O164], [OWN-257]), so the score and mix fixes below were measured but never heard
back by the owner. Prevention is taught in `case/09-lipsync-and-dialogue.md` (speaking shots) and `case/10-voice-music-sound.md`
(score, effects, mix); the checks are in `case/13-automated-eval.md`. Times are UTC. Versions: film v14 is the first full
GPT Image 2.6 + Omni film, which the owner reviewed on 16 Dec; it exists in three score variants, and the owner says
they watched the ACE-Step one [O119]; which voice variant they heard (v13 Qwen TTS or v14 Gemini TTS) is unclear. v17,
v18 and v19 are the cuts of rounds 5, 6 and 7 (v19 is the final cut). The v16 cut was never saved, so a fix made in
v16 is first heard in v17.

**Contents:** [OWN-012](#own-012) clips without sound · [OWN-035](#own-035) when Omni cannot be used ·
[OWN-206](#own-206) P08 awkward · [OWN-212](#own-212) M5 cheerful · [OWN-217](#own-217) M7 at the gate ·
[OWN-226](#own-226) M10 modern · [OWN-227](#own-227) F05 drama and lip sync · [OWN-230](#own-230) music level jumps ·
[OWN-231](#own-231) music too modern · [OWN-258](#own-258) lip sync compared

### OWN-012 · Downloaded clips had no score or narration {#own-012}

**Raised** [O034] 14 Dec 04:14 · **Shots** the 12 videos of the model-comparison report · **Status** fixed

**The owner's words**

> “How do I download the video clips together with score and narration? When I download with right click, there's only the video.” [O034]

**What was wrong.** The 13 Dec model-comparison report (a private artifact page, `8Zq5y8Rhg9qRzfyBsWhaYZ`) played its
videos silent and took narration and score from separate audio files, so the page could switch between five mixes. A
right-click "Save video as" therefore saved only the picture.

**What was tried.** One step, at no cost (04:14–04:16).

**The fix.** The current narration and score were muxed into all 12 page videos (540p), and the page was republished
with a line on "Save video as" (report version `1797196168-7510` before; `1797221780-a80b`, then `1797221790-a110`,
after). The 1080p files with sound were the ones already sent in the chat; the four alternative mixes exist only as
the four `klein_local__…mp4` files. No further complaint.

**Before and after**

No picture: the fault was in the downloaded file, not in any shot of the film. The two report versions above show the
change.

**Caught by** the owner only. No check opens a delivered file and listens to it. Make it a delivery rule, checked
before anything is shared: every downloadable media file carries its own sound (`case/11-edit-and-finishing.md`).

**Lesson.** Every media file you hand over must carry its own sound; a page that plays sound from a side file breaks
as soon as the file is saved.

### OWN-035 · Why a face-acting step, and when can't Omni be used? {#own-035}

**Raised** [O058] 14 Dec 10:37; [O059] 10:42 · **Shots** P07, P08, F05 · **Status** answered; the quality was not fixed then and came back

**The owner's words**

Both messages quote a line of Claude's report, then ask after the "-->". The owner wrote "Omni 2.5 Flash"; the model
used was Gemini Omni 1.2 Flash.

> “The face-acting step needs a rough face position in each model's P08 and F05 frames. --> Why do we need this step? I thought we just call the Gemini Omni 2.5 Flash model to generate animations / videos?” [O058]

> “Three of the 62 shots (P07, P08, F05) have a character speaking on camera, so Omni won't take them: it can't be given the recorded line, and the studio refuses those shots. --> Do you mind clarifying? In what circumstances can Omni NOT be used/” [O059]

**What was wrong.** The answer to the question (10:44). Gemini Omni 1.2 Flash takes no audio input, so it cannot match
lips to a recorded line, and the studio refused Omni for any shot where someone on screen speaks a recorded line. Its
other limits: 3–15 s, 720p, and it gets only the first key frame plus text. So 59 shots went to Omni and three took
other routes. P07, a wide shot, got only a camera move. P08 (Li Bai: 诸君，且听我一梦。"Gentlemen, hear my dream.") and
F05 (使我不得开心颜！) got local LivePortrait face acting, driven from the key frame and its second pose; that is why
the step needed a rough face position in each frame. In F05 the laugh's head tilt was reduced because the hair bun
smeared.

**What was tried.** The explanation only. The 14 Dec films (GPT v13/v14 and NB3 v4/v5) used this route.

**The fix.** None in this range. On 16 Dec the owner judged the result: P07 frozen ([OWN-205]), P08's lip sync
awkward ([OWN-206]), F05 overplayed with bad lip sync ([OWN-227]); and again on the round 5 cut ([OWN-258]).

**Before and after**

No picture: this was a question about the method. The speaking shots' before and after are in [OWN-205], [OWN-206],
[OWN-227] and [OWN-258].

**Caught by** the owner, as a question. The weakness of the route was never measured until `lipscore.py` was built in
round 7 (`case/13-automated-eval.md`).

**Lesson.** Choose an audio-driven lip-sync route before shooting any speaking shot, and show the owner one speaking
test early. Never ship a speaking shot as a still with a camera move.

### OWN-206 · P08's speech and lip sync are awkward {#own-206}

**Raised** [O119] point 6, 16 Dec 08:38 · **Shots** P08 (and P07, F05) · **Status** partly fixed (v19)

**The owner's words**

> “6. 李白说话的这个scene, the whole scene is awkward. It seems that we can't model lip sync to a high quality. 但是仙境D09那个scene李白的lip sync就很好，能看出来他在朗诵将进酒。所以理论上我们是可以做好lip sync的。” [O119]

The verdict on the v16 fix, on the round 5 cut (continued in [OWN-258]):

> “Visual flaw: The lipsync is still far from realistic” [O167]

<!-- media: id=own-206-p31 kind=owner-picture file=p31_d8bf6d904107.webp caption="The owner's screenshot of P08 +2.60 s (v14, frame 1646): a close-up of Li Bai grinning over a cup; subtitle 诸君，且听我一梦。" -->
*Media:* [the owner's picture p31](../../media/owner/p31_d8bf6d904107.webp) — The owner's screenshot of P08 +2.60 s (v14, frame 1646): a close-up of Li Bai grinning over a cup; subtitle 诸君，且听我一梦。 <!-- media-links -->

**What was wrong.** P08 was a local 2.5D pan with a LivePortrait face driven by the recorded line ([OWN-035]). D09,
the shot the owner praised (他在朗诵将进酒, "you can see him reciting 将进酒"), is not a speaking shot at all: its clip
prompt was a laughing toast, and Omni's own mouth movement read as recitation. So the good mouth came from the video
model making the movement itself.

**What was tried.**
1. Plan (16 Dec morning): Omni with a speech guide, then Sync Lipsync v2 ($3/min) or OmniHuman 1.5 ($0.16/s), as an
   A/B on P08. Sync Lipsync v2 refused audio sent as a data URI (HTTP 422), and the upload to fal's storage was refused
   (401: no key for that host).
2. v16: Seedance 2.5 reference-to-video with the line as `@Audio1`. Its mouth followed the model's own regenerated
   audio, 1–2 s late, so fal-ai/latentsync (which accepts data URIs) redrew the mouth. LatentSync opened the mouth
   during the silence in frames 0–2, so those frames were put back from the original take. Retimed from 25 to 24 fps
   and imported with a receipt. Mouth–loudness correlation, measured later: 0.21.
3. Round 7, after [O167]: Omni's own take, with Omni's reading converted to Li Bai's narration voice (chatterbox
   speech-to-speech): 0.236 on the clip, 0.239 on the cut ([OWN-258]).
4. F05 was restaged as voice-over, so it needs no lip sync ([OWN-227]).

**The fix.** v19's P08 is Omni take r7b with the converted voice; the line starts 2.40 s into the shot. Claude's
22:58 report: "P08 improved only a little and is still the weaker shot." There was no further lip-sync note, and the
owner's closing verdict was “The overall quality of the film looks pretty good now.” [O208]

**Before and after**

<!-- media: id=own-206 kind=clip-seq shot=P08 before="film v14" after="film v19" caption="P08 with its line: a panned still with a puppet mouth (v14) against Omni's take in Li Bai's converted voice (v19)" -->
*Media:* [clip](../../media/gen/own-206.mp4) · [still](../../media/gen/own-206.jpg) — P08 with its line: a panned still with a puppet mouth (v14) against Omni's take in Li Bai's converted voice (v19) <!-- media-links -->

**Caught by** the owner only. `studio/qc.py`'s `mouth` rule catches only a mouth that hardly moves, not poor sync, and
Gemini's lip-sync judgments were unreliable. `lipscore.py` now ranks takes by mouth–loudness correlation; a person
still signs off (`case/13-automated-eval.md`).

**Lesson.** Get mouth and voice from one generation pass where you can, and rank routes by a mouth–loudness score on
your own shots.

### OWN-212 · Score cue M5 suddenly cheerful {#own-212}

**Raised** [O119] point 12, 16 Dec 08:38 · **Shots** cue M5 under B08–B12 · **Status** fixed (v17 mix); not verified by the owner

**The owner's words**

> “12. ACE版本的score M5配的是个啥，跟图像不搭，怎么突然欢快起来了。” [O119]

**What was wrong.** M5 plays under the climb (B08–B12: the clogs, the stairs to the clouds, the sunrise over the sea,
the heavenly rooster; about 245–299 s in v14). Its brief in `film.py` was "joyful and lively… lively folk dance…
triumphant climax", G major, 96 bpm. The ACE-Step score followed its brief; the brief did not fit the scene.

**What was tried.**
1. Re-briefed for free as a slow ascent with wonder, 66 bpm. The local ACE-Step run failed (its model files were gone
   and the disk was full), and the free hosted copy hit its quota.
2. Moved to Lyria (lyria-3-pro takes `_s1`, lyria-3.5 takes `_s2`; pro was better). Gemini listened to each take: only
   3 of 23 passed the period check in the first retake round.
3. Round 2 prompts carried an EXCLUDE list of unwanted instruments, which primed them. Round 3 used plain keyword
   prompts; an unprimed listen still heard bowed instruments in M5.
4. Round 4, after the AST instrument gate was calibrated: a solo/duo prompt, dizi with guzheng and bells. Take
   `M5_s2` picked (`score/choices.json`).
- Cost: 24 Lyria takes cost $1.84 by v15; the journal puts all Lyria requests at $6.40 over 82 requests.

**The fix.** M5 is a period duo with bells over a slower, wondering ascent (v17 mix onward). AST on the music stem:
bowed classes about 0.01. The owner has not listened to it critically since; sound was parked.

**Before and after**

<!-- media: id=own-212 kind=clip-seq shot=B09 before="film v14" after="film v19" caption="Cue M5 under B09, the climb: the ACE-Step score variant of v14 that the owner watched (joyful folk dance) against M5_s2, dizi, guzheng and bells (v19)" -->
*Media:* [clip](../../media/gen/own-212.mp4) · [still](../../media/gen/own-212.jpg) — Cue M5 under B09, the climb: the ACE-Step score variant of v14 that the owner watched (joyful folk dance) against M5_s2, dizi, guzheng and bells (v19) <!-- media-links -->

**Caught by** the owner only. The AST gate (`ast_tag.py`) now catches wrong instruments, and Gemini's `music_check.py`
judges mood and fit against the cue's brief; but a wrong brief passes that check, so the brief must be written from the
scene and a person must listen (`case/13-automated-eval.md`).

**Lesson.** Write each cue's brief from the scene's emotion, then gate every take with an instrument classifier and a
listening pass.

### OWN-217 · Cue M7 under 洞天石扉，訇然中开 {#own-217}

**Raised** [O119] point 17, 16 Dec 08:38 · **Shots** cue M7 under C07–C10 (the gate is C09–C10) · **Status** fixed (v17 mix); not verified by the owner

**The owner's words**

> “17. M7这段音乐不好，在洞天石扉，訇然中开这里。” [O119]

The owner named the ACE-Step variant for point 12; the variant for this point is not stated.

**What was wrong.** M7 (132 bpm, war drums, suona), the storm cue (358–404 s in v14), ran on through the gate
opening, 洞天石扉，訇然中开 ("the stone door of the grotto heaven opens with a roar"), which wants awe, not
battle.

**What was tried.**
1. Claude split the cue (decisions.md): war drums for C07–C08 only, and a new cue, M7b, for C09–C10 (about
   376.5–404 s in the retake timeline, 29 s; gong swell, drum crescendo, bianzhong and sheng: "awe, not battle").
2. The first ACE take was replaced by Lyria; in round 4 M7b was rewritten as gong, tanggu, bianzhong and guqin.
3. Picks: M7 = `old/M7_s2.2`, an earlier take (one of only two takes an unprimed listen found clean); M7b =
   `M7b_s1`.
4. The split made a new fault: at 380 s M7, the loudest cue, was cut from full level in 1.5 s. The join now has a 3 s
   crossfade (M7 fades out over 3 s, M7b fades in over 2.5 s).
5. Round 7: the C09 → C10 cut lands on M7b's hit (12.75–13.0 s into C09).

**The fix.** A cue of its own for the gate, in period instruments, crossfaded from the storm (v17 mix), with the
picture cut on its hit (v19). Levels were measured in the mix logs; the owner has not heard it back.

**Before and after**

<!-- media: id=own-217 kind=clip-seq shot=C09 before="film v14" after="film v19" caption="C09 into C10, 洞天石扉，訇然中开: the storm's war drums run on (v14) against cue M7b, gong, bianzhong and guqin, with the cut on its hit (v19)" -->
*Media:* [clip](../../media/gen/own-217.mp4) · [still](../../media/gen/own-217.jpg) — C09 into C10, 洞天石扉，訇然中开: the storm's war drums run on (v14) against cue M7b, gong, bianzhong and guqin, with the cut on its hit (v19) <!-- media-links -->

**Caught by** the owner only, for the mood. The join fault that the split created was flagged by `mix_check.py`
(Gemini listening to the mix in 62 s pieces) and measured before it was fixed. The AST gate and Gemini's mood check now run on every take
(`case/13-automated-eval.md`).

**Lesson.** Give each turn in the story its own cue, and crossfade cue joins; a cue split adds a join that must be
checked.

### OWN-226 · M10 is too modern {#own-226}

**Raised** [O120] bullet 5, 16 Dec 08:47 · **Shots** cue M10 under F01–F07 · **Status** fixed (v17 mix); not verified by the owner

**The owner's words**

> “M10音乐配的不好。太现代了。” [O120]

**What was wrong.** Western ensemble writing under the farewell chapter. The brief named modern instruments, and the
listening checks later found bowed instruments (erhu or cello) in nearly every take of M5–M11.

**What was tried.**
1. Re-briefed: guqin and xiao, then pipa, zheng and dizi; "a free-spirited hermit, quietly defiant". Takes via Lyria.
2. Rewritten as a solo/duo keyword prompt; finally "pipa and guqin with paiban and frame drum". Gated by AST; take
   `M10_s2` picked.
3. The join into M11 under the closing poem card: M10 had been faded out and lost its own composed close, leaving a
   3 s hole at about −50 dB. A longer fade (still −49 dB) and starting M11 7 s later (7 s of M11's quiet opening alone,
   −42 to −47 dB) were both tried and dropped.

**The fix.** M10 in plucked period instruments, playing its own composed close (tail 9.5 s, 3 s fade) over M11's
opening; the deepest point of the join is now −35 dB for about 1 s (v17 mix). The owner has not heard it back.

**Before and after**

<!-- media: id=own-226 kind=clip-seq shot=F02 before="film v14" after="film v19" caption="Cue M10 under F02: Western ensemble writing (v14) against pipa and guqin with paiban and frame drum (v19)" -->
*Media:* [clip](../../media/gen/own-226.mp4) · [still](../../media/gen/own-226.jpg) — Cue M10 under F02: Western ensemble writing (v14) against pipa and guqin with paiban and frame drum (v19) <!-- media-links -->

**Caught by** the owner only. The AST gate now rejects takes whose bowed, orchestra, synth or piano classes pass their
thresholds (bowed 0.15, for example), on every take and on the final music stem (`case/13-automated-eval.md`).

**Lesson.** Ensemble prompts pull music models toward Western strings. Write solo or duo prompts with named period
instruments, and let a cue end on its own close rather than a fade.

### OWN-227 · F05 is too dramatic, and the lip sync again {#own-227}

**Raised** [O120] bullet 6, 16 Dec 08:47 · **Shots** F05 · **Status** fixed (v16, restaged as voice-over)

**The owner's words**

> “F05这个排垮了，又是lip sync的问题。可以考虑换个场景吧。李白张开手臂销魂的表情空中闻天鸡那里已经用过一次了，又来吗？不要这么drama好不好。feel free to反驳我，maybe李白就是这么销魂。。。” [O120]

<!-- media: id=own-227-p49 kind=owner-picture file=p49_2d8d13447f3f.webp caption="The owner's screenshot of F05 +3.76 s (v14, frame 14828): Li Bai laughing ecstatically, arms open above the clouds; subtitle 使我不得开心颜！" -->
*Media:* [the owner's picture p49](../../media/owner/p49_2d8d13447f3f.webp) — The owner's screenshot of F05 +3.76 s (v14, frame 14828): Li Bai laughing ecstatically, arms open above the clouds; subtitle 使我不得开心颜！ <!-- media-links -->

**What was wrong.** F05 carries the poem's last line, 安能摧眉折腰事权贵，使我不得开心颜 ("how could I bow and scrape
to the powerful, and lose my joy?"). It was a local 2.5D pan with a LivePortrait face ([OWN-035]), so the mouth did
not match the line, and its prompt asked for a "proud defiant radiant face … laughing" with arms open: the same rapture
as B12 (空中闻天鸡, hearing the heavenly rooster in mid-air). The owner invited pushback. Claude agreed in part: the
line is defiance, not rapture, and B12 should keep the film's one big gesture.

**What was tried.** Decided in the side chat the owner asked to record ([OWN-234]): 使我不得开心颜 is played as calm
resolve in voice-over, with no outstretched arms and no laughter. The bible's banned prompt words became "bright
lively eyes, proud defiant radiant face, laughing, grinning, beaming, triumphant, ecstatic".

**The fix.** v16: a new key frame and Omni clip, a voice-over medium close-up: lips closed, arms down, one slow breath
and one blink, the wind in his futou tails; the shot has no on-screen speech (`say=None`). The owner did not raise
F05 again.

**Before and after**

<!-- media: id=own-227 kind=clip-seq shot=F05 before="film v14" after="film v19" caption="F05 with its line: arms-open rapture and a puppet mouth (v14) against a calm close-up with the line in voice-over (v19)" -->
*Media:* [clip](../../media/gen/own-227.mp4) · [still](../../media/gen/own-227.jpg) — F05 with its line: arms-open rapture and a puppet mouth (v14) against a calm close-up with the line in voice-over (v19) <!-- media-links -->

**Caught by** the owner only. Audit 1, run after this note, found the "rapture pose" four times (reviewer r3), as
repetition. For lip sync, `lipscore.py` now scores any speaking shot; the better rule is not to put a mouth on screen
unless the shot needs it (`case/13-automated-eval.md`).

**Lesson.** If a shot doesn't need a mouth on screen, make it voice-over. Save the big gesture for one moment in the
film.

### OWN-230 · The music level jumps, and drops under the recitation {#own-230}

**Raised** [O120] bullet 9, 16 Dec 08:47 · **Shots** the mix, whole film · **Status** fixed (v17); not verified by the owner

**The owner's words**

> “总体来说音乐声音忽大忽小。朗诵的时候就忽然变小了。有办法更自然的解决这个问题吗？还是说就是应该这样的？” [O120]

**What was wrong.** v14 ducked the music hard under every line, about 13.7 dB, so it dropped each time the recitation
began and came back between lines.

**What was tried.**
1. 08:57: old and new mixes rendered side by side over 126–178 s to measure (`mix_old_126-178s.mp4`,
   `mix_new_126-178s.mp4`).
2. About 09:26, commit `d88f550`: a "ride-under" in `studio/mix.py` (MUSIC_RMS −30 dBFS, DUCK_MUSIC −4 dB; ride lead
   1.0 s, down 1.2 s, up 3.0 s, hold 4.5 s; a local voice margin). Median dip 13.7 → 7.9 dB, 90th percentile 16.0 →
   10.3 dB, median voice margin 7.3 → 8.0 dB; −16.1 LUFS; 337 tests. Claude's 00:03 commit list describes it as "the
   music sits under the recitation instead of dropping sharply". No owner verdict on the A/B is recorded.
3. 16:29: a 2 s lead before a 2 s fade-down, so a line's first word isn't half-ducked.
4. `duck_curves.py` then rebuilt the rides along the timeline. The ride bridged pauses only up to 4.5 s, but the pauses
   inside a recited passage run 4.5–8 s, so the score swelled back in each one: 45 returns to full level, the fastest
   at 8.7 dB/s. New settings: RIDE_LEAD 2.0, RIDE_DOWN 2.0, RIDE_UP 4.0, RIDE_HOLD 8.0 s, with the test
   `test_a_breath_between_lines_of_a_passage_is_held` (355 tests). After: 15 returns, all between passages, the
   fastest 4.7 dB/s; the ride under lines as deep as before (median −7.4 dB).
- Settled: decisions.md names commit `704be78` for the ride change, and Claude's 00:03 commit list puts `704be78` on
  the bell and door sounds. Both are right: `git show 704be78 -- studio/mix.py` holds RIDE_HOLD 4.5 → 8.0 (with the
  other three) alongside the new sounds; `d88f550` holds the first ride.

**The fix.** The music rides about 7 dB under the voice, holds through the breaths inside a passage, and moves slowly
(v17 onward; mixes −16.1 LUFS, peak −1.7 dBFS). Round 5's listening found "pumping" only at a passage's first line,
where the music goes 7 dB under by design. The owner has not reacted; sound was parked.

**Before and after**

<!-- media: id=own-230 kind=clip-seq shot=A05 before="film v14" after="film v19" caption="A05, inside the 126 to 178 s span used for the first A/B: the score drops hard under each line (v14) against a slow ride that holds through the pauses (v19)" -->
*Media:* [clip](../../media/gen/own-230.mp4) · [still](../../media/gen/own-230.jpg) — A05, inside the 126 to 178 s span used for the first A/B: the score drops hard under each line (v14) against a slow ride that holds through the pauses (v19) <!-- media-links -->

**Caught by** the owner only. `duck_curves.py` and `duck_stats.py` now count how often and how fast the music returns
to full level; suggested go: no return faster than about 5 dB/s, and holds across pauses shorter than 8 s. Loudness is
checked against the loudness bar (`case/13-automated-eval.md`, "Bars").

**Lesson.** Duck by passage, not by line: hold the dip through the breaths inside a passage, and move slowly.

### OWN-231 · Music too modern for the period {#own-231}

**Raised** [O120] bullet 10, 16 Dec 08:47 · **Shots** the whole score (M1–M11, M7b) and the sound effects · **Status** fixed (v17); not verified by the owner

**The owner's words**

> “配音的时候考虑一下时代问题。别用太现代的音乐？” [O120]

**What was wrong.** The brief had asked from the start for "traditional Chinese orchestral scoring" [O001], and the cue
briefs named erhu, yangqin and suona plus "orchestra, choir, epic film score". Lyria turned "ensemble" prompts into
Western strings, and an EXCLUDE sentence that named the erhu primed it. The listening tools were weak too: Gemini
"says 'erhu' on plucked music and calls sheng 'cello'/'synth'", and CLAP labelled nearly everything "erhu solo". The
effects read as modern (the bells and the chime were recordings of a small gong, a singing bowl and a small chime;
the gate boom was synthesised): AST heard the stone chime as "Ding / Bicycle bell" (.40–.59), the bronze
bell as "Ding / Clang / Doorbell" (.61–.87), the temple bell as "Tuning fork / Sine wave" (.48) and the gate boom as
"Bang / Explosion" (.31/.16). The synthesised ambience beds sounded "like a spaceship interior".

**What was tried.**
1. Briefs rewritten for Tang instruments only, ending "ancient Chinese music, Tang dynasty, acoustic traditional
   instruments, pentatonic, instrumental"; each take listened to by Gemini, which rejected most takes in the first
   round.
2. The EXCLUDE lists (round 2) made things worse; plain keyword prompts (round 3) still let bowed instruments through.
3. The AST AudioSet classifier (`MIT/ast-finetuned-audioset-10-10-0.4593`, 10 s windows, 5 s hop) calibrated on 61
   labelled recordings of real instruments: plucked guqin, guzheng, pipa and konghou score about 0.01 on bowed classes;
   erhu 0.2–0.7. It became the instrument gate; Gemini judges mood only.
4. Every cue re-scored as solo or duo prompts with named period instruments, then gated by AST, then judged for mood.

**The fix.**
- Score: on the whole music stem, piano peaks at .153, choir .001, synth .006, bowed .155 in one window at 195 s. That
  window is in M4; a fine scan found bowed .141 with Harp/Pizzicato on top, and the spectrogram shows plucked notes, a
  guqin slide and pipa tremolo, so M4 was accepted. D06's tiger zither pluck is synthesised (noted, kept).
- Effects (commit `704be78`): a CC0 bronze funeral bell, pitched down (Church bell .66–.78), and a heavy wooden door for
  the gate replace the small-gong and singing-bowl recordings and the synthesised gate boom; the stone chimes were dropped (no CC0 recording in FSD50K). The ambience
  beds were replaced with CC0 field recordings from FSD50K.
- v17 onward. No owner reaction: sound was parked, and the round 7 sound list (OWN-257) is still waiting.

**Before and after**

<!-- media: id=own-231 kind=clip-seq shot=P01 before="film v14" after="film v19" caption="P01, the opening: the v14 score against v19's re-scored cue M1 and the recorded bronze temple bell at about +4.5 s" -->
*Media:* [clip](../../media/gen/own-231.mp4) · [still](../../media/gen/own-231.jpg) — P01, the opening: the v14 score against v19's re-scored cue M1 and the recorded bronze temple bell at about +4.5 s <!-- media-links -->

**Caught by** the owner only. The AST gate now runs on every music take and on the final music stem, and every library
effect gets an AST label check against its intended class (`case/13-automated-eval.md`).

**Lesson.** Gate music and effects with an audio classifier for anachronisms before anyone listens, and never name an
unwanted instrument in a prompt.

### OWN-258 · Lip sync still far from realistic; compare Omni, Seedance and OmniHuman {#own-258}

**Raised** [O167] 16 Dec 19:23; [O168] 19:26; [O169] 19:27; [O200] 20:46; [O201] 21:09 · **Shots** P07 (the friend), P08 (Li Bai) · **Status** P07 fixed; P08 partly fixed (v19)

**The owner's words**

> “Visual flaw: The lipsync is still far from realistic” [O167]

> “How did we currently handle lip sync?
>
> Here's the research I did - we should be able to do way better than current:” [O168]

> “It seems that OmniHuman from ElevenLabs is worth a try. We can have 3 versions: Gemini Omni 1.2 Flash, Seedance 2.5, OmniHuman.” [O169]

> “What have we done to fix lipsync issues?” [O200]

> “Our actor reads about 30% slower than Omni did --> Why don't we just use Omni to narrate, and then feed the sound into Omni again to get lipsync, then that will take care of the pace out of sync issue?” [O201]

<!-- media: id=own-258-p66 kind=owner-picture file=p66_e4db090f9f3c.png caption="The owner's research (1/3): is Gemini Omni 1.2 Flash or Seedance 2.5 capable of realistic lip sync? Seedance better for custom audio at about $0.23–0.47/s; Omni about $0.07/s" -->
*Media:* [the owner's picture p66](../../media/owner/p66_e4db090f9f3c.png) — The owner's research (1/3): is Gemini Omni 1.2 Flash or Seedance 2.5 capable of realistic lip sync? Seedance better for custom audio at about $0.23–0.47/s; Omni about $0.07/s <!-- media-links -->
<!-- media: id=own-258-p67 kind=owner-picture file=p67_8927c06c390c.png caption="The owner's research (2/3): other state-of-the-art choices: Kling 4.0, Wan 3.0, MiniMax H3, OmniHuman 1.5 (also in ElevenLabs), InfiniteTalk" -->
*Media:* [the owner's picture p67](../../media/owner/p67_8927c06c390c.png) — The owner's research (2/3): other state-of-the-art choices: Kling 4.0, Wan 3.0, MiniMax H3, OmniHuman 1.5 (also in ElevenLabs), InfiniteTalk <!-- media-links -->
<!-- media: id=own-258-p68 kind=owner-picture file=p68_2d87346396c1.png caption="The owner's research (3/3): video-to-video dubbing (Sync-3 / Lipsync-2-Pro, LatentSync 1.6) and a quick selection matrix" -->
*Media:* [the owner's picture p68](../../media/owner/p68_2d87346396c1.png) — The owner's research (3/3): video-to-video dubbing (Sync-3 / Lipsync-2-Pro, LatentSync 1.6) and a quick selection matrix <!-- media-links -->

**What was wrong.** Until round 6, both speaking shots were Seedance 2.5 reference-to-video with the line as a timed
audio guide (`@Audio1`), then LatentSync on fal ([OWN-205], [OWN-206]). Measured with `lipscore.py` (mouth opening from
LivePortrait landmarks, correlated with 150–3500 Hz loudness at the best lag within ±6 frames; the second figure is
mouth movement in silence relative to speech, lower is better): P07 0.21 (1.18), P08 0.21 (0.45). Reviewer g1 also
found that P07's friend kept mouthing for 1 s after his line.

**What was tried.**
1. The owner's three-way comparison [O169], plus a sync-3 pass (`lipcmp.py`, see 14 "Helper scripts"; receipts in
   `lipcmp/receipts.json`; about $8.5: Omni 3 clips $2.36, sync-3 2 × about $1.4, OmniHuman 21.1 s $3.37). sync and
   OmniHuman refuse audio sent as a data URI (HTTP 422), so files were hosted through fal's ffmpeg-api.

   | Route | P07 corr (silence) | P08 corr (silence) | Notes |
   |---|---|---|---|
   | Seedance + LatentSync (as made) | 0.21 (1.18) | 0.21 (0.45) | |
   | Seedance + sync-3 | 0.09 (1.00) | 0.21 (0.97) | |
   | OmniHuman 1.5 | 0.11 (0.86) | −0.06 (0.15) | a box mask on the friend in P07; in P08 a pink blur enters from 6 s and he never lifts his eyes |
   | Gemini Omni 1.2 Flash | 0.27 (0.31), take b | 0.41 (0.01) | take a burned Chinese subtitles into the picture; retaken with "No subtitles, no captions and no on-screen text of any kind" |

   Omni won, by measure and by eye, and Gemini heard every word in a natural voice. Its catch: it speaks the line in
   its own voice, 30–50% faster than the actor.
2. New Omni takes r7a and r7b, prompted to the actors' recorded pacing (`lipomni.py`; 4 × about $0.76 = $3.06).
   - P07: the friend speaks only in this shot, so his voice needs no continuity; Omni's own voice is used.
   - P08 must keep Li Bai's narration voice, heard all through the film. First the recorded line was re-timed phrase by
     phrase onto Omni's mouth (`lipfit.py`: phrase segmentation, MFCC DTW, rubberband time-stretch, tempo 1.07–1.25).
     Timing landed within 30–50 ms per syllable, but the score was only 0.146–0.148 and Gemini heard "主君" instead of
     诸君.
3. The owner's idea [O201]: Omni takes no audio input, so a second pass isn't possible. The same aim was reached in one
   step: fal-ai/chatterbox speech-to-speech converted Omni's own P08 reading into the narration voice (about $0.001).
   Timing stayed within 20 ms of Omni's; the transcript reads 诸君，且听我一梦; timbre distance 38.7, against 36–40 for
   the actor's own readings and 64 for Omni's voice. The re-timed line is kept as
   `voice/parts/old/libai_intro.r7fit.wav`.
4. The mend put back the frame Omni drops each second, which slows a clip by 25/24. Both lines were slowed by
   the same 25/24 (`mendline.py`, rubberband) and their onsets moved: P07 1.583 → 1.625 s, P08 2.2083 → 2.2917 s.
   P07 grew 0.17 s; P08 was cut by 0.2 s (to 8.8 s) to keep cue M1's length. LatentSync is no longer used. The fal
   budget in `production.json` was raised from 250 to 400 for this work.

**The fix.** v19: both shots are Omni takes. P07 speaks in Omni's own voice; P08 in Li Bai's voice converted from
Omni's reading. Clip scores: P07 0.465 at its native lag, P08 0.236. On the cut: P07 0.463 at −3 frames, P08 0.239 at
−8 frames, which is P08's native lag, matching Omni's own voice. Line onsets: P07 1.69 s, P08 2.40 s into the shot.
720p previews of P06–P08 were sent at 22:48 (`round7_P06-P08_pavilion.mp4`, 28.96 s). P08's 2.5 s line is too short
for the number to rank takes, and it stays "the weaker shot". No further lip-sync note; then “The overall quality of
the film looks pretty good now.” [O208]

**Before and after**

<!-- media: id=own-258-p07 kind=clip-seq shot=P07 before="film v17" after="film v19" caption="P07, the friend's line: Seedance with LatentSync, score 0.21 (v17) against Omni in its own voice, 0.465 (v19)" -->
*Media:* [clip](../../media/gen/own-258-p07.mp4) · [still](../../media/gen/own-258-p07.jpg) — P07, the friend's line: Seedance with LatentSync, score 0.21 (v17) against Omni in its own voice, 0.465 (v19) <!-- media-links -->
<!-- media: id=own-258-p08 kind=clip-seq shot=P08 before="film v17" after="film v19" caption="P08, 诸君，且听我一梦: Seedance with LatentSync, 0.21 (v17) against Omni with the line converted to Li Bai's voice, 0.236 (v19)" -->
*Media:* [clip](../../media/gen/own-258-p08.mp4) · [still](../../media/gen/own-258-p08.jpg) — P08, 诸君，且听我一梦: Seedance with LatentSync, 0.21 (v17) against Omni with the line converted to Li Bai's voice, 0.236 (v19) <!-- media-links -->

**Caught by** the owner. `lipscore.py`, built during this comparison, now ranks routes and takes; the lip-sync bar
(lag against the take's native lag, then correlation and silence movement) and its limits are in
`case/09-lipsync-and-dialogue.md`, "Checks". `ears.py` (Gemini watching with sound) is not reliable for lip sync: it gave
10/10 to everything, and A/B results flipped when the order was swapped. A person signs off (`case/13-automated-eval.md`).

**Lesson.** Choose the lip-sync route by a mouth–loudness score on your own shots, and get voice and mouth from the
same pass; if the voice must change, convert it afterwards and keep the timing.
