#!/usr/bin/env bash
# One-time Google Cloud setup for the studio site on Vercel (docs/SITE.md). Run it in Google Cloud Shell
# (https://shell.cloud.google.com), signed in as the owner of the project that holds the films' bucket, after
# scripts/setup_storage.sh and after the Vercel project exists:
#
#   VERCEL_TEAM=<team slug> VERCEL_PROJECT=cinema-studio \
#     bash <(curl -fsSL https://raw.githubusercontent.com/zwangab91/cinema/main/scripts/setup_site.sh)
#
# Safe to run again: every step checks what is already there. In that project, and touching nothing of storyvid's
# (its bucket, its service account and its "paperwing" pool are left as they are), it:
#   - lets the production deployment of the Vercel project act as the films' storage account (cinema-store) without a
#     key: a Workload Identity Federation pool of its own, "cinema", whose provider "vercel" trusts only that project's
#     production OIDC tokens (https://oidc.vercel.com/<team>);
#   - lets that account sign its own short-lived media links (it signs with a key Google holds; no key file exists);
#   - lets the site's pages load media from those links (CORS on the bucket, for the site's address and local runs).
# The account's rights on the bucket stay as setup_storage.sh made them: read and add, replace only under renders/,
# never delete. The site keeps its drafts and locks under renders/ for that reason.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-gen-lang-client-0687362599}"
VERCEL_TEAM="${VERCEL_TEAM:-ztw}"
VERCEL_PROJECT="${VERCEL_PROJECT:-cinema-studio}"
STUDIO_ORIGIN="${STUDIO_ORIGIN:-https://$VERCEL_PROJECT.vercel.app}"
SA_NAME=cinema-store
POOL=cinema
PROVIDER=vercel

say() { printf '\n== %s\n' "$*"; }

gcloud config set project "$PROJECT_ID" >/dev/null
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
BUCKET="${PROJECT_ID}-cinema"
SA_EMAIL="$SA_NAME@$PROJECT_ID.iam.gserviceaccount.com"
POOL_PATH="projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL"
SUBJECT="owner:$VERCEL_TEAM:project:$VERCEL_PROJECT:environment:production"
echo "project $PROJECT_ID (number $PROJECT_NUMBER), bucket gs://$BUCKET, Vercel $VERCEL_TEAM/$VERCEL_PROJECT"
if ! gcloud iam service-accounts describe "$SA_EMAIL" --format='value(email)' >/dev/null 2>&1; then
  echo "$SA_EMAIL does not exist: run scripts/setup_storage.sh first." >&2
  exit 1
fi

say "Turning on the APIs (IAM, token exchange, account credentials)"
gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com

say "Keyless access for Vercel (pool \"$POOL\", provider \"$PROVIDER\")"
if ! gcloud iam workload-identity-pools describe "$POOL" --location=global --format='value(name)' >/dev/null 2>&1; then
  gcloud iam workload-identity-pools create "$POOL" --location=global --display-name="Cinema studio" \
    --description="Vercel ($VERCEL_TEAM/$VERCEL_PROJECT production) for gs://$BUCKET"
fi
if ! gcloud iam workload-identity-pools providers describe "$PROVIDER" --location=global \
     --workload-identity-pool="$POOL" --format='value(name)' >/dev/null 2>&1; then
  gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --location=global --workload-identity-pool="$POOL" \
    --display-name="Vercel $VERCEL_PROJECT" --issuer-uri="https://oidc.vercel.com/$VERCEL_TEAM" \
    --allowed-audiences="https://vercel.com/$VERCEL_TEAM" \
    --attribute-mapping="google.subject=assertion.sub,attribute.project=assertion.project,attribute.environment=assertion.environment" \
    --attribute-condition="assertion.sub == '$SUBJECT'"
else
  gcloud iam workload-identity-pools providers update-oidc "$PROVIDER" --location=global --workload-identity-pool="$POOL" \
    --issuer-uri="https://oidc.vercel.com/$VERCEL_TEAM" --allowed-audiences="https://vercel.com/$VERCEL_TEAM" \
    --attribute-condition="assertion.sub == '$SUBJECT'" >/dev/null
fi
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --role=roles/iam.workloadIdentityUser \
  --member="principal://iam.googleapis.com/$POOL_PATH/subject/$SUBJECT" --condition=None >/dev/null
echo "the production deployment of $VERCEL_PROJECT can act as $SA_EMAIL"

say "Media links signed by the account itself"
gcloud iam service-accounts add-iam-policy-binding "$SA_EMAIL" --member="serviceAccount:$SA_EMAIL" \
  --role=roles/iam.serviceAccountTokenCreator --condition=None >/dev/null
echo "$SA_EMAIL may sign its own links (signBlob)"

say "CORS on gs://$BUCKET for $STUDIO_ORIGIN"
tmp=$(mktemp -d)
cat > "$tmp/cors.json" <<JSON
[{"origin": ["$STUDIO_ORIGIN", "http://127.0.0.1:8766", "http://localhost:5174"],
  "method": ["GET", "HEAD"],
  "responseHeader": ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"],
  "maxAgeSeconds": 3600}]
JSON
gcloud storage buckets update "gs://$BUCKET" --cors-file="$tmp/cors.json"
rm -rf "$tmp"

say "Done. studio/store.json already names this pool; check it holds:"
echo "  \"pool\": \"$POOL\", \"vercelProvider\": \"$PROVIDER\", \"projectNumber\": \"$PROJECT_NUMBER\""
