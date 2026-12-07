"""t6_isa_audit.py -- independent test of the MANDATORY hardened ISA audit (registration hardware_package.hardened_audit)
on transpiled circuits: benign transpile variants, KF / CAL / pre-job / KAT / target faults injected into the ISA
circuits, wrong-circuit (ID <-> circuit) faults and placement faults.

Own parts: fake heavy-hex-like backend (qiskit GenericBackendV2 with two T5 embeddings), placement relabelling,
transpile driver, fault operators on ISA QuantumCircuits, ground truth (own noiseless law vs own law of the pinned
delivered circuit; own placement/structure check).
SUT (sha256 = registration pins): package audit_tests/referee_isa_audit.py (CLI run() for jobs A, B), isa_audit.py
(audit_circuit, used like guide/ref/s3c_calib.py for the pre-job), vendor circuit_audit_w10.py (registered audit).
The sealed map is read only by the SUT (in memory); nothing pairing IDs with keys is written.  Outputs: counts only."""
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402

PKG = "w13_campaign_v4_1/package/audit_tests"
SEALED = os.path.join(L.R6, "w8_hdirect/referee_sealed/sealed_manifest.json")
PART = sys.argv[1] if len(sys.argv) > 1 else "benign"
SCR = os.path.join(L.SCRATCH, f"isa_audit_{PART}")
DELIV_PLACE = [2, 3, 4, 16, 23]
ALT_PLACE = [15, 22, 21, 23, 24]            # second T5 embedding of the fake backend (control 22)
EDGES = [(2, 3), (3, 4), (3, 16), (16, 23), (0, 1), (1, 2), (4, 5), (5, 6), (6, 7), (0, 14), (14, 18), (4, 15),
         (15, 22), (7, 8), (8, 16), (18, 19), (19, 20), (20, 21), (21, 22), (22, 23), (23, 24), (24, 25), (8, 9),
         (9, 10), (10, 11), (11, 12), (12, 17), (17, 26), (26, 27), (27, 28), (28, 29), (2, 4)]


def backend():
    from qiskit.providers.fake_provider import GenericBackendV2
    cm = []
    for a, b in EDGES:
        cm += [[a, b], [b, a]]
    return GenericBackendV2(num_qubits=30, basis_gates=["cz", "rz", "sx", "x", "id"], coupling_map=cm,
                            control_flow=True, seed=7)


def logical5(text):
    """delivered QASM on $2,$3,$4,$16,$23 -> 5-qubit logical circuit (local 0..4, control = local 1)."""
    from qiskit import QuantumCircuit, QuantumRegister
    import qiskit.qasm3 as Q3
    m = {p: i for i, p in enumerate(DELIV_PLACE)}
    t2 = re.sub(r"\$(\d+)\b", lambda mm: f"${m[int(mm.group(1))]}", text)
    qc0 = Q3.loads(t2)
    qc = QuantumCircuit(QuantumRegister(5, "q"), *qc0.cregs)
    qc.compose(qc0, qubits=list(range(qc0.num_qubits)), clbits=list(range(qc0.num_clbits)), inplace=True)
    return qc


def transpile5(qc, bk, layout, level, seed):
    from qiskit import transpile
    return transpile(qc, backend=bk, initial_layout=list(layout), optimization_level=level, seed_transpiler=seed,
                     qubits_initially_zero=False)


def own_structure(t, placement):
    """used physical qubits, CZ pairs, measured qubits of an ISA circuit (own walk, if-blocks included)."""
    used, cz, meas, names = set(), [], [], set()

    def walk(circ, qlist):
        for ins in circ.data:
            op = ins.operation
            qs = [qlist[circ.find_bit(q).index] for q in ins.qubits]
            if op.name in ("barrier", "delay"):
                continue
            if op.name == "if_else":
                for b in op.blocks:
                    if b is not None:
                        walk(b, qs)
                continue
            names.add(op.name)
            phys = [t.find_bit(q).index for q in qs]
            used.update(phys)
            if op.name == "cz":
                cz.append(frozenset(phys))
            if op.name == "measure":
                meas.append(phys[0])
    walk(t, list(t.qubits))
    t5 = {frozenset((placement[a], placement[b])) for a, b in ((0, 1), (1, 2), (1, 3), (3, 4))}
    viol = bool(used - set(placement)) or any(e not in t5 for e in cz) or any(q != placement[1] for q in meas)
    return dict(viol=viol, n_cz=len(cz), names=sorted(names))


# ============================================================================================ fault operators (own)
def _rebuild(t, fn):
    """new circuit from t with top-level instruction list transformed by fn(list) -> list."""
    out = t.copy_empty_like()
    for ins in fn(list(t.data)):
        out.append(ins)
    return out


def _idx(t, name):
    return [i for i, ins in enumerate(t.data) if ins.operation.name == name]


def f_del(t, name, k):
    ix = _idx(t, name)
    if not ix:
        return None
    j = ix[k % len(ix)]
    return _rebuild(t, lambda d: d[:j] + d[j + 1:])


def f_insert(t, pos, gates):
    from qiskit.circuit import CircuitInstruction
    from qiskit.circuit.library import CZGate, XGate
    n = len(t.data)
    j = int(pos * n)
    new = []
    for g, qs in gates:
        op = CZGate() if g == "cz" else XGate()
        new.append(CircuitInstruction(op, [t.qubits[q] for q in qs], []))
    return _rebuild(t, lambda d: d[:j] + new + d[j:])


def f_rz_shift(t, k, delta):
    from qiskit.circuit import CircuitInstruction
    from qiskit.circuit.library import RZGate
    ix = _idx(t, "rz")
    if not ix:
        return None
    j = ix[k % len(ix)]

    def fn(d):
        ins = d[j]
        d = list(d)
        d[j] = CircuitInstruction(RZGate(float(ins.operation.params[0]) + delta), ins.qubits, ins.clbits)
        return d
    return _rebuild(t, fn)


def f_cz_retarget(t, k, pair):
    from qiskit.circuit import CircuitInstruction
    from qiskit.circuit.library import CZGate
    ix = _idx(t, "cz")
    if not ix:
        return None
    j = ix[k % len(ix)]

    def fn(d):
        d = list(d)
        d[j] = CircuitInstruction(CZGate(), [t.qubits[pair[0]], t.qubits[pair[1]]], [])
        return d
    return _rebuild(t, fn)


def f_measure(t, mode, place):
    """mode 'swap_bits': exchange the clbits of the first two measurements; 'wrong_qubit': first measurement on local 0."""
    from qiskit.circuit import CircuitInstruction
    ix = _idx(t, "measure")
    if len(ix) < 2:
        return None

    def fn(d):
        d = list(d)
        a, b = d[ix[0]], d[ix[1]]
        if mode == "swap_bits":
            d[ix[0]] = CircuitInstruction(a.operation, a.qubits, b.clbits)
            d[ix[1]] = CircuitInstruction(b.operation, b.qubits, a.clbits)
        else:
            d[ix[0]] = CircuitInstruction(a.operation, [t.qubits[place[0]]], a.clbits)
        return d
    return _rebuild(t, fn)


def f_if(t, k, mode):
    """mode 'drop': remove the k-th top-level if_else; 'flip': negate its condition value; 'neg_rz': negate rz angles in
    its true body (phase-correction sign error)."""
    from qiskit.circuit import CircuitInstruction, IfElseOp
    ix = _idx(t, "if_else")
    if not ix:
        return None
    if mode == "neg_rz":
        ix = [i for i in ix if any(x.operation.name == "rz" for x in t.data[i].operation.blocks[0].data)]
        if not ix:
            return None
    j = ix[k % len(ix)]

    def fn(d):
        d = list(d)
        ins = d[j]
        op = ins.operation
        if mode == "drop":
            return d[:j] + d[j + 1:]
        if mode == "flip":
            c, v = op.condition
            new = IfElseOp((c, not bool(v)), op.blocks[0], op.blocks[1] if len(op.blocks) > 1 else None)
        else:
            body = op.blocks[0].copy_empty_like()
            from qiskit.circuit.library import RZGate
            for x in op.blocks[0].data:
                if x.operation.name == "rz":
                    body.append(CircuitInstruction(RZGate(-float(x.operation.params[0])), x.qubits, x.clbits))
                else:
                    body.append(x)
            new = IfElseOp(op.condition, body, op.blocks[1] if len(op.blocks) > 1 else None)
        d[j] = CircuitInstruction(new, ins.qubits, ins.clbits)
        return d
    return _rebuild(t, fn)


def faults_for(t, place):
    """(name, circuit) list of ISA faults for one transpiled circuit on placement `place`."""
    F = []
    for k in (0, 7, -1):
        F.append((f"del_cz[{k}]", f_del(t, "cz", k)))
        F.append((f"del_x[{k}]", f_del(t, "x", k)))
        F.append((f"rz_shift[{k}]", f_rz_shift(t, k, np.pi / 8)))
    for pos in (0.0, 0.5, 0.99):
        F.append((f"ins_czcz_ctrl_l0@{pos}", f_insert(t, pos, [("cz", (place[1], place[0]))] * 2)))
        F.append((f"ins_x_l0@{pos}", f_insert(t, pos, [("x", (place[0],))])))
        F.append((f"ins_xx_foreign@{pos}", f_insert(t, pos, [("x", (0,)), ("x", (0,))])))
        F.append((f"ins_x_l4@{pos}", f_insert(t, pos, [("x", (place[4],))])))
    F.append(("cz_retarget_l0_l2[0]", f_cz_retarget(t, 0, (place[0], place[2]))))
    F.append(("cz_retarget_l0_l2[-1]", f_cz_retarget(t, -1, (place[0], place[2]))))
    F.append(("measure_swap_bits", f_measure(t, "swap_bits", place)))
    F.append(("measure_wrong_qubit", f_measure(t, "wrong_qubit", place)))
    for k in (0, 3, -1):
        F.append((f"drop_if[{k}]", f_if(t, k, "drop")))
        F.append((f"flip_if[{k}]", f_if(t, k, "flip")))
        F.append((f"neg_rz_in_if[{k}]", f_if(t, k, "neg_rz")))
    return [(n, c) for n, c in F if c is not None]


# ============================================================================================ main
def main():
    t0 = time.time()
    import qiskit.qasm3 as Q3
    c, csha = L.registration()
    for rel in c["hardware_package"]["hardened_audit"]["files"]:
        assert L.sha256_file(os.path.join(L.R6, rel)) == c["pins"][rel], rel
    sys.path.insert(0, os.path.join(L.R6, PKG))
    CLI = L.load_sut(f"{PKG}/referee_isa_audit.py", "referee_isa_audit_sut")
    A = CLI.A
    assert L.sha256_file(A.__file__) == c["pins"][f"{PKG}/isa_audit.py"]
    assert L.sha256_file(CLI.C.__file__) == c["pins"][f"{PKG}/common.py"]
    cfg = A.load_config(os.path.join(L.R6, PKG, "audit_config.json"))
    reg = CLI.Registration(L.REG_PATH, csha)
    reg_mod = CLI.registered_audit_for(reg)
    specs = CLI.load_specs(SEALED, reg)                       # in memory only (SUT reads the sealed map)
    texts = CLI.delivered_texts(reg)                           # 13 delivered + CALA..CALD (pinned)
    roles = {p["id"]: p["role"] for j in c["jobs"] for p in j["pubs"]}
    pre = {p["id"]: dict(text=open(os.path.join(L.R6, p["circuit"])).read(), cell=int(p["expected_cell"]))
           for p in c["calibration_prejob"]["pubs"]}
    bk = backend()
    pinned_law = {cid: L.law_of_text(txt) for cid, txt in texts.items()}
    pinned_law.update({cid: L.law_of_text(v["text"]) for cid, v in pre.items()})
    pinref = {}

    def pin(cid):
        if cid not in pinref:
            if cid in pre:
                sp = dict(role="cal", pattern_cell=pre[cid]["cell"])
                pinref[cid] = (A.PinnedRef(pre[cid]["text"], cfg, sp), sp)
            else:
                pinref[cid] = (A.PinnedRef(texts[cid], cfg, specs[cid]), specs[cid])
        return pinref[cid]

    def audit(cid, isa_text, place, registered=True):
        pr, sp = pin(cid)
        r = A.audit_circuit(isa_text, pr, sp, list(place), cfg, reg_mod if (registered and cid not in pre) else None)
        return r

    # ---------------- (1) benign transpile variants: jobs A, B (CLI) and PRE (audit_circuit)
    if os.path.exists(SCR):
        shutil.rmtree(SCR)
    os.makedirs(SCR)
    benign = dict(n=0, alarms=0, failed={}, by_job={}, id_gate_variants=0)
    isa_cache = {}
    for place_name, place in ((("delivery", DELIV_PLACE), ("alt", ALT_PLACE)) if PART == "benign" else ()):
        for level in (0, 1):
            for seed in (1, 2):
                for jn in ("A", "B"):
                    d = os.path.join(SCR, f"{place_name}_{level}_{seed}_{jn}")
                    os.makedirs(d)
                    ids = [p["id"] for j in c["jobs"] if j["name"] == jn for p in j["pubs"]]
                    for cid in ids:
                        key = (cid, place_name, level, seed)
                        if key not in isa_cache:
                            isa_cache[key] = transpile5(logical5(texts[cid]), bk, place, level, seed)
                        with open(os.path.join(d, f"{cid}.qasm"), "w") as fh:
                            fh.write(Q3.dumps(isa_cache[key]))
                    sealed_res, public = CLI.run(jn, d, list(place), SEALED, os.path.join(L.R6, PKG, "audit_config.json"),
                                                 campaign_path=L.REG_PATH, campaign_sha256=csha)
                    benign["n"] += public["n_circuits"]
                    benign["alarms"] += public["n_alarm"]
                    for k, v in public["failed_checks"].items():
                        benign["failed"][k] = benign["failed"].get(k, 0) + v
                    bj = benign["by_job"].setdefault(jn, dict(n=0, alarm=0, verdicts={}))
                    bj["n"] += public["n_circuits"]
                    bj["alarm"] += public["n_alarm"]
                    bj["verdicts"][public["verdict"]] = bj["verdicts"].get(public["verdict"], 0) + 1
                    shutil.rmtree(d)
                for cid, v in pre.items():
                    tq = transpile5(logical5(v["text"]), bk, place, level, seed)
                    isa_cache[(cid, place_name, level, seed)] = tq
                    r = audit(cid, Q3.dumps(tq), place)
                    benign["n"] += 1
                    benign["alarms"] += int(not r["ok_required"])
                    bj = benign["by_job"].setdefault("PRE", dict(n=0, alarm=0))
                    bj["n"] += 1
                    bj["alarm"] += int(not r["ok_required"])
                    for k, ok in r["checks"].items():
                        if not ok:
                            benign["failed"][k] = benign["failed"].get(k, 0) + 1
    if PART == "benign":
        benign["id_gate_variants"] = sum("id" in t.count_ops() for t in isa_cache.values())
        benign["n_isa_variants"] = len(isa_cache)
        benign["law_max_tvd_own_isa_vs_pinned"] = max(L.tvd(L.law_of_qc(t), pinned_law[k[0]])
                                                      for k, t in isa_cache.items())
    print("benign", json.dumps(benign), time.time() - t0, flush=True)

    # ---------------- (2) ISA fault sweep (opt level 1, seed 1, both placements for a role sample)
    sample = {}
    for cid, r in roles.items():
        sample.setdefault(r, []).append(cid)
    tg = sorted(sample["target"])
    circuits_all = sample["kat"] + sample["kf"] + tg[:4] + sorted(sample["cal"]) + list(pre)
    circuits = dict(faults1=sample["kat"] + sample["kf"] + tg[:4], faults2=sorted(sample["cal"]) + list(pre)).get(PART, [])
    rows = []
    for cid in circuits:
        role = "prejob" if cid in pre else roles[cid]
        for place_name, place in (("delivery", DELIV_PLACE), ("alt", ALT_PLACE)):
            if place_name == "alt" and role == "target":
                continue
            t = isa_cache.get((cid, place_name, 1, 1))
            if t is None:
                t = transpile5(logical5(texts[cid] if cid not in pre else pre[cid]["text"]), bk, place, 1, 1)
            for fname, ft in faults_for(t, place):
                txt = Q3.dumps(ft)
                P = L.law_of_qc(ft)
                law_changed = L.tvd(P, pinned_law[cid]) > 1e-9
                st = own_structure(ft, place)
                harmful = law_changed or st["viol"]
                r = audit(cid, txt, place)
                reg_alarm = (r["checks"].get("R_registered") is False) or (r["checks"].get("C1_cz_count") is False)
                rows.append(dict(role=role, place=place_name, fault=re.sub(r"\[.*|@.*", "", fname), harmful=harmful,
                                 law_changed=law_changed, placement_violation=st["viol"], alarm=not r["ok_required"],
                                 registered_only_alarm=bool(reg_alarm),
                                 failed=[k for k, v in r["checks"].items() if not v]))
        print(cid[:0] + role, len(rows), time.time() - t0, flush=True)

    # ---------------- (3) wrong circuit under an ID (operator mapping fault) and placement faults
    wrong = []
    kfid = sample["kf"][0]

    def wc(cid, other, place=DELIV_PLACE):
        src = texts[other] if other in texts else pre[other]["text"]
        t = transpile5(logical5(src), bk, place, 1, 1)
        P = L.law_of_qc(t)
        r = audit(cid, Q3.dumps(t), place)
        wrong.append(dict(kind="wrong_circuit", role=("prejob" if cid in pre else roles[cid]),
                          other_role=("prejob" if other in pre else roles[other]),
                          law_changed=L.tvd(P, pinned_law[cid]) > 1e-9, alarm=not r["ok_required"],
                          failed=[k for k, v in r["checks"].items() if not v]))
    for i in range(len(tg) if PART == "wrong" else 0):
        wc(tg[i], tg[(i + 1) % len(tg)])
    k1, k2 = sample["kat"]
    if PART != "wrong":
        circuits_all = []
    cals = sorted(sample["cal"])
    if PART == "wrong":
        wc(k1, k2)
        wc(k2, k1)
        wc(k1, tg[0])
        wc(kfid, "KF0")
        wc("KF0", kfid)
        wc(kfid, tg[0])
        for i in range(len(cals)):
            wc(cals[i], cals[(i + 1) % len(cals)])
        wc("CALZ", "CALZXT")
        wc("CALZXT", "CALZ")
        wc("CALT", "CALZ")
        wc("CALZ", "CALT")
        wc("CALZ", cals[0])
    # placement faults: transpile on one embedding, audit against another / permuted roles
    for cid in circuits_all:
        src = texts[cid] if cid not in pre else pre[cid]["text"]
        qc = logical5(src)
        role = "prejob" if cid in pre else roles[cid]
        for kind, lay, audited in (("transpiled_alt_audited_delivery", ALT_PLACE, DELIV_PLACE),
                                   ("local0_local2_swapped", [4, 3, 2, 16, 23], DELIV_PLACE),
                                   ("local4_on_other_neighbour", [2, 3, 4, 16, 8], DELIV_PLACE),
                                   ("control_on_local0_routed", [3, 2, 4, 16, 23], DELIV_PLACE)):
            try:
                t = transpile5(qc, bk, lay, 1, 1)
            except Exception as e:                                    # noqa: BLE001
                wrong.append(dict(kind=kind, role=role, transpile_error=str(e)[:80]))
                continue
            st = own_structure(t, audited)
            P = L.law_of_qc(t) if len(set(st["names"])) else None
            r = audit(cid, Q3.dumps(t), audited)
            wrong.append(dict(kind=kind, role=role, law_changed=(P is not None and L.tvd(P, pinned_law[cid]) > 1e-9),
                              placement_violation=st["viol"], alarm=not r["ok_required"],
                              failed=[k for k, v in r["checks"].items() if not v]))
    # forbidden optimisation levels 2 / 3 (registration: level 0 or 1 only, CZ count unchanged)
    for cid in (circuits_all if PART == "wrong" else []):
        src = texts[cid] if cid not in pre else pre[cid]["text"]
        role = "prejob" if cid in pre else roles[cid]
        n_cz_pin = own_structure(transpile5(logical5(src), bk, DELIV_PLACE, 0, 1), DELIV_PLACE)["n_cz"]
        for lvl in (2, 3):
            t = transpile5(logical5(src), bk, DELIV_PLACE, lvl, 1)
            st = own_structure(t, DELIV_PLACE)
            P = L.law_of_qc(t)
            r = audit(cid, Q3.dumps(t), DELIV_PLACE)
            lc = L.tvd(P, pinned_law[cid]) > 1e-9
            wrong.append(dict(kind=f"opt_level_{lvl}", role=role, law_changed=lc,
                              placement_violation=st["viol"] or st["n_cz"] != n_cz_pin, alarm=not r["ok_required"],
                              cz_changed=st["n_cz"] != n_cz_pin, failed=[k for k, v in r["checks"].items() if not v]))
    # ---------------- (4) CLI end-to-end on whole faulty jobs + registration refusal (fix 4)
    e2e = {}
    for jn, fault in ((("A", "kf_del_cz"), ("B", "two_targets_swapped"), ("A", "cal_pattern_swap"), ("B", "honest"))
                      if PART == "wrong" else ()):
        d = os.path.join(SCR, f"e2e_{jn}_{fault}")
        os.makedirs(d)
        ids = [p["id"] for j in c["jobs"] if j["name"] == jn for p in j["pubs"]]
        isa = {cid: transpile5(logical5(texts[cid]), bk, DELIV_PLACE, 1, 1) for cid in ids}
        if fault == "kf_del_cz":
            isa[kfid] = f_del(isa[kfid], "cz", 5)
        if fault == "two_targets_swapped":
            a, b = [x for x in ids if roles[x] == "target"][:2]
            isa[a], isa[b] = isa[b], isa[a]
        if fault == "cal_pattern_swap":
            isa["CALA"], isa["CALB"] = isa["CALB"], isa["CALA"]
        for cid, tq in isa.items():
            with open(os.path.join(d, f"{cid}.qasm"), "w") as fh:
                fh.write(Q3.dumps(tq))
        _, public = CLI.run(jn, d, DELIV_PLACE, SEALED, os.path.join(L.R6, PKG, "audit_config.json"),
                            campaign_path=L.REG_PATH, campaign_sha256=csha)
        e2e[f"{jn}:{fault}"] = dict(verdict=public["verdict"], n_alarm=public["n_alarm"],
                                    failed_checks=public["failed_checks"])
        shutil.rmtree(d)
    refusals = {}
    for nm, kw in ((("wrong_sha", dict(campaign_path=L.REG_PATH, campaign_sha256="0" * 64)),
                    ("no_sha", dict(campaign_path=L.REG_PATH, campaign_sha256=None))) if PART == "wrong" else ()):
        try:
            CLI.run("A", SCR, DELIV_PLACE, SEALED, os.path.join(L.R6, PKG, "audit_config.json"), **kw)
            refusals[nm] = "ACCEPTED"
        except SystemExit as e:
            refusals[nm] = "REFUSED: " + str(e)[:80]
    shutil.rmtree(SCR)
    # ---------------- aggregate
    agg = {}
    for r in rows:
        a = agg.setdefault(f"{r['role']}|{r['fault']}", dict(n=0, harmful=0, harmful_missed=0, alarm=0,
                                                              harmless_alarm=0, registered_only_alarm_on_harmful=0))
        a["n"] += 1
        a["harmful"] += r["harmful"]
        a["alarm"] += r["alarm"]
        a["harmful_missed"] += int(r["harmful"] and not r["alarm"])
        a["harmless_alarm"] += int((not r["harmful"]) and r["alarm"])
        a["registered_only_alarm_on_harmful"] += int(r["harmful"] and r["registered_only_alarm"])
    by_role = {}
    for r in rows:
        b = by_role.setdefault(r["role"], dict(n=0, harmful=0, missed=0, registered_only_caught=0))
        b["n"] += 1
        b["harmful"] += r["harmful"]
        b["missed"] += int(r["harmful"] and not r["alarm"])
        b["registered_only_caught"] += int(r["harmful"] and r["registered_only_alarm"])
    wagg = {}
    for w in wrong:
        k = f"{w['kind']}|{w['role']}"
        a = wagg.setdefault(k, dict(n=0, law_changed=0, placement_violation=0, alarm=0, missed_harmful=0,
                                    transpile_error=0))
        a["n"] += 1
        if "transpile_error" in w:
            a["transpile_error"] += 1
            continue
        h = w.get("law_changed", False) or w.get("placement_violation", False)
        a["law_changed"] += int(w.get("law_changed", False))
        a["placement_violation"] += int(w.get("placement_violation", False))
        a["alarm"] += int(w["alarm"])
        a["missed_harmful"] += int(h and not w["alarm"])
    out = dict(part=PART, registration_sha256=csha, backend=dict(n_qubits=30, edges=len(EDGES), placements=[DELIV_PLACE, ALT_PLACE]),
               benign=benign, n_fault_rows=len(rows), n_harmful=sum(r["harmful"] for r in rows),
               n_harmful_missed=sum(int(r["harmful"] and not r["alarm"]) for r in rows),
               n_harmless=sum(not r["harmful"] for r in rows),
               n_harmless_alarm=sum(int((not r["harmful"]) and r["alarm"]) for r in rows),
               n_harmful_caught_by_registered_checks_only=sum(int(r["harmful"] and r["registered_only_alarm"])
                                                               for r in rows),
               by_role=by_role, by_fault=agg, wrong_and_placement=wagg,
               wrong_missed_harmful=sum(a["missed_harmful"] for a in wagg.values()),
               e2e=e2e, refusals=refusals, seconds=time.time() - t0)
    L.dumpj(out, os.path.join(L.OUT, f"t6_isa_audit_{PART}.json"))
    print(json.dumps({k: v for k, v in out.items() if k not in ("by_fault",)}, indent=1)[:6000])


if __name__ == "__main__":
    main()
