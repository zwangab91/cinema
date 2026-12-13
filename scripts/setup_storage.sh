#!/usr/bin/env bash
# One-time Google Cloud setup for the films' long-term storage (docs/STORAGE.md), and the one-hour pass a save needs.
# Run it in Google Cloud Shell (https://shell.cloud.google.com), signed in as the owner of the Google Cloud project
# that holds storyvid's bucket ("Paperwing Animation Production"):
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_storage.sh)
#
# It is safe to run again: every step checks what is already there, and running it again is how a later save gets
# its pass. It creates, in that project, beside storyvid's bucket and without touching it:
#   - a private bucket in us-east1 with storyvid's settings: uniform access, public access blocked, Autoclass down to
#     Archive (nothing is ever deleted for inactivity), deleted or replaced files recoverable for 30 days. It has no
#     deletion rule at all;
#   - a service account that can read and add files but never delete or overwrite them, except under renders/;
#   - permission for you, the signed-in owner, to mint that account's one-hour access tokens. No key is created or
#     stored anywhere.
# The project's budget alert on Cloud Storage spending (storyvid's setup) covers this bucket too.
# At the end it prints one line of settings (no secrets) and a one-hour access token for the service account. The token
# goes into the secure form that Claude Code shows for storage.googleapis.com, never into the chat.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-gen-lang-client-0687362599}"
LOCATION=us-east1
SA_NAME=cinema-store

say() { printf '\n== %s\n' "$*"; }
try() {  # a step that may need a moment after the step before it (a new account, a new permission)
  local n=0 err
  err=$(mktemp)
  until "$@" 2>"$err"; do
    n=$((n + 1))
    if [ "$n" -ge 12 ]; then
      cat "$err" >&2
      rm -f "$err"
      return 1
    fi
    sleep 10
  done
  rm -f "$err"
}

say "Project $PROJECT_ID"
ACCOUNT=$(gcloud config get-value account 2>/dev/null || true)
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)' 2>/dev/null || true)
if [ -z "$PROJECT_NUMBER" ]; then
  echo "The project $PROJECT_ID is not visible to ${ACCOUNT:-this account}." >&2
  echo "Check the account at the top right of Cloud Shell, or put PROJECT_ID=<your project id> in front of the command." >&2
  exit 1
fi
BUCKET="${PROJECT_ID}-cinema"
SA_EMAIL="$SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
echo "project $PROJECT_ID (number $PROJECT_NUMBER), bucket gs://$BUCKET, signed in as $ACCOUNT"

say "Turning on the APIs (Storage, IAM, service-account tokens)"
gcloud services enable storage.googleapis.com iam.googleapis.com iamcredentials.googleapis.com --project="$PROJECT_ID"

say "Bucket gs://$BUCKET"
if gcloud storage buckets describe "gs://$BUCKET" --format='value(name)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud storage buckets create "gs://$BUCKET" --project="$PROJECT_ID" --location="$LOCATION" \
    --uniform-bucket-level-access --public-access-prevention --enable-autoclass \
    --autoclass-terminal-storage-class=ARCHIVE --soft-delete-duration=30d
fi

say "Service account $SA_EMAIL"
if gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" --format='value(email)' >/dev/null 2>&1; then
  echo "already there"
else
  gcloud iam service-accounts create "$SA_NAME" --project="$PROJECT_ID" --display-name="Cinema storage" \
    --description="Reads and adds files in gs://$BUCKET; overwrites only renders/. No keys: the owner mints one-hour tokens."
  sleep 10  # a new service account takes a moment to be usable in policies
fi
bind() {  # role [condition]: a role for the service account on the bucket (adding one that is there changes nothing)
  gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA_EMAIL" --role="$1" \
    --condition="${2:-None}" >/dev/null
}
try bind roles/storage.objectViewer
try bind roles/storage.objectCreator
try bind roles/storage.legacyBucketReader
try bind roles/storage.objectUser \
  "expression=resource.name.startsWith('projects/_/buckets/$BUCKET/objects/renders/'),title=renders-only,description=Replace the latest film render"
echo "bucket roles: read files and the bucket's settings, add files (no delete or overwrite), replace renders/ only"

say "Letting you mint its one-hour tokens (no key is created)"
case "$ACCOUNT" in
  *.gserviceaccount.com) MEMBER="serviceAccount:$ACCOUNT" ;;
  *) MEMBER="user:$ACCOUNT" ;;
esac
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --project="$PROJECT_ID" --member="$MEMBER" \
  --role=roles/iam.serviceAccountTokenCreator --condition=None >/dev/null
echo "$ACCOUNT may act as $SA_EMAIL for an hour at a time"

say "A one-hour pass"
mint() {  # gcloud's notice that it is acting as the service account goes to stderr, which try shows only on failure
  TOKEN=$(gcloud auth print-access-token --impersonate-service-account="$SA_EMAIL" --project="$PROJECT_ID") && [ -n "$TOKEN" ]
}
works() {
  [ "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN" \
    "https://storage.googleapis.com/storage/v1/b/$BUCKET/o?maxResults=1")" = 200 ]
}
TOKEN=""
echo "minting a token (a new permission can take a minute or two to take effect) ..."
if ! try mint; then
  echo "Could not mint a token for $SA_EMAIL yet. Run this script again in a few minutes." >&2
  exit 1
fi
if ! try works; then
  echo "The token cannot list gs://$BUCKET yet. Run this script again in a few minutes." >&2
  exit 1
fi
echo "the token reads gs://$BUCKET"

say "Done. Settings (no secrets):"
echo "CINEMA_STORE {\"project\": \"$PROJECT_ID\", \"projectNumber\": \"$PROJECT_NUMBER\", \"bucket\": \"$BUCKET\", \"location\": \"$LOCATION\", \"serviceAccount\": \"$SA_EMAIL\"}"

say "One-hour access token for $SA_EMAIL"
echo "Paste the line below into the secure form that Claude Code shows for storage.googleapis.com (not into the chat)."
echo "It can only read and add files in gs://$BUCKET (and replace the latest renders), and stops working in an hour."
echo
echo "$TOKEN"
echo
