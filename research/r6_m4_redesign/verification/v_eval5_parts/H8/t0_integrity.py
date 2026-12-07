"""t0_integrity.py -- registration sha256, every registration pin, block pins, and a protected-tree snapshot.

Usage: python -I -B t0_integrity.py before|after
The full path->sha256 snapshot is written to the session scratch (outside the repository; paths can contain IDs);
only counts and digests go to out/t0_integrity_<phase>.json.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8lib as L  # noqa: E402


def block_pins(c):
    out = {}
    def add(rel, sha):
        if rel and sha:
            out[str(rel).split(":")[0].strip()] = sha
    add(c["kf_g"]["module_file"], c["kf_g"]["module_sha256"])
    add(c["kf_g"]["wrapper_file"], c["kf_g"]["wrapper_sha256"])
    po = c["job_b_pub_order"]
    add(po["module_file"], po["module_sha256"])
    add(po["operator_module_file"], po["operator_module_sha256"])
    add(c["calibration_prejob"]["module_file"], c["calibration_prejob"]["module_sha256"])
    add("w9_rules3/rule_s_v3.py", c["rule"]["module_sha256"])
    add("w9_rules3/prereg_rule_s_v3.json", c["rule"]["prereg_sha256"])
    add("w10_tools/analyst/analyst.py", c["analyst"]["module_sha256"])
    add("w14_campaign_v4_2/" + c["analyst"]["allowlist_file"], c["analyst"]["allowlist_sha256"])
    add(c["duplicate_key_block"]["code"], c["duplicate_key_block"]["module_sha256"])
    add(c["randomisation_statistic"]["code"], c["randomisation_statistic"]["module_sha256"])
    rd = c["reblind_derivation"]
    for k in ("rule", "tool", "check"):
        add(rd[k + "_file"], rd[k + "_sha256"])
    return out


def main(phase):
    reg_sha = L.sha256_file(L.REG)
    side = open(os.path.join(L.R6, "w14_campaign_v4_2/campaign_v4_2.sha256")).read().split()[0]
    c = L.loadj(L.REG)
    pins = c["pins"]
    bad_pins = [k for k, v in pins.items() if not os.path.exists(os.path.join(L.R6, k)) or
                L.sha256_file(os.path.join(L.R6, k)) != v]
    bp = block_pins(c)
    bad_block = [k for k, v in bp.items() if not os.path.exists(os.path.join(L.R6, k)) or
                 L.sha256_file(os.path.join(L.R6, k)) != v]
    ha = c["hardware_package"]["hardened_audit"]["files"]
    ha_ok = all(pins.get(f) and L.sha256_file(os.path.join(L.R6, f)) == pins[f] for f in ha)
    chain_files = {k: v for k, v in pins.items() if k.startswith("w14_campaign_v4_2/integrate/chain/")}
    snap = L.tree_hashes(L.R6, skip_prefixes=("verification/v_eval5_parts",))
    snap_path = os.path.join(L.SCR, f"t0_tree_snapshot_{phase}.json")
    os.makedirs(L.SCR, exist_ok=True)
    L.dumpj(snap, snap_path)
    out = dict(phase=phase, time=L.now(), registration=L.REG_REL, registration_sha256=reg_sha,
               registration_sha256_expected=L.REG_SHA_EXPECTED, matches_expected=reg_sha == L.REG_SHA_EXPECTED,
               matches_sidecar=reg_sha == side, n_pins=len(pins), bad_pins=bad_pins, n_block_pins=len(bp),
               bad_block_pins=bad_block, hardened_audit_files=len(ha), hardened_audit_ok=ha_ok,
               n_chain_files_pinned=len(chain_files),
               tree=dict(n_files=len(snap), digest=L.digest_of_map(snap),
                         note="full snapshot kept in the session scratch only (paths may carry IDs)"))
    if phase == "after":
        before_p = os.path.join(L.SCR, "t0_tree_snapshot_before.json")
        if os.path.exists(before_p):
            b = L.loadj(before_p)
            changed = sorted(k for k in set(b) & set(snap) if b[k] != snap[k])
            added = sorted(set(snap) - set(b))
            removed = sorted(set(b) - set(snap))
            def top(lst):
                agg = {}
                for k in lst:
                    t = "/".join(k.split("/")[:2])
                    agg[t] = agg.get(t, 0) + 1
                return agg
            out["compare_with_before"] = dict(changed=len(changed), added=len(added), removed=len(removed),
                                              changed_by_dir=top(changed), added_by_dir=top(added),
                                              removed_by_dir=top(removed))
    L.dumpj(out, os.path.join(L.OUT, f"t0_integrity_{phase}.json"))
    print({k: v for k, v in out.items() if k != "tree"}, out["tree"])


if __name__ == "__main__":
    main(sys.argv[1])
