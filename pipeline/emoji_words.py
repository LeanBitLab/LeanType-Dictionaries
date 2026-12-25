#!/usr/bin/env python3
"""Emoji word list of one language, in the format the keyboard reads (word -> emoji shortcuts).
Same method as HeliBoard's emoji dictionaries: CLDR annotations (Unicode-3.0) for the words, Signal's emoji search
index (AGPL-3.0) for popularity, and the very common words of our own list are not taken from longer phrases.
Usage: emoji_words.py LANG MAIN.combined OUT.combined     (exit 3: CLDR has no annotations for LANG)"""
import json, os, re, sys, time, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import web

CACHE = os.path.join(os.environ.get("LDICT_DATA", os.path.expanduser("~/ldict-data")), "emoji")
GH = "https://raw.githubusercontent.com"
CLDR_NAMES = {"iw": "he", "tl": "fil", "pt_BR": "pt", "en_US": "en", "nb": "no"}
MAX_F, MAX_SHORTCUTS, MAX_PER_WORD, TOP_WORDS = 20, 18, 300, 50
SKIN = re.compile("[\U0001F3FB-\U0001F3FF]")


def fetch(url):
    """Cached download, None if the file does not exist. Any other failure stops the build."""
    path = os.path.join(CACHE, re.sub(r"\W+", "_", url.split("://")[1]))
    if not os.path.exists(path):
        try:
            data = web(url)
        except urllib.error.HTTPError as e:
            if e.code != 404: raise
            return None
        os.makedirs(CACHE, exist_ok=True)
        with open(path + ".part", "wb") as f: f.write(data)
        os.replace(path + ".part", path)
    return open(path, encoding="utf-8").read()


def need(url):
    text = fetch(url)
    if text is None: sys.exit(f"missing {url}")
    return text


def fully_qualified():
    """emoji without the variation selector -> the fully qualified form"""
    out = {}
    for line in need("https://unicode.org/Public/emoji/latest/emoji-test.txt").splitlines():
        if "; fully-qualified" in line:
            e = "".join(chr(int(c, 16)) for c in line.split(";")[0].split())
            out[e.replace("️", "")] = e
    return out


def words(phrases, common):
    out = set()
    for p in phrases:
        parts = p.replace(",", "").split()
        out.update(w for w in parts if len(parts) == 1 or w not in common)
    return out


def build(annotations, signal, ranks, qualified, common):
    """annotations: CLDR {emoji: {default, tts}} dicts, signal: [{emoji, tags, rank}] -> {word: {emoji: rank}}"""
    d, names = {}, {}
    unranked = max(ranks.values()) + 1  # no usage data goes last, not in the middle
    for ann in annotations:
        for char, data in ann.items():
            e = qualified.get(char.replace("️", ""))
            if not e or SKIN.search(e): continue
            for w in words(data.get("default", []) + data.get("tts", []), common):
                d.setdefault(w, {})[e] = ranks.get(e, unranked)
            if "tts" in data: names[e] = " ".join(data["tts"][0].replace(",", "").split())
    for item in signal:
        e = item["emoji"]
        for w in words(item["tags"], common):
            d.setdefault(w, {})[e] = item.get("rank") or ranks.get(e, unranked)
    for e, name in names.items(): d.setdefault(name, {})[e] = 0  # an emoji is the first match for its own name
    return d


def cldr_locales(lang):
    """CLDR folders to read, the language first: a region only lists what differs from it"""
    name = CLDR_NAMES.get(lang, lang)
    if name.endswith("_ZZ"): return [name[:-3] + "-Latn"]  # romanised: the base language is in another script
    name = name.replace("_", "-")
    return list(dict.fromkeys([name.split("-")[0], name]))


def combined(lang, d, max_rank, now):
    freq = lambda r: max(1, int(MAX_F - r * MAX_F / max_rank))
    yield f"dictionary=emoji:{lang.lower()},description=Emoji,locale={lang},date={now},version=1"
    for w, found in sorted(d.items()):
        if len(found) > MAX_PER_WORD or "=" in w or w in ("1", "-1", "11"): continue
        yield f" word={w[:47]},f={freq(sum(found.values()) / len(found))},not_a_word=true"
        for e, r in sorted(found.items(), key=lambda x: x[1])[:MAX_SHORTCUTS]:
            yield f"  shortcut={e},f={freq(r)}"


def main(lang, main_list, out):
    locales = cldr_locales(lang)
    base = f"{GH}/unicode-org/cldr-json/main/cldr-json"
    annotations = []
    for loc in locales:
        for folder, key in (("cldr-annotations-full/annotations", "annotations"),
                            ("cldr-annotations-derived-full/annotationsDerived", "annotationsDerived")):
            text = fetch(f"{base}/{folder}/{loc}/annotations.json")
            if text: annotations.append(json.loads(text)[key].get("annotations", {}))
    if not any(annotations): sys.exit(3)
    signal_url = f"{GH}/signalapp/emoji-search-index/main/data/"
    ranks = {x["emoji"]: x["rank"] for x in json.loads(need(signal_url + "en.json")) if x.get("rank")}  # 0: no data
    signal = json.loads(fetch(f"{signal_url}{locales[0]}.json") or "[]")
    common = []
    with open(main_list, encoding="utf-8") as f:
        for line in f:
            if line.startswith(" word="):
                w, f_ = line[6:].split(",")[:2]
                common.append((int(f_.split("=")[1]), w))
    common = {w for _, w in sorted(common, reverse=True)[:TOP_WORDS]}
    d = build(annotations, signal, ranks, fully_qualified(), common)
    lines = list(combined(lang, d, max(ranks.values()), int(time.time())))
    with open(out, "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    print(f"emoji {lang}: {sum(x.startswith(' word=') for x in lines)} words")


def demo():
    d = build([{"❤": {"default": ["love", "the heart"], "tts": ["red heart"]}, "👍🏻": {"default": ["ok"]}}],
              [], {"❤️": 2}, {"❤": "❤️", "👍🏻": "👍🏻"}, {"the"})
    assert d["love"] == {"❤️": 2} and "the" not in d and d["red heart"] == {"❤️": 0} and "ok" not in d
    fire = build([{"🔥": {"default": ["flame"], "tts": ["fire"]}, "🧯": {"default": ["fire"]}}], [], {"x": 9}, {"🔥": "🔥", "🧯": "🧯"}, set())
    assert cldr_locales("de_CH") == ["de", "de-CH"] and cldr_locales("hi_ZZ") == ["hi-Latn"] and cldr_locales("iw") == ["he"]
    assert fire["fire"] == {"🧯": 10, "🔥": 0}  # the name goes first and keeps the other matches
    out = list(combined("en", d, 1000, 0))
    assert " word=love,f=19,not_a_word=true" in out and "  shortcut=❤️,f=19" in out


if __name__ == "__main__":
    demo() if sys.argv[1:] == ["--test"] else main(*sys.argv[1:])
