"""s3_probe.py -- guide step 3: tiny PROBE jobs that measure what the simulation could not verify.

The probe uses its OWN single-qubit circuits (no campaign circuit, no key) on the control qubit chosen in step 2.
It is NOT part of the campaign registration; it can only lead to "do not start" or to a lower cap, never to a higher
cap or a changed rule (campaign_v4.json "probes": "if ever added they may only LOWER caps").

Jobs (guide 3.2):
  P1  (required)  PRB_ALIGN x 2048, PRB_PAT x 512, PRB_PATC x 1024, campaign sampler options, cap 20 s
                  -> row alignment of ca/cb, outcome-independent row order (registered order guard), circuit_metadata
                     echo, pinned exporter with require_metadata_id=True, bit convention, MCM readout of the control,
                     usage reporting, execution spans (sub-jobs), max_execution_time accepted
  P1b (optional)  PRB_MEMORY x 2048 with init_qubits=False, cap 10 s -> rows in acquisition order (shot-to-shot memory)
  P2  (optional)  PRB_ALIGN x 16384 with cap 3 s (well below its predicted usage) -> max_execution_time enforced?

Usage:
  $PY -I s3_probe.py --ws $WS build  --job P1 --backend ibm_kingston [--qubit H]      # transpile + plan, no IBM job
  $PY -I s3_probe.py --ws $WS submit --job P1 --backend ibm_kingston --confirm P1 [--remaining-s 600]
  $PY -I s3_probe.py --ws $WS fetch  --job P1                                          # wait, save, analyse
  $PY -I s3_probe.py --ws $WS offline --job P1                                         # Aer + fake backend, no IBM
"""
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def plan_for(cfg, job):
    pubs, over = H.PROBE_JOBS[job]
    pubs = [(cid, (cfg["probe"]["P2_shots"] if s is None else s)) for cid, s in pubs]
    cap = cfg["probe"][f"{job}_cap_s"]
    return pubs, over, cap


def build(cfg, ws, job, backend, qubit):
    from qiskit import qpy, transpile
    circs = H.probe_circuits()
    pubs, over, cap = plan_for(cfg, job)
    out = {}
    for cid, _s in pubs:
        t = transpile(circs[cid], backend=backend, initial_layout=[qubit], optimization_level=1, seed_transpiler=11)
        t.metadata = {"id": cid}
        out[cid] = t
    P = H.ws_paths(ws)
    qp = os.path.join(P["probe"], f"{job}.qpy")
    with open(qp, "wb") as fh:
        qpy.dump([out[c] for c, _ in pubs], fh)
    pred = H.probe_prediction([s for _, s in pubs])
    plan = dict(step="s3_probe_build", job=job, time_utc=H.now_utc(), backend=getattr(backend, "name", None),
                qubit=qubit, pubs=[dict(id=c, shots=s) for c, s in pubs], sampler_overrides=over, cap_s=cap,
                predicted_usage_s=pred, qpy=qp, qpy_sha256=H.sha256_file(qp))
    H.dump_json(plan, os.path.join(P["probe"], f"{job}_plan.json"))
    return plan, out


def load_built(ws, job):
    from qiskit import qpy
    P = H.ws_paths(ws)
    plan = H.load_json(os.path.join(P["probe"], f"{job}_plan.json"))
    if H.sha256_file(plan["qpy"]) != plan["qpy_sha256"]:
        raise SystemExit("REFUSED: probe qpy changed after build")
    with open(plan["qpy"], "rb") as fh:
        circs = qpy.load(fh)
    return plan, circs


# ============================================================================================ analysis
def _cells(pr):
    rows = H.pub_rows(pr)
    return (rows["ca"] << 4) | rows["cb"], rows


def analyse(cfg, campaign, job, plan, result, record):
    """Pass/fail of one probe job.  `result`: PrimitiveResult (or list of SamplerPubResult) in submission order."""
    import numpy as np
    EX = H.load_pinned(cfg, campaign, "export_shots")
    AN = H.load_pinned(cfg, campaign, "analyst")
    og = campaign["order_guard"]
    pubs = [(p["id"], p["shots"]) for p in plan["pubs"]]
    rs = list(result) if result is not None else []
    F = {}
    F["F1_complete"] = dict(ok=result is not None and len(rs) == len(pubs), n_results=len(rs), n_expected=len(pubs))
    shapes, meta, per = [], [], {}
    for (cid, shots), pr in zip(pubs, rs):
        d = pr.data
        has = hasattr(d, "ca") and hasattr(d, "cb")
        okshape = bool(has and d.ca.num_bits == 4 and d.cb.num_bits == 4 and d.ca.num_shots == shots
                       and d.cb.num_shots == shots and tuple(d.ca.shape) == ())
        shapes.append(okshape)
        md = getattr(pr, "metadata", None) or {}
        cm = md.get("circuit_metadata") if isinstance(md, dict) else None
        meta.append(isinstance(cm, dict) and cm.get("id") == cid)
        if has:
            per[cid] = _cells(pr)
    F["F2_registers_and_shots"] = dict(ok=bool(rs) and all(shapes), per_pub=shapes)
    F["F3_metadata_echo"] = dict(ok=bool(rs) and all(meta), per_pub=meta)
    try:
        tmp = os.path.join(H.ws_paths(record["ws"])["probe"], f"{job}_export_test.json")
        EX.export_shots(rs, [c for c, _ in pubs], tmp, job, campaign_path=None, require_metadata_id=True)
        F["F4_pinned_export"] = dict(ok=True, file_sha256=H.sha256_file(tmp))
    except Exception as exc:
        F["F4_pinned_export"] = dict(ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
    # ---- ALIGN: rows of ca and cb belong to the same shot; order outcome-independent
    if "PRB_ALIGN" in per:
        x, rows = per["PRB_ALIGN"]
        u, v = rows["ca"], rows["cb"]
        eq = float(np.mean(u == v))
        bit_agree = [float(np.mean(((u >> i) & 1) == ((v >> i) & 1))) for i in range(4)]
        g = AN.order_guard(x, float(og["z"]), float(og["frac"]))
        F["F5_row_alignment"] = dict(ok=eq >= 0.5, frac_u_equals_v=eq, per_bit_agreement=bit_agree,
                                     misaligned_expectation=1 / 16)
        F["F6_order_guard_ALIGN"] = dict(ok=not g["flag"], guard=g)
    # ---- PAT / PATC: bit convention + MCM readout of the control
    pats = {"PRB_PAT": H.PROBE_PAT, "PRB_PATC": H.PROBE_PATC}
    conv, mcm = {}, {}
    for cid, bits in pats.items():
        if cid not in per:
            continue
        x, _ = per[cid]
        cc = AN.cal_check(x, [int(b) for b in bits])
        g = AN.order_guard(x, float(og["z"]), float(og["frac"]))
        exp = H.pattern_cell(bits)
        modal = cc["modal_cell"]
        diag = None
        if modal != exp:
            mu, mv = modal >> 4, modal & 15
            rev = lambda n: int(f"{n:04b}"[::-1], 2)  # noqa: E731
            cand = {"registers_swapped": 16 * (exp & 15) + (exp >> 4),
                    "bit_order_reversed": 16 * rev(exp >> 4) + rev(exp & 15),
                    "swapped_and_reversed": 16 * rev(exp & 15) + rev(exp >> 4)}
            diag = [k for k, c in cand.items() if c == modal] or [f"unexplained modal cell u={mu} v={mv}"]
        conv[cid] = dict(ok=modal == exp, expected_cell=exp, modal_cell=modal, frac_expected=cc["frac_expected"],
                         diagnosis=diag, order_guard_flag=g["flag"])
        mcm[cid] = dict(first_cycle=cc["first_cycle"], pooled=cc["pooled_cycles_1_7"])
    if conv:
        F["F7_bit_convention"] = dict(ok=all(c["ok"] for c in conv.values()), per_pub=conv)
        F["F6b_order_guard_PAT"] = dict(ok=not any(c["order_guard_flag"] for c in conv.values()))
        worst = max(max(m["first_cycle"]["e_hat"], m["pooled"]["prepared_0"]["e_hat"], m["pooled"]["prepared_1"]["e_hat"])
                    for m in mcm.values())
        F["F8_mcm_readout_control"] = dict(ok=worst <= cfg["layout"]["readout_error_max_control"], worst_e_hat=worst,
                                           inside_simulated_region=worst <= cfg["layout"]["sim_region"]["readout_error_max"],
                                           per_pub=mcm, severity="warn")
    # ---- MEMORY (P1b): acquisition order fingerprint
    if "PRB_MEMORY" in per:
        _, rows = per["PRB_MEMORY"]
        b = (rows["ca"] & 1).astype(int)
        pi1 = float(b.mean())
        p11 = float(np.mean((b[1:] == 1) & (b[:-1] == 1))) if len(b) > 1 else 0.0
        if pi1 < 0.05:
            F["F13_acquisition_order"] = dict(ok=None, verdict="INCONCLUSIVE (no shot-to-shot memory seen: "
                                              "init_qubits=False not honoured or fast decay)", pi1=pi1, p11=p11)
        else:
            F["F13_acquisition_order"] = dict(ok=p11 < pi1 * pi1 / 3, pi1=pi1, p11_observed=p11,
                                              p11_if_shuffled=pi1 * pi1,
                                              verdict="rows in acquisition order" if p11 < pi1 * pi1 / 3 else
                                              "rows NOT in acquisition order (outcome-independent order still possible)")
    # ---- usage / spans / cap
    usage = record.get("metrics", {}).get("quantum_seconds")
    pred = plan["predicted_usage_s"]
    shots_total = sum(s for _, s in pubs)
    F["F9_usage"] = dict(ok=None if usage is None else usage <= pred["pess_per_pub"] * 1.0 + 1.0,
                         reported_quantum_seconds=usage, predicted=pred,
                         scale_vs_pess_per_pub=None if usage is None else usage / pred["pess_per_pub"],
                         per_shot_upper_bound_ms=None if usage is None else 1000.0 * usage / shots_total,
                         granularity_integer=None if usage is None else float(usage).is_integer(), severity="warn")
    F["F10_execution_spans"] = record.get("spans", dict(available=False))
    F["F11_cap_accepted"] = dict(ok=record.get("submitted", False) and not record.get("submit_error"),
                                 cap_s=plan["cap_s"], submit_error=record.get("submit_error"))
    if job == "P2":
        st = str(record.get("metrics", {}).get("status", ""))
        cut = any(k in st.upper() for k in ("CANCEL", "ERROR"))
        F["F12_cap_enforced"] = dict(ok=None if usage is None else (cut and usage <= plan["cap_s"] + 1.0),
                                     status=st, usage=usage, cap_s=plan["cap_s"],
                                     error_message=record.get("metrics", {}).get("error_message"))
    must = ["F1_complete", "F2_registers_and_shots", "F3_metadata_echo", "F4_pinned_export"]
    if job == "P1":
        must += ["F5_row_alignment", "F6_order_guard_ALIGN", "F7_bit_convention", "F6b_order_guard_PAT"]
    if job == "P2":
        must = ["F12_cap_enforced"]
    if job == "P1b":
        must = ["F1_complete", "F2_registers_and_shots", "F13_acquisition_order"]
    verdict = "PASS" if all(F.get(k, {}).get("ok") is True for k in must) else (
        "INCONCLUSIVE" if any(F.get(k, {}).get("ok") is None for k in must) and
        not any(F.get(k, {}).get("ok") is False for k in must) else "FAIL")
    return dict(job=job, verdict=verdict, must_pass=must, checks=F)


# ============================================================================================ commands
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["build", "submit", "fetch", "offline"])
    ap.add_argument("--job", required=True, choices=list(H.PROBE_JOBS))
    ap.add_argument("--backend", default=None)
    ap.add_argument("--qubit", type=int, default=None, help="control qubit (default: layout_choice.json)")
    ap.add_argument("--confirm", default=None, help="must equal the job name to submit")
    ap.add_argument("--remaining-s", type=float, default=None, help="remaining Open Plan usage read on the dashboard")
    ap.add_argument("--timeout-s", type=float, default=None)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    rec_path = os.path.join(P["probe"], f"{a.job}_record.json")

    def qubit_default():
        if a.qubit is not None:
            return a.qubit
        lc = os.path.join(P["operator"], "layout_choice.json")
        if not os.path.exists(lc):
            raise SystemExit("no --qubit and no layout_choice.json (run s4a_layout.py first)")
        return int(H.load_json(lc)["choice"]["control_physical"])

    if a.cmd == "offline":
        backend = H.fake_heavy_hex_backend()
        q = a.qubit if a.qubit is not None else 38
        plan, circs = build(cfg, ws, a.job, backend, q)
        pubs, over, cap = plan_for(cfg, a.job)
        sampler, opts = H.make_sampler(backend, cfg, cap, over, offline=True)
        res = sampler.run([(circs[c], None, s) for c, s in pubs]).result()
        with open(os.path.join(P["probe"], f"{a.job}_result_offline.pkl"), "wb") as fh:
            pickle.dump(res, fh)
        record = dict(ws=ws, job=a.job, offline=True, submitted=True, options=opts, metrics={}, spans=H.execution_spans(res))
        rep = analyse(cfg, campaign, a.job, plan, res, record)
        H.dump_json(dict(record=record, report=rep), os.path.join(P["probe"], f"{a.job}_report_offline.json"))
        H.say(f"OFFLINE probe {a.job}: {rep['verdict']}  " + ", ".join(f"{k}={v.get('ok')}" for k, v in rep["checks"].items()
                                                                       if isinstance(v, dict) and "ok" in v))
        return 0
    if a.cmd == "build":
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend)
        plan, _ = build(cfg, ws, a.job, backend, qubit_default())
        H.say(f"probe {a.job} built on {a.backend} qubit {plan['qubit']}: {plan['pubs']} cap {plan['cap_s']} s; "
              f"predicted usage {plan['predicted_usage_s']}")
        return 0
    if a.cmd == "submit":
        if a.confirm != a.job:
            raise SystemExit(f"REFUSED: add --confirm {a.job} to submit (this spends QPU time)")
        plan, circs = load_built(ws, a.job)
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend or plan["backend"])
        if backend.name != plan["backend"]:
            raise SystemExit("REFUSED: backend differs from the build")
        rem, raw = H.remaining_usage(svc)
        if rem is None:
            rem = a.remaining_s
        # campaign reserve + the most this probe can cost (its cap, or its pessimistic model cost if the cap
        # turned out not to be enforced: P2 tests exactly that)
        need = H.load_pinned(cfg, campaign, "budget").hard_cap_table(campaign)["worst_sum_caps_s"] + \
            float(campaign["constants"].get("caps_safety_s", 10.0)) + \
            max(plan["cap_s"], plan["predicted_usage_s"]["pess_per_pub"])
        if rem is None:
            raise SystemExit("REFUSED: remaining usage unknown; read it on the IBM dashboard and pass --remaining-s")
        if rem < need:
            raise SystemExit(f"REFUSED: remaining usage {rem} s < campaign reserve + probe cap = {need} s")
        pubs, over, cap = plan_for(cfg, a.job)
        try:
            sampler, opts = H.make_sampler(backend, cfg, cap, over, tags=["r6-probe", a.job])
            job = sampler.run([(c, None, s) for c, (cid, s) in zip(circs, pubs)])
        except Exception as exc:                 # e.g. max_execution_time below the service minimum (P2)
            rec = dict(ws=ws, job=a.job, backend=backend.name, submitted=False, submit_time_utc=H.now_utc(),
                       submit_error=f"{type(exc).__name__}: {exc}"[:600], cap_s=cap, remaining_before_s=rem)
            H.dump_json(rec, rec_path)
            H.say(f"probe {a.job} NOT submitted: {rec['submit_error']}  (record {rec_path}; no usage expected)")
            return 1
        rec = dict(ws=ws, job=a.job, job_id=job.job_id(), backend=backend.name, submitted=True, submit_time_utc=H.now_utc(),
                   options=opts, remaining_before_s=rem, usage_raw=raw)
        H.dump_json(rec, rec_path)
        H.say(f"probe {a.job} submitted: job id {rec['job_id']} (record {rec_path})")
        return 0
    if a.cmd == "fetch":
        rec = H.load_json(rec_path)
        plan, _ = load_built(ws, a.job)
        svc = H.runtime_service(cfg)
        job = svc.job(rec["job_id"])
        res = None
        try:
            res = job.result(timeout=a.timeout_s) if a.timeout_s else job.result()
        except Exception as exc:
            rec["result_error"] = f"{type(exc).__name__}: {exc}"[:400]
        rec["metrics"] = H.runtime_metrics(job)
        rec["fetch_time_utc"] = H.now_utc()
        if res is not None:
            rec["spans"] = H.execution_spans(res)
            try:
                from qiskit_ibm_runtime import RuntimeEncoder
                import json
                raw_path = os.path.join(P["probe"], f"{a.job}_raw.json")
                with open(raw_path, "w") as fh:
                    json.dump(res, fh, cls=RuntimeEncoder)
                rec["raw_sha256"] = H.sha256_file(raw_path)
            except Exception as exc:
                rec["raw_save_error"] = f"{type(exc).__name__}: {exc}"[:300]
        rep = analyse(cfg, campaign, a.job, plan, res, rec)
        H.dump_json(rec, rec_path)
        sha = H.dump_json(dict(record=rec, report=rep), os.path.join(P["probe"], f"{a.job}_report.json"))
        H.say(f"PROBE {a.job}: {rep['verdict']}  (report sha256 {sha})")
        for k, v in rep["checks"].items():
            if isinstance(v, dict) and "ok" in v:
                H.say(f"  {k}: {v['ok']}")
        return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
