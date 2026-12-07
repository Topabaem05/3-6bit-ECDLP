# RE-L step 1: reconstruct each Lelli challenge run from the published files (data only).
# Usage: python -I s1_reconstruct.py <input_curves.json> <executions_dir> <out.json>
import sys, os, re, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_lelli import ec_add, ec_mul, is_prime, load_curves, layout, nbits_of, extraction_kind

curves_path, exec_dir, out_path = sys.argv[1:4]
curves = load_curves(curves_path)

STRAT = {"dense unitary": "dense", "efficient permutation": "permutation", "coordinate oracle": "coordinate",
         "arithmetic (coordinate + QFT primitives)": "arithmetic",
         "Google semiclassical PE (qubit-recycled)": "semiclassical",
         "ripple-carry modular addition (CDKM)": "ripple"}


def parse_log(text, fname):
    runs = []
    for block in re.split(r"\(quantum\) PS [^>]*> ", text):
        m = re.match(r"python projecteleven.py (.*)", block)
        if not m:
            continue
        cmd = m.group(1).strip()
        g = lambda pat, cast=str, default=None: (cast(re.search(pat, block).group(1)) if re.search(pat, block) else default)
        run = dict(file=fname, command=cmd,
                   challenge=int(re.search(r"--challenge (\d+)", cmd).group(1)),
                   shots=int(re.search(r"--shots (\d+)", cmd).group(1)) if "--shots" in cmd else 8192,
                   backend=g(r"Backend: (\S+)"), job_id=g(r"Job ID: (\S+)"),
                   strategy=STRAT[g(r"Strategy: (.+)").strip()],
                   qubits=g(r"Qubits: (\d+) total", int), twoq=g(r"Two-qubit gates: (\d+)", int),
                   depth=g(r"Transpiled depth: (\d+)", int), unique=g(r"Unique outcomes: (\d+)", int),
                   reported_d=g(r"RESULT: d = (\d+)", int), failed=("FAILED" in block))
        runs.append(run)
    return runs


runs = []
for fn in sorted(os.listdir(exec_dir)):
    if fn.endswith(".txt"):
        runs += parse_log(open(os.path.join(exec_dir, fn)).read(), fn)

challenges = {}
for bl in sorted({r["challenge"] for r in runs}):
    c = curves[bl]
    p, n, G, Q, d = c["prime"], c["subgroup_order"], tuple(c["generator_point"]), tuple(c["public_key"]), c["private_key"]
    on_curve = (G[1] ** 2 - G[0] ** 3 - 7) % p == 0 and (Q[1] ** 2 - Q[0] ** 3 - 7) % p == 0
    # index of Q in the enumeration [O, G, 2G, ...] (what the solver's point_to_index lookup returns)
    P, idxQ = G, None
    for i in range(1, n):
        if P == Q:
            idxQ = i
            break
        P = ec_add(P, G, p)
    challenges[bl] = dict(p=p, n=n, G=G, Q=Q, d_published=d, n_prime=is_prime(n), points_on_curve=on_curve,
                          nG_is_O=ec_mul(n, G, p) is None, dG_equals_Q=ec_mul(d, G, p) == Q,
                          index_of_Q_in_enum_G=idxQ, n_bits=nbits_of(n))

for r in runs:
    ch = challenges[r["challenge"]]
    L = layout(r["strategy"], ch["n"], ch["p"])
    r["layout"] = L
    r["measured_bits"] = 2 * L["t"] + L["ptbits"]
    r["extraction"] = extraction_kind(r["strategy"])
    n, d = ch["n"], ch["index_of_Q_in_enum_G"]
    # constants hard-wired into the k-register (controlled "add 2^i Q") gates: group index of 2^i Q
    r["k_register_constants"] = [(pow(2, i, n) * d) % n for i in range(L["t"])]
    if r["strategy"] == "ripple":
        r["first_k_gate_label"] = f"CMA_{d}"
        r["first_k_gate_cx_load_bits_LSB_first"] = [(d >> i) & 1 for i in range(L["t"] + 1)]
    elif r["strategy"] in ("dense", "semiclassical") and ch["n_bits"] <= 6:
        r["first_k_gate_label"] = f"CAdd{d}"
    elif r["strategy"] in ("permutation",) or (r["strategy"] == "semiclassical"):
        r["first_k_gate_label"] = f"CAdd{d} (sub-circuit name)"
    else:
        r["first_k_gate_label"] = "coordinate permutation (label not d)"
    K = 2 ** r["measured_bits"]
    S = r["shots"]
    lam = S / K
    r["unique_expected_uniform"] = K * (-math.expm1(S * math.log1p(-1.0 / K)))
    r["unique_sd_uniform_approx"] = math.sqrt(max(K * math.exp(-lam) * (1 - (1 + lam) * math.exp(-lam)), 0.0))
    r["reported_matches_published_d"] = (r["reported_d"] == ch["d_published"]) if r["reported_d"] is not None else None

out = dict(challenges={str(k): v for k, v in challenges.items()}, runs=runs)
json.dump(out, open(out_path, "w"), indent=1)
for bl, ch in challenges.items():
    print(bl, {k: ch[k] for k in ("p", "n", "d_published", "index_of_Q_in_enum_G", "n_prime", "nG_is_O", "dG_equals_Q", "points_on_curve")})
for r in runs:
    print(f'{r["file"]:28s} ch{r["challenge"]:>2} {r["strategy"]:13s} S={r["shots"]:>5} t={r["layout"]["t"]:>2} pt={r["layout"]["ptbits"]:>2} '
          f'bits={r["measured_bits"]:>2} uniq={r["unique"]:>5} E_unif={r["unique_expected_uniform"]:9.1f}±{r["unique_sd_uniform_approx"]:.1f} '
          f'd={r["reported_d"]} kconst0={r["k_register_constants"][0]} {r["job_id"]}')
