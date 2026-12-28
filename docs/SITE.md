# The studio site

Asked for by the owner in December 2026: the web app of Paperwing Studio
([zwangab91/storyvid](https://github.com/zwangab91/storyvid), branch `claude/stoic-cerf-qloxr6`, live at
paperwing-studio.vercel.app/paperwing/) and its checkpoint saving, loading and versioning, for this repository's films,
to look at them and debug them scene by scene and frame by frame. This file says what the site does, how it keeps
checkpoints, how to run it here, and the steps only the owner can take to put it on Vercel. Nothing of storyvid's or
Paperwing's (repositories, Vercel project, bucket, service account, identity pool) is used or changed.

## What it shows

The site is dark and neutral, like a grading suite's surround, so the pictures are judged against no tint; red, green
and amber mark only state (unsynced edits, done, waiting on a person). It follows Paperwing Studio's layout: a film is made in numbered steps, each feeding the next, and the film's
place in Google Cloud is always in view.

- **Google Cloud Library** (the Library page, and the dialog behind **Browse**): "Saved Productions (N)", Films then
  Experiments, one card each, as Paperwing's: the first shot's key frame as its poster (with the version, its length
  and any unsynced edits on it), the folder (`Cloud Storage / Cinema / films / tianmu`), the title in
  both languages, a count line of the latest version (`62 shots · 62/62 key frames · 62/62 clips · 1/3 cast · ZH · EN
  · Dec 15, 03:37 PM`), and **Open in Google Cloud** (the folder in the Cloud console), **History** (the versions),
  the Golden Master lock (naming the file it writes) and **Load from Google Cloud**. A card says when the film has
  unsynced edits, and on which version.
- **History** (Versions): a film's versions as a line, newest first. The draft (unsynced edits) sits on top. Each
  version says where its content came from: the one before; an older version it continued from or restored ("from
  version N"); the version it was synced on ("on version N"); or the experiment promoted into it. The experiments that
  branch from a film are listed under it, each with its own versions. From here: open any version, Continue from it,
  Restore it, Promote an experiment, Lock as Golden Master.
- **Workspace**: one version. The rail on the left (tabs on a narrow screen; `?` lists the keys) is the pipeline, in
  the order the film is made, each step with its count for this version (Paperwing's "Stage 03 · 41/49"), then two
  places that are not steps, then the **Google Cloud** panel:

  | step | what it holds | made from | count (experiments/tianmu_full_gpt-image-2.6, version 14) |
  |---|---|---|---|
  | **01 Story** | **Storyboard**: the acts and their shots, each with its key frame, line (Chinese and English), cast, verdict, the picture text (sent to 03), the motion text and camera (sent to 04); a note on the whole film at the end. This is the one place the shot's text is shown as written: where the shot list has none, the text the key frame or clip was made from. **Screenplay**: the screenplay, each shot's heading opening its lines, cues and cast, or the **breakdown** (one row per shot: cast, line, atmosphere, ambience, effects, music; as CSV). | `film/film.py`, written by hand | `62 shots · 8 acts` |
  | **02 Cast & Look** | each character's reference sheet, the key frames drawn from it, the shots tagged to use it, its lines; the texts every prompt is wrapped in, each saying which prompt it goes into (or that nothing sends it); the **colour script**; the grades as a `.ccc` collection | 01's character texts | `1/3 sheets` |
  | **03 Key frames** | one row per shot: the prompt sent, once (the shot's own text from 01 in full, the look from 02 folded until opened, then greyed), what was sent with it (sheets, an edited frame), the model and cost → the key frame (and second poses); or a contact sheet | 01's picture text, 02's look and sheets | `62/62 frames` |
  | **04 Clips** | one row per shot: the key frame as first frame, the length (from 05), the prompt sent (as in 03: the motion text and camera from 01, the look from 02), the model → the clip; or a grid | 03's frame, 01's motion text, 05's length | `62/62 clips` |
  | **05 Sound** | **Voice**, **Music**, **Subtitles**: every line, with the key frame of the shot it is heard in, heard alone with the transcription's verdict on each take; every cue (with the key frame of the shot it starts over) on a lane of the cut, played with the picture at its fades and level, and the **cue sheet** as CSV; the subtitles checked for reading speed (Chinese 9, English 20 characters a second), time on screen (0.83–7 s) and line length, with an `.srt` download | 01's lines and cues | `25/25 lines · 11 cues` |
  | **06 Watch** | **The film**: its render, stepped frame by frame (its animatic while it has none), with the strip of the cut, Compare, Tracks and Export (below). **Scene reel**: the shot tracker, one row per shot with the state of its key frame, clip, voice, music and cast | everything above | `Playable · 11:31` |

  Each step's head says what the step is for, then one line: the steps it is made from, the model, what it makes and
  the steps that use it. **Files and requests** opens it (folded at first; remembered per step in the browser): each
  input's file, the files made, and the records that keep the exact requests, each a link. A step's items are cards of one shape: the take in use, a plain status (OK, Needs fix, Retake
  requested, New take ready), **Use another take** (this version's takes and every earlier one from the takes index),
  **Retake…** (one dialog: the model, the prompt or delivery, a price) and **Details** (prompts as sent, ratings,
  model, cost, notes). A shot that has no key frame or clip in the version shows that in its row.

  - **06 Watch**, in more detail: ← → one frame, Shift ± one second, space plays, `[` `]` the shot before or after,
    with the timecode, the film's frame number, the shot on screen and the frame within it. Right under it is a strip of the cut,
    zoomable to 16×: the acts, then every shot's key frame side by side like a handscroll (a bar under each for its verdict,
    a dot for a note) and the playhead. Hovering shows the shot under the pointer larger, with its place
    in the film and its line; a click goes to it, a double-click opens it. The strip's header steps through the shots to
    fix (or waiting on a retake), those with a new take to judge, or those with notes. Beside the picture (under the strip
    on a screen narrower than 1280 px) is the shot on screen: its name (which opens the shot), its line, verdict and note.
    Marking a shot **Retake** there offers, in one line under the verdict, to queue a new take of its clip with the
    shot's note as the ask's note (on the clip's route, or the cheapest one that can run, with its price); nothing is
    sent until the Queue is run. **Fix** stays a mark and a note: `python -m studio.review from-site` turns the
    verdicts and notes into a review round's records.
    **Compare** puts a second picture beside it, or under a wipe: another render of this version or the same render of
    another version. A version with no render yet plays as its **animatic** instead, without a switch: each shot's key
    frame held for the shot's length with the dialogue, the music and the titles. The sound stems (voice, music,
    effects, ambience, mix) are not played here, since the render carries the mix: Files lists them to download. **Tracks** opens the strip into an editor's timeline and **Export** writes the cut as an EDL
    (CMX 3600, picture only) or an OpenTimelineIO file.
  - **A shot's page** (from any shot): its key frames (prompt as sent and as written, model, cost, references), its
    verdict and note beside them (under the key frame on a narrower screen), the takes set aside, the clip stepped frame by frame, its **colour grade**, the voice parts heard in it and the shot on
    paper. The grade is an ASC CDL (slope, offset, power per channel; saturation) behind six plain sliders (exposure,
    warmth, tint, midtones, blacks, saturation), previewed on the key frame (hold for before) with an RGB parade;
    **Match to shot** sets the slopes so the frame's average colour meets another shot's of the act. It is kept in the
    draft and applied to the shot's clip when the runner rebuilds the film (production.json `grade`, studio.edit).
  - **Queue** (not a step): the retakes and picks waiting to run, each with its model and price, the budget, and the
    run (see "Running asks and picks"). Below: **Spend**, what the version's requests cost by department, by model and
    by shot, against the budgets in production.json, and **Delivery**: the deliverables (the master, subtitles, cue
    sheet, EDL and OTIO, colour grades, script breakdown), each with the step it is made or downloaded in, and each
    render's loudness measured in the browser (BS.1770) against web (−16 LUFS), EBU R128 (−23) and Netflix (−27, a
    guide). The colour script, the grade preview and the delivery check read media in the browser, so on Vercel the
    bucket must let the site read it (CORS, which `scripts/setup_site.sh` sets).
  - **Files** (not a step): what each of the version's files is for. First, how the files feed each other (the table
    below); then every file grouped by what it is (the source, written by hand; copies of it to read; what the models
    made; the ledger of requests; notes; the site's own record), each saying what it holds, which step writes it and
    which step reads it, with the text beside; then the note pictures and the renders.

  A version that reused another's lines or score (an experiment that kept the sound) has no takes of its own there:
  its cards show the take chosen in the version that made them, named as such, or, where that version chose none,
  its first take, "which chose none".

### How the files feed each other

`film/film.py` is the only file written by hand: the poem, how each line is read, the dialogue, the shots (each
shot's picture text, motion text, camera and grade), the music cues, the credits and the look texts. Every other text
file is made from it, or by a model, or records what was sent:

| file | what it is | written by | read by |
|---|---|---|---|
| `film/film.py` | the source | a person | every step |
| `film/screenplay.md`, `film/shots.json`, `film/subtitles.srt` | copies of film.py to read (`studio.cli export`); no step reads them back (the site shows `shots.json`'s prompts "as written") | 01, 05 | people |
| `production.json` | the overlay a person sets: the model of each step and shot, deliveries, cast added, levels, grades, budgets | the site's runs, a person | 02–05 |
| `voice/voice.json` | the takes in use, cut into the parts of the film | 05 | 05, 06 |
| `timeline.json` | the cut: each shot's start and length, from the voice; the cues' spans | 05 | 04 (a clip's length), 06 |
| `score/score.json` | the music takes, rated by a listening model | 05 | 05 |
| `journal/attempts.json`, `accepted.json`, `spend.json` | the ledger: every request as sent, what was kept, what it cost | 02–05 | Queue (Spend), Details |
| `notes/prompts.json`, `notes/clip_prompts.json`, `stills/prompts.json` | the exact key-frame and clip prompts of an experiment's rounds | 03, 04 | Details |
| `notes/*` (others) | an experiment's notes and logs (`CHANGES.md`, `credits.json`, `speaking_shots.json`) | the experiment | people |
| `site/edits.json` | the site's notes, picks and asks | the site | the runner, the site |

What is sent to the models: a key frame's prompt is the key-frame lead (`LEAD`, then `REF_LEAD` in shots drawn from a
sheet, or the shot's own `ref_lead`, e.g. when he is seen from behind and another face is in view; a shot that names one of film.py's `LIBAI_SHEETS` in its `sheet` is drawn from that other look of his, `stills/REF_libai_<look>.png`, his sheet made again with that one thing changed, e.g. bareheaded in a dream), the shot's picture text, its grade's words (`GRADES`) and the tail (`TAIL`) (`studio/stills.py`); a clip's is
film.py's `STYLE_VIDEO`, the motion text, the camera and the sound (`studio.cli.video_prompt`). film.py's
`STYLE_STILL`, `LIBAI_FAR` and `NEGATIVE` are kept as descriptions; no step sends them, and 02 Cast & Look says so.
This table is also in the site (Files, and each step's **How this step is made**: `studio/ui/src/work/files.ts`).

### The Google Cloud panel (Paperwing's storage interface)

| Paperwing Studio | here |
|---|---|
| the sidebar's **Google Cloud** panel: the folder (`Cloud Storage / Paperwing / films / <id>`), **Sync** and **Browse**, "Version 3 · 03:37 PM" | the same, at the foot of the rail (a bar on a narrow screen): the film's folder, a link to it in the Cloud console, who is signed in, **Sync** (red while there are unsynced edits; greyed, with the reason, when the version is locked, not the newest, or the role cannot write), **Browse** (the Library), "Version N · time" (opens History), "Discard unsynced edits". |
| Sync's dialog, **Confirm & Sync to Google Cloud**, with an optional version name | the same: it lists the edits, names the new version's object (`films/<id>/versions/000015.json`) and the one file that changes (`site/edits.json`: everything else is the same objects, nothing uploaded) |
| **Google Cloud Library**: "Saved Productions (N)", Refresh, Sign out, a card per production with **Open in Google Cloud**, **History**, the lock and **Load from Google Cloud** | the same (above) |

Without a bucket (the local studio), the panel says "Saved versions" and the folder is the local store's.
`GET /api/cards` gives each card's counts and poster (`Desk.cards`: the latest version's view counted, kept in memory by the
version's object and generation, so a card is counted once per version; a version that cannot be counted gives
`{error}` on its card alone). `GET /api/library` and `GET /api/me` carry `store`: `{name, bucket, url}`, `url` the
bucket's page in the Cloud console when the store is the configured Google Cloud bucket.

### Finding an earlier cut or its prompt

The Library shows one card per production or experiment. On the **project** card, choose **History**
and match the round label, then **Open** the version to inspect it. The version number counts saves
within that archive. A companion review folder can have zero shots, and a project with clips can
have no key-frame poster. Use the version's render list to identify an exported movie.

[`films.py`](../studio/webapp/films.py) reads the shot export, timeline, prompt lists and accepted
image attempts. [`stages.py`](../studio/webapp/stages.py) also matches saved files to journal entries.
The displayed prompt may predate a replacement take. Requests stored separately in a review folder
are outside the project view. To verify what a model received, [trace the source to its request](STORAGE.md#trace-a-shot-to-a-request).

## The production stages

Paperwing's pipeline, fitted to this film: unlike Paperwing (one take per asset, Regenerate overwrites), this studio
keeps several takes of everything, so every stage shows the takes and lets a person pick one or ask for more.

| stage | what the view holds (`FilmView`, built by `studio/webapp/stages.py` from the version's records only) |
|---|---|
| Story & Voice | `voice`: every spoken line (the poem's units `u01`..., then `film.DIALOGUE`): text, the homophones sent instead (`say`), English, speaker, delivery (production.json `deliveries` over film.py), the parts of the cut it became (`voice/voice.json`, `timeline.json`), and its takes in `voice/raw` and `voice/raw/old` with the transcription's word on each (wrong syllables, what was heard, rate, tempo) and, from the journal, route, cost and voice. The take the parts were cut from comes first. |
| Cast & Style | `cast`: Li Bai (`film.LIBAI`), the speakers of `film.DIALOGUE` and anyone given a sheet (production `cast`): the sheet `stills/REF_<id>.png` with its prompt and route, earlier sheets (`stills/old`), the shots whose accepted key frames were drawn from it (the journal's requests; film.py's `libai=True` for a version without one), `tagged`: the shots tagged for it in this version (the production's `cast` list and, for Li Bai, the shots film.py draws from his sheet, also given as `taggedByFilm`: those stay tagged whatever the list says), its lines, its provider voice. `style`: film.py's `STYLE_STILL`, `STYLE_VIDEO`, `LIBAI`, `LIBAI_FAR`, `NEGATIVE`, and the key-frame prompt's `LEAD`, `TAIL`, `REF_LEAD`, `REF_PROMPT` and `GRADES` from `studio/stills.py` (as deployed), and notes named `*style*` or `*look*`. |
| Key frames, Animation | the shots as before; earlier takes from the takes index. |
| Score & Mix | `cues`: every cue's span in the cut, fades and level (`timeline.json`), mood, prompt, tempo and key (film.py), and its takes in `score/takes` with the listening model's ratings (`score/score.json`); the take in use first. |
| Runs | `routes`: every route of `studio/models.toml` with its price (`"$0.06 / image + $0.008 / reference picture"`), the numbers behind it, `local` (the studio's own step) and `runnable` (true only for `execution = "api"`: the routes the runner sends; a `local` route needs the machine's models, an `agent` route a connected tool or a person); `runs`: whether this server runs asks (`local`) and the command that does. |

film.py is read, never run: `films.constants` evaluates only literals, earlier constants, `+` and `dict(...)` with
`ast` (so `CUES`, `DIALOGUE`, `PRODUCTION` of tianmu are read; a call or a comprehension is left out), and
`films.shot_calls` reads each `S("P08", ..., libai=True)`. `studio/stills.py` is read the same way. Nothing the site
serves imports numpy, PIL or torch (a test imports the API with them blocked). A version without a record gives an
empty list.

**The takes index**, `GET /api/takes/<area>/<film>` (`Desk.takes`): every take of every slot across the film's family
(a film, the experiments that started from it or are named `<film>_...`; for an experiment, the film it started from
and that film's family), newest version first, each bucket object once (a take two versions share is listed under the
newest). A slot is `speech:u05`, `music:M3`, `image:B11`, `image:REF_libai`, `video:B11` or `part:5a`, read off the
work-folder path: `voice/raw[/old]/<line>_t<k>.wav`, `voice/parts/<p>.wav`, `score/takes[/old]/<cue>_s<k>.wav` (and
`score/<cue>.wav` when it is no copy of a take), `stills[/old]/<id>[_k|.k].png`, `clips[/old]/<id>*.mp4`, and
`journal/media/<kind>-<name>.<hash>.<ext>` (a provider's file as returned, unless its installed copy is in the same
version). Each `TakeRef` has `key` (the bucket object: what a pick names), `url`, `file`, `record` (its key in its
version), `area`, `film`, `version`, `take`, `chosen` (in use in that version) and, from that version's journal,
`route`. `?slot=` and `?kind=` narrow it. The index is kept in memory until a version of the family changes. A
first build reads the versions newest first and stops after 25 seconds or 400 version records: then it answers
with what it has, `partial: true` and `missing` (how many versions were not read); a partial index is not kept, and
each version read is, so asking again reads on. The list of experiments and their versions is kept 30 seconds.

## Notes, and how they are kept (checkpoints)

The site adds one record to a version: `site/edits.json` (`films.EDITS`), format 2 (a format 1 record is read as
it is). It holds:

- a note on the film, and a note on the look (`style`);
- per shot: a note, a verdict (keep / fix / retake), proposed prompts for the key frame and the clip, the picked
  key frame and clip (`still_pick`, `clip_pick`), and a colour grade (`grade`: an ASC CDL, `{slope, offset, power:
  [r, g, b], sat}`, slope 0–4, offset −1–1, power 0.1–4, saturation 0–4; the identity grade, kept as it is, takes a
  rendered grade off);
- marks on single frames (`marks`), of the film or of the shot's clip, each with a note and, if drawn on, `draw`:
  up to 60 strokes of points `[x, y, x, y, ...]` from 0 to 1. The site no longer makes them (a shot's note and verdict
  carry the review); those saved earlier are kept, merged and printed by `notes` as before;
- per line (`voice`), cue (`cues`) and character (`cast`): a note, a verdict, a picked take (`pick`); a cue's level
  (`gain`, dB, -24 to +12); the shots a character is tagged in (`shots`): the whole list, replacing the version's
  (`Character.tagged`); `shots: []` untags them all and is kept as it is; no `shots` keeps the version's tags;
- `asks`: retakes to run, each `{id, kind: image|video|speech|music|sheet, target, route, prompt?, delivery?,
  takes: 1-4, note?, added, done?}`; `done` is the version that ran it. `prompt` is the text as written (the shot
  list's still or clip, the sheet's description, the cue's prompt without tempo and key), never the prompt as sent:
  the plan puts around it what it puts around the written one (the key frame's lead and tail, a clip's spoken line,
  a cue's tempo, key and tail). An ask that is malformed (no id, an unknown kind, takes out of 1-4, a route of another
  kind, not a route name) is left out and the rest is kept; one for a route `studio/models.toml` no longer has is kept
  and skipped when run. Saving a draft never fails for its asks: `POST /api/save/<area>/<film>` answers with
  `warnings` (a list of strings, empty when all is well) naming what was left out or will be skipped.

A pick names a take by its bucket object (from the takes index) or by its key in the version shown (`media/...`).
Texts of the newer sections are kept to 4000 characters; notes on shots and the film to 20000 as before.
Estimates are never taken from the page: `stages.estimate` prices the asks from `studio/models.toml` and the version's
timeline, and the runner prices them again, exactly, from the plan.

These are the notes to act on in the next round of work: `python -m studio.webapp notes films/<id>[@N]` prints them
(`--draft` for unsaved ones).

The model is Paperwing Studio's (`paperwing/webapp/paperwing_ui.py`), on this repository's store (`studio/store.py`).
The code is `studio/webapp/desk.py`:

| Paperwing Studio | here |
|---|---|
| a change is kept in the film's draft a moment after it is made | the same: `renders/drafts/<area>/<film>.json`. Each write replaces only the generation the page read, so a second window cannot overwrite the first unseen (409, "reload"). |
| Sync (Save Version; with an optional name) | the draft becomes the next version: the version it started from, with the new `site/edits.json`, a `label`, `parent` = the version before. Its files and renders are the same objects: nothing is copied. Its records are also written as plain files beside it, as every save does. |
| a version saved since the draft started | the sync is refused until you choose. "Sync onto version N" (`rebase`) puts the draft's changes on the newest version, merged with the notes saved there meanwhile: each note, verdict, prompt, pick, level, tag and frame mark on its own, each ask by its id (added on one side: kept; removed on one side and left alone on the other: removed), and refused (naming them, "ask a1b2c3") where both changed the same one differently. "Sync on version M as it was" (`force`, recorded as `basedOn`) saves the content they started from, with the draft's notes. |
| Discard unsynced edits | the draft is marked discarded; the latest version is what the film is again. |
| Continue from version N | a draft holding version N's content and notes, on top of the latest. Sync makes it the newest (`restoredFrom`). |
| Restore | version N, notes and all, saved again as the newest at once. |
| Promote an experiment | its version becomes the next version of the film it started from, with the experiment's version as `parent`. Refused if that version is already in the film. |
| Lock as Golden Master | `renders/locks/<area>/<film>.json`. While a film is locked, no version comes from the site. The site fails closed: if it cannot read the lock, it does not save. |

Versions are never changed or deleted. A version number is taken only once: if another save took it first, the site
says so and writes nothing (`Store.write_version(..., exact=True)`). Drafts and locks live under `renders/`, the only
place the store's service account may replace an object; nothing anywhere is deleted.

## Who may do what

The scheme is Paperwing's, in `studio/webapp/auth.py` and `middleware.ts`:

- **`STUDIO_PASSWORD`** signs in to edit.
- **`STUDIO_VIEW_PASSWORD`** (optional) signs in to look only.
- **`STUDIO_SESSION_SECRET`** is the key of the 14-day session cookie: a long random string (`openssl rand -hex 32`).
  It is required on Vercel. Without one of at least 32 characters, no one can sign in there, because a view sign-in
  could otherwise be used to test edit passwords offline. On this machine a new one is made each time the site starts.
  The cookie is also keyed on the passwords, so changing a password signs everyone out.
- **`STUDIO_READ_TOKEN`** (optional) lets a machine (a Claude Code session) read with `Authorization: Bearer <token>`,
  for GET only.

On Vercel every page and every API call needs a sign-in, and a site with no password at all opens to nobody. Writes
are accepted only as JSON from the site's own origin. Failed sign-ins are slowed and limited per client; when many fail
at once they are slowed further, but no one is locked out. On this machine the site answers only at its own address
(127.0.0.1, localhost or an IP address), so another web page cannot read it through your browser.

`STUDIO_FOLDERS` (optional, e.g. `films/*,experiments/tianmu_*`) limits which films the site lists.

Media never pass through the function. `/api/media/<object>` answers a signed-in browser with a 302 to a V4 signed link
(valid up to 12 h, reused for 6 h so the browser caches). The link is signed by the service account itself (`signBlob`).
Only files of films and experiments are handed out; drafts, locks and anything else in the bucket are not. On this
machine the bytes are streamed instead, with Range support.

## Running asks and picks

`python -m studio.webapp apply <area>/<film>[@N] [--draft] --work DIR [--budget USD] [--yes] [--no-render]
[--dependents]` (`studio/webapp/apply.py`) runs a version's asks and picks (or the open draft's) on a machine with the
studio:

1. it pulls the version into a new folder under DIR, `DIR/<area>_<film>_v<N>_<time>/` (never one that exists): the
   film's script in `film/`, its work folder in `work/<slug>/`;
2. it writes the asks into that work folder's `production.json`, as `studio/plan.py` reads it: `overrides`, the next
   `takes` (an ask for two takes of a key frame or clip makes them one after the other; the one before goes to
   `old/`), `prompts` (new: the written text, which the plan wraps as it wraps its own; part of the fingerprint), new
   takes of a line or cue (`speech_takes`, `music_takes` for that line or cue, each new take routed on its own, with
   `deliveries` (new) for speech and a provider `voices` entry: the ask's voice, else the version's, else one the
   film's family used on that route, else the route's `default_voice`), and `cast` (new: `{"friend": {"prompt",
   "shots"}}` makes `image:REF_friend` at 1:1 and gives it to the key frames of the tagged shots as a reference
   picture; `shots` is the whole list the site sent, an empty one untags; Li Bai keeps film.py's own tags as well),
   and `grade` (new: `{"B11": {"slope", "offset", "power", "sat"}}`, which `studio.edit` applies to the shot's clip
   as it conforms the cut, with the arithmetic the site previews; a grade alone runs only `studio.timeline` and
   `studio.edit`, and sends nothing).
   Takes are counted across asks: two asks for B11 make takes 2 and 3 in two rounds, two for line u05 make
   `u05_t2` and `u05_t3`; an ask is marked done only when all its takes were made. An ask that cannot run as it
   stands is skipped with a word on why ("u05: Gemini 3.8 Flash TTS needs a voice for libai; none is set ...") and
   the rest run: a route `studio/models.toml` no longer has, a provider voice no one named, a music route too short
   for the cue, a key frame the film does not make, a sheet with no description, a take past the ninth. Tagging a
   character with no sheet (and none asked) is skipped too, and the tags stay in the notes;
3. the picks: a line's take is copied into `voice/raw/` (a take from elsewhere as `<line>_tp<n>.wav`) and named in
   `voice/choices.json`, which `studio.voicecheck` now follows whatever the transcription says; a cue's take likewise
   into `score/takes/` (`<cue>_sp<n>.wav`) and `score/choices.json` (`studio.score pick` follows it; `studio.score
   choose` puts choices in place without the listening model); a level goes to `cue_gain` (new: `studio.timeline`
   gives the cue that level, and the mix reads it from the timeline); a key frame, clip or sheet is put in its place
   as the journal adopts a file (the one there moves to `old/`, and `journal/accepted.json` takes the picked file as
   the answer to the request as it is now, `source: "pick"`), so what is made from it later follows it;
4. without `--yes` it is a dry run: it pulls the records only, builds the plan, prints each request with its take,
   route and estimate (the plan's own prices), the picks, the local asks it will not run and the total, and removes
   the folder again. Nothing is sent, spent or saved;
5. with `--yes` (refused while the film is locked): `production_approved` and budgets of what was spent so far plus
   `--budget` dollars (default 5) for the units the asks use, then `python -m studio.produce run --only <exactly the
   asked requests>` (with `--dependents`, also the tagged shots' key frames and the clips of shots whose key frames
   were made), then as the changes need `studio.voicecheck`, `studio.score pick` or `choose`, `studio.timeline`,
   `studio.mix`, and `studio.edit` (not with `--no-render`). The go-ahead and budgets are put back as the version
   had them whatever happens, a note goes into `notes/CHANGES.md`, and the folder is saved as the film's next
   version, labelled "Applied: ...", with its `site/edits.json` marking the asks that ran `done` and the applied
   picks, levels and tags cleared (they are in the version's files now). Renders that were not made again are kept
   from the version applied. A draft that was run is marked saved; one changed while the run went on stays open,
   with its changes, on the new version.
   - Once `studio.produce` has sent anything, a later step that fails does not lose it: the version is saved all the
     same, labelled "Applied: 2 new takes; render failed at studio.voicecheck: exit code 1" (exit code 1). A step
     that fails before anything was sent saves nothing (exit code 2) and keeps the folder.
   - Nothing sent, picked, levelled or tagged (every ask skipped or on a route it does not send): no version is
     saved, "nothing to save" (exit code 0).
   - A version saved on the site while the run went on: if it changed only notes, they are merged with the run's
     (each note, ask, pick on its own, as "Sync onto version N" does), so nothing saved meanwhile is lost; if it changed
     the film's files or other records, the run is not saved (exit code 1) and its folder is kept.
   - `--report FILE` writes what happened as JSON; the exit code is 0 for done (saved, nothing to save, or a dry
     run), 1 for sent but not ended well, 2 for refused (nothing spent).

An ask for one of the studio's own routes (`local:`) is listed, not run: those steps need the machine's models
(studio.stills, studio.voice, studio.score gen, studio.motion), then `python -m studio.produce adopt`. So is one for a
route a connected tool or a person makes (`execution = "agent"`). Only `runnable` routes are sent.

On a local site started with a work folder, `python -m studio.webapp --edit --work DIR`, the Runs page runs the same
command: `POST /api/run/<area>/<film> {budget, dryRun}` starts it in a subprocess for the film's draft (or its latest
version), one run per film at a time, refused while the film is locked (a dry run is still allowed) or when nothing
is asked. With no `STUDIO_PASSWORD` a run is started only from this machine (the connection's peer is a loopback
address); from another one it answers 403, "Set STUDIO_PASSWORD to run from another machine". `GET
/api/run/<area>/<film>` gives `state` (`idle`, `running`, `done`, `failed`), `exit`, `started`, `finished`, `dryRun`,
the last 200 lines of its `log` (kept in `DIR/.runs/`, with the run's report beside it), `estimate`, `command`,
`draft`, and:

| field | |
|---|---|
| `from` | the version the run started from (idle: the one a run would start from) |
| `pending` | the version a run started now would start from |
| `version` | the version the run saved: a number only once it has finished and saved one, else `null` |
| `label` | that version's label ("Applied: ...") |
| `nothing` | true when it finished with nothing to save |
| `skipped` | `[{ask, why}]`: asks it could not run (`ask` is null for a level or tag) |
| `notRun` | asks for routes it does not send, as text |
| `failedAt` | the step that failed (`"studio.voicecheck: exit code 1"`), saved or not |
| `notSaved` | why what it made was not saved |
| `refused` | why it did nothing |

On Vercel, or without `--work` (and with `--demo`), both answer 501 with the command to run instead.

On the hosted site, once the owner has set up the studio's Cloud Run job (`docs/CLOUD_RUN.md`) and added its line
to `studio/store.json`, the same two endpoints run the command there: `POST /api/run/<area>/<film> {budget, dryRun,
dependents?}` starts one execution of the job for the film's draft (or its latest version), with a budget above 0
and at most $50 (`cloudrun.MAX_BUDGET_USD`; none given: $5), one run of a film at a time (409 while one goes);
`{cancel: true}` stops it (what it made is not saved). `GET` answers with the film's newest execution in the same
shape as a local run, plus `cloud: true`, `execution`, `url` (its page in the Cloud console), `phase` (queued,
running, succeeded, failed, cancelled), `cancelled` and `message`; the log goes only to editors, and the Queue reads
it every 10 seconds while the run goes (Cloud Logging's reads are a quota the project shares). The film view's
`runs.cloud` says whether the person may run there, and `runs.runner` where runs are made at all, whoever asks:
`local` (a local site started with `--work`), `cloud` (the hosted site with Cloud Run set up) or `null` (neither);
`runs.hosted` is true on Vercel. Before that line is in `studio/store.json`, the hosted site answers 501 with the
command, as before, and with `runner` null the Queue shows no Run button: it says that runs happen in a studio on
your own computer, with the command to copy and one line on turning runs on (on Vercel, `docs/CLOUD_RUN.md`; here,
`--work`). `dependents: true` (on either) adds `--dependents`.

## Run it here

```bash
bash scripts/build_site.sh                 # the pages, into studio/ui/dist/studio/
python -m studio.webapp --demo --edit      # a small made-up film in an in-memory bucket: http://127.0.0.1:8766/studio/
python -m studio.webapp --edit             # the real bucket (a one-hour token; docs/STORAGE.md, "Access")
python -m studio.webapp --edit --work ~/studio-runs   # ... and run asks from the Runs page
```

For work on the pages: `cd studio/ui && npm run dev` (http://localhost:5174/studio/, with /api sent to port 8766).
Tests: `python -m unittest tests.test_site`. They cover the API over the fake bucket, every checkpoint and refusal,
the media proxy, `middleware.ts` run by Node against cookies signed by the Python code, the production stages, the
takes index, the record's format 2 and its merge, and `apply`: a dry run, picks end to end, and the spending path
with `studio.produce` stood in for (no provider and no real bucket is reached), including a failing step after
takes were paid for, two asks on one line or key frame, saves made while a run goes on, a run with nothing to send,
skipped asks and tag lists. The engine's new settings (prompts,
deliveries, cast, cue levels, chosen takes) are tested in `tests/test_models.py` (`Asked`).

`VITE_DEMO=1 npm run build` builds a self-contained preview (`studio/ui/src/demo.ts`). It runs the same pages over a
static copy of some versions, keeping drafts and versions in the browser.

## Put it on Vercel (the owner's steps)

The site is built like Paperwing's:

- `vercel.json`: the pages are built by `scripts/build_site.sh` into `studio/ui/dist`. `/` opens `/studio/`. `/api/*`
  goes to the Python function `api/studio.py`, which uses the standard library only. The security headers are
  Paperwing's.
- `middleware.ts` guards every page.

Production deploys from `main`, so these steps start once this work is merged there.

1. **Create the Vercel project.** In the Vercel team that should own it (Paperwing's is `ztw`), choose Add New →
   Project → import `zwangab91/cinema`. Name it `cinema-studio`. Vercel finds two apps (`api`, `studio/ui`) and offers
   the Services preset: set Application Preset to Other instead, and import the whole repository rather than either
   folder ("Import single project"). `vercel.json` at the top sets the build, the function and the routes.

   If `cinema` is not in the Import Git Repository list, the Vercel GitHub App was given only some repositories. Do
   not paste the repository's address instead: that opens a "Cloning from GitHub" page, which makes a new copy of the
   repository (and refuses the name `cinema`, which is taken). Click Adjust GitHub App Permissions under the list (or
   GitHub → Settings → Applications → Vercel → Configure). Under Repository access, add `zwangab91/cinema` and click
   Save. Then go back to Add New → Project, where `cinema` now has an Import button.
2. **Set the environment variables** (Settings → Environment Variables, Production):
   - `STUDIO_PASSWORD`
   - `STUDIO_SESSION_SECRET`: the output of `openssl rand -hex 32`
   - optionally `STUDIO_VIEW_PASSWORD` and `STUDIO_READ_TOKEN`
3. **Let it reach the bucket without a key.** Settings → Security → turn on Secure Backend Access with OIDC Federation
   (Team issuer mode). Then, in Google Cloud Shell, signed in as the project's owner, run this with `STUDIO_ORIGIN` set
   to the site's production address (Settings → Domains). `cinema-studio.vercel.app` belongs to another Vercel
   account, so Vercel gave this project an address with a suffix:

   ```bash
   STUDIO_ORIGIN=https://<the production domain> VERCEL_TEAM=ztw VERCEL_PROJECT=cinema-studio bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_site.sh)
   ```

   It makes the pool `cinema`, whose provider `vercel` trusts only that project's production deployments. It lets the
   bucket's account (`cinema-store`) be used by them and sign its own links, and it allows the site's address in the
   bucket's CORS. It touches nothing of storyvid's. `studio/store.json` already names the pool.
4. **Redeploy** (Deployments → … → Redeploy) so the variables apply, and open the production address.

5. **Optional: run retakes from the site.** Follow `docs/CLOUD_RUN.md` (one setup script in Cloud Shell, the two
   provider keys pasted when it asks, and one line added to `studio/store.json`). Until then the Queue has no Run
   button: it shows the command to run in a studio on your own computer.

If the project or team name differs, pass it to `setup_site.sh` (`VERCEL_TEAM`, `VERCEL_PROJECT`, `STUDIO_ORIGIN`).
The site's error then names what to fix. For example, "Google's token exchange refused this identity: HTTP 400:
invalid_target" means the pool or its provider does not exist yet (step 3 not run); with invalid_grant instead, the
provider exists but names another team, project or issuer mode.
