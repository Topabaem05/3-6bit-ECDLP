"""h1_results.py -- V-eval4 / H1: collect parts A-C into results.json, self leak check, registration sha256 at the end."""
import glob
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as L  # noqa: E402

A = L.loadj(os.path.join(L.OUT, "h1_a_pins.json"))
B = L.loadj(os.path.join(L.OUT, "h1_b_delivery.json"))
C = L.loadj(os.path.join(L.OUT, "h1_c_prejob.json"))
reg = L.loadj(L.REG_V41)
sha_end = L.sha256_file(L.REG_V41)

# ---- self leak check: no file-ID -> key map in anything this verifier wrote outside a sealed directory
ALLOWED_ROW = {"id", "role", "parse_equal", "structure_ok", "used_phys", "blocks_ok", "template_problems", "law_ok",
               "compile_unique", "three_keys_agree", "domain_sizes", "group"}
row_fields_ok = all(set(r) <= ALLOWED_ROW for r in B["per_file"])
ids = [c["id"] for c in L.loadj(L.rp("w8_hdirect/qasm/manifest.json"))["circuits"]]
hits = []
for path in sorted(glob.glob(os.path.join(HERE, "out", "*.json")) + glob.glob(os.path.join(HERE, "logs", "*.log"))
                   + glob.glob(os.path.join(HERE, "*.md"))):
    txt = open(path).read()
    for i in ids:
        for m in re.finditer(i, txt):
            win = txt[max(0, m.start() - 120): m.end() + 120]
            if re.search(r"\b(key|d|k)\b\s*[\"']?\s*[:=]\s*\d", win) or re.search(r"키\s*\d", win):
                hits.append(dict(file=os.path.relpath(path, HERE), id=i))
leak = dict(per_file_row_fields_allowed=row_fields_ok, id_key_proximity_hits=hits,
            keys_reported_only_sorted_by_role=B["keys"]["target_keys_sorted"] == sorted(B["keys"]["target_keys_sorted"]),
            ok=row_fields_ok and not hits)

# ---- arithmetic of the registered pre-job rule thresholds (rate = count / denominator; denominators = shots x cycles)
blk = reg["calibration_prejob"]
arith = {}
for r, rule in blk["rules"].items():
    cyc = {"S_leak": 1, "S_q0": 6, "S_q1": 3}[r]
    arith[r] = dict(denominator_ok=int(rule["denominator"]) == 2048 * cyc,
                    rate_ok=abs(rule["rate_threshold"] - rule["count_threshold"] / rule["denominator"]) < 1e-15)

crit = []
crit.append(dict(criterion="H1-a delivery bytes = v4 rev 1 (circuits, compiler, library, KF, CALA-D, jobs)",
                 verdict="MET" if A["delivery_bytes_unchanged"] else "NOT MET",
                 deciding_numbers=(f"rev-1 pins {A['A2']['n_rev1_pins_equal']}/{A['A2']['n_rev1_pins']} unchanged in v4.1, "
                                   f"v4.1 pins on disk {A['A2']['n_disk_ok']}/{A['A2']['n_v41_pins']}, manifest bundle "
                                   f"{A['A4']['n_sha_ok']}/{A['A4']['n_circuits']} sha256 ok, 11/11 delivery sections equal")))
agg = B["aggregate"]
crit.append(dict(criterion="H1-b independent re-run on the unchanged bundle (parse x2, law x3, blocks x2, compiler)",
                 verdict="MET" if B["delivery_rerun_ok"] else "NOT MET",
                 deciding_numbers=(f"noiseless TVD max {agg['law_tvd_max']:.2e} (<= 1e-12, 13 files, 3 paths), "
                                   f"nearest other key TVD >= {agg['second_tvd_min']:.3f}, blocks 13/13 (a dev "
                                   f"{agg['a_dev_max']:.1e}, b dev {agg['b_dev_max']:.1e}, KF "
                                   f"{B['kf']['blocks']['kf_block_max_dev']:.1e}), keys 3-way agree "
                                   f"{B['keys']['three_way_agreement']}/12, targets = {{1..10}}, KATs = "
                                   f"{B['keys']['kat_keys_sorted']}, KF TVD {B['kf']['tvd_to_delta_u0_x_F16']:.1e}, "
                                   f"mutations rejected {sum(n['rejected'] for n in B['negative_controls'])}/"
                                   f"{len(B['negative_controls'])}")))
c4 = C["C4"]
crit.append(dict(criterion="H1-c calibration pre-job circuits KF0 / CALZ / CALT / CALZXT correct",
                 verdict="MET" if C["prejob_circuits_ok"] else "NOT MET",
                 deciding_numbers=(f"sha256 4/4 = block = pin; KF0 = KF minus 4 kicks (alpha/2pi "
                                   f"{c4['kick_over_2pi_removed']}), blocks identity dev {c4['kf0_block_identity_max_dev']:.1e}, "
                                   f"330 CZ; noiseless point masses at cells 0/0/85/0 (TVD max "
                                   f"{max(max(v['tvd_paths']) for v in C['C5'].values()):.1e}); CAL = own construction 3/3 "
                                   f"(+ CALA-D 4/4); rule vectors = own 3/3; fault injection ok; evaluator START/"
                                   f"DO_NOT_START at threshold/threshold+1 3/3; transpile L0/L1 CZ kept 8/8")))
overall = "MET" if all(c["verdict"] == "MET" for c in crit) and leak["ok"] else "NOT MET"

issues = [
    "H-D6 item (5) is NOT in the v4.1 registration (theory.item_5 status 'NOT DONE'; THEOREM_v4_1.md does not exist): "
    "THEOREM_v4 proposition 2 still describes the delivered KF law as a point mass.  This verifier's simulation gives the "
    "delivered KF law delta(u=0) x F16(1/32 - v/16) (TVD 5.9e-16) and the point mass only for KF0.  Not an H1 delivery "
    "defect, but the H-D6 amendment is incomplete until a revision pins the corrected theory before any data.",
    "Package rehearsal copies w13_campaign_v4_1/package/guide/calib/{KF0,CALZ,CALT,CALZXT}.qasm have different sha256 "
    "from the registered protocol/circuits files (comment lines only; gate bodies identical).  The operator script "
    "s3c_calib.block() reads the registration's calibration_prejob block when present and refuses on a sha256 "
    "difference, so the registered files are the ones submitted; the rehearsal block/manifest must not be used for the run.",
    "Wording: the registration says KF0 is audited 'as a KF-type circuit'; the operator script s3c_calib.build audits every "
    "pre-job PUB with role 'cal' (expected law = point mass at the expected cell, CZ count / sequence vs the pinned "
    "KF0).  For KF0 this is the correct expected law (point mass at 0) and keeps the 330-CZ check; no H1 consequence.",
    "Unchanged from rev 1 (not new): the delivered KF and KF0 use only $2 $3 $4 $16 of the five T5 qubits ($23 idle); "
    "the hardened audit's placement checks (E1-E3) are the registered guard.",
    "The pre-job thresholds (92 / 193 / 192 counts) are model values from kf_gap/physics; this part checked only their "
    "arithmetic and that the circuits the thresholds were computed for are op-identical to the registered files (C7), "
    "not the leakage / non-QND model itself.",
]
res = dict(part="H1", verifier="V-eval4 part H1 (independent; own code; producer code only as objects of comparison)",
           time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), registration="w13_campaign_v4_1/campaign_v4_1.json",
           campaign_sha=sha_end, reg_sha256_start=A["reg_v41_sha256_start"], reg_sha256_end=sha_end,
           reg_unchanged_during_run=A["reg_v41_sha256_start"] == sha_end == B["reg_v41_sha256_start"]
           == B["reg_v41_sha256_end"] == C["reg_v41_sha256_start"] == C["reg_v41_sha256_end"],
           base_registration_sha256=L.REG_V4_SHA, verdict=overall, verdicts=crit, issues=issues, leak_check=leak,
           prejob_rule_arithmetic=arith,
           parts={"A": os.path.relpath(os.path.join(L.OUT, "h1_a_pins.json"), HERE),
                  "B": os.path.relpath(os.path.join(L.OUT, "h1_b_delivery.json"), HERE),
                  "C": os.path.relpath(os.path.join(L.OUT, "h1_c_prejob.json"), HERE)},
           summary=dict(A=dict(delivery_bytes_unchanged=A["delivery_bytes_unchanged"], A2=A["A2"], A3=A["A3"]["sections_equal"],
                               A4={k: A["A4"][k] for k in ("n_circuits", "n_sha_ok", "roles", "manifest_pin_ok")},
                               A5={k: A["A5"][k] for k in ("compiler_pin_equal_rev1", "lib_consistent", "kf_build_disk_ok",
                                                           "latest_qasm_mtime")},
                               A6=A["A6"]),
                        B=dict(aggregate=agg, keys=B["keys"], kf={k: v for k, v in B["kf"].items() if k != "blocks"},
                               negative_controls=B["negative_controls"], ideal_fejer_vs_direct=B["ideal_fejer_vs_direct_max_abs"]),
                        C={k: C[k] for k in ("C1", "C3", "C4", "C5", "C7")} | {"C6_ok": dict(
                            stats=C["C6"]["stats_equal_prejob_v41"], injection=C["C6"]["injection_ok"],
                            evaluator=C["C6"]["evaluator_ok"], cases=C["C6"]["evaluator_cases"]),
                            "C8_all_ok": C["C8"].get("all_ok")}))
L.dumpj(res, os.path.join(HERE, "results.json"))
print(json.dumps(dict(verdict=overall, reg_sha256_start=res["reg_sha256_start"], reg_sha256_end=sha_end,
                      unchanged=res["reg_unchanged_during_run"], leak=leak, arith=arith,
                      verdicts=[(c["criterion"], c["verdict"]) for c in crit]), indent=1, ensure_ascii=False))
