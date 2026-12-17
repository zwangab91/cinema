#!/bin/bash
# Contact sheets of EVERY frame of a cut, per shot, for the every-frame audit: 8x6 = 48 consecutive frames (2 s) a
# sheet, each labelled with its frame number in the cut; plus three stills per shot at 1280x720 (10 %, 50 %, 90 %).
#
# Catches nothing by itself: the audit's reviewers read the sheets (one reviewer per about 8 shots, plus one for
# continuity). A bug once made one sheet per frame (-frames:v limited the output, not the input); this version reads
# each shot with -t, the fix.
#
# Inputs:  the cut; shots.json (eval_utils.shots); an output folder; optionally shot ids (default: every shot).
#          The label font is $FONT, else $CINEMA_MODELS/fonts/EBGaramond-Medium.ttf, else <repo>/models/fonts/...
# Outputs: <out>/sheets/<ID>_NN.jpg and <out>/stills/<ID>_f<frame>.jpg; one line per shot.
#
# Run:     bash eval_utils/sheets.sh out/tianmu.mp4 work/tianmu/checks/audit/shots.json work/tianmu/checks/audit [B03 C01]
#
# Status on Tianmu: used during the film by all three audits (audit 1: 360 sheets and 189 stills; audit 2: 340 and
# 186). This is audit 3's version, from the bucket's review record (experiments/tianmu_retake_review,
# rounds_5_7/audit3/); the optional shot ids do what audit 1's sheet_one.sh did for one shot.
# Pass bar: the audit's, in the playbook's checks.md (.claude/skills/film-studio/checks.md); Tianmu's numbers are in the
# case file, .claude/skills/film-studio/case/13-automated-eval.md, "Bars" ("Audit pass bars").
set -e
if [ $# -lt 3 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'
  [ "$1" = "-h" ] || [ "$1" = "--help" ] && exit 0 || exit 2
fi
V="$1"; SHOTS="$2"; OUT="$3"; shift 3
REPO="$(cd "$(dirname "$0")/.." && pwd)"
FONT="${FONT:-${CINEMA_MODELS:-$REPO/models}/fonts/EBGaramond-Medium.ttf}"
mkdir -p "$OUT/sheets" "$OUT/stills"
python3 -c "
import json, sys
only = set(sys.argv[2:])
for s in json.load(open(sys.argv[1])):
    if not only or s['id'] in only: print(s['id'], s['frames'][0], s['frames'][1])" "$SHOTS" "$@" | while read id f0 f1; do
  n=$((f1 - f0 + 1)); t=$(python3 -c "print($f0/24)")
  ffmpeg -nostdin -loglevel error -y -ss $t -t $(python3 -c "print($n/24)") -i "$V" -vf "scale=240:135,drawtext=fontfile=$FONT:text='$id %{eif\:n+$f0\:d}':x=3:y=2:fontsize=15:fontcolor=yellow:box=1:boxcolor=black@0.55:boxborderw=2,tile=8x6:padding=3:color=0x202020" -q:v 3 "$OUT/sheets/${id}_%02d.jpg"
  for q in 10 50 90; do fr=$((f0 + n * q / 100)); ffmpeg -nostdin -loglevel error -y -ss $(python3 -c "print($fr/24)") -i "$V" -frames:v 1 -vf scale=1280:720 -q:v 2 "$OUT/stills/${id}_f${fr}.jpg"; done
  echo "$id $n frames"
done
echo SHEETS DONE
