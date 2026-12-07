# V-F1 / RE-L 검증 2: 공개 추출 절차의 잡음 통과율(균일 비트, 편향 비트), 6비트 대조 실험 검정.
# 사용: python -I vl2_noise.py <vl1_reconstruct.json> <out.json> <T_mc>
import sys, json, math
import numpy as np
from scipy.stats import binom

rec_p, out_p, T_MC = sys.argv[1], sys.argv[2], int(sys.argv[3])
R = json.load(open(rec_p))["reconstruction"]
rng = np.random.default_rng(31207)


def val_dist(bits, n, q=0.5):
    """bits개 독립 비트(P(1)=q)의 정수값 mod n 분포."""
    v = np.arange(1 << bits)
    pc = np.array([bin(x).count("1") for x in v])
    pv = q ** pc * (1 - q) ** (bits - pc)
    out = np.zeros(n); np.add.at(out, v % n, pv)
    return out


def ec_add(P, Qp, p):
    if P is None: return Qp
    if Qp is None: return P
    (x1, y1), (x2, y2) = P, Qp
    if x1 == x2 and (y1 + y2) % p == 0: return None
    l = ((3 * x1 * x1) * pow(2 * y1, -1, p) if P == Qp else (y2 - y1) * pow(x2 - x1, -1, p)) % p
    x3 = (l * l - x1 - x2) % p
    return (x3, (l * (x1 - x3) - y1) % p)


def coord_r_dist(c, q=0.5):
    """좌표 전략: id 비트 1이면 r = 0, 아니면 (x, y)가 <G>의 점이면 그 색인, 아니면 버림."""
    p, n = c["p"], c["n"]; G = tuple(c["G"]); f = p.bit_length(); pb = 2 * f + 1
    pr = np.zeros(n)
    pr[0] += q  # id 비트 = 1
    cur = None
    for i in range(n):
        if cur is not None:
            x, y = cur
            ones = bin(x).count("1") + bin(y).count("1")
            pr[i] += (1 - q) * q ** ones * (1 - q) ** (2 * f - ones)
        cur = ec_add(cur, G, p)
    return pr, pb


def direct_h(Pj, Pk, Pr, d, n):
    # c(s) = sum_j Pj(j) Pr((j+s) mod n): 순환 상호상관 (FFT)
    c = np.real(np.fft.ifft(np.conj(np.fft.fft(Pj)) * np.fft.fft(Pr)))
    ks = np.arange(1, n)
    return float(np.sum(Pk[1:] * c[(d * ks) % n]))


def sample_from(P, size):
    cp = np.cumsum(P); u = rng.random(size) * cp[-1]
    return np.searchsorted(cp, u)  # P가 합 < 1(버림 포함)이면 그 질량을 값 n으로 표시


def mc_success(Pj, Pk, Pr_full, d, n, S, T, pairs=True, chunk=None):
    """Pr_full: 길이 n+1, 마지막 칸 = 버림 확률."""
    chunk = chunk or max(1, min(T, int(4e6 // max(S, 1))))
    succ = 0; done = 0
    while done < T:
        t = min(chunk, T - done)
        j = sample_from(Pj, (t, S)); k = sample_from(Pk, (t, S)); r = sample_from(Pr_full, (t, S))
        valid = r < n
        s = (j + d * k) % n
        direct = np.any(valid & (k != 0) & (r == s), axis=1)
        ok = direct
        if pairs:
            key = np.where(valid, r * n + s, -1 - np.arange(S)[None, :])  # 버린 샷은 서로 다른 음수 키
            comp = key.astype(np.int64) * n + k
            cs = np.sort(comp, axis=1)
            samekey = (cs[:, 1:] // n == cs[:, :-1] // n) & (cs[:, 1:] // n >= 0)
            diffk = cs[:, 1:] != cs[:, :-1]
            ok = ok | np.any(samekey & diffk, axis=1)
        succ += int(ok.sum()); done += t
    p = succ / T
    return p, math.sqrt(max(p * (1 - p), 1e-12) / T)


runs = [  # (이름, 챌린지, 전략, 샷)
    ("4", 4, "dense", 8192), ("4o", 4, "coord", 8192), ("4a", 4, "coord", 8192), ("4g", 4, "semi", 256),
    ("6", 6, "dense", 8192), ("6o", 6, "coord", 8192), ("6g", 6, "semi", 256), ("7", 7, "semi", 256),
    ("8", 8, "perm", 8192), ("9", 9, "perm", 8192), ("10", 10, "perm", 1024),
    ("16", 16, "ripple", 20000), ("17", 17, "ripple", 20000), ("6ctl_8shots", 6, "dense", 8)]
out = {}
for name, ch, strat, S in runs:
    c = R[str(ch)]; n, d, nb = c["n"], c["d_public"], c["n_bits"]
    t = nb if strat == "ripple" else nb + 1
    Pj = val_dist(t, n); Pk = val_dist(t, n)
    if strat == "coord":
        Pr, pb = coord_r_dist(c)
    elif strat == "ripple":
        pb = nb + 1; Pr = val_dist(pb, n)
    else:
        pb = nb; Pr = val_dist(pb, n)
    h = direct_h(Pj, Pk, Pr, d, n)
    Pdir = 1 - (1 - h) ** S
    o = dict(n=n, d=d, t=t, point_bits=pb, measured_bits=2 * t + pb, shots=S, h_direct=h, n_times_h=n * h,
             expected_direct_hits=S * h, P_direct_only=Pdir, log10_one_minus_Pdirect=(S * math.log10(1 - h)))
    if strat != "ripple" and Pdir < 1 - 1e-6:
        Pr_full = np.append(Pr, max(0.0, 1 - Pr.sum()))
        T = T_MC if S <= 16 else 20000
        p, se = mc_success(Pj, Pk, Pr_full, d, n, S, T)
        o["P_success_direct_plus_pair_MC"] = p; o["MC_se"] = se; o["MC_trials"] = T
    out[name] = o

# 다른 키에서의 샷당 직접 적중 확률(균일 비트) — 키 대칭성 점검
for name in ["16", "17", "10"]:
    c = R[name]; n, nb = c["n"], c["n_bits"]; t = nb if name in ("16", "17") else nb + 1
    pb = nb + 1 if name in ("16", "17") else nb
    Pj = val_dist(t, n); Pr = val_dist(pb, n)
    keys = rng.integers(1, n, 200)
    hs = [n * direct_h(Pj, Pj, Pr, int(dd), n) for dd in keys]
    out[name]["n_h_over_200_random_keys_min_max"] = [float(min(hs)), float(max(hs))]

# 16과 17이 모두 잡음으로 성공할 확률
out["P_16_and_17_noise"] = out["16"]["P_direct_only"] * out["17"]["P_direct_only"]

# 6비트 대조: 10회 x 8샷, 4회 성공
ctl = {}
c = R["6"]; n, d, nb = c["n"], c["d_public"], c["n_bits"]
for q in [0.5, 0.45, 0.3, 0.196, 0.15]:
    Pj = val_dist(nb + 1, n, q); Pr = val_dist(nb, n, q)
    Pr_full = np.append(Pr, 0.0)
    p0, se = mc_success(Pj, Pj, Pr_full, d, n, 8, T_MC)
    pdir = 1 - (1 - direct_h(Pj, Pj, Pr, d, n)) ** 8
    ctl["q=%g" % q] = dict(p0_direct_plus_pair=p0, se=se, p0_direct_only=pdir, P_X_ge_4=float(binom.sf(3, 10, p0)))
ctl["README_p0=0.20"] = dict(P_X_ge_4=float(binom.sf(3, 10, 0.20)))
ctl["uniform_candidate_p0=1-(30/31)^8"] = dict(p0=1 - (30 / 31) ** 8, P_X_ge_4=float(binom.sf(3, 10, 1 - (30 / 31) ** 8)))
# 혼합 e-값 (p ~ U(0,1)): ∫ C(10,4) p^4 (1-p)^6 dp / L(p0) = (1/11) / [C(10,4) p0^4 (1-p0)^6]
for key in list(ctl):
    p0 = ctl[key].get("p0_direct_plus_pair", ctl[key].get("p0", 0.20 if "README" in key else None))
    if p0:
        ctl[key]["mixture_e_value_U01"] = (1 / 11) / (math.comb(10, 4) * p0 ** 4 * (1 - p0) ** 6)
from scipy.stats import beta
ctl["observed_4_of_10_CP95"] = [float(beta.ppf(0.025, 4, 7)), float(beta.ppf(0.975, 5, 6))]
out["control_6bit"] = ctl
json.dump(out, open(out_p, "w"), indent=1)
print(json.dumps(out, indent=1))
