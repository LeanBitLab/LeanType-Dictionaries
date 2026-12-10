#!/usr/bin/env python3
"""Word counts from a Wikipedia XML dump on stdin (markup stripped roughly; junk is removed later by requiring C4 agreement).
Usage: ... | wiki_count.py OUT.tsv   |   wiki_count.py --test"""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc
W = re.compile(WORD)
DROP = re.compile(r"\{\{[^{}]*\}\}|\{\||\|\}|&lt;ref[^&]*?/&gt;|&lt;.*?&gt;|https?://\S+|&amp;\w+;|&\w+;|\[\[[^\]|]*:[^\]]*\]\]|\[\[[^\]|]*\||<[^>]*>")
def words(line): return [w.lower() for w in W.findall(nfc(DROP.sub(" ", line).replace("’", "'").replace("''", " ")))]
if sys.argv[1] == "--test":
    assert words("''Ala'' ma [[kot|kota]] {{x}} http://a.pl &lt;br&gt;") == ["ala", "ma", "kota"]; print("ok"); sys.exit()
sys.stdin.reconfigure(encoding="utf-8", errors="replace")   # head -c cuts the stream inside a multi-byte character
c = collections.Counter(); text = False
for line in sys.stdin:
    if "<text" in line: text = True
    if text and not line.lstrip().startswith(("|", "!", "{|", "[[Kategoria:", "[[Categoria:")): c.update(words(line))
    if "</text>" in line: text = False
with open(sys.argv[1], "w") as o:
    for w, n in c.most_common():
        if n >= 2: o.write(f"{w}\t{n}\n")
print("tokens", sum(c.values()), "types", len(c))
