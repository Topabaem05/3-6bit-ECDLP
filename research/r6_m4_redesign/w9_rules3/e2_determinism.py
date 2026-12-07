"""e2_determinism.py -- R6 / X2: determinism, float-noise robustness, isolation and pinning of rule_s_v3.py.

1. Fixed table set (out/e2_tables.npz): 9,000 natural tables (many laws, N = 1..65,536, tie-prone small N) and 3,000
   constructed exact-tie tables (D0 mirror-symmetric under v -> -v, which ties keys j and 11-j exactly).
2. e2_runner.py decides all tables for both designs in separate processes:
     run A: BLAS/OpenMP threads 1;  run B: threads 8;  run C: threads 1 again (repeat);
     run D: shuffled table order (different batch composition);
     run E: ISOLATED -- rule_s_v3.py and prereg_rule_s_v3.json copied into a fresh empty directory, cwd = another empty
            directory, python -I -B, import/open audit hook.
   Discrete outputs (certified, cert_key, d_hat, n_pass, passes, indep_reject, D0 key choice, tie-set size) must be
   identical in all runs; continuous outputs are compared bitwise and by max abs difference.
3. Pinning: a one-byte-tampered copy of the prereg, a wrong expected_sha256, the v2 prereg file, an unpinned dict, a
   missing design -- each must be refused.
Output: out/e2_determinism.json.  Run: /Users/topamini/code/양자연구/.venv/bin/python -I e2_determinism.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import x2lib as X  # noqa: E402

S3 = X.import_v3()
DISCRETE = ["certified", "cert_key", "d_hat", "n_pass", "passes", "indep_reject", "d0_key", "d0_tie_size"]
CONT = ["log_EI", "pair_log_e"]
SCR = os.environ.get("X2_SCRATCH", "/private/tmp/claude-501/s/460337186513/scratchpad")


def make_tables(path):
    rs = S3.RuleS(design=X.HD)
    laws = ([X.h_law(s, d) for s in ("K-median", "K-layered", "K-median-x2") for d in range(1, 11)]
            + [X.l_law(s, d) for s in ("K-median", "K-median-x2.5") for d in range(1, 11)]
            + [X.product_of_marginals(X.h_law("K-median", d)) for d in range(1, 11)]
            + [np.full(256, 1 / 256)]
            + [0.5 * X.h_law("K-median", j) + 0.5 * X.h_law("K-median", 11 - j) for j in range(1, 6)])
    Ns = [1, 2, 3, 4, 5, 6, 8, 9, 12, 16, 17, 32, 64, 256, 1024, 4096, 8192, 65536]
    rng = np.random.default_rng(X.seed("e2 tables"))
    F, A, B, NN, KIND = [], [], [], [], []
    per = max(1, 9000 // (len(laws) * len(Ns)))
    for N in Ns:
        for Q in laws:
            f, a, b = S3.sample_split(Q, N, per, rng, rs.split_num, rs.split_den)
            F.append(f)
            A.append(a)
            B.append(b)
            NN += [N] * per
            KIND += [0] * per
    tie_laws = [X.h_law("K-median", d) for d in range(1, 11)] + [X.l_law("K-median", d) for d in range(1, 11)]
    tieN = [8, 16, 64, 256, 1024, 4096, 8192, 16384, 65536]
    per_t = max(1, 3000 // (len(tie_laws) * len(tieN)))
    for N in tieN:
        n0, n1 = rs.split_sizes(N)
        for Q in tie_laws:
            s = rng.multinomial(n0 // 2, Q, size=per_t)
            a = s + X.mirror_v(s)
            b = rng.multinomial(n1, Q, size=per_t)
            F.append(a + b)
            A.append(a)
            B.append(b)
            NN += [N] * per_t
            KIND += [1] * per_t
    np.savez_compressed(path, full=np.concatenate(F).astype(np.int64), d0=np.concatenate(A).astype(np.int64),
                        d1=np.concatenate(B).astype(np.int64), N=np.array(NN), kind=np.array(KIND))
    return len(NN), int(np.sum(np.array(KIND) == 1))


def run(mod_dir, tables, outp, threads, cwd=None, extra=()):
    env = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": str(threads), "VECLIB_MAXIMUM_THREADS": str(threads),
           "OPENBLAS_NUM_THREADS": str(threads), "HOME": SCR}
    cmd = [X.PY, "-I", "-B", os.path.join(X.HERE, "e2_runner.py"), mod_dir, tables, outp] + list(extra)
    t = time.time()
    p = subprocess.run(cmd, env=env, cwd=cwd or SCR, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-3000:])
    return time.time() - t


def digest(z, keys):
    h = hashlib.sha256()
    for k in sorted(keys):
        h.update(k.encode())
        h.update(np.ascontiguousarray(z[k]).tobytes())
    return h.hexdigest()


def main():
    t0 = time.time()
    os.makedirs(SCR, exist_ok=True)
    tables = os.path.join(X.HERE, "out", "e2_tables.npz")
    ntab, ntie = make_tables(tables)
    work = tempfile.mkdtemp(prefix="x2_e2_", dir=SCR)
    outs = {}
    times = {}
    for name, thr, extra in (("A_threads1", 1, ()), ("B_threads8", 8, ()), ("C_threads1_repeat", 1, ()),
                             ("D_shuffled", 1, ("--shuffle", "12345"))):
        p = os.path.join(work, f"{name}.npz")
        times[name] = run(X.HERE, tables, p, thr, extra=extra)
        outs[name] = p
    # isolated run: module + prereg alone in a fresh empty directory; cwd = another empty directory
    iso_mod = tempfile.mkdtemp(prefix="x2_iso_mod_", dir=SCR)
    iso_cwd = tempfile.mkdtemp(prefix="x2_iso_cwd_", dir=SCR)
    for fn in ("rule_s_v3.py", "prereg_rule_s_v3.json"):
        shutil.copy2(os.path.join(X.HERE, fn), os.path.join(iso_mod, fn))
    listing_before = sorted(os.listdir(iso_mod))
    p = os.path.join(work, "E_isolated.npz")
    audit_path = os.path.join(work, "E_audit.json")
    times["E_isolated"] = run(iso_mod, tables, p, 1, cwd=iso_cwd, extra=("--audit", audit_path))
    outs["E_isolated"] = p
    with open(audit_path) as fh:
        audit = json.load(fh)
    audit["module_dir_listing"] = listing_before
    audit["module_dir_listing_after"] = sorted(os.listdir(iso_mod))
    allowed = {os.path.realpath(os.path.join(iso_mod, "rule_s_v3.py")),
               os.path.realpath(os.path.join(iso_mod, "prereg_rule_s_v3.json")),
               os.path.realpath(tables), os.path.realpath(p)}
    pyc_dir = os.path.realpath(os.path.join(iso_mod, "__pycache__"))
    audit["opened_not_allowed"] = [q for q in audit["opened_outside_python_numpy"] if os.path.realpath(q) not in allowed
                                   and not (os.path.dirname(os.path.realpath(q)) == pyc_dir
                                            and os.path.basename(q).startswith("rule_s_v3."))]
    audit["note_pyc"] = ("an attempted read of the module's own bytecode cache (__pycache__/rule_s_v3.*.pyc) is allowed; "
                         "with python -B no cache file is written (module_dir_listing_after)")
    # strip absolute scratch paths from the public record (keep only basenames)
    audit["opened_outside_python_numpy"] = [os.path.basename(q) for q in audit["opened_outside_python_numpy"]]
    audit["opened_not_allowed"] = [os.path.basename(q) for q in audit["opened_not_allowed"]]
    for k in ("rule_module_file", "cwd"):
        audit[k] = os.path.basename(audit[k])
    audit.pop("sys_path", None)
    # ---- compare
    Z = {k: np.load(v) for k, v in outs.items()}
    ref = Z["A_threads1"]
    keys_disc = [f"{t}_{k}" for t in ("H", "L") for k in DISCRETE]
    keys_cont = [f"{t}_{k}" for t in ("H", "L") for k in CONT]
    comp = {}
    for name, z in Z.items():
        dmis = {k: int(np.sum(np.any((z[k] != ref[k]).reshape(len(z[k]), -1), axis=1))) for k in keys_disc}
        cmax = {k: float(np.nanmax(np.abs(z[k] - ref[k]))) for k in keys_cont}
        cbit = {k: bool(np.array_equal(z[k], ref[k], equal_nan=True)) for k in keys_cont}
        comp[name] = dict(discrete_mismatch_tables=dmis, continuous_max_abs_diff=cmax, continuous_bitwise_equal=cbit,
                          digest_discrete=digest(z, keys_disc), seconds=times[name])
    # within-process repeat
    zt = np.load(tables)
    rs = S3.RuleS(design=X.HD)
    sel = zt["N"] == 8
    r1 = rs.decide_batch(zt["full"][sel], zt["d0"][sel], zt["d1"][sel])
    r2 = rs.decide_batch(zt["full"][sel], zt["d0"][sel], zt["d1"][sel])
    within = bool(all(np.array_equal(r1[k], r2[k], equal_nan=True) for k in r1))
    # tie statistics of the table set (reference run)
    kind = zt["kind"]
    ties = {}
    for t in ("H", "L"):
        ts = ref[f"{t}_d0_tie_size"]
        ties[t] = dict(tables_with_tie_any_component=int(np.sum(np.any(ts >= 2, axis=1))),
                       constructed_tie_tables_with_tie=int(np.sum(np.any(ts[kind == 1] >= 2, axis=1))),
                       constructed_tie_tables=int(np.sum(kind == 1)),
                       certified_constructed=int(ref[f"{t}_certified"][kind == 1].sum()),
                       certified_natural=int(ref[f"{t}_certified"][kind == 0].sum()))
    # ---- pinning tests
    pin = {}
    tmp = tempfile.mkdtemp(prefix="x2_pin_", dir=SCR)
    src = os.path.join(X.HERE, "prereg_rule_s_v3.json")
    bad = os.path.join(tmp, "prereg_rule_s_v3.json")
    raw = bytearray(open(src, "rb").read())
    i = raw.index(b'"alpha1": 1e-07')
    raw[i + len('"alpha1": 1e-0')] = ord("6")          # alpha1 1e-07 -> 1e-06
    open(bad, "wb").write(bytes(raw))

    def refused(fn):
        try:
            fn()
            return False
        except Exception as e:  # noqa: BLE001
            return type(e).__name__ + ": " + str(e)[:90]

    pin["tampered_prereg_alpha1"] = refused(lambda: S3.RuleS(bad, design=X.HD))
    pin["wrong_expected_sha256"] = refused(lambda: S3.RuleS(design=X.HD, expected_sha256="0" * 64))
    pin["v2_prereg_file"] = refused(lambda: S3.RuleS(os.path.join(X.W6, "prereg_rule_s.json"), design=X.HD))
    pin["unpinned_dict"] = refused(lambda: S3.RuleS(json.load(open(src)), design=X.HD))
    pin["missing_design"] = refused(lambda: S3.RuleS().decide_cells(np.zeros(8, int)))
    pin["correct_expected_sha256_accepted"] = not refused(
        lambda: S3.RuleS(design=X.HD, expected_sha256=S3.PREREG_V3_SHA256))
    pin["embedded_sha256"] = S3.PREREG_V3_SHA256
    pin["prereg_file_sha256"] = S3.file_sha256(src)
    shutil.rmtree(tmp, ignore_errors=True)
    allok = (all(all(v == 0 for v in c["discrete_mismatch_tables"].values()) for c in comp.values())
             and within and set(audit["nonstdlib_top_modules"]) <= {"numpy"} and not audit["opened_not_allowed"]
             and all(isinstance(v, str) for k, v in pin.items() if k in ("tampered_prereg_alpha1", "wrong_expected_sha256",
                                                                         "v2_prereg_file", "unpinned_dict",
                                                                         "missing_design"))
             and pin["correct_expected_sha256_accepted"])
    out = dict(n_tables=ntab, n_constructed_tie_tables=ntie, runs=comp, within_process_repeat_identical=within,
               tie_statistics=ties, isolation_audit=audit, pinning=pin, all_checks_pass=bool(allok),
               rule_s_v3_sha256=S3.file_sha256(os.path.join(X.HERE, "rule_s_v3.py")), seconds=time.time() - t0)
    with open(os.path.join(X.HERE, "out", "e2_determinism.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(iso_mod, ignore_errors=True)
    shutil.rmtree(iso_cwd, ignore_errors=True)
    print(json.dumps({k: out[k] for k in ("n_tables", "n_constructed_tie_tables", "within_process_repeat_identical",
                                          "all_checks_pass")}, indent=1))
    for name, c in comp.items():
        print(name, "discrete mismatches", sum(c["discrete_mismatch_tables"].values()), "cont bitwise",
              all(c["continuous_bitwise_equal"].values()), "max diff", max(c["continuous_max_abs_diff"].values()),
              f"{c['seconds']:.0f} s")
    print("audit", json.dumps(audit, indent=1))
    print("pinning", json.dumps(pin, indent=1))
    print("ties", json.dumps(ties, indent=1))


if __name__ == "__main__":
    main()
