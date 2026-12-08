"""t_sigma_leak_enum.py -- regression test for V-theory42 code finding B-1 and V-eval5 H2-f (THEOREM_v4_2 section B4
requirements 6, 7): can sigma be recovered from PUBLISHABLE files by enumerating ALL assignments?

v2 (w15 FIXER sigma): named publishable SETS (e.g. the return package of every rehearsal branch), the return-package
families of V-eval5 H2-f, prefix matching of truncated hashes, template validation against the real operator-side
values, and per-set attribution.  v1 behaviour (--instance [--extra-public DIR]) is unchanged.

Attacker model (the repository is auto-pushed): the attacker has every publishable file (instance public files;
per set: e.g. return/public/, return/SHA256SUMS, return/leakscan_public.json, return/sigma_hygiene.json, publish/),
the exposed v4.1 circuits / operator manifest / sealed map (w8_hdirect, in the repository), the source of every tool
version and every run configuration (run_config.json is published).  For EVERY assignment (10! target bijections x 2!
KAT bijections = 7,257,600) it computes every unkeyed digest a chain version could publish:
  pi-families (which base circuit sits behind each new ID):
    operator_manifest_{v1,v2}_{dump,canonical}   sha256 of the operator manifest (tool formats)
    run_files_digest_v42[<ws>]                    v4.2 preflight / events: digest of the FULL run-file inventory with the
                                                  plain manifest sha256 inside (H2-f, second order; one template per
                                                  distinct workspace inventory given by --ws)
  kappa-families (which key each new ID carries):
    joint_map_v1_{dump,canonical}, sigma_map_v2_{dump,canonical}, psi_map_v2_{dump,canonical}
    opened_map_{s4g,s6v42}_{dump,canonical}       the referee's opened (PSI + SIGMA) map as written by s4g final / the
                                                  v4.2 s6 close-out (sha256 listed by a v4.2 top-level SHA256SUMS)
  per-ID families:
    per_id_circuit_hash                           sha256 of every candidate circuit text (old circuit, new ID line)
    isa_hash_next_to_id[<ws>]                     a per-key ISA / QPY sha256 written on a line that names an ID (the
                                                  v4.2 SHA256SUMS listing operator_side/isa/<ID>.qasm); attacker power
                                                  ASSUMED: can reproduce the transpilation (fake backend / published
                                                  backend snapshot and layout), i.e. knows the ISA hash of every key
Match: a candidate equals a publishable 64-hex token, or a publishable hex token of >= 12 characters is its prefix.
Validation (template correctness; leak-scan code; the values are never printed): the plain sha256 of the operator
manifest, of the SIGMA / PSI map files, the real v4.2-style run-file digest of every --ws, and the sha256 of every
opened_map.json found under the --ws directories must each be produced by EXACTLY ONE enumerated assignment.

  $PY -I -B tools/t_sigma_leak_enum.py --instance <dir> [--set NAME=PATH[,PATH..] ...] [--ws <workspace> ...]
         [--workers 3] [--json out.json] [--check-sealed] [--extra-public DIR ...]
Prints counts only (no ID, no key).
"""
import argparse
import hashlib
import importlib.util
import itertools
import json
import math
import os
import re
import sys
import time
from multiprocessing import Pool

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
INTEG = os.path.dirname(HERE)
SEC = next((p for p in (os.environ.get("R6_SIGMA_ENUM_SECRETS"),
                        os.path.join(os.path.dirname(INTEG), "USER_PACKAGE", "secrets"),
                        os.path.join(INTEG, "chain", "secrets"),
                        os.path.join(INTEG, "base", "chain", "secrets"),
                        os.path.join(os.path.dirname(INTEG), "base", "chain", "secrets"))
            if p and os.path.exists(os.path.join(p, "reblind_v4x.py"))),
           os.path.join(os.path.dirname(INTEG), "USER_PACKAGE", "secrets"))
sys.path.insert(0, SEC)
import reblind_v4x as RB  # noqa: E402  (helpers only: canonical, dump_bytes, ID line regex, R6, load_verified)

NOTE_V1 = ("OPERATOR manifest of a re-blinded instance (reblind_v4x; per-ID circuit hashes: never publish "
           "before the final verdict)")
NOTE_V2 = ("OPERATOR manifest of a re-blinded instance (reblind_v4x v2; per-ID circuit hashes: operator "
           "side only, never published before the final verdict; its public trace is the SALTED "
           "operator_manifest_commitment_sha256)")
OPENED_SIDES = (("s4g", "REFEREE ONLY (opened after the final verdict)"),
                ("s6v42", "REFEREE ONLY (opened after the final verdict / close-out)"))
HEXTOK = re.compile(r"(?<![0-9a-f])[0-9a-f]{12,}(?![0-9a-f])")
MANIFEST_PUBLIC_KEY = "INSTANCE:operator manifest (salted commitment)"
G = {}


# ============================================================================================ publishable tokens
def tokens_of(paths):
    toks, n = {}, 0
    files = []
    for p in paths:
        if os.path.isdir(p):
            for dp, _dn, fs in os.walk(p):
                files += [os.path.join(dp, f) for f in sorted(fs)]
        elif os.path.isfile(p):
            files.append(p)
    lines = []
    for f in files:
        with open(f, "rb") as fh:
            t = fh.read().decode("utf-8", errors="ignore").lower()
        n += 1
        for tok in HEXTOK.findall(t):
            toks[tok] = toks.get(tok, 0) + 1
        lines += [ln for ln in t.splitlines() if HEXTOK.search(ln)]
    return set(toks), n, lines


def instance_public_files(inst_dir, inst):
    return [os.path.join(inst_dir, f) for f in (inst["derived_registration"], inst["public"]["analyst_view"],
                                                inst["public"]["allowlist"], inst["public"]["commitments"])]


# ============================================================================================ templates
def placeholder_template(obj_fn, slots, form, quoted):
    """Bytes of obj_fn(placeholder per slot) split into pieces around the slots (in byte order)."""
    ph = {s: f"@@SLOT{i:02d}@@" for i, s in enumerate(slots)}
    o = obj_fn(ph)
    if form == "dump":
        b = RB.dump_bytes(o)
    elif form == "canonical":
        b = RB.canonical(o)
    elif form == "hwdump":                        # hwlib.dump_json: indent=1, sort_keys, no newline
        b = json.dumps(o, indent=1, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
    elif form == "hwcanonical":                   # hwlib.canonical
        b = json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str).encode()
    else:
        raise ValueError(form)
    text = b.decode("utf-8")
    order = sorted(slots, key=lambda s: text.index(ph[s]))
    pieces, rest = [], text
    for s in order:
        tok = f'"{ph[s]}"' if quoted else ph[s]
        a, rest = rest.split(tok, 1)
        pieces.append(a.encode("utf-8"))
    pieces.append(rest.encode("utf-8"))
    return order, pieces


def load_hwlib(ws):
    cfg = json.load(open(os.path.join(ws, "run_config.json")))
    p = os.path.join(cfg["r6_dir"], cfg["package"], "guide", "ref", "hwlib.py")
    name = "enum_hwlib_" + hashlib.sha256(p.encode()).hexdigest()[:10]
    if name in sys.modules:
        return sys.modules[name], cfg
    sys.path.insert(0, os.path.dirname(p))
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m, cfg


def inventory_template(ws):
    """(prefix bytes, suffix bytes, real digest) of the v4.2 FULL run-file digest of a workspace: sorted 'k:v\\n' lines
    with the instance manifest's abs path -> plain sha256 (the slot); other instance files under their abs path."""
    H, cfg = load_hwlib(ws)
    camp = json.load(open(H.rp(cfg, cfg["campaign"])))
    inv = H.inventory(cfg, camp, ws)
    full = {}
    by_base = {os.path.basename(cfg[k]): cfg[k] for k in ("analyst_view", "allowlist", "manifest")}
    for k, v in inv.items():
        if k == MANIFEST_PUBLIC_KEY:
            continue
        if k.startswith("INSTANCE:"):
            full[by_base[k.split(":", 1)[1]]] = v
        else:
            full[k] = v
    full[cfg["manifest"]] = "@@SLOT@@"
    text = "".join(f"{k}:{v}\n" for k, v in sorted(full.items()))
    a, b = text.split("@@SLOT@@")
    with open(H.rp(cfg, cfg["manifest"]), "rb") as fh:
        real = hashlib.sha256((a + hashlib.sha256(fh.read()).hexdigest() + b).encode()).hexdigest()
    return a.encode(), b.encode(), real, cfg


def build(inst_dir, ws_list):
    inst = json.load(open(os.path.join(inst_dir, "INSTANCE.json")))
    D = json.load(open(os.path.join(inst_dir, inst["derived_registration"])))
    bfile = inst["base_registration"]["file"]
    F = json.load(open(bfile if os.path.isabs(bfile) else os.path.join(RB.R6, bfile)))
    roles = {}
    for j in D["jobs"]:
        for p in j["pubs"]:
            if p["role"] in RB.ROLES_RB:
                roles[p["id"]] = p["role"]
    reg_old = {p["id"]: p["role"] for j in F["jobs"] for p in j["pubs"] if p["role"] in RB.ROLES_RB}
    RF = RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"), F["pins"]["w10_tools/referee/referee.py"],
                          "enum_referee")
    old = RF.load_sealed(os.path.join(RB.R6, "w8_hdirect/referee_sealed/sealed_manifest.json"))
    man = json.load(open(os.path.join(RB.R6, "w8_hdirect/qasm/manifest.json")))
    old_text = {}
    for c in man["circuits"]:
        if c["id"] in reg_old:
            old_text[(reg_old[c["id"]], old[c["id"]]["key"])] = open(os.path.join(RB.R6, "w8_hdirect", c["file"]),
                                                                     encoding="utf-8").read()
    keys = {r: sorted({k for (rr, k) in old_text if rr == r}, key=lambda x: -1 if x is None else x)
            for r in RB.ROLES_RB}
    nids = sorted(roles)
    circ_hash = {}
    for nid in nids:
        r = roles[nid]
        for k in keys[r]:
            t = RB.FILE_ID.sub(f"// file id: {nid}", old_text[(r, k)])
            circ_hash[(nid, k)] = hashlib.sha256(t.encode()).hexdigest()
    base_man = {k: v for k, v in man.items() if k != "circuits"}
    templates = []

    def opman_fn(note):
        def f(ph):
            o = dict(base_man)
            o.update(note=note, circuits=[dict(id=n, file=f"circuits/{n}.qasm", sha256=ph[n], role=roles[n])
                                          for n in nids])
            return o
        return f

    for note_name, note in (("v1", NOTE_V1), ("v2", NOTE_V2)):
        for form in ("dump", "canonical"):
            order, pieces = placeholder_template(opman_fn(note), nids, form, quoted=False)
            templates.append(dict(name=f"operator_manifest_{note_name}_{form}", order=order, pieces=pieces,
                                  value="circuit_hash", space="pi"))

    def map_fn(fmt, which, extra=None):
        def f(ph):
            o = dict(format=fmt)
            if extra:
                o.update(extra)
            o["circuits"] = {n: dict(role=roles[n], key=ph[n]) for n in nids if roles[n] in which}
            return o
        return f

    for form in ("dump", "canonical"):
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-sealed/1", RB.ROLES_RB), nids, form, quoted=True)
        templates.append(dict(name=f"joint_map_v1_{form}", order=order, pieces=pieces, value="key", space="kappa"))
        sl = [n for n in nids if roles[n] == "target"]
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-sigma/1", ("target",), dict(
            seal="SIGMA (target assignment; opened only by the final verdict)")), sl, form, quoted=True)
        templates.append(dict(name=f"sigma_map_v2_{form}", order=order, pieces=pieces, value="key", space="kappa_t"))
        sl = [n for n in nids if roles[n] in ("kat", "kf")]
        order, pieces = placeholder_template(map_fn("r6-reblind-v4x-psi/1", ("kat", "kf"), dict(
            seal="PSI (KAT keys + key-free KF; read by gate / validity / audit)")), sl, form, quoted=True)
        templates.append(dict(name=f"psi_map_v2_{form}", order=order, pieces=pieces, value="key", space="kappa_k"))

    def opened_fn(side):
        def f(ph):
            return {"circuits": {n: dict(role=roles[n], key=ph[n]) for n in nids}, "side": side}
        return f
    for sname, side in OPENED_SIDES:
        for form in ("hwdump", "hwcanonical"):
            order, pieces = placeholder_template(opened_fn(side), nids, form, quoted=True)
            templates.append(dict(name=f"opened_map_{sname}_{form}", order=order, pieces=pieces, value="key",
                                  space="kappa"))
    # ---- per-workspace templates
    inv_t, isa_pairs, validation = [], {}, {}
    rows = {}
    with open(os.path.join(inst_dir, inst["operator"]["manifest"]), "rb") as fh:
        om_raw = fh.read()
    om = json.loads(om_raw.decode("utf-8"))
    validation["operator_manifest_v2_dump"] = [hashlib.sha256(om_raw).hexdigest()]
    validation["operator_manifest_v2_canonical"] = [hashlib.sha256(RB.canonical(om)).hexdigest()]
    bound = {}
    for c in om["circuits"]:                       # label-invariant binding (operator side; no seal read)
        ks = [k for k in keys[roles[c["id"]]] if circ_hash[(c["id"], k)] == c["sha256"]]
        bound[c["id"]] = ks[0] if len(ks) == 1 else "NO_MATCH"
    for which, rel in (("sigma_map_v2_dump", (inst.get("sigma") or {}).get("map")),
                       ("psi_map_v2_dump", (inst.get("psi") or {}).get("map"))):
        if rel and os.path.exists(os.path.join(inst_dir, rel)):
            try:
                validation[which] = [RB.sha_f(os.path.join(inst_dir, rel))]
            except PermissionError:
                pass
    seen_inv = {}
    opened_real = {}
    side_to_name = {side: sname for sname, side in OPENED_SIDES}
    for ws in ws_list:
        try:
            a, b, real, cfg = inventory_template(ws)
        except Exception as exc:                   # a workspace whose run files changed (tampered config) etc.
            isa_pairs.setdefault("_skipped_ws", []).append(f"{os.path.basename(ws)}: {type(exc).__name__}")
            continue
        if os.path.realpath(cfg.get("instance") or "") != os.path.realpath(inst_dir):
            continue
        key = (a, b)
        if key not in seen_inv:
            seen_inv[key] = len(inv_t)
            inv_t.append(dict(name=f"run_files_digest_v42[{len(inv_t)}]", prefix=a, suffix=b, ws=[os.path.basename(ws)]))
            validation.setdefault("run_files_digest_v42", []).append(real)
        else:
            inv_t[seen_inv[key]]["ws"].append(os.path.basename(ws))
        om_p = os.path.join(ws, "referee_sealed", "opened_map.json")
        if os.path.exists(om_p):
            sname = side_to_name.get(json.load(open(om_p)).get("side"), "s4g")
            opened_real.setdefault(f"opened_map_{sname}_hwdump", set()).add(RB.sha_f(om_p))
        im = os.path.join(ws, "operator", "isa", "isa_manifest.json")
        if os.path.exists(im):
            m = json.load(open(im))
            for nid, row in (m.get("circuits") or {}).items():
                if nid in bound and isinstance(bound[nid], (int, type(None))):
                    for k2 in ("isa_qasm_sha256", "qpy_sha256"):
                        isa_pairs.setdefault((roles[nid], bound[nid]), set()).add(row[k2])
    for tname, vals in sorted(opened_real.items()):
        validation[tname] = sorted(vals)
    ids_by_role = {r: [n for n in nids if roles[n] == r] for r in RB.ROLES_RB}
    return dict(inst=inst, roles=roles, keys=keys, circ_hash=circ_hash, templates=templates, nids=nids, inv_t=inv_t,
                isa_pairs={k: sorted(v) for k, v in isa_pairs.items() if k != "_skipped_ws"},
                skipped_ws=isa_pairs.get("_skipped_ws", []), validation=validation, ids_by_role=ids_by_role)


# ============================================================================================ enumeration workers
def slot_value(T, nid, k):
    if T["value"] == "circuit_hash":
        return G["circ_hash"][(nid, k)].encode()
    return b"null" if k is None else str(k).encode()


def hit(h):
    if h in G["full"]:
        return True
    for t in G["pre"].get(h[:12], ()):
        if h.startswith(t):
            return True
    return False


def leaf(T, hx, assign, out):
    out["n"] += 1
    if hit(hx):
        out["found"].append((T["name"], dict(assign)))
    for v in G["valset"].get(T["name"], ()):
        if hx == v:
            out["val"][T["name"]] = out["val"].get(T["name"], 0) + 1
    if T["name"] == "operator_manifest_v2_dump" and G["inv_t"]:
        hb = hx.encode()
        for it in G["inv_t"]:
            d = hashlib.sha256(it["prefix"] + hb + it["suffix"]).hexdigest()
            if hit(d):
                out["found"].append((it["name"], dict(assign)))
            if d in G["valset"].get("run_files_digest_v42", ()):
                out["val"]["run_files_digest_v42"] = out["val"].get("run_files_digest_v42", 0) + 1


def dfs(T, idx, h, used, assign, out):
    order, pieces = T["order"], T["pieces"]
    if idx == len(order):
        leaf(T, h.hexdigest(), assign, out)
        return
    nid = order[idx]
    r = G["roles"][nid]
    for k in G["keys"][r]:
        if (r, k) in used:
            continue
        h2 = h.copy()
        h2.update(slot_value(T, nid, k) + pieces[idx + 1])
        used.add((r, k))
        assign[nid] = k
        dfs(T, idx + 1, h2, used, assign, out)
        used.discard((r, k))
        del assign[nid]


def worker(args):
    ti, first_key = args
    T = G["templates"][ti]
    nid0 = T["order"][0]
    r0 = G["roles"][nid0]
    h = hashlib.sha256(T["pieces"][0])
    h.update(slot_value(T, nid0, first_key) + T["pieces"][1])
    out = dict(n=0, found=[], val={})
    dfs(T, 1, h, {(r0, first_key)}, {nid0: first_key}, out)
    return ti, out


def init(state):
    G.update(state)
    G["full"] = {t for t in state["toks"] if len(t) == 64}
    pre = {}
    for t in state["toks"]:
        if len(t) < 64:
            pre.setdefault(t[:12], []).append(t)
    G["pre"] = pre


# ============================================================================================ main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instance", required=True)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--json", default=None)
    ap.add_argument("--check-sealed", action="store_true")
    ap.add_argument("--extra-public", action="append", default=[], help="(v1) extra public directory, set 'extra'")
    ap.add_argument("--set", action="append", default=[], help="NAME=PATH[,PATH...] publishable set (dirs or files)")
    ap.add_argument("--ws", action="append", default=[], help="workspace whose operator-side material defines "
                                                              "per-workspace templates / validation values")
    a = ap.parse_args(argv)
    t0 = time.time()
    inst_dir = os.path.abspath(a.instance)
    st = build(inst_dir, [os.path.abspath(w) for w in a.ws])
    sets = {"instance_public": instance_public_files(inst_dir, st["inst"])}
    if a.extra_public:
        sets["extra"] = [os.path.abspath(x) for x in a.extra_public]
    for s in a.set:
        name, paths = s.split("=", 1)
        sets[name] = [os.path.abspath(x) for x in paths.split(",") if x]
    tok_by_set, nfiles, lines_by_set = {}, {}, {}
    for name, paths in sets.items():
        tok_by_set[name], nfiles[name], lines_by_set[name] = tokens_of(paths)
    all_toks = set().union(*tok_by_set.values())
    # per-ID families (main process)
    per_id = {}
    for name in sets:
        tk = tok_by_set[name]
        full = {t for t in tk if len(t) == 64}
        prel = [t for t in tk if len(t) < 64]
        n1 = sum(1 for v in st["circ_hash"].values() if v in full or any(v.startswith(t) for t in prel))
        n2 = 0
        for (role, k), hs in st["isa_pairs"].items():
            idset = st["ids_by_role"].get(role, [])
            for ln in lines_by_set[name]:
                if any(hh[:12] in ln for hh in hs) and any(i.lower() in ln for i in idset):
                    n2 += 1
        per_id[name] = dict(per_id_circuit_hash=n1, isa_hash_next_to_id=n2)
    valset = {k: tuple(v) for k, v in st["validation"].items()}
    state = dict(roles=st["roles"], keys=st["keys"], circ_hash=st["circ_hash"], templates=st["templates"],
                 toks=sorted(all_toks), inv_t=st["inv_t"], valset=valset)
    init(state)
    jobs = []
    for ti, T in enumerate(st["templates"]):
        r0 = st["roles"][T["order"][0]]
        jobs += [(ti, k) for k in st["keys"][r0]]
    with Pool(a.workers, initializer=init, initargs=(state,)) as pool:
        res = pool.map(worker, jobs, chunksize=1)
    rows, recovered, val = {}, [], {}
    for ti, out in res:
        T = st["templates"][ti]
        r = rows.setdefault(T["name"], dict(n_assignments=0, n_matches=0))
        r["n_assignments"] += out["n"]
        for name, f in out["found"]:
            rows.setdefault(name, dict(n_assignments=0, n_matches=0))["n_matches"] += 1
            recovered.append((name, f))
        for k, v in out["val"].items():
            val[k] = val.get(k, 0) + v
    for it in st["inv_t"]:
        rows.setdefault(it["name"], dict(n_assignments=0, n_matches=0))["n_assignments"] = \
            rows["operator_manifest_v2_dump"]["n_assignments"]
    # attribute every match to the sets holding the matched token (recompute the matched digests: few)
    n_t = sum(1 for v in st["roles"].values() if v == "target")
    n_k = sum(1 for v in st["roles"].values() if v == "kat")
    expect = {"pi": math.factorial(n_t) * math.factorial(n_k), "kappa": math.factorial(n_t) * math.factorial(n_k),
              "kappa_t": math.factorial(n_t), "kappa_k": math.factorial(n_k)}
    every = all(rows[T["name"]]["n_assignments"] == expect[T["space"]] for T in st["templates"])
    by_set = {name: dict(n_files=nfiles[name], n_hex_tokens=len(tok_by_set[name]), per_id=per_id[name],
                         enumerated_matches=0) for name in sets}
    for name_t, f in recovered:
        digests = recompute(st, name_t, f)
        for sname in sets:
            if any(d in tok_by_set[sname] or any(d.startswith(t) for t in tok_by_set[sname] if len(t) < 64)
                   for d in digests):
                by_set[sname]["enumerated_matches"] += 1
    validation = {k: dict(n_values=len(v), n_hits=val.get(k, 0), exactly_one_per_value=val.get(k, 0) == len(v))
                  for k, v in st["validation"].items()}
    out = dict(format="w15-fix-sigma-leak-enum/2", instance_format=st["inst"].get("format"),
               n_sets=len(sets), sets=by_set, n_public_hex_tokens=len(all_toks),
               templates=rows, n_templates=len(rows), n_run_files_digest_templates=len(st["inv_t"]),
               run_files_digest_template_ws=[it["ws"] for it in st["inv_t"]], skipped_ws=st["skipped_ws"],
               n_isa_keys_known_to_attacker=len(st["isa_pairs"]),
               expected_assignments=expect, every_assignment_enumerated=every, validation=validation,
               validation_ok=all(v["exactly_one_per_value"] for v in validation.values()),
               n_recovered=len(recovered),
               sigma_recoverable=bool(recovered) or any(v["per_id"]["per_id_circuit_hash"] or
                                                        v["per_id"]["isa_hash_next_to_id"] for v in by_set.values()),
               sec=round(time.time() - t0, 1))
    if a.check_sealed and recovered:
        # leak-scan code: compare a recovered assignment with the instance's seals (pinned referee loader; never printed)
        D = json.load(open(os.path.join(inst_dir, st["inst"]["derived_registration"])))
        RF = RB.load_verified(os.path.join(RB.R6, "w10_tools/referee/referee.py"),
                              D["pins"]["w10_tools/referee/referee.py"], "enum_referee2")
        sealed = {}
        for which in ("sigma", "psi"):
            sp = (st["inst"].get(which) or {}).get("map")
            if sp:
                sealed.update(RF.load_sealed(os.path.join(inst_dir, sp)))
        ref = st["inst"].get("referee") or {}
        if ref.get("sealed_map"):
            sealed.update(RF.load_sealed(os.path.join(inst_dir, ref["sealed_map"])))
        out["recovered_equals_sealed"] = all(all(sealed[n]["key"] == k for n, k in f.items()) for _n, f in recovered)
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    _ = itertools
    return 0


def recompute(st, name, assign):
    """Digest(s) of one recovered assignment for one template (main process; for set attribution only)."""
    out = []
    for T in st["templates"]:
        if T["name"] == name or (name.startswith("run_files_digest_v42") and T["name"] == "operator_manifest_v2_dump"):
            G.setdefault("circ_hash", st["circ_hash"])
            b = T["pieces"][0] + b"".join(slot_value(T, n, assign[n]) + T["pieces"][i + 1]
                                          for i, n in enumerate(T["order"]))
            h = hashlib.sha256(b).hexdigest()
            if name.startswith("run_files_digest_v42"):
                it = next(x for x in st["inv_t"] if x["name"] == name)
                h = hashlib.sha256(it["prefix"] + h.encode() + it["suffix"]).hexdigest()
            out.append(h)
    return out


if __name__ == "__main__":
    sys.exit(main())
