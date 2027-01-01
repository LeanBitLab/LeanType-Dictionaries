#!/usr/bin/env python3
"""Build a word list without a third-party list: words seen both in C4 (>=5) and in Wikipedia (>=3), one script only,
minus leaked English and accent-less typos (Latin script and Kyrgyz); a word only the extra source confirms must also be more common than in English; words in the offensive file get possibly_offensive=true.
Usage: own_list.py LANG OUT.combined [OFFENSIVE.txt]
       own_list.py LANG LIST.combined --fill   (gap fill: append to an existing list the frequent words it lacks, stricter rules)"""
import collections, math, os, re, sys, time, unicodedata
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower; from english import native_use
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); l, out = sys.argv[1], sys.argv[2]
def load(p): return {w: int(n) for w, n in (x.rstrip("\n").split("\t") for x in open(p, encoding="utf-8"))}
c4, wiki = load(f"{D}/data/{l}/counts3/vocab.tsv"), load(f"{D}/data/{l}/wiki/vocab.tsv")
seen = collections.Counter(wiki)   # usap inside mag-usap is evidence that usap is a word, though not of how often it is used alone
for w, n in wiki.items():
    if "-" in w: seen.update({p: n for p in w.split("-")})
extra = load(f"{D}/data/{l}/extra/vocab.tsv") if os.path.exists(f"{D}/data/{l}/extra/vocab.tsv") else {}   # second source, see extra_sources.tsv
fill = "--fill" in sys.argv
if fill: sys.argv.remove("--fill")
bad = {x.strip().lower() for x in open(sys.argv[3], encoding="utf-8")} if len(sys.argv) > 3 and os.path.exists(sys.argv[3]) else set()
# the script comes from Wikipedia: the C4 text of some languages is mostly foreign spam (Marathi: about 90% Chinese and Thai)
chars = collections.Counter()
for w, n in wiki.items():
    for ch in w: chars[ch] += n
tot = sum(wiki.values())
script = lambda ch: unicodedata.name(ch, "?").split()[0]
scripts = collections.Counter()
for ch, n in chars.items():
    if unicodedata.category(ch)[0] == "L": scripts[script(ch)] += n
main = scripts.most_common(1)[0][0]
joiners = set("'-\u200c\u200d") | ({"\u00b7"} if main == "LATIN" else set()) | ({'"'} if main == "HEBREW" else set())
# the floor drops stray letters; Korean has over two thousand syllable blocks, and everyday ones are rare in an encyclopedia
floor = 1e-6 if main == "HANGUL" else 1e-4
alpha = joiners | {c for c, n in chars.items() if n / tot >= floor and (unicodedata.category(c)[0] == "M" or (unicodedata.category(c)[0] == "L" and script(c) == main))}
en, keep = {}, set()   # keep: words of human-written sentences, never taken for leaked English (bs, sk: to)
if main == "LATIN" and l != "en":
    for x in open(f"{D}/arms/en_mainfull/ours.combined", encoding="utf-8"):
        m = re.match(r"\s*word=([^,]+),\s*f=(\d+)", x)
        if m: en[m.group(1).lower()] = 2 ** ((int(m.group(2)) - 255) / 8.589237)
    keep = native_use(l.split("_")[0])[0]
PLAIN = str.maketrans("łøđүөңқғҳ", "lodуонкгх")   # letters often typed as the plain one, which NFD does not split
def plain(w): return "".join(c for c in unicodedata.normalize("NFD", w.translate(PLAIN)) if unicodedata.category(c) != "Mn")
best = collections.Counter()
if main == "LATIN" or l == "ky":
    for w, n in wiki.items():
        k = plain(w)
        if k != w: best[k] = max(best[k], n)
# gap fill adds to a curated list, so it asks for more evidence; single letters are mostly initials unless very frequent (sk a, v, s; ne र)
# tot is still the Wikipedia total: with the C4 one the English check let about 1,000 English words into Bosnian (data, system, School)
min_c4, min_wiki, en_ratio = (max(10, 3e-6 * tot), 20, 5) if fill else (5, 3, 20)
words = {w: n for w, n in c4.items() if n >= min_c4 and (seen[w] >= min_wiki or (not fill and extra.get(w, 0) >= 3)) and len(w) <= 30 and set(w) <= alpha
         and (w in keep or not en.get(w, 0) > (en_ratio if seen[w] >= min_wiki else 1) * n / tot) and not (best[w] and best[w] >= 20 * wiki.get(w, 0)) and not (fill and len(w) == 1 and n < 1e-3 * tot)}
# cased languages: capitalise words that are nearly always capitalised mid-sentence (names, German nouns)
caps_file = f"{D}/data/{l}/tok/caps.tsv"
upper = {w for w, n, c in (x.rstrip("\n").split("\t") for x in open(caps_file, encoding="utf-8")) if int(n) >= 5 and int(c) >= 0.8 * int(n)} if os.path.exists(caps_file) else set()
byte = lambda p: max(1, min(254, round(255 + 8.589237 * math.log2(p))))
if fill:
    have = {lower(m.group(1), l) for m in (re.match(r"\s*word=([^,]+),", x) for x in open(out, encoding="utf-8")) if m}
    # names, and words English uses at least as often, are the curated list's job: web text brings them in by the thousand
    add = sorted(((w, n) for w, n in words.items() if w not in have and w not in upper and not (len(w) > 1 and w not in keep and en.get(w, 0) > n / tot)), key=lambda t: -t[1])
    with open(out, "a", encoding="utf-8") as o:
        o.writelines(f" word={w},f={byte(n / tot)}\n" for w, n in add)
    print(f"gap fill {l}: added {len(add)} words to {len(have)}; most frequent:", " ".join(w for w, _ in add[:15])); sys.exit()
with open(out + ".part", "w", encoding="utf-8") as o:
    o.write(f"dictionary=main:{l},locale={l},description=LeanType own wordlist {l},date={int(time.time())},version=1\n")
    for w, n in sorted(words.items(), key=lambda t: -t[1]):
        o.write(f" word={w[0].upper() + w[1:] if w in upper else w},f={byte(n / tot)}" + (",possibly_offensive=true" if w in bad else "") + "\n")
os.replace(out + ".part", out)
print(f"own list {l}: words {len(words)} script {main} offensive {sum(w in bad for w in words)} (offensive file entries {len(bad)})")
