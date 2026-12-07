// v5_sigma_enum.cpp -- Independent V-eval6 full 10! * 2! = 7,257,600 sigma-enumerator
// Uses macOS CommonCrypto (CC_SHA256) with 2 worker threads (respecting 2-thread limit).
//
// Input JSON-like line-based spec file (passed as argv[1], generated in /tmp):
//   Line 1: N_GROUPS
//   For each group g = 0..N_GROUPS-1:
//     GROUP <name> <n_tokens>
//     <hex_token_lower> (each >= 12 hex chars, up to 64 hex chars)
//   Then templates:
//     SECTION OP_DUMP
//       <n_fixed_parts=14>  (raw byte lengths + bytes for 14 fixed chunks separating 13 64-hex circuit hashes)
//     SECTION OP_CANON
//       <n_fixed_parts=14>
//     SECTION INV_WRAP        (v4.2 run-file digest wrapper around plain op_dump sha256)
//       <prefix_len> <prefix_bytes> <suffix_len> <suffix_bytes>
//     SECTION SIGMA_DUMP
//       <n_fixed_parts=11>  (separating 10 key strings "1".."10")
//     SECTION SIGMA_CANON
//       <n_fixed_parts=11>
//     SECTION JOINT_CANON
//       <n_fixed_parts=13>  (separating 10 target keys + 2 KAT keys in sorted ID order; KF "null" is fixed)
//     SECTION SLOT_META
//       13 lines: <role: T|K|F> <slot_index_in_role>  (for each of the 13 sorted IDs)
//     SECTION CIRCUIT_HASHES
//       10 lines for target slots (each 10 space-separated 64-hex hashes: hash[slot_t][base_idx])
//       2 lines for kat slots (each 2 space-separated 64-hex hashes: hash[slot_k][base_idx])
//       1 line for kf slot (1 64-hex hash)
//     SECTION KAT_KEYS
//       2 integers (e.g. 2 3)
//
// Enumerates ALL 10! * 2! = 7,257,600 (target_perm, kat_perm) assignments across:
//   1. op_dump (7,257,600)
//   2. op_canon (7,257,600)
//   3. v42_inv_digest over op_dump (7,257,600)
//   4. joint_canon (7,257,600)
//   5. id_sha_lines (7,257,600) -- sorted "<id>:<sha256>\n" lines
//   6. sigma_dump (3,628,800)
//   7. sigma_canon (3,628,800)
// Total SHA-256 evaluations: 43,545,600!
// Matches both full 64-hex tokens AND >=12-hex prefix tokens!
// Prints JSON summary to stdout (counts per group & family, plus recovered perm ONLY for groups tagged POSCTRL_*).

#include <CommonCrypto/CommonDigest.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

static inline void sha256_bytes(const void* data, size_t len, uint8_t out[32]) {
    CC_SHA256(data, static_cast<CC_LONG>(len), out);
}

static inline void to_hex64(const uint8_t digest[32], char hex[64]) {
    static const char lut[] = "0123456789abcdef";
    for (int i = 0; i < 32; ++i) {
        hex[2 * i] = lut[(digest[i] >> 4) & 0xF];
        hex[2 * i + 1] = lut[digest[i] & 0xF];
    }
}

static inline uint64_t prefix48(const uint8_t digest[32]) {
    return (static_cast<uint64_t>(digest[0]) << 40) |
           (static_cast<uint64_t>(digest[1]) << 32) |
           (static_cast<uint64_t>(digest[2]) << 24) |
           (static_cast<uint64_t>(digest[3]) << 16) |
           (static_cast<uint64_t>(digest[4]) << 8) |
           static_cast<uint64_t>(digest[5]);
}

static uint64_t hex12_to_u48(const std::string& s) {
    uint64_t v = 0;
    for (int i = 0; i < 12; ++i) {
        char c = s[i];
        uint64_t d = (c >= '0' && c <= '9') ? (c - '0') : (c - 'a' + 10);
        v = (v << 4) | d;
    }
    return v;
}

struct TargetToken {
    int group_idx;
    std::string hex; // >= 12 chars, <= 64 chars
};

struct HitRecord {
    int group_idx;
    std::string family;
    bool is_prefix;
    std::array<int, 10> perm_t;
    std::array<int, 2> perm_k;
};

struct Spec {
    std::vector<std::string> group_names;
    std::unordered_map<uint64_t, std::vector<TargetToken>> lookup;
    std::vector<std::string> op_dump_parts;     // 14
    std::vector<std::string> op_canon_parts;    // 14
    std::vector<std::string> id_lines_parts;    // 14
    std::string inv_prefix, inv_suffix;
    std::vector<std::string> sigma_dump_parts;  // 11
    std::vector<std::string> sigma_canon_parts; // 11
    std::vector<std::string> joint_canon_parts; // 13
    // 13 sorted IDs
    char slot_role[13];
    int slot_idx[13];
    // For joint_canon: 12 variable slots (10 target + 2 kat in sorted ID order)
    char joint_role[12];
    int joint_idx[12];
    std::string t_hashes[10][10]; // [slot_t][base_idx]
    std::string k_hashes[2][2];   // [slot_k][base_idx]
    std::string f_hash;
    int kat_keys[2];
};

static std::string read_len_bytes(std::istream& in) {
    size_t len = 0;
    in >> len;
    char nl = 0;
    in.get(nl); // consume single space or newline
    std::string s(len, '\0');
    if (len > 0) in.read(&s[0], static_cast<std::streamsize>(len));
    // consume trailing newline
    if (in.peek() == '\n') in.get();
    return s;
}

static bool load_spec(const std::string& path, Spec& sp) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    int ng = 0;
    in >> ng;
    sp.group_names.resize(ng);
    for (int g = 0; g < ng; ++g) {
        std::string kw, gname;
        int nt = 0;
        in >> kw >> gname >> nt;
        sp.group_names[g] = gname;
        for (int i = 0; i < nt; ++i) {
            std::string tok;
            in >> tok;
            if (tok.size() >= 12 && tok.size() <= 64) {
                uint64_t k48 = hex12_to_u48(tok);
                sp.lookup[k48].push_back({g, tok});
            }
        }
    }
    auto read_parts = [&](const std::string& expect_sec, int count, std::vector<std::string>& dst) {
        std::string kw, sec;
        int n = 0;
        in >> kw >> sec >> n;
        if (sec != expect_sec || n != count) {
            std::cerr << "Spec mismatch: got " << sec << " " << n << " expected " << expect_sec << " " << count << "\n";
            std::exit(2);
        }
        dst.resize(count);
        for (int i = 0; i < count; ++i) dst[i] = read_len_bytes(in);
    };
    read_parts("OP_DUMP", 14, sp.op_dump_parts);
    read_parts("OP_CANON", 14, sp.op_canon_parts);
    read_parts("ID_LINES", 14, sp.id_lines_parts);
    {
        std::vector<std::string> iw;
        read_parts("INV_WRAP", 2, iw);
        sp.inv_prefix = iw[0];
        sp.inv_suffix = iw[1];
    }
    read_parts("SIGMA_DUMP", 11, sp.sigma_dump_parts);
    read_parts("SIGMA_CANON", 11, sp.sigma_canon_parts);
    read_parts("JOINT_CANON", 13, sp.joint_canon_parts);
    {
        std::string kw, sec;
        in >> kw >> sec;
        int ji = 0;
        for (int i = 0; i < 13; ++i) {
            std::string r;
            int idx;
            in >> r >> idx;
            sp.slot_role[i] = r[0];
            sp.slot_idx[i] = idx;
            if (r[0] != 'F') {
                sp.joint_role[ji] = r[0];
                sp.joint_idx[ji] = idx;
                ji++;
            }
        }
    }
    {
        std::string kw, sec;
        in >> kw >> sec;
        for (int s = 0; s < 10; ++s)
            for (int b = 0; b < 10; ++b)
                in >> sp.t_hashes[s][b];
        for (int s = 0; s < 2; ++s)
            for (int b = 0; b < 2; ++b)
                in >> sp.k_hashes[s][b];
        in >> sp.f_hash;
    }
    {
        std::string kw, sec;
        in >> kw >> sec >> sp.kat_keys[0] >> sp.kat_keys[1];
    }
    return true;
}

static inline void check_digest(const Spec& sp, const uint8_t digest[32], const char* family,
                                const std::array<int, 10>& pt, const std::array<int, 2>& pk,
                                std::vector<HitRecord>& local_hits) {
    uint64_t k48 = prefix48(digest);
    auto it = sp.lookup.find(k48);
    if (it == sp.lookup.end()) return;
    char hex[64];
    to_hex64(digest, hex);
    for (const auto& t : it->second) {
        if (std::memcmp(hex, t.hex.data(), t.hex.size()) == 0) {
            local_hits.push_back({t.group_idx, family, t.hex.size() < 64, pt, pk});
        }
    }
}

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "Usage: sigma_enum <spec_file>\n";
        return 2;
    }
    Spec sp;
    if (!load_spec(argv[1], sp)) {
        std::cerr << "Failed to load spec\n";
        return 2;
    }

    auto t0 = std::chrono::steady_clock::now();

    // Precompute fixed buffers and offsets for OP_DUMP, OP_CANON, ID_LINES (all hashes are 64 bytes!)
    auto build_fixed_64 = [](const std::vector<std::string>& parts, std::string& buf, std::array<size_t, 13>& offs) {
        buf.clear();
        for (int i = 0; i < 13; ++i) {
            buf += parts[i];
            offs[i] = buf.size();
            buf.append(64, '0');
        }
        buf += parts[13];
    };

    std::string op_dump_tmpl, op_canon_tmpl, id_lines_tmpl;
    std::array<size_t, 13> op_dump_offs{}, op_canon_offs{}, id_lines_offs{};
    build_fixed_64(sp.op_dump_parts, op_dump_tmpl, op_dump_offs);
    build_fixed_64(sp.op_canon_parts, op_canon_tmpl, op_canon_offs);
    build_fixed_64(sp.id_lines_parts, id_lines_tmpl, id_lines_offs);

    std::string inv_tmpl = sp.inv_prefix;
    size_t inv_off = inv_tmpl.size();
    inv_tmpl.append(64, '0');
    inv_tmpl += sp.inv_suffix;

    // Precompute key strings "1".."10"
    const char* key_str[10] = {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10"};
    const size_t key_len[10] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 2};

    std::mutex mtx;
    std::vector<HitRecord> all_hits;
    uint64_t total_perms_t = 0;
    uint64_t total_hashes = 0;

    // Split by first element of 10-permutation (0..4 on thread 0, 5..9 on thread 1 -> 2 threads exact!)
    auto worker = [&](int first_lo, int first_hi) {
        std::string op_dump = op_dump_tmpl;
        std::string op_canon = op_canon_tmpl;
        std::string id_lines = id_lines_tmpl;
        std::string inv_buf = inv_tmpl;
        // Fill KF hash once (never changes!)
        for (int i = 0; i < 13; ++i) {
            if (sp.slot_role[i] == 'F') {
                std::memcpy(&op_dump[op_dump_offs[i]], sp.f_hash.data(), 64);
                std::memcpy(&op_canon[op_canon_offs[i]], sp.f_hash.data(), 64);
                std::memcpy(&id_lines[id_lines_offs[i]], sp.f_hash.data(), 64);
            }
        }
        std::string s_dump, s_canon, j_canon;
        s_dump.reserve(1024);
        s_canon.reserve(1024);
        j_canon.reserve(1024);

        std::vector<HitRecord> local_hits;
        uint64_t local_perms = 0;
        uint64_t local_hashes = 0;
        uint8_t dig[32], dig_inv[32];

        for (int first = first_lo; first < first_hi; ++first) {
            std::array<int, 10> p{};
            p[0] = first;
            int pos = 1;
            for (int v = 0; v < 10; ++v)
                if (v != first) p[pos++] = v;

            do {
                local_perms++;
                // 1. SIGMA_DUMP & SIGMA_CANON (3,628,800 target assignments: p[s]+1 is key for target slot s)
                s_dump.clear();
                s_canon.clear();
                for (int s = 0; s < 10; ++s) {
                    s_dump += sp.sigma_dump_parts[s];
                    s_dump.append(key_str[p[s]], key_len[p[s]]);
                    s_canon += sp.sigma_canon_parts[s];
                    s_canon.append(key_str[p[s]], key_len[p[s]]);
                }
                s_dump += sp.sigma_dump_parts[10];
                s_canon += sp.sigma_canon_parts[10];

                sha256_bytes(s_dump.data(), s_dump.size(), dig);
                check_digest(sp, dig, "sigma_dump", p, {0, 1}, local_hits);
                sha256_bytes(s_canon.data(), s_canon.size(), dig);
                check_digest(sp, dig, "sigma_canon", p, {0, 1}, local_hits);
                local_hashes += 2;

                // Fill target circuit hashes into op_dump, op_canon, id_lines
                for (int i = 0; i < 13; ++i) {
                    if (sp.slot_role[i] == 'T') {
                        int ts = sp.slot_idx[i];
                        const char* h = sp.t_hashes[ts][p[ts]].data();
                        std::memcpy(&op_dump[op_dump_offs[i]], h, 64);
                        std::memcpy(&op_canon[op_canon_offs[i]], h, 64);
                        std::memcpy(&id_lines[id_lines_offs[i]], h, 64);
                    }
                }

                // 2. Both KAT permutations (2! = 2) -> total 7,257,600
                for (int kp = 0; kp < 2; ++kp) {
                    std::array<int, 2> pk = (kp == 0) ? std::array<int, 2>{0, 1} : std::array<int, 2>{1, 0};
                    for (int i = 0; i < 13; ++i) {
                        if (sp.slot_role[i] == 'K') {
                            int ks = sp.slot_idx[i];
                            const char* h = sp.k_hashes[ks][pk[ks]].data();
                            std::memcpy(&op_dump[op_dump_offs[i]], h, 64);
                            std::memcpy(&op_canon[op_canon_offs[i]], h, 64);
                            std::memcpy(&id_lines[id_lines_offs[i]], h, 64);
                        }
                    }

                    // op_dump + v42_inv_digest over op_dump
                    sha256_bytes(op_dump.data(), op_dump.size(), dig);
                    check_digest(sp, dig, "op_dump", p, pk, local_hits);
                    to_hex64(dig, &inv_buf[inv_off]);
                    sha256_bytes(inv_buf.data(), inv_buf.size(), dig_inv);
                    check_digest(sp, dig_inv, "v42_inv_digest", p, pk, local_hits);

                    // op_canon
                    sha256_bytes(op_canon.data(), op_canon.size(), dig);
                    check_digest(sp, dig, "op_canon", p, pk, local_hits);

                    // id_lines
                    sha256_bytes(id_lines.data(), id_lines.size(), dig);
                    check_digest(sp, dig, "id_sha_lines", p, pk, local_hits);

                    // joint_canon
                    j_canon.clear();
                    for (int ji = 0; ji < 12; ++ji) {
                        j_canon += sp.joint_canon_parts[ji];
                        if (sp.joint_role[ji] == 'T') {
                            int kv = p[sp.joint_idx[ji]];
                            j_canon.append(key_str[kv], key_len[kv]);
                        } else {
                            int kv = sp.kat_keys[pk[sp.joint_idx[ji]]] - 1;
                            j_canon.append(key_str[kv], key_len[kv]);
                        }
                    }
                    j_canon += sp.joint_canon_parts[12];
                    sha256_bytes(j_canon.data(), j_canon.size(), dig);
                    check_digest(sp, dig, "joint_canon", p, pk, local_hits);

                    local_hashes += 5;
                }
            } while (std::next_permutation(p.begin() + 1, p.end()));
        }

        std::lock_guard<std::mutex> lk(mtx);
        total_perms_t += local_perms;
        total_hashes += local_hashes;
        all_hits.insert(all_hits.end(), local_hits.begin(), local_hits.end());
    };

    std::thread th0(worker, 0, 5);
    std::thread th1(worker, 5, 10);
    th0.join();
    th1.join();

    auto t1 = std::chrono::steady_clock::now();
    double elapsed = std::chrono::duration<double>(t1 - t0).count();

    // Emit JSON summary (never emit any ID or key mapping; for POSCTRL groups emit hit counts and whether unique)
    std::cout << "{\n";
    std::cout << "  \"n_target_perms\": " << total_perms_t << ",\n";
    std::cout << "  \"n_joint_perms\": " << (total_perms_t * 2) << ",\n";
    std::cout << "  \"total_sha256_evaluated\": " << total_hashes << ",\n";
    std::cout << "  \"elapsed_s\": " << elapsed << ",\n";
    std::cout << "  \"groups\": {\n";
    for (size_t g = 0; g < sp.group_names.size(); ++g) {
        std::unordered_map<std::string, int> by_fam;
        int total_g = 0;
        for (const auto& h : all_hits) {
            if (h.group_idx == static_cast<int>(g)) {
                by_fam[h.family]++;
                total_g++;
            }
        }
        std::cout << "    \"" << sp.group_names[g] << "\": {\"total_hits\": " << total_g << ", \"by_family\": {";
        bool first = true;
        for (const auto& kv : by_fam) {
            if (!first) std::cout << ", ";
            std::cout << "\"" << kv.first << "\": " << kv.second;
            first = false;
        }
        std::cout << "}}" << (g + 1 < sp.group_names.size() ? "," : "") << "\n";
    }
    std::cout << "  }\n}\n";
    return 0;
}
