#!/bin/bash
# The full film for one image model: two pictures (the speaking shots acted to the Qwen voice, then to the Gemini voice),
# each with its three scores muxed in: 1080p, x264 CRF 23 straight from the clips (one encode; about the size the second
# version went out at, 380 MiB, without its second encode).
# The two pictures share their rendered 30 s parts: only the parts holding P07, P08 and F05 are rendered again.
# usage: render_full.sh <gpt26|nb3>   -> compare/full/deliver/Tianmu_<model>_<voice>_<score>.mp4
set -e
S=/tmp/claude-0/s/793216429093/scratchpad; M=$1
W=$S/compare/full/$M/tianmu; FILM=$S/compare/films_full/$M/tianmu; A=$S/compare/fullsound/tianmu
D=$S/compare/full/deliver; mkdir -p $D $W/mix $W/out
case $M in gpt26) ML="GPT-Image-2.6" ;; nb3) ML="Nano-Banana-3" ;; *) echo "model?"; exit 1 ;; esac
for V in qwen gemini; do for SC in acestep lyria3pro lyria35; do
  [ -f $A/mixes/${V}_$SC/mix.flac ] || { echo "no mix ${V}_$SC: run mix_full.sh first"; exit 1; }; done; done
cp $S/compare/full/timeline_bothvoices.json $W/timeline.tmp && mv $W/timeline.tmp $W/timeline.json
cd $S/own/compare
for V in qwen gemini; do
  case $V in qwen) VL="Qwen3-TTS" ;; gemini) VL="Gemini-3.8-Flash-TTS" ;; esac
  for s in P07 P08 F05; do cp -a $W/clips_$V/$s.mp4 $W/clips/$s.mp4; touch $W/clips/$s.mp4; done
  ffmpeg -y -loglevel error -i $A/mixes/${V}_acestep/mix.flac -c:a pcm_s24le $W/mix/mix.wav
  t=$(date +%s)
  ./st.sh full_$M edit $FILM --name tianmu_full --crf 23
  echo "picture $M $V: $(( $(date +%s) - t )) s, $(du -m $W/out/tianmu_full.mp4 | cut -f1) MB"
  for SC in acestep lyria3pro lyria35; do
    case $SC in acestep) SL="ACE-Step-1.5-XL-Turbo" ;; lyria3pro) SL="Lyria-3-Pro" ;; lyria35) SL="Lyria-3.5" ;; esac
    F=$D/Tianmu_${ML}_Omni-1.2-Flash_${VL}_${SL}.mp4
    ffmpeg -y -loglevel error -i $W/out/tianmu_full.mp4 -i $A/mixes/${V}_$SC/mix.flac -map 0:v -map 1:a \
      -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart -map_metadata 0 \
      -metadata "comment=Key frames ${ML}; animation Gemini Omni 1.2 Flash; voice ${VL}; score ${SL}. Picture, narration and score are AI-generated." "$F"
    echo "$F $(du -m "$F" | cut -f1) MB"
  done
  rm -f $W/out/tianmu_full.mp4
done
echo "RENDER DONE $M"
