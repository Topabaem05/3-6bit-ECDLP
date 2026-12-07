"""s3c_calib.py -- v4.1 CALIBRATION PRE-JOB "PRE" (decision H-D6 item 3): OUTSIDE the campaign, same day, same backend and
T5 placement as the campaign, BEFORE Job A.  Its only possible results are START or DO_NOT_START (never a higher cap,
never a second attempt of a campaign job); it holds no key and no campaign circuit.

Usage:
  $PY -I s3c_calib.py --ws $WS build  --backend $BK            # transpile KF0, CALZ, CALT, CALZXT on layout_choice.json
  $PY -I s3c_calib.py --ws $WS submit --backend $BK --confirm PRE --public-run-files <hex> [--remaining-s R]
  $PY -I s3c_calib.py --ws $WS fetch  [--remaining-after-s R]  # result -> pinned export shots_PRE.json -> verdict
  $PY -I s3c_calib.py --ws $WS offline --public-run-files <hex> # rehearsal: fake heavy-hex backend + qiskit-aer

The pre-job block (circuits, shots, expected cells, rules, budget) is the "calibration_prejob" block of the
REGISTRATION when it has one (frozen v4.1); otherwise run_config v41.calib_prejob.block (rehearsal stand-in, a copy of
the protocol part's draft block).  The block file and its circuits are in the published run-file list.
build: transpile rules and structure checks of s4b_prepare (level 0/1, qubits_initially_zero=False, CZ count kept --
KF0 330 --, 5 placed qubits, native names, CZ on T5 edges, measurements on the control) + the HARDENED audit library
on every pre-job ISA circuit (expected law = point mass on the expected cell, pinned-law and instrument equality with
the block's circuit: KF0 as a KF-type, the CAL circuits as CAL-type circuits).  submit: remaining usage >= pre-job
cap + campaign caps + safety (block budget remaining_needed_before_prejob_s, 509 s).
Verdict (independent implementation of the block's rules; the check suite compares it with the protocol part's
evaluator):  P0 integrity (registered IDs in registered order, registered shots, metadata ids verified, cells sha256)
-- P1 modal cell = expected cell -- P2 S_leak (KF0 shots with u in {8,12,14,15}, v = 15) > count threshold -- P3 S_q0
(CALZ isolated record errors at cycles 1..6) > threshold -- P4 S_q1 (CALT isolated errors at cycles 1, 3, 5) >
threshold -- P5 usage U_PRE > cap + margin, usage not reported, or remaining allowance after the pre-job < campaign
caps + safety (479 s).  Any failure -> DO_NOT_START (no campaign, no conclusion).  Report-only values: CALZ / CALT error
rate and carry, CALT isolated errors at 1-positions, CALT sticky triples, CALZXT - CALZ error rate (kappa), KF0 c_ab.
Outputs: $WS/operator/calib/ (ISA files, plan, record), $WS/handoff/shots_PRE.json (pinned exporter, job "PRE",
campaign_path=None, require_metadata_id=True), $WS/operator/calib/calib_report.json; published: publish/shots_PRE.sha256
and publish/calib_report.json (no key).  s4d_submit.py refuses Job A without a START report of the same backend and
placement younger than v41.calib_prejob.max_age_h (2 h).
"""
import argparse
import base64
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def calib_paths(ws):
    d = os.path.join(H.ws_paths(ws)["operator"], "calib")
    return dict(dir=d, isa=os.path.join(d, "isa"), plan=os.path.join(d, "calib_plan.json"),
                rec=os.path.join(d, "calib_record.json"), report=os.path.join(d, "calib_report.json"))


def block(cfg, campaign):
    """The pre-job block: from the registration if present, else the run_config stand-in.  Circuits sha256-checked."""
    v = H.v41(cfg)
    if not v or not (v.get("calib_prejob") or {}):
        raise SystemExit("REFUSED: this run configuration has no v4.1 calibration pre-job (run_config v41.calib_prejob)")
    if campaign.get("calibration_prejob"):
        blk, source = campaign["calibration_prejob"], "registration"
    else:
        blk, source = H.load_json(H.rp(cfg, v["calib_prejob"]["block"])), v["calib_prejob"]["block"]
    texts = {}
    for p in blk["pubs"]:
        t = open(H.rp(cfg, p["circuit"])).read()
        if H.sha256_text(t) != p["sha256"]:
            raise SystemExit("REFUSED: a pre-job circuit differs from its sha256 in the pre-job block")
        texts[p["id"]] = t
    return blk, texts, source


def build(cfg, ws, backend, layout_path=None, level=None):
    """Transpile the pre-job circuits once for the campaign placement; structure checks + hardened audit."""
    import qiskit.qasm3 as Q3
    from qiskit import qpy, transpile
    import s4b_prepare as S4B
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    C = calib_paths(ws)
    if os.path.exists(C["plan"]):
        raise SystemExit("REFUSED: the calibration pre-job is already built (one pre-job per attempt)")
    blk, texts, source = block(cfg, campaign)
    lc = H.load_json(layout_path or os.path.join(P["operator"], "layout_choice.json"))
    emb = tuple(lc["choice"]["embedding"])
    level = cfg["transpile"]["optimization_level"] if level is None else level
    if level not in (0, 1):
        raise SystemExit("REFUSED: optimization_level 0 or 1 only")
    A, acfg, _REG, codes = H.load_hardened(cfg, campaign)
    os.makedirs(C["isa"], exist_ok=True)
    rows = {}
    for p in blk["pubs"]:
        cid, txt = p["id"], texts[p["id"]]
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
        spec = dict(role="cal", pattern_cell=int(p["expected_cell"]))     # point mass on the expected cell
        au = A.audit_circuit(isa_text, A.PinnedRef(txt, acfg, spec), spec, list(emb), acfg, None)
        req = [k for k in acfg["required_checks"] if k in au["checks"]]
        ok = (H.cz_count(qc) == H.cz_count(t) and set(H.used_qubits(t)) <= set(emb) and Q3.dumps(back) == isa_text
              and st["ops_native"] and st["cz_on_placed_edges"] and st["measure_on_control_only"] and au["ok_required"])
        rows[cid] = dict(isa_qasm_sha256=H.sha256_text(isa_text), qpy_sha256=H.sha256_file(bp), shots=int(p["shots"]),
                         cz=H.cz_count(t), cz_unchanged=H.cz_count(qc) == H.cz_count(t),
                         hardened_ok=au["ok_required"], hardened_failed=[k for k in req if not au["checks"][k]], ok=ok,
                         **st)
    plan = dict(format="r6-v41-prejob-plan/1", side="OPERATOR (no key)", time_utc=H.now_utc(), backend=backend.name,
                placement=list(emb), optimization_level=level, block_source=source,
                block_sha256=H.sha256_text(H.json.dumps(blk, sort_keys=True)), job_name=blk["job_name"],
                cap_s=int(blk["budget"]["cap_s"]), circuits=rows, ids=[p["id"] for p in blk["pubs"]],
                ok=all(r["ok"] for r in rows.values()), hardened_code=codes, campaign_sha256=csha)
    H.dump_json(plan, C["plan"])
    return plan


def load_built(ws):
    from qiskit import qpy
    C = calib_paths(ws)
    plan = H.load_json(C["plan"])
    circs = {}
    for cid in plan["ids"]:
        bp = os.path.join(C["isa"], f"{cid}.qpy")
        if H.sha256_file(bp) != plan["circuits"][cid]["qpy_sha256"]:
            raise SystemExit("REFUSED: a pre-job QPY file changed after the build")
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


# ============================================================================================ verdict (rules P0-P5)
def _bits_table():
    import numpy as np
    return np.array([[((x >> 4) >> i) & 1 for i in range(4)] + [((x & 15) >> i) & 1 for i in range(4)]
                     for x in range(256)], dtype=np.int64)


def statistic(name, counts, np):
    """Registered statistics (by name) on a 256-cell count vector; cells x = 16u + v, bits ca[0..3], cb[0..3]."""
    B = _bits_table()
    if name == "S_leak":
        u, v = np.arange(256) >> 4, np.arange(256) & 15
        return int(counts @ (np.isin(u, (8, 12, 14, 15)) & (v == 15)).astype(np.int64))

    def iso(pattern, positions):
        e = B ^ np.array([int(c) for c in pattern])
        return int(counts @ sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0)).astype(np.int64)
                                for i in positions))
    if name == "S_q0":
        return iso("00000000", range(1, 7))
    if name == "S_q1":
        return iso("10101010", (1, 3, 5))
    raise SystemExit(f"REFUSED: unknown pre-job statistic {name!r} (update s3c_calib.py to the registered block)")


def report_only(counts, np):
    B = _bits_table()
    out = {}
    for cid, pat in (("CALZ", "00000000"), ("CALT", "10101010"), ("CALZXT", "00000000")):
        if cid not in counts:
            continue
        c = counts[cid]
        e = B ^ np.array([int(ch) for ch in pat])
        ne = float(c @ e[:, :7].sum(1))
        out[f"{cid}_err_rate"] = float(c @ e.mean(1)) / c.sum()
        out[f"{cid}_carry"] = float(c @ (e[:, :7] * e[:, 1:]).sum(1)) / ne if ne else None
    if "CALZ" in out and "CALZXT" in out:
        out["CALZXT_minus_CALZ_err"] = out["CALZXT_err_rate"] - out["CALZ_err_rate"]
    if "CALT" in counts:
        c = counts["CALT"]
        e = B ^ np.array([int(ch) for ch in "10101010"])
        out["CALT_iso_at_1_positions"] = float(c @ sum(((e[:, i] == 1) & (e[:, i - 1] == 0) & (e[:, i + 1] == 0))
                                                        .astype(float) for i in (2, 4, 6))) / (3 * c.sum())
        st = sum(((B[:, i] == 1) & (B[:, i + 1] == 1) & (B[:, i + 2] == 1)).astype(float) for i in (0, 2, 4))
        out["CALT_sticky3"] = float(c @ st) / (3 * c.sum())
    if "KF0" in counts:
        c = counts["KF0"]
        ca3, cb0 = B[:, 3] == 1, B[:, 4] == 1
        out["KF0_c_ab"] = float(c[ca3 & cb0].sum() / c[ca3].sum()) if c[ca3].sum() else None
    return out


def evaluate(export, blk, usage_s=None, remaining_after_s=None):
    """START / DO_NOT_START from the pinned export of the pre-job (independent implementation of the block's rules)."""
    import numpy as np
    reg = [(p["id"], int(p["shots"])) for p in blk["pubs"]]
    reasons, stats, counts = [], {}, {}
    recs = export.get("pubs", []) if export else []
    if not export:
        reasons.append("P0_NO_EXPORT")
    elif export.get("job") != blk["job_name"]:
        reasons.append("P0_WRONG_JOB_NAME")
    if [str(r["id"]) for r in recs] != [i for i, _ in reg]:
        reasons.append("P0_PUB_LIST_OR_ORDER_MISMATCH")
    for r in recs:
        cid = str(r["id"])
        raw = base64.b64decode(r["cells_b64"])
        if H.sha256_bytes(raw) != r["cells_sha256"]:
            reasons.append("P0_CELLS_CORRUPT")
            continue
        x = np.frombuffer(raw, np.uint8).astype(np.int64)
        if dict(reg).get(cid) != len(x) or int(r.get("n", -1)) != len(x):
            reasons.append("P0_SHOTS_MISMATCH")
        if not r.get("metadata_id_checked", False):
            reasons.append("P0_METADATA_ID_NOT_VERIFIED")
        counts[cid] = np.bincount(x, minlength=256).astype(np.int64)
    for p in blk["pubs"]:
        cid = p["id"]
        if cid not in counts:
            reasons.append("P0_PUB_MISSING")
            continue
        modal = int(np.argmax(counts[cid]))
        stats[f"modal_{cid}"] = dict(modal=modal, expected=int(p["expected_cell"]),
                                     frac_expected=float(counts[cid][int(p["expected_cell"])] / counts[cid].sum()))
        if modal != int(p["expected_cell"]):
            reasons.append("P1_MODAL_CELL_MISMATCH")
    for name, rule in blk["rules"].items():
        cid = rule["circuit"]
        if cid not in counts:
            continue
        cnt = statistic(name, counts[cid], np)
        thr = int(rule["count_threshold"])
        stats[name] = dict(count=cnt, count_threshold=thr, rate=cnt / float(rule["denominator"]), exceed=cnt > thr,
                           protects=rule.get("protects"))
        if cnt > thr:
            reasons.append(rule["reason"])
    bud = blk["budget"]
    if usage_s is None:
        reasons.append("P5_USAGE_NOT_REPORTED")
    elif isinstance(usage_s, bool) or not isinstance(usage_s, (int, float)) or not usage_s >= 0:
        reasons.append("P5_USAGE_MALFORMED")
    elif usage_s > float(bud["cap_s"]) + float(bud["overrun_margin_s"]):
        reasons.append("P5_CAP_NOT_HONOURED")
    if remaining_after_s is None or isinstance(remaining_after_s, bool) or not isinstance(remaining_after_s, (int, float)):
        reasons.append("P5_REMAINING_NOT_GIVEN")
    elif remaining_after_s < float(bud["remaining_needed_after_prejob_s"]):
        reasons.append("P5_USAGE_WINDOW")
    return dict(verdict="START" if not reasons else "DO_NOT_START", reasons=sorted(set(reasons)), statistics=stats,
                report_only=report_only(counts, np), usage_s=usage_s, remaining_after_s=remaining_after_s)


def finish(cfg, ws, plan, blk, res, record, usage_s, remaining_after_s):
    """Pinned export (job PRE, campaign_path=None, require_metadata_id=True) -> verdict -> report (+ publish)."""
    campaign, _, _ = H.load_campaign(cfg)
    EX = H.load_pinned(cfg, campaign, "export_shots")
    C = calib_paths(ws)
    P = H.ws_paths(ws)
    export, export_error = None, None
    if res is not None:
        sp = os.path.join(P["handoff"], f"shots_{blk['job_name']}.json")
        if os.path.exists(sp):
            raise SystemExit("REFUSED: the pre-job shot file already exists (never overwrite exported data)")
        try:
            export = EX.export_shots(res, plan["ids"], sp, blk["job_name"], campaign_path=None, require_metadata_id=True)
            with open(os.path.join(P["publish"], f"shots_{blk['job_name']}.sha256"), "w") as fh:
                fh.write(f"{export['file_sha256']}  shots_{blk['job_name']}.json\n")
        except Exception as exc:                          # refused export -> P0 failure -> DO_NOT_START
            export_error = f"{type(exc).__name__}: {exc}"[:300]
    rep = evaluate(export, blk, usage_s, remaining_after_s)
    if export_error:
        rep["reasons"] = sorted(set(rep["reasons"]) | {"P0_EXPORT_REFUSED"})
        rep["verdict"] = "DO_NOT_START"
    out = dict(format="r6-v41-prejob-report/1", time_utc=H.now_utc(), backend=plan["backend"],
               placement=plan["placement"], job_name=blk["job_name"], cap_s=plan["cap_s"],
               offline=bool(record.get("offline")), block_source=plan["block_source"], block_sha256=plan["block_sha256"],
               plan_sha256=H.sha256_file(C["plan"]), export_error=export_error,
               shots_file_sha256=(export or {}).get("file_sha256"), **rep,
               note="outside the campaign; START only permits Job A; DO_NOT_START ends the attempt (H-D6 item 3)")
    sha = H.dump_json(out, C["report"])
    H.dump_json(out, os.path.join(P["publish"], "calib_report.json"))
    return out, sha


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["build", "submit", "fetch", "offline"])
    ap.add_argument("--backend", default=None)
    ap.add_argument("--confirm", default=None, help="must be PRE to submit (spends QPU time)")
    ap.add_argument("--remaining-s", type=float, default=None, help="remaining allowance BEFORE the pre-job")
    ap.add_argument("--remaining-after-s", type=float, default=None,
                    help="remaining allowance AFTER the pre-job (dashboard) if the service does not report it")
    ap.add_argument("--timeout-s", type=float, default=None)
    ap.add_argument("--public-run-files", default=None,
                    help="sha256 of publish/RUN_FILES.sha256 as read back from the PUBLIC record")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    C = calib_paths(ws)
    blk, _texts, _src = block(cfg, campaign)
    if a.cmd == "offline":
        H.require_public_run_files(ws, a.public_run_files)
        backend = H.fake_heavy_hex_backend()
        plan = build(cfg, ws, backend)
        if not plan["ok"]:
            H.say("CALIBRATION PRE-JOB build failed (structure / hardened audit): DO_NOT_START")
            return 1
        _, circs = load_built(ws)
        sampler, opts = H.make_sampler(backend, cfg, plan["cap_s"], offline=True)
        res = sampler.run(pubs_of(plan, circs)).result()
        with open(os.path.join(C["dir"], "calib_result_offline.pkl"), "wb") as fh:
            pickle.dump(res, fh)
        record = dict(offline=True, submitted=True, options=opts, metrics={}, ids=plan["ids"],
                      usage_note="offline rehearsal: usage 0 s and remaining allowance 600 s are SIMULATED values")
        H.dump_json(record, C["rec"])
        out, sha = finish(cfg, ws, plan, blk, res, record, 0.0, 600.0)
        H.say(f"OFFLINE CALIBRATION PRE-JOB: {out['verdict']} {out['reasons']}  (report sha256 {sha})")
        return 0 if out["verdict"] == "START" else 1
    if a.cmd == "build":
        svc = H.runtime_service(cfg)
        plan = build(cfg, ws, svc.backend(a.backend))
        H.say(f"pre-job built on {plan['backend']} placement {plan['placement']}: {len(plan['ids'])} PUBs, cap "
              f"{plan['cap_s']} s, all checks {plan['ok']}")
        return 0 if plan["ok"] else 1
    if a.cmd == "submit":
        if a.confirm != blk["job_name"]:
            raise SystemExit(f"REFUSED: add --confirm {blk['job_name']} to submit (this spends QPU time)")
        if os.path.exists(C["rec"]):
            raise SystemExit("REFUSED: the pre-job was already submitted (one per attempt)")
        H.require_public_run_files(ws, a.public_run_files)
        plan, circs = load_built(ws)
        if not plan["ok"]:
            raise SystemExit("REFUSED: the pre-job build failed its checks")
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend or plan["backend"])
        if backend.name != plan["backend"]:
            raise SystemExit("REFUSED: backend differs from the build")
        rem, raw = H.remaining_usage(svc)
        if rem is None:
            rem = a.remaining_s
        need = float(blk["budget"]["remaining_needed_before_prejob_s"])
        if rem is None:
            raise SystemExit("REFUSED: remaining usage unknown; read it on the IBM dashboard and pass --remaining-s")
        if rem < need:
            raise SystemExit(f"REFUSED: remaining usage {rem} s < pre-job cap + campaign caps + safety = {need} s "
                             "(do not start)")
        sampler, opts = H.make_sampler(backend, cfg, plan["cap_s"], tags=["r6-v41-prejob", blk["job_name"]])
        job = sampler.run(pubs_of(plan, circs))
        rec = dict(job_id=job.job_id(), backend=backend.name, submitted=True, submit_time_utc=H.now_utc(),
                   options=opts, remaining_before_s=rem, usage_raw=raw, ids=plan["ids"])
        H.dump_json(rec, C["rec"])
        H.say(f"pre-job submitted: job id {rec['job_id']}")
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
        usage = rec["metrics"].get("quantum_seconds")
        rem_after, _raw = H.remaining_usage(svc)
        if rem_after is None:
            rem_after = a.remaining_after_s
        rec["remaining_after_s"] = rem_after
        H.dump_json(rec, C["rec"])
        out, sha = finish(cfg, ws, plan, blk, res, rec, usage, rem_after)
        H.say(f"CALIBRATION PRE-JOB: {out['verdict']} {out['reasons']}  (report sha256 {sha}; publish "
              "publish/calib_report.json and publish/shots_PRE.sha256 before Job A)")
        return 0 if out["verdict"] == "START" else 1


if __name__ == "__main__":
    sys.exit(main())
