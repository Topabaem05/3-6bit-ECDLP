"""e9_h8_tools.py -- V-eval3 H8 (tools): own tests of the pinned user tools.
  A. operator/export_shots.py: row order and row-wise ca/cb join on synthetic qiskit SamplerPubResult objects with
     known rows; refusals (mis-paired metadata, missing metadata, wrong register names, wrong width, unequal shots,
     wrong ID order); a real qiskit-aer SamplerV2 run through prepare_pubs whose cb register re-measures the qubits
     of ca (every correctly joined row must have u == v).
  B. referee decisions: X3 gate_decision and X4 referee_v4.job_b_validity / campaign_referee on synthetic decodes
     (all combinations of KAT verdicts x canary x KF alarm x order guard x completeness) vs own expected table.
  C. budget: next_job_cap vs the registered rolling-cap rule.
Synthetic sealed maps use RANDOM keys, live only in the scratch directory and are deleted.
Usage: python -I e9_h8_tools.py SCRATCH_DIR
"""
import base64
import importlib.util
import itertools
import json
import os
import shutil
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_export(scratch):
    from qiskit.primitives.containers import BitArray, DataBin, PrimitiveResult, SamplerPubResult
    EX = load("x3_export", os.path.join(L.W10, "operator", "export_shots.py"))
    camp_p = os.path.join(L.W11, "campaign_v4.json")
    camp = L.loadj(camp_p)
    ids = EX.pub_ids(camp_p, "A")
    shots = {p["id"]: p["shots"] for p in [j for j in camp["jobs"] if j["name"] == "A"][0]["pubs"]}
    rng = np.random.default_rng(L.seed_of("h8export"))
    exp = {}

    def mk(cid, u, v, md=True, na="ca", nb="cb", wa=4):
        A = BitArray(u.astype(np.uint8).reshape(-1, 1), wa)
        B = BitArray(v.astype(np.uint8).reshape(-1, 1), 4)
        data = DataBin(**{na: A, nb: B})
        return SamplerPubResult(data, metadata={"circuit_metadata": {"id": cid}} if md else {})

    pubs = []
    for cid in ids:
        u = rng.integers(0, 16, shots[cid])
        v = rng.integers(0, 16, shots[cid])
        exp[cid] = 16 * u + v
        pubs.append(mk(cid, u, v))
    res = {}
    out = os.path.join(scratch, "h8_shots_A.json")
    EX.export_shots(PrimitiveResult(pubs), ids, out, "A", campaign_path=camp_p, require_metadata_id=True)
    f = L.loadj(out)
    ok = all(np.array_equal(np.frombuffer(base64.b64decode(r["cells_b64"]), np.uint8).astype(int), exp[r["id"]])
             for r in f["pubs"])
    res["row_order_and_join_exact"] = ok and [r["id"] for r in f["pubs"]] == ids

    def refuse(name, fn):
        try:
            fn()
            res[name] = "NOT refused"
        except Exception as ex:  # noqa
            res[name] = "refused: " + type(ex).__name__

    sw = list(pubs)
    sw[0], sw[1] = sw[1], sw[0]
    refuse("refuse_mispaired_metadata", lambda: EX.export_shots(PrimitiveResult(sw), ids, out, "A", campaign_path=camp_p,
                                                                require_metadata_id=True))
    nomd = [mk(cid, exp[cid] >> 4, exp[cid] & 15, md=False) for cid in ids]
    refuse("refuse_missing_metadata_when_required", lambda: EX.export_shots(PrimitiveResult(nomd), ids, out, "A",
                                                                            campaign_path=camp_p, require_metadata_id=True))
    badn = [mk(cid, exp[cid] >> 4, exp[cid] & 15, na="c0", nb="c1") for cid in ids]
    refuse("refuse_wrong_register_names", lambda: EX.export_shots(PrimitiveResult(badn), ids, out, "A",
                                                                  campaign_path=camp_p, require_metadata_id=True))
    badw = [mk(cid, exp[cid] >> 4, exp[cid] & 15, wa=5) for cid in ids]
    refuse("refuse_wrong_width", lambda: EX.export_shots(PrimitiveResult(badw), ids, out, "A", campaign_path=camp_p,
                                                         require_metadata_id=True))
    uneq = list(pubs)
    c0 = ids[0]
    uneq[0] = SamplerPubResult(DataBin(ca=BitArray((exp[c0] >> 4)[:-1].astype(np.uint8).reshape(-1, 1), 4),
                                       cb=BitArray((exp[c0] & 15).astype(np.uint8).reshape(-1, 1), 4)),
                               metadata={"circuit_metadata": {"id": c0}})
    refuse("refuse_unequal_shots", lambda: EX.export_shots(PrimitiveResult(uneq), ids, out, "A", campaign_path=camp_p,
                                                           require_metadata_id=True))
    refuse("refuse_ids_not_registered_order", lambda: EX.export_shots(PrimitiveResult(pubs), ids[::-1], out, "A",
                                                                      campaign_path=camp_p, require_metadata_id=True))
    # real Aer SamplerV2 run: cb re-measures the qubits measured into ca  -> u == v on every joined row
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit_aer.primitives import SamplerV2
    circs = {}
    for n, cid in enumerate(ids):
        q = QuantumRegister(4)
        ca, cb = ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
        qc = QuantumCircuit(q, ca, cb)
        for i in range(4):
            qc.ry(0.4 + 0.3 * i + 0.1 * n, i)
        for i in range(4):
            qc.measure(i, ca[i])
        for i in range(4):
            qc.measure(i, cb[i])
        circs[cid] = qc
    pubs2, ids2 = EX.prepare_pubs(camp_p, "A", circs)
    r = SamplerV2(seed=L.seed_of("h8aer") % 2 ** 31).run(pubs2).result()
    out2 = os.path.join(scratch, "h8_shots_A_aer.json")
    EX.export_shots(r, ids2, out2, "A", campaign_path=camp_p, require_metadata_id=True)
    f2 = L.loadj(out2)
    eq = 0
    tot = 0
    flags = 0
    for rec in f2["pubs"]:
        x = np.frombuffer(base64.b64decode(rec["cells_b64"]), np.uint8).astype(int)
        eq += int(np.sum((x >> 4) == (x & 15)))
        tot += len(x)
        flags += int(L.order_guard_flags(x.reshape(1, -1))[0])
    res["aer_samplerv2_rows_joined_u_equals_v"] = f"{eq}/{tot}"
    res["aer_samplerv2_metadata_checked"] = all(rec["metadata_id_checked"] for rec in f2["pubs"])
    res["aer_samplerv2_order_guard_flags"] = flags
    res["aer_samplerv2_shots_as_registered"] = all(rec["n"] == shots[rec["id"]] for rec in f2["pubs"])
    return res


def test_referee(scratch):
    RF = load("x3_referee", os.path.join(L.W10, "referee", "referee.py"))
    R4 = load("x4_referee_v4", os.path.join(L.W11, "referee_v4.py"))
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    jobs = {j["name"]: j for j in camp["jobs"]}
    rng = np.random.default_rng(L.seed_of("h8ref"))
    kat_ids = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kat"]
    tgt_ids = [p["id"] for p in jobs["B"]["pubs"] if p["role"] == "target"]
    kf_id = [p["id"] for p in jobs["A"]["pubs"] if p["role"] == "kf"][0]
    sealed = {"circuits": {}}
    kk = list(rng.permutation([2, 3]))
    for c, k in zip(kat_ids, kk):
        sealed["circuits"][c] = dict(role="kat", key=int(k))
    for c, k in zip(tgt_ids, rng.permutation(10) + 1):
        sealed["circuits"][c] = dict(role="target", key=int(k))
    sealed["circuits"][kf_id] = dict(role="kf", key=None)
    sp = os.path.join(scratch, "h8_synthetic_sealed.json")
    L.dumpj(sealed, sp)
    VERD = {"PASS": lambda k: k, "SWAP": lambda k: L.INV[k], "PIPE": lambda k: [x for x in L.KEYS if x not in (k, L.INV[k])][0],
            "NOTC": lambda k: 0}

    def decode(job, kat_v, canary, kf_alarm, og_role, complete, tgt_cert=None):
        tables = {}
        for p in jobs[job]["pubs"]:
            c = p["id"]
            t = dict(role=p["role"], status="ANALYZED", certified=False, cert_key=0, d_hat=1, rule_s_certified_before_guard=False, order_guard=dict(flag=False))
            if p["role"] == "kat":
                ck = VERD[kat_v[kat_ids.index(c)]](sealed["circuits"][c]["key"])
                t.update(certified=ck != 0, cert_key=ck)
            if p["role"] == "target" and tgt_cert is not None:
                ck = tgt_cert[c]
                t.update(certified=ck != 0, cert_key=ck)
            if og_role and p["role"] == og_role:
                t["order_guard"] = dict(flag=True)
            tables[c] = t
        flags = dict(complete=complete, canary_present=True, canary_ok=canary, kf_present=True, kf_alarm=kf_alarm,
                     kf_reasons=["KF_INDEPENDENCE_REJECT"] if kf_alarm else [],
                     n_order_guard_flags=int(bool(og_role)), order_guard_flagged_roles=[og_role] if og_role else [])
        return dict(job=job, tables=tables, job_flags=flags, calibration={})

    n = mism = 0
    for kv in itertools.product(VERD, repeat=2):
        for canary, kfa, og, comp in itertools.product([True, False], [False, True], [None, "cal", "kat"], [True, False]):
            d = decode("A", kv, canary, kfa, og, comp)
            kr = RF.referee_kat(d, sp, camp)
            g = RF.gate_decision(d, kr, camp)
            stop = (not comp) or (not canary) or any(v in ("SWAP", "PIPE") for v in kv) or kfa or bool(og)
            want = "STOP" if stop else ("RUN_B" if all(v == "PASS" for v in kv) else "STOP")
            n += 1
            mism += int(g["action"] != want)
    out = dict(gate_cases=n, gate_mismatches=mism)
    n = mism = 0
    for kv in itertools.product(VERD, repeat=2):
        for canary, kfa, og, comp in itertools.product([True, False], [False, True], [None, "cal", "kat", "target"],
                                                       [True, False]):
            d = decode("B", kv, canary, kfa, og, comp)
            kr = RF.referee_kat(d, sp, camp)
            v = R4.job_b_validity(d, kr, camp)
            inval = (not comp) or (not canary) or any(x in ("SWAP", "PIPE", "NOTC") for x in kv) or kfa or \
                (og is not None and og != "target")
            n += 1
            mism += int((v["validity"] == "INVALID") != inval)
    out.update(job_b_cases=n, job_b_mismatches=mism)
    # full campaign walk: random target outcomes
    n = mism = 0
    for trial in range(400):
        kvA = tuple(rng.choice(list(VERD), 2, p=[0.7, 0.1, 0.1, 0.1]))
        kvB = tuple(rng.choice(list(VERD), 2, p=[0.7, 0.1, 0.1, 0.1]))
        tc = {}
        for c in tgt_ids:
            k = sealed["circuits"][c]["key"]
            r = rng.random()
            tc[c] = k if r < 0.8 else (0 if r < 0.9 else [x for x in L.KEYS if x != k][rng.integers(9)])
        dA = decode("A", kvA, True, False, None, True)
        dB = decode("B", kvB, True, bool(rng.random() < 0.1), None, True, tgt_cert=tc)
        res = R4.campaign_referee({"A": dA, "B": dB}, sp, camp)
        if not all(v == "PASS" for v in kvA):
            want = "no-conclusion"
        else:
            inval = any(v != "PASS" for v in kvB) or dB["job_flags"]["kf_alarm"]
            nok = sum(tc[c] == sealed["circuits"][c]["key"] for c in tgt_ids)
            nf = sum(tc[c] not in (0, sealed["circuits"][c]["key"]) for c in tgt_ids)
            want = "no-conclusion" if inval else ("failure-false-certification" if nf else
                                                  ("success" if nok == 10 else ("partial" if nok else "no-conclusion")))
        n += 1
        mism += int(res["outcome"] != want)
    out.update(campaign_cases=n, campaign_mismatches=mism)
    os.remove(sp)
    return out


def test_budget():
    B = load("x3_budget", os.path.join(L.W10, "budget", "budget.py"))
    camp = L.loadj(os.path.join(L.W11, "campaign_v4.json"))
    rows = []
    for UA in (10.0, 60.2, 133.0, 138.0, 139.0, 200.0, 340.0):
        r = B.next_job_cap(camp, "B", UA, 5.0)
        registered = None if UA > 133 + 5 else min(336, int(480 - UA - 5))
        rows.append(dict(U_A=UA, tool_cap=r["cap_s"], tool_stop=r["stop"], registered_rule_cap=registered,
                         total_le_limit=UA + r["cap_s"] <= 480))
    return dict(rolling=rows, tool_matches_registered_when_A_honoured_cap=all(
        r["registered_rule_cap"] == r["tool_cap"] for r in rows if r["U_A"] <= 138),
        tool_total_never_exceeds_limit=all(r["total_le_limit"] for r in rows))


def main():
    scratch = sys.argv[1]
    os.makedirs(scratch, exist_ok=True)
    t0 = time.time()
    out = dict(export=test_export(scratch))
    print(out["export"], flush=True)
    out["referee"] = test_referee(scratch)
    print(out["referee"], flush=True)
    out["budget"] = test_budget()
    print(out["budget"], flush=True)
    for f in ("h8_shots_A.json", "h8_shots_A_aer.json"):
        p = os.path.join(scratch, f)
        if os.path.exists(p):
            os.remove(p)
    out["wall_s"] = time.time() - t0
    L.dumpj(out, os.path.join(L.V3, "out", "e9_h8_tools.json"))


if __name__ == "__main__":
    main()
