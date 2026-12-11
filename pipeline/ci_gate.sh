#!/bin/bash
# Usage: ci_gate.sh LANG  - writes arms/LANG.status (READY, BETA or HOLD) for a built language
cd "$(dirname "$0")/.." || exit 1
python3 pipeline/coverage.py "$1" > /dev/null && python3 pipeline/quality.py > /dev/null || exit 1
awk -F'\t' -v l="$1" '$2==l{print $1}' docs/QUALITY.tsv > "arms/$1.status"
[ -s "arms/$1.status" ] || { echo "no quality result for $1" >&2; exit 1; }
awk -F'\t' -v l="$1" '$1==l && $2!="?"{print $2}' docs/COVERAGE.tsv > "arms/$1.coverage"   # the release step puts it in manifest.json
echo "$1: $(grep -P "^\w+\t$1\t" docs/QUALITY.tsv)"
[ "$(cat "arms/$1.status")" != HOLD ] || echo "::warning::$1 is below the quality bar and will not be released"
