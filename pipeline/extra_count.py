#!/usr/bin/env python3
"""Word counts of plain text on stdin (one sentence per line) into OUT.tsv, words seen at least twice.
Usage: ... | extra_count.py OUT.tsv   |   extra_count.py --test"""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import WORD, nfc, foreign
W = re.compile(WORD)
if sys.argv[1] == "--test":
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, __file__, f"{d}/v"], input="Kot kot. Ala\nkot ma\n", text=True, check=True)
        assert open(f"{d}/v").read() == "kot\t3\n"
        text = "부산 출장안마 출장샵\n그는 부산 출장 중이다\n부산 출장 토토로\n"
        subprocess.run([sys.executable, __file__, f"{d}/v"], input=text, text=True, check=True, env={**os.environ, "LDICT_LANG": "ko"})
        assert open(f"{d}/v").read() == "부산\t2\n출장\t2\n"   # the advertising line is not counted
        text = "что это такое\nбул китеп жана бул үй\n"
        subprocess.run([sys.executable, __file__, f"{d}/v"], input=text + text, text=True, check=True, env={**os.environ, "LDICT_LANG": "ky"})
        assert "бул\t4" in open(f"{d}/v").read() and "что" not in open(f"{d}/v").read()
        for lang, good, bad in [("ky", "мага китеп бер жана сен бер\n", "Казан өчен булган эш\n"), ("ceb", "ang balay sa among lungsod\n", "sang tawo kag balay\nGeonames lungsod sa palibot\n")]:
            subprocess.run([sys.executable, __file__, f"{d}/v"], input=(good + bad) * 2, text=True, check=True, env={**os.environ, "LDICT_LANG": lang})
            assert {x.split("\t")[0] for x in open(f"{d}/v")} == set(good.split()), lang   # neighbour languages and robot articles are not counted
        ads = "porno gratis videos porno\n" + "casino online " * 5 + "\nLorem ipsum dolor sit amet\n"
        fair = "la policía cerró una red de porno en la ciudad\n" + "het slot van de deur\n" * 6 + "el casino de la ciudad\nla comunidad gay celebra el día del orgullo gay\n"
        subprocess.run([sys.executable, __file__, f"{d}/v"], input=(fair + ads) * 2, text=True, check=True, env={**os.environ, "LDICT_LANG": "es"})
        got = dict(x.rstrip("\n").split("\t") for x in open(f"{d}/v"))
        assert (got["porno"], got["casino"], got["slot"], got["gay"]) == ("2", "2", "12", "4") and not {"gratis", "online", "ipsum"} & set(got), got
        text = "출장 만족도 조사 결과\n해외 출장 오피스 안내\n바카라 크리스털 와인잔\n먹튀 논란 선수\n바카라사이트 추천\n"
        subprocess.run([sys.executable, __file__, f"{d}/v"], input=text + text, text=True, check=True, env={**os.environ, "LDICT_LANG": "ko"})
        kept = open(f"{d}/v").read()
        assert all(x in kept for x in ("만족도", "오피스", "크리스털", "먹튀")) and "추천" not in kept, kept
    print("ok"); sys.exit()
sys.stdin.reconfigure(encoding="utf-8", errors="replace")
c = collections.Counter()
for line in sys.stdin:
    if not foreign(line): c.update(w.lower() for w in W.findall(nfc(line.replace("’", "'"))))
with open(sys.argv[1], "w", encoding="utf-8") as o:
    for w, n in c.most_common():
        if n >= 2: o.write(f"{w}\t{n}\n")
print("tokens", sum(c.values()), "types", len(c))
