"""runner.py -- shared task machinery for t1 (baseline + benign variations) and t2 (fault injection).

A task = (snapshot seed, circuit name, list of variant specs).  The worker builds the snapshot backend, applies the
T5 placement rule, loads the delivered circuit with qiskit.qasm3.loads (operator path), transpiles it to the chosen
placement (optimization_level 1, qubits_initially_zero=False) as the BASELINE ISA, then produces every variant
(benign transpiler setting, benign ISA edit, ISA-level fault, compile-level fault, placement fault), exports it with
qiskit.qasm3.dumps (or the own emitter for edited programs) and runs:
  * the registered audit (vendor copy, sha256 = campaign pin) and the own hardened checks (isa_audit.audit_circuit);
  * ground truth from a THIRD simulator (X1's w8lib.sv_p256, read-only) on the variant's program: law changed?
    noiseless rule-S v3 limit key wrong?  product law broken (KF)?  pattern cell lost (CAL)?
Rows carry role, key, family, variant -- never the file ID.  Circuit names are resolved to IDs only inside the worker.
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import faults as F  # noqa: E402
import hwmodel as H  # noqa: E402
import isa_audit as A  # noqa: E402

G = (1, 3)
_CACHE = {}


def circuits():
    """In-memory list of the 17 audited circuits: name (role:key or CAL name, NOT the ID) -> entry."""
    if "circ" in _CACHE:
        return _CACHE["circ"]
    camp = C.campaign()
    truth = C.sealed_truth()
    texts = C.delivered_texts()
    out = {}
    for cid, v in truth.items():
        name = f"{v['role']}:{v['key']}" if v["key"] is not None else v["role"]
        out[name] = dict(cid=cid, role=v["role"], key=v["key"], Q=v["Q"], text=texts[cid],
                         spec=dict(role=v["role"], key=v["key"]))
    for nm, t in C.cal_texts().items():
        out[nm] = dict(cid=nm, role="cal", key=None, Q=None, text=t,
                       spec=dict(role="cal", pattern_cell=C.pattern_cell(camp["calibration"]["patterns"][nm])),
                       pattern=camp["calibration"]["patterns"][nm])
    _CACHE["circ"] = out
    return out


def names(roles=None):
    c = circuits()
    return sorted([n for n, e in c.items() if roles is None or e["role"] in roles],
                  key=lambda n: ({"target": 0, "kat": 1, "kf": 2, "cal": 3}[c[n]["role"]], c[n]["key"] or 0, n))


def snapshot(seed):
    if ("snap", seed) not in _CACHE:
        snap = H.make_snapshot(seed)
        be = H.backend_from_snapshot(snap)
        cal = H.read_calibration(be, snap["faulty_qubits"])
        progs = [A.parse_qasm3(e["text"]) for e in circuits().values() if e["role"] != "cal"]
        ranked, n_emb, excl = H.layout_rule(cal, H.circuit_usage(progs))
        _CACHE[("snap", seed)] = dict(snap=snap, backend=be, cal=cal, ranked=ranked, n_emb=n_emb, excl=excl)
    return _CACHE[("snap", seed)]


def pinned(name, cfg):
    if ("pin", name) not in _CACHE:
        e = circuits()[name]
        _CACHE[("pin", name)] = A.PinnedRef(e["text"], cfg, e["spec"])
    return _CACHE[("pin", name)]


def loaded(name):
    if ("qc", name) not in _CACHE:
        import qiskit.qasm3 as Q3
        _CACHE[("qc", name)] = Q3.loads(circuits()[name]["text"])
    return _CACHE[("qc", name)]


def w8lib():
    if "w8" not in _CACHE:
        prov = C.loadj(os.path.join(C.VENDOR, "PROVENANCE.json"))
        rel = "w8_hdirect/w8lib.py"
        if C.W8 not in sys.path:
            sys.path.append(C.W8)
        _CACHE["w8"] = C.load_mod(os.path.join(C.R6, rel), "w8lib_w12", prov["read_only_inputs"][rel]["sha256"])
    return _CACHE["w8"]


def to_w8_ops(prog, placement):
    """ISA Program -> X1 w8lib local ops (rz/sx/x/cz/measure/if-bit-true).  None if not representable."""
    qm = {int(p): i for i, p in enumerate(placement)}

    def conv(ops, inside):
        out = []
        for o in ops:
            if o[0] in ("barrier", "delay"):
                continue
            if o[0] == "g":
                if any(q not in qm for q in o[3]):
                    return None
                if o[1] == "id":
                    continue
                if o[1] == "rz":
                    out.append(("rz", qm[o[3][0]], float(o[2][0])))
                elif o[1] in ("sx", "x"):
                    out.append((o[1], qm[o[3][0]]))
                elif o[1] == "cz":
                    out.append(("cz", qm[o[3][0]], qm[o[3][1]]))
                else:
                    return None
            elif o[0] == "m" and not inside:
                if o[1] not in qm:
                    return None
                out.append(("measure", qm[o[1]], tuple(o[2])))
            elif o[0] == "if" and not inside:
                c = o[1]
                if c[0] != "bit" or c[3] != 1 or o[3]:
                    return None
                blk = conv(o[2], True)
                if blk is None:
                    return None
                out.append(("if", (c[1], c[2]), blk))
            else:
                return None
        return out
    return conv(prog.ops, False)


def ground_truth(prog, placement, entry, pin, own_law):
    """Third-simulator law of the variant and the danger flags.  Falls back to the own law if not representable."""
    W = w8lib()
    ops = to_w8_ops(prog, placement)
    src = "w8lib"
    try:
        if ops is None:
            raise ValueError("not representable")
        P = W.p256_to_uv(W.sv_p256(ops)).ravel()
    except Exception:      # noqa: BLE001
        P, src = own_law, "own"
    gt = dict(law_source=src)
    if P is None:
        gt.update(law_changed=None)
        return gt
    gt["law_changed"] = bool(A.tvd(P, pin.law) > 1e-9)
    gt["own_vs_third_tvd"] = float(A.tvd(P, own_law)) if own_law is not None and src == "w8lib" else None
    if entry["role"] in ("target", "kat"):
        d = entry["key"]
        rs = C.rule_s()
        lim = int(np.argmax(rs.f @ P)) + 1
        gt["limit_key"] = lim
        gt["wrong_limit_key"] = bool(lim != d)
        tv = {k: A.tvd(P, A.ideal_key_law(k)) for k in range(1, 11)}
        k2 = min(tv, key=tv.get)
        gt["implements_other_key_exactly"] = bool(k2 != d and tv[k2] < 1e-9)
        gt["implements_inverse_key"] = bool(k2 == pow(d, -1, 11) and tv[k2] < 1e-9 and k2 != d)
    elif entry["role"] == "kf":
        gt["product_broken"] = bool(A.product_tvd(P) > 1e-9)
    elif entry["role"] == "cal":
        gt["pattern_lost"] = bool(P[entry["spec"]["pattern_cell"]] < 1 - 1e-9)
        gt["modal_cell_is_pattern"] = bool(int(np.argmax(P)) == entry["spec"]["pattern_cell"])
    return gt


def transpile_variant(name, snapinfo, phys, level=1, seed=11, **kw):
    import qiskit.qasm3 as Q3
    t0 = time.perf_counter()
    isa = H.transpile_to(loaded(name), snapinfo["backend"], phys, level, seed, **kw)
    t1 = time.perf_counter()
    txt = Q3.dumps(isa)
    return isa, txt, t1 - t0, time.perf_counter() - t1


def ops_to_circuit(ops, pinned_phys=H.PINNED_PHYS):
    """W8 local ops -> qiskit circuit with qubit index = delivery physical qubit (same object qasm3.loads gives for
    the W8 emitter's text; checked in t2 against parse(emit) for every compile-level variant)."""
    from qiskit import ClassicalRegister, QuantumCircuit
    ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    used = set()
    for o in ops:
        if o[0] in ("rz", "sx", "x"):
            used.add(o[1])
        elif o[0] == "cz":
            used.update(o[1:3])
        elif o[0] == "measure":
            used.add(o[1])
        elif o[0] == "if":
            for g in o[2]:
                used.add(g[1])
    n = max(pinned_phys[q] for q in used) + 1
    qc = QuantumCircuit(n)
    qc.add_register(ca)
    qc.add_register(cb)
    reg = {"ca": ca, "cb": cb}

    def g(c, o):
        if o[0] == "rz":
            c.rz(o[2], pinned_phys[o[1]])
        elif o[0] in ("sx", "x"):
            getattr(c, o[0])(pinned_phys[o[1]])
        elif o[0] == "cz":
            c.cz(pinned_phys[o[1]], pinned_phys[o[2]])
        else:
            raise ValueError(o)
    for o in ops:
        if o[0] == "measure":
            qc.measure(pinned_phys[o[1]], reg[o[2][0]][o[2][1]])
        elif o[0] == "if":
            with qc.if_test((reg[o[1][0]][o[1][1]], 1)):
                for gg in o[2]:
                    g(qc, gg)
        else:
            g(qc, o)
    return qc


def transpile_ops(ops, snapinfo, phys, level=1, seed=11):
    """Compile-level variant: logical ops -> qiskit circuit (direct) -> transpile -> dumps.  Returns also whether
    the direct circuit equals the W8 emitter's text (exactness of the shortcut)."""
    import qiskit.qasm3 as Q3
    CH = C.compiler()
    text = CH.emit_qasm3(ops, CH.HEADER)
    qc = ops_to_circuit(ops)
    same = A.programs_equal(A.from_qiskit(qc), A.parse_qasm3(text))
    t0 = time.perf_counter()
    isa = H.transpile_to(qc, snapinfo["backend"], phys, level, seed)
    dt = time.perf_counter() - t0
    return isa, Q3.dumps(isa), dt, same


def run_audit(txt, name, phys, cfg, reg, entry, prog=None):
    pin = pinned(name, cfg)
    tim = {}
    t0 = time.perf_counter()
    r = A.audit_circuit(txt, pin, entry["spec"], phys, cfg, reg, tim)
    tim["total_s"] = time.perf_counter() - t0
    own_law = r["details"].pop("law", None)
    if prog is None:
        try:
            prog = A.parse_qasm3(txt)
        except A.AuditError:
            prog = None
    gt = ground_truth(prog, phys, entry, pin, own_law) if prog is not None else dict(law_changed=None)
    det = r["details"]
    row = dict(checks=r["checks"], ok_required=r["ok_required"], alarm_registered=r["alarm_registered"],
               alarm_cz_rule=r["alarm_cz_rule"], gt=gt, timing=tim,
               reg=dict(det.get("R", {})), tvd_expected=det.get("tvd_expected"), tvd_pinned=det.get("tvd_pinned"),
               instrument_dist=det.get("instrument_dist"), n_cz=det.get("struct", {}).get("n_cz"),
               errors={k: det[k] for k in ("parse_error", "sim_error", "instrument_error") if k in det})
    row["reg"].pop("key_nearest", None)
    return row
