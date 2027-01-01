"""Self-check of own_list.py and dialect.py: a word people really use stays even when English uses it more (bs, sk: to), other English words go."""
import os, runpy, shutil, sys, tempfile
P = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, P)
import english

def run(keep, fill, more={}):
    with tempfile.TemporaryDirectory() as t:
        for d in ("pipeline", "arms/en_mainfull", "data/bs/counts3", "data/bs/wiki"): os.makedirs(f"{t}/{d}")
        shutil.copy(f"{P}/own_list.py", f"{t}/pipeline"); out = f"{t}/out.combined"
        open(f"{t}/arms/en_mainfull/ours.combined", "w").write(" word=to,f=250\n word=the,f=250\n")
        for f in ("counts3", "wiki"): open(f"{t}/data/bs/{f}/vocab.tsv", "w").write("je\t100000\nto\t1000\nthe\t1000\nkuća\t900\n" + more.get(f, ""))
        if fill: open(out, "w").write("dictionary=main:bs\n word=je,f=200\n")
        english.native_use = lambda lang: (keep, set())
        sys.argv = ["own_list.py", "bs", out] + ["--fill"] * fill
        try: runpy.run_path(f"{t}/pipeline/own_list.py")
        except SystemExit as e: assert not e.code, e
        return {x.split("=")[1].split(",")[0] for x in open(out, encoding="utf-8") if x.startswith(" word=")}

for fill in (False, True):
    assert run({"to"}, fill) == {"je", "to", "kuća"}, fill
    assert run(set(), fill) == {"je", "kuća"}, fill   # control: without the sentences both are taken for English
    only_c4 = {"counts3": "usap\t500\nlima\t500\n"}
    assert run({"to"}, fill, only_c4 | {"wiki": "mag-usap\t50\n"}) >= {"usap"}, fill
    assert not {"usap", "lima"} & run({"to"}, fill, only_c4), fill   # control: not seen in Wikipedia at all

def regional():
    words = "sexta-feira facto facto-base rara-vez casa".split()
    with tempfile.TemporaryDirectory() as t:
        for d in ("pipeline", "data/pt_BR/counts3", "data/pt_BR/tok"): os.makedirs(f"{t}/{d}")
        shutil.copy(f"{P}/dialect.py", f"{t}/pipeline"); out = f"{t}/out.combined"; open(f"{t}/data/pt_BR/tok/caps.tsv", "w").close()
        open(f"{t}/data/pt_BR/counts3/vocab.tsv", "w").write("sexta-feira\t90\nfacto\t9\nfacto-base\t9\nrara-vez\t1\ncasa\t90\n")
        open(out, "w").write("dictionary=main:pt\n" + "".join(f" word={w},f=20\n" for w in words))
        english.spelled = lambda lang, ws: {"pt": set(ws), "pt_BR": {"casa"} & set(ws), "en": set()}[lang]
        sys.argv = ["dialect.py", "pt_BR", out]; runpy.run_path(f"{t}/pipeline/dialect.py")
        return {x.split("=")[1].split(",")[0] for x in open(out, encoding="utf-8") if x.startswith(" word=")}

assert regional() == {"sexta-feira", "casa"}   # controls: a European spelling inside, and a word Brazilian text does not use
print("ok")
