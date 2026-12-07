"""c2_oc.py -- independent checker: end-to-end operating characteristic of the fixed-N v4.1 procedure (own code).

Simulation only.  Inputs: own per-key laws out/c1_laws.npz (c1_laws.py).  Decision constants: campaign_v4_1.json
(sha256 checked), rule S v3 (frozen module + prereg, design-specific visibilities), KF-G formula of the v4.1
registration re-implemented here (checked against the frozen kfg_v41.kfg_log_e in c4_checks.py).

One campaign (counts-level; i.i.d. shots => the index split t mod 8 < 2 gives D0 ~ Mult(n0, Q), D1 ~ Mult(n1, Q)
independent; per-shot order only matters for the order guard, which is checked separately in c4_checks.py):
  Job A: KAT k=2, KAT k=3, KF (N shots each) + CALA, CALB (8,192) + CALC, CALD (2,048)
  Job B: targets d=1..10, replica KAT k=2, k=3, KF replica (N each) + CALA..CALD (2,048 each)
  Gate (A): STOP on canary failure, SWAP (certifies k^-1), PIPELINE (certifies another key), frozen KF alarm (rule S
            certifies on KF, KF independence reject), KF-G alarm (log E >= ln 1e3); RUN_B iff both KATs certify k.
  Validity (B): INVALID on canary failure, replica KAT wrong key, replica KAT not certified (strict replica),
            frozen KF alarm on the replica, KF-G alarm on the replica.
  Outcome: success (B valid, 10/10 certified correctly, none false), failure-false-certification, partial,
           no-conclusion.  Job B is drawn for EVERY campaign (counterfactual), reported outcomes use RUN_B only.
Chunks: out/chunks/<design>_N<N>_<setting>_<start>.npz (key-indexed arrays only), resumable.
CLI: python -I -B c2_oc.py <design L|H> <N> <settings comma list> <T per setting> <time budget s> <workers <= 2>
"""
import hashlib
import json
import math
import os
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CH = os.path.join(OUT, "chunks")
R6 = "/Users/topamini/code/양자연구/research/r6_m4_redesign"
CAMP = os.path.join(R6, "w13_campaign_v4_1", "campaign_v4_1.json")
CAMP_SHA = "ef50bd3bdf0bb0cd68f60a208567c87181887bc99ba0879d20271517f4a56487"
CHUNK = 250
KEYS = list(range(1, 11))
KAT_KEYS = (2, 3)
DESIGN = {"L": "L-direct/T5/(4,4)", "H": "H-direct/T5/(4,4)"}
_CTX = {}


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_camp():
    if sha_file(CAMP) != CAMP_SHA:
        raise RuntimeError("campaign_v4_1.json sha256 mismatch")
    with open(CAMP) as fh:
        return json.load(fh)


def pattern_cell(s):
    b = [int(ch) for ch in s]                     # order ca[0..3], cb[0..3]
    u = sum(b[i] << i for i in range(4))
    v = sum(b[4 + i] << i for i in range(4))
    return 16 * u + v


def seed_of(tag):
    return int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8], "little")


def ctx(design):
    if design in _CTX:
        return _CTX[design]
    import importlib.util
    spec = importlib.util.spec_from_file_location("rule_s_v3", os.path.join(R6, "w9_rules3", "rule_s_v3.py"))
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    rs = S.RuleS(design=DESIGN[design])
    c = load_camp()
    z = np.load(os.path.join(OUT, "c1_laws.npz"))
    laws = {k: np.clip(np.asarray(z[k], float).ravel(), 0, None) for k in z.files}
    laws = {k: v / v.sum() for k, v in laws.items()}
    pats = {k: pattern_cell(v) for k, v in c["calibration"]["patterns"].items()}
    _CTX[design] = dict(rs=rs, c=c, laws=laws, pats=pats, thr_kfg=math.log(1.0 / float(c["kf_g"]["alpha_KF"])),
                        lams=tuple(float(x) for x in c["kf_g"]["lambdas"]))
    return _CTX[design]


def split_sizes(N, num=2, den=8):
    q, r = divmod(int(N), den)
    n0 = q * num + min(r, num)
    return n0, int(N) - n0


def draw(Q, N, T, rng):
    n0, n1 = split_sizes(N)
    d0 = rng.multinomial(n0, Q, size=T)
    d1 = rng.multinomial(n1, Q, size=T)
    return d0 + d1, d0, d1


def kfg_log_e(d0, d1, lams):
    """KF-G (v4.1 registration text): Qhat_l = l Emp + (1-l) Prod fitted on D0; E = mean_l prod_D1 Qhat_l /
    prod_D1 pa_hat pb_hat (D1 marginal MLEs).  Own implementation."""
    d0 = np.asarray(d0, float)
    d1 = np.asarray(d1, float)
    T = d0.shape[0]
    n0 = d0.sum(1)
    n1 = d1.sum(1)
    C0 = d0.reshape(T, 16, 16)
    pa = (C0.sum(2) + 0.5) / (n0[:, None] + 8.0)
    pb = (C0.sum(1) + 0.5) / (n0[:, None] + 8.0)
    prod = np.einsum("ti,tj->tij", pa, pb).reshape(T, 256)
    emp = (d0 + 0.5) / (n0[:, None] + 128.0)
    L = np.stack([(d1 * np.log(l * emp + (1 - l) * prod)).sum(1) for l in lams], 1)
    m = L.max(1)
    num = m + np.log(np.exp(L - m[:, None]).mean(1))
    C1 = d1.reshape(T, 16, 16)
    a1, b1 = C1.sum(2), C1.sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = np.where(a1 > 0, a1 * np.log(a1 / n1[:, None]), 0).sum(1) + \
            np.where(b1 > 0, b1 * np.log(b1 / n1[:, None]), 0).sum(1)
    return num - den


def tables(design, Q, N, T, rng):
    X = ctx(design)
    full, d0, d1 = draw(Q, N, T, rng)
    r = X["rs"].decide_batch(full, d0, d1, return_pairs=False)
    cert = r["certified"].astype(bool)
    ck = np.where(cert, r["d_hat"], 0).astype(np.int8)
    return ck, r["indep_reject"].astype(bool), d0, d1


def canary(Q, n, pc, T, rng):
    c = rng.multinomial(n, Q, size=T)
    return np.argmax(c, axis=1) == pc


def run_chunk(args):
    design, N, setting, start, T = args
    fn = os.path.join(CH, f"{design}_N{N}_{setting}_{start:06d}.npz")
    if os.path.exists(fn):
        return fn, 0.0
    t0 = time.time()
    X = ctx(design)
    rng = np.random.default_rng(seed_of(f"r9chk|{CAMP_SHA[:16]}|{design}|{N}|{setting}|{start}"))
    laws, pats = X["laws"], X["pats"]
    kfname = "KFL" if design == "L" else "KFH"
    Qk = {d: laws[f"{design}|{d}|{setting}"] for d in KEYS}
    Qkf = laws[f"{kfname}|KF|{setting}"]
    out = {}
    # ---- Job A
    for k in KAT_KEYS:
        out[f"A_kat{k}"], _, _, _ = tables(design, Qk[k], N, T, rng)
    ck, ind, d0, d1 = tables(design, Qkf, N, T, rng)
    out["A_kf_cert"], out["A_kf_ind"] = ck, ind
    out["A_kfg"] = kfg_log_e(d0, d1, X["lams"])
    okA = np.ones(T, bool)
    for p in next(j for j in X["c"]["jobs"] if j["name"] == "A")["pubs"]:
        if p["role"] == "cal":
            okA &= canary(laws[f"CAL|{p['id']}|{setting}"], int(p["shots"]), pats[p["id"]], T, rng)
    out["A_canary_ok"] = okA
    # ---- Job B (counterfactual: drawn for every campaign)
    tg = np.zeros((T, 10), np.int8)
    for d in KEYS:
        tg[:, d - 1], _, _, _ = tables(design, Qk[d], N, T, rng)
    out["B_targets"] = tg
    for k in KAT_KEYS:
        out[f"B_kat{k}"], _, _, _ = tables(design, Qk[k], N, T, rng)
    ck, ind, d0, d1 = tables(design, Qkf, N, T, rng)
    out["B_kf_cert"], out["B_kf_ind"] = ck, ind
    out["B_kfg"] = kfg_log_e(d0, d1, X["lams"])
    okB = np.ones(T, bool)
    for p in next(j for j in X["c"]["jobs"] if j["name"] == "B")["pubs"]:
        if p["role"] == "cal":
            okB &= canary(laws[f"CAL|{p['id']}|{setting}"], int(p["shots"]), pats[p["id"]], T, rng)
    out["B_canary_ok"] = okB
    tmp = fn + ".tmp.npz"
    np.savez_compressed(tmp, **out)
    os.replace(tmp, fn)
    return fn, time.time() - t0


def main():
    design, N, sets, T, budget, nw = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(","), int(sys.argv[4]), \
        float(sys.argv[5]), int(sys.argv[6])
    assert design in DESIGN and nw <= 2
    os.makedirs(CH, exist_ok=True)
    jobs = [(design, N, s, st, min(CHUNK, T - st)) for s in sets for st in range(0, T, CHUNK)]
    todo = [j for j in jobs if not os.path.exists(os.path.join(CH, f"{j[0]}_N{j[1]}_{j[2]}_{j[3]:06d}.npz"))]
    print(f"{design} N={N} {sets} T={T}: {len(todo)}/{len(jobs)} chunks to do", flush=True)
    t0 = time.time()
    done = 0
    with Pool(nw) as pool:
        it = pool.imap_unordered(run_chunk, todo, chunksize=1)
        for fn, dt in it:
            done += 1
            if done % 10 == 0 or done == len(todo):
                print(f"  {done}/{len(todo)} chunks, last {dt:.1f} s, wall {time.time() - t0:.0f} s", flush=True)
            if time.time() - t0 > budget:
                print("  time budget reached; stopping (resumable)", flush=True)
                pool.terminate()
                break
    left = sum(not os.path.exists(os.path.join(CH, f"{j[0]}_N{j[1]}_{j[2]}_{j[3]:06d}.npz")) for j in jobs)
    print(f"remaining chunks: {left}", flush=True)
    return 0 if left == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
