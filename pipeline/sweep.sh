#!/bin/bash
# usage: sweep.sh NAME MAXORDER BUDGET VOCAB [LIFT] [TAIL]  -> builds arms/NAME and prints dev/oasst top-3
cd "$(dirname "$0")/.."
python3 pipeline/${BUILDER:-build_xx.py} ${COUNTS:-data/en/counts} arms/$1 $2 $3 $4 ${5:-1.5} ${6:-0.05} > arms/$1.log 2>&1 || { echo "$1 build failed"; tail -2 arms/$1.log; exit 1; }
d=$(host/build/ldict_build eval arms/$1/main_${LANG_CODE:-en}/main_${LANG_CODE:-en} ${CTX_DEV:-data/en/ctx_dev.tsv} | grep '^all' | cut -d' ' -f3,4)
o=$(host/build/ldict_build eval arms/$1/main_${LANG_CODE:-en}/main_${LANG_CODE:-en} ${CTX_OASST:-data/en/ctx_oasst.tsv} | grep '^all' | cut -d' ' -f3,4)
echo "$1 order=$2 budget=$3 vocab=$4 lift=${5:-1.5} tail=${6:-0.05} | dev $d | oasst $o | $(python3 -c "import json;print(json.load(open('arms/$1/stats.json'))['entries'])")"
