#!/bin/bash
# The three shots someone speaks in (P07, P08, F05), animated by the studio's 2.5D steps with the face acting to one voice.
# usage: speaking.sh <gpt26|nb3> <qwen|gemini>   -> compare/full/<model>/tianmu/clips_<voice>/{P07,P08,F05}.mp4
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; M=$1; V=$2
W=$S/compare/full/$M/tianmu; FILM=$S/compare/films_full/$M/tianmu
case $V in qwen) SRC=$S/work/tianmu/voice/parts ;; gemini) SRC=$S/compare/fullsound/tianmu/voice/parts ;; esac
for p in friend libai_intro 22b; do cp -a $SRC/$p.wav $W/voice/parts/$p.wav; done
cd $S/own/compare
./st.sh full_$M face $FILM --only P08 F05
./st.sh full_$M motion $FILM --only P07 P08 F05 --workers 2 --force
mkdir -p $W/clips_$V $W/face_$V
cp -a $W/clips/P07.mp4 $W/clips/P08.mp4 $W/clips/F05.mp4 $W/clips_$V/
cp -a $W/face/P08.json $W/face/F05.json $W/face_$V/ 2>/dev/null || true
echo "speaking shots done: $M $V"
