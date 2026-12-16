#!/usr/bin/env bash
# One-time Google Cloud setup for the films' long-term storage (docs/STORAGE.md), and the one-hour pass a save needs.
# Run it in Google Cloud Shell (https://shell.cloud.google.com), signed in as the owner of the Google Cloud project
# that holds storyvid's bucket ("Paperwing Animation Production"):
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_storage.sh)
#
# It is safe to run again: every step checks what is already there, and running it again is how a later save gets
# its pass. For a pass that lasts longer than an hour (up to 12, Google's limit), put HOURS=12 in front:
#
#   HOURS=12 bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_storage.sh)
#
# Google gives a pass over an hour only to a service account that the organization policy
# iam.allowServiceAccountCredentialLifetimeExtension names. The script asks to name this one account in it, on this
# project only; if the project cannot set that policy (usually a project with no organization above it), it says so
# and gives a one-hour pass as before.
#
# It creates, in that project, beside storyvid's bucket and without touching it:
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
HOURS="${HOURS:-1}"
case "$HOURS" in
  [1-9] | 1[0-2]) ;;
  *) echo "HOURS must be a whole number from 1 to 12 (Google's limit for a pass); it was: $HOURS" >&2; exit 1 ;;
esac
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
echo "$ACCOUNT may mint passes for $SA_EMAIL"

LIFETIME=""  # empty: Google's default of one hour
mint() {  # gcloud's notice that it is acting as the service account goes to stderr, which try shows only on failure
  TOKEN=$(gcloud auth print-access-token --impersonate-service-account="$SA_EMAIL" --project="$PROJECT_ID" \
    ${LIFETIME:+--lifetime="$LIFETIME"}) && [ -n "$TOKEN" ]
}
GOT=1  # how many hours the pass lasts
if [ "$HOURS" -gt 1 ]; then
  say "Asking for a $HOURS-hour pass"
  LIFETIME="${HOURS}h"
  LONG_ERR=$(mktemp)
  POLICY=constraints/iam.allowServiceAccountCredentialLifetimeExtension
  if mint 2>"$LONG_ERR"; then
    GOT=$HOURS
    echo "Google already allows $SA_EMAIL passes over an hour"
  else
    echo "Google gives passes over an hour only to service accounts named in the policy $POLICY."
    echo "naming $SA_EMAIL in it, on project $PROJECT_ID only (no other account gets longer passes) ..."
    if gcloud resource-manager org-policies allow "$POLICY" "$SA_EMAIL" --project="$PROJECT_ID" --quiet \
        >/dev/null 2>"$LONG_ERR"; then
      echo "named; waiting for it to take effect (it can take a few minutes) ..."
      if try mint; then
        GOT=$HOURS
      else
        echo "Not in effect yet. This time the pass lasts one hour; run the same command again in about 15 minutes" >&2
        echo "for a $HOURS-hour pass." >&2
      fi
    else
      echo "This project cannot set that policy, so Google keeps passes to one hour. What it said:" >&2
      sed 's/^/  /' "$LONG_ERR" >&2
      echo "Setting it takes the Organization Policy Administrator role, which is granted on an organization, so a" >&2
      echo "project with no organization above it usually cannot have passes over an hour. This pass lasts one hour." >&2
    fi
  fi
  rm -f "$LONG_ERR"
  [ "$GOT" -gt 1 ] || LIFETIME=""
fi

if [ "$GOT" -gt 1 ]; then say "The $GOT-hour pass"; else say "A one-hour pass"; fi
works() {
  [ "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN" \
    "https://storage.googleapis.com/storage/v1/b/$BUCKET/o?maxResults=1")" = 200 ]
}
[ "$GOT" -gt 1 ] || TOKEN=""
echo "minting a token (a new permission can take a minute or two to take effect) ..."
if [ -z "$TOKEN" ] && ! try mint; then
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

if [ "$GOT" -gt 1 ]; then LASTS="$GOT hours"; else LASTS="an hour"; fi
say "Access token for $SA_EMAIL, good for $LASTS"
echo "Paste the line below into the secure form that Claude Code shows for storage.googleapis.com (not into the chat)."
echo "It can only read and add files in gs://$BUCKET (and replace the latest renders), and stops working in $LASTS."
echo
echo "$TOKEN"
echo
