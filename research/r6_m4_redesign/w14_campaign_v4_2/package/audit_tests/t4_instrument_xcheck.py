"""t4_instrument_xcheck.py -- independent cross-check of the instrument check S_instrument (simulation only).

Independent path: own deferred-measurement transform + qiskit-aer statevector (not the own branch simulator).
  * 5 system qubits (local 0..4 of the audited placement), 5 reference qubits, 8 record ancillas (18 qubits);
  * reference i and system i start in a Bell pair (maximally entangled input = all input states at once,
    qubits_initially_zero=False semantics);
  * measurement of local q into record bit k -> CX(system q -> ancilla k); a classical condition on bit k -> the
    block's gates quantum-controlled by ancilla k (deferred measurement principle; exact for the instrument);
  * the statevector block of ancilla value r is K_r^T / sqrt(32) (array order [ancilla, reference, system]).
Two circuits are instrument-equivalent iff for every r the blocks agree up to one phase (tolerance 1e-9).
Instances: the 13 non-CAL baseline ISA circuits, every CAL variant of t2 (regenerated), (primary snapshot, O1) and, from the t2 fault runs, every applied fault whose
ground-truth law is unchanged (P: deviations, N: semantically null) except placement faults that use other qubits,
plus a seeded sample of 40 law-changing faults (positive controls).  The verdict is compared with S_instrument.
Output: out/t4_instrument_xcheck.json (aggregates; no IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t4_instrument_xcheck.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import common as C  # noqa: E402
import isa_audit as A  # noqa: E402
import runner as RN  # noqa: E402
import t2_faults as T2  # noqa: E402

NS, NR, NA = 5, 5, 8


def deferred_circuit(prog, qmap, bitpos):
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import RZGate, SXGate, XGate
    qc = QuantumCircuit(NS + NR + NA)
    for i in range(NS):
        qc.h(NS + i)
        qc.cx(NS + i, i)
    used = set()

    def gate(o, ctrl=None):
        name, params, qs = o[1], o[2], [qmap[q] for q in o[3]]
        if name == "id":
            return
        if name == "cz":
            if ctrl is None:
                qc.cz(qs[0], qs[1])
            else:
                qc.ccz(ctrl[0], qs[0], qs[1], ctrl_state=ctrl[1])
            return
        g = {"rz": lambda: RZGate(params[0]), "sx": SXGate, "x": XGate}[name]()
        if ctrl is None:
            qc.append(g, qs)
        else:
            qc.append(g.control(1, ctrl_state=ctrl[1]), [ctrl[0]] + qs)

    def run(ops, ctrl):
        for o in ops:
            if o[0] in ("barrier", "delay"):
                continue
            if o[0] == "g":
                gate(o, ctrl)
            elif o[0] == "m":
                k = bitpos[o[2]]
                if k in used or ctrl is not None:
                    raise ValueError("record bit reused / measurement in block")
                used.add(k)
                qc.cx(qmap[o[1]], NS + NR + k)
            elif o[0] == "if":
                c = o[1]
                if c[0] != "bit" or ctrl is not None or o[3]:
                    raise ValueError("unsupported condition")
                run(o[2], (NS + NR + bitpos[(c[1], c[2])], c[3]))
            else:
                raise ValueError(o[0])
    run(prog.ops, None)
    return qc


def choi_blocks(prog, qmap, bitpos):
    from qiskit import transpile
    from qiskit_aer import AerSimulator
    qc = deferred_circuit(prog, qmap, bitpos)
    qc.save_statevector()
    sim = AerSimulator(method="statevector", precision="double")
    t = transpile(qc, sim, optimization_level=0)
    sv = np.asarray(sim.run(t).result().get_statevector(), complex)
    # index = sum_i bit_i 2^i: system bits 0-4, reference 5-9, ancilla 10-17 -> array [anc, ref, sys]
    return sv.reshape(1 << NA, 1 << NR, 1 << NS) * np.sqrt(1 << NS)


def dist(B1, B2):
    worst = 0.0
    for r in range(B1.shape[0]):
        a, b = B1[r], B2[r]
        if np.abs(a).max() < 1e-12 and np.abs(b).max() < 1e-12:
            continue
        ip = np.vdot(b, a)
        ph = ip / abs(ip) if abs(ip) > 1e-300 else 1.0
        worst = max(worst, float(np.abs(a - ph * b).max()))
    return worst


def task(args):
    name, items = args
    cfg = A.load_config()
    bp = A.bitpos_of(cfg)
    si = RN.snapshot(T2.SEED)
    phys = si["ranked"][0]["phys"]
    qmap = {int(p): i for i, p in enumerate(phys)}
    pin = RN.pinned(name, cfg)
    pq = {int(p): i for i, p in enumerate(cfg["pinned_physical_local0to4"])}
    B0 = choi_blocks(pin.prog, pq, bp)
    # the own branch simulator's Kraus operators vs this independent path (transpose, one phase per record)
    own = {r: K.T for r, K in pin.inst.items()}
    own_vs_aer = dist(np.stack([own.get(r, np.zeros((32, 32), complex)) for r in range(1 << NA)]), B0)
    _, base_txt, _, _ = RN.transpile_variant(name, si, phys, 1, 11)
    base_prog = A.parse_qasm3(base_txt)
    out = []
    for fam, par, s_ok, cls in items:
        t0 = time.perf_counter()
        if fam == "baseline":
            prog = base_prog
        else:
            txt, prog, applied, note, _ = T2.build_variant(name, fam, par, si, phys, base_prog)
            if prog is None:
                prog = A.parse_qasm3(txt)
        try:
            B1 = choi_blocks(prog, qmap, bp)
            d = dist(B1, B0)
            eq = d <= 1e-9
            err = None
        except (ValueError, KeyError) as ex:
            d, eq, err = None, False, str(ex)[:120]
        e = RN.circuits()[name]
        out.append(dict(role=e["role"], key=e["key"], family=fam, params=par, cls=cls, s_ok=s_ok, indep_equiv=eq,
                        indep_dist=d, error=err, agree=(eq == s_ok), sec=time.perf_counter() - t0,
                        own_vs_aer_pinned=own_vs_aer if fam == "baseline" else None))
    return out


def cal_task(name):
    """Every CAL variant of t2 (regenerated by CAL name): own audit (S and hardened verdict) vs the independent path."""
    cfg = A.load_config()
    bp = A.bitpos_of(cfg)
    si = RN.snapshot(T2.SEED)
    phys = si["ranked"][0]["phys"]
    qmap = {int(p): i for i, p in enumerate(phys)}
    e = RN.circuits()[name]
    pin = RN.pinned(name, cfg)
    pq = {int(p): i for i, p in enumerate(cfg["pinned_physical_local0to4"])}
    B0 = choi_blocks(pin.prog, pq, bp)
    _, base_txt, _, _ = RN.transpile_variant(name, si, phys, 1, 11)
    base_prog = A.parse_qasm3(base_txt)
    sel = C.loadj(os.path.join(C.OUT, "t2_prescreen.json"))["selection_by_key"]
    out = []
    for fam, par in T2.variant_specs(name, sel):
        if fam.startswith("place_"):
            continue
        txt, prog, applied, note, _ = T2.build_variant(name, fam, par, si, phys, base_prog)
        if not applied or A.programs_equal(prog, base_prog):
            continue
        r = A.audit_circuit(txt, pin, e["spec"], phys, cfg, None)
        P = r["details"].get("law")
        lc = bool(A.tvd(P, pin.law) > 1e-9)
        cls = "D" if lc else ("N" if r["ok_required"] else "P")
        eq = dist(choi_blocks(prog, qmap, bp), B0) <= 1e-9
        s_ok = bool(r["checks"]["S_instrument"])
        out.append(dict(role="cal", key=None, family=fam, params=par, cls=cls, s_ok=s_ok, indep_equiv=eq,
                        indep_dist=None, error=None, agree=(eq == s_ok), sec=0.0, own_vs_aer_pinned=None))
    return out


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    t0 = time.time()
    rows = []
    for g in ("targets_a", "targets_b", "targets_c", "others", "placement_extra"):
        p = os.path.join(C.OUT, f"t2_{g}.json")
        if os.path.exists(p):
            rows += C.loadj(p)["rows"]
    app = [r for r in rows if r.get("applied")]
    by_name = {}
    names = {(e["role"], e["key"]) if e["role"] != "cal" else ("cal", n): n for n, e in RN.circuits().items()}
    rng = np.random.default_rng(C.seed_of("t4"))
    lc = [r for r in app if r["gt"].get("law_changed") and r["role"] != "cal" and not r["family"].startswith("place_")]
    pick_lc = [lc[i] for i in sorted(rng.choice(len(lc), size=min(40, len(lc)), replace=False).tolist())]
    for r in app:
        if r["gt"].get("law_changed") is False and r["family"] not in ("place_rank2", "place_no_initial_layout",
                                                                        "place_routing", "place_other_hub"):
            cls = "N" if r["ok_required"] else "P"
            sel = r
        elif r in pick_lc:
            cls, sel = "D", r
        else:
            continue
        nm = names.get((r["role"], r["key"])) if r["role"] != "cal" else None
        if nm is None:      # CAL rows do not carry the CAL name; skip them (analytically trivial, see RESULTS)
            continue
        by_name.setdefault(nm, []).append((sel["family"], sel["params"], bool(sel["checks"].get("S_instrument")), cls))
    for n in RN.names():
        if RN.circuits()[n]["role"] != "cal":
            by_name.setdefault(n, []).insert(0, ("baseline", {}, True, "B"))
    tasks = []
    for n, items in by_name.items():
        tasks += [(n, items[i:i + 12]) for i in range(0, len(items), 12)]
    res = []
    with Pool(nw) as pool:
        for k, rr in enumerate(pool.imap_unordered(task, tasks)):
            res += rr
            print(f"{k + 1}/{len(tasks)} tasks, {time.time() - t0:.0f} s", flush=True)
    with Pool(min(nw, 4)) as pool:
        for rr in pool.imap_unordered(cal_task, RN.names(["cal"])):
            res += rr
    summ = {}
    for r in res:
        s = summ.setdefault(r["cls"], dict(n=0, indep_equiv=0, s_pass=0, agree=0, errors=0))
        s["n"] += 1
        s["indep_equiv"] += r["indep_equiv"]
        s["s_pass"] += r["s_ok"]
        s["agree"] += r["agree"]
        s["errors"] += r["error"] is not None
    fam = {}
    for r in res:
        k = f"{r['cls']}|{r['role']}|{r['family']}"
        f = fam.setdefault(k, dict(n=0, indep_equiv=0, agree=0))
        f["n"] += 1
        f["indep_equiv"] += r["indep_equiv"]
        f["agree"] += r["agree"]
    disagree = [dict((k, r[k]) for k in ("role", "key", "family", "params", "cls", "s_ok", "indep_equiv", "indep_dist",
                                         "error")) for r in res if not r["agree"]]
    out = dict(purpose="independent instrument cross-check (deferred measurement + Aer statevector, Choi input)",
               classes=dict(B="baseline ISA (must be equivalent)", N="law-identical fault that passed every check",
                            P="law-identical fault flagged by the hardened audit", D="law-changing fault (sample)"),
               summary=summ, by_class_role_family=fam, disagreements=disagree,
               max_baseline_dist=max([r["indep_dist"] for r in res if r["cls"] == "B" and r["indep_dist"] is not None],
                                     default=None),
               max_own_vs_aer_kraus_pinned=max([r["own_vs_aer_pinned"] for r in res if r["own_vs_aer_pinned"] is not None],
                                               default=None),
               sec_per_instance=C.stats([r["sec"] for r in res]), sec=round(time.time() - t0, 1),
               note="CAL variants are regenerated by CAL name (cal_task) because the t2 CAL rows carry no CAL name")
    C.dumpj(out, os.path.join(C.OUT, "t4_instrument_xcheck.json"))
    print(summ, "disagreements", len(disagree), "sec", out["sec"])


if __name__ == "__main__":
    main()
