"""p0_selftest.py -- provenance of the vendored kf_gap files and self-tests of the v4.1 protocol code (simulation only).

  1. PROVENANCE.json: every vendored file's source path, source sha256 and copy sha256 (must be equal).
  2. KF-G: kfg_v41.kfg_log_e equals kf_gap/mitigation/m2_mc.py:kfg (function source extracted with ast from the
     vendored copy) and the independent kf_gap/check/clib.py:kfg_log_e, on honest / stressed / product / small tables.
  3. split: kfg_v41.split_counts equals the pinned rule S v3 split (rs.counts_from_cells).
  4. PUB order: determinism, commitment, verify() on honest and tampered submissions, and uniformity of the slot of
     every registered Job B PUB over 60,000 fresh seeds (chi-square).
  5. stress laws: v41lib.LawSource equals kf_gap/stress/stresslib.NoisyLaws (imported read-only) for the families used.
Output: out/p0_selftest.json (aggregates only, no IDs).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I -B p0_selftest.py
"""
import ast
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import v41lib as V  # noqa: E402
import kfg_v41 as KG  # noqa: E402
import pub_order_v41 as PO  # noqa: E402

KFGAP = os.path.join(V.R6, "kf_gap")
VENDORED = {
    "mitigation_m2_mc.py": "mitigation/m2_mc.py", "mitigation_mlib.py": "mitigation/mlib.py",
    "check_clib.py": "check/clib.py", "stress_stresslib.py": "stress/stresslib.py",
    "physics_physlib.py": "physics/physlib.py", "physics_p4_calibration.py": "physics/p4_calibration.py",
    "stress_out_exact_laws_n2f_all.npz": "stress/out/exact_laws_n2f_all.npz",
    "stress_out_exact_laws_n2f_all_fine.npz": "stress/out/exact_laws_n2f_all_fine.npz",
    "stress_out_exact_laws_n3_all.npz": "stress/out/exact_laws_n3_all.npz",
    "stress_out_exact_laws_n3_all_fine.npz": "stress/out/exact_laws_n3_all_fine.npz",
    "stress_out_exact_laws_n3_cross.npz": "stress/out/exact_laws_n3_cross.npz",
    "physics_out_p2_combo_laws.npz": "physics/out/p2_combo_laws.npz",
    "physics_out_p2_leak_laws.npz": "physics/out/p2_leak_laws.npz",
    "physics_out_p2_nq_all_laws.npz": "physics/out/p2_nq_all_laws.npz",
}


def provenance():
    rows = []
    for copy, src in VENDORED.items():
        s_src = V.sha256_file(os.path.join(KFGAP, src))
        s_cp = V.sha256_file(os.path.join(V.VENDOR, copy))
        rows.append(dict(copy=f"vendor/{copy}", source=f"kf_gap/{src}", source_sha256=s_src, copy_sha256=s_cp,
                         identical=s_src == s_cp))
    used_readonly = [dict(path=rel, sha256=s, use="read-only import / data (pinned in v41lib.UPSTREAM_PINS)")
                     for rel, s in V.UPSTREAM_PINS.items()]
    doc = dict(note="kf_gap files used by PART protocol are byte copies in ./vendor (kf_gap is never modified). "
                    "w8-w11 files are read in place (read-only, bytecode writing disabled) and pinned by sha256.",
               created="2026-12-07", vendored=rows, upstream_read_only=used_readonly,
               verbatim_code_copies=[dict(target="v41lib.py:carry_kernel", source="kf_gap/stress/stresslib.py:carry_kernel",
                                          check="p0_selftest.py section 5 (law equality)"),
                                     dict(target="kfg_v41.py:kfg_log_e/_xlx",
                                          source="kf_gap/mitigation/m2_mc.py:kfg/_xlx (same formula, vectorised over T)",
                                          check="p0_selftest.py section 2 (numerical equality)")])
    V.dumpj(doc, os.path.join(HERE, "PROVENANCE.json"))
    return all(r["identical"] for r in rows), len(rows)


def mitigation_kfg():
    """Extract _xlx and kfg from the vendored mitigation/m2_mc.py with ast (no import of its module)."""
    path = os.path.join(V.VENDOR, "mitigation_m2_mc.py")
    src = open(path).read()
    tree = ast.parse(src)
    ns = {"np": np}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("_xlx", "kfg"):
            exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), ns)
    return ns["kfg"]


def check_clib():
    p = os.path.join(V.VENDOR, "check_clib.py")
    spec = importlib.util.spec_from_file_location("check_clib_vendored", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["check_clib_vendored"] = m
    spec.loader.exec_module(m)
    return m


def main():
    t0 = time.time()
    res = {}
    ok_prov, nprov = provenance()
    res["provenance"] = dict(files=nprov, all_identical=ok_prov)
    # ---------------------------------------------------------------- 2. KF-G equality
    kfg_mit = mitigation_kfg()
    CL = check_clib()
    S, rs = V.WL.rule()
    rng = np.random.default_rng(V.seed_of("p0|kfg"))
    src = V.LawSource("K-median")
    c, _ = V.WS.load_campaign()
    kf_id = next(p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "kf")
    laws = []
    for s in V.SETTINGS:
        laws.append(("honest_kf", V.norm(V.WS.Laws("x1").get(kf_id, "kf", s))))
    laws.append(("copy0.2_kf", V.map_law(laws[0][1], "copy_id", 0.2)))
    laws.append(("product_random", V.norm(np.outer(rng.dirichlet(np.ones(16)), rng.dirichlet(np.ones(16))))))
    laws.append(("uniform", np.full(256, 1 / 256)))
    maxd_mit = maxd_cl = 0.0
    n_tab = 0
    for name, P in laws:
        for N in (8192, 2048, 97):
            cells = V.WS.draw_cells(P, N, 200, rng).astype(np.int64)
            d0 = np.stack([KG.split_counts(x)[0] for x in cells])
            d1 = np.stack([KG.split_counts(x)[1] for x in cells])
            a = KG.kfg_log_e(d0, d1)
            b = kfg_mit(d0, d1)
            cc = CL.kfg_log_e(d0, d1)
            maxd_mit = max(maxd_mit, float(np.max(np.abs(a - b))))
            maxd_cl = max(maxd_cl, float(np.max(np.abs(a - cc))))
            n_tab += len(cells)
            # split equality with the pinned rule
            for x in cells[:20]:
                full, r0, r1 = rs.counts_from_cells(x)
                k0, k1 = KG.split_counts(x)
                assert np.array_equal(np.asarray(r0, float), k0) and np.array_equal(np.asarray(r1, float), k1)
    one = KG.kfg_table(V.WS.draw_cells(laws[0][1], 8192, 1, rng)[0])
    res["kfg_equality"] = dict(tables=n_tab, max_abs_diff_vs_mitigation_kfg=maxd_mit, max_abs_diff_vs_check_clib=maxd_cl,
                               ok=maxd_mit <= 1e-9 and maxd_cl <= 1e-9, split_equal_to_rule_S=True,
                               threshold=KG.threshold(), example_table_keys=sorted(one))
    # ---------------------------------------------------------------- 4. PUB order
    regB = [p["id"] for p in c["jobs"][1]["pubs"]]
    seed = PO.new_seed()
    com = PO.commitment(seed, regB)
    o1, o2 = PO.derive_order(seed, regB), PO.derive_order(seed, regB)
    sub = list(o1)
    tam = {}
    tam["honest"] = PO.verify(seed, com, regB, sub, sub)
    sw = list(sub)
    sw[0], sw[1] = sw[1], sw[0]
    tam["two_swapped"] = PO.verify(seed, com, regB, sw, sw)
    tam["registered_order_submitted"] = PO.verify(seed, com, regB, regB, regB)
    tam["other_seed"] = PO.verify(PO.new_seed(), com, regB, sub, sub)
    tam["wrong_commitment"] = PO.verify(seed, "0" * 64, regB, sub, sub)
    tam["missing_pub"] = PO.verify(seed, com, regB, sub[:-1], sub[:-1])
    tam["returned_metadata_differs"] = PO.verify(seed, com, regB, sub, sw)
    tam["malformed_seed"] = PO.verify("abc", com, regB, sub, sub)
    expect = dict(honest=True, two_swapped=False, registered_order_submitted=False, other_seed=False,
                  wrong_commitment=False, missing_pub=False, returned_metadata_differs=False, malformed_seed=False)
    tam_ok = all(tam[k]["ok"] == v for k, v in expect.items())
    n = len(regB)
    NS = 60000
    pos = np.zeros((n, n), int)
    first_two = {}
    for _ in range(NS):
        o = PO.derive_order(PO.new_seed(), regB)
        for s_, cid in enumerate(o):
            pos[regB.index(cid), s_] += 1
    exp = NS / n
    chi2 = float(((pos - exp) ** 2 / exp).sum())
    dof = (n - 1) * (n - 1)
    z = (chi2 - dof) / math.sqrt(2 * dof)
    res["pub_order"] = dict(deterministic=o1 == o2, is_permutation=sorted(o1) == sorted(regB),
                            tamper_cases={k: dict(ok=v["ok"], reasons=v["reasons"]) for k, v in tam.items()},
                            tamper_all_as_expected=tam_ok, uniformity=dict(seeds=NS, n_pubs=n, chi2_slot_by_pub=chi2,
                                                                          dof=dof, z=z, ok=abs(z) < 4))
    # ---------------------------------------------------------------- 5. stress laws vs stresslib (read-only import)
    sys.path.insert(0, os.path.join(KFGAP, "stress"))
    import stresslib as SL  # noqa: E402  (read-only; sets dont_write_bytecode itself)
    truth = src.truth
    maxd = {}
    checks = [("copy_id", dict(family="map", name="copy_id"), 0.2, "K-median"),
              ("copy_neg", dict(family="map", name="copy_neg"), 0.2, "K-median"),
              ("copy_mul10", dict(family="map", name="copy_mul10"), 0.4725, "K-good"),
              ("carry_record_all", dict(family="carry_record"), 0.4, "K-median"),
              ("carry_ff_all", dict(family="carry_ff_all"), 0.4, "K-median"),
              ("reset_fail_all", dict(family="reset_fail_all"), 0.5, "K-median"),
              ("reset_fail_cross", dict(family="reset_fail_cross"), 0.5, "K-median")]
    for variant, sp, eps, setting in checks:
        ls = V.LawSource(setting, dict(sp, eps=eps), truth)
        nl = SL.NoisyLaws(SL.spec_by_variant(variant), eps, setting)
        m = 0.0
        for j in c["jobs"]:
            for p in j["pubs"]:
                role = p["role"]
                ident = truth.key(p["id"]) if role in ("target", "kat") else (None if role == "kf" else p["id"])
                m = max(m, float(np.abs(ls.law(p["id"], role, j["name"]) - nl.law(role, ident)).max()))
        maxd[f"{variant}|{setting}|{eps}"] = m
    # map:2,8 vs the mitigation definition (1 - eps) Q + eps Q K, K: v <- (2u + 8) mod 16
    P = V.norm(V.WS.Laws("x1").get(kf_id, "kf", "K-median"))
    K = np.zeros((256, 256))
    for x in range(256):
        u = x // 16
        K[x, 16 * u + (2 * u + 8) % 16] = 1
    maxd["map:2,8|K-median|0.45 (KF, vs mitigation kernel)"] = float(np.abs(
        V.map_law(P, "map:2,8", 0.45) - V.norm(0.55 * P + 0.45 * P @ K)).max())
    res["stress_laws"] = dict(max_abs_diff=maxd, ok=max(maxd.values()) <= 1e-12)
    res["all_ok"] = bool(ok_prov and res["kfg_equality"]["ok"] and tam_ok and res["pub_order"]["uniformity"]["ok"]
                         and res["stress_laws"]["ok"] and o1 == o2)
    res["sec"] = round(time.time() - t0, 1)
    V.dumpj(res, os.path.join(V.OUT, "p0_selftest.json"))
    print(json.dumps({k: (v if k != "pub_order" else {kk: vv for kk, vv in v.items() if kk != "tamper_cases"})
                      for k, v in res.items()}, indent=1, default=V._jd))


if __name__ == "__main__":
    main()
