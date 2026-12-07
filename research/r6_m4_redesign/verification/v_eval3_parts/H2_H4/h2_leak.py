"""h2_leak.py -- H2: OWN leak search (file ID <-> key) over the registration, the analyst-visible files and every public
file of research/r6_m4_redesign.

Truth used for the search: derived IN MEMORY by an own noiseless branch simulation of the 13 delivered QASM files
(h24lib.derive_roles_keys); no sealed file is opened here.  Nothing pairing an ID with a key is written or printed:
the report lists file paths, leak types, counts and masked context only.

Leak types searched
  JSON  json_pair         an ID-keyed object / an object carrying an ID has a key-like field equal to f(d)
                          (f in {d, d^-1 mod 11, 11-d}, the point [d]G) -- or a scalar value equal to d under an ID key
        json_reverse      an object keyed by key-like values 1..10 whose values are the matching IDs
        json_parallel     two sibling lists (IDs / ints) whose ints equal f(d) position by position
        per_id_attribute  an ID-keyed / ID-carrying record with a circuit attribute: CZ count, CZ depth, placement,
                          register qubits, duration, circuit / ops sha256, outcome law or counts (256 / 16x16 array)
  TEXT  text_pair         consistent "ID ... n" / "n ... ID" pairs with n = f(d) on >= 3 lines (binomial p <= 1e-3),
                          or ONE strong-syntax pair (key / 키 / d= / k= / -> / =>) for manual review
        text_point        "(x, y)" equal to [d]G or "[d]G" on the line of its ID
        table_column      markdown table column equal to f(d) or to the CZ count on >= 2 rows naming one ID each
        text_cz           a number equal to the ID's own CZ count on the ID's line (>= 2 IDs in one file)
  ANY   circuit_hash      a per-ID circuit sha256 (QASM file or ops file) anywhere outside the operator side
  ORDER id_order          a list / dict insertion order / first-appearance order of >= 3 keyed IDs that is not
                          alphabetical; flagged as LEAK if it is the key order (ascending/descending), else REVIEW
        key_order_by_id   a permutation of keys (list of 10 distinct 1..10, dict keyed "1".."10") or a KAT key pair
                          written in sorted-ID / manifest order
  NPZ   npz_id_names      array names inside .npz files that contain an ID
Classes: analyst_visible (strict: no ID-attribute at all beyond role/shots), public, operator_side (circuits, ops,
laws by ID: allowed to carry per-ID circuit data, must never reach the analyst), sealed (skipped).
Run: /Users/topamini/code/양자연구/.venv/bin/python -I h2_leak.py
"""
import json
import math
import os
import re
import sys
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h24lib as L  # noqa: E402

R6 = L.R6
R = 11
ANALYST_VISIBLE = {
    "w11_campaign_v4/campaign_v4.json", "w11_campaign_v4/campaign_v4.sha256", "w11_campaign_v4/analyst_view.json",
    "w11_campaign_v4/analyst_allowlist_v4.json", "w10_tools/analyst/analyst.py", "w10_tools/analyst/rule_s_v3.py",
    "w10_tools/analyst/prereg_rule_s_v3.json", "w10_tools/analyst/ALLOWLIST.json"}
OPERATOR_PREFIX = ("w8_hdirect/qasm/", "w8_hdirect/ops/", "w8_hdirect/out/aer/", "w8_hdirect/ldirect/manifest.json")
OPERATOR_FILES = {"w8_hdirect/out/laws_dmsim.npz", "w8_hdirect/out/aer_counts.npz", "w8_hdirect/out/kf0_laws_dmsim.npz",
                  "w8_hdirect/out/ldirect_laws_dmsim.npz"}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules"}
SKIP_EXT = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".so", ".dylib", ".gz", ".zip", ".svg", ".ico"}
KEYLIKE = re.compile(r"^(key|keys|d|k|kk|true_key|d_true|key_d|sealed_key|kat_key|truth|dstar|d_star|q|point|"
                     r"noiseless_key|key_true|k_true|true_d|sim_key|d_hat|cert_key|certified_key|key_of|k_of|label|"
                     r"inverse|kinv|d_inv)$", re.I)
ATTR = re.compile(r"(^|_)(cz|cz_count|n_cz|cz_depth|depth|placement|register_qubits|layout|qubits|duration|dur|"
                  r"sha256|qasm_sha256|ops_sha256|law|counts|probs|ideal|eta|eta_star|margin|stage_cz|cost)($|_)", re.I)
STRONG = re.compile(r"(key|키|\bk\s*[=:]|\bd\s*[=:]|->|→|=>|truth|true)", re.I)
INT_TOK = re.compile(r"(?<![\w.])(\d{1,3})(?![\w.])")
PT_TOK = re.compile(r"[\(\[]\s*(\d)\s*,\s*(\d)\s*[\)\]]")
KG_TOK = re.compile(r"\[(\d{1,2})\]\s*G")
HEX = re.compile(r"\b[0-9a-f]{64}\b")


def binom_tail(m, n, p=0.1):
    return sum(math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(m, n + 1))


def mask(s, n=70):
    s = re.sub(r"W8[A-Z0-9]{4}", "<ID>", s)
    s = re.sub(r"\d", "#", s)
    return s[:n]


class Truth:
    def __init__(self):
        self.M, self.cz, self.stats = L.derive_roles_keys()
        self.keyed = sorted(c for c, v in self.M.items() if v != "KF")
        self.all_ids = sorted(self.M)
        self.idre = re.compile("|".join(map(re.escape, self.all_ids)))
        with open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")) as fh:
            cj = json.load(fh)
        self.role = {p["id"]: p["role"] for j in cj["jobs"] for p in j["pubs"]}
        self.kat_ids = {c for c, r in self.role.items() if r == "kat"}
        self.f = {}
        for c in self.keyed:
            d = self.M[c]
            self.f[c] = dict(d=d, inv=pow(d, -1, R), neg=R - d)
        self.Q = {c: L.ec_mul(self.M[c]) for c in self.keyed}
        # circuit hashes (operator side): QASM files and ops files
        self.hashes = {}
        for c in self.all_ids:
            self.hashes[L.sha256_file(os.path.join(R6, "w8_hdirect", "qasm", c + ".qasm"))] = c
            op = os.path.join(R6, "w8_hdirect", "ops", c + ".json")
            if os.path.exists(op):
                self.hashes[L.sha256_file(op)] = c
                try:
                    with open(op) as fh:
                        oj = json.load(fh)
                    for h in re.findall(r"[0-9a-f]{64}", json.dumps(oj)):
                        self.hashes.setdefault(h, c)
                except Exception:                                    # noqa: BLE001
                    pass

    def equiv(self, c, n):
        if c not in self.f:
            return []
        return [k for k, v in self.f[c].items() if v == n]


def classify(relp):
    if "referee_sealed" in relp.split("/") or "referee_sim" in relp.split("/"):
        return "sealed"
    if relp in ANALYST_VISIBLE:
        return "analyst_visible"
    if relp.startswith(OPERATOR_PREFIX) or relp in OPERATOR_FILES:
        return "operator_side"
    if relp.startswith("verification/v_eval3_parts/") and not relp.startswith("verification/v_eval3_parts/H2_H4/"):
        return "public_other_verifier_in_progress"
    return "public"


def iter_files():
    for dp, dns, fns in os.walk(R6):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = os.path.join(dp, fn)
            if os.path.splitext(fn)[1].lower() in SKIP_EXT:
                continue
            yield p


# ------------------------------------------------------------------------------------------------ order checks
def order_check(seq, T, where, kind, findings, cls):
    """Never reports a statistic of the truth: only LEAK (key order) or REVIEW (unexplained order)."""
    ids = [c for c in seq if c in T.f]
    if len(ids) < 3 or len(set(ids)) != len(ids):
        return
    if ids == sorted(ids):
        return
    ks = [T.M[c] for c in ids]
    if ks == sorted(ks) or ks == sorted(ks, reverse=True):
        findings.append(dict(type="id_order", level="LEAK", where=where, kind=kind, n_ids=len(ids),
                             detail="IDs listed in key order"))
        return
    roles = [T.role.get(c, "?") for c in ids]
    by_role_sorted = all([c for c in ids if T.role.get(c) == r] == sorted(c for c in ids if T.role.get(c) == r)
                         for r in set(roles))
    blocks = [r for i, r in enumerate(roles) if i == 0 or roles[i - 1] != r]
    if by_role_sorted and len(blocks) == len(set(blocks)):
        return                                   # alphabetical within contiguous role blocks: key-independent
    findings.append(dict(type="id_order", level="REVIEW", where=where, kind=kind, n_ids=len(ids),
                         detail="ID order is neither alphabetical nor alphabetical within role blocks"))


def key_perm_check(seq, T, where, findings, ref_orders):
    """seq of ints: flag if it equals the keys of the targets / KATs written in an ID-derived order."""
    s = [int(x) for x in seq]
    for name, ref in ref_orders.items():
        if name.startswith("kat_pair") and not where.endswith("#katnode"):
            continue
        if len(ref) >= 2 and s == ref and s != sorted(s):
            findings.append(dict(type="key_order_by_id", level="LEAK", where=where, kind=name, n_ids=len(s),
                                 detail="key sequence equals the keys in an ID-derived order"))


# ------------------------------------------------------------------------------------------------ JSON
def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def scan_json(obj, T, relp, cls, findings, ref_orders):
    def rec_check(cid, rec, path):
        """rec: the value under an ID key, or the dict that carries the ID."""
        if cid not in T.f:
            return
        if is_int(rec) and rec == T.f[cid]["d"]:
            findings.append(dict(type="json_pair", level="LEAK", where=path, kind="scalar_under_id",
                                 detail="value under the ID equals its key"))
        if isinstance(rec, dict):
            for k, v in rec.items():
                if KEYLIKE.match(str(k)):
                    if is_int(v) and T.equiv(cid, v):
                        findings.append(dict(type="json_pair", level="LEAK", where=path + "/" + str(k),
                                             kind="+".join(T.equiv(cid, v)), detail=f"field {k!r} = f(key)"))
                    if isinstance(v, list) and len(v) == 2 and all(is_int(x) for x in v) and tuple(v) == T.Q[cid]:
                        findings.append(dict(type="json_pair", level="LEAK", where=path + "/" + str(k),
                                             kind="point", detail="field = [d]G"))
                if ATTR.search(str(k)):
                    lvl = {"analyst_visible": "LEAK", "operator_side": "OK"}.get(cls, "REVIEW")
                    extra = ""
                    if is_int(v) and re.search(r"cz", str(k), re.I) and not re.search(r"depth", str(k), re.I):
                        extra = " (= own CZ count)" if v == T.cz[cid] else " (!= own CZ count)"
                    findings.append(dict(type="per_id_attribute", level=lvl, where=path + "/" + str(k),
                                         kind=str(k), detail="per-ID circuit / law attribute" + extra))
                if isinstance(v, list) and len(v) in (256, 16):
                    arr = np.asarray(v, dtype=float) if all(isinstance(x, (int, float, list)) for x in v) else None
                    if arr is not None and arr.size == 256 and np.all(arr >= 0) and arr.sum() > 0:
                        P = arr.reshape(16, 16) / arr.sum()
                        ll = [float((P * np.log(np.clip(L.ideal_law(d), 1e-300, None))).sum()) for d in range(1, 11)]
                        dec = int(np.argmax(ll)) + 1
                        findings.append(dict(type="per_id_attribute", level=("OK" if cls == "operator_side" else
                                                                             "LEAK" if dec == T.f[cid]["d"] else "REVIEW"),
                                             where=path + "/" + str(k), kind="distribution",
                                             detail="per-ID 256-cell array (ML key = true key)" if dec == T.f[cid]["d"]
                                             else "per-ID 256-cell array"))
                if isinstance(v, str) and v in T.hashes:
                    findings.append(dict(type="circuit_hash", level="LEAK" if cls != "operator_side" else "OK",
                                         where=path + "/" + str(k), kind="hash_with_id", detail="per-ID circuit hash"))

    def walk(node, path):
        if isinstance(node, dict):
            keys = list(node.keys())
            idk = [k for k in keys if k in T.M]
            if len(idk) >= 1:
                for k in idk:
                    rec_check(k, node[k], f"{path}/<ID>")
                order_check(idk, T, path, "dict_insertion_order", findings, cls)
            carried = [v for v in node.values() if isinstance(v, str) and v in T.M]
            if len(carried) == 1:
                rec_check(carried[0], node, f"{path}{{id}}")
            # reverse: keyed by "1".."10"
            kl = [k for k in keys if re.fullmatch(r"\d{1,2}", str(k)) and 1 <= int(k) <= 10]
            if kl:
                for k in kl:
                    v = node[k]
                    vs = [v] if isinstance(v, str) else (v if isinstance(v, list) else [])
                    for x in vs:
                        if isinstance(x, str) and x in T.f and T.f[x]["d"] == int(k):
                            findings.append(dict(type="json_reverse", level="LEAK", where=f"{path}/<k>",
                                                 detail="key-keyed object holds the matching ID"))
                if len(kl) >= 2:
                    key_perm_check(kl, T, f"{path} (dict keys)", findings, ref_orders)
            flat = keys + [x for v in node.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str)]
            if any(x in T.kat_ids for x in flat):
                for k, v in node.items():
                    if isinstance(v, list) and len(v) == 2 and all(is_int(x) for x in v):
                        key_perm_check(v, T, f"{path}/{k}#katnode", findings, ref_orders)
            # parallel lists
            lists = {k: v for k, v in node.items() if isinstance(v, list) and v}
            idlists = {k: v for k, v in lists.items() if all(isinstance(x, str) and x in T.M for x in v)}
            intlists = {k: v for k, v in lists.items() if all(is_int(x) for x in v)}
            for ka, va in idlists.items():
                for kb, vb in intlists.items():
                    if len(va) == len(vb) and len(va) >= 2:
                        for fn in ("d", "inv", "neg"):
                            if all(c in T.f and T.f[c][fn] == x for c, x in zip(va, vb)):
                                findings.append(dict(type="json_parallel", level="LEAK", where=f"{path}/{ka}|{kb}",
                                                     kind=fn, detail="parallel ID / key lists"))
                        if all(T.cz.get(c) == x for c, x in zip(va, vb)):
                            findings.append(dict(type="json_parallel", level="LEAK", where=f"{path}/{ka}|{kb}",
                                                 kind="cz", detail="parallel ID / CZ lists"))
            for k, v in node.items():
                walk(v, f"{path}/{k}" if not (k in T.M) else f"{path}/<ID>")
        elif isinstance(node, list):
            ids = [x for x in node if isinstance(x, str) and x in T.M]
            if len(ids) >= 2:
                order_check(ids, T, path, "list_order", findings, cls)
            if node and all(is_int(x) for x in node):
                key_perm_check(node, T, path, findings, ref_orders)
            for i, v in enumerate(node):
                walk(v, f"{path}[]")
        elif isinstance(node, str):
            if node in T.hashes and cls not in ("operator_side",):
                findings.append(dict(type="circuit_hash", level="LEAK", where=path, kind="hash_value",
                                     detail="per-ID circuit hash present (without ID in the same node)"))

    walk(obj, "")


# ------------------------------------------------------------------------------------------------ text
def scan_text(text, T, relp, cls, findings):
    lines = text.splitlines()
    slots = {}                                      # (direction, rank, fn) -> [matches, lines]
    first = []
    cz_hits = set()
    for ln_no, ln in enumerate(lines, 1):
        found = [(m.group(0), m.start(), m.end()) for m in T.idre.finditer(ln)]
        for c, _, _ in found:
            if c not in first:
                first.append(c)
        keyed = [x for x in found if x[0] in T.f]
        if len(keyed) >= 3:
            order_check([x[0] for x in keyed], T, f"line {ln_no}", "line_order", findings, cls)
        # Q point / [d]G on the line
        for c, s, e in keyed:
            for m in PT_TOK.finditer(ln):
                if (int(m.group(1)), int(m.group(2))) == T.Q[c]:
                    findings.append(dict(type="text_point", level="LEAK" if len(keyed) == 1 else "REVIEW",
                                         where=f"line {ln_no}", detail=mask(ln)))
            for m in KG_TOK.finditer(ln):
                if int(m.group(1)) == T.f[c]["d"] and len(keyed) == 1:
                    findings.append(dict(type="text_point", level="LEAK", where=f"line {ln_no}", detail=mask(ln)))
        if len(keyed) != 1:
            continue
        c, s, e = keyed[0]
        stripped = T.idre.sub(lambda m: " " * len(m.group(0)), ln)
        ints = [(int(m.group(1)), m.start()) for m in INT_TOK.finditer(stripped)]
        after = [n for n, p in ints if p >= e]
        before = [n for n, p in reversed(ints) if p < s]
        for direction, arr in (("after", after), ("before", before)):
            for rank, n in enumerate(arr[:3]):
                for fn in ("d", "inv", "neg"):
                    key = (direction, rank, fn)
                    sl = slots.setdefault(key, [0, 0])
                    sl[1] += 1
                    if T.f[c][fn] == n:
                        sl[0] += 1
        if T.cz.get(c) is not None and any(n == T.cz[c] for n, _ in ints):
            cz_hits.add(c)
        # strong syntax single pair
        for m in INT_TOK.finditer(stripped):
            n = int(m.group(1))
            if n != T.f[c]["d"]:
                continue
            lo, hi = (e, m.start()) if m.start() >= e else (m.end(), s)
            gap = ln[lo:hi] if hi > lo else ""
            if len(gap) <= 15 and STRONG.search(gap):
                findings.append(dict(type="text_pair", level="REVIEW", where=f"line {ln_no}", kind="single_strong",
                                     detail=mask(ln)))
    for (direction, rank, fn), (m, n) in slots.items():
        if m >= 3 and m >= 0.5 * n and binom_tail(m, n) <= 1e-3:
            findings.append(dict(type="text_pair", level="LEAK", where=f"{direction} #{rank + 1}", kind=fn,
                                 detail=f"{m}/{n} ID lines carry f(key) at this position"))
    if len(cz_hits) >= 2:
        findings.append(dict(type="text_cz", level="LEAK" if cls == "analyst_visible" else "REVIEW",
                             where="lines", detail=f"{len(cz_hits)} IDs share a line with their own CZ count"))
    order_check(first, T, "file", "first_appearance_order", findings, cls)
    for h in set(HEX.findall(text)):
        if h in T.hashes and cls != "operator_side":
            findings.append(dict(type="circuit_hash", level="LEAK", where="text", kind="hash_in_text",
                                 detail="per-ID circuit hash present"))
    scan_tables(lines, T, findings)


def scan_tables(lines, T, findings):
    rows = [(i + 1, [x.strip() for x in ln.strip().strip("|").split("|")]) for i, ln in enumerate(lines)
            if ln.strip().startswith("|") and ln.count("|") >= 3]
    stats = {}
    for ln_no, cells in rows:
        ids = [c for c in cells if c in T.f] + [m.group(0) for cell in cells for m in T.idre.finditer(cell)
                                                 if cell not in T.f and m.group(0) in T.f]
        ids = list(dict.fromkeys(ids))
        if len(ids) != 1:
            continue
        cid = ids[0]
        for j, cell in enumerate(cells):
            if re.fullmatch(r"\d{1,3}", cell):
                n = int(cell)
                for fn in ("d", "inv", "neg", "cz"):
                    want = T.cz.get(cid) if fn == "cz" else T.f[cid][fn]
                    st = stats.setdefault((len(cells), j, fn), [0, 0])
                    st[1] += 1
                    st[0] += int(n == want)
    for (w, j, fn), (m, n) in stats.items():
        if m >= 2 and m == n:
            findings.append(dict(type="table_column", level="LEAK", where=f"table width {w} col {j}", kind=fn,
                                 detail=f"{m}/{n} ID rows: column = {fn}"))


LIST_TOK = re.compile(r"[\[\(]\s*(\d{1,2}(?:\s*,\s*\d{1,2}){1,11})\s*[\]\)]")


def scan_text_perm(text, T, findings, ref_orders):
    """ID-free text: bracketed int lists and markdown-table columns equal to the keys in an ID-derived order."""
    for m in LIST_TOK.finditer(text):
        seq = [int(x) for x in re.split(r"\s*,\s*", m.group(1))]
        if len(seq) >= 10:
            key_perm_check(seq, T, "text list", findings, ref_orders)
    rows = [[x.strip() for x in ln.strip().strip("|").split("|")] for ln in text.splitlines()
            if ln.strip().startswith("|") and ln.count("|") >= 3]
    i = 0
    while i < len(rows):                       # contiguous table blocks
        j = i
        while j < len(rows) and len(rows[j]) == len(rows[i]):
            j += 1
        block = rows[i:j]
        for col in range(len(rows[i])):
            vals = [r[col] for r in block if re.fullmatch(r"\d{1,2}", r[col])]
            if len(vals) >= 10:
                key_perm_check([int(v) for v in vals], T, "table column", findings, ref_orders)
        i = j


def scan_npz(path, T, cls, findings):
    try:
        names = zipfile.ZipFile(path).namelist()
    except Exception:                                               # noqa: BLE001
        return
    hit = [n for n in names if T.idre.search(n)]
    if hit:
        findings.append(dict(type="npz_id_names", level="OK" if cls == "operator_side" else "LEAK", where="names",
                             detail=f"{len(hit)} arrays named by ID"))
    order_check([T.idre.search(n).group(0) for n in names if T.idre.search(n)], T, "npz names", "npz_order",
                findings, cls)


def main():
    T = Truth()
    keys_sorted_targets = [T.M[c] for c in sorted(c for c in T.keyed)]
    with open(os.path.join(R6, "w11_campaign_v4", "campaign_v4.json")) as fh:
        C = json.load(fh)
    roles = {p["id"]: p["role"] for j in C["jobs"] for p in j["pubs"]}
    tg = sorted(c for c in T.keyed if roles.get(c) == "target")
    kt = sorted(c for c in T.keyed if roles.get(c) == "kat")
    ref_orders = {"targets_sorted_id": [T.M[c] for c in tg], "targets_plus_kats_sorted_id": [T.M[c] for c in tg + kt],
                  "all_keyed_sorted_id": keys_sorted_targets}
    kat_pair = [T.M[c] for c in kt]
    if kat_pair != sorted(kat_pair):
        ref_orders["kat_pair_sorted_id"] = kat_pair
    report, per_class = [], {}
    n_files = 0
    for p in iter_files():
        relp = L.rel(p)
        cls = classify(relp)
        per_class.setdefault(cls, dict(files=0, files_with_ids=0, leak=0, review=0))
        if cls == "sealed":
            per_class[cls]["files"] += 1
            continue
        n_files += 1
        per_class[cls]["files"] += 1
        findings = []
        if p.endswith(".npz"):
            scan_npz(p, T, cls, findings)
        else:
            try:
                if os.path.getsize(p) > 40 * 1024 * 1024:
                    continue
                with open(p, "rb") as fh:
                    raw = fh.read()
                text = raw.decode("utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            has_id = bool(T.idre.search(text))
            if has_id:
                per_class[cls]["files_with_ids"] += 1
            has_hash = any(h in T.hashes for h in set(HEX.findall(text)))
            if not (has_id or has_hash):
                # still check key permutations in ID-derived order (written without IDs)
                if not p.endswith(".json"):
                    scan_text_perm(text, T, findings, ref_orders)
                if p.endswith(".json"):
                    try:
                        scan_json(json.loads(text), T, relp, cls, findings, ref_orders)
                    except Exception:                               # noqa: BLE001
                        pass
            else:
                if p.endswith(".json"):
                    try:
                        scan_json(json.loads(text), T, relp, cls, findings, ref_orders)
                    except json.JSONDecodeError:
                        pass
                scan_text(text, T, relp, cls, findings)
        # analyst-visible strictness: no ID outside the role lists / PUB records
        for f in findings:
            if f["level"] == "LEAK":
                per_class[cls]["leak"] += 1
            elif f["level"] == "REVIEW":
                per_class[cls]["review"] += 1
        if findings:
            report.append(dict(path=relp, cls=cls, n=len(findings),
                               findings=[dict(f) for f in findings if f["level"] != "OK"],
                               ok_notes=sorted({f["type"] for f in findings if f["level"] == "OK"})))
    # ----- explicit structure checks of the analyst-visible registration
    av = {}
    view = json.load(open(os.path.join(R6, "w11_campaign_v4", "analyst_view.json")))
    av["view_keys"] = sorted(view)
    av["view_lists_sorted"] = all(view[k] == sorted(view[k]) for k in ("target_ids", "kat_ids"))
    pub_fields = sorted({k for j in C["jobs"] for p in j["pubs"] for k in p})
    av["campaign_pub_fields"] = pub_fields
    av["campaign_pub_order_sorted_within_role"] = all(
        [p["id"] for p in j["pubs"] if p["role"] == r] == sorted(p["id"] for p in j["pubs"] if p["role"] == r)
        for j in C["jobs"] for r in ("target", "kat"))
    av["campaign_shots_equal_within_role"] = {j["name"]: sorted({(p["role"], p["shots"]) for p in j["pubs"]})
                                              for j in C["jobs"]}
    ids_in_c = sorted(set(T.idre.findall(json.dumps(C))))
    av["campaign_id_occurrences_only_in_pubs"] = all(
        json.dumps({k: v for k, v in C.items() if k != "jobs"}).count(c) == 0 for c in ids_in_c)
    av["cz_by_key_distinct_values"] = len({T.cz[c] for c in T.keyed})
    lv = {k: v for k, v in per_class.items()}
    out = dict(truth_stats=T.stats, n_files_scanned=n_files, per_class=lv, analyst_visible_structure=av,
               n_files_with_findings=len(report), report=sorted(report, key=lambda r: (r["cls"], r["path"])),
               note="no ID -> key data in this file; IDs masked in contexts")
    L.dumpj(out, os.path.join(HERE, "out", "h2_leak.json"))
    print("truth:", T.stats)
    print("files scanned", n_files)
    for k, v in sorted(per_class.items()):
        print(f"  {k:36s} {v}")
    print("analyst-visible structure:", json.dumps(av))
    for r in out["report"]:
        if r["findings"]:
            print(r["cls"], r["path"], "|", "; ".join(f"{f['level']}:{f['type']}:{f.get('kind', '')}:{f['where'][:40]}:"
                                                      f"{f['detail'][:60]}" for f in r["findings"][:6]),
                  ("... +" + str(len(r["findings"]) - 6)) if len(r["findings"]) > 6 else "")
        else:
            print(r["cls"], r["path"], "| OK notes:", r["ok_notes"])


if __name__ == "__main__":
    main()
