"""v6_blocks.py -- criterion B spot check on the DELIVERED W5 files (own code: EC arithmetic, block cutter, unitary builder).

Every stage block is cut out of the 12 primary_m44 + 12 backup_m43 files (stage template: H(ctrl) | block |
old-bit corrections | H(ctrl) | measure | conditional X). The register assignment is not read from any producer file:
the script tries all 24 assignments of the register bits to the 4 non-control qubits and requires ONE assignment that is
valid for every stage of the circuit. Checked per block (SPEC section 2, lexicographic frames):
  full-domain (b-stages, and a-stages when tested strictly): all 32 columns, one global phase, used labels follow
      pi_C^c, unused labels (11..15) only permuted among themselves;
  SPEC section 8 R-variant (a-stages): only the 2|D_k| columns of the reachable domain D_k = {[j 2^(m_a-k)]G}.
The b-stage constants come from the referee-sealed Q (evaluation only). Also reports how many a-blocks are NOT exact on
the full domain (literal MILESTONE B wording "all 32 basis states").
Output: out/v6_blocks.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I v6_blocks.py
"""
import itertools
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vlib as V  # noqa: E402

R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
sealed = json.load(open(os.path.join(R6, "w5_campaign/referee_sealed/sealed_manifest.json")))
P_MOD, A_COEF = 7, 2
O = None


def add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    (x1, y1), (x2, y2) = P, Q
    if x1 == x2 and (y1 + y2) % P_MOD == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + A_COEF) * pow(2 * y1, -1, P_MOD) % P_MOD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_MOD) % P_MOD
    x3 = (lam * lam - x1 - x2) % P_MOD
    return (x3, (lam * (x1 - x3) - y1) % P_MOD)


def mul(k, P):
    R = None
    for _ in range(k % 11):
        R = add(R, P)
    return R


G = (1, 3)
PTS = sorted(mul(k, G) for k in range(1, 11))
assert all((y * y - (x ** 3 + 2 * x + 6)) % 7 == 0 for x, y in PTS)
LABEL = {None: 0, **{p: i + 1 for i, p in enumerate(PTS)}}
POINT = {v: k for k, v in LABEL.items()}


def unitary(ops):
    U = np.eye(32, dtype=complex)
    idx = np.arange(32)
    for o in ops:
        if o[0] == "cz":
            s = np.where(((idx >> o[1]) & 1) & ((idx >> o[2]) & 1), -1.0, 1.0)
            U = s[:, None] * U
        else:
            q = o[1]
            M = V.U1(o)
            t = U.reshape(1 << (4 - q), 2, 1 << q, 32)
            U = np.einsum("ij,ajcb->aicb", M, t).reshape(32, 32)
    return U


def check_block(U, C, rq, ctrl, domain=None, tol=1e-9):
    """max deviation from SPEC section 2 (domain=None: all 32 columns; else only labels in domain)."""
    def idx(c, f):
        return (c << ctrl) | sum(((f >> j) & 1) << rq[j] for j in range(4))
    phase = None
    dev = 0.0
    labels = range(16) if domain is None else sorted(domain)
    for c in (0, 1):
        for lab in labels:
            col = U[:, idx(c, lab)]
            if lab <= 10:
                tgt = LABEL[add(POINT[lab], C)] if c else lab
                j = idx(c, tgt)
            else:  # unused label: must stay within unused labels, same control
                cand = [idx(c, f) for f in range(11, 16)]
                j = max(cand, key=lambda k: abs(col[k]))
            if phase is None:
                phase = col[j] / abs(col[j]) if abs(col[j]) > 0.5 else 1.0
            e = np.zeros(32, complex)
            e[j] = phase
            dev = max(dev, float(np.abs(col - e).max()))
    return dev


def cut_stages(ops, ctrl):
    stages = []
    seg = []
    for o in ops:
        seg.append(o)
        if o[0] == "if" and o[2] and o[2][0][0] == "x":
            stages.append(seg)
            seg = []
    assert not seg
    blocks = []
    for s in stages:
        assert s[-2][0] == "meas" and s[-1][0] == "if"
        body = s[:-2]
        assert [o[0] for o in body[:3]] == ["rz", "sx", "rz"] and all(o[1] == ctrl for o in body[:3])
        assert [o[0] for o in body[-3:]] == ["rz", "sx", "rz"] and all(o[1] == ctrl for o in body[-3:])
        mid = body[3:-3]
        k = next((i for i, o in enumerate(mid) if o[0] == "if"), len(mid))
        assert all(o[0] == "if" for o in mid[k:])
        blocks.append(mid[:k])
    return blocks


out = []
for setname, (ma, mb) in (("primary_m44", (4, 4)), ("backup_m43", (4, 3))):
    for fid in [f"T{i:02d}" for i in range(1, 11)] + ["K01", "K02"]:
        Q = tuple(sealed["files"][f"{setname}/{fid}"]["Q"])
        ops, _, _ = V.load_qasm(os.path.join(R6, "w5_campaign/qasm", setname, fid + ".qasm"))
        blocks = cut_stages(ops, 1)
        assert len(blocks) == ma + mb
        consts = [mul(1 << (ma - 1 - s), G) for s in range(ma)] + [mul(1 << (mb - 1 - s), Q) for s in range(mb)]
        doms = [{LABEL[mul(j << (ma - k), G)] for j in range(1 << k)} for k in range(ma)] + [None] * mb
        Us = [unitary(b) for b in blocks]
        best = None
        for rq in itertools.permutations([0, 2, 3, 4]):
            devs = [check_block(U, C, rq, 1, dom) for U, C, dom in zip(Us, consts, doms)]
            if best is None or max(devs) < max(best[1]):
                best = (rq, devs)
        rq, devs = best
        full = [check_block(U, C, rq, 1, None) for U, C in zip(Us[:ma], consts[:ma])]
        out.append(dict(set=setname, id=fid, register_qubits=list(rq), max_dev_spec=max(devs), stage_dev=devs,
                        a_full_domain_dev=full, n_a_not_full_exact=sum(x > 1e-9 for x in full),
                        cz_per_stage=[sum(o[0] == "cz" for o in b) for b in blocks]))
        print(setname, fid, rq, f"{max(devs):.1e}", [f"{x:.2f}" for x in full], flush=True)
summ = dict(n_files=len(out), n_blocks=sum(len(r["stage_dev"]) for r in out), max_dev=max(r["max_dev_spec"] for r in out),
            all_pass=all(r["max_dev_spec"] < 1e-9 for r in out),
            n_a_blocks_not_exact_on_full_32=sum(r["n_a_not_full_exact"] for r in out),
            n_a_blocks=sum(len(r["a_full_domain_dev"]) for r in out))
json.dump(dict(summary=summ, rows=out), open(os.path.join(HERE, "out", "v6_blocks.json"), "w"), indent=1)
print(json.dumps(summ, indent=1))
