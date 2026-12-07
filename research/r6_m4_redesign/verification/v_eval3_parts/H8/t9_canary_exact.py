"""t9: canary detection power, exact (no Monte Carlo).
(a) all 40,319 non-identity 8-bit record permutations sigma: is every registered pattern preserved?
    -> invisible to {CALA, CALB} and to {CALA, CALB, CALC, CALD};
(b) noisy limit: with the own CAL laws (4 scenarios) the canary passes in the infinite-shot limit iff, for every CAL,
    the modal cell of the permuted law is the pattern cell; count sigma that pass;
(c) finite-shot canary false-alarm probability without error (exact multinomial bound by a union over cells, and
    Monte Carlo 10^5 per CAL at K-mcm5, the worst readout setting);
(d) the W7 structural list (transposition, MSB first, string reversal, single-register reversal, rotations).
Writes out/t9_canary_exact.json."""
import itertools
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

camp = json.load(open(H.CAMPAIGN))
PATS = camp["calibration"]["patterns"]
bits = {c: [int(ch) for ch in s] for c, s in PATS.items()}
LK = np.load(os.path.join(H.HERE, "out", "laws_by_key.npz"))
SC = ["K-median", "K-good", "K-layered", "K-mcm5"]
res = {}
n = 0
inv_AB = inv_ABCD = 0
limit_pass = {s: 0 for s in SC}
inv_list_ABCD = []
for sig in itertools.permutations(range(8)):
    if sig == tuple(range(8)):
        continue
    n += 1
    pres = {c: all(bits[c][sig[j]] == bits[c][j] for j in range(8)) for c in PATS}
    if pres["CALA"] and pres["CALB"]:
        inv_AB += 1
    if all(pres.values()):
        inv_ABCD += 1
        inv_list_ABCD.append(sig)
    if pres["CALA"] and pres["CALB"]:          # only these can pass CALA/CALB; check the 4-canary limit for them
        cm = H.perm_cell_map(sig)
        inv = np.argsort(cm)
        for s in SC:
            ok = all(int(np.argmax(LK[f"cal|{c}|{s}"][inv])) == H.pattern_cell(PATS[c]) for c in PATS)
            limit_pass[s] += int(ok)
res["a_exact_patterns"] = dict(non_identity_permutations=n, invisible_to_CALA_CALB=inv_AB,
                               invisible_to_CALA_to_CALD=inv_ABCD)
sigs = {c: [bits["CALA"][j], bits["CALC"][j], bits["CALD"][j]] for j, c in enumerate(range(8))}
res["a_signatures_distinct"] = len({tuple(v) for v in sigs.values()}) == 8
res["b_noisy_limit_pass_among_CALA_CALB_invisible"] = limit_pass
# (c) false alarm without error
fa = {}
rng = np.random.default_rng(99)
for s in SC:
    for c in PATS:
        P = LK[f"cal|{c}|{s}"]
        pc = H.pattern_cell(PATS[c])
        Nmin = min(int(p["shots"]) for j in camp["jobs"] for p in j["pubs"] if p["id"] == c)
        # Chernoff bound for P(count_y >= count_pc) for each y != pc, union over y
        logs = []
        for y in range(256):
            if y == pc or P[y] == 0:
                continue
            # count_pc - count_y = sum of iid D in {+1, -1, 0}; P(sum <= 0) <= min_t E[exp(-t D)]^N
            a, b = P[pc], P[y]
            t = 0.5 * np.log(a / b)
            m = a * np.exp(-t) + b * np.exp(t) + (1 - a - b)
            logs.append(Nmin * np.log(m))
        lb = np.max(logs) + np.log(np.sum(np.exp(np.array(logs) - np.max(logs))))
        bound = float(lb / np.log(10))
        mc = 0
        if s == "K-mcm5":
            c_ = np.cumsum(P)
            for _ in range(10):
                rows = np.searchsorted(c_ / c_[-1], rng.random((10000, Nmin)), side="right").clip(0, 255)
                mc += int((~H.canary_ok_rows(rows, PATS[c])).sum())
        fa[f"{c}|{s}"] = dict(shots=Nmin, p_pattern=float(P[pc]), p_runner_up=float(np.sort(P)[-2]),
                              log10_chernoff_union_bound=bound, mc_false_alarms=(mc if s == "K-mcm5" else None),
                              mc_trials=(100000 if s == "K-mcm5" else 0))
res["c_false_alarm_no_error"] = fa
res["c_max_log10_chernoff_bound"] = max(v["log10_chernoff_union_bound"] for v in fa.values())
# (d) structural list
struct = dict(transpose=H.SIG_TRANSPOSE, msb_first=H.SIG_MSB_FIRST, string_reversed=H.SIG_STRING_REV,
              ca_reversed=H.SIG_REV_A_ONLY, cb_reversed=H.SIG_REV_B_ONLY, rot_plus1=H.SIG_ROT_P1, rot_minus1=H.SIG_ROT_M1)
d = {}
for nm, sig in struct.items():
    d[nm] = {c: (H.pattern_cell(PATS[c]) != int(H.perm_cell_map(sig)[H.pattern_cell(PATS[c])])) for c in PATS}
res["d_structural_pattern_changed_per_canary"] = d
json.dump(res, open(os.path.join(H.HERE, "out", "t9_canary_exact.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "c_false_alarm_no_error"}, indent=1))
print("max log10 chernoff", res["c_max_log10_chernoff_bound"], "mc", {k: v["mc_false_alarms"] for k, v in fa.items() if v["mc_trials"]})
