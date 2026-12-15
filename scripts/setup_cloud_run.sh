#!/usr/bin/env bash
# Google Cloud setup for running the studio site's asks on Cloud Run (docs/CLOUD_RUN.md), and the way to redeploy it
# after the code changes. Run it in Google Cloud Shell (https://shell.cloud.google.com), signed in as the owner of the
# project that holds the films' bucket, after scripts/setup_storage.sh and scripts/setup_site.sh:
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_cloud_run.sh)
#
# (REF=<branch> in front of it, and that branch in the address, to build another branch.) The project, its number,
# the bucket and the site's storage account come from studio/store.json at that branch; nothing is pasted in.
#
# Safe to run again: every step checks what is already there, and running it again is how a new commit is deployed.
# In that project it:
#   - turns on Cloud Run, Artifact Registry, Cloud Build, Secret Manager and Logging;
#   - makes an image repository "cinema" (Artifact Registry) that keeps the 2 newest images;
#   - makes two secrets, cinema-gemini-key and cinema-fal-key (Secret Manager), and asks you to paste each key once
#     (it is read without being shown, and goes straight into Secret Manager; press Enter to leave one out);
#   - makes a service account cinema-run for the job: on the films' bucket the rights the site's storage account has
#     (read, add, replace only under renders/, never delete), read the two secrets, sign links as itself, and see the
#     job's own executions (so a run can tell another one of its film is going);
#   - makes a service account cinema-build that Cloud Build uses: push images to the "cinema" repository, write logs;
#   - builds the image (cloudrun/Dockerfile) with Cloud Build from the branch's newest commit on GitHub, unless an
#     image of that commit is there already (REBUILD=1 builds it again);
#   - creates or updates the job cinema-apply: 1 task, no retries, 3-hour limit, 4 vCPU and 16 GiB (CPU=, MEMORY=,
#     TASK_TIMEOUT= in front of the command change them), the keys from Secret Manager;
#   - lets the site's storage account start that job with a run's inputs (this job only) and follow runs (read Cloud
#     Run and the project's logs).
# At the end it prints the "cloudRun" line for studio/store.json. No key, token or password is printed or kept here.
set -euo pipefail

REPO="${REPO:-zwangab91/cinema}"
REF="${REF:-main}"
JOB="${JOB:-cinema-apply}"
AR_REPO=cinema
RUN_SA_NAME=cinema-run
BUILD_SA_NAME=cinema-build
GEMINI_SECRET=cinema-gemini-key
FAL_SECRET=cinema-fal-key
CPU="${CPU:-4}"
MEMORY="${MEMORY:-16Gi}"
TASK_TIMEOUT="${TASK_TIMEOUT:-3h}"
LISTEN="${LISTEN:-1}"   # 0: a smaller image without the listening models (docs/CLOUD_RUN.md)

say() { printf '\n== %s\n' "$*"; }

# Google's APIs sometimes answer "Quota exceeded" (429, RESOURCE_EXHAUSTED) for a minute: every gcloud call here
# waits and tries again, up to 5 times. (Not for the call that reads a key from the terminal: see add_key.)
gcloud() {
  local err rc i
  err=$(mktemp)
  for i in 1 2 3 4 5; do
    if command gcloud "$@" 2>"$err"; then
      cat "$err" >&2; rm -f "$err"; return 0
    else
      rc=$?
    fi
    if [ "$i" -lt 5 ] && grep -q -e RESOURCE_EXHAUSTED -e "Quota exceeded" "$err"; then
      echo "(Google's API is busy: trying again in $((i * 20)) s)" >&2
      sleep $((i * 20))
      continue
    fi
    cat "$err" >&2; rm -f "$err"; return "$rc"
  done
}
try() {  # a step that may need a moment after the step before it (a new account, a new permission)
  local n=0
  until "$@"; do
    n=$((n + 1))
    if [ "$n" -ge 8 ]; then return 1; fi
    echo "(not yet: trying again in 15 s)" >&2
    sleep 15
  done
}

say "Settings (studio/store.json at $REPO $REF)"
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd || true)
if [ -n "$HERE" ] && [ -f "$HERE/../studio/store.json" ] && [ -z "${FROM_GITHUB:-}" ]; then
  STORE_JSON=$(cat "$HERE/../studio/store.json")
  echo "from this checkout: $HERE/../studio/store.json"
else
  STORE_JSON=$(curl -fsSL "https://raw.githubusercontent.com/$REPO/$REF/studio/store.json")
fi
setting() {  # a value of studio/store.json: "bucket", or "cloudRun.region" for one in a section; nothing if absent
  STORE_JSON="$STORE_JSON" python3 -c '
import json, os, sys
v = json.loads(os.environ["STORE_JSON"])
for k in sys.argv[1].split("."):
    v = v.get(k) if isinstance(v, dict) else None
print(v if isinstance(v, str) else "")' "$1"
}
PROJECT_ID=$(setting project)
PROJECT_NUMBER=$(setting projectNumber)
BUCKET=$(setting bucket)
STORE_SA=$(setting serviceAccount)
REGION="${REGION:-$(setting cloudRun.region)}"
REGION="${REGION:-us-east1}"
if [ -z "$PROJECT_ID" ] || [ -z "$BUCKET" ] || [ -z "$STORE_SA" ]; then
  echo "studio/store.json has no project, bucket or serviceAccount: run scripts/setup_storage.sh first." >&2
  exit 1
fi
RUN_SA="$RUN_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
BUILD_SA="$BUILD_SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
REGISTRY="$REGION-docker.pkg.dev/$PROJECT_ID/$AR_REPO"
echo "project $PROJECT_ID, region $REGION, bucket gs://$BUCKET, the site's account $STORE_SA, job $JOB"

say "Project $PROJECT_ID"
ACCOUNT=$(command gcloud config get-value account 2>/dev/null || true)
if ! command gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)' >/dev/null 2>&1; then
  echo "The project $PROJECT_ID is not visible to ${ACCOUNT:-this account}: check the account at the top right" >&2
  echo "of Cloud Shell." >&2
  exit 1
fi
gcloud config set project "$PROJECT_ID" >/dev/null
if ! command gcloud iam service-accounts describe "$STORE_SA" --format='value(email)' >/dev/null 2>&1; then
  echo "The storage account $STORE_SA is missing: run scripts/setup_storage.sh first." >&2
  exit 1
fi

say "Turning on the APIs (Cloud Run, Artifact Registry, Cloud Build, Secret Manager, Logging, IAM)"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com \
  secretmanager.googleapis.com logging.googleapis.com iam.googleapis.com iamcredentials.googleapis.com \
  cloudresourcemanager.googleapis.com
# Count this script's calls against this project's own quota, not the shared one gcloud uses by default (which is
# sometimes used up). For this script only.
export CLOUDSDK_BILLING_QUOTA_PROJECT="$PROJECT_ID"

say "Image repository $AR_REPO ($REGION)"
if command gcloud artifacts repositories describe "$AR_REPO" --location="$REGION" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud artifacts repositories create "$AR_REPO" --location="$REGION" --repository-format=docker \
    --description="The cinema studio's Cloud Run job (docs/CLOUD_RUN.md)"
fi
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/policy.json" <<'EOF'
[{"name": "keep-newest", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 2}},
 {"name": "drop-old", "action": {"type": "Delete"}, "condition": {"tagState": "ANY", "olderThan": "604800s"}}]
EOF
gcloud artifacts repositories set-cleanup-policies "$AR_REPO" --location="$REGION" --policy="$TMP/policy.json" \
  --no-dry-run >/dev/null
echo "keeps the 2 newest images; older ones go after 7 days"

say "Service accounts"
make_sa() {  # name email title
  if command gcloud iam service-accounts describe "$2" --format='value(email)' >/dev/null 2>&1; then
    echo "$2 already there"
  else
    gcloud iam service-accounts create "$1" --display-name="$3"
    sleep 10  # a new account takes a moment to be usable in role bindings
  fi
}
make_sa "$RUN_SA_NAME" "$RUN_SA" "Cinema studio runs (Cloud Run job $JOB)"
make_sa "$BUILD_SA_NAME" "$BUILD_SA" "Cinema studio image builds (Cloud Build)"

say "Secrets $GEMINI_SECRET and $FAL_SECRET (the providers' keys)"
for secret in "$GEMINI_SECRET" "$FAL_SECRET"; do
  if command gcloud secrets describe "$secret" --format='value(name)' >/dev/null 2>&1; then
    echo "$secret already there"
  else
    gcloud secrets create "$secret" --replication-policy=user-managed --locations="$REGION"
  fi
done
has_key() {  # secret: does it hold an enabled version?
  [ -n "$(command gcloud secrets versions list "$1" --filter='state=ENABLED' --format='value(name)' --limit=1 2>/dev/null)" ]
}
add_key() {  # secret label: ask for the key once, unless the secret holds one (RESET_KEYS=1 asks again)
  local secret=$1 label=$2 value=""
  if has_key "$secret" && [ "${RESET_KEYS:-0}" != 1 ]; then
    echo "$secret holds a key (RESET_KEYS=1 in front of the command replaces it)"
    return 0
  fi
  if [ ! -t 0 ]; then
    echo "$secret holds no key, and this shell cannot ask for one. Later, in Cloud Shell's terminal:"
    echo "  gcloud secrets versions add $secret --data-file=-   (paste the key, then Enter and Ctrl-D)"
    return 0
  fi
  printf '%s (it is not shown as you paste; Enter alone leaves it out): ' "$label"
  IFS= read -rs value || true
  echo
  if [ -z "$value" ]; then
    echo "left out: runs on its routes will be refused until it is added"
    return 0
  fi
  # printf is a shell builtin: the key is in no command line. Not through the retrying wrapper: stdin is read once.
  printf '%s' "$value" | command gcloud secrets versions add "$secret" --data-file=- >/dev/null
  value=""
  echo "$secret now holds the key"
}
add_key "$GEMINI_SECRET" "The Gemini API key (GEMINI_API_KEY)"
add_key "$FAL_SECRET" "The fal.ai key (FAL_KEY)"

say "What a run may do ($RUN_SA)"
bucket_role() {  # role [condition]
  gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$RUN_SA" --role="$1" \
    --condition="${2:-None}" >/dev/null
}
try bucket_role roles/storage.objectViewer
try bucket_role roles/storage.objectCreator
try bucket_role roles/storage.legacyBucketReader
try bucket_role roles/storage.objectUser \
  "expression=resource.name.startsWith('projects/_/buckets/$BUCKET/objects/renders/'),title=renders-only,description=Replace the latest film render"
echo "gs://$BUCKET: read, add (never delete or overwrite), replace under renders/ only"
for secret in "$GEMINI_SECRET" "$FAL_SECRET"; do
  try gcloud secrets add-iam-policy-binding "$secret" --member="serviceAccount:$RUN_SA" \
    --role=roles/secretmanager.secretAccessor >/dev/null
done
echo "read $GEMINI_SECRET and $FAL_SECRET"
try gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" --member="serviceAccount:$RUN_SA" \
  --role=roles/iam.serviceAccountTokenCreator --condition=None >/dev/null
echo "sign links as itself"

say "What a build may do ($BUILD_SA)"
try gcloud artifacts repositories add-iam-policy-binding "$AR_REPO" --location="$REGION" \
  --member="serviceAccount:$BUILD_SA" --role=roles/artifactregistry.writer >/dev/null
try gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$BUILD_SA" \
  --role=roles/logging.logWriter --condition=None >/dev/null
echo "push images to $AR_REPO, write the build's log"

say "The image ($REPO $REF)"
if [[ "$REF" =~ ^[0-9a-f]{40}$ ]]; then
  COMMIT="$REF"
else
  COMMIT=$(git ls-remote "https://github.com/$REPO.git" "refs/heads/$REF" | cut -f1 || true)
fi
if ! [[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]]; then
  echo "No branch $REF in https://github.com/$REPO (or GitHub did not answer): REF=<branch> or a full commit id." >&2
  exit 1
fi
IMAGE="$REGISTRY/apply:${COMMIT:0:12}"
if command gcloud artifacts docker images describe "$IMAGE" >/dev/null 2>&1 && [ "${REBUILD:-0}" != 1 ]; then
  echo "$IMAGE is there already (commit $COMMIT)"
else
  cat > "$TMP/cloudbuild.yaml" <<'EOF'
steps:
- name: gcr.io/cloud-builders/git
  entrypoint: bash
  args:
  - -c
  - git init -q src && git -C src fetch -q --depth=1 "$_REPO_URL" "$_COMMIT" && git -C src checkout -q FETCH_HEAD
- name: gcr.io/cloud-builders/docker
  dir: src
  env:
  - DOCKER_BUILDKIT=1
  args: [build, -f, cloudrun/Dockerfile, --build-arg, COMMIT=$_COMMIT, --build-arg, LISTEN=$_LISTEN, -t, $_IMAGE, .]
images:
- $_IMAGE
timeout: 3600s
options:
  logging: CLOUD_LOGGING_ONLY
EOF
  echo "building commit $COMMIT with Cloud Build (10 to 20 minutes; the log is also in the console, Cloud Build, History)"
  # Not tried again by itself: a build that fails late would start over. Refused at once, just after the accounts
  # were made? Run the script again in a minute.
  gcloud builds submit --no-source --region="$REGION" --config="$TMP/cloudbuild.yaml" \
    --service-account="projects/$PROJECT_ID/serviceAccounts/$BUILD_SA" \
    --substitutions="_REPO_URL=https://github.com/$REPO.git,_COMMIT=$COMMIT,_IMAGE=$IMAGE,_LISTEN=$LISTEN"
fi

say "The job $JOB"
SECRETS=""
if has_key "$GEMINI_SECRET"; then SECRETS="GEMINI_API_KEY=$GEMINI_SECRET:latest"; fi
if has_key "$FAL_SECRET"; then SECRETS="${SECRETS:+$SECRETS,}FAL_KEY=$FAL_SECRET:latest"; fi
KEYS=()
if [ -n "$SECRETS" ]; then
  KEYS=(--set-secrets="$SECRETS")
elif command gcloud run jobs describe "$JOB" --region="$REGION" --format='value(metadata.name)' >/dev/null 2>&1; then
  KEYS=(--clear-secrets)
fi
try gcloud run jobs deploy "$JOB" --region="$REGION" --image="$IMAGE" --service-account="$RUN_SA" \
  --tasks=1 --max-retries=0 --task-timeout="$TASK_TIMEOUT" --cpu="$CPU" --memory="$MEMORY" \
  ${KEYS[@]+"${KEYS[@]}"} --labels="commit=${COMMIT:0:12}" --quiet
echo "$JOB runs commit $COMMIT (${SECRETS:-no provider keys})"
try gcloud run jobs add-iam-policy-binding "$JOB" --region="$REGION" --member="serviceAccount:$RUN_SA" \
  --role=roles/run.viewer >/dev/null
echo "a run can see the job's other executions"

say "What the site may do ($STORE_SA): start $JOB with a run's inputs, follow runs"
try gcloud run jobs add-iam-policy-binding "$JOB" --region="$REGION" --member="serviceAccount:$STORE_SA" \
  --role=roles/run.jobsExecutorWithOverrides >/dev/null
try gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$STORE_SA" --role=roles/run.viewer \
  --condition=None >/dev/null
try gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$STORE_SA" \
  --role=roles/logging.viewer --condition=None >/dev/null
echo "start $JOB (this job only, with the inputs studio/webapp/cloudrun.py sends), read Cloud Run's state and the logs"

say "Done. studio/store.json needs this line (once; a Claude session can add and commit it):"
echo "  \"cloudRun\": {\"region\": \"$REGION\", \"job\": \"$JOB\"}"
if [ "$(setting cloudRun.job)" = "$JOB" ] && [ "$(setting cloudRun.region)" = "$REGION" ]; then
  echo "(studio/store.json has it already)"
fi
echo
echo "A dry run, to try it (nothing is sent, spent or saved):"
echo "  gcloud run jobs execute $JOB --region=$REGION --update-env-vars=FILM=films/<id>,DRY_RUN=true --wait"
echo "To deploy a newer commit later: run this script again."
