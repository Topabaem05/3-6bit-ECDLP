"""e12_referee_final.py -- V-eval3 FINAL referee comparison (the only script that opens sealed files).
Compares, in memory, the key of every delivered file found by own analysis (block search + noiseless law) with the
sealed map, and runs the registered pre-submission delivery audit (X3 circuit_audit.referee_circuit_audit) on the 13
delivered QASM files with the sealed map.  Writes AGGREGATE counts only (no ID, no key per ID).
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L
import importlib.util


def own_keys(manifest_path, base):
    man = L.loadj(manifest_path)
    out = {}
    for c in man["circuits"]:
        ops = L.qasm_ops(open(os.path.join(base, c["file"])).read())
        P0 = L.sv_law(ops)
        if c["role"] == "kf":
            out[c["id"]] = ("kf", None, L.tvd(P0, np.outer(P0.sum(1), P0.sum(0))))
        else:
            tv = [L.tvd(P0, L.IDEAL[d]) for d in L.KEYS]
            out[c["id"]] = (c["role"], int(np.argmin(tv)) + 1, min(tv))
    return out


def main():
    res = {}
    for name, man, sealed in (("H-direct", os.path.join(L.W8, "qasm", "manifest.json"),
                               os.path.join(L.W8, "referee_sealed", "sealed_manifest.json")),
                              ("L-direct", os.path.join(L.W8, "ldirect", "manifest.json"),
                               os.path.join(L.W8, "referee_sealed", "ldirect_sealed_manifest.json"))):
        mine = own_keys(man, L.W8)
        s = L.loadj(sealed)
        circ = s.get("circuits", s)
        n = match = role_ok = 0
        for cid, (role, k, tv) in mine.items():
            v = circ[cid]
            sk = v.get("key") if isinstance(v, dict) else v
            srole = v.get("role") if isinstance(v, dict) else None
            n += 1
            role_ok += int(srole in (None, role))
            match += int((sk in (None, 0, "") and k is None) or (k is not None and sk is not None and int(sk) == k))
        res[name] = dict(files=n, key_matches=match, role_matches=role_ok,
                         max_tvd_to_own_key_law=max(t for _, _, t in mine.values()),
                         sealed_ids_equal_delivered_ids=sorted(circ.keys()) == sorted(mine.keys()))
    spec = importlib.util.spec_from_file_location("x3_audit", os.path.join(L.W10, "referee", "circuit_audit.py"))
    CA = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CA)
    spec2 = importlib.util.spec_from_file_location("x3_ref", os.path.join(L.W10, "referee", "referee.py"))
    RF = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(RF)
    sealed = RF.load_sealed(os.path.join(L.W8, "referee_sealed", "sealed_manifest.json"))
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    a = CA.referee_circuit_audit({c["id"]: os.path.join(L.W8, c["file"]) for c in man["circuits"]}, sealed)
    res["registered_delivery_audit_on_delivered_qasm"] = dict(verdict=a["verdict"], n=a["n"], n_alarm=a["n_alarm"],
                                                              max_tvd=max(r.get("tvd_sealed", r.get("tvd_product", 0))
                                                                          for r in a["rows"].values()))
    kat_keys = sorted(v["key"] for v in sealed.values() if v["role"] == "kat")
    res["sealed_kat_key_set"] = kat_keys
    L.dumpj(res, os.path.join(L.V3, "out", "e12_referee_final.json"))
    print(res)


if __name__ == "__main__":
    main()
