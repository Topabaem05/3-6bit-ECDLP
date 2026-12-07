"""e2_runner.py -- R6 / X2: worker for e2_determinism.py.  Loads rule_s_v3.py BY PATH from a given directory (no sys.path
search of this repository), decides a fixed table set for both designs and saves every output array.

Usage (called by e2_determinism.py; python -I keeps the script directory off sys.path):
  python -I e2_runner.py <module_dir> <tables.npz> <out.npz> [--audit <audit.json>] [--shuffle <seed>]
--audit installs sys.addaudithook before importing the module and records every 'import' and 'open' event, so the
import/open closure of rule_s_v3.py can be checked (allowed: standard library, numpy, the module file, its prereg file,
the table file).
"""
import sys

AUDIT = "--audit" in sys.argv
EVENTS = {"import": [], "open": []}
if AUDIT:
    def _hook(event, args):
        if event == "import":
            EVENTS["import"].append(str(args[0]))
        elif event == "open":
            EVENTS["open"].append(str(args[0]))
    sys.addaudithook(_hook)

import importlib.util  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402

import numpy as np  # noqa: E402


def main():
    mod_dir, tables, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(mod_dir, "rule_s_v3.py"))
    S3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S3)
    z = np.load(tables)
    full, d0, d1, Ns = z["full"], z["d0"], z["d1"], z["N"]
    order = np.arange(len(full))
    if "--shuffle" in sys.argv:
        order = np.random.default_rng(int(sys.argv[sys.argv.index("--shuffle") + 1])).permutation(len(full))
    res = {}
    for tag, design in (("H", "H-direct/T5/(4,4)"), ("L", "L-direct/T5/(4,4)")):
        rs = S3.RuleS(design=design)
        acc = {}
        for N in np.unique(Ns):
            idx = order[Ns[order] == N]          # batch composition follows the (possibly shuffled) order
            r = rs.decide_batch(full[idx], d0[idx], d1[idx])
            for k in ("certified", "cert_key", "d_hat", "n_pass", "passes", "indep_reject", "d0_key", "d0_tie_size",
                      "log_EI", "pair_log_e"):
                acc.setdefault(k, []).append((idx, np.asarray(r[k])))
        for k, parts in acc.items():
            shape = parts[0][1].shape[1:]
            arr = np.zeros((len(full),) + shape, dtype=parts[0][1].dtype)
            for idx, v in parts:
                arr[idx] = v
            res[f"{tag}_{k}"] = arr
    np.savez_compressed(outp, **res)
    if AUDIT:
        stdlib = set(sys.stdlib_module_names)
        tops = sorted({m.split(".")[0] for m in EVENTS["import"]})
        nonstd = [m for m in tops if m not in stdlib and not m.startswith("_")]
        loaded = sorted({m.split(".")[0] for m in sys.modules})
        nonstd_loaded = [m for m in loaded if m not in stdlib and not m.startswith("_")]
        numpy_dir = os.path.dirname(os.path.dirname(np.__file__))
        py_prefix = os.path.realpath(sys.base_prefix)
        opened = sorted(set(EVENTS["open"]))
        other = [p for p in opened if not os.path.realpath(p).startswith(os.path.realpath(numpy_dir))
                 and not os.path.realpath(p).startswith(py_prefix)]
        audit = dict(nonstdlib_top_modules=nonstd_loaded, nonstdlib_import_attempts=nonstd, n_import_events=len(EVENTS["import"]), opened_outside_python_numpy=other,
                     rule_module_file=os.path.join(mod_dir, "rule_s_v3.py"), cwd=os.getcwd(),
                     sys_path=list(sys.path), scipy_imported="scipy" in sys.modules)
        with open(sys.argv[sys.argv.index("--audit") + 1], "w") as fh:
            json.dump(audit, fh, indent=1)


if __name__ == "__main__":
    main()
