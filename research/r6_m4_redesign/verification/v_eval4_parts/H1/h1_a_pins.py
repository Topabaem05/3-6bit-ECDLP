"""h1_a_pins.py -- V-eval4 / H1 part A: is the H1 delivery of campaign v4.1 byte-identical to campaign v4 rev 1?

Checks (own code; reads files only):
  A1  registration sha256 (start), base registration sha256 = 6763d569..., revisions file consistent
  A2  every pin of rev 1 is present in v4.1 with the same sha256; every v4.1 pin matches the file on disk now
  A3  delivery-relevant registration sections equal rev 1 (design, registers, kat_key_set, N_T, calibration, jobs,
      probes, paths, order_guard, second_attempt, rule); rev-1 operator-procedure items on circuits / transpile kept
  A4  circuit bundle: every w8_hdirect/qasm/<ID>.qasm matches the pinned operator manifest; manifest IDs = job IDs;
      roles; physical placement of the manifest = compiler PHYS; CALA..CALD pinned and on disk
  A5  compiler: compile_hdirect.py pin equal, its embedded LIB_SHA256 = library pin = library file; kf_build.py
      (new pin in v4.1, hardened audit file) equal to the bytes on disk and unchanged since before rev 1 froze
  A6  Job B PUB-order commitment covers the same registered Job B ID list (registered_ids_sha256 recomputed)
  A7  snapshot: w8 tree digest recomputed the way the freeze snapshot describes is NOT attempted (method unknown);
      instead the mtimes of the w8 delivery files are reported (all before the rev-1 freeze)
Output: out/h1_a_pins.json
"""
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as L  # noqa: E402

t0 = time.time()
res = dict(part="A pins / bytes", time_start=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
res["reg_v41_sha256_start"] = L.sha256_file(L.REG_V41)
res["reg_v4_sha256"] = L.sha256_file(L.REG_V4)
v41 = L.loadj(L.REG_V41)
v4 = L.loadj(L.REG_V4)
issues = []

# ---------------------------------------------------------------- A1
a1 = dict(base_registration=v41.get("base_registration"),
          base_sha_ok=v41.get("base_registration", {}).get("sha256") == L.REG_V4_SHA,
          v4_file_sha_ok=res["reg_v4_sha256"] == L.REG_V4_SHA)
rev = L.loadj(L.rp("w13_campaign_v4_1/campaign_v4_1_revisions.json"))
a1["revisions_new_sha_equals_file"] = rev[-1]["new_sha256"] == res["reg_v41_sha256_start"]
a1["revisions_old_sha_equals_rev1"] = rev[-1]["old_sha256"] == L.REG_V4_SHA
pub = open(L.rp("w13_campaign_v4_1/campaign_v4_1.sha256")).read().split()[0]
a1["published_sha_file_equals"] = pub == res["reg_v41_sha256_start"]
a1["amendment_items"] = v41.get("amendment", {}).get("items")
a1["frames_enabled"] = v41.get("amendment", {}).get("frames", {}).get("enabled")
res["A1"] = a1

# ---------------------------------------------------------------- A2
p4, p41 = v4["pins"], v41["pins"]
same = [k for k in p4 if p41.get(k) == p4[k]]
changed = [k for k in p4 if k in p41 and p41[k] != p4[k]]
dropped = [k for k in p4 if k not in p41]
added = sorted(k for k in p41 if k not in p4)
disk = {}
for k, h in p41.items():
    path = L.rp(k)
    disk[k] = dict(exists=os.path.exists(path), ok=os.path.exists(path) and L.sha256_file(path) == h)
res["A2"] = dict(n_rev1_pins=len(p4), n_v41_pins=len(p41), n_rev1_pins_equal=len(same), rev1_pins_changed=changed,
                 rev1_pins_dropped=dropped, added=added, n_disk_ok=sum(v["ok"] for v in disk.values()),
                 disk_mismatch=[k for k, v in disk.items() if not v["ok"]])

# ---------------------------------------------------------------- A3
SECT = ["design", "registers", "kat_key_set", "N_T", "calibration", "jobs", "probes", "paths", "order_guard",
        "second_attempt", "rule"]
sect = {s: json.dumps(v4.get(s), sort_keys=True) == json.dumps(v41.get(s), sort_keys=True) for s in SECT}
op4, op41 = v4["operator_procedure"], v41["operator_procedure"]
circ_items = [s for s in op4 if s.startswith("Circuits:") or s.startswith("Transpile")]
res["A3"] = dict(sections_equal=sect, all_equal=all(sect.values()),
                 rev1_operator_items_on_circuits_and_transpile=len(circ_items),
                 rev1_operator_items_on_circuits_and_transpile_kept_verbatim=all(s in op41 for s in circ_items),
                 design=v41["design"])

# ---------------------------------------------------------------- A4
man_rel = "w8_hdirect/qasm/manifest.json"
man = L.loadj(L.rp(man_rel))
rows = []
for c in man["circuits"]:
    path = L.rp(os.path.join("w8_hdirect", c["file"]))
    rows.append(dict(id=c["id"], role=c["role"], ok=L.sha256_file(path) == c["sha256"]))
job_ids = {}
for j in v41["jobs"]:
    for p in j["pubs"]:
        job_ids.setdefault(p["id"], set()).add(p["role"])
man_ids = {r["id"]: r["role"] for r in rows}
non_cal = {i: r for i, r in job_ids.items() if not i.startswith("CAL")}
roles_cnt = {}
for r in rows:
    roles_cnt[r["role"]] = roles_cnt.get(r["role"], 0) + 1
cal_rows = {}
for cid, rel in v41["calibration"]["circuits"].items():
    cal_rows[cid] = dict(file=rel, pinned=rel in p41, pin_equal_rev1=p41.get(rel) == p4.get(rel),
                         disk_ok=L.sha256_file(L.rp(rel)) == p41.get(rel))
res["A4"] = dict(manifest=man_rel, manifest_pin_ok=L.sha256_file(L.rp(man_rel)) == p41[man_rel],
                 manifest_pin_equal_rev1=p41[man_rel] == p4[man_rel],
                 n_circuits=len(rows), n_sha_ok=sum(r["ok"] for r in rows), roles=roles_cnt,
                 manifest_ids_equal_job_ids=set(man_ids) == set(non_cal),
                 roles_agree=all(man_ids[i] in non_cal[i] and len(non_cal[i]) == 1 for i in non_cal),
                 placement_manifest=man["design"]["physical_qubits_local0to4"],
                 control_physical=man["design"]["control_physical"], cal=cal_rows,
                 job_A_ids=[p["id"] for p in v41["jobs"][0]["pubs"]],
                 job_B_n=len(v41["jobs"][1]["pubs"]))

# ---------------------------------------------------------------- A5
src = open(L.rp("w8_hdirect/compile_hdirect.py")).read()
emb = None
for line in src.splitlines():
    if line.startswith("LIB_SHA256"):
        emb = line.split("=", 1)[1].strip().strip('"')
lib_rel = "w8_hdirect/lib/lib_hdirect_T5_by_table.json"
kfb = "w8_hdirect/kf_build.py"
mt = {rel: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(L.rp(rel))))
      for rel in ["w8_hdirect/compile_hdirect.py", lib_rel, kfb, man_rel, "w8_hdirect/w8lib.py"]}
qasm_mt = max(os.path.getmtime(L.rp(os.path.join("w8_hdirect", c["file"]))) for c in man["circuits"])
res["A5"] = dict(compiler_pin_equal_rev1=p41["w8_hdirect/compile_hdirect.py"] == p4["w8_hdirect/compile_hdirect.py"],
                 compiler_disk_ok=disk["w8_hdirect/compile_hdirect.py"]["ok"],
                 compiler_embedded_lib_sha=emb, lib_pin=p41[lib_rel], lib_disk=L.sha256_file(L.rp(lib_rel)),
                 lib_consistent=(emb == p41[lib_rel] == L.sha256_file(L.rp(lib_rel)) == p4[lib_rel]),
                 kf_build_pin=p41.get(kfb), kf_build_disk_ok=disk.get(kfb, {}).get("ok"),
                 mtimes=mt, latest_qasm_mtime=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(qasm_mt)),
                 rev1_created=v4.get("created"))
# compiler PHYS / CONTROL constants
phys_line = [ln for ln in src.splitlines() if ln.startswith("PHYS")][0]
res["A5"]["compiler_PHYS_line"] = phys_line

# ---------------------------------------------------------------- A6  (registered Job B ID list commitment)
ids_B = [p["id"] for p in v41["jobs"][1]["pubs"]]
cands = {
    "json.dumps(ids)": json.dumps(ids_B),
    "json.dumps(ids, separators=(',',':'))": json.dumps(ids_B, separators=(",", ":")),
    "json.dumps(ids, sort_keys=True)": json.dumps(ids_B, sort_keys=True),
}
hit = {k: L.sha256_bytes(v.encode()) == v41["job_b_pub_order"]["registered_ids_sha256"] for k, v in cands.items()}
res["A6"] = dict(n_ids=len(ids_B), registered_ids_sha256=v41["job_b_pub_order"]["registered_ids_sha256"],
                 recomputed_match=hit, any_match=any(hit.values()),
                 job_B_equal_rev1=[p["id"] for p in v4["jobs"][1]["pubs"]] == ids_B)

# ---------------------------------------------------------------- verdict pieces
ok = (a1["base_sha_ok"] and a1["v4_file_sha_ok"] and a1["revisions_new_sha_equals_file"]
      and a1["published_sha_file_equals"] and not changed and not dropped
      and res["A2"]["n_disk_ok"] == len(p41) and res["A3"]["all_equal"]
      and res["A3"]["rev1_operator_items_on_circuits_and_transpile_kept_verbatim"]
      and res["A4"]["manifest_pin_ok"] and res["A4"]["n_sha_ok"] == res["A4"]["n_circuits"] == 13
      and res["A4"]["manifest_ids_equal_job_ids"] and res["A4"]["roles_agree"]
      and all(c["disk_ok"] and c["pin_equal_rev1"] for c in cal_rows.values())
      and res["A5"]["compiler_pin_equal_rev1"] and res["A5"]["compiler_disk_ok"] and res["A5"]["lib_consistent"]
      and res["A5"]["kf_build_disk_ok"])
res["delivery_bytes_unchanged"] = bool(ok)
res["reg_v41_sha256_end"] = L.sha256_file(L.REG_V41)
res["sec"] = round(time.time() - t0, 2)
L.dumpj(res, os.path.join(L.OUT, "h1_a_pins.json"))
print(json.dumps({k: res[k] for k in ("reg_v41_sha256_start", "delivery_bytes_unchanged", "sec")}, indent=1))
print("A2", {k: res["A2"][k] for k in ("n_rev1_pins", "n_v41_pins", "n_rev1_pins_equal", "rev1_pins_changed",
                                        "rev1_pins_dropped", "n_disk_ok", "disk_mismatch")})
print("A3", res["A3"]["sections_equal"], res["A3"]["rev1_operator_items_on_circuits_and_transpile_kept_verbatim"])
print("A4", {k: res["A4"][k] for k in ("manifest_pin_ok", "n_circuits", "n_sha_ok", "roles", "manifest_ids_equal_job_ids",
                                        "roles_agree", "placement_manifest", "control_physical")})
print("A4 cal", res["A4"]["cal"])
print("A5", {k: res["A5"][k] for k in ("compiler_pin_equal_rev1", "compiler_disk_ok", "lib_consistent",
                                        "kf_build_disk_ok", "mtimes", "latest_qasm_mtime", "rev1_created",
                                        "compiler_PHYS_line")})
print("A6", res["A6"])
