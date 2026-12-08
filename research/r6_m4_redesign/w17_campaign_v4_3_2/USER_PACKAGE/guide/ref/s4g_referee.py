"""s4g_referee.py -- guide steps 4.6 / 4.10 / 4.11: REFEREE gate + rolled cap of Job B, the final verdict, and the
close-out of an attempt that ended without campaign data.  Decision code = protocol42/referee_v42.py (pinned), which
wraps the registered referee_v41 (KF-G, PUB order) and adds C1 decode integrity and the H-D7 (3) rules.

Usage (the referee; the PSI seal (KAT keys, KF, order seed) is read by gate / validity; the SIGMA seal (targets) is
opened ONLY inside `final` when Job B passed C1/F13 AND psi_phase marked Job B VALID, after the analyst commitments
are public and dupblock_B.json is written from the public decode_B before opening SIGMA, then published with
outcome.json; fixes F9, L1-N4, L2-M2, V7-L2-M1, V7-L2-N1):
  r6py $G/s4g_referee.py --ws $WS refetch --job A --public-file $RB/shots_A.sha256
  r6py $G/s4g_referee.py --ws $WS gate  --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256
  r6py $G/s4g_referee.py --ws $WS refetch --job B --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json
  r6py $G/s4g_referee.py --ws $WS final --public-file $RB/commitments_A.txt --public-file $RB/shots_A.sha256 \
       --public-file $RB/commitments_B.txt --public-file $RB/shots_B.sha256 --public-file $RB/submission_B.json
  r6py $G/s4g_referee.py --ws $WS final          # attempt without campaign data: close-out record (no commitments)
refetch (EXPORT FIDELITY, w14 PART integrate fix F13; THEOREM_v4_3_2 (INT-E), section A6 item 15; v4.3.1 L2-M2;
       v4.3.2 V7-L2-M1, V7-L2-N1): the
       REFEREE's own session re-fetches the IBM job by the ibm_job_id recorded at submission (status first), re-exports
       it with the pinned exporter (Job B: re-ordered by circuit-metadata ID through the pinned operator_v41, against
       the downloaded PUBLIC submission_B.json outside $WS and $INST, verified equal to local publish/submission_B.json)
       into referee_check/ and compares its sha256 with the PUBLISHED shot-file sha256 -> publish/refetch_<job>.json
       (ID-free).  A failed re-fetch or a mismatch: job A -> gate STOP; job B -> INVALID (SIGMA stays closed).
       v4.3 (H-D8 item 4; V-eval5 B3 / G6): `gate` and `final` REFUSE to run (exit 1, nothing recorded, the attempt is
       not stopped) while the re-fetch record of a job with data is missing -- the order is refetch -> gate / final;
       a refetch always writes its record (match or not), so it can never block a verdict.
       v4.3.1/v4.3.2 (H-D8a/H-D8b; L2-M2, V7-L2-M1, V7-L2-N1): `refetch --job B` and `final` (when Job B data exist)
       REQUIRE the downloaded public submission_B.json (--public-file $RB/submission_B.json, outside $WS and $INST,
       never hardlinked to local publish/), refuse without writing anything if missing or mismatched
       (PUBLIC_SUBMISSION_B_MISMATCH), and read strictly from that public copy.  ALL --public-file inputs
       (commitments_*, shots_*, submission_*) must lie outside $WS and $INST and must not be hardlinked to local
       publish/.  `final` passes public submission_B sha256 and ibm_job_id into referee_v42.preseal() so any failed
       refetch (match != True) or post-refetch swap forces export.B.ok=False, outcome='no-conclusion', and SIGMA closed.
Values come from the PUBLIC copies (files downloaded back from the public place into $RB, guide 0.4); --public-hex
decode_A=HEX / kfg_A=HEX / shots_A=HEX is the manual alternative.  Local publish/ copies are never used as the
public value.

gate : C1 on decode_A (recompute + inputs + public record + reproduction by the pinned analyst) -> referee_v41
       gate_decision_v41 (rev-1 gate + KF-G) -> Job A usage final? -> rule U2 -> rule H: cap_B' =
       min(cap_B, floor(480 - S_L - tol)) >= capB_min (budget_v42; cross-checked with the pinned w10 budget tool)
       -> operator/next_cap_B.json (SUBMIT / STOP) + publish/gate_A.json (ID-free).
final: C1 for every job with data -> duplicate-key block from the public decode B, written to publish/dupblock_B.json
       BEFORE the sealed map is opened -> referee_v41.campaign_referee_v41 (sealed order block from the sealed seed
       file; submission record from downloaded public submission_B.json) -> v4.2 per-target statuses + randomisation
       p-value -> referee_sealed/referee_final.json (pairs IDs with keys) + publish/outcome.json (ID-free).  Without
       any committed data: outcome.json "no-conclusion" with the recorded stop reason (the registered close-out).
       w15 FIXER sigma S3 + v4.3.1 L1-N4: the SIGMA seal is opened ONLY when a verdict on the targets is due
       (hwlib.verdict_due) AND Job A said RUN_B, Job B passed C1/F13, and psi_phase marked Job B VALID.  Any stopped
       attempt without Job B data OR with Job B failing C1/F13 or marked INVALID in psi_phase leaves SIGMA CLOSED
       (no opened_map.json written; outcome.json records "sigma_seal": "closed ...").
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import json
import math
import os
import pickle
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def public_values(files, hexes, ws=None, inst=None):
    """{job: {"decode": hex, "kfg": hex, "shots": hex, "submission_path": path, "submission_sha256": hex,
              "submission": dict}} from downloaded public copies (or explicit hex values).
    v4.3.1/v4.3.2 (L2-M2, V7-L2-N1): EVERY --public-file (submission_*, commitments_*, shots_*) must lie outside
    $WS and $INST, exist as a regular file, and NOT be hardlinked (samefile) to local publish/<name>."""
    out = {}
    for f in files or []:
        fp = os.path.abspath(os.path.expanduser(f))
        name = os.path.basename(fp)
        if ws and H.inside(fp, ws):
            raise SystemExit(f"REFUSED (nothing written): public {name} must lie outside $WS "
                             f"(download to $RB/{name}, never use local publish/)")
        if inst and H.inside(fp, inst):
            raise SystemExit(f"REFUSED (nothing written): public {name} must lie outside $INST "
                             f"(download to $RB/{name})")
        if not os.path.isfile(fp):
            raise SystemExit(f"REFUSED (nothing written): public {name} not found at {fp}")
        if ws:
            local = os.path.join(H.ws_paths(ws)["publish"], name)
            if os.path.exists(local) and os.path.samefile(fp, local):
                raise SystemExit(f"REFUSED (nothing written): public {name} is the same file (hardlink) "
                                 f"as local publish/{name}")
        m = re.match(r"submission_([A-Za-z0-9]+)\.json$", name)
        if m:
            try:
                with open(fp, "rb") as fh:
                    raw = fh.read()
                obj = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                raise SystemExit(f"REFUSED (nothing written): public {name} is not valid JSON ({type(exc).__name__})")
            if not isinstance(obj, dict):
                raise SystemExit(f"REFUSED (nothing written): public {name} must be a JSON object")
            j = m.group(1)
            out.setdefault(j, {})["submission_path"] = fp
            out[j]["submission_sha256"] = H.sha256_bytes(raw)
            out[j]["submission"] = obj
            continue
        txt = open(fp).read()
        m = re.match(r"commitments_([A-Za-z0-9]+)\.txt$", name)
        if m:
            t = txt.split()
            j = m.group(1)
            d = dict(zip(t[::2], t[1::2]))
            if d.get("job") != j:
                raise SystemExit(f"REFUSED: {name} is not the record of job {j}")
            out.setdefault(j, {})["decode"] = H.parse_hex(d.get("decode_commitment_sha256"), name)
            out[j]["kfg"] = H.parse_hex(d.get("kfg_commitment_sha256"), name)
            continue
        m = re.match(r"shots_([A-Za-z0-9]+)\.sha256$", name)
        if m:
            out.setdefault(m.group(1), {})["shots"] = H.parse_hex(txt.split()[0], name)
            continue
        raise SystemExit(f"REFUSED: unknown public file {name}")
    for v in hexes or []:
        k, h = v.split("=", 1)
        kind, j = k.split("_", 1)
        if kind not in ("decode", "kfg", "shots"):
            raise SystemExit(f"REFUSED: --public-hex {k}")
        out.setdefault(j, {})[kind] = H.parse_hex(h, k)
    return out


def require_public_submission(ws, cfg, job, pub):
    """v4.3.1/v4.3.2 (L2-M2, V7-L2-N1): require downloaded public submission_<job>.json (outside $WS and $INST,
    never hardlinked to local publish/), verify its SHA-256 equals local publish/submission_<job>.json, and return
    the record parsed strictly from the PUBLIC copy."""
    if job not in pub or "submission" not in pub[job]:
        raise SystemExit(
            f"REFUSED (nothing written): the downloaded PUBLIC submission record of job {job} is required "
            f"(--public-file $RB/submission_{job}.json, outside $WS and $INST)"
        )
    fp = pub[job]["submission_path"]
    if H.inside(fp, ws):
        raise SystemExit(f"REFUSED (nothing written): public submission_{job}.json must lie outside $WS")
    if cfg.get("instance") and H.inside(fp, cfg["instance"]):
        raise SystemExit(f"REFUSED (nothing written): public submission_{job}.json must lie outside $INST")
    local = os.path.join(H.ws_paths(ws)["publish"], f"submission_{job}.json")
    if not os.path.isfile(local):
        raise SystemExit(f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_MISMATCH "
                         f"(local publish/submission_{job}.json is missing)")
    if os.path.samefile(fp, local):
        raise SystemExit(f"REFUSED (nothing written): public submission_{job}.json is the same file (hardlink) "
                         f"as local publish/submission_{job}.json")
    local_sha = H.sha256_file(local)
    pub_sha = pub[job]["submission_sha256"]
    if pub_sha != local_sha:
        raise SystemExit(
            f"REFUSED (nothing written): PUBLIC_SUBMISSION_{job}_MISMATCH: downloaded public submission_{job}.json "
            f"sha256 {pub_sha} != local publish/submission_{job}.json sha256 {local_sha}"
        )
    return pub[job]["submission"]


def ctx42(cfg, campaign, ws):
    RV = H.load_module(cfg, campaign, "referee_v42", ws)
    ctx = RV.Ctx42(H.rp(cfg, cfg["campaign"]), cfg["campaign_sha256"], cfg["r6_dir"], H.rp(cfg, cfg["analyst_view"]))
    return RV, ctx


def local_data(ws, job):
    P = H.ws_paths(ws)
    dp, kp = os.path.join(P["handoff"], f"decode_{job}.json"), os.path.join(P["handoff"], f"kfg_{job}.json")
    sp = os.path.join(P["handoff"], f"shots_{job}.json")
    if not (os.path.exists(dp) and os.path.exists(sp)):
        return None
    return dict(decode=H.load_json(dp), kfg=H.load_json(kp) if os.path.exists(kp) else None, shot_path=sp)


def stop_reasons(ws):
    return [e.get("reason") for e in H.events(ws) if e["step"] == "attempt_stop"]


def refetch_path(ws, job):
    return os.path.join(H.ws_paths(ws)["publish"], f"refetch_{job}.json")


def load_refetch(ws, job):
    p = refetch_path(ws, job)
    return H.load_json(p) if os.path.exists(p) else None


def require_refetch(ctx, ws, jobs, order_job=None):
    """v4.3 (V-eval5 REHEARSE B3, G6): the export-fidelity re-fetch must PRECEDE the gate / final verdict.  Without its
    record the step is refused BEFORE anything is written (no STOP event, no verdict), with the exact command."""
    if not getattr(ctx, "export_required", False):
        return
    miss = [j for j in jobs if load_refetch(ws, j) is None]
    if miss:
        cmds = "; ".join(
            f"r6py $G/s4g_referee.py --ws $WS refetch --job {j} --public-file $RB/shots_{j}.sha256"
            + (f" --public-file $RB/submission_{j}.json" if j == order_job else "")
            for j in miss
        )
        raise SystemExit(f"REFUSED (nothing written; the attempt continues): the referee's re-fetch (export fidelity, "
                         f"guide 6.3) of job(s) {', '.join(miss)} has not been run.  Run first: {cmds}")


def refetch(ws, cfg, campaign, job, pub):
    """F13 + L2-M2: re-fetch the registered IBM job by its recorded id, re-export with the pinned exporter (Job B
    against the downloaded PUBLIC submission_B.json), compare."""
    if job not in pub or "shots" not in pub[job]:
        raise SystemExit(f"REFUSED (nothing written): the PUBLIC shot-file sha256 of job {job} is required "
                         f"(--public-file $RB/shots_{job}.sha256)")
    sub_pub = None
    if job == campaign["job_b_pub_order"]["job"]:
        sub_pub = require_public_submission(ws, cfg, job, pub)
    rec = H.load_json(H.record_path(ws, job))
    jid = rec.get("job_id")
    out = dict(step="s4g_refetch", job=job, time_utc=H.now_utc(), campaign_sha256=cfg["campaign_sha256"],
               recorded_ibm_job_id=jid, ibm_job_id=None, state=None, reexport_sha256=None,
               published_sha256=pub[job]["shots"])
    if sub_pub is not None:
        out["public_submission_sha256"] = pub[job]["submission_sha256"]
    try:
        if rec.get("offline"):
            with open(rec["result_pickle"], "rb") as fh:
                res = pickle.load(fh)
            out.update(ibm_job_id=jid, state="DONE", offline=True)
        else:
            H.runtime_check(cfg, campaign, submitting=False)
            j = H.runtime_service(cfg).job(jid)
            out["ibm_job_id"] = j.job_id()
            fs = H.fetch_status(j)
            out["state"] = fs["state"]
            res = fs["result"] if fs["state"] == "DONE" else None
        if res is not None:
            EX = H.load_module(cfg, campaign, "export_shots")
            ids_reg = [str(p["id"]) for p in H.job_by_name(campaign, job)["pubs"]]
            res_reg = res
            if job == campaign["job_b_pub_order"]["job"]:
                OP = H.load_module(cfg, campaign, "operator_v41")
                res_reg, _ret = OP.reorder_to_registered(list(res), list(sub_pub["submitted_ids"]), ids_reg)
            d = os.path.join(ws, "referee_check")
            os.makedirs(d, exist_ok=True)
            tgt = os.path.join(d, f"reexport_{job}.json")
            if os.path.exists(tgt):
                os.remove(tgt)
            ex = EX.export_shots(res_reg, ids_reg, tgt, job, campaign_path=H.rp(cfg, cfg["campaign"]),
                                 require_metadata_id=True)
            out["reexport_sha256"] = ex["file_sha256"]
    except (Exception, SystemExit) as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"[:300]
    out["match"] = bool(out["reexport_sha256"] and out["reexport_sha256"] == out["published_sha256"]
                        and out["ibm_job_id"] == jid and out["state"] == "DONE"
                        and (sub_pub is None or sub_pub.get("ibm_job_id") == jid))
    sha = H.dump_json(out, refetch_path(ws, job))
    H.event(ws, "refetch", job=job, match=out["match"])
    H.say(f"EXPORT FIDELITY job {job}: re-fetched {out['state']}, re-exported sha256 {out['reexport_sha256']}, "
          f"published {out['published_sha256']} -> {'MATCH' if out['match'] else 'MISMATCH (job has no verdict)'}; "
          f"publish publish/refetch_{job}.json (sha256 {sha})")
    return 0 if out["match"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["refetch", "gate", "final"])
    ap.add_argument("--job", default=None)
    ap.add_argument("--public-file", action="append", default=[])
    ap.add_argument("--public-hex", action="append", default=[])
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    P = H.ws_paths(ws)
    pub = public_values(a.public_file, a.public_hex, ws=ws, inst=cfg.get("instance"))
    first = H.first_job(campaign)
    second = H.next_job(campaign, first, "RUN_B")
    order_job = campaign["job_b_pub_order"]["job"]
    if a.cmd == "refetch":
        if a.job not in (first, second):
            raise SystemExit(f"REFUSED: refetch --job {first}|{second}")
        return refetch(ws, cfg, campaign, a.job, pub)
    if a.cmd == "gate":
        d = local_data(ws, first)
        if d is None:
            raise SystemExit(f"no exported + analysed data for job {first}: the attempt ends with no conclusion (run "
                             "`final` for the close-out record)")
        if first not in pub or not {"decode", "kfg", "shots"} <= set(pub[first]):
            raise SystemExit(f"REFUSED: the public decode / KF-G commitments and shot-file sha256 of job {first} are "
                             "required (download them back from the public place; --public-file)")
        jrec = H.load_json(H.record_path(ws, first))
        if not jrec.get("usage_final"):
            raise SystemExit(f"job {first}'s usage is not final yet: s4e_fetch.py usage --job {first} (then gate again)")
        RV, ctx = ctx42(cfg, campaign, ws)
        require_refetch(ctx, ws, [first], order_job=order_job)          # v4.3: refetch before the gate
        psi = H.load_psi_checked(cfg, campaign)                         # fix F9: PSI seal only
        rA = load_refetch(ws, first) if ctx.export_required else None    # fix F13: export fidelity of A
        g = RV.gate(ctx, d["decode"], d["kfg"], d["shot_path"], psi, dict(decode=pub[first]["decode"],
                                                                           kfg=pub[first]["kfg"]), pub[first]["shots"],
                    refetch_A=rA)
        H.dump_json(dict(side="REFEREE ONLY", time_utc=H.now_utc(), campaign_sha256=csha, gate=g),
                    os.path.join(P["sealed"], f"referee_gate_{first}.json"))
        nxt = dict(step="s4g_gate", time_utc=H.now_utc(), gate_job=first, next_job=second, gate_action=g["action"],
                   gate_reasons=g["reasons"], results_time_utc=jrec.get("results_time_utc"))
        aft = jrec.get("budget_after")
        if g["action"] != "RUN_B" or second is None:
            nxt.update(action="STOP", reason=f"gate {g['action']}: {','.join(g['reasons'])} -> no conclusion "
                                             "(no second attempt is registered)")
        elif aft != "continue":
            nxt.update(action="STOP", reason=f"rule U2 after {first}: {aft} -> B is not submitted (no conclusion)")
        else:
            decl = os.path.join(P["publish"], "probe_declaration.json")
            optional = H.load_json(decl)["declared_optional"] if os.path.exists(decl) else []
            R_start = H.ledger(ws).get("R_start")
            executed = H.executed_for_budget(ws)
            dec = BV.before(R, BV.plan(R, optional), second, executed, H.prior_window_usage(cfg, BV, R),
                            R_start, R_start)
            S_L = dec.get("S_L")
            BU = H.load_module(cfg, campaign, "budget_w10")
            nb = BU.next_job_cap(campaign, second, S_L if S_L is not None else 0.0, R["tol"]) if S_L is not None \
                else None
            if nb is not None and int(nb["cap_s"]) != int(dec.get("cap_s") or -1) and dec["reason"] != "B_CAP_BELOW_MIN":
                raise SystemExit("REFUSED: pinned w10 budget tool and budget_v42 disagree on the rolled cap")
            if not dec["submit"] and dec["reason"] in ("B_CAP_BELOW_MIN", "OUT_OF_ORDER", "REMAINING_NOT_GIVEN",
                                                       "SUBMITTED_CAP_ABOVE_REGISTERED", "SUBMITTED_CAP_INVALID",
                                                       "HARD_BUDGET"):
                nxt.update(action="STOP", reason=f"rule H: {dec['reason']} (cap_B' {dec.get('cap_s')} s) -> no conclusion",
                           budget=dec)
            elif nb is not None and nb.get("stop"):
                nxt.update(action="STOP", reason="pinned w10 budget: rolled cap below the pessimistic cost of B",
                           budget=dec, budget_w10=nb)
            else:
                win = float(H.settings(campaign)["windows_h"]["job_b_after_a_results"])
                dl = H.parse_utc(jrec["results_time_utc"]) + __import__("datetime").timedelta(hours=win)
                nxt.update(action="SUBMIT", cap_s=int(dec["cap_s"]), budget=dec, budget_w10=nb,
                           deadline_utc=dl.strftime("%Y-%m-%dT%H:%M:%SZ"),
                           reason=f"gate RUN_B; cap_{second}' = min({R['jobs'][second]['cap_s']}, floor({R['limit']} - "
                                  f"{S_L:.2f} - {R['tol']})) = {dec['cap_s']} s (>= capB_min {R['capB_min']})")
        sha = H.dump_json(nxt, os.path.join(P["operator"], f"next_cap_{second or 'none'}.json"))
        H.dump_json(dict(job=first, gate_action=g["action"], gate_reasons=g["reasons"], next=nxt["action"],
                         reason=nxt.get("reason"), cap_next_s=nxt.get("cap_s"), time_utc=H.now_utc(),
                         campaign_sha256=csha, c1_ok=g["c1"]["ok"],
                         export_fidelity_ok=None if g.get("export") is None else g["export"]["ok"],
                         kfg=None if not g.get("gate41") else dict(alarm=g["gate41"]["kfg"]["alarm"],
                                                                   log_E=sorted(g["gate41"]["kfg"]["log_E"].values()))),
                    os.path.join(P["publish"], f"gate_{first}.json"))
        H.event(ws, "gate", action=g["action"], next=nxt["action"])
        if nxt["action"] != "SUBMIT":
            H.event(ws, "attempt_stop", job=first, reason=nxt["reason"])
        H.say(f"GATE {first}: {g['action']} {g['reasons']} -> next job {second}: {nxt['action']}  {nxt.get('reason')}")
        if nxt["action"] != "SUBMIT":
            H.say("   (the meaning of each reason and what to do next: guide section 6.4, table 'GATE STOP')")
        H.say(f"-> next_cap_{second}.json sha256 {sha}; publish publish/gate_{first}.json")
        return 0
    # ---------------------------------------------------------------------------------------------- final
    if os.path.exists(os.path.join(P["publish"], "outcome.json")):
        raise SystemExit("REFUSED: a final verdict already exists")
    data = {j: local_data(ws, j) for j in [x["name"] for x in campaign["jobs"]]}
    data = {j: v for j, v in data.items() if v is not None}
    stops = stop_reasons(ws)
    if not data:
        reason = stops[-1] if stops else "the attempt ended before any campaign data (no exported job)"
        out = dict(format="r6-campaign-v4.2-closeout/1", time_utc=H.now_utc(), campaign_sha256=csha,
                   outcome="no-conclusion", reason=reason, stop_events=stops, jobs_with_committed_data=[],
                   per_target_sorted_by_key=[], n_certified_correct=0, n_false_reported=0,
                   sigma_seal="closed (no verdict due; w15 FIXER sigma S3)",
                   note="registered close-out: an attempt without campaign data ends with no conclusion; publish this "
                        "record with the pre-job / probe reports")
        sha = H.dump_json(out, os.path.join(P["publish"], "outcome.json"))
        H.event(ws, "final", outcome="no-conclusion", closeout=True, sigma_opened=False)
        H.instance_record(cfg, ws, "closeout_sigma_closed")
        H.say(f"CLOSE-OUT: no-conclusion ({reason})  -> publish/outcome.json sha256 {sha}")
        return 0
    RV, ctx = ctx42(cfg, campaign, ws)
    require_refetch(ctx, ws, sorted(data), order_job=order_job)        # v4.3: refetch before the final verdict
    sub = require_public_submission(ws, cfg, order_job, pub) if order_job in data else None   # v4.3.1 L2-M2
    decodes = {j: v["decode"] for j, v in data.items()}
    kfgs = {j: v["kfg"] for j, v in data.items()}
    shots = {j: v["shot_path"] for j, v in data.items()}
    published = {j: dict(decode=pub.get(j, {}).get("decode"), kfg=pub.get(j, {}).get("kfg")) for j in data}
    pub_shots = {j: pub.get(j, {}).get("shots") for j in data}
    rf = {j: load_refetch(ws, j) for j in data} if ctx.export_required else None      # fix F13
    pub_subs = (
        {order_job: dict(sha256=pub[order_job]["submission_sha256"], ibm_job_id=sub.get("ibm_job_id"))}
        if order_job in data else None
    )
    pre = RV.preseal(ctx, decodes, shots, published, pub_shots, refetch=rf, public_submissions=pub_subs)
    if pre["dup"] is not None:
        H.dump_json(dict(pre["dup"], time_utc=H.now_utc(), campaign_sha256=csha),
                    os.path.join(P["publish"], f"dupblock_{pre['dup']['job']}.json"))
    psi = H.load_psi_checked(cfg, campaign)                            # fix F9: PSI seal for gate / validity
    tj = [j["name"] for j in campaign["jobs"] if j.get("kind") == "targets"]
    binding = None
    if tj and tj[0] in data:                                           # label-invariant, BEFORE sigma is opened
        tids = [str(p["id"]) for p in H.job_by_name(campaign, tj[0])["pubs"] if p["role"] == "target"]
        binding = H.circuit_bound_keys(cfg, campaign, tids)
    opened = {}
    due = H.verdict_due(campaign, ws)                                  # w15 FIXER sigma S3

    def open_sigma():                                                  # SIGMA seal: called by unseal ONLY on VALID B
        if not due:                                                    # no target data: the seal stays CLOSED
            return {"circuits": {}}
        opened["sigma"] = H.load_sigma_checked(cfg, campaign, ws)
        return opened["sigma"]
    PO = H.load_module(cfg, campaign, "pub_order")
    try:                                     # a missing / wrong seed is NOT an abort: referee_v41 makes Job B INVALID
        sealed_order = H.load_seed_block(cfg, campaign, PO)
    except SystemExit:
        try:
            sealed_order = H.load_seed_block(cfg, campaign, None)
        except Exception:
            sealed_order = {"_missing": True}
    except Exception:
        sealed_order = {"_missing": True}
    res = RV.unseal(ctx, pre, decodes, kfgs, shots, psi, open_sigma, sealed_order, sub, published, binding=binding)
    sigma_opened = "sigma" in opened
    if not due and any(t.get("kind") == "targets" for t in (res.get("trail") or [])):
        raise SystemExit("REFUSED (fail closed): the verdict walk reached the targets job although no verdict is due")
    if sigma_opened and not due:
        raise SystemExit("REFUSED (fail closed): SIGMA seal opened although no verdict is due")
    sigma_note = (
        "opened by this final verdict" if sigma_opened else (
            "closed (Job B failed C1/F13 or marked INVALID in PSI phase; v4.3.1+ L1-N4 / V7-L2-M1)" if due else
            "closed (no verdict due: the targets job has no analysed data; w15 FIXER sigma S3)"
        )
    )
    H.dump_json(dict(side="REFEREE ONLY", time_utc=H.now_utc(), campaign_sha256=csha, result=res, stop_events=stops,
                     sigma_seal="opened" if sigma_opened else sigma_note),
                os.path.join(P["sealed"], "referee_final.json"))
    if sigma_opened:
        H.dump_json(dict(H.merged_map(psi, opened["sigma"]), side="REFEREE ONLY (opened after the final verdict)"),
                    os.path.join(P["sealed"], "opened_map.json"))
    else:
        H.instance_record(cfg, ws, "closeout_sigma_closed", jobs_with_data=sorted(data))
    summ = RV.public_summary(ctx, res)
    summ.update(time_utc=H.now_utc(), stop_events=stops, jobs_with_committed_data=sorted(data),
                sigma_seal=sigma_note)
    sha = H.dump_json(summ, os.path.join(P["publish"], "outcome.json"))
    H.event(ws, "final", outcome=res["outcome"], sigma_opened=sigma_opened)
    rnd = summ.get("randomisation")
    H.say(f"CAMPAIGN OUTCOME: {res['outcome']}  ({res.get('reason')})")
    H.say(f"certified correct {res.get('n_certified_correct')}/{res.get('n_targets')}, false certifications reported "
          f"{res.get('n_false_reported')}, duplicate block {summ.get('duplicate')}, randomisation "
          f"{None if not rnd else (rnd.get('M_obs'), rnd.get('p'))}  -> publish/outcome.json sha256 {sha}")
    _ = math
    return 0


if __name__ == "__main__":
    sys.exit(main())
