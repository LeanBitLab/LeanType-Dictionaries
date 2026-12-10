#!/usr/bin/env python3
"""Compare words and top-3 next-word score with a saved baseline (lines: "lang words=N top3=X"). Usage: compare.py docs/refilter_before.tsv"""
import os, re, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tot = []
print("lang words_before words_after removed top3_before top3_after")
for line in open(sys.argv[1]):
    m = re.match(r"(\w+) words=(\d+) top3=([\d.]+)", line)
    if not m: continue
    l, w0, s0 = m[1], int(m[2]), float(m[3])
    w1 = sum("word=" in x for x in open(f"{D}/arms/{l}_mainfull/ours.combined", encoding="utf-8"))
    s1 = float(re.search(r"top3=([\d.]+)", open(f"{D}/arms/{l}60.result").read())[1])
    tot.append((w0 - w1, s1 - s0)); print(l, w0, w1, w0 - w1, f"{100*s0:.1f}", f"{100*s1:.1f}")
print(f"TOTAL {len(tot)} languages, removed {sum(a for a, _ in tot)}, mean top3 change {100*sum(b for _, b in tot)/len(tot):+.2f} points, worst {100*min(b for _, b in tot):+.2f}")
