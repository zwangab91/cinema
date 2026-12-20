#!/usr/bin/env bash
# Use the selected cloud checkout. Leave credentials, film storage and generation providers alone.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Linux ]]; then
  echo "Run in the selected cloud Linux environment." >&2
  exit 2
fi
git check-ignore -q .venv-edit/bin/python
git check-ignore -q work/brief.md
py="${PYTHON:-python3}"
"$py" -c 'import sys; sys.exit("Python 3.11+ required") if sys.version_info < (3, 11) else None'
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  if [[ "$EUID" == 0 ]] && command -v apt-get >/dev/null; then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ffmpeg
  else
    echo "Cloud image needs FFmpeg and FFprobe." >&2
    exit 2
  fi
fi
for tool in ffmpeg ffprobe; do "$tool" -version >/dev/null; done
if [[ ! -x .venv-edit/bin/python ]]; then
  "$py" -m venv .venv-edit
fi
.venv-edit/bin/python -m pip install --disable-pip-version-check numpy scipy pillow soundfile opencv-python-headless
.venv-edit/bin/python -c 'import cv2, numpy, PIL, scipy, soundfile'

# Prefer the image's CLI. Otherwise install Google's versioned archive inside the ignored virtual environment.
if ! command -v gcloud >/dev/null && [[ ! -x .venv-edit/google-cloud-sdk/bin/gcloud ]]; then
  case "$(uname -m)" in
    x86_64) arch=x86_64; sha=77015f376a25d58a628cb6ccffd7f3341a62a09739d1a42689820a9e2c996eec ;;
    aarch64|arm64) arch=arm; sha=df309ba08d44cfbe285636084bb0cfe6bb55ca0e1e13f670507bfa6865eabaa0 ;;
    *) echo "Install gcloud for this cloud architecture." >&2; exit 2 ;;
  esac
  tmp="$(mktemp -d .venv-edit/sdk.XXXXXXXX)"
  trap 'rm -rf -- "$tmp"' EXIT
  curl -fsS --retry 3 --max-time 300 -o "$tmp/sdk.tar.gz" \
    "https://storage.googleapis.com/cloud-sdk-release/google-cloud-cli-596.0.1-linux-$arch.tar.gz"
  echo "$sha  $tmp/sdk.tar.gz" | sha256sum -c -
  tar -xzf "$tmp/sdk.tar.gz" -C "$tmp"
  mv -T "$tmp/google-cloud-sdk" .venv-edit/google-cloud-sdk
fi
source scripts/activate_edit_cloud.sh
gcloud version >/dev/null
python -m unittest discover -s tests -p 'test_edit_session.py'
python -m unittest discover -s tests -p 'test_codex_oidc.py'
python -m unittest discover -s tests -p 'test_continuity.py'
