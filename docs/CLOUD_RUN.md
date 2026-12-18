# Running the site's asks on Cloud Run

The studio site on Vercel keeps a person's asks (retakes) and picks in a film's draft or version (docs/SITE.md), but a
Vercel function cannot run them: they need ffmpeg, the provider keys, minutes to hours of work, and a disk. On a
machine with the studio, `python -m studio.webapp apply` runs them. This is the same command on Google Cloud Run, so
the hosted site can run it too: a **Cloud Run job**, `cinema-apply`, in the project that holds the films' bucket
(us-east1, beside it). Each run is one execution of the job, for one film; nothing runs between runs, and nothing is
paid for between them.

| Part | File |
|---|---|
| The image: Python 3.12, ffmpeg, the studio's code, the fonts, the field recordings, and the two listening models (Whisper for `studio.voicecheck`, CLAP for `studio.score pick`) on the CPU | `cloudrun/Dockerfile` |
| The job's entry point: checks the inputs, runs apply, saves its report | `studio/webapp/job.py` |
| The client the site (and a terminal) uses to start, follow and stop runs; standard library only | `studio/webapp/cloudrun.py` |
| The metadata-server sign-in the job uses (`MetadataToken`) | `studio/gcs.py` |
| The owner's one-time setup, and the redeploy | `scripts/setup_cloud_run.sh` |
| Offline tests (inputs, requests, answers, the job, the token) | `tests/test_cloudrun.py` |

## What a run does

`studio/webapp/job.py`:

1. **Checks its inputs** (below) as strictly as the site does before it starts one. A bad input stops it with exit
   code 2 before anything is pulled or sent.
2. **One run per film.** A run that spends stops (exit code 2, nothing spent) if an earlier execution of the job is
   still spending on the same film. The site refuses to start a second run of a film too; this covers two presses at
   once: of two runs started together, the later one stops. If the job cannot list its executions it says so in its
   log and goes on.
3. **Runs** `python -m studio.webapp apply <FILM> [--draft] --work <new folder> [--budget USD] [--yes]
   [--dependents] --report <file>` in a subprocess (docs/SITE.md, "Running asks and picks", says what apply does: pull,
   plan, `studio.produce run` for exactly the asks, then the steps the changes need, then save the next version).
   apply gets an environment of its own: the two provider keys, the paths and Cloud Run's own variables, nothing
   else. Its output goes straight into the job's, which Cloud Logging keeps.
4. **Saves what happened** as `renders/runs/<area>/<film>/<execution>.json` in the bucket: apply's report (the
   version it saved, what it skipped, what failed), with the exit code, the execution, the inputs and the commit. The
   site reads it to show the run's outcome.
5. **Ends with apply's exit code:** 0 done (saved, nothing to save, or a dry run), 1 sent something but did not end
   well (saved all the same, or not saved, as the report says), 2 refused (nothing spent). Cloud Run shows any code
   but 0 as a failed execution.

### Inputs

A run's inputs are environment overrides of one execution, and only these five (`cloudrun.INPUTS`):

| Name | |
|---|---|
| `FILM` | `films/<id>` or `experiments/<id>`, with `@<N>` to run that version's own asks (not with `DRAFT`) |
| `DRAFT` | `true`: the film's open draft (`apply --draft`) |
| `DRY_RUN` | `false` to spend. Anything else, or nothing, is a dry run: the plan and its estimate, nothing sent, spent or saved |
| `BUDGET_USD` | the most this run may spend, in dollars: above 0, at most 50 (`cloudrun.MAX_BUDGET_USD`); needed unless a dry run |
| `DEPENDENTS` | `true`: also remake what the asks invalidate (`apply --dependents`) |

An id is letters, digits, `_ . -`, starting with a letter or digit, never `..`; a version is a whole number from 1.
Nothing else in an input is accepted (no blanks, no new lines), and `FILM` always starts with `films/` or
`experiments/`, so no input can become an option of apply. The image, the service account, the keys, the entry
point and its arguments are the job's own: the client never sends anything else, the job refuses arguments, and its
Python ignores `PYTHON*` variables (`python -E`).

## The owner's steps, in order

Done already: `scripts/setup_storage.sh` (the bucket and its account) and `scripts/setup_site.sh` (the site's keyless
sign-in).

1. **Run the setup** in [Cloud Shell](https://shell.cloud.google.com), signed in as the project's owner:

   ```bash
   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_cloud_run.sh)
   ```

   It reads the project, the bucket and the site's account from `studio/store.json`, turns on the APIs, makes the two
   service accounts, the image repository and the two secrets, builds the image with Cloud Build (10 to 20 minutes)
   and creates the job. It is safe to run again. To build another branch: `REF=<branch>` in front, and that branch
   in the address.
2. **Paste the two keys when it asks** (the Gemini key, then the fal.ai key). Wait for the prompt before pasting:
   once it shows, what you paste is not shown and goes straight into Secret Manager (`cinema-gemini-key`,
   `cinema-fal-key`). Enter alone leaves a key out; asks on that provider's routes are then refused until it is
   added (run the script again, which asks for a missing key; `RESET_KEYS=1` in front replaces both).
3. **Add the line it prints** to `studio/store.json` and commit it (a Claude session can do this):
   `"cloudRun": {"region": "us-east1", "job": "cinema-apply"}`. The site offers Cloud Run runs only once it is there
   (`cloudrun.settings(cfg)["configured"]`), from the next Vercel deployment.
4. **Try a dry run** (nothing is sent, spent or saved), in Cloud Shell:

   ```bash
   gcloud run jobs execute cinema-apply --region=us-east1 --update-env-vars=FILM=films/tianmu,DRY_RUN=true --wait
   ```

   Its log (Cloud console, Cloud Run, Jobs, cinema-apply, the execution, Logs) shows the plan and the estimate, as
   `apply` without `--yes` prints them locally.
5. **On the site:** from the next Vercel deployment, the Queue offers to run the film's asks, to editors (below).

## Starting, following and stopping runs

- **The site:** signed in as an editor, the Queue starts a run of the film's draft or latest version with a
  budget, shows its state and the last lines of its log while it goes, and the version it saved when it ends. Until
  the job is set up (no `cloudRun` line in `studio/store.json`), the Queue has no Run button: it says that runs
  happen in a studio on your own computer, gives the command to copy, and points here.
- **A terminal** with Google credentials (Cloud Shell:
  `export CINEMA_GCS_TOKEN=$(gcloud auth print-access-token)`, from a checkout of the repository):

  ```bash
  python -m studio.webapp.cloudrun start films/tianmu --draft --budget 5 --yes   # without --yes: a dry run
  python -m studio.webapp.cloudrun start films/tianmu@4 --check                  # check the inputs, start nothing
  python -m studio.webapp.cloudrun state films/tianmu    # the film's newest run, as the site shows it (JSON)
  python -m studio.webapp.cloudrun list                  # the newest executions
  python -m studio.webapp.cloudrun status <execution>
  python -m studio.webapp.cloudrun logs <execution> [--since <time>]
  python -m studio.webapp.cloudrun cancel <execution>
  ```

- **gcloud:** `gcloud run jobs executions list --job=cinema-apply --region=us-east1`;
  `gcloud run jobs executions cancel <execution> --region=us-east1`.

Logs come from Cloud Logging, a few seconds behind the run. Reading them counts against the project's Logging read
quota (60 calls a minute, shared with Paperwing's site): a page following a run should ask no more than every 10
seconds or so.

### Stopping a run

Cancelling an execution sends the job SIGTERM, which it passes on to apply, and the task is killed ten seconds later.
apply does not save on SIGTERM, so **what it had made by then is not saved**, and whatever the providers were already
paid for is spent. The report says `"cancelled": true`. Stop a run before it sends anything (during the pull), or let
it finish. A run that fails in a later step (a render) does save what it made, as it does locally.

## What a run costs, and what bounds it

- **The providers** (Gemini, fal.ai): at most `BUDGET_USD` per run (at most $50). apply writes the budget into the
  version's `production.json` and `studio.produce` refuses any request that would go past it (docs/MODELS.md); a
  dry run spends nothing. One run per film at a time.
- **Cloud Run:** the job has 4 vCPU and 16 GiB while a run goes, and nothing between runs. At list prices for
  us-east1 when this was written ($0.000018 a vCPU-second, $0.000002 a GiB-second), about $0.37 an hour: a
  30-minute run about $0.19, the 3-hour limit at most about $1.10. The monthly free tier (240,000 vCPU-seconds and
  450,000 GiB-seconds per billing account, shared with Paperwing's runs) covers about 7 hours of these runs. The
  project's Cloud Run budget alert (Paperwing's setup) covers this job too.
- **Time:** each run stops after 3 hours (`--task-timeout`); no run is retried by itself (`--max-retries 0`).
- **Cloud Build:** one build per deployed commit, 10 to 20 minutes on the default machine, within the free 2,500
  build-minutes a month.
- **Artifact Registry:** the 2 newest images are kept, about 4 GB each: under $1 a month.
- **Secret Manager:** two secrets, one version each: within the free allowance.

## Redeploying after the code changes

The job runs the code of the commit its image was built from (the job's `commit` label:
`gcloud run jobs describe cinema-apply --region=us-east1 --format='value(metadata.labels.commit)'`). After a change to
what a run does (anything under `studio/` but the site's own pages and API, or `cloudrun/`), run the setup again:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_cloud_run.sh)
```

It builds the branch's newest commit, unless an image of that commit is there already (`REBUILD=1` builds it
again), and points the job at it. A change to the pages, the site's API or the docs needs no redeploy.
`LISTEN=0` in front builds a smaller image without the listening models: a run that makes speech or music then stops
before `studio.voicecheck` / `studio.score pick` (its takes saved, "render failed at ..."), while pictures run all the
way. `CPU=8 MEMORY=32Gi` in front gives runs more room, if a film's renders need it.

## Who can do what

| Account | Made by | Can do |
|---|---|---|
| `cinema-run` (the job runs as it) | setup_cloud_run.sh | the bucket as the site's storage account has it: read, add, replace only under `renders/`, never delete; read the two secrets; sign links as itself; see the job's executions |
| `cinema-build` (Cloud Build runs as it) | setup_cloud_run.sh | push images to the `cinema` repository; write its build log |
| `cinema-store` (the site's storage account; the site acts as it without a key) | setup_storage.sh | as before, and now: start `cinema-apply` with overrides (that job only), read Cloud Run's state (`roles/run.viewer`) and the project's logs (`roles/logging.viewer`) |

The keys are only in Secret Manager: the job gets them as `GEMINI_API_KEY` and `FAL_KEY`, they are never in an
override, a log or a report (studio.providers takes them out of every message), and the setup script never prints
them. `roles/run.jobsExecutorWithOverrides` would let whoever acts as `cinema-store` (the site's production deployment
and the owner) set any variable or argument of an execution; the client sends only the five inputs, the job refuses
arguments, its Python ignores `PYTHON*` variables, and apply gets only the variables listed above. The run executes the
film's script (`film/film.py`) as the version saved it, as the local runner does.

## Status

- Built and tested offline (2026-12-15): `python -m unittest tests.test_cloudrun` (every call to Google goes to a
  stand-in; the setup script was also walked through with stand-ins for `gcloud` and `git`, including the hidden key
  prompt). As of 18 December 2026 nothing has been deployed: the image has not been built, the job does not exist,
  and `studio/store.json` has no `cloudRun` line.
- Not verified until the owner runs it: the image build on Cloud Build (`--no-source`, a user-made build account),
  the real answers of the Cloud Run Admin API (v2) and Cloud Logging (shaped after Google's references and
  Paperwing's live job), the job-level `roles/run.viewer` for `cinema-run`, and whether 16 GiB is enough for the
  largest film (Cloud Run's disk is memory: the pulled media, Whisper and the render share it).
- The site's part is built and tested offline (`python -m unittest tests.test_hosted_cloud`): once the `cloudRun`
  line is there, `studio/webapp/hosted.py` starts, follows and stops runs through `studio/webapp/cloudrun.py`
  (`CloudRun.start_film`, `state`, `cancel_film`). Until then the hosted site answers a run with the command to use
  instead (HTTP 501), and the film view's `runs.runner` is `null`, so the Queue shows that command and no Run
  button.
