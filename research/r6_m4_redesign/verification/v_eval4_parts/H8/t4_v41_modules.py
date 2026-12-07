"""t4_v41_modules.py -- the three v4.1 decision modules against own implementations from the registration text:
  (a) KF-G (kfg_v41.py) vs own loop implementation; false-alarm rate under exact product laws and honest KF laws;
  (b) Job B PUB order (pub_order_v41.py): own HMAC Fisher-Yates derivation / commitment, verify() tamper matrix,
      uniformity of the derived order;
  (c) calibration pre-job verdict (prejob_v41.evaluate) vs own evaluator (rules P0-P5 of calibration_prejob) on
      synthetic pinned-exporter files with injected faults."""
import base64
import hashlib
import json
import math
import os
import secrets
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import h8lib as L  # noqa: E402


# ============================================================================================ (a) KF-G
def part_kfg(c, out):
    KG = L.load_sut(c["kf_g"]["module_file"], "kfg_sut_t4", c["kf_g"]["module_sha256"])
    thr = float(c["kf_g"]["threshold_log_E"])
    laws = np.load(os.path.join(L.OUT, "laws_by_key.npz"))
    rng = np.random.default_rng(L.seed_of("t4|kfg"))
    cmp = dict(n=0, max_abs=0.0, alarm_mismatch=0)

    def check(cells):
        r = KG.kfg_table(cells, float(c["kf_g"]["alpha_KF"]), 2, 8)
        own = L.own_kfg_log_e(cells)
        cmp["n"] += 1
        cmp["max_abs"] = max(cmp["max_abs"], abs(own - r["log_E"]))
        cmp["alarm_mismatch"] += int((own >= thr) != r["alarm"])
        return r["log_E"]
    for s in ("K-median", "K-layered", "K-good"):
        P = laws[f"kf|{s}"]
        for x in L.draw_cells(P, 8192, 60, rng):
            check(x)
        for eps in (0.02, 0.05, 0.1):                      # dependent KF: v <- u copy with prob eps
            Pm = P.reshape(16, 16)
            pa = Pm.sum(1)
            Q = (1 - eps) * P.copy()
            Q[16 * np.arange(16) + np.arange(16)] += eps * pa
            for x in L.draw_cells(Q, 8192, 20, rng):
                check(x)
    for N in (8, 9, 16, 17, 100, 1000):
        for x in L.draw_cells(laws["kf|K-median"], N, 10, rng):
            check(x)
    check(np.zeros(8192, np.int64))
    check(np.tile([0, 255], 4096))
    check(np.arange(8192) % 256)
    out["kfg_vs_own"] = cmp
    out["kfg_threshold_equals_ln_1e3"] = abs(thr - math.log(1e3)) < 1e-12
    # false-alarm rates (vectorised SUT; own spot checks above)
    fa = {}
    for name, P in (("uniform_product", np.full(256, 1 / 256)),
                    ("kf_marginal_product_K-median", np.outer(laws["kf|K-median"].reshape(16, 16).sum(1),
                                                               laws["kf|K-median"].reshape(16, 16).sum(0)).ravel()),
                    ("kf_noisy_K-median", laws["kf|K-median"]), ("kf_noisy_K-layered", laws["kf|K-layered"]),
                    ("kf_noisy_K-good", laws["kf|K-good"]), ("kf_noisy_x2.5", laws["kf|K-median-x2.5"])):
        T = 5000
        alarms, mx = 0, -np.inf
        for _ in range(T // 500):
            cells = L.draw_cells(P, 8192, 500, rng)
            m0 = (np.arange(8192) % 8) < 2
            d0 = L.counts_rows(cells[:, m0])
            d1 = L.counts_rows(cells[:, ~m0])
            le = KG.kfg_log_e(d0, d1)
            alarms += int((le >= thr).sum())
            mx = max(mx, float(le.max()))
        fa[name] = dict(T=T, alarms=alarms, max_logE=mx, upper95=L.upper95_zero(T) if alarms == 0 else None)
    out["kfg_false_alarm"] = fa


# ============================================================================================ (b) PUB order
def part_order(c, out):
    po = c["job_b_pub_order"]
    PO = L.load_sut(po["module_file"], "pub_order_sut_t4", po["module_sha256"])
    reg = [p["id"] for j in c["jobs"] if j["name"] == "B" for p in j["pubs"]]
    n_eq, n_com = 0, 0
    counts = np.zeros((17, 17))
    N = 3000
    for _ in range(N):
        s = secrets.token_hex(32)
        a = PO.derive_order(s, reg)
        b = L.own_derive_order(s, reg)
        n_eq += a == b
        n_com += PO.commitment(s, reg) == L.own_commitment(s, reg)
        for slot, cid in enumerate(a):
            counts[reg.index(cid), slot] += 1
    E = N / 17.0
    chi2 = float(((counts - E) ** 2 / E).sum())
    dof = 16 * 16
    out["order_derivation"] = dict(n=N, own_equal=n_eq, commitment_equal=n_com, chi2=chi2, dof=dof,
                                   z=(chi2 - dof) / math.sqrt(2 * dof))
    seed = secrets.token_hex(32)
    com = PO.commitment(seed, reg)
    sub = PO.derive_order(seed, reg)
    cases = {
        "honest": (seed, com, sub, sub, True),
        "honest_returned_not_recorded": (seed, com, sub, None, None),
        "other_seed": (secrets.token_hex(32), com, sub, sub, False),
        "commitment_wrong": (seed, "0" * 64, sub, sub, False),
        "submitted_registered_order": (seed, com, list(reg), list(reg), False),
        "two_swapped": (seed, com, [sub[1], sub[0]] + sub[2:], [sub[1], sub[0]] + sub[2:], False),
        "pub_missing": (seed, com, sub[:-1], sub[:-1], False),
        "pub_extra": (seed, com, sub + ["XXXXXX"], sub + ["XXXXXX"], False),
        "duplicate": (seed, com, sub[:-1] + [sub[0]], sub[:-1] + [sub[0]], False),
        "returned_differs": (seed, com, sub, list(reversed(sub)), False),
        "seed_malformed_short": (seed[:-1], com, sub, sub, False),
        "seed_nonhex": ("z" * 64, com, sub, sub, False),
        "submitted_none": (seed, com, None, None, False),
    }
    res = {}
    bad = []
    for k, (s, cm, su, rt, expect) in cases.items():
        try:
            v = PO.verify(s, cm, reg, su, rt)
            got = v["ok"]
            res[k] = dict(ok=got, reasons=v["reasons"])
        except Exception as e:                              # noqa: BLE001  (an exception = refusal at the referee)
            got = False
            res[k] = dict(ok=False, exception=f"{type(e).__name__}: {e}"[:100])
        if expect is not None and got != expect:
            bad.append(k)
    out["order_verify_cases"] = res
    out["order_verify_unexpected"] = bad
    out["order_note"] = ("verify() checks the returned metadata order only when it is recorded; a submission record "
                         "without returned_metadata_ids passes that check (referee_v41.order_check passes "
                         "rec.get('returned_metadata_ids') = None).  Data pairing is still protected by the operator's "
                         "reorder_to_registered (refuses missing / mismatched metadata) and export_shots("
                         "require_metadata_id=True).")


# ============================================================================================ (c) pre-job
def own_prejob(export, c, usage_s, remaining_s):
    """Own evaluator written from calibration_prejob (rules P0-P5, statistics definitions)."""
    blk = c["calibration_prejob"]
    reasons = set()
    exp_ids = [p["id"] for p in blk["pubs"]]
    shots = {p["id"]: int(p["shots"]) for p in blk["pubs"]}
    if export.get("job") != blk["job_name"]:
        reasons.add("P0")
    if export.get("exporter_sha256") != c["pins"]["w10_tools/operator/export_shots.py"]:
        reasons.add("P0")
    recs = export.get("pubs", [])
    if [r.get("id") for r in recs] != exp_ids:
        reasons.add("P0")
    cells = {}
    for r in recs:
        try:
            raw = base64.b64decode(r["cells_b64"])
        except Exception:                                   # noqa: BLE001
            reasons.add("P0")
            continue
        if hashlib.sha256(raw).hexdigest() != r.get("cells_sha256"):
            reasons.add("P0")
            continue
        x = np.frombuffer(raw, np.uint8).astype(np.int64)
        if r.get("id") not in shots or len(x) != shots[r["id"]] or r.get("n") != len(x):
            reasons.add("P0")
        if r.get("metadata_id_checked") is not True:
            reasons.add("P0")
        cells[r["id"]] = x
    for p in blk["pubs"]:
        if p["id"] not in cells:
            reasons.add("P0")
            continue
        x = cells[p["id"]]
        if np.bincount(x, minlength=256).argmax() != int(p["expected_cell"]):
            reasons.add("P1_MODAL_CELL_MISMATCH")

    def iso_count(x, pattern, positions):
        b = L.BITS[x] ^ np.array([int(ch) for ch in pattern])
        n = 0
        for i in positions:
            n += int(((b[:, i] == 1) & (b[:, i - 1] == 0) & (b[:, i + 1] == 0)).sum())
        return n
    if "KF0" in cells:
        x = cells["KF0"]
        s_leak = int((np.isin(x >> 4, (8, 12, 14, 15)) & ((x & 15) == 15)).sum())
        if s_leak > blk["rules"]["S_leak"]["count_threshold"]:
            reasons.add("P2_LEAKAGE")
    if "CALZ" in cells and iso_count(cells["CALZ"], "00000000", range(1, 7)) > blk["rules"]["S_q0"]["count_threshold"]:
        reasons.add("P3_NONQND_Q0")
    if "CALT" in cells and iso_count(cells["CALT"], "10101010", (1, 3, 5)) > blk["rules"]["S_q1"]["count_threshold"]:
        reasons.add("P4_NONQND_Q1")
    bud = blk["budget"]

    def num_ok(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
    if not num_ok(usage_s) or usage_s > bud["cap_s"] + bud["overrun_margin_s"]:
        reasons.add("P5")
    if not num_ok(remaining_s) or remaining_s < bud["remaining_needed_after_prejob_s"]:
        reasons.add("P5")
    return ("START" if not reasons else "DO_NOT_START"), reasons


def part_prejob(c, out):
    PJ = L.load_sut(c["calibration_prejob"]["module_file"], "prejob_sut_t4", c["calibration_prejob"]["module_sha256"])
    EX = L.load_sut("w10_tools/operator/export_shots.py", "export_sut_t4")
    from qiskit.primitives.containers import BitArray, DataBin, SamplerPubResult
    rng = np.random.default_rng(L.seed_of("t4|prejob"))
    kf0 = np.load(os.path.join(L.R6, "w8_hdirect/out/kf0_laws_dmsim.npz"))
    blk = c["calibration_prejob"]
    ids = [p["id"] for p in blk["pubs"]]
    exp_cell = {p["id"]: int(p["expected_cell"]) for p in blk["pubs"]}
    scr = os.path.join(L.SCRATCH, "prejob")
    os.makedirs(scr, exist_ok=True)

    def cal_cells(pattern, n, e_ro, iso_rate=0.0):
        """own simple CAL-type model: independent record flips e_ro per bit + extra isolated errors."""
        pt = np.array([int(ch) for ch in pattern])
        b = np.tile(pt, (n, 1))
        flip = rng.random((n, 8)) < e_ro
        b ^= flip
        if iso_rate:
            pos = rng.integers(1, 7, size=n)
            hit = rng.random(n) < iso_rate
            b[np.arange(n)[hit], pos[hit]] ^= 1
        u = (b[:, :4] * (1 << np.arange(4))).sum(1)
        v = (b[:, 4:] * (1 << np.arange(4))).sum(1)
        return (16 * u + v).astype(np.int64)

    def make(setting="K-median", leak=0.0, iso_q0=0.0, iso_q1=0.0, flip_all=False):
        P = np.clip(kf0[f"KF0|{setting}"].ravel(), 0, None)
        P = P / P.sum()
        if leak:
            sticky = np.zeros(256)
            for u in (8, 12, 14, 15):
                sticky[16 * u + 15] = 0.25
            P = (1 - leak) * P + leak * sticky
        cells = {"KF0": L.draw_cells(P, 2048, 1, rng)[0].astype(np.int64),
                 "CALZ": cal_cells("00000000", 2048, 0.012, iso_q0),
                 "CALT": cal_cells("10101010", 2048, 0.012),
                 "CALZXT": cal_cells("00000000", 2048, 0.013)}
        if iso_q1:
            x = cells["CALT"]
            b = L.BITS[x].copy()
            hit = rng.random(2048) < iso_q1
            pos = rng.choice([1, 3, 5], size=2048)
            b[np.arange(2048)[hit], pos[hit]] ^= 1
            cells["CALT"] = 16 * (b[:, :4] * (1 << np.arange(4))).sum(1) + (b[:, 4:] * (1 << np.arange(4))).sum(1)
        if flip_all:
            cells["CALT"] = cells["CALT"] ^ 1
        return cells

    def export(cells, order=None, md=True, ids_override=None):
        order = order or ids
        res = []
        for cid in order:
            x = np.asarray(cells[cid], np.int64)
            A = BitArray(((x >> 4) & 15).astype(np.uint8)[:, None], 4)
            B = BitArray((x & 15).astype(np.uint8)[:, None], 4)
            res.append(SamplerPubResult(DataBin(ca=A, cb=B, shape=()),
                                        metadata={"circuit_metadata": {"id": cid}} if md else {}))
        p = os.path.join(scr, "shots_PRE.json")
        e = EX.export_shots(res, ids_override or order, p, "PRE", campaign_path=None, require_metadata_id=md)
        return L.loadj(p)
    cases = []
    for s in ("K-median", "K-layered", "K-good", "K-mcm5"):
        for _ in range(10):
            cases.append((f"honest_{s}", make(s), {}, 20.0, 500.0))
    for lk in (0.03, 0.05, 0.08):
        for _ in range(5):
            cases.append((f"leak_sticky_{lk}", make(leak=lk), {}, 20.0, 500.0))
    for r in (0.01, 0.03, 0.06):
        for _ in range(5):
            cases.append((f"iso_q0_{r}", make(iso_q0=r), {}, 20.0, 500.0))
    for r in (0.02, 0.06, 0.12):
        for _ in range(5):
            cases.append((f"iso_q1_{r}", make(iso_q1=r), {}, 20.0, 500.0))
    for _ in range(3):
        cases.append(("modal_cell_shift", make(flip_all=True), {}, 20.0, 500.0))
    for nm, u, rem in (("usage_none", None, 500.0), ("usage_nan", float("nan"), 500.0), ("usage_neg", -1.0, 500.0),
                       ("usage_bool", True, 500.0), ("usage_35", 35.0, 500.0), ("usage_35.5", 35.5, 500.0),
                       ("usage_inf", float("inf"), 500.0), ("remaining_none", 20.0, None),
                       ("remaining_nan", 20.0, float("nan")), ("remaining_478", 20.0, 478.0),
                       ("remaining_479", 20.0, 479.0), ("remaining_str", 20.0, "500")):
        cases.append((nm, make(), {}, u, rem))
    # P0 file faults
    rows = []
    for name, cells, _kw, u, rem in cases:
        ex = export(cells)
        rows.append((name, ex, u, rem))
    base = make()
    ex = export(base, order=[ids[1], ids[0]] + ids[2:])
    rows.append(("order_swapped", ex, 20.0, 500.0))
    ex = export({k: v for k, v in base.items()}, order=ids[:3])
    rows.append(("pub_missing", ex, 20.0, 500.0))
    ex = export(base)
    ex2 = json.loads(json.dumps(ex))
    ex2["pubs"][0]["metadata_id_checked"] = False
    rows.append(("metadata_not_checked", ex2, 20.0, 500.0))
    ex2 = json.loads(json.dumps(ex))
    ex2["pubs"][2]["cells_sha256"] = "0" * 64
    rows.append(("cells_sha_wrong", ex2, 20.0, 500.0))
    ex2 = json.loads(json.dumps(ex))
    ex2["exporter_sha256"] = "1" * 64
    rows.append(("exporter_not_pinned", ex2, 20.0, 500.0))
    ex2 = json.loads(json.dumps(ex))
    ex2["job"] = "A"
    rows.append(("wrong_job_name", ex2, 20.0, 500.0))
    short = dict(base)
    short["CALZ"] = base["CALZ"][:2000]
    rows.append(("shots_short", export(short), 20.0, 500.0))
    agg = {}
    mism = []
    for name, ex, u, rem in rows:
        r = PJ.evaluate(ex, c, usage_s=u, remaining_after_s=rem)
        ov, orr = own_prejob(ex, c, u, rem)
        key = name.rsplit("_", 1)[0] if name.startswith(("honest", "leak", "iso")) else name
        a = agg.setdefault(name if not name.startswith(("honest", "leak", "iso")) else name, dict(n=0, start=0,
                                                                                               own_start=0, agree=0))
        a["n"] += 1
        a["start"] += r["verdict"] == "START"
        a["own_start"] += ov == "START"
        a["agree"] += r["verdict"] == ov
        if r["verdict"] != ov:
            mism.append(dict(case=name, pinned=r["verdict"], pinned_reasons=r["reasons"], own=ov,
                             own_reasons=sorted(orr)))
        del key
    out["prejob_cases"] = agg
    out["prejob_mismatches"] = mism
    out["prejob_thresholds_consistent"] = all(
        abs(r["count_threshold"] / r["denominator"] - r["rate_threshold"]) < 1e-12
        for r in c["calibration_prejob"]["rules"].values())
    out["prejob_denominators_own"] = dict(S_leak=2048, S_q0=2048 * 6, S_q1=2048 * 3)
    import shutil
    shutil.rmtree(scr)


def main():
    t0 = time.time()
    c, csha = L.registration()
    out = dict(registration_sha256=csha)
    part_kfg(c, out)
    print("kfg", json.dumps(out["kfg_vs_own"]), json.dumps(out["kfg_false_alarm"]), flush=True)
    part_order(c, out)
    print("order", json.dumps(out["order_derivation"]), out["order_verify_unexpected"], flush=True)
    part_prejob(c, out)
    out["seconds"] = time.time() - t0
    L.dumpj(out, os.path.join(L.OUT, "t4_v41_modules.json"))
    print(json.dumps(dict(prejob=out["prejob_cases"], mism=out["prejob_mismatches"]), indent=1)[:4000])


if __name__ == "__main__":
    main()
