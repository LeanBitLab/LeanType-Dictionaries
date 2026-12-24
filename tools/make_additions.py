#!/usr/bin/env python3
"""Write additions/LANG.txt: words our own text uses, a spelling dictionary confirms, and our list lacks.
The spelling dictionary only answers yes or no, no word is copied from it. Needs hunspell.
A word list with all inflected forms (one per line, name ends in .txt) works in its place.
Usage: make_additions.py LANG HUNSPELL_BASE_OR_LIST "SOURCE NAME" "LICENCE" [MIN_COUNT, default 10]   (base = path without .aff)
Reads data/LANG/counts3/vocab.tsv and data/LANG/ours_dump.tsv, for Latin scripts also arms/en_mainfull/ours.combined."""
import os, random, re, subprocess, sys, tempfile, unicodedata
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, f"{D}/pipeline")
from words import lower, nfc

# added words carry no possibly_offensive mark, so vulgar ones stay out (typing them works as before)
VULGAR = {"bn": r"চোদ|চুদ|মাগি|মাগী|খানকি|ভোদা|গুদ(?!াম|ারা)|ধোন(?!ি|ো)|নুনু|হারামি|হারামজাদ|বেশ্যা|পর্ন|বাঞ্চোত|পোঁদ|পুটকি|^শুয়োর",
          "be": r"ху[йеёя]|пізд|[ео]?[её]бан|[её]бац|бляд|курв|порн|мінет|шлюх|залуп|мудак|цыц[кца]|^дуп[аыуек]|афіген",
          "fi": r"vittu|vitu[nt]|kyrp|perse(?!i|p)|huora|huori|paska|pask[oai]|pillu|mulkku|mulku|kusipä|runk[kua]|porno|nussi|panomie",
          "id": r"bokep|entot|kontol|memek|jembut|ngewe|pepek|bugil|pelacur|jablay|bangsat|toket|porn|lonte",
          "ka": r"ყლე|მუტელ|ტრაკ(?!ტ)|ჩათლახ|ნაბოზ|^ბოზ|შობელძაღლ|პორნ",
          "mr": r"झव|लंड(?!न)|गांड(?!ू?ळ)|पुच्ची|^रांड|भडव|चोद|पॉर्न",
          "ne": r"चिक्न|लाडो|पुती|मुजी|रण्डी|पोर्न",
          "sw": r"^kuma$|mboo|mkundu|^malaya$|tomb[ae]|msenge|porn"}
MAX_WRONG = 0.02  # share of misspelled words the dictionary may accept


def accepted(words, base):
    """The words the list or hunspell knows. Every character counts as a word character, or hunspell would check a word in pieces."""
    if base.endswith(".txt"):
        with open(base, encoding="utf-8") as f: known = set(words) & {l.rstrip("\n") for l in f}
        return [w for w in words if w in known]
    with tempfile.TemporaryDirectory() as t:
        aff = "".join(l for l in open(f"{base}.aff", encoding="utf-8") if not l.startswith(("WORDCHARS", "COMPOUND")))   # free compounds would let glued typos pass
        chars = "".join(sorted(set("".join(words))))
        open(f"{t}/x.aff", "w", encoding="utf-8").write(f"{aff}\nWORDCHARS {chars}\n")
        os.symlink(os.path.abspath(f"{base}.dic"), f"{t}/x.dic")
        out = subprocess.run(["hunspell", "-i", "utf-8", "-d", f"{t}/x", "-l"], input="\n".join(words) + "\n",
                             capture_output=True, text=True, check=True).stdout.split("\n")
    unknown = {w for w in out if w}
    assert unknown <= set(words), f"hunspell split words: {list(unknown - set(words))[:5]}"
    return [w for w in words if w not in unknown]


def likely_typos(words, counts, times=100):
    """Words one letter too many, too few or swapped away from a word used `times` as often: spelling dictionaries hold such typos too."""
    short = {}
    for w, c in counts.items():
        if c >= 10 * times and len(w) > 6:
            for i in range(1, len(w) - 1): short.setdefault(w[:i] + w[i + 1:], []).append(w)
    def near(w):
        yield from short.get(w, ())
        for i in range(1, len(w) - 1): yield w[:i] + w[i + 1:]
        for i in range(1, len(w) - 2): yield w[:i] + w[i + 1] + w[i] + w[i + 2:]
    return {w for w in words if len(w) > 5 and any(counts.get(n, 0) >= times * max(counts.get(w, 0), 1) for n in near(w) if n != w)}


def swapped(w, rng):
    i = rng.randrange(len(w) - 1)
    return w[:i] + w[i + 1] + w[i] + w[i + 2:]


def main(lang, base, source, licence, least=10):
    have = {lower(nfc(l.rstrip("\n").split("\t")[0]), lang) for l in open(f"{D}/data/{lang}/ours_dump.tsv", encoding="utf-8", errors="ignore")}
    letters = {c for w in have for c in w if unicodedata.category(c)[0] in "LM"}
    script = {unicodedata.name(c, "?").split()[0] for w in list(have)[:20000] for c in w if unicodedata.category(c)[0] == "L"}
    counts = [(w, int(c)) for w, c in (l.rstrip("\n").split("\t") for l in open(f"{D}/data/{lang}/counts3/vocab.tsv", encoding="utf-8"))]
    top = [w for w, _ in sorted(counts, key=lambda x: -x[1]) if set(w) <= letters and ("LATIN" in script or not w.isascii())][:100]
    assert sum(w in have for w in top) >= 80, "ours_dump.tsv lacks the most common words: wrong file or format"
    # a word is one the list could hold: its own letters, joiners inside, not a single letter
    new = [w for w, c in counts if c >= least and w not in have and 1 < len(w) <= 30
           and all(ch in letters or ch in "'-\u200c\u200d" for ch in w) and w[0] in letters and w[-1] not in "'-"]
    if "LATIN" not in script: new = [w for w in new if not re.search("[a-z]", w)]
    else:   # web pages mix in English words, and the later filters never see an added word
        with open(f"{D}/arms/en_mainfull/ours.combined", encoding="utf-8") as f:
            english = {m[1].lower() for m in (re.match(r"\s*word=([^,]+),", l) for l in f) if m}
        assert len(english) > 100000, "the English word list is missing or cut short"
        new = [w for w in new if w not in english]
    if lang in VULGAR: new = [w for w in new if not re.search(nfc(VULGAR[lang]), w)]
    good = accepted(new, base)
    rng = random.Random(1)
    real = {w for w, _ in counts} | have
    wrong = list(dict.fromkeys(x for x in (swapped(w, rng) for w in rng.sample(good, min(5000, len(good))) if len(w) > 3) if x not in real))
    slipped = accepted(wrong, base)
    print(f"{lang}: {len(new)} candidates, {len(good)} confirmed; misspelled words accepted {len(slipped)} of {len(wrong)}")
    if len(slipped) > MAX_WRONG * len(wrong): sys.exit(f"{lang}: this dictionary accepts too many misspelled words: {slipped[:10]}")
    typos = likely_typos(good, dict(counts))
    print(f"{lang}: left out {len(typos)} likely typos")
    good = [w for w in good if w not in typos]
    with open(f"{D}/additions/{lang}.txt", "w", encoding="utf-8") as o:
        o.write(f"# words our text uses at least {least} times, confirmed by: {source} | {licence}\n" + "".join(w + "\n" for w in good))


if __name__ == "__main__":
    c = {"government": 5000, "goverment": 20, "govermnent": 20, "governments": 900, "hotel": 5000, "hostel": 60}
    assert likely_typos(["goverment", "governments", "hostel"], c) == {"goverment"}
    a = sys.argv[1:]
    main(*a[:4], *(int(x) for x in a[4:]))
