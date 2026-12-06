"""s6_user_tools_test.py -- end-to-end test of user_tools/campaign_tools.py (campaign v3).  Nothing is submitted.

 (a) synthetic Heron-r2-like backend (TEST FIXTURE): layout() ranking, prepare() for the best embedding: all 14 ISA
     circuits (12 delivered L-direct files + CALA / CALB) verified exactly.
 (b) Aer SamplerV2 (noiseless) with per-PUB shots: Job A (2 KATs x 8,192 + CALA/CALB x 8,192) -> export_shots ->
     analyze (blind, commitment) -> referee_kat -> N_T -> Job B (12 x N_T + CAL x 2,048) -> referee.
 (c) per-shot dry runs with NOISY data sampled from the exact dmsim laws of the delivered files (and the exact CAL laws):
     K-median, K-layered, K-median-x1.5, K-median-x2.5; injected record-mapping errors applied to EVERY PUB of the
     job (ca<->cb transposition; joined 8-bit string reversed, which rule S's KAT pair alone can miss at high
     visibility) -> canary / KAT alarm; K-good + joined-string reversal; rows grouped by outcome in the KAT tables
     (-> order guard -> NOT_CERTIFIED -> A').
 (d) budget guard from hypothetical probe usages (cheap / R5-like expensive / very expensive).
 (e) the analyst function analyze() opens no sealed / referee file (builtins.open instrumented).
The referee functions read a TEST sealed manifest built from the referee-side simulation truth (referee_sim/); the
W6b sealed manifest is not opened by this test.
Output: out/s6_user_tools_test.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_user_tools_test.py
"""
import builtins
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "user_tools"))
import numpy as np  # noqa: E402
import w7lib as L  # noqa: E402
import campaign_tools as CT  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t0 = time.time()
res = {}
tmp = tempfile.mkdtemp(prefix="w7_s6_", dir=os.environ.get("TMPDIR", "/tmp"))
truth = L.sim_truth()
TEST_SEALED = os.path.join(HERE, "referee_sim", "test_sealed_manifest.json")
L.dumpj(dict(warning="TEST sealed manifest built from the referee-side simulation truth (W7 s0); same schema subset as "
                     "W6b referee_sealed/sealed_manifest.json ('circuits' -> id -> key, role)",
             circuits={c: dict(key=k, role=("kat" if c.startswith("LK") else "target")) for c, k in truth.items()}),
        TEST_SEALED)
targets, kats = L.delivered_ids()

# ---------------------------------------------------------------- (a)
bk = CT.synthetic_backend()
lay = CT.layout(bk, top=3)
phys = lay["ranked"][0]["phys_local0to4"]
isa, summ, rows = CT.prepare(bk, phys, out_dir=os.path.join(tmp, "isa"))
res["a_layout_prepare"] = dict(n_embeddings=lay["n_embeddings"], chosen=phys, prepare_summary=summ,
                               max_dP=max(max(r["max_abs_dP_dmsim"], r["max_abs_dP_own"]) for r in rows),
                               cz=[(r["id"], r["cz_before"], r["cz_after"]) for r in rows])
print("prepare", summ, flush=True)

# ---------------------------------------------------------------- (e) instrumented open() during analyze
opened = []
_open = builtins.open


def _spy(f, *a, **k):
    opened.append(str(f))
    return _open(f, *a, **k)


def analyze_spy(shots_path, out_path, n_perm=50):
    builtins.open = _spy
    try:
        return CT.analyze(shots_path, out_path, n_perm=n_perm)
    finally:
        builtins.open = _open


# ---------------------------------------------------------------- (b) noiseless Aer
def run_aer(job, N_T=None, seed=11):
    pubs, ids = CT.sampler_pubs(isa, job, N_T)
    pr = SamplerV2(seed=seed).run(pubs).result()
    sp = os.path.join(tmp, f"aer_{job}_shots.json")
    ex = CT.export_shots(pr, ids, sp, job)
    dp = os.path.join(tmp, f"aer_{job}_decode.json")
    dec = analyze_spy(sp, dp)
    return ex, dec


exA, decA = run_aer("A")
refA = CT.referee_kat(json.load(open(os.path.join(tmp, "aer_A_decode.json"))), "A", TEST_SEALED)
NT = refA["decision"].get("N_T")
exB, decB = run_aer("B", NT or 4096, seed=12)
dB = json.load(open(os.path.join(tmp, "aer_B_decode.json")))
refB = dict(kat=CT.referee_kat(dB, "B", TEST_SEALED), targets=CT.referee_targets(dB, TEST_SEALED))
res["b_aer_noiseless"] = dict(
    jobA=dict(shots={c: v["n"] for c, v in exA["shots"].items()}, decision=refA["decision"],
              kats=refA["kats"], calibration=CT.referee_calibration(decA), commitment=decA["commitment_sha256"]),
    N_T=NT, jobB=dict(shots={c: v["n"] for c, v in exB["shots"].items()}, kat=refB["kat"]["decision"],
                      n_certified_correct=refB["targets"]["n_certified_correct"], n_false=refB["targets"]["n_false"],
                      perm_null_total=sum(v for v in dB["permutation_null_certifications"].values() if v is not None),
                      calibration=CT.referee_calibration(dB)))
print("aer A", refA["decision"], "B", res["b_aer_noiseless"]["jobB"]["kat"], res["b_aer_noiseless"]["jobB"]["n_certified_correct"],
      "false", res["b_aer_noiseless"]["jobB"]["n_false"], flush=True)

# ---------------------------------------------------------------- (c) noisy per-shot dry runs
rng = np.random.default_rng(2026)
CALLAW = {}


def cal_law(sc, name):
    if (sc, name) not in CALLAW:
        P = L.dmsim.BranchDM(L.noise_of(sc)).run_ops(L.cal_ops(name)).probs256()
        CALLAW[(sc, name)] = L.D.records_to_uv(P, 4, 4, strict=True, tol=1e-9).ravel()
    return CALLAW[(sc, name)]


REV4 = np.array([int(f"{i:04b}"[::-1], 2) for i in range(16)])


def write_shots(job, sc, N_T=None, inject=None):
    laws = L.laws(sc)
    out = dict(job=job, ma=4, mb=4, shots={})
    for cid, n in CT.job_pubs(job, N_T):
        if cid in CT.CAL_IDS:
            q = cal_law(sc, cid)
        else:
            q = laws[cid]
        cells = rng.choice(256, size=int(n), p=q / q.sum())
        if inject == "transpose":                      # record mapping error: affects every PUB of the job
            cells = 16 * (cells & 15) + (cells >> 4)
        if inject == "joined_reversed":                # u' = rev4(v), v' = rev4(u)
            cells = 16 * REV4[cells & 15] + REV4[cells >> 4]
        if inject == "grouped" and cid in kats:
            cells = np.sort(cells)
        b64, sha = L.cells_to_b64(cells)
        out["shots"][cid] = dict(n=int(n), cells_b64=b64, cells_sha256=sha)
    p = os.path.join(tmp, f"{sc}_{job}_{inject}_shots.json")
    json.dump(out, open(p, "w"))
    return p


def flow(sc, inject=None):
    path = []
    dA = analyze_spy(write_shots("A", sc, inject=inject), os.path.join(tmp, f"{sc}_A_dec.json"))
    rA = CT.referee_kat(dA, "A", TEST_SEALED)
    path.append(("A", rA["decision"], {c: v["verdict"] for c, v in rA["kats"].items()},
                 {c: v["order_guard_flag"] for c, v in rA["kats"].items()}, CT.referee_calibration(dA),
                 dict(canary_ok=rA["canary_ok"])))
    dec = rA["decision"]
    if dec["action"] == "RUN_A2":
        dA2 = analyze_spy(write_shots("A2", sc, inject=inject), os.path.join(tmp, f"{sc}_A2_dec.json"))
        rA2 = CT.referee_kat(dA2, "A2", TEST_SEALED)
        path.append(("A2", rA2["decision"], {c: v["verdict"] for c, v in rA2["kats"].items()}))
        dec = rA2["decision"]
    if dec["action"] == "RUN_B":
        dB_ = analyze_spy(write_shots("B", sc, N_T=dec["N_T"]), os.path.join(tmp, f"{sc}_B_dec.json"))
        rk = CT.referee_kat(dB_, "B", TEST_SEALED)
        rt = CT.referee_targets(dB_, TEST_SEALED)
        path.append(("B", dict(N_T=dec["N_T"], kat=rk["decision"], n_certified_correct=rt["n_certified_correct"],
                               n_false=rt["n_false"],
                               perm_null_total=sum(v for v in dB_["permutation_null_certifications"].values() if v is not None),
                               calibration=CT.referee_calibration(dB_))))
    return path


runs = {}
for sc in ("K-median", "K-layered", "K-median-x1.5", "K-median-x2.5"):
    runs[sc] = flow(sc)
    print(sc, [(p[0], p[1]) for p in runs[sc]], flush=True)
runs["K-median + injected ca/cb transposition (all PUBs of A, A')"] = flow("K-median", inject="transpose")
runs["K-median + joined 8-bit string reversed (all PUBs of A, A')"] = flow("K-median", inject="joined_reversed")
runs["K-good + joined 8-bit string reversed (all PUBs of A, A')"] = flow("K-good", inject="joined_reversed")
runs["K-median + rows grouped by outcome (KAT tables of A, A')"] = flow("K-median", inject="grouped")
for k in list(runs)[-4:]:
    print(k, [(p[0], p[1], p[2]) for p in runs[k]], flush=True)
res["c_noisy_per_shot_runs"] = runs

# ---------------------------------------------------------------- (d) budget guard from hypothetical probe usages
guard = {}
for name, (u1, u2, u3, ints) in {"cheap (R5 model 0.31 ms/shot, one sub-job per job)": (2.03, 4.56, 2.12, False),
                                 "R5 model, one sub-job per PUB": (2.03, 4.56, 8.12, False),
                                 "integer-second reports (2, 5, 2)": (2, 5, 2, True),
                                 "expensive (1.1 ms/shot)": (2.11, 11.0, 2.4, False),
                                 "very expensive (3 ms/shot, per PUB)": (2.3, 26.6, 9.2, False)}.items():
    pf = CT.probe_fit(u1, u2, u3, ints)
    spent = u1 + u2 + u3
    guard[name] = dict(probe_fit=pf, spent=spent, before_A=CT.budget_guard(spent, pf["a_hat"], pf["c_hat"], pf["per_pub"], "A"))
    print("guard", name, guard[name]["before_A"], {k: round(v, 5) if isinstance(v, float) else v for k, v in pf.items()})
res["d_budget_guard"] = guard

# ---------------------------------------------------------------- (e) result
bad = [f for f in opened if "sealed" in f or "referee" in f]
res["e_analyst_isolation"] = dict(files_opened_by_analyze=sorted(set(opened)), sealed_or_referee_files_opened=bad, ok=not bad)
print("analyze opened sealed/referee files:", bad, flush=True)
res["tmpdir"] = tmp
res["sec"] = time.time() - t0
L.dumpj(res, os.path.join(L.OUT, "s6_user_tools_test.json"))
print("sec", round(res["sec"], 1))
