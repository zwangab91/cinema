# 02 · Choosing models and routes

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you pick the model for stills, clips, voice, music, lip sync or restoration, compare candidates,
> or decide whether to move a shot from one video model to another.

**In short**:
- Choose by showing the owner the same minute made by each candidate, side by side, with a cost per whole film. Buy
  each component once and mix them in the edit; only image × video pairs cost money per combination.
- The Tianmu stack, after a $144.73 comparison and seven fix rounds: **GPT Image 2.6** stills, **Gemini Omni 1.2
  Flash** clips (45 of 62 shots), **Seedance 2.5** for shots Omni failed twice or that need an end frame (15 shots),
  **Omni's own lip take** for on-camera speech, **Gemini 3.8 Flash TTS** voice, **Lyria 3 Pro / 3.5** score, **Topaz
  Starlight** restore for soft clips.
- Decide the animation route first: it is about 95% of the budget. Omni ≈ $0.07/s; Seedance 720p $0.473/s; a still
  $0.03–0.07; a voice take ≈ $0.002; a 96 s song $0.08.
- Every video route returns 1280×720 (the 1080p Seedance route 1920×1080) and drops about 1 frame in 25. Plan a mend step for every clip and a restore step
  for soft ones (Seedance keeps about half of Omni's detail).
- Model judges (Gemini watching or listening) are hint lists, not verdicts. A frame-by-frame reviewer decides.

## Inputs and outputs

| File | What it holds |
|---|---|
| `studio/models.toml` | The route catalogue: one table per `provider:model` (21 routes at the end of Tianmu). |
| `films/<slug>/film.py` `PRODUCTION` | The film's default routes: `image_model`, `clip_model`, `speech_model`, `music_model`, `voices`, `takes`, `overrides`. Committed. |
| `$CINEMA_WORK/<slug>/production.json` | The private overlay, never committed: `production_approved`, `budgets` per unit, `budget_usd`, `prices` for unpriced routes, `overrides`, `takes`, `grade`, `prompts`. |
| `journal/attempts.json`, `spend.json`, `accepted.json` | Every request sent, its estimated charge and the accepted file (see `case/18-cost-and-time.md`). |
| `python -m studio.produce routes` | Prints the catalogue as JSON. |
| `python -m studio.produce plan films/<slug> --items` | Every request with its route and price, before anything is sent. |

### The catalogue (`studio/models.toml`)

Each route has `capability` (image, video, speech, music), `execution` (`local` = a studio step, `api` = sent by
`studio.produce`, `agent` = handed to a connected tool or a person and imported back), `unit` (the budget it counts
against: `gemini_usd`, `fal_usd`, `runway_credits`, `local_compute_seconds`), limits (`max_refs`, `min_seconds`,
`max_seconds`, `reference_audio`), prices (`base`, `per_second`, `per_reference`, `token_prices`), `credit` (the name in
the end credits), `evidence_date` and `evidence_source` for the price, and `transport` (endpoints, argument names,
`prompt_tail`). “No price here means unknown, never free.” A change to `transport` is a change of route: its assets are
made again.

| Route | Cap. | Limits | Catalogue price |
|---|---|---|---|
| `local:flux-2-klein-4b` | image | 4 refs | local |
| `gemini:gemini-nano-banana-2.1` | image | 4 refs | $0.05 |
| `gemini:gemini-nano-banana-3` | image | 4 refs | $0.05 |
| `fal:gpt-image-2.6` | image | 16 refs; edit and text-to-image; 1344×768, quality high | $0.06 + $0.008/ref |
| `fal:flux-3.1` | image | 10 refs | $0.03 |
| `local:studio-2.5d` | video | takes reference audio | local |
| `gemini:gemini-omni-1.2-flash` | video | start frame only; 3–15 s; no audio input | $0.069504/s (5,792 video tokens/s at $12/M) |
| `fal:seedance-2.5` | video | first + last frame; 4–30 s | $0.473/s |
| `fal:seedance-2.5-1080p` | video | as above, 1080p | $1.164/s |
| `fal:seedance-2.5-reference` | video | 30 refs, reference audio | none; Tianmu set $0.6/s as an estimate in `prices` |
| `runway:seedance-2.5` | video | agent | never run |
| `local:qwen3-tts-customvoice` | speech | — | local |
| `gemini:gemini-3.8-flash-tts` | speech | — | $0.03/line estimate (charged from tokens) |
| `runway:gemini-3.8-flash-tts` | speech | agent | never run |
| `local:ace-step-1.5-xl-turbo`, `local:ace-step-1.5-turbo` | music | — | local |
| `gemini:lyria-3-clip-preview` | music | 30 s only | $0.04 |
| `gemini:lyria-3-pro-preview`, `gemini:lyria-3.5` | music | length stated in the prompt | $0.08/song |
| `runway:lyria-3-clip`, `runway:lyria-3-pro` | music | agent | never run |

Every non-local music route adds `prompt_tail = "Instrumental only, no vocals."`.

### How a request gets its route

Each later layer wins:

1. `film.PRODUCTION` (a job left out runs on the `local:` steps).
2. `production.json`, laid over it key by key.
3. `overrides` for one request: `"video:A07": "fal:seedance-2.5"`, `"image:F06_fix": "gemini:gemini-nano-banana-3"`,
   `"music:M1_s2": "gemini:lyria-3.5"`.
4. `takes` to make a request again (`"video:P06": 2`); the earlier file goes to `old/` and is kept.
5. `prices` for a route the catalogue doesn't price.

The plan refuses before sending: too many references; a length outside the route's limits (“makes 30 seconds; the cue
runs 92.833”); not approved or over budget; an unpriced route; a speaking shot on a route without reference audio;
a clip asked before the recitation is measured.

Tianmu's final `production.json` (v20), trimmed:

```json
{
  "production_approved": true,
  "image_model": "fal:gpt-image-2.6",
  "clip_model": "gemini:gemini-omni-1.2-flash",
  "speech_model": "gemini:gemini-3.8-flash-tts",
  "music_model": "gemini:lyria-3-pro-preview",
  "speech_takes": 1, "music_takes": 2,
  "budgets": {"gemini_usd": 200.0, "fal_usd": 400.0}, "budget_usd": 600.0,
  "voices": {"libai": "Charon", "friend": "Fenrir", "eunuch": "Orus"},
  "prices": {"fal:seedance-2.5-reference": {"per_second": 0.6, "source": "estimate …", "checked_at": "2026-12-16"}},
  "overrides": {"video:A07": "fal:seedance-2.5", "video:P07": "fal:seedance-2.5-reference",
                "image:F06_fix": "gemini:gemini-nano-banana-3", "music:M1_s2": "gemini:lyria-3.5", "…": "…"},
  "takes": {"video:P06": 2, "music:M5_s1": 3}
}
```

## Method: run a fair comparison

The owner asked for it this way: “compare the different model combinations (e.g., current models as baseline, update
video generation / animation models to gemini omni 1.2 flash, seedance 2.5, update image generation model to Nano
Banana 3, GPT Image 2.6, etc. …) … each on a 1-minute clip” [O019].

1. **Pick one test minute that stresses the models.** Tianmu used D02–D07 (413.0–473.083 s): palaces, a close-up of
   the lead, robed figures, a crowd, an animal with a paw action (the tiger at the zither), flying phoenixes; 8 key
   frames (D02, D03, D03b, D04, D05, D06, D06b, D07), 3 voice units, 1 score cue.
2. **Keep the current local model as a $0 baseline in every slot.** The owner caught its absence: “For Voice, you
   missed the current Qwen TTS model you're using??” [O020].
3. **Hold everything else fixed:** the same cut, subtitles, timeline and mix level (−16 LUFS), and the same prompt for
   every image model. Don't tune prompts per model during the comparison; tune the winner afterwards.
4. **Buy each component once.** Pictures × animation is the only pairing that costs per combination; voice and music
   are made once and laid over the unchanged baseline picture, so “each sound variant changes only the swapped part”.
5. **Isolate every paid pass in its own scratch folder** (`compare/sets/<image>_<anim>/`), copied from the real work
   folder, which is never written.
6. **Prove the harness reproduces the delivered baseline before paying.** Tianmu: the baseline minute re-rendered at
   PSNR 43.2 dB (encoder differences) and the mix came out bit-identical.
7. **Run `produce plan` in each folder** and check it asks for exactly the intended requests at the expected prices.
8. **Price the comparison with a total** (Tianmu: options $10 / $37 / $77 / $143; the owner chose “Proceed with full
   picture grid” [O021]). Re-measure on real lengths and report the change (the estimate moved $142.56 → $144.70 because clips
   are asked as `ceil(needed + 0.2)` s).
9. **Treat the first request per route as the live test.** Look at it, then order the rest.
10. **Deliver per stage:** each minute as it lands, then a labelled side-by-side (`xstack` 4×3 grid, 3840×2880), a
    key-frame sheet per model, and a report page where every variant plays in sync with one sound switch. Label every
    tile; show “(not made)” tiles; bake sound into every downloadable video (the owner: “When I download with right
    click, there's only the video.” [O034]).
11. **Pick per slot for quality, and show your reasons:** quality notes and whole-film cost projections per slot.
    The owner sees the grid and can overrule a pick [S4].

What the Tianmu grid showed (report notes): 2.5D: “camera drifts through depth, face animated, blended poses → faint
double paw esp. current & FLUX 3.1 frames”. Omni: “real motion, paw plucks, robes/ribbons move, stays close to key
frame, first frame only so does not aim for second pose”. Seedance: “most motion, strings glow, tail swings, crowds move
in depth, sometimes changes the shot”.

The owner then chose: “For voice model, I'd like to use Qwen3-TTS (current), Gemini 3.8 Flash TTS / For score, I'd like
to use ACE-Step 1.5 XL Turbo (current), Lyria 3 Pro, Lyria 3.5 / For animation, I'd like to use Gemini Omni 1.2 Flash /
For image generation, I'd like to use FLUX.2 klein 4B Nano Banana 3 GPT Image 2.6” [O035]. FLUX 3.1 and Seedance were
dropped as main choices; the owner gave no reason in words for FLUX 3.1 (unclear). Two full films' worth of key frames
(GPT, NB3) × 2 voices × 3 scores = 12 full films were then made on 14 Dec, all animated by Omni.

<!-- media: id=m-grid-d06 kind=clip shot=D06 before="store://experiments/tianmu_compare_overview@1/out/klein_local.mp4 45-51.1 s" after="store://experiments/tianmu_compare_overview@1/out/klein_omni.mp4 45-51.1 s" labels="2.5D blend (local)|Omni" caption="D06: the 2.5D blend's double paw vs Omni's real pluck" -->
*Media:* [clip](../media/gen/m-grid-d06.mp4) · [still](../media/gen/m-grid-d06.jpg) — D06: the 2.5D blend's double paw vs Omni's real pluck <!-- media-links -->
<!-- media: id=m-seedance-d02 kind=clip shot=D02 before="store://experiments/tianmu_compare_overview@1/out/gpt26_omni.mp4 0-13 s" after="store://experiments/tianmu_compare_overview@1/out/gpt26_seedance.mp4 0-13 s" labels="Omni|Seedance" caption="D02 on GPT frames: Seedance pushes the camera into the palace on its own" -->
*Media:* [clip](../media/gen/m-seedance-d02.mp4) · [still](../media/gen/m-seedance-d02.jpg) — D02 on GPT frames: Seedance pushes the camera into the palace on its own <!-- media-links -->

## The final stack, and why

| Job | Route | Why picked | Measured price | Tianmu use |
|---|---|---|---|---|
| Key frames | `fal:gpt-image-2.6` | Owner: “some of the GPT-2.6 frames look really good” [O036]; best picture quality; its faults (added people, ornament) fixed by per-model prompt patches and a reference sheet; best likeness in face edits | $0.068 per picture with one reference (202 requests in the retake = $13.59) | 69 frames (62 first, 7 end), 2 reference sheets, 21 fixes (v20) |
| One fix frame | `gemini:gemini-nano-banana-3` | Moved F06's sword where GPT's edit would not | ≈$0.05 | `image:F06_fix` |
| Clips | `gemini:gemini-omni-1.2-flash` | [O035]; real motion, faithful to the key frame, about 1/7 of Seedance's price | ≈$0.07/s, a little above list (7 s D06 = $0.50 against $0.487); $0.81 per request on average (115 requests = $92.99) | 45 shots |
| Stubborn clips | `fal:seedance-2.5` (720p, first or first + last frame) | Passed on the first take on 10 of the 12 shots rerouted from Omni after 2–3 failed Omni takes each (C04 and D02 failed on Seedance too); end-frame control | $0.473/s; $5.70 per request on average (34 requests = $193.93) | 15 shots: A07, B05, B08, C03, C04, C05, C08, C09, C10, D02, D08, E06, F01, F04, F07 |
| Speaking shots | Omni lip take (`lipomni.py`), imported through the journal | Best mouth by measure and by eye | 4 × ≈$0.76 = $3.06 | P07, P08 |
| Voice | `gemini:gemini-3.8-flash-tts` (Charon, Fenrir, Orus) | Kept by the owner [O035]; fits the fixed cut | ≈$0.002 a take, priced from tokens; list price doubles on 2027-01-01 | every line |
| Voice conversion | chatterbox speech-to-speech on fal | Keeps Omni's timing within 20 ms in the narrator's voice | $0.015/min (≈$0.001) | P08's line |
| Music | `gemini:lyria-3-pro-preview` (`_s1`), `gemini:lyria-3.5` (`_s2`) | Full-length cues in one request; Pro beat 3.5 | $0.08 per song (82 requests = $6.40) | 12 cues |
| Restore | Topaz Starlight Precise 2.5 on fal, factor 1 | Most detail; frame count and fps kept; faces stable | $0.02/s (13 clips = $3.16) | 13 soft Seedance clips |
| Dropped frames | `studio/mend.py` (local) | Providers drop 1 frame in 25 to make 24 fps | free | every API clip |
| Sound | CC0 FSD50K recordings; AST gate (local) | Real recordings; calibrated classifier | free | all effects and beds |

Why GPT over NB3 for the retake: the owner reviewed and annotated the GPT film (“Several issues with the GPT-2.6 film
quality” [O119]) and the retake continued on GPT. The owner never said in words why GPT rather than NB3 (unclear),
and twice preferred NB3 for realism on landscapes (“For GPT A04 - A08, I think the scenes, mountains are less
photorealistic than the NB counterpart.” [O041]; “B11 - B12b is less photorealistic for the GPT version compared to
NB 3.” [O048]). Expect GPT to need prompt work; see the failure table below.

**A landscape-heavy film: test before you commit.** Reuse this stack without a full comparison, but if most shots are
landscapes with no people, make one small paid test first: draw four to six of those shots with both GPT Image 2.6
and Nano Banana 3 (about $0.07 and $0.05 a picture, so under $1) and pick on a before/after page, which the owner also sees. If
NB3 wins on landscapes only, give those shots NB3 with per-request `overrides` (as `image:F06_fix` was) and keep GPT
for the shots with people. Untested: Tianmu mixed the two models in one frame only, so check that the two looks sit
together in the cut.

## Failure modes by model

### Stills

| Model | Failure modes seen | What fixed it |
|---|---|---|
| GPT Image 2.6 | Adds people the prompt lacks (14 frames on 14 Dec: TITLE, A04–A08, B02, B02b, B07, C03, C05, C06, D02, E06); frames shots with eaves, lanterns, banners; ornate pink-gold; jewellery on the tiger; mixed terrains (snow peaks over a red canyon, A06); takes metaphors literally (A08 “lean and bow”, P08's perfectly round moon in the cup); identical faces in groups (D04); lookalikes of the lead (P07's friend had Li Bai's face); an edit redraws the whole frame (softer, 756→768 stretch, faint woven robe pattern); couldn't move F06's sword by edit | Per-model lead (“An empty shot with no people in it …”; “only the figures described here and no one else”), a no-people line, “restrained and uncluttered composition” instead of “highly detailed”, a landscape-photo lead, physical rewrites of metaphors, “real actors of different ages, distinct natural faces”, per-shot `ref_lead`, resize + light unsharp after edits |
| Nano Banana 3 | Second-pose edits barely differ from the first frame; occasional extras (C05 fortress wall with soldiers, C06 a boat of men); returns 1344×756 | No-people line on C05, C06, B02b |
| FLUX 3.1 | Rainbow halos; crisp, saturated; lead lower in frame | Not used after the comparison |
| FLUX.2 klein 4B (local) | Soft high-key white/gold; anachronistic props; garbled text; extra heads on big edits | See `case/01-prototype.md` |

### Clips

| Kind of failure | Omni 1.2 Flash | Seedance 2.5 |
|---|---|---|
| Hidden cross-fades or cuts inside a take | TITLE (9.79–10.0 s), A04, A07, C01, C09, D08, F07 | — (A07's round 3 hard cut at 7.46 s was its third Omni take) |
| Things rising or appearing | C03 creature out of the pool (3 takes), E07 leaf from nothing, C09 a second Li Bai, F04 a court tablet | — |
| Hair or beard turned to ribbons | C04, B12, C07 | C04 (r5, r8); the goatee vanished in round 6 |
| Topknot turned into a cap | C08 (3 takes), C07 | — |
| Lightning that lingers or appears where forbidden | C05, C07 | — |
| Wrong motion | B05 turns upright from flight (3 takes), E06 leaves flow toward camera (3 takes), B01 smoke loops (2 takes), C10 doors change material | C10 doors glide instead of opening; C08 rocks melt (round 6) |
| Frozen water | D02 waterfalls | D02 side falls at 720p twice and at 1080p |
| Changes the shot on its own | rarely | Camera pushes into the palace (D02 in the comparison); phoenixes fly ahead of the chariot (D07) |
| First frames step from the key frame to the model's own picture | — | C04 1 frame, E06 1, D02 6 (trimmed with `clip_in`) |
| Burned-in text | P07 take a burned Chinese subtitles while speaking | — |
| Dropped frames | 1 in 25 (14 clips in the round 5 scan) | same |
| Detail vs key frame (median, 1344×756 Laplacian ratio) | 0.28 (45 clips) | 0.15 (15 clips); reference mode 0.16 |
| Charge | slightly above list (priced from reported tokens) | list × asked seconds |
| Hard limits | start frame only, so it never aims for a second pose; takes no audio, so it can't follow a recorded line; speaks a line in its own voice, 30–50% faster than the Tianmu actor | reference mode: the mouth followed its own regenerated audio, 1–2 s late |

### Voice and music

| Model | Failure modes seen | What fixed it |
|---|---|---|
| Gemini 3.8 Flash TTS | Slower than Qwen (lines 4.0–5.1 s vs 3.1–4.1 s; still fits the cut); unit 18 rushed and missing 忽; 鸾 heard as 轮; 天台 tone doubtful | Two more takes of u18 (≈$0.06); open items parked in the round 7 sound list |
| Qwen3-TTS (local) | Fast pace (≈2.4 chars/s); rare readings wrong | Homophone TTS text; rubberband slow-down |
| Lyria 3 Pro / 3.5 | “Ensemble” turned into Western strings; no negative prompt (naming an excluded instrument brings it in); takes a little short (M1_s2 78.7 vs 80.4 s); a prompt with “immortals descending from the clouds” refused (HTTP 400); one HTTP 502; Gemini listening rejected 19 of the first 23 takes | Period solos and duos (guqin, pipa, xiao, dizi, guzheng, sheng, bianzhong) in short keyword prompts ending “ancient Chinese music, Tang dynasty, acoustic traditional instruments, pentatonic, instrumental”; AST gate on every take |
| Lyria 3 clip | 30 s only | Refused by the plan for 90 s cues |
| ACE-Step 1.5 XL (local) | Prose prompts → new-age harp and piano; the owner on the ACE score: “ACE版本的score M5配的是个啥，跟图像不搭，怎么突然欢快起来了。” [O119]; “M10音乐配的不好。太现代了。” [O120] | Replaced by Lyria in the retake |

## Clips: Omni first, Seedance when Omni fails

**Pass rates in Tianmu** (reviewer verdicts, 16 Dec; reconstructed from the reviewers' reports, cross-check with the
verdict table in `notes/ROUNDS.md`):

| Route | Takes | Passed | Rate |
|---|---|---|---|
| Omni, first pass (60 shots) | 60 | 39 | 65% |
| Omni retakes (runs 3, 4, 5, 8 and a locked-off E06) | ≈31 | 9 | ≈29% |
| Seedance 2.5 i2v 720p, first take on a rerouted shot | 10 | 10 | 100% (A07, D08, F07, C09, C10, B05, C03, C05, C08, E06) |
| Seedance 2.5 i2v 720p, all takes | ≈18 | 12 | — (all failures were C04 and D02) |
| Seedance 2.5 1080p | 1 | 0 | D02 r9: central fall streaming in 81% of frames, side falls 0–4% |
| Round 6 second pass, Seedance first + last frame | 6 | 5 by eye | F04 needed take c ($5.20) |
| Round 7 retakes (14 Omni takes of 13 shots, 7 Seedance) | 21 | 20 by eye | C01's first take failed the face check (median 0.34) |

**When to reroute a shot from Omni to Seedance:**

1. Omni failed two reviewed takes on the same kind of fault. A third Omni take rarely helps (retakes passed ≈29%).
2. The shot needs a fixed end state (a door that must end open, a board that must be gone, a figure that must land
   somewhere). Make an end frame as an edit of the key frame (`pose2` → `<id>b`) and use Seedance's first + last frame
   mode with a static camera (round 6: B08, F01, C04, C08, C10, F04).
3. Before rerouting, rewrite the whole Omni prompt once (video, motion and camera together). A “don't” note appended
   to an old prompt loses to a base sentence that still describes the risk (C03 “dark shape turns beneath it”, C05
   “silver gaps close”, C04 “trees thrash” plus a handheld camera). Whole rewrites fixed C01 and C07.
4. If Seedance also fails on the same detail, change the key still so the failing motion is never asked for (C04: the
   beard edited to hang straight down in still air; D02: the side falls edited into spilling cloud). Don't pay for
   1080p to fix motion: D02 at 1080p ($16.30) stayed frozen.
5. After rerouting, trim the first frames if the take steps from the key frame (`clip_in`), mend dropped frames, and
   restore detail (below).
6. Record the route per shot where the owner can see it. The owner found out late: “Oh I didn't realize some of them
   are from seedance. What's the rationale? Omni cannot do a good job for those scenes?” [O198].

Keep creatures the models keep failing (C03's dragon) out of shot, as sound only, until an end frame can be drawn for a
first-and-last-frame route.

## Speaking shots and lip sync

Omni can't take a recorded line, so the owner asked: “Do you mind clarifying? In what circumstances can Omni NOT be
used/” [O059]. On 14 Dec the three speaking shots stayed on the local LivePortrait path. The owner then judged: “李白
说话的这个scene, the whole scene is awkward. It seems that we can't model lip sync to a high quality.” [O119] and later
“Visual flaw: The lipsync is still far from realistic” [O167]. The owner suggested trying three versions: “Gemini Omni
1.2 Flash, Seedance 2.5, OmniHuman.” [O169].

**Measure:** `lipscore.py` correlates LivePortrait landmark lip openness with 150–3500 Hz loudness at the best lag in
−6..+6 frames, and reports mouth movement in silence relative to speech (lower is better). Check by eye too. The
lip-sync bar, the wider lag scan and the score's limits are in 09, "Checks".

Prices and outcomes here; the scores of each approach are in 09, "4. Round 7 comparison".

| Approach | Price | Outcome |
|---|---|---|
| Local LivePortrait (14 Dec) | free | Lips follow loudness only; owner: “awkward” [O119] |
| Seedance 2.5 reference + guide audio, then LatentSync, retimed 25→24 fps (round 6) | $6–7.20 per take booked; LatentSync $0.20 per video | Seedance's mouth followed its own audio 1–2 s late; LatentSync opened the mouth in silence (P08 frames 0–2 restored by hand) |
| Seedance as made (before LatentSync) | (in the row above) | Not used |
| sync-3 (`fal-ai/sync-lipsync/v3`) | $8/min | No better than what was there |
| OmniHuman 1.5 | $0.16/s | P08: a pink blur enters from 6 s; he never lifts his eyes |
| **Omni speaking the line itself** | ≈$0.76 a take | Best by measure and by eye; speaks in its own voice, 30–50% faster |

Other fal prices found: lipsync-2-pro $5/min, lipsync-2 $3/min, veed $0.07/s. sync and OmniHuman refuse audio sent as a
data URI (HTTP 422); `fal-ai/sync-lipsync/v2/pro` takes public URLs only; uploading to fal's storage host got 401
because the proxy injects no key there.

**Method chosen:**

1. Make the speaking shot with Omni, prompted to the recorded line's pacing, with “No subtitles, no captions and no
   on-screen text of any kind”.
2. For a one-off character, use Omni's own voice (Tianmu: the friend in P07).
3. For the narrator, whose voice runs through the film, keep Omni's timing and convert Omni's audio to the narrator's
   voice with speech-to-speech (chatterbox; Tianmu P08: timing kept within 20 ms; timbre distance 38.7, where the
   actor's own readings measure 36–40 and Omni's voice 64).
4. Import the take with a receipt naming the matched audio (`synced_audio_hashes`); the recipe is in 14 (importing
   a take made outside the plan).
5. Any later length change (mend, retime) moves the line too: re-time it by the same factor (`mendline.py`).

The owner's own idea, “Why don't we just use Omni to narrate, and then feed the sound into Omni again to get lipsync”
[O201], isn't possible (Omni takes no sound input); speech-to-speech reached the same aim in one step. Result: P07
0.213 → 0.465, P08 0.21 → 0.236 (P08's 2.5 s line is too short for the number to rank takes; judge it by eye).

## Softness at 720p, and the restore step

The owner saw it: “这有点模糊” (A07) [O192] and “这里稍微有点模糊” (C04) [O194].

- **Cause:** every clip comes back at 1280×720 and is installed at 1920×1080. Measured against each clip's own key frame
  (median mid-clip Laplacian ratio at 1344×756): Omni 0.28, Seedance 0.15, Seedance reference 0.16. Seedance files are
  heavily compressed (C04: 2.2 MB for 11 s). Softest: C10 0.08, A07 0.09, D08 0.11, B08 0.12, P08 0.12.
- **Upscaler test** (about $2.30):

| Upscaler | Price | A07 detail | C04 detail | Verdict |
|---|---|---|---|---|
| Plain 720p → 1080p | — | 33 | 11 | baseline |
| Topaz Proteus ×1.5 | $0.02/s | 100 | 20 | modest gain |
| SeedVR2 (`fal-ai/seedvr/upscale/video`) | $0.001/MP·frame | 182 | 49 | outputs 1920×1088 |
| **Topaz Starlight Precise 2.5** (`fal-ai/topaz/upscale/video`) | $0.02/s up to 1080p | **635** | **198** | chosen: frame count and fps kept; C04's pores and beard stable over five frames |
| FlashVSR | — | — | — | endpoint deprecated (HTTP 410) |

- **Restore step** (`studio/restore.py`): Starlight at upscale factor 1, H.264 output, clips sent as data URIs,
  `--dry-run`. It rejects any result whose frame count or fps changed, keeps the old clip in `clips/old`, and writes
  `clips/restored.json` under a file lock so parallel runs are safe. The journal chains retouch → mend → restore by
  sha, so the clip stays accepted.
- **Which clips:** score fine detail with `detail_scan.py` (Seedance 0.49–0.73, Omni mostly 0.75–1.0) and restore
  every clip under the softness bar (`case/13-automated-eval.md`, "Bars"; 0.8 today). Tianmu left the 11 Omni clips under
  0.8 (lowest B03 0.59) unrestored, and they drew no note. Tianmu restored the 13 Seedance clips A07, B05, B08, C03, C04, C05, C08, C09, C10, D08, E06,
  F01, F07 for $3.16. Restoring all 62 clips (about $14) was planned but dropped for lack of memory; a second film
  with enough RAM should restore all clips so Omni and Seedance shots match.
- **Check identity after restoring** (SFace after restore: C04 0.55 / 0.56 / 0.65, F01 0.67 / 0.63 / 0.57; B05 0.29 → 0.31). Restored files are
  about 3× larger (A07 20 → 61 MB); the round 7 cut grew from 817 to 938 MB.

<!-- media: id=m-restore-c04 kind=stills shot=C04 before="film v18 C04 +3.0s" after="film v19 C04 +3.0s" caption="C04: Seedance 720p vs Topaz Starlight restore at factor 1" -->
*Media:* [Before · film v18 · C04 +3.0 s](../media/gen/m-restore-c04-before.jpg) · [After · film v19 · C04 +3.0 s](../media/gen/m-restore-c04-after.jpg) — C04: Seedance 720p vs Topaz Starlight restore at factor 1 <!-- media-links -->

## How far to trust model judges

| Judge | Reliability in Tianmu | Use it for |
|---|---|---|
| Gemini Pro watching a clip at the default 1 fps, 854 px | Flagged “morphing” on nearly every clip; false on P02 (bowing plus parallax), P04, P05 | Never |
| Gemini Pro at 6 fps, 1280 px, with severities and “ordinary motion is not a problem” | Still flagged about two thirds of clips. Round 6 flagged all six second-pass clips; five were good. P06 “futou turns to a bare head at 4 s” and B10 “black band” (his hair tie) were not in the frames. Misses: TITLE's ridge cross-fade at 9.79–10.0 s, C09, D08's dissolve, F04's tablet, A08's 16° roll. Its claims that P04 was frozen and P05's doors were closing were false when measured and checked by eye (`eye/P04.json`); its true catches came in round 6, on all six first-pass failures (`case/13-automated-eval.md`). Other false flags the reviewers dismissed (fps not recorded per flag): A05/A06 “melting” (parallax), B02 “reeds melting”, B03 “sash multiplying” | A hint list; a reviewer confirms each claim with frames and times |
| Gemini with sound judging lip sync (`ears.py`) | Gave 10/10 to everything; A/B verdicts flipped when the order was swapped | Never; use `lipscore.py` plus eyes |
| Gemini listening for instruments | Says “erhu” on plucked music; calls sheng “cello” or “synth”; of about 15 claims on one mix, 3 were real | Mood and fit only, and listen neutrally first; AST names instruments |
| CLAP for music | Labels nearly everything “erhu solo” | Not for the score; fine for effects labels |
| AST (`MIT/ast-finetuned-audioset-10-10-0.4593`) | Calibrated on 61 labelled Chinese instruments: plucked ≈0.01 on bowed classes, erhu 0.2–0.7, sheng reads as clarinet | The instrument gate on every take and on the final music stem |

## Rules

| Rule | Why | Evidence |
|---|---|---|
| Keep a `local:` route and a $0 baseline in every slot. | Comparisons need it; free stand-ins for shots no paid route can take. | [O020]; speaking shots stayed local on 14 Dec. |
| Check route limits against the film before paying, and let the plan refuse. | A 30 s music route can't score 90 s cues; a start-frame route won't reach a second pose; a route without audio input can't lip-sync. | `lyria-3-clip-preview` refused for M8; Omni refused for P07, P08, F05. |
| Tune prompts per model after the comparison, not during it. | Same prompts are fair for comparing but wrong for production. | GPT needed its own lead, tail and look lines (12 rounds on 14 Dec). |
| Reroute after two failures of the same kind. | Omni retakes passed ≈29%; Seedance first takes passed on 10 of those 12 shots (C04 and D02 needed still edits). | Round 3. |
| When every model fails the same detail, edit the still. | The model can't do the motion; don't ask for it. | C04 beard, D02 side falls. |
| Prefer a model that speaks the line itself for lip sync, then fix the voice. | Mouth-only models scored worse than the take they replaced. | Lip-sync table above. |
| Measure softness against the clip's own key frame; restore at factor 1; reject any change of frame count or fps. | Upscaling to a new size or rate breaks the edit's timing. | `restore.py`. |
| Mend every API clip and re-time everything after a length change. | Mend lengthens a clip by 25/24 (about 4%). | Lines, the C07 thunder, the P07 clink and C10's `clip_in` all moved. |
| Never send keys into the sandbox; use proxy network secrets and placeholders. | Every 8-character run of a key is scrubbed from records; a placeholder made of provider words would stop jobs being recorded. | Gemini header `x-goog-api-key`; fal header `Authorization`, prefix `Key`. |
| Re-check priors on a new film. | These are one film's results. | — |

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| GPT frames full of people and ornament [O036] | Same prompts for every model; GPT reads “live-action historical epic” as “cast some actors” | Per-model lead, no-people line, restrained tail; tested on the 5 worst frames first | All 15 frames with people clean |
| 21 of 60 Omni clips sent back in round 1 | Omni faults (table above) | Whole-prompt rewrites, then Seedance, then still edits | Every shot passed by round 4 |
| Owner surprised by Seedance shots [O198] | Route per shot not shown | Route listed per shot in the round log | Answered |
| Lip sync “far from realistic” [O167] | Local loudness lips; Seedance's mouth late | Omni lip take + speech-to-speech | P07 corr 0.465 |
| A07 and C04 blurry [O192], [O194] | 720p, heavily compressed Seedance files | Starlight restore of 13 clips | A07 detail 3.5× by eye |
| A Seedance-reference price was unknown | No catalogue price | `prices` entry at $0.6/s, booked as an estimate | Never reconciled with a bill |

## Cost and time

See `case/18-cost-and-time.md`. Per-unit prices are in the final-stack table above. Speeds seen: GPT Image about 83 frames
in 14 min and NB3 83 frames in about 20 min (both at once); Omni about 1 min a clip (40–100 s; 55 clips in 45 min); Seedance about 3 min a
clip; Gemini TTS 44 takes in about 3 min; Lyria 2 × 11 cues in about 12 min; Starlight 13 clips in about 27 min with
four runs in parallel.

## Pointers

- Code: `studio/models.toml`, `studio/routes.py`, `studio/plan.py`, `studio/journal.py`, `studio/providers.py`,
  `studio/produce.py`, `studio/restore.py` (`fff03d5`, lock in `6ee86cf`), `studio/mend.py` (`116a8de`),
  `studio/qc.py`; `docs/MODELS.md`. Route `fal:seedance-2.5-1080p` added in `152a914`; `clip_in` in `1f5a4b1`.
- Comparison: `store://experiments/tianmu_compare_overview@1/` (reels, both review pages, scripts without keys),
  `store://experiments/tianmu_compare_<image>_<anim>@1/` (11 sets, each with `notes/prompts.json` and costs),
  `store://experiments/tianmu_compare_sound_gemini-tts_lyria@1/`.
- Final routes and journal: `store://experiments/tianmu_full_gpt-image-2.6@20/production.json`,
  `…@20/journal/`, `…@20/clips/restored.json`, `…@20/clips/mended.json`, `…@20/notes/ROUNDS.md`.
- Lip-sync evidence: `store://experiments/tianmu_retake_review@5/rounds_5_7/lipcmp/` (receipts, takes) and
  `…review@5/rounds_5_7/fs/r7_lip/`. Upscaler test: `…review@5/rounds_5_7/fs/r7_upscale/`.
- Scripts (not in the repo): `lipcmp.py`, `lipscore.py`, `lipomni.py`, `lipfit.py`, `mendline.py`, `detail_scan.py`,
  `clipcheck.py`, `ears.py`, `ast_tag.py`. Where each is saved and how to run it: 14, "Helper scripts".
