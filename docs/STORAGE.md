# Long-term storage for the films' outputs

Asked for by the owner in December 2026: keep everything a film is made of (story, prompts, generated assets) in
Google Cloud, following the convention of [storyvid's docs/STORAGE.md](https://github.com/zwangab91/storyvid/blob/main/docs/STORAGE.md).
This file says how that convention is applied here and where it differs. "Status" at the end says what is built and
what is in the bucket.

## Why a bucket

- This repository is public and holds code, docs, tests and the files that define a film (`films/<id>/film.py` and
  its exports). A film's outputs are several gigabytes and private, so they do not belong in git.
- The films are made in a cloud session whose machine is reclaimed when the session ends. What is not in the bucket
  (or in git) is gone.

**The rule** (storyvid's): the repository holds what defines a film; generated outputs live in object storage.

## The store

- **Google Cloud Storage**, one bucket, `gen-lang-client-0687362599-cinema` (us-east1), in the same Google Cloud
  project as storyvid's bucket ("Paperwing Animation Production") and with the same settings.
- **Its own bucket, not a folder in storyvid's.** The Paperwing site lists every folder under `films/` of its bucket
  as a Paperwing film, and a film made here is not one. A bucket of its own also means the token a save uses can
  see nothing else.
- **Private**: uniform access, public access blocked. Nothing here hands out links.
- **Keyless.** No key file exists and no long-lived secret is stored anywhere. A save needs a short-lived access token
  for the store's service account (one hour; up to 12 only in a project inside an organization), which the owner
  mints in Cloud Shell (see "Access").
- Code reaches it through `studio/gcs.py` (the bucket over Cloud Storage's JSON API) and `studio/store.py`
  (what is kept, versions, save, pull, verify). Settings: `studio/store.json`.

## Layout

The same as storyvid's, for the parts a film here needs:

```text
films/<film-id>/                 a film, kept forever
  versions/000001.json           one record per save: the film on paper (film.py, screenplay, shot list with every
                                 prompt, subtitles), the small JSON the steps write, and a map of every file
  versions/000001/<record>       that version's records again as plain files (film/screenplay.md,
                                 stills/prompts.json ...), to open and read in the console
  media/<path>/<stem>.<hash8>.<ext>   what the models made, content-named, never overwritten
experiments/<run-id>/            a trial that is not the film (a model that was tried), laid out the same
renders/films/<film-id>/<path>   what the edit assembles (the film, delivery copies, the mix): only the latest
                                 is kept, the next save replaces it
renders/films/<film-id>/<path>/<stem>.<hash8>.<ext>   an earlier cut, kept beside the latest (`save --keep-renders`)
                                 (the cut is the edit's `out/<SLUG>.mp4`, SLUG from the film's film.py, whatever
                                 id the film is saved under; another film in `out/` is kept only with --render)
renders/drafts/<area>/<id>.json  the studio site's unsaved notes on a film (docs/SITE.md), replaced as they change
renders/locks/<area>/<id>.json   the site's Golden Master lock on a film
```

- A film's id is its folder name in `films/` (`tianmu`).
- Media files are never overwritten. Names are readable plus a short content hash
  (`media/clips/P08.1a2b3c4d.mp4`), so a re-render adds a file and the console listing still makes sense. They carry
  `Cache-Control: private, max-age=43200, immutable` and their SHA-256 as object metadata.
- A version is written only if its number is free (a generation precondition), so two saves cannot both become
  version N.
- **Where the story and the prompts are.** In the version record, under `records`, and again as plain files beside
  it, because nobody reads one 440 KB line of JSON in a console: `versions/000002/film/screenplay.md` (the story),
  `film/shots.json` (every shot with its prompts), `stills/prompts.json` (the image prompts as they were sent),
  `film/film.py` (the source of all of it, with the music prompts and the voice directions). A work folder's
  `notes/` (what a version changed and why) is kept the same way: `versions/000003/notes/CHANGES.md`. The copies are written
  once with the version and never changed; the version record stays the source, and `verify` compares them with it.
- storyvid's drafts, checkpoints, locks, previews and `archive/` belong to its site and its runs; nothing here
  writes them.

## What is kept

| Kind | Here | Kept |
|---|---|---|
| The film's record | from the repository's film folder: `film.py`, its fixes (`fixes.json`, studio.fixes) and every other top-level text file there (`.py .json .md .txt .srt`), with `screenplay.md`, `shots.json` and `subtitles.srt` made again from the film as loaded before each save; from the work folder: `timeline.json`, `stills/prompts.json`, `stills/accepted.json`, `voice/voice.json`, `voice/lipsync.json` (studio.lipsync), `score/score.json`, `mix/mix.json`; which models were asked for what and what it cost: `production.json`, `journal/attempts.json`, `journal/spend.json`, `journal/accepted.json` (docs/MODELS.md), and the paid calls outside the plan, `journal/services.json` (studio.ledger); what was done to a clip after it was accepted: `clips/mended.json` (studio.mend), `clips/restored.json` (studio.restore) | every version, forever, as text in the version record and as plain files beside it |
| The work folder's notes | the text files of `notes/` (what changed in a version and why, the prompts as they were sent, the prompt overrides; any depth); its pictures (contact sheets, before and after) | the text every version, forever, as records (so `versions/<n>/notes/CHANGES.md` opens in the console); the pictures as files, every one forever |
| What the models made | key frames and their earlier takes (`stills/`, `stills/old/`), depth and masks, optical flow, every voice take and the chosen parts, every score take and the chosen cues, the acted faces, the clips; takes set aside when another took their place (`old/` beside them); what a provider returned or a person imported, as it came, with its receipt, the request written out for it and the voice guide it was made to (`journal/media/`, `receipts/`, `handoffs/` and a handoff's own folder, `conditioning/`), and any answer of a provider's the studio could not read (`journal/answers/`); voice lines set aside (`voice/parts/old/`), frames imported from elsewhere (`stills/imported/`), the cast's pictures a film names (`cast/`), the mouth curves of acted clips (`clips/*.npy`) | every take, forever (`media/`) |
| Free to rebuild from those | the mix and its stems, the rendered film; a delivery copy only when `save --render out/<file>` names it | latest only (`renders/`); an earlier cut only when asked |
| Scratch | prompt-embedding caches (`stills/emb/`), previews and check images, rough cuts, the edit's parts, temp files, model downloads, what the journal rebuilds (`journal/hashes.json`, `journal/requests.json`) | never saved |

`python -m studio.store plan films/<id>` lists all four for the work folder as it is, and `save` names the scratch
files it passes over (all but the edit's and the mix's intermediates, `mix/premaster.wav`, `*_picture.mp4` and
`*_picture_parts/`, and hidden, temp and backup files), so nothing worth keeping is left out silently. Until 16 December 2026 the tables missed the mend's and the
restore's notes, a handoff's own folder, `voice/parts/old/`, `stills/imported/`, `cast/` and `clips/*.npy`, and `save`
named only skipped films: versions 16-18 of `experiments/tianmu_full_gpt-image-2.6` do not hold them, and its review
record (`experiments/tianmu_retake_review`, version 4) holds the copies. The rules are the `MEDIA`, `WORK_RECORDS` and `RENDERS` tables at the top of `studio/store.py`.

《梦游天姥吟留别》 cost no money to generate (every model ran locally), so "paid outputs" reads "what the models
made": hours of computing, and not reproducible bit for bit. A film that gives work to a provider (docs/MODELS.md)
has paid outputs in the plain sense; they are kept the same way, with the journal that says what each one cost.

## Saving and loading

- **A version is a deliberate checkpoint**: a cut that was delivered. It is a whole snapshot (it lists exactly what
  the film was made of), and a file that did not change keeps its object, so a second version uploads only what
  changed.
- **Before a save** (since 18 December 2026): the film's records are copied to an empty folder and loaded there. A
  film that cannot load from its own records is refused (HTTP 409), so a version can always rebuild itself. Then
  `screenplay.md`, `shots.json` and `subtitles.srt` are made again from the film as loaded (film.py with its fixes,
  and the work folder's voice) and written where they differ; `plan` says which would change, `save --no-refresh`
  keeps them as they are. `python -m studio.rounds save` does a round's two saves, their secrets scan and
  `verify --download` in one command (CLAUDE.md).
- **Save**: `python -m studio.store save films/<id> --keep-renders --what "..."`. With `--keep-renders` each cut is
  stored by content beside the earlier ones; without it the new cut replaces the last under the same name, and the
  earlier version no longer has its cut. Every round of a goal loop saves with it. Files go up first, then renders, the version
  record last, so no version ever points at a file that is not there. A save that is cut short (a dropped
  connection, an expired token) carries on from what reached the bucket when it is run again. The journal's
  records are read under the journal's own lock, so a version never holds a journal caught between two of its
  files: while a `studio.produce` command is at work in the folder, the save stops, says so, and is run again
  afterwards.
- **Load**: `python -m studio.store pull films/<id>[@N] [--renders]` writes a version back into the work folder,
  checking every file's SHA-256; the steps then skip what is there. Two things in the work folder are not written
  over by a load. The journal of what models were asked (`journal/attempts.json`, `spend.json`, `accepted.json`) is
  **merged** with the version's: a request sent from this folder since the version was saved stays on record with
  what was set aside for it, so loading an earlier version cannot make the studio send, and pay for, the same
  request twice (docs/MODELS.md, "In the bucket"). The paid calls outside the plan (`journal/services.json`) are
  merged the same way, booking by booking. And a `production.json` that is already there is kept: it
  holds the go-ahead and the budgets given on this machine. If the version's journal or the one here cannot be
  read, or another command is writing the journal, the load stops with nothing changed. Where the same request was
  sent from this folder and from the version's, each not knowing of the other, the load says so in a line of its
  own: both sendings stay in the budget until the second is settled.
- **Add to a record**: `python -m studio.store save experiments/<id> --folder DIR --add --what ".."` lays a plain
  folder over the latest version instead of replacing it: what the folder holds is added (or replaces the file of
  the same name), and every record, file and render of the latest that the folder has not got is kept as it is. A
  companion record that grows round by round is saved this way from a folder holding only the new round, without
  fetching the rest first (`experiments/tianmu_retake_review` was 3.9 GB by version 5).
- **Read**: the records of a version are plain files under `versions/<number>/`; `python -m studio.store readable
  films/<id>[@N]` writes them for a version that lacks them (a save does it itself).
- **Check**: `python -m studio.store verify films/<id>[@N]` compares every object's size and MD5 with the version
  (`--download` reads every byte and checks its SHA-256; `--local` also compares with the files on disk).
  `python -m studio.store bucket` prints the bucket's settings and marks any that are not as documented here.
- **Nothing is ever deleted from the bucket by the code or by Claude.** The code has no delete; the service account
  could not delete or overwrite outside `renders/` if it tried.

## Access

storyvid's runs happen on GitHub's and Google's machines, which prove who they are without a key (Workload
Identity Federation). A film here is made inside a Claude Code session, and its files exist only there, so the
session itself has to upload them, and a session cannot sign in to Google Cloud. Hence:

1. The owner runs `scripts/setup_storage.sh` in Cloud Shell (once to set up; again whenever a save needs a pass):

   ```bash
   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_storage.sh)
   ```

   It creates what is missing (the bucket, the service account, the owner's permission to act as it) and prints the
   settings line and a **one-hour access token** for the service account.

   For a token that lasts longer, up to 12 hours (Google's limit), put `HOURS=12` in front:

   ```bash
   HOURS=12 bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_storage.sh)
   ```

   **This works only for a project inside an organization.** Google gives a token over an hour only to a service
   account that the organization policy `constraints/iam.allowServiceAccountCredentialLifetimeExtension` names
   ([`gcloud auth print-access-token --lifetime`](https://docs.cloud.google.com/sdk/gcloud/reference/auth/print-access-token),
   [extending a token's lifetime](https://docs.cloud.google.com/organization-policy/restrict-service-accounts)).
   Setting a policy takes `orgpolicy.policy.set`, which the Organization Policy Administrator role carries; that
   role can be granted only on an organization, and the project Owner role does not carry the permission
   ([the role's lowest level](https://docs.cloud.google.com/iam/docs/roles-permissions/orgpolicy)). A project with
   no organization above it, which is every project made with a personal Google account (AI Studio's included),
   therefore gets one-hour tokens and nothing longer. The store's project was made by AI Studio under a personal
   account, so it is almost certainly one of these; on 17 Dec a token asked for with `HOURS=12` was refused by the
   bucket under three hours after it was minted.

   The script's line `above the project:` says what is above the project. With no organization it shows Google's
   refusal, explains it, and gives a one-hour token. Inside an organization it asks to name the store's account in the
   policy, on this project only, with `gcloud resource-manager org-policies allow`; a newly named account can take about
   15 minutes to get longer tokens, and until then the script gives a one-hour token and says to run it again. Either
   way the last lines give the token's real lifetime and end time **as Google reports them** (its tokeninfo endpoint),
   and say why when that is shorter than asked.
2. The owner pastes the token into the secure form the session shows for `storage.googleapis.com`, or adds it
   as a network secret for that host in the environment's settings (type: bearer token). The session's network
   proxy adds it to requests to that host; the code and the chat never see it. Outside a Claude Code session,
   `CINEMA_GCS_TOKEN` holds it instead (storyvid's `PAPERWING_GCS_TOKEN`).
3. The token can read and add files in this one bucket, replace files under `renders/`, and nothing else; after the
   end time the script printed it is worthless. Remove it from the environment's network secrets afterwards: a
   request to that host with an expired token is refused, even for public files.

Keyless access from GitHub Actions (storyvid's way) is not set up: nothing here runs there yet.

## Retention settings

As storyvid's: **Autoclass on, final class Archive** (files nobody opens move to colder classes and stay; nothing
is deleted for inactivity); **soft delete 30 days** (a replaced render can be restored for a month). Unlike
storyvid's bucket this one has **no deletion rule at all**. The project's budget alert on Cloud Storage spending
covers it. At Standard prices a film like 《梦游天姥吟留别》 (about 6 GB) costs about 12 cents a month, and less as
it goes cold.

## Browsing

Google Cloud Console's Storage browser (the film and its delivery copies play there), or `gcloud storage` on a
signed-in computer:

```bash
gcloud storage ls gs://gen-lang-client-0687362599-cinema/films/tianmu/versions/
gcloud storage cp gs://gen-lang-client-0687362599-cinema/renders/films/tianmu/out/tianmu.mp4 .
```

## Status (December 2026)

**Built** (tests: `tests/test_store.py`, offline against `tests/gcs_fake.py`): `studio/gcs.py`, `studio/store.py`
(`python -m studio.store --help`), `scripts/setup_storage.sh`.

**In the bucket** (9,192 objects, 26.16 GB when counted on 16 December 2026 at the GPT film's version 15, before its
versions 16 to 20, the review record's later versions and the film-studio skill's saves; the table goes on past that
count, and `python -m studio.store bucket` lists every film and experiment with its latest version. Saved on 13 December: the film's first two versions and
the LTX trial; on 14 December: the film's third version, the model comparison, the key-frame review's rounds, and
then the twelve full films made from the reviewed key frames and their sound; on 16 and 17 December: the GPT film's
retake after the director's review, and that review's working record; from 17 December: the film-studio skill and
what it was written from):

| What | Version | Holds |
|---|---|---|
| `films/tianmu` | 1: the first cut (code at `ab18088`) | 9 records; 383 files, 2.24 GB (key frames and their earlier takes, depth, flow, voice takes and parts, score takes and cues, the 62 clips); its master kept beside the latest render, `renders/films/tianmu/out/tianmu.02ceec20.mp4` (0.79 GB) |
| `films/tianmu` | 2: the second cut, the face acts in five shots (code at `cd14207`) | 9 records; 398 files, 3.04 GB (377 of them are version 1's objects; new: the six re-rendered clips and the acted faces); 8 renders, 2.11 GB: the master `out/tianmu.mp4`, the 1080p and 720p delivery copies, the mix and its four stems |
| `films/tianmu` | 3: the second cut unchanged, with the studio's production record (code at `779f645`) | 10 records: version 2's, `film.py` with the film's model routes (`PRODUCTION`), and `journal/accepted.json`, the 219 requests taken into the journal on 13 December; no new files |
| `experiments/tianmu_ltx_video` | 1: a local video model tried for real motion, rejected | 7 records (notes, prompts, settings, the scripts); 20 files, 12 MB (the five clips, contact sheets, run logs) |
| `experiments/tianmu_compare_<image model>_<animation route>` | 1 each, 11 experiments: the test minute D02-D07 with key frames by FLUX.2 klein 4B, Nano Banana 3, GPT Image 2.6 or FLUX 3.1, animated by the local 2.5D steps, Gemini Omni 1.2 Flash or Seedance 2.5 (klein's own 2.5D minute is the film) | 12 records each: the film definition the set was made with (`film/`; for the three new models one number differs, where Li Bai's face is in D03), production settings, journal, `notes/README.md` (what the set is, its cost) and `notes/prompts.json` (every request's exact prompt, references, settings and cost); 37-56 files, 0.13-0.24 GB (key frames, clips) |
| `experiments/tianmu_compare_sound_gemini-tts_lyria` | 1: the minute's narration by Gemini 3.8 Flash TTS and its score by Lyria 3 Pro and Lyria 3.5 | 14 records; 138 files (most shared with the film); 17 renders, 0.74 GB: the five mixes and each voice's parts |
| `experiments/tianmu_compare_overview` | 1: a plain folder: the one-minute variants, side-by-side reels, contact sheets, sound mixes and cost table (`out/`), the comparison report and the key-frame review page as published (`pages/`), and the scripts that made them (`tools/`) | 435 files, 2.44 GB |
| `experiments/tianmu_full_gpt-image-2.6` | 1-12: the whole film's 84 key frames by GPT Image 2.6, one version per review round (14 December): 1 the first set, then the owner's retakes and their fixes, 12 C10 restored with its stone lions removed | each version: the frames as they stood at the end of the round, every take made by then (kept and not), and `notes/`: `CHANGES.md` (the owner's request quoted, why, what changed, and for every changed frame the exact prompt before and after with the words that changed, the takes not kept and the round's cost), `prompts.json` (the exact prompt of every frame), `HISTORY.md`, the per-model prompt patch as it stood, before/after contact sheets; 749 objects, 0.69 GB in all |
| `experiments/tianmu_full_nano-banana-3` | 1-3: the same for Nano Banana 3 (first set, three retakes, C10 made from C09b) | as above; 314 objects, 0.22 GB |
| `experiments/tianmu_full_gpt-image-2.6` | 13-14: the whole film animated by Gemini Omni 1.2 Flash from version 12's key frames (59 shots; the three speaking shots made by the local 2.5D and face-acting steps, because Omni cannot be given a recorded line), 13 with the Qwen3-TTS voice, 14 with Gemini 3.8 Flash TTS, each with three scores | each version: the key frames, the 59 clips, the speaking shots acted to its voice, its voice parts, timeline, production record and journal, and `notes/`: `CHANGES.md` (the owner's requests quoted, what the version is and why, its requests and cost, the voice check), `clip_prompts.json` (every Omni request word for word, with its start frame, length, settings, job and cost), `speaking_shots.json`, `credits.json` and contact sheets of every clip; 3 renders each, the delivered films, one per score (1080p, AAC 256 kb/s); 2,996 MB and 1,871 MB uploaded |
| `experiments/tianmu_full_nano-banana-3` | 4-5: the same for Nano Banana 3, from version 3's key frames | as above; the renders carry AAC at 192 kb/s (at 256 kb/s the files were over the app's 400 MiB upload limit); 3,132 MB and 1,793 MB uploaded |
| `experiments/tianmu_full_sound_gemini-tts_lyria` | 1: the full film's sound: the Gemini 3.8 Flash TTS narration and its transcription checks, the Lyria 3 Pro and Lyria 3.5 scores, and the six mixes (2 voices x 3 scores) | 14 records, among them `notes/speech_prompts.json` and `notes/music_prompts.json` (every request word for word with its takes and cost); 276 files; 12 renders (the six mixes and their settings); 1,457 MB uploaded |
| `experiments/tianmu_full_gpt-image-2.6` | 15: the retake after the director's review of version 14 (16 December): new prompts for every shot, two reference sheets for Li Bai (court and dream), every key frame remade, the fairyland's frames back to the original's with only Li Bai changed, and the first five clips | the work folder: 81 key frames and every take made for them, the reference sheets, the score takes, P01-P05's clips, the production record and journal, and `notes/`: `CHANGES.md` (the owner's requests quoted, what changed and why, the cost so far, what is not done), `frame_prompts.json` (every frame's exact prompt, references, settings, how it was made and its job), `clip_prompts.json` (every shot's clip prompt), `film_patch/` (the retake's film patch and the script that builds it), the decisions log, the continuity bible, the costume research, contact sheets; 611 files, 1,092 MB |
| `experiments/tianmu_full_gpt-image-2.6` | 16: the checkpoint after the clip round (16 December): every shot animated and reviewed, C04 and D02's key frames edited, the score in period instruments, field-recording ambience, the cut and its mix | 1,125 files, 5,902 MB: the work folder with every take in the journal, and the mix and its four stems as renders. The cut itself (`out/tianmu.mp4`) is not in it: the save looked for the cut under the film's bucket id (`out/tianmu_full_gpt-image-2.6.mp4`) instead of its own name and passed over it without a word. Fixed in the store; a saved version cannot be changed, so the site shows version 16 as its animatic, and the next version carries its cut |
| `experiments/tianmu_full_gpt-image-2.6` | 17: the cut the nine-reviewer re-audit watched (16 December): every spot effect re-synced to the retaken picture, the mix made again (-16.1 LUFS), the re-audit's verdicts in `notes/ROUNDS.md` | 56 records; 1,125 files; 6 renders, 1,552 MB uploaded, saved with `--keep-renders` so each is content-named and kept: the cut `out/tianmu.mp4` (H.264 1080p, AAC 256 kb/s, 11:34.5, 817 MB, `renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.b6b0e8ee.mp4`), the mix and its four stems. The first version of this film the site plays as a film since 14; versions 1-12 (key frames), 15 (five shots' clips) and 16 (the slug bug) show their animatic |
| `experiments/tianmu_full_gpt-image-2.6` | 18: the round 6 cut (16 December): the providers' dropped frames mended, titles, grades and trims, 12 shots retaken (P06's futou; Li Bai's face in B10, C04, C08, D01, E02, F01, F04; C10's doors burst, C08's slabs fall, D04, B08's tooth), mix15 (-16.1 LUFS); round 7 begun (the owner's notes, the clips re-mended, the lip-sync comparison, the identity scan) until the owner paused the loop | 56 records; 1,232 files; 6 renders, 3,668 MB uploaded, saved with `--keep-renders`: the cut `out/tianmu.mp4` (16,614 frames, 11:32.25, 812 MB, `renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.6adffa40.mp4`), the mix and its four stems. The clips in it carry round 7's re-mend, made after this cut. `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 19: the round 7 cut (16 December), made from the owner's notes after the pause: lip sync for P07 and P08; Li Bai's body language in B03-B05 and B10; C03's dragon; C07-C08 realism; C09 and C10 reshot; Li Bai's face in C01, D01, E01, F01 and F03; D08's immortals; E01's continuity; the friend's face and one pavilion for P06-P08; one-tooth clogs after B08; detail restored in 13 clips; B06's drip; P02 and P04 realism; mix22 | 59 records; 1,443 files; 6 renders; 269 files (3,770 MB) uploaded, saved with `--keep-renders`: the cut `out/tianmu.mp4` (16,613 frames, 11:32.21, 938 MB, `renders/experiments/tianmu_full_gpt-image-2.6/out/tianmu.10e3df04.mp4`), the mix and its four stems. The first version with `clips/mended.json`, `clips/restored.json`, `cast/libai.png` and the handoff folders, which the store passed over before (see above). `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 20: version 19's cut and work unchanged, with the notes written after its save (the round 7 saves verified, the decision on a longer storage token) | 59 records; nothing new to upload; the cut is version 19's `out/tianmu.10e3df04.mp4`. `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 21: version 20 with the 13 soft clips restored (Topaz Starlight Precise 2.5 at the same frames and timing: D02 and F04, Seedance; A02 B02 B03 C06 C07 D01 D03 D07 E07 F05 F06, Omni) and the cut made again from version 20's timeline and mix (owner, 18 December: "Only the 13 soft clips") | 61 records, 1,456 files, 6 renders; 27 files (1,674 MB) uploaded, the new cut among them (`out/tianmu.mp4`, 1,010 MB, 692.208 s). Its shot-list exports were made from an older `retake.json` than the cut's (put right in 22). `verify --download`: clean (19 December, once the token was refreshed) |
| `experiments/tianmu_full_gpt-image-2.6` | 22: version 21 with the cut's `retake.json` made again (round 7's `make_retake.py` on its own inputs, kept in the review record; the timeline made from it is the cut's in every shot, line, effect and cue) and the shot-list exports written from it; picture and sound unchanged | 61 records; nothing new to upload. `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 23: round 9, the owner's 23 notes on version 21, with 9b (figures drawn to scale), 9c (B03/B04 凌波微步, C10), 9d (C10's light carried to its end frame) and 9e (Omni first, the owner's rule: the seven clips that waited for fal made on Omni 1.2 Flash at 1080p, Seedance only as a fallback): new key frames, P04 lip-synced, M3 rescored, 28 dissolves, D04/F03 glitches cut out, C10's flicker frame made again (3d95107), C08's thunder re-synced; `notes/ROUNDS.md` ('Round 9' to 'Round 9e') and `notes/decisions.md` | 127 records, 1,746 files, 6 renders; 345 files (4,391 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (H.264 1080p, 11:28.0, 16,513 frames, 924 MB, sha256 8eca2e64…, -16.1 LUFS). The interim version 22's cut is in review record version 7. `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 24: version 23 with P04 restored once the owner topped up fal (Topaz Starlight Precise 2.5, the same 249 frames; its lip sync scored again and passing, the line not moved) and the cut made again in the two parts that hold P04; `notes/ROUNDS.md` ('Round 9f') | 127 records, 1,747 files, 6 renders; 3 files (968 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (11:28.0, 16,513 frames, 929 MB, sha256 7ea163a4…, -16.1 LUFS). `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 25: round 10, the owner's notes on version 24, done a third time on version 24 pulled again after two container restarts: P02's emperor drawn to scale at his depth and Li Bai's back from his sheet; P05's guard's face; 天台 read tiān tāi; C10 starting on C09's last shown frame; F01 at real speed; the credits page dropped; the eunuch's edict re-voiced higher; B03, B04, C07 and C08 redesigned (the lake glide; the bolt, the flinch and the ridge collapsing), with B04's identity and build and C08's movement after the owner's later notes; P08 kept as in version 24 | 168 records, 1,903 files, 6 renders; 187 files (3,476 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (H.264 1080p, 11:13.5, 16,165 frames, 927 MB, sha256 83d66443…, -16.2 LUFS). `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 26: round 10, the owner's notes on version 25: C04's six-digit hand on the pine corrected by hand on version 25's own clip, with no new generation (the owner: '不用regen了'); C10 take 3 with Li Bai's beard back and its seam held by hand; the eunuch's echo taken out (his edict in a short room, voice I); B03 and B04 made again as real moonlit night exposures on Omni | 186 records, 1,937 files, 6 renders; 47 files (2,017 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (H.264 1080p, 11:13.5, 927 MB, sha256 a7ed0614…, -16.2 LUFS). `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 27: rounds 10y-10z, the lake (一夜飞渡镜湖月, 湖月照我影) as one camera move, the owner's choice of two Omni versions ('A'): from 04's wide view (宋画俯瞰) over 19's low glide down to 14's close shot of his reflection, three Omni 1.2 Flash takes joined first frame to last, split into B03 (frames 0-311) and B04 (frames 288-551) so that version 26's timeline and mix stay as they were; version 26's B03 and B04 kept as `clips/old/B03.17.mp4` and `B04.19.mp4`. Saved with add on version 26, pulled back after two container restarts (the old clip copies and the stems carried over) | 190 records, 1,942 files, 6 renders (13.0 GB); 8 files (1,041 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (H.264 1080p, 11:13.5, 931 MB, sha256 6ac8974f…, -16.2 LUFS; its sound is version 26's packet for packet, and its picture differs only in 196.3-219.2 s). `verify --download`: clean |
| `experiments/tianmu_full_gpt-image-2.6` | 28: round 11, the owner's seven notes on version 27: B03 and B04 (一夜飞渡镜湖月), his profile and his reflection made his own and photographic (Omni 720p edits of version 27's own clips, upscaled), and B03's push-in starts closer and runs slower (two Omni first-and-last-frame legs between version 27's frames); B08's line back at the bottom under the 谢公屐 gloss; C01 (千岩万转), the rock held still and his face his own (take C01_h_2); C04, the thumb taken out by hand on version 27's clip, with no new generation; 18b, 长嗟 re-voiced so 嗟 reads jiē (local TTS) and the mix made again. The old clips are kept as `clips/old/B03.18`, `B03.19`, `B04.20`, `C01.7`, `C01.8` and `C04.14`. Saved with add on version 27. Made a second time after the container's third restart, from version 27 pulled again, by the same scripts: the same clips and the same cut, byte for byte | 195 records, 1,956 files, 6 renders (13.1 GB); 25 files (1,896 MB) uploaded with `--keep-renders`; the cut `out/tianmu.mp4` (H.264 1080p, 11:13.5, 920 MB, sha256 c440f55d…, -16.2 LUFS; its picture differs from version 27's only in 194.9-344.7 s). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 1: a plain folder: the review and retake's working record | the review pages as published, the frame-by-frame audit of version 14 with its evidence, every comparison take (the fairyland's regenerations and edits, the toned and face-swapped trials, the abandoned segmentation trial), receipts, scripts and logs; `README.md` says what each folder holds; 5,035 files, 1,674 MB |
| `experiments/tianmu_retake_review` | 2: the clip round, with only about 600 of version 1's files (3,086 files, 931 MB in all) (every clip verdict per round with its evidence, the copy of every changed file, the run logs, the scripts, the sound-effect trials) and the session record | companion of version 16; `README.md` says what each folder holds |
| `experiments/tianmu_retake_review` | 3: version 2 plus rounds 5-7: the re-audits' briefs and reviewers' findings, every clip verdict, the copy of every changed file from before each change, every run log, the round 6 and 7 checks, the lip-sync comparison (Omni, OmniHuman 1.5, Seedance, sync-3), the identity scan, the scripts, and the session record to the owner's pause | companion of version 18; 8,165 files, 5,098 of them new (1,565 MB); the cut itself is left out (it is version 18's render). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 4: version 3 plus round 7 (the owner's notes): every fix's evidence, the lip-sync work, the softness trials and the restore, the checks on the new cut, the copy of every changed file from before each change, every run log (the mixer's memory work included), the scripts, the 36 work files the store passed over before (`rounds_5_7/work_extras/`), the owner's pasted pictures (`session/owner_images/`) and the session record to this cut | companion of version 19; 8,989 files, 830 of them new (1,374 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 5: version 4 plus the round 7 saves' log, the copies from before the longer-token change, that change's check against a stand-in gcloud, and the session record to this point | companion of version 20; 9,003 files, 18 of them new (19 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 6: version 5 plus round 8 (`round8/`: the Seedance count, the detail scan, the 13 restores with fal's request ids, face checks, the new cut's checks, old copies, scripts, logs) and its close (`round9/`: the cut's `retake.json` made again), the owner's pictures 40-64 and the session record to this point | companion of versions 21-22; saved with `--add` from a folder of only the new files: 9,138 files, 139 uploaded (33 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 7: version 6 plus round 9 (`round9_notes/`: the diagnosis of the owner's 23 notes, the new key frames and clips checked by eye, 9b's scale fix, 9c's and 9d's key frames, P04's lip sync, the M3 listenings, round 9e's Omni takes and Google's Omni guide (`r9omni/`, `dl_omni/`), the checks on the version 22 and 23 cuts (`cutcheck/`, `cutcheck_v23/`), version 22's interim cut (`cut_v22/`), what the owner was sent (`owner_v23/`), every run log, old copy and script), the owner's picture 65 and the session record to this point | companion of version 23; saved with `--add`; 828 files in the folder, 827 new (1,020 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 8: version 7 plus round 9f (`round9_notes/r9p04/`: P04 before and after its restore; `cutcheck_v24/`: the checks on version 24's cut; the new logs, scripts and old copies; the round log as sent to the owner) and the session record to this point | companion of version 24; saved with `--add`; 421 files in the folder, 36 new (2 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 9: version 8 plus the owner's answer "Keep cloud only" (the round log and decisions stay in the bucket, not in the public repo), written onto film version 24's `decisions.md` as read back from the bucket after the container restarted, and the session record to this point | companion of version 24; saved with `--add`; 7 files in the folder, 5 new (1 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 10: version 9 plus `round10_recovery/`: what survived the container restart that wiped round 10's RAM disk before its saves (C08's accepted take and its end frame C08b, fetched again from fal by request id and matched to the hashes the lost journal had recorded; the round-10 notes as written, from the session record; every round-10 command in order, with its scripts and run logs; the six version 25 check sheets sent to the owner; the owner's pictures 65-66). Round 10 was then redone on film version 24 | the recovery checkpoint between film versions 24 and 25; saved with `--add`; 116 files in the folder, all new (9 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 11: version 10 plus `round10_redo_recovery/`: what survived the second container restart (about 10:17 UTC), which wiped round 10's redo on the RAM disk after its cut was made and before its saves (the storage token had expired): every script and run log of the redo, its old copies, the check sheets and the viewing copy of its version 25 as sent to the owner, the owner's pictures 65-66. Round 10 was then done a third time on film version 24 | the second recovery checkpoint between film versions 24 and 25; saved with `--add`; 192 files in the folder, 191 uploaded (419 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 12: version 11 plus `round10_third_pass/ckpt1_frames_P02_P05`: the first checkpoint of round 10's third pass (the key frames and first takes of P02 and P05, every work and film file changed since film version 24 was pulled again, scripts, logs, old copies, evidence), taken so that no paid work sits only on the RAM disk | a checkpoint between film versions 24 and 25; saved with `--add`; 291 files, all uploaded (276 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 13: version 12 plus `round10_third_pass/ckpt2_lake_storm_eunuch` and `ckpt3_v25`: round 10's third pass up to version 25's cut (the redesigned B03, B04, C07 and C08 with every draw, retouch and Omni take, kept and rejected; P05 take 4; F01; C10 and its grade; the eunuch's higher voice; the mends; the credits drop; the mix; version 25's checks; the round 10 notes; every work and film file changed since film version 24; scripts, logs, old copies, evidence) and the session record to this point | companion of version 25; 1,667 files, 1,377 uploaded (2,874 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 14: version 13 plus `round10_v25_notes/ckpt1_v26` (the owner's notes on version 25 through version 26's cut: the hand edit and the key-frame retouch it replaced, C10's three takes, the eunuch's voices with the listening check, B03 and B04's night key frames and takes, the mix, version 26's checks, every work and film file changed since film version 25, scripts, logs, old copies, the conversation record) and `ckpt2_lake20` (twenty versions of the lake scene drawn for the owner, every take and its prompt) | companion of version 26; 737 files, all uploaded (554 MB). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 15: version 14 plus `round10y_lake_moves/ckpt1_two_versions` (the lake as one camera move from 04's wide shot down to 14's close shot, in two versions for the owner, A = 04 → 19 → 14 and B = 04 → 02 → 14: every Omni take, kept, rejected and refused by the provider's filter, the four retouched key frames, every check sheet, `picked.json`, the two previews' timelines, the side-by-side and strip sheet the owner was sent, the notes, the ledger, scripts, logs, old copies and the conversation record) | between film versions 26 and 27; 854 files (661 MB). The first try stopped at 301 files when the storage token expired; after a container restart and a fresh token, the save uploaded the other 291 (the rest were already in the bucket). `verify --download`: clean |
| `experiments/tianmu_retake_review` | 16: version 15 plus `round10z_v27/ckpt1_v27` (version A of the lake move into the film as V27's B03 and B04: the split with each clip's frames and sha256, the install and its first run that stopped halfway, the cut's checks and sheets, the round 10y notes and ledger the work folder was restored from after the restarts, the notes, the ledger, scripts, logs, old copies and the conversation record) | companion of film version 27; 73 files (8 MB), all uploaded. `verify --download`: clean |
| `experiments/tianmu_retake_review` | 17: version 16 plus `round10z_v27/ckpt2_close` (what was written after version 16 was saved: round 10z's notes with their last two items, version 16's save and check log, its folder scan and the conversation record), saved once a fresh storage token came after a container restart | companion of film version 27; 9 files (6 MB), all uploaded. `verify --download`: clean |
| `experiments/tianmu_retake_review` | 18: version 17 plus `round11_v28/ckpt1_v28` (round 11, the owner's seven notes on version 27: every Omni take of r11f and r11g with its prompt and log, the rejected ones too; the builds; the face, rock, speed and hand checks with their sheets; the 18b voice takes and whisper results; V28's cut checks; the notes, the ledger, scripts, logs, old copies, the owner's images and the conversation record; and the rebuild after the container's third restart: three C01 takes fetched again from Omni's store, the same bytes, and the RAM disk's builds, look sheets and measurements made again and checked against the first run) | companion of film version 28; 444 files (479 MB), all uploaded. The store's rule for hidden files left out two staged copies of `.C04.thumb.mp4`, which hold the same bytes as film version 28's C04. `verify --download`: clean |
| `experiments/tianmu_retake_review` | 19: version 18 plus `round11_v28/ckpt2_close` (what was written after version 18 was saved: round 11's notes with their closing item (version 18's save and check, the STORAGE.md commit b11435e), version 18's save and check log, its folder scan and the conversation record). It was saved once a fresh storage token came, after the token ran out at about 09:20 UTC and the container restarted again (about 15:48 UTC). The restart emptied the RAM disk, so it was staged again from the disk copies of the notes, which are the same files | companion of film version 28; 12 files (6 MB), all uploaded. `verify --download`: clean |
| `experiments/film_studio_skill` | 1-5: the film-studio skill (17 December): `SKILL.md` (the index), topic files 00-20, the `issues/` catalogue (the 139 issues the owner raised, each with the owner's words, pictures, diagnosis, fix, before/after and the check that now catches it), the appendix of every owner message, 159 before/after pictures and clips (`media/gen/`), the owner's 87 pictures (`media/owner/`) and the HTML copy (`html/`); 2 adds the owner's three later messages about the skill; 3 and 4 the fixes from two usability tests (commits 2609eb4 and 04b602c), the build scripts in `tools/`, and the HTML rebuilt; 5 audit 1's twelve dimensions in `13-automated-eval.md` (commit b6827dc). 6-8 (round 10): the skill as a reference, not rules (a81620e); the owner-approval gates replaced by decide, show and report (973cb02); the clip-handle, look and citation-link fixes (2285766). 9-10 (round 11): the skill rebuilt as a playbook (`SKILL.md`, `checks.md`), the Tianmu case file (`case/`) and `reference/`, with a copy of `eval_utils/` beside it so a restore from the bucket alone has the check scripts; 9 is the interim save before the meaning check (7e254dc), 10 the final (a455ed8). 11 (round 12): the gap-audit fixes from a walk through a second film; Tianmu's helper scripts as reference copies in `case/scripts/`, the lip-sync ones included; `eval_utils/` with `tone_pitch.py` and `onsets.py`; the HTML with the scripts page (b9bc7bf). 12 (round 13): reference 00, 14, 15 and 19, SKILL.md, case/09 and the scripts page point to the new studio commands (`studio.fixes`, `review`, `rounds`, `lipsync`, `ledger`, `produce drive`); the tests table (518); the HTML rebuilt (3ffad70) | 1-8: 22 records; 852-858 files, 195-196 MB (the HTML copy shares its media with `media/`, content-named). 9-12: 2 records (from round 11 the markdown is kept as files); 887, 927, 1,013 and 1,013 files, 197 MB. The markdown is also in git at `.claude/skills/film-studio/`; `pull experiments/film_studio_skill --work .claude/skills/film-studio` brings back `media/` and `html/`. `verify --download`: clean on all twelve |
| `experiments/film_studio_skill_sources` | 1-8: what the skill was written from, and how: every owner message and picture, the conversation without tool output (keys and addresses scrubbed), the readers' notes and issue ledgers, the briefs, the build scripts with their earlier copies, old copies of every changed skill file, the media render log and check sheets, and `BUILD_LOG.md` (round by round: checks, fixes, decisions, spend, open points) | 1: 128 files, 25 MB; 2: 707 files, 144 MB; 3: 709 files, 147 MB (the build log's last round, the conversation to 01:45); 4: 711 files (round 7, the commit to git, the conversation to 01:42's summary); 5: 813 files and 1 render (round 8: the usability tests and the round-2 edits); 6: 858 files and 1 render (the second batch of round-2 fixes, the conversation to 05:05); 7: 860 files and 1 render (the build log with the merge to main); 8: 867 files and 1 render (audit 1's twelve dimensions from its brief, the per-dimension counts script, the recovery after a container restart, the conversation to 05:30); 9-10: 869 and 872 files, 1 render (round 8 closed and merged to main); 11-13: 920-936 files, 1 render (round 9: test set 2, its 31 tasks and draft labels, the label-review page); 14-15: 947 and 1,001 files, 1 render (round 10: the skill as a reference, test set 2 relabelled); 16-18: 1,399-1,421 files, 200 MB (round 11: the restructure's audit logs, the meaning check, the eval_utils build log, prototype scripts); 19: 1,553 files, 229 MB (round 12: the gap audit, a walk through a second film, its fixes and evidence, tests, the merge to main); 20: 1,568 files, 225 MB (round 12b: every bucket reference in the skill found, this table brought to skill 1-11 and sources 1-19); 21: 1,574 files, 226 MB (after round 12: the owner's questions on V20's voices, and the measure that P08's converted line keeps Omni's timing within 10 ms); 22: 1,576 files, 226 MB (how P08's line was made from the converter's output: trim, gain and fades, then the even 25/24 slow-down; no pace fitting; with round 7's commands); 23: 1,660 files, 233 MB (round 13: the studio commands for the retake loop, lip sync and the spend ledger, the agents' reports and my checks, old copies, the test log, the site's screenshots, the step 7 hand-off, the conversation record; the project id written [project] in old copies of this file); 24: 1,665 files, 233 MB, the same with the round's log closed (the saves above, this table at 25bbd67) and the conversation record to 06:42; 25: 1,676 files, 230 MB, round 13 merged to main (753f6dd) and its log closed, with the conversation record to 08:53. `verify --download`: clean on all twenty-five |

How the 13 December saves were checked: the size and MD5 of every object in the bucket's listing against hashes taken from the files on
disk before the upload (433 objects, plus the 3 version records); every byte of all three versions read back and
its SHA-256 compared (`verify --download`); the trial and both cuts' records restored with `pull` and compared with
the originals; the 25 plain copies of the records read back and compared with their originals. The same commands
had first been run full-size against `tests/gcs_fake.py`, including a restore of the whole first cut.

The 14 December saves were checked the same way: every version first saved, pulled back and compared file by file
against `tests/gcs_fake.py` (28 saves, 0 differences), then saved to the bucket and every byte of all 28 new
versions read back (`verify --download`, 0 problems); the film's third version matches the work folder on disk
(`verify --local`).

The full films' five versions were checked the same way: saved, pulled back and compared against
`tests/gcs_fake.py` (0 differences), then saved to the bucket and every byte read back (`verify --download`, 5
versions, 0 problems).

The 16 December saves were checked the same way: both saved, pulled back and compared file by file against
`tests/gcs_fake.py` (0 differences), then saved to the bucket and every byte read back (`verify --download`, 2
versions, 0 problems).

Not in the bucket, by the rules above: prompt-embedding caches, previews, check images and contact sheets of the
work folder, rough cuts, the edit's parts, the first cut's delivery re-encodes (its master is kept), model weights
and the CC0 sound library (both re-downloadable with `studio.fetch`).

**Differs from storyvid's convention:** its own bucket; no site, so no drafts, locks, previews or signed links, and
a version's records are also plain files beside it (the owner asked to be able to read them in the console); no
deletion rule; a version is an exact snapshot (storyvid carries a deleted file's entry forward); large files go up
in resumable pieces with their MD5 checked by Cloud Storage; each file's entry also records that MD5, so a listing
alone can confirm what is stored; access by an owner-minted one-hour token instead of Workload Identity Federation.
