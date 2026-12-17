#!/bin/bash
# usage: fs.sh <studio module> [args...]   runs a studio module on the whole film's sound folder (compare/fullsound)
S=/tmp/claude-0/s/793216429093/scratchpad
source $S/own/compare/keys.sh
export CINEMA_WORK=$S/compare/fullsound CINEMA_MODELS=$S/models
cd /home/user/cinema && exec python3 $S/own/compare/studiox.py "$@"
