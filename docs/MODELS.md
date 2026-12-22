# Choosing the models a film is made with

Asked for by the owner in December 2026: let a film choose which model makes its key frames, its clips, its voices
and its music, following [cinema-astra's docs/PIPELINE_DESIGN.md](https://github.com/zwangab91/cinema-astra/blob/codex/tianmu-film-pipeline/docs/PIPELINE_DESIGN.md)
(commit `bb2b78f`). This file says how that design is applied here and where it differs. "Status" at the end says
what is built and what has been checked, and what has not. Everything below was first exercised against recorded
answers and real media files, offline; since 13 December 2026 the `api` routes have also been used with live
accounts, and on 16 December the whole of 《梦游天姥吟留别》 was made again through them: 443 requests in that
version's journal ("Status", "Live").

## In short

- Four jobs: `image` (key frames), `video` (clips), `speech` (the recitation and the spoken lines), `music` (the score).
- A **route** is `provider:model`. The catalog is `studio/models.toml`; `python -m studio.produce routes` prints it.
- The studio's own steps are the `local:` routes and the default: a film that chooses nothing is made exactly as before.
- A route is carried out in one of three ways: `local` (a step of the studio, on this machine), `api` (the studio
  sends the request itself: Gemini, fal) or `agent` (a connected tool or a person makes it from a request the
  studio writes out, and the result is imported: Runway).
- The rules: a provider or model is never swapped for another; what a route cannot take is refused before anything
  is sent; nothing is sent twice by itself; nothing is sent without the maker's word, a price and a budget; what
  comes back is kept as it came, and measured before the film uses it.

## The routes

| Job | Route | Carried out | Takes | Estimate |
|---|---|---|---|---|
| Key frames | `local:flux-2-klein-4b` | `studio.stills` | the lead's portrait, or the frame it edits | CPU time |
| | `gemini:gemini-nano-banana-2.1`, `gemini:gemini-nano-banana-3` | api | up to 4 reference pictures | $0.05 a picture |
| | `fal:gpt-image-2.6` | api | up to 16 | $0.06 + $0.008 a reference |
| | `fal:flux-3.1` | api | up to 10 | $0.03 |
| Clips | `local:studio-2.5d` | `studio.depth`, `flow`, `face`, `motion` | the shot's key frames; a close-up that speaks follows the selected recording | CPU time |
| | `gemini:gemini-omni-1.2-flash` | api | one starting picture; 3 to 15 s; no voice recording | $0.0695 a second (720p) |
| | `gemini:gemini-omni-1.2-flash-1080p` | api | the same at 1080p (upscaled by Google); a first and a last frame where the shot has one and the clip fits 10 s (or all past 10 s is under the shot's fade out), else one starting picture | $0.104 a second |
| | `fal:seedance-2.5` | api | a first frame and, where the shot has one, a last frame; 4 to 30 s; no voice recording | $0.473 a second (720p) |
| | `fal:seedance-2.5-1080p` | api | the same at 1080p, for fine detail that 720p leaves still | $1.164 a second |
| | `fal:seedance-2.5-reference` | api | reference pictures and a timed voice guide; 4 to 30 s | none known: quote one |
| | `runway:seedance-2.5` | agent | reference pictures and reference audio; 4 to 30 s | Runway credits, none known |
| Voices | `local:qwen3-tts-customvoice` | `studio.voice` | | CPU time |
| | `gemini:gemini-3.8-flash-tts` | api | a voice of the provider's for each speaker | $0.03 a line |
| | `runway:gemini-3.8-flash-tts` | agent | | Runway credits, none known |
| Score | `local:ace-step-1.5-xl-turbo`, `local:ace-step-1.5-turbo` | `studio.score gen` | | CPU time |
| | `gemini:lyria-3-clip-preview` | api | cues of at most 30 s | $0.04 a clip |
| | `gemini:lyria-3-pro-preview`, `gemini:lyria-3.5` | api | a length asked for in words; the take is measured | $0.08 a song |
| | `runway:lyria-3-clip`, `runway:lyria-3-pro` | agent | 30 s; the provider's own length | Runway credits, none known |

An entry is something the studio knows how to ask for. It is not a claim that an account has access, that the
request was tried, or that the result is good. Each entry in `models.toml` says where its limits and price were read
and when; a price is an estimate in the route's own unit, and a missing price is unknown, never zero. What a route
costs (`base`, `per_second`, `per_reference`, and `token_prices`, the list prices a Gemini usage report is priced at)
is kept apart from how it is asked (`transport`): a new price never asks for anything again.

## Choosing

In the film script, beside the shots:

```python
PRODUCTION = dict(
    image_model="local:flux-2-klein-4b",         # key frames
    clip_model="fal:seedance-2.5",               # clips
    speech_model="local:qwen3-tts-customvoice",  # voices
    music_model="local:ace-step-1.5-xl-turbo",   # score
    overrides={"video:P07": "local:studio-2.5d", "video:P08": "local:studio-2.5d",   # single requests elsewhere ...
               "video:F05": "local:studio-2.5d",
               "music:M3": "gemini:lyria-3-pro-preview"},   # ... or all takes of one line or cue
    voices={"libai": "Charon", "friend": "Fenrir", "eunuch": "Orus"},   # read by a speech route that is not local
    speech_takes=2,                              # takes of every line, for studio.voicecheck to choose from
    music_takes={"default": 1, "M6": 3},         # takes of a cue, for studio.score pick
    takes={"video:A05": 2},                      # make this request again; the earlier attempt is kept
)
```

What the film leaves out is local. Whether money may be spent is not the film's to say but its maker's: approval,
budgets and price quotes go in `production.json` in the film's work folder, which is laid over `PRODUCTION` (its
dicts key by key) and is never committed:

```json
{"production_approved": true,
 "budgets": {"fal_usd": 40, "gemini_usd": 5},
 "budget_usd": 45,
 "prices": {"fal:seedance-2.5-reference": {"per_second": 0.5, "source": "fal's price page", "checked_at": "2026-12-13"}},
 "execution_mode": "agent-assisted"}
```

## Requests

Every picture, take and clip is one request, named after the file it fills in the work folder:

| Request | File | Made from |
|---|---|---|
| `image:<name>` | `stills/<name>.png` | the frame's prompt; the lead's portrait (`REF_libai`) where he is in the shot; for a second key frame (`<shot>b`) or a correction (`<shot>_fix`), the frame it edits |
| `speech:<line>_t<k>` | `voice/raw/<line>_t<k>.wav` | the line as the engine is given it (rare characters swapped for homophones), how it is to be said, the speaker's voice |
| `music:<cue>_s<k>` | `score/takes/<cue>_s<k>.wav` | the cue's prompt; for another route than the local one also its tempo and key and "Instrumental only, no vocals" |
| `video:<shot>` | `clips/<shot>.mp4` | local: the shot's camera, effects and key frames. Another route: the shot's video prompt (the one in `shots.json`), its key frames as the route takes them, and the selected recording where someone speaks on camera |

A video route is given the shot's pictures in one of three ways: the first key frame as the start (`start_frame`),
the first and the last (`first_last`, where the shot has a second key frame and the route takes one), or as
references of the scene and the lead (`reference`, the routes that also take a voice recording). It is asked for
whole seconds: what the cut needs plus a short handle, within the route's limits.

A request is known by its **fingerprint**: its route, prompt, settings and the content (SHA-256) of every file it
is made from. So a changed key frame asks for its clip again and nothing else; a new recording of a line asks again
only for the clip in which it is spoken; a new take is a new request (takes run from 1 to 9). Two things are *not*
part of it. One is what the route costs. The other is how long a clip or cue has to run: a cue can move and a shot
can be trimmed without anything being made again. Instead every take is measured against the cut when it is
accepted and whenever its state is looked at (`unfit` when it no longer covers its place). A length is said when a
request is sent: the seconds a clip is asked for, and, for a music route that takes its length in words, the
sentence "About N seconds long." after the prompt. Where a clip's first frames jump from the key frame to the
model's own picture, the shot's `clip_in` (a number of frames) makes the edit start the clip that many frames in;
like a trim, it belongs to the cut, not to the request.

## Commands

```bash
python -m studio.produce routes                       # the catalog
python -m studio.produce plan films/tianmu [--items]  # what the film asks of which route, and the expected cost
python -m studio.produce status films/tianmu          # where every request stands, and what would move it on
python -m studio.produce adopt films/tianmu           # take what the studio's own steps wrote as their requests' answers
python -m studio.produce run films/tianmu --only video:A05 [--max-new-jobs N] [--handoff]
python -m studio.produce resume films/tianmu --job ATTEMPT       # ask after one job
python -m studio.produce import films/tianmu --job ATTEMPT --file FILE [--receipt FILE]
python -m studio.produce reconcile films/tianmu --job ATTEMPT [--ticket FILE | --failed] [--charged AMOUNT]
python -m studio.produce install films/tianmu --job ATTEMPT      # put a finished attempt's file (back) in its place
python -m studio.produce prepare films/tianmu         # the open requests, written to journal/requests.json
```

`routes` and `plan` read the film script and the timeline only: no network, no key, no model library. All of them
print JSON. `--only` takes request ids (`video:A05`), the takes of a line or cue (`speech:u05`, `music:M3`) or a
whole job (`image`, `video`, `speech`, `music`).

| Exit code | Means |
|---|---|
| 0 | done; no row has an `error` |
| 1 | `run` went through, and one or more requests could not be moved on: each such row says why under `error` (one line on stderr counts them) |
| 2 | the command was refused, or could not go on (a failing disk): said in plain words on stderr. A refusal changes nothing |
| 3 | a fault in the studio: the traceback is printed, with any key taken out of it. A journal record the studio could not read back itself is such a fault: it is not written, and the journal on disk stays as it was |

`run` goes through the chosen requests in the order they can be made. It asks after the jobs it already knows,
puts finished results in place, and lets **one** new request leave this machine unless `--max-new-jobs` says more.
Run it again to ask after what is still being made.

One request that cannot be moved on does not stop the others: a request without a budget does not keep a finished
job from being collected. Only a failing disk, or the command being stopped, ends a run early. `--max-new-jobs`
counts what left this machine: a request sent to a provider, whatever the answer, or written out for a connected
tool. A request stopped here (no go-ahead, no budget, no key, a request that could not be put together) uses none
of it. A request the provider refused in an earlier run is sent again only after the ones not tried yet, so a
request that keeps being refused does not use up every run.

Giving one shot to a video model looks like this:

```bash
# in film.py:  PRODUCTION["overrides"] = {"video:A05": "fal:seedance-2.5"}
python -m studio.produce plan films/tianmu                  # the estimate (about $6 for its 13 seconds), or what the route cannot do
echo '{"production_approved": true, "budgets": {"fal_usd": 10}}' > "$CINEMA_WORK/tianmu/production.json"
python -m studio.produce run films/tianmu --only video:A05  # sent once: "running"
python -m studio.produce run films/tianmu --only video:A05  # asked after; when it is done: clips/A05.mp4
python -m studio.edit films/tianmu                          # the cut, with the new clip
```

## What stops a request before it is sent

The plan as a whole is refused, listing every problem, when a route is not registered for its job; a request needs
more reference pictures than its route takes; a shot is longer than a video route makes, or a cue longer than a
music route makes; someone speaks on camera in a shot whose route cannot be made to follow a recording (the
message names the routes that can); a speech route that is not local has no voice for a speaker; or `overrides`,
`takes` or `prices` name something the film does not have.

A single request is then not sent while: `production_approved` is not true; no price is known for its route (give
a dated quote in `prices`); its unit has no budget, or the request would take the unit past it, or dollars past
`budget_usd`; the provider's key is missing or is not something that can be sent (below, "Keys"); the shot lengths
are still estimates (clips are not ordered before the recitation is measured); or an earlier attempt at it is
unsettled. That includes an attempt at an earlier form of the request, one whose prompt or pictures have changed
since: it may still be made and charged, so the request is `held` until that attempt is settled. A request that
left two machines is `held` the same way while the sending this journal does not follow is still open ("In the
bucket").

With `"execution_mode": "unattended"`, `run` refuses outright, before anything is sent, if any chosen request still
needs a person, a connected tool or one of the studio's own steps, or is a clip someone speaks in (it has to be
looked at before it is taken, below).

## Where a request stands

`status` gives one of these for every request, and with it the command that would move it on:

| State | Means |
|---|---|
| `accepted` | the file in place answers the request as the film has it |
| `unfit` | ... but no longer covers its place in the cut: render it again (local) or ask for a new take |
| `found` | a file is in place that the journal knows nothing of: `adopt` |
| `stale` | the file in place answers an earlier form of the request (local): make it again, then `adopt` |
| `changed`, `lost` | the accepted file was replaced by another, or is gone: `adopt` (local), `install`, or `studio.store pull` |
| `missing` | nothing yet |
| `blocked` | something it is made from is not accepted yet |
| `held` | (in `run`) an earlier attempt at it is still open, or a sending of it that no attempt follows is: settle that first; the row names it under `earlier_attempts` or `second_sendings` |
| `running` | sent; the provider's job is on record and is asked after by `run` or `resume` |
| `made` | its result is saved but not in place: `install` (`run` does it) |
| `waiting_for_asset` | written out for a connected tool or a person: `import` |
| `review` | a clip someone speaks in came back: look at it, then `import` it with its receipt |
| `outcome_unknown` | it was sent, and no answer came back or the one that came could not be read: `resume` reads a kept answer again; otherwise `reconcile` |
| `failed` | the job failed, or its result cannot be used: only a new take asks again. The attempt's own file can still be taken (`import`) |
| `rejected` | refused outright, or never sent: nothing was started, it may be sent again |

In what `run` prints, a row can also be `cached` (accepted before, nothing done), `ready` (could be sent; this run's
`--max-new-jobs` was used up, or it waits behind requests not tried yet) or `succeeded` (finished in this run).

An attempt that is still open is never out of sight. When a request has changed since it was sent, or the film no
longer makes it, no row is the attempt's own, so `status` and `run` list it under `open_attempts_not_shown_above`,
with what settles it, and `run` asks after such a job before anything new is started. Where its answer is on this
machine already (saved, or kept because it could not be read), `run` takes that in without asking the provider
anything. What was set aside for it stays set aside until it is settled.

A request that left two machines, neither knowing of the other, is listed under `sent_from_two_machines` until
what the second sending came to is on record ("In the bucket").

## Sent once

Before a request is sent, its intent is written to `journal/attempts.json` and its estimate set aside in
`journal/spend.json`; a provider's job id is saved before the job is asked about. From there:

- **No answer, or one the studio can make nothing of** (a timeout, a broken connection, a 5xx, a 200 without the
  picture that was asked for): `outcome_unknown`. The studio does not know what became of the request or whether
  it was charged, so it does not send it again. Look at the provider's own record, then `reconcile` (below).
- **An answer that came and could not be read** (two pictures where one was asked for, a kind of file the studio
  does not know, a shape its reader trips over) is the same `outcome_unknown`, but the answer is not thrown away:
  it may have been paid for and it comes only once, so it is kept in `journal/answers/<attempt>.json` (`.sse` for
  a stream), as it came but for any key in it. `run` and `resume` read it again, which settles it once the reader
  has been put right, and what is usable in it can be taken by hand with `import --job ATTEMPT --file FILE`.
- **A job that only something holding a key would name** (a provider sends the key back as the job's id, or inside
  the job's address): the job is not written down, because the journal is saved and shared. The attempt stays
  `outcome_unknown`, with the answer kept and the key taken out of it. Nothing is sent again; settle it from the
  provider's own record, or take its file by hand with `import`.
- **Refused outright** (HTTP 400, 401, 403, 404, 405, 413, 415, 422, 429), or the request could not even be put
  together: `rejected`. Nothing was started, what was set aside is released, and it may be sent again. The row
  keeps the provider's words (`last_error`).
- **The job failed** at the provider, or what it returned is not usable media (a sound file of a single sample is
  not: there is nothing in it to measure) or is too short for the cut: `failed`. The returned file is kept. Asking again takes a deliberate new take (`takes={"video:A05": 2}`); after
  take 9 the request itself has to change. A failed attempt stays open to what turns up later: its own file can
  still be taken with `import`, and its job named with `reconcile --ticket` when it is found to exist after all.
  Either sets its estimate aside again.
- **A status the studio cannot read**, or a result that cannot be fetched just now: the job stays `running` and
  the row carries the error; the other requests go on. So does a job the provider calls finished whose result is
  not where the studio reads it (a Gemini interaction that is `completed` without its clip or song), and a fal
  result that answers 400 or 422 without a word of why: the result may be there, and paid for, so neither is
  taken for a failure.
- **A result that could not be looked at**, because the tool that would look cannot do its work here: ffprobe
  missing, timing out, stopped, or unable to run at all; a Pillow built without the codec of the picture that
  came. That says nothing about the file, so the attempt stays as it is and the file is looked at when the
  command is run again, or taken with `import` once the tool works. Only a file that was looked at and is not
  usable media fails an attempt.
- **The command ends after an answer was saved** (a crash, a full disk): the next `run` or `resume` takes the
  saved answer in. It is not asked for again. That holds when the request has been changed since: the answer is
  taken in all the same, and its file waits in the journal for a film that asks for exactly that.
- **A result is in and could not be put in its place** (the copy in the form the studio's steps read could not be
  written): the attempt has its result and its row is `made`, with the error; `run` again, or `install`, puts it
  there. Nothing is sent again.
- **The command ends between the journal's two files** (`attempts.json` is written first, then `spend.json`): the
  next command of any kind puts it right from the attempt's record. A refused attempt owes nothing; an attempt
  that is on record has its estimate set aside again (`restored` in its spend record), whatever the budget says.

There are no automatic retries and no falling back to another route.

`reconcile` puts on record what the provider's own pages show of an attempt. It is told one or more of:

- `--ticket FILE`: the provider's job, for an attempt the studio sent itself and has no job for (`outcome_unknown`,
  or `failed` when the job turns up after all). The file holds one JSON object: `{"provider": "fal", "id": ...,
  "status_url": ..., "response_url": ...}` or `{"provider": "gemini", "id": ...}`. It is checked like a ticket the
  provider gave: a fal job by its request id, as text, with addresses on fal's own queue (HTTPS, the usual port,
  no user name in the address); a Gemini interaction by its id. Nothing else in the file is kept. The job is
  asked after from then on. An attempt that has a job on record takes no other: another job would be another
  request.
- `--failed`: nothing came of it. Refused while the attempt's result is saved whole on this machine (`resume`
  takes that in, and says so if the film cannot use it), and for an attempt that has its result.
- `--charged AMOUNT`: what the provider's record shows was charged, in the route's unit. Alone or with either of
  the others; also for an attempt that has its result, and for a second sending ("In the bucket").

A Gemini picture, voice take or Lyria clip is answered in the request itself and has no job to name: such an
attempt is settled with `--failed`, or with `import` when the result is at hand. An attempt that was refused
outright owes nothing and takes none of this: `run` sends it again.

## Where results go

Everything is under `journal/` in the film's work folder:

```text
attempts.json            every request that was started: state, the provider's job, what it was made from
spend.json               what was set aside and what was charged, per unit
accepted.json            which file answers which request: route asked for, model reported, hashes, measurements
receipts/<attempt>.json  what a provider's answer was saved as, with the usage it reported
answers/<attempt>.json   an answer the studio could not read when it came, as it came but for any key in it (.sse for a stream)
handoffs/<attempt>.json  a request written out for a connected tool or a person
media/<request>.<hash16>.<ext>       every file a provider returned or a person imported, as it came
conditioning/<attempt>.<recipe>.mp3 + .json   the timed voice guide a speaking clip was sent with, and its recipe
```

A provider's file stays in `media/` untouched and is written into the request's place in the form the studio's
steps read: a PNG (cut to the film's shape from the middle if it came in another), a 24 kHz mono voice take, a WAV
cue, a clip at the film's size and frame rate without sound (the film's sound is the mix's). A different file that
was in the place is moved to `old/` beside it as `<name>.<k>.<ext>`; nothing is deleted or overwritten. The
requested route and what the provider reported about itself are recorded apart; a model name or revision that was
not reported stays unknown.

What kind of file came back is read from the answer's `Content-Type`; when that says nothing (a plain
`application/octet-stream`), from what the provider's result says of it, and then from the file's own first bytes.
A result is written to disk in full before its receipt is, so a receipt never names a file that is not there.

## Someone speaks on camera

A clip in which a line is seen being spoken (`say` on a shot that carries the line's recording) has the selected
recording in its fingerprint, and only a route with `reference_audio` may make it: the local step (the lips follow
the recording), `fal:seedance-2.5-reference` or `runway:seedance-2.5`.

Since round 13 there is a second way: put `lipsync=dict(...)` on the shot, and a route without reference audio that
makes sound (Omni) says the line itself, phrase by phrase at the times asked. That request sends no recording and has
none in its fingerprint; it is made, booked and held for review like any other clip. `python -m studio.lipsync line`
then cuts the line from the accepted take, in the take's own voice or converted to the speaker's (booked as kind
"voice"), and places it under the mouth. `studio/lipsync.py`'s notes and the skill's `case/09-lipsync-and-dialogue.md`
give the commands. A route without sound (`fal:seedance-2.5`) is still refused.

For the fal route the studio lays the recording at its place in the clip, as one MP3 of the clip's own length with
silence around the line, and sends it as the audio reference with the shot's frame and the lead's portrait. The MP3
is only a guide for the video model; the mix uses the recording itself. A guide is named for what it is made of
(the recording, where the line sits, the clip's length): if the request was refused and the shot was timed again
before it is sent once more, a new guide is made and the earlier one stays.

That a provider took a recording is no proof of a mouth that moves with the words. So such a clip is not accepted
when it comes back: it waits as `review`, kept in `journal/media/`. After it has been looked at against the
recording, it is taken in with a receipt that names the recording it follows:

```bash
python -m studio.produce import films/tianmu --job ATTEMPT --file "$CINEMA_WORK/tianmu/journal/media/video-P08.<hash>.mp4" --receipt receipt.json
# receipt.json: {"synced_audio_hashes": {"part:libai_intro": "<sha-256 of voice/parts/libai_intro.wav>"}}
```

If the clip was worked on first (a lip-sync pass, a replaced sound track), the receipt's `processing` lists each
step with its input and output files in the work folder and their SHA-256, from the kept file to the imported one.
The studio checks the chain and records it; it does not run such a pass itself. If the clip is no good, settle the
attempt with `reconcile --failed` and ask for a new take.

## A connected tool or a person

`agent` routes, and any `api` route run with `--handoff`, are not sent by the studio. `run` writes
`journal/handoffs/<attempt>.json`: the prompt as it is to be given to the model (`prompt`; for a cue this ends with
its length), the files it is made from in order with their hashes, the settings, the place the result belongs,
and, for fal routes, the provider's own request. Whoever makes it imports the file the tool returned:

```bash
python -m studio.produce import films/tianmu --job ATTEMPT --file FILE --receipt receipt.json
```

A receipt is one JSON object. It may hold `reported_model`, `reported_revision`, `source_job_id` (only what the
tool itself reported; the tool's own job id goes here, not into `reconcile --ticket`), `amount` with `confirmed`
(true only for what was actually charged; the amount is what the attempt came to in the route's unit),
`synced_audio_hashes` and `processing`. The file has to be the kind of media the request makes and long enough for
the cut, and an attempt takes one result: a different file needs a new take. A file that is refused leaves nothing
of its receipt on record. `--handoff` changes who sends a request, not what is asked: the fingerprint is the same.
An abandoned handoff is settled with `reconcile --job ATTEMPT --failed --charged 0`, which frees what was set
aside.

`import` also settles an attempt the studio sent itself and got no answer for, when its result was fetched by hand
from the provider's own pages; and one settled as `failed`, when its file can be had after all. Only an attempt
that was refused outright has no file to take: nothing was started.

## The studio's own steps

`studio.stills`, `voice`, `score gen`, `face` and `motion` make what the film's `local:` routes ask for and skip,
with a line saying so, whatever another route makes. `studio.voicecheck`, `score pick`, `timeline`, `mix` and
`edit` work on the files in place, whoever made them, as before. `status` names the step to run for each local
request that is open, and `adopt` takes what the steps wrote into the journal:

```bash
python -m studio.produce status films/tianmu
python -m studio.produce adopt films/tianmu
```

The steps take a key frame at whatever size it has, so a provider's frame goes through `depth`, `flow`, `face` and
`motion` like one of the studio's own. Changing a route changes the end credits: `plan` notes when `timeline.json`
wants building again.

`adopt` refuses a file the studio's own records speak against (a frame encoded from another prompt than the film
has now, a file already taken for an earlier form of its request). `--force --only <id>` takes it all the same and
writes what spoke against it into the record (`taken_despite`). A correction taken over with `studio.stills accept`
is the same request's frame with its correction on record. The end credits name the models the film chose.

Two steps work on a clip after it is written into `clips/`, each keeping the clip it replaces in `clips/old/` and
writing a note the journal follows (the clip's processing in `accepted.json`):

- `studio.mend` fills the frames a provider dropped once a second (a 25 to 24 fps conversion), and retimes a clip a
  provider made at 30 fps and handed over at 24 by dropping every 5th frame, so that every 4th step is about twice
  as long ("everyone moving in slow motion", Tianmu's F01): the clip is resampled at an even step, as long as it
  was, with the frames in between made by optical flow. A clip mended once a second before is retimed from its
  original. Notes in `clips/mended.json` (a retime: no gaps and a `retimed` entry); `studio.qc` reports the first
  as `beat`, the second as `cadence`.
  With `--frames` it makes a flicker frame (one frame darker or brighter than its neighbours, which agree)
  again from its neighbours; a later mend or retime of a clip notes the one it follows, and the journal walks
  the chain.
- `studio.restore` sends the clip, after any mend, to a detail-restoring upscaler (fal's Topaz "Starlight Precise
  2.5" at factor 1, about $0.02 a second) and takes the result only if it has the same frames at the same rate
  (notes in `clips/restored.json`). Clips come back from the clip routes at 1280x720; restored, they keep the
  picture and the motion with the detail of the key frame. `--dry-run` lists what it would send.

```bash
python -m studio.restore films/tianmu --only A07 C04
```

A shot can also carry `flip` (its clip mirrored left to right in the edit, to keep the screen direction of the
scene) and `fix_sheet` (its retouch is a correction of his face: the request carries his reference sheet after the
frame, a look's name or `true` for the default one).

## Money

Budgets are kept per unit and never added across units: `gemini_usd`, `fal_usd`, `runway_credits`
(`local_compute_seconds` is not counted). `budget_usd` is one more ceiling over the two dollar units together. A
request's estimate is set aside before it is sent; from then on that, or what the request is later known to have
come to, counts against the budget. Gemini reports the tokens a request used; the studio works out dollars from
them at the catalog's list prices (`token_prices`), which is still an estimate. A usage report that leaves out a
count the price is made of (no output tokens, or no picture or video tokens where those have a price of their own)
prices nothing: what was set aside stands. Only an amount given as `confirmed` (from a provider's bill or a tool's
own report) is recorded as charged, and from then on no estimate replaces it. `plan` adds up the requests; it does
not cover finishing passes, review or storage.

`reconcile --job ATTEMPT --charged AMOUNT` puts a provider's own figure on record for any attempt that was
started, a finished one included. One figure does not outlast what it was read for: an attempt settled as failed
at less than its estimate (`--failed --charged 0`) that goes on after all, because its job turned up or its file
was imported, has the estimate set aside again until the provider's record is read once more. A failure that was
charged more than the estimate stays at that. A request that left two machines counts twice until its second
sending is settled ("In the bucket").

Two things are counted in the records so that a load can tell an earlier day's figure from a later one: every
reading of a charge (`read`, in the spend record), and every time an attempt goes on from a failure (`reopened`, on
the attempt and on its money). A figure that was put right is not put wrong again by a version of an earlier day,
and a figure that was withdrawn because the attempt went on stays withdrawn.

**Paid calls outside the plan, and the film's whole bill** (`studio/ledger.py`, since 18 December 2026). A paid call
that makes no request of the plan (a detail restore, a model watching a clip for review, a voice conversion, a trial)
is booked in `journal/services.json` before it is sent and settled after it, under its own route and unit: done,
failed (with what it was charged), or left open with the provider's request id when no clear answer came.
`studio.restore`, `studio.review gate --look` and `studio.lipsync line --voice convert` book their calls this way.
A booking, a note on it and its settling each hold the journal's lock only for a moment, so runs side by side (a
restore of one shot beside a restore of another) take turns: each waits up to 30 seconds (`studio.ledger.WAIT`)
while another command writes the journal; any other command is still refused at once. Once fal has a restore's job,
a ledger kept busy past that leaves the booking open, to be settled by `reconcile`, and the paid clip is still taken.
A take made by another route and imported over a request (`produce import --route NAME [--charged AMOUNT]`) is booked
on the route that made it, with what it was first booked as kept beside it (`booked_from`). Then:

```
python -m studio.ledger show films/tianmu                         # every unit's total: confirmed, estimated, open,
                                                                  # and money still outside the journal
python -m studio.ledger adopt films/tianmu                        # books restores made before restores were booked
python -m studio.ledger reconcile films/tianmu --bill fal.csv     # the provider's bill: request_id, amount_usd, date
```

`reconcile` sets each line on the one record it names (a plan request through the journal, as `reconcile --job
--charged` does; a booking as confirmed) and reports the lines it could not place and the records the bill does not
name. Gemini bills by model and day, not per request, so its lines are placed only where they carry a request id.
`journal/services.json` is saved with the work folder and merged, not overwritten, when a version is pulled.

## Keys

`api` routes read `GEMINI_API_KEY` and `FAL_KEY` from the environment. A key goes only to its own provider's host
(`generativelanguage.googleapis.com`, `queue.fal.run`), in a header, over HTTPS, and no redirect is followed with
it. A result that lies on another host is fetched without the key; when Gemini sends a file's download on to
another HTTPS address, that address is asked once, without the key.

A key is never written to the journal or printed. Blanks and a line end around it (a key pasted with its newline)
are dropped. A key holding anything else that cannot go in a header is refused before a request is begun, by the
name of its variable and without quoting it. Every message that is recorded or printed, a traceback included, has
the keys taken out first. So has an answer that is kept (a provider may send a key back in its own words), and
whatever a provider reports of itself in a receipt. Not only a whole key is taken out: any eight characters in a
row of one are, so that a key which comes back cut short, or with something around it, is not kept either.

A provider's job is asked after only at the provider's own addresses: fal's queue on HTTPS, at the usual port,
with no user name in the address. A ticket keeps the job's id and those addresses and nothing else an answer
holds.

What names a job is written to the journal, so it gets the same care as a message: an id or an address that holds
a key, or eight characters in a row of one, is not put on record ("Sent once"). Neither is what a receipt written
by hand says of the model, its revision or the job. So that this cannot stand in the way of every job, a key that
shares eight characters in a row with fal's own addresses for the route is refused before anything is sent.

In a Claude Code cloud session a key is better not put in a variable at all: save it as a network secret of the
environment for that host (Gemini: header `x-goog-api-key`; fal: header `Authorization` with the prefix `Key`),
and give the variable a placeholder so that the studio's own check passes; the session's proxy puts the real key
on the request. The placeholder is treated as a key, so it should not be made of the provider's own words (not
`queue.fal.run-placeholder`, say): the studio would refuse it, for the reason above. Where an environment limits the network, the hosts fal serves results from have to be allowed
in its settings as well. The live requests of December 2026 were sent this way, the whole Tianmu film on the API
path included.

## In the bucket

`studio.store` (docs/STORAGE.md) keeps the journal with the film: `production.json`, `journal/attempts.json`,
`spend.json` and `accepted.json` as records of each version; `journal/media/`, `receipts/`, `handoffs/`,
`conditioning/`, `answers/` and the `old/` folders as files that are never overwritten. `journal/hashes.json` and
`journal/requests.json` are rebuilt and not saved.

Loading a version (`studio.store pull`) brings its files and records back, but the journal says what was sent and
what it cost, and that does not go back to an earlier day. So a version's journal is **merged** into the one in
the work folder, under the journal's lock:

- an attempt started from this folder since the version was saved stays on record, with what was set aside for it,
  so it is asked after and not sent a second time;
- an attempt only the version knows (another machine's) is added, with its spend record;
- of two records of one attempt, the one that is further along is kept: one whose result is in before any that is
  still open; one that says the request was sent before any that was only refused; one that names the provider's
  job before any that does not; then the one written more often. The money follows the record that is kept, and
  an amount that was confirmed is never replaced by an estimate (the one exception is the failure that went on
  after all, under "Money");
- two records of one attempt that were begun at different times are **two sendings**: the request left two
  machines, neither knowing of the other. The attempt follows the one more likely to end in a result. The other
  stays in `spend.json` under a name of its own (`second_sending_of`), with the provider's job where one is
  known, and counts against the budget, because it may be charged as well. The load says so, `status` and `run`
  list it under `sent_from_two_machines`, and `reconcile --job <its id> --charged AMOUNT` (0 if the provider's
  record shows nothing) settles it. While it is open no new take of the request is started (`held`): it may
  still end in the result, and a file it made can be taken for the attempt by hand (`import --job ATTEMPT
  --file FILE`);
- the record of a second sending is what this journal last heard of it: its state, its job and its money as they
  stood in the record it was read off. Whenever that sending's own record is met again in a load, it is read off
  anew, so a job that was found after the sending had been given up is set aside for again on every machine.
  Which sending the attempt follows is decided by the latest word either journal has of each. Where the one that
  is followed is known here only by an earlier copy of its record, the copy is brought up to that word (given up,
  or its job found): what a journal has learned of a sending it does not unlearn;
- which file answers a request is taken from the version where its record names the file now in place and the one
  here does not.

Loading the same version again changes nothing. Two machines that load each other's versions end with the same
records: where nothing in two records says which is the later one, both machines choose the same way, and for
money on the careful side.

The merge has no clock that two machines share. It orders two records of one sending by how far along they are
and how often they were written, which is right when a request is worked on from one machine at a time (load
before starting, save when done). Three things follow when that is not kept to. Two machines that both work on
the *same* job between loads can each hold a later step; the merge keeps the record that is further along and
cannot know more. Loading a version that still holds the whole record of another sending can move a *failed*
attempt over to that sending; nothing is sent and the totals stay as they were. And a charge read off for an
attempt that was given up stands if its job is later found to have failed already on another machine; it is
withdrawn only when the attempt is seen to go on.

If either journal cannot be read, or holds a record without what the commands go on to use, the load stops before
anything is written; a command given such a journal says it is unreadable and ends (exit 2) without assuming that
nothing was sent. The `production.json` in the work folder is kept when it differs from the version's: it holds
the go-ahead and the budgets given here.

Saving takes the journal's lock as well, so a version never holds a journal caught between two of its files. While
a command is working on the journal, `studio.store save` stops and says so; run it again afterwards. `studio.store
plan` and `save` only read the work folder: the lock is one that readers share, taken on the journal's lock file
where there is one, and nothing is created. A folder that cannot be written (a read-only copy) can still be saved.

## Status (December 2026)

**Built**: `studio/models.toml` (20 routes), `studio/routes.py` (the catalog), `studio/plan.py` (the film as
requests), `studio/journal.py` (attempts, spending, accepted files), `studio/providers.py` (Gemini and fal),
`studio/produce.py` (the commands). The steps `stills`, `voice`, `score`, `face` and `motion` leave other routes'
work alone; the end credits follow the routes; the store keeps the journal.

**Checked, offline** (`python -m unittest tests.test_models`: 171 tests against recorded provider answers and real
pictures, sound and video made with ffmpeg, on a six-shot film in `tests/demo_film.py`): refusal of a wrong
capability, too many references and a wrong duration before anything is sent; silent shots, a speaking close-up
and a shot with an off-camera speaker; the selected recording required, timed and checked; export to and import
from a connected tool, and refusal in unattended mode; a job taken up again without being sent again; an
unanswered submission never repeated; an answer that cannot be read kept and read again without asking; separate
budget units and the dollar ceiling; takes measured against the cut; a changed frame, recording or cue remaking
only what depends on it; and a cut assembled by ffmpeg from clips of three makers (the local step, fal, a connected
tool). Building the plan of 《梦游天姥吟留别》 loads no model library and opens no connection.

**Reviewed** (13 December 2026) by independent readings of the code, each of which went looking for ways the
studio could pay twice, lose track of something paid for, or leak a key. Every finding below was reproduced by a
failing script before it was fixed, and is now covered by tests in the count above.

The first reading found thirteen:

| Found | Now |
|---|---|
| `studio.store pull` wrote a version's journal over the one in the work folder: a request sent since then was forgotten, and sent again | the journal is merged, under its lock ("In the bucket") |
| a new token price in the catalog changed every fingerprint of that route: accepted results would be bought again | prices are not part of a fingerprint (`token_prices`) |
| a cue's length was part of its prompt: timing the cut again bought the song again | the length is said when the request is sent |
| a key pasted with its line end was refused by the HTTP library in words that quoted it, and those words were recorded | keys are trimmed, checked before anything begins, and taken out of every message |
| ffprobe timing out marked a paid result `failed` | a file that could not be measured is measured later |
| an answer of an unexpected shape (a list for an object, a download that broke off) ended the run with a traceback | read as an answer the studio cannot use; the job stays as it is and the run goes on |
| a usage report without its output count priced a request at almost nothing | such a report prices nothing; the estimate stands |
| a request written out for a connected tool, then changed, was started a second time while the first was still out | `held` until the earlier attempt is settled; open attempts are always listed |
| one refused request stopped the run before finished jobs were collected | one row's error does not stop the others |
| a refused speaking clip could not be sent again after its shot was timed again (its voice guide no longer fitted) | a guide is named for what it is made of |
| a command ending between `attempts.json` and `spend.json` left a request that no command could move on | put right by the next command |
| a confirmed charge was replaced by an estimate when the job was collected | a confirmed amount stands |
| smaller ones: a result served as `application/octet-stream`; an unattended run buying a clip that needs looking at; a hint to ask for a tenth take; a receipt that is a list; a job id given as a number; a provider's ticket given for a handed-off request | each refused or handled in plain words |

The second reading, of the code with those fixes in, found eleven:

| Found | Now |
|---|---|
| loading a version kept "refused" for a request this folder had sent since (the refusal had simply been written more often): the sent request was forgotten, with what was set aside for it | a record that says the request was sent is never given up for one that was only refused, nor one that names the provider's job for one that does not |
| an attempt settled as failed at 0 whose job then turned up went on with nothing set aside: the budget let out more than it holds | the estimate is set aside again; a failure charged more than the estimate stays at that |
| an ffprobe that cannot run at all (a broken install) was read as "not usable media": a paid result marked `failed` | a tool that cannot do its work says nothing about the file; the same for a Pillow without the picture's codec |
| a Gemini job answering `completed` with its result not where the studio reads it was marked `failed`, its clip never fetched | stays `running` with the error; nothing is given up |
| a key that came back inside a provider's answer was kept with it, and a key cut short got past the scrubbing | kept answers and what a provider reports of itself are scrubbed; any eight characters in a row of a key are taken out |
| an import that was refused (the wrong kind of file) had already put its receipt's job id on the attempt | on record only once the file is taken |
| a saved answer was no longer taken in once its request had changed, and the hint sent its maker to the provider's pages | `run` takes it in; the hint names `resume` |
| fields of fal's answer could replace the addresses a job is asked after | the job is the one fal's request id names; a ticket keeps its id and addresses only |
| journal records of another shape (edited by hand, or written by other software) ended commands with a traceback | called unreadable in plain words; nothing is assumed about what was sent |
| a result that was in and could not be put in its place showed as `running`, with a hint to settle it at the provider | `made`, with `install` |
| a work folder written by this code as it stood before the first reading's fixes knows its Gemini requests by other fingerprints: an accepted picture shows as `missing` and would be asked for again | nothing changed, on purpose: no such folder exists. No request was ever sent with the earlier code, and the film's own journal holds local routes only (219 of 219 read as accepted before and after) |

Looking for more of the same after that reading closed seven further gaps before anyone found them: `studio.store
save` reading a journal while a command was between its two files; a fal ticket naming another port, or a user
name, on fal's host; a fal result answering 400 without a word of why read as a failure; no way to put a
provider's figure on record for a finished attempt; a load dropping a record that names the provider's job for one
written more often; a second job named for an attempt that has one; and a load repeating its warning about a
second sending that had been settled.

The third reading, of the code with those fixes in, found eight:

| Found | Now |
|---|---|
| a voice take holding a single sample was taken as a result and written to the journal as a record no command could read afterwards: every command ended with "unreadable" | such a file is not usable media (`failed`, the file kept); and a record the studio could not read back is never written (exit 3, the journal as it was) |
| a second sending given up at 0, whose job then turned up on the machine that sent it, stayed at 0 on the other machine: one sending went uncounted | the record of a second sending is read off anew whenever its sending's own record is met; what was set aside comes back with the job |
| the job of a second sending, found later by the machine that sent it, was dropped from the other machine's record | the same: the later word stands, and a job on record stays on record |
| loading an earlier version put "failed, nothing charged" back for an attempt that had gone on since and failed again | every going-on from a failure is counted (`reopened`), on the attempt and on its money; an earlier day's figure does not outlast it |
| a new take could leave while a sending that no attempt follows was still open: a third charge for one clip | `held` until that sending is settled |
| a job named by something holding the key (the key as the job's id, or inside its address) was written to `attempts.json` | not put on record; the attempt stays `outcome_unknown`, its kept answer without the key |
| a journal record whose state was a list or an object, or which held a number too large for a float, ended commands with a traceback | called unreadable in plain words (exit 2) |
| `studio.store plan` and `save` wrote into the work folder (they created the journal's lock file), so a read-only folder could not be saved | they only read |

To look for more of the same, the merge was then run over random histories: three machines that send the same
request, find its job, give it up, find it again and read charges off, loading and saving each other's versions in
any order. Three things were asked of every history: that all machines end with the same records, that no sending
drops out of the budget, and that loading one of a machine's own earlier days changes no figure on record. That
closed six more gaps: two machines keeping different records where nothing said which was later; a figure that
was put right being put wrong again by an earlier day (readings are counted, `read`); a figure withdrawn when the
attempt went on coming back once the attempt had failed again; an attempt following a sending by an earlier copy
of its record although the journal knew better; a receipt written by hand whose fields held a key; and a `FAL_KEY`
placeholder made of fal's own words, which would have kept every fal job from being put on record after it was
sent (now refused before anything is sent).

The fixes for the third reading, and those six, have not been read by an independent reviewer. They are covered
by the tests in the count above and by the random histories (about 6,000 of them on the final code, none failing),
and what the merge cannot know is said under "In the bucket".

**Checked against fal's published API descriptions** (read on 13 December 2026): the bodies the studio builds
for the test film's requests to all six fal endpoints in the catalog (a clip from a start frame, from a first and
a last frame, by reference with a voice guide; a picture from text and from a reference, on both picture routes)
were validated field by field against each endpoint's input schema: no unknown field, no required one missing,
every value of an allowed kind. The answers the studio reads (`images[].url`, `video.url`, the queue's three
statuses) are the ones those descriptions give.

**Compared with Google's guides** (read on 13 December 2026, in both of their forms, `generateContent` and the
Interactions API; by reading, since Google publishes no machine-readable description to validate against):

| Request | Against the guide |
|---|---|
| a picture | as its REST examples: `models/<model>:generateContent`, the key in `x-goog-api-key`, reference pictures as inline parts of the same message as the prompt, `responseModalities`, `imageConfig.aspectRatio` and `imageSize` (the studio asks for `1K`). The guide's examples read past parts marked `thought`; so does the studio (it did not before this comparison) |
| a voice take | as its examples: the line in `text`, how it is said in the part's `speechMetadata.style` (spelled `speech_metadata` in the guide's REST example and `speechMetadata` in its JavaScript one), `responseModalities: ["AUDIO"]`; the answer is a 24 kHz mono WAV. **Written differently**: the guide's one-speaker example names the voice as `voiceConfig.voice`; the studio writes `voiceConfig.prebuiltVoiceConfig.voiceName`, as the reference code and the guide's own two-speaker example do |
| a Lyria clip | **Asked differently**: the guide sends the body to `generateContent` and gets one answer; the studio sends the same body to `streamGenerateContent?alt=sse` and joins the pieces, which is the design's "streamed music request" and what the reference code does |
| a full-length song | as its Interactions example (`POST /v1beta/interactions`, `Api-Revision: 2026-05-20`, `model` and `input`; the audio is a block of the answer's steps). The guide's examples name `lyria-3.5` and the clip model; Google's list of models on that API also has `lyria-3-pro-preview` |
| an Omni clip | as its REST examples: `input` as a picture and a text, `response_format` with `type`, `aspect_ratio`, `duration` (`"6s"`) and `resolution`; the video is a block of the answer's steps, and asking after the interaction by its id returns it inline. The guide's examples put the key in the address; the studio sends it in the header, as the other guides do |

Where the studio's request is written differently from the guide's example, a live call may be refused. A refusal
(HTTP 400 or 404) costs nothing, leaves the request `rejected`, and is put right in `studio/providers.py`.

**Checked with the studio's own models, in a scratch work folder**: one key frame of the film (`B08`) given to
`gemini:gemini-nano-banana-3` and answered by a stand-in for what such a route returns (the film's own frame as a
1376 × 768 JPEG, the size Google's table gives Nano Banana 2.1 at 1K; Nano Banana 3 is listed at 1344 × 756),
through `run --handoff` and `import`; then `studio.depth` and `studio.motion` on the imported frame. The clip came
out at the film's size and length (1920 × 1080, 216 frames), looks like the film's own, and was adopted as
`video:B08` made from a frame of the Gemini route. No provider was involved.

**The film**: 《梦游天姥吟留别》 chooses the four local routes. Its existing work folder was adopted: 219 requests
(84 key frames, 50 voice takes, 23 score takes, 62 clips), all `accepted`, every clip and cue measured against the
cut; the timeline built from the routes is the same as before. One frame, `C02`, was taken with `--force`: its
prompt gained a word of grading after it was rendered (the grade is applied by the renderer, the frame was kept on
purpose), and its record says so.

What the catalog's estimates come to for this film, from `plan` (list prices read on the dates in `models.toml`;
nothing was ordered):

| Change | Requests | Estimate |
|---|---|---|
| key frames by `gemini:gemini-nano-banana-3` | 84 | $4.20 |
| voices by `gemini:gemini-3.8-flash-tts` | 50 takes | $1.50 |
| score by `gemini:lyria-3-pro-preview` or `gemini:lyria-3.5` | 23 takes | $1.84 |
| clips by `gemini:gemini-omni-1.2-flash`, the three speaking shots local | 59 clips, 681 s asked | $47.33 |
| clips by `fal:seedance-2.5`, the three speaking shots local | 59 clips, 681 s asked | $322.11 |

`gemini:lyria-3-clip-preview` cannot score this film: every cue runs longer than its 30 seconds.

**Live** (13 to 16 December 2026, keys given as under "Keys"): the model comparison of 13 December (one minute of
the film by each candidate), key frames and twelve full films on 14 December, and on 16 December the whole of
《梦游天姥吟留别》 made again on the API path: key frames by `fal:gpt-image-2.6`, clips by
`gemini:gemini-omni-1.2-flash` and the `fal:seedance-2.5` routes, the score by `gemini:lyria-3-pro-preview` and
`gemini:lyria-3.5`, with the voice made by `gemini:gemini-3.8-flash-tts` on 14 December. That version's journal
(`experiments/tianmu_full_gpt-image-2.6@20`) holds 443 requests and $374.86 by the studio's estimates (fal $275.41,
Gemini $99.44); no provider's bill has been checked against them. What each route did well and badly, and what it
cost, is in the film-studio skill's case record (`.claude/skills/film-studio/case/02-models-and-routes.md`,
`case/18-cost-and-time.md`).

**Not checked**: the `runway:` routes, which no film has used, and any route the first time a film uses it. Until a
request of that kind has gone through, treat its shape as compared with the provider's pages and the reference code,
not as tried: the model name and endpoint, whether the account has access, what a request really costs and how long
its result stays fetchable. Above all, what the pictures, voices, music and motion are like is decided by human
review; passing tests does not decide it.

## Differs from cinema-astra's design

- **No `chatgpt:built-in-image`** (the owner's choice: these films are not made in a ChatGPT session).
- **Not a new plan format.** cinema-astra has its own scene plan; here the film script (`film.py`) stays the
  source and requests are derived from it, so the existing film, its steps and its files are unchanged.
- **Local routes are the studio's steps**, run as before and taken into the journal with `adopt`, not workers
  behind a handoff. Two more are registered than the design lists: `local:studio-2.5d` (the 2.5D clips) and the
  two ACE-Step checkpoints for music.
- **`gemini:lyria-3-pro-preview` is an `api` route.** The design keeps it a handoff until its transport and price
  are checked; Google's pages now list the model on the Interactions API with a price, so the studio asks for it
  there.
- **`gemini:lyria-3.5` is added.** It is not in the design's catalog. Google's pages (13 December 2026) call the
  Lyria 3 models legacy and name `lyria-3.5` as the replacement for `lyria-3-pro-preview`, at the same price; no
  shutdown date is announced for either Lyria 3 model. It is asked for the same way.
- **`gemini:gemini-omni-1.2-flash`**: 3 to 15 seconds (Google's guide; the reference catalog says 2) and one
  starting picture. **`gemini:gemini-omni-1.2-flash-1080p`** asks the same model for `"resolution": "1080p"` and,
  for a shot with a last key frame whose clip fits 10 seconds, sends both pictures (Google's guide, 19 December 2026:
  first and last frame interpolation is 3 to 10 seconds; a longer request with two pictures is refused). A longer
  shot starts on its first picture alone, as on the 720p route, unless all that runs past 10 seconds is under the
  shot's fade out: the clip is then asked for 10 seconds, ends where the fade starts, and the edit holds its last frame
  under the fade (it reports the held frames). The request's ask says how long that hold is (`held`), and the journal
  takes a clip that much shorter than the cut as covering its place. When the answer to the request already holds the clip (Google's guide shows it does, for a
  request that waits), the clip is taken from it; the reference code always asks after the interaction instead.
- **An answer that cannot be read is kept** (`journal/answers/`) and read again later; the reference code drops it.
- **Parts a picture model marks as its thinking are not results**, as in Google's guide; the reference code takes
  every inline part.
- **`fal:seedance-2.5`** also sends the shot's second key frame as the last frame (`end_image_url` in fal's
  published schema).
- **A `rejected` state** beside `failed`, for a request the provider refused outright or that was never sent: it
  owes nothing and may be sent again without a new take.
- **`review`** is shown as a state of its own (the design's `waiting_for_asset` for an API clip someone speaks in).
- **`held`**: a request is not started while an attempt at an earlier form of it is still open. The design's
  states do not cover a request that changes while it is out.
- **Lengths and prices are not in the fingerprint**; fit is measured (above). The design's rule that a moved cue
  remakes nothing is kept this way for trimmed shots too, and for a cue's length where a model is told it in words.
- **A run goes on past a request it cannot move on**, and says so in that request's row; the design only says that
  an ambiguous outcome stops for reconciliation, which here stops that one request.
- **The journal is merged when a saved version is loaded**, and puts itself right after a command that ended half
  way. The design leaves both open.
- **A `credit` for each route**, which the film's end credits are made from.
