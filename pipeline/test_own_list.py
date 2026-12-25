"""Self-check of own_list.py: a word people really use stays even when English uses it more (bs, sk: to), other English words go."""
import os, runpy, shutil, sys, tempfile
P = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, P)
import english

def run(keep, fill):
    with tempfile.TemporaryDirectory() as t:
        for d in ("pipeline", "arms/en_mainfull", "data/bs/counts3", "data/bs/wiki"): os.makedirs(f"{t}/{d}")
        shutil.copy(f"{P}/own_list.py", f"{t}/pipeline"); out = f"{t}/out.combined"
        open(f"{t}/arms/en_mainfull/ours.combined", "w").write(" word=to,f=250\n word=the,f=250\n")
        for f in ("counts3", "wiki"): open(f"{t}/data/bs/{f}/vocab.tsv", "w").write("je\t100000\nto\t1000\nthe\t1000\nkuća\t900\n")
        if fill: open(out, "w").write("dictionary=main:bs\n word=je,f=200\n")
        english.native_use = lambda lang: (keep, set())
        sys.argv = ["own_list.py", "bs", out] + ["--fill"] * fill
        try: runpy.run_path(f"{t}/pipeline/own_list.py")
        except SystemExit as e: assert not e.code, e
        return {x.split("=")[1].split(",")[0] for x in open(out, encoding="utf-8") if x.startswith(" word=")}

for fill in (False, True):
    assert run({"to"}, fill) == {"je", "to", "kuća"}, fill
    assert run(set(), fill) == {"je", "kuća"}, fill   # control: without the sentences both are taken for English
print("ok")
