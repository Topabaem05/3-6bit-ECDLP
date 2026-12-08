"""s4a_layout.py -- guide section 3: choose the T5 placement on the day's calibration snapshot.

Usage:
  $PY -I s4a_layout.py --ws $WS --snapshot $WS/operator/calib_<backend>_<UTC>.json [--top 8] [--pick 1 | --manual a,h,b,c,d]

The delivered circuits are written for physical qubits $2,$3,$4,$16,$23 (control = $3; edges 2-3, 3-4, 3-16, 16-23).
This script lists every placement (a, h, b, c, d) of that tree on the backend's coupling graph, drops placements that
fail the operator filters (CZ error, control readout, T1/T2; guide section 3), ranks the rest by a heuristic infidelity
proxy (CZ errors weighted by the AGGREGATE CZ count per template edge over all delivered circuits, 8 x control readout,
decoherence over 42.7 us) and records whether the placement lies inside the region covered by the registered
simulations (K-layered CZ, K-mcm5 readout, K-median x1.5 T1/T2).  v4.2: the filters and the simulated region are
REGISTERED (operator_chain.settings.layout); a chosen placement that fails them is not run (exit 1, no override).
Writes $WS/operator/layout_choice.json (physical qubits only; no circuit or key information).
"""
# v4.3 (H-D8 item 2): run only verified bytes
if __name__ == "__main__" and "__r6_verified__" not in globals():
    import os as _os, sys as _sys
    _os.execv(_sys.executable, [_sys.executable, "-I", "-B", _os.path.join(_os.path.dirname(
        _os.path.abspath(__file__)), "verified_run.py"), _os.path.abspath(__file__)] + _sys.argv[1:])
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hwlib as H  # noqa: E402


def edge_weights(cfg, campaign, st):
    """Aggregate CZ count per template edge over every delivered circuit of the campaign (operator side)."""
    import qiskit.qasm3 as Q3
    ids = sorted({str(p["id"]) for j in campaign["jobs"] for p in j["pubs"]})
    loc_edges = {tuple(sorted(e)): f"{e[0]}-{e[1]}" for e in st["local_edges"]}
    tot = {v: 0 for v in loc_edges.values()}

    def walk(circ, outer_map):
        for ci in circ.data:
            qs = [outer_map[circ.find_bit(q).index] for q in ci.qubits]
            if ci.operation.name == "cz":
                k = loc_edges.get(tuple(sorted(qs)))
                if k:
                    tot[k] += 1
            for blk in getattr(ci.operation, "blocks", ()) or ():
                walk(blk, {i: qs[i] for i in range(len(qs))})

    n = 0
    for cid in ids:
        qc = Q3.loads(H.read_delivered(cfg, campaign, cid))
        walk(qc, {i: i for i in range(qc.num_qubits)})
        n += 1
    return {k: v / max(1, n) for k, v in tot.items()}, n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ws", required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--pick", type=int, default=1, help="rank to choose among the placements that pass the filters")
    ap.add_argument("--manual", default=None, help="explicit placement a,h,b,c,d (physical qubits)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    ws = os.path.abspath(os.path.expanduser(a.ws))
    cfg = H.load_config(ws)
    campaign, csha, _ = H.load_campaign(cfg)
    st = H.settings(campaign)
    snap = H.load_json(a.snapshot)
    w, n_circ = edge_weights(cfg, campaign, st)
    embs = H.t5_embeddings(H.snapshot_edges(snap))
    rows = [H.score_layout(snap, e, w, st) for e in embs]
    good = sorted([r for r in rows if r["ok"]], key=lambda r: (not r["inside_simulated_region"], r["score"]))
    if a.manual:
        emb = tuple(int(x) for x in a.manual.split(","))
        if emb not in set(embs):
            raise SystemExit("REFUSED: the manual placement is not a T5 placement on this coupling graph")
        choice = H.score_layout(snap, emb, w, st)
        how = "manual"
    else:
        if not good:
            raise SystemExit("NO placement passes the registered filters: do not run today")
        if a.pick < 1 or a.pick > len(good):
            raise SystemExit(f"REFUSED: --pick {a.pick} is out of range 1..{len(good)}")
        choice = good[a.pick - 1]
        how = f"rank {a.pick}"
    out = dict(step="s4a_layout", time_utc=H.now_utc(), snapshot=os.path.abspath(a.snapshot),
               snapshot_sha256=H.sha256_file(a.snapshot), snapshot_taken_utc=snap.get("taken_utc"),
               backend=snap["backend"].get("name"), campaign_sha256=csha, template_local_qubits=st["local_qubits"],
               template_edges=st["local_edges"], edge_weights_mean_cz_per_circuit=w, n_circuits_weighted=n_circ,
               n_placements=len(rows), n_pass_filters=len(good), choice=choice, chosen_by=how,
               top=good[:a.top], filters=st["layout"],
               note="operator heuristics, not registered rules; terminal readout error is only a proxy of the "
                    "mid-circuit measurement error (the probe P1 measures the latter on the chosen control)")
    path = a.out or os.path.join(H.ws_paths(ws)["operator"], "layout_choice.json")
    sha = H.dump_json(out, path)
    H.say(f"placements {len(rows)}, passing filters {len(good)}; mean CZ per circuit by template edge: "
          + ", ".join(f"{k}:{v:.1f}" for k, v in w.items()))
    for i, r in enumerate(good[:a.top], 1):
        H.say(f"  #{i}: (a,h,b,c,d)={tuple(r['embedding'])} score={r['score']:.4f} ro(h)={r['control_readout_error']} "
              f"in-sim-region={r['inside_simulated_region']}")
    H.say(f"CHOSEN ({how}): {tuple(choice['embedding'])} control={choice['control_physical']} ok={choice['ok']} "
          f"inside simulated region={choice['inside_simulated_region']} {choice['outside_reasons'] or ''}")
    H.say(f"-> {path} sha256 {sha}")
    H.event(ws, "layout", ok=bool(choice["ok"]), inside_simulated_region=bool(choice["inside_simulated_region"]))
    if not choice["ok"] or not choice["inside_simulated_region"]:
        H.say("REGISTERED RULE (operator_chain.settings.layout): a placement that fails the filters or lies outside the "
              "simulated region is not run; choose another placement or do not run today")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
