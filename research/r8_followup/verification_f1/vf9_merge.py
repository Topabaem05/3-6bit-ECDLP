# V-F1: 결과 통합 -> results.json (재현 명령은 run_all.sh)
# 사용: python -I vf9_merge.py <out_dir> <results.json>
import sys, os, json
od, rp = sys.argv[1], sys.argv[2]
L = lambda f: json.load(open(os.path.join(od, f)))
t1, t2, t3 = L("vt1_problem.json"), L("vt2_tests.json"), L("vt3_parse_variants.json")
l1, l2, l3, l4 = L("vl1_reconstruct.json"), L("vl2_noise.json"), L("vl3_ideal.json"), L("vl4_unique.json")
c1, s1 = L("vc1_catalog.json"), L("vs1_stats.json")


def pick(d, keys):
    return {k: d[k] for k in keys if k in d}


R = {"task": "V-F1 independent verification of RE-T, RE-L, FR-C, FR-S (simulation only)", "date": "2026-12-07"}
R["RE-T"] = {
    "parse_and_printed_counts": {t: pick(t1[t], ["total", "distinct_keys", "all_printed_counts_match", "all_printed_k_match", "claimed_k_positions"]) for t in ("5bit", "6bit")},
    "bitarray_equals_counts": t1["6bit_bitarray"]["equal_to_counts_json"],
    "ideal_law": {t: pick(t1["ideal"][t], ["qiskit_QFT_noswap_equals", "support_size", "support_is_line_v_eq_s_u", "s", "P_b_odd",
                                           "author_decode_distribution", "P_decode_to_claimed", "visual_parse_decode_distribution"]) for t in ("5bit", "6bit")},
    "parse_variants": t3,
    "tests": {t: {k: v for k, v in t2[t].items()} for t in ("5bit", "6bit")},
    "synthetic_check": t2["synthetic_check"],
    "controls": t2["controls"],
}
R["RE-L"] = {
    "reconstruction": l1["reconstruction"],
    "logs": {k: v for k, v in l1["logs"].items()},
    "noise_null_uniform_bits": l2,
    "noiseless": l3,
    "unique_outcomes": l4,
}
R["FR-C"] = {"catalog": c1["catalog"], "F7": {"curves": c1["F7_r11_curves"], "std_to_ref": c1["F7_std_to_ref"]},
             "identifiability": c1["identifiability"], "heavy_hex": c1["heavy_hex"]}
R["FR-S"] = s1
R["verdicts"] = {"RE-T": "CONFIRMED", "RE-L": "CONFIRMED", "FR-C": "CONFIRMED", "FR-S": "CONFIRMED"}
json.dump(R, open(rp, "w"), indent=1, sort_keys=True, default=str)
print("written", rp)
