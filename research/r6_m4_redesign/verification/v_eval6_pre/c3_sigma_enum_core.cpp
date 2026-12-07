// Independent exhaustive 10! * 2! = 7,257,600 sigma-enumeration SHA-256 engine.
// Uses macOS CommonCrypto (ARMv8 hardware SHA-256) with prefix-reusing DFS over
// slot-based byte templates. Checks 48-bit (>=12 hex char) prefixes against a
// hash set of all hex substrings harvested from publishable files, then verifies
// full match. Also supports chained second-order digests (e.g., v4.2 run-files).
//
// Build: clang++ -O3 -std=c++17 -pthread c3_sigma_enum_core.cpp -o /tmp/.../enum_core
#include <CommonCrypto/CommonDigest.h>

#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_set>
#include <vector>

struct Slot {
    // kind: 0 = fixed, 1 = target (10 options), 2 = kat (2 options)
    int kind = 0;
    std::string id;
    std::vector<std::string> chunks; // size 1 for fixed, 10 for target, 2 for kat
};

struct ChainedTemplate {
    std::string name;
    std::string prefix;
    std::string suffix;
    CC_SHA256_CTX prefix_ctx;
};

struct TemplateSpec {
    std::string name;
    std::string header;
    std::string footer;
    std::vector<Slot> slots;
    std::vector<ChainedTemplate> chained;
};

static inline uint64_t prefix48(const unsigned char digest[32]) {
    uint64_t v = 0;
    for (int i = 0; i < 6; ++i) {
        v = (v << 8) | static_cast<uint64_t>(digest[i]);
    }
    return v;
}

static inline void to_hex64(const unsigned char digest[32], char out[64]) {
    static const char HEX[] = "0123456789abcdef";
    for (int i = 0; i < 32; ++i) {
        out[2 * i] = HEX[(digest[i] >> 4) & 0xF];
        out[2 * i + 1] = HEX[digest[i] & 0xF];
    }
}

static bool read_len_string(std::istream &in, std::string &out) {
    uint32_t len = 0;
    if (!in.read(reinterpret_cast<char *>(&len), sizeof(len))) return false;
    out.resize(len);
    if (len > 0 && !in.read(&out[0], len)) return false;
    return true;
}

static bool read_u32(std::istream &in, uint32_t &v) {
    return static_cast<bool>(in.read(reinterpret_cast<char *>(&v), sizeof(v)));
}

static bool read_u64(std::istream &in, uint64_t &v) {
    return static_cast<bool>(in.read(reinterpret_cast<char *>(&v), sizeof(v)));
}

struct Hit {
    std::string template_name;
    std::string digest_hex;
    std::vector<std::pair<std::string, int>> assignment; // (id, option_idx)
};

int main(int argc, char **argv) {
    if (argc < 2) {
        std::cerr << "usage: enum_core <spec.bin> [threads=2]\n";
        return 2;
    }
    int n_threads = (argc >= 3) ? std::max(1, std::min(2, std::atoi(argv[2]))) : 2;
    std::ifstream in(argv[1], std::ios::binary);
    if (!in) {
        std::cerr << "cannot open spec file\n";
        return 2;
    }

    // 1. Read target 48-bit prefixes and full hex strings
    uint32_t n_targets = 0;
    if (!read_u32(in, n_targets)) return 2;
    std::unordered_set<uint64_t> target_prefixes;
    target_prefixes.reserve(n_targets * 2 + 16);
    std::vector<std::string> target_hexes;
    target_hexes.reserve(n_targets);
    for (uint32_t i = 0; i < n_targets; ++i) {
        uint64_t p48 = 0;
        std::string hx;
        if (!read_u64(in, p48) || !read_len_string(in, hx)) return 2;
        target_prefixes.insert(p48);
        target_hexes.push_back(std::move(hx));
    }

    // 2. Read templates
    uint32_t n_templates = 0;
    if (!read_u32(in, n_templates)) return 2;
    std::vector<TemplateSpec> specs(n_templates);
    for (uint32_t t = 0; t < n_templates; ++t) {
        auto &sp = specs[t];
        if (!read_len_string(in, sp.name)) return 2;
        if (!read_len_string(in, sp.header)) return 2;
        if (!read_len_string(in, sp.footer)) return 2;
        uint32_t n_slots = 0;
        if (!read_u32(in, n_slots)) return 2;
        sp.slots.resize(n_slots);
        for (uint32_t s = 0; s < n_slots; ++s) {
            uint32_t kind = 0, n_chunks = 0;
            if (!read_u32(in, kind) || !read_len_string(in, sp.slots[s].id) || !read_u32(in, n_chunks)) return 2;
            sp.slots[s].kind = static_cast<int>(kind);
            sp.slots[s].chunks.resize(n_chunks);
            for (uint32_t c = 0; c < n_chunks; ++c) {
                if (!read_len_string(in, sp.slots[s].chunks[c])) return 2;
            }
        }
        uint32_t n_chained = 0;
        if (!read_u32(in, n_chained)) return 2;
        sp.chained.resize(n_chained);
        for (uint32_t c = 0; c < n_chained; ++c) {
            auto &ch = sp.chained[c];
            if (!read_len_string(in, ch.name) || !read_len_string(in, ch.prefix) || !read_len_string(in, ch.suffix)) return 2;
            CC_SHA256_Init(&ch.prefix_ctx);
            if (!ch.prefix.empty()) {
                CC_SHA256_Update(&ch.prefix_ctx, ch.prefix.data(), static_cast<CC_LONG>(ch.prefix.size()));
            }
        }
    }

    auto verify_full_match = [&](const std::string &hex64) -> bool {
        for (const auto &t : target_hexes) {
            if (hex64.size() >= t.size() && hex64.compare(0, t.size(), t) == 0) {
                return true;
            }
        }
        return false;
    };

    // Run exhaustive DFS for each template
    std::cout << "{\n \"templates\": [\n";
    for (size_t ti = 0; ti < specs.size(); ++ti) {
        const auto &sp = specs[ti];
        CC_SHA256_CTX init_ctx;
        CC_SHA256_Init(&init_ctx);
        if (!sp.header.empty()) {
            CC_SHA256_Update(&init_ctx, sp.header.data(), static_cast<CC_LONG>(sp.header.size()));
        }

        // Advance through any leading fixed slots once
        size_t first_var = 0;
        while (first_var < sp.slots.size() && sp.slots[first_var].kind == 0) {
            const auto &ck = sp.slots[first_var].chunks[0];
            if (!ck.empty()) CC_SHA256_Update(&init_ctx, ck.data(), static_cast<CC_LONG>(ck.size()));
            ++first_var;
        }

        std::atomic<uint64_t> leaves_checked{0};
        std::atomic<uint64_t> chained_checked{0};
        std::mutex hit_mu;
        std::vector<Hit> hits;

        // Determine top-level branching at first_var for threading
        int top_opts = (first_var < sp.slots.size()) ? static_cast<int>(sp.slots[first_var].chunks.size()) : 1;
        std::atomic<int> next_top{0};

        auto worker = [&]() {
            std::vector<std::pair<std::string, int>> cur_assign;
            cur_assign.reserve(sp.slots.size());
            uint64_t local_leaves = 0;
            uint64_t local_chained = 0;

            auto dfs = [&](auto &&self, size_t s, const CC_SHA256_CTX &ctx, uint32_t used_tgt, uint32_t used_kat) -> void {
                // Fast-forward contiguous fixed slots
                CC_SHA256_CTX c = ctx;
                while (s < sp.slots.size() && sp.slots[s].kind == 0) {
                    const auto &ck = sp.slots[s].chunks[0];
                    if (!ck.empty()) CC_SHA256_Update(&c, ck.data(), static_cast<CC_LONG>(ck.size()));
                    ++s;
                }
                if (s == sp.slots.size()) {
                    if (!sp.footer.empty()) {
                        CC_SHA256_Update(&c, sp.footer.data(), static_cast<CC_LONG>(sp.footer.size()));
                    }
                    unsigned char dig[CC_SHA256_DIGEST_LENGTH];
                    CC_SHA256_Final(dig, &c);
                    ++local_leaves;
                    if (target_prefixes.find(prefix48(dig)) != target_prefixes.end()) {
                        char hex[64];
                        to_hex64(dig, hex);
                        std::string hs(hex, 64);
                        if (verify_full_match(hs)) {
                            std::lock_guard<std::mutex> lk(hit_mu);
                            hits.push_back(Hit{sp.name, hs, cur_assign});
                        }
                    }
                    if (!sp.chained.empty()) {
                        char hex[64];
                        to_hex64(dig, hex);
                        for (const auto &ch : sp.chained) {
                            CC_SHA256_CTX cc = ch.prefix_ctx;
                            CC_SHA256_Update(&cc, hex, 64);
                            if (!ch.suffix.empty()) {
                                CC_SHA256_Update(&cc, ch.suffix.data(), static_cast<CC_LONG>(ch.suffix.size()));
                            }
                            unsigned char cdig[CC_SHA256_DIGEST_LENGTH];
                            CC_SHA256_Final(cdig, &cc);
                            ++local_chained;
                            if (target_prefixes.find(prefix48(cdig)) != target_prefixes.end()) {
                                char chex[64];
                                to_hex64(cdig, chex);
                                std::string chs(chex, 64);
                                if (verify_full_match(chs)) {
                                    std::lock_guard<std::mutex> lk(hit_mu);
                                    hits.push_back(Hit{ch.name, chs, cur_assign});
                                }
                            }
                        }
                    }
                    return;
                }
                const auto &sl = sp.slots[s];
                if (sl.kind == 1) {
                    int n = static_cast<int>(sl.chunks.size());
                    for (int k = 0; k < n; ++k) {
                        if (used_tgt & (1u << k)) continue;
                        CC_SHA256_CTX nxt = c;
                        const auto &ck = sl.chunks[k];
                        if (!ck.empty()) CC_SHA256_Update(&nxt, ck.data(), static_cast<CC_LONG>(ck.size()));
                        cur_assign.emplace_back(sl.id, k);
                        self(self, s + 1, nxt, used_tgt | (1u << k), used_kat);
                        cur_assign.pop_back();
                    }
                } else {
                    int n = static_cast<int>(sl.chunks.size());
                    for (int k = 0; k < n; ++k) {
                        if (used_kat & (1u << k)) continue;
                        CC_SHA256_CTX nxt = c;
                        const auto &ck = sl.chunks[k];
                        if (!ck.empty()) CC_SHA256_Update(&nxt, ck.data(), static_cast<CC_LONG>(ck.size()));
                        cur_assign.emplace_back(sl.id, k);
                        self(self, s + 1, nxt, used_tgt, used_kat | (1u << k));
                        cur_assign.pop_back();
                    }
                }
            };

            if (first_var == sp.slots.size()) {
                int idx = next_top.fetch_add(1);
                if (idx == 0) dfs(dfs, first_var, init_ctx, 0u, 0u);
            } else {
                const auto &sl = sp.slots[first_var];
                while (true) {
                    int k = next_top.fetch_add(1);
                    if (k >= top_opts) break;
                    CC_SHA256_CTX nxt = init_ctx;
                    const auto &ck = sl.chunks[k];
                    if (!ck.empty()) CC_SHA256_Update(&nxt, ck.data(), static_cast<CC_LONG>(ck.size()));
                    cur_assign.emplace_back(sl.id, k);
                    if (sl.kind == 1) {
                        dfs(dfs, first_var + 1, nxt, 1u << k, 0u);
                    } else {
                        dfs(dfs, first_var + 1, nxt, 0u, 1u << k);
                    }
                    cur_assign.pop_back();
                }
            }
            leaves_checked.fetch_add(local_leaves);
            chained_checked.fetch_add(local_chained);
        };

        std::vector<std::thread> pool;
        int nt = std::min(n_threads, std::max(1, top_opts));
        for (int i = 0; i < nt; ++i) pool.emplace_back(worker);
        for (auto &th : pool) th.join();

        std::cout << "  {\"name\": \"" << sp.name << "\", \"leaves_checked\": " << leaves_checked.load()
                  << ", \"chained_checked\": " << chained_checked.load()
                  << ", \"n_hits\": " << hits.size() << ", \"hits\": [";
        for (size_t hi = 0; hi < hits.size(); ++hi) {
            if (hi > 0) std::cout << ", ";
            std::cout << "{\"template\": \"" << hits[hi].template_name
                      << "\", \"digest\": \"" << hits[hi].digest_hex << "\", \"assignment\": {";
            for (size_t ai = 0; ai < hits[hi].assignment.size(); ++ai) {
                if (ai > 0) std::cout << ", ";
                std::cout << "\"" << hits[hi].assignment[ai].first << "\": " << hits[hi].assignment[ai].second;
            }
            std::cout << "}}";
        }
        std::cout << "]}" << (ti + 1 < specs.size() ? ",\n" : "\n");
    }
    std::cout << " ]\n}\n";
    return 0;
}
