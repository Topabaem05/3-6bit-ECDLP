"""build_calib.py -- circuits, estimators and PROVISIONAL "do not start" thresholds of the v4.1 CALIBRATION PRE-JOB
(decision H-D6 item 3; kf_gap/RECOMMENDATION.md section 3.2-3.3; kf_gap/physics/RESULTS.md section 6.2).

The pre-job runs OUTSIDE the campaign (like probe P1): same day, same backend, same T5 placement, before Job A.
Its results can only lead to "do not start" (never to a higher cap, never to a second attempt).  It holds no key.

Circuits (OpenQASM 3, physical qubits $2,$3,$4,$16,$23, control $3, registers ca[4] cb[4]; 2,048 shots each):
  KF0     key-free control WITHOUT the b0 kick (w8_hdirect/kf_build.build_kf(0, 0)): ideal law = point mass at (0,0).
          Measures the a->b carry c_ab = P(cb0 = 1 | ca3 = 1) that the delivered KF cannot see, and CZ-induced
          control leakage ("sticky 1s": u in {8,12,14,15} with v = 15).
  CALZ    CAL cycle with pattern 00000000: base error after a correct bit b = P(err_{i+1} | no err_i) ~ e01 + q0
          (non-QND), carry c = P(err_{i+1} | err_i).
  CALT    pattern 10101010: measurement leakage (three consecutive 1s ending at a 0 position).
  CALZXT  CALZ with the three register neighbours of the control ($2, $4, $16) prepared in |1>: readout crosstalk
          kappa = error-rate difference to CALZ (REPORT ONLY; no stop rule in H-D6).

Usage:  python -I -B build_calib.py            (writes the four .qasm files and calib_manifest.json next to this file)
Reads (never writes): w8_hdirect/kf_build.py, compile_hdirect.py, w8lib.py (KF0 builder + emitter; the emitter is
first checked to reproduce the DELIVERED KF file byte for byte), w10_tools/referee/circuit_audit.py (pinned; ideal
laws), kf_gap/physics/physlib.py (+ its read-only imports; boundary values of the estimators).  sha256 of every
read file is recorded in calib_manifest.json.  No ID -> key pairing is written (these circuits have no key).
"""
import hashlib
import importlib.util
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def _find_r6(start):
    p = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(p, "w11_campaign_v4", "campaign_v4.json")) and \
                os.path.isdir(os.path.join(p, "w10_tools")):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError("research/r6_m4_redesign not found")
        p = q


R6 = _find_r6(HERE)
W8 = os.path.join(R6, "w8_hdirect")
CAMPAIGN = os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")
SHOTS = 2048
PATTERNS = {"KF0": "00000000", "CALZ": "00000000", "CALT": "10101010", "CALZXT": "00000000"}
NEIGHBOURS_PHYS = (2, 4, 16)          # T5 register neighbours of the control $3 (locals 0, 2, 3)


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def sha_t(t):
    return hashlib.sha256(t.encode()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def cal_text(name, pattern, prep_neighbours=False):
    """Same cycle and text layout as CALA..CALD: x if p_i = 1; measure $3 -> bit i; if (bit) x $3 (reset)."""
    regs = [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    b = [int(c) for c in pattern]
    cell = 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))
    lines = ["OPENQASM 3.0;", 'include "stdgates.inc";',
             f"// R6 campaign v4.1 CALIBRATION PRE-JOB circuit {name}: control qubit $3"
             + (" + register neighbours $2,$4,$16 prepared in |1>" if prep_neighbours else "") + ".",
             f"// cycle i: x if p_i = 1; measure -> record bit i; if (bit) x (reset).  p = {pattern} (ca[0..3], cb[0..3]); "
             f"expected noiseless cell x = 16u+v = {cell}.",
             "bit[4] ca;", "bit[4] cb;"]
    if prep_neighbours:
        lines += [f"x ${q};" for q in NEIGHBOURS_PHYS]
    for (r, i), c in zip(regs, pattern):
        if c == "1":
            lines.append("x $3;")
        lines += [f"measure $3 -> {r}[{i}];", f"if ({r}[{i}] == true) {{", "  x $3;", "}"]
    return "\n".join(lines) + "\n", cell


def kf0_text():
    """KF0 from the W8 builder; the emitter is first required to reproduce the delivered KF file exactly."""
    sys.path.insert(0, W8)
    C = load(os.path.join(W8, "compile_hdirect.py"), "compile_hdirect")
    sys.modules["compile_hdirect"] = C
    sys.modules["w8lib"] = load(os.path.join(W8, "w8lib.py"), "w8lib")
    K = load(os.path.join(W8, "kf_build.py"), "kf_build_calib")
    man = json.load(open(os.path.join(W8, "qasm", "manifest.json")))
    kf = [c for c in man["circuits"] if c["role"] == "kf"]
    assert len(kf) == 1
    kf_txt = open(os.path.join(W8, kf[0]["file"])).read()
    assert sha_t(kf_txt) == kf[0]["sha256"]
    ops_kf, _ = K.build_kf()
    rebuilt = C.emit_qasm3(ops_kf, C.HEADER + ["file id: " + kf[0]["id"]])
    emitter_reproduces_kf = rebuilt == kf_txt
    ops0, blocks0 = K.build_kf(0.0, 0.0)
    chk = K.verify_kf_blocks(blocks0, 0.0, 0.0)
    hdr = ["R6 campaign v4.1 CALIBRATION PRE-JOB circuit KF0: key-free control of W8 WITHOUT the b0 kick "
           "(kf_build.build_kf(0, 0)); ideal law = point mass at (0,0)",
           "physical qubits $2,$3,$4,$16,$23 (control $3); native gates rz sx x cz"]
    txt = C.emit_qasm3(ops0, hdr)
    # KF0 differs from KF only by the virtual kick rz on the control (same CZ / x / measure skeleton)
    strip = lambda t: [ln for ln in t.splitlines() if not ln.startswith("//") and not ln.lstrip().startswith("rz(")]  # noqa: E731
    same_skeleton = strip(txt) == strip(kf_txt)
    info = dict(emitter_reproduces_delivered_kf=emitter_reproduces_kf, blocks_identity_ok=all(r["ok"] for r in chk),
                same_non_rz_skeleton_as_delivered_kf=same_skeleton, cz=sum(1 for ln in txt.splitlines()
                                                                           if ln.lstrip().startswith("cz ")))
    return txt, info


def boundary_values():
    """Estimator values of the pre-job circuits at the H-D6 boundaries (and at the base point) under the assumed noise
    model K-median, computed with kf_gap/physics/physlib.py (read-only)."""
    pdir = os.path.join(R6, "kf_gap", "physics")
    sys.path.insert(0, pdir)
    import physlib as P                     # noqa: E402  (read-only; -B: no bytecode written into kf_gap/)
    import p4_calibration as p4             # noqa: E402
    E = P.PhysExtra
    INF = math.inf
    mech = {
        "base": E(),
        "nonQND_1pct_2pct": E(q0=0.01, q1=0.02),
        "leak_cz_1e-3_default": E(pL_cz=1e-3),
        "leak_cz_1e-3_worst": E(pL_cz=1e-3, p21=1.0, T_L=INF),
        "leak_meas_1e-3_default": E(pL_meas=1e-3),
        "leak_meas_1e-3_worst": E(pL_meas=1e-3, p21=1.0, T_L=INF),
    }
    out = {}
    kf0 = P.kf_ops("KF0")
    for m, ex in mech.items():
        z = p4.cal_estimators(p4.law_to_p256(P.law(p4.cal_ops("00000000"), "K-median", ex)), "00000000")
        t = p4.cal_estimators(p4.law_to_p256(P.law(p4.cal_ops("10101010"), "K-median", ex)), "10101010")
        k = p4.kf_estimators(P.law(kf0, "K-median", ex))
        out[m] = dict(CALZ_base_next=z["base_next"], CALZ_carry=z["carry"], CALZ_err=z["err_rate_mean"],
                      CALT_sticky=t["sticky"], CALT_sticky_cond_mass=t["sticky_cond_mass"], KF0_c_ab=k["c_ab"],
                      KF0_sticky=k["sticky_kf"], KF0_P_ca3=k["P_ca3"])
    files = {os.path.relpath(os.path.join(pdir, f), R6): sha(os.path.join(pdir, f)) for f in ("physlib.py", "p4_calibration.py")}
    return out, files


def main():
    import qiskit.qasm3 as Q3
    camp = json.load(open(CAMPAIGN))
    au_rel = "w10_tools/referee/circuit_audit.py"
    au_path = os.path.join(R6, au_rel)
    assert sha(au_path) == camp["pins"][au_rel]
    AU = load(au_path, "circuit_audit_pinned")
    texts, info = {}, {}
    texts["KF0"], info["KF0"] = kf0_text()
    for nm, prep in (("CALZ", False), ("CALT", False), ("CALZXT", True)):
        texts[nm], _ = cal_text(nm, PATTERNS[nm], prep)
    rows = []
    for nm in ("KF0", "CALZ", "CALT", "CALZXT"):
        t = texts[nm]
        b = [int(c) for c in PATTERNS[nm]]
        cell = 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))
        law = AU.record_law(Q3.loads(t))
        p = os.path.join(HERE, f"{nm}.qasm")
        with open(p, "w") as fh:
            fh.write(t)
        rows.append(dict(id=nm, file=f"{nm}.qasm", sha256=sha_t(t), pattern=PATTERNS[nm], pattern_cell=cell,
                         shots=SHOTS, kind="KF" if nm == "KF0" else "CAL",
                         ideal_p_pattern=float(law[cell]), ideal_point_mass_ok=bool(abs(law[cell] - 1) <= 1e-9),
                         cz=sum(1 for ln in t.splitlines() if ln.lstrip().startswith("cz ")),
                         **{k: v for k, v in info.get(nm, {}).items() if k != "cz"}))
    bv, phys_files = boundary_values()
    b = bv["base"]
    thresholds = {
        "L1_leak_cz_KF0_sticky": dict(statistic="KF0 sticky = P(u in {8,12,14,15}, v = 15)", stop_if_ge=bv["leak_cz_1e-3_default"]["KF0_sticky"],
                                      base=b["KF0_sticky"], boundary="CZ leakage pL_cz = 1e-3 (default leakage model)",
                                      boundary_worst_model=bv["leak_cz_1e-3_worst"]["KF0_sticky"]),
        "L2_leak_cz_KF0_c_ab": dict(statistic="KF0 c_ab = P(cb0 = 1 | ca3 = 1)", stop_if_ge=bv["leak_cz_1e-3_default"]["KF0_c_ab"],
                                    base=b["KF0_c_ab"], boundary="CZ leakage pL_cz = 1e-3 (default leakage model)",
                                    boundary_worst_model=bv["leak_cz_1e-3_worst"]["KF0_c_ab"], min_events=50,
                                    min_events_note="not applicable below 50 shots with ca3 = 1 (model: ~240)"),
        "L3_leak_meas_CALT_sticky": dict(statistic="CALT sticky = P(b_i = b_i+1 = b_i+2 = 1 | p_i+2 = 0)",
                                         stop_if_ge=bv["leak_meas_1e-3_default"]["CALT_sticky"], base=b["CALT_sticky"],
                                         boundary="measurement leakage pL_meas = 1e-3 (default leakage model)",
                                         boundary_worst_model=bv["leak_meas_1e-3_worst"]["CALT_sticky"]),
        "Q1_nonQND_CALZ_base_next": dict(statistic="CALZ base = P(err_i+1 | no err_i), pooled i = 0..6",
                                         stop_if_ge=bv["nonQND_1pct_2pct"]["CALZ_base_next"], base=b["CALZ_base_next"],
                                         boundary="non-QND q0 = 1 %, q1 = 2 % at every boundary"),
    }
    man = dict(format="r6-v41-calib-prejob-manifest/1",
               status=("PROVISIONAL reference set of the w13 PART fixes.  The v4.1 registration must pin these circuits "
                       "(or its own) and FIX the thresholds before any target data.  Thresholds only ever lead to "
                       "'do not start'."),
               decision="MILESTONE_H H-D6 item 3", shots_per_pub=SHOTS, cap_s=30,
               cap_note="R5 model: base per-job 4.2 s, pessimistic per-PUB 24.5 s (4 PUBs x 2,048 shots); cap 30 s",
               circuits=rows, thresholds=thresholds, boundary_values_K_median=bv,
               report_only=dict(kappa="CALZXT - CALZ error rate (kappa = 3e-3: +0.0163, 1e-2: +0.053; physics 6.2)",
                                CALZ_carry="carry c (base 0.538; non-QND lowers it)"),
               threshold_rule=("stop if the point estimate >= the model value of the statistic at the H-D6 boundary "
                               "(leakage 1e-3; non-QND 1 %/2 %); at 2,048 shots the base point lies >= 4 standard "
                               "errors below every threshold under the model.  Hardware baselines can differ from the "
                               "model (readout asymmetry etc.); a stop is always safe (no data, no conclusion)."),
               generator=dict(file="guide/calib/build_calib.py", sha256=sha(os.path.abspath(__file__))),
               read_only_inputs={**{f"w8_hdirect/{f}": sha(os.path.join(W8, f)) for f in
                                    ("kf_build.py", "compile_hdirect.py", "w8lib.py", "qasm/manifest.json")},
                                 au_rel: sha(au_path), **phys_files})
    with open(os.path.join(HERE, "calib_manifest.json"), "w") as fh:
        json.dump(man, fh, indent=1)
    print(json.dumps(dict(circuits={r["id"]: dict(ok=r["ideal_point_mass_ok"], cz=r["cz"]) for r in rows},
                          kf0=info["KF0"], thresholds={k: round(v["stop_if_ge"], 5) for k, v in thresholds.items()},
                          base={k: round(v["base"], 5) for k, v in thresholds.items()}), indent=1))
    ok = all(r["ideal_point_mass_ok"] for r in rows) and all(info["KF0"].values())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
