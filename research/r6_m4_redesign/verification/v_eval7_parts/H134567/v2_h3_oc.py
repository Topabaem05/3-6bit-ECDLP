"""Independent V-eval7 verifier script 2: H3 End-to-End OC Verification on Frozen campaign_v4_3_1.json.

- Verifies F8 thresholds, sim_region, and s3_probe.py SHA-256 match v_eval6 identically.
- Cross-checks independent exact law tables against w8_hdirect / w11_campaign_v4 dmsim laws (label-invariant for targets).
- Compiles a temporary C alias-table row-order sampler under /tmp/v431_eval7_h_h3/ (deleted on exit) and validates
  it bit-for-bit against pinned analyst.order_guard, rule_s_v3, kfg_v41, s3_probe.f8_counts, and prejob_v431.evaluate.
- Runs 10,000 full end-to-end campaigns per scenario on the 3 gating H3 scenarios
  (K-median >= 0.99, K-layered >= 0.95, K-median-x1.5 >= 0.90) directly reading frozen campaign_v4_3_1.json.

Strictly read-only on repository files; writes output only to out/v2_h3_oc.json.
Never touches referee_sealed/, never runs git, never contacts IBM.
"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
OUT_DIR = os.path.join(R6, "verification/v_eval7_parts/H134567/out")
TMP_DIR = "/tmp/v431_eval7_h_h3"

CAMPAIGN_REL = "w16_campaign_v4_3_1/campaign_v4_3_1.json"
CAMPAIGN_SHA = "17bec9b8f0bd15da5ff024048c465088f31202ac4cad0969d4d8fc54f93fe4c8"
N_CAMPAIGNS = 10000
SCENARIOS = [
    ("K-median", 0.99),
    ("K-layered", 0.95),
    ("K-median-x1.5", 0.90),
]

# SPEC section 6 / v_h7plus_check settings for layout & sim_region check
SPEC_SETTINGS = {
    "K-median": dict(e2=0.002, e1=0.00025, e_ro=0.015, t1_us=265.0, t2_us=136.0),
    "K-layered": dict(e2=0.00335, e1=0.00025, e_ro=0.015, t1_us=265.0, t2_us=136.0),
    "K-median-x1.5": dict(e2=0.003, e1=0.000375, e_ro=0.0225, t1_us=265.0 / 1.5, t2_us=136.0 / 1.5),
}

C_SAMPLER_SRC = r"""
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>

static inline uint64_t rotl(const uint64_t x, int k) {
    return (x << k) | (x >> (64 - k));
}

static inline uint64_t splitmix64(uint64_t *x) {
    uint64_t z = (*x += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

typedef struct {
    uint64_t s[4];
} rng_t;

static void rng_seed(rng_t *r, uint64_t seed) {
    uint64_t x = seed;
    for (int i = 0; i < 4; i++) r->s[i] = splitmix64(&x);
}

static inline uint64_t rng_next(rng_t *r) {
    const uint64_t result = rotl(r->s[1] * 5, 7) * 9;
    const uint64_t t = r->s[1] << 17;
    r->s[2] ^= r->s[0];
    r->s[3] ^= r->s[1];
    r->s[1] ^= r->s[2];
    r->s[0] ^= r->s[3];
    r->s[2] ^= t;
    r->s[3] = rotl(r->s[3], 45);
    return result;
}

static inline double rng_u01(rng_t *r) {
    return (double)(rng_next(r) >> 11) * (1.0 / 9007199254740992.0);
}

static void build_alias(const double *p, double *prob, uint8_t *alias) {
    double scaled[256];
    int small[256], large[256];
    int ns = 0, nl = 0;
    double sum = 0.0;
    for (int i = 0; i < 256; i++) sum += p[i];
    for (int i = 0; i < 256; i++) {
        scaled[i] = (p[i] / sum) * 256.0;
        if (scaled[i] < 1.0) small[ns++] = i;
        else large[nl++] = i;
    }
    while (ns > 0 && nl > 0) {
        int s = small[--ns];
        int l = large[--nl];
        prob[s] = scaled[s];
        alias[s] = (uint8_t)l;
        scaled[l] = (scaled[l] + scaled[s]) - 1.0;
        if (scaled[l] < 1.0) small[ns++] = l;
        else large[nl++] = l;
    }
    while (nl > 0) {
        int l = large[--nl];
        prob[l] = 1.0;
        alias[l] = (uint8_t)l;
    }
    while (ns > 0) {
        int s = small[--ns];
        prob[s] = 1.0;
        alias[s] = (uint8_t)s;
    }
}

static inline uint8_t draw_alias(rng_t *r, const double *prob, const uint8_t *alias) {
    uint64_t w = rng_next(r);
    uint8_t idx = (uint8_t)(w & 255ULL);
    double u = (double)(w >> 11) * (1.0 / 9007199254740992.0);
    return (u < prob[idx]) ? idx : alias[idx];
}

/* Sample T tables of N shots in genuine row order.
   Outputs:
     d0_out: (T, 256) int32 counts for (t % 8) < 2
     d1_out: (T, 256) int32 counts for (t % 8) >= 2
     og_flags: (T,) uint8 order_guard flag (1 if flagged)
   If raw_out != NULL, writes the raw uint8 cells of shape (T, N). */
void sample_tables(
    const double *p,
    int N,
    int T,
    uint64_t seed,
    double og_z,
    double og_frac,
    int32_t *d0_out,
    int32_t *d1_out,
    uint8_t *og_flags,
    uint8_t *raw_out
) {
    double prob[256];
    uint8_t alias[256];
    build_alias(p, prob, alias);
    rng_t rng;
    rng_seed(&rng, seed);

    for (int trial = 0; trial < T; trial++) {
        int32_t *c0 = d0_out + (size_t)trial * 256;
        int32_t *c1 = d1_out + (size_t)trial * 256;
        memset(c0, 0, 256 * sizeof(int32_t));
        memset(c1, 0, 256 * sizeof(int32_t));
        int32_t cu[16] = {0};
        int32_t cv[16] = {0};
        int Ax = 0, Au = 0, Av = 0;
        int prev_x = -1, prev_u = -1, prev_v = -1;
        uint8_t *raw_row = raw_out ? (raw_out + (size_t)trial * (size_t)N) : NULL;

        for (int t = 0; t < N; t++) {
            uint8_t x = draw_alias(&rng, prob, alias);
            uint8_t u = x >> 4;
            uint8_t v = x & 15;
            if ((t & 7) < 2) c0[x]++;
            else c1[x]++;
            cu[u]++;
            cv[v]++;
            if (t > 0) {
                if (x == prev_x) Ax++;
                if (u == prev_u) Au++;
                if (v == prev_v) Av++;
            }
            prev_x = x;
            prev_u = u;
            prev_v = v;
            if (raw_row) raw_row[t] = x;
        }
        double Ex = 0.0, Eu = 0.0, Ev = 0.0;
        for (int x = 0; x < 256; x++) {
            double cx = (double)(c0[x] + c1[x]);
            Ex += cx * (cx - 1.0);
        }
        for (int i = 0; i < 16; i++) {
            double du = (double)cu[i];
            double dv = (double)cv[i];
            Eu += du * (du - 1.0);
            Ev += dv * (dv - 1.0);
        }
        double dn = (double)N;
        Ex /= dn; Eu /= dn; Ev /= dn;
        double tx = Ex + og_z * sqrt(Ex + 1.0) + og_frac * dn;
        double tu = Eu + og_z * sqrt(Eu + 1.0) + og_frac * dn;
        double tv = Ev + og_z * sqrt(Ev + 1.0) + og_frac * dn;
        og_flags[trial] = ((double)Ax > tx || (double)Au > tu || (double)Av > tv) ? 1 : 0;
    }
}
"""


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_verified_mod(rel_path: str, expected_sha: str, mod_name: str):
    path = os.path.join(R6, rel_path)
    with open(path, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != expected_sha:
        raise RuntimeError(f"SHA mismatch for {rel_path}: {got} != {expected_sha}")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    exec(compile(raw, path, "exec"), mod.__dict__)
    return mod


def wilson95(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def cp95_two_sided(k: int, n: int) -> list[float]:
    from scipy.stats import beta
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return [lo, hi]


def cp95_one_sided_upper(k: int, n: int) -> float:
    from scipy.stats import beta
    return 1.0 if k == n else float(beta.ppf(0.95, k + 1, n - k))


def build_c_sampler():
    os.makedirs(TMP_DIR, exist_ok=True)
    c_path = os.path.join(TMP_DIR, "sampler.c")
    so_path = os.path.join(TMP_DIR, "libsampler.so")
    with open(c_path, "w", encoding="utf-8") as fh:
        fh.write(C_SAMPLER_SRC)
    subprocess.run(["cc", "-O3", "-shared", "-fPIC", c_path, "-o", so_path, "-lm"], check=True)
    lib = ctypes.CDLL(so_path)
    lib.sample_tables.argtypes = [
        ctypes.POINTER(ctypes.c_double),
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint64,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_int32),
        ctypes.POINTER(ctypes.c_uint8),
        ctypes.POINTER(ctypes.c_uint8),
    ]
    lib.sample_tables.restype = None
    return lib


def sample_batch(lib, p: np.ndarray, N: int, T: int, seed: int, og_z: float, og_frac: float, keep_raw: bool = False):
    p64 = np.ascontiguousarray(p.ravel(), dtype=np.float64)
    p64 = p64 / p64.sum()
    d0 = np.empty((T, 256), dtype=np.int32)
    d1 = np.empty((T, 256), dtype=np.int32)
    og = np.empty(T, dtype=np.uint8)
    raw = np.empty((T, N), dtype=np.uint8) if keep_raw else None
    raw_ptr = raw.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)) if keep_raw else ctypes.POINTER(ctypes.c_uint8)()
    lib.sample_tables(
        p64.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        int(N),
        int(T),
        ctypes.c_uint64(seed),
        ctypes.c_double(og_z),
        ctypes.c_double(og_frac),
        d0.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        d1.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        og.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        raw_ptr,
    )
    return d0, d1, og, raw


def build_f8_vectors(expected_patterns: dict[str, str]) -> dict[str, dict[str, np.ndarray]]:
    """Precompute exact per-cell integer weight vectors for all 6 F8 stats on PRB_PAT and PRB_PATC."""
    x = np.arange(256, dtype=np.int64)
    u, v = x >> 4, x & 15
    rec = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1)  # (256, 8)
    vecs = {}
    for cid in ("PRB_PAT", "PRB_PATC"):
        bits = expected_patterns[cid]
        p = np.array([int(b) for b in bits], dtype=np.int64)
        err = rec != p[None, :]
        fresh = err.copy()
        fresh[:, 1:] &= ~err[:, :-1]
        d = {k: np.zeros(256, dtype=np.int64) for k in ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")}
        d[f"first_{int(p[0])}"] = err[:, 0].astype(np.int64)
        for b in (0, 1):
            cols = [i for i in range(1, 8) if int(p[i]) == b]
            if cols:
                d[f"pooled_{b}"] = err[:, cols].sum(axis=1).astype(np.int64)
                d[f"fresh_{b}"] = fresh[:, cols].sum(axis=1).astype(np.int64)
        vecs[cid] = d
    return vecs


def make_synthetic_prejob_export(raw_map: dict[str, np.ndarray], campaign: dict) -> dict:
    blk = campaign["calibration_prejob"]
    pubs = []
    for p in blk["pubs"]:
        cid = p["id"]
        arr = np.asarray(raw_map[cid], dtype=np.uint8)
        raw_bytes = arr.tobytes()
        pubs.append({
            "id": cid,
            "n": int(len(arr)),
            "cells_b64": base64.b64encode(raw_bytes).decode("ascii"),
            "cells_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "metadata_id_checked": True,
        })
    return {
        "job": blk["job_name"],
        "exporter_sha256": campaign["pins"]["w10_tools/operator/export_shots.py"],
        "pubs": pubs,
    }


def main() -> int:
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Load frozen campaign_v4_3_1.json & verify SHA-256
    cpath = os.path.join(R6, CAMPAIGN_REL)
    got_csha = sha256_file(cpath)
    if got_csha != CAMPAIGN_SHA:
        raise RuntimeError(f"campaign_v4_3_1.json sha mismatch: {got_csha}")
    with open(cpath, "r", encoding="utf-8") as fh:
        c431 = json.load(fh)
    with open(os.path.join(R6, "w15_campaign_v4_3/campaign_v4_3.json"), "r", encoding="utf-8") as fh:
        c43 = json.load(fh)
    with open(os.path.join(R6, "verification/v_eval6_parts/H3H5/results.json"), "r", encoding="utf-8") as fh:
        ve6_h3 = json.load(fh)["H3"]

    pins = c431["pins"]
    # Verify F8 thresholds, sim_region, s3_probe.py SHA-256 against v_eval6
    pr = c431["operator_chain"]["probe_rules"]
    th = pr["thresholds"]
    sr = c431["operator_chain"]["settings"]["layout"]["sim_region"]
    lay = c431["operator_chain"]["settings"]["layout"]
    s3_rel = "w16_campaign_v4_3_1/USER_PACKAGE/guide/ref/s3_probe.py"
    s3_sha = sha256_file(os.path.join(R6, s3_rel))
    s3_sha_v43 = c43["pins"]["w15_campaign_v4_3/USER_PACKAGE/guide/ref/s3_probe.py"]

    want_dns = {"first_1": 41, "first_0": 73, "pooled_0": 583, "pooled_1": 659, "fresh_0": 303, "fresh_1": 357}
    want_adv = {"first_1": 28, "first_0": 48, "pooled_0": 381, "pooled_1": 442, "fresh_0": 202, "fresh_1": 250}
    pin_continuity = {
        "F8_do_not_start_counts": th["F8_do_not_start_counts"],
        "F8_do_not_start_exact_match": (
            th["F8_do_not_start_counts"] == want_dns == ve6_h3["f8_probe_verification"]["recalibrated_dns_counts"]
        ),
        "F8_other_placement_counts": th["F8_other_placement_counts"],
        "F8_other_placement_exact_match": (
            th["F8_other_placement_counts"] == want_adv == ve6_h3["f8_probe_verification"]["recalibrated_adv_counts"]
        ),
        "sim_region": sr,
        "sim_region_exact_match": (
            sr["t1_min_us"] == 176.6
            and sr["t2_min_us"] == 90.6
            and sr == c43["operator_chain"]["settings"]["layout"]["sim_region"]
        ),
        "s3_probe_sha256": s3_sha,
        "s3_probe_matches_v43_and_pin": (s3_sha == pins[s3_rel] == s3_sha_v43) and s3_sha.startswith("3ad98705"),
    }

    # Load pinned modules directly from frozen campaign_v4_3_1.json
    # Note: s3_probe imports hwlib from its own directory
    guide_ref_dir = os.path.join(R6, "w16_campaign_v4_3_1/USER_PACKAGE/guide/ref")
    sys.path.insert(0, guide_ref_dir)
    s3_probe = load_verified_mod(s3_rel, pins[s3_rel], "s3_probe_v431")
    prejob_rel = c431["calibration_prejob"]["module_file"]
    prejob = load_verified_mod(prejob_rel, pins[prejob_rel], "prejob_v431_pinned")
    rule_rel = "w9_rules3/rule_s_v3.py"
    rule_mod = load_verified_mod(rule_rel, pins[rule_rel], "rule_s_v3_v431")
    kfg_rel = c431["kf_g"]["module_file"]
    kfg_mod = load_verified_mod(kfg_rel, pins[kfg_rel], "kfg_v41_v431")
    an_rel = "w10_tools/analyst/analyst.py"
    an_mod = load_verified_mod(an_rel, pins[an_rel], "analyst_v431")
    rx_rel = c431["duplicate_key_block"]["code"].split(":")[0].strip()
    rx_mod = load_verified_mod(rx_rel, pins[rx_rel], "rule_v42_extras_v431")
    po_rel = c431["job_b_pub_order"]["module_file"]
    po_mod = load_verified_mod(po_rel, pins[po_rel], "pub_order_v41_v431")

    prereg_path = os.path.join(R6, "w9_rules3/prereg_rule_s_v3.json")
    rule_s = rule_mod.RuleS(prereg_path, design=c431["design"]["rule_design"], expected_sha256=c431["rule"]["prereg_sha256"])

    # Verify s3_probe.probe_constants(c431) reads the exact frozen thresholds
    K_probe = s3_probe.probe_constants(c431)
    assert K_probe["F8_do_not_start_counts"] == want_dns
    assert K_probe["F8_other_placement_counts"] == want_adv
    assert K_probe["source"] == "registration operator_chain.probe_rules"

    # Load precomputed exact laws and cross-check against w8_hdirect / w11_campaign_v4
    ind_laws = np.load(os.path.join(R6, "verification/v_eval6_parts/H3H5/out/laws_independent.npz"))
    w8_laws = np.load(os.path.join(R6, "w8_hdirect/out/laws_dmsim.npz"))
    kf0_laws = np.load(os.path.join(R6, "w8_hdirect/out/kf0_laws_dmsim.npz"))
    cal4_laws = np.load(os.path.join(R6, "w11_campaign_v4/out/cal_laws_x4.npz"))

    tids = [p["id"] for p in c431["jobs"][1]["pubs"] if p["role"] == "target"]
    kf_id = [p["id"] for p in c431["jobs"][0]["pubs"] if p["role"] == "kf"][0]
    law_crosscheck = {}
    for scen, _ in SCENARIOS:
        d_kf = float(np.max(np.abs(ind_laws[f"{scen}__KF"].ravel() - w8_laws[f"{kf_id}|{scen}"].ravel())))
        d_kf0 = float(np.max(np.abs(ind_laws[f"{scen}__KF0"].ravel() - kf0_laws[f"KF0|{scen}"].ravel())))
        d_cals = {
            "CALA": float(np.max(np.abs(ind_laws[f"{scen}__CALA"].ravel() - w8_laws[f"CALA|{scen}"].ravel()))),
            "CALB": float(np.max(np.abs(ind_laws[f"{scen}__CALB"].ravel() - w8_laws[f"CALB|{scen}"].ravel()))),
            "CALC": float(np.max(np.abs(ind_laws[f"{scen}__CALC"].ravel() - cal4_laws[f"CALC|{scen}"].ravel()))),
            "CALD": float(np.max(np.abs(ind_laws[f"{scen}__CALD"].ravel() - cal4_laws[f"CALD|{scen}"].ravel()))),
        }
        A = [ind_laws[f"{scen}__key_{k}"].ravel() for k in range(1, 11)]
        B = [w8_laws[f"{tid}|{scen}"].ravel() for tid in tids]
        dm = np.array([[float(np.max(np.abs(a - b))) for b in B] for a in A])
        bijection_ok = len(set(dm.argmin(axis=1).tolist())) == 10
        law_crosscheck[scen] = {
            "KF_max_abs_diff": d_kf,
            "KF0_max_abs_diff": d_kf0,
            "cals_max_abs_diff": d_cals,
            "targets_multiset_max_abs_diff": float(dm.min(axis=1).max()),
            "targets_bijection_ok": bijection_ok,
        }

    # Build C alias-table sampler in /tmp/v431_eval7_h_h3/ and validate thoroughly
    lib = build_c_sampler()
    try:
        og_z = float(c431["order_guard"]["z"])
        og_frac = float(c431["order_guard"]["frac"])
        f8_vecs = build_f8_vectors(K_probe["expected_patterns"])
        f8_keys = list(s3_probe.F8_STAT_KEYS)

        # Validation 1: 1,000,000-shot chi2 GOF on K-median-x1.5 key_1
        p_test = ind_laws["K-median-x1.5__key_1"].ravel()
        d0_g, d1_g, _, _ = sample_batch(lib, p_test, 1000000, 1, 9990001, og_z, og_frac, keep_raw=False)
        obs = (d0_g[0] + d1_g[0]).astype(np.float64)
        exp = p_test * 1000000.0
        chi2_stat = float(((obs - exp) ** 2 / exp).sum())
        from scipy.stats import chi2 as chi2_dist
        chi2_p = float(chi2_dist.sf(chi2_stat, df=255))

        # Validation 2: 200-draw bit-exact cross-check of C sampler + batch F8 + batch prejob against pinned modules
        val_mismatches = {"order_guard": 0, "rule_s_split": 0, "kfg_split": 0, "f8_s3_probe": 0, "prejob_v431": 0}
        p_pat = ind_laws["K-median-x1.5__PRB_PAT"].ravel()
        p_patc = ind_laws["K-median-x1.5__PRB_PATC"].ravel()
        d0_pat, d1_pat, og_pat, raw_pat = sample_batch(lib, p_pat, 512, 200, 9990101, og_z, og_frac, keep_raw=True)
        d0_patc, d1_patc, og_patc, raw_patc = sample_batch(lib, p_patc, 1024, 200, 9990102, og_z, og_frac, keep_raw=True)
        c_pat = (d0_pat + d1_pat).astype(np.int64)
        c_patc = (d0_patc + d1_patc).astype(np.int64)

        for i in range(200):
            # Check order_guard & split against pinned analyst/rule_s/kfg
            og_ref = an_mod.order_guard(raw_pat[i], og_z, og_frac)["flag"]
            if bool(og_pat[i]) != bool(og_ref):
                val_mismatches["order_guard"] += 1
            f_ref, d0_ref, d1_ref = rule_s.counts_from_cells(raw_patc[i])
            if not (np.array_equal(d0_patc[i], d0_ref) and np.array_equal(d1_patc[i], d1_ref)):
                val_mismatches["rule_s_split"] += 1
            kd0, kd1 = kfg_mod.split_counts(raw_patc[i])
            if not (np.array_equal(d0_patc[i], kd0) and np.array_equal(d1_patc[i], kd1)):
                val_mismatches["kfg_split"] += 1
            # Check F8 counts against pinned s3_probe.f8_counts
            per = {"PRB_PAT": (raw_pat[i], None), "PRB_PATC": (raw_patc[i], None)}
            cnt_ref, _ = s3_probe.f8_counts(per, K_probe["expected_patterns"])
            for k in f8_keys:
                cnt_fast = int(c_pat[i] @ f8_vecs["PRB_PAT"][k] + c_patc[i] @ f8_vecs["PRB_PATC"][k])
                if cnt_fast != cnt_ref[k]:
                    val_mismatches["f8_s3_probe"] += 1

        # Cross-check prejob_v431.evaluate on 50 full synthetic PRE draws
        pre_pubs = [p["id"] for p in c431["calibration_prejob"]["pubs"]]
        pre_raws = {}
        pre_cnts = {}
        for idx_p, cid in enumerate(pre_pubs):
            d0p, d1p, _, rawp = sample_batch(lib, ind_laws[f"K-median-x1.5__{cid}"].ravel(), 2048, 50,
                                             9990200 + idx_p, og_z, og_frac, keep_raw=True)
            pre_raws[cid] = rawp
            pre_cnts[cid] = (d0p + d1p).astype(np.int64)
        h_pre = {r: prejob.STATS[r]() for r in ("S_leak", "S_q0", "S_q1")}
        pre_rules = c431["calibration_prejob"]["rules"]
        pre_exp_cells = {p["id"]: int(p["expected_cell"]) for p in c431["calibration_prejob"]["pubs"]}
        for i in range(50):
            exp_dict = make_synthetic_prejob_export({cid: pre_raws[cid][i] for cid in pre_pubs}, c431)
            ev = prejob.evaluate(exp_dict, c431, usage_s=10.0, remaining_after_s=450.0)
            fast_ok = True
            for cid in pre_pubs:
                if int(np.argmax(pre_cnts[cid][i])) != pre_exp_cells[cid]:
                    fast_ok = False
            for rname, rule in pre_rules.items():
                val_cnt = int(pre_cnts[rule["circuit"]][i] @ h_pre[rname])
                if val_cnt != ev["statistics"][rname]["count"]:
                    val_mismatches["prejob_v431"] += 1
                if val_cnt > int(rule["count_threshold"]):
                    fast_ok = False
            if (ev["verdict"] == "START") != fast_ok:
                val_mismatches["prejob_v431"] += 1

        # Cross-check pub_order_v41 on 200 draws with frozen campaign_v4_3_1.json Job B ID list
        reg_b_ids = [p["id"] for p in c431["jobs"][1]["pubs"]]
        po_ok = 0
        for _ in range(200):
            s_hex = po_mod.new_seed()
            comm = po_mod.commitment(s_hex, reg_b_ids)
            order = po_mod.derive_order(s_hex, reg_b_ids)
            vr = po_mod.verify(s_hex, comm, reg_b_ids, order, order)
            if vr["ok"]:
                po_ok += 1

        # Extract campaign parameters directly from frozen campaign_v4_3_1.json
        N_T = int(c431["N_T"])
        N_CAN_A_AB = int(c431["constants"]["N_CAL_A_CALA_CALB"])
        N_CAN = int(c431["constants"]["N_CAL_canary"])
        cal_expected = {k: an_mod.pattern_cell([int(b) for b in v]) for k, v in c431["calibration"]["patterns"].items()}
        kfg_alpha = float(c431["kf_g"]["alpha_KF"])
        kfg_lams = tuple(float(x) for x in c431["kf_g"]["lambdas"])
        kfg_thr = float(kfg_mod.threshold(kfg_alpha))
        assert abs(kfg_thr - float(c431["kf_g"]["threshold_log_E"])) < 1e-12
        kat_keys = list(c431["kat_key_set"])  # [2, 3]
        assert kat_keys == [2, 3]

        # Abstract target IDs -> keys 1..10 (no repo ID->key mapping!)
        abs_tids = [f"T{k:02d}" for k in range(1, 11)]
        true_map = {f"T{k:02d}": k for k in range(1, 11)}
        # Align cell indices where u == v for F5
        diag_mask = np.array([(x >> 4) == (x & 15) for x in range(256)], dtype=np.int64)
        f5_min = float(K_probe["F5_min_frac_u_equals_v"])
        pat_exp_cell = an_mod.pattern_cell([int(b) for b in K_probe["expected_patterns"]["PRB_PAT"]])
        patc_exp_cell = an_mod.pattern_cell([int(b) for b in K_probe["expected_patterns"]["PRB_PATC"]])

        # 2. Run 10,000 full campaigns per scenario on the 3 gating scenarios
        scenario_results = {}
        seed_base = 20261208431000
        for s_idx, (scen, target_thr) in enumerate(SCENARIOS):
            st_s = time.time()
            sp = SPEC_SETTINGS[scen]
            layout_ok = (
                sp["e2"] <= lay["cz_error_max"]
                and sp["e_ro"] <= lay["readout_error_max_control"]
                and sp["t1_us"] >= lay["t1_min_us"]
                and sp["t2_us"] >= lay["t2_min_us"]
            )
            sim_region_ok = (
                sp["e2"] <= sr["cz_error_max"]
                and sp["e_ro"] <= sr["readout_error_max"]
                and sp["t1_us"] >= sr["t1_min_us"]
                and sp["t2_us"] >= sr["t2_min_us"]
                and sp["e1"] <= sr["sq_error_max"]
            )

            s_seed = seed_base + s_idx * 1000
            T = N_CAMPAIGNS

            # ---- P1 Probe ----
            d0_al, d1_al, og_al, _ = sample_batch(lib, ind_laws[f"{scen}__PRB_ALIGN"], 2048, T, s_seed + 1, og_z, og_frac)
            d0_pt, d1_pt, og_pt, _ = sample_batch(lib, ind_laws[f"{scen}__PRB_PAT"], 512, T, s_seed + 2, og_z, og_frac)
            d0_pc, d1_pc, og_pc, _ = sample_batch(lib, ind_laws[f"{scen}__PRB_PATC"], 1024, T, s_seed + 3, og_z, og_frac)
            c_al = (d0_al + d1_al).astype(np.int64)
            c_pt = (d0_pt + d1_pt).astype(np.int64)
            c_pc = (d0_pc + d1_pc).astype(np.int64)

            f5_ok = ((c_al @ diag_mask) / 2048.0) >= f5_min
            f6_ok = (og_al == 0)
            f7_ok = (np.argmax(c_pt, axis=1) == pat_exp_cell) & (np.argmax(c_pc, axis=1) == patc_exp_cell)
            f6b_ok = (og_pt == 0) & (og_pc == 0)

            f8_dns_fail = np.zeros(T, dtype=bool)
            f8_adv_flag = np.zeros(T, dtype=bool)
            for k in f8_keys:
                cnt_k = c_pt @ f8_vecs["PRB_PAT"][k] + c_pc @ f8_vecs["PRB_PATC"][k]
                f8_dns_fail |= (cnt_k > K_probe["F8_do_not_start_counts"][k])
                f8_adv_flag |= (cnt_k > K_probe["F8_other_placement_counts"][k])
            p1_pass = f5_ok & f6_ok & f7_ok & f6b_ok & (~f8_dns_fail)
            p1_dns_count = int((~p1_pass).sum())
            p1_adv_count = int(f8_adv_flag.sum())

            # ---- PRE-JOB (prejob_v431) ----
            pre_pass = np.ones(T, dtype=bool)
            pre_c_map = {}
            for idx_p, cid in enumerate(pre_pubs):
                d0p, d1p, _, _ = sample_batch(lib, ind_laws[f"{scen}__{cid}"], 2048, T, s_seed + 10 + idx_p, og_z, og_frac)
                cp = (d0p + d1p).astype(np.int64)
                pre_c_map[cid] = cp
                pre_pass &= (np.argmax(cp, axis=1) == pre_exp_cells[cid])
            for rname, rule in pre_rules.items():
                cnt_r = pre_c_map[rule["circuit"]] @ h_pre[rname]
                pre_pass &= (cnt_r <= int(rule["count_threshold"]))
            pre_dns_after_p1 = int((p1_pass & (~pre_pass)).sum())
            pre_dns_total = int((~pre_pass).sum())

            # ---- Job A Gate ----
            # 2 KATs (k=2, 3), KF, CALA, CALB (8192), CALC, CALD (2048)
            gate_pass = np.ones(T, dtype=bool)
            false_raw_kats = 0
            kf_cert_any = 0
            max_kfg_log_e = -1e9

            for idx_k, kk in enumerate(kat_keys):
                d0k, d1k, ogk, _ = sample_batch(lib, ind_laws[f"{scen}__key_{kk}"], N_T, T, s_seed + 20 + idx_k, og_z, og_frac)
                rk = rule_s.decide_batch(d0k + d1k, d0k, d1k, return_pairs=False)
                cert_k = np.where(ogk == 0, rk["cert_key"], 0)
                false_raw_kats += int(((cert_k != 0) & (cert_k != kk)).sum())
                gate_pass &= (ogk == 0) & (cert_k == kk)

            d0_kfa, d1_kfa, og_kfa, _ = sample_batch(lib, ind_laws[f"{scen}__KF"], N_T, T, s_seed + 25, og_z, og_frac)
            rkfa = rule_s.decide_batch(d0_kfa + d1_kfa, d0_kfa, d1_kfa, return_pairs=False)
            kfg_a = kfg_mod.kfg_log_e(d0_kfa, d1_kfa, lams=kfg_lams)
            max_kfg_log_e = max(max_kfg_log_e, float(kfg_a.max()))
            kf_cert_any += int((rkfa["cert_key"] != 0).sum())
            gate_pass &= (og_kfa == 0) & (rkfa["cert_key"] == 0) & (~rkfa["indep_reject"]) & (kfg_a < kfg_thr)

            for idx_c, (cname, nsh) in enumerate([("CALA", N_CAN_A_AB), ("CALB", N_CAN_A_AB), ("CALC", N_CAN), ("CALD", N_CAN)]):
                d0c, d1c, ogc, _ = sample_batch(lib, ind_laws[f"{scen}__{cname}"], nsh, T, s_seed + 30 + idx_c, og_z, og_frac)
                cc = d0c + d1c
                gate_pass &= (ogc == 0) & (np.argmax(cc, axis=1) == cal_expected[cname])

            reach_A = p1_pass & pre_pass
            gateA_stop = int((reach_A & (~gate_pass)).sum())
            reach_B = reach_A & gate_pass

            # ---- Job B (Replica validity + 10 Targets + rule_v42_extras) ----
            # Draw Job B for all T campaigns (or mask by reach_B; running full T is simpler and gives clean statistics on reach_B)
            jobB_valid = np.ones(T, dtype=bool)
            for idx_k, kk in enumerate(kat_keys):
                d0k, d1k, ogk, _ = sample_batch(lib, ind_laws[f"{scen}__key_{kk}"], N_T, T, s_seed + 40 + idx_k, og_z, og_frac)
                rk = rule_s.decide_batch(d0k + d1k, d0k, d1k, return_pairs=False)
                cert_k = np.where(ogk == 0, rk["cert_key"], 0)
                false_raw_kats += int(((cert_k != 0) & (cert_k != kk) & reach_B).sum())
                jobB_valid &= (ogk == 0) & (cert_k == kk)

            d0_kfb, d1_kfb, og_kfb, _ = sample_batch(lib, ind_laws[f"{scen}__KF"], N_T, T, s_seed + 45, og_z, og_frac)
            rkfb = rule_s.decide_batch(d0_kfb + d1_kfb, d0_kfb, d1_kfb, return_pairs=False)
            kfg_b = kfg_mod.kfg_log_e(d0_kfb, d1_kfb, lams=kfg_lams)
            if reach_B.any():
                max_kfg_log_e = max(max_kfg_log_e, float(kfg_b[reach_B].max()))
            kf_cert_any += int(((rkfb["cert_key"] != 0) & reach_B).sum())
            jobB_valid &= (og_kfb == 0) & (rkfb["cert_key"] == 0) & (~rkfb["indep_reject"]) & (kfg_b < kfg_thr)

            for idx_c, cname in enumerate(("CALA", "CALB", "CALC", "CALD")):
                d0c, d1c, ogc, _ = sample_batch(lib, ind_laws[f"{scen}__{cname}"], N_CAN, T, s_seed + 50 + idx_c, og_z, og_frac)
                cc = d0c + d1c
                jobB_valid &= (ogc == 0) & (np.argmax(cc, axis=1) == cal_expected[cname])

            jobB_invalid_cnt = int((reach_B & (~jobB_valid)).sum())
            valid_B_mask = reach_B & jobB_valid

            # 10 targets
            cert_mat = np.zeros((T, 10), dtype=np.int64)
            min_true_pair_margin = 1e9
            max_wrong_pair_min_log_e = -1e9
            false_raw_targets = 0
            for k in range(1, 11):
                d0t, d1t, ogt, _ = sample_batch(lib, ind_laws[f"{scen}__key_{k}"], N_T, T, s_seed + 60 + k, og_z, og_frac)
                rt = rule_s.decide_batch(d0t + d1t, d0t, d1t, return_pairs=False)
                ck = np.where(ogt == 0, rt["cert_key"], 0)
                cert_mat[:, k - 1] = ck
                if reach_B.any():
                    false_raw_targets += int(((ck != 0) & (ck != k) & reach_B).sum())
                    pm = rt["pair_min_log_e"][reach_B]  # (n_rb, 10)
                    true_m = float((pm[:, k - 1] - rule_s.thr1).min())
                    min_true_pair_margin = min(min_true_pair_margin, true_m)
                    wrong_cols = [j for j in range(10) if j != k - 1]
                    max_wrong_pair_min_log_e = max(max_wrong_pair_min_log_e, float(pm[:, wrong_cols].max()))

            # Apply pinned rule_v42_extras.target_statuses_v42 on every valid Job B
            n_success = 0
            n_partial = 0
            n_partial_dup = 0
            n_false_reported_campaigns = 0
            n_false_reported_targets = 0
            n_no_conc_valid_b = 0
            n_dup_flagged = 0
            p_spot_checks_ok = True
            p_spot_checked = 0

            valid_indices = np.nonzero(valid_B_mask)[0]
            for idx_pos, i in enumerate(valid_indices):
                row = cert_mat[i]
                cert_dict = {abs_tids[j]: (int(row[j]) if row[j] != 0 else None) for j in range(10)}
                do_p = (idx_pos < 25) or not all(row[j] == j + 1 for j in range(10))
                st = rx_mod.target_statuses_v42(cert_dict, true_map, compute_p=do_p)
                if do_p:
                    p_spot_checked += 1
                    if st["outcome"] == "success" and st["randomisation"]["p"] != "1/3628800":
                        p_spot_checks_ok = False
                oc = st["outcome"]
                if st["duplicate_flag"]:
                    n_dup_flagged += 1
                if oc == "success":
                    n_success += 1
                elif oc == "partial":
                    n_partial += 1
                elif oc == rx_mod.PARTIAL_DUP:
                    n_partial_dup += 1
                elif oc == "failure-false-certification":
                    n_false_reported_campaigns += 1
                    n_false_reported_targets += int(st["n_false"])
                else:
                    n_no_conc_valid_b += 1

            p_succ = n_success / T
            met = bool(layout_ok and sim_region_ok and (p_succ >= target_thr) and (n_false_reported_campaigns == 0) and (false_raw_targets == 0))
            scenario_results[scen] = {
                "n_campaigns": T,
                "threshold": target_thr,
                "layout_ok": layout_ok,
                "sim_region_ok": sim_region_ok,
                "p_success": p_succ,
                "n_success": n_success,
                "wilson95": wilson95(n_success, T),
                "cp95_two_sided": cp95_two_sided(n_success, T),
                "p1_dns": p1_dns_count,
                "p1_adv": p1_adv_count,
                "pre_dns_after_p1": pre_dns_after_p1,
                "pre_dns_total": pre_dns_total,
                "gateA_stop": gateA_stop,
                "jobB_invalid": jobB_invalid_cnt,
                "n_valid_B": int(len(valid_indices)),
                "outcome_partial": n_partial,
                "outcome_partial_dup": n_partial_dup,
                "outcome_no_conclusion_valid_B": n_no_conc_valid_b,
                "dup_flagged": n_dup_flagged,
                "false_raw_targets": false_raw_targets,
                "false_raw_kats": false_raw_kats,
                "kf_certified_any": kf_cert_any,
                "false_reported_campaigns": n_false_reported_campaigns,
                "false_reported_targets": n_false_reported_targets,
                "min_true_pair_margin": min_true_pair_margin,
                "max_wrong_pair_min_log_e": max_wrong_pair_min_log_e,
                "max_kfg_log_e": max_kfg_log_e,
                "p_spot_checked": p_spot_checked,
                "p_spot_checks_ok": p_spot_checks_ok,
                "met": met,
                "seconds": round(time.time() - st_s, 2),
            }
            print(f"{scen:14s}: P(success)={p_succ:.4f} ({n_success}/{T}, thr>={target_thr}) "
                  f"p1_dns={p1_dns_count} p1_adv={p1_adv_count} pre_dns={pre_dns_after_p1} "
                  f"gateA_stop={gateA_stop} jobB_inv={jobB_invalid_cnt} partial={n_partial} "
                  f"false_raw={false_raw_targets} false_rep={n_false_reported_campaigns} "
                  f"met={met} ({scenario_results[scen]['seconds']}s)")

        total_campaigns = sum(r["n_campaigns"] for r in scenario_results.values())
        total_false_raw = sum(r["false_raw_targets"] for r in scenario_results.values())
        total_false_rep = sum(r["false_reported_campaigns"] for r in scenario_results.values())

        all_val_ok = (
            all(v == 0 for v in val_mismatches.values())
            and chi2_p > 1e-4
            and po_ok == 200
        )
        all_pin_ok = (
            pin_continuity["F8_do_not_start_exact_match"]
            and pin_continuity["F8_other_placement_exact_match"]
            and pin_continuity["sim_region_exact_match"]
            and pin_continuity["s3_probe_matches_v43_and_pin"]
        )
        all_laws_ok = all(
            v["KF_max_abs_diff"] < 1e-12
            and v["KF0_max_abs_diff"] < 1e-12
            and max(v["cals_max_abs_diff"].values()) < 1e-12
            and v["targets_multiset_max_abs_diff"] < 1e-12
            and v["targets_bijection_ok"]
            for v in law_crosscheck.values()
        )
        h3_met = all_pin_ok and all_val_ok and all_laws_ok and all(r["met"] for r in scenario_results.values()) and total_false_raw == 0 and total_false_rep == 0

        out = {
            "part": "V-eval7 H3 End-to-End OC Verification",
            "campaign_sha256": got_csha,
            "pin_continuity_vs_v_eval6": pin_continuity,
            "law_crosscheck_vs_w8_w11": law_crosscheck,
            "sampler_validation": {
                "gof_shots": 1000000,
                "gof_chi2": chi2_stat,
                "gof_df": 255,
                "gof_p": chi2_p,
                "bit_exact_mismatches": val_mismatches,
                "pub_order_verify_ok": f"{po_ok}/200",
                "all_ok": all_val_ok,
            },
            "scenarios": scenario_results,
            "totals": {
                "total_campaigns": total_campaigns,
                "total_false_raw_targets": total_false_raw,
                "total_false_reported_campaigns": total_false_rep,
                "false_cert_cp95_one_sided_upper": cp95_one_sided_upper(total_false_rep, total_campaigns),
            },
            "verdict": "MET" if h3_met else "NOT_MET",
            "elapsed_seconds": round(time.time() - t0, 2),
        }
        with open(os.path.join(OUT_DIR, "v2_h3_oc.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2, sort_keys=True)
        print(f"H3={out['verdict']}  total_campaigns={total_campaigns}  false_raw={total_false_raw}  false_rep={total_false_rep}  elapsed={out['elapsed_seconds']}s")
        return 0 if h3_met else 1
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
