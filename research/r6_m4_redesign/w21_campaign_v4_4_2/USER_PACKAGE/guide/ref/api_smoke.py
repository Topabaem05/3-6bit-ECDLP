"""api_smoke.py -- NO-QPU conformance test of the installed qiskit-ibm-runtime against what chain R needs (H-D7 item 5;
PART api facts M01-M07).  The USER runs it in the operator venv before any submission.  It never creates an IBM job.

  $PY -I api_smoke.py --ws $WS offline   # no account: version pin, SamplerV2 class, option names for every registered
                                         # cap, LOCAL-mode run (fake backend, no IBM) of the registered per-PUB shot
                                         # lists of P1, PRE, A and B (client-side mixed-shots check, M01), usage parser
  $PY -I api_smoke.py --ws $WS account [--backend ibm_kingston]
                                         # after save_account: service.usage() key names (no identifiers stored),
                                         # remaining allowance BY NAME (M03), backend target if_else, a sampler with
                                         # every registered cap on the real backend object (no job)
Writes $WS/operator/api_smoke_<mode>.json; exit 0 only on PASS.  s3_probe.py submit (first QPU job) refuses without
both PASS records (non-rehearsal workspaces).  What it cannot show: server-side acceptance of mixed shots, the job
usage fields of a real job, row order, metadata echo by the server: probe P1 measures those (guide section 4).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402

FAKE_NAMES = ("FakeKingston", "FakeFez", "FakeMarrakesh", "FakeTorino")


def tiny_circuit(cid):
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    qc = QuantumCircuit(QuantumRegister(1, "q"), ClassicalRegister(4, "ca"), ClassicalRegister(4, "cb"))
    qc.measure(0, qc.cregs[0][0])
    qc.metadata = {"id": cid}
    return qc


def shot_lists(campaign, BV, R):
    out = {"PRE": [s for _c, _r, s in BV.job_pub_list(campaign, "PRE")]}
    for j in campaign["jobs"]:
        out[j["name"]] = [int(p["shots"]) for p in j["pubs"]]
    st = H.settings(campaign)
    for n in ("P1", "P1b", "P2"):
        if n in R["jobs"]:
            out[n] = [int(s) for _c, s in st["probe_jobs"][n]]
    return out


def usage_parser_selftest():
    cases = [({"usage": {"qpu_charge_time_seconds": 12.5, "status": "complete"}}, 12.5),
             ({"usage": {"qpu_charge_time_seconds": 0, "status": "pending"}}, None),
             ({"usage": {"quantum_seconds": 12}}, None),
             ({"usage": {"qpu_charge_time_seconds": float("nan"), "status": "complete"}}, None),
             ({}, None)]
    return all(H.parse_usage(m)["usage_s"] == want for m, want in cases)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("mode", choices=["offline", "account"])
    ap.add_argument("--backend", default=None)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, _, _ = H.load_campaign(cfg)
    BV, R = H.budget_rules(cfg, campaign, ws)
    st = H.settings(campaign)["runtime"]
    QR = H.runtime_module()
    chk = {}
    ver = getattr(QR, "__version__", None)
    is_stub = bool(getattr(QR, "__r6_stub__", False))
    chk["version_is_pin"] = dict(ok=H._semver_ge(ver, (0, 52)) or (is_stub and cfg.get("rehearsal")), installed=ver,
                                 pin=st["pin"], stub=is_stub)
    mod = getattr(QR.SamplerV2, "__module__", None)
    chk["sampler_is_server_side"] = dict(ok=mod == st["sampler_module"], module=mod, expected=st["sampler_module"])
    if a.mode == "offline":
        try:
            fp = __import__("qiskit_ibm_runtime.fake_provider", fromlist=list(FAKE_NAMES))
            fake = next((getattr(fp, n)() for n in FAKE_NAMES if hasattr(fp, n)), None)
        except Exception as exc:
            fake, chk["fake_provider_error"] = None, f"{type(exc).__name__}: {exc}"[:200]
        chk["fake_backend"] = dict(ok=fake is not None, name=getattr(fake, "name", None))
        opts = {}
        for jn, j in R["jobs"].items():
            try:
                s, rec = H.make_sampler(fake, campaign, j["cap_s"], tags=H.job_tags(cfg, campaign, jn))
                o = s.options
                opts[jn] = dict(ok=(o.max_execution_time == j["cap_s"] and o.dynamical_decoupling.enable is False and
                                    o.twirling.enable_gates is False and o.twirling.enable_measure is False and
                                    o.execution.init_qubits is True and list(o.environment.job_tags) ==
                                    H.job_tags(cfg, campaign, jn)), cap_s=j["cap_s"])
            except Exception as exc:
                opts[jn] = dict(ok=False, cap_s=j["cap_s"], error=f"{type(exc).__name__}: {exc}"[:300])
        chk["options_for_every_cap"] = dict(ok=all(v["ok"] for v in opts.values()), per_job=opts)
        runs = {}
        for jn, shots in shot_lists(campaign, BV, R).items():
            pubs = [(tiny_circuit(f"{jn}{i}"), None, s) for i, s in enumerate(shots)]
            try:
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    s = H.runtime_module().SamplerV2(mode=fake)
                    res = s.run(pubs).result()
                got = [int(pr.data.ca.num_shots) for pr in res]
                echo = [((getattr(pr, "metadata", None) or {}).get("circuit_metadata") or {}).get("id") for pr in res]
                runs[jn] = dict(ok=got == shots, shots=shots, got=got, metadata_echo_local=echo == [f"{jn}{i}" for i in
                                                                                                   range(len(shots))],
                                warnings=sorted({str(x.message)[:160] for x in w})[:5])
            except Exception as exc:
                runs[jn] = dict(ok=False, shots=shots, error=f"{type(exc).__name__}: {exc}"[:300])
        chk["registered_shot_lists_local"] = dict(ok=all(v["ok"] for v in runs.values()), per_job=runs,
                                                  note="client-side check only (M01); server acceptance is measured "
                                                       "by probe P1")
        chk["usage_parser"] = dict(ok=usage_parser_selftest())
    else:
        svc = H.runtime_service(cfg)
        try:
            u = svc.usage()
            keys = sorted(str(k) for k in u) if isinstance(u, dict) else []
        except Exception as exc:
            u, keys = None, []
            chk["usage_error"] = f"{type(exc).__name__}"
        rem, rec = H.remaining_usage(svc)
        chk["usage_fields"] = dict(ok=H.valid_number(rem), keys=keys, remaining_s=rem, source=rec.get("_source"),
                                   has_remaining_seconds="usage_remaining_seconds" in keys,
                                   has_ru_keys=any(k.endswith("_ru") for k in keys),
                                   note="no time field -> pass the dashboard value with --remaining-s at every step")
        names = []
        try:
            names = [b.name for b in svc.backends()]
        except Exception as exc:
            chk["backends_error"] = f"{type(exc).__name__}"
        bk = a.backend or next((n for n in ("ibm_kingston", "ibm_fez", "ibm_marrakesh") if n in names), None)
        chk["backend"] = dict(ok=bk in names, name=bk, available=names)
        if bk in names:
            b = svc.backend(bk)
            chk["if_else_in_target"] = dict(ok="if_else" in b.target.operation_names)
            opts = {}
            for jn, j in R["jobs"].items():
                try:
                    H.make_sampler(b, campaign, j["cap_s"], tags=H.job_tags(cfg, campaign, jn))
                    opts[jn] = dict(ok=True, cap_s=j["cap_s"])
                except Exception as exc:
                    opts[jn] = dict(ok=False, cap_s=j["cap_s"], error=f"{type(exc).__name__}: {exc}"[:300])
            chk["sampler_every_cap_real_backend"] = dict(ok=all(v["ok"] for v in opts.values()), per_job=opts)
        if not hasattr(svc, "jobs"):
            chk["jobs_listing"] = dict(ok=False, note="service.jobs() missing: reconcile by tags impossible")
        else:
            chk["jobs_listing"] = dict(ok=True)
    ok = all(v.get("ok", True) for v in chk.values() if isinstance(v, dict))
    out = dict(step=f"api_smoke_{a.mode}", time_utc=H.now_utc(), verdict="PASS" if ok else "FAIL", checks=chk)
    sha = H.dump_json(out, os.path.join(ws, "operator", f"api_smoke_{a.mode}.json"))
    H.event(ws, f"api_smoke_{a.mode}", verdict=out["verdict"])
    for k, v in chk.items():
        if isinstance(v, dict):
            H.say(f"  {k}: {'ok' if v.get('ok', True) else 'FAIL'}")
    H.say(f"API SMOKE ({a.mode}): {out['verdict']}  -> operator/api_smoke_{a.mode}.json sha256 {sha}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
