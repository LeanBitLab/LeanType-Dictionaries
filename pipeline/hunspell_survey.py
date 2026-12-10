#!/usr/bin/env python3
"""Which of our languages have a Hunspell dictionary (github.com/wooorm/dictionaries) and under which licence.
Writes docs/HUNSPELL.tsv. Facts only: the licence string is the package's own SPDX field."""
import concurrent.futures, glob, json, os, urllib.request
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "https://raw.githubusercontent.com/wooorm/dictionaries/main/dictionaries"
NAME = {"iw": "he", "pt": "pt-PT"}   # our code -> repository folder
def one(l):
    n = NAME.get(l, l)
    try:
        with urllib.request.urlopen(f"{B}/{n}/package.json", timeout=60) as r: lic = json.load(r).get("license", "?")
        with urllib.request.urlopen(urllib.request.Request(f"{B}/{n}/index.dic", method="HEAD"), timeout=60) as r: size = int(r.headers.get("Content-Length", 0))
        return l, n, lic, size
    except urllib.error.HTTPError as e:
        return l, "-", "no dictionary" if e.code == 404 else f"error {e.code}", 0
langs = sorted({os.path.basename(p)[:-9] for p in glob.glob(f"{D}/arms/*_mainfull")} - {"en"})
with concurrent.futures.ThreadPoolExecutor(6) as ex: rows = list(ex.map(one, langs))
open(f"{D}/docs/HUNSPELL.tsv", "w").write("lang\trepo_folder\tlicence\tdic_bytes\n" + "".join("\t".join(map(str, r)) + "\n" for r in rows))
leak = {x.split("\t")[0] for x in open(f"{D}/docs/ENGLISH_LEAK.tsv").read().split("\n")[1:] if x}
groups = {}
for l, n, lic, _ in rows: groups.setdefault(lic, []).append(l + ("*" if l in leak else ""))
for lic, ls in sorted(groups.items(), key=lambda t: -len(t[1])): print(f"{len(ls):2}  {lic}: {' '.join(ls)}")
