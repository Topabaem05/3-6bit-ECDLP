"""s1_build_verify.py -- build the final campaign circuits from PUBLIC points only, export OpenQASM 3 with blinded IDs,
and verify every file (MILESTONE C style).

Designs: primary H-direct / T5 / (4,4); backup H-direct / T5 / (4,3) (both from W4; every block re-verified by V-synth
with two independent paths incl. mqt.qcec; V-synth refuted no block).
Per design: 10 targets Q = [d]G (d = 1..10; the referee forms Q, the compiler only sees Q) and 2 KATs Q' = [k]G,
k in (3, 2) (W2 section 6: k != k^-1, different inverse pairs).
Blinding: opaque IDs T01..T10 / K01..K02 from a cryptographically random permutation (secrets); the ID -> Q map is
written ONLY to referee_sealed/sealed_manifest.json.  QASM headers carry no Q, no d, no CZ count.
Checks per file (w5lib.verify_qasm_text): qiskit.qasm3.loads; own qiskit->ops converter == own text parser; ops ==
the W4-evaluated circuit for the same public Q (so W4's noise results apply to exactly these files); native gates,
CZ only on T5 edges, only the 5 layout qubits; noiseless record distribution via (A) qiskit->R1 dmsim vs W2
ideal_joint and (B) own parser -> own branch simulator vs own Fejer ideal, both TVD <= 1e-12.
Negative controls: wrong-key ideal, deleted CZ, perturbed rz, ca/cb register names exchanged, KAT vs k^-1.
Output: qasm/<set>/*.qasm, qasm/manifest.json, analyst_view.json, referee_sealed/sealed_manifest.json, out/s1_verify.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_build_verify.py
"""
import json
import os
import re
import secrets
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import w5lib as V  # noqa: E402

t0 = time.time()
OUT = os.path.join(V.HERE, "out")
QDIR = os.path.join(V.HERE, "qasm")
SEAL = os.path.join(V.HERE, "referee_sealed")
for p in (OUT, QDIR, SEAL):
    os.makedirs(p, exist_ok=True)
SETS = {"primary_m44": V.PRIMARY, "backup_m43": V.BACKUP}
SEALED = os.path.join(SEAL, "sealed_manifest.json")

# ------------------------------------------------------------------ ID assignment (reuse if already sealed)
if os.path.exists(SEALED):
    old = json.load(open(SEALED))
    tmap = {cid: v["d"] for cid, v in old["targets"].items()}
    kmap = {cid: v["k"] for cid, v in old["kats"].items()}
    id_source = "reused existing sealed manifest"
else:
    keys = list(range(1, 11))
    perm = []
    while keys:
        perm.append(keys.pop(secrets.randbelow(len(keys))))
    tmap = {f"T{i + 1:02d}": d for i, d in enumerate(perm)}
    ks = list(V.KAT_KEYS)
    if secrets.randbelow(2):
        ks = ks[::-1]
    kmap = {"K01": ks[0], "K02": ks[1]}
    id_source = "fresh permutation from secrets (os.urandom)"

pts = V.referee_points()  # referee side
rows = []
sealed = dict(warning="REFEREE ONLY. Do not give this file (or the qasm/ files) to whoever runs the blind decoder.",
              id_source=id_source, targets={}, kats={}, files={})
manifest = dict(note="Operator manifest (no Q, no d). The analyst receives only analyst_view.json and the count tables.",
                sets={})
w4ops_dir = os.path.join(V.W4DIR, "circuits", "ops")
for sname, des in SETS.items():
    ma, mb = des["ma"], des["mb"]
    sdir = os.path.join(QDIR, sname)
    os.makedirs(sdir, exist_ok=True)
    entries = []
    for cid, key, role in [(c, d, "target") for c, d in sorted(tmap.items())] + [(c, k, "KAT") for c, k in sorted(kmap.items())]:
        Q = pts[key]
        ops, info, assign = V.compile_public(Q, des)  # compiler sees Q only
        w4f = os.path.join(w4ops_dir, f"{des['policy']}_{des['layout']}_m{ma}{mb}_d{key}.json")
        w4_equal = None
        if os.path.exists(w4f):
            w4_equal = V.ops_equal(ops, V.W.to_ops(json.load(open(w4f))["ops"]))
        hdr = [f"R6/W5 campaign v2 circuit {cid} (role: {role}) -- E(F_7): y^2 = x^3 + 2x + 6, r = 11, G = (1,3)",
               f"design: H-direct = R-variant a-stages (W1c, SPEC 8) + L-direct full-domain b-stages (W1a); layout T5; (m_a, m_b) = ({ma},{mb})",
               "the public input Q is withheld from this header for blinding (referee_sealed/ holds it)",
               "records: ca[i] -> record bit i, cb[i] -> record bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i (LSB-first)",
               "physical qubits $2,$3,$4,$16,$23 = local 0..4, control = $3 (package T5); remap with user_tools/campaign_tools.py (layout, prepare)",
               "simulation-verified only; nothing was submitted to IBM. Submission is the user's own action."]
        text = V.emit_qasm3(ops, V.T5_PHYS, hdr)
        path = os.path.join(sdir, f"{cid}.qasm")
        with open(path, "w") as fh:
            fh.write(text)
        ver = V.verify_qasm_text(text, V.T5_PHYS, key, ma, mb, expected_ops=ops)
        h = V.sha256_file(path)
        r = dict(set=sname, id=cid, role=role, file=os.path.relpath(path, V.HERE), sha256=h, ma=ma, mb=mb,
                 cz=ver["cz"], cz_depth=V.W.cz_depth(ops), n_1q=V.W.n1q(ops), register_qubits=assign,
                 stage_cz=[s["cz"] for s in info], equal_W4_evaluated_ops=w4_equal, **{k: v for k, v in ver.items() if k != "cz"})
        r["ok"] = bool(ver["ok"] and (w4_equal is not False))
        rows.append(r)
        entries.append(dict(id=cid, role=role, file=r["file"], sha256=h, cz=r["cz"], cz_depth=r["cz_depth"]))
        sealed["files"][f"{sname}/{cid}"] = dict(sha256=h, Q=list(Q), key=key, role=role, cz=r["cz"], stage_cz=r["stage_cz"])
        if role == "target":
            sealed["targets"][cid] = dict(d=key, Q=list(Q))
        else:
            sealed["kats"][cid] = dict(k=key, k_inverse=V.D.inverse_mod(key), Q=list(Q))
    manifest["sets"][sname] = dict(design=des, physical_qubits_local0to4=V.T5_PHYS, control_physical=V.T5_PHYS[1],
                                   circuits=entries)

# ------------------------------------------------------------------ negative controls (verifier must fail them)
neg = []
des = V.PRIMARY
cid0 = sorted(tmap)[0]
d0 = tmap[cid0]
txt0 = open(os.path.join(QDIR, "primary_m44", f"{cid0}.qasm")).read()
dwrong = d0 % 10 + 1
v = V.verify_qasm_text(txt0, V.T5_PHYS, dwrong, 4, 4)
neg.append(dict(control="target file scored against the ideal of a different key", tvd_A=v["tvd_A_qiskit_dmsim_vs_W2ideal"],
                tvd_B=v["tvd_B_ownparser_ownsim_vs_ownideal"], rejected=not v["ok"]))
t1 = re.sub(r"^cz \$\d+, \$\d+;\n", "", txt0, count=1, flags=re.M)
v = V.verify_qasm_text(t1, V.T5_PHYS, d0, 4, 4)
neg.append(dict(control="first CZ deleted", tvd_A=v["tvd_A_qiskit_dmsim_vs_W2ideal"], tvd_B=v["tvd_B_ownparser_ownsim_vs_ownideal"],
                rejected=not v["ok"]))
lines = txt0.splitlines(True)
# perturb an rz inside the first b-stage block (after the 4th measurement)
nme = 0
for i, ln in enumerate(lines):
    if ln.startswith("measure"):
        nme += 1
    if nme == 4 and ln.startswith("rz(") and "$3" not in ln:
        th = float(re.match(r"rz\(([^)]+)\)", ln).group(1))
        lines[i] = ln.replace(f"rz({th!r})", f"rz({th + 0.05!r})")
        break
v = V.verify_qasm_text("".join(lines), V.T5_PHYS, d0, 4, 4)
neg.append(dict(control="rz angle +0.05 rad on a register qubit in stage b0", tvd_A=v["tvd_A_qiskit_dmsim_vs_W2ideal"],
                tvd_B=v["tvd_B_ownparser_ownsim_vs_ownideal"], rejected=not v["ok"]))
tsw = txt0.replace("ca[", "@@[").replace("cb[", "ca[").replace("@@[", "cb[")
v = V.verify_qasm_text(tsw, V.T5_PHYS, d0, 4, 4)
neg.append(dict(control="register names ca/cb exchanged in the file (record-level a/b swap)", tvd_A=v["tvd_A_qiskit_dmsim_vs_W2ideal"],
                tvd_B=v["tvd_B_ownparser_ownsim_vs_ownideal"], rejected=not v["ok"],
                tvd_vs_ideal_of_d_inverse=V.tvd(V.D.records_to_uv(V.dmsim.run_statevector_branches(
                    V.localize(V.parse_qasm_text(tsw), V.T5_PHYS)), 4, 4), V.D.ideal_joint(V.D.inverse_mod(d0), 4, 4))))
kid = sorted(kmap)[0]
k0 = kmap[kid]
txtk = open(os.path.join(QDIR, "primary_m44", f"{kid}.qasm")).read()
v = V.verify_qasm_text(txtk, V.T5_PHYS, V.D.inverse_mod(k0), 4, 4)
neg.append(dict(control="KAT file scored against the ideal of k^-1", tvd_A=v["tvd_A_qiskit_dmsim_vs_W2ideal"],
                tvd_B=v["tvd_B_ownparser_ownsim_vs_ownideal"], rejected=not v["ok"]))

summary = dict(n_files=len(rows), n_ok=sum(r["ok"] for r in rows),
               max_tvd_A=max(r["tvd_A_qiskit_dmsim_vs_W2ideal"] for r in rows),
               max_tvd_B=max(r["tvd_B_ownparser_ownsim_vs_ownideal"] for r in rows),
               max_abs_diff_A_B=max(r["max_abs_diff_A_B_records"] for r in rows),
               all_equal_W4_ops=all(r["equal_W4_evaluated_ops"] for r in rows),
               negative_controls_all_rejected=all(n["rejected"] for n in neg),
               cz_range={s: [min(r["cz"] for r in rows if r["set"] == s and r["role"] == "target"),
                             max(r["cz"] for r in rows if r["set"] == s and r["role"] == "target")] for s in SETS},
               sec=time.time() - t0)
analyst = dict(note="Everything the blind analyst may see before unsealing: opaque IDs, roles, (m_a, m_b). "
                    "No Q, no d, no k, no circuit files, no CZ counts.",
               primary=dict(ma=4, mb=4, targets=sorted(tmap), kats=sorted(kmap)),
               backup=dict(ma=4, mb=3, targets=sorted(tmap), kats=sorted(kmap)),
               decoder=dict(module="research/r6_m4_redesign/w2_decoder/decoder.py",
                            sha256=V.sha256_file(os.path.join(V.R6, "w2_decoder", "decoder.py")), rule="R",
                            tau=V.D.TAU, g_min=V.D.G_MIN, z_v=V.D.Z_V))
sealed["verification_summary"] = summary
V.dumpj(sealed, SEALED)
V.dumpj(manifest, os.path.join(QDIR, "manifest.json"))
V.dumpj(analyst, os.path.join(V.HERE, "analyst_view.json"))
V.dumpj(dict(summary=summary, rows=rows, negative_controls=neg), os.path.join(OUT, "s1_verify.json"))
print(json.dumps(summary, indent=1))
for n in neg:
    print(n)
