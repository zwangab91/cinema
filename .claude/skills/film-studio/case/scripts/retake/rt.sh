#!/bin/bash
# usage: rt.sh <studio module> [args...]   runs a studio module on the retake (film copy and work folder in /dev/shm/rt)
#   e.g. rt.sh produce plan /dev/shm/rt/film/tianmu --items
S=/tmp/claude-0/s/793216429093/scratchpad
source $S/own/compare/keys.sh
export CINEMA_WORK=/dev/shm/rt/work CINEMA_MODELS=$S/models
cd /home/user/cinema && exec python3 -m studio."$1" "${@:2}"
