#!/bin/bash
# usage: omni_run.sh <gpt26|nb3>   the whole film's Omni clips for one model's key frames (compare/full/<model>)
S=/tmp/claude-0/s/793216429093/scratchpad; M=$1
source $S/own/compare/keys.sh
cd $S/own/compare && ./st.sh full_$M produce run films/tianmu --only $(cat $S/compare/full/omni_ids.txt) --max-new-jobs 60
