"""ldlib.py -- r9 / ldirect_backup: shared library for tracking the BACKUP design L-direct / T5 / (4,4) under the
fixed-N campaign v4.1 procedure (simulation only; nothing is submitted to IBM; no credentials; no network; no git).

Roles of this code (all in simulation):
  * referee/operator side: computes Q = [d]G with its OWN elliptic-curve code, hands the coordinates of Q to the pinned
    table-keyed compilers (L-direct: w6_ldirect/compile_strict.py; H-direct: w8_hdirect/compile_hdirect.py), computes
    exact dmsim laws of the per-KEY circuits, and plays the campaign with KEY-labelled PUBs.
  * analyst decision path: the pinned rule S v3 (design-specific visibilities) + the registered order guard, canaries,
    KF alarm, KAT verdicts, strict replica rule, and the pinned KF-G (kfg_v41.py), vectorised exactly as the frozen
    v4.1 simulator (w11sim primitives, imported read-only and sha256-pinned).
It NEVER opens any referee_sealed/ directory and never handles a delivered file ID together with a key.  Delivered
files are only compared as an unlabelled MULTISET (sorted lists of ops / laws), in memory.
Every file this track writes is keyed by KEY order (d1..d10) or aggregated.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402

import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH = "/Users/topamini/code/양자연구/research"
R6 = os.path.join(RESEARCH, "r6_m4_redesign")
W6 = os.path.join(R6, "w6_ldirect")
W8 = os.path.join(R6, "w8_hdirect")
W11 = os.path.join(R6, "w11_campaign_v4")
W13 = os.path.join(R6, "w13_campaign_v4_1")
W13P = os.path.join(W13, "protocol")
R1 = os.path.join(RESEARCH, "r1_qasm_audit")
OUT = os.path.join(HERE, "out")
LOGS = os.path.join(HERE, "logs")
PY = "/Users/topamini/code/양자연구/.venv/bin/python"

# Every upstream file this track imports or reads, sha256-pinned (path relative to research/).
PINS = {
    "r6_m4_redesign/w6_ldirect/compile_strict.py": "9607d4d5d6408a47a9cc2b6ceae4a6c8ea4709484e0a6194ad28202ae2ec4e3b",
    "r6_m4_redesign/w6_ldirect/lib/lib_ldirect_T5_by_table.json":
        "61dfe6e51cc11d72cf94dd37ae083b2bae7ea1125da2780a4b467e78f04a071c",
    "r6_m4_redesign/w8_hdirect/compile_hdirect.py": "cd6daf6692be397b71c4104124d8cca394c96e843267c25d2b7f8283d55cb3f2",
    "r6_m4_redesign/w8_hdirect/lib/lib_hdirect_T5_by_table.json":
        "0b67e786543747f25f43b86ca943d74587df5860f6bf220a226db80a925687ae",
    "r6_m4_redesign/w8_hdirect/kf_build.py": "096eb0d75ecf2c293a2715c32675b57253318fd58e23c31965745b01bc121aaf",
    "r6_m4_redesign/w8_hdirect/w8lib.py": "7477eabecb19e8948592c23764bf2c3d9a7a4201a037179137dfd60af7f0b761",
    "r1_qasm_audit/dmsim.py": "8ce076c57239a6b0b045bc7e56ce9b433fb05ea4c90fb39a7ee9363ecdeee7c2",
    "r6_m4_redesign/w9_rules3/rule_s_v3.py": "b1f699dd1fc60b7bbaa7f4c7d4dc9dab6710a6f695962893c754b7a385672fc9",
    "r6_m4_redesign/w9_rules3/prereg_rule_s_v3.json": "f579e5e86a787014c5846b6491b0872a82f5faac54503eede167866f5a7d297d",
    "r6_m4_redesign/w13_campaign_v4_1/protocol/kfg_v41.py":
        "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    "r6_m4_redesign/w13_campaign_v4_1/campaign_v4_1.json":
        "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487",
    "r6_m4_redesign/w11_campaign_v4/w11sim.py": "0cfbbbbfc5c53286e877ff6464f3d4ad042f4051cfa6938050277ba4957dc65f",
    "r6_m4_redesign/w11_campaign_v4/w11lib.py": "5ef77289c6686f3fc391c01cd8d1174872683e01f4c00a652b3376b4ab8ca7a7",
    "r6_m4_redesign/w8_hdirect/out/laws_dmsim.npz": "d8b3d88f28ffa7f90ab5b325de86753eba3b0a95a1bff55965fc299d78dd66ea",
    "r6_m4_redesign/w11_campaign_v4/out/cal_laws_x4.npz":
        "f44a6df8f97c4b6aa27b50946464c58879d0360ba1c4865b7fe382a01fdf77a4",
    "r6_m4_redesign/w8_hdirect/out/ldirect_laws_dmsim.npz":
        "3ba0e35e8198af9fd75d77b6d3b1b4cf585ee9e4744aa2b3d7146ff953b7f1d5",
}
CAMPAIGN_SHA = PINS["r6_m4_redesign/w13_campaign_v4_1/campaign_v4_1.json"]

SETTINGS = ["K-median", "K-layered", "K-good", "K-slow", "K-mcm3", "K-mcm5", "K-median-x1.5", "K-median-x2",
            "K-median-x2.5"]
KEYS = list(range(1, 11))
KAT_KEYS = [2, 3]
DESIGNS = {"L": "L-direct/T5/(4,4)", "H": "H-direct/T5/(4,4)"}
P_MOD, A_COEF, B_COEF = 7, 2, 6
G = (1, 3)
R_ORDER = 11


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check_pins():
    bad = {}
    for rel, want in PINS.items():
        got = sha256_file(os.path.join(RESEARCH, rel))
        if got != want:
            bad[rel] = got
    if bad:
        raise RuntimeError(f"pinned upstream file changed: {sorted(bad)}")
    return True


check_pins()

for _p in (W11, W8, W6, R1):
    if _p not in sys.path:
        sys.path.append(_p)

import w11lib as WL  # noqa: E402  (read-only; rule loader, wilson, pattern_cell)
import w11sim as WS  # noqa: E402  (read-only; per-shot primitives: draw_cells, counts_rows, analyse_pub, ...)
import w8lib as L8  # noqa: E402  (read-only; noise settings, dm_law, fejer, unitary helpers)
import compile_strict as CS  # noqa: E402  (L-direct table-keyed compiler, coordinates only)
import compile_hdirect as CH  # noqa: E402  (H-direct table-keyed compiler, coordinates only)
import kf_build as KB  # noqa: E402  (KF block builder; used with this track's own per-stage counts for KF-L)


def load_mod(path, name, expected_sha256):
    if sha256_file(path) != expected_sha256:
        raise RuntimeError(f"{path}: sha256 mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KG = load_mod(os.path.join(W13P, "kfg_v41.py"), "kfg_v41_r9",
              PINS["r6_m4_redesign/w13_campaign_v4_1/protocol/kfg_v41.py"])


# ============================================================================================ io
def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(type(o).__name__)


def dumpj(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, default=_jd, ensure_ascii=False)
    os.replace(tmp, path)


def loadj(path):
    with open(path) as fh:
        return json.load(fh)


def seed_of(tag):
    return int(hashlib.sha256(tag.encode()).hexdigest()[:15], 16)


def wilson(k, n):
    return WL.wilson(k, n)


def upper95_zero(n):
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


# ============================================================================================ own EC (referee side)
def ec_points():
    pts = [None]
    for x in range(P_MOD):
        for y in range(P_MOD):
            if (y * y - (x ** 3 + A_COEF * x + B_COEF)) % P_MOD == 0:
                pts.append((x, y))
    return pts


def ec_add(P, Q):
    p = P_MOD
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        lam = (3 * P[0] * P[0] + A_COEF) * pow(2 * P[1], -1, p) % p
    else:
        lam = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x = (lam * lam - P[0] - Q[0]) % p
    return (x, (lam * (P[0] - x) - P[1]) % p)


def ec_mul(k, P):
    R = None
    for _ in range(int(k)):
        R = ec_add(R, P)
    return R


def q_of_key(d):
    """Referee side: Q = [d]G by repeated addition (own code)."""
    Q = ec_mul(d, G)
    assert Q is not None
    return Q


# ============================================================================================ circuits (per KEY)
def compile_key(design, d):
    """Per-KEY circuit from the pinned coordinate-only compiler: only the coordinates of Q = [d]G are passed."""
    Q = q_of_key(d)
    if design == "L":
        res = CS.compile_public(P_MOD, A_COEF, B_COEF, G, Q)
    elif design == "H":
        res = CH.compile_public(P_MOD, A_COEF, B_COEF, G, Q)
    else:
        raise ValueError(design)
    return res


def ops_canon(ops):
    """Canonical JSON string of an ops list (for multiset comparison with delivered files)."""
    def c(o):
        if o[0] == "rz":
            return ["rz", int(o[1]), float(o[2])]
        if o[0] in ("sx", "x"):
            return [o[0], int(o[1])]
        if o[0] == "cz":
            return ["cz", int(o[1]), int(o[2])]
        if o[0] == "measure":
            return ["measure", int(o[1]), [str(o[2][0]), int(o[2][1])]]
        if o[0] == "if":
            return ["if", [str(o[1][0]), int(o[1][1])], [c(g) for g in o[2]]]
        raise ValueError(o)
    return json.dumps([c(o) for o in ops], separators=(",", ":"))


def meas_times(ops, prm):
    """ASAP measurement times (ns) and duration (ns) with the SPEC section 6 semantics (same logic as
    w8_hdirect/s1_compile_deliver.meas_times; re-typed here)."""
    t = [0.0] * 5
    bt = {}
    out = []
    for o in ops:
        k = o[0]
        if k in ("sx", "x"):
            t[o[1]] += prm["t1q"]
        elif k == "cz":
            t0 = max(t[o[1]], t[o[2]])
            t[o[1]] = t[o[2]] = t0 + prm["t2q"]
        elif k == "measure":
            out.append(t[o[1]])
            t[o[1]] += prm["t_meas"]
            bt[tuple(o[2])] = t[o[1]]
        elif k == "if":
            q = o[2][0][1]
            b = tuple(o[1])
            fresh = abs(bt[b] - t[q]) < 1e-15
            t0 = max(t[q], bt[b] + prm["t_ff"]) if fresh else t[q]
            t[q] = t0 + sum(prm["t1q"] for g in o[2] if g[0] != "rz")
    return [x * 1e9 for x in out], max(t) * 1e9


# --- KF-L: key-free control with the L-direct timing (this track's construction; same building blocks as the
#     delivered H-direct KF: kf_build.kf_block, phi_a = 0, phi_b = 1/32, identity on the register)
KFL_SPEC_FILE = os.path.join(OUT, "kf_ldirect_spec.json")


def build_kf_from_counts(cz_per_stage, nx_per_stage, phi_a=None, phi_b=None):
    al_a, al_b = KB.kf_alphas(phi_a, phi_b)
    blocks = []
    j = 0
    for s, n in enumerate(cz_per_stage):
        alpha = al_a[s] if s < 4 else al_b[s - 4]
        b, j = KB.kf_block(int(n), alpha, j, int(nx_per_stage[s]))
        blocks.append(b)
    ops = CS.assemble(blocks[:4], blocks[4:])
    return ops, blocks


def build_kf_l(phi_a=None, phi_b=None):
    spec = loadj(KFL_SPEC_FILE)
    return build_kf_from_counts(spec["cz_per_stage"], spec["x_control_per_stage"], phi_a, phi_b)


# ============================================================================================ laws (key-indexed)
LAWS_FILE = {"L": os.path.join(OUT, "laws_ldirect_by_key.npz"), "H": os.path.join(OUT, "laws_hdirect_by_key.npz")}


def cal_law(name, setting):
    """CALA/CALB: X1 dmsim laws (file w8_hdirect/out/laws_dmsim.npz, entries 'CALA|<s>', 'CALB|<s>' -- calibration
    circuits, no key); CALC/CALD: w11 out/cal_laws_x4.npz."""
    if name in ("CALA", "CALB"):
        z = _npz(os.path.join(W8, "out", "laws_dmsim.npz"))
    else:
        z = _npz(os.path.join(W11, "out", "cal_laws_x4.npz"))
    return norm(z[f"{name}|{setting}"])


_NPZ = {}


def _npz(path):
    if path not in _NPZ:
        _NPZ[path] = np.load(path)
    return _NPZ[path]


class KeyLaws:
    """Exact noisy laws of KEY-labelled PUBs for one design and setting: target d -> 'd<d>', KAT k -> 'd<k>' (a KAT
    circuit is the compiled circuit of key k, identical ops), KF -> 'KF', CALA..CALD."""

    def __init__(self, design, setting, laws_file=None):
        self.design, self.setting = design, setting
        z = _npz(laws_file or LAWS_FILE[design])
        self.P = {f"d{d}": norm(z[f"d{d}|{setting}"]) for d in KEYS}
        self.P["KF"] = norm(z[f"KF|{setting}"])
        for c in ("CALA", "CALB", "CALC", "CALD"):
            self.P[c] = cal_law(c, setting)

    def law(self, pub):
        return self.P[pub["law"]]


# ============================================================================================ campaign structure
def load_campaign_v41():
    path = os.path.join(W13, "campaign_v4_1.json")
    if sha256_file(path) != CAMPAIGN_SHA:
        raise RuntimeError("campaign_v4_1.json sha256 mismatch")
    return loadj(path)


def campaign_structure(c41, N=None):
    """The registered v4.1 job graph with the registered roles, PUB counts, shots and canary patterns, but with
    KEY-LABELLED simulation PUBs (no delivered file ID is used).  N (optional) replaces the target / KAT / KF shot
    count (N-scan only; the registered value is c41['N_T'] = 8,192)."""
    NT = int(c41["N_T"])
    jobs = []
    for j in c41["jobs"]:
        roles = [p["role"] for p in j["pubs"]]
        kat_iter = iter(KAT_KEYS)
        tgt_iter = iter(KEYS)
        pubs = []
        for p in j["pubs"]:
            role, n = p["role"], int(p["shots"])
            if role in ("target", "kat", "kf"):
                assert n == NT
                if N is not None:
                    n = int(N)
            if role == "target":
                d = next(tgt_iter)
                pubs.append(dict(label=f"T{d}", role=role, key=d, law=f"d{d}", shots=n))
            elif role == "kat":
                k = next(kat_iter)
                pubs.append(dict(label=f"K{k}", role=role, key=k, law=f"d{k}", shots=n))
            elif role == "kf":
                pubs.append(dict(label="KF", role=role, key=None, law="KF", shots=n))
            elif role == "cal":
                pubs.append(dict(label=p["id"], role=role, key=None, law=p["id"], shots=n,
                                 pattern=c41["calibration"]["patterns"][p["id"]]))
            else:
                raise ValueError(role)
        if j["name"] == "A":
            assert roles.count("kat") == 2 and roles.count("kf") == 1 and roles.count("cal") == 4 and len(roles) == 7
        else:
            assert roles.count("target") == 10 and roles.count("kat") == 2 and roles.count("kf") == 1
            assert roles.count("cal") == 4 and len(roles) == 17
        jobs.append(dict(name=j["name"], pubs=pubs, cap=int(j["max_execution_time_s"])))
    guard = (float(c41["order_guard"]["z"]), float(c41["order_guard"]["frac"]))
    return dict(jobs={j["name"]: j for j in jobs}, guard=guard, N_T=NT, N=(N or NT),
                strict_replica=bool(c41["job_b_validity"]["strict_replica"]),
                require_kf=bool(c41["gate"]["require_kf"]), kfg_alpha=float(c41["kf_g"]["alpha_KF"]),
                kfg_threshold=float(c41["kf_g"]["threshold_log_E"]))


# ============================================================================================ simulation core
def kfg_cells(cells):
    cells = np.asarray(cells, dtype=np.int64)
    T, N = cells.shape
    m0 = (np.arange(N) % KG.SPLIT_DEN) < KG.SPLIT_NUM
    d0 = WS.counts_rows(cells[:, m0])
    d1 = WS.counts_rows(cells[:, ~m0])
    return KG.kfg_log_e(d0, d1)


def simulate_job(cs, job, laws, T, rng, rs):
    res = {}
    for p in job["pubs"]:
        cells = WS.draw_cells(laws.law(p), p["shots"], T, rng)
        pc = WL.pattern_cell(p["pattern"]) if p["role"] == "cal" else None
        r = dict(role=p["role"], key=p["key"], **WS.analyse_pub(rs, cells, p["role"], pc, cs["guard"]))
        if p["role"] == "kf":
            r["kfg_logE"] = kfg_cells(cells)
        del cells
        res[p["label"]] = r
    return res


def gate_v41(cs, job, res, T):
    """Rev-1 gate (w10 referee.gate_decision semantics, as w11sim.gate_arrays) + v4.1 KF-G STOP."""
    canary_ok = np.ones(T, bool)
    any_og = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    kfg = np.zeros(T, bool)
    kfg_logE = np.full(T, -np.inf)
    kf_present = False
    swap = np.zeros(T, bool)
    pipe = np.zeros(T, bool)
    allpass = np.ones(T, bool)
    kat_v = {}
    for p in job["pubs"]:
        r = res[p["label"]]
        any_og |= r["og"]
        if p["role"] == "cal":
            canary_ok &= r["canary_ok"]
        elif p["role"] == "kf":
            kf_present = True
            kf_alarm |= r["cert_s"] | r["indep"] | r["og"]
            kfg |= r["kfg_logE"] >= cs["kfg_threshold"]
            kfg_logE = np.maximum(kfg_logE, r["kfg_logE"])
        elif p["role"] == "kat":
            v = WS.kat_verdict_arr(r["cert_key"], p["key"])
            kat_v[p["key"]] = v
            swap |= v == 1
            pipe |= v == 2
            allpass &= v == 0
    if cs["require_kf"] and not kf_present:
        kf_alarm[:] = True
        kfg[:] = True
    stop_alarm_rev1 = ~canary_ok | swap | pipe | kf_alarm | any_og
    run_b_rev1 = ~stop_alarm_rev1 & allpass
    run_b = run_b_rev1 & ~kfg
    return dict(run_b=run_b, run_b_rev1=run_b_rev1, canary_fail=~canary_ok, swap=swap, pipe=pipe, kf_alarm=kf_alarm,
                order_guard=any_og, kat_not_certified=~stop_alarm_rev1 & ~allpass, kfg=kfg, kfg_logE=kfg_logE,
                kat_v=kat_v)


def job_b_v41(cs, job, res, T):
    """Rev-1 strict validity (w11_campaign_v4/referee_v4 semantics, as w11sim.job_b_arrays) + v4.1 KF-G INVALID.
    The Job B PUB-order randomisation is a procedural check (always verifies in an honest run) and is not modelled:
    with slot-independent noise the order does not change any law (v41sim / p5_chain)."""
    canary_ok = np.ones(T, bool)
    inval_kat = np.zeros(T, bool)
    warn_kat = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    kfg = np.zeros(T, bool)
    kfg_logE = np.full(T, -np.inf)
    og_nontarget = np.zeros(T, bool)
    n_ok = np.zeros(T, int)
    n_false = np.zeros(T, int)
    ok_by_key = np.zeros((T, 10), bool)
    false_by_key = np.zeros((T, 10), bool)
    for p in job["pubs"]:
        r = res[p["label"]]
        role = p["role"]
        if role != "target":
            og_nontarget |= r["og"]
        if role == "cal":
            canary_ok &= r["canary_ok"]
        elif role == "kf":
            kf_alarm |= r["cert_s"] | r["indep"] | r["og"]
            kfg |= r["kfg_logE"] >= cs["kfg_threshold"]
            kfg_logE = np.maximum(kfg_logE, r["kfg_logE"])
        elif role == "kat":
            v = WS.kat_verdict_arr(r["cert_key"], p["key"])
            inval_kat |= (v == 1) | (v == 2)
            warn_kat |= v == 3
        elif role == "target":
            d = p["key"]
            ok = r["cert_key"] == d
            fl = (r["cert_key"] != 0) & (r["cert_key"] != d)
            n_ok += ok
            n_false += fl
            ok_by_key[:, d - 1] = ok
            false_by_key[:, d - 1] = fl
    invalid_rev1 = ~canary_ok | inval_kat | kf_alarm | og_nontarget
    if cs["strict_replica"]:
        invalid_rev1 = invalid_rev1 | warn_kat
    invalid = invalid_rev1 | kfg
    return dict(invalid=invalid, invalid_rev1=invalid_rev1, canary_fail=~canary_ok, replica_wrong=inval_kat,
                replica_not_cert=warn_kat, kf_alarm=kf_alarm, kfg=kfg, kfg_logE=kfg_logE, og_nontarget=og_nontarget,
                n_ok=n_ok, n_false=n_false, ok_by_key=ok_by_key, false_by_key=false_by_key)


OUTCOME_CODE = {"success": 0, "partial": 1, "failure-false-certification": 2, "no-conclusion": 3}
OUTCOMES = ["success", "partial", "failure-false-certification", "no-conclusion"]


def run_batch(cs, laws, T, tag, rs):
    """T campaigns A -> gate -> (RUN_B) -> B -> referee.  Job B is drawn for EVERY trial (counterfactual), and the
    reported outcome uses it only when the gate says RUN_B; this lets the raw per-target behaviour be reported for
    stopped campaigns too.  Returns compact per-trial arrays (KEY-indexed, no IDs)."""
    rng = np.random.default_rng(seed_of(tag))
    J = cs["jobs"]
    resA = simulate_job(cs, J["A"], laws, T, rng, rs)
    g = gate_v41(cs, J["A"], resA, T)
    resB = simulate_job(cs, J["B"], laws, T, rng, rs)
    vb = job_b_v41(cs, J["B"], resB, T)
    rep = g["run_b"] & ~vb["invalid"]
    outcome = np.full(T, OUTCOME_CODE["no-conclusion"], np.int8)
    outcome[rep & (vb["n_false"] > 0)] = OUTCOME_CODE["failure-false-certification"]
    outcome[rep & (vb["n_false"] == 0) & (vb["n_ok"] == 10)] = OUTCOME_CODE["success"]
    outcome[rep & (vb["n_false"] == 0) & (vb["n_ok"] > 0) & (vb["n_ok"] < 10)] = OUTCOME_CODE["partial"]
    rep1 = g["run_b_rev1"] & ~vb["invalid_rev1"]
    succ_rev1 = rep1 & (vb["n_false"] == 0) & (vb["n_ok"] == 10)
    # per-PUB rule-S diagnostics (KEY-labelled): KAT certification in A, target certification in counterfactual B
    katA_v = np.stack([g["kat_v"][k] for k in KAT_KEYS], axis=1).astype(np.int8)          # (T, 2) verdict codes
    out = dict(
        outcome=outcome, run_b=g["run_b"], run_b_rev1=g["run_b_rev1"], invalid_B=vb["invalid"],
        success_rev1=succ_rev1,
        stopA_canary=g["canary_fail"], stopA_swap=g["swap"], stopA_pipe=g["pipe"], stopA_kf=g["kf_alarm"],
        stopA_og=g["order_guard"], stopA_kat_not_cert=g["kat_not_certified"], stopA_kfg=g["kfg"],
        kfgA_logE=g["kfg_logE"], kfgB_logE=vb["kfg_logE"],
        invB_canary=vb["canary_fail"], invB_replica_wrong=vb["replica_wrong"],
        invB_replica_not_cert=vb["replica_not_cert"], invB_kf=vb["kf_alarm"], invB_kfg=vb["kfg"],
        invB_og=vb["og_nontarget"],
        n_ok_B=vb["n_ok"].astype(np.int8), n_false_B=vb["n_false"].astype(np.int8),
        ok_by_key_B=vb["ok_by_key"], false_by_key_B=vb["false_by_key"], katA_verdict=katA_v,
        kfA_cert_s=resA["KF"]["cert_s"], kfA_indep=resA["KF"]["indep"], kfB_cert_s=resB["KF"]["cert_s"],
        kfB_indep=resB["KF"]["indep"])
    return out


def merge(batches):
    keys = batches[0].keys()
    return {k: np.concatenate([b[k] for b in batches]) for k in keys}


def summarize(a, label=None):
    """Aggregate per-trial arrays of one (design, N, setting) cell into JSON-ready numbers (KEY order)."""
    T = int(len(a["outcome"]))
    oc = a["outcome"]
    succ = int((oc == 0).sum())
    run = a["run_b"]
    rep = run & ~a["invalid_B"]
    fc = int((oc == 2).sum())
    nrep = int(rep.sum())
    res = dict(label=label, trials=T, n_success=succ, p_success=succ / T, wilson95_success=wilson(succ, T),
               outcomes={o: int((oc == OUTCOME_CODE[o]).sum()) for o in OUTCOMES},
               n_success_rev1_same_samples=int(a["success_rev1"].sum()),
               false_cert_campaigns_reported=fc, wilson95_false_cert_campaign=wilson(fc, T),
               false_cert_tables_reported=int(np.where(rep, a["n_false_B"], 0).sum()),
               n_stop_at_A=int((~run).sum()), p_stop_at_A=float((~run).mean()),
               stop_reasons_A=dict(canary=int(a["stopA_canary"].sum()), swap_alarm=int(a["stopA_swap"].sum()),
                                   pipeline_error=int(a["stopA_pipe"].sum()), kf_frozen_alarm=int(a["stopA_kf"].sum()),
                                   order_guard=int(a["stopA_og"].sum()),
                                   kat_not_certified_only=int(a["stopA_kat_not_cert"].sum()),
                                   kf_g=int(a["stopA_kfg"].sum()),
                                   kf_g_only=int((a["stopA_kfg"] & a["run_b_rev1"]).sum())),
               n_run_B=int(run.sum()), n_invalid_B=int((run & a["invalid_B"]).sum()),
               invalid_reasons_B_in_run=dict(
                   canary=int((run & a["invB_canary"]).sum()), replica_wrong_key=int((run & a["invB_replica_wrong"]).sum()),
                   replica_not_certified=int((run & a["invB_replica_not_cert"]).sum()),
                   kf_frozen_alarm=int((run & a["invB_kf"]).sum()), kf_g=int((run & a["invB_kfg"]).sum()),
                   order_guard_non_target=int((run & a["invB_og"]).sum())),
               gate_kat_pass_rate_by_k={str(k): float((a["katA_verdict"][:, i] == 0).mean())
                                        for i, k in enumerate(KAT_KEYS)},
               gate_kat_verdict_counts_by_k={str(k): {v: int((a["katA_verdict"][:, i] == c).sum()) for c, v in
                                                      enumerate(WS.VERDICTS)} for i, k in enumerate(KAT_KEYS)},
               p_cert_correct_reported_by_key=[float((rep & a["ok_by_key_B"][:, d - 1]).mean()) for d in KEYS],
               raw_B_p_cert_correct_by_key=[float(a["ok_by_key_B"][:, d - 1].mean()) for d in KEYS],
               raw_B_false_cert_tables_by_key=[int(a["false_by_key_B"][:, d - 1].sum()) for d in KEYS],
               raw_B_false_cert_tables_total=int(a["false_by_key_B"].sum()),
               raw_B_all10_correct=int((a["n_ok_B"] == 10).sum()),
               kf_frozen_rule_s_cert_A=int(a["kfA_cert_s"].sum()), kf_frozen_indep_reject_A=int(a["kfA_indep"].sum()),
               kf_frozen_rule_s_cert_B=int(a["kfB_cert_s"].sum()), kf_frozen_indep_reject_B=int(a["kfB_indep"].sum()),
               kfg_logE_A=dict(max=float(a["kfgA_logE"].max()),
                               q50_q99_q999=[float(x) for x in np.quantile(a["kfgA_logE"], [0.5, 0.99, 0.999])]),
               kfg_logE_B=dict(max=float(a["kfgB_logE"].max()),
                               q50_q99_q999=[float(x) for x in np.quantile(a["kfgB_logE"], [0.5, 0.99, 0.999])]),
               kfg_alarms_A=int(a["stopA_kfg"].sum()), kfg_alarms_B_all_trials=int(a["invB_kfg"].sum()),
               n_reported=nrep)
    res["min_p_cert_correct_reported_key"] = float(min(res["p_cert_correct_reported_by_key"]))
    return res


# ============================================================================================ budget (R5 model)
DUR_US = {
    "L": {"target": {"base": 62.5, "pess": 106.0}, "kat": {"base": 62.5, "pess": 106.0},
          "kf": {"base": 62.5, "pess": 106.0}, "cal": {"base": 10.0, "pess": 29.2}},
    "H": {"target": {"base": 42.7, "pess": 86.2}, "kat": {"base": 42.7, "pess": 86.2},
          "kf": {"base": 42.7, "pess": 86.2}, "cal": {"base": 10.0, "pess": 29.2}},
}


def job_cost(pubs, design, models, var, mode):
    m = models[var]
    ns = 1 if mode == "per_job" else len(pubs)
    return ns * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) +
                                                               DUR_US[design][p["role"]][var] * 1e-6) for p in pubs)


def caps_rule_v41(cs, total=470.0, overhead_pess=5.0):
    """Registered v4.1 cap rule: caps sum to 470 s (10 s below 480) and give the same per-shot break-even c* for both
    jobs under the pessimistic overhead (5 s per PUB): c* = (470 - 5 nA - 5 nB) / (SA + SB), cap = floor(5 n + S c*)."""
    A, B = cs["jobs"]["A"]["pubs"], cs["jobs"]["B"]["pubs"]
    SA, SB = sum(p["shots"] for p in A), sum(p["shots"] for p in B)
    oA, oB = overhead_pess * len(A), overhead_pess * len(B)
    c = (total - oA - oB) / (SA + SB)
    return dict(c_star_ms=1e3 * c, A=int(math.floor(oA + SA * c)), B=int(math.floor(oB + SB * c)), SA=SA, SB=SB,
                nA=len(A), nB=len(B))


def break_even_ms(pubs, cap, overhead_per_pub=5.0):
    S = sum(p["shots"] for p in pubs)
    return 1e3 * (cap - overhead_per_pub * len(pubs)) / S
