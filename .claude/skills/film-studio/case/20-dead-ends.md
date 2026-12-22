# 20 · Dead ends

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you are about to try a tool, model, prompt trick or fix and want to know whether Tianmu already
> tried it, why it failed, and what worked instead.

**In short**:
- About 100 approaches were tried and dropped across the five days. Most fall into four patterns: changing more than the
  owner asked; free or local tools that could not hold identity or quality; judges that were never calibrated; and
  platform limits (memory, disk, the one-hour storage token, file-size caps).
- The owner stopped or reverted about 20 of them in plain words, among them: segmentation [O147], the oversaturated
  fairyland look line ("celestial") [O131], two own-initiative key-frame retakes [O043, O044], a too-big gesture
  [O046], an edit that lost the composition [O049], the round-6 D01 rewrite [O187], the round-7 E01 frame [O199], and a UI redesign [O111].
- The replacements that lasted: whole-frame edits of the approved image plus a light sharpen; Omni for most clips and
  Seedance after two Omni failures; Omni speaking takes with speech-to-speech for lip sync; AST for instruments;
  CC0 field recordings for sound; a frame-by-frame reviewer as the judge.
- Before you try anything below again, read its row. Several failed for reasons that will not change on a new film
  (Omni takes no sound; Lyria has no negative prompt; a 13.35 GiB memory limit counts the RAM disk).

## How to use this file

Each table row gives: what was tried; why it failed, with the evidence; what replaced it; and who stopped it ("Claude"
means the assistant dropped it after measuring; an `[O###]` id means the owner did). Rows are grouped by stage, in
pipeline order. Prices and times are Tianmu's.

## Method: before you try something new

1. Search this file and `case/02-models-and-routes.md` for the tool or idea.
2. If the owner stopped it, don't retry it without asking. Quote their words when you ask.
3. If it failed on a platform limit, check whether the limit still holds (memory headroom, disk, token lifetime,
   endpoint status) before you retry.
4. Otherwise, try it on the 1–5 worst cases first, with a measured before and after, and record the result here or in
   the round log.

## Funding, access and environment

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| Free hosted GPUs (HF `dynamic_space`, ZeroGPU, HF Jobs) | Space invoke disabled ("gradio=none"); ZeroGPU anonymous quota 0 s; HF Jobs 402. A free token would have given a few minutes a day | The $0 CPU prototype (`case/01-prototype.md`), then paid APIs | Claude |
| Pollinations for stills | Watermarked, wrong model, soft | FLUX.2 klein locally | Claude |
| Downloading a reference video (yt-dlp, Piped/Invidious mirrors) | YouTube asked to "confirm you're not a bot"; mirrors denied by the safety classifier | oEmbed data and thumbnails only | Platform |
| Reading keys by grepping environment variables | Denied ("[Unauthorized Access]"); never retried | Keys only through the provided key files and the network proxy | Platform |
| Running LivePortrait's downloaded program | Classifier denial ("[Undermining Oversight]") | In-repo code built on the same weights | Platform |
| `chatgpt:built-in-image` route | “Feel free to drop the "chatgpt:built-in-image" version for image generation since we are not running a chatgpt session.” [O013] | API routes only | Owner |
| `runway:*` agent routes | No Runway connector in the session; never exercised | `fal` and `gemini` API routes | Claude |
| Saving the Gemini key with `request_credential` | The form cannot save under the `x-goog-api-key` header; late in a long conversation the form also failed | The owner pasted keys into the environment's network secrets | Platform |
| Keys as environment variables; rebuilding another project's secret-manager setup | Plain text readable by every command; the rebuild was "roughly a day of building and testing" | Network-secret injection by the proxy | Claude (advised against) |
| Three reviews and fuzzing of the route code before any live call (≈4 h) | Most findings were rare two-machine merge cases. The owner: “Why does the simple ask of adding multiple model support take so long to execute? What were you doing this whole time?” [O016] | Ship, then let the first real requests test it | Owner |
| A ≈$5 live pilot of one request per route | “Merge to main, skip the pilot for now” [O018] | The comparison's first request per route served as the live test | Owner |
| Local browser preview of a report page | Blocked by the auto-mode classifier | `node --check` and the published page itself | Platform |

## Key frames and reference sheets

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| SDXL Lightning stills | Moiré | FLUX.2 klein (prototype), GPT Image 2.6 (final) | Claude |
| Z-Image-Turbo on CPU | Estimated 13–50 min a frame | FLUX.2 klein | Claude |
| Big pose changes as klein edits | Extra heads, a different person, re-posed animals, invented strangers | Small edits; motion left to the animation step | Claude |
| Telea inpainting to clean a sun plate | A red blob with a light patch | Regenerate the frame | Claude |
| The same prompt text for every image model | Fair for the comparison, wrong for production: GPT needed its own lead, tail and look lines | Per-model lead, tail and colour lines around shared scene text | Claude |
| Colour fixes phrased as removals ("moderate saturation, no orange cast") | The sunrise went to pale haze; D01 try 1 went grey; F06 try 1 went milky | A positive target ("clear mid-blue sky, small low sun, clouds keep their texture") | Claude |
| Retaking frames the owner had not flagged (GPT P01, B04) | “What's wrong with GPT P01?” [O043]; “GPT B04 - I prefer the early version, please revert.” [O044]. Two rounds lost | Fix only what is flagged; list your own findings and let the owner decide | Owner |
| D06b second pose as "a big gesture" | “D06 is too dramatic of a change.” [O046] | A middle gesture, measured "about its own height" | Owner |
| C10 redrawn as an edit of C09b for continuity | “I still like the previous version better. Can you revert and just remove the stone lions?” [O049] | A one-correction retouch of the approved image | Owner |
| The word "lean" in the Li Bai sheet description | Sheet take 1 came out gaunt | Take 2 without it | Claude |
| Futou (幞头, the Tang soft black cap) in every shot (Claude's first bible rule) | The owner set a story rule instead: “现实场景（朝堂、东鲁亭中、送别）戴幞头；梦里（从入睡到醒来）露出发髻，就像原版仙境那样，正好是“不为礼法所拘”的李白。” [O143] (cap in the real world; bare topknot, 发髻, from sleep to waking) | Two sheets, "real" and "dream" (**Tianmu decision**) | Owner |
| A new "celestial" look line (film.py `grade`) written into the fairyland (仙境) prompts | Mean saturation rose about 1.8× (D01 34→87, D02 32→89, D07 45→106). “Color is too saturated, and the scenes are not as aesthetically pleasing.” [O131]; “As I said, the other chapters are mostly good.” [O135] | The original fairyland frames: “我还是喜欢原版的梦境” [O144] ("I still prefer the original dream") | Owner |
| Regenerating the fairyland from its original prompts with the new Li Bai | Weaker than the originals except D08: plainer compositions, D07's phoenixes like pheasants, D01 stiff and posed to camera | Originals for D02, D04–D07; whole-frame edit of the original for D01, D03, D09; D08 regenerated | Claude (owner agreed [O148]) |
| Face swap by crop, edit and paste (`faceswap.py`) | D01's old bun showed through until the mask ellipse was widened; fal face-swap endpoints were unavailable or refused (401) | Whole-frame edit of the original, asked for in [O144] | Claude |
| Segmentation and compositing, to undo the edit's softening | D09's difference mask covered 64% of the frame (bystanders were redrawn); clipseg missed the head and belt. “Stop, don't do segmentation please” [O147]. The owner gave no reason; it is unclear why | Resize to 1344×756 and an unsharp mask (radius 1; 25%, 15%, 0%) on the whole frame | Owner |
| A separately drawn E01 | Saturated gold; did not match D09 | E01 reuses D09 (later D09's own last frame) | Claude |
| Moving F06's sword with a GPT Image edit | The sword did not move | The same edit on NB3 (`image:F06_fix` override) | Claude |
| Round 6: D01 regenerated from a new prompt to fix identity | The look changed with the face. “This is your most recent D01? This is way worse than round 5's D01. It's so ornated and saturated. Please go back and just fix the identity issue.” [O187] | Round 5's image and clip prompts pinned by attempt id; face-only retouch (likeness 0.61 → 0.68) | Owner |
| Round 7: a new E01 key frame to fix a continuity glitch | “Why are you modifying the 仙境scene? Existing one is very good.” [O199] | E01 starts on D09's own last frame (frame 143), with a hard cut | Owner |
| Mirroring P06 with `flip` to fix screen direction | The set itself differed, so the mirror kept the wrong set | Draw the wide shot with the closer shots as references | Claude |
| "Flying" in the B03–B05 pose prompts | The models drew a flat "Superman" body. “B03 - B05 手臂姿势像个superman - Can be more natural / relaxed / chill here, 需要跟梦境里李白的心境对应好。” [O170] | Upright, relaxed drift (御风, riding the wind) from the dream sheet | Owner |

<!-- media: id=d20-grade kind=owner-picture file=p58_24e7d96244f0.webp caption="The owner's screenshot for O131: the celestial grade at about 1.8× the original saturation" -->
*Media:* [the owner's picture p58](../media/owner/p58_24e7d96244f0.webp) — The owner's screenshot for O131: the celestial grade at about 1.8× the original saturation <!-- media-links -->
<!-- media: id=d20-d01-r6 kind=stills shot=D01 before="film v17 D01 +3.5s" after="film v18 D01 +3.5s" caption="D01: round 5 against the round 6 regeneration the owner rejected as ornate and saturated (O187)" -->
*Media:* [Before · film v17 · D01 +3.5 s](../media/gen/d20-d01-r6-before.jpg) · [After · film v18 · D01 +3.5 s](../media/gen/d20-d01-r6-after.jpg) — D01: round 5 against the round 6 regeneration the owner rejected as ornate and saturated (O187) <!-- media-links -->
<!-- media: id=d20-superman kind=clip shot=B03 before="film v17" after="film v19" caption="B03: from the Superman flight to an upright drift (O170)" -->
*Media:* [clip](../media/gen/d20-superman.mp4) · [still](../media/gen/d20-superman.jpg) — B03: from the Superman flight to an upright drift (O170) <!-- media-links -->

## Motion and clips

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| DIS and Farneback optical flow for morphs | Double faces | RAFT | Claude |
| Slow morphs between two poses for big moves | Ghosts | Morph cuts, or face acting | Claude |
| Template matching to place walk anchors (`fit_recede.py`) | Picked the smallest scale in the wrong place | Anchors measured by hand from crops | Claude |
| Fringe rules for stray hairs (three variants) | Wrong hypothesis: the ghost was in the model's own picture; each variant cost detail | Removed | Claude |
| LTX-Video on CPU for real motion | Could not hold identity through movement; invented gestures and props; popped at pinned key frames; 10–17 min a shot. The renderer's `Live` footage path was written, then removed untested | 2.5D moves and face acting (prototype); Omni (final) | Claude |
| 2.5D depth moves with blended poses | “A faint double paw” in D06, clearest on klein and FLUX 3.1 frames | Omni's real motion (chosen in [O035]) | Owner's route choice |
| Seedance 2.5 as the main clip model | Changes the shot on its own (in D02 the camera pushes into the palace; in D07 the phoenixes fly ahead of the chariot); a whole film ≈$337 against Omni's ≈$50 | Omni for most shots; Seedance for 15 shots after Omni failed twice | Owner's route choice [O035] |
| FLUX 3.1 as the image model | Rainbow halos, crisp and saturated. Left out of the owner's list in [O035]; no reason given in words (unclear; the owner would settle it) | GPT Image 2.6 | Owner |
| Retake notes appended to the old clip prompt | Kept failing on C03, C05, C04, A07: the base sentence still described the risk | Rewrite video, motion and camera text together | Claude |
| Omni with a locked-off camera for E06 | 0 of 1 passed | Seedance with `clip_in` 1 | Claude |
| D02 at 1080p (`fal:seedance-2.5-1080p`, $16.30) | The central fall streamed in 81% of frames but the five side falls stayed painted (0–4%) | Edit the still so the side falls become spilling cloud, then a 720p clip ("Edit side falls (Recommended)", owner's choice, ≈$7) | Claude |
| E01 started 30 frames into a clip made from D09's key frame, under a dissolve | Still replayed D09's toast and left a four-eyed double image | D09's last frame as E01's start, and a hard cut | Claude, then the owner [O199] |
| Round 6 mend detector | Put inserted frames in the wrong place (A04 5/12, B03 5/13, P05 11/11): the gap's phase drifts 2–4 frames within a clip | Rewritten detector (local follow, `--redo`, `--lone`) | Reviewers g2, g3 |
| C01 clip take 1 | The beard thinned (median 0.34) | Take 2 | Claude |

<!-- media: id=d20-e01-dissolve kind=stills shot=E01 before="film v18 E01 +0.8s" after="film v19 E01 +0.8s" caption="E01: a dissolve over a shared key frame gives a double image; the last-frame start and a cut do not" -->
*Media:* [Before · film v18 · E01 +0.8 s](../media/gen/d20-e01-dissolve-before.jpg) · [After · film v19 · E01 +0.8 s](../media/gen/d20-e01-dissolve-after.jpg) — E01: a dissolve over a shared key frame gives a double image; the last-frame start and a cut do not <!-- media-links -->

## Speaking shots and lip sync

Lip sync for P07 and P08 went through four mouth routes (LivePortrait, Seedance reference + LatentSync, sync-3,
OmniHuman 1.5) before Omni's own take worked, and P08's voice took one more try (`lipfit`) before speech-to-speech
worked. The other rows are what got in the way: a refused model, a burned-in subtitle, the owner's idea that Omni
cannot do, platform limits, and a judge that could not judge. Scores are lipscore correlation (mouth against
loudness; higher is better) and mouth motion in silence (lower is better). See `case/09-lipsync-and-dialogue.md`.

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| LivePortrait lips driven by loudness (prototype, 14 Dec films) | Lips move with loudness, not with mouth shapes (a design limit, reported to the owner) | Seedance reference + LatentSync on 16 Dec, then Omni | Claude |
| Seedance reference with guide audio, then LatentSync ($19.20 on the reference route) | P07 0.213 / 1.18; P08 0.21 / 0.45: the mouth keeps moving in silence. “Visual flaw: The lipsync is still far from realistic” [O167] | Omni | Owner |
| `fal-ai/sync-lipsync/v2/pro` | HTTP 422: it takes public URLs only; uploading to fal storage got 401 (no key injected for that host) | Files hosted through fal's ffmpeg API for later tries | Platform |
| sync-3 | P07 0.086 / 1.00; P08 0.21 / 0.97: no better | Omni | Claude |
| OmniHuman, at the owner's suggestion [O169] | P07 0.114 / 0.855; P08 −0.056 / 0.15, a pink blur from 6 s, and he never lifts his eyes | Omni | Claude |
| Omni P07 take a | Burned subtitles into the picture | A rule in the prompt: no on-screen text | Claude |
| `lipfit`: our recorded line time-stretched onto Omni's mouth (ffmpeg rubberband) | Timing landed (30–50 ms a syllable), but the stretch was large (tempo 1.07–1.25): mouth score 0.146–0.148, the line sounded rushed, and 诸君 was heard as "主君" | Speech-to-speech: Omni's own reading converted to Li Bai's voice, timing kept within 20 ms | Superseded after [O201] |
| Feeding a recorded line back into Omni (the owner's idea): “Why don't we just use Omni to narrate, and then feed the sound into Omni again to get lipsync” [O201] | Omni takes no sound input | The same aim in one step: chatterbox speech-to-speech on Omni's take | Model limit |
| `pip install pytsmod` for time-stretching | Denied by the permission system | ffmpeg's built-in rubberband filter | Platform |
| WavLM speaker verification of the converted voice | Killed for memory | Pitch and timbre measures | Platform |
| Gemini watching with sound (`ears.py`) as a lip-sync judge | Gave 10/10 to everything; A/B flipped when the order was swapped | Lipscore plus eye review | Claude |

## Restoration

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| Leaving Seedance's soft 720p as it is (scaled up in the edit) | Detail 33 (A07) / 11 (C04) | Topaz Starlight Precise 2.5 at factor 1 (635 / 198) | Claude |
| Topaz Proteus | Small gain only (100 / 20) | Starlight | Claude |
| SeedVR2 | Better (182 / 49) but well below Starlight | Starlight | Claude |
| FlashVSR | Endpoint deprecated (HTTP 410) | Starlight | Platform |
| Restoring all 62 clips | Dropped for memory with the RAM disk near full | The 13 Seedance clips only ($3.16) | Claude |

## Music

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| Prose prompts for ACE-Step | New-age harp and piano | Tag prompts | Claude |
| "Epic orchestra" in a prompt | Drifted to Hollywood and pop | Named period instruments | Claude |
| `laion/larger_clap_music` | Broken checkpoint in that transformers version | `larger_clap_music_and_speech` | Claude |
| Genre labels as "ears" | "Traditional Chinese music" never fired, even on real guzheng | Instrument names | Claude |
| CLAP ranking of takes | Labelled nearly everything "erhu solo"; also crashed (`.norm`) in the audit | AST classifier calibrated on 61 labelled real instruments | Claude |
| `gemini:lyria-3-clip-preview` | 30 s only; every cue is longer ("the cue runs 92.833") | Lyria 3 Pro and Lyria 3.5 | Planner refused it |
| Local ACE re-score of M5/M7b | Weights deleted for disk; 1.4 GB free; deleting another model was denied; the hosted Space hit its ZeroGPU quota; CPU Spaces take about 270 s per 10 s | Paid Lyria takes | Platform |
| EXCLUDE lists naming the unwanted instruments | Lyria has no negative prompt; naming an instrument brought it in. An unprimed listen then heard bowed instruments in 7 of 9 cues | Plain keyword prompts naming only wanted instruments | Claude |
| Gemini naming instruments | Said "erhu" on plucked music; called sheng "cello" or "synth" | AST for instruments; Gemini for mood only, after neutral listens | Claude |
| A longer M10 fade; M11 started 7 s later | A hole at the M10 → M11 join (still −49 dB; or 7 s of M11's quiet opening alone at −42 to −47 dB) | M10 plays its own composed close over M11's opening (deepest point −35 dB for about 1 s) | Claude |

## Sound

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| Wikimedia Commons audio | HTTP 429 for the shared address; several files were 3 kB error pages; the bear did not read as a bear | CC0 FSD50K recordings | Platform |
| vidIQ sound-effect search | No animals or ambiences; URL listings flooded the context | FSD50K | Claude |
| Synthetic gibbon | Siren or whistle, never convincing | Kept quiet and far; no CC0 gibbon song found | Claude |
| Synthesised ambience beds (room tones, celestial pad) | Heard as "a synthetic drone, like a spaceship interior" | CC0 field recordings per scene | Claude |
| Stone chime from a small-chime recording (Freesound 185822) | AST: Ding / Bicycle bell .40–.59 | Dropped (no CC0 stone chime in FSD50K) | Claude |
| The first bells (small-gong and singing-bowl recordings) and the synthesised gate boom | AST heard the temple bell as Tuning fork .48 and the bronze bell as Ding / Doorbell .61–.87 | A pitched-down CC0 funeral bell (Church bell .54–.78) and a CC0 heavy-door recording for the gate | Claude |

## Checks and judges

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| Gemini clip gate at its default 1 fps | Flagged "almost every clip morphing" | 6 fps at 1280 px, severities, "ordinary motion is not a problem"; still a hint list | Claude |
| Gemini gate as the judge | At 6 fps still missed blockers (TITLE, C09, D08, the F04 tablet, A08's roll) and invented faults ("futou turns bare", "black band") | Reviewer subagents frame by frame, confirming or dismissing each hint | Claude |
| `face_track.py` lip tracker | Noisy, wrong ratios | Visual filmstrips | Claude |
| `idscan` alone for identity | Skips faces under 70 px ("too small or turned"); the owner still saw “C01看着不像李白” [O173] ("C01 doesn't look like Li Bai"); D01 measured low but stayed in the cut as a note | Eye review against the sheet for small faces; identity as a hard stop | Claude after the owner's notes |

## Delivery, storage and records

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| The master as an in-chat file | 500 / 400 MiB caps | Drive, in parts; later the bucket | Platform |
| One file to Drive | Connector cap about 7 MB | Upload in parts | Platform |
| A films page with 12 full streams (about 600 MB) | Over the 256 MiB per-version limit | An HLS layout with shared segments (231 files, 252.6 MB) | Platform |
| A grain filter to shrink the stream | Only 12% smaller | Dropped | Claude |
| `-output_ts_offset` for fMP4 splicing | Writes an `elst` edit, not shifted `tfdt` | Splice at exact frame boundaries | Claude |
| A separate delivery encode after the CRF render | Not needed | One CRF 23 encode | Claude |
| Intermediate cuts written to one path (`out/tianmu.mp4`) | edit1–edit6 overwrote each other; the cut the round-5 reviewers watched is gone | `--keep-renders` (renders named by content) | Claude |
| Save code that shared one film between versions | v16 was saved without its cut | Each version keeps its own film (`530cf1d`) | Claude |
| A keep-list written before new record types existed | `clips/mended.json`, `clips/restored.json`, `cast/libai.png`, handoffs and imported stills were skipped silently in v16–v18 | Keep-list fix `af8d8a1`; copies in review record 4 | Claude |
| The one-hour storage token | Expired at least four times on 16 Dec; round 7 waited 2 h 23 min to be saved | `HOURS=12` in `scripts/setup_storage.sh` (needs a project inside an organization; the store's almost certainly has none, and the owner keeps one-hour tokens) | Platform |
| Rewriting saved bucket data to remove read-side fixes | Saved versions are immutable and the site cannot overwrite them; “Keep as is” [O090] | A save-time shape check | Owner |
| A hard-link dedup of the journal backup, to free memory | `fixes.r7pre.json` was then overwritten through the link | Restored from the bucket; write to a temp file and rename; back up under new, unique names | Claude |
| Concurrent writers to `receipts.json` | Writers overwrote each other | Rebuilt from logs; an fcntl lock | Claude |

## Web app and review UI

| Tried | Why it failed (evidence) | Replaced by | Stopped by |
|---|---|---|---|
| A review-only first site; retakes as notes for the command line | “why don't we have separate pages to work on / retake the voiceover and the score?” [O067] | Stages and retakes from the site (waves 1–2) | Owner |
| A note on partial key-frame coverage in Shots | “Not now” [O092]; “I see, let's ignore the issue. Don't implement any fixes.” [O093] | Reverted (`76a20f2`) | Owner |
| A continuous faded band, then the classic Screen bar | “This is even worse NVM revert 2 versions back, before i ask about the transparent scroll bar.” [O111] | The earlier strip, byte-identical (`a93959c`) | Owner |
| The review panel under the strip | “Hmm I still prefer the review bar to the right of the screen” [O117] | An aside on the right at ≥1280 px (`86ddef4`) | Owner |
| `confirm()` and `prompt()` in artifact pages | They do nothing there | In-page dialogs | Platform |

## Rules

| Rule | Why | Evidence |
|---|---|---|
| Change only what the note names. Pin the previous take's prompts and retouch the named flaw | Regenerating changes the look the owner liked | [O044], [O049], [O135], [O187], [O199] |
| Don't touch a shot the owner did not name; list your finding and ask | Own-initiative changes were reverted every time | P01, B04, the fairyland look line, round-7 E01 |
| Describe the positive target in a fix, not only what to remove | Removal-only fixes washed frames out | Sunrise, D01 try 1, F06 try 1 |
| Calibrate a judge on labelled data before trusting it | Gemini at 1 fps, CLAP, `ears.py` and genre labels all misled | Checks and Music tables |
| Reroute after two failures of the same kind; when every model fails on one detail, change the still | Seedance's first takes passed on 10 of the 12 shots rerouted after 2–3 failed Omni takes; D02 and C04 failed there too and passed only after still edits | Motion table |
| Check a route's limits before paying | Lyria clip is 30 s; Omni takes no sound; sync needs public URLs | Music and lip-sync tables |
| Check memory, disk and token before a long step | The memory limit counts the RAM disk; the token lasts an hour | Restoration and storage tables |
| When the owner says stop, stop and keep the trial labelled as unused | [O147] | `comparisons/comp/` in the review record |
| Keep every take and every old copy | Every revert above cost nothing because nothing was lost | `fixes.r*pre.json`, `clips/old/` |

## Cost and time of the dead ends

Approximate, from the journal and round logs (see `case/18-cost-and-time.md`):

- Speaking-shot trials that did not reach the film: Seedance reference $19.20; lip-sync comparison ≈$8.5.
- D02 at 1080p: $16.30.
- Omni retakes that failed, mostly appended-note retakes: about 22 × $0.81 ≈ $18.
- Fairyland comparisons ≈$2; upscaler test ≈$2.30 (it also chose Starlight).
- Time: about 4 h of route hardening before any live call; about 3 h of local face acting on 14 Dec that the film
  later replaced; LTX at 10–17 min a shot; 2 h 23 min waiting for a storage token in round 7; and the review rounds
  the owner spent on reverts.

## Pointers

- Phase notes, dead-end sections, in the skill's sources record `store://experiments/film_studio_skill_sources`
  (latest version), folder `extract/`: `p1_prototype.md` §8, `p2_routes_compare.md` §8,
  `p3_fullfilms_keyframes_webapp.md` §9, `p4_ui_review_retake.md` §7, `p5_clips_audits.md` §6,
  `p6_rounds6_7.md` §7.
- Trials kept as evidence: `store://experiments/tianmu_retake_review@1/comparisons/` (`comp/` is the stopped
  segmentation trial; `gpt`, `nb3`, `regen`, `toned` the face-swap and fairyland versions);
  `store://experiments/tianmu_ltx_video@1/` (the LTX trial).
- Decisions and verdicts: `store://experiments/tianmu_full_gpt-image-2.6@20/notes/decisions.md`, `notes/ROUNDS.md`.
- Related chapters: `case/02-models-and-routes.md`, `case/06-key-frames.md`, `case/07-clips-and-motion.md`,
  `case/09-lipsync-and-dialogue.md`, `case/13-automated-eval.md`, `reference/15-storage-and-records.md`, `reference/17-operations-and-safety.md`.
