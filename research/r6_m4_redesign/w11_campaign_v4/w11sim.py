"""w11sim.py -- R6 / X4: vectorised end-to-end simulator of the FROZEN campaign v4 (operator + analyst + referee roles).

Simulation only (nothing is submitted to IBM; no credentials).  Reads every constant of the protocol from
campaign_v4.json after checking its sha256 against campaign_v4.sha256 (H2).  For each registered job it draws PER-SHOT
records in row order from exact laws (i.i.d. rows, the BitArray row order of an ideal primitive), and applies, PUB by
PUB and vectorised over trials, the same decision path as the registered tools:
  analyst  (w10_tools/analyst/analyst.py):  rule S v3 decide_batch on (full, D0, D1) from the index split, the
            pre-registered order guard (blocks certification), the bit-order canary (modal cell = pattern cell), KF alarm
            (rule-S certification before the guard, independence reject, KF order guard);
  referee  (w10_tools/referee/referee.py):  KAT verdicts, gate_decision, job_b_validity, referee_targets, campaign outcome.
Identity with the registered tools is tested on samples in s2b_chain_check.py (export_shots -> analyze -> referee).

Roles: this module plays operator and referee in simulation; it reads X1's ID-indexed laws and the X1 sealed manifest
IN MEMORY.  Every result it returns is aggregated or KEY-indexed; it never returns or writes an ID -> key pairing.
Error hooks (task item 5): law_fn(cid, role, job, setting) -> law override; cell_fn(cells, cid, role, job, rng) -> cells.
"""
from __future__ import annotations

import math
import os

import numpy as np

import w11lib as L

HERE = L.HERE
VERDICTS = ("PASS", "SWAP_ALARM", "PIPELINE_ERROR", "NOT_CERTIFIED")


# ============================================================================================ registration
def load_campaign(path=None, sha_path=None):
    path = path or os.path.join(HERE, "campaign_v4.json")
    sha_path = sha_path or os.path.join(HERE, "campaign_v4.sha256")
    with open(sha_path) as fh:
        want = fh.read().split()[0]
    got = L.sha256_file(path)
    if got != want:
        raise RuntimeError(f"campaign_v4.json sha256 {got} != frozen {want}")
    c = L.loadj(path)
    for rel, sha in c["pins"].items():                      # every pinned file must still have its hash
        if L.sha256_file(os.path.join(L.R6, rel)) != sha:
            raise RuntimeError(f"pinned file changed: {rel}")
    return c, got


def jobs_of(c):
    return {j["name"]: j for j in c["jobs"]}


# ============================================================================================ laws
class Laws:
    """Exact laws by PUB ID (operator/referee simulation side).  src: 'x1' (H-direct dmsim) or 'ldirect'."""

    def __init__(self, src="x1"):
        self.src = src
        if src == "x1":
            self.z = np.load(os.path.join(L.W8, "out", "laws_dmsim.npz"))
            self.truth = L.sealed_truth()
        else:
            self.z = np.load(os.path.join(L.W8, "out", "ldirect_laws_dmsim.npz"))
            self.truth = L.ldirect_truth()
        self.cal_x1 = np.load(os.path.join(L.W8, "out", "laws_dmsim.npz"))
        p4 = os.path.join(L.OUT, "cal_laws_x4.npz")
        self.cal_x4 = np.load(p4) if os.path.exists(p4) else None
        self._cache = {}

    def get(self, cid, role, setting):
        k = (cid, setting)
        if k not in self._cache:
            if role == "cal":
                zz = self.cal_x1 if cid in L.CAL_PATTERNS_W7 else self.cal_x4
                P = np.asarray(zz[f"{cid}|{setting}"], float).ravel()
            else:
                P = np.asarray(self.z[f"{cid}|{setting}"], float).ravel()
            P = np.clip(P, 0, None)
            self._cache[k] = P / P.sum()
        return self._cache[k]

    def key(self, cid):
        return self.truth[cid]["key"]


# ============================================================================================ per-shot primitives
def draw_cells(P, n, T, rng):
    """(T, n) i.i.d. cells from law P (rows in order)."""
    cdf = np.cumsum(np.asarray(P, float))
    cdf = cdf / cdf[-1]
    u = rng.random((T, n))
    return np.minimum(np.searchsorted(cdf, u, side="right"), len(cdf) - 1).astype(np.int16)


def counts_rows(cells, ncell=256):
    cells = np.asarray(cells, dtype=np.int64)
    T = cells.shape[0]
    off = (np.arange(T, dtype=np.int64)[:, None] * ncell + cells).ravel()
    return np.bincount(off, minlength=T * ncell).reshape(T, ncell)


def order_guard_rows(cells, z, frac):
    """Vectorised analyst.order_guard: flag iff A > E + z sqrt(E + 1) + frac N for x, u or v."""
    cells = np.asarray(cells, dtype=np.int64)
    T, N = cells.shape
    flag = np.zeros(T, bool)
    if N == 0:
        return flag
    for arr, nc in ((cells, 256), (cells >> 4, 16), (cells & 15, 16)):
        A = (arr[:, 1:] == arr[:, :-1]).sum(1) if N > 1 else np.zeros(T, np.int64)
        c = counts_rows(arr, nc).astype(float)
        E = (c * (c - 1)).sum(1) / N
        flag |= A > E + z * np.sqrt(E + 1.0) + frac * N
    return flag


def analyse_pub(rs, cells, role, pattern_cell, guard):
    """One PUB, T trials: the analyst's per-table quantities."""
    cells = np.asarray(cells, dtype=np.int64)
    T, N = cells.shape
    og = order_guard_rows(cells, guard[0], guard[1])
    full = counts_rows(cells)
    if role == "cal":
        modal = np.argmax(full, axis=1)
        return dict(og=og, canary_ok=(modal == pattern_cell) & (N > 0))
    m0 = (np.arange(N) % rs.split_den) < rs.split_num
    d0 = counts_rows(cells[:, m0])
    r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
    cert_s = r["certified"].astype(bool)
    cert = cert_s & ~og
    return dict(og=og, cert_s=cert_s, cert_key=np.where(cert, r["d_hat"], 0).astype(int), d_hat=r["d_hat"].astype(int),
                indep=r["indep_reject"].astype(bool), log_EI=r["log_EI"], pair_margin=r["pair_margin"])


def kat_verdict_arr(cert_key, k):
    ck = np.asarray(cert_key)
    kinv = pow(int(k), -1, 11)
    v = np.full(ck.shape, 3, int)               # NOT_CERTIFIED
    v[ck == k] = 0                              # PASS
    v[(ck != 0) & (ck == kinv) & (ck != k)] = 1  # SWAP_ALARM
    v[(ck != 0) & (ck != k) & (ck != kinv)] = 2  # PIPELINE_ERROR
    return v


# ============================================================================================ one job
def simulate_job(c, job, laws, setting, T, rng, rs, law_fn=None, cell_fn=None, keep_cells=False):
    guard = (float(c["order_guard"]["z"]), float(c["order_guard"]["frac"]))
    pats = c["calibration"]["patterns"]
    res, cells_keep = {}, {}
    for p in job["pubs"]:
        cid, role, n = p["id"], p["role"], int(p["shots"])
        P = law_fn(cid, role, job["name"], setting) if law_fn else None
        if P is None:
            P = laws.get(cid, role, setting)
        cells = draw_cells(P, n, T, rng)
        if cell_fn is not None:
            cells = cell_fn(cells, cid, role, job["name"], rng)
        pc = L.pattern_cell(pats[cid]) if role == "cal" else None
        res[cid] = dict(role=role, **analyse_pub(rs, cells, role, pc, guard))
        if keep_cells:
            cells_keep[cid] = cells
    return res, cells_keep


def gate_arrays(c, job, res, laws, T):
    """referee.gate_decision, vectorised.  Returns dict of arrays (bool) and verdicts by KAT key."""
    canary_ok = np.ones(T, bool)
    any_og = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    kf_present = False
    swap = np.zeros(T, bool)
    pipe = np.zeros(T, bool)
    allpass = np.ones(T, bool)
    kat_v = {}
    for p in job["pubs"]:
        r = res[p["id"]]
        any_og |= r["og"]
        if p["role"] == "cal":
            canary_ok &= r["canary_ok"]
        elif p["role"] == "kf":
            kf_present = True
            kf_alarm |= r["cert_s"] | r["indep"] | r["og"]
        elif p["role"] == "kat":
            k = laws.key(p["id"])
            v = kat_verdict_arr(r["cert_key"], k)
            kat_v[k] = v
            swap |= v == 1
            pipe |= v == 2
            allpass &= v == 0
    if c.get("gate", {}).get("require_kf", True) and not kf_present:
        kf_alarm[:] = True
    stop_alarm = ~canary_ok | swap | pipe | kf_alarm | any_og
    run_b = ~stop_alarm & allpass
    return dict(run_b=run_b, stop=~run_b, stop_alarm=stop_alarm, canary_fail=~canary_ok, swap=swap, pipe=pipe,
                kf_alarm=kf_alarm, order_guard=any_og, kat_not_certified=~stop_alarm & ~allpass, kat_v=kat_v)


def job_b_arrays(c, job, res, laws, T):
    canary_ok = np.ones(T, bool)
    inval_kat = np.zeros(T, bool)
    warn_kat = np.zeros(T, bool)
    kf_alarm = np.zeros(T, bool)
    og_nontarget = np.zeros(T, bool)
    n_ok = np.zeros(T, int)
    n_false = np.zeros(T, int)
    n_t = 0
    per_key_ok, per_key_false = {}, {}
    kat_v = {}
    for p in job["pubs"]:
        r = res[p["id"]]
        role = p["role"]
        if role != "target":
            og_nontarget |= r["og"]
        if role == "cal":
            canary_ok &= r["canary_ok"]
        elif role == "kf":
            kf_alarm |= r["cert_s"] | r["indep"] | r["og"]
        elif role == "kat":
            k = laws.key(p["id"])
            v = kat_verdict_arr(r["cert_key"], k)
            kat_v[k] = v
            inval_kat |= (v == 1) | (v == 2)
            warn_kat |= v == 3
        elif role == "target":
            d = laws.key(p["id"])
            ok = r["cert_key"] == d
            fl = (r["cert_key"] != 0) & (r["cert_key"] != d)
            n_ok += ok
            n_false += fl
            n_t += 1
            per_key_ok[d] = ok
            per_key_false[d] = fl
    invalid = ~canary_ok | inval_kat | kf_alarm | og_nontarget
    if c.get("job_b_validity", {}).get("strict_replica", False):      # revision 1 (referee_v4.py)
        invalid = invalid | warn_kat
    return dict(invalid=invalid, canary_fail=~canary_ok, replica_wrong=inval_kat, replica_not_cert=warn_kat,
                kf_alarm=kf_alarm, og_nontarget=og_nontarget, n_ok=n_ok, n_false=n_false, n_targets=n_t,
                per_key_ok=per_key_ok, per_key_false=per_key_false, kat_v=kat_v)


# ============================================================================================ campaign batch
def run_batch(c, laws, setting, T, seed_tag, rs, law_fn=None, cell_fn=None, keep_cells=False):
    """T campaigns along the registered graph A -> (RUN_B) -> B.  Returns per-trial arrays (no IDs)."""
    rng = np.random.default_rng(L.seed_of(seed_tag))
    J = jobs_of(c)
    resA, cellsA = simulate_job(c, J["A"], laws, setting, T, rng, rs, law_fn, cell_fn, keep_cells)
    g = gate_arrays(c, J["A"], resA, laws, T)
    idx = np.where(g["run_b"])[0]
    out = dict(T=T, gate=g, run_b=g["run_b"], b_idx=idx)
    outcome = np.full(T, "no-conclusion", dtype=object)
    n_ok = np.zeros(T, int)
    n_false_raw = np.zeros(T, int)
    n_false_rep = np.zeros(T, int)
    invalid = np.zeros(T, bool)
    per_key_ok = {d: np.zeros(T, bool) for d in range(1, 11)}
    per_key_false = {d: np.zeros(T, bool) for d in range(1, 11)}
    vb = None
    cellsB = {}
    if len(idx):
        resB, cellsB = simulate_job(c, J["B"], laws, setting, len(idx), rng, rs, law_fn, cell_fn, keep_cells)
        vb = job_b_arrays(c, J["B"], resB, laws, len(idx))
        inv = vb["invalid"]
        invalid[idx] = inv
        n_ok[idx] = vb["n_ok"]
        n_false_raw[idx] = vb["n_false"]
        n_false_rep[idx] = np.where(inv, 0, vb["n_false"])
        for d in vb["per_key_ok"]:
            per_key_ok[d][idx] = vb["per_key_ok"][d] & ~inv
            per_key_false[d][idx] = vb["per_key_false"][d]
        oc = np.where(inv, "no-conclusion",
                      np.where(vb["n_false"] > 0, "failure-false-certification",
                               np.where(vb["n_ok"] == vb["n_targets"], "success",
                                        np.where(vb["n_ok"] > 0, "partial", "no-conclusion"))))
        outcome[idx] = oc
    out.update(outcome=outcome, n_ok=n_ok, n_false_raw=n_false_raw, n_false_reported=n_false_rep, invalid=invalid,
               per_key_ok=per_key_ok, per_key_false=per_key_false, jobB=vb, resA=resA)
    if keep_cells:
        out["cellsA"], out["cellsB"] = cellsA, cellsB
    return out


# ============================================================================================ budget (own, R5)
def job_cost(c, job, var, mode):
    b = c["budget"]
    m = b["models"][var]
    ns = 1 if mode == "per_job" else len(job["pubs"])
    return ns * float(m["overhead_s"]) + sum(int(p["shots"]) * (float(m["rep_delay_s"]) +
                                                                float(b["durations_us"][p["role"]][var]) * 1e-6)
                                             for p in job["pubs"])


def path_costs(c):
    J = jobs_of(c)
    out = {}
    for path in c["paths"]:
        key = "->".join(path)
        out[key] = dict(caps=sum(J[n]["max_execution_time_s"] for n in path),
                        **{f"{v}_{m}": sum(job_cost(c, J[n], v, m) for n in path)
                           for v in ("base", "pess") for m in ("per_job", "per_pub")})
    return out


def wilson(k, n):
    return L.wilson(k, n)


def summarize(batches, c, setting):
    """Aggregate a list of run_batch outputs (same setting) into a JSON-ready dict (key order only)."""
    T = sum(b["T"] for b in batches)
    cat = lambda f: np.concatenate([f(b) for b in batches])  # noqa: E731
    outcome = cat(lambda b: b["outcome"])
    run_b = cat(lambda b: b["run_b"])
    g = {k: cat(lambda b, k=k: b["gate"][k]) for k in ("canary_fail", "swap", "pipe", "kf_alarm", "order_guard",
                                                        "kat_not_certified", "stop_alarm")}
    succ = int((outcome == "success").sum())
    nfr = int(cat(lambda b: b["n_false_raw"]).sum())
    nfrep = int(cat(lambda b: b["n_false_reported"]).sum())
    inv = int(cat(lambda b: b["invalid"]).sum())
    kat_pass = {k: float(np.mean(cat(lambda b, k=k: b["gate"]["kat_v"][k]) == 0)) for k in (2, 3)}
    per_key = [float(cat(lambda b, d=d: b["per_key_ok"][d]).mean()) for d in range(1, 11)]
    per_key_false = [int(cat(lambda b, d=d: b["per_key_false"][d]).sum()) for d in range(1, 11)]
    # job B diagnostics over trials that ran B
    bstats = dict(n_run=int(run_b.sum()))
    if run_b.any():
        def bcat(f):
            return np.concatenate([f(b["jobB"]) for b in batches if b["jobB"] is not None])
        bstats.update(canary_fail=int(bcat(lambda v: v["canary_fail"]).sum()),
                      replica_wrong_key=int(bcat(lambda v: v["replica_wrong"]).sum()),
                      replica_not_certified=int(bcat(lambda v: v["replica_not_cert"]).sum()),
                      kf_replica_alarm=int(bcat(lambda v: v["kf_alarm"]).sum()),
                      order_guard_non_target=int(bcat(lambda v: v["og_nontarget"]).sum()))
    pc = path_costs(c)
    nA = int((~run_b).sum())
    nB = int(run_b.sum())
    usage = {}
    for var in ("base_per_job", "base_per_pub", "pess_per_job", "pess_per_pub", "caps"):
        a, ab = pc["A"][var], pc["A->B"][var]
        usage[var] = dict(mean=(nA * a + nB * ab) / T, max=(ab if nB else a), path_A=a, path_A_B=ab)
    return dict(setting=setting, trials=T, p_success=succ / T, n_success=succ, wilson95_success=wilson(succ, T),
                outcomes={o: int((outcome == o).sum()) for o in ("success", "failure-false-certification", "partial",
                                                                  "no-conclusion")},
                p_stop_at_A=float((~run_b).mean()), n_stop_at_A=nA,
                stop_reasons=dict(canary_failure=int(g["canary_fail"].sum()), swap_alarm=int(g["swap"].sum()),
                                  pipeline_error=int(g["pipe"].sum()), kf_alarm=int(g["kf_alarm"].sum()),
                                  order_guard=int(g["order_guard"].sum()),
                                  kat_not_certified_only=int(g["kat_not_certified"].sum())),
                gate_kat_pass_rate_by_key={str(k): v for k, v in kat_pass.items()},
                job_B=bstats, invalidations=inv, false_cert_raw=nfr, false_cert_reported=nfrep,
                p_cert_correct_by_key_in_key_order=per_key, false_cert_by_key_in_key_order=per_key_false,
                min_p_cert_correct_key=float(min(per_key)), qpu_usage_s=usage, path_counts={"A": nA, "A->B": nB})
