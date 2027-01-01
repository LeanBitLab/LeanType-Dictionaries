#!/usr/bin/env python3
"""Turn the base language's word list into a regional one (en_GB, pt_BR), in place. Usage: dialect.py LANG REF.combined
Drops spellings only the base variant's spellchecker accepts (color), adds corpus words only the regional one accepts (colour).
Frequencies come later from the regional corpus (make_combined.py), so added words get a placeholder."""
import os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from english import spelled
l, ref = sys.argv[1], sys.argv[2]; base = l.split("_")[0]
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lines = open(ref, encoding="utf-8").read().splitlines(True)
def word(line):
    m = re.match(r"\s*word=([^,]+),", line); return m.group(1) if m else None
have = {w for w in map(word, lines) if w}
vocab = {w: int(n) for w, n in (x.rstrip("\n").split("\t") for x in open(f"{D}/data/{l}/counts3/vocab.tsv", encoding="utf-8"))}
# shortcut: regional words neither spellchecker knows (slang, local names) are not added, use own_list.py --fill if they are missed
lows = {w.lower() for w in have}
new = {w for w, n in vocab.items() if n >= 5 and len(w) > 1 and w not in lows}
regional, plain = spelled(l, have | new), spelled(base, have | new)
assert regional and plain, f"spellchecker missing for {l} or {base} (is hunspell installed?)"
# only lower-case words are spellings: names and brands the other spellchecker happens to know stay
drop = {w for w in (have & plain) - regional if w.islower()}
if base != "en": drop -= spelled("en", drop)   # loanwords (email, online)
# the Brazilian spellchecker knows sexta-feira only as two words: one the region's own text uses stays unless a part of it is a base spelling
drop = {w for w in drop if "-" not in w or vocab.get(w, 0) < 5 or any(p in drop for p in w.split("-"))}
caps = f"{D}/data/{l}/tok/caps.tsv"
upper = {w for w, n, c in (x.rstrip("\n").split("\t") for x in open(caps, encoding="utf-8")) if int(n) >= 5 and int(c) >= 0.8 * int(n)}
def bare(w): return "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")
accented = {bare(w) for w in lows if bare(w) != w}   # "apos" beside "após" would stop the accent being restored
add = sorted((w for w in (new & regional) - plain if bare(w) != w or w not in accented), key=lambda w: -vocab[w])
with open(ref + ".part", "w", encoding="utf-8") as o:
    o.writelines(x for x in lines if word(x) not in drop)
    o.writelines(f" word={w[0].upper() + w[1:] if w in upper else w},f=20\n" for w in add)
os.replace(ref + ".part", ref)
print(f"dialect {l}: dropped {len(drop)} (e.g. {' '.join(sorted(drop, key=lambda w: -vocab.get(w.lower(), 0))[:8])}), added {len(add)} (e.g. {' '.join(add[:8])})")
