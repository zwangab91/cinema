#!/bin/bash
# runs clipcheck.py on each new clip once it has sat for 30 s; stops when the clip run is over and all are checked
S=/tmp/claude-0/s/793216429093/scratchpad/own/retake
source $S/../compare/keys.sh
cd $S
while true; do
  todo=()
  for f in /dev/shm/rt/work/tianmu/clips/*.mp4; do
    id=$(basename $f .mp4)
    [ -f /dev/shm/rt/review/clipcheck2/$id.json ] && continue
    [ $(( $(date +%s) - $(stat -c %Y $f) )) -lt 30 ] && continue
    todo+=($id)
  done
  if [ ${#todo[@]} -gt 0 ]; then python3 clipcheck.py "${todo[@]}" 2>&1; fi
  if ! pgrep -f "studio.produce run" >/dev/null && [ ${#todo[@]} -eq 0 ]; then echo GATE DONE; break; fi
  sleep 30
done
