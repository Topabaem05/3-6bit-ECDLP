"""h1_b_delivery.py -- V-eval4 / H1 part B: independent re-run of the H1 delivery checks on the (unchanged) bundle.

Not strictly required (part A shows the bundle, compiler and library are byte-identical to rev 1), but cheap, so it
is re-run with this verifier's own code:
  B1  parse: own line parser == qiskit.qasm3.loads walk (13 files); placement, T5 edges, measure on control only
  B2  noiseless law, three paths: (own parser -> own branch SV), (qiskit parse -> own branch SV),
      (qiskit parse -> deferred-measurement qiskit Statevector with 8 record ancillas).  Ideal laws from this
      verifier's own formula (Fejer form, cross-checked with the direct amplitude form).  TVD <= 1e-12 required.
  B3  blocks: stage template sliced (H, block, semiclassical phase corrections, H, measure, conditional reset);
      every block's 32 x 32 unitary by two paths (own, qiskit Operator).  Targets / KATs: b-blocks = global phase x
      controlled permutation on ALL 32 basis states; a-blocks the same on the reachable columns 2|D_s|.
      Label-free group check: T = b3 permutation is an 11-cycle on the orbit of |0000>, the other 5 register states
      are permuted among themselves by every b-block, b_s = T^(2^(3-s)) on the orbit, a_s = T^(e 2^(3-s)) on D_s for
      one e; key from blocks = e^-1 mod 11.  KF: blocks = global phase x rz(alpha_s) on control x I.
  B4  compiler comparison (producer compile_hdirect used READ-ONLY as the object under test): Q = [d]G by this
      verifier's own EC code, compile, emit; each delivered body equals exactly one key's output.
  B5  three key determinations (compile / law / blocks) agree per file; multiset of target keys = {1..10}, KAT keys =
      the registered kat_key_set.  NO file-ID -> key map is written anywhere (only counts and sets by role).
  B6  negative controls (mutations must be rejected by B2 / B3).
Output: out/h1_b_delivery.json
"""
import importlib.util
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import h1lib as L  # noqa: E402

t0 = time.time()
TOL = 1e-12
reg = L.loadj(L.REG_V41)
sha_start = L.sha256_file(L.REG_V41)
man = L.loadj(L.rp("w8_hdirect/qasm/manifest.json"))
PHYS = man["design"]["physical_qubits_local0to4"]
CTRL = PHYS.index(man["design"]["control_physical"])
T5_EDGES_PHYS = {(2, 3), (3, 4), (3, 16), (16, 23)}          # SPEC section 3 T5 (ibm_kingston heavy-hex subgraph)
EDGES = {tuple(sorted((PHYS.index(a), PHYS.index(b)))) for a, b in T5_EDGES_PHYS}
P_, A_, B_, G_ = 7, 2, 6, (1, 3)                              # SPEC: y^2 = x^3 + 2x + 6 over F_7, G = (1, 3)
R = 11
KAT_SET = sorted(reg["kat_key_set"])

# ---------------------------------------------------------------- EC sanity + ideal laws
pts = L.ec_points(P_, A_, B_)
mults = [L.ec_mul(P_, A_, k, G_) for k in range(1, R + 1)]
ec = dict(n_points=len(pts), G_on_curve=(G_[1] ** 2 - G_[0] ** 3 - A_ * G_[0] - B_) % P_ == 0,
          order_G=next(k for k in range(1, 20) if L.ec_mul(P_, A_, k, G_) is None),
          multiples={k: list(mults[k - 1]) for k in range(1, R)})
IDEAL = {d: L.ideal_law_fejer(d) for d in range(1, R)}
ideal_check = max(float(np.abs(IDEAL[d] - L.ideal_law_direct(d)).max()) for d in range(1, R))
ideal_sum = max(abs(IDEAL[d].sum() - 1) for d in IDEAL)
pair_tvd = min(L.tvd(IDEAL[a], IDEAL[b]) for a in IDEAL for b in IDEAL if a < b)
KF_IDEAL = L.kf_law(0.0, 1.0 / 32)


def reg_index(j):
    return (j & 1) | (((j >> 2) & 1) << 1) | (((j >> 3) & 1) << 2) | (((j >> 4) & 1) << 3)


def col_of(c, r):
    return (r & 1) | (c << 1) | (((r >> 1) & 1) << 2) | (((r >> 2) & 1) << 3) | (((r >> 3) & 1) << 4)


def analyse_cols(U, cols, rel_phase=None):
    """Monomial check on the given columns with ONE global phase (times rz(alpha) on the control if rel_phase).
    Returns (max_abs_dev, perm_c1 dict r -> r', ok_control_preserved, ok_c0_identity)."""
    rows = {}
    ph = None
    for j in cols:
        i = int(np.argmax(np.abs(U[:, j])))
        rows[j] = i
    # reference phase: first c = 0 column if any
    j0 = cols[0]
    c0 = (j0 >> CTRL) & 1
    ph0 = U[rows[j0], j0]
    if rel_phase is not None and c0 == 1:
        ph0 = ph0 / rel_phase
    dev = 0.0
    perm1, ok_ctrl, ok_id = {}, True, True
    for j in cols:
        c = (j >> CTRL) & 1
        want = ph0 * (rel_phase if (rel_phase is not None and c == 1) else 1.0)
        e = np.zeros(U.shape[0], dtype=complex)
        e[rows[j]] = want
        dev = max(dev, float(np.abs(U[:, j] - e).max()))
        ci = (rows[j] >> CTRL) & 1
        if ci != c:
            ok_ctrl = False
        if c == 0 and reg_index(rows[j]) != reg_index(j):
            ok_id = False
        if c == 1:
            perm1[reg_index(j)] = reg_index(rows[j])
    return dev, perm1, ok_ctrl, ok_id


def perm_pow(T, k, r):
    for _ in range(k):
        r = T[r]
    return r


def block_analysis(stages, role):
    out = dict(n_stages=len(stages), template_problems=sum(len(s["problems"]) for s in stages))
    Us, Uq, cz = [], [], []
    for s in stages:
        Us.append(L.unitary_own(s["block"]))
        Uq.append(L.unitary_qiskit(s["block"]))
        cz.append(sum(1 for o in s["block"] if o[0] == "cz"))
    out["path_diff_max"] = max(float(np.abs(a - b).max()) for a, b in zip(Us, Uq))
    out["unitary_max_err"] = max(float(np.abs(U.conj().T @ U - np.eye(32)).max()) for U in Us)
    out["cz_total"] = sum(cz)
    if role == "kf":
        al = [0, 0, 0, 0] + [2 * math.pi * 2 ** (3 - s) / 32 for s in range(4)]
        devs = []
        for k, U in enumerate(Us):
            for UU in (U, Uq[k]):
                d, perm1, okc, oki = analyse_cols(UU, list(range(32)), rel_phase=np.exp(1j * al[k]))
                devs.append(d)
                if not (okc and oki and all(perm1[r] == r for r in range(16))):
                    devs.append(1.0)
        out["kf_block_max_dev"] = max(devs)
        out["kf_alpha_over_2pi"] = [a / (2 * math.pi) for a in al]
        out["ok"] = out["template_problems"] == 0 and out["kf_block_max_dev"] < TOL and out["path_diff_max"] < 1e-10
        return out, None
    # targets / KATs
    devs_a, devs_b = [], []
    perms_a, doms = [], []
    D = [0]
    ok = True
    for s in range(4):
        cols = sorted(col_of(c, r) for c in (0, 1) for r in D)
        doms.append(list(D))
        res_paths = [analyse_cols(UU, cols) for UU in (Us[s], Uq[s])]
        devs_a += [r[0] for r in res_paths]
        ok &= all(r[2] and r[3] for r in res_paths) and res_paths[0][1] == res_paths[1][1]
        perms_a.append(res_paths[0][1])
        D = sorted(set(D) | set(res_paths[0][1].values()))
    perms_b = []
    for s in range(4, 8):
        res_paths = [analyse_cols(UU, list(range(32))) for UU in (Us[s], Uq[s])]
        devs_b += [r[0] for r in res_paths]
        ok &= all(r[2] and r[3] for r in res_paths) and res_paths[0][1] == res_paths[1][1]
        perms_b.append(res_paths[0][1])
        ok &= sorted(res_paths[0][1].values()) == list(range(16))
    out["a_max_dev"] = max(devs_a)
    out["b_max_dev"] = max(devs_b)
    out["domain_sizes"] = [len(d) for d in doms]
    T = perms_b[3]
    orbit, r = [0], T[0]
    while r != 0 and len(orbit) < 20:
        orbit.append(r)
        r = T[r]
    orb = set(orbit)
    comp = set(range(16)) - orb
    g = dict(orbit_size=len(orbit), complement_size=len(comp))
    g["complement_invariant_all_b"] = all({P[x] for x in comp} == comp for P in perms_b)
    g["b_powers_ok"] = all(all(perms_b[s][x] == perm_pow(T, 2 ** (3 - s), x) for x in orb) for s in range(4))
    es = [e for e in range(1, R) if all(all(perms_a[s][x] == perm_pow(T, (e * 2 ** (3 - s)) % R, x) for x in doms[s])
                                        for s in range(4))]
    g["n_e_solutions"] = len(es)
    g["domains_in_orbit"] = all(set(d) <= orb for d in doms)
    key_blocks = pow(es[0], -1, R) if len(es) == 1 else None
    out["group"] = g
    out["ok"] = bool(ok and out["template_problems"] == 0 and out["a_max_dev"] < TOL and out["b_max_dev"] < TOL
                     and out["path_diff_max"] < 1e-10 and len(orbit) == R and g["complement_invariant_all_b"]
                     and g["b_powers_ok"] and len(es) == 1 and g["domains_in_orbit"])
    return out, key_blocks


def structure(ops):
    flat = []

    def walk(lst, cond):
        for o in lst:
            if o[0] == "if":
                walk(o[2], o[1])
            else:
                flat.append((o, cond))
    walk(ops, None)
    bad_edge = sum(1 for o, _ in flat if o[0] == "cz" and tuple(sorted(o[1:3])) not in EDGES)
    meas = [o for o, _ in flat if o[0] == "measure"]
    bad_meas = sum(1 for o in meas if o[1] != CTRL)
    order_ok = [o[2] for o in meas] == [("ca", i) for i in range(4)] + [("cb", i) for i in range(4)]
    cond_on_ctrl = all(o[1] == CTRL for o, c in flat if c is not None)
    return dict(n_cz=sum(1 for o, _ in flat if o[0] == "cz"), bad_edge=bad_edge, n_meas=len(meas), bad_meas=bad_meas,
                record_order_ok=order_ok, cond_ops_on_control_only=cond_on_ctrl)


def law_key(law):
    tv = {d: L.tvd(law, IDEAL[d]) for d in IDEAL}
    srt = sorted(tv.values())
    return min(tv, key=tv.get), srt[0], srt[1]


# ---------------------------------------------------------------- producer compiler (object under test, read-only)
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


CH = load_mod("compile_hdirect_ro", L.rp("w8_hdirect/compile_hdirect.py"))
sys.path.insert(0, L.rp("w8_hdirect"))        # kf_build imports compile_hdirect / w8lib by name (read-only)
KB = load_mod("kf_build_ro", L.rp("w8_hdirect/kf_build.py"))


def body(text):
    return [ln for ln in text.splitlines() if not ln.strip().startswith("//")]


compiled = {}
for d in range(1, R):
    Q = tuple(mults[d - 1])
    res = CH.compile_public(P_, A_, B_, G_, Q)
    compiled[d] = body(CH.emit_qasm3(res["ops"], CH.HEADER))
kf_compiled = body(CH.emit_qasm3(KB.build_kf()[0], CH.HEADER))

# ---------------------------------------------------------------- main loop (13 delivered files)
rows = []
keys = {"target": [], "kat": []}
agree = 0
agg = dict(parse_equal=0, struct_ok=0, law_tvd_max=0.0, law_paths_diff_max=0.0, total_prob_dev=0.0,
           second_tvd_min=9.0, blocks_ok=0, a_dev_max=0.0, b_dev_max=0.0, path_diff_max=0.0, compile_unique=0)
kf_detail = None
for c in man["circuits"]:
    path = L.rp(os.path.join("w8_hdirect", c["file"]))
    text = open(path).read()
    ops_o, info = L.parse_qasm_own(text, PHYS)
    ops_q, qinfo = L.parse_qasm_qiskit(text, PHYS)
    peq = L.ops_equal(ops_o, ops_q, 1e-15)
    st = structure(ops_o)
    st_ok = (st["bad_edge"] == 0 and st["bad_meas"] == 0 and st["n_meas"] == 8 and st["record_order_ok"]
             and st["cond_ops_on_control_only"] and set(info["used_phys"]) <= set(PHYS))
    la, pa = L.sim_branch(ops_o)
    lb, pb = L.sim_branch(ops_q)
    lc = L.sim_deferred_qiskit(ops_q)
    pdiff = max(float(np.abs(la - lb).max()), float(np.abs(la - lc).max()))
    stages = L.slice_stages(ops_o, CTRL)
    bl, kblk = block_analysis(stages, c["role"])
    matches = [d for d in compiled if compiled[d] == body(text)]
    row = dict(id=c["id"], role=c["role"], parse_equal=peq, structure_ok=st_ok, used_phys=info["used_phys"],
               blocks_ok=bl["ok"], template_problems=bl["template_problems"])
    agg["parse_equal"] += peq
    agg["struct_ok"] += st_ok
    agg["law_paths_diff_max"] = max(agg["law_paths_diff_max"], pdiff)
    agg["total_prob_dev"] = max(agg["total_prob_dev"], abs(pa - 1), abs(pb - 1), abs(lc.sum() - 1))
    agg["blocks_ok"] += bl["ok"]
    agg["path_diff_max"] = max(agg["path_diff_max"], bl["path_diff_max"])
    if c["role"] == "kf":
        t = [L.tvd(x, KF_IDEAL) for x in (la, lb, lc)]
        pu, pv = la.reshape(16, 16).sum(1), la.reshape(16, 16).sum(0)
        kf_detail = dict(id=c["id"], tvd_to_delta_u0_x_F16=max(t), tvd_to_product=L.tvd(la, np.outer(pu, pv).reshape(-1)),
                         p_u0=float(pu[0]), compile_equal_kf_build=body(text) == kf_compiled, n_cz=st["n_cz"],
                         used_phys=info["used_phys"], blocks=bl, structure=st)
        row["law_ok"] = max(t) <= TOL
        agg["law_tvd_max"] = max(agg["law_tvd_max"], max(t))
    else:
        ks = [law_key(x) for x in (la, lb, lc)]
        kl = ks[0][0]
        tmax = max(k[1] for k in ks)
        row["law_ok"] = tmax <= TOL and len({k[0] for k in ks}) == 1
        row["compile_unique"] = len(matches) == 1
        agg["compile_unique"] += len(matches) == 1
        agg["law_tvd_max"] = max(agg["law_tvd_max"], tmax)
        agg["second_tvd_min"] = min(agg["second_tvd_min"], min(k[2] for k in ks))
        agg["a_dev_max"] = max(agg["a_dev_max"], bl["a_max_dev"])
        agg["b_dev_max"] = max(agg["b_dev_max"], bl["b_max_dev"])
        row["three_keys_agree"] = bool(len(matches) == 1 and matches[0] == kl == kblk)
        agree += row["three_keys_agree"]
        keys[c["role"]].append(kl)
        row["domain_sizes"] = bl["domain_sizes"]
        row["group"] = bl["group"]
    rows.append(row)

key_summary = dict(target_keys_sorted=sorted(keys["target"]), kat_keys_sorted=sorted(keys["kat"]),
                   targets_cover_1_to_10_once=sorted(keys["target"]) == list(range(1, R)),
                   kats_equal_registered_set=sorted(keys["kat"]) == KAT_SET, three_way_agreement=agree,
                   n_keyed_files=len(keys["target"]) + len(keys["kat"]))

# ---------------------------------------------------------------- B6 negative controls (mutations)
neg = []
tgt = next(c for c in man["circuits"] if c["role"] == "target")
text = open(L.rp(os.path.join("w8_hdirect", tgt["file"]))).read()
ops0, _ = L.parse_qasm_own(text, PHYS)


def first_cz_in_stage(ops, k):
    """index path of the first CZ in stage k."""
    st, i = 0, 0
    for idx, o in enumerate(ops):
        if o[0] == "measure":
            st += 1
            continue
        if st == k and o[0] == "cz":
            return idx
    return None


def mutate_eval(name, ops):
    law, _ = L.sim_branch(ops)
    k, t1, t2 = law_key(law)
    stg = L.slice_stages(ops, CTRL)
    bl, kb = block_analysis(stg, "target")
    neg.append(dict(mutation=name, law_min_tvd=t1, law_rejected=t1 > TOL, blocks_rejected=not bl["ok"],
                    rejected=(t1 > TOL) or (not bl["ok"])))


for k in (0, 3, 4, 7):
    m = list(ops0)
    del m[first_cz_in_stage(m, k)]
    mutate_eval(f"delete first CZ of stage {k}", m)
# wrong phase-correction angle (last correction of stage 7)
idx = [i for i, o in enumerate(ops0) if o[0] == "if" and o[2][0][0] == "rz"][-1]
m = list(ops0)
m[idx] = ("if", m[idx][1], [("rz", m[idx][2][0][1], m[idx][2][0][2] * 0.5)])
mutate_eval("halve last phase-correction angle", m)
# extra rz(0.3) on a register qubit inside the b2 block
m = list(ops0)
i_cz = first_cz_in_stage(m, 6)
m.insert(i_cz, ("rz", 0, 0.3))
mutate_eval("rz(0.3) on register local 0 in stage 6", m)
# record-bit permutation (u bits 1 <-> 2) applied to the noiseless law of the unmutated circuit
law0, _ = L.sim_branch(ops0)
perm = np.zeros(256, dtype=int)
for x in range(256):
    u, v = x >> 4, x & 15
    b1, b2 = (u >> 1) & 1, (u >> 2) & 1
    u2 = (u & ~6) | (b2 << 1) | (b1 << 2)
    perm[x] = 16 * u2 + v
lawp = np.zeros(256)
np.add.at(lawp, perm, law0)
k_, t1, _ = law_key(lawp)
neg.append(dict(mutation="record bits ca[1] <-> ca[2] permuted in the law", law_min_tvd=t1, rejected=t1 > TOL))
# a KAT/target body compared with the wrong key's compile output: compile comparison must not match all keys
neg.append(dict(mutation="compile output uniqueness: each delivered body matches at most one key",
                rejected=all(sum(1 for d in compiled if compiled[d] == body(open(L.rp(os.path.join("w8_hdirect", c["file"])))
                                                                         .read())) <= 1 for c in man["circuits"])))

out = dict(part="B delivery re-run", reg_v41_sha256_start=sha_start, curve=ec, ideal_fejer_vs_direct_max_abs=ideal_check,
           ideal_sum_dev=ideal_sum, ideal_min_pair_tvd=pair_tvd, tol=TOL, n_files=len(rows), aggregate=agg,
           keys=key_summary, kf=kf_detail, per_file=rows, negative_controls=neg,
           all_negative_rejected=all(n["rejected"] for n in neg))
ok = (len(rows) == 13 and agg["parse_equal"] == 13 and agg["struct_ok"] == 13 and agg["blocks_ok"] == 13
      and all(r["law_ok"] for r in rows) and agg["law_tvd_max"] <= TOL and agg["compile_unique"] == 12
      and key_summary["targets_cover_1_to_10_once"] and key_summary["kats_equal_registered_set"]
      and agree == 12 and kf_detail["compile_equal_kf_build"] and out["all_negative_rejected"])
out["delivery_rerun_ok"] = bool(ok)
out["reg_v41_sha256_end"] = L.sha256_file(L.REG_V41)
out["sec"] = round(time.time() - t0, 1)
L.dumpj(out, os.path.join(L.OUT, "h1_b_delivery.json"))
print("EC", ec["n_points"], ec["G_on_curve"], ec["order_G"], "ideal fejer-direct", ideal_check, "min pair tvd", pair_tvd)
print("AGG", json.dumps(L._clean(agg)))
print("KEYS (by role, no IDs)", json.dumps(key_summary))
print("KF", json.dumps(L._clean({k: v for k, v in kf_detail.items() if k not in ("blocks", "structure")})),
      "kf_block_max_dev", kf_detail["blocks"]["kf_block_max_dev"], "tmpl", kf_detail["blocks"]["template_problems"])
print("NEG", json.dumps(L._clean(neg)))
print("delivery_rerun_ok", ok, "sec", out["sec"])
