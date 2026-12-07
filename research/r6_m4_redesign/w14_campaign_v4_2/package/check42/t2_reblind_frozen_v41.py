"""t2_reblind_frozen_v41.py -- reblind_v4x.py on the FROZEN v4.1 registration (ef50bd3b...) into a THROWAWAY directory
outside the repository, derive_check.py public + referee, negative controls (output inside the repository refused;
tampered derived registration and tampered circuit detected), an empirical uniformity screen of sigma over repeated
derivations (positions of keys over sorted target IDs; chi-square, no ID stored), then the throwaway directory is
DELETED.  Writes out/t2_reblind_frozen_v41.json with counts and verdicts only (no ID, no key, no seed).

Usage: /Users/topamini/code/양자연구/.venv/bin/python -I -B t2_reblind_frozen_v41.py --scratch <dir outside every git tree>
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
R6 = os.path.dirname(os.path.dirname(PKG))
SEC = os.path.join(PKG, "secrets")
REG = os.path.join(R6, "w13_campaign_v4_1/campaign_v4_1.json")
SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
PY = sys.executable


def run(*args):
    r = subprocess.run([PY, "-I", "-B", *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--repeats", type=int, default=200)
    a = ap.parse_args()
    base = os.path.join(os.path.abspath(a.scratch), "t2_reblind_throwaway")
    if os.path.exists(base):
        shutil.rmtree(base)
    os.makedirs(base)
    out = dict(format="r6-w14-chain-t2/1", registration=SHA)
    inst = os.path.join(base, "inst")
    rc, txt = run(os.path.join(SEC, "reblind_v4x.py"), "prepare", "--registration", REG, "--registration-sha256", SHA,
                  "--out", inst)
    out["prepare_exit"] = rc
    info = json.loads(txt[txt.index("{"):txt.rindex("}") + 1]) if rc == 0 else {}
    out["n_reblinded"] = info.get("n_reblinded")
    rc1, t1 = run(os.path.join(SEC, "derive_check.py"), "--instance", inst)
    rc2, t2 = run(os.path.join(SEC, "derive_check.py"), "--instance", inst, "--referee")
    out["derive_check_public"] = dict(exit=rc1, last=t1.strip().splitlines()[-1])
    out["derive_check_referee"] = dict(exit=rc2, last=t2.strip().splitlines()[-1])
    modes = {}
    for d in ("referee_sealed", "operator"):
        modes[d] = oct(os.stat(os.path.join(inst, d)).st_mode & 0o777)
    modes["sealed_files"] = sorted({oct(os.stat(os.path.join(inst, "referee_sealed", f)).st_mode & 0o777)
                                    for f in os.listdir(os.path.join(inst, "referee_sealed"))})
    out["modes"] = modes
    # negatives
    inrepo = os.path.join(PKG, "_t2_must_not_exist")
    rc3, t3 = run(os.path.join(SEC, "reblind_v4x.py"), "prepare", "--registration", REG, "--registration-sha256", SHA,
                  "--out", inrepo)
    out["inside_repository_refused"] = rc3 != 0 and not os.path.exists(inrepo)
    rc4, _ = run(os.path.join(SEC, "reblind_v4x.py"), "prepare", "--registration", REG, "--registration-sha256", "0" * 64,
                 "--out", os.path.join(base, "wrongsha"))
    out["wrong_registration_sha_refused"] = rc4 != 0
    t = os.path.join(base, "tampered")
    shutil.copytree(inst, t)
    p = os.path.join(t, "public", "campaign_reblinded.json")
    D = json.load(open(p))
    D["jobs"][0]["pubs"][0]["shots"] = 4096
    json.dump(D, open(p, "w"), indent=1)
    I = json.load(open(os.path.join(t, "INSTANCE.json")))
    import hashlib
    I["derived_sha256"] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    json.dump(I, open(os.path.join(t, "INSTANCE.json"), "w"), indent=1)
    rc5, t5 = run(os.path.join(SEC, "derive_check.py"), "--instance", t)
    out["tampered_shots_detected"] = rc5 == 1 and "only_allowed_differences: False" in t5
    # sigma uniformity screen: position (in sorted target-ID order) of each key, over repeated derivations
    counts = [[0] * 10 for _ in range(10)]
    import importlib.util
    spec = importlib.util.spec_from_file_location("rbmod", os.path.join(SEC, "reblind_v4x.py"))
    RB = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RB)
    c41 = json.load(open(REG))
    RF = RB.load_verified(os.path.join(R6, "w10_tools/referee/referee.py"), c41["pins"]["w10_tools/referee/referee.py"],
                          "t2_referee")
    for i in range(a.repeats):
        d = os.path.join(base, f"rep{i}")
        rc, _ = run(os.path.join(SEC, "reblind_v4x.py"), "prepare", "--registration", REG, "--registration-sha256", SHA,
                    "--out", d)
        if rc != 0:
            out["repeat_failed"] = i
            break
        smap = RF.load_sealed(os.path.join(d, "referee_sealed", "sealed_map.json"))   # pinned referee code
        tids = sorted(k for k, v in smap.items() if v["role"] == "target")
        for pos, tid in enumerate(tids):
            counts[smap[tid]["key"] - 1][pos] += 1
        shutil.rmtree(d)
    n = sum(map(sum, counts))
    exp = n / 100.0
    chi2 = sum((c - exp) ** 2 / exp for row in counts for c in row)
    import random as _r
    rng = _r.Random(7)
    null = []
    for _ in range(2000):                          # null law of the same statistic for uniform permutations
        cc = [[0] * 10 for _ in range(10)]
        for _i in range(a.repeats):
            perm = list(range(10))
            rng.shuffle(perm)
            for pos, k in enumerate(perm):
                cc[k][pos] += 1
        null.append(sum((c - exp) ** 2 / exp for row in cc for c in row))
    pval = (1 + sum(1 for x in null if x >= chi2)) / (1 + len(null))
    out["sigma_uniformity"] = dict(repeats=a.repeats, cells=100, expected_per_cell=exp, chi2=chi2,
                                   null_mean=sum(null) / len(null), p_value_vs_simulated_null=pval,
                                   note="key x sorted-position counts over repeated derivations (no ID stored); the "
                                        "null law of Pearson's statistic for uniform permutations is simulated (2,000 "
                                        "sets); E = 90 under uniformity")
    shutil.rmtree(base)
    out["throwaway_deleted"] = not os.path.exists(base)
    out["ok"] = (out["prepare_exit"] == 0 and rc1 == 0 and rc2 == 0 and out["inside_repository_refused"] and
                 out["wrong_registration_sha_refused"] and out["tampered_shots_detected"] and out["throwaway_deleted"]
                 and modes["referee_sealed"] == "0o700" and modes["sealed_files"] == ["0o600"]
                 and out["sigma_uniformity"]["p_value_vs_simulated_null"] > 0.001)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "out", "t2_reblind_frozen_v41.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
