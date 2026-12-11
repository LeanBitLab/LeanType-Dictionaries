#!/usr/bin/env python3
"""Rewrites the language table of README.md from languages.tsv, manifest.json and docs/COVERAGE.tsv."""
import csv, json, re
from pathlib import Path

D = Path(__file__).resolve().parent.parent
START, END = "<!-- languages:start -->", "<!-- languages:end -->"
ICONS = {"ready": "✅ ready", "beta": "🧪 beta"}


def table():
    published = {l["name"]: l for l in json.loads((D / "manifest.json").read_text())["languages"].values()}
    coverage = {r["lang"]: r["covered_%"] for r in csv.DictReader((D / "docs/COVERAGE.tsv").open(), delimiter="\t")}
    rows = [line.split("\t") for line in (D / "languages.tsv").read_text(encoding="utf-8").splitlines() if line.strip()]
    names = {r[1] for r in rows}
    unknown = set(published) - names
    assert not unknown, f"in the manifest but not in languages.tsv: {unknown}"
    out, counts = [], {"ready": 0, "beta": 0, "held": 0}
    for code, name, *_ in sorted(rows, key=lambda r: r[1]):
        entry = published.get(name)
        status = entry["status"] if entry else "held"
        counts[status] += 1
        percent = entry.get("coverage") if entry else None   # the manifest of a release is newer than COVERAGE.tsv
        covered = f"{percent}%" if percent is not None else f"{coverage[code]}%" if code in coverage else "-"
        words = f"{entry['words']:,}" if entry else "-"
        version = f"v{entry['version']}" if entry else "-"
        out.append(f"| {name} | {ICONS.get(status, '⏳ not released yet')} | {version} | {words} | {covered} |")
    summary = f"{counts['ready']} ready, {counts['beta']} beta, {counts['held']} not released yet."
    return "\n".join([summary, "", "| language | status | version | words | coverage |", "|---|---|---|---|---|", *out])


readme = D / "README.md"
text = readme.read_text(encoding="utf-8")
assert START in text and END in text, "README.md lost its table markers"
readme.write_text(re.sub(f"{START}.*{END}", lambda _: f"{START}\n{table()}\n{END}", text, flags=re.S), encoding="utf-8")
