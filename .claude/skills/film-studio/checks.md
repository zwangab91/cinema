# Checks: judging a film before the owner sees it

> **Playbook, part 2.** Read this whole file before the first key frame. It says what to check at each stage, how to
> measure it, what passes, and how to set the pass lines for a new film. It is general; Tianmu's numbers, scores and
> misses are in `case/13-automated-eval.md` (its "Bars" table and "Gap analysis"), and the scripts are in the
> repository's `eval_utils/` (its `README.md` says how to run each one).

## Principles

These come from what Tianmu's checks missed and the owner then caught (`case/13-automated-eval.md`, "Gap analysis").

1. **Check before the owner sees anything.** Tianmu's first film had no clip checks, and the owner's first review held
   31 notes [O119] [O120]. A note from the owner should find what the checks could not judge (taste), not what a
   script or a reviewer could have found.
2. **Measures point; frames decide.** Scripts and model judges (Gemini watching or listening) give hints. A reviewer
   confirms or dismisses each one with frames, or a measurement settles a sound claim, before money is spent. Most of
   Gemini's claims about Tianmu's sound were false.
3. **A check answers only the question it asks.** "Is the lead's face right?" cannot see a second man with the lead's
   face. A reviewer checking the prompt accepts a pose the prompt wrongly asked for. Ask each question on its own.
4. **Nothing passes silently.** A face too small to measure goes to an eye review. A low score keeps the take out of the
   cut until a reviewer passes it in writing. The studio has no hold state: a take that arrives replaces the shot's clip
   at once, and the next `studio.edit` uses it. So don't cut while a verdict is open, or put the earlier take back by
   restoring the request as it was (its `takes` number, prompt or route in `production.json`); the next
   `studio.produce run` then puts the old file back at no cost (`reference/14-pipeline-architecture.md`,
   "`production.json`"). A threshold that only writes a note is not a check.
5. **Compare with the approved take, not only with the prompt.** Several of the owner's notes were regressions:
   a look, a scale or a face that had been right and was changed [O131] [O187] [O199] (one of the eight causes of
   misses in `case/13-automated-eval.md`, "Why the misses happened").
6. **Ask about taste and realism by name.** Fake-looking extras, a subject pasted onto the background, wooden
   figures, cartoon moves, oversaturation. Reviewers rate defects; they rate "looks fake" only when asked, and they
   under-rate it. Treat "looks fake" as major.
7. **A fix counts when it is in the cut the owner watches.** Each new cut needs its own audit; one fault the owner found
   in Tianmu (E01's replay [O182]) had been caught on the clips, but the cut did not have the fix yet.
8. **Set the pass lines on your own film.** Tianmu's numbers were mostly set after the film, from its own clips, and
   most were never enforced while it was made. Start from them, then re-set each line from your film's first approved
   work ("Setting the lines on a new film", below).

## When each check runs

| Stage | Checks, in order | Who decides |
|---|---|---|
| Reference sheet | Identity against the likeness; the bible's look | The agent picks; the owner sees the sheet and can overrule |
| Each key frame (before any clip is paid for) | Lead identity; lookalikes; look against the approved take; the shot's checklist (period, props, anatomy, what the line says, one sun); taste and realism | A key-frame reviewer: pass, minor or retake. The owner sees the contact sheet before clips; unless they asked to approve frames first, the clips don't wait for their reply |
| Each clip, as it lands | Signal faults; frozen picture; dropped frames; softness; identity over the used span; model-judge hints; then the eye reviewer | The eye reviewer: use, trim (with the last usable frame) or retake |
| Each speaking shot | Lip sync against the take's own lag; what is said; burned-in text; identity | The eye decides; the owner signs off in the cut |
| Each sound element | Recitation; score instruments; effects; then mix rides, cue joins and loudness | Measurements decide; model listening only points |
| Each cut the owner might see | Every-frame audit by reviewer subagents with machine flags; continuity across joins; identity and look per shot against the last approved cut; lip sync on the cut | You verify each blocker and major with frames, then fix; the pass bar below |

## The checks

Status says how far Tianmu tested each check: **used** (run while the film was made), **after** (scripted or set after
the film; never enforced on it; a "used" row can still say its line was set after), **eye** (no script; a reviewer judges it), **new** (script written in round 11, checked
on Tianmu's files only). Script names are in `eval_utils/` unless a `studio/` path is given.

### The picture: key frames and every shot

| Check | What goes wrong | How to measure | Passes when | Status |
|---|---|---|---|---|
| Lead identity | The lead's face drifts from the sheet: age, beard, face shape, a stranger | `idstill.py` (a still) and `idscan.py` (a clip's used span): the best SFace cosine against every sheet of the lead | Above your film's line; between the review line and the pass line, a reviewer compares with the sheet and passes it in writing; below the review line, retake | used (round 7, `idstill.py`); the line was set after, and several shots shipped under it after an eye check |
| Faces too small to score | The scan skips faces under about 70 px, so a wrong face passes unseen | `idscan.py` reports the skip | Every shot with the lead and no measurable face goes to an eye review | after (the owner caught two such shots) |
| Lookalikes | Someone else in the frame has the lead's face | `lookalikes.py`: SFace of every non-lead face against the lead's sheets | Clearly below the lead's own scores; any close score goes to an eye review, not a fixed line (on Tianmu, SFace's same-person line of 0.36 would have stopped two faces that passed by eye: P07's friend at 0.41, D04 at 0.39). Describe the other person by who they are, not by "unlike him" | new; Tianmu's cases were caught by eye, one of them by the owner [O127] |
| Look against the approved take | A prompt change elsewhere shifts colour, light or scale of shots that were right | `look_regression.py`: mean and 95th-percentile saturation and mean luminance against the last approved take | A large change no note asked for goes back to the approved look; a change a note asked for goes to the owner side by side | new; Tianmu's one data point: the owner rejected a rise of about 80% |
| Scene colour | Shots of one scene do not match in light and colour, so the cut jumps | `grade_match.py` measures each shot against its neighbours and writes a shot grade (applied in the edit; the frame is left alone) | No visible jump at a cut inside a scene; then the look against the approved take, which `grade_match.py` does not check | used (rounds 6 and 7) |
| Period and place | Later dynasties' dress, glass, signs, modern objects; a costume drama's look | The bible and the research verdicts, read against the frame | Every visible item matches the bible | eye |
| The line in context | A named place appears too late or a literal illustration breaks the action | Mark the visual information needed at each entrance and any deliberate lead or delay | The sequence establishes each required subject in time and intentional overlaps make sense at speed | eye |
| Body and anatomy | A pose that fights the mood, an awkward arm, extra fingers, a broken prop | Reviewer question: "does the body fit the mood in the bible?" | The pose fits the act's mood and the body is whole | eye |
| Sky and text | Two suns or moons; burned-in writing or subtitles | Reviewer question; ask the model for "exactly one" sun, and never ask it to draw writing | One sun or moon at most; no text | eye |
| Taste and realism | Extras that look generated, a figure pasted on the background, fake rain, figures frozen like wood, oversaturation | Reviewer questions, asked every time; per-region motion has no script yet | No reviewer finds any of these; "looks fake" counts as major | eye |

### Motion: every clip

| Check | What goes wrong | How to measure | Passes when | Status |
|---|---|---|---|---|
| Signal faults | Hidden cuts, dissolves and replays of the previous shot inside a clip; jumps, flicker, held frames | `studio/qc.py` over the clip and the whole film; contact sheets of every frame used (`clipsheets.py`) | No cut, dissolve or replay inside the frames the film uses; the other kinds are hints for the reviewer | used. Its blind spots: slow fades and dissolves, a whip pan, a snap at a clip's first frame; and it reads a clip from its first frame, ignoring the film's trim (`clip_in`), so the end of a trimmed clip goes unchecked (on Tianmu's C10, the last 2.1 s). The reviewer still looks, and the sheets cover every frame used |
| Frozen picture | The clip barely moves, or moves only at the start | `motion_check.py` | No line was set; low values go to the eye. A camera move hides a still subject | used (round 2 gate); no line was set |
| Dropped frames | Video models often drop one frame in 25, which shows as a once-a-second stutter (Tianmu: 14 clips; some retakes had none) | `judder.py` finds it; `studio/mend.py` puts the frame back; `mend_verify.py` checks the mend | No doubled or half steps left. Re-time everything inside the clip after a mend | used |
| Softness | The clip keeps much less detail than its key frame | `detail_scan.py`: detail of clip frames against the key frame | Above your line after a look at a crop; else restore (`studio/restore.py`), re-measure, and re-check the face | used (round 7: the 13 Seedance clips under 0.8 were restored; Omni clips under it were left) |
| Identity over the clip | The face changes as the head turns | `idscan.py` on the used span | As for key frames, on the median and the lowest frame | used (round 7, `idscan.py`; C01's take 1 rejected at 0.34); the line was set after |
| Model judge | — | Gemini watching the clip with the shot's checklist, at 6 fps or more and full width (`clipcheck.py`) | Never decides; each claim goes to the reviewer | used, mostly false alarms at 1 fps |
| The verdict | — | An eye reviewer with a fixed brief, looking at every frame of the used span | `use`, or `trim` with a last usable frame past the shot's length | used; the only check that decides |

### Speaking shots

| Check | What goes wrong | How to measure | Passes when | Status |
|---|---|---|---|---|
| Lip sync | The mouth is late, early, or moves in the pauses | `lipscore.py` (mouth opening against loudness), `lipcurve.py` for the full lag curve; on the clip and again on the cut, with the dry line or the voice stem, never the mixed sound | The lag is within a frame of the take's own lag with the model's voice; on a long line the correlation and the stillness in pauses look like a natural take; then the eye decides, and the owner signs off | used on two shots; the score cannot rank takes on a short line, and loudness is not mouth shape |
| What is said | A wrong or missing word after a voice conversion | A transcript of the line (Whisper) | Every word | used |
| The picture | Burned-in subtitles, a blurred mouth, a fixed gaze, listeners mouthing | Every frame at full size | None of these | eye |

### Sound

| Check | What goes wrong | How to measure | Passes when | Status |
|---|---|---|---|---|
| Recitation | A misread or wrong character | `studio/voicecheck.py`: Whisper, compared syllable by syllable in pinyin; `pinyin_check.py` adds tones | No wrong syllable; a per-film list of special readings. Toneless pinyin cannot hear a wrong tone or a homophone | used |
| Tone of a key syllable | A polyphone or archaic reading in the wrong tone (天台 tāi heard as tái) | `eval_utils.tone_pitch`: the pyin pitch contour of the syllable and a guess at its tone; `--readings notes/readings.json` checks the film's whole list | The contour fits the reading, confirmed by ear. A hint: on one real line it guessed a 4th tone (四) as level | new (round 12); Tianmu measured inline |
| Score instruments | Instruments of the wrong era (piano, strings, synth) | `ast_tag.py`: AST over 10 s windows (`ast_fine.py` steps through a stretch in small windows) | Every forbidden class under its threshold; then judge mood | used; calibrated on real instruments |
| Sound effects | A bell that sounds like a doorbell, a gate like an explosion | `ast_events.py` on the effects stem; onsets on the stem with `eval_utils.onsets --sfx` (new in round 12; Tianmu measured inline) | The top label is in the intended family and the sound lands on the event's frame | used |
| Mix rides | The music pumps under the voice | `duck_curves.py`, `duck_stats.py` | Slow returns to full level; held down through short pauses | used |
| Cue joins | A cue cut off at full level, or an unintended hole | The music stem's level across every join; `pump.py` finds dips just before a line, holes under −45 dBFS for 1.5 s or more and jumps over 12 dB | No cut from full level; no hole unless intended | used |
| Loudness | Too quiet or clipped for the platform | `studio/mix.py` (`lufs()`) | −16 LUFS ±1 integrated, true peak at or below −1 dBFS (a common target for online video, and Tianmu's) | used |
| Model listening | — | `mix_check.py`, `music_check.py`, `stem_check.py`, `take_ears.py`, `cue_ears.py`, `tone_check.py` (a suspect syllable's tone); all ask Gemini through `ears.py` | Hints only: measure every claim before you fix it | used; most claims false |

### The whole cut

| Check | How | Passes when | Status |
|---|---|---|---|
| Every-frame audit | One reviewer subagent per about 8 shots plus one for continuity, on 8×6 contact sheets of every frame, with machine flags as hints (`frames.py`, `flags.py`, `lineup.py`, `audio.py`; `shots.py` and `sheets.sh` make the inputs). Give each reviewer the last round's issues and the film's list of what is known and decided | You have checked every blocker and major yourself with frames | used three times on Tianmu |
| Continuity | The continuity reviewer, against the bible: the same place, props, dress, light and screen direction across each scene; no replay of a shot's end at the next shot's head | No break the story does not intend | used |
| Before the owner watches | — | The latest audit of this exact cut has no blocker; every major is fixed or shown to the owner with stills; the cut is saved and verified | Tianmu once showed a cut with 11 majors open |
| To end a goal loop | — | An audit with no blocker and no major and the owner's sign-off, or the owner pauses the loop. Minors never reach zero | the owner paused Tianmu's loop [O188] |

## Revisions to a finished cut

Use [the V29 examples](case/21-recut.md) to select tests for the problem at hand. Keep the
baseline and the result with the evidence for each affected edition.

| Check | Evidence | Pass condition |
|---|---|---|
| Scope | Parent digest, time base, changed intervals, protected streams and mapping after duration changes | All differences outside the agreed edit have been explained or corrected |
| Edit | Moving context from `studio.continuity`, plus the source head and tail | One continuous gesture, or a deliberate break. No hidden dissolve, repeated motion or switch in expression |
| Actor and space | Matching profiles, a turn, full body, contact points, fixed architecture and distant figures | Identity and scale remain credible in motion. Moving mist leaves the terrain stable |
| Speech and effects | First phoneme, caption frame, visual arrival, effect onset and decay. Check `studio.voice_sync` results by ear | No unintended early reveal, trailing picture or clipped breath. Deliberate offsets are recorded |
| Text | Compare the ordered poem with visible text, optional tracks and study pages | Each edition uses the requested languages, remains readable across backgrounds and survives a seek |
| Master | Check PCM with `studio.printmaster`, measure the encode, play all editions | Stems sum to the intended master. Timing, peak, loudness, first frame and tail are verified |
| Recovery | Match render digests, two archive versions, origin, round and build commit | Both download checks pass. Identify whether retrieval, replay or a full rebuild was actually tested |

## Setting the lines on a new film

A pass line is only as good as the film it was set on. Tianmu's lines came from its own lead, its own models and its
own light. For a new film:

1. **Score what you already trust.** Run each scored check on the reference sheet, the first key frames and clips you
   and the reviewer have passed by eye, and any you rejected.
2. **Put the line between them,** with a review band around it where the eye decides. Write the line, the scores it
   came from and the reason in `notes/decisions.md`.
3. **Re-set it when the lead, the model or the look changes.** Scores from different models, sheets or references are
   not comparable; Tianmu's two identity references (its sheets, and the mean face of its best shots) gave different
   numbers for the same shots.
4. **Treat a line as a hint until it has stopped a real fault.** Say in the round log which lines are tested.

Tianmu's lines and the scores behind them, check by check, are in `case/13-automated-eval.md`, "Bars"; the lip-sync
line is in `case/09-lipsync-and-dialogue.md`, "Checks".

## Reviewers

Reviewer subagents do most of the judging. Write each brief once and reuse it, so verdicts compare across rounds:

- **Key frames** (Tianmu's Template A): the checklist above, the bible, the sheet; verdict pass, minor or retake.
- **Clips** (Template B): every frame of the used span; verdict use, trim or retake, with the last usable frame and a
  severity.
- **The full cut** (Template C): contact sheets per shot group, the flags, the transcripts, last round's issues, and
  a "known and decided" list so reviewers spend their time on what is new.

Every brief asks the taste and realism questions by name and asks for evidence as frame numbers. The three templates,
ready to copy, are in `case/13-automated-eval.md`, "Brief templates".

## What the owner decides

The checks inform the owner; they do not replace them.

- Taste: the mood of a pose, the scale of a dream scene, colour and look, "does it look like him", the realism of
  extras.
- Any change to a shot they approved: show before and after.
- Lip sync: the person signs off; scores only rank takes.
- After each audit, report blockers and major issues with evidence. Confirm that any paid retake
  falls within current authorization.
- When the bible and the owner's earlier notes disagree, the owner wins; when old checks and the bible disagree, the
  bible wins.
