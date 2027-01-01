#!/usr/bin/env python3
"""Which languages changed since BASE (the tag of the last published release), as codes for the build workflow.
Usage: plan.py BASE   (prints codes, "all", or nothing)  |  plan.py --test"""
import ast, re, subprocess, sys

# these run around the build and do not change what is in a dictionary
NOT_BUILD = re.compile(r"pipeline/(plan|make_release|make_licenses|readme_table|test_release|test_web|test_own_list|counts_key|score_replay|replay_summary|"
                       r"make_replay_lists|emoji_all|coverage|quality)\.\w+$|pipeline/(replay\w*|push_dev|watch)\.sh$|\.md$")


def shared(words):
    """words.py without its two per-language lines: the Tatoeba codes (they only change when a language is added, which
    languages.tsv already says) and the languages that count words with a hyphen"""
    return re.sub(r"(?m)^(TAT|HYPHENATED) = .*$", "", words)


def hyphenated(words):
    found = re.search(r"(?m)^HYPHENATED = (.*)$", words)
    return set(re.findall(r'"(\w+)"', found[1])) if found else set()


def rows(tsv):
    return {l.split("\t")[0]: l for l in tsv.splitlines() if l and not l.startswith("#")}


def meaning(path, text):
    """The file without what cannot change a dictionary: comments, layout, docstrings"""
    if path.endswith(".py"):
        tree = ast.parse(text)
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:]
        return ast.dump(tree)
    if path.endswith(".sh"):  # whole comment lines only: a "#" inside a line may be code
        return "\n".join(l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#"))
    return text


def users(path, new, build_sh):
    """The languages that run this script, None when it is all of them or we cannot tell"""
    ref = {l: (row.split("\t") + ["", ""])[2] for l, row in new.items()}
    wiki_only = set(re.search(r"case \$base in ([\w|]+)\) wikionly=1", build_sh)[1].split("|"))
    fineweb = {l for group in re.findall(r"([\w|]+)\) fw=[^;]", build_sh) for l in group.split("|")}
    own = {l for l in new if ref[l].startswith(("own-", "gaps-"))}
    only = {"pipeline/own_list.py": own, "pipeline/wiki_count.py": own | (wiki_only & new.keys()),
            "pipeline/fineweb_fetch.py": fineweb & new.keys(), "pipeline/dialect.py": {l for l in new if "_" in l}}
    return only.get(path)


def pick(changed, old_tsv, new_tsv, old_words, new_words, show=lambda path: None, build_sh=""):
    old, new = rows(old_tsv), rows(new_tsv)
    out = {l for l in new if old.get(l) != new[l]}
    for path in changed:
        hand = re.fullmatch(r"(?:additions|removals)/(\w+)\.txt", path)
        if hand:  # a language's list also applies to its regions
            out |= {l for l in new if hand[1] in (l, l.split("_")[0])}
        elif path == "pipeline/extra_sources.tsv" and show(path):
            a, b = (set(x for x in t.splitlines() if x and x[0] != "#") for t in show(path))
            out |= {x.split("\t")[0] for x in a ^ b} & new.keys()
        elif path == "pipeline/words.py":
            if shared(old_words) != shared(new_words): return ["all"]
            out |= {l for l in new if l.split("_")[0] in hyphenated(old_words) ^ hyphenated(new_words)}
        elif path.startswith(("pipeline/", "host/")) and not NOT_BUILD.search(path):
            before_after = show(path)  # None: added or deleted
            if before_after and meaning(path, before_after[0]) == meaning(path, before_after[1]): continue
            some = users(path, new, build_sh) if build_sh else None
            if some is None: return ["all"]
            out |= some
    return sorted(out)


def demo():
    t = "en\tEnglish\t\nen_GB\tEnglish (UK)\t\nde\tGerman\t\n"
    w = 'A = 1\nTAT = dict("en:eng")\n'
    assert pick(["additions/en.txt"], t, t, w, w) == ["en", "en_GB"]
    assert pick(["removals/de.txt", "README.md", "pipeline/make_release.py"], t, t, w, w) == ["de"]
    assert pick(["languages.tsv", "pipeline/words.py"], t, t + "fr\tFrench\t\n", w, w.replace("eng", "eng fr:fra")) == ["fr"]
    assert pick(["pipeline/words.py"], t, t, w, w.replace("1", "2")) == ["all"]
    h = w + 'HYPHENATED = {"fr"}\n'
    assert pick(["pipeline/words.py"], t, t, h, h.replace('{', '{"en", ')) == ["en", "en_GB"]
    assert pick(["pipeline/build_xx.py"], t, t, w, w) == ["all"]
    assert pick(["pipeline/coverage.py", "pipeline/quality.py"], t, t, w, w) == []
    assert pick(["README.md", "pipeline/README.md"], t, t, w, w) == []
    code = 'def f():\n    """old"""\n    return 1\n'
    same = lambda path: (code, '# note\ndef f():\n    """new"""\n    return 1  # why\n')
    assert pick(["pipeline/build_xx.py"], t, t, w, w, same) == []
    assert pick(["pipeline/build_xx.py"], t, t, w, w, lambda path: (code, code.replace("1", "2"))) == ["all"]
    assert pick(["pipeline/extra_sources.tsv"], t, t, w, w, lambda path: ("# a\nde\tu1\n", "# b\nde\tu1\nde\tu2\nzz\tu\n")) == ["de"]
    sh = 'case $base in ee|hr) wikionly=1;; *) wikionly=;; esac\ncase $base in ee) fw=ewe_Latn;; *) fw=;; esac\n'
    n = "de\tGerman\t\nee\tEwe\town-ee\nen_GB\tEnglish (UK)\t\nha\tHausa\town-ha\nhr\tCroatian\t\n"
    assert pick(["pipeline/own_list.py"], n, n, w, w, build_sh=sh) == ["ee", "ha"]
    assert pick(["pipeline/fineweb_fetch.py"], n, n, w, w, build_sh=sh) == ["ee"]
    assert pick(["pipeline/wiki_count.py", "pipeline/dialect.py"], n, n, w, w, build_sh=sh) == ["ee", "en_GB", "ha", "hr"]


def main(base):
    git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
    show = lambda ref, path: git("show", f"{ref}:{path}")
    changed = git("diff", "--name-only", base, "HEAD").split()
    existing = lambda ref: set(git("ls-tree", "-r", "--name-only", ref).split())
    both = existing(base) & existing("HEAD")
    before_after = lambda path: (show(base, path), show("HEAD", path)) if path in both else None
    print(" ".join(pick(changed, show(base, "languages.tsv"), show("HEAD", "languages.tsv"),
                        show(base, "pipeline/words.py"), show("HEAD", "pipeline/words.py"),
                        before_after, show("HEAD", "pipeline/build_lang.sh"))))


if __name__ == "__main__":
    demo() if sys.argv[1:] == ["--test"] else main(sys.argv[1])
