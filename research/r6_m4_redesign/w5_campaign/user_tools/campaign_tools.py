"""campaign_tools.py -- tools for the USER (operator / referee / analyst) of R6 campaign v2.

NOTHING here submits anything or needs credentials.  Submitting jobs to IBM is the user's own action, in the user's
own session (see the checklist in ../RESULTS.md).  Functions taking `backend` accept any qiskit BackendV2 (the user's
ibm_kingston object, or the synthetic test fixture used by ../s7_user_tools_test.py).

Roles (blinding is procedural: at r = 11 anyone holding a circuit can recover d by enumeration):
  operator/referee : layout(), prepare(), export_tables(), referee_kat(), referee_targets()  (may read referee_sealed/)
  analyst          : analyze()  (sees ONLY opaque IDs, (m_a, m_b) and count tables; never Q, d, k or circuit files)

CLI:
  python -I campaign_tools.py layout   --synthetic                      (or call layout(backend) in your session)
  python -I campaign_tools.py prepare  --synthetic --phys 2,3,4,16,23    (or call prepare(backend, phys, ...))
  python -I campaign_tools.py analyze  --tables tables.json --out decode.json
  python -I campaign_tools.py referee  --decode decode.json --stage A|A2|B [--out verdict.json]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W5 = os.path.dirname(HERE)
sys.path.insert(0, W5)
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

SEALED_PATH = os.path.join(W5, "referee_sealed", "sealed_manifest.json")
QASM_SETS = {"primary_m44": (4, 4), "backup_m43": (4, 3)}
# pre-registered protocol constants (campaign_v2.json "protocol")
N_A, N_A2 = 4096, 16384
NT_LEVELS = [4096, 8192, 16384, 32768]
C_RULE = 1.5
PHI_WARN = 1.6


def _rule_table():
    s4 = json.load(open(os.path.join(W5, "out", "s4_kat_rule.json")))
    return [tuple(t) for t in s4["gd_table_worst_key_N99"]]


def rule_NT(eta_hat):
    """Pre-registered N_T = smallest level >= C_RULE * N99_GD(eta_hat); None -> STOP."""
    sys.path.insert(0, W5)
    import s4_kat_rule as S4  # noqa: E402
    S4.NT_LEVELS = NT_LEVELS
    return S4.rule_NT(_rule_table(), float(eta_hat), C_RULE)


# ----------------------------------------------------------------------------------------------- operator / referee
def synthetic_backend():
    """TEST FIXTURE: 156-qubit Heron-r2-like heavy-hex graph with random calibration (NOT ibm_kingston data)."""
    from qiskit.providers.fake_provider import GenericBackendV2
    E = V.heron_r2_like_edges()
    return GenericBackendV2(156, basis_gates=["cz", "id", "rz", "sx", "x"],
                            coupling_map=[list(e) for e in E] + [[b, a] for a, b in E], control_flow=True, seed=20261207)


def _edges_of(backend):
    cm = backend.coupling_map
    return sorted({tuple(sorted(e)) for e in cm.get_edges()})


def _load_set(sname):
    d = os.path.join(W5, "qasm", sname)
    files = sorted(f for f in os.listdir(d) if f.endswith(".qasm"))
    return {f[:-5]: open(os.path.join(d, f)).read() for f in files}


def layout(backend, sname="primary_m44", top=10, duration_s=43e-6, out=None):
    """Rank every T5 embedding of backend.coupling_map with backend.target calibration (CZ, sx, measure errors,
    T1/T2), weighting by the circuits' actual CZ-per-edge and 1q counts.  Returns the ranked list."""
    texts = _load_set(sname)
    ops = [V.localize(V.parse_qasm_text(t), V.T5_PHYS) for t in texts.values()]
    ranked, n = V.rank_t5_layouts(backend.target, _edges_of(backend), ops, duration_s, top=top)
    res = dict(backend=getattr(backend, "name", "?"), n_embeddings=n, ranked=ranked,
               note="heuristic independent-error ranking; re-check calibrations of the chosen 5 qubits and 4 edges by hand")
    if out:
        V.dumpj(res, out)
    return res


def prepare(backend, phys, sname="primary_m44", out_dir=None, optimization_level=1):
    """Remap the verified QASM files to physical qubits `phys` (local 0..4 order; control = phys[1]), transpile for
    `backend` with an identity initial layout, and verify every ISA circuit EXACTLY:
      ops after remap == verified ops; same CZ count; every CZ on a backend edge among the 5 qubits; no other qubit
      touched; noiseless record distribution == the verified original (max |dP| <= 1e-12, two simulators)."""
    import qiskit.qasm3
    from qiskit import transpile
    edges = set(_edges_of(backend))
    for a, b in V.T5_EDGES:
        if tuple(sorted((phys[a], phys[b]))) not in edges:
            raise ValueError(f"T5 edge {a}-{b} -> ({phys[a]},{phys[b]}) is not a coupling edge of {backend.name}")
    texts = _load_set(sname)
    ma, mb = QASM_SETS[sname]
    rows, isa = [], {}
    for cid, txt in texts.items():
        ops0 = V.localize(V.parse_qasm_text(txt), V.T5_PHYS)
        P0 = V.dmsim.run_statevector_branches(ops0)
        t2 = V.emit_qasm3(ops0, phys, [f"{cid} ({sname}) remapped to physical {phys}; control = ${phys[1]}"])
        qc = qiskit.qasm3.loads(t2)
        c = transpile(qc, backend=backend, initial_layout=list(range(qc.num_qubits)),
                      optimization_level=optimization_level, qubits_initially_zero=False, seed_transpiler=7)
        ops1 = V.qiskit_to_ops(c, phys)          # raises if a gate touches a qubit outside phys
        e1 = V.cz_edges(ops1)
        P1 = V.dmsim.run_statevector_branches(ops1)
        P1b = V.branch_sim(ops1)
        r = dict(id=cid, cz_before=V.W.cz_count(ops0), cz_after=int(sum(e1.values())),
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
            r["isa_sha256"] = V.sha256_file(p)
    summary = dict(n=len(rows), n_ok=sum(r["ok"] for r in rows), phys=list(phys), set=sname,
                   measure_2_in_target="measure_2" in backend.target.operation_names,
                   if_else_in_target="if_else" in backend.target.operation_names)
    if out_dir:
        V.dumpj(dict(summary=summary, rows=rows), os.path.join(out_dir, "prepare_report.json"))
    return isa, summary, rows


def export_tables(pub_results, ids, ma, mb, path):
    """Run in YOUR session after job.result(): convert SamplerV2 PubResults (same order as `ids`) into the analyst's
    input file {id: 2^ma x 2^mb count table}.  Joins data.ca / data.cb PER SHOT by register name."""
    tables = {cid: V.uv_counts_from_pub_result(pr, ma, mb).tolist() for cid, pr in zip(ids, pub_results)}
    with open(path, "w") as fh:
        json.dump(dict(ma=ma, mb=mb, tables=tables), fh)
    return tables


# ----------------------------------------------------------------------------------------------- analyst (blind)
def permutation_null(table, n_perm=1000, seed=0):
    """Within-data null: permute the v-values across shots (keeps both empirical marginals, destroys the joint);
    returns the number of rule-R certifications among n_perm permuted tables (must be 0)."""
    t = np.asarray(table)
    Ma, Mb = t.shape
    ma, mb = Ma.bit_length() - 1, Mb.bit_length() - 1
    u = np.repeat(np.arange(Ma * Mb) // Mb, t.ravel())
    v = np.repeat(np.arange(Ma * Mb) % Mb, t.ravel())
    rng = np.random.default_rng(seed)
    tabs = np.zeros((n_perm, Ma, Mb), dtype=np.int64)
    for j in range(n_perm):
        tabs[j] = np.bincount(u * Mb + v[rng.permutation(len(v))], minlength=Ma * Mb).reshape(Ma, Mb)
    return int(V.D.decode_batch(tabs, ma, mb)["certified_R"].sum())


def analyze(tables_path, out_path, n_perm=1000):
    """Blind decode (W2 rule R) of every table; publish the sha256 commitment BEFORE the referee unseals."""
    inp = json.load(open(tables_path))
    ma, mb = inp["ma"], inp["mb"]
    tabs = {cid: np.asarray(t, dtype=np.int64) for cid, t in inp["tables"].items()}
    dec, commit = V.blind_decode_tables(tabs, ma, mb)
    nulls = {cid: permutation_null(t, n_perm, seed=i) for i, (cid, t) in enumerate(sorted(tabs.items()))}
    out = dict(ma=ma, mb=mb, decoder_sha256=V.sha256_file(os.path.join(V.R6, "w2_decoder", "decoder.py")),
               rule="R", decode=dec, commitment_sha256=commit, permutation_null_certifications=nulls, n_perm=n_perm)
    V.dumpj(out, out_path)
    return out


# ----------------------------------------------------------------------------------------------- referee
def referee_kat(decode_out, stage, tables=None):
    """Stage A / A2 verdict and the pre-registered N_T (W2 6.1 + campaign_v2 protocol)."""
    sealed = json.load(open(SEALED_PATH))
    dec = decode_out["decode"]
    v = {}
    for cid, s in sealed["kats"].items():
        if cid in dec:
            v[cid] = dict(k=s["k"], verdict=V.kat_verdict(dec[cid], s["k"]), eta_hat=dec[cid]["eta_hat"][str(s["k"])]
                          if isinstance(next(iter(dec[cid]["eta_hat"])), str) else dec[cid]["eta_hat"][s["k"]])
            if tables is not None:
                kd = V.D.kat_dispersion(np.asarray(tables[cid]), s["k"], decode_out["ma"], decode_out["mb"])
                v[cid]["phi_hat"] = kd["phi_hat"]
                v[cid]["phi_warning"] = kd["phi_hat"] > PHI_WARN
    verdicts = [x["verdict"] for x in v.values()]
    if any(x in ("SWAP_ALARM", "PIPELINE_ERROR") for x in verdicts):
        decision = dict(action="STOP", reason="KAT alarm: " + ",".join(verdicts) + " -- fix the pipeline, do not run targets")
    elif all(x == "PASS" for x in verdicts) and len(verdicts) == 2:
        eta = min(x["eta_hat"] for x in v.values())
        nt = rule_NT(eta)
        if nt is not None and stage == "A2":
            nt = max(nt, N_A2)
        decision = (dict(action="RUN_B", N_T=nt, eta_hat_min=eta) if nt is not None else
                    dict(action="STOP", reason=f"eta_hat {eta:.4f} needs N_T > {NT_LEVELS[-1]} (beyond break-even)"))
        if stage == "B":
            decision = dict(action="TARGETS_VALID", reason="both in-job KAT replicas PASS")
    else:
        if stage == "A":
            decision = dict(action="RUN_A2", N=N_A2, reason="KAT not certified at 4,096: one escalation with fresh data")
        elif stage == "A2":
            decision = dict(action="STOP", reason="KAT not certified at 16,384: visibility below plan")
        else:
            decision = dict(action="TARGETS_VALID_WITH_WARNING", reason="an in-job KAT replica was not certified (no wrong key)")
    return dict(stage=stage, kats=v, decision=decision)


def referee_targets(decode_out):
    sealed = json.load(open(SEALED_PATH))
    dec = decode_out["decode"]
    rows = {}
    for cid, s in sealed["targets"].items():
        if cid in dec:
            rows[cid] = dict(d=s["d"], d_hat=dec[cid]["d_hat"], certified=dec[cid]["certified"],
                             outcome=("CERTIFIED_CORRECT" if dec[cid]["certified"] and dec[cid]["d_hat"] == s["d"] else
                                      "FALSE_CERTIFICATION" if dec[cid]["certified"] else "NOT_CERTIFIED"))
    return dict(rows=rows, n_certified_correct=sum(r["outcome"] == "CERTIFIED_CORRECT" for r in rows.values()),
                n_false=sum(r["outcome"] == "FALSE_CERTIFICATION" for r in rows.values()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["layout", "prepare", "analyze", "referee"])
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--phys", default="2,3,4,16,23")
    ap.add_argument("--set", default="primary_m44")
    ap.add_argument("--tables")
    ap.add_argument("--decode")
    ap.add_argument("--stage", default="A")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd in ("layout", "prepare"):
        if not a.synthetic:
            sys.exit("call layout(backend) / prepare(backend, phys) from your own session with your backend object; "
                     "the CLI only runs the synthetic test fixture (--synthetic)")
        bk = synthetic_backend()
        if a.cmd == "layout":
            print(json.dumps(layout(bk, a.set, out=a.out), indent=1))
        else:
            _, s, _ = prepare(bk, [int(x) for x in a.phys.split(",")], a.set, out_dir=a.out)
            print(s)
    elif a.cmd == "analyze":
        r = analyze(a.tables, a.out)
        print(json.dumps({k: v for k, v in r.items() if k != "decode"}, indent=1))
    else:
        d = json.load(open(a.decode))
        tabs = json.load(open(a.tables))["tables"] if a.tables else None
        r = referee_kat(d, a.stage, tabs) if a.stage in ("A", "A2") else dict(kat=referee_kat(d, "B", tabs), targets=referee_targets(d))
        if a.out:
            V.dumpj(r, a.out)
        print(json.dumps(r, indent=1, default=str))


if __name__ == "__main__":
    main()
