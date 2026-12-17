#!/bin/bash
# Render one paid pass's minute (same cut), keep the picture only, then mux the baseline sound into out/<set>_<anim>.mp4
# usage: render_minute.sh <set> <anim> <film>
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; SET=$1; A=$2; FILM=$3
cd $S/own/compare
./st.sh ${SET}_${A} edit $FILM --range 413.0 473.083 --name ${SET}_${A} 2>&1 | tail -2
O=$S/compare/sets/${SET}_${A}/tianmu/out
mv -f $O/${SET}_${A}.mp4 $O/${SET}_${A}_withfilmmix.mp4
ffmpeg -v error -y -i $O/${SET}_${A}_withfilmmix.mp4 -an -c:v copy $O/${SET}_${A}.mp4
python3 assemble.py variant $SET $A
