#!/usr/bin/env python3
"""Checks versioning, kept links and the notes table of make_release.py with two tiny fake languages."""
import os, tempfile, zipfile
from make_release import release
with tempfile.TemporaryDirectory() as t:
    for l in ("de", "fr"):
        for d, files in ((f"{l}_mainfull", {f"main_{l}.dict": "m", "ours.combined": "dictionary=x\n word=a,f=1\n"}),
                         *((f"{l}{n}/main_{l}/main_{l}", {f"main_{l}.header": "h", f"main_{l}.body": "b"}) for n in ("35", "60"))):
            os.makedirs(f"{t}/{d}")
            for name, text in files.items(): open(f"{t}/{d}/{name}", "w").write(text)
    one = release(["de", "fr"], {}, "o/r", f"{t}/out1", t)
    two = release(["de"], one, "o/r", f"{t}/out2", t, ["ar"])
    assert two["release"] == 2 and two["languages"]["de"]["version"] == 2
    assert two["languages"]["fr"] == one["languages"]["fr"] and "/v1/fr-full-v1.zip" in two["languages"]["fr"]["files"]["full"]["url"]
    assert sorted(f for f in os.listdir(f"{t}/out2") if f.startswith(("de", "fr"))) == ["de-full-v2.zip", "de-lite-v2.zip", "de-main-v2.dict"]
    assert zipfile.ZipFile(f"{t}/out2/de-full-v2.zip").namelist() == ["ngram.dict.header", "ngram.dict.body"]
    n = open(f"{t}/out2/notes.md").read()
    assert "German: v1 -> v2, +0 words" in n and "French (beta) | v1" in n and "German (beta) **(updated)** | v2" in n and "quality bar): ar" in n
print("ok")
