# V-F1 / RE-T 검증 3: 비트 순서 규약 4가지에서 무잡음 법칙의 저자식 해독 분포 (vt1이 만든 이상 법칙 사용).
# 사용: python -I vt3_parse_variants.py <vt1_problem.json 경로 접두> <out.json>
import sys, json
import numpy as np
pref, out_p = sys.argv[1], sys.argv[2]
res = {}
for tag, n, claimed in [("5bit", 5, 7), ("6bit", 6, 42)]:
    M = 1 << n
    law = np.load(pref.replace(".json", "_ideal_%s.npy" % tag))   # law[a, b], 주 파싱 좌표
    # 주 파싱 좌표 (a, b)에서 측정 정수로: a = rev(a_meas), b = rev(b_meas)
    rev = np.array([int(format(x, "0%db" % n)[::-1], 2) for x in range(M)])
    P_meas = np.zeros((M, M))  # [a_meas, b_meas]
    for a in range(M):
        for b in range(M):
            P_meas[rev[a], rev[b]] += law[a, b]
    # 키 문자열 = format(a_meas + b_meas*M, 2n비트) = b_meas 비트(높은 쪽) | a_meas 비트
    variants = {
        "main_rev(key[n:]),rev(key[:n])": lambda am, bm: (rev[am], rev[bm]),
        "noreverse key[n:],key[:n] (Codex 'corrected')": lambda am, bm: (am, bm),
        "swap+rev rev(key[:n]),rev(key[n:])": lambda am, bm: (rev[bm], rev[am]),
        "swap noreverse key[:n],key[n:]": lambda am, bm: (bm, am),
    }
    out = {}
    for nm, f in variants.items():
        dec = {}; pc = 0.0
        for am in range(M):
            for bm in range(M):
                p = P_meas[am, bm]
                if p < 1e-15: continue
                a, b = f(am, bm)
                if b % 2 == 1:
                    k = (-int(a) * pow(int(b), -1, M)) % M
                    dec[k] = dec.get(k, 0) + p
                    if k == claimed: pc += p
        out[nm] = dict(P_claimed=pc, n_values=len(dec), top=sorted(((round(v, 6), k) for k, v in dec.items()), reverse=True)[:4])
    res[tag] = out
json.dump(res, open(out_p, "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
