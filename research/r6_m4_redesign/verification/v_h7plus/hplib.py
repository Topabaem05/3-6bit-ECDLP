"""hplib -- shared code of the V-H7+ producer (high-resolution H7: Aer vs dmsim, H-direct / T5 / (4,4)).

Simulation only.  Nothing here knows or writes a file-ID -> key map: the delivered QASM files are read through the
manifest, the key of each file is decoded in memory from the file's own NOISELESS law (h7lib ExactDM, zero noise) by
TVD to the ideal Fejer law, and every output is labelled by role and key only (e.g. 'target_k5', 'kat_k2', 'kf').
The dmsim laws are read from w8_hdirect/out/laws_dmsim.npz in memory (looked up by ID, never written).

Re-used code: vendor/h7lib.py = byte copy of verification/v_eval3_parts/H7/h7lib.py (sha256 ed535369...ba8b):
schedule (SPEC section 6 event list), ExactDM (own exact law), aer_circuit (ancilla-coin readout), MyRuleS3 (own rule
S v3, checked against the producer rule in H7 s0), eta_decode (SPEC section 5 profile MLE).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))
import h7lib as H  # noqa: E402

ROOT = H.ROOT                      # research/r6_m4_redesign
W8, W9 = H.W8, H.W9
W13 = os.path.join(ROOT, "w13_campaign_v4_1")
OUT = os.path.join(HERE, "out")
H7LIB_SHA = "ed535369b51739c8495ae1615bdc1dc486bffeb2697e84702d1b04475102ba8b"

# SPEC section 6 / 8 values (ASSUMPTIONS); x_f: e1, e2, e_ro times f, T1, T2 divided by f.  Checked against
# w8_hdirect/w8lib.SETTINGS in s0.
_KM = dict(e2=2.0e-3, e1=2.5e-4, e_ro=1.5e-2, T1=265e-6, T2=136e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)
SETTINGS = {
    "K-median": dict(_KM),
    "K-layered": dict(_KM, e2=3.35e-3),
    "K-good": dict(e2=1.0e-3, e1=2.0e-4, e_ro=1.0e-2, T1=300e-6, T2=200e-6, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6,
                   t_ff=0.6e-6),
    "K-slow": dict(_KM, t_meas=1.6e-6, t_ff=2.0e-6),
    "K-mcm3": dict(_KM, e_ro=3e-2),
    "K-mcm5": dict(_KM, e_ro=5e-2),
}
for _f in (1.5, 2.0, 2.5):
    SETTINGS[f"K-median-x{_f:g}"] = dict(_KM, e1=_KM["e1"] * _f, e2=_KM["e2"] * _f, e_ro=min(0.5, _KM["e_ro"] * _f),
                                         T1=_KM["T1"] / _f, T2=_KM["T2"] / _f)
SETTING_ORDER = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5",
                 "K-median-x1.5", "K-median-x2", "K-median-x2.5"]
H7_SETTINGS = ["K-median", "K-layered", "K-median-x1.5"]          # the V-eval3 H7 grid settings
NGRID = [256, 384, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192]   # the V-eval3 H7 N grid
STEEP = (0.2, 0.9)
NOISELESS = dict(e2=0.0, e1=0.0, e_ro=0.0, T1=math.inf, T2=math.inf, t2q=68e-9, t1q=32e-9, t_meas=0.6e-6, t_ff=0.6e-6)


def sha256_file(p):
    return H.sha256_file(p)


def seed_of(s):
    return int.from_bytes(hashlib.sha256(s.encode()).digest()[:8], "little")


def dumpj(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)
    os.replace(tmp, path)


def _jd(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(type(o))


# ------------------------------------------------------------------ delivered circuits (memory only)
_DELIV = None


def delivered():
    """In-memory list of the 13 delivered H-direct files: dict(label, role, key, ops, path_index).
    'path_index' is the position in the manifest list (never written).  Key = argmin TVD(noiseless law, ideal)."""
    global _DELIV
    if _DELIV is not None:
        return _DELIV
    man = json.load(open(os.path.join(W8, "qasm", "manifest.json")))
    out = []
    for i, e in enumerate(man["circuits"]):
        p = os.path.join(W8, e["file"])
        assert H.sha256_file(p) == e["sha256"]
        ops = H.load_qasm_ops(p)
        ev, _ = H.schedule(ops, NOISELESS)
        P0 = H.rec256_to_cells(H.ExactDM().run(ev, NOISELESS))
        tv = [H.tvd(P0, H.IDEAL[k - 1]) for k in H.KEYS]
        role = e["role"]
        if role == "kf":
            label, key = "kf", None
        else:
            key = int(np.argmin(tv)) + 1
            assert tv[key - 1] < 1e-9, "noiseless law is not an ideal law"
            label = f"{role}_k{key}"
        out.append(dict(label=label, role=role, key=key, ops=ops, _i=i, noiseless_tvd=min(tv),
                        noiseless_tvd_second=sorted(tv)[1]))
    labs = [d["label"] for d in out]
    assert len(set(labs)) == len(labs), "duplicate labels"
    _DELIV = out
    return out


def by_label():
    return {d["label"]: d for d in delivered()}


_LAWS = None


def dmsim_law(label, setting):
    """dmsim law (w8 laws_dmsim.npz, R1 dmsim.BranchDM) of the delivered file with this label, as 256 cells."""
    global _LAWS
    if _LAWS is None:
        _LAWS = np.load(os.path.join(W8, "out", "laws_dmsim.npz"))
    man = json.load(open(os.path.join(W8, "qasm", "manifest.json")))
    d = by_label()[label]
    fid = man["circuits"][d["_i"]]["id"]
    P = _LAWS[f"{fid}|{setting}"].ravel().astype(float)
    return P / P.sum()


def labels_sorted():
    def k(lab):
        if lab == "kf":
            return (2, 0)
        r, kk = lab.split("_k")
        return (0 if r == "target" else 1, int(kk))
    return sorted(by_label(), key=k)


# ------------------------------------------------------------------ Aer configs and seeds
def config_list():
    """Fixed ordering of (setting, label) configs; seeds are derived from the config index."""
    return [(s, lab) for s in H7_SETTINGS for lab in labels_sorted()]


def aer_seed(cfg_index, chunk, family=1):
    """Aer seeds: per-shot seeds are seed_simulator + shot index (H7 finding), so chunk ranges must not overlap:
    seed = family * 10^15 + (cfg_index + 1) * 10^12 + chunk * 10^8, chunk <= 10^6 shots."""
    return family * 10 ** 15 + (cfg_index + 1) * 10 ** 12 + chunk * 10 ** 8


def run_aer_counts(qc, shots, seed, threads=2):
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="density_matrix", seed_simulator=int(seed), max_parallel_threads=threads,
                       shot_branching_enable=True)
    res = sim.run(qc, shots=int(shots)).result()
    cnt = np.zeros(256, np.int64)
    for k, n in res.get_counts().items():
        rec = int(k.replace(" ", ""), 2)
        cnt[rec] += n
    return cnt          # indexed by record integer (bit i = clbit i)


def rec_counts_to_cells(cnt_rec):
    out = np.zeros(256, np.int64)
    np.add.at(out, H.rec_to_cell(np.arange(256)), cnt_rec)
    return out


# ------------------------------------------------------------------ statistics
def wilson(k, n, z=1.959963984540054):
    return H.wilson(k, n, z)


def newcombe_diff(k1, n1, k2, n2, z=1.959963984540054):
    """Newcombe (1998) hybrid score interval for p1 - p2 (independent binomials)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = H.wilson(k1, n1, z)
    l2, u2 = H.wilson(k2, n2, z)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return lo, hi


def paired_se(a, b):
    """SE of mean(a) - mean(b) for paired 0/1 vectors (common random numbers)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = a - b
    T = len(d)
    return float(d.std(ddof=1) / math.sqrt(T)) if T > 1 else float("nan")


# ------------------------------------------------------------------ rule S v3 tables with common random numbers
_RULE = None


def rule():
    global _RULE
    if _RULE is None:
        _RULE = H.MyRuleS3()
    return _RULE


def crn_decisions(laws, N, T, seed, key=None, chunk=2000, kfg=False, infl=False):
    """T tables of N i.i.d. shots for EACH law in `laws` (list of 256-cell laws) with COMMON uniforms (inverse CDF),
    registered row split t mod 8 < 2.  Returns a list (one per law) of dicts of per-table arrays:
    cert_key (0 = none), indep (bool), and, if key is given, ok = (cert_key == key), false = cert of another key;
    if kfg, also kfg_logE (pinned KF-G statistic of campaign v4.1).
    infl=True (needs key): for law 0 also A_x = sum_t ok_t n_x,t and B_x = sum_t ok_t n_x,t^2 (influence function of
    P(certify) with respect to the law, used for the delta-method shot-noise SD)."""
    R = rule()
    cdfs = []
    for p in laws:
        c = np.cumsum(np.asarray(p, float) / np.sum(p))
        c[-1] = 1.0
        cdfs.append(c)
    rng = np.random.default_rng(seed)
    acc = [dict(cert_key=[], indep=[], LI=[], kfg=[]) for _ in laws]
    A = np.zeros(256)
    B = np.zeros(256)
    done = 0
    K = kfg_module() if kfg else None
    while done < T:
        t = min(chunk, T - done)
        U = rng.random((t, N))
        for j, (c, a) in enumerate(zip(cdfs, acc)):
            x = np.minimum(np.searchsorted(c, U, side="right"), 255)
            full, d0, d1 = R.counts_from_cells_batch(x)
            d = R.decide(full, d0, d1)
            if infl and j == 0:
                okc = (d["cert_key"] == key).astype(float)
                A += okc @ full
                B += okc @ (full.astype(float) ** 2)
            a["cert_key"].append(d["cert_key"])
            a["indep"].append(d["indep"])
            a["LI"].append(d["LI"])
            if kfg:
                a["kfg"].append(K.kfg_log_e(d0, d1))
        done += t
    out = []
    for a in acc:
        r = dict(cert_key=np.concatenate(a["cert_key"]), indep=np.concatenate(a["indep"]), LI=np.concatenate(a["LI"]))
        if kfg:
            r["kfg_logE"] = np.concatenate(a["kfg"])
        if key is not None:
            r["ok"] = r["cert_key"] == key
            r["false"] = (r["cert_key"] != 0) & (r["cert_key"] != key)
        out.append(r)
    if infl:
        out[0]["infl_A"] = A
        out[0]["infl_B"] = B
    return out


def delta_sd(law, A, B, T, M, N, P):
    """Delta-method SD of P(certify; empirical law of M multinomial shots) around P(certify; law).
    g_x = E[ok n_x] / L_x, estimated by A_x / (T L_x); Var = (sum L g^2 - (sum L g)^2) / M.  Unbiased plug-in:
    E[sum L g_hat^2] = sum L g^2 + sum_x L_x Var(g_hat_x), Var(g_hat_x) = (B_x / T - (A_x / T)^2) / (T L_x^2);
    sum L g_hat = N P_hat, so E[(sum L g_hat)^2] = (N P)^2 + N^2 P (1 - P) / T."""
    L_ = np.asarray(law, float)
    m = L_ > 0
    g = np.zeros(256)
    g[m] = A[m] / T / L_[m]
    raw = float((L_ * g * g).sum() - (L_ * g).sum() ** 2)
    vg = np.zeros(256)
    vg[m] = (B[m] / T - (A[m] / T) ** 2) / (T * L_[m] ** 2)
    noise = float((L_ * vg).sum()) - N * N * P * (1 - P) / T
    return math.sqrt(max(raw - noise, 0.0) / M), raw, noise


def direct_decisions(cells_perm, N, T, key=None, chunk=2000, kfg=False):
    """T non-overlapping tables of N consecutive cells of an already randomly permuted shot array."""
    R = rule()
    K = kfg_module() if kfg else None
    X = cells_perm[: T * N].reshape(T, N)
    acc = dict(cert_key=[], indep=[], LI=[], kfg=[])
    for i in range(0, T, chunk):
        full, d0, d1 = R.counts_from_cells_batch(X[i:i + chunk])
        d = R.decide(full, d0, d1)
        acc["cert_key"].append(d["cert_key"])
        acc["indep"].append(d["indep"])
        acc["LI"].append(d["LI"])
        if kfg:
            acc["kfg"].append(K.kfg_log_e(d0, d1))
    r = dict(cert_key=np.concatenate(acc["cert_key"]), indep=np.concatenate(acc["indep"]),
             LI=np.concatenate(acc["LI"]))
    if kfg:
        r["kfg_logE"] = np.concatenate(acc["kfg"])
    if key is not None:
        r["ok"] = r["cert_key"] == key
        r["false"] = (r["cert_key"] != 0) & (r["cert_key"] != key)
    return r


_KFG = None
KFG_SHA = None


def kfg_module():
    """Pinned KF-G module of campaign v4.1 (imported read-only; sha256 checked against the registration pins)."""
    global _KFG, KFG_SHA
    if _KFG is None:
        import importlib.util
        p = os.path.join(W13, "protocol", "kfg_v41.py")
        camp = json.load(open(os.path.join(W13, "campaign_v4_1.json")))
        pin = camp["pins"].get("w13_campaign_v4_1/protocol/kfg_v41.py")
        KFG_SHA = sha256_file(p)
        if pin is not None and pin != KFG_SHA:
            raise RuntimeError("kfg_v41.py sha256 differs from the registration pin")
        spec = importlib.util.spec_from_file_location("kfg_v41_pinned", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _KFG = m
    return _KFG


def expand_perm(cells_counts, rng):
    """Random permutation of the multiset of shots given by a 256-cell count vector (equivalent to shuffling the
    Aer shot list: an i.i.d. sequence is exchangeable)."""
    arr = np.repeat(np.arange(256, dtype=np.uint8), np.asarray(cells_counts, np.int64))
    rng.shuffle(arr)
    return arr


def delta_bias2(law, A, B, T, M, N, P):
    """Second-order finite-M bias E[P(empirical law of M shots)] - P(law) =
    (sum_x E[ok n_x (n_x - 1)] / L_x - N (N - 1) P) / (2 M); E[ok n_x (n_x - 1)] estimated by (B_x - A_x) / T."""
    L_ = np.asarray(law, float)
    m = L_ > 0
    return float((((B[m] - A[m]) / T) / L_[m]).sum() - N * (N - 1) * P) / (2 * M)
