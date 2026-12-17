#!/bin/bash
# The local work of the full films, one step at a time: speaking shots for each model and voice, and the voice check again
S=/tmp/claude-0/s/793216429093/scratchpad; C=$S/own/compare
$C/speaking.sh gpt26 qwen && $C/speaking.sh gpt26 gemini || exit 1
$C/fs.sh voicecheck films/tianmu > $S/compare/fullsound/voicecheck2.log 2>&1 && echo "voice check done" || exit 1
$C/speaking.sh nb3 qwen && $C/speaking.sh nb3 gemini || exit 1
echo "LOCAL CHAIN DONE"
