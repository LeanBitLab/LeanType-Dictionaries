#!/usr/bin/env python3
"""Build one v403 arm (any alphabetic language; LANG env, default en) from ngram_count output (stdlib only).
Usage: build_xx.py COUNTS_DIR OUT_DIR MAXORDER BUDGET_BYTES VOCAB [LIFT] [TAIL]
  MAXORDER 2|3|4: highest n-gram order of the model (KN uses raw counts at that order, continuation counts below).
  BUDGET_BYTES: target size of the v403 body file; VOCAB: number of most frequent words kept as unigrams.
Pipeline: interpolated Kneser-Ney (D=0.75) -> candidate scoring -> byte-budget selection with measured sizes -> TSV -> ldict_build.
Prints PROGRESS lines; writes OUT_DIR/arm.tsv, OUT_DIR/main_en (v403 dir), OUT_DIR/stats.json."""
import json, math, os, subprocess, sys, time
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from words import lower
cdir, odir, N, budget, V = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
LIFT = float(sys.argv[6]) if len(sys.argv) > 6 else 1.5
TAIL = float(sys.argv[7]) if len(sys.argv) > 7 else 0.05
HOST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "host", "build", "ldict_build")
D = 0.75
LANG = os.environ.get("LANG_CODE", "en"); MAXLEN = int(os.environ.get("MAXLEN", "24"))
os.makedirs(odir, exist_ok=True)
t0 = time.time()
def log(m): print(f"PROGRESS {m} ({time.time()-t0:.0f}s)", flush=True)

# vocabulary: top V words by count
vocab = []
with open(f"{cdir}/vocab.tsv") as f:
    for i, l in enumerate(f):
        if i >= V: break
        w, c = l.rstrip("\n").split("\t")
        if len(w) > MAXLEN: continue  # junk run-together tokens (engine word limit is lower anyway)
        vocab.append((w, int(c)))
# overlay mode (HB_DUMP set): the pack only adds n-grams between words a trusted base dictionary already validates
HB = os.environ.get("HB_DUMP", "")
if HB:
    hbmap = {}
    for l in open(HB, encoding="utf-8", errors="ignore"):
        f = l.rstrip("\n").split("\t")
        if len(f) < 2 or int(f[1]) < 0: continue  # -1: the base list marks it as not a word (a known typo)
        low = lower(f[0])
        if low not in hbmap or int(f[1]) > hbmap[low][1]: hbmap[low] = (f[0], int(f[1]))
    vocab = [(w, c) for w, c in vocab if w in hbmap]
    log(f"overlay vocab {len(vocab)} words validated by the base dictionary")
# typo firewall: drop a RARE word if a one-edit neighbour is at least TYPO_R times more frequent (web text contains misspellings)
_tot = sum(c for _, c in vocab)
NAMEY = set()
for l in open(os.environ.get("CAPS_FILE", "data/en/caps.tsv")):
    w_, n_, c_ = l.rstrip("\n").split("\t")
    if int(n_) >= 3 and int(c_) >= 0.8 * int(n_): NAMEY.add(w_)  # proper nouns are never typos of common words
_rw = os.environ.get("REAL_WORDS", "/usr/share/dict/american-english" if LANG == "en" else "")
REAL = {lower(l.strip()) for l in open(_rw, encoding="utf-8", errors="ignore")} if _rw and os.path.exists(_rw) else set()  # SCOWL membership only: listed words are never dropped
TYPO_R = float(os.environ.get("TYPO_R", "20")); TYPO_RARE = float(os.environ.get("TYPO_RARE", "1e-5"))  # rare = count below this share of tokens
ALPHA = "abcdefghijklmnopqrstuvwxyz'-" + os.environ.get("EXTRA_ALPHA", "")
cnt = dict(vocab)
def edits1(w):
    sp = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    out = {a + b[1:] for a, b in sp if b}
    out |= {a + b[1] + b[0] + b[2:] for a, b in sp if len(b) > 1}
    out |= {a + c + b[1:] for a, b in sp if b for c in ALPHA}
    out |= {a + c + b for a, b in sp for c in ALPHA}
    out.discard(w); return out
CONTR_S = {"let's", "he's", "she's", "what's", "how's", "who's", "that's", "there's", "here's", "where's", "when's", "it's", "someone's", "everyone's"}
def is_contraction(v): return v.endswith(("n't", "'ll", "'ve", "'re", "'m", "'d")) or v in CONTR_S  # not possessive plurals (worlds, gods)
# typo patterns that are two edits away (reccomend, ocassion): same skeleton after collapsing doubled letters and vowel swaps
VOWELS = "aeiou" + os.environ.get("EXTRA_VOWELS", "")
def skeleton(w):
    out = []
    for ch in w:
        ch = "a" if ch in VOWELS else ch
        if not out or out[-1] != ch: out.append(ch)
    return "".join(out)
TYPO_R2 = float(os.environ.get("TYPO_R2", "50"))
sk_index = {}
for v, cv in vocab:
    if len(v) >= 5: sk_index.setdefault(skeleton(v), []).append((cv, v))
def typo2(w, c):
    if len(w) < 5: return False
    for cv, v in sk_index.get(skeleton(w), ()):
        if v != w and v[0] == w[0] and cv >= TYPO_R2 * c and far_from_end(w, v): return True
    return False
END_WIN = int(os.environ.get("END_WIN", "3"))
END_SKIP = os.environ.get("END_SKIP", "0") == "1"  # inflected languages: an edit in the last two letters is an inflection, not a typo
def common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y: break
        n += 1
    return n
def is_transposition(w, v):
    return len(w) == len(v) and sum(a != b for a, b in zip(w, v)) == 2 and any(w[i] == v[i+1] and w[i+1] == v[i] for i in range(len(w) - 1))
def far_from_end(w, v):
    # inflection edits (last letters) are skipped only for longer words and never for transpositions
    return not END_SKIP or len(w) < 6 or is_transposition(w, v) or common_prefix(w, v) < len(w) - END_WIN
dropped = []
for w, c in vocab:
    if HB: break
    if len(w) < 2: continue
    if w in NAMEY: continue
    # real word that is mostly a missing-apostrophe contraction (hows, lets): drop when the contraction is 2.5x more frequent
    if w in REAL:
        if "'" not in w and any(is_contraction(v) and cnt.get(v, 0) >= 2.5 * c for v in (w[:i] + "'" + w[i:] for i in range(1, len(w)))): dropped.append((w, c))
        continue
    # missing apostrophe (dont, im, thats): drop whatever its count, the contraction is the real word
    if "'" not in w and any(cnt.get(w[:i] + "'" + w[i:], 0) >= 5 * c for i in range(1, len(w))): dropped.append((w, c)); continue
    if c < TYPO_RARE * _tot and (any(cnt.get(v, 0) >= TYPO_R * c and far_from_end(w, v) for v in edits1(w)) or typo2(w, c)): dropped.append((w, c))
dset = {w for w, _ in dropped}
open(f"{odir}/typo_dropped.tsv", "w").write("".join(f"{w}\t{c}\n" for w, c in dropped))
vocab = [(w, c) for w, c in vocab if w not in dset]
vset = {w for w, _ in vocab}; vset.add("<s>")
total_tokens = sum(c for _, c in vocab)
log(f"vocab {len(vocab)} tokens {total_tokens}")

# unigram continuation counts
cont1 = {}
with open(f"{cdir}/ng1.tsv") as f:
    for l in f:
        w, c, k = l.rstrip("\n").split("\t")
        if w in vset: cont1[w] = int(k)
cont1_total = sum(cont1.values())

def load(n):
    ng = {};
    with open(f"{cdir}/ng{n}.tsv") as f:
        for l in f:
            k, c, ct = l.rstrip("\n").split("\t")
            ws = k.split(" ")
            if all(w in vset for w in ws): ng[k] = (int(c), int(ct))
    ctx = {}
    with open(f"{cdir}/ctx{n}.tsv") as f:
        for l in f:
            k, T, S, Sc = l.rstrip("\n").split("\t")
            ctx[k] = (int(T), int(S), int(Sc))
    log(f"order {n}: {len(ng)} ngrams, {len(ctx)} contexts")
    return ng, ctx
NG = {}; CT = {}
for n in range(2, N + 1): NG[n], CT[n] = load(n)

def prob(h, w):
    """Interpolated KN P(w | h), h = tuple of up to N-1 words, using the model of maximum order N."""
    p = cont1.get(w, 0) / cont1_total
    for n in range(2, len(h) + 2):  # order n uses the last n-1 words of h
        if n > N: break
        hh = h[len(h) - (n - 1):]
        key = " ".join(hh)
        st = CT[n].get(key)
        if st is None: continue  # unseen context at this order: keep lower-order estimate
        T, S_raw, S_cont = st
        top = (n == N)
        use_raw = top or hh[0] == "<s>"
        S = S_raw if use_raw else S_cont
        if S <= 0: continue
        e = NG[n].get(key + " " + w)
        c = (e[0] if use_raw else e[1]) if e else 0
        p = max(c - D, 0.0) / S + (D * T / S) * p
    return p

# candidates: every kept n-gram of order 2..N, scored
cands = []  # (utility_per_cost, utility, order, ctx_tuple_str, target, prob)
COST = {2: 10.0, 3: 29.0, 4: 40.0}
by_ctx = {}
for n in range(2, N + 1):
    for key, (c, ct) in NG[n].items():
        ws = key.split(" "); h = tuple(ws[:-1]); w = ws[-1]
        if w == "<s>": continue
        p = prob(h, w)
        if n >= 3:  # keep only if it adds information over the shorter context
            if p / prob(h[1:], w) < LIFT: continue
        by_ctx.setdefault(" ".join(h), []).append((p, n, w))
log(f"scored candidates in {len(by_ctx)} contexts")
for ctxs, lst in by_ctx.items():
    h = ctxs.split(" ")
    st = CT[len(h) + 1][ctxs]
    pc = st[1] / total_tokens  # approximate P(context) from raw context mass
    lst.sort(key=lambda x: -x[0])
    for r, (p, n, w) in enumerate(lst):
        u = pc * p * (1.0 if r < 3 else TAIL)
        cands.append((u / COST[n], u, n, ctxs, w, p))
cands.sort(reverse=True)
log(f"{len(cands)} candidates")

def byte(p): return max(1, min(254, int(round(255 + 8.589237 * math.log2(p)))))
# case layer: words that are almost always capitalised mid-sentence are stored capitalised (engine matches lowercase input to them)
CAPS = {}
if HB:
    CAPS = {w: hbmap[w][0] for w, _ in vocab if hbmap[w][0] != w}
elif os.environ.get("CASE", "1") == "1":
    for l in open(os.environ.get("CAPS_FILE", "data/en/caps.tsv")):
        w, n, c = l.rstrip("\n").split("\t")
        if int(n) >= 5 and int(c) >= 0.8 * int(n): CAPS[w] = w[:1].upper() + w[1:]
    CAPS["i"] = "I"
    for w, _ in vocab:
        if w.startswith("i'"): CAPS[w] = "I" + w[1:]
def form(w): return CAPS.get(w, w)
# vocabulary closure: valid words from the real-word list that the corpus did not give us stay valid at a low fixed probability
EXTRA = []
# not in overlay mode: whatever this adds counts as a word on the keyboard, and example sentences contain typos
if os.environ.get("SCOWL_FLOOR", "1") == "1" and not HB:
    import re as _re
    EXTRA = sorted(w for w in REAL if w not in vset and len(w) >= 2 and _re.fullmatch(r"[a-z]+(?:'[a-z]+)*", w) and not w.endswith("'s"))
    log(f"extra real words {len(EXTRA)}")
FLOOR_BYTE = int(os.environ.get("FLOOR_BYTE", "35"))
uni_lines = ["U\t<s>\t100"] + [f"U\t{form(w)}\t{byte(c / total_tokens)}" for w, c in vocab]
uni_lines += [f"U\t{w}\t{FLOOR_BYTE}" for w in EXTRA]

def write(sel, path):
    with open(path, "w") as f:
        f.write("\n".join(uni_lines) + "\n")
        for _, _, n, ctxs, w, p in sel: f.write("N\t" + " ".join(form(x) if x != "<s>" else x for x in ctxs.split(" ")) + f"\t{form(w)}\t{byte(p)}\n")
def build(sel):
    write(sel, f"{odir}/arm.tsv")
    d = f"{odir}/main_{LANG}"
    subprocess.run(["rm", "-rf", d]); os.makedirs(d, exist_ok=True)
    r = subprocess.run([HOST, "build", f"{d}/main_{LANG}", LANG, f"{odir}/arm.tsv"], env={**os.environ, "DICT_TYPE": os.environ.get("DICT_TYPE", "main")}, capture_output=True, text=True)
    if r.returncode: print(r.stdout, r.stderr); sys.exit(1)
    return os.path.getsize(f"{d}/main_{LANG}/main_{LANG}.body") + os.path.getsize(f"{d}/main_{LANG}/main_{LANG}.header")

base = build([])  # unigrams only
log(f"unigram-only size {base}")
alpha = 1.0; best = None
for it in range(5):
    room = (budget - base) / alpha
    sel = []; used = 0.0
    for cd in cands:
        c = COST[cd[2]]
        if used + c > room: continue  # skip what does not fit, keep filling with cheaper ones
        sel.append(cd); used += c
    size = build(sel)
    log(f"iter {it}: selected {len(sel)} est {used:.0f} real size {size} (target {budget}) alpha {alpha:.3f}")
    best = (sel, size)
    if abs(size - budget) / budget < 0.02: break
    alpha = (size - base) / used if used > 0 and size > base else alpha
orders = {n: sum(1 for c in best[0] if c[2] == n) for n in range(2, N + 1)}
json.dump({"N": N, "budget": budget, "size": best[1], "vocab": V, "entries": orders, "lift": LIFT, "tail": TAIL}, open(f"{odir}/stats.json", "w"))
log(f"DONE size {best[1]} entries {orders}")
