# V-F1 / RE-T 검증 1: 문제 재구성, 파싱 점검, 무잡음 법칙(직접 만든 numpy 상태벡터).
# 사용: python -I vt1_problem.py <out.json> <c5.json> <c6.json> <result6.json>
import sys, json, math
import numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from vf1_lib import load_counts, parse_main, parse_visual, counts_grid, decode_bitarray, int_to_key

out_path, c5p, c6p, r6p = sys.argv[1:5]
res = {}

# ---- 1. 인쇄된 상위 계수(논문 21-22쪽, experiment76 결과 블록)와 파싱 대조 ----
printed5 = [((8, 11), 8, 63), ((12, 9), 20, 58), ((0, 3), 0, 54), ((1, 9), 7, 54), ((28, 1), 4, 53),
            ((0, 11), 0, 53), ((8, 9), 24, 53), ((8, 3), 8, 53), ((11, 3), 7, 41), ((25, 1), 7, 32)]
printed6 = [((6, 5), 50, 17), ((5, 39), 13, 16), ((38, 53), 50, 16), ((50, 7), 2, 16), ((36, 55), 4, 15),
            ((54, 39), 38, 15), ((39, 59), 59, 14), ((54, 33), 10, 14), ((38, 5), 18, 14), ((38, 39), 22, 14),
            ((6, 45), 34, 13), ((32, 19), 32, 13), ((2, 35), 42, 13)]


def top_invertibles(counts, n, ORDER):
    # 저자 코드 그대로: dict 순서를 유지한 안정 정렬(reverse=True도 안정).
    parsed = {}
    for k, v in counts.items():
        parsed[parse_main(k, n)] = v
    top = sorted(parsed.items(), key=lambda kv: kv[1], reverse=True)
    out = []
    for (a, b), f in top:
        if math.gcd(b, ORDER) != 1:
            continue
        kc = (-a * pow(b, -1, ORDER)) % ORDER
        out.append(((a, b), kc, f))
        if len(out) == 100:
            break
    return out


for tag, path, n, printed in [("5bit", c5p, 5, printed5), ("6bit", c6p, 6, printed6)]:
    counts, meta = load_counts(path)
    M = 1 << n
    g = counts_grid(counts, n)
    ti = top_invertibles(counts, n, M)
    chk = []
    for (ab, kk, cc) in printed:
        chk.append(dict(ab=ab, printed_k=kk, printed_count=cc, data_count=int(g[ab]),
                        decoded_k=(-ab[0] * pow(ab[1], -1, M)) % M))
    order_match = [list(x[0]) for x in ti[:len(printed)]]
    res[tag] = dict(shots_meta=meta.get("shots"), backend=meta.get("backend"), total=int(g.sum()),
                    distinct_keys=len(counts), printed_check=chk,
                    all_printed_counts_match=all(c["data_count"] == c["printed_count"] for c in chk),
                    all_printed_k_match=all(c["decoded_k"] == c["printed_k"] for c in chk),
                    top_list_first=order_match,
                    claimed_k_positions=[i for i, x in enumerate(ti) if x[1] == (7 if n == 5 else 42)])

# ---- 2. 6비트 BitArray와 계수 JSON 대조 ----
vals, nbits, shp = decode_bitarray(r6p)
c6, _ = load_counts(c6p)
from collections import Counter
cc = Counter(int_to_key(v, nbits) for v in vals)
res["6bit_bitarray"] = dict(shape=list(shp), num_bits=nbits, shots=int(len(vals)),
                            equal_to_counts_json=(dict(cc) == {k: int(v) for k, v in c6.items()}),
                            n_distinct=len(cc))

# ---- 3. 무잡음 법칙: 공개 회로를 직접 만든 numpy 상태벡터로 계산 ----
from qiskit.circuit.library import QFT
from qiskit.quantum_info import Operator


def qft_noswap_matrix(n):
    """qiskit QFT(n, do_swaps=False)의 행렬(라이브러리 정의를 그대로 가져옴; 교차 확인용)."""
    return Operator(QFT(n, do_swaps=False)).data


def analytic_variants(n):
    M = 1 << n
    w = np.exp(2j * np.pi / M)
    F = np.array([[w ** (u * j) for j in range(M)] for u in range(M)]) / np.sqrt(M)
    rev = np.array([int(format(x, "0%db" % n)[::-1], 2) for x in range(M)])
    R = np.zeros((M, M)); R[rev, np.arange(M)] = 1
    return {"F": F, "R@F": R @ F, "F@R": F @ R, "Fdag": F.conj().T, "R@Fdag": R @ F.conj().T}


def ideal_law(n, P_IDX, Q_IDX, U):
    M = 1 << n
    # 색인 = a + b*M + p*M^2 (qiskit 작은 끝 규약; a = 큐비트 0..n-1)
    st = np.zeros((M, M, M), dtype=complex)  # (p, b, a)
    st[0, :, :] = 1.0 / M  # H on a, b
    A = np.arange(M)
    for i in range(n):  # a 비트 i 제어 덧셈: p -> p + c (a_i = 1인 열만)
        c = (P_IDX * (1 << i)) % M
        if c:
            ctrl = ((A >> i) & 1) == 1
            st[:, :, ctrl] = np.roll(st[:, :, ctrl], c, axis=0)
    for i in range(n):  # b 비트 i 제어 덧셈
        c = (Q_IDX * (1 << i)) % M
        if c:
            ctrl = ((A >> i) & 1) == 1
            st[:, ctrl, :] = np.roll(st[:, ctrl, :], c, axis=0)
    # 오라클 점검: p == P*a + Q*b mod M 위에만 진폭
    aa, bb = np.meshgrid(A, A, indexing="xy")  # aa[b, a] = a
    pp = (P_IDX * aa + Q_IDX * bb) % M
    ok = np.allclose(np.abs(st[pp, bb, aa]), 1.0 / M)
    st = st @ U.T                                  # QFT on a (마지막 축)
    st = np.einsum("pba,cb->pca", st, U)           # QFT on b (가운데 축)
    prob = np.sum(np.abs(st) ** 2, axis=0)         # (b_meas, a_meas)
    return prob, ok


ideal = {}
for tag, n, P_IDX, Q_IDX, claimed in [("5bit", 5, 1, 23, 7), ("6bit", 6, 11, 14, 42)]:
    M = 1 << n
    U = qft_noswap_matrix(n)
    av = analytic_variants(n)
    which = [k for k, V in av.items() if np.allclose(U, V)]
    prob, ok = ideal_law(n, P_IDX, Q_IDX, U)
    # 측정 키: c[i] = a_i, c[n+i] = b_i, 문자열 = c_{2n-1}..c_0
    law = np.zeros((M, M))
    lawv = np.zeros((M, M))
    for bm in range(M):
        for am in range(M):
            key = int_to_key(am + bm * M, 2 * n)
            a, b = parse_main(key, n)
            law[a, b] += prob[bm, am]
            a2, b2 = parse_visual(key, n)
            lawv[a2, b2] += prob[bm, am]
    supp = [(int(a), int(b)) for a, b in zip(*np.nonzero(law > 1e-12))]
    s = (Q_IDX * pow(P_IDX, -1, M)) % M
    on_line = all(b == (s * a) % M for a, b in supp)
    dec = {}
    for a, b in supp:
        if b % 2 == 1:
            kk = (-a * pow(b, -1, M)) % M
            dec[kk] = dec.get(kk, 0) + law[a, b]
    p_claim = sum(law[a, b] for a in range(M) for b in range(M)
                  if b % 2 == 1 and (-a * pow(b, -1, M)) % M == claimed)
    decv = {}
    for a in range(M):
        for b in range(M):
            if lawv[a, b] > 1e-12 and b % 2 == 1:
                kk = (-a * pow(b, -1, M)) % M
                decv[kk] = decv.get(kk, 0) + lawv[a, b]
    ideal[tag] = dict(qiskit_QFT_noswap_equals=which, oracle_index_check=bool(ok),
                      total_prob=float(law.sum()), support_size=len(supp),
                      support_is_line_v_eq_s_u=bool(on_line), s=int(s),
                      max_cell_prob=float(law.max()), P_b_odd=float(law[:, 1::2].sum()),
                      author_decode_distribution={int(k): round(float(v), 12) for k, v in dec.items()},
                      P_decode_to_claimed=float(p_claim),
                      visual_parse_decode_distribution={int(k): round(float(v), 12) for k, v in decv.items()},
                      Q_label_times_Pinv=int(s))
    np.save(out_path.replace(".json", "_ideal_%s.npy" % tag), law)
res["ideal"] = ideal
res["arith"] = {"7*23 mod 32": (7 * 23) % 32, "inv7 mod 32": pow(7, -1, 32), "42*11": 42 * 11,
                "462 mod 64": 462 % 64, "inv11 mod 64": pow(11, -1, 64), "14*35 mod 64": (14 * 35) % 64,
                "-inv23 mod 32": (-pow(23, -1, 32)) % 32}
json.dump(res, open(out_path, "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str)[:6000])
