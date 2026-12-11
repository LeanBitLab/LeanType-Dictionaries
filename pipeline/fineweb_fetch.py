#!/usr/bin/env python3
"""Corpus from FineWeb2 (ODC-By 1.0) for a language C4 lacks, read through the row API (no parquet library needed).
Usage: fineweb_fetch.py DOCS.jsonl VOCAB.tsv CONFIG...   (appends documents; VOCAB is only written if there is
no Wikipedia count, so that the word list can still be built)"""
import collections, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc

API = "https://datasets-server.huggingface.co/rows?dataset=HuggingFaceFW/fineweb-2&split=train&length=100"
MAX_DOCS = 150000


def rows(config, offset):
    for attempt in range(8):
        try:
            with urllib.request.urlopen(f"{API}&config={config}&offset={offset}", timeout=120) as r:
                return [x["row"]["text"] for x in json.load(r)["rows"]]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504): raise
        except OSError:
            pass
        time.sleep(15 * (attempt + 1))
    sys.exit(f"FineWeb2 {config} offset {offset}: no answer")  # never build from a cut corpus


def main(docs, vocab, configs):
    n = 0
    with open(docs, "a", encoding="utf-8") as out:
        for config in configs:
            offset = 0
            while n < MAX_DOCS:
                batch = rows(config, offset)
                if not batch: break
                for text in batch: out.write(json.dumps({"text": text}, ensure_ascii=False) + "\n")
                n += len(batch); offset += len(batch)
    print(f"fineweb2 {' '.join(configs)}: {n} documents")
    if os.path.exists(vocab): return
    count, word = collections.Counter(), re.compile(WORD)
    with open(docs, encoding="utf-8") as f:
        for line in f: count.update(w.lower() for w in word.findall(nfc(json.loads(line)["text"]).replace("’", "'")))
    os.makedirs(os.path.dirname(vocab), exist_ok=True)
    with open(vocab, "w", encoding="utf-8") as f:
        for w, c in count.most_common():
            if c >= 2: f.write(f"{w}\t{c}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
