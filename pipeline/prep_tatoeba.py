#!/usr/bin/env python3
"""Tatoeba export (id, lang, text) -> tokenized lowercase sentence lines + list of words seen twice or more.
Usage: prep_tatoeba.py IN.tsv OUT_SENTENCES.txt OUT_REAL_WORDS.txt"""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc, lower
TOK = re.compile(WORD + r"|[0-9]+|[.!?;:]+")
cnt = collections.Counter()
with open(sys.argv[1], encoding="utf-8") as f, open(sys.argv[2], "w") as out:
    for line in f:
        t = line.rstrip("\n").split("\t")
        if len(t) < 3: continue
        cur = []
        for m in TOK.finditer(nfc(t[2]).replace("’", "'")):
            w = m.group(0)
            if w[0].isdigit() or w[0] in ".!?;:":
                if len(cur) >= 2: out.write(" ".join(cur) + "\n")
                cur = []
            else:
                cur.append(lower(w)); cnt[lower(w)] += 1
        if len(cur) >= 2: out.write(" ".join(cur) + "\n")
with open(sys.argv[3], "w") as out:
    for w, c in cnt.items():
        if c >= 2: out.write(w + "\n")
