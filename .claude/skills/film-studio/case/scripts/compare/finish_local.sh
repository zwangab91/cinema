#!/bin/bash
# The 2.5D minute of a set (rendered by local_pass.sh with the film's sound): keep the picture, mux the baseline sound.
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; SET=$1; O=$S/compare/sets/$SET/tianmu/out
cd $S/own/compare
mv -f $O/${SET}_local.mp4 $O/${SET}_local_withfilmmix.mp4
ffmpeg -v error -y -i $O/${SET}_local_withfilmmix.mp4 -an -c:v copy $O/${SET}_local.mp4
python3 assemble.py variant $SET local
