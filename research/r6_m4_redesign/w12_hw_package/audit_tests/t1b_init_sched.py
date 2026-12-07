"""t1b_init_sched.py -- two transpiler settings that t1 does not cover (primary snapshot, 17 circuits):
  qiz_true_O1 / qiz_true_O3 : qubits_initially_zero=True (qiskit's default; the registration requires False).  The
                              law with |0..0> input may stay the same while the instrument for other inputs changes.
  sched_alap_O1             : scheduling_method='alap' (explicit delay instructions in the ISA circuit), if qiskit
                              supports it with control flow; otherwise recorded as unsupported.
Output: out/t1b_init_sched.json (aggregates; no IDs)
Run: OMP_NUM_THREADS=1 /Users/topamini/code/양자연구/.venv/bin/python -I t1b_init_sched.py [workers]
"""
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import hwmodel as H  # noqa: E402
import isa_audit as A  # noqa: E402
import runner as RN  # noqa: E402

SEED = 20261207


def task(name):
    import qiskit.qasm3 as Q3
    from qiskit import transpile
    cfg = A.load_config()
    reg = C.registered_audit()
    e = RN.circuits()[name]
    si = RN.snapshot(SEED)
    phys = si["ranked"][0]["phys"]
    qc = RN.loaded(name)
    rows = []
    for var, kw in (("qiz_true_O1", dict(optimization_level=1, qubits_initially_zero=True)),
                    ("qiz_true_O3", dict(optimization_level=3, qubits_initially_zero=True)),
                    ("sched_alap_O1", dict(optimization_level=1, qubits_initially_zero=False, scheduling_method="alap"))):
        try:
            isa = transpile(qc, backend=si["backend"], initial_layout=H.initial_layout_for(qc, phys), seed_transpiler=11,
                            **kw)
            txt = Q3.dumps(isa)
        except Exception as ex:      # noqa: BLE001
            rows.append(dict(variant=var, role=e["role"], key=e["key"], unsupported=f"{type(ex).__name__}: {ex}"[:160]))
            continue
        r = RN.run_audit(txt, name, phys, cfg, reg, e)
        r.update(variant=var, role=e["role"], key=e["key"], n_delay=txt.count("delay["))
        rows.append(r)
    return rows


def main():
    nw = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    t0 = time.time()
    with Pool(nw) as pool:
        rows = [x for rr in pool.map(task, RN.names()) for x in rr]
    summ = {}
    for r in rows:
        s = summ.setdefault(r["variant"], dict(n=0, unsupported=0, registered_alarm=0, hardened_alarm=0,
                                               law_changed=0, check_fail={}, max_delays=0))
        s["n"] += 1
        if "unsupported" in r:
            s["unsupported"] += 1
            s["unsupported_msg"] = r["unsupported"]
            continue
        s["registered_alarm"] += bool(r["alarm_registered"])
        s["hardened_alarm"] += not r["ok_required"]
        s["law_changed"] += bool(r["gt"].get("law_changed"))
        s["max_delays"] = max(s["max_delays"], r["n_delay"])
        for c, v in r["checks"].items():
            if not v:
                s["check_fail"][c] = s["check_fail"].get(c, 0) + 1
    by_role = {}
    for r in rows:
        if "unsupported" in r:
            continue
        k = f"{r['variant']}|{r['role']}"
        b = by_role.setdefault(k, dict(n=0, hardened_alarm=0, s_fail=0, registered_alarm=0))
        b["n"] += 1
        b["hardened_alarm"] += not r["ok_required"]
        b["s_fail"] += r["checks"].get("S_instrument") is False
        b["registered_alarm"] += bool(r["alarm_registered"])
    out = dict(purpose="qubits_initially_zero=True and scheduled (delay) ISA circuits", summary=summ, by_role=by_role,
               note="no IDs", sec=round(time.time() - t0, 1))
    C.dumpj(out, os.path.join(C.OUT, "t1b_init_sched.json"))
    print(summ, "\n", by_role)


if __name__ == "__main__":
    main()
