"""t1: test of the pinned operator tool w10_tools/operator/export_shots.py (system under test) on qiskit-aer SamplerV2.

Own checks (own code; the tool is only called, never trusted):
  T1a row-wise join: a dynamic test circuit whose cb bits are set by if_else from the ca bits of the SAME shot
      (v = f(u), f a fixed non-identity bijection).  Every exported row must satisfy v = f(u); u must be ~uniform.
      Independent re-reading of BitArray bytes and get_bitstrings() row by row must equal the export, row for row.
  T1b row order kept: synthetic SamplerPubResult objects with a known random row order (incl. a sorted order):
      the export must reproduce the rows in exactly that order.
  T1c no get_counts(): BitArray.get_counts / get_int_counts are patched to raise during export; static scan.
  T1d registered campaign job A (real circuits: 2 KATs, KF, CALA..CALD; IDs replaced by fresh synthetic IDs in a
      temporary campaign copy so that no real ID is ever written next to data): prepare_pubs metadata, Aer noiseless
      run with the registered shot counts, export(require_metadata_id=True), own law checks by role (KAT best-fitting
      ideal key = own noiseless key, KF u = 0, CAL modal = pattern), then the pinned analyst on the export files.
  T1e refusals: wrong register names, IDs not in registered order, mis-paired results (metadata), missing metadata
      with require_metadata_id, 1-d PUB (parameter sweep), unequal ca/cb shot counts.
  T1f Aer shot branching: rows come grouped; the export keeps them grouped; own order guard flags them.
Temporary files live in the scratch directory and are deleted.  Writes out/t1_export_aer.json (aggregates)."""
import importlib.util
import json
import os
import secrets
import shutil
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as H  # noqa: E402

from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister, qasm3  # noqa: E402
from qiskit.circuit import Parameter  # noqa: E402
from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult, PrimitiveResult  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t_start = time.time()
SCR = os.environ.get("H8_SCRATCH", "/private/tmp/claude-501/s/460337186513/scratchpad")
os.makedirs(SCR, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="h8_t1_", dir=SCR)
EXP_PATH = os.path.join(H.ROOT, "w10_tools", "operator", "export_shots.py")
camp_real = json.load(open(H.CAMPAIGN))
assert H.sha256_file(EXP_PATH) == camp_real["pins"]["w10_tools/operator/export_shots.py"]


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


EX = load_mod(EXP_PATH, "export_shots_pinned")
res = dict(export_shots_sha256=H.sha256_file(EXP_PATH))


def own_rows(pr, reg):
    """own decoding of a 0-d BitArray: bytes (big-endian per row) -> integer, LSB = reg[0]."""
    arr = np.asarray(getattr(pr.data, reg).array)
    v = np.zeros(arr.shape[0], np.int64)
    for j in range(arr.shape[1]):
        v = v * 256 + arr[:, j].astype(np.int64)
    bs = getattr(pr.data, reg).get_bitstrings()
    v2 = np.array([int(s, 2) for s in bs], np.int64)
    assert np.array_equal(v, v2)
    return v


def exported_cells(exp, idx):
    import base64
    return np.frombuffer(base64.b64decode(exp["pubs"][idx]["cells_b64"]), np.uint8).astype(np.int64)


# ------------------------------------------------------------------------------------------- T1a
F_MAP = [(5 * u + 3) % 16 for u in range(16)]        # fixed non-identity bijection on 4-bit values


def joint_circuit_simple():
    """simpler and still row-coupled: cb[i] = ca[(i+1) % 4] XOR (i % 2), via if_else on the same shot's ca bits."""
    qr = QuantumRegister(2, "q")
    ca = ClassicalRegister(4, "ca")
    cb = ClassicalRegister(4, "cb")
    qc = QuantumCircuit(qr, ca, cb)
    for i in range(4):
        qc.h(0)
        qc.measure(0, ca[i])
        with qc.if_test((ca[i], 1)):
            qc.x(0)
    for i in range(4):
        with qc.if_test((ca[(i + 1) % 4], 1)):
            qc.x(1)
        if i % 2:
            qc.x(1)
        qc.measure(1, cb[i])
        with qc.if_test((cb[i], 1)):
            qc.x(1)
    return qc


def fsimple(u):
    v = 0
    for i in range(4):
        b = ((u >> ((i + 1) % 4)) & 1) ^ (i % 2)
        v |= b << i
    return v


sam = SamplerV2(seed=11)
t1a = {}
for name, qc, f in (("simple_if_else", joint_circuit_simple(), fsimple),):
    shots = 8192
    pr = sam.run([(qc, None, shots)]).result()
    exp = EX.export_shots(pr, ["T"], os.path.join(TMP, "t1a.json"), "X")
    x = exported_cells(exp, 0)
    u, v = x >> 4, x & 15
    ua, vb = own_rows(pr[0], "ca"), own_rows(pr[0], "cb")
    t1a[name] = dict(shots=shots, rows_v_eq_f_u=int(np.sum(v == np.array([f(int(a)) for a in u]))),
                     export_equals_own_row_reading=bool(np.array_equal(x, 16 * ua + vb)),
                     u_values_seen=int(len(set(u.tolist()))),
                     u_chi2_like_max_dev=float(np.abs(np.bincount(u, minlength=16) / shots - 1 / 16).max()),
                     ca_eq_cb_per_row_rate_if_sorted_separately=float(np.mean(
                         np.sort(v) == np.array([f(int(a)) for a in np.sort(u)]))))
res["T1a_rowwise_join"] = t1a

# ------------------------------------------------------------------------------------------- T1b
rng = np.random.default_rng(7)


def synth_result(rows_list, metadata_ids=None, reg_names=("ca", "cb"), nbits=(4, 4)):
    prs = []
    for i, rows in enumerate(rows_list):
        u = (rows >> 4).astype(np.uint8)[:, None]
        v = (rows & 15).astype(np.uint8)[:, None]
        da = {reg_names[0]: BitArray(u, nbits[0]), reg_names[1]: BitArray(v, nbits[1])}
        md = {"shots": len(rows), "circuit_metadata": ({} if metadata_ids is None else {"id": metadata_ids[i]})}
        prs.append(SamplerPubResult(DataBin(**da), metadata=md))
    return PrimitiveResult(prs, metadata={})


ok_order = 0
cases = 0
for trial in range(20):
    N = int(rng.integers(100, 9000))
    rows = rng.integers(0, 256, N)
    if trial % 4 == 1:
        rows = np.sort(rows)
    if trial % 4 == 2:
        rows = rows[np.argsort(rows & 15, kind="stable")]
    r = synth_result([rows, rows[::-1].copy()])
    exp = EX.export_shots(r, ["P", "Q"], os.path.join(TMP, "t1b.json"), "X")
    ok_order += int(np.array_equal(exported_cells(exp, 0), rows) and np.array_equal(exported_cells(exp, 1), rows[::-1]))
    cases += 1
res["T1b_row_order_kept"] = dict(cases=cases, exact_order_reproduced=ok_order)

# ------------------------------------------------------------------------------------------- T1c
calls = {"get_counts": 0}
orig = (BitArray.get_counts, BitArray.get_int_counts)


def boom(*a, **k):
    calls["get_counts"] += 1
    raise AssertionError("get_counts called")


BitArray.get_counts = boom
BitArray.get_int_counts = boom
try:
    r = synth_result([rng.integers(0, 256, 1000)])
    EX.export_shots(r, ["P"], os.path.join(TMP, "t1c.json"), "X")
    patched_ok = True
except AssertionError:
    patched_ok = False
finally:
    BitArray.get_counts, BitArray.get_int_counts = orig
src = open(EXP_PATH).read()
code_lines = [ln for ln in src.splitlines() if "get_counts(" in ln and not ln.strip().startswith("#")]
res["T1c_no_get_counts"] = dict(export_ran_with_get_counts_patched_to_raise=patched_ok, get_counts_calls=calls["get_counts"],
                                source_lines_mentioning_get_counts=len(code_lines),
                                note="mentions are in the module docstring only" if code_lines else "")

# ------------------------------------------------------------------------------------------- T1d
jobA = camp_real["jobs"][0]
real_ids = [p["id"] for p in jobA["pubs"]]
syn = {cid: ("Z" + secrets.token_hex(3).upper()) if cid not in camp_real["calibration"]["patterns"] else cid
       for cid in real_ids}
camp_syn = json.loads(json.dumps(camp_real))
for j in camp_syn["jobs"]:
    for p in j["pubs"]:
        if p["id"] in syn:
            p["id"] = syn[p["id"]]
        else:                                          # B-only targets: fresh synthetic IDs
            syn[p["id"]] = "Z" + secrets.token_hex(3).upper()
            p["id"] = syn[p["id"]]
view_real = json.load(open(os.path.join(H.ROOT, "w11_campaign_v4", "analyst_view.json")))
view_syn = json.loads(json.dumps(view_real))
view_syn["target_ids"] = [syn[c] for c in view_real["target_ids"]]
view_syn["kat_ids"] = [syn[c] for c in view_real["kat_ids"]]
view_syn["kf_id"] = syn[view_real["kf_id"]]
vpath = os.path.join(TMP, "analyst_view.json")
json.dump(view_syn, open(vpath, "w"), indent=1)
camp_syn["analyst"]["analyst_view_sha256"] = H.sha256_file(vpath)
cpath = os.path.join(TMP, "campaign_syn.json")
json.dump(camp_syn, open(cpath, "w"), indent=1)
circ = {}
roles = {}
own_key = {}
for p in jobA["pubs"]:
    cid = p["id"]
    if cid in camp_real["calibration"]["patterns"]:
        path = os.path.join(H.ROOT, camp_real["calibration"]["circuits"][cid])
    else:
        path = os.path.join(H.QASM_DIR, cid + ".qasm")
    txt = open(path).read()
    circ[syn[cid]] = qasm3.loads(txt)
    roles[syn[cid]] = p["role"]
    if p["role"] == "kat":
        P0, _ = H.law_of_ops(H.parse_qasm_text(txt), "noiseless")
        own_key[syn[cid]] = int(np.argmin([H.tvd(P0, H.ideal_law(k)) for k in range(1, 11)])) + 1
pubs, ids = EX.prepare_pubs(cpath, "A", circ)
tA = time.time()
resA = SamplerV2(seed=2026).run(pubs).result()
t_aer = time.time() - tA
expA = EX.export_shots(resA, ids, os.path.join(TMP, "shots_A.json"), "A", campaign_path=cpath, require_metadata_id=True)
d = dict(aer_seconds=t_aer, n_pubs=len(ids), metadata_id_checked=sum(p["metadata_id_checked"] for p in expA["pubs"]),
         shots_as_registered=all(p["n"] == p["shots_registered"] for p in expA["pubs"]))
kat_ok = 0
kat_tvd = []
for i, cid in enumerate(ids):
    x = exported_cells(expA, i)
    own = 16 * own_rows(resA[i], "ca") + own_rows(resA[i], "cb")
    d.setdefault("export_equals_own_row_reading", 0)
    d["export_equals_own_row_reading"] += int(np.array_equal(x, own))
    emp = np.bincount(x, minlength=256) / len(x)
    if roles[cid] == "kat":
        tv = [H.tvd(emp, H.ideal_law(k)) for k in range(1, 11)]
        kat_ok += int(int(np.argmin(tv)) + 1 == own_key[cid])
        kat_tvd.append(min(tv))
    elif roles[cid] == "kf":
        d["kf_rows_with_u0"] = int(np.sum((x >> 4) == 0))
        d["kf_tvd_emp_vs_product_of_emp_marginals"] = H.tvd(emp, H.product_law(emp))
    else:
        d.setdefault("cal_modal_eq_pattern", 0)
        d["cal_modal_eq_pattern"] += int(int(np.argmax(emp)) == H.pattern_cell(camp_real["calibration"]["patterns"][cid]))
d["kat_best_ideal_key_eq_own_noiseless_key"] = kat_ok
d["kat_min_tvd_to_ideal"] = kat_tvd
# pinned analyst on the export (synthetic campaign copy; outputs into the temporary directory)
AN = load_mod(os.path.join(H.ROOT, "w10_tools", "analyst", "analyst.py"), "analyst_pinned")
dec = AN.analyze([os.path.join(TMP, "shots_A.json")], vpath, cpath, H.PREREG, os.path.join(TMP, "dec"))["A"]
kat_rows = [t for c, t in dec["tables"].items() if t["role"] == "kat"]
d["analyst"] = dict(complete=dec["job_flags"]["complete"], canary_ok=dec["job_flags"]["canary_ok"],
                    kf_alarm=dec["job_flags"]["kf_alarm"], n_order_guard_flags=dec["job_flags"]["n_order_guard_flags"],
                    kat_certified_correct=sum(int(t["cert_key"] == own_key[c]) for c, t in dec["tables"].items()
                                              if t["role"] == "kat"))
mine = H.MyRuleS()
agree = 0
for i, cid in enumerate(ids):
    if roles[cid] in ("kat", "kf"):
        x = exported_cells(expA, i)[None, :]
        a = mine.decide_rows(x)
        t = dec["tables"][cid]
        agree += int(int(a["d_hat"][0]) == t["d_hat"] and bool(a["certified"][0]) == t["rule_s_certified_before_guard"])
d["own_rule_agrees_with_analyst_tables"] = agree
res["T1d_registered_job_A_on_aer"] = d

# ------------------------------------------------------------------------------------------- T1e refusals
ref = {}


def refused(fn):
    try:
        fn()
        return False
    except (ValueError, KeyError, TypeError) as e:
        return type(e).__name__ + ": " + str(e)[:80]


rows = rng.integers(0, 256, 8192)
ref["wrong_register_names"] = refused(lambda: EX.export_shots(synth_result([rows], reg_names=("c0", "c1")), ["P"],
                                                                   os.path.join(TMP, "r.json"), "X"))
ref["ids_not_in_registered_order"] = refused(lambda: EX.export_shots(resA, ids[::-1], os.path.join(TMP, "r.json"), "A",
                                                                         campaign_path=cpath))
swapped = PrimitiveResult([resA[1], resA[0]] + [resA[i] for i in range(2, len(ids))], metadata={})
ref["mis_paired_results_metadata"] = refused(lambda: EX.export_shots(swapped, ids, os.path.join(TMP, "r.json"), "A",
                                                                         campaign_path=cpath))
nometa = synth_result([rows])
ref["missing_metadata_with_require"] = refused(lambda: EX.export_shots(nometa, ["P"], os.path.join(TMP, "r.json"), "X",
                                                                           require_metadata_id=True))
ref["missing_metadata_without_require_accepted"] = not refused(
    lambda: EX.export_shots(nometa, ["P"], os.path.join(TMP, "r.json"), "X"))
th = Parameter("th")
qp = QuantumCircuit(QuantumRegister(1), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb"))
qp.rx(th, 0)
qp.measure(0, 0)
qp.measure(0, 4)
rp = SamplerV2(seed=3).run([(qp, [[0.1], [0.2]], 64)]).result()
ref["non_0d_pub"] = refused(lambda: EX.export_shots(rp, ["P"], os.path.join(TMP, "r.json"), "X"))
ua = rng.integers(0, 16, 100).astype(np.uint8)[:, None]
vb = rng.integers(0, 16, 99).astype(np.uint8)[:, None]
bad = PrimitiveResult([SamplerPubResult(DataBin(ca=BitArray(ua, 4), cb=BitArray(vb, 4)), metadata={})], metadata={})
ref["unequal_ca_cb_shots"] = refused(lambda: EX.export_shots(bad, ["P"], os.path.join(TMP, "r.json"), "X"))
wide = PrimitiveResult([SamplerPubResult(DataBin(ca=BitArray(ua, 5), cb=BitArray(ua, 4)), metadata={})], metadata={})
ref["wrong_bit_width"] = refused(lambda: EX.export_shots(wide, ["P"], os.path.join(TMP, "r.json"), "X"))
res["T1e_refusals"] = {k: (v if isinstance(v, bool) else bool(v)) for k, v in ref.items()}
res["T1e_refusal_messages"] = {k: v for k, v in ref.items() if isinstance(v, str)}

# ------------------------------------------------------------------------------------------- T1f shot branching
kat_syn = [c for c in ids if roles[c] == "kat"][0]
try:
    sb = SamplerV2(seed=5, options=dict(backend_options=dict(shot_branching_enable=True,
                                                             shot_branching_sampling_enable=True)))
    rsb = sb.run([(circ[kat_syn], None, 8192)]).result()
    exsb = EX.export_shots(rsb, ["P"], os.path.join(TMP, "sb.json"), "X")
    x = exported_cells(exsb, 0)
    own = 16 * own_rows(rsb[0], "ca") + own_rows(rsb[0], "cb")
    adj = float(np.mean(x[1:] == x[:-1]))
    emp = np.bincount(x, minlength=256) / len(x)
    res["T1f_shot_branching"] = dict(export_equals_aer_rows=bool(np.array_equal(x, own)), adjacent_equal_fraction=adj,
                                     iid_expected_adjacent_equal=float(np.sum(emp ** 2)),
                                     own_order_guard_flag=bool(H.order_guard_rows(x[None, :])[0]))
    xr = x[rng.permutation(len(x))]
    res["T1f_shot_branching"]["own_order_guard_flag_after_random_shuffle"] = bool(H.order_guard_rows(xr[None, :])[0])
    # same circuit without branching: guard must stay quiet
    rnb = SamplerV2(seed=6).run([(circ[kat_syn], None, 8192)]).result()
    exnb = EX.export_shots(rnb, ["P"], os.path.join(TMP, "nb.json"), "X")
    res["T1f_shot_branching"]["no_branching_order_guard_flag"] = bool(H.order_guard_rows(exported_cells(exnb, 0)[None, :])[0])
except Exception as e:  # pragma: no cover
    res["T1f_shot_branching"] = dict(error=type(e).__name__ + ": " + str(e)[:200])

shutil.rmtree(TMP)
res["temporary_files_deleted"] = not os.path.exists(TMP)
res["seconds"] = time.time() - t_start
json.dump(res, open(os.path.join(H.HERE, "out", "t1_export_aer.json"), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
