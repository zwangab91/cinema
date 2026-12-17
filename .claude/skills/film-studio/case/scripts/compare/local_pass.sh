#!/bin/bash
# The free 2.5D pass for one frame set: depth, face acting for D03, the six clips, then the minute.
# usage: local_pass.sh <set> <film folder>
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; SET=$1; FILM=$2
cd $S/own/compare
./st.sh $SET depth $FILM --only D02 D03 D04 D05 D06 D07
./st.sh $SET face $FILM --only D03
./st.sh $SET motion $FILM --only D02 D03 D04 D05 D06 D07 --workers 3
./st.sh $SET edit $FILM --range 413.0 473.083 --name ${SET}_local
echo "pass done: $SET local"
