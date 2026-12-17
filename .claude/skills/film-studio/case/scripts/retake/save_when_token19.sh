#!/bin/bash
# Round 7: wait for a working storage token, then save film version 19 (work folder, --keep-renders) and review record
# version 4, and verify both with --download. Log: /dev/shm/rt/fs/r7_fix/logs/save19.log
S=/tmp/claude-0/s/793216429093/scratchpad; LOG=/dev/shm/rt/fs/r7_fix/logs/save19.log; SAVER=$S/own/retake/retake_saves19.py
source $S/own/compare/keys.sh; export CINEMA_MODELS=$S/models; cd /tmp
probe() { python3 -c "
import sys; sys.path.insert(0,'/home/user/cinema')
from studio import store as S
print(S.open_store().latest_number('experiments','tianmu_full_gpt-image-2.6'))" 2>/dev/null; }
for i in $(seq 1 ${TRIES:-225}); do
  n=$(probe) && { echo "$(date -u +%H:%M:%S) token works (latest film version $n)" >> $LOG; break; }
  [ $((i % 20)) = 1 ] && echo "$(date -u +%H:%M:%S) waiting for a storage token" >> $LOG
  sleep 30
done
probe >/dev/null || { echo "$(date -u +%H:%M:%S) gave up waiting" >> $LOG; exit 3; }
python3 $S/own/retake/session_log.py /dev/shm/rt/review_save4/session >> $LOG 2>&1
if grep -rqE "ya29\.[A-Za-z0-9_-]{20}|AIza[0-9A-Za-z_-]{30}|sk-[A-Za-z0-9]{20}|BEGIN [A-Z ]*PRIVATE KEY|[A-Za-z0-9._%+-]+@gmail\.com" /dev/shm/rt/review_save4/session; then
  echo "STOP: the session record holds a key or an address" >> $LOG; exit 5; fi
python3 $SAVER real >> $LOG 2>&1; rc=$?; echo "$(date -u +%H:%M:%S) save rc=$rc" >> $LOG
[ $rc = 0 ] && { python3 $SAVER verify >> $LOG 2>&1; echo "$(date -u +%H:%M:%S) verify rc=$?" >> $LOG; }
