"""s3_probe.py -- guide step 3: PROBE jobs (registered in v4.2 variant S: P1 mandatory, P1b / P2 optional, all inside
the 480 s budget; caps, shots and circuits from the registration).  Single-qubit probe circuits, no key, no campaign
circuit.  A probe can only lead to "do not start" (DO_NOT_START ends the attempt); it never raises a cap.

Usage:
  $PY -I s3_probe.py --ws $WS declare --set P1[,P1b][,P2]        # BEFORE the first probe; publish the declaration
  $PY -I s3_probe.py --ws $WS build   --job P1 --backend $BK [--qubit H]
  $PY -I s3_probe.py --ws $WS submit  --job P1 --backend $BK --confirm P1 --public-run-files HEX [--remaining-s R]
  $PY -I s3_probe.py --ws $WS fetch   --job P1                   # PENDING -> exit 3: wait and fetch again
  $PY -I s3_probe.py --ws $WS usage   --job P1                   # re-read the usage only (bounded)
  $PY -I s3_probe.py --ws $WS reconcile --job P1 [--dashboard-shows-none] [--cancel-duplicates]
  $PY -I s3_probe.py --ws $WS skip    --job P2                   # optional probe without an IBM job: 0 s, recorded
  $PY -I s3_probe.py --ws $WS offline --job P1                   # rehearsal: fake backend + qiskit-aer, no IBM

Registered decisions (operator_chain.probe_rules): F1-F7 must pass; F8 exact-law count thresholds on PRB_PAT + PRB_PATC
(first_1, first_0, pooled_0, pooled_1, fresh_0, fresh_1): above control-filter counts -> other placement advised,
above simulated-region counts -> DO_NOT_START (H-D8 item 1); F9 usage NOT reported -> do not start (the pre-job would end
P5_USAGE_NOT_REPORTED), reported usage / pessimistic prediction > budget_v44.f9_ratio_max -> do not start; F11 P1
refused for its cap -> do not start, P1b / P2 refused -> skipped (0 s); F12 P2 not cut or usage > cap + p2 tolerance ->
do not start (rule U2); budget rules U1, U2, H, W before and after every probe (protocol44/budget_v44.py).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

PAT = "10000111"
PATC = "01111000"
F8_STAT_KEYS = ("first_1", "first_0", "pooled_0", "pooled_1", "fresh_0", "fresh_1")
# w14 PART integrate fix F3 / w15 H-D8 item 1: the probe verdict constants are READ FROM THE REGISTRATION
# (operator_chain.probe_rules.thresholds / expected_patterns) when it carries them; the values below are used only for a
# registration without that block (v4.1 shape) and equal the v4.4 exact-law calibrated values (1,024 shots per PUB; integrate/tools/f8_calibrate_v44.py).
PROBE_DEFAULTS = {
    "F5_min_frac_u_equals_v": 0.5,
    "F13_min_pi1": 0.05,
    "F13_max_p11_over_pi1_squared": 1.0 / 3.0,
    "F8_expected_shots": {"PRB_PAT": 1024, "PRB_PATC": 1024},
    "F8_do_not_start_counts": {"first_1": 73, "first_0": 73, "pooled_0": 798, "pooled_1": 826, "fresh_0": 413, "fresh_1": 446},
    "F8_other_placement_counts": {"first_1": 49, "first_0": 48, "pooled_0": 518, "pooled_1": 550, "fresh_0": 274, "fresh_1": 311},
    "expected_patterns": {"PRB_PAT": PAT, "PRB_PATC": PATC},
}


def _valid_int_dict(obj, keys, label, positive=False):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise SystemExit(f"REFUSED: registration {label} must have exact keys {sorted(keys)}")
    out = {}
    for k in keys:
        v = obj.get(k)
        if not H.valid_number(v) or int(v) != v or (positive and v <= 0):
            raise SystemExit(f"REFUSED: registration {label}.{k} is not a valid {'positive ' if positive else ''}integer")
        out[k] = int(v)
    return out


def probe_constants(campaign):
    pr = ((campaign.get("operator_chain") or {}).get("probe_rules") or {})
    th = pr.get("thresholds")
    if th is None:
        return dict(PROBE_DEFAULTS, source="chain defaults (registration has no probe_rules.thresholds)")
    out = {}
    for k in ("F5_min_frac_u_equals_v", "F13_min_pi1", "F13_max_p11_over_pi1_squared"):
        v = th.get(k)
        if not H.valid_number(v):
            raise SystemExit(f"REFUSED: registration operator_chain.probe_rules.thresholds.{k} is not a valid number")
        out[k] = float(v)
    out["F8_expected_shots"] = _valid_int_dict(
        th.get("F8_expected_shots"), ("PRB_PAT", "PRB_PATC"),
        "operator_chain.probe_rules.thresholds.F8_expected_shots", positive=True)
    out["F8_do_not_start_counts"] = _valid_int_dict(
        th.get("F8_do_not_start_counts"), F8_STAT_KEYS,
        "operator_chain.probe_rules.thresholds.F8_do_not_start_counts")
    out["F8_other_placement_counts"] = _valid_int_dict(
        th.get("F8_other_placement_counts"), F8_STAT_KEYS,
        "operator_chain.probe_rules.thresholds.F8_other_placement_counts")
    for k in F8_STAT_KEYS:
        if out["F8_other_placement_counts"][k] > out["F8_do_not_start_counts"][k]:
            raise SystemExit(f"REFUSED: registration F8_other_placement_counts.{k} > F8_do_not_start_counts.{k}")
    pats = pr.get("expected_patterns")
    if not isinstance(pats, dict) or set(pats) != {"PRB_PAT", "PRB_PATC"} or \
            not all(isinstance(v, str) and len(v) == 8 and set(v) <= {"0", "1"} for v in pats.values()) or \
            {pats["PRB_PAT"][0], pats["PRB_PATC"][0]} != {"0", "1"}:
        raise SystemExit("REFUSED: registration operator_chain.probe_rules.expected_patterns is malformed")
    out["expected_patterns"] = dict(pats)
    out["source"] = "registration operator_chain.probe_rules"
    return out


def f8_counts(per, expected_patterns):
    """Exact integer F8 error counts and denominators across PRB_PAT + PRB_PATC (H-D8 item 1):
      first_1 / first_0 : cycle-0 errors (direct e10 / e01, zero carry-over)
      pooled_0 / pooled_1 : cycles 1..7 errors summed across both circuits (matches analyst.cal_check)
      fresh_0 / fresh_1 : cycles 1..7 carry-stripped errors (err_i = 1 and err_{i-1} = 0)
    """
    import numpy as np
    counts = {k: 0 for k in F8_STAT_KEYS}
    samples = {k: 0 for k in F8_STAT_KEYS}
    for cid in ("PRB_PAT", "PRB_PATC"):
        bits = expected_patterns[cid]
        x = np.asarray(per[cid][0], dtype=np.int64)
        n = int(len(x))
        p = np.array([int(b) for b in bits], dtype=np.int64)
        u, v = x >> 4, x & 15
        rec = np.stack([(u >> i) & 1 for i in range(4)] + [(v >> i) & 1 for i in range(4)], axis=1) if n else np.zeros((0, 8), dtype=np.int64)
        err = rec != p[None, :]
        fresh = err.copy()
        if n:
            fresh[:, 1:] &= ~err[:, :-1]
        fk = f"first_{int(p[0])}"
        counts[fk] += int(err[:, 0].sum()) if n else 0
        samples[fk] += n
        for b in (0, 1):
            cols = [i for i in range(1, 8) if int(p[i]) == b]
            counts[f"pooled_{b}"] += int(err[:, cols].sum()) if (n and cols) else 0
            counts[f"fresh_{b}"] += int(fresh[:, cols].sum()) if (n and cols) else 0
            samples[f"pooled_{b}"] += n * len(cols)
            samples[f"fresh_{b}"] += n * len(cols)
    return counts, samples


def decl_path(ws):
    return os.path.join(H.ws_paths(ws)["publish"], "probe_declaration.json")


def plan_for(campaign, R, job):
    st = H.settings(campaign)
    pubs = [(c, int(s)) for c, s in st["probe_jobs"][job]]
    over = st.get("probe_sampler_overrides", {}).get(job, {})
    cap = R["jobs"][job]["cap_s"] if job in R["jobs"] else int(st["probe_caps_v41"][job])
    return pubs, over, cap


def build(cfg, campaign, R, ws, job, backend, qubit):
    from qiskit import qpy, transpile
    circs = H.probe_circuits_files(cfg, campaign)
    pubs, over, cap = plan_for(campaign, R, job)
    tr = H.settings(campaign)["transpile"]
    out = {}
    for cid, _s in pubs:
        t = transpile(circs[cid], backend=backend, initial_layout=[qubit], optimization_level=tr["default_level"],
                      seed_transpiler=tr["seed_transpiler"])
        t.metadata = {"id": cid}
        out[cid] = t
    P = H.ws_paths(ws)
    qp = os.path.join(P["probe"], f"{job}.qpy")
    with open(qp, "wb") as fh:
        qpy.dump([out[c] for c, _ in pubs], fh)
    pred = probe_prediction(campaign, R, job, [s for _, s in pubs])
    plan = dict(step="s3_probe_build", job=job, time_utc=H.now_utc(), backend=getattr(backend, "name", None),
                qubit=qubit, pubs=[dict(id=c, shots=s) for c, s in pubs], sampler_overrides=over, cap_s=cap,
                predicted_usage_s=pred, qpy=qp, qpy_sha256=H.sha256_file(qp))
    H.dump_json(plan, os.path.join(P["probe"], f"{job}_plan.json"))
    return plan, out


def probe_prediction(campaign, R, job, shots):
    j = R["jobs"].get(job) or {}
    if isinstance(j.get("r5_cost_s"), dict):
        return dict(j["r5_cost_s"])
    m = campaign["budget"]["models"]
    n = len(shots)
    tot = sum(shots)
    return dict(base_per_job=m["base"]["overhead_s"] + tot * (m["base"]["rep_delay_s"] + 20e-6),
                base_per_pub=n * m["base"]["overhead_s"] + tot * (m["base"]["rep_delay_s"] + 20e-6),
                pess_per_job=m["pess"]["overhead_s"] + tot * (m["pess"]["rep_delay_s"] + 30e-6),
                pess_per_pub=n * m["pess"]["overhead_s"] + tot * (m["pess"]["rep_delay_s"] + 30e-6))


def load_built(ws, job):
    from qiskit import qpy
    plan = H.load_json(os.path.join(H.ws_paths(ws)["probe"], f"{job}_plan.json"))
    if H.sha256_file(plan["qpy"]) != plan["qpy_sha256"]:
        raise SystemExit("REFUSED: probe qpy changed after build")
    with open(plan["qpy"], "rb") as fh:
        return plan, qpy.load(fh)


# ============================================================================================ analysis
def analyse(cfg, campaign, BV, R, job, plan, result, record, ws):
    import numpy as np
    EX = H.load_module(cfg, campaign, "export_shots")
    AN = H.load_module(cfg, campaign, "analyst")
    GD = H.load_module(cfg, campaign, "guards")
    st = H.settings(campaign)
    og = campaign["order_guard"]
    K = probe_constants(campaign)
    pubs = [(p["id"], p["shots"]) for p in plan["pubs"]]
    rs = list(result) if result is not None else []
    F = {}
    F["F1_complete"] = dict(ok=result is not None and len(rs) == len(pubs), n_results=len(rs), n_expected=len(pubs))
    shapes, meta, per = [], [], {}
    for (cid, shots), pr in zip(pubs, rs):
        d = pr.data
        has = hasattr(d, "ca") and hasattr(d, "cb")
        shapes.append(bool(has and d.ca.num_bits == 4 and d.cb.num_bits == 4 and d.ca.num_shots == shots
                           and d.cb.num_shots == shots and tuple(d.ca.shape) == ()))
        md = getattr(pr, "metadata", None) or {}
        cm = md.get("circuit_metadata") if isinstance(md, dict) else None
        meta.append(isinstance(cm, dict) and cm.get("id") == cid)
        if has:
            rows = H.pub_rows(pr)
            per[cid] = ((rows["ca"] << 4) | rows["cb"], rows)
    F["F2_registers_and_shots"] = dict(ok=bool(rs) and all(shapes), per_pub=shapes)
    F["F3_metadata_echo"] = dict(ok=bool(rs) and all(meta), per_pub=meta)
    try:
        tmp = os.path.join(H.ws_paths(ws)["probe"], f"{job}_export_test.json")
        if os.path.exists(tmp):
            os.remove(tmp)
        EX.export_shots(rs, [c for c, _ in pubs], tmp, job, campaign_path=None, require_metadata_id=True)
        F["F4_pinned_export"] = dict(ok=True, file_sha256=H.sha256_file(tmp))
    except Exception as exc:
        F["F4_pinned_export"] = dict(ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
    if "PRB_ALIGN" in per and job != "P2":
        x, rows = per["PRB_ALIGN"]
        u, v = rows["ca"], rows["cb"]
        eq = float(np.mean(u == v))
        g = GD.order_guard(x, float(og["z"]), float(og["frac"]))
        F["F5_row_alignment"] = dict(ok=eq >= K["F5_min_frac_u_equals_v"], frac_u_equals_v=eq,
                                     threshold=K["F5_min_frac_u_equals_v"], misaligned_expectation=1 / 16)
        F["F6_order_guard_ALIGN"] = dict(ok=not g["flag"], guard=g)
    conv, mcm = {}, {}
    for cid, bits in (("PRB_PAT", K["expected_patterns"]["PRB_PAT"]), ("PRB_PATC", K["expected_patterns"]["PRB_PATC"])):
        if cid not in per:
            continue
        x, _ = per[cid]
        cc = AN.cal_check(x, [int(b) for b in bits])
        g = GD.order_guard(x, float(og["z"]), float(og["frac"]))
        exp = H.pattern_cell(bits)
        modal = cc["modal_cell"]
        diag = None
        if modal != exp:
            rev = lambda n: int(f"{n:04b}"[::-1], 2)  # noqa: E731
            cand = {"registers_swapped": 16 * (exp & 15) + (exp >> 4),
                    "bit_order_reversed": 16 * rev(exp >> 4) + rev(exp & 15),
                    "swapped_and_reversed": 16 * rev(exp & 15) + rev(exp >> 4)}
            diag = [k for k, c in cand.items() if c == modal] or [f"unexplained modal cell {modal}"]
        conv[cid] = dict(ok=modal == exp, expected_cell=exp, modal_cell=modal, frac_expected=cc["frac_expected"],
                         diagnosis=diag, order_guard_flag=g["flag"])
        mcm[cid] = dict(first_cycle=cc["first_cycle"], pooled=cc["pooled_cycles_1_7"])
    if conv:
        F["F7_bit_convention"] = dict(ok=all(c["ok"] for c in conv.values()), per_pub=conv)
        F["F6b_order_guard_PAT"] = dict(ok=not any(c["order_guard_flag"] for c in conv.values()))
        both = "PRB_PAT" in per and "PRB_PATC" in per
        exp_sh = K["F8_expected_shots"]
        obs_sh = {c: int(len(per[c][0])) for c in ("PRB_PAT", "PRB_PATC") if c in per}
        shots_ok = both and all(obs_sh.get(c) == exp_sh[c] for c in ("PRB_PAT", "PRB_PATC"))
        if not shots_ok:
            F["F8_mcm_readout_control"] = dict(
                ok=False, inside_simulated_region=False, other_placement_advised=True,
                shots_ok=False, expected_shots=dict(exp_sh), observed_shots=obs_sh,
                reason="MISSING_OR_WRONG_SHOTS", per_pub=mcm)
        else:
            counts, samples = f8_counts(per, K["expected_patterns"])
            # Cross-check pooled / first counts against pinned analyst.cal_check
            cc_check = (
                counts[f"first_{mcm['PRB_PAT']['first_cycle']['prepared']}"] == mcm["PRB_PAT"]["first_cycle"]["errors"]
                and counts[f"first_{mcm['PRB_PATC']['first_cycle']['prepared']}"] == mcm["PRB_PATC"]["first_cycle"]["errors"]
                and counts["pooled_0"] == mcm["PRB_PAT"]["pooled"]["prepared_0"]["errors"] + mcm["PRB_PATC"]["pooled"]["prepared_0"]["errors"]
                and counts["pooled_1"] == mcm["PRB_PAT"]["pooled"]["prepared_1"]["errors"] + mcm["PRB_PATC"]["pooled"]["prepared_1"]["errors"]
            )
            rates = {k: counts[k] / max(1, samples[k]) for k in F8_STAT_KEYS}
            thr_dns = K["F8_do_not_start_counts"]
            thr_adv = K["F8_other_placement_counts"]
            ex_dns = [k for k in F8_STAT_KEYS if counts[k] > thr_dns[k]]
            ex_adv = [k for k in F8_STAT_KEYS if counts[k] > thr_adv[k]]
            inside_sim = cc_check and not ex_dns
            F["F8_mcm_readout_control"] = dict(
                ok=inside_sim, inside_simulated_region=inside_sim,
                other_placement_advised=(not cc_check) or bool(ex_adv),
                shots_ok=True, cal_check_consistent=cc_check,
                expected_shots=dict(exp_sh), observed_shots=obs_sh,
                counts=counts, samples=samples, rates=rates,
                do_not_start_counts=dict(thr_dns), other_placement_counts=dict(thr_adv),
                exceeded_do_not_start=ex_dns, exceeded_other_placement=ex_adv,
                worst_first_cycle_e_hat=max(rates["first_0"], rates["first_1"]),
                worst_pooled_e_hat=max(rates["pooled_0"], rates["pooled_1"]),
                worst_fresh_e_hat=max(rates["fresh_0"], rates["fresh_1"]),
                per_pub=mcm)
    if "PRB_MEMORY" in per:
        _, rows = per["PRB_MEMORY"]
        b = (rows["ca"] & 1).astype(int)
        pi1 = float(b.mean())
        p11 = float(np.mean((b[1:] == 1) & (b[:-1] == 1))) if len(b) > 1 else 0.0
        if pi1 < K["F13_min_pi1"]:
            F["F13_acquisition_order"] = dict(ok=None, verdict="INCONCLUSIVE (no shot-to-shot memory seen)",
                                              pi1=pi1, p11=p11)
        else:
            F["F13_acquisition_order"] = dict(ok=p11 < pi1 * pi1 * K["F13_max_p11_over_pi1_squared"], pi1=pi1,
                                              p11_observed=p11, p11_if_shuffled=pi1 * pi1)
    usage = record.get("usage_s")
    pred = plan["predicted_usage_s"]
    fr = BV.f9_ratio_max(campaign, R)
    ratio = None if usage is None else usage / pred["pess_per_pub"]
    F["F9_usage"] = dict(ok=(usage is not None and ratio <= fr["max_ratio"]) if job == "P1" else True,
                         usage_s=usage, usage_status=record.get("usage_status"), raw_keys=record.get("usage_keys"),
                         predicted=pred, ratio_vs_pess_per_pub=ratio, ratio_max=fr["max_ratio"],
                         ratio_binding_job=fr["binding_job"],
                         rule="P1: usage must be reported (else the pre-job ends P5_USAGE_NOT_REPORTED) and the ratio "
                              "must not exceed the registered maximum")
    F["F10_execution_spans"] = record.get("spans", dict(available=False))
    F["F11_cap_accepted"] = dict(ok=bool(record.get("submitted")), cap_s=plan["cap_s"])
    if job == "P2":
        cut = record.get("fetch_state") == "CUT_BY_CAP"
        F["F12_cap_enforced"] = dict(ok=BV.after(R, "P2", plan["cap_s"], usage, cut=cut) == "continue"
                                     if "P2" in R["jobs"] else (usage is not None and cut and usage <= plan["cap_s"] + 1),
                                     cut=cut, usage_s=usage, cap_s=plan["cap_s"])
    must = {"P1": ["F1_complete", "F2_registers_and_shots", "F3_metadata_echo", "F4_pinned_export", "F5_row_alignment",
                   "F6_order_guard_ALIGN", "F7_bit_convention", "F6b_order_guard_PAT", "F8_mcm_readout_control",
                   "F9_usage", "F11_cap_accepted"],
            "P1b": ["F1_complete", "F2_registers_and_shots", "F11_cap_accepted"],
            "P2": ["F12_cap_enforced"]}[job]
    if record.get("offline"):
        must = [m for m in must if m not in ("F9_usage", "F11_cap_accepted")]
    verdict = "PASS" if all(F.get(k, {}).get("ok") is True for k in must) else "DO_NOT_START"
    return dict(job=job, verdict=verdict, must_pass=must, failed=[k for k in must if F.get(k, {}).get("ok") is not True],
                checks=F, constants_source=K["source"])


# ============================================================================================ commands
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["declare", "build", "submit", "fetch", "usage", "reconcile", "skip", "offline"])
    ap.add_argument("--job", default=None, choices=["P1", "P1b", "P2"])
    ap.add_argument("--set", default=None)
    ap.add_argument("--backend", default=None)
    ap.add_argument("--qubit", type=int, default=None)
    ap.add_argument("--confirm", default=None)
    ap.add_argument("--remaining-s", type=float, default=None, help="remaining allowance read on the IBM dashboard")
    ap.add_argument("--public-run-files", default=None)
    ap.add_argument("--dashboard-shows-none", action="store_true")
    ap.add_argument("--cancel-duplicates", action="store_true")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    P = H.ws_paths(ws)
    if a.cmd == "declare":
        if os.path.exists(decl_path(ws)):
            raise SystemExit("REFUSED: the probe set is already declared (declare once, before the first probe)")
        if H.ledger(ws)["entries"]:
            raise SystemExit("REFUSED: a QPU job of this attempt exists; declare before the first probe")
        opt = [x for x in (a.set or "P1").split(",") if x and x != "P1"]
        the_plan = BV.plan(R, opt)
        out = dict(step="probe_declaration", time_utc=H.now_utc(), campaign_sha256=cfg["campaign_sha256"],
                   attempt_id=cfg["attempt_id"], declared_optional=opt, plan=[j["name"] for j in the_plan],
                   caps={j["name"]: j["cap_s"] for j in the_plan},
                   min_remaining_before_s=BV.min_remaining_table(R, the_plan))
        sha = H.dump_json(out, decl_path(ws))
        H.event(ws, "probe_declaration", plan=out["plan"])
        H.say(f"declared plan {out['plan']}; minimum remaining allowance before each job: {out['min_remaining_before_s']}")
        H.say(f"PUBLISH NOW: publish/probe_declaration.json (sha256 {sha}) before the first probe")
        return 0
    if not a.job:
        raise SystemExit("--job is required")
    rec_path = H.record_path(ws, a.job)

    def qubit_default():
        if a.qubit is not None:
            return a.qubit
        lc = os.path.join(P["operator"], "layout_choice.json")
        if not os.path.exists(lc):
            raise SystemExit("no --qubit and no layout_choice.json (run s4a_layout.py first)")
        return int(H.load_json(lc)["choice"]["control_physical"])

    if a.cmd == "offline":
        backend = H.fake_heavy_hex_backend()
        plan, circs = build(cfg, campaign, R, ws, a.job, backend, a.qubit if a.qubit is not None else 38)
        pubs, over, cap = plan_for(campaign, R, a.job)
        sampler, opts = H.make_sampler(backend, campaign, cap, over, offline=True)
        res = sampler.run([(circs[cid], None, s) for cid, s in pubs]).result()
        with open(os.path.join(P["probe"], f"{a.job}_result_offline.pkl"), "wb") as fh:
            pickle.dump(res, fh)
        record = dict(job=a.job, offline=True, submitted=True, options=opts, usage_s=None)
        rep = analyse(cfg, campaign, BV, R, a.job, plan, res, record, ws)
        H.dump_json(dict(record=record, report=rep), os.path.join(P["probe"], f"{a.job}_report_offline.json"))
        H.say(f"OFFLINE probe {a.job}: {rep['verdict']} failed={rep['failed']}")
        return 0 if rep["verdict"] == "PASS" else 1
    if a.cmd == "build":
        H.runtime_check(cfg, campaign, submitting=False)
        backend = H.runtime_service(cfg).backend(a.backend)
        plan, _ = build(cfg, campaign, R, ws, a.job, backend, qubit_default())
        H.say(f"probe {a.job} built on {a.backend} qubit {plan['qubit']}: {plan['pubs']} cap {plan['cap_s']} s")
        return 0
    if a.cmd == "skip":
        # an OPTIONAL declared probe that has no IBM job (never submitted, or reconciled VOID after a refusal) is
        # skipped: it counts 0 s and frees its reserve (registered rule F11 for P1b / P2)
        decl = H.load_json(decl_path(ws))
        if a.job == "P1" or a.job not in decl["plan"]:
            raise SystemExit("REFUSED: only a declared OPTIONAL probe (P1b, P2) can be skipped; P1 is mandatory")
        ip = H.intent_path(ws, a.job)
        if os.path.exists(rec_path) or (os.path.exists(ip) and H.load_json(ip).get("state") != "void"):
            raise SystemExit("REFUSED: this probe has (or may have) an IBM job: fetch it or reconcile first")
        H.ledger_add(ws, a.job, None, R["jobs"][a.job]["cap_s"], H.now_utc())
        H.ledger_set_usage(ws, a.job, 0.0, "skipped")
        H.event(ws, "probe_skipped", job=a.job)
        psha = H.dump_json(dict(job=a.job, verdict="SKIPPED", time_utc=H.now_utc()),
                           os.path.join(P["publish"], f"probe_{a.job}.json"))
        H.say(f"probe {a.job} skipped (0 s; recorded).  PUBLISH NOW: publish/probe_{a.job}.json (sha256 {psha})")
        return 0
    if a.cmd == "reconcile":
        H.runtime_check(cfg, campaign, submitting=False)
        plan = H.load_json(os.path.join(P["probe"], f"{a.job}_plan.json"))
        out = H.reconcile_job(ws, cfg, campaign, a.job, H.runtime_service(cfg), a.dashboard_shows_none,
                              a.cancel_duplicates, plan_record=dict(cap_s=plan["cap_s"], backend=plan["backend"]))
        H.say(f"RECONCILE {a.job}: {out['decision']}  found {out.get('n_found')}  adopted {out.get('adopted')}")
        return 0 if out["decision"] != "NONE_FOUND_CHECK_DASHBOARD" else 2
    if a.cmd == "submit":
        if a.confirm != a.job:
            raise SystemExit(f"REFUSED: add --confirm {a.job} to submit (this spends QPU time)")
        if not os.path.exists(decl_path(ws)):
            raise SystemExit("REFUSED: declare and publish the probe set first (s3_probe.py declare)")
        decl = H.load_json(decl_path(ws))
        if a.job not in decl["plan"]:
            raise SystemExit(f"REFUSED: {a.job} is not in the declared probe plan {decl['plan']}")
        stop = [e for e in H.events(ws) if e["step"] == "attempt_stop"]
        if stop:
            raise SystemExit(f"REFUSED: this attempt has stopped ({stop[-1].get('reason')}); close it out")
        H.require_public_run_files(ws, a.public_run_files)
        if not cfg.get("rehearsal"):
            for m in ("offline", "account"):
                p = os.path.join(P["operator"], f"api_smoke_{m}.json")
                if not os.path.exists(p) or H.load_json(p).get("verdict") != "PASS":
                    raise SystemExit(f"REFUSED: run api_smoke.py {m} first (PASS required before the first QPU job)")
        H.runtime_check(cfg, campaign, submitting=True)
        H.guard_before_submit(ws, a.job)
        plan, circs = load_built(ws, a.job)
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend or plan["backend"])
        if backend.name != plan["backend"]:
            raise SystemExit("REFUSED: backend differs from the build")
        rem_s, raw = H.remaining_usage(svc)
        Rv, rrec = H.remaining_for_rule(rem_s, a.remaining_s)
        R_start = H.ledger(ws).get("R_start")
        if R_start is None and Rv is not None and not H.ledger(ws)["entries"]:
            R_start = H.ledger_set_R_start(ws, Rv)
        the_plan = BV.plan(R, decl["declared_optional"])
        dec = BV.before(R, the_plan, a.job, H.executed_for_budget(ws), H.prior_window_usage(cfg, BV, R), R_start, Rv)
        H.event(ws, "budget_before", job=a.job, **{k: v for k, v in dec.items() if k != "submit"}, submit=dec["submit"])
        if not dec["submit"]:
            raise SystemExit(f"REFUSED by the registered budget rules: {dec['reason']} ({dec}) -> do not start")
        pubs, over, cap = plan_for(campaign, R, a.job)
        if int(dec["cap_s"]) != int(cap):
            raise SystemExit("REFUSED: budget cap differs from the registered probe cap")
        sampler, opts = H.make_sampler(backend, campaign, cap, over, tags=H.job_tags(cfg, campaign, a.job))
        rec, _ = H.submit_job(ws, cfg, campaign, a.job, sampler, [(c, None, s) for c, (_cid, s) in zip(circs, pubs)],
                              H.job_tags(cfg, campaign, a.job),
                              dict(cap_s=cap, backend=backend.name, options=opts, remaining=rrec, budget=dec))
        H.say(f"probe {a.job} submitted: job id {rec['job_id']}  -> {rec_path}")
        return 0
    if a.cmd in ("fetch", "usage"):
        rec = H.load_json(rec_path)
        plan, _ = load_built(ws, a.job)
        H.runtime_check(cfg, campaign, submitting=False)
        svc = H.runtime_service(cfg)
        job = svc.job(rec["job_id"])
        res = None
        if a.cmd == "fetch":
            fs = H.fetch_status(job)
            rec["fetch_state"], rec["fetch_status"] = fs["state"], fs["status"]
            if fs["state"] == "PENDING":
                H.dump_json(rec, rec_path)
                H.say(f"probe {a.job}: {fs['status']} -> PENDING: wait and run fetch again (not a result, not a stop)")
                return 3
            res = fs["result"]
            rec["error_message"] = fs.get("error_message")
        m = H.runtime_metrics(job)
        rec["usage_s"], rec["usage_status"] = m["usage"]["usage_s"], m["usage"].get("status")
        rec["usage_keys"] = m["usage"].get("raw_keys")
        rec["usage_reads"] = int(rec.get("usage_reads", 0)) + 1
        rec["fetch_time_utc"] = H.now_utc()
        H.ledger_set_usage(ws, a.job, rec["usage_s"], rec["usage_status"])
        if res is not None:
            rec["spans"] = H.execution_spans(res)
            with open(os.path.join(P["probe"], f"{a.job}_result.pkl"), "wb") as fh:
                pickle.dump(res, fh)
        elif a.cmd == "usage":
            res_p = os.path.join(P["probe"], f"{a.job}_result.pkl")
            if os.path.exists(res_p):
                with open(res_p, "rb") as fh:
                    res = pickle.load(fh)
        H.dump_json(rec, rec_path)
        if rec["usage_s"] is None and a.cmd == "fetch":
            H.say(f"usage of {a.job} not complete yet ({m['usage'].get('reason')}); re-read later with `usage --job "
                  f"{a.job}` (up to {H.settings(campaign)['usage']['max_reads']} reads, "
                  f"{H.settings(campaign)['usage']['read_interval_s']} s apart)")
        if rec.get("fetch_state") == "CUT_BY_CAP" and a.job != "P2":
            res = None
        rep = analyse(cfg, campaign, BV, R, a.job, plan, res, rec, ws)
        cut = rec.get("fetch_state") == "CUT_BY_CAP"
        aft = BV.after(R, a.job, plan["cap_s"], rec["usage_s"], cut=cut) if a.job in R["jobs"] else "continue"
        if rec["usage_s"] is None and a.job == "P1":
            aft = "P1_USAGE_NOT_REPORTED"
        rep["budget_after"] = aft
        sha = H.dump_json(dict(record=rec, report=rep), os.path.join(P["probe"], f"{a.job}_report.json"))
        psha = H.dump_json(dict(job=a.job, verdict=rep["verdict"], failed=rep["failed"], budget_after=aft,
                                usage_s=rec["usage_s"], time_utc=H.now_utc()),
                           os.path.join(P["publish"], f"probe_{a.job}.json"))
        us = H.settings(campaign)["usage"]
        final_usage = rec["usage_s"] is not None or str(rec["usage_status"]).lower() == "complete" or \
            rec["usage_reads"] >= int(us["max_reads"])
        only_usage = set(rep["failed"]) <= {"F9_usage"} and rec["usage_s"] is None
        if not final_usage and (only_usage or aft != "continue"):
            H.say(f"PROBE {a.job}: waiting for the usage report (read {rec['usage_reads']}/{us['max_reads']}): run "
                  f"`usage --job {a.job}` again in {us['read_interval_s']} s; no decision yet")
            return 4
        if rep["verdict"] != "PASS" or aft != "continue":
            H.event(ws, "attempt_stop", job=a.job, reason=f"probe {a.job}: {rep['verdict']} {rep['failed']} {aft}")
        H.say(f"PROBE {a.job}: {rep['verdict']}  failed={rep['failed']}  budget after: {aft}  (operator report "
              f"operator/probe/{a.job}_report.json sha256 {sha})")
        H.say(f"PUBLISH NOW: publish/probe_{a.job}.json (sha256 {psha}); compare the download with this value "
              "(v4.3, V-eval5 G8)")
        return 0 if (rep["verdict"] == "PASS" and aft == "continue") else 1


if __name__ == "__main__":
    sys.exit(main())
