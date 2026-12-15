#!/usr/bin/env bash
# Build the studio site's pages (vercel.json runs it on Vercel; it also works here). Every page is behind the sign-in
# (middleware.ts):
#   /studio/  the films and experiments, their versions, each version scene by scene and frame by frame, and the notes
#             saved as versions (studio/ui -> studio/ui/dist/studio/; / opens it)
# The API is the Python function api/studio.py (studio/webapp/hosted.py); locally, python -m studio.webapp serves both.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cd "$here/studio/ui"
[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
echo "built studio/ui/dist: $(find dist -type f | wc -l) files"
