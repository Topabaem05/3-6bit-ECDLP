"""s9_results.py -- results.json (machine-readable summary of W5) from campaign_v2.json and out/*.json.
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w5lib as V  # noqa: E402

OUT = os.path.join(V.HERE, "out")
J = lambda n: json.load(open(os.path.join(OUT, n)))  # noqa: E731
c = json.load(open(os.path.join(V.HERE, "campaign_v2.json")))
s1, s3, s6, s7 = J("s1_verify.json"), J("s3_nulls_swap.json"), J("s6_pipeline.json"), J("s7_user_tools_test.json")
files = sorted(os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(V.HERE, "qasm")) for f in fs if f.endswith(".qasm"))
res = dict(
    track="R6", role="W5 campaign v2", date="2026-12-07", dir=V.HERE,
    status="simulation-only; nothing submitted; submission is the user's action",
    design=c["design"],
    files=dict(n=len(files), sha256={os.path.relpath(f, V.HERE): V.sha256_file(f) for f in files},
               verification=s1["summary"], negative_controls=s1["negative_controls"]),
    shot_allocation=c["shot_allocation"],
    protocol_rule=c["protocol"]["rule"],
    budget=dict(worst_allowed_one_subjob_pessimistic=c["budget"]["worst_allowed_one_subjob_pessimistic"],
                worst_allowed_per_pub_pessimistic=c["budget"]["worst_allowed_per_pub_pessimistic"],
                table=c["budget"]["table"], what_must_give=c["budget"]["what_must_give"]),
    nulls=c["null_controls"], pipeline_error_detection=c["pipeline_error_detection"],
    kat_phi_hat=s3["kat_phi"],
    dry_runs=dict(transpile=c["dry_runs"]["transpile"], layout_search=dict(n_embeddings=s6["layout_search"]["n_embeddings"],
                                                                             top1=s6["layout_search"]["top5"][0]),
                  aer=dict(all_targets_certified_correct=s6["aer_dry_run"]["all_targets_certified_correct"],
                           kat_verdicts=s6["aer_dry_run"]["kat_verdicts"], bit_order_check=s6["bit_order_check"]),
                  user_tools=s7),
    milestone=c["milestone"],
    commands=[
        "cd /Users/topamini/code/양자연구/research/r6_m4_redesign/w5_campaign",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s1_build_verify.py      # files, blinding, 3-path verification, negative controls",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s2_noise_shots.py 12    # noise of the final files, N90/N99, P(cert), cross-key null",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s3_nulls_swap.py 12     # urandom/product/permutation nulls, KAT error matrix",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s4_kat_rule.py 12       # GD N99 table, KAT-gated rule OC",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s5_budget.py            # QPU arithmetic (criterion E)",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s6_pipeline.py          # synthetic backend, layout, transpile, Aer dry run",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s7_user_tools_test.py   # user tools end to end",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s8_campaign_json.py     # campaign_v2.json",
        "/Users/topamini/code/양자연구/.venv/bin/python -I s9_results.py           # results.json",
    ],
)
V.dumpj(res, os.path.join(V.HERE, "results.json"))
print("files", len(files), "ok", s1["summary"]["n_ok"])
