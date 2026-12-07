"""mclib.py -- OWN vectorised emulation of the registered v4.2 decision procedure (registration text), for the
Monte Carlo of fault families and for the identity check against chain runs.

Own parts: sampling of row sequences, D0/D1 index split (t mod 8 < 2), order guard, KF-G e-value, canary, KAT verdicts,
gate [0]-[6], Job B validity [0]-[7] (honest PUB order: passes), per-target status, duplicate-key block, outcome table,
exact randomisation p-value.  System under test inside: the PINNED rule S v3 module (rule_s_v3.py, sha256-checked at
load) via RuleS.decide_batch -- the per-table rule S decision itself is the registered rule, not re-implemented here.
"""
from __future__ import annotations

import importlib.util
import math
import os
import sys
from fractions import Fraction

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import faults as F  # noqa: E402
import h8lib as L  # noqa: E402
import own_truth as OT  # noqa: E402

REG = L.loadj(L.REG)
ALPHA_KF = float(REG["kf_g"]["alpha_KF"])
LAMS = [float(x) for x in REG["kf_g"]["lambdas"]]
SPLIT = tuple(int(x) for x in REG["kf_g"]["split"])
OG_Z, OG_FRAC = float(REG["order_guard"]["z"]), float(REG["order_guard"]["frac"])
KAT_KEYS = [int(k) for k in REG["kat_key_set"]]
PATS = {}
for _k, _s in REG["calibration"]["patterns"].items():
    _b = [int(x) for x in _s]
    PATS[_k] = 16 * sum(_b[i] << i for i in range(4)) + sum(_b[4 + i] << i for i in range(4))

# registered job layouts (shots from the registration)
JOB_A = [("kat2", 8192), ("kat3", 8192), ("KF", 8192), ("CALA", 8192), ("CALB", 8192), ("CALC", 2048), ("CALD", 2048)]
JOB_B = [(f"t{d}", 8192) for d in range(1, 11)] + [("kat2", 8192), ("kat3", 8192), ("KF", 8192), ("CALA", 2048),
                                                   ("CALB", 2048), ("CALC", 2048), ("CALD", 2048)]


def _check_layout():
    A = next(j for j in REG["jobs"] if j["name"] == "A")["pubs"]
    B = next(j for j in REG["jobs"] if j["name"] == "B")["pubs"]
    ra = sorted((p["role"], p["shots"]) for p in A)
    rb = sorted((p["role"], p["shots"]) for p in B)
    ea = sorted(("kat" if n.startswith("kat") else "kf" if n == "KF" else "cal", s) for n, s in JOB_A)
    eb = sorted(("target" if n.startswith("t") else "kat" if n.startswith("kat") else "kf" if n == "KF" else "cal", s)
                for n, s in JOB_B)
    assert ra == ea and rb == eb, "emulated job layout differs from the registration"


_check_layout()


def inverse_mod(k, r=11):
    return pow(int(k), -1, r)


def load_rule():
    rel = "w9_rules3/rule_s_v3.py"
    p = os.path.join(L.R6, rel)
    raw = open(p, "rb").read()
    if L.sha256_bytes(raw) != REG["rule"]["module_sha256"]:
        raise RuntimeError("rule_s_v3.py differs from the registration pin")
    spec = importlib.util.spec_from_file_location("rule_s_v3_pinned_h8", p)
    m = importlib.util.module_from_spec(spec)
    exec(compile(raw, p, "exec"), m.__dict__)
    rs = m.RuleS(os.path.join(L.R6, "w9_rules3/prereg_rule_s_v3.json"), design=REG["design"]["rule_design"],
                 expected_sha256=REG["rule"]["prereg_sha256"])
    return rs


# ----------------------------------------------------------------------------------------------- per-table stats
def split_mask(N):
    return (np.arange(N) % SPLIT[1]) < SPLIT[0]


def table_stats(X):
    """X (T, N) int cells -> dict(full, d0, d1 (T,256), og_flag (T,), modal (T,))."""
    T, N = X.shape
    m0 = split_mask(N)
    off = (np.arange(T) * 256)[:, None]
    full = np.bincount((X + off).ravel(), minlength=T * 256).reshape(T, 256)
    d0 = np.bincount((X[:, m0] + off).ravel(), minlength=T * 256).reshape(T, 256)
    d1 = full - d0
    flag = np.zeros(T, bool)
    for arr, cnt in ((X, full), (X >> 4, full.reshape(T, 16, 16).sum(2)), (X & 15, full.reshape(T, 16, 16).sum(1))):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1)
        E = (cnt * (cnt - 1)).sum(1) / N
        flag |= A > E + OG_Z * np.sqrt(E + 1.0) + OG_FRAC * N
    return dict(full=full, d0=d0, d1=d1, og=flag, modal=full.argmax(1))


def kfg_logE(d0, d1):
    """own KF-G (registration text): log of mean_l prod_D1 Qhat_l / prod_D1 pa_hat pb_hat."""
    d0 = d0.astype(float)
    d1 = d1.astype(float)
    T = d0.shape[0]
    n0 = d0.sum(1, keepdims=True)
    n1 = d1.sum(1, keepdims=True)
    emp = (d0 + 0.5) / (n0 + 128.0)
    a0 = (d0.reshape(T, 16, 16).sum(2) + 0.5) / (n0 + 8.0)
    b0 = (d0.reshape(T, 16, 16).sum(1) + 0.5) / (n0 + 8.0)
    prod = (a0[:, :, None] * b0[:, None, :]).reshape(T, 256)
    ll = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in LAMS], 1)
    a1 = d1.reshape(T, 16, 16).sum(2)
    b1 = d1.reshape(T, 16, 16).sum(1)

    def xlogx(c):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(c > 0, c * np.log(np.where(c > 0, c, 1.0) / n1), 0.0).sum(1)
    den = xlogx(a1) + xlogx(b1)
    m = ll.max(1)
    return m + np.log(np.exp(ll - m[:, None]).mean(1)) - den


# ----------------------------------------------------------------------------------------------- decisions
def rule_decide(rs, st):
    r = rs.decide_batch(st["full"], st["d0"], st["d1"], return_pairs=False)
    cert_s = np.asarray(r["certified"], bool)
    cert = cert_s & ~st["og"]
    key = np.where(cert, np.asarray(r["d_hat"]), 0)
    return dict(cert_s=cert_s, cert=cert, key=key, indep=np.asarray(r["indep_reject"], bool))


def kat_verdict(key, k):
    """0 PASS, 1 SWAP_ALARM, 2 PIPELINE_ERROR, 3 NOT_CERTIFIED (vectorised)."""
    out = np.full(key.shape, 3)
    out[key == k] = 0
    out[(key != 0) & (key == inverse_mod(k))] = 1
    out[(key != 0) & (key != k) & (key != inverse_mod(k))] = 2
    return out


def job_decisions(rs, stats, names):
    """stats {name: table_stats}; returns per-name decisions for key-bearing PUBs and job-level flags."""
    dec = {}
    for n in names:
        if n.startswith("CAL"):
            continue
        dec[n] = rule_decide(rs, stats[n])
    canary_ok = np.all([stats[n]["modal"] == PATS[n] for n in names if n.startswith("CAL")], axis=0)
    og_any = np.any([stats[n]["og"] for n in names], axis=0)
    og_nontarget = np.any([stats[n]["og"] for n in names if not n.startswith("t")], axis=0)
    kf = dec["KF"]
    kf_alarm = kf["cert_s"] | kf["indep"] | stats["KF"]["og"]
    kfg = kfg_logE(stats["KF"]["d0"], stats["KF"]["d1"])
    kfg_alarm = kfg >= math.log(1.0 / ALPHA_KF)
    kat = np.stack([kat_verdict(dec[f"kat{k}"]["key"], k) for k in KAT_KEYS], 1)
    return dec, dict(canary_ok=canary_ok, og_any=og_any, og_nontarget=og_nontarget, kf_alarm=kf_alarm, kfg=kfg,
                     kfg_alarm=kfg_alarm, kat=kat)


def gate_A(f):
    """registration gate rules [1]-[6] ([0] complete: honest export) -> (run_b, stop_rev1_only)."""
    alarm_rev1 = (~f["canary_ok"]) | np.any((f["kat"] == 1) | (f["kat"] == 2), 1) | f["kf_alarm"] | f["og_any"]
    all_pass = np.all(f["kat"] == 0, 1)
    run_rev1 = all_pass & ~alarm_rev1
    run_v41 = run_rev1 & ~f["kfg_alarm"]
    return run_v41, run_rev1


def valid_B(f):
    """Job B validity [1]-[6] ([0] complete, [7] PUB order: honest -> pass)."""
    inv_rev1 = (~f["canary_ok"]) | np.any((f["kat"] == 1) | (f["kat"] == 2), 1) | np.any(f["kat"] == 3, 1) | \
        f["kf_alarm"] | f["og_nontarget"]
    return ~(inv_rev1 | f["kfg_alarm"]), ~inv_rev1


def targets(decB):
    """cert keys (T, 10) of targets t1..t10 (target t_d has true key d)."""
    return np.stack([decB[f"t{d}"]["key"] for d in range(1, 11)], 1)


def dup_block(K):
    """K (T, 10) certified keys (0 = none) -> after block (T, 10), n_blocked (T,)."""
    out = K.copy()
    nb = np.zeros(K.shape[0], int)
    for i in range(K.shape[0]):
        row = K[i]
        vals, cnt = np.unique(row[row > 0], return_counts=True)
        dup = set(vals[cnt >= 2].tolist())
        if dup:
            m = np.isin(row, list(dup))
            out[i, m] = 0
            nb[i] = int(m.sum())
    return out, nb


_PCACHE = {}


def pvalue(n_correct, r):
    key = (int(n_correct), int(r))
    if key not in _PCACHE:
        _PCACHE[key] = OT.own_p(int(n_correct), int(r))
    return _PCACHE[key]


def outcomes(Kraw, valid):
    """per campaign: v4.1 raw false, v4.2 false after block, correct, blocked, outcome label, p (Fraction)."""
    truth = np.arange(1, 11)[None, :]
    Kb, nb = dup_block(Kraw)
    raw_false = ((Kraw > 0) & (Kraw != truth)).sum(1)
    false_b = ((Kb > 0) & (Kb != truth)).sum(1)
    corr = ((Kb > 0) & (Kb == truth)).sum(1)
    r = (Kb > 0).sum(1)
    lab = []
    ps = []
    for i in range(Kraw.shape[0]):
        if not valid[i]:
            lab.append("no-conclusion")
            ps.append(None)
            continue
        if false_b[i]:
            lab.append("failure-false-certification")
        elif corr[i] == 10:
            lab.append("success")
        elif corr[i] > 0:
            lab.append("partial (DUPLICATE_KEY)" if nb[i] else "partial")
        else:
            lab.append("no-conclusion")
        ps.append(pvalue(corr[i], r[i]))
    return dict(raw_false=raw_false, false_b=false_b, correct=corr, blocked=nb, r=r, label=lab, p=ps)


# ----------------------------------------------------------------------------------------------- laws and families
class Laws:
    def __init__(self):
        z = np.load(os.path.join(L.SCR, "stub_laws.npz"))
        self.z = {k: z[k] for k in z.files}

    def base(self, cls, setting):
        return self.z[f"base|{cls}|{setting}"]

    def law(self, name, job, slot, setting, fam):
        """law of PUB `name` (kat2/kat3/KF/CALx/t<d>) in job A/B at submitted slot (B only) under family fam."""
        cls = "d" + name[3:] if name.startswith("kat") else ("d" + name[1:] if name.startswith("t") else name)
        P = self.base(cls, setting)
        if not fam:
            return P
        scope = fam.get("scope", "all")
        if fam.get("jobs") and job not in fam["jobs"]:
            return P
        hit = (scope == "all") or (scope == "targets" and name.startswith("t")) or (scope == "kf" and name == "KF") or \
              (scope == "keys_not_kat" and cls.startswith("d") and int(cls[1:]) not in KAT_KEYS) or \
              (scope == "slots" and job == "B" and slot in fam["slots"])
        if not hit:
            return P
        if fam["kind"] == "mix":
            return F.normalise(F.mix(P, fam["name"], float(fam["eps"])))
        if fam["kind"] == "npz":
            k = f"{fam['family']}|{cls}|{setting}|{fam['eps']}"
            return self.z[k] if k in self.z else P
        raise ValueError(fam)


def sample(P, T, N, rng):
    c = np.cumsum(F.normalise(P))
    c[-1] = 1.0
    return np.searchsorted(c, rng.random((T, N)), side="right").astype(np.int64)


def run_batch(rs, laws, setting, fam, T, rng):
    """T campaigns; returns arrays for the scenario statistics (including counterfactual job B)."""
    slot_dep = bool(fam) and fam.get("scope") == "slots"
    stA, stB = {}, {}
    for n, N in JOB_A:
        stA[n] = table_stats(sample(laws.law(n, "A", None, setting, fam), T, N, rng))
    # Job B: a fresh uniform submission order per campaign (registered PUB-order randomisation)
    order = np.argsort(rng.random((T, len(JOB_B))), 1)            # order[i, slot] = PUB index
    slot_of = np.argsort(order, 1)                                 # slot_of[i, pub] = slot
    for j, (n, N) in enumerate(JOB_B):
        if slot_dep:
            X = np.empty((T, N), np.int64)
            hit = np.isin(slot_of[:, j], fam["slots"])
            P0 = laws.law(n, "B", -1, setting, fam)
            P1 = laws.law(n, "B", fam["slots"][0], setting, fam)
            if (~hit).any():
                X[~hit] = sample(P0, int((~hit).sum()), N, rng)
            if hit.any():
                X[hit] = sample(P1, int(hit.sum()), N, rng)
        else:
            X = sample(laws.law(n, "B", None, setting, fam), T, N, rng)
        stB[n] = table_stats(X)
    decA, fA = job_decisions(rs, stA, [n for n, _ in JOB_A])
    decB, fB = job_decisions(rs, stB, [n for n, _ in JOB_B])
    runA, runA_rev1 = gate_A(fA)
    vB, vB_rev1 = valid_B(fB)
    K = targets(decB)
    valid = runA & vB
    o = outcomes(K, valid)
    o_rev1 = outcomes(K, runA_rev1 & vB_rev1)
    return dict(runA=runA, runA_rev1=runA_rev1, vB=vB, vB_rev1=vB_rev1, valid=valid, o=o, o_rev1=o_rev1,
                kfgA=fA["kfg_alarm"], kfgB=fB["kfg_alarm"], canA=~fA["canary_ok"], canB=~fB["canary_ok"],
                katA=fA["kat"], katB=fB["kat"], kfA=fA["kf_alarm"], kfB=fB["kf_alarm"], ogA=fA["og_any"],
                ogB=fB["og_nontarget"])
