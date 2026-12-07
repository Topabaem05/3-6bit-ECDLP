# V-F1 / FR-C 검증: 곡선 목록, 표준 곡선과 생성점, 라벨 순열, F7 동형, 식별 가능성, heavy-hex 6큐비트 모양.
# 사용: python -I vc1_catalog.py <out.json>
import sys, json, math, itertools
import numpy as np

out_p = sys.argv[1]
RSET = [11, 13, 17, 19, 23, 29, 31]
PR = [p for p in range(5, 48) if all(p % q for q in range(2, int(p ** 0.5) + 1))]


def points(p, a, b):
    pts = [(x, y) for x in range(p) for y in range(p) if (y * y - x ** 3 - a * x - b) % p == 0]
    return sorted(pts)


def add(P, Q, p, a):
    if P is None: return Q
    if Q is None: return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % p == 0: return None
    l = ((3 * x1 * x1 + a) * pow(2 * y1, -1, p) if P == Q else (y2 - y1) * pow(x2 - x1, -1, p)) % p
    x3 = (l * l - x1 - x2) % p
    return (x3, (l * (x1 - x3) - y1) % p)


res = {"primes": PR}
order = {}
for p in PR:
    for a in range(p):
        for b in range(p):
            if (4 * a ** 3 + 27 * b * b) % p == 0: continue
            order[(p, a, b)] = len(points(p, a, b)) + 1
cat = {}
for r in RSET:
    c1 = sorted([k for k, v in order.items() if v == r])
    per_p = {}
    for (p, a, b) in c1: per_p[p] = per_p.get(p, 0) + 1
    std = c1[0]; pts = points(*std); G = pts[0]
    # 라벨: O -> 0, 아핀 점 사전식 1..r-1; [k]G 라벨
    lab = {None: 0}; lab.update({P: i + 1 for i, P in enumerate(pts)})
    kg = []; cur = None
    for k in range(r):
        kg.append(lab[cur]); cur = add(cur, G, std[0], std[1])
    sub = sorted([k for k, v in order.items() if v % r == 0 and v > r], key=lambda k: (k[0], k[1], k[2]))
    cat[r] = dict(n_cofactor1=len(c1), per_p=per_p, standard=std, G=G, anomalous=(std[0] == r), kG_labels=kg,
                  kG_is_rcycle=(sorted(kg) == list(range(r))),
                  smallest_cofactor_curve=(sub[0] + (order[sub[0]], order[sub[0]] // r)) if sub else None,
                  L_bits=math.ceil(math.log2(r)))
res["catalog"] = cat
# F7, r = 11 곡선들의 동형 (x,y) -> (u^2 x, u^3 y)
p = 7
f7 = sorted([kk for kk, v in order.items() if v == 11 and kk[0] == 7])
iso = {}
for (pp, a, b) in f7:
    for u in range(1, 7):
        a2, b2 = (a * pow(u, 4, p)) % p, (b * pow(u, 6, p)) % p
        iso.setdefault(f"{a},{b}", []).append((u, (a2, b2)))
res["F7_r11_curves"] = f7
res["F7_isomorphisms_u_to_ab"] = iso
# 표준 (1,6)과 기준 (2,6)의 라벨 대응: 표준 점 P -> (u^2 x, u^3 y)가 (2,6) 곡선 위에 있는 u
std_pts = points(7, 1, 6); ref_pts = points(7, 2, 6)
corr = None
for u in range(1, 7):
    img = [((u * u * x) % 7, (u ** 3 * y) % 7) for (x, y) in std_pts]
    if all(P in ref_pts for P in img):
        corr = dict(u=u, std_label_to_ref_label=[ref_pts.index(P) + 1 for P in img]); break
res["F7_std_to_ref"] = corr
res["ref_curve_G13_label"] = ref_pts.index((1, 3)) + 1


# ---- 식별 가능성 (SPEC 공식) ----
def fejer(x, M):
    s = np.sin(np.pi * x)
    out = np.where(np.abs(s) < 1e-12, 1.0, (np.sin(np.pi * M * x) / (M * np.where(np.abs(s) < 1e-12, 1, s))) ** 2)
    return out


def ideal(r, ma, mb):
    Ma, Mb = 1 << ma, 1 << mb
    u = np.arange(Ma); v = np.arange(Mb); k = np.arange(r)
    A = fejer(k[:, None] / r - u[None, :] / Ma, Ma)  # (k, u)
    laws = []
    for d in range(1, r):
        B = fejer((k[:, None] * d % r) / r - v[None, :] / Mb, Mb)  # (k, v)
        laws.append((A.T @ B) / r)
    return np.array(laws)  # (r-1, Ma, Mb)


ident = {}
for r in RSET:
    rows = {}
    for ma in range(2, 7):
        for mb in range(2, 7):
            P = ideal(r, ma, mb).reshape(r - 1, -1); n = P.shape[1]
            tv = 0.5 * np.abs(P[:, None] - P[None]).sum(2); np.fill_diagonal(tv, 9)
            d2 = n * ((P[:, None] - P[None]) ** 2).sum(2); np.fill_diagonal(d2, 1e9)
            al = [(i + 1, j + 1) for i in range(r - 1) for j in range(i + 1, r - 1) if tv[i, j] < 1e-9]
            i, j = np.unravel_index(np.argmin(d2), d2.shape)
            marg = max(np.abs(P.reshape(r - 1, 1 << ma, 1 << mb).sum(2) - P[0].reshape(1 << ma, 1 << mb).sum(1)).max(),
                       np.abs(P.reshape(r - 1, 1 << ma, 1 << mb).sum(1) - P[0].reshape(1 << ma, 1 << mb).sum(0)).max())
            rows[(ma, mb)] = dict(min_tvd=float(tv.min()), min_d2=float(d2.min()), d2_pair=(int(min(i, j) + 1), int(max(i, j) + 1)),
                                  aliases=al, marg_dev=float(marg), norm=float(np.abs(P.sum(1) - 1).max()))
    m = math.ceil(math.log2(r))
    smallest = None
    for tot in range(4, 13):
        c = [k for k, v in rows.items() if sum(k) == tot and not v["aliases"]]
        if c: smallest = (tot, c); break
    ident[r] = dict(default=(m, m), default_row=rows[(m, m)], smallest_identifiable=smallest, row44=rows[(4, 4)],
                    max_marg_dev=max(v["marg_dev"] for v in rows.values()), max_norm_dev=max(v["norm"] for v in rows.values()),
                    r11_22_aliases=rows[(2, 2)]["aliases"] if r == 11 else None,
                    r17_33_min_tvd=rows[(3, 3)]["min_tvd"] if r == 17 else None)
res["identifiability"] = ident

# ---- heavy-hex 연결 부분집합 모양 ----
from qiskit.transpiler import CouplingMap
hh = {}
for dist in (7, 9):
    cm = CouplingMap.from_heavy_hex(dist)
    nq = cm.size()
    adj = {i: set() for i in range(nq)}
    for a_, b_ in cm.get_edges():
        adj[a_].add(b_); adj[b_].add(a_)

    def enum(k):  # ESU 열거: 연결된 꼭짓점 집합
        found = set()
        def ext(S, extn, v):
            if len(S) == k:
                found.add(frozenset(S)); return
            extn = set(extn)
            while extn:
                w = extn.pop()
                newext = extn | {u for u in adj[w] if u > v and u not in S and all(u not in adj[s] for s in S)}
                ext(S | {w}, newext, v)
        for v in range(nq):
            ext({v}, {u for u in adj[v] if u > v}, v)
        return found

    shapes = {}
    for k in (5, 6):
        for S in enum(k):
            E = [(x, y) for x in S for y in adj[x] if y in S and x < y]
            degs = sorted([sum(1 for y in adj[x] if y in S) for x in S], reverse=True)
            cyc = len(E) != k - 1
            if degs[0] <= 2: nm = f"path{k}"
            elif k == 5: nm = "S(1,1,2)"
            else:
                hub = [x for x in S if sum(1 for y in adj[x] if y in S) == 3]
                if len(hub) == 2: nm = "double-star"
                elif degs[0] == 3:
                    h = hub[0]
                    # 허브에서 각 가지 길이
                    lens = []
                    for nb in adj[h] & S:
                        L, prev, cur = 1, h, nb
                        while True:
                            nxt = [y for y in adj[cur] if y in S and y != prev]
                            if not nxt: break
                            prev, cur = cur, nxt[0]; L += 1
                        lens.append(L)
                    nm = "S" + str(tuple(sorted(lens)))
                else: nm = f"deg{degs[0]}"
            if cyc: nm += "+cycle"
            shapes[f"{k}:{nm}"] = shapes.get(f"{k}:{nm}", 0) + 1
    hh[dist] = dict(n_qubits=nq, max_degree=max(len(v) for v in adj.values()), shapes=shapes)
res["heavy_hex"] = hh
json.dump(res, open(out_p, "w"), indent=1, default=lambda o: list(o) if isinstance(o, (tuple, set)) else str(o))
for r in RSET:
    c = cat[r]; i = ident[r]
    print(r, c["standard"], c["G"], c["per_p"], c["smallest_cofactor_curve"], "| default", i["default"],
          round(i["default_row"]["min_tvd"], 3), round(i["default_row"]["min_d2"], 2), i["default_row"]["d2_pair"],
          "| smallest", i["smallest_identifiable"], "| (4,4) D2", round(i["row44"]["min_d2"], 2), i["row44"]["d2_pair"],
          "| marg", i["max_marg_dev"])
print("r31 kG", cat[31]["kG_labels"])
print("F7", res["F7_r11_curves"], res["F7_std_to_ref"], res["F7_isomorphisms_u_to_ab"])
print("r11 (2,2) aliases", ident[11]["r11_22_aliases"], "r17 (3,3) min tvd", ident[17]["r17_33_min_tvd"])
print(json.dumps(hh, indent=1))
