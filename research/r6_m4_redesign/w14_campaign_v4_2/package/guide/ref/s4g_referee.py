"""s4g_referee.py -- guide steps 4.6 / 4.10: REFEREE gate decision + rolling cap, and the final campaign verdict.

Usage (the referee runs this; it opens the sealed map ONLY after the analyst's commitment was published):
  $PY -I s4g_referee.py --ws $WS gate  --public-commitment A=<hex read from the public record>
  $PY -I s4g_referee.py --ws $WS final --public-commitment A=<hex> --public-commitment B=<hex>
w13 fix: the referee reads every analyst commitment FROM THE PUBLIC RECORD (the place fixed in U-3: e.g. the public
repository commit or the OSF page) and passes it as --public-commitment JOB=HEX.  The local $WS/publish/ copy and the
decode must both equal that public value; a decode without a matching public commitment gets no verdict (no
conclusion).  The old --i-published-the-commitments flag alone is no longer enough.
w13 (v4.1, run_config "v41"): KF-G (general-alternative KF independence e-value, alpha_KF = 1e-3, blocking only) on
the KF PUB of the gate job (alarm -> STOP) and on the KF replica of every later job (alarm -> that job INVALID, so the
campaign ends with no conclusion and every target is NOT_ANALYZED); the sealed PUB order of Job B must open to the
order recorded at submission (otherwise no verdict).

Pinned code only: w11_campaign_v4/referee_v4.py (which itself checks and runs the pinned w10 referee.py),
w10_tools/budget/budget.py.  Adds the registered rolling-cap rule that budget.next_job_cap does not implement
(verifier note 7): if U_A > cap_A + margin (the platform did not honour max_execution_time) do NOT submit B.
Before the sealed map is opened, every decode must carry the published commitment, the commitment must recompute
from the decode, and its input hashes (campaign, analyst, view, prereg, rule module, shot file) must equal the
registration and the published shot-file hash (verifier open issue 4); otherwise no verdict (no conclusion).
Public summary: targets of an INVALID Job B are reported NOT_ANALYZED (registered outcome table; verifier note 7).
Full verdicts (they pair IDs with keys) go to $WS/referee_sealed/ only; $WS/publish/ gets ID-free summaries.
"""
import argparse
import datetime
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def committed(P, job, campaign, csha, AN, public):
    """The analyst's commitment for `job`, AS READ FROM THE PUBLIC RECORD (public[job]), equals the local publish/ copy
    and the decode file's, and RECOMPUTES from the decode; the decode's input hashes equal the registration and the
    published shot file (verifier open issue 4: checked BEFORE the sealed map is opened)."""
    cpath = os.path.join(P["publish"], f"commitment_{job}.txt")
    dpath = os.path.join(P["handoff"], f"decode_{job}.json")
    if not (os.path.exists(cpath) and os.path.exists(dpath)):
        return None
    com = open(cpath).read().split()[3]
    if job not in public:
        raise SystemExit(f"REFUSED: no public commitment for job {job}: read it from the PUBLIC record and pass "
                         f"--public-commitment {job}=HEX (no verdict before publication)")
    if public[job] != com:
        raise SystemExit(f"REFUSED: the public commitment of job {job} differs from the local publish/ copy")
    dec = H.load_json(dpath)
    if dec.get("commitment_sha256") != com:
        raise SystemExit(f"REFUSED: decode_{job}.json does not carry the published commitment")
    inp = dec.get("inputs", {})
    want = dict(campaign_sha256=csha, analyst_module_sha256=campaign["analyst"]["module_sha256"],
                analyst_view_sha256=campaign["analyst"]["analyst_view_sha256"],
                prereg_sha256=campaign["rule"]["prereg_sha256"], rule_module_sha256=campaign["rule"]["module_sha256"])
    bad = [k for k, v in want.items() if inp.get(k) != v]
    shots_pub = open(os.path.join(P["publish"], f"shots_{job}.sha256")).read().split()[0]
    shots_now = H.sha256_file(os.path.join(P["handoff"], f"shots_{job}.json"))
    if inp.get("shot_file", {}).get("sha256") != shots_pub or shots_now != shots_pub:
        bad.append("shot_file")
    if dec.get("job") != job:
        bad.append("job")
    core = {c: {k: t.get(k) for k in ("role", "status", "N", "certified", "cert_key", "d_hat", "log_EI",
                                      "pair_margin", "indep_margin")} for c, t in dec["tables"].items()}
    rec = AN.sha256_bytes(AN.canonical(dict(job=dec["job"], campaign_sha256=inp.get("campaign_sha256"), tables=core,
                                            canary={c: v["canary_ok"] for c, v in dec.get("calibration", {}).items()},
                                            flags=dec["job_flags"])))
    if rec != com:
        bad.append("commitment_recompute")
    if bad:
        raise SystemExit(f"REFUSED: decode_{job}.json inputs differ from the registration / published files: {bad} "
                         "(no verdict; campaign: no conclusion)")
    return dec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("cmd", choices=["gate", "final"])
    ap.add_argument("--i-published-the-commitments", action="store_true",
                    help="(w12 flag; no longer sufficient) use --public-commitment JOB=HEX")
    ap.add_argument("--public-commitment", action="append", default=[],
                    help="JOB=HEX: the analyst commitment of JOB as read from the PUBLIC record (repeat per job)")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, cpath = H.load_campaign(cfg)
    P = H.ws_paths(ws)
    public = H.parse_public(a.public_commitment)
    if not public:
        raise SystemExit("REFUSED: publish the analyst commitment(s) first, then pass each one as read from the PUBLIC "
                         "record: --public-commitment A=HEX (w13: --i-published-the-commitments alone is not enough)")
    H.load_pinned(cfg, campaign, "referee_x3")                       # sha check of the wrapped referee too
    RV = H.load_pinned(cfg, campaign, "referee")
    BU = H.load_pinned(cfg, campaign, "budget")
    AN = H.load_pinned(cfg, campaign, "analyst")                     # canonical() for the commitment recompute
    sealed = H.rp(cfg, cfg["sealed"])
    first = H.first_job(campaign)
    second = H.next_job(campaign, first, "RUN_B")
    decodes, shots = {}, {}
    for j in (first, second):
        if j is None:
            continue
        d = committed(P, j, campaign, csha, AN, public)
        if d is not None:
            decodes[j] = d
            shots[j] = H.load_json(os.path.join(P["handoff"], f"shots_{j}.json"))
    if a.cmd == "gate":
        if first not in decodes:
            raise SystemExit(f"no committed decode for job {first}: if the job produced no data the campaign "
                             "ends with no conclusion (run `final`)")
        res = RV.campaign_referee({first: decodes[first]}, sealed, campaign, shot_files={first: shots[first]})
        H.dump_json(dict(side="REFEREE ONLY", time_utc=H.now_utc(), campaign_sha256=csha, result=res),
                    os.path.join(P["sealed"], f"referee_gate_{first}.json"))
        action = res["trail"][0]["action"] if res.get("trail") else "STOP"
        reasons = res["trail"][0].get("reasons", []) if res.get("trail") else [res.get("reason")]
        kfg = H.kfg_job(cfg, campaign, first, shots[first])                 # v4.1 KF-G (None for rev 1)
        if kfg is not None:
            H.dump_json(dict(side="REFEREE", time_utc=H.now_utc(), **kfg), os.path.join(P["sealed"], f"kfg_{first}.json"))
            if kfg["alarm"] and action == "RUN_B":
                action = "STOP"
                reasons = list(reasons) + ["KFG_ALARM (v4.1: KF-G e-value >= 1/alpha_KF on the gate job's KF)"]
        jrec = H.load_json(os.path.join(P["operator"], f"job_{first}.json"))
        capA = int(H.job_by_name(campaign, first)["max_execution_time_s"])
        rc = campaign["budget"].get("rolling_cap", {})
        margin = float(rc.get("margin_s", 5.0))
        limit = float(campaign["budget"]["limit_s"])
        U = jrec.get("usage_s")
        nxt = dict(step="s4g_gate", time_utc=H.now_utc(), gate_job=first, next_job=second, gate_action=action,
                   gate_reasons=reasons, usage_first_job_s=U, cap_first_job_s=capA, margin_s=margin, limit_s=limit)
        if action != "RUN_B" or second is None:
            nxt.update(action="STOP", reason="gate " + action + ": " + ",".join(map(str, reasons)) +
                       " -> campaign: no conclusion (no second attempt is registered)")
        elif U is not None and U > capA + margin:
            nxt.update(action="STOP", reason=f"U_{first} = {U} s > cap + margin = {capA + margin} s: the platform did "
                       "not honour max_execution_time; registered rule: do not submit B (no conclusion)")
        else:
            spent = capA if U is None else float(U)
            nb = BU.next_job_cap(campaign, second, spent, margin)
            own = int(min(int(H.job_by_name(campaign, second)["max_execution_time_s"]), math.floor(limit - spent - margin)))
            if nb["cap_s"] != own:
                raise SystemExit("REFUSED: pinned budget tool and the registered formula disagree")
            if nb["stop"]:
                nxt.update(action="STOP", reason="rolling cap below the pessimistic cost of B (would be cut)", budget=nb)
            else:
                t_a = jrec.get("fetch_time_utc") or H.now_utc()
                dl = datetime.datetime.strptime(t_a, "%Y-%m-%dT%H:%M:%SZ") + datetime.timedelta(hours=2)
                nxt.update(action="SUBMIT", cap_s=int(nb["cap_s"]), budget=nb,
                           usage_assumed_s=spent, usage_was_reported=U is not None,
                           deadline_utc=dl.strftime("%Y-%m-%dT%H:%M:%SZ"),
                           reason=f"gate RUN_B; cap_{second} = min({H.job_by_name(campaign, second)['max_execution_time_s']}, "
                                  f"floor({limit} - {spent} - {margin})) = {nb['cap_s']} s")
        sha = H.dump_json(nxt, os.path.join(P["operator"], f"next_cap_{second or 'none'}.json"))
        H.dump_json(dict(job=first, gate_action=action, gate_reasons=reasons, next=nxt["action"],
                         time_utc=H.now_utc(), campaign_sha256=csha,
                         kfg=None if kfg is None else dict(alarm=kfg["alarm"], alpha_kf=kfg["alpha_kf"],
                                                           log_e=[r["log_e"] for r in kfg["rows"]])),
                    os.path.join(P["publish"], f"gate_{first}.json"))
        H.say(f"GATE {first}: {action} {reasons}  ->  next job {second}: {nxt['action']}  {nxt.get('reason')}")
        H.say(f"-> next_cap_{second}.json sha256 {sha}")
        return 0
    # ---- v4.1: the sealed PUB order must open to the order recorded at submission (before any verdict)
    order_check = {}
    for j in H.pub_order_jobs(cfg):
        jr = os.path.join(P["operator"], f"job_{j}.json")
        if not os.path.exists(jr):
            continue
        sp = os.path.join(P["sealed"], f"pub_order_{j}.json")
        if not os.path.exists(sp):
            order_check[j] = False                 # missing seal -> job j INVALID
            continue
        od = H.load_json(sp)
        com_pub = open(os.path.join(P["publish"], f"PUB_ORDER_{j}.commitment")).read().split()[0]
        jrec = H.load_json(jr)
        ok = (H.order_commitment(j, od["order"], od["salt_hex"]) == od["commitment_sha256"] == com_pub
              and jrec.get("ids_submission_order") == od["order"]
              and jrec.get("returned_metadata_order") in (None, od["order"]))
        order_check[j] = bool(ok)              # False -> job j INVALID (v4.1 block job_b_pub_order; blocking only)
    # ---- final verdict
    res = RV.campaign_referee(decodes, sealed, campaign, shot_files=shots or None)
    kfg_all = {j: H.kfg_job(cfg, campaign, j, shots[j]) for j in shots} if H.v41(cfg) else {}
    kfg_all = {j: k for j, k in kfg_all.items() if k is not None}
    H.dump_json(dict(side="REFEREE ONLY", time_utc=H.now_utc(), campaign_sha256=csha, result=res, kfg=kfg_all,
                     pub_order_check=order_check), os.path.join(P["sealed"], "referee_final.json"))
    trail = [{k: v for k, v in t.items() if k != "kat"} for t in res.get("trail", [])]
    invalid = bool(trail) and trail[-1].get("kind") == "targets" and trail[-1].get("validity") == "INVALID"
    # v4.1 KF-G (blocking only): an alarm on the gate job's KF would have stopped the campaign; an alarm on a later
    # job's KF replica makes that job INVALID -> no conclusion, every target NOT_ANALYZED (raw result stays sealed)
    kfg_reason = None
    for j, k in sorted(kfg_all.items()):
        if k["alarm"]:
            kfg_reason = (f"KF-G alarm on job {j} (v4.1, alpha_KF = {k['alpha_kf']}): "
                          + ("gate STOP" if j == first else f"job {j} INVALID") + " -> no conclusion")
    for j, okj in sorted(order_check.items()):
        if not okj:
            kfg_reason = (f"job {j} INVALID: the submitted / returned PUB order does not verify against the sealed, "
                          "committed order (v4.1) -> no conclusion")
    if kfg_reason is not None:
        invalid = True
        res = dict(res, outcome="no-conclusion", reason=kfg_reason, n_certified_correct=0, n_false_reported=0)
    by_key = []
    for _cid, r in (res.get("targets") or {}).items():
        # registered outcome table: targets of an invalid job are NOT_ANALYZED (raw value stays referee-side)
        by_key.append(dict(key=r["d"], outcome="NOT_ANALYZED" if invalid else r["outcome"],
                           cert_key=None if invalid else r["cert_key"]))
    by_key.sort(key=lambda r: r["key"])
    summary = dict(time_utc=H.now_utc(), campaign_sha256=csha, outcome=res["outcome"], reason=res.get("reason"),
                   n_targets=res.get("n_targets"), n_certified_correct=res.get("n_certified_correct"),
                   n_false_reported=res.get("n_false_reported"), trail=trail, per_target_sorted_by_key=by_key,
                   jobs_with_committed_data=sorted(decodes),
                   v41=None if not H.v41(cfg) else dict(
                       kfg={j: dict(alarm=k["alarm"], log_e=[r["log_e"] for r in k["rows"]]) for j, k in kfg_all.items()},
                       pub_order_verified=order_check))
    sha = H.dump_json(summary, os.path.join(P["publish"], "outcome.json"))
    H.say(f"CAMPAIGN OUTCOME: {res['outcome']}  ({res.get('reason')})")
    H.say(f"certified correct {res.get('n_certified_correct')}/{res.get('n_targets')}, false certifications reported "
          f"{res.get('n_false_reported')}  -> publish/outcome.json sha256 {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
