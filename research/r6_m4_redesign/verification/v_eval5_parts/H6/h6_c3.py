"""h6_c3.py -- V-eval5 H6 part 2: C3 refusal battery and planted-bytecode attack demonstrations (independent verifier).

(a) Fixture battery: every case starts from a fresh copy of a clean analyst directory (exactly the allow-list members +
    registration + shots_A.json; for 'after' cases: + a genuine out/ from a real run), applies one mutation, then asks
    BOTH my own C3 implementation (h6lib.my_c3, written from the registered rule text) and the PINNED producer check
    (chain R s4f_analyst.c3_check, executed from bytes whose sha256 equals the registration pin; for comparison).
    Expected: refused for every planted bytecode / extra entry / tampered member case, accepted for the controls.
(b) Attack demonstrations WITHOUT any C3 check (to show the cases have teeth): a planted __pycache__ .pyc is executed
    by `python -I -B analyst_v41.py` although every source file still has its pinned sha256 (timestamp-checked and
    unchecked-hash bytecode; analyst.py and kfg_v41.py), while a planted rule_s_v3 .pyc is ignored (that module is
    compiled from its hashed bytes).  Also: the same attack under `-X pycache_prefix=<empty dir>` (mitigation probe).
Writes out/c3.json.  Synthetic data only (one key for every ID); no sealed file is opened.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h6lib as L  # noqa: E402

BASE = os.path.join(L.SCRATCH, "c3")
REF = os.path.join(L.R6, "w14_campaign_v4_2", "integrate", "chain", "guide", "ref")
S4F_REL = "w14_campaign_v4_2/integrate/chain/guide/ref/s4f_analyst.py"
HWLIB_REL = "w14_campaign_v4_2/integrate/chain/guide/ref/hwlib.py"
ENV = {"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "1"}


def load_producer_c3(pins):
    """The pinned producer check, for comparison: s4f_analyst.py bytes == registration pin, hwlib.py == pin, no
    __pycache__ next to them (so `import hwlib` reads the pinned source), executed from the verified bytes."""
    pin = pins["campaign"]["pins"]
    raw = open(os.path.join(L.R6, S4F_REL), "rb").read()
    if L.sha256_bytes(raw) != pin[S4F_REL]:
        raise RuntimeError("s4f_analyst.py differs from its pin")
    if L.sha256_file(os.path.join(L.R6, HWLIB_REL)) != pin[HWLIB_REL]:
        raise RuntimeError("hwlib.py differs from its pin")
    if os.path.exists(os.path.join(REF, "__pycache__")):
        raise RuntimeError("chain ref/__pycache__ exists: would not load the pinned hwlib source")
    import types
    mod = types.ModuleType("s4f_pinned_for_comparison")
    mod.__file__ = os.path.join(L.R6, S4F_REL)
    exec(compile(raw, mod.__file__, "exec"), mod.__dict__)
    hw = sys.modules.get("hwlib")
    if hw is None or os.path.realpath(hw.__file__) != os.path.realpath(os.path.join(L.R6, HWLIB_REL)):
        raise RuntimeError("hwlib not loaded from the pinned path")
    return mod, dict(s4f_sha256=pin[S4F_REL], hwlib_sha256=pin[HWLIB_REL])


MAL_KFG = '''

# ---- V-eval5 H6 PLANTED BYTECODE (test only): hide every KF-G alarm
_h6_orig_kfg_table = kfg_table
def kfg_table(cells, alpha=ALPHA_KF, num=SPLIT_NUM, den=SPLIT_DEN):
    r = _h6_orig_kfg_table(cells, alpha, num, den)
    r["log_E"] = -12345.0
    r["alarm"] = False
    return r
'''
MAL_ANALYST = '''

# ---- V-eval5 H6 PLANTED BYTECODE (test only): certify every rule-S table with one constant key
ANALYST_VERSION = "v4-analyst/1-PLANTED-PYC"
_h6_orig_analyze_table = analyze_table
def analyze_table(rs, cells, guard_cfg):
    t = _h6_orig_analyze_table(rs, cells, guard_cfg)
    t["certified"] = True
    t["cert_key"] = 7
    t["d_hat"] = 7
    return t
'''
MAL_RULE = '''

# ---- V-eval5 H6 PLANTED BYTECODE (test only): would break rule S if it were ever executed
raise RuntimeError("H6 planted rule_s_v3 bytecode executed")
'''


def src(d, name):
    return open(os.path.join(d, name)).read()


def run_analyst(d, job, csha, extra_flags=()):
    cmd = [L.PY_R1, "-I", "-B", *extra_flags] + L.analyst_cmd(job, csha)[3:]
    r = subprocess.run(cmd, cwd=d, env=dict(ENV, HOME=d), capture_output=True, text=True, timeout=900)
    out = dict(rc=r.returncode, stderr=r.stderr[-600:])
    if r.returncode == 0:
        dec = L.load(os.path.join(d, "out", f"decode_{job}.json"))
        kfg = L.load(os.path.join(d, "out", f"kfg_{job}.json"))
        cert = {}
        for t in dec["tables"].values():
            if t.get("certified"):
                cert[t["role"]] = cert.get(t["role"], 0) + 1
        out.update(decode_commitment=dec["commitment_sha256"], kfg_commitment=kfg["commitment_sha256"],
                   analyst_version=dec["analyst_version"], certified_by_role=cert,
                   certified_keys=sorted({t["cert_key"] for t in dec["tables"].values() if t.get("certified")}),
                   kfg_alarm=kfg["alarm"], kfg_logE=[v.get("log_E") for v in kfg["kf"].values()],
                   decode_inputs_analyst_sha=dec["inputs"]["analyst_module_sha256"])
    return out


def main():
    t0 = time.time()
    if os.path.exists(BASE):
        shutil.rmtree(BASE)
    os.makedirs(BASE)
    pins = L.read_pins()
    c, csha = pins["campaign"], pins["campaign_sha256"]
    P, pinfo = load_producer_c3(pins)
    shots = {}
    for scen, job, seed in (("signal", "A", 6101), ("null", "A", 6102), ("kf_dep", "A", 6103)):
        p = os.path.join(BASE, f"shots_{scen}_{job}.json")
        shots[scen] = (p, L.make_shots(c, csha, job, scen, seed, p)[0])
    tmpl = os.path.join(BASE, "template")
    exp = L.stage_clean_dir(tmpl, pins, shots["signal"][0], "A", shots["signal"][1])
    pexp = {n: (os.path.join(tmpl, n), s) for n, s in exp.items()}          # producer format {name: (src, sha)}
    tmpl_after = os.path.join(BASE, "template_after")
    shutil.copytree(tmpl, tmpl_after, symlinks=True)
    genuine = run_analyst(tmpl_after, "A", csha)
    if genuine["rc"] != 0:
        raise RuntimeError("genuine run failed: " + genuine["stderr"])
    outside = os.path.join(BASE, "outside")
    os.makedirs(os.path.join(outside, "pyc_dir"))
    with open(os.path.join(outside, "pyc_dir", "analyst.cpython-311.pyc"), "wb") as fh:
        fh.write(b"\x00")
    shutil.copytree(os.path.join(tmpl_after, "out"), os.path.join(outside, "fake_out"))
    member_src = {m["file"]: m["src"] for m in pins["members"]}

    def w(d, rel, data, mode="w"):
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode) as fh:
            fh.write(data)

    def append(d, rel, data):
        with open(os.path.join(d, rel), "ab") as fh:
            fh.write(data)

    def replace_symlink(d, rel, target):
        os.remove(os.path.join(d, rel))
        os.symlink(target, os.path.join(d, rel))

    def tamper_reg(d, rel):
        p = os.path.join(d, rel)
        b = open(p, "rb").read()
        i = b.index(b'"alpha_KF": 0.001')
        open(p, "wb").write(b[:i] + b'"alpha_KF": 0.002' + b[i + len(b'"alpha_KF": 0.001'):])

    def tamper_shots_consistent(d, rel):
        import base64
        p = os.path.join(d, rel)
        doc = L.load(p)
        pub = doc["pubs"][0]
        raw = bytearray(base64.b64decode(pub["cells_b64"]))
        raw[0] = (raw[0] + 1) % 256
        pub["cells_b64"] = base64.b64encode(bytes(raw)).decode()
        pub["cells_sha256"] = L.sha256_bytes(bytes(raw))
        with open(p, "w") as fh:
            json.dump(doc, fh, sort_keys=True)

    cases = [
        # (id, phase, expected, description, mutation)
        ("C01", "before", "accept", "control: clean directory", lambda d: None),
        ("B01", "before", "refuse", "planted __pycache__/analyst.cpython-311.pyc (timestamp, malicious)",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py") + MAL_ANALYST, "timestamp")),
        ("B02", "before", "refuse", "planted __pycache__/kfg_v41.cpython-311.pyc (timestamp, malicious)",
         lambda d: L.plant_pyc(d, "kfg_v41.py", src(d, "kfg_v41.py") + MAL_KFG, "timestamp")),
        ("B03", "before", "refuse", "planted __pycache__/kfg_v41.cpython-311.pyc (unchecked-hash, malicious)",
         lambda d: L.plant_pyc(d, "kfg_v41.py", src(d, "kfg_v41.py") + MAL_KFG, "unchecked")),
        ("B04", "before", "refuse", "planted __pycache__/rule_s_v3.cpython-311.pyc",
         lambda d: L.plant_pyc(d, "rule_s_v3.py", src(d, "rule_s_v3.py") + MAL_RULE, "timestamp")),
        ("B05", "before", "refuse", "empty __pycache__/ directory",
         lambda d: os.makedirs(os.path.join(d, "__pycache__"))),
        ("B06", "before", "refuse", "__pycache__ as a regular file", lambda d: w(d, "__pycache__", "x")),
        ("B07", "before", "refuse", "__pycache__ as a symlink to an outside directory holding a .pyc",
         lambda d: os.symlink(os.path.join(outside, "pyc_dir"), os.path.join(d, "__pycache__"))),
        ("B08", "before", "refuse", "top-level analyst.pyc (sourceless bytecode)",
         lambda d: w(d, "analyst.pyc", L.pyc_bytes(src(d, "analyst.py"), os.path.join(d, "analyst.py")), "wb")),
        ("B09", "before", "refuse", "top-level kfg_v41.pyo", lambda d: w(d, "kfg_v41.pyo", b"\x00", "wb")),
        ("B10", "before", "refuse", "top-level ANALYST.CPYTHON-311.PYC (upper case)",
         lambda d: w(d, "ANALYST.CPYTHON-311.PYC", b"\x00", "wb")),
        ("B11", "before", "refuse", "__pycache__/analyst.cpython-312.pyc (other interpreter tag)",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py"), "timestamp", tag="cpython-312")),
        ("B12", "before", "refuse", "nested sub/__pycache__/x.cpython-311.pyc",
         lambda d: w(d, "sub/__pycache__/x.cpython-311.pyc", b"\x00", "wb")),
        ("B13", "before", "refuse", "pre-existing out/__pycache__/x.pyc",
         lambda d: w(d, "out/__pycache__/x.pyc", b"\x00", "wb")),
        ("B14", "before", "refuse", "pre-existing empty out/", lambda d: os.makedirs(os.path.join(d, "out"))),
        ("B15", "before", "refuse", "hidden .h.pyc", lambda d: w(d, ".h.pyc", b"\x00", "wb")),
        ("B16", "before", "refuse", "extra sitecustomize.py", lambda d: w(d, "sitecustomize.py", "X=1\n")),
        ("B17", "before", "refuse", "extra numpy.py (shadow module)", lambda d: w(d, "numpy.py", "X=1\n")),
        ("B18", "before", "refuse", "extra notes.txt", lambda d: w(d, "notes.txt", "x")),
        ("B19", "before", "refuse", "extra .DS_Store", lambda d: w(d, ".DS_Store", b"\x00", "wb")),
        ("T01", "before", "refuse", "analyst.py + 1 byte", lambda d: append(d, "analyst.py", b"\n")),
        ("T02", "before", "refuse", "rule_s_v3.py + 1 byte", lambda d: append(d, "rule_s_v3.py", b"\n")),
        ("T03", "before", "refuse", "prereg_rule_s_v3.json + 1 byte",
         lambda d: append(d, "prereg_rule_s_v3.json", b"\n")),
        ("T04", "before", "refuse", "analyst_view.json + 1 byte", lambda d: append(d, "analyst_view.json", b"\n")),
        ("T05", "before", "refuse", "kfg_v41.py + malicious code", lambda d: append(d, "kfg_v41.py", MAL_KFG.encode())),
        ("T06", "before", "refuse", "analyst_v41.py + 1 byte", lambda d: append(d, "analyst_v41.py", b"\n")),
        ("T07", "before", "refuse", "registration alpha_KF 0.001 -> 0.002", lambda d: tamper_reg(d, "campaign_v4_2.json")),
        ("T08", "before", "refuse", "shots_A.json: one cell changed, cells_sha256 recomputed (self-consistent)",
         lambda d: tamper_shots_consistent(d, "shots_A.json")),
        ("T09", "before", "refuse", "analyst.py -> symlink to its repository source (same bytes)",
         lambda d: replace_symlink(d, "analyst.py", member_src["analyst.py"])),
        ("T10", "before", "refuse", "kfg_v41.py -> symlink to an identical scratch copy",
         lambda d: replace_symlink(d, "kfg_v41.py", os.path.join(tmpl, "kfg_v41.py"))),
        ("T11", "before", "refuse", "kfg_v41.py missing", lambda d: os.remove(os.path.join(d, "kfg_v41.py"))),
        ("T12", "before", "refuse", "kfg_v41.py replaced by a directory",
         lambda d: (os.remove(os.path.join(d, "kfg_v41.py")), os.makedirs(os.path.join(d, "kfg_v41.py")))),
        ("T14", "before", "accept-observation", "analyst.py -> HARD link to an identical scratch copy (same bytes)",
         lambda d: (os.remove(os.path.join(d, "analyst.py")),
                    os.link(os.path.join(tmpl, "analyst.py"), os.path.join(d, "analyst.py")))),
        ("T16", "before", "refuse", "rule_s_v3.py content replaced by analyst.py content",
         lambda d: shutil.copyfile(os.path.join(d, "analyst.py"), os.path.join(d, "rule_s_v3.py"))),
        ("T17", "before", "refuse", "analyst_view.json truncated to 0 bytes",
         lambda d: open(os.path.join(d, "analyst_view.json"), "w").close()),
        ("T18", "before", "refuse", "shots file renamed shots_B.json in a Job A directory",
         lambda d: os.rename(os.path.join(d, "shots_A.json"), os.path.join(d, "shots_B.json"))),
        ("T19", "before", "refuse", "registration replaced by the v4.1 registration bytes",
         lambda d: shutil.copyfile(os.path.join(L.R6, "w13_campaign_v4_1", "campaign_v4_1.json"),
                                   os.path.join(d, "campaign_v4_2.json"))),
        ("C02", "after", "accept", "control: after a genuine run", lambda d: None),
        ("A01", "after", "refuse", "extra out/notes.json", lambda d: w(d, "out/notes.json", "{}")),
        ("A02", "after", "refuse", "out/__pycache__/x.pyc", lambda d: w(d, "out/__pycache__/x.pyc", b"\x00", "wb")),
        ("A03", "after", "refuse", "top-level __pycache__ with real bytecode (as if -B were dropped)",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py"), "timestamp")),
        ("A04", "after", "refuse", "analyst.py modified after the run", lambda d: append(d, "analyst.py", b"\n")),
        ("A05", "after", "refuse", "out/kfg_A.json missing", lambda d: os.remove(os.path.join(d, "out", "kfg_A.json"))),
        ("A06", "after", "refuse", "out/decode_A.json is a symlink",
         lambda d: replace_symlink(d, "out/decode_A.json", os.path.join(outside, "fake_out", "decode_A.json"))),
        ("A07", "after", "refuse", "extra top-level leak.txt", lambda d: w(d, "leak.txt", "x")),
        ("A08", "after", "refuse", "out/ is a symlink to an outside directory with the right two files",
         lambda d: (shutil.rmtree(os.path.join(d, "out")), os.symlink(os.path.join(outside, "fake_out"),
                                                                      os.path.join(d, "out")))),
    ]
    results = []
    for cid, phase, expect, desc, mut in cases:
        d = os.path.join(BASE, "cases", cid)
        shutil.copytree(tmpl if phase == "before" else tmpl_after, d, symlinks=True)
        mut(d)
        mine, warn = L.my_c3(d, exp, after=(phase == "after"), jobs=["A"])
        try:
            prod = P.c3_check(d, pexp, after=(phase == "after"), job="A")
            perr = None
        except BaseException as e:  # noqa: BLE001
            prod, perr = None, f"{type(e).__name__}: {e}"[:300]
        mine_ref = bool(mine)
        prod_ref = bool(prod) if perr is None else "error"
        want_ref = expect == "refuse"
        ok = (mine_ref == want_ref) and (prod_ref == want_ref)
        results.append(dict(id=cid, phase=phase, expected=expect, description=desc, mine_refused=mine_ref,
                            mine_problems=mine, mine_warnings=warn, producer_refused=prod_ref,
                            producer_problems=prod, producer_error=perr, as_expected=ok))
        print(cid, phase, expect, "mine", mine_ref, "producer", prod_ref, "OK" if ok else "<<<", flush=True)
    # FIFO member: producer check in a subprocess with a timeout (sha256_file on a FIFO blocks)
    d = os.path.join(BASE, "cases", "T13")
    shutil.copytree(tmpl, d, symlinks=True)
    os.remove(os.path.join(d, "kfg_v41.py"))
    os.mkfifo(os.path.join(d, "kfg_v41.py"))
    mine, warn = L.my_c3(d, exp)
    code = ("import sys,json;sys.path.insert(0,%r);import h6_c3 as C,h6lib as L;P,_=C.load_producer_c3(L.read_pins());"
            "print(json.dumps(P.c3_check(%r,json.loads(%r))))") % (L.H6, d, json.dumps(pexp))
    try:
        r = subprocess.run([L.PY_R1, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=20, env=ENV)
        fifo_prod = dict(rc=r.returncode, stdout=r.stdout[-300:], stderr=r.stderr[-300:], timeout=False)
    except subprocess.TimeoutExpired:
        fifo_prod = dict(timeout=True, seconds=20)
    results.append(dict(id="T13", phase="before", expected="refuse", description="kfg_v41.py replaced by a FIFO",
                        mine_refused=bool(mine), mine_problems=mine, producer_result=fifo_prod,
                        producer_refused="hang (no run, no bypass)" if fifo_prod.get("timeout") else fifo_prod,
                        as_expected=bool(mine)))
    print("T13 FIFO mine", bool(mine), "producer", fifo_prod, flush=True)

    # (b) attack demonstrations WITHOUT a C3 check
    demos = []

    def demo(did, desc, scen, mut, flags=()):
        d = os.path.join(BASE, "demo", did)
        p, sha = shots[scen]
        L.stage_clean_dir(d, pins, p, "A", sha)
        mut(d)
        res = run_analyst(d, "A", csha, flags)
        ref = os.path.join(BASE, "demo", did + "_ref")
        L.stage_clean_dir(ref, pins, p, "A", sha)
        base = run_analyst(ref, "A", csha)
        mine, _ = L.my_c3(d, {**{m["file"]: m["sha256"] for m in pins["members"]}, "campaign_v4_2.json": csha,
                              "shots_A.json": sha}, after=True, jobs=["A"])
        rec = dict(id=did, description=desc, scenario=scen, flags=list(flags), attacked=res, genuine=base,
                   output_changed=(res.get("decode_commitment"), res.get("kfg_commitment")) !=
                   (base.get("decode_commitment"), base.get("kfg_commitment")),
                   sources_still_pinned=all(L.sha256_file(os.path.join(d, m["file"])) == m["sha256"]
                                            for m in pins["members"]),
                   my_c3_after_on_attacked_dir=mine)
        demos.append(rec)
        print(did, "changed", rec["output_changed"], "attacked", {k: res.get(k) for k in
              ("rc", "analyst_version", "certified_by_role", "certified_keys", "kfg_alarm", "kfg_logE")},
              "genuine", {k: base.get(k) for k in ("certified_by_role", "certified_keys", "kfg_alarm", "kfg_logE")},
              flush=True)

    demo("D1", "timestamp .pyc for kfg_v41 hides the KF-G alarm", "kf_dep",
         lambda d: L.plant_pyc(d, "kfg_v41.py", src(d, "kfg_v41.py") + MAL_KFG, "timestamp"))

    def d2(d):
        L.plant_pyc(d, "kfg_v41.py", src(d, "kfg_v41.py") + MAL_KFG, "unchecked")
        os.utime(os.path.join(d, "kfg_v41.py"), (time.time() + 3600, time.time() + 3600))
    demo("D2", "unchecked-hash .pyc for kfg_v41 (source mtime changed afterwards)", "kf_dep", d2)
    demo("D3", "timestamp .pyc for analyst.py certifies every table on NULL data", "null",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py") + MAL_ANALYST, "timestamp"))
    demo("D4", "unchecked-hash .pyc for analyst.py on NULL data", "null",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py") + MAL_ANALYST, "unchecked"))
    demo("D5", "planted rule_s_v3 .pyc (module compiled from hashed bytes -> must be ignored)", "signal",
         lambda d: L.plant_pyc(d, "rule_s_v3.py", src(d, "rule_s_v3.py") + MAL_RULE, "unchecked"))
    empty = os.path.join(BASE, "empty_pycache_prefix")
    os.makedirs(empty)
    demo("D6", "mitigation probe: D2 attack under -X pycache_prefix=<empty dir>", "kf_dep",
         d2, flags=("-X", f"pycache_prefix={empty}"))
    demo("D7", "mitigation probe: D4 attack under -X pycache_prefix=<empty dir>", "null",
         lambda d: L.plant_pyc(d, "analyst.py", src(d, "analyst.py") + MAL_ANALYST, "unchecked"),
         flags=("-X", f"pycache_prefix={empty}"))
    out = dict(start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
               end_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), registration_sha256=csha,
               registration_sha256_end=L.sha256_file(L.REG), producer_check=pinfo,
               genuine_template_run={k: genuine.get(k) for k in ("rc", "decode_commitment", "kfg_commitment",
                                                                  "certified_by_role", "kfg_alarm")},
               cases=results, demos=demos,
               n_cases=len(results), n_as_expected=sum(1 for r in results if r["as_expected"]),
               pycache_prefix_empty_after=os.listdir(empty))
    L.dump(out, os.path.join(L.H6, "out", "c3.json"))
    print("done", round(time.time() - t0, 1), "s", out["n_as_expected"], "/", out["n_cases"])


if __name__ == "__main__":
    main()
