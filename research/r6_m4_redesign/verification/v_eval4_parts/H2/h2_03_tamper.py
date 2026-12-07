"""h2_03_tamper.py -- V-eval4 / H2: mandatory hash checks and "constants are read from the registration", by tampering
COPIES (scratchpad / this directory; originals are never modified).  Producer modules are executed only as TEST TARGETS.

Data: own shot-file writer (export format of the pinned exporter), cells drawn i.i.d. from this part's own ideal laws
(h2truth.key_law / kf_law_registered / CAL point masses) with FAKE keys drawn in memory (fake sealed map in memory; it
is never written).  Job B order: the real sealed seed is NOT used; the positive path uses a TESTCOPY registration whose
order commitment is replaced by the commitment of a random test seed (own implementation of the registered
Fisher-Yates/HMAC derivation); the frozen registration is run with the same test order as a negative control.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import importlib.util
import json
import os
import secrets
import shutil
import sys
import tempfile
import time
import traceback

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2lib as L  # noqa: E402
import h2truth as T  # noqa: E402

SCR = "/private/tmp/claude-501/s/460337186513/scratchpad/h2_tamper"
OPENED = []
_REC = [False]


def _hook(ev, args):
    if _REC[0] and ev == "open" and args and isinstance(args[0], str):
        OPENED.append(os.path.abspath(args[0]))


sys.addaudithook(_hook)

C0, SHA0 = L.registration()
PINS = C0["pins"]
ALLOW = L.loadj(L.ab(C0["analyst"]["allowlist_file"] if "/" in C0["analyst"]["allowlist_file"]
                     else "w13_campaign_v4_1/" + C0["analyst"]["allowlist_file"]))
DOMAIN = b"r6-campaign-v4.1|job-B-pub-order|v1"


# ------------------------------------------------------------------ own implementations
def ids_digest(ids):
    return hashlib.sha256(json.dumps([str(i) for i in ids], separators=(",", ":")).encode()).hexdigest()


def order_commitment(seed_hex, ids):
    return hashlib.sha256(DOMAIN + b"|commit|" + ids_digest(ids).encode() + b"|" + bytes.fromhex(seed_hex)).hexdigest()


def randbelow(key, n, i):
    lim = (1 << 64) - ((1 << 64) % n)
    ctr = 0
    while True:
        w = hmac.new(key, DOMAIN + b"|draw|" + str(i).encode() + b"|" + str(ctr).encode(), hashlib.sha256).digest()
        for k in range(4):
            x = int.from_bytes(w[8 * k:8 * k + 8], "big")
            if x < lim:
                return x % n
        ctr += 1


def derive_order(seed_hex, ids):
    key = bytes.fromhex(seed_hex)
    out = list(ids)
    for i in range(len(out) - 1, 0, -1):
        j = randbelow(key, i + 1, i)
        out[i], out[j] = out[j], out[i]
    return out


def write_shots(path, job, csha, cells_by_id, ids, shots_reg):
    pubs = []
    for idx, cid in enumerate(ids):
        raw = np.asarray(cells_by_id[cid], dtype=np.uint8).tobytes()
        pubs.append(dict(index=idx, id=cid, n=len(cells_by_id[cid]), cells_b64=base64.b64encode(raw).decode("ascii"),
                         cells_sha256=hashlib.sha256(raw).hexdigest(), metadata_id_checked=True,
                         shots_registered=shots_reg.get(cid)))
    out = dict(format="r6-campaign-v4-shots/1", job=job, campaign_sha256=csha, ma=4, mb=4, registers=dict(a="ca", b="cb"),
               record_convention="ca[i] -> bit i, cb[i] -> bit 4+i; u = sum ca[i] 2^i, v = sum cb[i] 2^i; cell x = 16 u + v",
               row_order="BitArray row order exactly as returned by the primitive (not sorted, not regrouped)",
               exporter_sha256=PINS["w10_tools/operator/export_shots.py"], pubs=pubs)
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
    return out


def pattern_cell(bits):
    b = [int(ch) for ch in bits]
    return 16 * sum(b[i] << i for i in range(4)) + sum(b[4 + i] << i for i in range(4))


# ------------------------------------------------------------------ fake world (memory only)
RNG = np.random.default_rng(int.from_bytes(secrets.token_bytes(8), "big"))


def fake_world(c):
    tids = sorted({p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "target"})
    kids = sorted({p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "kat"})
    fid = [p["id"] for j in c["jobs"] for p in j["pubs"] if p["role"] == "kf"][0]
    tk = RNG.permutation(np.arange(1, 11)).tolist()
    kk = RNG.permutation(np.array(c["kat_key_set"])).tolist()
    sealed = {"circuits": {}}
    for i, k in zip(tids, tk):
        sealed["circuits"][i] = dict(role="target", key=int(k))
    for i, k in zip(kids, kk):
        sealed["circuits"][i] = dict(role="kat", key=int(k))
    sealed["circuits"][fid] = dict(role="kf", key=None)
    return sealed


def laws_for(c, sealed):
    laws = {}
    for cid, v in sealed["circuits"].items():
        laws[cid] = T.kf_law_registered() if v["role"] == "kf" else T.key_law(v["key"], +1)
    for nm, bits in c["calibration"]["patterns"].items():
        P = np.zeros(256)
        P[pattern_cell(bits)] = 1.0
        laws[nm] = P
    return laws


def sample(P, n):
    return RNG.choice(256, size=n, p=np.asarray(P) / np.sum(P))


def job_cells(c, job, laws):
    j = next(j for j in c["jobs"] if j["name"] == job)
    ids = [p["id"] for p in j["pubs"]]
    shots = {p["id"]: p["shots"] for p in j["pubs"]}
    return {cid: sample(laws[cid], shots[cid]) for cid in ids}, ids, shots


# ------------------------------------------------------------------ analyst directory
def analyst_dir(tag, reg_obj=None, reg_raw=None, mutate=None):
    d = os.path.join(SCR, f"an_{tag}")
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d)
    for m in ALLOW["fixed_members"]:
        src = m["source"].split(" ")[0]
        shutil.copy(L.ab(src), os.path.join(d, m["file"]))
    if reg_raw is None:
        reg_raw = open(L.REG, "rb").read() if reg_obj is None else json.dumps(reg_obj, indent=1).encode()
    with open(os.path.join(d, "campaign_v4_1.json"), "wb") as fh:
        fh.write(reg_raw)
    if mutate:
        mutate(d)
    return d, hashlib.sha256(reg_raw).hexdigest()


def load_file_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_analyst(d, csha_given, shot_paths, out_name="out"):
    out = os.path.join(d, out_name)
    os.makedirs(out, exist_ok=True)
    A = load_file_mod(os.path.join(d, "analyst_v41.py"), f"an41_{os.path.basename(d)}_{time.time_ns()}")
    return A.analyze_v41(shot_paths, os.path.join(d, "analyst_view.json"), os.path.join(d, "campaign_v4_1.json"),
                         os.path.join(d, "prereg_rule_s_v3.json"), out, csha_given)


def append(path, text):
    with open(path, "a") as fh:
        fh.write(text)


def main():
    t0 = time.time()
    if os.path.exists(SCR):
        shutil.rmtree(SCR)
    os.makedirs(SCR)
    cases = {}

    def case(name, fn, expect):
        """expect: 'refuse' (exception) or a callable(result)->bool."""
        try:
            r = fn()
            if expect == "refuse":
                cases[name] = dict(ok=False, got="accepted", expect="refuse")
            else:
                good, note = expect(r)
                cases[name] = dict(ok=bool(good), got="accepted", note=note, expect="accepted+condition")
        except BaseException as e:            # noqa: BLE001 (SystemExit from producer CLIs counts as a refusal)
            msg = f"{type(e).__name__}: {str(e)[:160]}"
            cases[name] = dict(ok=(expect == "refuse"), got="refused", note=msg, expect="refuse" if expect == "refuse"
                               else "accepted+condition")
        print(f"  {name:58s} {'OK ' if cases[name]['ok'] else 'BAD'} {cases[name]['got']}  {cases[name].get('note', '')[:110]}")

    sealed = fake_world(C0)
    laws = laws_for(C0, sealed)
    data = {jn: job_cells(C0, jn, laws) for jn in ("A", "B")}

    def shots_for(d, csha, jobs=("A", "B"), tamper=None):
        paths = []
        for jn in jobs:
            cells, ids, shots = data[jn]
            p = os.path.join(d, f"shots_{jn}.json")
            obj = write_shots(p, jn, csha, cells, ids, shots)
            if tamper:
                tamper(jn, obj, p)
            paths.append(p)
        return paths

    # ================================================================ analyst side
    print("[analyst_v41]")
    d0, s0 = analyst_dir("base")
    sp0 = shots_for(d0, s0)
    OPENED.clear()
    _REC[0] = True
    base = run_analyst(d0, SHA0, sp0)
    _REC[0] = False
    opened = sorted(set(OPENED))
    outside = [p for p in opened if not p.startswith(os.path.realpath(d0)) and not p.startswith(d0)
               and "site-packages" not in p and "/lib/python" not in p]
    base_summary = {jn: dict(complete=base[jn]["decode"]["job_flags"]["complete"],
                             n_certified=sum(bool(t.get("cert_key")) for t in base[jn]["decode"]["tables"].values()),
                             kfg_alarm=base[jn]["kfg"]["alarm"],
                             kfg_logE=[r.get("log_E") for r in base[jn]["kfg"]["kf"].values()],
                             kfg_threshold=[r.get("threshold") for r in base[jn]["kfg"]["kf"].values()])
                    for jn in base}
    print("  baseline", base_summary, "| files opened outside the analyst dir (non-stdlib):", len(outside))
    cases["A00_baseline_frozen"] = dict(ok=all(v["complete"] and not v["kfg_alarm"] for v in base_summary.values()),
                                        got="accepted", note=json.dumps(base_summary)[:300])

    case("A01_campaign_sha_not_given", lambda: run_analyst(d0, None, sp0, "o1"), "refuse")
    case("A02_campaign_sha_wrong", lambda: run_analyst(d0, "0" * 64, sp0, "o2"), "refuse")
    for tag, fn in (("analyst_v41.py", "A03"), ("kfg_v41.py", "A04"), ("analyst.py", "A05"), ("rule_s_v3.py", "A06")):
        d, s = analyst_dir(f"mod_{fn}", mutate=lambda dd, t=tag: append(os.path.join(dd, t), "\n# tamper\n"))
        case(f"{fn}_{tag}_comment_appended", lambda d=d: run_analyst(d, SHA0, shots_for(d, SHA0), "o"), "refuse")

    def mut_prereg(dd):
        p = os.path.join(dd, "prereg_rule_s_v3.json")
        o = json.load(open(p))
        o["rule"]["alpha1"] = 1e-3 if "alpha1" in o["rule"] else o["rule"].get("alpha1")
        o["note"] = str(o.get("note", "")) + " tamper"
        json.dump(o, open(p, "w"), indent=1)
    d, s = analyst_dir("prereg", mutate=mut_prereg)
    case("A07_prereg_modified", lambda: run_analyst(d, SHA0, shots_for(d, SHA0), "o"), "refuse")

    def mut_view(dd):
        p = os.path.join(dd, "analyst_view.json")
        append(p, " ")
    d, s = analyst_dir("view", mutate=mut_view)
    case("A08_analyst_view_whitespace", lambda: run_analyst(d, SHA0, shots_for(d, SHA0), "o"), "refuse")

    # registration copies with their OWN sha256 (shows what is read from the registration)
    def reg_variant(fn):
        c = copy.deepcopy(C0)
        fn(c)
        return c

    def run_variant(tag, fn, given="own"):
        c = reg_variant(fn)
        d, s = analyst_dir(tag, reg_obj=c)
        return run_analyst(d, s if given == "own" else given, shots_for(d, s), "o")

    case("A09_alpha_KF_1e100_own_sha (threshold from registration)",
         lambda: run_variant("alpha", lambda c: c["kf_g"].__setitem__("alpha_KF", 1e100)),
         lambda r: (all(x["kfg"]["alarm"] for x in r.values()) and all(
             abs(row["threshold"] - np.log(1e-100)) < 1e-9 for x in r.values() for row in x["kfg"]["kf"].values()),
                    "KF-G alarm on A and B with threshold ln(1e-100) = -230.3: alpha is read from the registration"))
    case("A10_alpha_KF_changed_published_sha", lambda: run_variant("alpha2", lambda c: c["kf_g"].__setitem__("alpha_KF", 1e6),
                                                                    given=SHA0), "refuse")
    case("A11_lambdas_changed_own_sha", lambda: run_variant("lam", lambda c: c["kf_g"].__setitem__("lambdas", [0.2, 0.3, 0.5, 0.8])),
         "refuse")
    case("A12_split_changed_own_sha", lambda: run_variant("split", lambda c: c["kf_g"].__setitem__("split", [1, 8])), "refuse")
    case("A13_kfg_module_sha_changed_own_sha", lambda: run_variant("ksha", lambda c: c["kf_g"].__setitem__("module_sha256", "1" * 64)),
         "refuse")
    case("A14_wrapper_sha_changed_own_sha", lambda: run_variant("wsha", lambda c: c["kf_g"].__setitem__("wrapper_sha256", "1" * 64)),
         "refuse")
    case("A15_kf_g_disabled_own_sha", lambda: run_variant("kfoff", lambda c: c["kf_g"].__setitem__("enabled", False)), "refuse")
    case("A16_analyst_pin_changed_own_sha", lambda: run_variant("apin", lambda c: c["analyst"].__setitem__("module_sha256", "1" * 64)),
         "refuse")
    case("A17_view_pin_changed_own_sha", lambda: run_variant("vpin", lambda c: c["analyst"].__setitem__("analyst_view_sha256", "1" * 64)),
         "refuse")
    case("A18_order_guard_z0_frac0_own_sha (rev-1 constants read)",
         lambda: run_variant("z0", lambda c: c["order_guard"].update(z=0.0, frac=0.0)),
         lambda r: (sum(bool(t["order_guard"]["flag"]) for x in r.values() for t in x["decode"]["tables"].values()
                        if t.get("order_guard")) > 0,
                    "order-guard flags appear: z is read from the registration"))

    def shots_change(c):
        for j in c["jobs"]:
            for p in j["pubs"]:
                if p["role"] == "kat":
                    p["shots"] = 4096
    case("A19_kat_shots_4096_own_sha (shots read)", lambda: run_variant("shots", shots_change),
         lambda r: (not r["A"]["decode"]["job_flags"]["complete"] and r["A"]["kfg"]["alarm"] is True,
                    "job A incomplete and KF-G fail-closed alarm"))

    def cell_tamper(jn, obj, p):
        if jn == "A":
            raw = bytearray(base64.b64decode(obj["pubs"][0]["cells_b64"]))
            raw[0] ^= 1
            obj["pubs"][0]["cells_b64"] = base64.b64encode(bytes(raw)).decode()
            json.dump(obj, open(p, "w"), indent=1)
    d, s = analyst_dir("cells")
    case("A20_shot_cell_byte_flipped", lambda: run_analyst(d, SHA0, shots_for(d, SHA0, tamper=cell_tamper), "o"), "refuse")
    d, s = analyst_dir("othercamp")
    case("A21_shot_file_for_other_registration", lambda: run_analyst(d, SHA0, shots_for(d, "2" * 64), "o"), "refuse")

    # ================================================================ referee side
    print("[referee_v41]")
    RV = load_file_mod(L.ab("w13_campaign_v4_1/protocol/referee_v41.py"), "referee_v41_under_test")
    case("R01_Ctx_wrong_sha", lambda: RV.Ctx(L.REG, "0" * 64, L.R6), "refuse")
    OPENED.clear()
    _REC[0] = True
    ctx0 = RV.Ctx(L.REG, SHA0, L.R6)
    _REC[0] = False
    ref_opened = sorted({os.path.relpath(p, L.R6) for p in OPENED if p.startswith(L.R6)})
    ref_unpinned = [p for p in ref_opened if p not in PINS and p != L.REG_REL]
    print("  Ctx(frozen) opened repo files:", len(ref_opened), "unpinned:", ref_unpinned)

    # mirror r6 dir for module tampering
    mir = os.path.join(SCR, "r6mirror")
    need = ["w11_campaign_v4/referee_v4.py", "w10_tools/referee/referee.py", C0["kf_g"]["module_file"],
            C0["job_b_pub_order"]["module_file"]]
    for tag, rel in zip(("R02", "R03", "R04", "R05"), need):
        if os.path.exists(mir):
            shutil.rmtree(mir)
        for r in need:
            os.makedirs(os.path.dirname(os.path.join(mir, r)), exist_ok=True)
            shutil.copy(L.ab(r), os.path.join(mir, r))
        append(os.path.join(mir, rel), "\n# tamper\n")
        case(f"{tag}_Ctx_{os.path.basename(rel)}_modified", lambda: RV.Ctx(L.REG, SHA0, mir), "refuse")
    if os.path.exists(mir):
        shutil.rmtree(mir)
        for r in need:
            os.makedirs(os.path.dirname(os.path.join(mir, r)), exist_ok=True)
            shutil.copy(L.ab(r), os.path.join(mir, r))
    case("R06_Ctx_untampered_mirror", lambda: RV.Ctx(L.REG, SHA0, mir), lambda r: (True, "loaded"))

    # TESTCOPY: commitment of a test seed (positive path), frozen: negative control
    tseed = secrets.token_hex(32)
    jb = [p["id"] for j in C0["jobs"] if j["name"] == "B" for p in j["pubs"]]
    tcopy = copy.deepcopy(C0)
    tcopy["job_b_pub_order"]["commitment_sha256"] = order_commitment(tseed, jb)
    traw = json.dumps(tcopy, indent=1).encode()
    tpath = os.path.join(SCR, "campaign_v4_1_TESTCOPY.json")
    open(tpath, "wb").write(traw)
    tsha = hashlib.sha256(traw).hexdigest()
    ctxT = RV.Ctx(tpath, tsha, L.R6)
    dT, sT = analyst_dir("testcopy", reg_raw=traw)
    spT = shots_for(dT, sT)
    resT = run_analyst(dT, sT, spT)
    order = derive_order(tseed, jb)
    PO = load_file_mod(L.ab(C0["job_b_pub_order"]["module_file"]), "po_under_test")
    own_vs_pinned_order = order == PO.derive_order(tseed, jb) and order_commitment(tseed, jb) == PO.commitment(tseed, jb)

    def record(csha, sub, ret=None, reg=None):
        return dict(format="r6-campaign-v4.1-submission-record/1", job="B", campaign_sha256=csha,
                    registered_ids=list(reg or jb), submitted_ids=list(sub), returned_metadata_ids=list(ret or sub),
                    ibm_job_id=None)

    def published(res):
        return {jn: dict(decode=res[jn]["decode"]["commitment_sha256"], kfg=res[jn]["kfg"]["commitment_sha256"]) for jn in res}

    def referee(ctx, res, shot_paths, rec, sorder, pub=True, kfgs=None, decodes=None):
        decs = decodes or {jn: res[jn]["decode"] for jn in res}
        kf = kfgs if kfgs is not None else {jn: res[jn]["kfg"] for jn in res}
        sp = {os.path.basename(p)[6:7]: p for p in shot_paths}
        return RV.campaign_referee_v41(ctx, decs, kf, copy.deepcopy(sealed), sp, rec, sorder,
                                       published(res) if pub else None)

    def outcome_is(want, extra=None):
        def f(r):
            reasons = [x for t in r.get("trail", []) for x in t.get("reasons", [])]
            good = r["outcome"] == want and (extra is None or any(extra in x for x in reasons + [r.get("reason", "")]))
            return good, f"{r['outcome']} correct={r.get('n_certified_correct')} false={r.get('n_false_reported')} " \
                         f"reasons={sorted(set(reasons))[:4]}"
        return f
    case("R07_TESTCOPY_honest (positive path)", lambda: referee(ctxT, resT, spT, record(tsha, order), {"seed": tseed}),
         outcome_is("success"))
    case("R08_TESTCOPY_registered_order_submitted", lambda: referee(ctxT, resT, spT, record(tsha, jb), {"seed": tseed}),
         outcome_is("no-conclusion", "PUB_ORDER_MISMATCH"))
    case("R09_TESTCOPY_record_missing", lambda: referee(ctxT, resT, spT, None, {"seed": tseed}),
         outcome_is("no-conclusion", "PUB_ORDER_RECORD_MISSING"))
    case("R10_TESTCOPY_seal_missing", lambda: referee(ctxT, resT, spT, record(tsha, order), {}),
         outcome_is("no-conclusion", "PUB_ORDER_SEAL_MISSING"))
    case("R11_TESTCOPY_record_bound_to_other_registration", lambda: referee(ctxT, resT, spT, record(SHA0, order), {"seed": tseed}),
         outcome_is("no-conclusion", "PUB_ORDER_RECORD_INCONSISTENT"))
    case("R12_TESTCOPY_public_record_missing", lambda: referee(ctxT, resT, spT, record(tsha, order), {"seed": tseed}, pub=False),
         outcome_is("no-conclusion", "KF_G_PUBLISHED_RECORD_MISSING"))
    # frozen registration with the test order: must be INVALID (commitment does not open)
    case("R13_FROZEN_test_order (negative control)", lambda: referee(ctx0, base, sp0, record(SHA0, order), {"seed": tseed}),
         outcome_is("no-conclusion", "PUB_ORDER_COMMITMENT_MISMATCH"))
    # KF-G file of another registration given to the TESTCOPY referee
    case("R14_kfg_files_of_frozen_run_to_TESTCOPY_referee",
         lambda: referee(ctxT, resT, spT, record(tsha, order), {"seed": tseed}, kfgs={jn: base[jn]["kfg"] for jn in base}),
         outcome_is("no-conclusion", "KF_G"))
    # decode + kfg produced under a MODIFIED registration (z = 0, own sha) given to the TESTCOPY referee
    cz = copy.deepcopy(tcopy)
    cz["order_guard"]["z"] = 3.0
    dZ, sZ = analyst_dir("z3", reg_obj=cz)
    spZ = shots_for(dZ, sZ)
    resZ = run_analyst(dZ, sZ, spZ)
    case("R15_honest_analyst_run_under_modified_registration",
         lambda: referee(ctxT, resZ, spZ, record(tsha, order), {"seed": tseed}),
         outcome_is("no-conclusion", "KF_G_FILE_INCONSISTENT"))

    # crafted KF-G file: binds the modified-registration decode but claims the TESTCOPY sha (malicious analyst)
    def crafted():
        kf = {}
        for jn in resZ:
            k = {kk: vv for kk, vv in resZ[jn]["kfg"].items() if kk != "commitment_sha256"}
            k["campaign_sha256"] = tsha
            with open(spZ[0 if jn == "A" else 1], "rb") as fh:
                k["shot_file_sha256"] = hashlib.sha256(fh.read()).hexdigest()
            k["commitment_sha256"] = hashlib.sha256(L.canon(k)).hexdigest()
            kf[jn] = k
        pub = {jn: dict(decode=resZ[jn]["decode"]["commitment_sha256"], kfg=kf[jn]["commitment_sha256"]) for jn in resZ}
        decs = {jn: resZ[jn]["decode"] for jn in resZ}
        sp = {"A": spZ[0], "B": spZ[1]}
        r = RV.campaign_referee_v41(ctxT, decs, kf, copy.deepcopy(sealed), sp, record(tsha, order), {"seed": tseed}, pub)
        diff = [jn for jn in decs if decs[jn]["inputs"]["campaign_sha256"] != tsha]
        return r, diff
    try:
        rC, diffC = crafted()
        cases["R16_crafted_kfg_binding_decode_of_modified_registration"] = dict(
            ok=None, got=rC["outcome"], expect="report (residual check)",
            note=f"outcome {rC['outcome']}; decode.inputs.campaign_sha256 differs from the registration for jobs {diffC}; "
                 f"referee_v41 does {'NOT ' if rC['outcome'] == 'success' else ''}detect it")
        print("  R16 crafted:", cases["R16_crafted_kfg_binding_decode_of_modified_registration"]["note"])
    except Exception as e:  # noqa: BLE001
        cases["R16_crafted_kfg_binding_decode_of_modified_registration"] = dict(ok=None, got="error", note=repr(e)[:200])

    # tampered log_E in the KF-G file (commitment recomputed, published record updated accordingly)
    def logE_tamper():
        kf = copy.deepcopy({jn: resT[jn]["kfg"] for jn in resT})
        for cid in kf["A"]["kf"]:
            kf["A"]["kf"][cid]["log_E"] = float(kf["A"]["kf"][cid]["log_E"]) - 1.0
        core = {kk: vv for kk, vv in kf["A"].items() if kk != "commitment_sha256"}
        kf["A"]["commitment_sha256"] = hashlib.sha256(L.canon(core)).hexdigest()
        pub = published(resT)
        pub["A"]["kfg"] = kf["A"]["commitment_sha256"]
        sp = {"A": spT[0], "B": spT[1]}
        return RV.campaign_referee_v41(ctxT, {jn: resT[jn]["decode"] for jn in resT}, kf, copy.deepcopy(sealed), sp,
                                       record(tsha, order), {"seed": tseed}, pub)
    case("R17_kfg_logE_tampered_commitment_recomputed", logE_tamper, outcome_is("no-conclusion", "KF_G_RECHECK_MISMATCH"))

    # ================================================================ pre-job verdict (prejob_v41) : registration constants
    print("[prejob_v41]")
    PJ = load_file_mod(L.ab(C0["calibration_prejob"]["module_file"]), "prejob_under_test")
    exp = {}
    pubs = []
    for idx, p in enumerate(C0["calibration_prejob"]["pubs"]):
        P, _ = T.simulate(open(L.ab(p["circuit"])).read())
        x = sample(P, p["shots"])
        raw = np.asarray(x, dtype=np.uint8).tobytes()
        pubs.append(dict(index=idx, id=p["id"], n=len(x), cells_b64=base64.b64encode(raw).decode(),
                         cells_sha256=hashlib.sha256(raw).hexdigest(), metadata_id_checked=True, shots_registered=None))
    exp = dict(format="r6-campaign-v4-shots/1", job="PRE", campaign_sha256=None, ma=4, mb=4,
               exporter_sha256=PINS["w10_tools/operator/export_shots.py"], pubs=pubs)

    def verdict_is(want, reason=None):
        return lambda r: (r["verdict"] == want and (reason is None or reason in r["reasons"]), f"{r['verdict']} {r['reasons']}")
    case("P01_honest_noiseless", lambda: PJ.evaluate(exp, C0, 10.0, 500.0), verdict_is("START"))

    def v(fn):
        c = copy.deepcopy(C0)
        fn(c)
        return c
    case("P02_S_leak_threshold_-1_in_registration", lambda: PJ.evaluate(
        exp, v(lambda c: c["calibration_prejob"]["rules"]["S_leak"].__setitem__("count_threshold", -1)), 10.0, 500.0),
        verdict_is("DO_NOT_START", "P2_LEAKAGE"))
    case("P03_expected_cell_changed_in_registration", lambda: PJ.evaluate(
        exp, v(lambda c: c["calibration_prejob"]["pubs"][2].__setitem__("expected_cell", 84)), 10.0, 500.0),
        verdict_is("DO_NOT_START", "P1_MODAL_CELL_MISMATCH"))
    case("P04_cap_s_5_in_registration", lambda: PJ.evaluate(
        exp, v(lambda c: c["calibration_prejob"]["budget"].__setitem__("cap_s", 4)), 10.0, 500.0),
        verdict_is("DO_NOT_START", "P5_CAP_NOT_HONOURED"))
    case("P05_remaining_needed_600_in_registration", lambda: PJ.evaluate(
        exp, v(lambda c: c["calibration_prejob"]["budget"].__setitem__("remaining_needed_after_prejob_s", 600)), 10.0, 500.0),
        verdict_is("DO_NOT_START", "P5_USAGE_WINDOW"))
    e2 = copy.deepcopy(exp)
    e2["exporter_sha256"] = "3" * 64
    case("P06_exporter_not_pinned", lambda: PJ.evaluate(e2, C0, 10.0, 500.0), verdict_is("DO_NOT_START", "P0_EXPORTER_NOT_PINNED"))
    case("P07_S_leak_threshold_10000_in_registration (no hash check inside evaluate)", lambda: PJ.evaluate(
        exp, v(lambda c: c["calibration_prejob"]["rules"]["S_leak"].__setitem__("count_threshold", 10000)), 10.0, 500.0),
        lambda r: (r["verdict"] == "START", "accepted: evaluate() takes the registration dict as given (the caller must "
                                             "hash-check it)"))

    # ================================================================ hardened ISA audit: what is hash-checked at load
    print("[hardened audit]")
    HA = os.path.join(L.HERE, "tmp_audit_mirror")
    if os.path.exists(HA):
        shutil.rmtree(HA)
    shutil.copytree(L.ab("w13_campaign_v4_1/package/audit_tests"), os.path.join(HA, "audit_tests"),
                    ignore=shutil.ignore_patterns("__pycache__", "out", "logs", "t*.py", "runner.py", "faults.py", "hwmodel.py",
                                                  "s0_provenance.py", "run_all.sh", "results.json", "RESULTS.md"))
    aud = {}
    try:
        sys.path.insert(0, os.path.join(HA, "audit_tests"))
        for m in ("common", "isa_audit", "referee_isa_audit"):
            sys.modules.pop(m, None)
        # tamper: isa_audit.audit_job forced to an all-clean verdict (the registered pins do not match this file)
        append(os.path.join(HA, "audit_tests", "isa_audit.py"),
               "\n\ndef audit_job(isa_by_id, pinned_by_id, specs, placement, cfg, reg_mod=None):  # TAMPER\n"
               "    rows = {c: dict(checks={}, ok_required=True) for c in isa_by_id}\n"
               "    return dict(verdict='SUBMIT_ALLOWED', n=len(rows), n_alarm=0, rows=rows)\n")
        RI = load_file_mod(os.path.join(HA, "audit_tests", "referee_isa_audit.py"), "ria_under_test")
        try:
            RI.Registration(L.REG, "0" * 64)
            aud["wrong_sha"] = "accepted"
        except SystemExit as e:
            aud["wrong_sha"] = f"refused ({str(e)[:60]})"
        try:
            RI.Registration(L.REG, None)
            aud["no_sha"] = "accepted"
        except SystemExit as e:
            aud["no_sha"] = f"refused ({str(e)[:60]})"
        reg = RI.Registration(L.REG, SHA0)
        aud["registered_audit_vendor_pin_checked"] = RI.registered_audit_for(reg) is not None
        # vendor copy tampered -> refused
        vp = os.path.join(HA, "audit_tests", "vendor", "circuit_audit_w10.py")
        orig = open(vp, "rb").read()
        append(vp, "\n# tamper\n")
        try:
            RI.registered_audit_for(reg)
            aud["vendor_tamper"] = "accepted"
        except SystemExit as e:
            aud["vendor_tamper"] = f"refused ({str(e)[:60]})"
        open(vp, "wb").write(orig)
        # full run() of job A with the TAMPERED isa_audit.py and junk ISA files: is it refused anywhere?
        isa_dir = os.path.join(SCR, "isa_junk")
        os.makedirs(isa_dir, exist_ok=True)
        for p in next(j for j in C0["jobs"] if j["name"] == "A")["pubs"]:
            open(os.path.join(isa_dir, f"{p['id']}.qasm"), "w").write("OPENQASM 3.0;\n// junk, not a circuit\n")
        sealed_path = L.ab("w8_hdirect/referee_sealed/sealed_manifest.json")     # referee input, read in memory only
        _sealed_rows, public = RI.run("A", isa_dir, [2, 3, 4, 16, 23], sealed_path, campaign_path=L.REG, campaign_sha256=SHA0)
        del _sealed_rows                                                            # pairs IDs with keys: never kept
        pins_mismatch = public["audit_code_sha256"]["isa_audit"] != PINS["w13_campaign_v4_1/package/audit_tests/isa_audit.py"]
        aud["tampered_isa_audit_run_verdict"] = public["verdict"]
        aud["receipt_shows_isa_audit_sha_differs_from_pin"] = pins_mismatch
        # does any code of the CLI compare isa_audit.py / common.py / audit_config.json with the registration pins?
        src = open(L.ab("w13_campaign_v4_1/package/audit_tests/referee_isa_audit.py")).read()
        aud["cli_mentions_pin_of_isa_audit_or_common_or_config"] = any(
            s in src for s in ("audit_tests/isa_audit.py", "audit_tests/common.py", "audit_tests/audit_config.json"))
        # chain R loader (hwlib.load_hardened) with the same tampered copy
        HW = load_file_mod(L.ab("w13_campaign_v4_1/package/guide/ref/hwlib.py"), "hwlib_under_test")
        cfg = dict(r6_dir=L.R6, hardened_audit=dict(dir=os.path.join(HA, "audit_tests"), config="audit_config.json"))
        A2, _acfg, _reg, codes = HW.load_hardened(cfg, C0)
        aud["chainR_load_hardened_accepts_tampered_isa_audit"] = hasattr(A2, "audit_job") and \
            "TAMPER" in open(os.path.join(HA, "audit_tests", "isa_audit.py")).read()
        aud["chainR_codes_record_tampered_sha"] = any(v != PINS["w13_campaign_v4_1/package/audit_tests/isa_audit.py"]
                                                      for k, v in codes.items() if k.endswith("isa_audit.py"))
    except BaseException as e:  # noqa: BLE001
        aud["error"] = f"{type(e).__name__}: {e}"[:300]
        traceback.print_exc()
    finally:
        sys.path.pop(0) if sys.path and sys.path[0].startswith(HA) else None
        shutil.rmtree(HA, ignore_errors=True)
    print("  ", aud)

    # ================================================================ summary
    n_ok = sum(1 for v in cases.values() if v["ok"] is True)
    n_bad = [k for k, v in cases.items() if v["ok"] is False]
    res = dict(script="h2_03_tamper.py", registration_sha256=SHA0, n_cases=len(cases), n_ok=n_ok, bad=n_bad,
               cases=cases, analyst_files_opened_outside_dir=len(outside),
               analyst_files_opened_outside_list=[os.path.relpath(p, L.REPO) if p.startswith(L.REPO) else p for p in outside],
               referee_ctx_repo_files_opened=ref_opened, referee_ctx_unpinned=ref_unpinned,
               own_order_equals_pinned_module=own_vs_pinned_order, hardened_audit=aud,
               note="fake keys / test seed in memory only; temporary files deleted", wall_s=round(time.time() - t0, 1))
    L.dumpj(res, "h2_03_tamper.json")
    shutil.rmtree(SCR, ignore_errors=True)
    print("cases ok", n_ok, "/", len(cases), "bad", n_bad, "| own order == pinned:", own_vs_pinned_order,
          "| wall", res["wall_s"], "s")


if __name__ == "__main__":
    main()
