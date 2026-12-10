#!/usr/bin/env python3
"""Build a unigram .combined word list (input of the AOSP dicttool) from a clean valid-word list plus our corpus frequencies.
Usage: make_combined.py LANG REF.combined OUT.combined MAX_WORDS   (needs data/LANG/counts3/{vocab.tsv,../counts3.log}, data/LANG/tok/caps.tsv)
Frequency byte = engine scale (255 + 8.589*log2(share of tokens)), cased forms split by the mid-sentence capitalisation ratio; words the corpus never saw get min(list f, 20)."""
import math, os, re, sys, time
lang, ref, out, maxw = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
base = f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/data/{lang}"
# English keeps its files elsewhere: COUNTS_DIR, COUNT_LOG, CAPS_FILE and LOCALE_TAG (e.g. en_US) override the defaults
counts_dir = os.environ.get("COUNTS_DIR", f"{base}/counts3"); caps_file = os.environ.get("CAPS_FILE", f"{base}/tok/caps.tsv"); tag = os.environ.get("LOCALE_TAG", lang)
total = int(re.search(r"tokens (\d+)", open(os.environ.get("COUNT_LOG", f"{base}/counts3.log")).read()).group(1))
cnt = {}
for l in open(f"{counts_dir}/vocab.tsv", encoding="utf-8"):
    w, c = l.rstrip("\n").split("\t"); cnt[w] = int(c)
ratio = {}
for l in open(caps_file, encoding="utf-8"):
    w, n, c = l.rstrip("\n").split("\t"); n, c = int(n), int(c)
    if n >= 5: ratio[w] = c / n
words = {}
# header attributes of the source list beyond the standard ones (e.g. REQUIRES_GERMAN_UMLAUT_PROCESSING=1) are kept
extra_hdr = [a for a in open(ref, encoding="utf-8").readline().strip().split(",") if a.split("=")[0] not in ("dictionary", "locale", "description", "date", "version")]
for l in open(ref, encoding="utf-8"):
    m = re.match(r"\s*word=([^,]+),\s*f=(\d+)(.*)", l)
    if m: words[m.group(1)] = (int(m.group(2)), m.group(3).strip())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from english import removals
from words import lower, lower_twins
twins = lower_twins(words, caps_file, lang)
for w, lw in twins: words[lw] = words[w]   # added before the filter, so English words are judged in lower case like all others
print("added lower case forms", len(twins), file=sys.stderr)
drop = removals(lang, sorted(words, key=lambda w: -words[w][0]))
for w in drop: del words[w]
open(f"{os.path.dirname(out) or '.'}/added_lower.txt", "w", encoding="utf-8").write("".join(f"{lw}\n" for _, lw in twins if lw in words))
print("removed English/web words", len(drop), file=sys.stderr)
byte = lambda p: max(1, min(254, round(255 + 8.589237 * math.log2(p))))
from collections import Counter
def hand_list(kind):   # words kept by hand in additions/ and removals/, one per line, # for comments
    ps = [f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/{kind}/{x}.txt" for x in dict.fromkeys((lang.split("_")[0], lang))]
    return [x.strip() for p in ps if os.path.exists(p) for x in open(p, encoding="utf-8") if x.strip() and not x.startswith("#")]
for w in hand_list("removals"): words.pop(w, None)
for w in hand_list("additions"): words.setdefault(w, (20, ""))   # after the filters, so they never drop a hand-added word
nlow = Counter(lower(w, lang) for w in words)  # forms per lowercase key: more than one means a cased twin exists
rows = []
for w, (lf, attrs) in words.items():
    lw = lower(w, lang); c = cnt.get(lw, 0)
    if c and nlow[lw] > 1:
        r = ratio.get(lw, 0.0); c = c * (1 - r) if w == lw else c * r
    f = byte(c / total) if c >= 3 else max(1, min(lf, 20))
    rows.append((f, lf, w, attrs))
rows.sort(key=lambda t: (-t[0], -t[1]))
rows = rows[:maxw]
with open(out, "w", encoding="utf-8") as o:
    o.write(f"dictionary=main:{tag.lower()},locale={tag},description=LeanType wordlist for {lang},date={int(time.time())},version=1" + "".join("," + a for a in extra_hdr) + "\n")
    for f, lf, w, attrs in rows: o.write(f" word={w},f={f}" + (("," + attrs.lstrip(",")) if attrs else "") + "\n")
fs = [r[0] for r in rows]
print("words", len(rows), "f range", min(fs), max(fs), "seen in corpus", sum(1 for r in rows if r[0] > 20))
print([ (r[2], r[0]) for r in rows[:4]], [(r[2], r[0]) for r in rows[-3:]])
