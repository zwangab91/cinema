# The studio site

Asked for by the owner in December 2026: the web app of Paperwing Studio
([zwangab91/storyvid](https://github.com/zwangab91/storyvid), branch `claude/stoic-cerf-qloxr6`, live at
paperwing-studio.vercel.app/paperwing/) and its checkpoint saving, loading and versioning, for this repository's films,
to look at them and debug them scene by scene and frame by frame. This file says what the site does, how it keeps
checkpoints, how to run it here, and the steps only the owner can take to put it on Vercel. Nothing of storyvid's or
Paperwing's (repositories, Vercel project, bucket, service account, identity pool) is used or changed.

## What it shows

- **Library**: every film (`films/`) and experiment (`experiments/`) in the bucket, newest first, with its latest
  version, any unsaved notes, and whether it is locked.
- **Versions**: a film's versions as a line, newest first. The draft (unsaved notes) sits on top. Each version says
  where its content came from: the one before; an older version it continued from or restored ("from version N");
  the version it was saved on ("on version N"); or the experiment promoted into it. The experiments that branch from
  a film are listed under it, each with its own versions. From here: open any version, Continue from it, Restore it,
  Promote an experiment, Lock as Golden Master.
- **Workspace**: one version.
  - **Screening Room**: a render of the film, stepped frame by frame (← → one frame, Shift ± one second, space plays,
    `[` `]` the shot before or after). It shows the timecode, the film's frame number, the shot on screen and the
    frame within that shot. Below is a strip of the cut (acts, shots coloured by verdict, frame marks, the playhead),
    zoomable to 16×. Beside it is the shot on screen: its key frame, its line, its notes. `M` marks the frame.
  - **Scenes**: the acts and their shots, each with its key frame, time, line, caption and notes, plus a note on the
    whole film.
  - **A shot's page**:
    - every key frame of the shot, with the prompt exactly as sent, the prompt as written in the shot list, the model
      (route), cost, references and when it was asked;
    - the takes set aside;
    - the clip, stepped frame by frame, with its prompt and settings;
    - the voice parts heard in it;
    - the shot on paper (line, caption, camera, ambience).
  - **Key frames**: every key frame as one contact sheet, filtered by verdict.
  - **Records**: the version's records as text (screenplay, shot list, timeline, prompts, the journal of model
    requests, CHANGES.md), its note pictures and its renders.

What a version holds is in `docs/STORAGE.md`. The film view is built in `studio/webapp/films.py`; prompts come from
`notes/prompts.json`, `notes/clip_prompts.json`, `notes/takes.json` and `stills/prompts.json`. A version saved before
those records existed shows what it has.

## Notes, and how they are kept (checkpoints)

The site adds one record to a version: `site/edits.json` (`films.EDITS`). It holds:

- a note on the film;
- per shot: a note, a verdict (keep / fix / retake), proposed prompts for the key frame and the clip;
- marks on single frames, of the film (with the render they were made on) or of the shot's clip, each with a note.

These are the notes to act on in the next round of work: `python -m studio.webapp notes films/<id>[@N]` prints them
(`--draft` for unsaved ones).

The model is Paperwing Studio's (`paperwing/webapp/paperwing_ui.py`), on this repository's store (`studio/store.py`).
The code is `studio/webapp/desk.py`:

| Paperwing Studio | here |
|---|---|
| a change is kept in the film's draft a moment after it is made | the same: `renders/drafts/<area>/<film>.json`. Each write replaces only the generation the page read, so a second window cannot overwrite the first unseen (409, "reload"). |
| Save Version (with an optional name) | the draft becomes the next version: the version it started from, with the new `site/edits.json`, a `label`, `parent` = the version before. Its files and renders are the same objects: nothing is copied. Its records are also written as plain files beside it, as every save does. |
| a version saved since the draft started | the save is refused until you choose. "Save on version N" (`rebase`) puts the draft's changes on the newest version, merged with the notes saved there meanwhile: each note, verdict, prompt and frame mark on its own, and refused (naming them) where both changed the same one differently. "Save on version M as it was" (`force`, recorded as `basedOn`) saves the content they started from, with the draft's notes. |
| Discard | the draft is marked discarded; the latest version is what the film is again. |
| Continue from version N | a draft holding version N's content and notes, on top of the latest. Save Version makes it the newest (`restoredFrom`). |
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

## Run it here

```bash
bash scripts/build_site.sh                 # the pages, into studio/ui/dist/studio/
python -m studio.webapp --demo --edit      # a small made-up film in an in-memory bucket: http://127.0.0.1:8766/studio/
python -m studio.webapp --edit             # the real bucket (a one-hour token; docs/STORAGE.md, "Access")
```

For work on the pages: `cd studio/ui && npm run dev` (http://localhost:5174/studio/, with /api sent to port 8766).
Tests: `python -m unittest tests.test_site`. They cover the API over the fake bucket, every checkpoint and refusal,
the media proxy, and `middleware.ts` run by Node against cookies signed by the Python code.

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
   Project → import `zwangab91/cinema`. Name it `cinema-studio` and leave the framework as Other: `vercel.json` sets
   the build.
2. **Set the environment variables** (Settings → Environment Variables, Production):
   - `STUDIO_PASSWORD`
   - `STUDIO_SESSION_SECRET`: the output of `openssl rand -hex 32`
   - optionally `STUDIO_VIEW_PASSWORD` and `STUDIO_READ_TOKEN`
3. **Let it reach the bucket without a key.** Settings → Security → turn on Secure Backend Access with OIDC Federation
   (Team issuer mode). Then, in Google Cloud Shell, signed in as the project's owner, run:

   ```bash
   VERCEL_TEAM=ztw VERCEL_PROJECT=cinema-studio bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_site.sh)
   ```

   It makes the pool `cinema`, whose provider `vercel` trusts only that project's production deployments. It lets the
   bucket's account (`cinema-store`) be used by them and sign its own links, and it allows the site's address in the
   bucket's CORS. It touches nothing of storyvid's. `studio/store.json` already names the pool.
4. **Redeploy** (Deployments → … → Redeploy) so the variables apply, and open `https://cinema-studio.vercel.app/`.

If the project or team name differs, pass it to `setup_site.sh` (`VERCEL_TEAM`, `VERCEL_PROJECT`, `STUDIO_ORIGIN`).
The site's error then names what to fix. For example, "Google's token exchange refused this identity" means step 3 is
missing or names another project.
