"""V-synth step 8 (extra): own branch-statevector simulation of every W4 circuit (ops JSON) and comparison with the
ideal P(u,v|d) computed here (Fejer kernels).  d is read from the file's evaluation label only to pick the ideal.
Output: out/e2e_w4.json"""
import glob, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vs_lib as V

W4 = "/Users/topamini/code/양자연구/research/r6_m4_redesign/w4_eval"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
X = np.array([[0, 1], [1, 0]], dtype=complex)
SX = 0.5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]], dtype=complex)


def rz(t):
    return np.diag([np.exp(-0.5j * t), np.exp(0.5j * t)])


def apply(psi, op):
    n = 5
    T = psi.reshape((2,) * n)
    if op[0] == "cz":
        a, b = op[1], op[2]
        idx = [slice(None)] * n
        idx[n - 1 - a] = 1; idx[n - 1 - b] = 1
        T = T.copy(); T[tuple(idx)] *= -1
        return T.reshape(-1)
    M = rz(float(op[2])) if op[0] == "rz" else SX if op[0] == "sx" else X
    ax = n - 1 - op[1]
    T = np.moveaxis(np.tensordot(M, T, axes=([1], [ax])), 0, ax)
    return T.reshape(-1)


def run(ops):
    br = [(np.eye(32, dtype=complex)[0], {})]  # (state, record)
    for op in ops:
        nb = []
        for psi, rec in br:
            if op[0] == "measure":
                q, (reg, i) = op[1], op[2]
                for v in (0, 1):
                    mask = np.array([((x >> q) & 1) == v for x in range(32)])
                    phi = np.where(mask, psi, 0)
                    if np.vdot(phi, phi).real > 1e-20:
                        r2 = dict(rec); r2[(reg, i)] = v
                        nb.append((phi, r2))
            elif op[0] == "if":
                reg, i = op[1]
                if rec.get((reg, i)) == 1:
                    for o in op[2]:
                        psi = apply(psi, o)
                nb.append((psi, rec))
            else:
                nb.append((apply(psi, op), rec))
        br = nb
    return br


def fejer(M, x):
    f = x - round(x)
    if abs(f) < 1e-15:
        return 1.0
    return (math.sin(math.pi * M * f) / (M * math.sin(math.pi * f))) ** 2


def ideal(d, ma, mb):
    Ma, Mb = 1 << ma, 1 << mb
    P = np.zeros((Ma, Mb))
    for k in range(11):
        for u in range(Ma):
            for v in range(Mb):
                P[u, v] += fejer(Ma, k / 11 - u / Ma) * fejer(Mb, (k * d % 11) / 11 - v / Mb) / 11
    return P


res = {}
worst = 0.0
for f in sorted(glob.glob(f"{W4}/circuits/ops/*.json")):
    c = json.load(open(f))
    ma, mb, d = c["m_a"], c["m_b"], c["key_d_for_evaluation_only"]
    ops = [tuple(o) if o[0] != "if" else ("if", tuple(o[1]), [tuple(x) for x in o[2]]) for o in c["ops"]]
    ops = [("measure", o[1], tuple(o[2])) if o[0] == "measure" else o for o in ops]
    br = run(ops)
    P = np.zeros((1 << ma, 1 << mb))
    for psi, rec in br:
        u = sum(rec[("ca", i)] << i for i in range(ma))
        v = sum(rec[("cb", i)] << i for i in range(mb))
        P[u, v] += np.vdot(psi, psi).real
    tvd = 0.5 * float(np.abs(P - ideal(d, ma, mb)).sum())
    worst = max(worst, tvd)
    res[os.path.basename(f)] = {"tvd": tvd, "total_prob": float(P.sum())}
out = {"n": len(res), "max_tvd": worst, "per_file": res}
# negative control: same circuit scored against a different key
c = json.load(open(f"{W4}/circuits/ops/H-direct_T5_m44_d7.json")) if os.path.exists(f"{W4}/circuits/ops/H-direct_T5_m44_d7.json") else None
if c:
    ops = [tuple(o) if o[0] != "if" else ("if", tuple(o[1]), [tuple(x) for x in o[2]]) for o in c["ops"]]
    ops = [("measure", o[1], tuple(o[2])) if o[0] == "measure" else o for o in ops]
    P = np.zeros((16, 16))
    for psi, rec in run(ops):
        P[sum(rec[("ca", i)] << i for i in range(4)), sum(rec[("cb", i)] << i for i in range(4))] += np.vdot(psi, psi).real
    out["negative_control_H-direct_T5_m44_d7_vs_ideal_d8_tvd"] = 0.5 * float(np.abs(P - ideal(8, 4, 4)).sum())
json.dump(out, open(os.path.join(OUT, "e2e_w4.json"), "w"), indent=1)
print("circuits", out["n"], "max TVD", worst, "neg control", out.get("negative_control_H-direct_T5_m44_d7_vs_ideal_d8_tvd"))
