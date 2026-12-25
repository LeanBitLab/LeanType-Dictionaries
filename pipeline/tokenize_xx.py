#!/usr/bin/env python3
"""Tokenize docs of any alphabetic language (jsonl with "text") into sentence lines of lowercase tokens (stdlib only).
Usage: tokenize_xx.py IN.jsonl OUTDIR MAX_DOCS
Splits docs by hash into train (90%), dev (5%), test (5%); dedups exact sentences in train.
Writes OUTDIR/{train,dev,test}.txt, caps.tsv (word, midsentence_total, midsentence_capitalised)."""
import collections, itertools, json, multiprocessing, os, re, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower, WORD, nfc, foreign, SPAM, OTHER
inp, outdir, maxdocs = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(outdir, exist_ok=True)
TOK = re.compile(WORD + r"|[0-9]+|[.!?;:]+")  # any Unicode letters, inner apostrophes
BREAK = set(list(".!?;:"))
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
def work(line):  # the slow part of a document, in a worker process: None if it is not in the language
    text = json.loads(line)["text"]
    if foreign(text): return None
    out = []
    for s in sentences(text):
        if len(s) < 2: continue
        low = " ".join([lower(w) for w in s])
        out.append((low, zlib.crc32(low.encode()), [i for i in range(1, len(s)) if s[i][0].isupper() and not s[i].isupper()]))
    return zlib.crc32(text[:200].encode()) % 100, out
if __name__ == "__main__":
  # fork: a fresh interpreter would run this file again and empty the output. Blocks: the pool would read the whole corpus ahead.
  with open(inp) as f, multiprocessing.get_context("fork").Pool() as pool:
    docs = itertools.islice(f, maxdocs)
    for doc in itertools.chain.from_iterable(pool.map(work, block, 50) for block in iter(lambda: list(itertools.islice(docs, 2000)), [])):
        ndocs += 1
        if doc is None: nforeign += 1; continue
        h, sents = doc
        split = "test" if h < 5 else "dev" if h < 10 else "train"
        for text, k, capital in sents:
            low = text.split(" ")
            if split == "train":
                if k in seen: ndup += 1; continue
                seen.add(k)
                for w in low[1:]: caps[w][0] += 1  # mid-sentence capitalisation stats
                for i in capital: caps[low[i]][1] += 1
            outs[split].write(text + "\n"); ntok += len(low)
        if ndocs % 5000 == 0: print(f"PROGRESS docs {ndocs}/{maxdocs} tokens {ntok} dups {ndup}", flush=True)
for o in outs.values(): o.close()
with open(os.path.join(outdir, "caps.tsv"), "w") as o:
    for w, (n, c) in caps.items():
        if n >= 3: o.write(f"{w}\t{n}\t{c}\n")
print(f"DONE docs {ndocs} tokens {ntok} dups {ndup}" + (f" other-language docs {nforeign}" if OTHER or SPAM else ""))
