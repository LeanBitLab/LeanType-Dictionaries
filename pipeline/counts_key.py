#!/usr/bin/env python3
"""Cache key for the text counts of a language: changes when a script or source that makes them changes, and every month (new word lists and Wikipedia).
Usage: counts_key.py LANG   |   counts_key.py --test"""
import datetime, hashlib, os, re, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plan import hyphenated, meaning, shared
SCRIPTS = "words tokenize_xx prep_tatoeba wiki_count extra_count fineweb_fetch".split()


def key(lang, read, month):
    build, found, _ = read("pipeline/build_lang.sh").partition("# END OF COUNTS")
    assert found, "build_lang.sh lost its marker"
    base = lang.split("_")[0]; tat = re.search(rf"\b{base}:(\w+)", read("pipeline/words.py"))
    parts = [meaning("x.sh", build), read("pipeline/ngram_count.cpp"), tat and tat[1], base in hyphenated(read("pipeline/words.py"))]
    for s in SCRIPTS: parts.append(meaning("x.py", shared(read(f"pipeline/{s}.py"))))
    for f in ("languages.tsv", "pipeline/extra_sources.tsv"): parts += [x for x in read(f).splitlines() if x.split("\t")[0] == lang]
    return f"counts-{lang}-{month}-{hashlib.sha256(repr(parts).encode()).hexdigest()[:16]}"


def main():
    files = {}
    def read(path): return files.setdefault(path, open(f"{D}/{path}", encoding="utf-8").read())
    if sys.argv[1] != "--test": return print(key(sys.argv[1], read, datetime.date.today().strftime("%Y%m")))
    base = {l: key(l, read, "202601") for l in ("de", "zu")}
    def after(path, change):
        old = read(path); files[path] = change(old); assert files[path] != old, path
        got = {l for l in base if key(l, read, "202601") != base[l]}; files[path] = old; return got
    both = {"de", "zu"}
    assert after("pipeline/build_lang.sh", lambda s: s + "echo later\n") == set()
    assert after("pipeline/build_lang.sh", lambda s: s.replace("set -e\n", "set -e\nx=1\n", 1)) == both
    assert after("pipeline/words.py", lambda s: s + "\nX = 1\n") == both
    assert after("pipeline/words.py", lambda s: s.replace("de:deu", "de:xxx")) == {"de"}
    assert after("pipeline/words.py", lambda s: s.replace('HYPHENATED = {', 'HYPHENATED = {"zu", ')) == {"zu"}
    assert after("pipeline/ngram_count.cpp", lambda s: s + " ") == both
    assert after("pipeline/extra_sources.tsv", lambda s: s + "zu\thttps://x\n") == {"zu"}
    assert key("de", read, "202602") != base["de"]
    print("ok")


if __name__ == "__main__": main()
