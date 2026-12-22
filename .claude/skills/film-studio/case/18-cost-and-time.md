# 18 · Cost and time

> **Tianmu case record.** What the Tianmu film (梦游天姥吟留别, Dec 2026) did at this stage: the method it used, the numbers, what failed and why. It is evidence, not a procedure. The general method is in the playbook (`SKILL.md`, `checks.md`); read this when your problem looks like one Tianmu had, and take a detail only when its reason holds for your film.

> **Read this when** you plan a budget, report spend for a round, or estimate how long a
> film will take.

**In short**:
- Tianmu cost about **$617 in provider charges** over five days (all journal estimates; no provider bill was ever
  checked): $0 for the CPU prototype, $144.73 for the model comparison, about $111 for key frames and 12 full films on
  14 Dec, and about $361 for the 16 Dec retake (key frames plus seven fix rounds).
- Video is almost all of it. In the 16 Dec journal, clips were $354.8 of $374.86: Seedance $261.8 (34 + 1 + 8
  requests), Omni $93.0 (115 requests). Stills were $13.6 for 202 requests; the whole score $6.40.
- A second film on the final stack, with the lessons applied, should cost about **$190–220 to a first complete cut**
  (about $3 a shot), plus about $60–70 per round of owner notes (estimates; the last section also prices other
  lengths).
- Money is not a gate: the owner approves budget needs [O124] and wants models picked for quality, paid ones
  included while prototyping [S4] ("Who decides spending"). Keep per-unit budgets with headroom and report spend in
  every round log and round report (`case/12-review-loop.md`, "The round report"). Once money stopped being asked
  about, time, memory and the one-hour storage token were the limits.
- A first complete cut takes about one working day on the API path; Tianmu's retake day ran 10:05 → 23:55 UTC, with
  about 2.5 h lost waiting for a storage token and many memory kills.

## Where the numbers come from

| Source | Covers | Notes |
|---|---|---|
| `compare/**/journal/spend.json`, summed by `spend.py` (de-duplicated by attempt id; saved as `store://experiments/tianmu_compare_overview@1/tools/compare/spend.<hash8>.py`) | 13 Dec comparison | Saved in `store://experiments/tianmu_compare_*@1/` |
| Version notes `notes/CHANGES.md` of `tianmu_full_gpt-image-2.6@1–14` and `tianmu_full_nano-banana-3@1–5` | 14 Dec key-frame rounds and full films | Per round: frames changed / made / cost |
| `store://experiments/tianmu_full_gpt-image-2.6@20/journal/{attempts,spend,accepted}.json` | 16 Dec retake only (first request 10:07, last 21:35) | 443 requests, $374.86. 442 rows are `price_is_estimate: true`; the one `confirmed` row is $0 |
| `notes/ROUNDS.md` and `decisions.md` (same version) | Round spend, including charges made outside the journal | Lip-sync comparison, restore, upscaler test |
| Phase notes `extract/p1`–`p6` in `store://experiments/film_studio_skill_sources` (latest version) | Everything above, with times | — |

To rebuild the per-round table from a journal, bucket the spend rows by the attempt's `created_at`:

```python
import json, collections, datetime
a = json.load(open("journal/attempts.json"))            # dict: attempt id -> attempt
by = collections.defaultdict(float)
for r in json.load(open("journal/spend.json")):          # list of spend rows
    t = a[r["attempt_id"]]["created_at"]                 # epoch seconds
    hm = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%H:%M")
    by[(hm, r["route"])] += r["amount"]                  # then group the times into round windows
```

## Totals

| Phase | Date | Charged (USD) | What it bought |
|---|---|---|---|
| Prototype | 12 Dec | 0 | Whole film on CPU (see `case/01-prototype.md`) |
| Model comparison | 13 Dec | 144.735 | 4 image models × 3 animation routes on one minute, 2 voices, 3 scores |
| Key frames and 12 full films | 14 Dec | ≈110.8 | GPT and NB3 key frames (12 + 3 review rounds), 118 Omni clips, Lyria and Gemini TTS for all cues and lines |
| Web app | 15 Dec | 0 | No paid retake was run |
| Retake: key frames + rounds 1–7 | 16 Dec | ≈361.7 | Journal $374.86 − $32.40 booked but not charged + ≈$19.3 outside the journal |
| **All** | | **≈617** | Plus unknowns: Gemini review and listening calls, LatentSync |

### Where totals disagree, and why

| Disagreement | Explanation |
|---|---|
| Comparison $144.735 vs $144.73 vs $141.42 | Rounding; $141.42 was the total at 19:56 before the FLUX D06 Seedance clip ($3.311) was bought on the owner's “Yes” [O033]. |
| 14 Dec first key-frame sets: $8.03 (spend table) vs $8.90 (GPT v1 $5.220 + NB3 v1 $3.676 in the version notes) | The gaps ($0.50 for GPT, $0.356 for NB3) equal the 8 frames per model bought in the comparison, so the version notes probably count those reused frames again. Inference; GPT@1's `CHANGES.md` would settle it. |
| Project total after 14 Dec: ≈$255.7 by adding vs $251.0 by `spend.py` | NB3's re-bought frames share attempt ids with the comparison, so the de-duplicating script drops them. |
| 14 Dec films: $97.48 vs “about $97.6” | Two counts of the same day; the TTS figure varies ($0.077–0.09). |
| 16 Dec journal $374.86 vs charged ≈$342.5 in the journal | $32.40 is Seedance-reference estimates booked on five imported P07/P08 takes that were made outside the studio (no charge). |
| Round 7: journal $85.55 vs “Charged in all about $68” (ROUNDS.md) vs ≈$70.4 | ROUNDS.md subtracts the $32.40 and adds the outside charges but leaves out the upscaler test (≈$2.30). |
| Studio ledger “fal_usd 249.014” vs journal fal $275.41 | The ledger was read at about 21:02, right after the first P08 import; four more imports ($26.40) were booked after it. |
| Failed requests booked as spend | P06 Omni $0.695 (cut off mid-send, reconciled as failed), P08 Seedance-reference $6.00 (failed), three Lyria takes $0.24. Whether the providers charged them is unknown; their bills would settle it. |
| Every journal figure | Estimates from list prices or reported token usage, never reconciled with a bill (`reconcile --charged` was never used). |

## Per model / route

| Route | 13 Dec | 14 Dec | 16 Dec journal | Measured unit price |
|---|---|---|---|---|
| `fal:gpt-image-2.6` | $0.504 (8 frames) | ≈$10.4 (sets + 12 rounds) | $13.59 (202 requests) | $0.06 + $0.008/ref = $0.068 with one reference |
| `gemini:gemini-nano-banana-3` | $0.36 (8) | ≈$3.8 | $0.05 (1) | ≈$0.045–0.053 (tokens) |
| `fal:flux-3.1` | $0.24 (8) | — | — | $0.03 |
| `gemini:gemini-omni-1.2-flash` | $18.586 (24 clips, 260 s) | $95.80 (118 clips) | $92.99 (115 requests) | list $0.0695/s; charged a little above list |
| `fal:seedance-2.5` (720p) | $124.872 (24 clips, 264 s) | — | $193.93 (34 requests) | $0.473/s, ≈$5.70 a request |
| `fal:seedance-2.5-1080p` | — | — | $16.30 (1) | $1.164/s |
| `fal:seedance-2.5-reference` | — | — | $51.60 (8; $32.40 of it not charged) | no list price; booked at a $0.6/s estimate |
| `gemini:gemini-3.8-flash-tts` | $0.013 (6 takes) | $0.077–0.09 (46 takes) | — (voices reused; ≈$0.02 re-voice outside) | ≈$0.002 a take; list doubles on 2027-01-01 |
| `gemini:lyria-3-pro-preview` + `lyria-3.5` | $0.16 (2 songs) | $1.60 (that day) | $6.40 (82 requests) | $0.08 a song |
| Outside any journal (16 Dec) | — | — | ≈$19.3 | Fairyland comparisons ≈$2; lip-sync comparison ≈$8.5; Omni lip takes $3.06; restore $3.16 + $0.21 stopped; upscaler test ≈$2.30; TTS re-voice ≈$0.02; chatterbox ≈$0.001 |

## Per stage

| Stage | Tianmu spend | Share | Notes |
|---|---|---|---|
| Model choice (comparison) | $144.73 | 23% | One-off; a second film can reuse the choice |
| Key frames and reference sheets | ≈$30 (13 Dec $1.10, 14 Dec ≈$13.3, 16 Dec $13.64, + ≈$2 outside) | ≈5% | Cheap: spend review time here, not money |
| Clips (Omni and Seedance image-to-video, 14 + 16 Dec, without the comparison) | ≈$399 | ≈65% | 14 Dec films $95.80 (replaced by the retake) + 16 Dec $303.2 |
| Speaking shots and lip sync | ≈$31 (Seedance reference $19.20 charged, incl. the failed P08 request; comparison ≈$8.5; Omni lip takes $3.06) | ≈5% | Only the $3.06 Omni takes ended in the film |
| Restore and upscaler test | ≈$5.7 | ≈1% | |
| Voice | ≈$0.13 | — | |
| Score | ≈$8.2 (13 Dec $0.16, 14 Dec $1.60, 16 Dec $6.40) | ≈1% | |
| Checks, mix, edit, storage | $0 provider spend | — | Gemini review calls not summed; storage about $0.02/GB/month (23.43 GB on 14 Dec) |

## Per round (16 Dec, from the journal)

| Round | Window (UTC) | Requests | Journal USD | What |
|---|---|---|---|---|
| Key-frame retake | 10:00–12:22 | 183 | 12.48 | 158 GPT frames, sheets and fixes ($10.58); 24 Lyria takes ($1.84); 1 NB3 fix ($0.05) |
| 1 · every shot animated | 12:22–13:27 | 61 | 49.22 | Omni first pass, incl. P06's cut-off request ($0.695) |
| 2 · Omni retakes | 13:27–14:30 | 73 | 46.32 | 30 Omni ($24.00); 3 Seedance-reference for P07/P08 ($19.20); 40 Lyria ($3.12) |
| 3 · Seedance for stubborn shots | 14:30–15:40 | 33 | 83.31 | 14 Seedance ($80.88); 1 Omni ($0.98); 18 Lyria ($1.44) |
| 4 · C04 and D02 | 15:40–16:43 | 6 | 34.87 | 3 Seedance ($18.45); D02 at 1080p ($16.30); 2 GPT still edits ($0.13) |
| 5 · full re-audit, sound, mend | 16:43–18:00 | 0 | 0 | Free work; Gemini listening not journaled |
| 6 · 12 paid retakes | 18:00–19:50 | 37 | 63.11 | Frames and end frames ($1.25), 10 Seedance ($54.40), 9 Omni ($7.47) |
| 7 · owner's notes | 19:50–23:59 | 50 | 85.55 | 24 GPT ($1.63); 14 Omni ($11.32); 7 Seedance ($40.21); 5 imports booked $32.40 (not charged). Outside: ≈$14.9 (+ upscaler $2.30) |
| **All** | | **443** | **374.86** | fal $275.41, Gemini $99.44 |

Round 6's split between frames and Seedance: `spend_r6.txt`'s own per-attempt rows and the journal both give $1.25
(18 GPT requests, $1.248) and $54.40 (10 Seedance, $54.395); the round log (`notes/ROUNDS.md`) says $1.70 / $53.94, a
slip in its prose. The totals ($55.64 on fal, $63.11 in all) agree. Running snapshots: $226.19 at 16:36 (fal $145.54, Gemini
$80.65); fal $201.18 and Gemini $88.12 after round 6.

## Estimates against actuals

| Item | Estimate | Actual | Why it moved |
|---|---|---|---|
| Comparison | $142.56 planner at list → $144.70 on real lengths | $144.735 | Clips are asked as `ceil(needed + 0.2)` s |
| Omni, one comparison set (6 clips) | $4.52 | $4.638–4.66 | Charged a little above list (D06 7 s: $0.50 vs $0.487) |
| Seedance, one comparison set | $30.75 | $31.218 | Asked seconds about 1 s longer than first assumed |
| Gemini TTS, 6 takes | $0.18 ($0.03/line catalogue) | $0.013 | Priced from tokens |
| Lyria, a song | $0.08 | $0.08 | — |
| Omni, 59 full-film clips | $47.33 | $47.902 (GPT), $47.899 (NB3) | Above list |
| 14 Dec sound | “about $2” quoted; $3.26 list | ≈$1.68 | TTS from tokens |
| 14 Dec full films | ≈$102 approved (2 sets) | $97.48 | — |
| 16 Dec plan at 10:10 | images 63 ≈$4.18; Omni ≈$48; Seedance × 2 for P07/P08 ≈$13.2; music 24 takes ≈$1.92; an earlier draft (before the audit added shots): “about $40–50, cap $50” | 60 frames $4.11; round 1 $49.22; P07/P08 $19.20 (not used in the end); 24 takes $1.84; the day ≈$361 | The plan priced one pass. 21 of 60 clips failed review; 15 shots moved to Seedance at about 7× Omni's price; two owner-note rounds followed |
| D02 still edit + new clip | ≈$7 quoted | ≈$0.07 edit + one Seedance take (≈$6.6) | — |
| Restore every clip | ≈$14 | $3.16 (13 clips only) | Memory, not money, stopped it |

## Charges above list, and money booked that was not charged

- **Omni** is priced from the tokens Google reports, and that came out slightly above the list price every time
  (≈1–3%). With per-set budgets set at list, D07 was held in the comparison. Give every unit 1–3% headroom.
- **Seedance** charges list × asked seconds. The studio asks `ceil(needed + 0.2)` s, so plan on whole extra seconds.
- **Seedance reference** has no list price. The film's `prices` entry booked it at $0.6/s, “above fal's image-to-video
  price at 720p (0.473/s); to be replaced by the charge seen”. It was never replaced.
- **Imported takes** were booked at the route's price ($32.40 for five P07/P08 imports made outside the studio).
  Book imports at $0 and record the outside cost where it really arose.
- **Spend outside the journal** (comparisons by script, restore, upscaler tests, lip-sync trials, Gemini review calls)
  appears only in round logs. Log every outside charge in `ROUNDS.md` with its receipt.

## Who decides spending

The owner's standing words: “I approve all the budget needs. Don't worry about budget.” [O124]; and on 17 Dec, about
paid models: "We should allow to use paid models (e.g., gemini) for prototyping. If the goal loop specifies certain
quality target, and only paid model can achieve, an agent should exercise the agency to pick the model. Ultimately,
it's the quality that makes the most importance." [S4]. The agent picks the route; the owner sees the spend.

Before [O124], Tianmu's money was asked for phase by phase. The table is that history: two questions were never
answered, and runs stalled when a cap was hit.

| When | What was asked | The owner's answer | Caps that applied |
|---|---|---|---|
| 12 Dec | Funding note: vidIQ MAX $49/month or HF credits ≈$30–40 | Never answered | $0 spent |
| 13 Dec 18:09 | A ≈$5 live pilot | “Merge to main, skip the pilot for now” [O018] | — |
| 13 Dec 18:20 | Comparison options $10 / $37 / $77 / $143 | “Proceed with full picture grid” [O021] | Per-set folders, e.g. klein: gemini $4.75 / fal $31.23 |
| 13 Dec 18:53 | Raise $143 → $145 after re-measuring | “Yes” [O033] (21:03) | The last clip was held at $141.42 until then |
| 14 Dec 07:16 | Round 2 key frames (≈$1.35 + $0.50) | “Yes, do both, including the heaven sequence tone-down.” [O038] | GPT folder cap $6.20 → 7.20 → 8.00 → 8.40 → 9.90 (12 frames stalled until raised) |
| 14 Dec 09:05 | Full films (≈$150 for 3 sets + ≈$2) | “Alright I think we're ready to start taking the full film for GPT and NB 3 versions.” [O050] | Read as ≈$102 for 2 sets; GPT gemini $50 / fal $10.4; NB3 gemini $54.2 |
| 16 Dec 09:37 | Up to $100 / $60 / free only | Not answered | fal $60 |
| **16 Dec 10:00** | Price the paid retakes | **“Price the paid retakes and ask for approval --> I approve all the budget needs. Don't worry about budget.” [O124]** | Total $260 at first; fal $150 / total $350 (time of raise unclear); 16:08 Gemini $200 / fal $250 / total $450; ≈21:03 fal $400 / total $600 when a P07 import hit the fal cap at $249.01 |
| 16 Dec ≈16:05 | D02: edit the side falls (≈$7) | “Edit side falls (Recommended)” | — |
| 16 Dec 20:13 | Round 7 fixes | Started without waiting for the “start now?” answer, citing [O124] | — |

**How spending works.**

1. Pick the route the result needs, paid ones included while prototyping [S4]. Where the need is the same as
   Tianmu's, its final stack is the measured choice (`case/02-models-and-routes.md`).
2. Price the work with `produce plan --items`, then set `production_approved: true`, the budgets per unit and
   `budget_usd` in `production.json` for the work you are about to run: the code sends nothing without them. Lengths
   are estimates until the voice is measured; plan again then.
3. Report the spend in every round log and round report: what was spent, on what, and the running total.
4. A single step that would cost several times a usual round (≈$60–70 on Tianmu) is worth a line to the owner
   before it starts, as information, not as a question.
5. Keep budgets per unit (`gemini_usd`, `fal_usd`) and an overall `budget_usd`. Raise them together, or runs stall
   silently.
6. A request is sent once: no automatic retries, no fallback to another model. An unknown outcome is settled with
   `produce reconcile`, never re-sent.
7. Reconcile with the providers' bills at the end of a film (`reconcile --charged`). Tianmu never did.

## Time

### Per stage (API path, Tianmu measurements)

| Stage | Time |
|---|---|
| Key frames, 83 per model | ≈14 min (GPT), ≈20 min (NB3), both at once |
| Retake key frames, 60 GPT frames + sheet | about 10 min (10:05–10:14, with set-up) |
| Gemini TTS, 44 takes | ≈3 min; Whisper check a few minutes per pass |
| Lyria, 2 × 11 cues | ≈12 min |
| Omni clips | 40–100 s each; 55 clips in 45 min; 118 clips (2 models in parallel) in ≈55 min |
| Seedance clip | ≈3 min; four 6-clip passes ≈13 min |
| Reviewer subagents, first verdicts | 15–25 min after launch per batch of 7–10 shots |
| Every-frame measurement (`frames.py`) | 513 s for the film |
| Nine-reviewer full-film audit | ≈36 min (09:04–09:40); ≈20 min in round 5 |
| Mend tool written and 19 clips mended | 24 min |
| Restore, 13 clips, 4 runs in parallel | ≈27 min |
| Mix | ≈1–3 min when memory allows; round 7 lost 16 min to five memory kills |
| Full render | 23 min (14 Dec, 1,392 s); 9 min one-pass (round 6); 17 min (round 7); a changed 30 s part ≈2.5 min with `--jobs 2` |
| Save + `verify --download` | 5 full films (8.7 GB) uploaded in ≈3 min; a round's two versions in 2–10 min |
| Local face acting (14 Dec, 2 models × 2 voices) | ≈3 h, including a kill at the 2-hour background limit |

### Per day and per round

| Work | Window (UTC) | Wall clock |
|---|---|---|
| CPU prototype to v1 / v2 | 12 Dec 06:40 → 16:35 / 20:43 | ≈10 h / ≈14 h |
| Storage | 13 Dec 09:29–11:08 | 1 h 40 |
| Model routes and three reviews | 13 Dec 11:15–18:08 | ≈7 h; the owner: “Why does the simple ask of adding multiple model support take so long to execute? What were you doing this whole time?” [O016] |
| Comparison | 13 Dec 18:15–21:20 | ≈3 h |
| Key-frame rounds (GPT v1–v12) | 14 Dec 06:26–09:01 | 2 h 35 |
| Sync to the bucket before spending | 14 Dec 09:05–10:08 | ≈1 h |
| 12 full films | 14 Dec 10:09–13:55 | 3 h 46 |
| Full-film audit | 16 Dec 09:04–09:40 | 36 min |
| Retake key frames | 16 Dec 10:05–12:22 | 2 h 17 |
| Round 1 | 12:22–13:40 | ≈1 h 20 (incl. a token wait to save v15) |
| Round 2 | 13:27–14:30 | ≈1 h |
| Round 3 | 14:30–15:50 | ≈1 h 20 |
| Round 4 | 15:40–16:27 | ≈47 min |
| Sound round (in parallel) | 14:18–16:53 | ≈2 h 35 |
| Round 5 (re-audit, effects re-sync, v17) | 16:43–17:18 | 35 min |
| Round 6 | 18:01–19:02 (free fixes from 17:19) | ≈1 h (paid part 18:02–18:34) |
| Round 7 (audit from 19:04, then fixes to render) | 19:02–22:44 | ≈3 h 40 |
| Round 7 save | waited 21:12 → 23:35 for a token; saved 23:37; v20 verified 23:55 | 2 h 23 lost |

**What cost time, in order:** waiting for the one-hour storage token (it expired at least four times on 16 Dec alone;
`HOURS=12` in `scripts/setup_storage.sh` cannot help a project with no organization above it: see 15, "Tokens
and access"); memory kills of the mix,
mend and grade steps (the 13.35 GiB limit counts the RAM disk); the 2-hour background-task limit; reviewing a cut that
was already superseded.

## What a second film should cost

**Estimate**, not a measurement: Tianmu's measured unit prices and pass rates, with this skill's lessons applied
(reference sheet first; per-model prompts from the start; reroute after two failures; no 1080p retries; Omni lip takes;
restore every clip). Same stack, about 62 shots, about 11.5 min.

| Item | Estimate | How it is computed |
|---|---|---|
| Reference sheets, ≈85 key frames, two review rounds | $10–15 | $0.068 a frame; Tianmu's retake used 158 requests ($10.58) for 81 frames, sheets and fixes |
| Omni first pass, ≈60 clips | ≈$50 | $0.81 a request; round 1 cost $49.22 |
| Omni whole-prompt rewrites for ≈35% of shots | ≈$17 | 21 shots × $0.81 (first-pass failure rate 21/60) |
| Seedance for 12–15 shots, ≈1.3 takes each | $90–110 | $5.70 a request; rerouted first takes passed on 10 of 12 shots |
| Speaking shots: Omni lip takes + speech-to-speech | ≈$5 | 4 takes cost $3.06; conversion ≈$0.001 |
| Restore every clip (Starlight ×1) | ≈$14 | $0.02/s × ≈690 s |
| Voice | $0.1–1.5 | ≈$0.002 a take measured; $0.03 a line catalogue; doubles from 2027-01-01 |
| Score, 12 cues × 2 routes × 2–3 rounds | $4–7 | $0.08 a song; Tianmu 82 requests $6.40 |
| Gemini review and listening calls | unknown | Never summed in Tianmu; sum `usage` in the saved answers to settle it |
| **First complete cut** | **≈$190–220** | |
| Each round of owner notes after that | ≈$60–70 | Tianmu rounds 6 and 7: $63.11 and ≈$68 |

**The estimate to give:** about **$360** for the first cut plus two rounds of notes (the aim in 19's metrics), and
about **$450** with a third round and the 1–3% above-list headroom. A comparison of models is extra, and needed only
where the new film's needs differ (Tianmu's was $144.73).

### Pricing another length (estimate)

Tianmu's text was 45 lines of verse (22 units, 285 characters). It became 62 shots and 692 s of film (11.5 min with
the titles and cards): about 1.4 shots and 15 s of film per line, 10.5 s a shot, 5.4 shots a finished minute.
Untested for prose. There, don't count raw sentences: split the text into parts first (04, step 1: a clause short
enough for one shot), then shots ≈ parts + beats (title, cards, pauses) and film ≈ shots × 10.5 s. By characters:
285 characters gave 692 s, about 2.4 s of film a character; use it only as a check. If the two estimates differ by
more than a third, look at the split again, and price the longer one.

| Per shot, by route (Tianmu's unit prices) | Per shot |
|---|---|
| Key frames, sheets and fixes (GPT Image 2.6, $0.068 a frame) | ≈$0.16–0.24 |
| Omni first pass ($0.81 a request) plus whole-prompt rewrites for ≈35% of shots | ≈$1.10 |
| Seedance 720p for ≈1 shot in 4–5 ($5.70 a request, ≈1.3 takes each), averaged over all shots | ≈$1.40–1.80 |
| Restore ($0.02/s × ≈11 s of clip) | ≈$0.22 |
| **A shot, to the first cut** | **≈$2.90–3.40** |

Add about $10–14 a film for the speaking shots, the voice and the score. A first cut then costs about **$16–18 a
finished minute** plus that, and each round of notes about $5–6 a finished minute (Tianmu's $60–70 over 11.5 min,
if notes grow with length). For example: 5 minutes ≈ 27 shots ≈ $90–105 to a first cut; 15 minutes ≈ 81 shots ≈
$245–290. Gemini's review calls are left out of every figure here (unknown; see the table above).

**Time to a first complete cut**: about one working day of wall clock on the API path, if the owner is on hand for key
frames and the storage token lasts: key frames and their review 2–3 h; voice and score with gates ≈1 h; clips, reviews
and reroutes 4–5 h; mend, restore, grade, mix and render ≈1.5 h; save and verify ≈15 min per round. Each owner-note
round then takes 2–4 h.

## Pointers

- Journals: `store://experiments/tianmu_full_gpt-image-2.6@20/journal/spend.json`, `attempts.json`, `accepted.json`;
  `…@20/notes/ROUNDS.md` (“Spend recorded in the journal”); `…@20/production.json` (`budgets`, `budget_usd`,
  `prices`).
- 14 Dec costs per round: `store://experiments/tianmu_full_gpt-image-2.6@1/notes/CHANGES.md` … `@14`;
  `store://experiments/tianmu_full_nano-banana-3@1/` … `@5`; `store://experiments/tianmu_full_sound_gemini-tts_lyria@1/`.
- Comparison costs: `store://experiments/tianmu_compare_overview@1/` (`out/README.md` cost table) and each set's
  `notes/README.md`.
- Code: `studio/plan.py` (estimates), `studio/journal.py` (reservations, spend, reconcile), `studio/models.toml`
  (prices with `evidence_date`, `evidence_source`), `python -m studio.produce plan|status|reconcile`.
- Related: `case/02-models-and-routes.md` (unit prices per model), `case/20-dead-ends.md` (money spent on approaches that were
  dropped).
