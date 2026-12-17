#!/bin/bash
# Run studio.produce for a set until its chosen requests are settled: asks after queued jobs, starts new ones.
# usage: drive.sh <set> <max new jobs per round> <film> <only...>
S=/tmp/claude-0/s/793216429093/scratchpad
SET=$1; N=$2; FILM=$3; shift 3
cd $S/own/compare && source keys.sh
for round in $(seq 1 120); do
  ./st.sh $SET produce run $FILM --only "$@" --max-new-jobs $N > $S/compare/drive_$SET.json 2> $S/compare/drive_$SET.err
  open=$(python3 -c "
import json,sys
d=json.load(open('$S/compare/drive_$SET.json'))
wanted=set(sys.argv[1:])
rows=[r for r in d['requests'] if any(r['request_id']==w or r['request_id'].split(':',1)[0]==w or r['request_id'].rsplit('_',1)[0]==w for w in wanted)]
print(sum(r['state'] in ('running','ready','missing','blocked') and not r.get('error') for r in rows))
" "$@")
  echo "round $round: open $open  $(python3 -c "import json; d=json.load(open('$S/compare/drive_$SET.json')); print(d['summary'], d['spent'])")"
  [ "$open" = "0" ] && break
  timeout 20 tail -f /dev/null
done
python3 show.py < $S/compare/drive_$SET.json | grep -v "blocked\|lost" | cut -c1-300
cat $S/compare/drive_$SET.err
