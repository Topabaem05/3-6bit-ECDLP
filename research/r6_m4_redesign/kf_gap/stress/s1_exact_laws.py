"""s1_exact_laws.py -- exact laws of the branch-simulated key-free dependence families (kf_gap / stress, part 1).

SIMULATION ONLY.  R1 dmsim.BranchDM (additive SPEC section 6 model, the model of w8_hdirect/out/laws_dmsim.npz) is
SUBCLASSED here (dmsim.py itself is not modified) with two extra hardware-fault mechanisms:

  N3  reset failure: every conditional reset 'if (bit) x(control)' (the X that returns the recycled control to |0>
      after a 1 is recorded) is skipped with probability eps, independently per reset (classical, unrecorded coin, so
      the branch density matrix becomes (1 - eps) * reset + eps * idle).  The control then starts the next stage from
      |1> (if the true outcome was 1).  Variants: n3_all (all 8 resets), n3_cross (only the reset after ca[3], the one
      that carries into the first b-stage; this is the only cross-register path of the template).
  N2f carry-over with feed-forward: the RECORDED bit of measurement i (i = 1..7, measurement order ca0..ca3, cb0..cb3)
      equals the previous recorded bit with probability eps (discriminator memory); otherwise it is the usual noisy
      record.  The state collapses to the TRUE outcome; conditional resets and phase corrections act on the recorded
      bit (as in dmsim's readout model), so the carried bit also mis-steers the feed-forward.  Variants: n2f_all (all
      7 links), n2f_cross (only ca[3] -> cb[0]).

Circuits (all key-indexed, no file IDs):
  targets / KATs  -- compile_hdirect.compile_public(7, 2, 6, G, Q = [d]G) for d = 1..10 (coordinates only; the KAT circuit
                     of key k has the same ops as the target of key k, w8_hdirect RESULTS section 6).
  KF              -- kf_build.build_kf() (delivered KF: a-stages identity, b-stages fixed kick 1/32).
  CALA..CALD      -- the w11 s0 cal_ops construction (x if p_i = 1; measure; if (bit) x).
Validation: at eps = 0 every law must equal the frozen v4 law of the same key / role (w8 laws_dmsim via w11lib.key_laws,
CALC/CALD via w11 cal_laws_x4.npz); max |diff| is reported per family.
Outputs: out/exact_laws_<family>.npz with arrays 'd<key>|<setting>|<eps>', 'KF|<setting>|<eps>', 'CALA|...';
         out/s1_exact_laws.json (validation, timing).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B s1_exact_laws.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import stresslib as S  # noqa: E402

FAMILIES = ["n3_all", "n3_cross", "n2f_all", "n2f_cross"]
SETTINGS = ["K-median", "K-layered", "K-median-x1.5", "K-good"]
EPS = sorted(set(S.EPS_GRID + [0.0, 0.0025, 0.03, 0.04, 0.075, 0.15, 0.25, 0.3, 0.4, 0.5]))
CAL_PATTERNS = {"CALA": "01001101", "CALB": "10110010", "CALC": "00011011", "CALD": "00100111"}
_C = {}


def _imports():
    if not _C:
        if S.R1 not in sys.path:
            sys.path.insert(0, S.R1)
        import compile_hdirect as C
        import dmsim
        import kf_build as K
        import w8lib as L8
        _C.update(C=C, dmsim=dmsim, K=K, L8=L8)
    return _C


def make_dm_class():
    m = _imports()
    dmsim, L1 = m["dmsim"], m["dmsim"].L

    class StressDM(dmsim.BranchDM):
        def __init__(self, noise, family, eps):
            super().__init__(noise)
            self.family, self.eps = family, float(eps)
            self.last_bit = None

        # ---------------------------------------------------------------- N2f: carry-over (discriminator memory)
        def measure(self, q, b):
            carry = self.family.startswith("n2f") and self.last_bit is not None and self.eps > 0 and (
                self.family == "n2f_all" or (self.last_bit == 3 and b == 4))
            if not carry:
                super().measure(q, b)
                self.last_bit = b
                return
            prev = ((self.rec >> self.last_bit) & 1).astype(bool)          # previous RECORDED bit per branch
            self.flush(q)
            t0 = self.time[q]
            ar, ac = self._ax(q)
            sl0 = [slice(None)] * 11
            sl1 = [slice(None)] * 11
            sl0[ar] = sl0[ac] = 0
            sl1[ar] = sl1[ac] = 1
            R0 = np.zeros_like(self.R)
            R1 = np.zeros_like(self.R)
            R0[tuple(sl0)] = self.R[tuple(sl0)]
            R1[tuple(sl1)] = self.R[tuple(sl1)]
            e, c = self.nz.e_ro, self.eps
            shp = (-1,) + (1,) * 10
            p0 = (~prev).astype(float).reshape(shp)
            p1 = prev.astype(float).reshape(shp)
            rec0 = (1 - c) * ((1 - e) * R0 + e * R1) + c * p0 * (R0 + R1)
            rec1 = (1 - c) * (e * R0 + (1 - e) * R1) + c * p1 * (R0 + R1)
            self.R = np.concatenate([rec0, rec1], axis=0)
            self.rec = np.concatenate([self.rec, self.rec | (1 << b)])
            self.time[q] = t0 + self.nz.t_meas
            self.bit_time[b] = self.time[q]
            self.last_bit = b

        # ---------------------------------------------------------------- N3: reset failure
        def cond(self, b, body):
            is_reset = len(body) == 1 and body[0][0] == "x"
            fail = self.family.startswith("n3") and is_reset and self.eps > 0 and (
                self.family == "n3_all" or b == 3)
            if not fail:
                return super().cond(b, body)
            q = body[0][1]
            self.flush(q)
            bt = self.bit_time[b]
            fresh = abs(bt - self.time[q]) < 1e-15
            t0 = max(self.time[q], bt + self.nz.t_ff) if fresh else self.time[q] + self.nz.t_if_old
            self.idle_to(q, t0)
            self.flush(q)
            S_body = dmsim.ID1
            dur = 0.0
            for op in body:
                Sg = dmsim.unitary_sop_1q(L1.op_matrix_1q(op))
                if op[0] != "rz":
                    Sg = dmsim.compose1(self.RL1, dmsim.compose1(self.D1, Sg))
                    dur += self.nz.t1q
                S_body = dmsim.compose1(Sg, S_body)
            S_idle = self.relax(dur)
            m_ = ((self.rec >> b) & 1) == 1
            if m_.any():
                A = self._apply1(self.R[m_], S_body, q)
                Bq = self._apply1(self.R[m_], S_idle, q) if dur > 0 else self.R[m_]
                self.R[m_] = (1 - self.eps) * A + self.eps * Bq
            if (~m_).any() and dur > 0:
                self.R[~m_] = self._apply1(self.R[~m_], S_idle, q)
            self.time[q] = t0 + dur

    return StressDM


def cal_ops(pattern, control=1):
    ops = []
    for i, ch in enumerate(pattern):
        reg, idx = ("ca", i) if i < 4 else ("cb", i - 4)
        if ch == "1":
            ops.append(("x", control))
        ops.append(("measure", control, (reg, idx)))
        ops.append(("if", (reg, idx), [("x", control)]))
    return ops


_OPS = {}


def circuits():
    if not _OPS:
        m = _imports()
        C, K, L8 = m["C"], m["K"], m["L8"]
        for d in S.KEYS:
            _OPS[f"d{d}"] = C.compile_public(7, 2, 6, (1, 3), L8.v_mul(d, L8.G))["ops"]
        _OPS["KF"] = K.build_kf()[0]
        for n, p in CAL_PATTERNS.items():
            _OPS[n] = cal_ops(p)
    return _OPS


def job(args):
    fam, setting, eps = args
    m = _imports()
    cls = make_dm_class()
    noise = m["L8"].dm_noise(setting)
    out = {}
    for name, ops in circuits().items():
        sim = cls(noise, fam, eps).run_ops(ops)
        P = m["dmsim"].record_to_uv(sim.probs256())          # 16x16 [u, v]
        out[f"{name}|{setting}|{S.eps_tag(eps)}"] = np.asarray(P, float).ravel()
    return fam, out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    t0 = time.time()
    jobs = [(f, s, e) for f in FAMILIES for s in SETTINGS for e in EPS]
    with Pool(nw) as pool:
        res = pool.map(job, jobs, chunksize=2)
    by = {f: {} for f in FAMILIES}
    for f, d in res:
        by[f].update(d)
    # validation at eps = 0 against the frozen v4 laws (key / role indexed)
    val = {}
    for f in FAMILIES:
        mx = 0.0
        for s in SETTINGS:
            b = S.base_laws(s)
            for d in S.KEYS:
                mx = max(mx, float(np.abs(by[f][f"d{d}|{s}|{S.eps_tag(0.0)}"] - b["target"][d]).max()))
            for k in S.KAT_KEYS:
                mx = max(mx, float(np.abs(by[f][f"d{k}|{s}|{S.eps_tag(0.0)}"] - b["kat"][k]).max()))
            mx = max(mx, float(np.abs(by[f][f"KF|{s}|{S.eps_tag(0.0)}"] - b["kf"]).max()))
            for n in CAL_PATTERNS:
                mx = max(mx, float(np.abs(by[f][f"{n}|{s}|{S.eps_tag(0.0)}"] - b["cal"][n]).max()))
        val[f] = mx
        tot = max(abs(float(v.sum()) - 1.0) for v in by[f].values())
        neg = min(float(v.min()) for v in by[f].values())
        val[f + "_sum_dev"] = tot
        val[f + "_min_entry"] = neg
        np.savez_compressed(os.path.join(S.OUT, f"exact_laws_{f}.npz"), **by[f])
    # linearity check for the single-mechanism variants (law must be affine in eps)
    lin = {}
    for f in ("n3_cross", "n2f_cross"):
        mx = 0.0
        for s in SETTINGS:
            P0, P1 = by[f][f"d1|{s}|{S.eps_tag(0.0)}"], by[f][f"d1|{s}|{S.eps_tag(0.5)}"]
            for e in EPS:
                mx = max(mx, float(np.abs(by[f][f"d1|{s}|{S.eps_tag(e)}"] - (P0 + 2 * e * (P1 - P0))).max()))
        lin[f] = mx
    res = dict(families=FAMILIES, settings=SETTINGS, eps=EPS, circuits=sorted(circuits()),
               validation_eps0_max_abs_diff_vs_frozen_v4_laws=val, affine_in_eps_check_max_abs=lin,
               note="laws indexed by key (d1..d10; the KAT circuit of key k = target circuit of key k), KF, CALA..CALD; "
                    "no file IDs", sec=round(time.time() - t0, 1))
    S.dumpj(res, os.path.join(S.OUT, "s1_exact_laws.json"))
    print(res["validation_eps0_max_abs_diff_vs_frozen_v4_laws"], res["affine_in_eps_check_max_abs"], "sec", res["sec"])


if __name__ == "__main__":
    main()
