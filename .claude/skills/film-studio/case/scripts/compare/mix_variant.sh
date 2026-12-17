#!/bin/bash
# One sound mix of the whole film with a chosen voice and M8 score, then its test minute -> out/audio_<name>.wav
# usage: mix_variant.sh <name> <qwen|gemini> <acestep|M8_s1|M8_s2>
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; A=$S/compare/audio/tianmu
NAME=$1; VOICE=$2; SCORE=$3
cp $A/voice/parts_$VOICE/1[567]?.wav $A/voice/parts/
if [ "$SCORE" = acestep ]; then cp $A/score/M8_acestep.wav $A/score/M8.wav; else cp $A/score/takes/$SCORE.wav $A/score/M8.wav; fi
cd $S/own/compare && ./st.sh audio mix films/tianmu
cp $A/mix/mix.json $S/compare/out/audio_$NAME.mix.json
python3 assemble.py audio $NAME $A/mix/mix.wav
