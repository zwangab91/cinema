#!/usr/bin/env bash
# Source from the selected cloud checkout in each shell. Keep the identity settings provided by Codex.
if [[ "$(uname -s)" != Linux || ! -x .venv-edit/bin/python ]]; then
  echo "Prepare the cloud checkout with bash scripts/setup_edit_cloud.sh first." >&2
  return 2
fi
source .venv-edit/bin/activate || return 2
if [[ -x "$VIRTUAL_ENV/google-cloud-sdk/bin/gcloud" ]]; then
  export PATH="$VIRTUAL_ENV/google-cloud-sdk/bin:$PATH"
fi
command -v gcloud >/dev/null || { echo "The cloud setup did not install gcloud." >&2; return 2; }
export CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK=1
export CINEMA_GCS_AUTH=codex-oidc
