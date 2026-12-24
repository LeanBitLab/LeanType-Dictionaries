#!/usr/bin/env python3
"""Write LICENSES/<lang>.md (sources and licences of each built dictionary) from what the build recorded. Facts only."""
import glob, os, re, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.environ.get("LDICT_DATA") or os.path.expanduser("~/ldict-data")
REPO = "https://codeberg.org/Helium314/aosp-dictionaries/src/branch/main/wordlists"
def read(p): return open(p, encoding="utf-8").read().strip() if os.path.exists(p) else ""
langs = sys.argv[1:] or sorted(os.path.basename(p)[:-9] for p in glob.glob(f"{D}/arms/*_mainfull"))
extra = {}   # a language can have several second sources
for x in read(f"{D}/pipeline/extra_sources.tsv").split("\n"):
    if x and not x.startswith("#"): extra[x.split("\t")[0]] = extra.get(x.split("\t")[0], "") + x.split("\t")[1] + " "
SECOND = {"/wura/": "Castorini WURA passages (HuggingFace castorini/wura) | {} | Apache 2.0",
          "/MADLAD-400/": "MADLAD-400 clean (HuggingFace allenai/MADLAD-400) | {} | ODC-BY 1.0, CC BY 4.0",
          "/IndicCorpV2/": "AI4Bharat IndicCorpV2 (HuggingFace ai4bharat/IndicCorpV2) | {} | CC0"}
def case_list(flag):   # the languages build_lang.sh sets this flag for
    return re.search(rf"in ([\w|]+)\) {flag}=1", read(f"{D}/pipeline/build_lang.sh"))[1].split("|")
WIKIONLY, NOWIKI = case_list("wikionly"), case_list("nowiki")
missing = []
for l in langs:
    name, gaps = read(f"{R}/ref/{l}.name"), read(f"{R}/ref/{l}.gaps")
    wiki = "| Wikipedia (word counts only, no text) | {} | CC BY-SA 4.0 |\n"
    rows = ["| C4 (allenai/c4), web text | word frequencies and word pairs | ODC-BY 1.0, Common Crawl terms of use |\n",
            "| Tatoeba sentences | testing, list of words in real use | CC BY 2.0 FR |\n"]
    if name.startswith("own-"):
        rows.insert(0, wiki.format("the word list (words seen in C4 and also in Wikipedia or a second source)" if l in extra else "the word list (words seen in both C4 and Wikipedia)"))
        base = "No third-party word list."
        if l in extra: rows[1:1] = ["| " + t.format("second check for the word list (word counts only, no text)") + " |\n" for k, t in SECOND.items() if k in extra[l]]
        if os.path.exists(f"{R}/ref/{l}.offensive"): rows.append("| LDNOOBW word list | marks offensive words | CC BY 4.0 |\n")
    elif name:
        base = f"Word list: [{name}]({REPO}/{name}.source) from Helium314/aosp-dictionaries, source lists stated as CC BY 4.0."
    else:
        base = "Word list: TO CHECK (the build did not record which list was used)."; missing.append(l)
    if l in WIKIONLY:   # not built from C4: the article text is the corpus
        rows = [r for r in rows if not r.startswith(("| C4 ", "| Wikipedia (word counts only")) or ("Wikipedia" in r and "gap" in r)]
        if l not in NOWIKI:
            rows.insert(0, "| Wikipedia article text (counts only, no text) | {} | CC BY-SA 4.0 |\n".format(
                "the word list, word frequencies and word pairs" if name.startswith("own-") else "word frequencies and word pairs"))
    if "_" in l: rows.insert(0, f"| Hunspell dictionaries (wooorm/dictionaries) | yes/no checks to swap regional spellings; no words copied | see that repository, per language |\n")
    if gaps: rows.append(wiki.format("extra frequent words the list lacked"))
    if os.path.exists(f"{R}/hunspell/{l}.dic"): rows.append("| Hunspell dictionary (wooorm/dictionaries) | yes/no check when removing English words; no words copied | see that repository, per language |\n")
    checked = re.match(r"# .*confirmed by: (.+)", read(f"{D}/additions/{l}.txt"))   # first line written by tools/make_additions.py
    if checked: rows.append(f"| {checked[1].split(' | ')[0]} | yes/no check of extra words from our own text; no words copied | {checked[1].split(' | ')[1]} |\n")
    if l in "ak bem cv dag dru ee gaa ki lg ln mhr mns mwl sc xdq".split(): rows.append("| FineWeb2 (HuggingFaceFW/fineweb-2) | web text for word and next-word counts | ODC-By 1.0 |\n")
    rows.append("| Unicode CLDR annotations (unicode-org/cldr-json) | emoji words | Unicode-3.0 |\n| Signal emoji search index (signalapp/emoji-search-index) | emoji words and popularity | AGPL-3.0 |\n")
    open(f"{D}/LICENSES/{l}.md", "w", encoding="utf-8").write(
        f"# {l}: sources and licences\n\n{base}\n\n| source | used for | licence |\n|---|---|---|\n" + "".join(rows) +
        "\nThe scripts in this repository are GPL-3.0. The dictionary files keep the terms of the sources above, which require attribution. Not legal advice.\n")
print(len(langs), "files written; word list not recorded for:", " ".join(missing) or "none")
