#!/usr/bin/env python3
"""Summarise replay outputs, counting capital-letter-only changes separately. Usage: replay_summary.py LANG ..."""
import os, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def lines(p): return [l.strip() for l in open(p, encoding="utf-8")]
for l in sys.argv[1:]:
    e = f"{D}/eval/{l}"
    typos = [x.split("\t") for x in lines(f"{e}/typos.tsv")]; rare = lines(f"{e}/rare.txt"); names = lines(f"{e}/names.txt"); out = lines(f"{e}/replay_out.txt")
    n = len(typos) + len(rare) + len(names); out += [""] * n
    fixed = sum(x.lower() == c.lower() for (_, c), x in zip(typos, out))
    def changed(words, got): return sum(a.lower() != b.lower() for a, b in zip(words, got)), sum(a != b and a.lower() == b.lower() for a, b in zip(words, got))
    r = changed(rare, out[len(typos):]); m = changed(names, out[len(typos) + len(rare):])
    print(f"{l}: typos fixed {fixed}/{len(typos)} | rare words wrongly changed {r[0]}/{len(rare)} (+{r[1]} capital only) | names changed {m[0]}/{len(names)} (+{m[1]} capital only)")
