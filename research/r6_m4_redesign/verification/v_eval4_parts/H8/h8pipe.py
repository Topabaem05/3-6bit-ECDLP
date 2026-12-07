"""h8pipe.py -- own vectorised end-to-end emulation of the REGISTERED v4.1 procedure (Job A -> gate -> Job B -> validity
-> outcome) for the pipeline-error simulation of H8.

Decision code used as system under test (sha256-checked against the registration pins):
  * rule S v3 (w9_rules3/rule_s_v3.py RuleS.decide_batch) on the count vectors of each table (registered split)
  * KF-G (w13 protocol kfg_v41.kfg_log_e, vectorised) -- cross-checked against h8lib.own_kfg_log_e on a subsample
Everything else is own code written from the registration text: order guard, canaries, KAT verdicts, gate rules [0]-[6],
Job B validity rules [0]-[7] (strict replica, KF-G replica, PUB order), outcome table, fault models, law transforms,
slot assignment.  The identity of this emulation with the pinned file-level chain is tested in t8_chain.py.
Laws: out/laws_by_key.npz (t1_laws.py; producer exact noisy laws, key-indexed) and kf_gap/stress exact laws.
"""
from __future__ import annotations

import os

import numpy as np

import h8lib as L

SPLIT = (2, 8)


class Ctx:
    def __init__(self):
        self.c, self.sha = L.registration()
        RSM = L.load_sut("w9_rules3/rule_s_v3.py", "rule_s_v3_sut_pipe")
        self.rs = RSM.RuleS(os.path.join(L.R6, "w9_rules3/prereg_rule_s_v3.json"),
                            design=self.c["design"]["rule_design"], expected_sha256=self.c["rule"]["prereg_sha256"])
        kg = self.c["kf_g"]
        self.KG = L.load_sut(kg["module_file"], "kfg_v41_sut_pipe", kg["module_sha256"])
        self.thr_kfg = float(kg["threshold_log_E"])
        assert abs(self.thr_kfg - np.log(1.0 / float(kg["alpha_KF"]))) < 1e-12
        self.z = float(self.c["order_guard"]["z"])
        self.frac = float(self.c["order_guard"]["frac"])
        self.pats = self.c["calibration"]["patterns"]
        self.jobs = {j["name"]: j for j in self.c["jobs"]}
        self.laws = np.load(os.path.join(L.OUT, "laws_by_key.npz"))
        self.kat_keys = list(self.c["kat_key_set"])
        self.m0 = {}

    def mask0(self, N):
        if N not in self.m0:
            self.m0[N] = (np.arange(N) % SPLIT[1]) < SPLIT[0]
        return self.m0[N]


# ============================================================================================ law transforms (own)
def norm(P):
    P = np.clip(np.asarray(P, float).ravel(), 0, None)
    return P / P.sum()


def cellmap_law(P, m):
    out = np.zeros(256)
    np.add.at(out, m, norm(P))
    return out


def copy_map(P, g, eps):
    """with prob eps the b record is replaced by g(u) (u kept)."""
    P = norm(P)
    pa = P.reshape(16, 16).sum(1)
    comp = np.zeros(256)
    comp[16 * np.arange(16) + g] += pa
    return norm((1 - eps) * P + eps * comp)


def mix_cellmap(P, m, eps):
    return norm((1 - eps) * norm(P) + eps * cellmap_law(P, m))


_CK = {}


def carry_kernel(eps):
    """own: recorded bit chain ca0..cb3; b'_0 = b_0; b'_i = b'_{i-1} with prob eps else b_i (i = 1..7)."""
    if eps in _CK:
        return _CK[eps]
    K = np.zeros((256, 256))
    for x in range(256):
        b = L.cell_bits(x)
        dist = {(b[0],): 1.0}
        for i in range(1, 8):
            nd = {}
            for pref, pr in dist.items():
                for bit, w in ((pref[-1], eps), (b[i], 1 - eps)):
                    k = pref + (bit,)
                    nd[k] = nd.get(k, 0.0) + pr * w
            dist = nd
        for pref, pr in dist.items():
            u = sum(pref[i] << i for i in range(4))
            v = sum(pref[4 + i] << i for i in range(4))
            K[x, 16 * u + v] += pr
    _CK[eps] = K
    return K


def cmap(fn):
    m = np.zeros(256, np.int64)
    for x in range(256):
        u, v = fn(x >> 4, x & 15)
        m[x] = 16 * (u % 16) + (v % 16)
    return m


U = np.arange(16)
MAPS = {"copy": U.copy(), "mirror": (-U) % 16, "mul10": (10 * U) % 16, "map2_8": (2 * U + 8) % 16}
CELLMAPS = {"vneg": cmap(lambda u, v: (u, -v)), "u5": cmap(lambda u, v: (5 * u + 5, v)),
            "v5": cmap(lambda u, v: (u, v + 5))}

STRESS_OUT = os.path.join(L.R6, "kf_gap", "stress", "out")
_EX = {}


def exact_law(name, ident_key, setting, eps):
    tag = f"{eps:.4f}"
    for fn in (f"exact_laws_{name}.npz", f"exact_laws_{name}_fine.npz"):
        if fn not in _EX:
            p = os.path.join(STRESS_OUT, fn)
            _EX[fn] = np.load(p) if os.path.exists(p) else None
        z = _EX[fn]
        if z is not None and f"{ident_key}|{setting}|{tag}" in z.files:
            return norm(z[f"{ident_key}|{setting}|{tag}"])
    raise KeyError(f"{name} {ident_key} {setting} {tag}")


class World:
    """Law of every PUB for one setting and one noise family.
    family: None | ('map', name, eps) | ('cellmap', name, eps) | ('carry', eps) | ('exact', npzname, eps)
    noisy(role, key, job, slot) decides where the family applies (default: everywhere)."""

    def __init__(self, ctx, setting, family=None, where=None):
        self.ctx, self.setting, self.family = ctx, setting, family
        self.where = where or (lambda role, key, job, slot: True)
        self._c = {}

    def base(self, role, ident):
        z, s = self.ctx.laws, self.setting
        if role == "target":
            return norm(z[f"target|{ident}|{s}"])
        if role == "kat":
            return norm(z[f"kat|{ident}|{s}"])
        if role == "kf":
            return norm(z[f"kf|{s}"])
        return norm(z[f"cal|{ident}|{s}"])

    def noisy_law(self, role, ident):
        k = (role, ident)
        if k in self._c:
            return self._c[k]
        f = self.family
        P = self.base(role, ident)
        if f is None:
            Q = P
        elif f[0] == "map":
            Q = copy_map(P, MAPS[f[1]], f[2])
        elif f[0] == "cellmap":
            Q = mix_cellmap(P, CELLMAPS[f[1]], f[2])
        elif f[0] == "carry":
            Q = norm(P @ carry_kernel(f[1]))
        elif f[0] == "exact":
            name = {"target": f"d{ident}", "kat": f"d{ident}", "kf": "KF", "cal": str(ident)}[role]
            Q = exact_law(f[1], name, self.setting, f[2])
        elif f[0] == "phys":                        # kf_gap/physics exact laws (K-median); CAL: base law
            if "phys" not in _EX:
                _EX["phys"] = np.load(os.path.join(L.R6, "kf_gap", "physics", "out", "p2_leak_laws.npz"))
            if role == "cal":
                Q = P
            else:
                Q = norm(_EX["phys"][f"{f[1]}|" + ("KF" if role == "kf" else f"key{ident}")])
        else:
            raise ValueError(f)
        self._c[k] = Q
        return Q

    def law(self, role, ident, job, slot):
        if self.family is not None and self.where(role, ident, job, slot):
            return self.noisy_law(role, ident)
        return self.base(role, ident)


# ============================================================================================ record faults (own)
def bitperm_map(perm):
    """perm[i] = source record position of output bit i (positions 0..7 = ca0..ca3, cb0..cb3)."""
    m = np.zeros(256, np.int64)
    for x in range(256):
        b = L.cell_bits(x)
        nb = [b[perm[i]] for i in range(8)]
        m[x] = 16 * sum(nb[i] << i for i in range(4)) + sum(nb[4 + i] << i for i in range(4))
    return m


REC_MAPS = {
    "transpose": bitperm_map([4, 5, 6, 7, 0, 1, 2, 3]),
    "msb_first": bitperm_map([3, 2, 1, 0, 7, 6, 5, 4]),
    "rev8": bitperm_map([7, 6, 5, 4, 3, 2, 1, 0]),
    "ca_rev": bitperm_map([3, 2, 1, 0, 4, 5, 6, 7]),
    "cb_rev": bitperm_map([0, 1, 2, 3, 7, 6, 5, 4]),
    "rot_p1": bitperm_map([(i - 1) % 8 for i in range(8)]),
    "rot_m1": bitperm_map([(i + 1) % 8 for i in range(8)]),
}


def apply_record_fault(cells, fault, rng):
    if fault is None:
        return cells
    kind = fault[0]
    if kind == "cellmap":
        return fault[1][cells.astype(np.int64)].astype(np.int16)
    x = cells.astype(np.int64)
    if kind == "product":                       # registers counted separately: v column shuffled per table
        v = x & 15
        idx = np.argsort(rng.random(x.shape), axis=1)
        v = np.take_along_axis(v, idx, axis=1)
        return ((x >> 4) * 16 + v).astype(np.int16)
    if kind == "sort":                          # rows grouped by outcome
        return np.sort(x, axis=1).astype(np.int16)
    if kind == "product_sort":
        return apply_record_fault(apply_record_fault(cells, ("product",), rng), ("sort",), rng)
    if kind == "cb_shift":                      # cb one row late
        v = np.roll(x & 15, 1, axis=1)
        return ((x >> 4) * 16 + v).astype(np.int16)
    raise ValueError(kind)


# ============================================================================================ analysis + rules (own)
def analyse(ctx, cells, role, pid=None):
    T, N = cells.shape
    r = dict(N=N)
    r["guard"] = L.own_order_guard_batch(cells, ctx.z, ctx.frac)
    if role == "cal":
        r["canary"] = L.own_canary_ok_batch(cells, ctx.pats[pid])
        return r
    m0 = ctx.mask0(N)
    full = L.counts_rows(cells)
    d0 = L.counts_rows(cells[:, m0])
    d1 = full - d0
    d = ctx.rs.decide_batch(full, d0, d1, return_pairs=False)
    r["cert_s"] = d["certified"].astype(bool)
    r["cert"] = r["cert_s"] & ~r["guard"]
    r["key"] = np.where(r["cert"], d["d_hat"], 0)
    r["indep"] = d["indep_reject"].astype(bool)
    if role == "kf":
        r["kfg"] = ctx.KG.kfg_log_e(d0, d1)
    return r


def kat_verdicts(keys_cert, k):
    inv = L.inverse_mod(k)
    return dict(pass_=keys_cert == k, swap=(keys_cert == inv) & (keys_cert != 0) & (inv != k),
                other=(keys_cert != 0) & (keys_cert != k) & ~((keys_cert == inv) & (inv != k)),
                notcert=keys_cert == 0)


def gen_cells(ctx, world, T, rng, rec_fault=None, rec_scope=("A", "B"), order_mode="random", kf_fault=None,
              jobs=("A", "B"), target_keys=None):
    """Per-PUB cells (registered order) of T campaigns.  Returns {job: [dict(role, ident, id, cells)]}, slots."""
    res, slots_out = {}, {}
    for jn in jobs:
        J = ctx.jobs[jn]
        n = len(J["pubs"])
        if jn == "B" and order_mode == "random":
            slots = np.argsort(np.argsort(rng.random((T, n)), axis=1), axis=1)    # slot of PUB i in trial t
        else:
            slots = np.tile(np.arange(n), (T, 1))
        slots_out[jn] = slots
        tgt_i = 0
        rows = []
        kat_ids = [q["id"] for q in J["pubs"] if q["role"] == "kat"]
        for i, p in enumerate(J["pubs"]):
            role, N = p["role"], int(p["shots"])
            if role == "target":
                tgt_i += 1
                ident = tgt_i if target_keys is None else int(target_keys[tgt_i - 1])
            elif role == "kat":
                ident = ctx.kat_keys[kat_ids.index(p["id"])]
            elif role == "kf":
                ident = None
            else:
                ident = p["id"]
            noisy_flags = np.array([world.where(role, ident, jn, int(s)) for s in slots[:, i]]) \
                if world.family is not None else np.zeros(T, bool)
            cells = np.empty((T, N), np.int16)
            for flag in (False, True):
                idx = np.where(noisy_flags == flag)[0]
                if len(idx) == 0:
                    continue
                P = world.noisy_law(role, ident) if flag else world.base(role, ident)
                cells[idx] = L.draw_cells(P, N, len(idx), rng)
            if rec_fault is not None and jn in rec_scope:
                cells = apply_record_fault(cells, rec_fault, rng)
            if kf_fault is not None and role == "kf":
                cells = apply_record_fault(cells, kf_fault, rng)
            rows.append(dict(role=role, ident=ident, id=p["id"], cells=cells))
        res[jn] = rows
    return res, slots_out


def simulate(ctx, world, T, rng, rec_fault=None, rec_scope=("A", "B"), order_mode="random", incomplete=None,
             order_fail=None, kf_fault=None, jobs=("A", "B")):
    """T campaigns (see gen_cells / evaluate)."""
    res, _ = gen_cells(ctx, world, T, rng, rec_fault, rec_scope, order_mode, kf_fault, jobs)
    return evaluate(ctx, res, T, incomplete, order_fail)


def evaluate(ctx, cells_by_job, T, incomplete=None, order_fail=None):
    """Own analysis + registered rules on given per-PUB cells.  incomplete: {job: (T,) bool}; order_fail: (T,) bool."""
    out = {}
    res = {}
    for jn, rows in cells_by_job.items():
        res[jn] = []
        for r in rows:
            a = analyse(ctx, r["cells"], r["role"], r["id"])
            a.update(role=r["role"], ident=r["ident"])
            res[jn].append(a)
    # ---------------- Job A gate (registration gate.rules [0]-[6])
    A = res["A"]
    incA = incomplete.get("A", np.zeros(T, bool)) if incomplete else np.zeros(T, bool)
    can_A = np.all([r["canary"] for r in A if r["role"] == "cal"], axis=0)
    guard_A = np.any([r["guard"] for r in A], axis=0)
    kf = [r for r in A if r["role"] == "kf"][0]
    kf_alarm_A = kf["cert_s"] | kf["indep"] | kf["guard"]
    kfg_A = kf["kfg"] >= ctx.thr_kfg
    swap_A = np.zeros(T, bool)
    other_A = np.zeros(T, bool)
    allpass_A = np.ones(T, bool)
    for r in A:
        if r["role"] != "kat":
            continue
        v = kat_verdicts(r["key"], r["ident"])
        swap_A |= v["swap"]
        other_A |= v["other"]
        allpass_A &= v["pass_"]
    alarm_A = incA | ~can_A | swap_A | other_A | kf_alarm_A | guard_A
    stop_rev1 = alarm_A | ~allpass_A
    stop_v41 = stop_rev1 | kfg_A
    out.update(A_incomplete=incA, A_canary_fail=~can_A, A_swap=swap_A, A_pipeline_error=other_A,
               A_kf_alarm=kf_alarm_A, A_guard=guard_A, A_kat_not_pass=~allpass_A, A_kfg=kfg_A,
               A_kfg_logE=kf["kfg"], stop_rev1=stop_rev1, stop_v41=stop_v41)
    if "B" not in res:
        return out
    # ---------------- Job B validity (job_b_validity.rules [0]-[7])
    B = res["B"]
    incB = incomplete.get("B", np.zeros(T, bool)) if incomplete else np.zeros(T, bool)
    can_B = np.all([r["canary"] for r in B if r["role"] == "cal"], axis=0)
    wrong_B = np.zeros(T, bool)
    notcert_B = np.zeros(T, bool)
    for r in B:
        if r["role"] != "kat":
            continue
        v = kat_verdicts(r["key"], r["ident"])
        wrong_B |= v["swap"] | v["other"]
        notcert_B |= v["notcert"]
    kfB = [r for r in B if r["role"] == "kf"][0]
    kf_alarm_B = kfB["cert_s"] | kfB["indep"] | kfB["guard"]
    guard_nt_B = np.any([r["guard"] for r in B if r["role"] != "target"], axis=0)
    kfg_B = kfB["kfg"] >= ctx.thr_kfg
    ofail = order_fail if order_fail is not None else np.zeros(T, bool)
    inv_rev1 = incB | ~can_B | wrong_B | notcert_B | kf_alarm_B | guard_nt_B
    inv_v41 = inv_rev1 | kfg_B | ofail
    tg = [r for r in B if r["role"] == "target"]
    keys = np.stack([r["key"] for r in tg], 1)                  # (T, 10)
    truth = np.array([r["ident"] for r in tg])[None, :]
    correct = (keys == truth).sum(1)
    false = ((keys != 0) & (keys != truth)).sum(1)
    for tag, stop, inv in (("rev1", stop_rev1, inv_rev1), ("v41", stop_v41, inv_v41)):
        runB = ~stop
        valid = runB & ~inv
        out[f"{tag}_false_reported"] = valid & (false > 0)
        out[f"{tag}_success"] = valid & (false == 0) & (correct == 10)
        out[f"{tag}_partial"] = valid & (false == 0) & (correct > 0) & (correct < 10)
        out[f"{tag}_noconc"] = ~(out[f"{tag}_false_reported"] | out[f"{tag}_success"] | out[f"{tag}_partial"])
        out[f"{tag}_runB"] = runB
        out[f"{tag}_validB"] = valid
    out.update(B_incomplete=incB, B_canary_fail=~can_B, B_replica_wrong=wrong_B, B_replica_notcert=notcert_B,
               B_kf_alarm=kf_alarm_B, B_guard_nontarget=guard_nt_B, B_kfg=kfg_B, B_order_fail=ofail,
               B_kfg_logE=kfB["kfg"], raw_false=false, raw_correct=correct)
    return out


def summarise(o):
    T = len(o["stop_v41"])
    s = dict(T=T)
    for k in ("A_incomplete", "A_canary_fail", "A_swap", "A_pipeline_error", "A_kf_alarm", "A_guard", "A_kat_not_pass",
              "A_kfg", "stop_rev1", "stop_v41"):
        s[k] = int(o[k].sum())
    if "v41_false_reported" in o:
        for k in ("B_incomplete", "B_canary_fail", "B_replica_wrong", "B_replica_notcert", "B_kf_alarm",
                  "B_guard_nontarget", "B_kfg", "B_order_fail"):
            s[k] = int(o[k].sum())
        for tag in ("rev1", "v41"):
            for k in ("false_reported", "success", "partial", "noconc", "runB", "validB"):
                s[f"{tag}_{k}"] = int(o[f"{tag}_{k}"].sum())
        s["raw_false_campaigns_B"] = int((o["raw_false"] > 0).sum())
        s["raw_false_campaigns_B_given_runB_v41"] = int(((o["raw_false"] > 0) & o["v41_runB"]).sum())
        s["v41_subset_of_rev1"] = bool(np.all(~o["v41_false_reported"] | o["rev1_false_reported"]))
        s["B_kfg_logE_max"] = float(np.max(o["B_kfg_logE"]))
    s["A_kfg_logE_max"] = float(np.max(o["A_kfg_logE"]))
    return s


def merge(a, b):
    if a is None:
        return dict(b)
    out = {}
    for k, v in a.items():
        if k == "T" or isinstance(v, int) and not isinstance(v, bool):
            out[k] = v + b[k]
        elif isinstance(v, bool):
            out[k] = v and b[k]
        elif isinstance(v, float):
            out[k] = max(v, b[k])
        else:
            out[k] = v
    return out
