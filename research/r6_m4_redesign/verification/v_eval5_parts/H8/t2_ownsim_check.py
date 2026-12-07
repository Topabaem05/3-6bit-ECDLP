"""t2_ownsim_check.py -- validate the own simulator / own ideal law on the registered circuits (ID-free outputs).

* own ideal law vs the pinned rule module's ideal_joint (comparison only)
* every registered delivered circuit (jobs A, B; pre-job; probes): own noiseless law; classes in memory only
  (target keys form a bijection onto 1..10; KAT keys = registered KAT key set; KF = product law with u = 0; CAL = point
  mass on the registered pattern cell; pre-job circuits point masses on their registered expected cells)
* own noiseless law vs qiskit-aer sampling (8,192 shots) for a subset (TVD within sampling noise)
Writes out/t2_ownsim_check.json (counts, maxima; no ID, no key per ID).
"""
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402
import ownsim as S  # noqa: E402


def load_pinned(rel, sha):
    p = os.path.join(L.R6, rel)
    raw = open(p, "rb").read()
    assert L.sha256_bytes(raw) == sha
    spec = importlib.util.spec_from_file_location("cmp_" + os.path.basename(rel)[:-3], p)
    m = importlib.util.module_from_spec(spec)
    exec(compile(raw, p, "exec"), m.__dict__)
    return m


def main():
    import qiskit.qasm3 as Q3
    c = L.loadj(L.REG)
    RS = load_pinned("w9_rules3/rule_s_v3.py", c["rule"]["module_sha256"])
    ideal_cmp = max(S.tvd(S.ideal_law(d), RS.ideal_joint(d, 4, 4, 11).ravel()) for d in range(1, 11))
    ideal = {d: S.ideal_law(d) for d in range(1, 11)}
    min_sep = min(S.tvd(ideal[a], ideal[b]) for a in ideal for b in ideal if a < b)
    man = L.loadj(os.path.join(L.R6, "w8_hdirect/qasm/manifest.json"))
    files = {}
    rows = man.get("circuits") or man.get("files") or man
    # manifest layout: find file per ID without assuming more than "<ID>.qasm" in w8_hdirect/qasm
    roles = {str(p["id"]): p["role"] for j in c["jobs"] for p in j["pubs"]}
    pats = c["calibration"]["patterns"]
    res = dict(target=[], kat=[], kf=[], cal=[])
    tv_targets, kat_keys, kf_rows, cal_ok = [], [], [], 0
    laws = {}
    for cid, role in roles.items():
        if role == "cal":
            path = os.path.join(L.R6, c["calibration"]["circuits"][cid])
        else:
            path = os.path.join(L.R6, "w8_hdirect/qasm", f"{cid}.qasm")
        P = S.law_of_qasm(open(path).read())
        laws[cid] = P
        if role in ("target", "kat"):
            dist = {d: S.tvd(P, ideal[d]) for d in ideal}
            d = min(dist, key=dist.get)
            tv = dist[d]
            second = sorted(dist.values())[1]
            if role == "target":
                tv_targets.append((d, tv, second))
            else:
                kat_keys.append((d, tv, second))
        elif role == "kf":
            u = np.arange(256) >> 4
            A = P.reshape(16, 16)
            prod = np.outer(A.sum(1), A.sum(0)).ravel()
            kf_rows.append(dict(mass_u0=float(P[u == 0].sum()), tvd_product=S.tvd(P, prod),
                                max_cell=float(P.max())))
        elif role == "cal":
            b = [int(x) for x in pats[cid]]
            cell = 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))
            cal_ok += int(abs(P[cell] - 1.0) < 1e-12)
    tkeys = sorted(d for d, _, _ in tv_targets)
    pre = c["calibration_prejob"]["pubs"]
    pre_ok = 0
    for p in pre:
        P = S.law_of_qasm(open(os.path.join(L.R6, p["circuit"])).read())
        pre_ok += int(abs(P[int(p["expected_cell"])] - 1.0) < 1e-12) if p["id"] != "KF0" else \
            int(abs(P[int(p["expected_cell"])] - 1.0) < 1e-12 or P[np.arange(256) >> 4 == 0].sum() > 1 - 1e-12)
    # Aer cross-check on a subset (5 circuits)
    from qiskit_aer import AerSimulator
    from qiskit import transpile
    sim = AerSimulator(method="statevector", seed_simulator=7)
    aer_tv = []
    for cid in list(roles)[:6]:
        role = roles[cid]
        path = os.path.join(L.R6, c["calibration"]["circuits"][cid]) if role == "cal" else \
            os.path.join(L.R6, "w8_hdirect/qasm", f"{cid}.qasm")
        qc = Q3.loads(open(path).read())
        t = transpile(qc, sim, optimization_level=0)
        cnt = sim.run(t, shots=8192).result().get_counts()
        emp = np.zeros(256)
        for k, n in cnt.items():
            bits = k.replace(" ", "")
            # qiskit count keys: registers in reverse order of declaration, each MSB first: "cb ca"
            parts = k.split()
            if len(parts) == 2:
                cb_s, ca_s = parts
            else:
                cb_s, ca_s = bits[:4], bits[4:]
            emp[16 * int(ca_s, 2) + int(cb_s, 2)] += n
        emp /= emp.sum()
        aer_tv.append(S.tvd(emp, laws[cid]))
    out = dict(time=L.now(),
               ideal_vs_pinned_ideal_joint_max_tvd=ideal_cmp, ideal_min_pairwise_tvd=min_sep,
               targets=dict(n=len(tv_targets), keys_form_bijection_1_10=tkeys == list(range(1, 11)),
                            max_tvd_to_nearest_ideal=max(t for _, t, _ in tv_targets),
                            min_tvd_to_second=min(s for _, _, s in tv_targets)),
               kats=dict(n=len(kat_keys), key_set_equals_registered=sorted(d for d, _, _ in kat_keys) == sorted(c["kat_key_set"]),
                         max_tvd=max(t for _, t, _ in kat_keys)),
               kf=kf_rows, cal_point_mass_on_pattern=f"{cal_ok}/{sum(1 for r in roles.values() if r == 'cal')}",
               prejob_expected_cell=f"{pre_ok}/{len(pre)}",
               aer_sampling_cross_check=dict(n=len(aer_tv), max_tvd=max(aer_tv),
                                            note="8,192 Aer shots vs own exact law; sampling TVD scale ~0.05-0.1"))
    L.dumpj(out, os.path.join(L.OUT, "t2_ownsim_check.json"))
    print(out)


if __name__ == "__main__":
    main()
