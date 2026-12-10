#!/usr/bin/env python3
"""Minimum quality to publish a dictionary. Reads docs/COVERAGE.tsv (run coverage.py first) and the overlay results.
READY: all bars met. BETA: usable but one soft bar missed, publish labelled as beta. HOLD: do not publish.
Writes docs/QUALITY.tsv."""
import os, re
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COVER, COVER_MIN, TOKENS, TOP3, WORDS = 95.0, 90.0, 5000, 0.10, 10000   # coverage %, hard floor %, test size, next-word, list size
rows = []
for line in open(f"{D}/docs/COVERAGE.tsv").read().splitlines()[1:]:
    l, cov, words, tokens = line.split("\t")[:4]; words, tokens = int(words), int(tokens)
    cov = None if cov == "?" else float(cov)
    p = f"{D}/arms/{l}60.result"; m = re.search(r"top3=([\d.]+)", open(p).read()) if os.path.exists(p) else None
    top3 = float(m[1]) if m else None
    hard = [t for t, bad in (("coverage<90", cov is None or cov < COVER_MIN), ("words<10k", words < WORDS)) if bad]
    soft = [t for t, bad in (("coverage<95", cov is not None and COVER_MIN <= cov < COVER), ("small test set", tokens < TOKENS),
                             ("next-word<10%", top3 is not None and top3 < TOP3), ("next-word not measured", top3 is None)) if bad]
    rows.append(("HOLD" if hard else "BETA" if soft else "READY", l, cov, words, tokens, top3, ", ".join(hard + soft)))
rows.sort(key=lambda r: (("READY", "BETA", "HOLD").index(r[0]), -(r[2] or 0)))
open(f"{D}/docs/QUALITY.tsv", "w").write("status\tlang\tcoverage\twords\ttest_tokens\ttop3\twhy\n" + "".join("\t".join("" if v is None else str(v) for v in r) + "\n" for r in rows))
for s in ("READY", "BETA", "HOLD"):
    got = [r for r in rows if r[0] == s]
    print(f"{s} ({len(got)}): " + (" ".join(r[1] for r in got) if s == "READY" else "; ".join(f"{r[1]} ({r[6]})" for r in got)))
