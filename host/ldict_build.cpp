// Host tool: build a static v403 (Ver4) directory dictionary from a TSV, and query it back read-only.
//   ldict_build build <out_dir> <locale> <in.tsv>
//   ldict_build query <dir> <w1> [<w2> <w3>] -- <target>      (context words oldest..newest)
// TSV lines:  U<TAB>word<TAB>prob0-255   |   N<TAB>w1 w2 ..<TAB>target<TAB>prob0-255   ("<s>" = sentence start)
#include <sys/stat.h>
#include <clocale>
#include <cwctype>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <algorithm>
#include <chrono>
#include <map>
#include "defines.h"
#include "dictionary/interface/ngram_listener.h"
#include "dictionary/property/ngram_context.h"
#include "dictionary/property/ngram_property.h"
#include "dictionary/property/unigram_property.h"
#include "dictionary/structure/dictionary_structure_with_buffer_policy_factory.h"
#include "dictionary/interface/dictionary_structure_with_buffer_policy.h"
#include "dictionary/utils/format_utils.h"
#include "utils/time_keeper.h"

using namespace latinime;

static long fsize(const char *p) { struct stat st; return (stat(p, &st) == 0 && S_ISREG(st.st_mode)) ? st.st_size : 0; }

static std::vector<int> cps(const std::string &s) {  // UTF-8 -> code points
    std::vector<int> out;
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i];
        int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        int cp = n == 1 ? c : c & (0xFF >> (n + 1));
        for (int k = 1; k < n; ++k) cp = (cp << 6) | (s[i + k] & 0x3F);
        out.push_back(cp);
        i += n;
    }
    return out;
}

static std::vector<std::string> split(const std::string &s, char d) {
    std::vector<std::string> v; std::string t; std::istringstream is(s);
    while (std::getline(is, t, d)) v.push_back(t);
    return v;
}

static bool isBos(const std::string &w) { return w == "<s>"; }

// ctx words are given oldest..newest; NgramContext wants index 0 = most recent.
static NgramContext makeContext(const std::vector<std::string> &ctx) {
    int cp[MAX_PREV_WORD_COUNT_FOR_N_GRAM][MAX_WORD_LENGTH];
    int cnt[MAX_PREV_WORD_COUNT_FOR_N_GRAM];
    bool bos[MAX_PREV_WORD_COUNT_FOR_N_GRAM];
    size_t n = std::min<size_t>(ctx.size(), MAX_PREV_WORD_COUNT_FOR_N_GRAM);
    for (size_t i = 0; i < n; ++i) {
        const std::string &w = ctx[ctx.size() - 1 - i];
        std::vector<int> c = isBos(w) ? std::vector<int>{CODE_POINT_BEGINNING_OF_SENTENCE} : cps(w);
        cnt[i] = std::min<int>(c.size(), MAX_WORD_LENGTH);
        for (int k = 0; k < cnt[i]; ++k) cp[i][k] = c[k];
        bos[i] = isBos(w);
    }
    return NgramContext(cp, cnt, bos, n);
}

// Same idea as runGCAndGetNewStructurePolicy in the app: flush with GC, reopen updatable.
static DictionaryStructureWithBufferPolicy::StructurePolicyPtr gcReopen(
        DictionaryStructureWithBufferPolicy::StructurePolicyPtr policy, const char *outDir) {
    policy->flushWithGC(outDir);
    policy.release();
    return DictionaryStructureWithBufferPolicyFactory::newPolicyForExistingDictFile(outDir, 0, 0, true);
}

static int build(const char *outDir, const char *locale, const char *tsv) {
    TimeKeeper::setCurrentTime();
    DictionaryHeaderStructurePolicy::AttributeMap attrs;
    auto put = [&](const char *k, const char *v) { attrs[cps(k)] = cps(v); };
    put("dictionary", getenv("DICT_TYPE") ? getenv("DICT_TYPE") : "main");
    put("locale", locale);
    put("version", "1");
    auto policy = DictionaryStructureWithBufferPolicyFactory::newPolicyForOnMemoryDict(
            FormatUtils::VERSION_403, cps(locale), &attrs);
    if (!policy) { fprintf(stderr, "cannot create policy\n"); return 1; }
    std::ifstream in(tsv);
    std::string line; long nu = 0, nn = 0;
    while (std::getline(in, line)) {
        auto f = split(line, '\t');
        if (f.size() < 3) continue;
        if (policy->needsToRunGC(true)) {
            policy = gcReopen(std::move(policy), outDir);
            if (!policy) { fprintf(stderr, "cannot reopen after GC\n"); return 5; }
        }
        if (f[0] == "U") {
            bool b = isBos(f[1]);
            std::vector<int> w = b ? std::vector<int>{CODE_POINT_BEGINNING_OF_SENTENCE} : cps(f[1]);
            UnigramProperty up(b, false, false, false, std::stoi(f[2]), HistoricalInfo());
            if (!policy->addUnigramEntry(CodePointArrayView(w.data(), w.size()), &up)) {
                fprintf(stderr, "addUnigram failed: %s\n", f[1].c_str()); return 2;
            }
            ++nu;
        } else if (f[0] == "N" && f.size() >= 4) {
            NgramContext ctx = makeContext(split(f[1], ' '));
            NgramProperty np(ctx, cps(f[2]), std::stoi(f[3]), HistoricalInfo());
            if (!policy->addNgramEntry(&np)) {
                fprintf(stderr, "addNgram failed: %s | %s\n", f[1].c_str(), f[2].c_str()); return 3;
            }
            ++nn;
        }
    }
    if (!policy->flushWithGC(outDir)) { fprintf(stderr, "flush failed\n"); return 4; }
    printf("wrote %s: %ld unigrams, %ld ngrams\n", outDir, nu, nn);
    return 0;
}

static int query(int argc, char **argv) {
    auto policy = DictionaryStructureWithBufferPolicyFactory::newPolicyForExistingDictFile(
            argv[2], 0, fsize(argv[2]), false /* read-only */);
    if (!policy) { fprintf(stderr, "cannot open read-only\n"); return 1; }
    std::vector<std::string> ctx; std::string target; bool afterSep = false;
    for (int i = 3; i < argc; ++i) {
        if (!strcmp(argv[i], "--")) { afterSep = true; continue; }
        if (afterSep) target = argv[i]; else ctx.push_back(argv[i]);
    }
    NgramContext nc = makeContext(ctx);
    WordIdArray<MAX_PREV_WORD_COUNT_FOR_N_GRAM> buf;
    const WordIdArrayView prev = nc.getPrevWordIds(policy.get(), &buf, false);
    std::vector<int> t = cps(target);
    int wid = policy->getWordId(CodePointArrayView(t.data(), t.size()), false);
    int p = policy->getProbabilityOfWord(prev, wid);
    printf("ctxlen=%zu wid=%d prob=%d\n", ctx.size(), wid, p);
    return 0;
}

// dump <file_or_dir>: print "word<TAB>unigram_prob" for every word (read-only).
static int dump(const char *path) {
    auto policy = DictionaryStructureWithBufferPolicyFactory::newPolicyForExistingDictFile(
            path, 0, fsize(path), false);
    if (!policy) { fprintf(stderr, "cannot open\n"); return 1; }
    int cp[MAX_WORD_LENGTH]; int n = 0; int token = 0;
    WordIdArrayView none;
    do {
        token = policy->getNextWordAndNextToken(token, cp, &n);
        int wid = policy->getWordId(CodePointArrayView(cp, n), false);
        int p = policy->getProbabilityOfWord(none, wid);
        std::string w;
        for (int i = 0; i < n; ++i) {
            int c = cp[i];
            if (c < 0x80) w += (char)c;
            else if (c < 0x800) { w += (char)(0xC0 | (c >> 6)); w += (char)(0x80 | (c & 0x3F)); }
            else if (c < 0x10000) { w += (char)(0xE0 | (c >> 12)); w += (char)(0x80 | ((c >> 6) & 0x3F)); w += (char)(0x80 | (c & 0x3F)); }
            else { w += (char)(0xF0 | (c >> 18)); w += (char)(0x80 | ((c >> 12) & 0x3F)); w += (char)(0x80 | ((c >> 6) & 0x3F)); w += (char)(0x80 | (c & 0x3F)); }
        }
        printf("%s\t%d\n", w.c_str(), p);
    } while (token != 0);
    return 0;
}

// UTF-8 helpers for eval: lowercase any script (predictions and gold must compare equal for accented and Cyrillic words)
static void appendUtf8(std::string &w, int c) {
    if (c < 0x80) w += (char)c;
    else if (c < 0x800) { w += (char)(0xC0 | (c >> 6)); w += (char)(0x80 | (c & 0x3F)); }
    else if (c < 0x10000) { w += (char)(0xE0 | (c >> 12)); w += (char)(0x80 | ((c >> 6) & 0x3F)); w += (char)(0x80 | (c & 0x3F)); }
    else { w += (char)(0xF0 | (c >> 18)); w += (char)(0x80 | ((c >> 12) & 0x3F)); w += (char)(0x80 | ((c >> 6) & 0x3F)); w += (char)(0x80 | (c & 0x3F)); }
}
static std::string lowerUtf8(const std::string &s) {
    std::string out;
    for (size_t i = 0; i < s.size();) {
        unsigned char b = s[i]; int c, len = b < 0x80 ? 1 : b < 0xE0 ? 2 : b < 0xF0 ? 3 : 4;
        c = len == 1 ? b : (b & (0xFF >> (len + 1)));
        for (int k = 1; k < len && i + k < s.size(); ++k) c = (c << 6) | (s[i + k] & 0x3F);
        i += len; appendUtf8(out, (int)std::towlower((wint_t)c));
    }
    return out;
}

// ---- eval: engine-faithful next-word prediction (same listener logic as Dictionary::getPredictions) ----
struct PredListener : public NgramListener {
    const DictionaryStructureWithBufferPolicy *policy; WordIdArrayView prev; bool prevIsBos;
    std::vector<std::pair<int, std::string>> out;
    PredListener(const DictionaryStructureWithBufferPolicy *p, WordIdArrayView pr, bool bos) : policy(p), prev(pr), prevIsBos(bos) {}
    void onVisitEntry(const int ngramProbability, const int targetWordId) override {
        if (targetWordId == NOT_A_WORD_ID) return;
        if (prevIsBos && ngramProbability == NOT_A_PROBABILITY) return;
        int cp[MAX_WORD_LENGTH];
        int n = policy->getCodePointsAndReturnCodePointCount(targetWordId, MAX_WORD_LENGTH, cp);
        if (n <= 0) return;
        const WordAttributes wa = policy->getWordAttributesInContext(prev, targetWordId, nullptr);
        if (wa.getProbability() == NOT_A_PROBABILITY) return;
        std::string w;
        for (int i = 0; i < n; ++i) appendUtf8(w, (int)std::towlower((wint_t)cp[i]));
        out.push_back({wa.getProbability(), w});
    }
};

// eval <dict> <contexts.tsv>: lines "w1 w2 w3<TAB>gold" (oldest..newest, "<s>" = sentence start)
static int evalDict(const char *path, const char *ctxFile, const char *ranksOut) {
    FILE *rk = ranksOut ? fopen(ranksOut, "w") : nullptr;
    auto policy = DictionaryStructureWithBufferPolicyFactory::newPolicyForExistingDictFile(path, 0, fsize(path), false);
    if (!policy) { fprintf(stderr, "cannot open\n"); return 1; }
    std::ifstream in(ctxFile); std::string line;
    long n[4] = {0}, h1[4] = {0}, h3[4] = {0}, h10[4] = {0}, empty[4] = {0}; double mrr[4] = {0};
    auto t0 = std::chrono::steady_clock::now();
    while (std::getline(in, line)) {
        auto f = split(line, '\t'); if (f.size() < 2) continue;
        auto ctx = split(f[0], ' ');
        int L = std::min<int>(ctx.size(), 3); if (L < 1) continue;
        NgramContext nc = makeContext(ctx);
        WordIdArray<MAX_PREV_WORD_COUNT_FOR_N_GRAM> buf;
        const WordIdArrayView prev = nc.getPrevWordIds(policy.get(), &buf, true);
        PredListener lis(policy.get(), prev, nc.isNthPrevWordBeginningOfSentence(1));
        policy->iterateNgramEntries(prev, &lis);
        std::sort(lis.out.begin(), lis.out.end(), [](const std::pair<int, std::string> &a, const std::pair<int, std::string> &b) { return a.first > b.first; });
        // de-duplicate case variants
        std::vector<std::string> ranked;
        for (auto &pr : lis.out) { if (std::find(ranked.begin(), ranked.end(), pr.second) == ranked.end()) ranked.push_back(pr.second); if (ranked.size() >= 10) break; }
        std::string gold = lowerUtf8(f[1]);
        int rank = -1; for (size_t i = 0; i < ranked.size(); ++i) if (ranked[i] == gold) { rank = i + 1; break; }
        if (rk) fprintf(rk, "%d\n", rank);
        for (int k : {0, L}) {
            ++n[k]; if (ranked.empty()) ++empty[k];
            if (rank == 1) ++h1[k]; if (rank >= 1 && rank <= 3) ++h3[k]; if (rank >= 1) { ++h10[k]; mrr[k] += 1.0 / rank; }
        }
    }
    double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    for (int k : {0, 1, 2, 3}) if (n[k])
        printf("%s N=%ld top1=%.4f top3=%.4f top10=%.4f mrr10=%.4f nopred=%.4f\n", k ? (std::string("ctx") + std::to_string(k)).c_str() : "all", n[k],
               (double)h1[k] / n[k], (double)h3[k] / n[k], (double)h10[k] / n[k], mrr[k] / n[k], (double)empty[k] / n[k]);
    if (rk) fclose(rk);
    printf("time_ms_per_ctx=%.4f\n", ms / std::max(1L, n[0]));
    return 0;
}

int main(int argc, char **argv) {
    setlocale(LC_CTYPE, "C.UTF-8");  // towlower for eval
    if (argc >= 4 && !strcmp(argv[1], "eval")) return evalDict(argv[2], argv[3], argc > 4 ? argv[4] : nullptr);
    if (argc >= 3 && !strcmp(argv[1], "dump")) return dump(argv[2]);
    if (argc >= 5 && !strcmp(argv[1], "build")) return build(argv[2], argv[3], argv[4]);
    if (argc >= 5 && !strcmp(argv[1], "query")) return query(argc, argv);
    fprintf(stderr, "usage: build <out_dir> <locale> <in.tsv> | query <dir> ctx... -- target\n");
    return 64;
}
