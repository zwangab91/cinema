#!/bin/bash
# The whole film's six soundtracks: 2 voices x 3 scores, each through the film's own mixer (-16 LUFS), on the delivered cut.
# usage: mix_full.sh   -> compare/fullsound/tianmu/mixes/<voice>_<score>/{mix.flac,mix.json}
# (the stems are not kept: 0.5 GB a mix; mix.flac is the 24-bit 48 kHz mix.wav, losslessly packed)
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; A=$S/compare/fullsound/tianmu
[ -d $A/voice_gemini/parts ] || { echo "keep the Gemini parts first (voice_gemini/)"; exit 1; }
for V in qwen gemini; do
  rm -rf $A/voice/parts && cp -a $A/voice_$V/parts $A/voice/parts && cp -a $A/voice_$V/voice.json $A/voice/voice.json
  for SC in acestep lyria3pro lyria35; do
    cp -a $A/score_$SC/M*.wav $A/score/
    $S/own/compare/fs.sh mix films/tianmu 2>&1 | tail -1
    mkdir -p $A/mixes/${V}_$SC
    ffmpeg -y -loglevel error -i $A/mix/mix.wav -c:a flac -sample_fmt s32 $A/mixes/${V}_$SC/mix.flac
    cp -a $A/mix/mix.json $A/mixes/${V}_$SC/
    echo "mixed ${V}_$SC"
  done
done
rm -f $A/mix/{vo,music,amb,sfx}.wav
# leave the Gemini voice in voice/ (as voicecheck left it)
echo "MIXES DONE"
