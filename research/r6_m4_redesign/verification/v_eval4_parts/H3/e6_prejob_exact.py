"""e6_prejob_exact.py -- exact probability that the calibration pre-job says DO_NOT_START under the honest SPEC noise
(own laws of KF0, CALZ, CALT, CALZXT).  For each registered rule the count is a sum of 2,048 i.i.d. per-shot values
h(x); its exact distribution is the 2,048-fold convolution of the per-shot pmf (exact integer-support polynomial
power by repeated squaring).  P1 (modal cell) is bounded by a union bound over cells with a Chernoff-free exact
binomial-difference argument replaced by the Monte Carlo of e3 (reported there).
Usage: python -I e6_prejob_exact.py  -> out/e6_prejob_exact.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import h3lib as H  # noqa: E402


def pmf_power(p, n):
    """distribution of the sum of n i.i.d. draws with pmf p on {0..len(p)-1}."""
    out = np.array([1.0])
    base = np.asarray(p, float)
    while n:
        if n & 1:
            out = np.convolve(out, base)
            out = np.clip(out, 0, None)
        n >>= 1
        if n:
            base = np.clip(np.convolve(base, base), 0, None)
    return out / out.sum()


def main():
    c, csha = H.load_campaign()
    L = np.load(os.path.join(HERE, "out", "laws.npz"))
    pj = c["calibration_prejob"]
    shots = {p["id"]: p["shots"] for p in pj["pubs"]}
    res = {}
    for s in H.SCEN_ORDER:
        rr = {}
        p_any_upper = 0.0
        for r, rule in pj["rules"].items():
            P = np.clip(L[f"{s}|prejob|{rule['circuit']}"], 0, None)
            h = H.prejob_h(r, rule).astype(int)
            pm = np.bincount(h, weights=P, minlength=h.max() + 1)
            dist = pmf_power(pm, shots[rule["circuit"]])
            thr = int(rule["count_threshold"])
            tail = float(dist[thr + 1:].sum())
            mean = float(shots[rule["circuit"]] * (np.arange(len(pm)) @ pm))
            rr[r] = dict(per_shot_mean=float(np.arange(len(pm)) @ pm), mean_count=mean, threshold=thr,
                         p_exceed=tail, q_999999=int(np.searchsorted(np.cumsum(dist), 1 - 1e-6)))
            p_any_upper += tail
        modal = {}
        for p in pj["pubs"]:
            P = L[f"{s}|prejob|{p['id']}"]
            e = int(p["expected_cell"])
            srt = np.sort(P)[::-1]
            modal[p["id"]] = dict(p_expected=float(P[e]), p_runner_up=float(srt[1] if np.argmax(P) == e else srt[0]),
                                  expected_is_mode_of_law=bool(int(np.argmax(P)) == e))
        rr["P1_modal"] = modal
        rr["p_do_not_start_rules_P2_P4_union_upper"] = p_any_upper
        res[s] = rr
        print(s, {k: (v["mean_count"], v["threshold"], v["p_exceed"]) for k, v in rr.items() if k.startswith("S_")},
              {k: round(v["p_expected"], 4) for k, v in modal.items()})
    json.dump(dict(campaign_sha256=csha, scenarios=res), open(os.path.join(HERE, "out", "e6_prejob_exact.json"), "w"),
              indent=1)


if __name__ == "__main__":
    main()
