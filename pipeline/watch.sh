#!/bin/bash
# Health check for a run_langs.py batch, every INTERVAL s (default 600). Prints only when something needs attention:
# DEAD (runner gone), FAILED (a language step), STALLED (nothing moved since the last check), FINISHED. Usage: watch.sh NAME
n=$1; R=${LDICT_DATA:-$HOME/ldict-data}; log=$R/run_$n.log; prev=; seen=0
while :; do
  if grep -q ALLDONE $log; then echo "FINISHED $n: $(grep -o 'SUMMARY.*' $log | cut -c1-200)"; exit 0; fi
  pgrep -f "run_langs[.]py $n " >/dev/null || { echo "DEAD $n: runner not running and not finished"; exit 1; }
  f=$(grep -c FAILED $log); [ $f -gt $seen ] && { echo "FAILED $n: $(grep FAILED $log | tail -n1)"; seen=$f; }
  # progress signature: run log, per-language step logs and counts, bytes read by the running pipeline processes
  sig="$(stat -c %s $log $R/*/{fetch,build1,build2,tok,wiki}.log $R/*/c4.jsonl 2>/dev/null | md5sum) $(for p in $(pgrep -f "^head |ngram_count|tokenize_xx|wiki_count|build_xx|ldict_build|dicttool|sweep[.]sh"); do awk '/^rchar/{print $2}' /proc/$p/io 2>/dev/null; ps -o cputime= -p $p; done | md5sum)"
  [ "$sig" = "$prev" ] && echo "STALLED $n: nothing moved in the last ${INTERVAL:-600} s"
  prev=$sig; t=0   # health every INTERVAL, but notice the end of the run within 30 s
  while [ $t -lt ${INTERVAL:-600} ] && ! grep -q ALLDONE $log; do sleep 30; t=$((t+30)); done
done
