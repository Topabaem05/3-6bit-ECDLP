"""sim42.py -- w14 / PART rule: campaign v4.2 rule (a) + (b) on top of the v4.1 end-to-end simulator (simulation only).

Upstream code is used READ-ONLY, in place, with bytecode writing disabled and sha256 checked before import:
  w13_campaign_v4_1/protocol/v41sim.py, v41lib.py, kfg_v41.py (v4.1 vectorised simulator; v41lib itself checks the
  w11 / w10 / w8 files it loads), w13_campaign_v4_1/campaign_v4_1.json (the frozen v4.1 registration, sha256 ef50bd3b...).
Nothing upstream is modified; r0_snapshot.py compares all upstream files at the start and at the end.

How the target claims are obtained: v41sim.run_batch is run unchanged; a wrapper around v41sim.simulate_job (in this
process only) keeps the per-PUB results of the Job B draw that the v4.1 protocol uses, and the certified key of every
target is read from it.  The certification matrix is held IN MEMORY in KEY order (column j = the target whose sealed
key is j + 1, i.e. the simulated sealed map is the identity in this indexing); no file ID is returned or written.
The v4.1 per-trial counts (n_ok, n_false) are re-derived from the matrix and must equal v41sim's (assert).

Rule (a) and the p-value of rule (b) are applied with the vectorised functions below, whose identity with the pinned
module rule_v42_extras.py is tested in r1_selftest.py.
"""
from __future__ import annotations

import hashlib
import math
import os
import sys
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W14 = os.path.dirname(HERE)
R6 = os.path.dirname(W14)
W13P = os.path.join(R6, "w13_campaign_v4_1", "protocol")
REG41 = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
REG41_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
OUT = os.path.join(HERE, "out")
UPSTREAM_PINS = {
    "w13_campaign_v4_1/protocol/v41sim.py": "71a2ee78beafd83579302a0f66387549c7b83bbb9b27aadacfd6d0e924a03cae",
    "w13_campaign_v4_1/protocol/v41lib.py": "0325c885004f34ca6bbb210e02b065c2f6def2c5dd918a8e20bd5979c6624c64",
    "w13_campaign_v4_1/protocol/kfg_v41.py": "e4ecfae1323be93f14a5a6fd6ff7c09e3f59ed3bb15d6ede5c091351c2dd14f4",
    "w13_campaign_v4_1/campaign_v4_1.json": REG41_SHA,
    "w11_campaign_v4/campaign_v4.json": "6763d569c79bbfc72678d102eec6465304a1d7f13d51843f3609706c6b241d1a",
    "w13_campaign_v4_1/protocol/out/p3_oc.json": "cc7ed841d804f25c462a3b88473d14c4f487ae433ffee94cf54f45deee492965",
    "w13_campaign_v4_1/protocol/out/p4_stress.json": "a2a71581373862f70da2341319eab8379d9a394b98a6ae3adc593fdc87aefbe3",
}


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check_upstream():
    bad = [rel for rel, s in UPSTREAM_PINS.items() if sha256_file(os.path.join(R6, rel)) != s]
    if bad:
        raise RuntimeError(f"upstream file changed: {bad}")
    return True


check_upstream()
for _p in (HERE, W13P):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402  (checks w11 / w10 / w8 pins itself)
import v41sim as S  # noqa: E402
import rule_v42_extras as R  # noqa: E402

KEYS = np.arange(1, 11)
NFACT = math.factorial(10)


# ============================================================================================ registration v4.1
def load_v41():
    if sha256_file(REG41) != REG41_SHA:
        raise RuntimeError("campaign_v4_1.json sha256 mismatch")
    c = V.loadj(REG41)
    for rel, s in c["pins"].items():
        if sha256_file(os.path.join(R6, rel)) != s:
            raise RuntimeError(f"v4.1 pinned file changed: {rel}")
    c4, _ = V.WS.load_campaign()
    for k in ("jobs", "order_guard", "calibration"):
        if c4[k] != c[k]:
            raise RuntimeError(f"v4.1 block {k} differs from rev 1 (simulator assumption)")
    return c


# ============================================================================================ capture of Job B results
_CAP = {}
_ORIG_SIM = S.simulate_job


def _capturing_simulate_job(c, job, src, T, rng, rs, slots=None, noisy_slots=None, keep=None):
    res = _ORIG_SIM(c, job, src, T, rng, rs, slots=slots, noisy_slots=noisy_slots, keep=keep)
    # the Job B draw used by the v4.1 protocol: slot-independent noise -> the single draw ('both');
    # slot-dependent noise -> the draw with the random order (slots given)
    if job["name"] == "B" and (noisy_slots is None or slots is not None):
        _CAP["B"] = res
    return res


S.simulate_job = _capturing_simulate_job           # this process only; the file v41sim.py is not touched


def run_batch_cert(c, src, T, tag, rs, truth, counterfactual_B=False):
    """v41sim.run_batch + the target certification matrix of the v4.1 Job B data.
    Returns (b, C, ran): b = v41sim output, C (T, 10) int certified key (0 = none) in KEY order, ran (T,) bool."""
    _CAP.clear()
    b = S.run_batch(c, src, T, tag, rs, counterfactual_B=counterfactual_B)
    for k in ("cellsA", "cellsB", "resA"):
        b.pop(k, None)
    o = b["per"]["v41"]
    ran = o["ran"].copy()
    idx = np.where(ran)[0]
    C = np.zeros((T, 10), dtype=np.int64)
    if len(idx):
        resB = _CAP["B"]
        JB = next(j for j in c["jobs"] if j["name"] == "B")
        seen = set()
        for p in JB["pubs"]:
            if p["role"] != "target":
                continue
            d = truth.key(p["id"])
            seen.add(d)
            C[idx, d - 1] = resB[p["id"]]["cert_key"]
        if seen != set(range(1, 11)):
            raise RuntimeError("target keys are not 1..10")
        n_ok = (C[idx] == KEYS[None, :]).sum(1)
        n_fl = ((C[idx] != 0) & (C[idx] != KEYS[None, :])).sum(1)
        if not (np.array_equal(n_ok, o["n_ok"][idx]) and np.array_equal(n_fl, o["n_false"][idx])):
            raise RuntimeError("certification matrix disagrees with v41sim n_ok / n_false")
    _CAP.clear()
    return b, C, ran


# ============================================================================================ rule (a), (b) vectorised
def dup_block_arr(C):
    """Rule (a) on rows of C (T, n), entries 0 (not certified) or a key 1..10."""
    C = np.asarray(C, dtype=np.int64)
    T, n = C.shape
    cnt = np.zeros((T, 11), dtype=np.int64)
    np.add.at(cnt, (np.repeat(np.arange(T), n), C.ravel()), 1)
    m = np.take_along_axis(cnt, C, axis=1)
    out = C.copy()
    out[(C != 0) & (m >= 2)] = 0
    return out


_PCACHE = {}


def _p_of(sig, M):
    k = (sig, M)
    if k not in _PCACHE:
        # canonical certification with the given multiplicities (labelling does not matter, see r1_selftest)
        cert, row = {}, 0
        for key, m in enumerate(sig, start=1):
            for _ in range(m):
                cert[f"T{row:02d}"] = key
                row += 1
        while row < 10:
            cert[f"T{row:02d}"] = 0
            row += 1
        N = R.null_counts(cert)
        _PCACHE[k] = Fraction(sum(N[M:]), NFACT)
    return _PCACHE[k]


def pvalues_arr(C, truth_keys=KEYS):
    """p-value of rule (b) for every row of C (sealed key of column j = truth_keys[j]); returns (p float array,
    M array, list of Fractions)."""
    C = np.asarray(C, dtype=np.int64)
    M = (C == np.asarray(truth_keys)[None, :]).sum(1)
    ps, fr = np.empty(len(C)), []
    for t in range(len(C)):
        row = C[t]
        cnt = np.bincount(row[row != 0], minlength=11)[1:]
        sig = tuple(sorted((int(x) for x in cnt if x), reverse=True))
        f = _p_of(sig, int(M[t]))
        fr.append(f)
        ps[t] = float(f)
    return ps, M, fr


def counts(C, truth_keys=KEYS):
    C = np.asarray(C)
    tk = np.asarray(truth_keys)[None, :]
    return (C == tk).sum(1), ((C != 0) & (C != tk)).sum(1)


def outcome_arr(rep, n_ok, n_fl, n=10):
    oc = np.full(len(rep), "no-conclusion", dtype=object)
    oc[rep & (n_fl > 0)] = "failure-false-certification"
    oc[rep & (n_fl == 0) & (n_ok == n)] = "success"
    oc[rep & (n_fl == 0) & (n_ok > 0) & (n_ok < n)] = "partial"
    return oc


def wilson(k, n):
    return V.wilson(k, n)


# ============================================================================================ special law sources
class LawSourceTargetsAs(V.LawSource):
    """Every TARGET PUB has the (honest) law of one fixed circuit: key k0 ('key', k0) or the KF circuit ('kf', None).
    The target data then do not depend on the sealed assignment (exact H0 family).  Other roles honest."""

    def __init__(self, setting, kind, k0, truth, c):
        super().__init__(setting, None, truth)
        self.kind, self.k0 = kind, k0
        JB = next(j for j in c["jobs"] if j["name"] == "B")
        self._by_key = {truth.key(p["id"]): p["id"] for p in JB["pubs"] if p["role"] == "target"}
        self._kf = next(p["id"] for p in JB["pubs"] if p["role"] == "kf")

    def law(self, cid, role, job, noisy=None):
        if role != "target":
            return super().law(cid, role, job, noisy=False)
        if self.kind == "key":
            return V.norm(self.base.get(self._by_key[self.k0], "target", self.setting))
        return V.norm(self.base.get(self._kf, "kf", self.setting))


class LawSourceWrongKey(V.LawSource):
    """Target with sealed key d has the honest law of key (d % 10) + 1 (V-eval4 H5 'wrong-key law'); others honest.
    This law DOES depend on the sealed assignment (a cyclic relabelling)."""

    def __init__(self, setting, truth, c):
        super().__init__(setting, None, truth)
        JB = next(j for j in c["jobs"] if j["name"] == "B")
        self._by_key = {truth.key(p["id"]): p["id"] for p in JB["pubs"] if p["role"] == "target"}

    def law(self, cid, role, job, noisy=None):
        if role != "target":
            return super().law(cid, role, job, noisy=False)
        d = self.truth.key(cid)
        return V.norm(self.base.get(self._by_key[d % 10 + 1], "target", self.setting))


_VNEG = 16 * (np.arange(256) >> 4) + ((-(np.arange(256) & 15)) % 16)


class LawSourceC2(V.LawSource):
    """kf_gap/check C2 ('vneg_circuits_noKAT'): v <- -v (mod 16) with prob eps on every circuit whose key is not 2 or
    3 (targets 1, 4..10); KAT circuits (keys 2, 3), KF and canaries untouched.  Circuit-dependent (constructed)."""

    def __init__(self, setting, eps, truth, roles=("target", "kat")):
        super().__init__(setting, dict(family="vneg_noKAT", eps=eps), truth)
        self.eps, self.roles = float(eps), roles

    def noisy(self, cid, role, job):
        return role in self.roles and self.truth.key(cid) not in (2, 3)

    def law(self, cid, role, job, noisy=None):
        P = V.norm(self.base.get(cid, role, self.setting))
        if self.noisy(cid, role, job):
            P = V.norm((1 - self.eps) * P + self.eps * P[_VNEG])
        return P
