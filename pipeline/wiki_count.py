#!/usr/bin/env python3
"""Word counts from a Wikipedia XML dump on stdin (markup stripped roughly; junk is removed later by requiring C4 agreement).
Usage: ... | wiki_count.py OUT.tsv   |   wiki_count.py --test
With DOCS.jsonl as a second argument the article texts are kept too: the corpus of a language without C4."""
import collections, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc
W = re.compile(WORD)
DROP = re.compile(r"(?i:[^\s|=\[\]]+\.(?:jpe?g|png|svg|gif|ogg|pdf)\b)|\{\{[^{}]*\}\}|\{\||\|\}|&lt;ref[^&]*?/&gt;|&lt;.*?&gt;|https?://\S+|&amp;\w+;|&\w+;|\[\[[^\]|]*:[^\]]*\]\]|\[\[[^\]|]*\||<[^>]*>")
def words(line): return [w.lower() for w in W.findall(nfc(DROP.sub(" ", line).replace("’", "'").replace("''", " ")))]
def prose(line): return DROP.sub(" ", line).replace("]]", "").replace("''", "").strip(" \t\n*#:;=")
if sys.argv[1] == "--test":
    assert prose("== ''Ala'' [[kot|kota]] ==\n").split() == ["Ala", "kota"]
    assert words("''Ala'' ma [[kot|kota]] {{x}} http://a.pl &lt;br&gt;") == ["ala", "ma", "kota"]
    assert words("Saxe.JPG [[kot]] map.svg|ma") == ["kot", "ma"]
    # templates and modules are mostly English code: a small wiki would be counted as English
    pages = "<ns>10</ns>\n<text>the the</text>\n<ns>0</ns>\n<text>kot kot</text>\n"
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, __file__, f"{d}/v"], input=pages, text=True, check=True, capture_output=True)
        assert open(f"{d}/v").read() == "kot\t2\n"
    print("ok"); sys.exit()
sys.stdin.reconfigure(encoding="utf-8", errors="replace")   # head -c cuts the stream inside a multi-byte character
c = collections.Counter(); text = False
docs = open(sys.argv[2], "w", encoding="utf-8") if len(sys.argv) > 2 else None
article, ndocs, depth = [], 0, 0  # depth: inside a template that spans lines
encyclopedic = True  # namespace 0, the articles
for line in sys.stdin:
    if "<ns>" in line: encyclopedic = "<ns>0</ns>" in line
    if "<text" in line: text = encyclopedic
    if text and not line.lstrip().startswith(("|", "!", "{|", "[[Kategoria:", "[[Categoria:")):
        c.update(words(line))
        part = re.sub(r"^.*?<text[^>]*>", "", line).split("</text>")[0]
        was = depth; depth = max(0, depth + part.count("{{") - part.count("}}"))
        if docs and ndocs < 150000 and not was and not depth and not part.startswith("__"): article.append(prose(part))
    if "</text>" in line:
        text = False; depth = 0
        body = "\n".join(x for x in article if x); article = []
        if docs and len(body) >= 200: docs.write(json.dumps({"text": body}, ensure_ascii=False) + "\n"); ndocs += 1
with open(sys.argv[1], "w") as o:
    for w, n in c.most_common():
        if n >= 2: o.write(f"{w}\t{n}\n")
print("tokens", sum(c.values()), "types", len(c))
