#!/bin/bash
# Run studio.produce on the retake until the chosen requests are settled: asks after queued jobs, starts new ones.
# usage: drive.sh <name> <max new jobs per round> <only...>      log: /dev/shm/rt/drive_<name>.{json,err,log}
S=/tmp/claude-0/s/793216429093/scratchpad; NAME=$1; N=$2; shift 2
F=/dev/shm/rt/film/tianmu; O=/dev/shm/rt/drive_$NAME
for round in $(seq 1 200); do
  $S/own/retake/rt.sh produce run $F --only "$@" --max-new-jobs $N > $O.json 2> $O.err
  open=$(python3 -c "
import json,sys
d=json.load(open('$O.json'))
wanted=set(sys.argv[1:])
rows=[r for r in d['requests'] if any(r['request_id']==w or r['request_id'].split(':',1)[0]==w or r['request_id'].rsplit('_',1)[0]==w for w in wanted)]
print(sum(r['state'] in ('running','ready','missing','blocked') and not r.get('error') for r in rows))
" "$@" 2>/dev/null || echo "?")
  echo "round $round: open $open  $(python3 -c "import json; d=json.load(open('$O.json')); print(d['summary'], d['spent'])" 2>/dev/null)" >> $O.log
  [ "$open" = "0" ] && break
  timeout 20 tail -f /dev/null
done
echo "DRIVE DONE $NAME" >> $O.log
