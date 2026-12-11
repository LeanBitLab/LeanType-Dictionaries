#!/bin/bash
# Emoji dictionaries for every language with a word list: ours, plus the keyboard's dictionary list (APP_LIST).
# Usage: pipeline/emoji_all.sh APP_LIST.csv  -> dist/emoji/emoji_<lang>.dict, one at a time
set -u
cd "$(dirname "$0")/.." || exit 1
out=dist/emoji; tmp=${LDICT_DATA:-$HOME/ldict-data}/emoji/lists; mkdir -p $out $tmp
list=$1
langs=$( { cut -f1 languages.tsv | grep -v '^#'; awk -F, '$1=="main"{print $2}' "$list"; } | sort -u )
n=0; total=$(wc -w <<< "$langs"); : > $out/missing.txt
for l in $langs; do
  n=$((n+1)); echo "PROGRESS emoji $n/$total"
  words=arms/${l}_mainfull/ours.combined
  [ -s $words ] || words=arms/${l%_*}_mainfull/ours.combined  # a region without its own list
  if [ ! -s $words ]; then
    # the very common words are at the start of a word list, 100 kB is plenty
    path=$(awk -F, -v l="$l" '$1=="main" && $2==l {print $4; exit}' "$list" | sed 's/^dictionaries/wordlists/; s/\.dict$/.combined/')
    words=$tmp/$l.combined
    [ -s $words ] || curl -sfL --max-time 60 -r 0-100000 "https://codeberg.org/Helium314/aosp-dictionaries/raw/branch/main/$path" | head -n -1 > $words
    [ -s $words ] || echo "$l: no word list, common words not skipped" >> $out/missing.txt
  fi
  python3 -I pipeline/emoji_words.py $l $words $out/$l.combined; rc=$?
  if [ $rc = 3 ]; then echo "$l: no CLDR emoji names" >> $out/missing.txt; continue; fi
  [ $rc = 0 ] || { echo "$l: FAILED" >> $out/missing.txt; continue; }
  java -Xmx1g -jar tools/dicttool_aosp.jar makedict -s $out/$l.combined -d $out/emoji_$l.dict -2 >/dev/null 2>&1
  [ -s $out/emoji_$l.dict ] || echo "$l: FAILED to compile" >> $out/missing.txt
  rm -f $out/$l.combined
done
echo "built $(ls $out/*.dict | wc -l) of $total"; cat $out/missing.txt
