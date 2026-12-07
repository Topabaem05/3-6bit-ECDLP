# V-F1 / RE-L 검증 4: 로그의 Unique outcomes를 균일 표집 기대값과 비교.
# 사용: python -I vl4_unique.py <out.json>
import sys, json, math
from scipy.stats import poisson, norm
out_p = sys.argv[1]
rows = [("4 dense", 11, 8192, 1869), ("4g", 11, 256, 232), ("4o", 17, 8192, 7434), ("4a", 17, 8192, 6035),
        ("6 dense", 17, 8192, 3776), ("6o", 25, 8192, 8137), ("8 perm", 26, 8192, 8128), ("9 perm", 29, 8192, 8168),
        ("10 perm", 32, 1024, 1024), ("16 ripple", 46, 20000, 20000), ("17 ripple", 49, 20000, 20000)]
res = {}
for name, bits, S, obs in rows:
    K = 2.0 ** bits
    q1 = (1 - 1 / K) ** S; q2 = (1 - 2 / K) ** S
    E = K * (1 - q1)
    V = K * (K - 1) * q2 + K * q1 - K * K * q1 * q1
    sd = math.sqrt(max(V, 0))
    lam = S - E  # 기대 충돌 수
    coll = S - obs
    p_le = float(norm.cdf((obs - E) / sd)) if sd > 1 and lam > 30 else float(poisson.sf(coll - 1, lam))
    res[name] = dict(bits=bits, shots=S, observed=obs, expected_uniform=E, sd=sd, expected_collisions=lam,
                     observed_collisions=coll, p_obs_le=p_le)
    print(name, obs, round(E, 1), round(sd, 2), round(lam, 3), coll, p_le)
json.dump(res, open(out_p, "w"), indent=1)
