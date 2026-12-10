#!/usr/bin/env python3
"""Sample next-word prediction contexts (1 to 3 words) from tokenized sentences (stdlib only).

Usage: make_contexts.py IN_SENTENCES.txt OUT.tsv MAX_CONTEXTS SEED
"""
import collections
import os
import random
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc

# VALID_UNICODE=1: any letters (non-English languages); default keeps the English a-z rule
VALID_TOKEN = re.compile(WORD if os.environ.get("VALID_UNICODE") else r"[a-z']+")


def is_valid_word(token: str) -> bool:
    return bool(VALID_TOKEN.fullmatch(token))


def iter_candidates(path: str):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            words = line.strip().split()
            if len(words) < 2:
                continue
            if is_valid_word(words[0]):
                yield f"<s>\t{words[0]}\n", 1
            for i in range(1, len(words)):
                gold = words[i]
                if not is_valid_word(gold):
                    continue
                ctx = words[max(0, i - 3):i]
                if all(is_valid_word(w) for w in ctx):
                    yield f"{' '.join(ctx)}\t{gold}\n", len(ctx)


def main() -> None:
    if len(sys.argv) != 5:
        print(
            "Usage: make_contexts.py IN_SENTENCES.txt OUT.tsv MAX_CONTEXTS SEED",
            file=sys.stderr,
        )
        sys.exit(2)

    in_path = sys.argv[1]
    out_path = sys.argv[2]
    max_contexts = int(sys.argv[3])
    seed = int(sys.argv[4])

    rng = random.Random(seed)
    reservoir = []
    seen = 0

    if max_contexts > 0:
        for item in iter_candidates(in_path):
            seen += 1
            if len(reservoir) < max_contexts:
                reservoir.append(item)
            else:
                j = rng.randrange(seen)
                if j < max_contexts:
                    reservoir[j] = item

    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    counts = collections.Counter()
    with open(out_path, "w", encoding="utf-8") as out:
        for line_str, ctx_len in reservoir:
            out.write(line_str)
            counts[ctx_len] += 1

    print(f"WROTE {len(reservoir)} lines")
    print(
        f"Context lengths: 1={counts[1]} 2={counts[2]} 3={counts[3]}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
