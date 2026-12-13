#!/usr/bin/env python3
"""Keeps only the drafted correction rules a spellchecker can confirm.

filter_rules.py OUT_DIR DICT_DIR... : reads additions/rules/drafts/<language>.txt, writes OUT_DIR/<language>.tsv
for every language with a hunspell dictionary <language>.aff/.dic in one of the DICT_DIRs.
A rule stays only if the two forms differ in marks or capitals alone, the typed form is rejected, the
correction is accepted and the spellchecker suggests no other word differing from the typed one only in marks."""
import glob, os, subprocess, sys, unicodedata

FOLD = str.maketrans({"ß": "ss", "ø": "o", "æ": "ae", "œ": "oe", "ł": "l", "đ": "d", "ħ": "h", "ı": "i",
                      "'": "", "’": "", "ʼ": "", "-": "", "·": ""})

def skeleton(word):
    plain = unicodedata.normalize("NFD", word.lower().translate(FOLD))
    return "".join(c for c in plain if not unicodedata.combining(c)).translate(FOLD)

def check(base, words):
    """word -> (accepted, suggestions)"""
    out = subprocess.run(["hunspell", "-i", "utf-8", "-d", base, "-a"], input="".join(f"^{w}\n" for w in words),
                         capture_output=True, text=True, check=True).stdout.split("\n")[1:]
    result, block, i = {}, [], 0
    for line in out:
        if line: block.append(line); continue
        if i < len(words):
            sugg = [s for l in block if l[0] == "&" for s in l.split(": ", 1)[1].split(", ")]
            result[words[i]] = (bool(block) and all(l[0] in "*+-" for l in block), sugg)
        block, i = [], i + 1
    assert len(result) == len(set(words)), base
    return result

def keep(rules, base):
    words = list(dict.fromkeys(w for t, c in rules for w in (t, t[0].upper() + t[1:], c)))
    known = check(base, words)
    kept = {}
    for typed, correction in rules:
        case_only = typed == correction.lower()
        if (len(typed) < 2 or typed != typed.lower() or typed == correction or " " in typed + correction
                or skeleton(typed) != skeleton(correction) or not known[correction][0] or known[typed][0]
                or (not case_only and known[typed[0].upper() + typed[1:]][0])): continue
        others = {s.lower() for s in known[typed][1] if skeleton(s) == skeleton(typed)} - {correction.lower(), typed}
        if not others and kept.setdefault(typed, correction) != correction: kept[typed] = None  # two answers
    return {t: c for t, c in kept.items() if c}

if __name__ == "__main__":
    out, dirs = sys.argv[1], sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "additions", "rules", "drafts")
    for path in sorted(glob.glob(f"{root}/*.txt")):
        lang = os.path.basename(path)[:-4]
        rules = [tuple(x.strip() for x in l.split("\t")[:2]) for l in open(path, encoding="utf-8")
                 if "\t" in l and not l.startswith("#")]
        rules = [(t, c) for t, c in rules if t and c]
        base = next((f"{d}/{lang}" for d in dirs if os.path.exists(f"{d}/{lang}.dic")), None)
        if not rules: continue
        if not base: print(f"{lang}: no spellchecker, {len(rules)} rules not used"); continue
        kept = keep(rules, base)
        if kept: open(f"{out}/{lang}.tsv", "w", encoding="utf-8").write("".join(f"{t}\t{c}\n" for t, c in kept.items()))
        print(f"{lang}: {len(kept)} of {len(rules)} kept")
