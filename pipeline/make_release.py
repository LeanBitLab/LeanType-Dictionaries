#!/usr/bin/env python3
"""Package built languages into dist/ with the new manifest.json and release notes. Uploads nothing.
Usage: make_release.py LANG... [--manifest manifest.json] [--repo OWNER/NAME] [--out dist] [--skipped "LANG ..."] [--check-links]
The manifest lists every language ever released. Languages not named keep their entry (and their link into an older release)."""
import argparse, hashlib, json, os, sys, urllib.request, zipfile
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIERS = {"lite": "35", "full": "60"}
APP_LOCALE = {"en": "en-US", "iw": "he"}

def languages():
    return {f[0]: f[1] for f in (x.rstrip("\n").split("\t") for x in open(f"{D}/languages.tsv", encoding="utf-8"))}

def release(langs, old, repo, out, src, skipped=()):
    """Writes the files of langs into out and returns the new manifest."""
    n = old.get("release", 0) + 1; entries = dict(old.get("languages", {})); names = languages()
    base = f"https://github.com/{repo}/releases/download/v{n}"
    os.makedirs(out, exist_ok=True)
    def entry(path):
        data = open(path, "rb").read()
        return {"url": f"{base}/{os.path.basename(path)}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    for l in langs:
        v = entries.get(l, {}).get("version", 0) + 1
        files = {}
        for tier, arm in TIERS.items():
            path = f"{out}/{l}-{tier}-v{v}.zip"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                z.write(f"{src}/{l}_mainfull/main_{l}.dict", "main.dict")
                emoji = f"{src}/{l}_mainfull/emoji_{l}.dict"  # not every language has emoji names
                if os.path.exists(emoji): z.write(emoji, "emoji.dict")
                for ext in ("header", "body"): z.write(f"{src}/{l}{arm}/main_{l}/main_{l}/main_{l}.{ext}", f"ngram.dict.{ext}")
            files[tier] = entry(path)
        st = f"{src}/{l}.status"
        cov = open(f"{src}/{l}.coverage").read().strip() if os.path.exists(f"{src}/{l}.coverage") else ""
        entries[l] = {"name": names[l], "locale": APP_LOCALE.get(l, l.replace("_", "-")), "version": v, "release": n,
                      "status": open(st).read().strip().lower() if os.path.exists(st) else "beta",
                      **({"coverage": float(cov)} if cov else {}),
                      "words": sum(x.startswith(" word=") for x in open(f"{src}/{l}_mainfull/ours.combined", encoding="utf-8")),
                      "license": f"https://github.com/{repo}/blob/main/LICENSES/{l}.md", "files": files}
    manifest = {"schema": 1, "release": n, "languages": dict(sorted(entries.items()))}
    json.dump(manifest, open(f"{out}/manifest.json", "w"), indent=1)
    open(f"{out}/notes.md", "w", encoding="utf-8").write(notes(manifest, old, langs, skipped))
    return manifest

def notes(m, old, updated, skipped):
    prev = old.get("languages", {}); lines = []
    for l in updated:
        e = m["languages"][l]
        if l in prev: lines.append(f"- {e['name']}: v{prev[l]['version']} -> v{e['version']}, {e['words'] - prev[l]['words']:+,} words")
        else: lines.append(f"- {e['name']}: new, {e['words']:,} words")
    out = [f"## Updated in v{m['release']}", "", *lines, ""]
    if skipped: out += ["Not updated (below the quality bar): " + ", ".join(skipped), ""]
    out += ["Packs for languages with emoji names also include an emoji dictionary (from release v3 on). LeanType installs it from the stable release after v4.4.2; older versions ignore it.", ""]
    out += ["## All dictionaries", "",
            "The files listed under Assets are only the updated ones. This table links every language.",
            "Download one file per language: lite, or full for more next-word suggestions.", "",
            "| language | version | lite | full |", "|---|---|---|---|"]
    for l, e in sorted(m["languages"].items(), key=lambda t: t[1]["name"]):
        mark = " **(updated)**" if l in updated else ""; beta = " (beta)" if e["status"] == "beta" else ""
        cells = [f"[{f['bytes'] / 1e6:.1f} MB]({f['url']})" for f in (e["files"][k] for k in ("lite", "full"))]
        out.append(f"| {e['name']}{beta}{mark} | v{e['version']} | " + " | ".join(cells) + " |")
    out += ["", "Sources and licences per language are in the LICENSES folder of this repository.", ""]
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("langs", nargs="*"); ap.add_argument("--manifest", default=f"{D}/manifest.json")
    ap.add_argument("--repo", default="LeanBitLab/LeanType-Dictionaries"); ap.add_argument("--out", default=f"{D}/dist")
    ap.add_argument("--skipped", default=""); ap.add_argument("--check-links", action="store_true")
    a = ap.parse_args()
    if not a.langs: sys.exit("nothing to release")
    old = json.load(open(a.manifest)) if os.path.exists(a.manifest) else {}
    m = release(a.langs, old, a.repo, a.out, f"{D}/arms", a.skipped.split())
    if a.check_links:   # unchanged languages point into older releases: those files must still be there
        for l, e in m["languages"].items():
            if l in a.langs: continue
            for f in e["files"].values():
                with urllib.request.urlopen(urllib.request.Request(f["url"], method="HEAD"), timeout=60) as r:
                    if r.status != 200: sys.exit(f"broken link {f['url']}")
    print(f"release v{m['release']}: {len(a.langs)} updated, {len(m['languages'])} listed")

if __name__ == "__main__": main()
