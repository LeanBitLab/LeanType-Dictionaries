#!/usr/bin/env python3
"""English words and web fragments to keep out of Latin-script main lists (make_combined.py calls removals()).
Run directly for a report, which changes nothing. English words that leaked into Latin-script main lists. A word counts as leaked when it is a
common English word and at least RATIO times more frequent in English than in the language's own web text,
and does not take the language's endings,
and is not used in the language's Tatoeba sentences.
Usage: english.py                  full report
       english.py --sample LANG ...   50 random leaked words per language"""
import collections, glob, os, random, re, shutil, subprocess, sys, unicodedata, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import tatoeba, web
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RATIO = 20; COMMON_RATIO = 5; COMMON = 300   # the 300 most frequent English words (the, and, you) get the stricter ratio
def spelled(lang, words):
    """Words the language's own Hunspell dictionary accepts (asked yes/no only, nothing copied). Empty without hunspell or a dictionary."""
    if os.environ.get("NOHUNSPELL") or not shutil.which("hunspell"): return set()
    base = f"{os.environ.get('LDICT_DATA') or os.path.expanduser('~/ldict-data')}/hunspell/{lang}"; folder = {"iw": "he", "pt": "pt-PT", "pt_BR": "pt"}.get(lang, lang.replace("_", "-"))
    if not os.path.exists(base + ".dic"):
        os.makedirs(os.path.dirname(base), exist_ok=True)
        try:
            for ext in ("aff", "dic"):
                data = web(f"https://raw.githubusercontent.com/wooorm/dictionaries/main/dictionaries/{folder}/index.{ext}")
                with open(f"{base}.{ext}.part", "wb") as f: f.write(data)
                os.replace(f"{base}.{ext}.part", f"{base}.{ext}")
        except urllib.error.HTTPError as e:   # only a missing one may be skipped: without it the filter is weaker
            if e.code != 404: raise
            print(f"no hunspell dictionary for {lang}: {e}", file=sys.stderr); return set()
    r = subprocess.run(["hunspell", "-d", base, "-i", "utf-8", "-G"], input="\n".join(sorted(words)), capture_output=True, text=True, encoding="utf-8")
    return set(r.stdout.split())
def native_use(lang):
    """(keep, check): words used at least twice in even-numbered Tatoeba sentences (the filter's keep list) and all words of
    the odd-numbered ones (held back: a removed word that appears there was a wrong removal)."""
    a = collections.Counter(); b = set()
    try:
        for i, ws in enumerate(tatoeba(lang)):
            if i % 2: b.update(ws)
            else: a.update(ws)
    except (KeyError, urllib.error.HTTPError) as e:
        if getattr(e, "code", 404) != 404: raise
        print(f"no tatoeba for {lang}: {e}", file=sys.stderr)
    return {w for w, n in a.items() if n >= 2}, b
# a word the language really uses takes its endings (da basketball -> basketballen); leaked "the" does not.
def inflected(words, cand):
    """Words of cand that have at least 2 forms word+ending, where the endings are the language's 40 most productive ones."""
    native = {w for w in words if w not in en}
    suffix = collections.Counter(w[len(w) - k:] for w in native for k in (1, 2, 3, 4) if len(w) - k >= 4 and w[:len(w) - k] in native)
    top = [x for x, _ in suffix.most_common(40)]
    return {w for w in cand if sum(w + x in native for x in top) >= 2}
def entries(p): return ((m.group(1), int(m.group(2))) for m in (re.match(r"\s*word=([^,]+),\s*f=(\d+)", x) for x in open(p, encoding="utf-8")) if m)
# only words English writes in lower case: names and acronyms (Annapolis, GDP) must stay in every language
en, common = {}, set()
def load_english():
    """Read our English list on first use, not at import: the English build itself imports this module before the list exists."""
    if en: return
    en.update((w, 2 ** ((f - 255) / 8.589237)) for w, f in entries(f"{D}/arms/en_mainfull/ours.combined") if w == w.lower())
    common.update(sorted(en, key=lambda w: -en[w])[:COMMON])
WEB = {"www", "http", "https", "html", "href", "php"}   # not "com": it is a word in Portuguese and Catalan

def analyse(l, words):
    """(removed, kept, wrong) for a list of words of language l; removed is empty for English and non-Latin scripts."""
    if l.split("_")[0] == "en" or sum(unicodedata.name(w[0], "?").startswith("LATIN") for w in words[:500]) < 250: return set(), set(), []
    load_english()
    c = {}; tot = 0
    for x in open(f"{D}/data/{l}/counts3/vocab.tsv", encoding="utf-8"):
        w, n = x.rstrip("\n").split("\t"); c[w] = int(n); tot += int(n)
    keep, check = native_use(l.split("_")[0])
    low = {w.lower() for w in words}
    def leaked(w, ratio): return len(w) > 1 and en.get(w, 0) > ratio * max(c.get(w, 0), 1) / tot
    first = {w for w in low if leaked(w, RATIO)}
    # the inflection guess is only for languages without a spellchecker: with one it just protects leftover English
    used = set() if spelled(l, {w.lower() for w in words[:50]}) else inflected(low, first) - common
    cand = (first - used) | {w for w in low & common if leaked(w, COMMON_RATIO)}
    cand -= keep
    cand -= spelled(l, cand - common)   # some spellcheckers accept "the" and "and" (Galician): only real use (above) keeps those
    wrong = sorted(w for w in cand if w in check)
    return cand, first - cand, wrong

def removals(l, words):
    """The words (as spelled in the list) that the build drops."""
    drop = analyse(l, words)[0]
    return {w for w in words if w.lower() in drop or w.lower() in WEB}

def report():
    sample = sys.argv[2:] if sys.argv[1:2] == ["--sample"] else []
    if not sample: print("lang\tleaked\tof_words\twrong_removals_in_heldout\texamples")
    rows = []
    for f in sorted(glob.glob(f"{D}/arms/*_mainfull/ours.combined")):
        l = os.path.basename(os.path.dirname(f))[:-9]
        if not os.path.exists(f"{D}/data/{l}/counts3/vocab.tsv") or (sample and l not in sample): continue
        ordered = [w for w, _ in sorted(entries(f), key=lambda e: -e[1])]
        hit, kept, wrong = analyse(l, ordered)
        if sample:
            print(f"== {l} wrong removals (removed but in held-back sentences): {len(wrong)}: " + " ".join(wrong[:30]))
            for name, group in (("removed", sorted(hit)), ("kept", sorted(kept))):
                print(f"== {l} {name} ({len(group)} words)\n  " + " ".join(sorted(random.Random(1).sample(group, min(40, len(group))))))
        elif hit or kept: rows.append((len(hit), l, len(ordered), len(wrong), " ".join(sorted(hit, key=lambda w: -en.get(w, 0))[:10])))
    for n, l, tot, w, ex in sorted(rows, reverse=True): print(f"{l}\t{n}\t{tot}\t{w}\t{ex}")

if __name__ == "__main__": report()
