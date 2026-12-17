# 16 · The review web app: watch, note, retake

> **Reference: the studio's tools.** How the cinema studio's commands, files and services worked after Tianmu (Dec 2026), with Tianmu's experience of them. The code is the authority: where this page and the code disagree, trust the code and correct the page.

> **Read this when** you set up the studio site for a new film, read the owner's notes from it, run the retakes they
> asked for there, deploy it, or change its UI.
>
> **Contents:** What it is for · Inputs and outputs · How it is built (API) · The pages · Checkpoints · Retakes from
> the site · Deployment on Vercel, sign-in and storage access · The Cloud Run runner (written, never deployed) · UI
> lessons · Checks · What went wrong in Tianmu, and the fix · Cost and time · Scaling to many films · Pointers

**In short**:
- The studio site (private, on Vercel) is where the owner watches a saved version of a film scene by scene and frame
  by frame, gives each shot a verdict and a note, and saves the notes as the film's next version. It was asked for
  because it "can help me visualize & debugging scene by scene, frame by frame" [O064].
- Its rail follows the film's pipeline: 01 Story → 02 Cast & Look → 03 Key frames → 04 Clips → 05 Sound → 06 Watch,
  then Queue and Files, then a Google Cloud panel (Sync, Browse, the version on screen). It is modelled on the owner's
  Paperwing Studio app [O064] [O094].
- Notes live in a draft (`site/edits.json`), and Sync makes a new version. Versions are never changed or deleted.
  Read the owner's notes with `python -m studio.webapp notes <area>/<film>[@N] [--draft]`.
- A retake asked on the site is an *ask* with a route, the written prompt and a price. Run it with
  `python -m studio.webapp apply <area>/<film> --draft --work <folder>` (a dry run), then again with `--yes`. On Vercel
  the run button answers 501 with that command, because the Cloud Run runner was written but never deployed.
- Keep the UI simple: "Make sure to balance simplicity / minimalism, don't make the tool overcomplicate / too steep of
  a learning curve / not useable." [O072]. Drop any control whose job another one already does [O105]. Mock up a
  change of taste before building it; the owner rejected two strip restyles within 14 minutes [O111].

## What it is for

Before the site, each review round went to the owner as a private report page (a claude.ai artifact): the key-frame
rounds of 14 Dec, and a films page with one player and switches for image model, voice and score ("Show me the full
films in a report" [O061]; "Add a thumbnail to the films page" [O062]). Report pages keep no notes and no versions,
while a cut has 62 shots, 88 key frames and about 16,600 frames. The owner asked:

> “Can you build the same web app ([address left out]) and checkpoint saving / loading / versioning support as the
> paperwing studio (code: [address left out]). This can help me visualize & debugging scene by scene, frame by frame.
> Please publish the code only in your own repo [address left out] and don't mess up with the paperwing's repos.”
> [O064]

Rule kept throughout: nothing of Paperwing's (repositories, Vercel project, bucket, service account, identity pool) is
written to. The cinema site has its own.

What the owner did on it, in Tianmu:

- Watched each cut and stepped to the frame they meant. From round 5 on, their notes came as screenshots of the Watch
  page, whose overlay names the shot, the time in the shot and the frame ("B03 · +3.18 s · shot frame 76", "frame 4756
  / 16667"). That pins every note to an exact frame of an exact version ("/16667" is film v17's frame count) [O170].
- Compared versions and takes, picked another take, and asked for retakes with a price.
- Read which file feeds which step (01–06 heads, Files), after asking what role film.py, screenplay.md, shots.json and
  clip_prompts.json play [O094].

<!-- media: id=o170-watch-frame kind=owner-picture file=p69_a3c8b1b1e69b.webp caption="A note pinned to a frame: the Watch page names the shot, the time in it and the frame of the cut (B03, film v17) [O170]" -->
*Media:* [the owner's picture p69](../media/owner/p69_a3c8b1b1e69b.webp) — A note pinned to a frame: the Watch page names the shot, the time in it and the frame of the cut (B03, film v17) [O170] <!-- media-links -->

## Inputs and outputs

| Reads | Writes |
|---|---|
| Version records in the bucket: `films/<id>/versions/<n>.json` and the same records as plain files; `experiments/<id>/…` | the draft `renders/drafts/<area>/<film>.json` (each autosave replaces only the generation the page read; a second window gets 409, "reload") |
| `film/film.py` (read with `ast` only, never run), `timeline.json`, `voice/voice.json`, `score/score.json`, `journal/*.json`, `production.json`, `notes/prompts.json`, `notes/clip_prompts.json`, `stills/prompts.json` | a new version on Sync: the parent's objects plus a new `site/edits.json`; nothing else is uploaded |
| media through signed links: key frames, clips, voice and score takes, renders under `renders/…` | the lock `renders/locks/<area>/<film>.json` (Golden Master) |
| `studio/models.toml` (routes and prices for estimates) | asks, picks, grades and levels inside `site/edits.json`, run later by `apply` |

`site/edits.json`, format 2 (format 1 is still read):

- a note on the film and a note on the look;
- per shot: a note, a verdict (keep / fix / retake), proposed key-frame and clip prompts, a picked key frame and clip
  (`still_pick`, `clip_pick`), and a grade (ASC CDL `{slope, offset, power: [r, g, b], sat}`);
- per line (`voice`), cue (`cues`) and character (`cast`): note, verdict, `pick`; a cue's `gain` (−24 to +12 dB); a
  character's tagged `shots` (the whole list; `[]` untags all);
- `marks` (frame marks with up to 60 drawn strokes; the site no longer makes them, old ones are kept);
- `asks`: `{id, kind: image|video|speech|music|sheet, target, route, prompt?, delivery?, takes 1–4, note?, added,
  done?}`. `prompt` is the text as written, never as sent; the plan wraps it as it wraps its own. A malformed ask is
  left out, and the save answers with `warnings`.

## How it is built

- **Pages:** React 19, Vite 8, Tailwind 4 in `studio/ui/` (dependencies react, react-dom, lucide-react; scripts `build`
  and `dev` only). The rail is one config file, `studio/ui/src/work/steps.ts`; the file roles are
  `studio/ui/src/work/files.ts`. `scripts/build_site.sh` builds into `studio/ui/dist`.
- **API:** `studio/webapp/hosted.py`, standard-library Python. One handler serves the Vercel function `api/studio.py`
  and the local server `python -m studio.webapp`.
- **The film view:** `studio/webapp/films.py` (`FilmView`) turns a version into shot-by-shot data. It reads film.py
  with `ast` only (`films.constants`, `films.shot_calls`), so nothing from a film runs on the server, and nothing the
  site serves imports numpy, PIL or torch. `studio/webapp/stages.py` adds lines, cues, cast and routes;
  `studio/webapp/desk.py` keeps drafts and checkpoints.
- **The takes index** (`GET /api/takes/<area>/<film>`): every take of every slot (`speech:u05`, `music:M3`,
  `image:B11`, `image:REF_libai`, `video:B11`, `part:5a`) across the film and its experiments, newest first, each bucket
  object once. A cold build stops after 25 s or 400 version records and answers `partial: true`; asking again reads on.
- **Media:** `/api/media/<object>` answers a signed-in browser with a 302 to a V4 signed link (valid up to 12 h,
  reused for 6 h), signed by the store's service account itself (`signBlob`). Media never pass through the function.
  Drafts and locks are never handed out. Locally the bytes are streamed with Range support.

### API

```
GET  /api/me | /api/library | /api/cards | /api/versions/<area>/<film> | /api/film/<area>/<film>[?version=N]
GET  /api/record/<area>/<film>?key=K[&version=N] | /api/raw/<area>/<film>[?version=N]   (raw: machines, read token)
GET  /api/media/<object> | /api/takes/<area>/<film>[?slot=S|kind=K] | /api/run/<area>/<film>
POST /api/run/<area>/<film> {budget, dryRun, dependents?} | {cancel: true}
POST /api/login {password} · /api/logout
POST /api/<act>/<area>/<film>   act = save | commit | discard | continue | rebase | restore | promote | lock
```

Writes and sign-ins are accepted only as JSON from the site's own origin.

## The pages

**Library** ("Saved Productions (N)", Films then Experiments, as Paperwing's Google Cloud Library): one card per film
with the first shot's key frame as poster, its folder, title in both languages, a count line (`62 shots · 62/62 key
frames · 62/62 clips · 1/3 cast · ZH · EN · <date>`), Open in Google Cloud, History, the lock, and Load from Google
Cloud. **History** lists versions newest first, the draft on top, each saying where it came from, with the
experiments under the film.

**Workspace**, one version. The rail is the pipeline in the order the film is made, each step with its count:

| Step | Holds | Made from |
|---|---|---|
| 01 Story | Storyboard (acts, shots, key frame, line in both languages, cast, verdict, the picture text sent to 03, the motion text and camera sent to 04); Screenplay; Breakdown (one row per shot, CSV) | `film/film.py`, by hand |
| 02 Cast & Look | each character's sheet, the key frames drawn from it, the shots tagged to it, its lines; the texts every prompt is wrapped in (and which are never sent); the colour script; grades as `.ccc` | 01's character texts |
| 03 Key frames | per shot: the prompt sent, once (the shot's text in full, the look folded), what went with it (sheets, an edited frame), the model and cost → the frame; or a contact sheet | 01, 02 |
| 04 Clips | per shot: the key frame, the length (from 05), the prompt sent, the model → the clip | 03, 01, 05 |
| 05 Sound | Voice (each line with the transcription's verdict on each take), Music (each cue on a lane of the cut, played with the picture; cue sheet CSV), Subtitles (reading speed: Chinese 9, English 20 characters a second; 0.83–7 s on screen; `.srt` download) | 01's lines and cues |
| 06 Watch | the render, stepped frame by frame (its animatic while it has none); the strip; Compare; Tracks (EDL CMX 3600, OpenTimelineIO); the Scene reel (shot tracker) | everything above |

Each step's head says what it is for, what it is made from and what uses it; "Files and requests" (folded) links the
input files, the files made and the records of the exact requests. Every item is the same card (`ItemCard`): the take
in use, a plain status (OK, Needs fix, Retake requested, New take ready), **Use another take**, **Retake…** and
**Details** (prompts as sent, ratings, model, cost, notes).

**06 Watch** in detail: ← → one frame, Shift ± one second, space plays, `[` `]` the shot before or after, with the
timecode, the film's frame number, the shot and the frame in it. Under the picture runs a strip of the cut, zoomable to
16×: the acts, then every shot's key frame side by side like a 卷轴 (juanzhou, a handscroll), with a bar for the
verdict and a dot for a note; hovering shows the shot larger with its place and line. The strip's header steps through
shots to fix, shots with a new take, or shots with notes. Beside the picture (under the strip below 1280 px) is the
shot on screen: its name (which opens the shot), line, verdict and note.

<!-- media: id=p65-watch kind=owner-picture file=p65_0dbce20929d0.webp caption="The Watch page on a version with no render: the animatic, the frame counter, the 'Shots to fix' stepper and the handscroll strip [O162]" -->
*Media:* [the owner's picture p65](../media/owner/p65_0dbce20929d0.webp) — The Watch page on a version with no render: the animatic, the frame counter, the 'Shots to fix' stepper and the handscroll strip [O162] <!-- media-links -->

**Shot page:** every key frame with its prompt as sent and as written, model, cost and references; verdict and note;
the takes set aside; the clip stepped frame by frame; the voice parts heard in it; and the **grade**: six sliders
(exposure, warmth, tint, midtones, blacks, saturation) over an ASC CDL, a hold-for-before preview on the key frame, an
RGB parade, and "Match to shot" within the act. The browser's arithmetic (`studio/ui/src/cdl.ts`) and
`studio.edit`'s agree on all 3,072 values tested.

This is the **site grade** (11, "Grade", names the three meanings of "grade"). It is kept per shot in the draft;
`apply` copies it into `production.json` `grade`, the **shot grade**, which `studio.edit` applies to the clip when the
film is rebuilt: free, no new picture. It never touches the **look line** (`film.py` `grade=`), which is sent with the
key-frame prompt and redraws the frame. The sliders are a face on the CDL's slopes (`cdl.ts`, `fromSimple`):
exposure e stops multiplies all three slopes by 2^e; **warmth w (−3 to +3, step 0.1) sets the red slope to ×(1 + w/10)
and the blue to ×(1 − w/10)**, green unchanged, so +1 is about 10% more red and 10% less blue; tint t sets green
×(1 + t/10); midtones m sets the power to 2^(−m/2); blacks is the offset; saturation is the CDL's own. Read back from a
CDL, warmth is 10 × (red − blue) / (red + blue) of the slopes. "Match to shot" sets the slopes (clamped 0.5–2) so this
frame's average colour meets the other's. For "a little warmer", show two strengths side by side (for example +0.5
and +1) with the measures in 12, Method step 8 (a suggestion; Tianmu's shot grades came from `grade_match.py`, not the
sliders).

**Queue** (not a step): the asks and picks waiting to run with model and price, the budget, and the run. Below it,
**Spend** (by department, model and shot, against the budgets) and **Delivery** (each deliverable and where it is made;
each render's loudness measured in the browser to BS.1770 against web −16, EBU R128 −23 and Netflix −27 LUFS).

**Files** (not a step): how the files feed each other, then every file grouped by role (source written by hand;
copies to read; what the models made; the ledger; notes; the site's own record).

**Google Cloud panel** (foot of the rail): the folder, who is signed in, **Sync** (red while there are unsynced edits;
greyed with the reason when locked, not the newest, or read-only), **Browse** (the Library), "Version N · time" (opens
History), "Discard unsynced edits". Sync's dialog, "Confirm & Sync to Google Cloud", lists the edits and names the new
version's object and the one file that changes.

## Checkpoints

| Action | What it does |
|---|---|
| Draft | autosaved notes in `renders/drafts/<area>/<film>.json` |
| Sync (Save Version) | the draft becomes the next version; a version number is taken only once (`write_version(exact=True)`) |
| Sync onto version N (`rebase`) | when a version was saved since the draft began: merge note by note, verdict by verdict, ask by ask; a conflict is refused and named ("ask a1b2c3") |
| Sync on version M as it was (`force`) | save on the old content, recorded as `basedOn` |
| Discard | the draft is marked discarded |
| Continue from version N | a draft holding version N's content and notes; Sync makes it the newest (`restoredFrom`) |
| Restore | version N, notes and all, saved again as the newest |
| Promote | an experiment's version becomes the next version of its film (refused if already there) |
| Lock as Golden Master | `renders/locks/<area>/<film>.json`; no version comes from the site while locked; if the lock cannot be read, nothing saves; `apply --yes` is refused |

Drafts and locks live under `renders/`, the only place the store's service account may replace objects.

**Before the owner's first review of a version** (a checklist; each step is described above or in the file named):

1. Gate every new clip and the cut (`case/13-automated-eval.md`, "Bars"); never point the owner at an ungated take.
2. Render the cut and the mix, and save the version with `--keep-renders`; check with `python -m studio.store show
   films/<slug>@<N> --files` that `out/<slug>.mp4` is listed, and run `verify --download` (15).
3. Open the site: the film is in the Library (if `STUDIO_FOLDERS` is set, it must match), version N plays in
   06 Watch, and its strip shows every shot. `STUDIO_FOLDERS` is a setting of the owner's deployment that an agent
   cannot read. For a new film, open the Library yourself (or ask the owner to) before you tell them to look; if the
   film is missing, ask the owner to add `films/<slug>` to `STUDIO_FOLDERS` (or to leave it unset).
4. Tell the owner the version number, what changed since the last one they saw, and what is still open; ask them to
   press Sync when their notes are done and to say so in chat (the site sends no message).
5. Read the notes with `python -m studio.webapp notes films/<slug>@<N+1>` and log each one word for word
   (`case/12-review-loop.md`, "Method", step 1).

## Retakes from the site

1. **Request.** On a shot, line, cue or character, **Retake…** opens one dialog, filled with the same model, the
   written prompt (or the delivery), one take, and the price in one line. Example: a key frame on GPT Image 2.6,
   "About $0.068". **Add to Queue** puts the ask in the draft. **Use another take** makes a *pick* instead, naming a
   take by its bucket object or its `media/...` key.
2. **Estimate.** `stages.estimate` prices the asks from `studio/models.toml` and the version's timeline. The page's own
   figure is never trusted; the runner prices again from the plan.
3. **Confirm.** The Queue shows the command without `--yes`, so copying it is a dry run, and adds `--draft` when the
   asks are unsaved:

   ```bash
   python -m studio.webapp apply films/<slug> --draft --work <folder>          # dry run: requests, takes, routes, estimates, picks, total
   python -m studio.webapp apply films/<slug> --draft --work <folder> --budget 5 --yes
   ```

   Flags: `<ref>[@N] [--draft] --work DIR [--budget USD] [--yes] [--no-render] [--dependents] [--report FILE]`. Run the
   `--yes` form once the plan and its price look right, and report the cost.

   `--dependents` also remakes what the asked requests make stale (`apply.py`, `_dependents`): the key frames of
   shots whose sheet references changed or whose sheet is remade, and the clips of shots whose key frames are made in
   this run. Without it those are made only when next asked. Use it when you remake a sheet or a key frame and want
   the clips to follow; it can add many paid requests, so read the dry run's list and price first. Leave it off for
   a clip, line or cue on its own.
4. **Run** (`studio/webapp/apply.py`):
   1. pull the version into a new folder `DIR/<area>_<film>_v<N>_<time>/`;
   2. write the asks into its `production.json`: `overrides`, the next `takes`, `prompts`, `speech_takes`/
      `music_takes`, `deliveries`, `voices`, `cast`, `grade`, `cue_gain`;
   3. apply the picks: a line's take into `voice/raw/` and `voice/choices.json`; a cue's into `score/takes/` and
      `score/choices.json`; a key frame, clip or sheet adopted by the journal with `source: "pick"`;
   4. with `--yes` (refused while locked): set `production_approved`, and raise each asked unit's budget and
      `budget_usd` to what was spent so far plus `--budget` (default $5); run `python -m studio.produce run --only <exactly the asked requests>` (with `--dependents`, also
      what they invalidate), then as needed `voicecheck`, `score pick|choose`, `timeline`, `mix` and `edit`;
   5. put the approval and budgets back whatever happens, add a note to `notes/CHANGES.md`, and save the next version
      as "Applied: …" with the asks marked `done`.

   Exit codes: 0 done (saved, nothing to save, or a dry run); 1 sent but not ended well (saved anyway, e.g. "Applied:
   2 new takes; render failed at studio.voicecheck: exit code 1"); 2 refused, nothing spent. Asks on `local:` and
   `agent` routes are listed, not run. An ask that cannot run is skipped with the reason ("u05: Gemini 3.8 Flash TTS
   needs a voice for libai; none is set ...").
5. **Pick and judge.** Open the new version from History. Judge the new take on the Shot page and in Watch; keep it,
   or choose **Use another take** to pick an older one (the next `apply` puts a pick in place).

**After an apply** (what a round still needs):

- The "Applied: …" version is the film's version for that round. It does not keep earlier cuts: apply saves without
  `--keep-renders` (`studio/webapp/apply.py`, `_save`), so a cut it renders replaces the one at the latest-only path,
  and a cut it did not remake is carried from the version it pulled (`carry_renders`). Check with
  `python -m studio.store show films/<slug>@<N> --files` that the new cut is listed. Still save the review record and
  run `verify --download` on both (`reference/15-storage-and-records.md`).
- apply saves before any gate. Gate the new take (`case/13-automated-eval.md`, "Bars") before you point the owner at it;
  if it fails, fix it and save again.
- apply works in a new folder of its own. To go on by hand, pull the new version into your work folder:
  `python -m studio.store pull films/<slug>@<N> --work <folder>`.
- The site sends you no message when the owner syncs notes. Ask the owner to press Sync and to say so in chat; then
  read them with `python -m studio.webapp notes films/<slug>` (`python -m studio.store history films/<slug>` shows
  the new version). It prints a header `<area>/<film> version N: <what> «<label>»`; then, per shot, `ID  [verdict]`
  with `note:`, any proposed still or video prompt, and each `mark (film|clip m:ss.ff, render): note`; then the
  LINE, CUE and CHARACTER notes (picked take, `level: ±dB`, `tagged in:`), each picked key frame or clip, THE LOOK,
  and each `ASK id: kind target by route, n take(s) (done in version N): prompt`; "(no notes)" when there are none.
  `--draft` reads the unsaved draft instead; `--studio URL` reads through a deployed site with `STUDIO_READ_TOKEN`.

Where a run can happen:

- **A local site** started with `python -m studio.webapp --edit --work DIR`: the Queue's Run starts the same command
  in a subprocess (`POST /api/run/<area>/<film> {budget, dryRun}`; `GET` returns `state`, the last 200 log lines,
  `version`, `skipped`, `failedAt`, `notSaved`, `refused`). With no `STUDIO_PASSWORD`, only from loopback.
- **Vercel:** 501 with the command, until the Cloud Run job is set up.
- **Cloud Run** (below): one execution per run, at most $50, followed every 10 s.

Tianmu's retakes did not go this way: they ran from scratchpad drivers on a patched film (see
`reference/14-pipeline-architecture.md`, "The retake loop as actually run"). No live `apply --yes` appears in the session record;
whether one ever ran is unclear (`python -m studio.store history <ref>` would show an "Applied: …" version).

## Deployment on Vercel, sign-in and storage access

How it is wired:

- `vercel.json`: install and build the UI (`bash scripts/build_site.sh`) into `studio/ui/dist`; `/` → `/studio/`;
  `/api/(.*)` → `/api/studio?__p=$1`; the function `api/studio.py` with `maxDuration` 60; Paperwing's security
  headers.
- `middleware.ts` guards every page; `studio/webapp/auth.py` signs a 14-day cookie (`<role>.<expiry>.<hmac>`). On
  Vercel every page and API call needs a sign-in; a site with no password opens to nobody; failed sign-ins are slowed.
- Environment variables: `STUDIO_PASSWORD` (edit), `STUDIO_VIEW_PASSWORD` (look only, optional),
  `STUDIO_SESSION_SECRET` (at least 32 characters, required on Vercel: `openssl rand -hex 32`), `STUDIO_READ_TOKEN`
  (a machine reads with `Authorization: Bearer`, GET only), `STUDIO_FOLDERS` (comma-separated patterns, e.g.
  `films/*,experiments/tianmu_*`; a pattern with a `/` matches `<area>/<film>`, one without matches the film id alone;
  unset, the Library lists every film: `studio/webapp/desk.py`, `listing`).
- Storage without a key: Vercel's OIDC token → Google STS → IAM `generateAccessToken` for the store's service account,
  through a workload-identity pool and provider named in `studio/store.json`. `scripts/setup_site.sh` makes them,
  lets the account sign its own links, and adds the site's address to the bucket's CORS (the colour script, grade
  preview and loudness meter read media in the browser).

The owner's steps (`docs/SITE.md`; Claude cannot do them without the owner's Vercel and Google accounts):

1. Create the Vercel project: Add New → Project → **import** the cinema repo (do not paste its address: that clones
   it). If the repo is not listed, add it under the Vercel GitHub App's repository access. Set Application Preset to
   **Other** and import the whole repository.
2. Set `STUDIO_PASSWORD` and `STUDIO_SESSION_SECRET` (optionally the view password and read token) for Production.
3. Settings → Security → turn on OIDC Federation (Team issuer). In Google Cloud Shell, as the project's owner, run
   `scripts/setup_site.sh` with `STUDIO_ORIGIN` set to the site's real production address (Settings → Domains) and
   `VERCEL_TEAM`, `VERCEL_PROJECT` set to the team and project.
4. Redeploy, then open the production address.
5. Optional: set up the Cloud Run runner (below).

Local use: `bash scripts/build_site.sh && python -m studio.webapp --demo --edit` (a made-up film in an in-memory
bucket at `http://127.0.0.1:8766/studio/`); `python -m studio.webapp --edit` against the real bucket with a one-hour
token; add `--work DIR` to run asks; `cd studio/ui && npm run dev` (port 5174) to work on the pages;
`VITE_DEMO=1 npm run build` for a self-contained preview over a static copy of some versions.

What went wrong in the first deployment (16 Dec, 01:27–04:17, [O074]–[O084]):

| Symptom | Cause | Fix |
|---|---|---|
| a "Cloning from GitHub" page and a refused name | the repo was not granted to Vercel's GitHub App, so pasting its address cloned it | import, after adding the repo to the app's access (`a82701f`) |
| "At Step 2, There is no framework preset." [O076] | Vercel had renamed it Application Preset | choose "Other" (`94678fd`) |
| "Google's token exchange refused this identity: HTTP 400: invalid_target" | the identity pool and provider did not exist yet | run `setup_site.sh` (step 3) |
| "The domains is showing the exact same address that gives the error" [O081] | the steps assumed the project's default address, which belonged to another Vercel account; the real one has a suffix | run `setup_site.sh` with the real address as `STUDIO_ORIGIN` (`9a8dee8`) |
| a 403 on `generateAccessToken` | IAM changes still propagating | wait, then reload |

<!-- media: id=p10-invalid-target kind=owner-picture file=p10_cac441d33d98.webp caption="Before: the Library on Vercel when the identity pool did not exist yet (invalid_target)" -->
*Media:* [the owner's picture p10](../media/owner/p10_cac441d33d98.webp) — Before: the Library on Vercel when the identity pool did not exist yet (invalid_target) <!-- media-links -->
<!-- media: id=p14-library kind=owner-picture file=p14_87418217a579.webp caption="After: 'It works now.' The Library with the film and 17 experiments [O084]" -->
*Media:* [the owner's picture p14](../media/owner/p14_87418217a579.webp) — After: 'It works now.' The Library with the film and 17 experiments [O084] <!-- media-links -->

The owner asked "Why not you just do it for me?" [O075]: the session had no Vercel access, and Claude would not take
a Vercel token. Say up front which steps only the owner can take, and why. The session secret only signs the sign-in
cookie, so it can be forgotten; changing it signs everyone out [O078].

## The Cloud Run runner (written, never deployed)

A Vercel function cannot run asks: they need ffmpeg, provider keys, a disk and minutes to hours. The same `apply`
command was packaged as a Cloud Run job (`docs/CLOUD_RUN.md`):

| Part | File |
|---|---|
| Image: Python 3.12, ffmpeg, the studio, fonts, field recordings, Whisper and CLAP on CPU (about 4 GB) | `cloudrun/Dockerfile` |
| Entry: checks inputs, one run per film, runs `apply --report`, saves `renders/runs/<area>/<film>/<execution>.json`, exits with apply's code | `studio/webapp/job.py` (`python -E -u -m studio.webapp.job`) |
| Client and CLI: `start`, `state`, `list`, `status`, `logs`, `cancel` | `studio/webapp/cloudrun.py` |
| Metadata-server sign-in | `studio/gcs.py` `MetadataToken` |
| One-time setup: APIs, a run account and a build account, an Artifact Registry repo, the two provider keys in Secret Manager (pasted at a hidden prompt), the image, the job | `scripts/setup_cloud_run.sh` |

- Inputs, and only these: `FILM` (`films/<id>` or `experiments/<id>`, optional `@N`), `DRAFT`, `DRY_RUN` (anything but
  `false` is a dry run), `BUDGET_USD` (above 0, at most 50), `DEPENDENTS`.
- 4 vCPU, 16 GiB, 3 h timeout, no retries; about $0.37 an hour (a 30-minute run about $0.19).
- Cancelling sends SIGTERM; apply does not save on it, so what it made is lost and what was paid is spent.
- `hosted.py` already starts, follows and cancels runs through `cloudrun.py`, and the Queue has Run on Cloud Run and
  Stop. It switches on when `studio/store.json` has a `cloudRun` entry (`{"region": …, "job": "cinema-apply"}`). It
  has none, so the hosted site answers 501.
- Tested offline only (`tests/test_cloudrun.py`, 44 tests; `tests/test_hosted_cloud.py`, 3). Unverified: the image
  build, the real Cloud Run and Logging answers, and whether 16 GiB holds the largest film's pulled media, Whisper and
  render (its disk is memory).

Before relying on it for many films: deploy it, make one dry run and one $1 live run from the site, and confirm the
saved "Applied: …" version. `docs/CLOUD_RUN.md` "Status" is stale: it says `hosted.py` does not start runs; it does.

## UI lessons

Each lesson: the owner's words, what changed, and the commit. Commits are on main unless marked reverted.

**1. Copy the reference product's structure first.** The first build (15 Dec, 20:00–21:05: `d55727d`, `d5ae637`,
`9642c37`) was a review tool with checkpoints: a timeline zoomable to 16×, frame stepping, a key-frame contact sheet,
shot pages. It copied Paperwing's checkpoints but not its production stages. The owner asked:

> “For the design of the studios, it looks a lot different from the paperwing studio. Why is that? E.g., don't we
> have a character sheet etc. to ensure character consistency across frames? why don't we have separate pages to work
> on / retake the voiceover and the score?” [O067]

Claude called it "my scoping mistake" (the frame layout itself followed the scale, as the owner guessed [O068]). The
next morning the owner asked to follow Paperwing's five steps, to make clear "what roles do film.py, screenplay.md,
shots.json, clip_prompts.json play, and the consumption logic of each text files in our current pipeline", and to
"exactly follow the paperwing convention" for storage [O094]. Change: the six numbered steps with counts, a "How this
step is made" head on each, Files explaining each file's role (film.py is the only hand-written file; the exports are
read by no step; `STYLE_STILL`, `LIBAI_FAR` and `NEGATIVE` are never sent), and Paperwing's Google Cloud panel and
Library. Commit `d829b4b` (OWN-042).

<!-- media: id=o094-files kind=owner-picture file=p16_a112aad044ac.png caption="The version's file list the owner could not map to the pipeline [O094]" -->
*Media:* [the owner's picture p16](../media/owner/p16_a112aad044ac.png) — The version's file list the owner could not map to the pipeline [O094] <!-- media-links -->
<!-- media: id=o094-paperwing kind=owner-picture file=p17_0b9feb1cb912.webp caption="The model: Paperwing's Google Cloud Library dialog, which the site's Library now follows [O094]" -->
*Media:* [the owner's picture p17](../media/owner/p17_0b9feb1cb912.webp) — The model: Paperwing's Google Cloud Library dialog, which the site's Library now follows [O094] <!-- media-links -->

**2. Map the professional workflow, then show the fewest places.** The owner widened the scope: “Think about what a
real film studio does. We should build an "AI native web app" of whatever softwares, tools, IDEs, UIs, visualizations
they use in their flow.” [O069]; “I'm talking about professional Hollywood grade film studios.” [O070]; “Will we cover
ALL the departments / components in the table?” [O071]. Claude mapped the departments to tools:

| Department (their tools) | In the site |
|---|---|
| Script & breakdown (Final Draft, Movie Magic) | screenplay linked to shots, lines and cues; breakdown CSV |
| Art department (model sheets, look dev) | Cast & Look |
| Story (Storyboard Pro, animatic) | key frames in order; animatic |
| Production tracking (ShotGrid) | Scene reel / shot tracker |
| The shoot | the models, with retakes, model choice and price |
| Render farm (Deadline) | Queue |
| Dailies (RV, Frame.io, SyncSketch) | Watch, Compare, notes |
| Editorial (Avid) | Tracks; EDL and OTIO export |
| Sound (Pro Tools) | Voice; Music and mix; cue sheet |
| Color (Resolve, Baselight) | grade sliders, parade, Match to shot, colour script |
| Finishing | Delivery (loudness), Spend |

"AI-native" was defined as: every tool can send a retake to a chosen model with the price first; every take carries an
automatic check (transcript, music rating, character view); a note can become a retake. Then the owner set the rule
that governs every later change:

> “Make sure to balance simplicity / minimalism, don't make the tool overcomplicate / too steep of a learning curve /
> not useable.” [O072]

Change: five places instead of about 16 tools (Watch, Shots, Cast & Look, Sound, Queue), one card everywhere
(`ItemCard`), one `RetakeDialog`, navigation in one config file so it never grows, and a target of three tasks in about
three clicks each (switch a line's take; ask for a key-frame retake; hear a cue against the picture), checked in the
viewer. The department tools became views inside those places. Commits `2d8dafd` (the rail as a config of places),
`6a3b599` (five places, one card, one retake dialog), `5898a16`, then main at `e15bfa6` on the owner's "Yes" [O073]
(OWN-038). The five places later became the six pipeline steps (lesson 1).

**3. Fix where the data is read; keep saved versions as they are.** “The UI is broken for some versions?” [O086];
“…some versions has prompts stored as list, some stored as dictionary?” [O087]. The owner was right: of 21 JSON record
kinds, two had two shapes; `notes/prompts.json` was one (keyed by frame in 15 versions, a purchase list in 12 comparison experiments,
the 11 sets and the sound comparison, written by a one-off script), and `films.py` crashed, which the page showed as "[object Object]". Change: a read-time
converter (`_sent_prompts`), a server guard that names a crash, and readable errors in the page. Commit `49dbf3a`,
deployed on "Deploy the fix" [O088]. The owner asked to rewrite the stored data instead [O089]; Claude advised
against it (versions are immutable, and the list holds fields the dict lacks), and the owner said "Keep as is" [O090]
(OWN-040). For many films: one schema per record, written by one code path, checked at save time.

<!-- media: id=o086-object kind=owner-picture file=p15_eee4c62d8120.webp caption="'[object Object]' on a comparison experiment whose prompts record was a list [O086]" -->
*Media:* [the owner's picture p15](../media/owner/p15_eee4c62d8120.webp) — '[object Object]' on a comparison experiment whose prompts record was a list [O086] <!-- media-links -->

**4. Polish by looking, one thing once.** "Can you polish the UI to make it professional hollywood-grade AI film
studio software?" [O095] → a dark, neutral grading-suite look (Archivo for text, Noto Serif SC for Chinese, colour only
for state), `643ef9a`. "Is it OK that the "Picture Text" got duplicated to multiple places…" [O099] and "Imagine
you're Steven Spielberg using the tool…" [O100] → each text once, the picture first, notes beside it, and a real bug
found (01 Story said "Not written" on all 62 shots of v14 because it read one of three places the text lives),
`b0f01bd` (OWN-043 to OWN-045).

**5. Put controls next to what they control; show pictures, not labels.** "Shall we put the bar immediately below the
screen? To facilitate scrolling?" [O101] and "Add a thumbnail for each?" [O102] → the strip under the picture and a
shot thumbnail on every line and cue, `7412167`. "It'd be great if here we have a 卷轴一样的 image preview，这样我知道我navigate到的是哪个scene。"
[O103] → the handscroll strip of key frames with a hover card. "The bottom review pannel is duplicate to the Verdict
pannel?" [O104] → one review control, its stepper in the strip's header. Both in `e474e0e` (OWN-046 to OWN-049).

<!-- media: id=o101-strip kind=owner-picture file=p18_6d5131b759de.png caption="Before: the strip far from the screen, with cut-off labels [O101]" -->
*Media:* [the owner's picture p18](../media/owner/p18_6d5131b759de.png) — Before: the strip far from the screen, with cut-off labels [O101] <!-- media-links -->
<!-- media: id=o102-thumbs kind=owner-picture file=p19_4671f3f394eb.png caption="Before: a dialogue card with no picture of its shot [O102]" -->
*Media:* [the owner's picture p19](../media/owner/p19_4671f3f394eb.png) — Before: a dialogue card with no picture of its shot [O102] <!-- media-links -->
<!-- media: id=o103-scroll kind=owner-picture file=p20_4b4852952f6b.png caption="Before: empty shot cells; the owner asked for a 卷轴 (handscroll) of key frames [O103]" -->
*Media:* [the owner's picture p20](../media/owner/p20_4b4852952f6b.png) — Before: empty shot cells; the owner asked for a 卷轴 (handscroll) of key frames [O103] <!-- media-links -->
<!-- media: id=o104-dup kind=owner-picture file=p21_9a06d595ff34.png caption="Before: a bottom review bar duplicating the Verdict panel [O104]" -->
*Media:* [the owner's picture p21](../media/owner/p21_9a06d595ff34.png) — Before: a bottom review bar duplicating the Verdict panel [O104] <!-- media-links -->

**6. Drop a control whose job another already does.**

> “What is Mark frame supposed to do? What about Open shot? What does it suppose to do? don't complicate the UI if
> their function can already be achieved without them.” [O105]

Change: "Open shot" removed (the shot's name already opens it), "Mark frame" moved into the Frame marks header
(`e474e0e`). When the owner then asked "What is the frame marks doing? If we can remove them, we can put the review tab
below the screen, and extend the screen horizontally to the right end." [O115], Claude explained that nothing
downstream used the marks, and they were removed from the site entirely (button, M key, drawing; saved marks kept in
the data): `1fd0af3` (OWN-050, OWN-054). In the same spirit, the manual Animatic tab became automatic ("Automatically
show either the Render tab or the Animatic tab based on the existence of the clip." [O113]) and the Sound renders
panel went ("I can just listen to the sound by playing the video itself." [O114]): `9cd8bcd` (OWN-052, OWN-053).

<!-- media: id=o105-markframe kind=owner-picture file=p22_6118b2443636.png caption="'Mark frame' and 'Open shot': two controls whose jobs others already did [O105]" -->
*Media:* [the owner's picture p22](../media/owner/p22_6118b2443636.png) — 'Mark frame' and 'Open shot': two controls whose jobs others already did [O105] <!-- media-links -->
<!-- media: id=o112-animatic kind=owner-picture file=p24_d5171ce64c2f.png caption="Before: a manual Animatic tab [O112]" -->
*Media:* [the owner's picture p24](../media/owner/p24_d5171ce64c2f.png) — Before: a manual Animatic tab [O112] <!-- media-links -->
<!-- media: id=o114-stems kind=owner-picture file=p25_e5685d9b5d86.png caption="Before: a Sound renders panel that repeated the film's own soundtrack [O114]" -->
*Media:* [the owner's picture p25](../media/owner/p25_e5685d9b5d86.png) — Before: a Sound renders panel that repeated the film's own soundtrack [O114] <!-- media-links -->

**7. For a matter of taste, show mock-ups before building, and confirm an ambiguous word.** "Can you make the
handscroll strip a continous bar with shadow?" [O107]; "by shadow i meant you can make it slightly more transparent"
[O108]; "Use your aesthetic judgement" [O109] → a faded continuous band, `80ded2e`. "I like the scroll bar format of
its "Screen" page. Can you follow that format?" [O110] → the classic storyvid Screen bar, `e714e58`. Then:

> “This is even worse NVM revert 2 versions back, before i ask about the transparent scroll bar.” [O111]

Change: `a93959c`, a single commit whose UI and docs are byte-identical to `e474e0e` (the same built bundle). Claude
had read "shadow" as a drop shadow. The continuous bar was never delivered (OWN-051).

<!-- media: id=o107-strip kind=owner-picture file=p23_bb238d811f87.png caption="The handscroll strip as kept (separate key frames); two restyles of it were reverted [O107]–[O111]" -->
*Media:* [the owner's picture p23](../media/owner/p23_bb238d811f87.png) — The handscroll strip as kept (separate key frames); two restyles of it were reverted [O107]–[O111] <!-- media-links -->

**8. This owner wants the notes beside the picture.** After asking for the review under the picture [O115] and getting
it (`1fd0af3`), the owner said:

> “Hmm I still prefer the review bar to the right of the screen” [O117]

Change: the review back in a 340 px column to the right at 1280 px and wider, under the strip on narrower screens:
`86ddef4`, merged on "Merge to main" [O118]. This was the UI at the end of the work. Lesson: mock both placements
before moving a panel.

**9. Answer a question before building a fix for it.** "No key frame for certain versions?" [O091] was answered (the
comparison sets hold 6 of 62 shots), but a coverage note was also built (`8c420a6`); the owner said "Not now" [O092]
and "I see, let's ignore the issue. Don't implement any fixes." [O093], and it was reverted (`76a20f2`, OWN-041).

**10. Every version that has a cut must play it.** "Why is there no rendering of each version of the film?" [O162];
"…I don't see the film rendering on the web app [address left out]." [O163]. Cause: renders were stored once per film
at an overwritable path, and the save looked for `out/<bucket id>.mp4` instead of `out/<SLUG>.mp4`, so v16's 817 MB cut
was skipped without a word. Fix: `530cf1d` (read `SLUG` with `ast`) and `--keep-renders` (content-named renders) from
v17 on. Versions 1–12 hold key frames only, so the animatic is right there (OWN-252, OWN-254).

## Checks

- Tests: `python -m unittest tests.test_site` (68 tests: the API over the fake bucket, every checkpoint and refusal,
  the media proxy, `middleware.ts` run by Node against cookies signed by the Python code, the stages, the takes index,
  format 2 and its merge, and `apply`: dry run, picks end to end, the spending path with `studio.produce` stood in for).
  The engine's ask settings are tested in `tests/test_models.py` (`Asked`). The UI has no tests and no type-check
  script (`tsc` reported 0 errors once, on 15 Dec).
- In the viewer, before calling a UI change done: walk the three tasks in about three clicks; step frames from a shot
  and check the frame number (jumping to B03 and stepping three frames landed exactly on frame 4611 in the first
  build); look at two widths, above and below 1280 px; check the browser console.
- After a deploy: sign in, open the newest version, play its render, open a version with no render (it must show the
  animatic), and open one comparison experiment (old record shapes).
- After a save: the film's card shows the new version, and Watch plays its cut.

## What went wrong in Tianmu, and the fix

| Symptom | Cause | Fix | Result |
|---|---|---|---|
| No cast, voice or score pages [O067] | the first build copied the checkpoints, not the stages | stages, then the six steps (`e15bfa6`, `d829b4b`) | the owner moved on to polish |
| "[object Object]" [O086] | one record kind with two shapes across versions | read-time converter, error guard (`49dbf3a`) | not raised again |
| 01 Story said "Not written" on 62 shots | Story read one of three places the text lives | `b0f01bd` | found by Claude's own critique [O100] |
| "In use" marks failed on takes | the takes index named takes by bucket object, the film view by record key | match takes by the media link they play | fixed before the owner saw it |
| Two strip restyles rejected [O111] | built before agreeing the look; "shadow" misread | revert `a93959c` | the owner moved on |
| No film in some versions [O162] [O163] | the slug bug skipped v16's cut; renders were not kept per version | `530cf1d`, `--keep-renders` | v17 on play; v16 stays without its cut |
| Story shows the klein-era texts for the GPT film | the saved exports were never re-exported, and the site cannot see the retake's overlay | open (see `reference/14-pipeline-architecture.md`, Known gaps 1 and 3) | the site's "as written" prompts are not what was sent; the journal is |

## Cost and time

- Build: the first site in about an hour (15 Dec 20:00–21:05); stages, departments and the Cloud Run runner by 23:36;
  the restructure and polish on 16 Dec 05:24–07:59: 11 commits (`d829b4b` to `86ddef4`) for the owner's notes
  [O094]–[O118].
- Deployment ran from 01:27 to 04:17 on 16 Dec (with a pause between 01:43 and 03:47); most of the trouble came from
  steps in `docs/SITE.md` that were out of date. With the corrected steps it should be quicker (not measured).
- Running: Vercel's cost is not recorded (unclear; the Vercel usage page would settle it). Cloud Run would cost about
  $0.37 an hour of runs. Each retake costs its route's price; the Queue and `apply`'s dry run show it first.

## Scaling to many films

- `STUDIO_FOLDERS` limits what the Library lists; the takes index stops after 25 s or 400 version records per cold
  build; the Library card is counted once per version and cached. Expect `partial: true` on a large family; ask again.
- Logging reads for a Cloud Run run are a shared quota (60 a minute); follow a run no more than every 10 s.
- Fix the gaps in `reference/14-pipeline-architecture.md` first: the site must read a resolved, saved film (no hidden overlay),
  and the run button must work (deploy Cloud Run, or remove it).
- The UI is Tianmu-shaped in places: Cast & Look starts from `LIBAI`, and `stages.py` has 18 lines that name the lead
  `libai`. Generalize with the film's cast table.

## Pointers

- Code: `studio/webapp/` (`hosted.py`, `films.py`, `stages.py`, `desk.py`, `apply.py`, `auth.py`, `job.py`,
  `cloudrun.py`, `__main__.py`), `studio/ui/src/` (`work/steps.ts`, `work/files.ts`, `work/ItemCard.tsx`,
  `work/RetakeDialog.tsx`, `work/Watch.tsx`, `work/ShotPage.tsx`, `work/Queue.tsx`, `pages/Cloud.tsx`, `cdl.ts`),
  `api/studio.py`, `middleware.ts`, `vercel.json`, `scripts/build_site.sh`, `scripts/setup_site.sh`,
  `scripts/setup_cloud_run.sh`, `cloudrun/Dockerfile`.
- Docs: `docs/SITE.md`, `docs/CLOUD_RUN.md`, `docs/STORAGE.md`.
- Commits: `d55727d`, `d5ae637`, `9642c37` (first build); `2d8dafd`, `6a3b599`, `5898a16`, `e15bfa6` (places,
  departments, Cloud Run); `a82701f`, `94678fd`, `9a8dee8` (deploy docs); `49dbf3a`; `d829b4b`; `643ef9a`; `b0f01bd`;
  `7412167`; `e474e0e`; `80ded2e`, `e714e58` (reverted by `a93959c`); `9cd8bcd`; `1fd0af3`; `86ddef4`; `8c420a6`
  (reverted by `76a20f2`); `530cf1d`.
- Issues: OWN-036 to OWN-054, OWN-252, OWN-254.
- Related: `reference/14-pipeline-architecture.md` (the data the site reads, the retake loop, the known gaps).
