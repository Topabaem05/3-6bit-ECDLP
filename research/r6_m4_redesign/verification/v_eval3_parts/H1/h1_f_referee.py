"""h1_f_referee.py -- V-eval3 / H1 FINAL referee comparison (the only step that opens a sealed file).

Compares this verifier's in-memory file -> (role, key) inference (own noiseless simulation of the delivered QASM3;
independently, delivered ops == compiler output for exactly one Q) with w8_hdirect/referee_sealed/sealed_manifest.json.
Writes agreement COUNTS only -- never the mapping.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402


def main():
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    ideals = {d: H.ideal_law(d) for d in range(1, 11)}
    import importlib.util
    spec = importlib.util.spec_from_file_location("ch_ref", os.path.join(H.W8, "compile_hdirect.py"))
    CH = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CH)
    comp = {d: CH.compile_public(7, 2, 6, H.G0, H.ec_mul(d, H.G0)) for d in range(1, 11)}
    mine = {}
    for c in man["circuits"]:
        ops, _ = H.load_qasm3(os.path.join(H.W8, "qasm", c["id"] + ".qasm"))
        if c["role"] == "kf":
            mine[c["id"]] = ("kf", None, None, None)
            continue
        Pm = H.law_from_probs256(H.sim_noiseless(ops))
        d_sim = min(ideals, key=lambda d: H.tvd(Pm, ideals[d]))
        d_cmp = [d for d in comp if comp[d]["ops"] == ops]
        mine[c["id"]] = (c["role"], d_sim, d_cmp[0] if len(d_cmp) == 1 else None,
                         comp[d_sim]["register_qubits"])
    sealed = json.load(open(os.path.join(H.W8, "referee_sealed", "sealed_manifest.json")))
    circ = sealed["circuits"]
    agree = dict(files=len(mine), in_sealed=0, role=0, key_by_noiseless_sim=0, key_by_compile_match=0,
                 placement=0, placement_field_present=0)
    for cid, (role, d_sim, d_cmp, plc) in mine.items():
        if cid not in circ:
            continue
        s = circ[cid]
        agree["in_sealed"] += 1
        agree["role"] += int(s.get("role") == role)
        agree["key_by_noiseless_sim"] += int(s.get("key") == d_sim)
        agree["key_by_compile_match"] += int(s.get("key") == d_cmp)
        rq = s.get("register_qubits", s.get("placement"))
        if rq is not None:
            agree["placement_field_present"] += 1
            agree["placement"] += int((role == "kf") or list(rq) == list(plc))
    agree["sealed_has_extra_ids"] = sorted(set(circ) - set(mine)) != []
    with open(os.path.join(HERE, "out", "h1_f_referee.json"), "w") as fh:
        json.dump(agree, fh, indent=1)
    print(json.dumps(agree, indent=1))


if __name__ == "__main__":
    main()
