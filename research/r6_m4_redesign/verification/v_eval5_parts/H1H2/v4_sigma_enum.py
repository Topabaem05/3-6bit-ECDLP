"""v4_sigma_enum.py -- LEAK SCAN (own code): can sigma (target IDs -> keys) or the KAT assignment of a derived instance be
recovered from its public / analyst files by enumerating ALL 10! x 2! = 7,257,600 assignments?

Attacker model: knows the frozen registration, the whole (auto-pushed) repository incl. the exposed v4.1 circuits and the
tool source (all formats), and every public / analyst file.  Unknown: the assignment.
Enumerated assignment spaces (no sealed map is needed for the enumeration itself):
  pi    = which base circuit (by role) sits behind each new ID: 10! (targets) x 2! (KAT) x 1 (KF)
  kappa = which key each new ID carries:                          10! (targets) x 2! (KAT)
Candidate unkeyed digests per assignment (the families an implementation could plausibly publish):
  M_dump / M_canon : sha256 of the operator manifest (exact tool format, indent=1 dump; canonical form)   [pi]
  H_sorted         : sha256 of '\n'.join(sorted(per-ID circuit sha256))                                    [pi]
  H_idcolon        : sha256 of ''.join(f'{id}:{sha}\n' in ID order)                                         [pi]
  H_json           : sha256 of compact JSON list of per-ID circuit sha256 in ID order                       [pi]
  S_dump / S_canon : sha256 of the SIGMA map (tool format)                                                  [kappa_t]
  J_dump / J_canon : sha256 of the joint ID -> {role, key} map (v1 sealed-map format)                       [kappa]
  P_dump / P_canon : sha256 of the PSI map                                                                  [kappa_k]
  C_id             : per-ID circuit sha256 (13 IDs x same-role base circuits = 105 values)                  [per ID]
Match test: a candidate matches when it equals a public 64-hex token, or a public hex token of length >= 12 is a prefix
of it (truncated hashes).  Expected: 0 matches for a v2 instance.
Validation (template / enumerator correctness, leak-scan code only, nothing printed per ID): the plain sha256 of the
operator manifest, of the SIGMA map file and of the PSI map file (hashed as bytes; never parsed or printed) must each be
produced by EXACTLY ONE assignment.  Positive control: run on a v1 instance (which published the unsalted manifest
hash): its public files must give exactly one M_dump match.
Output: counts only (no ID, no key).
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import multiprocessing as mp
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib as V  # noqa: E402

FID = re.compile(r"(?m)^// file id: [A-Za-z0-9]+$")
HEXTOK = re.compile(r"(?<![0-9a-f])[0-9a-f]{12,64}(?![0-9a-f])")
SLOT = re.compile(r'"@@([SK])_(\d+)@@"')
ROLES = ("target", "kat", "kf")
SIGMA_FMT = dict(format="r6-reblind-v4x-sigma/1", seal="SIGMA (target assignment; opened only by the final verdict)")
PSI_FMT = dict(format="r6-reblind-v4x-psi/1", seal="PSI (KAT keys + key-free KF; read by gate / validity / audit)")
JOINT_FMT = "r6-reblind-v4x-sealed/1"


def dump_b(o):
    return (json.dumps(o, indent=1, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def canon_b(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def template(b):
    """bytes with "@@S_i@@" / "@@K_i@@" string placeholders -> (static pieces, slot list)"""
    t = b.decode("utf-8")
    pieces, slots, pos = [], [], 0
    for m in SLOT.finditer(t):
        pieces.append(t[pos:m.start()].encode("utf-8"))
        slots.append((m.group(1), int(m.group(2))))
        pos = m.end()
    pieces.append(t[pos:].encode("utf-8"))
    return pieces, slots


def fill(tpl, svals, kvals):
    pieces, slots = tpl
    out = [pieces[0]]
    for (kind, i), p in zip(slots, pieces[1:]):
        out.append(b'"' + svals[i] + b'"' if kind == "S" else kvals[i])
        out.append(p)
    return b"".join(out)


# ================================================================================================ setup (main process)
def setup(inst, extra_public):
    F = V.load_json(V.REG)
    D = V.load_json(os.path.join(inst, "public", "campaign_reblinded.json"))
    new = {r: sorted({p["id"] for j in D["jobs"] for p in j["pubs"] if p["role"] == r}) for r in ROLES}
    old = {r: sorted({p["id"] for j in F["jobs"] for p in j["pubs"] if p["role"] == r}) for r in ROLES}
    man = V.load_json(os.path.join(V.R6, "w8_hdirect/qasm/manifest.json"))
    rows = {c["id"]: c for c in man["circuits"]}
    old_text = {}
    for r in ROLES:
        for oid in old[r]:
            t = V.read_bytes(os.path.join(V.R6, "w8_hdirect", rows[oid]["file"])).decode("utf-8")
            assert V.sha_b(t.encode()) == rows[oid]["sha256"]
            old_text[oid] = t
    # per-ID candidate circuit sha: csha[r][i][j] = sha of base circuit old[r][j] carrying new ID new[r][i]
    csha = {r: [[V.sha_b(FID.sub(f"// file id: {nid}", old_text[oid]).encode()).encode() for oid in old[r]]
                for nid in new[r]] for r in ROLES}
    all_new = sorted(new["target"] + new["kat"] + new["kf"])
    role_of = {nid: r for r in ROLES for nid in new[r]}
    idx_in_role = {nid: new[r].index(nid) for r in ROLES for nid in new[r]}
    # ---- manifest templates (format of reblind_v4x v2/v1: base manifest minus circuits, note, rows sorted by ID)
    opman_path = os.path.join(inst, "operator", "manifest.json")
    om_raw = V.read_bytes(opman_path)                         # operator side of a THROW-AWAY instance (leak-scan code)
    om = json.loads(om_raw.decode("utf-8"))
    fmt_ok = dump_b(om) == om_raw                             # the tool's dump format reproduces the file exactly
    om_t = json.loads(om_raw.decode("utf-8"))
    rows_t = []
    for k, nid in enumerate(all_new):
        r0 = next(x for x in om_t["circuits"] if x["id"] == nid)
        r1 = {kk: (f"@@S_{k}@@" if kk == "sha256" else vv) for kk, vv in r0.items()}
        rows_t.append(r1)
    om_t["circuits"] = rows_t
    m_dump_t, m_canon_t = template(dump_b(om_t)), template(canon_b(om_t))
    # struct check: the template differs from the real file only in the sha slots
    target_om_sha = V.sha_b(om_raw)
    # ---- map templates (formats from the registered tool source)
    def sig_obj():
        return dict(SIGMA_FMT, circuits={nid: dict(role="target", key=f"@@K_{i}@@") for i, nid in enumerate(new["target"])})

    def psi_obj():
        c = {nid: dict(role="kat", key=f"@@K_{i}@@") for i, nid in enumerate(new["kat"])}
        c.update({nid: dict(role="kf", key=None) for nid in new["kf"]})
        return dict(PSI_FMT, circuits=dict(sorted(c.items())))

    def joint_obj():
        c = {}
        for nid in all_new:
            r = role_of[nid]
            if r == "target":
                c[nid] = dict(role=r, key=f"@@K_{idx_in_role[nid]}@@")
            elif r == "kat":
                c[nid] = dict(role=r, key=f"@@K_{10 + idx_in_role[nid]}@@")
            else:
                c[nid] = dict(role=r, key=None)
        return dict(format=JOINT_FMT, circuits=c)
    tpls = dict(M_dump=m_dump_t, M_canon=m_canon_t, S_dump=template(dump_b(sig_obj())), S_canon=template(canon_b(sig_obj())),
                P_dump=template(dump_b(psi_obj())), P_canon=template(canon_b(psi_obj())),
                J_dump=template(dump_b(joint_obj())), J_canon=template(canon_b(joint_obj())))
    # ---- validation targets (hash of sealed / operator-side BYTES; never parsed, never printed)
    val = {"M": target_om_sha}
    for name, rel in (("S", "referee_sigma/sigma_map.json"), ("P", "referee_psi/psi_map.json")):
        p = os.path.join(inst, rel)
        if os.path.exists(p):
            val[name] = V.sha_f(p)
    # ---- public / analyst files
    pub_files = []
    for rel in ("INSTANCE.json", "public/campaign_reblinded.json", "public/analyst_view.json",
                "public/analyst_allowlist.json", "public/COMMITMENTS.txt"):
        if os.path.exists(os.path.join(inst, rel)):
            pub_files.append(os.path.join(inst, rel))
    allow = V.load_json(os.path.join(inst, "public", "analyst_allowlist.json"))
    for m in allow["fixed_members"]:
        if m["file"] == "analyst_view.json":
            continue
        src = m["source"].split(" ")[0]
        if os.path.exists(os.path.join(V.R6, src)):
            pub_files.append(os.path.join(V.R6, src))
    for d in extra_public:
        for dp, _dn, fs in os.walk(d):
            for f in sorted(fs):
                pub_files.append(os.path.join(dp, f))
    toks = set()
    for p in pub_files:
        try:
            t = V.read_bytes(p).decode("utf-8", errors="ignore")
        except OSError:
            continue
        toks |= set(HEXTOK.findall(t))
    return dict(new=new, old=old, csha=csha, all_new=all_new, role_of=role_of, idx_in_role=idx_in_role, tpls=tpls,
                val=val, fmt_ok=fmt_ok, pub_files=pub_files, toks=sorted(toks))


# ================================================================================================ workers
G = {}


def init(state):
    G.update(state)
    G["full"] = {t for t in state["toks"] if len(t) == 64}
    pre = {}
    for t in state["toks"]:
        pre.setdefault(t[:12], []).append(t)
    G["pre"] = pre
    G["valset"] = {v: k for k, v in state["val"].items()}


def hit(h):
    """public match: full token or public prefix token (>= 12 hex)"""
    if h in G["full"]:
        return True
    for t in G["pre"].get(h[:12], ()):
        if h.startswith(t):
            return True
    return False


def work_pi(first):
    """all pi with targets[0] -> base circuit `first` (9! x 2 assignments)."""
    new, csha, tp = G["new"], G["csha"], G["tpls"]
    all_new, role_of, iir = G["all_new"], G["role_of"], G["idx_in_role"]
    nt = len(new["target"])
    rest = [j for j in range(nt) if j != first]
    kat_perms = list(itertools.permutations(range(len(new["kat"]))))
    cnt = {k: 0 for k in ("M_dump", "M_canon", "H_sorted", "H_idcolon", "H_json")}
    valhits = {"M": 0}
    n = 0
    sha = hashlib.sha256
    for perm in itertools.permutations(rest):
        pt = (first,) + perm
        for pk in kat_perms:
            svals = []
            for nid in all_new:
                r, i = role_of[nid], iir[nid]
                j = pt[i] if r == "target" else (pk[i] if r == "kat" else 0)
                svals.append(csha[r][i][j])
            n += 1
            b = fill(tp["M_dump"], svals, None)
            h = sha(b).hexdigest()
            if hit(h):
                cnt["M_dump"] += 1
            if G["valset"].get(h) == "M":
                valhits["M"] += 1
            if hit(sha(fill(tp["M_canon"], svals, None)).hexdigest()):
                cnt["M_canon"] += 1
            if hit(sha(b"\n".join(sorted(svals))).hexdigest()):
                cnt["H_sorted"] += 1
            if hit(sha(b"".join(nid.encode() + b":" + s + b"\n" for nid, s in zip(all_new, svals))).hexdigest()):
                cnt["H_idcolon"] += 1
            if hit(sha(b"[" + b",".join(b'"' + s + b'"' for s in svals) + b"]").hexdigest()):
                cnt["H_json"] += 1
    return dict(n=n, cnt=cnt, valhits=valhits)


def work_kappa(first):
    """all kappa_t with targets[0] -> key first+1 (9! assignments) x 2 KAT assignments."""
    new, tp = G["new"], G["tpls"]
    nt = len(new["target"])
    keys = list(range(1, nt + 1))
    rest = [k for k in keys if k != first + 1]
    kat_keys = sorted(G["kat_key_set"])
    kat_perms = list(itertools.permutations(kat_keys))
    cnt = {k: 0 for k in ("S_dump", "S_canon", "J_dump", "J_canon")}
    valhits = {"S": 0}
    n_t, n_j = 0, 0
    sha = hashlib.sha256
    for perm in itertools.permutations(rest):
        kt = (first + 1,) + perm
        kv = [str(k).encode() for k in kt]
        n_t += 1
        b = fill(tp["S_dump"], None, kv)
        h = sha(b).hexdigest()
        if hit(h):
            cnt["S_dump"] += 1
        if G["valset"].get(h) == "S":
            valhits["S"] += 1
        if hit(sha(fill(tp["S_canon"], None, kv)).hexdigest()):
            cnt["S_canon"] += 1
        for pk in kat_perms:
            kv2 = kv + [str(k).encode() for k in pk]
            n_j += 1
            if hit(sha(fill(tp["J_dump"], None, kv2)).hexdigest()):
                cnt["J_dump"] += 1
            if hit(sha(fill(tp["J_canon"], None, kv2)).hexdigest()):
                cnt["J_canon"] += 1
    return dict(n_t=n_t, n_j=n_j, cnt=cnt, valhits=valhits)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True)
    ap.add_argument("--extra-public", action="append", default=[])
    ap.add_argument("--label", required=True)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args(argv)
    t0 = time.time()
    reg0 = V.sha_f(V.REG)
    st = setup(os.path.abspath(a.instance), [os.path.abspath(x) for x in a.extra_public])
    F = V.load_json(V.REG)
    st["kat_key_set"] = F["kat_key_set"]
    init(st)
    # small families in the main process
    small = {"P_dump": 0, "P_canon": 0, "C_id": 0}
    p_val = 0
    for pk in itertools.permutations(sorted(F["kat_key_set"])):
        kv = [str(k).encode() for k in pk]
        h = hashlib.sha256(fill(st["tpls"]["P_dump"], None, kv)).hexdigest()
        small["P_dump"] += hit(h)
        p_val += G["valset"].get(h) == "P"
        small["P_canon"] += hit(hashlib.sha256(fill(st["tpls"]["P_canon"], None, kv)).hexdigest())
    n_cid = 0
    for r in ROLES:
        for row in st["csha"][r]:
            for s in row:
                n_cid += 1
                small["C_id"] += hit(s.decode())
    nt = len(st["new"]["target"])
    with mp.get_context("spawn").Pool(a.workers, initializer=init, initargs=(st,)) as pool:
        rp = pool.map(work_pi, range(nt))
        rk = pool.map(work_kappa, range(nt))
    tot_pi = sum(x["n"] for x in rp)
    cnt = {}
    for x in rp + rk:
        for k, v in x["cnt"].items():
            cnt[k] = cnt.get(k, 0) + v
    cnt.update(small)
    val = dict(M=sum(x["valhits"]["M"] for x in rp), S=sum(x["valhits"]["S"] for x in rk), P=p_val)
    res = dict(label=a.label, registration_sha256_start=reg0, instance_format=V.load_json(
        os.path.join(a.instance, "INSTANCE.json")).get("format"),
        n_public_files=len(st["pub_files"]), public_files=[os.path.relpath(p, a.instance) if p.startswith(
            os.path.abspath(a.instance)) else ("REPO:" + os.path.relpath(p, V.R6) if p.startswith(V.R6) else
                                               "EXTRA:" + os.path.basename(p)) for p in st["pub_files"]],
        n_public_hex_tokens=len(st["toks"]), n_public_hex64=sum(1 for t in st["toks"] if len(t) == 64),
        manifest_dump_format_reproduces_file=st["fmt_ok"],
        n_pi_assignments=tot_pi, n_kappa_target=sum(x["n_t"] for x in rk), n_kappa_joint=sum(x["n_j"] for x in rk),
        n_per_id_circuit_hashes=n_cid,
        public_matches_by_family=cnt, public_matches_total=sum(cnt.values()),
        validation_unique_hits=val,
        validation_note="M: plain sha256 of operator/manifest.json; S: of referee_sigma/sigma_map.json; P: of "
                        "referee_psi/psi_map.json -- each must be hit by exactly one enumerated assignment (proves the "
                        "templates and the enumerator cover the real formats); these values are NOT public",
        seconds=round(time.time() - t0, 1), registration_sha256_end=V.sha_f(V.REG))
    p, s = V.dump(res, f"v4_sigma_enum_{a.label}.json")
    print(json.dumps({k: v for k, v in res.items() if k != "public_files"}, indent=1))
    print("->", p, s)


if __name__ == "__main__":
    main()
