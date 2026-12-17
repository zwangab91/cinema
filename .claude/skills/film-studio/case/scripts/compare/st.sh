#!/bin/bash
# usage: st.sh <set> <studio module> [args...]   e.g. st.sh nb3 produce plan films/tianmu --items
S=/tmp/claude-0/s/793216429093/scratchpad
SET=$1; MOD=$2; shift 2
case "$SET" in audio) W=$S/compare/audio ;; full_*) W=$S/compare/full/${SET#full_} ;; *) W=$S/compare/sets/$SET ;; esac
export CINEMA_WORK=$W CINEMA_MODELS=$S/models
cd /home/user/cinema && exec python3 /tmp/claude-0/s/793216429093/scratchpad/own/compare/studiox.py $MOD "$@"
