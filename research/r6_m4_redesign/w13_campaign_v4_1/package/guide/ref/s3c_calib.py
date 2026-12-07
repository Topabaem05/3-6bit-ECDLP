"""s3c_calib.py -- v4.1 CALIBRATION PRE-JOB (decision H-D6 item 3): OUTSIDE the campaign, same day, same backend and
T5 placement as the campaign, BEFORE Job A.  Its result can only be "do not start" (never a higher cap, never a
second attempt); it holds no key and no campaign circuit.

Usage:
  $PY -I s3c_calib.py --ws $WS build  --backend $BK            # transpile KF0, CALZ, CALT, CALZXT on layout_choice.json
  $PY -I s3c_calib.py --ws $WS submit --backend $BK --confirm CAL --public-run-files <hex> [--remaining-s R]
  $PY -I s3c_calib.py --ws $WS fetch                           # result -> estimators -> GO / DO_NOT_START
  $PY -I s3c_calib.py --ws $WS offline                         # rehearsal: fake heavy-hex backend + qiskit-aer

Circuits and thresholds: run_config v41.calib_prejob.manifest (package guide/calib/calib_manifest.json; sha256 in the
published run-file list).  4 PUBs x 2,048 shots, cap v41 manifest cap_s (30 s).  build: same transpile rules and
structure checks as s4b_prepare (level 0/1, qubits_initially_zero=False, CZ count kept, 5 placed qubits, native
names, CZ on T5 edges, measurements on the control) + the hardened audit library on every ISA circuit (role cal,
expected law = pattern point mass, instrument equality with the manifest circuit).  submit: remaining usage >= this
cap + the campaign's worst cap sum + safety (469 + 10 s).
Estimators (kf_gap/physics p4_calibration.py definitions; cells x = 16u + v, record bit i = ca[i], 4+i = cb[i]):
  KF0   sticky = P(u in {8,12,14,15}, v = 15); c_ab = P(cb0 = 1 | ca3 = 1)
  CALZ  base = P(err_{i+1} | no err_i), carry = P(err_{i+1} | err_i) (pooled i = 0..6)
  CALT  sticky = P(b_i = b_{i+1} = b_{i+2} = 1 | p_{i+2} = 0)
  CALZXT  error-rate difference to CALZ (crosstalk kappa; REPORT ONLY)
Verdict: DO_NOT_START if any registered statistic >= its threshold (manifest "thresholds"), if a PUB is missing /
short / mis-paired, or if the job did not finish; else GO.  s4d_submit.py refuses the first campaign job without a
GO report of the same backend + placement younger than v41.calib_prejob.max_age_h.
Outputs: $WS/operator/calib/ (ISA files, plan, record, raw result) and calib_report.json (also copied to
$WS/publish/calib_report.json: public, no key).
"""
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def calib_paths(ws):
    d = os.path.join(H.ws_paths(ws)["operator"], "calib")
    return dict(dir=d, isa=os.path.join(d, "isa"), plan=os.path.join(d, "calib_plan.json"),
                rec=os.path.join(d, "calib_record.json"), report=os.path.join(d, "calib_report.json"))


def manifest(cfg):
    v = H.v41(cfg)
    if not v or not (v.get("calib_prejob") or {}).get("manifest"):
        raise SystemExit("REFUSED: this run configuration has no v4.1 calibration pre-job (run_config v41.calib_prejob)")
    mp = H.rp(cfg, v["calib_prejob"]["manifest"])
    man = H.load_json(mp)
    base = os.path.dirname(mp)
    texts = {}
    for c in man["circuits"]:
        t = open(os.path.join(base, c["file"])).read()
        if H.sha256_text(t) != c["sha256"]:
            raise SystemExit("REFUSED: a calibration circuit differs from its manifest sha256")
        texts[c["id"]] = t
    return man, texts


def build(cfg, ws, backend, layout_path=None, level=None):
    """Transpile the pre-job circuits once for the campaign placement; structure checks + hardened audit."""
    import qiskit.qasm3 as Q3
    from qiskit import qpy, transpile
    import s4b_prepare as S4B
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    C = calib_paths(ws)
    if os.path.exists(C["plan"]):
        raise SystemExit("REFUSED: the calibration pre-job is already built (one pre-job per run)")
    man, texts = manifest(cfg)
    lc = H.load_json(layout_path or os.path.join(P["operator"], "layout_choice.json"))
    emb = tuple(lc["choice"]["embedding"])
    level = cfg["transpile"]["optimization_level"] if level is None else level
    if level not in (0, 1):
        raise SystemExit("REFUSED: optimization_level 0 or 1 only")
    A, acfg, REG, codes = H.load_hardened(cfg, campaign)
    os.makedirs(C["isa"], exist_ok=True)
    rows, circs = {}, {}
    for c in man["circuits"]:
        cid, txt = c["id"], texts[c["id"]]
        qc = Q3.loads(txt)
        lay = H.layout_list(qc.num_qubits, cfg["local_qubits"], emb, backend.num_qubits, H.used_qubits(qc))
        t = transpile(qc, backend=backend, initial_layout=lay, optimization_level=level,
                      seed_transpiler=cfg["transpile"]["seed_transpiler"], qubits_initially_zero=False)
        isa_text = Q3.dumps(t)
        with open(os.path.join(C["isa"], f"{cid}.qasm"), "w") as fh:
            fh.write(isa_text)
        bp = os.path.join(C["isa"], f"{cid}.qpy")
        with open(bp, "wb") as fh:
            qpy.dump(t, fh)
        with open(bp, "rb") as fh:
            back = qpy.load(fh)[0]
        st = S4B.structure_check(t, emb, cfg)
        spec = dict(role="cal", pattern_cell=int(c["pattern_cell"]))
        au = A.audit_circuit(isa_text, A.PinnedRef(txt, acfg, spec), spec, list(emb), acfg, None)
        req = [k for k in acfg["required_checks"] if k in au["checks"]]
        ok = (H.cz_count(qc) == H.cz_count(t) and set(H.used_qubits(t)) <= set(emb) and Q3.dumps(back) == isa_text
              and st["ops_native"] and st["cz_on_placed_edges"] and st["measure_on_control_only"] and au["ok_required"])
        rows[cid] = dict(isa_qasm_sha256=H.sha256_text(isa_text), qpy_sha256=H.sha256_file(bp), shots=int(c["shots"]),
                         cz_unchanged=H.cz_count(qc) == H.cz_count(t), hardened_ok=au["ok_required"],
                         hardened_failed=[k for k in req if not au["checks"][k]], ok=ok, **st)
        circs[cid] = t
    plan = dict(format="r6-v41-calib-plan/1", side="OPERATOR (no key)", time_utc=H.now_utc(), backend=backend.name,
                placement=list(emb), optimization_level=level, manifest_sha256=H.sha256_file(
                    H.rp(cfg, H.v41(cfg)["calib_prejob"]["manifest"])), cap_s=int(man["cap_s"]), circuits=rows,
                ids=[c["id"] for c in man["circuits"]], ok=all(r["ok"] for r in rows.values()), hardened_code=codes,
                campaign_sha256=csha)
    H.dump_json(plan, C["plan"])
    return plan, circs


def load_built(ws):
    from qiskit import qpy
    C = calib_paths(ws)
    plan = H.load_json(C["plan"])
    circs = {}
    for cid in plan["ids"]:
        bp = os.path.join(C["isa"], f"{cid}.qpy")
        if H.sha256_file(bp) != plan["circuits"][cid]["qpy_sha256"]:
            raise SystemExit("REFUSED: a calibration QPY file changed after the build")
        with open(bp, "rb") as fh:
            circs[cid] = qpy.load(fh)[0]
    return plan, circs


def pubs_of(plan, circs):
    out = []
    for cid in plan["ids"]:
        c = circs[cid].copy()
        md = dict(c.metadata or {})
        md["id"] = cid
        c.metadata = md
        out.append((c, None, int(plan["circuits"][cid]["shots"])))
    return out


# ============================================================================================ estimators
def _bits(cells):
    import numpy as np
    u, v = cells >> 4, cells & 15
    return np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1)


def cal_stats(cells, pattern):
    import numpy as np
    b = _bits(cells)
    pat = np.array([int(c) for c in pattern])
    er = (b != pat[None, :]).astype(int)
    e0, e1 = er[:, :7], er[:, 1:]
    n_err, n_ok = int(e0.sum()), int((1 - e0).sum())
    carry = float((e0 * e1).sum() / n_err) if n_err else None
    base = float(((1 - e0) * e1).sum() / n_ok) if n_ok else None
    idx = [i for i in range(6) if pat[i + 2] == 0]
    st_n = len(idx) * len(cells)
    st = int(sum(((b[:, i] == 1) & (b[:, i + 1] == 1) & (b[:, i + 2] == 1)).sum() for i in idx))
    return dict(n=int(len(cells)), err_rate=float(er.mean()), carry=carry, base=base,
                sticky=(st / st_n) if st_n else None, sticky_events=st, sticky_trials=st_n)


def kf0_stats(cells):
    import numpy as np
    u, v = cells >> 4, cells & 15
    ca3 = (u >> 3) & 1
    cb0 = v & 1
    n3 = int(ca3.sum())
    return dict(n=int(len(cells)), c_ab=float((ca3 & cb0).sum() / n3) if n3 else None, n_ca3=n3,
                sticky=float((np.isin(u, [8, 12, 14, 15]) & (v == 15)).mean()),
                p_u_nonzero=float((u != 0).mean()))


def analyse(plan, man, res, record):
    """GO / DO_NOT_START from the four PUB results (row-order integers via hwlib.pub_rows; metadata id checked)."""
    reasons, stats = [], {}
    if res is None:
        return dict(verdict="DO_NOT_START", reasons=["no result (job not finished)"], stats={})
    prs = list(res)
    if len(prs) != len(plan["ids"]):
        return dict(verdict="DO_NOT_START", reasons=[f"{len(prs)} PUB results for {len(plan['ids'])} PUBs"], stats={})
    pat = {c["id"]: c["pattern"] for c in man["circuits"]}
    for cid, pr in zip(plan["ids"], prs):
        md = getattr(pr, "metadata", None) or {}
        mid = (md.get("circuit_metadata") or {}).get("id") if isinstance(md, dict) else None
        if mid != cid:
            reasons.append(f"{cid}: circuit metadata id missing or mis-paired")
            continue
        rows = H.pub_rows(pr)
        cells = (rows["ca"] << 4) | rows["cb"]
        if len(cells) != int(plan["circuits"][cid]["shots"]):
            reasons.append(f"{cid}: {len(cells)} shots, registered {plan['circuits'][cid]['shots']}")
        stats[cid] = kf0_stats(cells) if cid == "KF0" else cal_stats(cells, pat[cid])
        stats[cid]["modal_cell_is_pattern"] = int(max(range(256), key=lambda x: int((cells == x).sum()))) == \
            int(next(c["pattern_cell"] for c in man["circuits"] if c["id"] == cid))
    T = man["thresholds"]
    checks = {}
    getters = {"L1_leak_cz_KF0_sticky": ("KF0", "sticky"), "L2_leak_cz_KF0_c_ab": ("KF0", "c_ab"),
               "L3_leak_meas_CALT_sticky": ("CALT", "sticky"), "Q1_nonQND_CALZ_base_next": ("CALZ", "base")}
    for name, th in T.items():
        cid, key = getters[name]
        st = stats.get(cid) or {}
        val = st.get(key)
        # a conditional statistic with too few conditioning events is not applicable (no evidence either way);
        # e.g. KF0 c_ab on a noiseless device: ca3 = 1 never happens.  Its unconditional partner (sticky) still applies.
        n_ev = st.get("n_ca3") if key == "c_ab" else None
        if n_ev is not None and n_ev < int(th.get("min_events", 50)):
            checks[name] = dict(value=val, stop_if_ge=th["stop_if_ge"], base_model=th["base"], stop=False,
                                not_applicable=f"{n_ev} conditioning events < {th.get('min_events', 50)}")
            continue
        stop = val is None or val >= float(th["stop_if_ge"])
        checks[name] = dict(value=val, stop_if_ge=th["stop_if_ge"], base_model=th["base"], stop=bool(stop))
        if stop:
            reasons.append(f"{name}: {val} >= {th['stop_if_ge']:.4g} ({th['boundary']})" if val is not None
                           else f"{name}: not measured")
    for cid in plan["ids"]:
        if cid != "KF0" and cid in stats and not stats[cid]["modal_cell_is_pattern"]:
            reasons.append(f"{cid}: modal cell is not the pattern cell (bit order / readout failure)")
    rep_only = {}
    if "CALZ" in stats and "CALZXT" in stats:
        rep_only["kappa_err_rate_difference_CALZXT_minus_CALZ"] = stats["CALZXT"]["err_rate"] - stats["CALZ"]["err_rate"]
        rep_only["CALZ_carry"] = stats["CALZ"]["carry"]
    return dict(verdict="DO_NOT_START" if reasons else "GO", reasons=reasons, checks=checks, stats=stats,
                report_only=rep_only)


def finish(ws, plan, man, res, record):
    C = calib_paths(ws)
    rep = analyse(plan, man, res, record)
    out = dict(format="r6-v41-calib-report/1", time_utc=H.now_utc(), backend=plan["backend"],
               placement=plan["placement"], cap_s=plan["cap_s"], usage_s=(record.get("metrics") or {}).get(
                   "quantum_seconds"), offline=bool(record.get("offline")), manifest_sha256=plan["manifest_sha256"],
               plan_sha256=H.sha256_file(C["plan"]), **rep,
               note="outside the campaign; results can only lead to 'do not start' (H-D6 item 3)")
    sha = H.dump_json(out, C["report"])
    H.dump_json(out, os.path.join(H.ws_paths(ws)["publish"], "calib_report.json"))
    return out, sha


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["build", "submit", "fetch", "offline"])
    ap.add_argument("--backend", default=None)
    ap.add_argument("--confirm", default=None, help="must be CAL to submit (spends QPU time)")
    ap.add_argument("--remaining-s", type=float, default=None)
    ap.add_argument("--timeout-s", type=float, default=None)
    ap.add_argument("--public-run-files", default=None,
                    help="sha256 of publish/RUN_FILES.sha256 as read back from the PUBLIC record")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    C = calib_paths(ws)
    man, _ = manifest(cfg)
    if a.cmd == "offline":
        H.require_public_run_files(ws, a.public_run_files)
        backend = H.fake_heavy_hex_backend()
        plan, circs = build(cfg, ws, backend)
        if not plan["ok"]:
            H.say("CALIBRATION PRE-JOB build failed (structure / hardened audit): do not start")
            return 1
        sampler, opts = H.make_sampler(backend, cfg, plan["cap_s"], offline=True)
        res = sampler.run(pubs_of(plan, circs)).result()
        with open(os.path.join(C["dir"], "calib_result_offline.pkl"), "wb") as fh:
            pickle.dump(res, fh)
        record = dict(offline=True, submitted=True, options=opts, metrics={}, ids=plan["ids"])
        H.dump_json(record, C["rec"])
        out, sha = finish(ws, plan, man, res, record)
        H.say(f"OFFLINE CALIBRATION PRE-JOB: {out['verdict']} {out['reasons']}  (report sha256 {sha})")
        return 0 if out["verdict"] == "GO" else 1
    if a.cmd == "build":
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend)
        plan, _ = build(cfg, ws, backend)
        H.say(f"calibration pre-job built on {backend.name} placement {plan['placement']}: {len(plan['ids'])} PUBs, "
              f"cap {plan['cap_s']} s, all checks {plan['ok']}")
        return 0 if plan["ok"] else 1
    if a.cmd == "submit":
        if a.confirm != "CAL":
            raise SystemExit("REFUSED: add --confirm CAL to submit (this spends QPU time)")
        if os.path.exists(C["rec"]):
            raise SystemExit("REFUSED: the calibration pre-job was already submitted (one per run)")
        H.require_public_run_files(ws, a.public_run_files)
        plan, circs = load_built(ws)
        if not plan["ok"]:
            raise SystemExit("REFUSED: the calibration build failed its checks")
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend or plan["backend"])
        if backend.name != plan["backend"]:
            raise SystemExit("REFUSED: backend differs from the build")
        rem, raw = H.remaining_usage(svc)
        if rem is None:
            rem = a.remaining_s
        need = H.load_pinned(cfg, campaign, "budget").hard_cap_table(campaign)["worst_sum_caps_s"] + \
            float(campaign["constants"].get("caps_safety_s", 10.0)) + plan["cap_s"]
        if rem is None:
            raise SystemExit("REFUSED: remaining usage unknown; read it on the IBM dashboard and pass --remaining-s")
        if rem < need:
            raise SystemExit(f"REFUSED: remaining usage {rem} s < campaign reserve + pre-job cap = {need} s")
        sampler, opts = H.make_sampler(backend, cfg, plan["cap_s"], tags=["r6-v41-calib-prejob"])
        job = sampler.run(pubs_of(plan, circs))
        rec = dict(job_id=job.job_id(), backend=backend.name, submitted=True, submit_time_utc=H.now_utc(),
                   options=opts, remaining_before_s=rem, usage_raw=raw, ids=plan["ids"])
        H.dump_json(rec, C["rec"])
        H.say(f"calibration pre-job submitted: job id {rec['job_id']}")
        return 0
    if a.cmd == "fetch":
        rec = H.load_json(C["rec"])
        plan, _ = load_built(ws)
        svc = H.runtime_service(cfg)
        job = svc.job(rec["job_id"])
        res = None
        try:
            res = job.result(timeout=a.timeout_s) if a.timeout_s else job.result()
        except Exception as exc:
            rec["result_error"] = f"{type(exc).__name__}: {exc}"[:400]
        rec["metrics"] = H.runtime_metrics(job)
        rec["fetch_time_utc"] = H.now_utc()
        H.dump_json(rec, C["rec"])
        out, sha = finish(ws, plan, man, res, rec)
        H.say(f"CALIBRATION PRE-JOB: {out['verdict']} {out['reasons']}  (report sha256 {sha}; publish publish/"
              "calib_report.json)")
        return 0 if out["verdict"] == "GO" else 1


if __name__ == "__main__":
    sys.exit(main())
