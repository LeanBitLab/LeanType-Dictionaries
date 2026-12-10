#!/usr/bin/env python3
"""Autocorrect replay lists for one language, ASCII-typeable only (adb input text cannot send other characters).
Usage: make_replay_lists.py LANG HB_DUMP OUTDIR   -> OUTDIR/{typos.tsv (typo, correct), rare.txt, names.txt}
typos: one random edit of a frequent base-dictionary word; rare: valid base words of corpus rank 6k-40k; names: mostly-capitalised words."""
import random, sys, os
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower
lang, hb, out = sys.argv[1:4]; rng = random.Random(11)
os.makedirs(out, exist_ok=True)
base = {}
for l in open(hb, encoding="utf-8", errors="ignore"):
    f = l.rstrip("\n").split("\t")
    if len(f) >= 2: base[f[0]] = int(f[1])
low = {lower(w) for w in base}
vocab = [l.split("\t")[0] for l in open(f"data/{lang}/counts3/vocab.tsv", encoding="utf-8")]  # sorted by count? sort to be safe
cnt = {}
for l in open(f"data/{lang}/counts3/vocab.tsv", encoding="utf-8"):
    w, c = l.rstrip("\n").split("\t"); cnt[w] = int(c)
rank = sorted(cnt, key=lambda w: -cnt[w])
ascii_ok = lambda w: w.isascii() and w.isalpha()
inbase = lambda w: w in low
KEYS = "qwertyuiop asdfghjkl zxcvbnm".split()
near = {}
for r, row in enumerate(KEYS):
    for i, ch in enumerate(row):
        near[ch] = [row[j] for j in (i - 1, i + 1) if 0 <= j < len(row)]
def typo(w):
    k = rng.choice("tran omit sub dbl".split()); i = rng.randrange(1, len(w) - 1)
    if k == "tran": return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    if k == "omit": return w[:i] + w[i + 1:]
    if k == "sub": return w[:i] + rng.choice(near.get(w[i], ["x"])) + w[i + 1:]
    return w[:i] + w[i] + w[i:]
pool = [w for w in rank[300:6000] if ascii_ok(w) and 5 <= len(w) <= 9 and inbase(w)]
rng.shuffle(pool); typos = []
for w in pool:
    t = typo(w)
    if t != w and t not in cnt and not inbase(t): typos.append((t, w))
    if len(typos) == 60: break
rare = [w for w in rank[6000:40000] if ascii_ok(w) and len(w) >= 5 and inbase(w)]; rng.shuffle(rare); rare = rare[:90]
names = []
for l in open(f"data/{lang}/tok/caps.tsv", encoding="utf-8"):
    w, n, c = l.rstrip("\n").split("\t")
    if int(n) >= 30 and int(c) >= 0.9 * int(n) and ascii_ok(w) and len(w) >= 4: names.append(w)
rng.shuffle(names); names = [w.capitalize() for w in names[:16]]
open(f"{out}/typos.tsv", "w").write("".join(f"{t}\t{c}\n" for t, c in typos))
open(f"{out}/rare.txt", "w").write("".join(w + "\n" for w in rare)); open(f"{out}/names.txt", "w").write("".join(w + "\n" for w in names))
print(len(typos), len(rare), len(names)); print(typos[:5], rare[:5], names[:5])
