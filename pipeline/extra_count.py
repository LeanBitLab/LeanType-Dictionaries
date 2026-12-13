#!/usr/bin/env python3
"""Word counts of plain text on stdin (one sentence per line) into OUT.tsv, words seen at least twice.
Usage: ... | extra_count.py OUT.tsv   |   extra_count.py --test"""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc, foreign
W = re.compile(WORD)
if sys.argv[1] == "--test":
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, __file__, f"{d}/v"], input="Kot kot. Ala\nkot ma\n", text=True, check=True)
        assert open(f"{d}/v").read() == "kot\t3\n"
    print("ok"); sys.exit()
sys.stdin.reconfigure(encoding="utf-8", errors="replace")
c = collections.Counter()
for line in sys.stdin:
    if not foreign(line): c.update(w.lower() for w in W.findall(nfc(line.replace("’", "'"))))
with open(sys.argv[1], "w", encoding="utf-8") as o:
    for w, n in c.most_common():
        if n >= 2: o.write(f"{w}\t{n}\n")
print("tokens", sum(c.values()), "types", len(c))
