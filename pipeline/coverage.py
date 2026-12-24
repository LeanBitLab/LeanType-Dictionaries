#!/usr/bin/env python3
"""Which built dictionaries lack words: share of word tokens in Tatoeba sentences (clean text, not used to pick words)
that are in arms/<lang>_mainfull/ours.combined. The last column leaves out the test's own names (Tom, Mary, Sami, Layla), and the vowel
length marks of Latin: information only, quality.py judges by the plain number. Streams Tatoeba, stores nothing. Writes docs/COVERAGE.tsv. Usage: coverage.py [LANG ...]"""
import bz2, collections, concurrent.futures, glob, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc, TAT, lower
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")   # Arabic vowel marks and stretching: optional, nobody types them
CYRILLIC = re.compile("[\u0400-\u04ff]")
def listed(w, have, l):
    """Whether the test word [w] counts as covered, None if it is not a word of this dictionary's script."""
    if l in ("kk", "sr"):   # these dictionaries are Cyrillic: Latin-script words in the test sentences are another alphabet
        if not CYRILLIC.search(w): return None
        if l == "kk": w = w.replace("i", "\u0456")   # a Latin "i" stands in for U+0456
    return w in have or MARKS.sub("", w) in have
assert listed("\u0643\u0644\u0651", {"\u0643\u0644"}, "ar") and listed("\u0431i\u0440", {"\u0431\u0456\u0440"}, "kk")
assert listed("men", set(), "kk") is None and listed("men", set(), "sr") is None and not listed("\u0623\u0646\u0627", {"\u0627\u0646\u0627"}, "ar") and not listed("men", set(), "et")

# Tatoeba tells its stories with the same few names: STEMS + the case endings of the language, never a bare prefix (id "tombolnya" is a button)
STEMS = {"mr": "टॉम मेरी सामी", "ne": "टम मेरी सामी", "bn": "টম মেরি সামি", "kk": "том мэри сами", "be": "том мэры самі", "ka": "ტომ მერი სამი"}
ENDINGS = {
    "et": "i ile il iga ist isse is it ilt t lt le l ga st ta d", "fi": "in ia ille illa ilta ista iin illä iltä istä issa n a lle lla lta sta ä llä ltä stä ssa",
    "az": "u un a la dan da dur nin ni yə dən də", "mr": "ला ने ची चा चे च्या कडे शी नी ही", "ne": "ले लाई को की का सँग मा", "bn": "কে ের র ও এর",
    "kk": "ның ға ды нан мен да дің ге ді ден", "be": "а у ам е", "ka": "მა მ ს ის ი აა ისა"}
def test_name(w, l):
    stem, mark, _ = w.partition("'")
    names = STEMS.get(l, "tom mary sami layla").split()
    return stem in names or not mark and any(w == n + e for n in names for e in ENDINGS.get(l, "").split())
assert test_name("tom'un", "tr") and test_name("tomile", "et") and test_name("टॉमला", "mr") and test_name("томның", "kk")
assert not test_name("tombolnya", "id") and not test_name("টমেটো", "bn") and not test_name("tomat", "et")
MACRONS = str.maketrans("āēīōūȳ", "aeiouy")

def one(l):
    have = {lower(nfc(m.group(1)), l) for m in (re.match(r"\s*word=([^,]+),", x) for x in open(f"{D}/arms/{l}_mainfull/ours.combined", encoding="utf-8")) if m}
    t = TAT[l.split("_")[0]]; c = collections.Counter()
    try:
        with urllib.request.urlopen(f"https://downloads.tatoeba.org/exports/per_language/{t}/{t}_sentences.tsv.bz2", timeout=120) as r:
            for i, line in enumerate(bz2.open(r, "rt", encoding="utf-8")):
                if i == 100000: break
                c.update(lower(w, l) for w in re.findall(WORD, nfc(line.rstrip("\n").split("\t")[-1]).replace("’", "'")))
    except Exception as e:
        return l, len(have), None, 0, f"tatoeba failed: {e}", None
    c = {w: n for w, n in c.items() if listed(w, have, l) is not None}
    tot = sum(c.values()); miss = [(n, w) for w, n in c.items() if not listed(w, have, l)]
    know = {x.translate(MACRONS) for x in have} if l == "la" else have
    rest = [(n, listed(w.translate(MACRONS) if l == "la" else w, know, l)) for w, n in c.items() if not test_name(w, l)]
    fair = 100 * sum(n for n, ok in rest if ok) / max(1, sum(n for n, _ in rest))
    return l, len(have), 100 * (1 - sum(n for n, _ in miss) / tot), tot, " ".join(w for _, w in sorted(miss, reverse=True)[:8]), fair
def main():
    langs = sys.argv[1:] or sorted(os.path.basename(p)[:-9] for p in glob.glob(f"{D}/arms/*_mainfull") if os.path.exists(p + "/ours.combined"))
    with concurrent.futures.ProcessPoolExecutor(3) as ex: rows = list(ex.map(one, [l for l in langs if l.split("_")[0] in TAT]))
    if os.path.exists(f"{D}/docs/COVERAGE.tsv"):   # languages not checked in this run keep their row
        new = {r[0] for r in rows}
        for f in (x.split("\t") for x in open(f"{D}/docs/COVERAGE.tsv", encoding="utf-8").read().splitlines()[1:]):
            if f[0] not in new: rows.append((f[0], int(f[2]), None if f[1] == "?" else float(f[1]), int(f[3]), f[4] if len(f) > 4 else "", float(f[5]) if len(f) > 5 and f[5] else None))
    rows.sort(key=lambda r: (r[2] is None, r[2] or 0))
    out = "lang\tcovered_%\tlist_words\ttest_tokens\tmost_frequent_missing\twithout_test_names_%\n" + "".join(f"{l}\t{'?' if p is None else f'{p:.1f}'}\t{n}\t{t}\t{ex}\t{'' if q is None else f'{q:.1f}'}\n" for l, n, p, t, ex, q in rows)
    os.makedirs(f"{D}/docs", exist_ok=True); open(f"{D}/docs/COVERAGE.tsv", "w").write(out); print(out, end="")
if __name__ == "__main__": main()
