"""t7_circuit_audit.py -- referee delivery audit (referee/circuit_audit.py), the defence against "wrong key compile".

(a) own exact branch simulator vs R1 dmsim (independent code) on the W4 H-direct / T5 / (4,4) circuits: max |dP|;
(b) every W4 circuit matches its own key (TVD <= 1e-12) and no other key;
(c) synthetic campaign (fresh IDs; circuits = W4 files by sealed key): correct delivery -> ALL_CIRCUITS_MATCH_SEALED_KEYS;
    injected errors -> CIRCUIT_KEY_MISMATCH: (c1) one target compiled for another key, (c2) one b-stage segment taken
    from another key's circuit, (c3) a G<->Q swapped KAT (circuit of k^-1), (c4) the key-free control replaced by a
    target circuit (non-product law); the control-only KF toy passes (product law).
REFEREE-SIDE: rows pairing IDs with keys stay in memory; only aggregates are written.
Output: out/t7_circuit_audit.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I tests/t7_circuit_audit.py
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W10 = os.path.dirname(HERE)
sys.path.insert(0, W10)
import numpy as np  # noqa: E402
import w10lib as W  # noqa: E402

CA = W.load_module(os.path.join(W10, "referee", "circuit_audit.py"), "w10_circuit_audit")
W4Q = os.path.join(W.R6, "w4_eval", "circuits", "qasm3")
W4O = os.path.join(W.R6, "w4_eval", "circuits", "ops")
sys.path.append(os.path.join(os.path.dirname(W.R6), "r1_qasm_audit"))
import dmsim  # noqa: E402  (R1, read-only, cross-check only)

t0 = time.time()
res = {}


def w4text(d):
    return open(os.path.join(W4Q, f"H-direct_T5_m44_d{d}.qasm")).read()


def to_ops(lst):
    out = []
    for o in lst:
        if o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        elif o[0] in ("sx", "x"):
            out.append((o[0], int(o[1])))
        elif o[0] == "measure":
            out.append(("measure", int(o[1]), (o[2][0], int(o[2][1]))))
        elif o[0] == "if":
            out.append(("if", (o[1][0], int(o[1][1])), to_ops(o[2])))
    return out


# ---------------------------------------------------------------- (a) + (b)
import qiskit.qasm3  # noqa: E402
maxdp, tv_own, tv_other_min = 0.0, 0.0, 1.0
for d in range(1, 11):
    P = CA.record_law(qiskit.qasm3.loads(w4text(d)))
    ops = to_ops(json.load(open(os.path.join(W4O, f"H-direct_T5_m44_d{d}.json")))["ops"])
    Prec = np.asarray(dmsim.run_statevector_branches(ops), float).ravel()
    Pd = np.zeros(256)
    for rec in range(256):
        Pd[16 * (rec & 15) + (rec >> 4)] = Prec[rec]
    maxdp = max(maxdp, float(np.abs(P - Pd).max()))
    tv_own = max(tv_own, 0.5 * float(np.abs(P - CA.ideal_law(d)).sum()))
    tv_other_min = min(tv_other_min, min(0.5 * float(np.abs(P - CA.ideal_law(e)).sum()) for e in range(1, 11) if e != d))
res["a_vs_dmsim_max_abs_dP"] = maxdp
res["note_a_stages_key_independent"] = "a-stage segments a1..a3 have identical text in all 10 W4 circuits (depend on G only)"
res["b_tvd_own_key_max"] = tv_own
res["b_tvd_other_keys_min"] = tv_other_min
print("(a)(b)", maxdp, tv_own, tv_other_min, flush=True)


# ---------------------------------------------------------------- (c) fixture audit
def kf_toy_text():
    keep, depth = [], 0
    for ln in w4text(1).split("\n"):
        s = ln.strip()
        qs = re.findall(r"\$(\d+)", s)
        if s.startswith("if") or s == "}" or depth:
            keep.append(ln)
            depth += s.count("{") - s.count("}")
            continue
        if not qs or set(qs) == {"3"}:
            keep.append(ln)
    return "\n".join(keep)


def segments(text):
    """split a qasm text into [header+stage a0 ops, measure+if a0, stage a1 ops, ...] at 'measure' lines."""
    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if ln.strip().startswith("measure")]
    return lines, idx


def mutate_stage(text_d, text_e, stage=4):
    """replace the ops of stage `stage` (0..7; 4 = b0) of circuit d by those of circuit e."""
    L1, i1 = segments(text_d)
    L2, i2 = segments(text_e)

    def seg(L, idx, s):
        start = 0 if s == 0 else idx[s - 1] + 1
        while start < len(L) and (L[start].strip().startswith("if") or L[start].strip() in ("}",) or
                                  L[start].strip().startswith("x ") and L[start - 1].strip().startswith("if")):
            start += 1
        return start, idx[s]
    a1, b1 = seg(L1, i1, stage)
    a2, b2 = seg(L2, i2, stage)
    return "\n".join(L1[:a1] + L2[a2:b2] + L1[b1:])


def mutate_within(text, dst, src):
    """replace the ops of stage dst by the ops of stage src of the SAME circuit (a wrong stage constant)."""
    L, idx = segments(text)

    def span(s):
        start = 0 if s == 0 else idx[s - 1] + 1
        while start < len(L) and (L[start].strip().startswith("if") or L[start].strip() == "}" or
                                  (L[start].strip().startswith("x ") and L[start - 1].strip().startswith("if"))):
            start += 1
        return start, idx[s]
    a, b = span(dst)
    c, d = span(src)
    return "\n".join(L[:a] + L[c:d] + L[b:])


# a-stage segments a1..a3 are identical for all 10 keys (they depend only on G), so "a-stage from another key" is not an
# error; the a-side injection is a wrong stage constant inside one circuit instead.
tmp = tempfile.mkdtemp(prefix="x3_t7_")
try:
    fx = W.build_fixture(os.path.join(tmp, "fx"), W.seed_of("t7"))
    keys = W.RF.load_sealed(fx["sealed"])
    base = {cid: w4text(k) for cid, k in fx["truth"].items()}
    base[fx["kf"]] = kf_toy_text()
    out = {}
    r = CA.referee_circuit_audit(base, keys)
    out["correct_delivery"] = dict(verdict=r["verdict"], n=r["n"], n_alarm=r["n_alarm"],
                                   max_tvd_sealed=max(x.get("tvd_sealed", 0.0) for x in r["rows"].values()),
                                   kf_tvd_product=[x["tvd_product"] for x in r["rows"].values() if x["key"] is None][0])
    tg = sorted(fx["targets"])
    t1 = tg[0]
    d1 = fx["targets"][t1]
    e1 = (d1 % 10) + 1
    inj = {}
    b = dict(base)
    b[t1] = w4text(e1)
    inj["c1_target_compiled_for_other_key"] = b
    b = dict(base)
    b[t1] = mutate_stage(w4text(d1), w4text(e1), stage=4)
    inj["c2_one_b_stage_from_other_key"] = b
    b = dict(base)
    b[tg[1]] = mutate_stage(w4text(fx["targets"][tg[1]]), w4text(fx["targets"][tg[1]]).replace("measure", "measure", 1),
                            stage=1) if False else mutate_within(w4text(fx["targets"][tg[1]]), dst=1, src=2)
    inj["c2b_a1_stage_given_the_a2_constant"] = b
    kat2 = [c for c, k in fx["kats"].items() if k == 2][0]
    b = dict(base)
    b[kat2] = w4text(pow(2, -1, 11))
    inj["c3_kat_GQ_swapped"] = b
    b = dict(base)
    b[fx["kf"]] = w4text(5)
    inj["c4_kf_is_a_target_circuit"] = b
    for name, circ in inj.items():
        r = CA.referee_circuit_audit(circ, keys)
        out[name] = dict(verdict=r["verdict"], n_alarm=r["n_alarm"])
    res["c_fixture_audit"] = out
    print("(c)", json.dumps(out), flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

res["all_ok"] = bool(res["a_vs_dmsim_max_abs_dP"] <= 1e-12 and res["b_tvd_own_key_max"] <= 1e-12 and
                     res["b_tvd_other_keys_min"] > 0.1 and
                     res["c_fixture_audit"]["correct_delivery"]["verdict"] == "ALL_CIRCUITS_MATCH_SEALED_KEYS" and
                     all(v["verdict"] == "CIRCUIT_KEY_MISMATCH" and v["n_alarm"] == 1
                         for k, v in res["c_fixture_audit"].items() if k != "correct_delivery"))
res["sec"] = round(time.time() - t0, 1)
W.dumpj(res, os.path.join(W10, "out", "t7_circuit_audit.json"))
print("ALL_OK", res["all_ok"], "sec", res["sec"])
