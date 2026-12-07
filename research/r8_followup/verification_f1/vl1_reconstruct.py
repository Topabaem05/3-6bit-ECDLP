# V-F1 / RE-L 검증 1: 곡선 재구성, Q의 색인 = d, 회로 상수, 실행 로그 파싱.
# 사용: python -I vl1_reconstruct.py <input_curves.json> <executions_dir> <out.json>
import sys, os, json, re, math

curves_p, exe_dir, out_p = sys.argv[1:4]


def is_prime(n):
    if n < 2: return False
    i = 2
    while i * i <= n:
        if n % i == 0: return False
        i += 1
    return True


def ec_add(P, Qp, p):
    if P is None: return Qp
    if Qp is None: return P
    (x1, y1), (x2, y2) = P, Qp
    if x1 == x2 and (y1 + y2) % p == 0: return None
    if P == Qp:
        l = (3 * x1 * x1) * pow(2 * y1, -1, p) % p
    else:
        l = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (l * l - x1 - x2) % p
    return (x3, (l * (x1 - x3) - y1) % p)


def ec_mul(k, P, p):
    R = None; A = P
    while k:
        if k & 1: R = ec_add(R, A, p)
        A = ec_add(A, A, p); k >>= 1
    return R


def count_points(p):  # y^2 = x^3 + 7
    c = 1
    for x in range(p):
        r = (x * x * x + 7) % p
        if r == 0: c += 1
        elif pow(r, (p - 1) // 2, p) == 1: c += 2
    return c


data = json.load(open(curves_p))
want = [4, 6, 7, 8, 9, 10, 16, 17]
recon = {}
for cobj in data:
    bl = cobj["bit_length"]
    if bl not in want: continue
    p = cobj["prime"]; n = cobj["subgroup_order"]; G = tuple(cobj["generator_point"]); Q = tuple(cobj["public_key"]); d = cobj["private_key"]
    onG = (G[1] ** 2 - G[0] ** 3 - 7) % p == 0; onQ = (Q[1] ** 2 - Q[0] ** 3 - 7) % p == 0
    nG_O = ec_mul(n, G, p) is None
    dG_Q = ec_mul(d, G, p) == Q
    # Q의 색인: [O, G, 2G, ...]를 차례로 만들어 Q를 찾는다 (코드의 enumerate_group와 같은 정의)
    cur = None; idx = None
    for i in range(n):
        if cur == Q: idx = i; break
        cur = ec_add(cur, G, p)
    nE = count_points(p)
    n_bits = (n - 1).bit_length()
    recon[bl] = dict(p=p, n=n, G=G, Q=Q, d_public=d, G_on=onG, Q_on=onQ, n_prime=is_prime(n), nG_is_O=nG_O,
                     dG_eq_Q=dG_Q, index_of_Q=idx, index_eq_d=(idx == d), E_order=nE, cofactor=nE // n if nE % n == 0 else None,
                     n_bits=n_bits, t_std=n_bits + 1, t_ripple=n_bits,
                     ripple_qubits=4 * n_bits + 5, ripple_measured_bits=2 * n_bits + n_bits + 1,
                     k_gate_constants=[(pow(2, i, n) * d) % n for i in range(n_bits + 1)][:4])

# 실행 로그
logs = {}
for fn in sorted(os.listdir(exe_dir)):
    if not fn.endswith(".txt"): continue
    txt = open(os.path.join(exe_dir, fn), encoding="utf-8").read()
    blocks = re.split(r"\(quantum\) PS [^>]*> python ", txt)
    runs = []
    for b in blocks[1:]:
        cmd = b.split("\n", 1)[0].strip()
        shots = int(re.search(r"--shots (\d+)", cmd).group(1)) if "--shots" in cmd else 8192
        g = lambda pat: (re.search(pat, b).group(1).strip() if re.search(pat, b) else None)
        runs.append(dict(cmd=cmd, shots=shots, strategy=g(r"Strategy: (.*)"), qubits=g(r"Qubits: (\d+)"),
                         backend=g(r"Backend: (\S+)"), depth=g(r"Transpiled depth: (\d+)"), twoq=g(r"Two-qubit gates: (\d+)"),
                         job=g(r"Job ID: (\S+)"), unique=g(r"Unique outcomes: (\d+)"),
                         result=g(r"RESULT: d = (\d+)"), failed=("FAILED" in b)))
    logs[fn] = runs

json.dump(dict(reconstruction=recon, logs=logs), open(out_p, "w"), indent=1)
for bl, r in recon.items():
    print(bl, {k: r[k] for k in ["p", "n", "d_public", "G_on", "Q_on", "n_prime", "nG_is_O", "dG_eq_Q", "index_of_Q", "E_order", "cofactor", "k_gate_constants"]})
for fn, runs in logs.items():
    for r in runs:
        print(fn, r["shots"], r["strategy"], r["qubits"], r["backend"], r["twoq"], r["depth"], r["job"], r["unique"], r["result"], r["failed"])
