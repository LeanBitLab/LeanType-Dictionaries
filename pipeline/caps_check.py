#!/usr/bin/env python3
"""Report (changes nothing): words the main list only has capitalised, so typing them in lower case gets capitalised,
although the web text mostly writes them in lower case mid-sentence. Usage: caps_check.py [LANG ...]"""
import glob, os, re, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
langs = sys.argv[1:] or sorted(os.path.basename(p)[:-9] for p in glob.glob(f"{D}/arms/*_mainfull"))
rows = []
for l in langs:
    caps = f"{D}/data/{l}/tok/caps.tsv"; lst = f"{D}/arms/{l}_mainfull/ours.combined"
    if not os.path.exists(caps) or not os.path.exists(lst): continue
    words = {m[1]: int(m[2]) for m in (re.match(r"\s*word=([^,]+),\s*f=(\d+)", x) for x in open(lst, encoding="utf-8")) if m}
    cap_only = {w.lower(): w for w in words if w[:1].isupper() and not w.isupper() and w.lower() not in words}
    if not cap_only: continue
    bad = []; seen = 0
    for x in open(caps, encoding="utf-8"):
        w, n, c = x.rstrip("\n").split("\t")
        if w in cap_only and int(n) >= 10:
            seen += 1
            if int(c) / int(n) < 0.5: bad.append((words[cap_only[w]], int(n), cap_only[w], round(100 * int(c) / int(n))))
    rows.append((len(bad), l, len(cap_only), seen, " ".join(f"{w}({p}%)" for _, _, w, p in sorted(bad, key=lambda t: -t[1])[:8])))
print("lang\twrong_capital\tcapital_only_words\twith_evidence\tmost_used (share written with a capital)")
for r in sorted(rows, reverse=True): print(f"{r[1]}\t{r[0]}\t{r[2]}\t{r[3]}\t{r[4]}")
