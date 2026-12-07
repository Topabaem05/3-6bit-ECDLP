"""s2_backend.py -- guide step 2: backend availability, dynamic-circuit support, rep_delay, calibration snapshot.

Usage (operator venv with qiskit-ibm-runtime; the account must already be saved by the user, guide section 1.3):
  $PY -I s2_backend.py --ws $WS --list                       # which backends this account can use + status
  $PY -I s2_backend.py --ws $WS --backend ibm_kingston       # checks + snapshot of one backend
  $PY -I s2_backend.py --ws $WS --fake                       # OFFLINE stand-in (heavy-hex GenericBackendV2)

Writes $WS/operator/backend_<name>_<UTC>.json (checks) and $WS/operator/calib_<name>_<UTC>.json (snapshot, public
calibration data).  Contacts IBM only with --list / --backend (read-only queries: no job is submitted, no usage).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

CANDIDATES = ("ibm_kingston", "ibm_fez", "ibm_torino", "ibm_marrakesh")


def status_row(b):
    row = dict(name=b.name, num_qubits=getattr(b, "num_qubits", None))
    try:
        st = b.status()
        row.update(operational=getattr(st, "operational", None), pending_jobs=getattr(st, "pending_jobs", None),
                   status_msg=getattr(st, "status_msg", None))
    except Exception as exc:
        row["status_error"] = f"{type(exc).__name__}: {exc}"[:200]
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
    P = H.ws_paths(ws)
    stamp = H.now_utc().replace(":", "")
    if a.list:
        svc = H.runtime_service(cfg)
        rows = [status_row(b) for b in svc.backends()]
        rem, raw = H.remaining_usage(svc)
        out = dict(step="s2_backend_list", time_utc=H.now_utc(), backends=rows,
                   candidates_available={c: any(r["name"] == c for r in rows) for c in CANDIDATES},
                   usage_remaining_s=rem, usage_raw=raw)
        sha = H.dump_json(out, os.path.join(P["operator"], f"backends_{stamp}.json"))
        for r in sorted(rows, key=lambda r: r["name"]):
            H.say(f"{r['name']:<16} q={r.get('num_qubits')}  operational={r.get('operational')}  "
                  f"pending={r.get('pending_jobs')}  {r.get('processor_type')}")
        H.say(f"remaining usage (service.usage): {rem}  [UNVERIFIED field; confirm on the IBM dashboard]")
        H.say(f"-> backends_{stamp}.json sha256 {sha}")
        return 0
    if a.fake:
        backend = H.fake_heavy_hex_backend()
        name = "fake_heavy_hex"
    else:
        svc = H.runtime_service(cfg)
        backend = svc.backend(a.backend)
        name = a.backend
    basics = H.backend_basics(backend)
    st = status_row(backend) if not a.fake else dict(name=name, operational=True, pending_jobs=0)
    snap = H.calibration_snapshot(backend)
    t5 = H.t5_embeddings(H.snapshot_edges(snap))
    checks = dict(
        operational=bool(st.get("operational")),
        if_else=bool(basics["if_else"]),
        two_qubit_gate_is_cz=basics.get("two_qubit_gate") == "cz",
        enough_qubits=(basics.get("num_qubits") or 0) >= 5,
        t5_placements=len(t5),
        measure_2_present=bool(basics.get("measure_2_in_target") or basics.get("supported_instructions_has_measure_2")),
        default_rep_delay_s=basics.get("default_rep_delay_s"),
        rep_delay_range_s=basics.get("rep_delay_range_s"),
    )
    rd = basics.get("default_rep_delay_s")
    checks["rep_delay_within_pessimistic_model"] = (rd is None) or (rd <= 500e-6)
    if not a.fake:
        # ZERO-COST client-side check: can the registered caps (and the probe caps) be set as SamplerV2 options?
        # (no job is created; a server-side minimum can only show up at submission, guide 3.4 F11)
        campaign, _, _ = H.load_campaign(cfg)
        caps = {j["name"]: int(j["max_execution_time_s"]) for j in campaign["jobs"]}
        caps.update({f"probe_{k}": int(cfg["probe"][f"{k}_cap_s"]) for k in ("P1", "P1b", "P2")})
        opt = {}
        for cap_name, cap in caps.items():
            try:
                H.make_sampler(backend, cfg, cap)
                opt[cap_name] = dict(cap_s=cap, client_side_ok=True)
            except Exception as exc:
                opt[cap_name] = dict(cap_s=cap, client_side_ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
        checks["max_execution_time_client_side"] = opt
        checks["registered_caps_settable"] = all(v["client_side_ok"] for k, v in opt.items() if not k.startswith("probe_"))
    ok = checks["operational"] and checks["if_else"] and checks["two_qubit_gate_is_cz"] and checks["enough_qubits"] \
        and checks["t5_placements"] > 0 and checks.get("registered_caps_settable", True)
    out = dict(step="s2_backend", time_utc=H.now_utc(), backend=name, status=st, basics=basics, checks=checks, ok=ok,
               offline_fake=bool(a.fake))
    sha_b = H.dump_json(out, os.path.join(P["operator"], f"backend_{name}_{stamp}.json"))
    snap_path = os.path.join(P["operator"], f"calib_{name}_{stamp}.json")
    sha_c = H.dump_json(snap, snap_path)
    H.say(f"backend {name}: operational={checks['operational']} if_else={checks['if_else']} "
          f"2q={basics.get('two_qubit_gate')} qubits={basics.get('num_qubits')} T5 placements={len(t5)}")
    H.say(f"measure_2 present={checks['measure_2_present']} (record only: the registration forbids converting to measure_2)")
    H.say(f"default rep_delay={rd} s range={checks['rep_delay_range_s']}  (R5 model: base 250 us, pessimistic 500 us)")
    if "max_execution_time_client_side" in checks:
        H.say("max_execution_time settable (client side, no job): " + ", ".join(
            f"{k}={v['cap_s']}s:{'ok' if v['client_side_ok'] else 'REJECTED'}"
            for k, v in checks["max_execution_time_client_side"].items()))
    H.say(f"snapshot -> {snap_path}  sha256 {sha_c}   properties last update: {snap.get('properties_last_update')}")
    H.say(f"BACKEND CHECK {'OK' if ok else 'FAILED'} -> backend_{name}_{stamp}.json sha256 {sha_b}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
