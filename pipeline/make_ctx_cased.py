#!/usr/bin/env python3
"""Rewrite a lowercase context file into the base dictionary's case form (words not in the dump stay as they are).
Usage: make_ctx_cased.py HB_DUMP IN.tsv OUT.tsv"""
import sys
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower
hb = {}
for l in open(sys.argv[1], encoding="utf-8", errors="ignore"):
    f = l.rstrip("\n").split("\t")
    if len(f) < 2: continue
    low = lower(f[0])
    if low not in hb or int(f[1]) > hb[low][1]: hb[low] = (f[0], int(f[1]))
fm = lambda w: hb[w][0] if w in hb else w
with open(sys.argv[2], encoding="utf-8") as i, open(sys.argv[3], "w", encoding="utf-8") as o:
    for l in i:
        c, g = l.rstrip("\n").split("\t")
        o.write(" ".join(w if w == "<s>" else fm(w) for w in c.split(" ")) + "\t" + fm(g) + "\n")
