"""One word pattern for every corpus step: a letter followed by letters, combining marks (Bengali/Devanagari vowel signs,
Arabic harakat, decomposed Vietnamese) and zero-width (non-)joiners (Persian). Text must be NFC-normalized first."""
import collections, http.client, os, re, sys, unicodedata
_M = "".join(chr(c) for c in range(sys.maxunicode + 1) if unicodedata.category(chr(c))[0] == "M")
_PART = rf"[^\W\d_](?:[^\W\d_]|[{_M}‌‍])*"
# punctuation that is part of a word: apostrophe, Catalan middle dot (col·legi), quote marks inside Hebrew abbreviations (צה"ל)
_JOIN = r"""(?:'|(?<=[lL])·(?=[lL])|(?<=[א-ת])["'](?=[א-ת]))"""
# languages that write everyday words with a hyphen (Romanian s-a, m-am): without it these words count as never seen
HYPHENATED = {"bg", "ca", "ceb", "fr", "ga", "id", "kk", "ms", "pt", "ro", "ru", "tl"}
def word_pattern(lang):
    join = rf"(?:-|{_JOIN})" if lang.split("_")[0] in HYPHENATED else _JOIN
    return rf"{_PART}(?:{join}{_PART})*"
WORD = word_pattern(os.environ.get("LDICT_LANG", ""))
# NFC splits the Bengali letters ড় ঢ় য় (composition exclusions); word lists and keyboards use the single characters
_BN = (("\u09a1\u09bc", "\u09dc"), ("\u09a2\u09bc", "\u09dd"), ("\u09af\u09bc", "\u09df"))
# older Malayalam text spells the final consonants (chillu) as consonant + virama + joiner; keyboards type the single letter
_ML = tuple((c + "\u0d4d\u200d", chr(0x0d7a + i)) for i, c in enumerate("\u0d23\u0d28\u0d30\u0d32\u0d33\u0d15"))
def nfc(s):
    s = unicodedata.normalize("NFC", s)
    for pair, one in _BN + _ML: s = s.replace(pair, one)
    s = s.replace("\u05f4", '"').replace("\u05f3", "'")   # Hebrew gershayim/geresh as typed on keyboards
    return s
assert nfc("\u0d1e\u0d3e\u0d28\u0d4d\u200d") == "\u0d1e\u0d3e\u0d7b"
def lower(w, lang=os.environ.get("LDICT_LANG", "")):
    """str.lower(), except that Turkish dotted and dotless i keep their own lower case."""
    if lang in ("tr", "az"): w = w.replace("\u0130", "i").replace("I", "\u0131")
    return w.lower()
def lower_twins(words, caps_file, lang):
    """(Capital, lower) for words the list only has capitalised although the web mostly writes them in lower case mid-sentence."""
    limit = 0.2 if lang.split("_")[0] == "de" else 0.5   # German nouns are written with a capital
    forms = collections.Counter(lower(w, lang) for w in words); stats = {}
    for line in open(caps_file, encoding="utf-8"):
        w, n, c = line.rstrip("\n").split("\t"); stats[w] = (int(n), int(c))
    out = []
    for w in words:
        lw = lower(w, lang); n, c = stats.get(lw, (0, 0))
        # only a plain leading capital: apostrophe words (L'Europe) and inner capitals (iPad) stay as listed
        if len(w) > 1 and w.isalpha() and w != lw and w[1:] == lower(w[1:], lang) and forms[lw] == 1 and n >= 10 and c / n < limit:
            out.append((w, lw))
    return out
# Tatoeba code per dictionary language
TAT = dict(x.split(":") for x in "af:afr am:amh ar:ara bg:bul bn:ben ca:cat ceb:ceb cs:ces da:dan de:deu en:eng eo:epo es:spa et:est fa:pes fi:fin fr:fra ga:gle gl:glg hi:hin hu:hun id:ind is:isl it:ita iw:heb kk:kaz lt:lit lv:lvs mg:mlg ne:npi nl:nld pl:pol pt:por ro:ron ru:rus sk:slk sl:slv sv:swe tr:tur uk:ukr vi:vie az:aze be:bel el:ell eu:eus gu:guj ha:hau hy:hye ig:ibo ka:kat kn:kan ko:kor ky:kir la:lat lb:ltz mk:mkd ml:mal mn:mon mr:mar ms:zsm nb:nob si:sin sr:srp st:sot sw:swh ta:tam te:tel tl:tgl ur:urd uz:uzb yo:yor zu:zul bs:bos ckb:ckb cv:chv dag:dag ee:ewe hr:hrv kab:kab ki:kik lg:lug ln:lin mhr:mhr mwl:mwl nn:nno pms:pms sc:srd tok:tok ak:twi bem:bem dru:dru gaa:gaa mns:mns xdq:xdq".split())
def web(url, tries=5, wait=15):
    """The bytes at url. A missing file (404) raises at once, a busy or dropped server is asked again; the last failure raises."""
    import time, urllib.error, urllib.request
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(url, timeout=120) as r: return r.read()
        except urllib.error.HTTPError as e:
            if not left or e.code not in (429, 500, 502, 503, 504): raise
        except (OSError, http.client.HTTPException):
            if not left: raise
        time.sleep(wait)
def tatoeba(lang, limit=100000):
    """Sentences of the language, streamed from Tatoeba (human-written, clean); nothing is stored."""
    import bz2, io
    t = TAT[lang]
    with io.BytesIO(web(f"https://downloads.tatoeba.org/exports/per_language/{t}/{t}_sentences.tsv.bz2")) as r:
        for i, line in enumerate(bz2.open(r, "rt", encoding="utf-8")):
            if i == limit: return
            yield [lower(w, lang) for w in re.findall(WORD, nfc(line.rstrip("\n").split("\t")[-1]).replace("\u2019", "'"))]

if __name__ == "__main__":
    assert lower("I\u0130S", "tr") == "\u0131is" and lower("IS", "en") == "is"
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".tsv") as t:
        t.write("page\t100\t20\nparis\t100\t90\nipad\t100\t10\n"); t.flush()
        assert lower_twins(["Page", "Paris", "iPad"], t.name, "ga") == [("Page", "page")] and lower_twins(["Page"], t.name, "de") == []
    for s in ["বাংলা ভাষা", "नेपाली भाषा", "می‌شود", "tiếng Viẹt", "don't stop"]:
        assert re.findall(WORD, nfc(s)) == nfc(s).split(" "), s
    assert nfc("\u09b9\u09df") == nfc("\u09b9\u09af\u09bc") == "\u09b9\u09df"
    for text, want in [('צה"ל ו"שלום" בע״מ', ['צה"ל', 'ו"שלום', 'בע"מ']), ('"שלום" col·legi a · b say "hi"', ['שלום', 'col·legi', 'a', 'b', 'say', 'hi'])]:
        assert re.findall(WORD, nfc(text)) == want, (text, re.findall(WORD, nfc(text)))
    hyphens = "- M-am dus într-o casă - s-a -i 1-a"
    assert re.findall(word_pattern("ro"), hyphens) == ["M-am", "dus", "într-o", "casă", "s-a", "i", "a"]
    assert re.findall(word_pattern("en"), "s-a") == ["s", "a"]
    assert re.findall(WORD, "abc123_def") == ["abc", "def"]; print("ok")
# web text labelled as one language holds pages of a neighbour in the same script; two of its common words mark such a page
_RU = {"что", "это", "как", "или", "если", "также", "только", "который", "которые", "был", "было"}
_TT = {"өчен", "дип", "белән", "һәм", "булган", "буенча", "түгел", "бик", "аның", "кебек", "иде"}   # Tatar, none of them Kyrgyz
_HIL = {"kag", "sang", "gid", "indi", "ini", "sini", "ukon", "subong"}   # Hiligaynon, none of them Cebuano
_NSO = {"gore", "tša", "yeo", "jaaka", "gago", "ditiro", "bjalo", "bjale"}   # Northern Sotho and Tswana, none of them Southern Sotho
OTHER = {"am": {"ኣብ", "እዩ", "ናይ", "ድማ", "እዚ", "እያ", "እዮም", "ኣለዎ"}, "ky": _RU | _TT, "ceb": _HIL, "st": _NSO, "mhr": _RU, "cv": _RU}.get(os.environ.get("LDICT_LANG"), set())
# gambling and escort advertising, a large share of Korean web text; one of these terms marks the page, the plain words (출장 business trip, 바카라 also a glass maker) do not
SPAM = {"ko": re.compile(r"출장\s?(?:안마|샵|업소|마사지|맛사지|만남|최강|만족(?!도)|몸매|오피(?!스)|아가씨|여대생)|콜걸|오피걸|대딸방|바카라\s?(?:사이트|게임|추천|주소|아바타|하는)|릴게임|아바타게임|야마토게임|먹튀\s?(?:검증|사이트|카페|폴리스)"
    r"|카지노\s?(?:사이트|추천|주소|하는곳|게임|쿠폰)|(?:온라인|우리|더킹|솔레어|코인|예스)\s?카지노|(?:사설|안전)\s?토토|토토\s?(?:사이트|추천)"),
    # copies of the place articles that a program wrote for the Cebuano Wikipedia, all from one template
    "ceb": re.compile(r"\boldid\b|\bGeonames\b")}.get(os.environ.get("LDICT_LANG"))
# advertising that gets into the web text of every language: it made "porno" the 25th most common Spanish word. Counted per page and
# against its length, so that an article about these subjects stays; "gay", "slot" (Dutch lock, Danish castle) are not on the lists
ADULT = re.compile(r"\b(?:porn\w*|порн\w*|xxx|milfs?|blowjobs?|hentai|escorts?|gangbang|creampie|camgirls?|webcamsex|sexcam\w*|putas|knull\w*|viagra|cialis|levitra|kamagra|dildos?)\b", re.I)
SEX = re.compile(r"\b(?:sexe?|sexo|seks|секс\w*|sexy|anal|nude|naked|bdsm|fuck\w*|erotic\w*|erotik\w*)\b", re.I)
CASINO = re.compile(r"\b(?:casinos?|казино|jackpot|slots|roulette|poker|blackjack|judi|togel|bahis)\b", re.I)
_AD = "porn порн xxx milf blowjob hentai escort gangbang creampie camgirl webcamsex sexcam putas knull viagra cialis levitra kamagra dildo sex seks секс anal nude naked bdsm fuck erotic erotik casino казино jackpot slots roulette poker blackjack judi togel bahis".split()
def advert(text):
    low = text.lower()
    if "lorem ipsum" in low: return True
    if not any(w in low for w in _AD): return False   # plain search first: the patterns alone took 4 minutes on the largest corpus
    n = text.count(" ") + 1; hard = len(ADULT.findall(text)); sex = hard + len(SEX.findall(text)); casino = len(CASINO.findall(text))
    return (hard >= 2 and sex >= 0.004 * n) or (sex >= 5 and sex >= 0.02 * n) or (casino >= 5 and casino >= 0.015 * n)
def foreign(text):
    if (SPAM and SPAM.search(text)) or advert(text): return True
    return bool(OTHER) and sum(w in OTHER for w in re.findall(WORD, text)) >= 2
