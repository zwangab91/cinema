#!/usr/bin/env bash
# For an already selected Codex Cloud Linux checkout. No administrative changes.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Linux ]]; then
  echo "Run in the selected cloud Linux environment." >&2
  exit 2
fi
for tool in git ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "Cloud image needs $tool." >&2; exit 2; }
done
py="${PYTHON:-python3}"
"$py" -c 'import sys; sys.exit("Python 3.11+ required") if sys.version_info < (3, 11) else None'
git check-ignore -q .venv-edit/bin/python
git check-ignore -q work/brief.md
if [[ ! -x .venv-edit/bin/python ]]; then
  "$py" -m venv .venv-edit
fi
.venv-edit/bin/python -m pip install --disable-pip-version-check numpy scipy pillow soundfile opencv-python-headless
.venv-edit/bin/python -c 'import cv2, numpy, PIL, scipy, soundfile'
.venv-edit/bin/python -m unittest discover -s tests -p 'test_edit_session.py'
