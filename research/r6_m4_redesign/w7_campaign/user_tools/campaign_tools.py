"""campaign_tools.py -- tools for the USER (operator / referee / analyst) of R6 campaign v3 (W7).

NOTHING here submits anything or needs credentials.  Submitting jobs to IBM is the user's own action in the user's own
session (Korean checklist: ../RESULTS.md section 9 and ../campaign_v3.json "user_checklist_ko").  Functions taking
`backend` accept any qiskit BackendV2 (the user's ibm_kingston object, or the synthetic fixture used by the tests).

Design: L-direct / T5 / (4,4) -- the 12 files delivered by W6b (../../w6_ldirect/qasm: targets L01..L10, KATs LK1, LK2)
plus the two MCM readout-calibration + bit-order canary circuits ../circuits/CALA.qasm, CALB.qasm.
Certification: rule S (W6a, frozen prereg_rule_s.json v2, sha256 d1dcf0c4...); rule R is reported as a diagnostic.

Roles (blinding is procedural: at r = 11 anyone holding a circuit can recover d by enumeration):
  operator/referee : layout(), prepare(), job_pubs(), export_shots(), probe_fit(), budget_guard(), referee_kat(),
                     referee_targets(), referee_calibration()  (only the referee_* functions read a sealed manifest)
  analyst          : analyze()  -- sees ONLY opaque IDs and per-shot cells; never Q, d, k, circuits or any sealed file.

Per-shot data: export_shots() keeps every shot in BitArray ROW order (data.ca / data.cb joined row by row, by register
name).  Rule S splits by row index t (t mod 8 < 2 -> D0).  Counts alone are NOT enough for rule S.

CLI:
  python -I campaign_tools.py layout  --synthetic
  python -I campaign_tools.py prepare --synthetic --phys 2,3,4,16,23 [--out DIR]
  python -I campaign_tools.py analyze --shots shots_A.json --out decode_A.json
  python -I campaign_tools.py guard   --u1 2.1 --u2 4.7 --u3 2.2 --spent 9.0 [--integer-seconds] [--stage A|A2|B]
  python -I campaign_tools.py referee --decode decode_A.json --stage A|A2|B|C [--sealed PATH] [--cap N]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W7 = os.path.dirname(HERE)
sys.path.insert(0, W7)
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402

CAL_IDS = list(L.CAL_IDS)
CAMPAIGN_JSON = os.path.join(W7, "campaign_v3.json")


def _v5():
    if L.W5 not in sys.path:
        sys.path.append(L.W5)
    import w5lib as V5  # W5 helpers (read-only): QASM text parser, physical emitter, qiskit->ops, layout ranking
    return V5


# ----------------------------------------------------------------------------------------------- circuits
def circuit_texts():
    """{id: OpenQASM 3 text} of the 12 delivered L-direct files + CALA / CALB (physical qubits $2,$3,$4,$16,$23)."""
    t, k = L.delivered_ids()
    out = {cid: open(os.path.join(L.W6B, "qasm", f"{cid}.qasm")).read() for cid in t + k}
    for c in CAL_IDS:
        out[c] = open(os.path.join(W7, "circuits", f"{c}.qasm")).read()
    return out


def local_ops(text):
    V5 = _v5()
    return V5.localize(V5.parse_qasm_text(text), L.T5_PHYS)


def synthetic_backend():
    """TEST FIXTURE: 156-qubit Heron-r2-like heavy-hex graph with random calibration (NOT ibm_kingston data)."""
    from qiskit.providers.fake_provider import GenericBackendV2
    E = _v5().heron_r2_like_edges()
    return GenericBackendV2(156, basis_gates=["cz", "id", "rz", "sx", "x"],
                            coupling_map=[list(e) for e in E] + [[b, a] for a, b in E], control_flow=True, seed=20261207)


def _edges_of(backend):
    return sorted({tuple(sorted(e)) for e in backend.coupling_map.get_edges()})


def layout(backend, top=10, duration_s=62.5e-6, out=None):
    """Rank every T5 embedding of backend.coupling_map with backend.target calibration, weighting by the delivered
    L-direct circuits' CZ per edge and 1q counts (W5 heuristic).  Re-check the chosen 5 qubits by hand."""
    V5 = _v5()
    texts = circuit_texts()
    ops = [local_ops(t) for c, t in texts.items() if c not in CAL_IDS]
    ranked, n = V5.rank_t5_layouts(backend.target, _edges_of(backend), ops, duration_s, top=top)
    res = dict(backend=getattr(backend, "name", "?"), n_embeddings=n, ranked=ranked,
               note="heuristic independent-error ranking; control = phys[1] (degree-3 hub); check its MCM readout error")
    if out:
        L.dumpj(res, out)
    return res


def prepare(backend, phys, out_dir=None, optimization_level=1):
    """Remap the 14 circuits to physical qubits `phys` (local 0..4 order; control = phys[1]), transpile for `backend`
    with an identity initial layout and qubits_initially_zero=False, and verify every ISA circuit EXACTLY:
    same CZ count, every CZ on a backend edge among the 5 qubits, no other qubit touched, noiseless record
    distribution == the verified original (max |dP| <= 1e-12, two simulators)."""
    import qiskit.qasm3
    from qiskit import transpile
    V5 = _v5()
    edges = set(_edges_of(backend))
    for a, b in L.T5_EDGES:
        if tuple(sorted((phys[a], phys[b]))) not in edges:
            raise ValueError(f"T5 edge {a}-{b} -> ({phys[a]},{phys[b]}) is not a coupling edge of {backend.name}")
    rows, isa = [], {}
    for cid, txt in circuit_texts().items():
        ops0 = local_ops(txt)
        P0 = L.dmsim.run_statevector_branches(ops0)
        t2 = V5.emit_qasm3(ops0, phys, [f"{cid} (R6 campaign v3) remapped to physical {phys}; control = ${phys[1]}"])
        qc = qiskit.qasm3.loads(t2)
        c = transpile(qc, backend=backend, initial_layout=list(range(qc.num_qubits)),
                      optimization_level=optimization_level, qubits_initially_zero=False, seed_transpiler=7)
        ops1 = V5.qiskit_to_ops(c, phys)
        e1 = V5.cz_edges(ops1)
        P1 = L.dmsim.run_statevector_branches(ops1)
        P1b = V5.branch_sim(ops1)
        r = dict(id=cid, cz_before=V5.W.cz_count(ops0), cz_after=int(sum(e1.values())),
                 cz_on_backend_edges={tuple(sorted((phys[a], phys[b]))) for a, b in e1} <= edges,
                 max_abs_dP_dmsim=float(np.abs(P1 - P0).max()), max_abs_dP_own=float(np.abs(P1b - P0).max()),
                 count_ops={k: int(v) for k, v in c.count_ops().items()})
        r["ok"] = bool(r["cz_before"] == r["cz_after"] and r["cz_on_backend_edges"]
                       and max(r["max_abs_dP_dmsim"], r["max_abs_dP_own"]) <= 1e-12)
        rows.append(r)
        isa[cid] = c
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            p = os.path.join(out_dir, f"{cid}.isa.qasm")
            with open(p, "w") as fh:
                fh.write(qiskit.qasm3.dumps(c))
            r["isa_file"] = p
            r["isa_sha256"] = L.sha256_file(p)
    summary = dict(n=len(rows), n_ok=sum(r["ok"] for r in rows), phys=list(phys),
                   measure_2_in_target="measure_2" in backend.target.operation_names,
                   if_else_in_target="if_else" in backend.target.operation_names)
    if out_dir:
        L.dumpj(dict(summary=summary, rows=rows), os.path.join(out_dir, "prepare_report.json"))
    return isa, summary, rows


def pub_order_B():
    """Pre-registered (random, fixed in campaign_v3.json) PUB order of Job B / C."""
    if os.path.exists(CAMPAIGN_JSON):
        return json.load(open(CAMPAIGN_JSON))["protocol"]["pub_order_B"]
    t, k = L.delivered_ids()
    return t + k + CAL_IDS


def job_pubs(job, N_T=None):
    """Pre-registered PUB list of a job: [(id, shots)].  job in P1, P2, P3, A, A2, B, C."""
    t, k = L.delivered_ids()
    K1, K2 = k
    if job == "P1":
        return [(K1, L.N_PROBE["P1"])]
    if job == "P2":
        return [(K1, L.N_PROBE["P2"])]
    if job == "P3":
        return [(K1, 100), (K2, 100), ("CALA", 100), ("CALB", 100)]
    if job == "A":
        return [(K1, L.N_KAT), (K2, L.N_KAT), ("CALA", L.N_CAL_A), ("CALB", L.N_CAL_A)]
    if job == "A2":
        return [(K1, L.N_A2), (K2, L.N_A2)]
    if job in ("B", "C"):
        if not N_T:
            raise ValueError("Job B/C needs the pre-registered N_T from referee_kat")
        return [(c, L.N_CAL_B if c in CAL_IDS else int(N_T)) for c in pub_order_B()]
    raise ValueError(job)


def sampler_pubs(isa, job, N_T=None):
    """SamplerV2 PUB tuples (circuit, None, shots) in the pre-registered order, and the matching ID list."""
    entries = job_pubs(job, N_T)
    return [(isa[c], None, int(s)) for c, s in entries], [c for c, _ in entries]


def export_shots(pub_results, ids, path, job=""):
    """Run in YOUR session after job.result().  For every PubResult (same order as `ids`): read data.ca and data.cb
    BY NAME, convert each BitArray ROW to its integer, join the registers ROW BY ROW into cells x = 16 u + v and keep
    the cells in row order (base64 bytes + sha256).  Never uses get_counts() for the analysis."""
    out = dict(job=job, ma=L.MA, mb=L.MB, record_convention="ca[i] -> bit i, cb[i] -> bit 4+i; x = 16 u + v",
               shots={})
    for cid, pr in zip(ids, pub_results):
        data = pr.data
        cells = L.cells_from_registers(L.bitarray_ints(data.ca), L.bitarray_ints(data.cb))
        b64, sha = L.cells_to_b64(cells)
        out["shots"][cid] = dict(n=int(len(cells)), cells_b64=b64, cells_sha256=sha,
                                 counts=np.bincount(cells, minlength=256).reshape(16, 16).tolist())
    with open(path, "w") as fh:
        json.dump(out, fh)
    return out


# ----------------------------------------------------------------------------------------------- analyst (blind)
def permutation_null(cells, n_perm=200, seed=0):
    """Within-data null: permute v across shots (keeps both marginals, destroys the joint) and re-run rule S on the
    permuted per-shot sequences (index split).  Returns the number of certifications (must be 0)."""
    rs = L.rule_s()
    x = np.asarray(cells, dtype=np.int64)
    u, v = x >> 4, x & 15
    rng = np.random.default_rng(seed)
    full = np.zeros((n_perm, 256))
    d0 = np.zeros((n_perm, 256))
    m0 = rs.split_index(len(x))
    for j in range(n_perm):
        y = u * 16 + v[rng.permutation(len(v))]
        full[j] = np.bincount(y, minlength=256)
        d0[j] = np.bincount(y[m0], minlength=256)
    r = rs.decide_batch(full, d0, full - d0, return_pairs=False)
    return int(r["certified"].sum())


def analyze(shots_path, out_path, n_perm=200):
    """Blind analysis of one job's per-shot data: rule S (frozen) + order guard on every circuit table, MCM
    calibration estimates + bit-order canary on CALA / CALB, rule R diagnostic, permutation null.  Publishes a sha256 commitment that
    must be made public BEFORE the referee opens any sealed manifest.  Never reads a sealed file."""
    inp = json.load(open(shots_path))
    if (inp.get("ma"), inp.get("mb")) != (L.MA, L.MB):
        raise ValueError("this campaign is (m_a, m_b) = (4, 4)")
    dec, cal, nulls = {}, {}, {}
    for i, cid in enumerate(sorted(inp["shots"])):
        rec = inp["shots"][cid]
        cells = L.cells_from_b64(rec["cells_b64"], rec["cells_sha256"])
        if cid in CAL_IDS:
            cal[cid] = L.cal_estimates(cells, cid)
            continue
        r = L.analyze_cells(cells)
        r.pop("pair_log_e", None)
        dec[cid] = r
        nulls[cid] = permutation_null(cells, n_perm, seed=i) if n_perm else None
    core = {cid: {k: dec[cid][k] for k in ("N", "d_hat", "certified", "cert_key", "eta_hat_dhat", "log_EI",
                                          "pair_margin", "indep_margin")} for cid in dec}
    commit = L.sha256_bytes(json.dumps(dict(decisions=core, calibration={c: dict(first_cycle=v["first_cycle"],
                                                                               canary=v["canary"]) for c, v in cal.items()}),
                                       sort_keys=True, default=float).encode())
    out = dict(job=inp.get("job", ""), ma=L.MA, mb=L.MB, rule="S (frozen prereg_rule_s.json v2)",
               prereg_sha256=L.sha256_file(L.PREREG_PATH), rule_s_py_sha256=L.sha256_file(L.RULE_S_PY),
               decoder_sha256=L.sha256_file(L.DECODER_PY), decode=dec, calibration=cal,
               permutation_null_certifications=nulls, n_perm=n_perm, commitment_sha256=commit)
    L.dumpj(out, out_path)
    return out


# ----------------------------------------------------------------------------------------------- budget (operator)
def probe_fit(u1, u2, u3, integer_seconds=False):
    """quantum seconds of P1 (K x 100), P2 (K x 8192), P3 (4 PUBs x 100) -> upper estimates a_hat (s per sub-job),
    c_hat (s per shot) and whether the 4-PUB probe looked like one sub-job per PUB."""
    return L.probe_fit(u1, u2, u3, integer_seconds)


def budget_guard(spent_s, a_hat, c_hat, per_pub, stage="A"):
    """Pre-registered budget guard: effective N_T cap = min(40,960, largest grid N_T that keeps spent + 1.15 x
    remaining worst case <= 480 s).  0 -> STOP (budget)."""
    dyn = L.dynamic_cap(spent_s, a_hat, c_hat, per_pub, stage)
    return dict(dynamic_cap=dyn, effective_cap=min(dyn, L.N_CAP_STATIC), stop=dyn < L.NT_GRID[0])


def job_C_allowed(N_T, spent_s, a_hat, c_hat, per_pub):
    """Job C (diagnostic only) is allowed iff N_T <= 8,192 and spent + 1.15 x cost(C) <= 480 s."""
    if not N_T or N_T > L.C_MAX_NT:
        return False
    pubs = job_pubs("C", N_T)
    cost = (len(pubs) if per_pub else 1) * a_hat + sum(s for _, s in pubs) * c_hat
    return bool(spent_s + L.BUDGET_SAFETY * cost <= L.E_LIMIT_S)


# ----------------------------------------------------------------------------------------------- referee
def _sealed_keys(sealed_path):
    s = json.load(open(sealed_path))
    return {cid: int(v["key"]) for cid, v in s["circuits"].items()}


def referee_kat(decode_out, stage, sealed_path=L.W6B_SEALED_DEFAULT, cap=L.N_CAP_STATIC):
    """Stage A / A2: KAT verdicts (rule S) and the pre-registered decision (N_T from the W6a eta_hat table, mean of the
    two KAT eta_hat of the certified key, capped by `cap` = min(40,960, budget guard)).  Stage B / C: replica check."""
    keys = _sealed_keys(sealed_path)
    _, kats = L.delivered_ids()
    dec = decode_out["decode"]
    v, etas, rows = [], [], {}
    for cid in kats:
        if cid not in dec:
            continue
        k = keys[cid]
        verdict = L.kat_verdict(int(dec[cid]["cert_key"]), k)
        v.append(verdict)
        etas.append(float(dec[cid]["eta_hat_dhat"]))
        rows[cid] = dict(k=k, verdict=verdict, d_hat=dec[cid]["d_hat"], certified=dec[cid]["certified"],
                         eta_hat=float(dec[cid]["eta_hat_dhat"]), order_guard_flag=dec[cid]["order_guard"]["flag"])
    canary = L.canary_ok(decode_out.get("calibration", {}))
    if stage in ("A", "A2"):
        decision = L.gate_decision(stage, v, etas, cap, canary=canary)
    else:
        decision = dict(action=L.job_b_validity(v, canary=canary))
        if stage == "C":
            decision["note"] = "Job C is DIAGNOSTIC ONLY (pre-registered): it never certifies or rescues a target"
    return dict(stage=stage, kats=rows, canary_ok=canary, decision=decision, cap=cap)


def referee_targets(decode_out, sealed_path=L.W6B_SEALED_DEFAULT, stage="B"):
    keys = _sealed_keys(sealed_path)
    targets, _ = L.delivered_ids()
    dec = decode_out["decode"]
    rows = {}
    for cid in targets:
        if cid in dec:
            d, r = keys[cid], dec[cid]
            rows[cid] = dict(d=d, d_hat=r["d_hat"], certified=r["certified"],
                             outcome=("CERTIFIED_CORRECT" if r["certified"] and r["cert_key"] == d else
                                      "FALSE_CERTIFICATION" if r["certified"] else "NOT_CERTIFIED"))
    out = dict(stage=stage, rows=rows, n_certified_correct=sum(r["outcome"] == "CERTIFIED_CORRECT" for r in rows.values()),
               n_false=sum(r["outcome"] == "FALSE_CERTIFICATION" for r in rows.values()))
    if stage == "C":
        out["note"] = "diagnostic replication only; the campaign result is Job B"
    return out


def referee_calibration(decode_out, warn_e=0.05):
    """MCM readout calibration summary (diagnostic; never changes N_T): first-cycle e01 (CALA, prepared 0) and e10
    (CALB, prepared 1) with 95 % Wilson intervals, composite in-circuit rates, and the bit-order canary (modal record
    == public pattern; a canary failure is a pre-registered STOP / TARGETS_INVALID).  Warning if an upper bound > 5 %."""
    cal = decode_out.get("calibration", {})
    out = {}
    for c, v in cal.items():
        fc = v["first_cycle"]
        out[c] = dict(quantity=fc["quantity"], e_hat=fc["e_hat"], wilson95=fc["wilson95"], half_width=fc["half_width"],
                      composite_cycles_1_7={k: w["e_hat"] for k, w in v["pooled_cycles_1_7"].items() if k != "note"},
                      canary_ok=v["canary"]["ok"], frac_expected=v["canary"]["frac_expected"],
                      warning=fc["wilson95"][1] > warn_e)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["layout", "prepare", "analyze", "guard", "referee"])
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--phys", default="2,3,4,16,23")
    ap.add_argument("--shots")
    ap.add_argument("--decode")
    ap.add_argument("--stage", default="A")
    ap.add_argument("--sealed", default=L.W6B_SEALED_DEFAULT)
    ap.add_argument("--cap", type=int, default=L.N_CAP_STATIC)
    ap.add_argument("--u1", type=float)
    ap.add_argument("--u2", type=float)
    ap.add_argument("--u3", type=float)
    ap.add_argument("--spent", type=float, default=0.0)
    ap.add_argument("--integer-seconds", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd in ("layout", "prepare"):
        if not a.synthetic:
            sys.exit("call layout(backend) / prepare(backend, phys) from your own session with your backend object; "
                     "the CLI only runs the synthetic test fixture (--synthetic)")
        bk = synthetic_backend()
        if a.cmd == "layout":
            print(json.dumps(layout(bk, out=a.out), indent=1))
        else:
            _, s, _ = prepare(bk, [int(x) for x in a.phys.split(",")], out_dir=a.out)
            print(s)
    elif a.cmd == "analyze":
        r = analyze(a.shots, a.out)
        print(json.dumps({k: v for k, v in r.items() if k not in ("decode", "calibration")}, indent=1))
    elif a.cmd == "guard":
        pf = probe_fit(a.u1, a.u2, a.u3, a.integer_seconds)
        print(json.dumps(dict(probe_fit=pf, guard=budget_guard(a.spent, pf["a_hat"], pf["c_hat"], pf["per_pub"], a.stage)),
                         indent=1))
    else:
        d = json.load(open(a.decode))
        if a.stage in ("A", "A2"):
            r = dict(kat=referee_kat(d, a.stage, a.sealed, a.cap), calibration=referee_calibration(d))
        else:
            r = dict(kat=referee_kat(d, a.stage, a.sealed), targets=referee_targets(d, a.sealed, a.stage),
                     calibration=referee_calibration(d))
        if a.out:
            L.dumpj(r, a.out)
        print(json.dumps(r, indent=1, default=str))


if __name__ == "__main__":
    main()
