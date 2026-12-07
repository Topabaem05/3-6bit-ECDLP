"""c4_budget.py -- campaign budget under the r = 11 hardware standard, generalised to r (own code), plus canary bound
and an order-guard spot check.
Jobs (v4.1 PUB composition): PRE = KF0 + CALZ + CALT + CALZXT x 2,048 (KF0 at the target/KF length, the rest CAL
length); A = KAT2, KAT3, KF x N + CALA, CALB x 8,192 + CALC, CALD x 2,048 (7 PUBs); B = (r-1) targets + KAT2, KAT3, KF
x N + 4 CAL x 2,048 (r + 6 PUBs).
R5 model (registration): base = 2 s per job + shots x (250 us + length); pessimistic = 5 s per PUB + shots x (500 us +
pess length).  Lengths: r = 11 registered 42.7 / 86.2 us (CAL 10.0 / 29.2); r > 11: proxy length (K-median kappa,
c1) x 0.94, pess = base x 86.2 / 42.7; CAL x 10/8 for (5,5) (10 record bits instead of 8).
Caps (v4.2 PART caps, generalised): variant P: c* = (480 - 10 - 35 - 5 (n_A + n_B)) / (S_A + S_B), cap_j = floor(5 n_j +
S_j c*), PRE cap 35; variant S: reserve 80 s (P1 21 + P1b 10 + P2 14 + PRE 35); v4.1: c* = (470 - 5 (n_A + n_B)) / (S_A +
S_B), PRE outside.  Binding c* = min_j (cap_j - 5 n_j) / S_j over the jobs inside the 480 s (P: PRE, A, B).
H4: pessimistic per-PUB cost <= cap for every job inside the 480 s, and path sums <= 480 s.
Output: out/c4_budget.json
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ck_lib as CL  # noqa: E402
import numpy as np  # noqa: E402

PESS_RATIO = 86.2 / 42.7
REAL_OVER_PROXY = 0.94


def jobs(r, N):
    pre = [("KF0", 2048, "t"), ("CALZ", 2048, "c"), ("CALT", 2048, "c"), ("CALZXT", 2048, "c")]
    A = [("KAT2", N, "t"), ("KAT3", N, "t"), ("KF", N, "t"), ("CALA", 8192, "c"), ("CALB", 8192, "c"),
         ("CALC", 2048, "c"), ("CALD", 2048, "c")]
    B = [(f"T{d}", N, "t") for d in range(1, r)] + [("KAT2", N, "t"), ("KAT3", N, "t"), ("KF", N, "t")] + \
        [(c, 2048, "c") for c in ("CALA", "CALB", "CALC", "CALD")]
    return dict(PRE=pre, A=A, B=B)


def budget(r, m, N, len_base_us, cal_scale=1.0):
    lb = dict(t=len_base_us * 1e-6, c=10.0e-6 * cal_scale)
    lp = dict(t=len_base_us * PESS_RATIO * 1e-6, c=29.2e-6 * cal_scale)
    J = jobs(r, N)
    info = {}
    for j, pubs in J.items():
        S = sum(s for _, s, _ in pubs)
        n = len(pubs)
        base = 2.0 + sum(s * (250e-6 + lb[k]) for _, s, k in pubs)
        pess = 5.0 * n + sum(s * (500e-6 + lp[k]) for _, s, k in pubs)
        info[j] = dict(n_pubs=n, shots=S, base_per_job=base, pess_per_pub=pess)
    nA, nB = info["A"]["n_pubs"], info["B"]["n_pubs"]
    SA, SB = info["A"]["shots"], info["B"]["shots"]
    out = dict(r=r, m=m, N=N, len_base_us=len_base_us, len_pess_us=len_base_us * PESS_RATIO, jobs=info,
               base_total=sum(v["base_per_job"] for v in info.values()),
               pess_total=sum(v["pess_per_pub"] for v in info.values()))
    for var, reserve, inside_pre in (("P", 35.0, True), ("S", 80.0, True), ("v41", 0.0, False)):
        cs = (480.0 - 10.0 - reserve - 5.0 * (nA + nB)) / (SA + SB)
        caps = {"A": math.floor(5 * nA + SA * cs), "B": math.floor(5 * nB + SB * cs)}
        if inside_pre:
            caps["PRE"] = 35
        binding = {j: (caps[j] - 5 * info[j]["n_pubs"]) / info[j]["shots"] for j in caps}
        bj = min(binding, key=binding.get)
        h4 = all(info[j]["pess_per_pub"] <= caps[j] for j in caps)
        cap_sum = sum(caps.values())
        out[var] = dict(rule_c_star_ms=cs * 1e3, caps=caps, cap_sum=cap_sum,
                        binding_c_star_ms=binding[bj] * 1e3, binding_job=bj,
                        binding_by_job_ms={j: v * 1e3 for j, v in binding.items()}, H4=bool(h4 and cap_sum <= 480),
                        pess_over_cap={j: info[j]["pess_per_pub"] / caps[j] for j in caps})
    return out


def h4_max_N(r, m, len_base_us, cal_scale, var="P", cstar_min_ms=None):
    best = None
    for N in range(1024, 300000, 1024):
        b = budget(r, m, N, len_base_us, cal_scale)
        ok = b[var]["H4"] and (cstar_min_ms is None or b[var]["binding_c_star_ms"] >= cstar_min_ms)
        if ok:
            best = N
    return best


def canary_log10_bound(nbits, p, N=2048):
    """union (Chernoff) bound on P(modal cell != pattern) for a CAL PUB with independent per-bit error p."""
    q0 = (1 - p) ** nbits
    qc = p * (1 - p) ** (nbits - 1)
    per = N * math.log(1 - (math.sqrt(q0) - math.sqrt(qc)) ** 2)
    return (per + math.log((1 << nbits) - 1)) / math.log(10)


def order_guard(cells, Ma, Mb, z=8.0, frac=0.01):
    x = np.asarray(cells, np.int64)
    N = len(x)
    mb = int(round(math.log2(Mb)))
    for arr in (x, x >> mb, x & (Mb - 1)):
        A = int(np.count_nonzero(arr[1:] == arr[:-1]))
        c = np.bincount(arr).astype(float)
        E = float((c * (c - 1)).sum() / N)
        if A > E + z * math.sqrt(E + 1.0) + frac * N:
            return True
    return False


def main():
    idx = json.load(open(os.path.join(CL.OUT, "c1_index.json")))
    lens = {}
    for name, info in idx.items():
        if info["setting"] == "K-median" and info["factor"] == 1.0:
            lens[(info["r"], info["m"], info["B"])] = (info["dur_us_mean_keys"], info["dur_us"]["KF"])
    out = dict(designs={}, anchor={}, h4_max={})
    # r = 11 anchor with the registered lengths: reproduce v4.1 / v4.2 caps at N = 8,192
    out["anchor"]["r11_N8192"] = budget(11, 4, 8192, 42.7)
    out["anchor"]["r11_N6144"] = budget(11, 4, 6144, 42.7)
    for (r, m, B), (lt, lk) in sorted(lens.items()):
        lb = lt * REAL_OVER_PROXY
        cs = 10.0 / 8.0 if m == 5 else 1.0
        key = f"r{r}_m{m}{m}_B{B:g}"
        out["h4_max"][key] = dict(len_proxy_us=lt, len_kf_proxy_us=lk, len_base_us=lb,
                                  N_max_H4=h4_max_N(r, m, lb, cs), N_max_cstar_1p28=h4_max_N(r, m, lb, cs, cstar_min_ms=1.28),
                                  N_max_cstar_1p5=h4_max_N(r, m, lb, cs, cstar_min_ms=1.5))
        print(key, out["h4_max"][key], flush=True)
    # selected designs (producer's selected N) -- the feasibility verdict itself is assembled in c5
    sel = {"r13_m44_B80.5|12288": (13, 4, 80.5, 12288), "r13_m44_B80.5|16384": (13, 4, 80.5, 16384),
           "r13_m44_B80.5|2048": (13, 4, 80.5, 2048), "r17_m44_B201|13312": (17, 4, 201.0, 13312),
           "r17_m55_B201|11264": (17, 5, 201.0, 11264)}
    for k, (r, m, B, N) in sel.items():
        lt = lens[(r, m, B)][0]
        out["designs"][k] = budget(r, m, N, lt * REAL_OVER_PROXY, 10.0 / 8.0 if m == 5 else 1.0)
        b = out["designs"][k]
        print(k, f"base {b['base_total']:.1f} pess {b['pess_total']:.1f}", {v: (b[v]['caps'], round(b[v]['binding_c_star_ms'], 4),
              b[v]['binding_job'], b[v]['H4']) for v in ("P", "S", "v41")}, flush=True)
    # canaries: per-bit error 6 % (K-median x2 readout 3 % + relaxation 3 %), 8 and 10 record bits
    out["canary_log10_bound"] = {"8bits_p0.06": canary_log10_bound(8, 0.06), "10bits_p0.06": canary_log10_bound(10, 0.06)}
    print("canary", out["canary_log10_bound"])
    # order guard on honest i.i.d. row order at the selected N (x1.5): KF and the weakest key, 100 tables each
    import c2_margins as C2
    og = {}
    rng = np.random.default_rng(CL.seed_of("c4|order_guard"))
    for name, keys, N, r, m in (("r13_m44_K-median_x1.5_B80.5", ["KF", 2, 5, 11], 12288, 13, 4),
                                ("r13_m44_K-good_x1.5_B80.5", ["KF", 2, 5], 2048, 13, 4)):
        laws = C2.load_group(name)
        for k in keys:
            Q = np.clip(laws[k], 0, None)
            Q = Q / Q.sum()
            fl = sum(order_guard(rng.choice(len(Q), size=N, p=Q), 1 << m, 1 << m) for _ in range(100))
            og[f"{name}|{k}|N{N}"] = f"{fl}/100"
    dl = C2.delivered_r11()["K-median-x1.5"]
    for k in ("KF", 7, 2):
        Q = np.clip(dl[k], 0, None)
        Q = Q / Q.sum()
        fl = sum(order_guard(rng.choice(256, size=6144, p=Q), 16, 16) for _ in range(100))
        og[f"r11_delivered_x1.5|{k}|N6144"] = f"{fl}/100"
    out["order_guard_flags"] = og
    print("order guard", og)
    json.dump(out, open(os.path.join(CL.OUT, "c4_budget.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
