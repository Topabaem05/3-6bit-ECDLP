"""t3_export.py -- item (3): export_hw requires per-PUB circuit metadata ids by default and refuses mis-pairing.

(a) qiskit-aer SamplerV2 on toy dynamic circuits with registers ca/cb (repeated measurement; feed-forward if_else):
    hardened export accepted, rows joined row by row (ca == cb on every shot), shot file byte-identical to the frozen
    exporter's file for the same result, operator manifest written, inspect_result() reports the metadata echo.
(b) refusals (each leaves NO shot file and does not touch the manifest): missing circuit metadata (default), a single
    PUB without metadata, mis-paired results (metadata present), duplicated metadata ids, wrong PUB count, IDs not in
    the registered order, no manifest path, existing shot file (no overwrite), second export of the same job.
    The frozen exporter's behaviour on the same inputs is recorded (default require_metadata_id=False).
(c) explicit require_metadata_id=False is possible for diagnostics, but such a shot file is refused by the pre-run
    allow-list check (run_analyst) and by the referee.
(d) prepare_pubs: missing circuit / registers not declared by name refused; metadata ids set in registered order.
(e) law-level campaign with results mis-paired AND without metadata: frozen default chain -> silent false
    certifications (counted over trials); hardened chain -> export refused (no conclusion) every time.
Output: out/t3_export.json (aggregates only)
"""
import json
import os
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import hwlib as H  # noqa: E402
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister  # noqa: E402
from qiskit.primitives.containers import SamplerPubResult  # noqa: E402
from qiskit_aer.primitives import SamplerV2  # noqa: E402

t0 = time.time()
tmp = tempfile.mkdtemp(prefix="w12_t3_")
res = {}
EXH, P = H.EXH, H.P


def toy_campaign(root):
    """A tiny pinned campaign whose job 'T' has the two toy PUBs (only used for the export tests)."""
    tpl = json.load(open(H.TEMPLATE_CAMPAIGN))
    c = dict(tpl)
    c["status"] = "SYNTHETIC toy campaign (w12 t3)"
    c["jobs"] = [dict(name="T", kind="gate", attempt=1, max_execution_time_s=60,
                      pubs=[dict(id="TOYAAA", role="kat", shots=4096), dict(id="TOYBBB", role="kat", shots=4096)])]
    c["paths"] = [["T"]]
    p = os.path.join(root, "toy_campaign.json")
    open(p, "w").write(json.dumps(c, indent=1) + "\n")
    return P.load_campaign(p, H.sha(p))


def strip(prs):
    return [SamplerPubResult(pr.data, metadata={k: v for k, v in pr.metadata.items() if k != "circuit_metadata"})
            for pr in prs]


def no_files(d, prefix):
    return not any(f.startswith(prefix) for f in os.listdir(d))


try:
    # ---------------------------------------------------------------- (a) Aer toy circuits
    q, ca, cb = QuantumRegister(8, "q"), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb")
    c1 = QuantumCircuit(q, ca, cb)
    for i in range(4):
        c1.h(q[i])
        c1.measure(q[i], ca[i])
        c1.measure(q[i], cb[i])
    c2 = QuantumCircuit(q, ca, cb)
    for i in range(4):
        c2.h(q[i])
        c2.measure(q[i], ca[i])
        with c2.if_test((ca[i], 1)):
            c2.x(q[4 + i])
        c2.measure(q[4 + i], cb[i])
    camp = toy_campaign(tmp)
    pubs, ids = EXH.prepare_pubs(camp, "T", {"TOYAAA": c1, "TOYBBB": c2})
    r = SamplerV2(seed=H.seed_of("t3a") % 2**31).run(pubs).result()
    man = os.path.join(tmp, "manifest.json")
    sp = os.path.join(tmp, "shots_T.json")
    ex = EXH.export_shots(r, ids, sp, "T", camp, man)
    fsp = os.path.join(tmp, "frozen_shots_T.json")
    H.FEX.export_shots(r, ids, fsp, "T", campaign_path=camp.path, require_metadata_id=True)
    rows = []
    for k, rec in enumerate(ex["pubs"]):
        x = H.FA.cells_from_b64(rec["cells_b64"], rec["cells_sha256"])
        recon = np.array([int(s, 2) for s in r[k].data.ca.get_bitstrings()]) * 16 + \
            np.array([int(s, 2) for s in r[k].data.cb.get_bitstrings()])
        rows.append(dict(n=int(len(x)), ca_equals_cb_every_row=bool(np.array_equal(x >> 4, x & 15)),
                         rows_in_aer_order=bool(np.array_equal(x, recon)), metadata_id_checked=rec["metadata_id_checked"]))
    m = json.load(open(man))
    res["a_aer_toy"] = dict(rows=rows, byte_identical_to_frozen=H.sha(sp) == H.sha(fsp),
                            manifest_records_shot_sha=m["jobs"]["T"]["shot_file_sha256"] == H.sha(sp),
                            manifest_metadata_verified=m["jobs"]["T"]["metadata_ids_verified"],
                            inspect=EXH.inspect_result(r, ids)["export_would_accept_pairing"],
                            inspect_stripped=EXH.inspect_result(strip(r), ids)["export_would_accept_pairing"])

    # ---------------------------------------------------------------- (b) refusals
    bdir = os.path.join(tmp, "b")
    os.makedirs(bdir)
    man_b = os.path.join(bdir, "manifest.json")

    def try_export(result, ids_, name, **kw):
        path = os.path.join(bdir, name)
        mb = kw.pop("manifest", man_b)
        ok = H.refused(lambda: EXH.export_shots(result, ids_, path, "T", camp, mb, **kw),
                       (EXH.ExportRefused, P.PinError))
        return dict(refused=ok, no_shot_file=not os.path.exists(path) and no_files(bdir, name + ".partial"))

    def frozen_try(result, ids_, name, **kw):
        return not H.refused(lambda: H.FEX.export_shots(result, ids_, os.path.join(bdir, "fz_" + name), "T",
                                                        campaign_path=camp.path, **kw))
    one_missing = list(r)
    one_missing[1] = strip([r[1]])[0]
    dup = [r[0], SamplerPubResult(r[1].data, metadata=dict(r[1].metadata, circuit_metadata={"id": "TOYAAA"}))]
    swapped = [r[1], r[0]]
    cases = dict(
        no_metadata_default=(strip(r), ids, {}),
        one_pub_without_metadata=(one_missing, ids, {}),
        mispaired_with_metadata=(swapped, ids, {}),
        duplicated_metadata_id=(dup, ids, {}),
        wrong_pub_count=([r[0]], ids, {}),
        ids_not_registered_order=(r, ids[::-1], {}),
        no_manifest_path=(r, ids, {"manifest": None}))
    out = {}
    for name, (rr, ii, kw) in cases.items():
        o = try_export(rr, ii, f"s_{name}.json", **kw)
        o["frozen_default_accepts"] = frozen_try(rr, ii, f"{name}.json") if name != "no_manifest_path" else None
        out[name] = o
    ok_path = os.path.join(bdir, "shots_ok.json")
    EXH.export_shots(r, ids, ok_path, "T", camp, man_b)
    sha_before = H.sha(ok_path)
    man_sha_before = H.sha(man_b)
    out["existing_shot_file_no_overwrite"] = dict(
        refused=H.refused(lambda: EXH.export_shots(r, ids, ok_path, "T", camp, os.path.join(bdir, "m2.json")),
                          EXH.ExportRefused), unchanged=H.sha(ok_path) == sha_before)
    out["second_export_same_job"] = dict(
        refused=H.refused(lambda: EXH.export_shots(r, ids, os.path.join(bdir, "shots_again.json"), "T", camp, man_b),
                          EXH.ExportRefused),
        no_shot_file=not os.path.exists(os.path.join(bdir, "shots_again.json")), manifest_unchanged=H.sha(man_b) ==
        man_sha_before)
    res["b_refusals"] = out

    # ---------------------------------------------------------------- (c) explicit False -> refused downstream
    fx = H.build_fixture(os.path.join(tmp, "fx"), H.seed_of("t3c"))
    cfx = H.pinned(fx)
    J = H.jobs_of(fx)
    prs, idsA = H.simulate_job(fx, J["A"], "K-median", "none", np.random.default_rng(3))
    cdir = os.path.join(tmp, "c")
    os.makedirs(cdir)
    man_c = os.path.join(cdir, "manifest.json")
    exc = EXH.export_shots(strip(prs), idsA, os.path.join(cdir, "shots_A.json"), "A", cfx, man_c,
                           require_metadata_id=False)
    adir = H.make_analyst_dir(fx, {"A": os.path.join(cdir, "shots_A.json")}, os.path.join(cdir, "adir"))
    try:
        H.RA.run(adir, fx["allowlist"], fx["sha"], man_c, os.path.join(cdir, "out"))
        pre = dict(refused=False)
    except H.RA.PreflightRefused as e:
        pre = dict(refused=True, problems=e.problems)
    dfz = H.FA.analyze([os.path.join(cdir, "shots_A.json")], fx["view"], fx["campaign"], fx["prereg"],
                       os.path.join(cdir, "fzdec"), expected_campaign_sha256=fx["sha"])["A"]
    dpath = os.path.join(cdir, "decode_A.json")
    H.dumpj(dfz, dpath)
    cpath = os.path.join(cdir, "com.json")
    H.dumpj(dict(format="r6-campaign-v4-commitments/1", campaign_sha256=fx["sha"],
                 commitments={"A": dfz["commitment_sha256"]}), cpath)
    try:
        H.RFH.campaign_referee({"A": dpath}, fx["sealed"], cfx, {"A": os.path.join(cdir, "shots_A.json")}, man_c,
                               cpath)
        rf = dict(refused=False)
    except H.RFH.RefereeInputError as e:
        rf = dict(refused=True, problems=e.problems)
    res["c_explicit_false"] = dict(export_allowed=all(not p["metadata_id_checked"] for p in exc["pubs"]),
                                   manifest_flag=json.load(open(man_c))["jobs"]["A"]["metadata_ids_verified"],
                                   preflight=pre, referee=rf)

    # ---------------------------------------------------------------- (d) prepare_pubs
    circs = H.aer_circuits(fx)
    pa, ia = EXH.prepare_pubs(cfx, "A", circs)
    bad = dict(circs)
    bad.pop(ia[0])
    noreg = dict(circs)
    qq = QuantumCircuit(QuantumRegister(1), ClassicalRegister(8, "c"))
    noreg[ia[1]] = qq
    res["d_prepare_pubs"] = dict(
        ids_registered_order=ia == [p["id"] for p in J["A"]["pubs"]],
        metadata_ids_set=[p[0].metadata["id"] for p in pa] == ia,
        shots_registered=[p[2] for p in pa] == [p["shots"] for p in J["A"]["pubs"]],
        same_as_frozen=[(p[0].metadata, p[2]) for p in pa] ==
        [(p[0].metadata, p[2]) for p in H.FEX.prepare_pubs(fx["campaign"], "A", circs)[0]],
        missing_circuit_refused=H.refused(lambda: EXH.prepare_pubs(cfx, "A", bad), EXH.ExportRefused),
        registers_not_by_name_refused=H.refused(lambda: EXH.prepare_pubs(cfx, "A", noreg), EXH.ExportRefused))

    # ---------------------------------------------------------------- (e) mispaired + no metadata, law level
    trials = 20
    agg = dict(frozen_outcomes={}, frozen_false_reported_trials=0, hardened_refused=0)
    for t in range(trials):
        cache = {}

        def gl(name, t=t):
            if name not in cache:
                cache[name] = H.simulate_job(fx, J[name], "K-median", "mispaired_no_metadata",
                                             np.random.default_rng(1000 + t * 7 + ord(name[0])))
            return cache[name]
        f = H.run_frozen_chain(fx, gl, os.path.join(tmp, f"e_f{t}"), require_metadata_id=False)
        h = H.run_hardened_chain(fx, gl, os.path.join(tmp, f"e_h{t}"))
        o = f["verdict"]["outcome"]
        agg["frozen_outcomes"][o] = agg["frozen_outcomes"].get(o, 0) + 1
        agg["frozen_false_reported_trials"] += int(f["verdict"].get("n_false_reported", 0) > 0)
        agg["hardened_refused"] += int(h["refused"] and h["stage"] == "export:A")
        shutil.rmtree(os.path.join(tmp, f"e_f{t}"), ignore_errors=True)
        shutil.rmtree(os.path.join(tmp, f"e_h{t}"), ignore_errors=True)
    agg["trials"] = trials
    res["e_mispaired_no_metadata_campaigns"] = agg
finally:
    shutil.rmtree(tmp, ignore_errors=True)

b = res["b_refusals"]
res["all_ok"] = bool(
    all(r_["ca_equals_cb_every_row"] and r_["rows_in_aer_order"] and r_["metadata_id_checked"]
        for r_ in res["a_aer_toy"]["rows"]) and res["a_aer_toy"]["byte_identical_to_frozen"] and
    res["a_aer_toy"]["manifest_records_shot_sha"] and res["a_aer_toy"]["inspect"] and
    not res["a_aer_toy"]["inspect_stripped"] and
    all(v["refused"] and v.get("no_shot_file", True) for v in b.values()) and
    b["existing_shot_file_no_overwrite"]["unchanged"] and b["second_export_same_job"]["manifest_unchanged"] and
    res["c_explicit_false"]["export_allowed"] and res["c_explicit_false"]["manifest_flag"] is False and
    res["c_explicit_false"]["preflight"]["refused"] and res["c_explicit_false"]["referee"]["refused"] and
    all(res["d_prepare_pubs"].values()) and
    res["e_mispaired_no_metadata_campaigns"]["hardened_refused"] == res["e_mispaired_no_metadata_campaigns"]["trials"])
res["sec"] = round(time.time() - t0, 1)
H.dumpj(res, os.path.join(H.OUT, "t3_export.json"))
print(json.dumps(res, indent=1, default=str)[:4000])
print("ALL_OK", res["all_ok"], "sec", res["sec"])
