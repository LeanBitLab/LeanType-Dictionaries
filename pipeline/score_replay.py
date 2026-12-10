#!/usr/bin/env python3
"""Score a replay output. Usage: score_replay.py EVALDIR OUT.txt  (EVALDIR has typos.tsv, rare.txt, names.txt; output lines in that order)"""
import sys
d, out = sys.argv[1:3]
typos = [l.rstrip("\n").split("\t") for l in open(f"{d}/typos.tsv", encoding="utf-8")]
rare = [l.strip() for l in open(f"{d}/rare.txt", encoding="utf-8")]; names = [l.strip() for l in open(f"{d}/names.txt", encoding="utf-8")]
lines = [l.strip() for l in open(out, encoding="utf-8")]
n = len(typos) + len(rare) + len(names)
if len(lines) < n: print(f"WARNING only {len(lines)} of {n} lines"); lines += [""] * (n - len(lines))
t, r, m = lines[:len(typos)], lines[len(typos):len(typos) + len(rare)], lines[len(typos) + len(rare):n]
fixed = [(a, c, x) for (a, c), x in zip(typos, t) if x.lower() == c.lower()]
rch = [(w, x) for w, x in zip(rare, r) if x != w]; nch = [(w, x) for w, x in zip(names, m) if x != w]
print(f"typos fixed {len(fixed)}/{len(typos)} | valid rare words changed {len(rch)}/{len(rare)} | names changed {len(nch)}/{len(names)}")
print("missed typos:", [(a, c, x) for (a, c), x in zip(typos, t) if x.lower() != c.lower()][:8])
print("rare changed:", rch[:8]); print("names changed:", nch[:8])
