"""s2_backend.py -- guide step 2: backend availability, dynamic-circuit support, rep_delay rule, calibration snapshot.

Usage (operator venv with the PINNED qiskit-ibm-runtime; account saved by the user, guide 1.3; no job is created):
  $PY -I s2_backend.py --ws $WS --list                 # backends of this account + remaining allowance (by name)
  $PY -I s2_backend.py --ws $WS --backend ibm_kingston # checks + snapshot of one backend
  $PY -I s2_backend.py --ws $WS --fake                 # OFFLINE stand-in (heavy-hex GenericBackendV2)

Checks: operational, if_else in the target, CZ, >= 5 qubits, T5 placements, default rep_delay <= the registered limit
(budget_v42.rep_delay_max_s: above it the registered caps would cut PRE, A or B under the pessimistic overhead ->
do not start), and a SamplerV2 with every registered cap (probes, PRE, A, B; read from the registration) can be built
client side.  Writes $WS/operator/backend_<name>_<UTC>.json and calib_<name>_<UTC>.json (public calibration data).
Candidates (API facts F15): ibm_kingston, ibm_fez, ibm_marrakesh (Heron r2); ibm_torino is retired.
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.realpath(__file__)), "verified_run.py"), _os.path.realpath(__file__)] + _sys.argv[1:])
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

CANDIDATES = ("ibm_kingston", "ibm_fez", "ibm_marrakesh")


def status_row(b):
    row = dict(name=b.name, num_qubits=getattr(b, "num_qubits", None))
    try:
        st = b.status()
        row.update(operational=getattr(st, "operational", None), pending_jobs=getattr(st, "pending_jobs", None),
                   status_msg=getattr(st, "status_msg", None))
    except Exception as exc:
        row["status_error"] = f"{type(exc).__name__}"
    try:
        row["processor_type"] = getattr(b.configuration(), "processor_type", None)
    except Exception:
        pass
    return row


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true")
    g.add_argument("--backend")
    g.add_argument("--fake", action="store_true")
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    P = H.ws_paths(ws)
    stamp = H.now_utc().replace(":", "")
    if a.list:
        rt = H.runtime_check(cfg, campaign, submitting=False)
        svc = H.runtime_service(cfg)
        rows = [status_row(b) for b in svc.backends()]
        rem, raw = H.remaining_usage(svc)
        out = dict(step="s2_backend_list", time_utc=H.now_utc(), runtime=rt, backends=rows,
                   candidates_available={c: any(r["name"] == c for r in rows) for c in CANDIDATES},
                   remaining_s=rem, usage_record=raw)
        sha = H.dump_json(out, os.path.join(P["operator"], f"backends_{stamp}.json"))
        for r in sorted(rows, key=lambda r: r["name"]):
            H.say(f"{r['name']:<16} q={r.get('num_qubits')}  operational={r.get('operational')}  "
                  f"pending={r.get('pending_jobs')}  {r.get('processor_type')}")
        H.say(f"remaining allowance (by name, seconds): {rem}  source {raw.get('_source')}; compare with the dashboard")
        H.say(f"-> backends_{stamp}.json sha256 {sha}")
        return 0
    if a.fake:
        backend, name = H.fake_heavy_hex_backend(), "fake_heavy_hex"
        rt = None
    else:
        rt = H.runtime_check(cfg, campaign, submitting=False)
        backend = H.runtime_service(cfg).backend(a.backend)
        name = a.backend
    basics = H.backend_basics(backend)
    st = status_row(backend) if not a.fake else dict(name=name, operational=True, pending_jobs=0)
    snap = H.calibration_snapshot(backend)
    t5 = H.t5_embeddings(H.snapshot_edges(snap))
    rdm = BV.rep_delay_max_s(campaign, R)
    rd = basics.get("default_rep_delay_s")
    checks = dict(operational=bool(st.get("operational")), if_else=bool(basics["if_else"]),
                  two_qubit_gate_is_cz=basics.get("two_qubit_gate") == "cz",
                  enough_qubits=(basics.get("num_qubits") or 0) >= 5, t5_placements=len(t5),
                  measure_2_present=bool(basics.get("measure_2_in_target")
                                         or basics.get("supported_instructions_has_measure_2")),
                  default_rep_delay_s=rd, rep_delay_max_s=rdm["max_s"], rep_delay_binding_job=rdm["binding_job"],
                  rep_delay_ok=(rd is None) or (H.valid_number(rd) and rd <= rdm["max_s"]),
                  rep_delay_within_pessimistic_model=(rd is None) or (H.valid_number(rd) and
                                                                       rd <= campaign["budget"]["models"]["pess"]["rep_delay_s"]))
    if not a.fake:
        opt = {}
        for jn, j in R["jobs"].items():
            try:
                H.make_sampler(backend, campaign, j["cap_s"], tags=H.job_tags(cfg, campaign, jn))
                opt[jn] = dict(cap_s=j["cap_s"], client_side_ok=True)
            except Exception as exc:
                opt[jn] = dict(cap_s=j["cap_s"], client_side_ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
        checks["max_execution_time_client_side"] = opt
        checks["registered_caps_settable"] = all(v["client_side_ok"] for v in opt.values())
    ok = checks["operational"] and checks["if_else"] and checks["two_qubit_gate_is_cz"] and checks["enough_qubits"] \
        and checks["t5_placements"] > 0 and checks["rep_delay_ok"] and checks.get("registered_caps_settable", True)
    out = dict(step="s2_backend", time_utc=H.now_utc(), backend=name, runtime=rt, status=st, basics=basics,
               checks=checks, ok=ok, offline_fake=bool(a.fake))
    sha_b = H.dump_json(out, os.path.join(P["operator"], f"backend_{name}_{stamp}.json"))
    snap_path = os.path.join(P["operator"], f"calib_{name}_{stamp}.json")
    sha_c = H.dump_json(snap, snap_path)
    H.event(ws, "backend", backend=name, ok=ok)
    H.say(f"backend {name}: operational={checks['operational']} if_else={checks['if_else']} "
          f"2q={basics.get('two_qubit_gate')} qubits={basics.get('num_qubits')} T5 placements={len(t5)}")
    H.say(f"default rep_delay={rd} s; registered limit {rdm['max_s'] * 1e3:.3f} ms (binding job {rdm['binding_job']}): "
          f"{'ok' if checks['rep_delay_ok'] else 'ABOVE THE LIMIT -> do not start'}")
    if "max_execution_time_client_side" in checks:
        H.say("caps settable (client side, no job): " + ", ".join(
            f"{k}={v['cap_s']}s:{'ok' if v['client_side_ok'] else 'REJECTED'}"
            for k, v in checks["max_execution_time_client_side"].items()))
    H.say(f"snapshot -> {snap_path}  sha256 {sha_c}")
    H.say(f"BACKEND CHECK {'OK' if ok else 'FAILED'} -> backend_{name}_{stamp}.json sha256 {sha_b}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
