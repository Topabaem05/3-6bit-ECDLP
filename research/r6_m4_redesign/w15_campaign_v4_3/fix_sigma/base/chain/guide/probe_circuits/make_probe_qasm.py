"""make_probe_qasm.py -- write the four probe circuits of chain R (hwlib.probe_circuits, unchanged w12/w13 design) as
OpenQASM 3 files once, so that the probes become FILES with a sha256 (v4.2: probes are registered jobs inside the 480 s
budget; s3_probe.py loads these files and refuses any byte difference from probe_manifest.json).

Usage: $PY -I make_probe_qasm.py            (run once by the PART chain; the files and the manifest are then fixed)
Checks: every file re-parses (qiskit.qasm3.loads) to a circuit whose QASM 3 dump is identical (round trip).
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ref"))
import hwlib as H  # noqa: E402
import qiskit  # noqa: E402
import qiskit.qasm3 as Q3  # noqa: E402

rows = []
for cid, qc in sorted(H.probe_circuits().items()):
    txt = Q3.dumps(qc)
    back = Q3.loads(txt)
    if Q3.dumps(back) != txt:
        raise SystemExit(f"{cid}: QASM 3 round trip differs")
    p = os.path.join(HERE, f"{cid}.qasm")
    with open(p, "w") as fh:
        fh.write(txt)
    rows.append(dict(id=cid, file=f"{cid}.qasm", sha256=hashlib.sha256(txt.encode()).hexdigest(),
                     num_qubits=back.num_qubits, cregs={r.name: r.size for r in back.cregs}))
man = dict(format="r6-probe-circuits/1", qiskit=qiskit.__version__, source="hwlib.probe_circuits() (w12/w13 design)",
           note="single-qubit probe circuits, no key, no campaign circuit; P1 = ALIGN x 2048, PAT x 512, PATC x 1024; "
                "P1b = MEMORY x 2048 (init_qubits=False); P2 = ALIGN x 16384 (cap below cost: cap-honour test)",
           circuits=rows)
with open(os.path.join(HERE, "probe_manifest.json"), "w") as fh:
    json.dump(man, fh, indent=1)
print(json.dumps(rows, indent=1))
