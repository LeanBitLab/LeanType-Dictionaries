#!/bin/bash
# Build everything for one language: compact main dictionary + overlay tiers + replay lists.
# Usage: build_lang.sh fetch LANG TATOEBA3     (network only, safe to run for several languages in parallel)
#        build_lang.sh count LANG              (the part of build that depends only on the text sources; build does it when it is missing)
#        build_lang.sh build LANG              (CPU: tokenize, count, main dictionary, overlays; run one at a time, 7.5 GB RAM)
#        build_lang.sh redo LANG               (delete what a build made, so the next fetch/build starts over; use after a pipeline fix)
# REF=own-<wikipedia code> builds our own word list from C4 + Wikipedia (languages without a licensed list), e.g. REF=own-he fetch iw heb
#        build_lang.sh refilter LANG           (drop only what depends on the word list, keep corpus counts; then fetch/build again)
# REF=gaps-<wikipedia code> takes the normal list and adds the frequent words it lacks (found in both C4 and Wikipedia)
# Steps whose output exists are skipped. Timings per step go to data/LANG/timings.tsv (read them before optimising the next language).
set -e
mode=$1; l=$2; t3=$3
base=${l%_*}; tld=; export LDICT_LANG=$base   # lower-casing rules (Turkish i)
# C4 has no web text for these: their Wikipedia articles are the corpus
case $base in ak|bem|bs|ckb|cv|dag|dru|ee|gaa|hr|kab|ki|lg|ln|mhr|mns|mwl|nn|pms|sc|tok|xdq) wikionly=1;; *) wikionly=;; esac
# small ones also take FineWeb2 text; xdq (Kaitag) only has its neighbour Dargwa there
case $base in ak) fw="twi_Latn fat_Latn";; xdq) fw=dar_Cyrl;; mns) fw=mns_Cyrl;; bem|dag|dru|gaa) fw=${base}_Latn;; ee) fw=ewe_Latn;; ki) fw=kik_Latn;; lg) fw=lug_Latn;; ln) fw=lin_Latn;; cv) fw=chv_Cyrl;; mhr) fw=mhr_Cyrl;; sc) fw=srd_Latn;; *) fw=;; esac
case $base in ak|bem|dru|gaa|mns|xdq) nowiki=1;; *) nowiki=;; esac
[ "$l" != en ] || export LOCALE_TAG=en_US REF=${REF:-main_en_US__experimental}
# dialects (en_GB, pt_BR): the base word list with its spellings swapped (dialect.py), corpus limited to the country's domain
if [ "$l" != "$base" ]; then
  tld=${l#*_}; tld=${tld,,}; [ $tld != gb ] || tld=uk; export LOCALE_TAG=$l
  case $base in en) REF=${REF:-main_en_US__experimental};; pt) REF=${REF:-main_pt_PT__experimental};; esac
fi
D=$(cd "$(dirname "$0")/.." && pwd); R=${LDICT_DATA:-$HOME/ldict-data}; export LDICT_DATA=$R; B=https://codeberg.org/Helium314/aosp-dictionaries/raw/branch/main/wordlists
cd $D; mkdir -p $R/$l $R/ref data arms eval; [ -e data/$l ] || ln -s $R/$l data/$l
d=data/$l
step() { echo "PROGRESS $l $1"; STEP=$1; T0=$(date +%s); }
done_step() { echo -e "$STEP\t$(( $(date +%s) - T0 ))" >> $d/timings.tsv; }

c4_file() {  # $1 = shard number, $2 = shard count (5 digits); English C4 is outside the multilingual set
  if [ $base = en ]; then printf 'en/c4-train.%05d-of-%s.json.gz' $1 $2; else local c=$base; case $c in nb) c=no;; tl) c=fil;; esac  # C4's own codes
  printf 'multilingual/c4-%s.tfrecord-%05d-of-%s.json.gz' $c $1 $2; fi
}
of_country() { if [ -n "$tld" ]; then grep --line-buffered -E "\"url\": ?\"https?://[^/\"]+\.$tld[/:\"]"; else cat; fi; }
fetch_c4() {  # shard count differs per language: probe the candidates once and cache it; small languages need several shards for 150k docs
  [ -s $d/tok/caps.tsv ] && return 0
  if [ -n "$wikionly" ]; then [ -s $d/c4.jsonl ] && return 0
    rm -rf $d/wiki; : > $d/c4.jsonl
    [ -n "$nowiki" ] || fetch_wiki $base || return 1
    [ -z "$fw" ] || python3 -I pipeline/fineweb_fetch.py $d/c4.jsonl $d/wiki/vocab.tsv $fw || { rm -f $d/c4.jsonl; return 1; }
    return; fi
  [ "$(wc -l < $d/c4.jsonl 2>/dev/null || echo 0)" -ge 150000 ] && return 0
  n=$(cat $d/shards 2>/dev/null || true)
  if [ -z "$n" ]; then for c in 00001 00002 00004 00008 00016 00032 00064 00128 00256 00512 01024 02048 04096 08192; do
    code=$(curl -s -m 30 -o /dev/null -w "%{http_code}" -r 0-10 "https://huggingface.co/datasets/allenai/c4/resolve/main/$(c4_file 0 $c)"); if [ "$code" = 302 ] || [ "$code" = 206 ]; then n=$c; break; fi; done; echo $n > $d/shards; fi
  [ -n "$n" ] || { echo "no C4 shard for $l" >&2; return 1; }
  # jq keeps the text alone, as plain UTF-8: the raw \uXXXX escapes made non-Latin pages hit the byte cap at 60-100k documents
  : > $d/c4.jsonl; i=0
  CAP=1200000000   # bytes: Cyrillic/Arabic crawls reach 2.4 GB for 150k documents and fill the disk
  while [ "$(wc -l < $d/c4.jsonl)" -lt 150000 ] && [ "$(stat -c %s $d/c4.jsonl)" -lt $CAP ] && [ $i -lt 40 ]; do
    need=$(( 150000 - $(wc -l < $d/c4.jsonl) )); room=$(( CAP - $(stat -c %s $d/c4.jsonl) ))
    curl -sL --fail --retry 3 "https://huggingface.co/datasets/allenai/c4/resolve/main/$(c4_file $i $n)" | gunzip -c 2>/dev/null | of_country | jq -c '{text}' | head -n $need | head -c $room >> $d/c4.jsonl || true
    i=$((i+1)); done
  [ "$(tail -c1 $d/c4.jsonl | wc -l)" = 1 ] || sed -i '$d' $d/c4.jsonl   # drop a line cut by the byte cap
}
grab_part() {  # $1 = URL, $2 = first byte, $3 = length; the bytes on stdout, only when all of them arrived
  curl -sL --fail --retry 3 --retry-all-errors -m 900 -r $2-$(($2 + $3 - 1)) -o $d/extra/part $1 && [ "$(stat -c %s $d/extra/part)" = $3 ] || { echo "incomplete download: $1 from byte $2" >&2; touch $d/extra/failed; return 1; }
  cat $d/extra/part 2>/dev/null || true   # the reader may stop early, at its own limit
}
extra_text() {  # $1 = URL; plain text as a sample, .jsonl.gz (a document per line in "text") from its start
  local size k len; size=$(curl -sIL --retry 3 -m 60 $1 | grep -i '^content-length' | tail -1 | tr -dc 0-9)
  [ "${size:-0}" -gt 1000000 ] || { echo "no size for $1" >&2; touch $d/extra/failed; return 1; }
  # 300 MB unpack to 0.8 to 1.1 GB of text; the cut end of a longer file is expected
  case $1 in *.jsonl.gz) grab_part $1 0 $((size < 300000000 ? size : 300000000)) | gunzip -c 2>/dev/null | head -c 1000000000 | sed '$d' | jq -r '.text | gsub("\\\\n"; "\n")'; return 0;; esac
  # a file under 480 MB is read once: overlapping slices would count the same sentence several times
  len=$((size / 16 < 30000000 ? size / 16 : 30000000))
  for k in $(seq 0 15); do grab_part $1 $((size / 16 * k)) $len | sed 1d; done
}
fetch_extra() {  # a second text source for languages listed in pipeline/extra_sources.tsv: 16 slices of 30 MB across the file, counts into data/LANG/extra/vocab.tsv
  [ -s $d/extra/vocab.tsv ] && return 0
  local u us; us=$(awk -F'\t' -v l=$l '$1==l{print $2}' pipeline/extra_sources.tsv); [ -n "$us" ] || return 0
  mkdir -p $d/extra; rm -f $d/extra/failed
  for u in $us; do extra_text $u; done | python3 -I pipeline/extra_count.py $d/extra/vocab.tsv > $d/extra.log 2>&1
  rm -f $d/extra/part; [ ! -e $d/extra/failed ] || { rm -f $d/extra/vocab.tsv; return 1; }
  [ "$(wc -l < $d/extra/vocab.tsv)" -gt 1000 ] || { echo "extra source for $l is empty, see $d/extra.log" >&2; rm -f $d/extra/vocab.tsv; return 1; }
}
fetch_wiki() {  # $1 = wikipedia code; word counts into data/LANG/wiki/vocab.tsv
  [ -s $d/wiki/vocab.tsv ] && return 0
  mkdir -p $d/wiki
  # the Swedish Wikimedia mirror was 20x faster than dumps.wikimedia.org (3.1 vs 0.13 MB/s, 2026-12-10); newest finished dump there, else the main site
  M=https://mirror.accum.se/mirror/wikimedia.org/dumps; url=https://dumps.wikimedia.org/${1}wiki/latest/${1}wiki-latest-pages-articles.xml.bz2
  for day in $(curl -s -m 30 $M/${1}wiki/ | grep -oE 'href="20[0-9]{6}/"' | grep -oE '20[0-9]{6}' | sort -r); do
    u=$M/${1}wiki/$day/${1}wiki-$day-pages-articles.xml.bz2
    [ "$(curl -s -m 30 -o /dev/null -w '%{http_code}' -I $u)" = 200 ] && { url=$u; break; }
  done
  echo "wikipedia source: $url" >&2
  curl -sL -m 900 $url | bunzip2 -c 2>/dev/null | head -c 1500000000 | python3 -I pipeline/wiki_count.py $d/wiki/vocab.tsv ${wikionly:+$d/c4.jsonl} > $d/wiki.log 2>&1
  [ "$(wc -l < $d/wiki/vocab.tsv)" -gt 1000 ] || { echo "Wikipedia count for $l is empty, see $d/wiki.log" >&2; rm -f $d/wiki/vocab.tsv; return 1; }
}
CB_RETRY="--retry 5 --retry-all-errors --retry-delay 15"   # Codeberg drops connections (curl error 92), which --retry alone does not retry; not for pipes
fetch_optional() {  # $1 = URL, $2 = file: empty if the server says 404; any other failure is a failure, not a missing file
  local code; code=$(curl -sL $CB_RETRY -m 200 -o $2.part -w '%{http_code}' $1) || code=0
  case $code in 200) mv $2.part $2;; 404) rm -f $2.part; : > $2;; *) rm -f $2.part $2; echo "download failed: $1" >&2; return 1;; esac
}
fetch_ref() {  # prefer the experimental list when its source file states CC BY 4.0, else the standard one (REF overrides, e.g. main_pt_PT__experimental); stop if none does
  [ -s $R/ref/$l.name ] && return 0
  rm -f $R/ref/$l.gaps
  case $REF in gaps-*) fetch_wiki ${REF#gaps-} || return 1; echo ${REF#gaps-} > $R/ref/$l.gaps; REF=;;
  own-*)
    fetch_wiki ${REF#own-} || return 1; fetch_extra || return 1
    # optional list of vulgar words (CC BY 4.0), marked possibly_offensive in the dictionary
    fetch_optional https://raw.githubusercontent.com/LDNOOBW/List-of-Dirty-Naughty-Obscene-and-Otherwise-Bad-Words/master/$l $R/ref/$l.offensive || return 1
    [ -s $R/ref/$l.offensive ] || { rm -f $R/ref/$l.offensive; echo "no offensive-word list for $l" >&2; }
    rm -f $R/ref/$l.combined; echo $REF > $R/ref/$l.name; return 0;;
  esac
  for v in ${REF:-main_${l}__experimental main_$l}; do
    # 404 means there is no such list; any other failure must stop, or an outage would silently pick the older list
    src=$(curl -sL $CB_RETRY -m 60 -w '\nHTTP %{http_code}' $B/$v.source) || src=
    case $src in *"HTTP 200"|*"HTTP 404") ;; *) echo "cannot read $v.source" >&2; return 1;; esac
    if grep -q "CC BY 4.0\|by/4.0" <<< "$src"; then
      curl -sfL $CB_RETRY -m 280 $B/$v.combined -o $R/ref/$l.combined.part && mv $R/ref/$l.combined.part $R/ref/$l.combined && echo $v > $R/ref/$l.name && return 0
      echo "download failed: $v.combined" >&2; return 1
    fi
  done; echo "word list for $l failed: no CC BY 4.0 statement, or the download failed (disk full? $(df -h /home | tail -1 | awk '{print $4}') free)" >&2; return 1
}
fetch_tat() {  # Tatoeba is optional: without it the corpus test text and no real-word list are used
  [ -e $d/$t3.tsv ] && return 0
  fetch_optional "https://downloads.tatoeba.org/exports/per_language/$t3/${t3}_sentences.tsv.bz2" $d/$t3.bz2 || return 1
  [ -s $d/$t3.bz2 ] || echo "no tatoeba for $l: empty file, corpus test text will be used" >&2
  bunzip2 -c < $d/$t3.bz2 > $d/$t3.tsv.part 2>/dev/null || [ ! -s $d/$t3.bz2 ] || return 1
  mv $d/$t3.tsv.part $d/$t3.tsv; rm -f $d/$t3.bz2
}

if [ $mode = redo ]; then
  rm -rf $d/tok $d/counts3 $d/wiki $d/real_tatoeba.txt $d/tatoeba.txt $d/ctx_* $d/ours_dump.tsv $d/timings.tsv arms/${l}_mainfull arms/${l}35 arms/${l}60 arms/${l}35.* arms/${l}60.* arms/summary_$l.txt eval/$l
  rm -f $R/ref/$l.name $d/dialect.done; echo "cleared $l"; exit 0
fi

# tools that are not in git: the AOSP dictionary compiler (pinned by hash) and our n-gram counter (compiled)
if [ $mode = build1 ] || [ $mode = build ] || [ $mode = count ]; then
  if [ ! -s tools/dicttool_aosp.jar ]; then mkdir -p tools
    curl -sfL $CB_RETRY -m 300 https://codeberg.org/Helium314/aosp-dictionaries/raw/branch/main/dicttool_aosp.jar -o tools/dicttool_aosp.jar.part
    echo "a8c5bd21f631ed0a92235d42d2fe83af5d70216172bf7e22781a9a946858237e  tools/dicttool_aosp.jar.part" | sha256sum -c --quiet && mv tools/dicttool_aosp.jar.part tools/dicttool_aosp.jar
  fi
  [ -x data/ngram_count ] || { mkdir -p data; g++ -O3 -std=c++17 -pthread pipeline/ngram_count.cpp -o data/ngram_count; }
  [ -x host/build/ldict_build ] || host/build.sh
fi

if [ $mode = refilter ]; then
  rm -rf arms/${l}_mainfull arms/${l}35 arms/${l}60 arms/${l}35.* arms/${l}60.* arms/summary_$l.txt eval/$l $d/ours_dump.tsv $d/ctx_dev_cased.tsv $d/ctx_tat_cased.tsv
  [ "$l" = "$base" ] || rm -f $R/ref/$l.name $d/dialect.done   # the list was edited in place: fetch it again
  echo "cleared word-list outputs of $l"; exit 0
fi

if [ $mode = fetch ]; then
  step fetch; [ -z "$wikionly" ] || fetch_c4 || exit 1  # before fetch_ref, both read the dump
  fetch_c4 & p1=$!; fetch_ref & p2=$!; fetch_tat & p3=$!; rc=0; wait $p1 || rc=1; wait $p2 || rc=1; wait $p3 || rc=1; done_step; [ $rc = 0 ] || { echo "FETCH FAILED $l" >&2; exit 1; }
  echo "fetched $l: c4 $(wc -l < $d/c4.jsonl 2>/dev/null) docs, ref $(cat $R/ref/$l.name 2>/dev/null), tatoeba $(wc -l < $d/$t3.tsv) sentences"; exit 0
fi

# ---- counts: everything that depends only on the text sources. CI keeps the result between builds, see counts_key.py ----
counts() {
export VALID_UNICODE=1
if [ ! -s $d/tok/caps.tsv ]; then step tokenize; python3 -I pipeline/tokenize_xx.py $d/c4.jsonl $d/tok 150000 > $d/tok.log 2>&1; done_step; fi
if [ ! -e $d/real_tatoeba.txt ]; then step tatoeba; t3=$(ls $d/*.tsv | head -1)
  if [ -s $t3 ]; then python3 -I pipeline/prep_tatoeba.py $t3 $d/tatoeba.txt $d/real_tatoeba.txt; else : > $d/real_tatoeba.txt; cp $d/tok/test.txt $d/tatoeba.txt; fi; done_step; fi
if [ ! -s $d/counts3/vocab.tsv ]; then step count; mkdir -p $d/counts3; data/ngram_count $d/tok/train.txt $d/counts3 3 3 > $d/counts3.log 2>&1; done_step; fi
rm -f $d/c4.jsonl $d/tok/train.txt $d/counts3/ng4.tsv $d/counts3/ctx4.tsv   # regenerable; order 4 is never used (overlays are trigram)
}
if [ $mode = count ]; then counts; echo "TIMINGS $l: $(awk -F'\t' '{printf "%s=%ss ", $1, $2}' $d/timings.tsv)"; rm -f $d/tok/test.txt $d/timings.tsv; exit 0; fi
# END OF COUNTS (counts_key.py reads this file up to here)

# ---- build stage 1 (single core: tokenize, count, main dictionary, contexts) ----
build1() {
export VALID_UNICODE=1
[ $l = en ] || [ -s arms/en_mainfull/ours.combined ] || { echo "build English first (en:eng): english.py compares each list with it" >&2; exit 1; }
counts
if [ -n "$tld" ] && [ ! -e $d/dialect.done ]; then step dialect; python3 -I pipeline/dialect.py $l $R/ref/$l.combined; touch $d/dialect.done; done_step; fi
case $(cat $R/ref/$l.name 2>/dev/null) in own-*)
  if [ ! -s $R/ref/$l.combined ]; then step own_list; python3 -I pipeline/own_list.py $l $R/ref/$l.combined $R/ref/$l.offensive; done_step; fi;; esac
if [ -s $R/ref/$l.gaps ] && [ ! -s arms/${l}_mainfull/main_$l.dict ]; then step gaps; python3 -I pipeline/own_list.py $l $R/ref/$l.combined --fill; done_step; fi
if [ ! -s arms/${l}_mainfull/main_$l.dict ]; then step main_dict; mkdir -p arms/${l}_mainfull
  python3 -I pipeline/make_combined.py $l $R/ref/$l.combined arms/${l}_mainfull/ours.combined 5000000 | head -1
  [ "$(wc -l < arms/${l}_mainfull/ours.combined)" -gt 1000 ] || { echo "ERROR $l: word list parsed to almost nothing" >&2; exit 1; }
  java -Xmx3g -jar tools/dicttool_aosp.jar makedict -s arms/${l}_mainfull/ours.combined -d arms/${l}_mainfull/main_$l.dict -2 >/dev/null 2>&1; done_step; fi
echo "main dict $l: $(stat -c %s arms/${l}_mainfull/main_$l.dict) bytes"
if [ ! -s arms/${l}_mainfull/emoji_$l.dict ]; then step emoji; rc=0
  python3 -I pipeline/emoji_words.py $l arms/${l}_mainfull/ours.combined arms/${l}_mainfull/emoji.combined || rc=$?
  case $rc in 0) java -Xmx1g -jar tools/dicttool_aosp.jar makedict -s arms/${l}_mainfull/emoji.combined -d arms/${l}_mainfull/emoji_$l.dict -2 >/dev/null 2>&1;;
    3) echo "no emoji names for $l";; *) exit $rc;; esac
  done_step; fi
host/build/ldict_build dump arms/${l}_mainfull/main_$l.dict > $d/ours_dump.tsv 2>/dev/null
if [ ! -s $d/ctx_dev_cased.tsv ]; then step contexts
  [ -s $d/ctx_dev.tsv ] || python3 -I pipeline/make_contexts.py $d/tok/dev.txt $d/ctx_dev.tsv 100000 1 >/dev/null 2>&1
  [ -s $d/ctx_tat.tsv ] || { [ ! -s $d/tatoeba.txt ] || python3 -I pipeline/make_contexts.py $d/tatoeba.txt $d/ctx_tat.tsv 60000 1 >/dev/null 2>&1; }
  touch $d/ctx_tat.tsv
  python3 -I pipeline/make_ctx_cased.py $d/ours_dump.tsv $d/ctx_dev.tsv $d/ctx_dev_cased.tsv; python3 -I pipeline/make_ctx_cased.py $d/ours_dump.tsv $d/ctx_tat.tsv $d/ctx_tat_cased.tsv; done_step; fi
}
# ---- build stage 2 (overlay tiers run in parallel, then replay lists) ----
build2() {
export VALID_UNICODE=1
# accented letters of the language, derived from the corpus (letters outside a-z with a share of at least 1e-4 of tokens)
eval "$(python3 -I - $d <<'PY'
import sys, unicodedata, collections
d = sys.argv[1]; tot = 0; c = collections.Counter()
for l in open(f"{d}/counts3/vocab.tsv", encoding="utf-8"):
    w, n = l.rstrip("\n").split("\t"); n = int(n); tot += n
    for ch in w:
        if unicodedata.category(ch)[0] in "LM" and not ch.isascii(): c[ch] += n
ex = "".join(ch for ch, n in c.most_common() if n / tot >= 1e-4)
print(f'EXTRA_ALPHA="{ex}"; EXTRA_VOWELS="' + "".join(ch for ch in ex if unicodedata.normalize("NFD", ch)[0] in "aeiou") + '"')
PY
)"
export LANG_CODE=$l BUILDER=build_xx.py COUNTS=$d/counts3 CAPS_FILE=$d/tok/caps.tsv MAXLEN=30 EXTRA_ALPHA EXTRA_VOWELS HB_DUMP=$D/$d/ours_dump.tsv DICT_TYPE=ngram CTX_DEV=$d/ctx_dev_cased.tsv CTX_OASST=$d/ctx_tat_cased.tsv REAL_WORDS=$d/real_tatoeba.txt
step overlays
for c in "${l}35 3500000 70000" "${l}60 6000000 90000"; do set -- $c
  [ -s arms/$1/main_$l/main_$l/main_$l.body ] || { pipeline/sweep.sh $1 3 $2 $3 | cut -c1-200 > arms/$1.result & }
done; wait
for t in 35 60; do   # a failed tier must stop the language: sweep.sh runs in the background, where set -e does not reach
  [ -s arms/$l$t/main_$l/main_$l/main_$l.body ] && grep -q "top3=" arms/$l$t.result || { echo "ERROR $l: overlay $t failed" >&2; tail -n 5 arms/$l$t.log >&2; exit 1; }
done
cat arms/${l}35.result arms/${l}60.result 2>/dev/null | tee -a arms/summary_$l.txt || true; grep -q "{'2': 0, '3': 0}" arms/${l}35.result 2>/dev/null && { echo "ERROR $l: overlay has no n-grams" >&2; exit 1; }; done_step
mkdir -p eval/$l; [ -s eval/$l/typos.tsv ] || { python3 -I pipeline/make_replay_lists.py $l $d/ours_dump.tsv eval/$l | head -1; cut -f1 eval/$l/typos.tsv > eval/$l/typos_in.txt; cat eval/$l/typos_in.txt eval/$l/rare.txt eval/$l/names.txt > eval/$l/all_in.txt; }
echo "TIMINGS $l: $(awk -F'\t' '{printf "%s=%ss ", $1, $2}' $d/timings.tsv)"; # cleanup only after the whole language succeeded, so a resume never lacks inputs; keeps counts3 (vocab, ng2, ng3, ctx2, ctx3), caps, cased contexts and ours_dump to redo overlays
rm -rf $d/c4.jsonl $d/tok/train.txt $d/tok/dev.txt $d/tok/test.txt $d/tatoeba.txt $d/*.tsv.part $d/counts3/ng4.tsv $d/counts3/ctx4.tsv; find $d -maxdepth 1 -name "*.tsv" -size +5M ! -name ours_dump.tsv ! -name "ctx_*" -delete
echo "DONE $l"
}
case $mode in build1) build1;; build2) build2;; build) build1; build2;; esac
