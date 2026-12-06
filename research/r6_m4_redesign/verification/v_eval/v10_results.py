"""v10_results.py -- collect the V-eval outputs into results.json (verdict table + key numbers).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v10_results.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(HERE, "out")


def J(n):
    p = os.path.join(O, n)
    return json.load(open(p)) if os.path.exists(p) else None


v1, v2, v4, v4b, v5, v6, v7, v8, v9, v11, v12 = (J(x) for x in (
    "v1_noiseless.json", "v2_exact.json", "v4_nulls.json", "v4b_bignull.json", "v5_campaign.json", "v6_blocks.json",
    "v7_breakeven.json", "v8_dfree.json", "v9_compare.json", "v11_analytic.json", "v12_protocol.json"))
verdict = {
    "A": dict(verdict="met (conditional)", basis="v8: compile uses only 6 doublings (ec_add), 0 ec_mul, Q compared only in the "
              "point-keyed lookup; compiled ops == delivered files 12/12; analyst entry point runs with the sealed manifest "
              "hidden. Condition: the recommended policy is H-direct (L-direct + SPEC 8 R-variant a-stages), not literally "
              "'L-direct or L-conj' as MILESTONE A is worded; L-merged is not used."),
    "B": dict(verdict="met under SPEC 8 / not met under the literal MILESTONE wording",
              basis="v6: 180 stage blocks of the 24 delivered files satisfy SPEC 2 (b) / SPEC 8 (a) with max dev "
              f"{v6['summary']['max_dev']:.1e} (own builder); V-synth covered qcec. But 96/96 a-blocks are NOT exact on all "
              "32 basis states, which MILESTONE B literally requires."),
    "C": dict(verdict="met", basis=f"v1: 202 QASM3 files via qiskit.qasm3.loads + own simulator, max TVD "
              f"{max(v1['summary']['w5_max_tvd_own'], v1['summary']['w4_max_tvd_own']):.1e}; 0 structural problems"),
    "D": dict(verdict="met (assumed noise model)", basis="v4: own exact distributions of the delivered files, W2 rule R, "
              f"2e4 trials/key: min P(cert) K-median N=2048 "
              f"{v4['summary']['p_cert_correct']['H-direct|T5|4,4|K-median']['2048']['min']}, N=4096 "
              f"{v4['summary']['p_cert_correct']['H-direct|T5|4,4|K-median']['4096']['min']}"),
    "E": dict(verdict="met (R5 model arithmetic)", basis="v5: W4 plan 8.9 s / 30.9 s; W5 nominal 29.3 / 59.3 s; W5 worst "
              "allowed 141.5 / 173.5 s (pessimistic 291.3 / 371.3 s); all <= 480 s"),
    "F": dict(verdict="not met", basis="empirical part met (rule R, own exact laws of the delivered files: uniform 0/3.56e6, "
              "product of marginals 0/3.3e6, other key's noisy circuit 0/6.4e6, Aer laws 0/2e5) but no rigorous analytic "
              "upper bound <= 1e-6 exists: W2's 9e-7 is an asymptotic (CLT/Vuong, boundary chi-square) argument and the "
              "SPEC 8 split/predictive form is not implemented"),
    "G": dict(verdict="met" if v9 and v9["summary"]["G_pass"] else "pending",
              basis=(f"v3/v9: qiskit-aer density_matrix + if_else on the 10 delivered QASM3 files (explicit Aer noise "
                     f"channels at V-eval's ASAP schedule, Aer ReadoutError), 120,000 shots each: max |dP_cert| vs W4 exact "
                     f"{v9['summary']['hdirect_max_abs_dp']:.3f} (N = 1,024..4,096; 0.0002 at N >= 2,048), vs W4 reported "
                     f"{v9['summary']['hdirect_max_abs_dp_reported']:.3f}; max |d eta_uniform| "
                     f"{v9['summary']['hdirect_max_abs_deta_uniform']:.4f}; worst-key N90 {v9['summary']['hdirect_worst_n90_aer']} "
                     f"(W4 1,369); statevector-trajectory data cut into disjoint tables (key 4, 1.4e6 shots): "
                     f"max |dP| {v9['summary']['sv_direct_max_abs_diff']:.3f}") if v9 else "Aer runs not finished"),
}
overall = "MILESTONE NOT REACHED"
res = dict(role="V-eval", date="2026-12-07", overall=overall, verdict=verdict,
           v1_summary=v1 and v1["summary"], v2_summary=v2 and v2["summary"], v4_summary=v4 and {k: v for k, v in v4["summary"].items()},
           v4b_summary=v4b and v4b["summary"], v6_summary=v6 and v6["summary"],
           v7=v7 and dict(rederived=v7["rederived"], brackets=[{k: v for k, v in b.items() if k != "per_key"} for b in v7["brackets"]],
                          package_point=v7["package_point"]),
           v8_summary=v8 and v8["summary"], v9_summary=v9 and v9["summary"],
           v11=v11 and dict(constants=v11["constants"], worst_n_emp_bernstein=v11["worst_n_emp_bernstein"]),
           v12_protocol=v12,
           v9_sv_direct=v9 and v9.get("sv_direct"), v9_kat_logic=v9 and v9.get("kat_logic"),
           v5_rows=v5 and [r for r in v5["rows"] if "qpu_per_pub" in r],
           commands=[
               "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/verification/v_eval",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v0_prep_lmerged.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v1_noiseless.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v2_exact.py",
               "VEVAL_THREADS=10 /Users/topamini/code/양자연구/.venv/bin/python -I v3_aer.py P:T01 P:T02 P:T03 P:T04 P:T05 P:T06 P:T07 P:T08 P:T09 P:T10 LM:2 LM:7 LD:4 SV:T01:0 SV:T01:1",
               "VEVAL_THREADS=10 /Users/topamini/code/양자연구/.venv/bin/python -I v3_aer.py 'LD:4#2' SVLD:4:0",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v4_nulls.py 4",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v4b_bignull.py 4",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v5_campaign.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v6_blocks.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v7_breakeven.py 3",
               "TMPDIR=<scratch> /Users/topamini/code/양자연구/.venv/bin/python -I v8_dfree.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v9_compare.py 4",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v11_analytic.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v12_protocol.py",
               "/Users/topamini/code/양자연구/.venv/bin/python -I v10_results.py"])
json.dump(res, open(os.path.join(HERE, "results.json"), "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(dict(overall=overall, verdict={k: v["verdict"] for k, v in verdict.items()}), indent=1, ensure_ascii=False))
