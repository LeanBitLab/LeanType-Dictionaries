#!/usr/bin/env python3
"""Tokenize docs of any alphabetic language (jsonl with "text") into sentence lines of lowercase tokens (stdlib only).
Usage: tokenize_xx.py IN.jsonl OUTDIR MAX_DOCS
Splits docs by hash into train (90%), dev (5%), test (5%); dedups exact sentences in train.
Writes OUTDIR/{train,dev,test}.txt, caps.tsv (word, midsentence_total, midsentence_capitalised)."""
import json, re, sys, os, zlib, collections
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower, WORD, nfc
inp, outdir, maxdocs = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(outdir, exist_ok=True)
TOK = re.compile(WORD + r"|[0-9]+|[.!?;:]+")  # any Unicode letters, inner apostrophes
BREAK = set(list(".!?;:"))
# web text labelled as one language holds pages of a neighbour in the same script; two of its common words mark such a page
OTHER = {"am": {"ኣብ", "እዩ", "ናይ", "ድማ", "እዚ", "እያ", "እዮም", "ኣለዎ"}}.get(os.environ.get("LDICT_LANG"), set())
def foreign(text):
    return bool(OTHER) and sum(w in OTHER for w in re.findall(WORD, text)) >= 2
outs = {k: open(os.path.join(outdir, k + ".txt"), "w") for k in ("train", "dev", "test")}
nforeign = 0; seen = set(); caps = collections.defaultdict(lambda: [0, 0]); ndocs = 0; ntok = 0; ndup = 0
def sentences(text):
    for line in text.split("\n"):
        cur = []; 
        for m in TOK.finditer(nfc(line).replace("’", "'")):
            t = m.group(0)
            if t[0] in ".!?;:" :
                if cur: yield cur
                cur = []
            elif t[0].isdigit():
                if cur: yield cur
                cur = []
            else:
                cur.append(t)
        if cur: yield cur
with open(inp) as f:
    for line in f:
        if ndocs >= maxdocs: break
        ndocs += 1
        text = json.loads(line)["text"]
        if foreign(text): nforeign += 1; continue
        h = zlib.crc32(text[:200].encode()) % 100
        split = "test" if h < 5 else "dev" if h < 10 else "train"
        for s in sentences(text):
            if len(s) < 2: continue
            low = [lower(w) for w in s]
            if split == "train":
                k = zlib.crc32(" ".join(low).encode())
                if k in seen: ndup += 1; continue
                seen.add(k)
                for i in range(1, len(s)):  # mid-sentence capitalisation stats
                    c = caps[low[i]]; c[0] += 1
                    if s[i][0].isupper() and not s[i].isupper(): c[1] += 1
            outs[split].write(" ".join(low) + "\n"); ntok += len(low)
        if ndocs % 5000 == 0: print(f"PROGRESS docs {ndocs}/{maxdocs} tokens {ntok} dups {ndup}", flush=True)
for o in outs.values(): o.close()
with open(os.path.join(outdir, "caps.tsv"), "w") as o:
    for w, (n, c) in caps.items():
        if n >= 3: o.write(f"{w}\t{n}\t{c}\n")
print(f"DONE docs {ndocs} tokens {ntok} dups {ndup}" + (f" other-language docs {nforeign}" if OTHER else ""))
