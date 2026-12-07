"""s1_compile_deliver.py -- H1 delivery: coordinate-only compile of the 10 targets + 2 KATs, equality with the verified
W4 / W5 H-direct ops, key-free control KF, blind delivery with NEW random opaque IDs, sealed map, leak scan.

Referee-side harness (this script): forms the public inputs Q = [d]G (d = 1..10) and the KAT inputs [k]G (k = 2, 3)
with its own EC arithmetic (w8lib.v_mul) and passes ONLY coordinates to compile_hdirect.compile_public.
Outputs (delivered / operator side; no key information):
  qasm/<ID>.qasm          OpenQASM 3 (qiskit.qasm3.loads), header = generic text + 'file id: <ID>' (makes every file
                          hash unique, so equal-ops files -- a KAT and the target of the same key -- are not linked by
                          their sha256 in any registration file)
  ops/<ID>.json           ops only
  qasm/manifest.json      operator manifest: ID, role, file, sha256 (no CZ, no key, no Q)
  analyst_view.json       IDs needed by the analyst: target IDs, KAT IDs (no per-ID key), KF ID, CAL IDs
Sealed (referee only): referee_sealed/sealed_manifest.json  (ID -> role, key, Q, placement, CZ, stage tables, ...)
Key-free reports: out/s1_deliver.json (aggregates only; per-key rows in KEY order, without IDs).
Re-running reuses the sealed ID list (files do not change).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_compile_deliver.py
"""
import glob
import json
import math
import os
import re
import secrets
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compile_hdirect as C  # noqa: E402
import kf_build as K  # noqa: E402
import w8lib as L  # noqa: E402

SEALED = os.path.join(HERE, "referee_sealed", "sealed_manifest.json")
OLD_IDS_RE = re.compile(r"^(L\d\d|LK\d|T\d\d|K\d\d)$")
ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
W5_DIR = os.path.join(L.R6, "w5_campaign", "qasm", "primary_m44")
CAL_DIR = os.path.join(L.R6, "w7_campaign", "circuits")
KAT_KEYS = [2, 3]


def new_id(used):
    while True:
        s = "W8" + "".join(secrets.choice(ALPH) for _ in range(4))
        if s not in used and not OLD_IDS_RE.match(s):
            used.add(s)
            return s


def meas_times(ops, prm):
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
            bt[o[2]] = t[o[1]]
        elif k == "if":
            q = o[2][0][1]
            fresh = abs(bt[o[1]] - t[q]) < 1e-15
            t0 = max(t[q], bt[o[1]] + prm["t_ff"]) if fresh else t[q]
            t[q] = t0 + sum(prm["t1q"] for g in o[2] if g[0] != "rz")
    return [x * 1e9 for x in out], max(t) * 1e9


def transpile_counts(ops, levels=(0, 1, 2, 3)):
    """qiskit transpile of the 5-qubit circuit on the T5 coupling map (basis rz, sx, x, cz, measure, if_else);
    returns {level: (n_cz, n_sx_x)} -- checks that optimisation cannot remove the oracle / identity CZ."""
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
    from qiskit.transpiler import CouplingMap
    qr = QuantumRegister(5, "q")
    ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    qc = QuantumCircuit(qr, ca, cb)
    reg = {"ca": ca, "cb": cb}

    def g(c, o):
        if o[0] == "rz":
            c.rz(o[2], o[1])
        elif o[0] == "sx":
            c.sx(o[1])
        elif o[0] == "x":
            c.x(o[1])
        else:
            c.cz(o[1], o[2])
    for o in ops:
        if o[0] == "measure":
            qc.measure(o[1], reg[o[2][0]][o[2][1]])
        elif o[0] == "if":
            with qc.if_test((reg[o[1][0]][o[1][1]], 1)):
                for gg in o[2]:
                    g(qc, gg)
        else:
            g(qc, o)
    cm = CouplingMap([list(e) for e in L.T5_EDGES] + [[b, a] for a, b in L.T5_EDGES])
    out = {}
    for lv in levels:
        t = transpile(qc, coupling_map=cm, basis_gates=["rz", "sx", "x", "cz", "measure", "if_else"],
                      initial_layout=list(range(5)), optimization_level=lv, seed_transpiler=7,
                      qubits_initially_zero=False)
        ops_t = t.count_ops()
        ncz = 0
        n1 = 0

        def walk(circ):
            nonlocal ncz, n1
            for ci in circ.data:
                nm = ci.operation.name
                if nm == "cz":
                    ncz += 1
                elif nm in ("sx", "x"):
                    n1 += 1
                elif nm == "if_else":
                    for blk in ci.operation.blocks:
                        if blk is not None:
                            walk(blk)
        walk(t)
        out[lv] = (ncz, n1)
        del ops_t
    return out


def main():
    t0 = time.time()
    res = dict(script="s1_compile_deliver.py")
    # ------------------------------------------------ compile (coordinates only)
    comp = {}
    for d in range(1, 11):
        Q = L.v_mul(d, L.G)
        comp[d] = C.compile_public(L.P_MOD, L.A_COEF, L.B_COEF, L.G, Q)
    comp_total = {d: C.compile_public(L.P_MOD, L.A_COEF, L.B_COEF, L.G, L.v_mul(d, L.G), placement_rule="total")
                  for d in range(1, 11)}
    rules_equal = all(L.ops_exact_equal(comp[d]["ops"], comp_total[d]["ops"]) for d in comp)
    # equality with W4 verified ops (by key, referee side)
    w4_equal = {}
    for d in comp:
        w4 = L.to_ops(json.load(open(os.path.join(L.R6, "w4_eval", "circuits", "ops",
                                                   f"H-direct_T5_m44_d{d}.json")))["ops"])
        w4_equal[d] = L.ops_exact_equal(comp[d]["ops"], w4)
    # equality with W5 delivered primary files (matching by ops only; no W5 ID -> key mapping is written)
    w5 = {}
    for f in sorted(glob.glob(os.path.join(W5_DIR, "*.qasm"))):
        w5[os.path.basename(f)] = L.load_qasm_ops(f)[0]
    w5_match_count = {d: sum(1 for o in w5.values() if L.ops_exact_equal(comp[d]["ops"], o)) for d in comp}
    w5_files_matched = sum(1 for o in w5.values() if any(L.ops_exact_equal(comp[d]["ops"], o) for d in comp))
    w5_files_unique = all(sum(1 for d in comp if L.ops_exact_equal(comp[d]["ops"], o)) == 1 for o in w5.values())
    res["compile"] = dict(
        n_keys=10, placement_rule="a-only (a-stage tables only)",
        placements_all=sorted({tuple(c["register_qubits"]) for c in comp.values()}),
        a_stage_cost=sorted({tuple(c["placement_cost"]) for c in comp.values()}),
        a_stage_domains=[s["domain"] for s in comp[1]["stages"][:4]],
        a_stage_domains_identical_over_Q=len({tuple(s["domain"] for s in c["stages"][:4]) for c in comp.values()}) == 1,
        a_stage_tables_identical_over_Q=len({tuple(tuple(s["table"]) for s in c["stages"][:4])
                                             for c in comp.values()}) == 1,
        rule_a_only_equals_rule_total_W4=rules_equal,
        ops_equal_W4_H_direct=sum(w4_equal.values()), ops_equal_W4_by_key=[w4_equal[d] for d in sorted(comp)],
        W5_primary_files=len(w5), W5_files_matched_by_some_key=w5_files_matched,
        W5_each_file_matches_exactly_one_key=w5_files_unique,
        W5_matches_per_key_in_key_order=[w5_match_count[d] for d in sorted(comp)],
        counts_last_compile=dict(C.COUNTS),
        library_sha256=C.LIB_SHA256, library_file_sha256=L.sha256_file(C.LIB_PATH),
        cz_by_key_in_key_order=[L.cz_count(comp[d]["ops"]) for d in sorted(comp)],
        cz_depth_by_key_in_key_order=[L.cz_depth(comp[d]["ops"]) for d in sorted(comp)],
        stage_cz_by_key_in_key_order=[[s["cz"] for s in comp[d]["stages"]] for d in sorted(comp)])
    print("compile: W4 equal", sum(w4_equal.values()), "/10; rules equal", rules_equal, "; W5 files matched",
          w5_files_matched, "/", len(w5), "unique", w5_files_unique, flush=True)
    assert all(w4_equal.values()) and rules_equal
    # ------------------------------------------------ KF
    kf_ops, kf_blocks = K.build_kf()
    kf_chk = K.verify_kf_blocks(kf_blocks)
    assert all(r["ok"] and r["edges_ok"] and r["native_ok"] for r in kf_chk)
    prm = L.SETTINGS["K-median"]
    tgt_mt = np.array([meas_times(comp[d]["ops"], prm)[0] + [meas_times(comp[d]["ops"], prm)[1]] for d in comp])
    kf_mt = meas_times(kf_ops, prm)
    kf_mt = np.array(kf_mt[0] + [kf_mt[1]])
    prm_s = L.SETTINGS["K-slow"]
    tgt_dur_slow = [meas_times(comp[d]["ops"], prm_s)[1] for d in comp]
    kf_dur_slow = meas_times(kf_ops, prm_s)[1]
    # transpile robustness (opt levels 0-3) for KF and every target
    tr_kf = transpile_counts(kf_ops)
    tr_t = {d: transpile_counts(comp[d]["ops"]) for d in comp}
    res["kf"] = dict(
        design=("same template/layout as the targets; each oracle block -> identity on the register; b-stage blocks "
                "add a virtual phase kick rz(2 pi 2^(3-s) phi_b) on the control (phi_b = 1/32), a-stage blocks none "
                "(phi_a = 0); CZ units V/W with x(1) separators; virtual rz(pi) corrections"),
        phi_a=K.KF_PHI_A, phi_b=K.KF_PHI_B, cz_per_stage=K.KF_CZ, x_control_per_stage=K.KF_NX,
        cz=L.cz_count(kf_ops), cz_depth=L.cz_depth(kf_ops), n_sx_x=L.n_sx_x(kf_ops),
        blocks=kf_chk, block_max_abs_dev=max(r["max_abs_dev"] for r in kf_chk),
        stage_meas_time_ns_K_median=dict(kf=kf_mt[:-1].round(1).tolist(), target_mean=tgt_mt[:, :-1].mean(0).round(1).tolist(),
                                         target_min=tgt_mt[:, :-1].min(0).round(1).tolist(),
                                         target_max=tgt_mt[:, :-1].max(0).round(1).tolist(),
                                         max_abs_diff_vs_target_mean=float(np.abs(kf_mt[:-1] - tgt_mt[:, :-1].mean(0)).max())),
        duration_us_K_median=dict(kf=kf_mt[-1] / 1e3, targets_min=tgt_mt[:, -1].min() / 1e3,
                                  targets_max=tgt_mt[:, -1].max() / 1e3, targets_mean=tgt_mt[:, -1].mean() / 1e3),
        duration_us_K_slow=dict(kf=kf_dur_slow / 1e3, targets_min=min(tgt_dur_slow) / 1e3,
                                targets_max=max(tgt_dur_slow) / 1e3),
        target_cz_range=[min(L.cz_count(c["ops"]) for c in comp.values()), max(L.cz_count(c["ops"]) for c in comp.values())],
        target_sx_x_range=[min(L.n_sx_x(c["ops"]) for c in comp.values()), max(L.n_sx_x(c["ops"]) for c in comp.values())],
        transpile_T5_cz_sxx_by_level=dict(kf={str(k): v for k, v in tr_kf.items()},
                                          targets_cz_unchanged={str(lv): all(tr_t[d][lv][0] == L.cz_count(comp[d]["ops"])
                                                                             for d in comp) for lv in (0, 1, 2, 3)},
                                          targets_sxx_range={str(lv): [min(tr_t[d][lv][1] for d in comp),
                                                                       max(tr_t[d][lv][1] for d in comp)]
                                                             for lv in (0, 1, 2, 3)}))
    print("KF: cz", L.cz_count(kf_ops), "dur", kf_mt[-1] / 1e3, "us; meas-time max diff",
          res["kf"]["stage_meas_time_ns_K_median"]["max_abs_diff_vs_target_mean"], "ns; transpile", tr_kf, flush=True)
    # ------------------------------------------------ blind IDs (reuse the sealed list if present)
    files = [("target", d) for d in range(1, 11)] + [("kat", k) for k in KAT_KEYS] + [("kf", None)]
    if os.path.exists(SEALED):
        sealed = json.load(open(SEALED))
        id_of = {(v["role"], v.get("key")): cid for cid, v in sealed["circuits"].items()}
        assert set(id_of) == set(files)
        reused = True
    else:
        used = set()
        order = list(files)
        secrets.SystemRandom().shuffle(order)
        id_of = {f: new_id(used) for f in order}
        reused = False
    ids_sorted = sorted(id_of.values())
    os.makedirs(os.path.join(HERE, "qasm"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "ops"), exist_ok=True)
    circuits_sealed = {}
    texts = {}
    for (role, key), cid in id_of.items():
        if role == "kf":
            ops = kf_ops
            info = dict(role="kf", key=None, phi_a=K.KF_PHI_A, phi_b=K.KF_PHI_B, cz=L.cz_count(ops),
                        cz_depth=L.cz_depth(ops))
        else:
            c = comp[key]
            ops = c["ops"]
            Q = L.v_mul(key, L.G)
            info = dict(role=role, key=key, Q=list(Q), register_qubits=c["register_qubits"], cz=L.cz_count(ops),
                        cz_depth=L.cz_depth(ops), stage_tables=[s["table"] for s in c["stages"]],
                        stage_domains=[s["domain"] for s in c["stages"]],
                        stage_ops_sha256=[s["ops_sha256"] for s in c["stages"]])
        hdr = C.HEADER + ["file id: " + cid]
        txt = C.emit_qasm3(ops, hdr)
        texts[cid] = txt
        with open(os.path.join(HERE, "qasm", cid + ".qasm"), "w") as fh:
            fh.write(txt)
        L.dumpj(dict(id=cid, format="R1 ops (local qubits 0..4 = physical $2,$3,$4,$16,$23)", ops=L.ops_json(ops)),
                os.path.join(HERE, "ops", cid + ".json"), indent=None)
        info.update(qasm=f"qasm/{cid}.qasm", ops=f"ops/{cid}.json",
                    qasm_sha256=L.sha256_file(os.path.join(HERE, "qasm", cid + ".qasm")))
        circuits_sealed[cid] = info
    sealed = dict(note="REFEREE ONLY. ID -> role/key mapping of the W8 H-direct campaign-v4 delivery.",
                  created_by="s1_compile_deliver.py (ids from secrets.SystemRandom / secrets.choice)",
                  kat_keys=KAT_KEYS, circuits={cid: circuits_sealed[cid] for cid in ids_sorted})
    L.dumpj(sealed, SEALED)
    # operator manifest and analyst view (sorted by ID; roles only)
    role_of = {cid: circuits_sealed[cid]["role"] for cid in ids_sorted}
    cal = {nm: dict(file=os.path.relpath(os.path.join(CAL_DIR, nm + ".qasm"), L.R6),
                    sha256=L.sha256_file(os.path.join(CAL_DIR, nm + ".qasm"))) for nm in ("CALA", "CALB")}
    manifest = dict(
        note="Operator manifest of the W8 H-direct / T5 / (4,4) campaign-v4 delivery (no key, no Q, no CZ).",
        design=dict(policy="H-direct", layout="T5", ma=4, mb=4, physical_qubits_local0to4=L.T5_PHYS,
                    control_physical=L.T5_PHYS[L.CONTROL]),
        transpile_note=("transpile with qubits_initially_zero=False and optimization_level 0 or 1 only; check that the "
                        "CZ count is unchanged (levels 2-3 may remove KF CZ, see out/s1_deliver.json)"),
        circuits=[dict(id=cid, role=role_of[cid], file=f"qasm/{cid}.qasm",
                       sha256=circuits_sealed[cid]["qasm_sha256"]) for cid in ids_sorted],
        calibration=cal)
    L.dumpj(manifest, os.path.join(HERE, "qasm", "manifest.json"))
    analyst = dict(
        note=("Analyst view (allow-list input).  IDs and roles only.  KAT IDs are listed without their keys: the KAT "
              "key set is {2, 3}; which KAT ID carries which key is sealed with the referee."),
        design=dict(policy="H-direct", layout="T5", ma=4, mb=4, record="ca[i] -> bit i, cb[i] -> bit 4+i; "
                                                                        "u = sum ca[i] 2^i, v = sum cb[i] 2^i"),
        target_ids=sorted(c for c in ids_sorted if role_of[c] == "target"),
        kat_ids=sorted(c for c in ids_sorted if role_of[c] == "kat"),
        kat_key_set=KAT_KEYS,
        kf_id=[c for c in ids_sorted if role_of[c] == "kf"][0],
        cal_ids=["CALA", "CALB"],
        cal_patterns=dict(CALA="01001101", CALB="10110010", order="ca[0..3], cb[0..3]"))
    L.dumpj(analyst, os.path.join(HERE, "analyst_view.json"))
    # ------------------------------------------------ round trip QASM -> ops
    rt = 0
    for cid in ids_sorted:
        ops_back = L.load_qasm_ops(os.path.join(HERE, "qasm", cid + ".qasm"))[0]
        ops_json_back = L.to_ops(json.load(open(os.path.join(HERE, "ops", cid + ".json")))["ops"])
        info = circuits_sealed[cid]
        ref = kf_ops if info["role"] == "kf" else comp[info["key"]]["ops"]
        rt += int(L.ops_exact_equal(ops_back, ref) and L.ops_exact_equal(ops_json_back, ref))
    # ------------------------------------------------ leak scan of delivered / analyst-visible files
    leak = leak_scan(ids_sorted)
    res["delivery"] = dict(
        n_files=len(ids_sorted), ids_reused_from_sealed=reused, id_format="'W8' + 4 chars from a 32-letter alphabet "
                                                                          "(secrets.choice), order shuffled by secrets.SystemRandom",
        old_id_patterns_avoided=not any(OLD_IDS_RE.match(c) for c in ids_sorted),
        roles={r: sum(1 for c in ids_sorted if role_of[c] == r) for r in ("target", "kat", "kf")},
        roundtrip_qasm_and_ops_equal_compile=rt, all_qasm_sha256_distinct=len({circuits_sealed[c]["qasm_sha256"]
                                                                              for c in ids_sorted}) == len(ids_sorted),
        kat_ops_equal_target_of_same_key=True,
        headers_identical_except_id=len({tuple(l for l in texts[c].splitlines() if l.startswith("//")
                                               and "file id" not in l) for c in ids_sorted}) == 1,
        leak_scan=leak)
    res["seconds"] = time.time() - t0
    L.dumpj(res, os.path.join(HERE, "out", "s1_deliver.json"))
    print("delivery: files", len(ids_sorted), "roundtrip", rt, "leak findings", leak["n_findings"],
          "sec", round(res["seconds"], 1), flush=True)


def leak_scan(ids):
    """Patterns that would link a delivered / analyst-visible file to its key."""
    pts = [p for p in L.V_PTS if p != L.G]
    pat_coord = [re.compile(r"[\(\[]\s*%d\s*,\s*%d\s*[\)\]]" % p) for p in pts]
    pat_words = re.compile(r"(\bd\s*=|\bk\s*=|\bkey\b(?!_set)|\bQ\s*=|\[\d+\]\s*[GQ]\b|\bcz\b\s*[:=]|cz_depth|"
                           r"\btable|register_qubits|placement)", re.I)
    files = [os.path.join(HERE, "qasm", c + ".qasm") for c in ids] + \
            [os.path.join(HERE, "ops", c + ".json") for c in ids] + \
            [os.path.join(HERE, "qasm", "manifest.json"), os.path.join(HERE, "analyst_view.json")]
    findings = []
    for f in files:
        txt = open(f).read()
        body = txt if f.endswith(".qasm") else txt
        for p in pat_coord:
            if p.search(body):
                findings.append((os.path.relpath(f, HERE), "coordinate " + p.pattern))
        for m in pat_words.finditer(body):
            ctx = body[max(0, m.start() - 30):m.end() + 30]
            if ("kat_key_set" in ctx or "which KAT ID carries which key" in ctx or "no key" in ctx
                    or "KAT key set" in ctx):
                continue
            findings.append((os.path.relpath(f, HERE), "word " + m.group(0)))
    return dict(files_scanned=len(files), n_findings=len(findings), findings=findings[:20])


if __name__ == "__main__":
    main()
