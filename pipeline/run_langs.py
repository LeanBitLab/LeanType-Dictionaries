#!/usr/bin/env python3
"""Pipelined multi-language build: fetches run ahead (network), stage 1 (tokenize/count/main dictionary) and stage 2 (overlay tiers, in parallel)
overlap across languages, so the CPU never waits for the network and the next language starts while the previous one builds overlays.
Usage: run_langs.py NAME lang:tatoeba3[:REF] ...    e.g. run_langs.py batch2 pl:pol tr:tur pt:por:main_pt_PT__experimental
Log: $LDICT_DATA/run_NAME.log (live view: progress-bar THAT_LOG --items LANGS --steps 3). Summary at the end: wall time per language and stage, minimum free memory, total."""
import os, shutil, subprocess, sys, threading, time
name, specs = sys.argv[1], sys.argv[2:]
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.environ.get("LDICT_DATA") or os.path.expanduser("~/ldict-data")
os.makedirs(R, exist_ok=True); LOG = open(f"{R}/run_{name}.log", "a", buffering=1)
langs = [s.split(":") + [""] * (3 - len(s.split(":"))) for s in specs]
fetched, built1, built2, failed, times = {}, {}, {}, set(), {}
cv = threading.Condition(); t_start = time.time(); min_avail = [10**9]; LOOKAHEAD = 3; FETCHERS = 3   # Wikimedia allows 3 connections; each crawl can take 1.2 GB of disk
def log(m): LOG.write(f"{time.strftime('%H:%M:%S')} {m}\n")
def progress(lang, key, rc): LOG.write(f"PROGRESS {lang} {('fetch', 'build1', 'build2').index(key) + 1}/3 {key if rc == 0 else 'FAILED'}\n")
def run(args, lang, ref=""):
    os.makedirs(f"{R}/{lang}", exist_ok=True)
    env = {**os.environ, "REF": ref} if ref else os.environ
    return subprocess.run(["bash", f"{D}/pipeline/build_lang.sh", *args], cwd=D, env=env, stdout=open(f"{R}/{lang}/{args[0]}.log", "a"), stderr=subprocess.STDOUT).returncode
def avail_mb():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable"): return int(l.split()[1]) // 1024
def sampler():
    while True:
        min_avail[0] = min(min_avail[0], avail_mb()); time.sleep(5)
def disk_free_gb(): return shutil.disk_usage(R).free / 1e9
todo = iter(enumerate(langs))   # shared by FETCHERS threads
def fetcher():
    while True:
        with cv:
            item = next(todo, None)
            if item is None: return
            i, (l, t, ref) = item
            while not (i < len(built1) + len(failed) + LOOKAHEAD and disk_free_gb() > 3.0): cv.wait(timeout=10)
        t0 = time.time(); rc = run(["fetch", l, t], l, ref); times[(l, "fetch")] = time.time() - t0
        with cv:
            (fetched.__setitem__(l, True) if rc == 0 else failed.add(l)); cv.notify_all()
        log(f"fetch {l} rc={rc} {times[(l, 'fetch')]:.0f}s"); progress(l, "fetch", rc)
def stage(key, prev, done):
    for l, t, ref in langs:
        with cv:
            while l not in failed and not prev.get(l): cv.wait(timeout=10)
        if l in failed: continue
        t0 = time.time(); rc = run([key, l, t], l, ref); times[(l, key)] = time.time() - t0
        with cv:
            if rc == 0: done[l] = True
            else: failed.add(l)
            cv.notify_all()
        log(f"{key} {l} rc={rc} {times[(l, key)]:.0f}s"); progress(l, key, rc)
for fn in (sampler,): threading.Thread(target=fn, daemon=True).start()
ths = [threading.Thread(target=fetcher) for _ in range(FETCHERS)] + [threading.Thread(target=stage, args=("build1", fetched, built1)), threading.Thread(target=stage, args=("build2", built1, built2))]
[t.start() for t in ths]; [t.join() for t in ths]
total = time.time() - t_start
log(f"SUMMARY {name}: {len(built2)}/{len(langs)} built, failed={sorted(failed)}, total {total/60:.1f} min ({total/60/max(1,len(built2)):.1f} min per language), min free memory {min_avail[0]} MB")
for l, _, _ in langs: log(f"  {l}: " + " ".join(f"{k}={times.get((l, k), 0):.0f}s" for k in ("fetch", "build1", "build2")))
log("ALLDONE")
