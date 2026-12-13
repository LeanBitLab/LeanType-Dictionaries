#!/bin/sh
# Drafts correction rules and spelling conventions per language with a web-searching worker.
# Resumable: a language with a draft is skipped. Drafts are NOT used by add_rules.py until reviewed.
cd "$(dirname "$0")/.." || exit 1
out=additions/rules/drafts; mkdir -p $out
total=$(wc -l < languages.tsv); n=0; fails=0
while IFS="$(printf '\t')" read -r code name _; do
    n=$((n + 1))
    case $code in en|en_GB|fr|pt|pt_BR) echo "PROGRESS rules $n/$total $code done before"; continue ;; esac
    if [ -s $out/$code.txt ]; then echo "PROGRESS rules $n/$total $code kept"; continue; fi
    if timeout 420 worker hydrogen-low "Use web search. Language: $name (code $code). Part 1: up to 8 comment lines starting with # describing the spelling rules a phone keyboard's autocorrect must follow in this language (capitalization, apostrophes, accents and other marks, word joining, what must never be auto-changed), each ending with a source URL. Part 2: TSV lines typed<TAB>correction for always-safe corrections: the typed form is NOT a real word in $name and has exactly one intended spelling (missing apostrophe, accent, special letter or required capital). No ordinary typos. If none are safe or you are unsure, give no TSV lines. Never invent a URL; write unknown. Up to 120 rules, nothing else." < /dev/null > $out/$code.part 2>/dev/null && [ -s $out/$code.part ]; then
        mv $out/$code.part $out/$code.txt; fails=0; echo "PROGRESS rules $n/$total $code ok"
    else
        rm -f $out/$code.part; fails=$((fails + 1)); echo "PROGRESS rules $n/$total $code FAILED"
        # a quota or sign-in problem fails every call: stop, rerun later
        [ $fails -ge 5 ] && { echo "stopped after 5 failures in a row"; exit 1; }
    fi
done < languages.tsv
