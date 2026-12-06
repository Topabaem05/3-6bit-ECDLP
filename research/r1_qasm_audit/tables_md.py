"""Print the Markdown tables used in RESULTS.md from the out_s*.json files."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r1lib as L  # noqa: E402

H = L.HERE
s6 = json.load(open(os.path.join(H, "out_s6_noise.json")))
s7 = json.load(open(os.path.join(H, "out_s7_claimed_level.json")))
s8 = json.load(open(os.path.join(H, "out_s8_breakeven.json")))


def g(x):
    if x == float("inf"):
        return "inf"
    return f"{x:.3g}"


print("### s6 actual circuit (additive model)\n")
print("| timing | e2 | e_ro | T1/T2 (us) | duration (us) | TVD(noisy,U) | TVD(noisy,ideal) | eta | gap/shot (eta-dec) | shots to tau | P_ML@8192 | P_cert@8192 | ideal-dec P_ML / P_false_cert |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in s6["rows"]:
    if r["variant"] != "additive":
        continue
    de, di = r["dec_eta"], r["dec_ideal"]
    print(f"| {r['timing']} | {r['e2']:g} | {r['e_ro']:g} | {r['T1_us']:.0f}/{r['T2_us']:.0f} | {r['duration_us']:.0f} | {r['tvd_uniform']:.4f} | "
          f"{r['tvd_ideal']:.3f} | {r['eta_fit']:.2e} | {de['min_expected_gap_per_shot']:.2e} | {g(de['shots_for_expected_gap_tau'])} | "
          f"{de['p_ml_correct']:.3f} | {de['p_certified']:.3f} | {di['p_ml_correct']:.2f} / {di['p_false_certified']:.2f} |")

print("\n### s6 budgeted variant (fast) best/worst\n")
bud = [r for r in s6["rows"] if r["variant"] == "budgeted"]
for r in (max(bud, key=lambda r: r["eta_fit"]), min(bud, key=lambda r: r["eta_fit"])):
    print(r["timing"], r["e2"], r["e_ro"], r["T1_us"], r["T2_us"], f"eta={r['eta_fit']:.4g}",
          f"shots_tau={g(r['dec_eta']['shots_for_expected_gap_tau'])}", f"Pml={r['dec_eta']['p_ml_correct']}", f"Pcert={r['dec_eta']['p_certified']}")

print("\n### s7 claimed level (145 CZ / depth 88) vs actual-level calibration\n")
print("| timing | e2 | e_ro | T1/T2 | exact eta (actual file) | model-a eta (actual) | model-b eta (actual) | claimed a: F / eta / shots_tau(aware) | claimed b: eta / shots_tau(aware) / shots_tau(eta-dec) / P_cert@8192 |")
print("|---|---|---|---|---|---|---|---|---|")
for r in s7["rows"]:
    ca, cb = r["claimed_model_a"], r["claimed_model_b"]
    ex = r.get("exact_actual", {}).get("eta_fit", float("nan"))
    print(f"| {r['timing']} | {r['e2']:g} | {r['e_ro']:g} | {r['T1_us']:.0f}/{r['T2_us']:.0f} | {ex:.2e} | {r['actual_model_a']['eta_fit']:.1e} | "
          f"{r['actual_model_b']['eta_fit']:.2e} | {ca['F']:.3f} / {ca['eta_fit']:.3f} / {g(ca['dec_noise_aware']['shots_for_expected_gap_tau'])} | "
          f"{cb['eta_fit']:.3f} / {g(cb['dec_noise_aware']['shots_for_expected_gap_tau'])} / {g(cb['dec_eta']['shots_for_expected_gap_tau'])} / {cb['dec_noise_aware']['p_certified']:.3f} |")
rat_b = [r["actual_model_b"]["eta_fit"] / r["exact_actual"]["eta_fit"] for r in s7["rows"] if r.get("exact_actual")]
rat_a = [r["actual_model_a"]["eta_fit"] / r["exact_actual"]["eta_fit"] for r in s7["rows"] if r.get("exact_actual")]
print(f"\nmodel-b/exact eta ratio range: {min(rat_b):.2f} .. {max(rat_b):.2f}; model-a/exact: {min(rat_a):.2e} .. {max(rat_a):.2e}")
cl_a = [r["claimed_model_a"]["eta_fit"] for r in s7["rows"]]
cl_b = [r["claimed_model_b"]["eta_fit"] for r in s7["rows"]]
na = [r["claimed_model_a"]["dec_noise_aware"]["shots_for_expected_gap_tau"] for r in s7["rows"]]
nb = [r["claimed_model_b"]["dec_noise_aware"]["shots_for_expected_gap_tau"] for r in s7["rows"]]
nbe = [r["claimed_model_b"]["dec_eta"]["shots_for_expected_gap_tau"] for r in s7["rows"]]
pc = [min(r["claimed_model_a"]["dec_noise_aware"]["p_certified"], r["claimed_model_b"]["dec_noise_aware"]["p_certified"],
          r["claimed_model_b"]["dec_eta"]["p_certified"]) for r in s7["rows"]]
print(f"claimed eta a: {min(cl_a):.3f}..{max(cl_a):.3f}; b: {min(cl_b):.3f}..{max(cl_b):.3f}; shots_tau aware a: {min(na):.3g}..{max(na):.3g}; "
      f"b: {min(nb):.3g}..{max(nb):.3g}; b eta-dec: {min(nbe):.3g}..{max(nbe):.3g}; min P_cert@8192 over all: {min(pc):.3f}")
print("eta* (pure depolarizing, eta-decoder, expected gap = tau at 8192 shots):", s7["eta_star_for_expected_gap_tau_at_8192"])
print("eta scan:", [(r["eta"], g(r["shots_tau"])) for r in s7["eta_scan_pure_depolarizing"]])

print("\n### s8 break-even (actual file, fast timing, e_ro=1e-2)\n")
print("| scan | e2 | T1/T2 (us) | eta | shots to tau | P_ML@8192 | P_cert@8192 |")
print("|---|---|---|---|---|---|---|")
for r in s8["rows"]:
    print(f"| {r['scan']} | {r['e2']:g} | {r['T1_us']:.0f}/{r['T2_us']:.0f} | {r['eta']:.4f} | {g(r['shots_tau'])} | {r['p_ml_8192']:.3f} | {r['p_cert_8192']:.3f} |")
