// Count n-grams (1..4) from tokenized sentence lines; emit what Kneser-Ney estimation needs.
// Usage: ngram_count train.txt OUTDIR MIN_UNI MIN_N
// OUTDIR/vocab.tsv: word, count (vocab = count >= MIN_UNI)
// OUTDIR/ng<n>.tsv (n=1..4): words.., c (raw count), cont (distinct left extensions among all (n+1)-gram types)
// OUTDIR/ctx<n>.tsv (n=2..4, context of length n-1): words.., T (distinct followers), S_raw, S_cont
//   only for contexts having at least one kept n-gram (raw count >= MIN_N).  Sentence start is the word "<s>".
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
typedef unsigned __int128 u128;
static const int B = 24;
static std::vector<std::string> words; static std::unordered_map<std::string, uint32_t> id_of;
static std::string W(u128 key, int n) { std::string s; for (int i = n - 1; i >= 0; --i) { s += words[(uint32_t)((key >> (B * i)) & 0xFFFFFF)]; if (i) s += ' '; } return s; }
struct Types { std::vector<u128> key; std::vector<uint32_t> cnt; };
int main(int argc, char **argv) {
    if (argc < 5) return 64;
    const char *train = argv[1]; std::string out = argv[2]; int minUni = atoi(argv[3]), minN = atoi(argv[4]);
    std::unordered_map<std::string, uint32_t> uc; uint64_t ntok = 0;
    { std::ifstream in(train); std::string line, w; while (std::getline(in, line)) { std::istringstream is(line); while (is >> w) { ++uc[w]; ++ntok; } } }
    std::vector<std::pair<std::string, uint32_t>> v(uc.begin(), uc.end()); uc.clear();
    std::sort(v.begin(), v.end(), [](auto &a, auto &b) { return a.second != b.second ? a.second > b.second : a.first < b.first; });
    words = {"<unk>", "<s>"}; id_of["<unk>"] = 0; id_of["<s>"] = 1;
    std::vector<uint32_t> ucount = {0, 0};
    { std::ofstream vo(out + "/vocab.tsv"); for (auto &p : v) if (p.second >= (uint32_t)minUni) { id_of[p.first] = words.size(); words.push_back(p.first); ucount.push_back(p.second); vo << p.first << "\t" << p.second << "\n"; } }
    fprintf(stderr, "PROGRESS vocab %zu tokens %llu\n", words.size() - 2, (unsigned long long)ntok);
    // sentences as id lists with leading <s>; unknown words break the sentence (n-grams never span them)
    std::vector<std::vector<uint32_t>> sents;
    { std::ifstream in(train); std::string line, w; while (std::getline(in, line)) { std::istringstream is(line); std::vector<uint32_t> cur = {1};
        auto flush = [&]() { if (cur.size() >= 2) sents.push_back(cur); cur = {1}; };
        while (is >> w) { auto it = id_of.find(w); if (it == id_of.end()) flush(); else cur.push_back(it->second); } flush(); } }
    fprintf(stderr, "PROGRESS sentences %zu\n", sents.size());
    std::vector<uint32_t> contNext; // placeholder for type
    std::vector<std::pair<u128, uint32_t>> contHigher; // sorted (suffix key, count) from order n+1 types
    for (int n = 4; n >= 1; --n) {
        Types T;
        if (n == 1) { for (uint32_t i = 2; i < words.size(); ++i) { T.key.push_back(i); T.cnt.push_back(ucount[i]); } }
        else {
            std::vector<u128> keys;
            for (auto &s : sents) for (size_t i = 0; i + n <= s.size(); ++i) { u128 k = 0; for (int j = 0; j < n; ++j) k = (k << B) | s[i + j]; keys.push_back(k); }
            std::sort(keys.begin(), keys.end());
            for (size_t i = 0; i < keys.size();) { size_t j = i; while (j < keys.size() && keys[j] == keys[i]) ++j; T.key.push_back(keys[i]); T.cnt.push_back(j - i); i = j; }
        }
        fprintf(stderr, "PROGRESS order %d types %zu\n", n, T.key.size());
        // continuation counts for these types from order n+1 suffixes
        std::vector<uint32_t> cont(T.key.size(), 0);
        if (n < 4) { size_t p = 0; for (size_t i = 0; i < T.key.size(); ++i) { while (p < contHigher.size() && contHigher[p].first < T.key[i]) ++p; if (p < contHigher.size() && contHigher[p].first == T.key[i]) cont[i] = contHigher[p].second; } }
        // write kept n-grams and context stats
        std::ofstream no(out + "/ng" + std::to_string(n) + ".tsv");
        std::ofstream co; if (n >= 2) co.open(out + "/ctx" + std::to_string(n) + ".tsv");
        if (n == 1) { for (size_t i = 0; i < T.key.size(); ++i) no << words[(uint32_t)T.key[i]] << "\t" << T.cnt[i] << "\t" << cont[i] << "\n"; }
        else {
            for (size_t i = 0; i < T.key.size();) {
                u128 ctx = T.key[i] >> B; size_t j = i; uint64_t S = 0, Sc = 0; bool keep = false;
                while (j < T.key.size() && (T.key[j] >> B) == ctx) { S += T.cnt[j]; Sc += cont[j]; if (T.cnt[j] >= (uint32_t)minN) keep = true; ++j; }
                if (keep) { co << W(ctx, n - 1) << "\t" << (j - i) << "\t" << S << "\t" << Sc << "\n";
                    for (size_t k = i; k < j; ++k) if (T.cnt[k] >= (uint32_t)minN) no << W(T.key[k], n) << "\t" << T.cnt[k] << "\t" << cont[k] << "\n"; }
                i = j;
            }
        }
        // suffix keys (drop the first word) of these types for the next lower order
        if (n >= 2) {
            std::vector<u128> suf; suf.reserve(T.key.size()); u128 mask = (((u128)1) << (B * (n - 1))) - 1;
            for (auto k : T.key) suf.push_back(k & mask);
            std::sort(suf.begin(), suf.end()); contHigher.clear();
            for (size_t i = 0; i < suf.size();) { size_t j = i; while (j < suf.size() && suf[j] == suf[i]) ++j; contHigher.push_back({suf[i], (uint32_t)(j - i)}); i = j; }
        }
    }
    return 0;
}
