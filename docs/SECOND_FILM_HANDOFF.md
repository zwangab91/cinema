# Hand-off: a short second film, to test the studio end to end

Written on 18 December 2026, at the end of round 13, for a new session that the owner starts. This is step 7 of the
plan given to the owner that day ("Proceed with Steps 1 - 6, then draft a hand-off doc for Step 7, which I'll execute
in a separate session.").

## Why this film

Round 13 turned the parts of Tianmu's pipeline that lived in scratch scripts into studio commands, with tests. They are:

- the review loop: `studio.fixes`, `studio.review`, `studio.rounds` and `studio.produce drive`;
- lip sync as a stage: `studio.lipsync`;
- one spend ledger: `studio.ledger`;
- film records that always load, and exports made fresh at every save;
- a site that shows the film with its fixes and has no broken Run button;
- docs that match the code.

All of it was tested offline only: fakes for the providers and the bucket, and a small demo film. A short real film,
made from start to end in a fresh session, is the test that it works. The film is the means; what this session
brings back is a list of what did and did not work.

## Before the session (the owner)

1. **Merge round 13 to main.** A new session checks out the default branch. Round 13's commits are on
   `claude/hopeful-brahmagupta-b7oely`.
2. **Use the environment "Cinema".** It has the three network secrets: Gemini, fal and storage.
3. **Make a storage token that lasts the day:** `HOURS=12 scripts/setup_storage.sh` (`docs/STORAGE.md`). If the
   project gives only one hour, the session will need a new token at each save.
4. **Optional:** add `films/chunwang` to the site's `STUDIO_FOLDERS`, or leave that setting unset, so that the film
   shows in the Library.

## The ask (paste this into the new session)

> Make a short photoreal film of 杜甫《春望》 (about 3 minutes; the slug is `chunwang`) with the cinema studio in this
> repository. Follow the film-studio skill (`.claude/skills/film-studio/SKILL.md`, then `checks.md`, then
> `reference/00-quickstart.md`), and read `docs/SECOND_FILM_HANDOFF.md` first.
>
> Use the studio's own commands at every stage:
> - the review rounds: `studio.fixes`, `studio.produce drive`, `studio.review` and `studio.rounds`;
> - the lip-sync stage for Du Fu's one line on camera: `studio.lipsync`;
> - the spend ledger: `studio.ledger`.
>
> Write no scratch script that does a job one of these commands does.
>
> Keep a detailed record of every round in Google Cloud, as CLAUDE.md says. The film saves as `films/chunwang`. Its
> review record saves as `experiments/chunwang_review`.
>
> Anything that does not work as the skill, the docs or the code says is a finding. As you go, write it down with its
> evidence in `notes/FINDINGS.md` in the film's work folder, work around it, and carry on.
>
> Spend up to $80 without asking; report the spend each round.

## What I propose for the film

The owner can change any of these when pasting the ask.

| What | Proposed | Why |
|---|---|---|
| Text | 杜甫《春望》 (8 lines, 40 characters) | Short. A different poet, lead and mood from Tianmu. Round 12's walk-through already planned it offline (a synthetic `film.py`, slug `chunwang`) |
| Length | 2.5 to 4 minutes, about 20 to 28 shots | Long enough to go through every stage and two review rounds; short enough for one working day |
| Speech on camera | One line by Du Fu, for example "长安，又是春天了。", said by Omni and converted to the narrator's voice (`lipsync=dict(voice="convert", ...)`) | The only way to test the lip-sync stage end to end. The narrator is Du Fu, so the voice must match |
| Lead | Du Fu, written into the `LIBAI` fields (see "Known limits") | The `CAST` table is not built yet |
| Rounds | At least two: the first review of the cut, then one round of the owner's notes | Two rounds test the round log, the old copies and the saves twice |
| Budget | $80 cap; about $45 to $60 expected | See "Cost" |

## Cost (an estimate, at the prices in `studio/models.toml` as of December 2026)

| Item | How many | Price | About |
|---|---|---|---|
| Reference sheet and key frames, GPT Image 2.6 (`fal:gpt-image-2.6`) | 1 sheet + about 26 frames × 2 takes | $0.06 + $0.008 per reference picture | $4–5 |
| Clips, Gemini Omni 1.2 Flash | about 24 × 8 s, plus about 40% retakes | $0.0695 a second | $19 |
| Clips moved to Seedance 2.5 after two failures | up to 3 × 8 s | $0.473 a second | up to $11 |
| The speaking shot: two Omni takes, one voice conversion | 2 × 8 s; about 4 s converted | Omni by the second; $0.015 a minute converted | $1–2 |
| Narration, Gemini 3.8 Flash TTS | about 10 parts × 2 takes | about $0.03 a line | $1 |
| Score, Lyria 3 Pro and Lyria 3.5 | 2 cues × 2 routes | $0.08 a song | $0.3 |
| Restore (fal Topaz) of soft clips | up to about 180 s | $0.02 a second | up to $4 |
| A model watching each clip (`review gate --look`) | about 40 looks | about $0.04 each | $2 |
| **All** | | | **about $45–60** |

## The order of work, with the new commands

Use `reference/00-quickstart.md` for every stage. The new parts are:

- **The script.** Write `films/chunwang/film.py` from `tests/demo_film.py` and `films/tianmu/film.py`. Give the
  speaking shot `say=(...)`, `vo=...` and `lipsync=dict(voice="convert", voice_desc="...")`. Then measure its
  phrases once the narration exists: `python -m studio.lipsync phrases films/chunwang <SHOT> --round 1 --by agent
  --note "..." --write`.
- **Each round:**
  1. Open it: `python -m studio.rounds start films/chunwang --round N --title "..."`. Write the owner's words and the
     decisions into `notes/rounds/rN.md`.
  2. Change the film only with `python -m studio.fixes shot|value|cue films/chunwang ... --round N --by <who> --note
     "..."`. Never edit `film.py` by hand once review has started.
  3. Make the clips: `python -m studio.produce drive films/chunwang --only video --max-new-jobs 6 --gate N --look`.
  4. Record each eye verdict: `python -m studio.review verdict films/chunwang <SHOT> --round N --by eye1 --verdict
     use|trim|fix|retake ...`. Then `python -m studio.review summary films/chunwang --round N` lists what is left.
  5. Take the site's verdicts once the owner has marked shots in Watch:
     `python -m studio.webapp notes films/chunwang --draft --json > site_edits.json` (leave out `--draft` once the
     owner has saved a version), then `python -m studio.review from-site films/chunwang --round N --edits
     site_edits.json`.
- **The speaking shot.** Once its take is accepted, run `python -m studio.lipsync line films/chunwang <SHOT> --round N
  --by agent --note "..." --voice convert`. After any later mend, run `lipsync remend` (a retime keeps the clip's
  timing, but one that replaces a once-a-second mend takes its 25/24 stretch away, so run it then too). Check it
  with `lipsync score` and by eye.
- **Money.** Run `python -m studio.restore` for soft clips; it books each call itself. Each round, report the output of
  `python -m studio.ledger show films/chunwang`. At the end, if the owner can export the fal and Gemini bills as CSV
  (`request_id,amount_usd,date`), run `python -m studio.ledger reconcile films/chunwang --bill FILE.csv`.
- **The end of each round:**
  1. Rehearse on the fake bucket: `python -m studio.rounds save films/chunwang --round N --ref films/chunwang
     --review-folder <dir> --review-ref experiments/chunwang_review --what "Round N: ..." --transcript <session>.jsonl
     --rehearse`.
  2. Run the same command without `--rehearse`. Then run `python -m studio.rounds check films/chunwang`.
  3. Report the two version numbers it prints.

  The session's transcript is the newest `.jsonl` under `~/.claude/projects/`. The command writes only a scrubbed
  record of it.

## What to test, and when it passes

| Round 13 step | What the film must exercise | Passes when |
|---|---|---|
| 2: lip sync | Phrases, the Omni take through the journal, `line --voice convert`, the re-timing to the mend's gaps (`remend`), `score` | The take is booked on the Omni route, the line is in the narrator's voice, and the mouth score and an eye check agree |
| 3: the review loop | Every change through `studio.fixes`; gates; eye verdicts; `drive`; `rounds log`, `save` and `check` | No scratch script. Each round's log, old copies, two saves and both `verify --download` runs come from the commands |
| 3: film records | Pull the latest version into an empty folder (`python -m studio.store pull films/chunwang --work DIR --film-dir DIR2`) and load the film | It loads, with its fixes |
| 4: one film the site reads | Open the film on the site after a round with fixes | The site shows the fixed prompts and look, and the saved `shots.json` matches `python -m studio.cli export` |
| 5: one ledger | `ledger show` each round; `reconcile` at the end if the bills can be exported | Every paid call is in it. Reconciled, the totals are within a few percent of the bills |
| 6: runner and docs | The site's Queue with no runner; `python -m pytest -q tests/test_docs.py` | No Run button that fails; the docs test passes |

## Known limits going in (not bugs to report)

- **The lead is still the `LIBAI` fields.** Write Du Fu's description into `LIBAI` and ask for his sheet as
  `image:REF_libai`, with `libai=True` on his shots (`reference/19-scaling-playbook.md`, "Before film #2", item 2).
- **The reference-audio speaking prompt still says "in Mandarin"** (`plan.py`, `SPEAKING`). That is fine for this
  film. The lip-sync stage takes `language` from the shot or the film's `LANGUAGE`.
- **Cloud Run is not deployed**, so runs happen in the session, not from the site.
- **None of the new commands has run on a real film.** Expect findings. That is the point of the film.

## What to bring back

- The film's versions: the work folder and the review record, each with `verify --download`. Also the cut, shown to
  the owner in the site.
- `notes/FINDINGS.md`. For each finding: what happened, the evidence, what it cost in time or money, and the fix it
  suggests.
- The spend by route from `studio.ledger show`, set against the estimate above.
