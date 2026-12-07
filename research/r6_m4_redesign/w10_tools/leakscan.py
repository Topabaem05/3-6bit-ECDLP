"""leakscan.py -- automated file-ID -> key LEAK SCANNER for R6 campaign v4 (track X3).

Given a sealed map (referee input, path argument) and a list of files / directories, search for any linkage between
opaque circuit IDs and keys.  The report lists ONLY file paths, leak types, counts and masked context signatures; it
never prints an ID, a key or a mapping.

Leak types (each finding: path, type, detail with digits masked, n_ids, n_match):
  json_pair            JSON: an ID-keyed object / ID-carrying record has a field equal to the key or a bijective
                       function of it (key, key^-1 mod 11, 11-key, the point [d]G, its lexicographic label)
  json_reverse_pair    JSON: an object keyed by key-like values whose values are the matching IDs
  sealed_attribute     JSON or text: a per-ID value equal to a sealed per-ID attribute (CZ count, CZ depth, register
                       placement, circuit/ops sha256, ...): such values narrow the key
  decodable_data       per-ID outcome distributions / counts (JSON arrays of 256 or 16x16, npz arrays named by ID) whose
                       maximum-likelihood key under the ideal laws equals the true key
  key_order_follows_id_order  a per-key structure (dict insertion order, list, text line) whose key order equals the
                       keys of the IDs in sorted-ID / sealed-map order (e.g. p_by_key written in file-ID order)
  ids_in_key_order     a list / text line / first-appearance order of IDs that equals the IDs sorted by key
  text_pair            text: a consistent context "ID <sep> number" or "number <sep> ID" whose number equals the key
                       (or a derived value) for several IDs (masked separator signature reported)
  text_point           text: the point [d]G or "[d]G" written next to its ID
  table_column         markdown table: a column equal to the key (or a sealed attribute) on rows naming one ID
  text_pair_single_review  ONE ID next to its key with strong syntax ("key 7 (ID", "ID -> 7", "ID (k=7)"); low
                       confidence (1-in-10 coincidence), listed for manual review
Thresholds are chosen so that coincidences are unlikely (binomial tails with chance 1/10 per ID; strong syntax such as
'->', 'key', 'k=', 'd=' needs fewer IDs).  A clean file (IDs with decisions, key-sorted or aggregated per-key tables)
is not flagged (tests/t5_leakscan.py).

Usage:
  python -I leakscan.py --sealed SEALED.json [--sealed MORE.json] PATH [PATH ...] [--json OUT.json]
Paths containing a "referee_sealed" or "referee_sim" component are skipped unless --include-sealed.
Nothing here submits anything to IBM or needs credentials.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

import numpy as np

R = 11
CURVE = (7, 2, 6)        # y^2 = x^3 + 2x + 6 over F_7
G = (1, 3)
STRONG_FIELDS = {"key", "d", "k", "true_key", "d_true", "key_d", "sealed_key", "kat_key", "truth", "d_star", "dstar",
                 "q", "point", "noiseless_key", "key_true", "k_true", "true_d", "sim_key"}
STRONG_SEP = re.compile(r"(→|->|=>|키|key|\bk\s*=|\bd\s*=|\bk\s*:|\bd\s*:|truth|true)", re.I)
INT_TOKEN = re.compile(r"(?<![\w.])(\d{1,4})(?![\w.])")
POINT_TOKEN = re.compile(r"[\(\[]\s*(\d)\s*,\s*(\d)\s*[\)\]]")
KG_TOKEN = re.compile(r"\[(\d{1,2})\]\s*G")
LOOSE_AFTER = re.compile(r"[\s_\-|:]*(?:d|k|key|키|kat|true)[\s_=:\-]*(\d{1,2})(?!\d)", re.I)   # "ID_d7", "ID k7", "ID key=7"
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules"}
SKIP_EXT = {".pyc", ".png", ".jpg", ".pdf", ".so", ".dylib", ".zip", ".gz"}
MAX_BYTES = 40 * 1024 * 1024
ATTR_SKIP = {"role", "key", "note", "qasm", "ops", "stages", "stage_tables", "stage_domains", "compiler_counts",
             "identical_to_w4", "w4_file", "warning"}


# ============================================================================================ group / key helpers
def ec_add(P, Q):
    p, a, _ = CURVE
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    if P == Q:
        lam = (3 * P[0] * P[0] + a) * pow(2 * P[1], -1, p) % p
    else:
        lam = (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p) % p
    x = (lam * lam - P[0] - Q[0]) % p
    return (x, (lam * (P[0] - x) - P[1]) % p)


def mult(k):
    P = None
    for _ in range(int(k)):
        P = ec_add(P, G)
    return P


POINTS = {k: mult(k) for k in range(1, R)}
LEX = {pt: i + 1 for i, pt in enumerate(sorted(POINTS.values()))}
KEYMAPS = {
    "key": lambda k: k,
    "key_inverse_mod11": lambda k: pow(k, -1, R),
    "key_negation_11_minus": lambda k: R - k,
    "point_[d]G": lambda k: POINTS[k],
    "lex_label_of_[d]G": lambda k: LEX[POINTS[k]],
}


def binom_tail(m, n, p=0.1):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(m, n + 1))


def mask(s, n=60):
    s = re.sub(r"\d", "#", str(s))
    return s[:n]


def norm(v):
    """Normalise a JSON leaf for equality tests: ints (also integral floats and numeric strings), tuples for lists."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return int(v) if float(v).is_integer() else None
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"-?\d{1,6}", s):
            return int(s)
        m = POINT_TOKEN.fullmatch(s)
        if m:
            return (int(m.group(1)), int(m.group(2)))
        return s
    if isinstance(v, (list, tuple)):
        if len(v) <= 64 and all(isinstance(x, (int, float, str)) and not isinstance(x, bool) for x in v):
            t = tuple(norm(x) for x in v)
            return None if any(x is None for x in t) else t
        return None
    return None


# ============================================================================================ sealed map
class Sealed:
    def __init__(self, paths):
        self.info = {}
        self.order = []
        for p in paths:
            with open(p) as fh:
                s = json.load(fh)
            circ = s.get("circuits", s)
            for cid, v in circ.items():
                cid = str(cid)
                if isinstance(v, dict):
                    k = v.get("key")
                    attrs = {a: norm(x) for a, x in v.items() if a not in ATTR_SKIP and norm(x) is not None}
                    if "Q" in v and isinstance(v["Q"], list):
                        attrs.pop("Q", None)          # Q is covered by the point_[d]G key map
                    self.info[cid] = dict(key=None if k in (None, 0, "") else int(k), role=v.get("role"), attrs=attrs)
                else:
                    self.info[cid] = dict(key=int(v), role=None, attrs={})
                self.order.append(cid)
        self.keyed = {c: i["key"] for c, i in self.info.items() if i["key"] is not None}
        ids = sorted(self.info, key=len, reverse=True)
        self.id_re = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(i) for i in ids) + r")(?![A-Za-z0-9])") if ids else None
        roles = {c: i["role"] for c, i in self.info.items()}
        tg = [c for c, r in roles.items() if r == "target" and c in self.keyed]
        if not tg:
            tg = [c for c in self.keyed]
        self.targets = tg
        self.ref_orders = {"sorted_ids": [self.keyed[c] for c in sorted(tg)],
                           "sealed_map_order": [self.keyed[c] for c in self.order if c in tg]}
        self.ids_by_key = sorted(tg, key=lambda c: (self.keyed[c], c))
        self.hashes = {}
        for c, i in self.info.items():
            for a, x in i["attrs"].items():
                for h in ([x] if isinstance(x, str) else list(x) if isinstance(x, tuple) else []):
                    if isinstance(h, str) and HEX64.fullmatch(h):
                        self.hashes[h] = (c, a)

    def ids_in(self, s):
        return self.id_re.findall(s) if self.id_re else []


# ============================================================================================ field tests
def ideal_laws():
    def fejer(M, x):
        f = x - np.round(x)
        out = np.ones_like(f)
        nz = np.abs(f) > 1e-13
        out[nz] = (np.sin(np.pi * M * f[nz]) / (M * np.sin(np.pi * f[nz]))) ** 2
        return out
    k = np.arange(R)
    fu = fejer(16, k[:, None] / R - np.arange(16)[None, :] / 16)
    out = []
    for d in range(1, R):
        fv = fejer(16, ((k * d) % R)[:, None] / R - np.arange(16)[None, :] / 16)
        out.append((fu.T @ fv / R).ravel())
    return np.array(out)


LOGM = np.log(0.5 * ideal_laws() + 0.5 / 256)


def as_distribution(v):
    try:
        a = np.asarray(v, dtype=float)
    except (ValueError, TypeError):
        return None
    if a.size != 256 or a.dtype == object or not np.all(np.isfinite(a)) or (a < 0).any() or a.sum() <= 0:
        return None
    return a.ravel() / a.sum()


def decode(dist):
    return int(np.argmax(LOGM @ dist)) + 1


def flatten(v, rel=(), depth=0, out=None):
    out = {} if out is None else out
    if isinstance(v, dict) and depth < 4:
        for k, x in v.items():
            flatten(x, rel + (str(k),), depth + 1, out)
    else:
        out[rel] = v
    return out


def test_records(records, S, where, findings, kind="json"):
    """records: {id: value}; tests every leaf field against the key maps, sealed attributes and decodability."""
    leaves = {cid: flatten(v) for cid, v in records.items() if cid in S.info}
    rels = set()
    for lv in leaves.values():
        rels |= set(lv)
    for rel in rels:
        pairs = [(cid, lv[rel]) for cid, lv in leaves.items() if rel in lv]
        keyed = [(cid, x) for cid, x in pairs if cid in S.keyed]
        name = (rel[-1] if rel else "<value>").lower()
        field = "/".join(rel) if rel else "<value>"
        if len(keyed) >= 2:
            nv = [(cid, norm(x)) for cid, x in keyed]
            nv = [(c, x) for c, x in nv if x is not None]
            n = len(nv)
            if n >= 2 and len({x for _, x in nv}) >= 2:
                for mname, f in KEYMAPS.items():
                    m = sum(x == f(S.keyed[c]) for c, x in nv)
                    strong = name in STRONG_FIELDS and mname == "key"
                    if (strong and m >= 2 and m >= 0.9 * n) or (m >= 3 and m >= 0.8 * n and binom_tail(m, n) <= 1e-4):
                        findings.append(dict(path=where, type=f"{kind}_pair", detail=f"field '{mask(field)}' = {mname}",
                                             n_ids=n, n_match=m))
            # decodable distributions
            dd = [(c, as_distribution(x)) for c, x in keyed]
            dd = [(c, p) for c, p in dd if p is not None]
            if len(dd) >= 3:
                m = sum(decode(p) == S.keyed[c] for c, p in dd)
                if m >= 3 and m >= 0.8 * len(dd):
                    findings.append(dict(path=where, type="decodable_data",
                                         detail=f"per-ID 256-cell array at field '{mask(field)}' decodes to the key",
                                         n_ids=len(dd), n_match=m))
        # sealed attributes (any ID with attributes, including the key-free control)
        attr_names = set()
        for cid, _ in pairs:
            attr_names |= set(S.info[cid]["attrs"])
        for a in attr_names:
            ap = [(cid, norm(x), S.info[cid]["attrs"].get(a)) for cid, x in pairs if a in S.info[cid]["attrs"]]
            ap = [(c, x, y) for c, x, y in ap if x is not None]
            if not ap:
                continue
            m = sum(x == y for _, x, y in ap)
            is_hash = any(isinstance(y, str) and HEX64.fullmatch(y) for _, _, y in ap) or \
                any(isinstance(y, tuple) and y and isinstance(y[0], str) and HEX64.fullmatch(y[0]) for _, _, y in ap)
            distinct_attr = len({repr(y) for _, _, y in ap}) >= 2
            if (is_hash and m >= 1) or (distinct_attr and m >= 3 and m >= 0.8 * len(ap)):
                findings.append(dict(path=where, type="sealed_attribute",
                                     detail=f"field '{mask(field)}' = sealed per-ID '{a}'", n_ids=len(ap), n_match=m))


def check_sequence_keys(seq, S, where, what, findings):
    """seq: list of key-like ints (distinct, >= 8, not monotone) -> compare with the key sequences in ID order."""
    if len(seq) < 8 or len(set(seq)) != len(seq) or not set(seq) <= set(range(1, R)):
        return
    if seq == sorted(seq) or seq == sorted(seq, reverse=True):
        return
    for ref_name, ref in S.ref_orders.items():
        restricted = [k for k in ref if k in set(seq)]
        if restricted == seq:
            findings.append(dict(path=where, type="key_order_follows_id_order",
                                 detail=f"{what}: key order = keys of IDs in {ref_name}", n_ids=len(seq), n_match=len(seq)))
            return


def check_sequence_ids(seq, S, where, what, findings):
    seq = [c for c in seq if c in S.targets]
    dedup = list(dict.fromkeys(seq))
    if len(dedup) < 8:
        return
    if dedup == sorted(dedup) or dedup == sorted(dedup, reverse=True):
        return
    ref = [c for c in S.ids_by_key if c in set(dedup)]
    if dedup == ref or dedup == ref[::-1]:
        findings.append(dict(path=where, type="ids_in_key_order", detail=what, n_ids=len(dedup), n_match=len(dedup)))


def key_like(s):
    v = norm(s)
    return v if isinstance(v, int) and 1 <= v <= 10 else None


# ============================================================================================ JSON scan
def scan_json(obj, S, where, findings, file_records):
    def walk(node, path):
        if isinstance(node, dict):
            keys = list(node.keys())
            # (1) ID-keyed objects, grouped by key template
            groups = {}
            for k in keys:
                ids = S.ids_in(str(k))
                if len(ids) == 1:
                    tmpl = str(k).replace(ids[0], "<ID>")
                    groups.setdefault(tmpl, {})[ids[0]] = node[k]
            for tmpl, recs in groups.items():
                if len(recs) >= 2:
                    test_records(recs, S, where, findings)
                    check_sequence_ids(list(recs), S, where, f"ID-keyed object key order at {mask('/'.join(map(str, path)))}",
                                       findings)
            # (2) reverse maps {key: ID}
            kl = [(key_like(k), node[k]) for k in keys]
            rev = [(k, v) for k, v in kl if k is not None and isinstance(v, str) and len(S.ids_in(v)) == 1]
            if len(rev) >= 2:
                m = sum(S.keyed.get(S.ids_in(v)[0]) == k for k, v in rev)
                if m >= 2 and m >= 0.9 * len(rev):
                    findings.append(dict(path=where, type="json_reverse_pair",
                                         detail=f"object keyed by key values maps to IDs at {mask('/'.join(map(str, path)))}",
                                         n_ids=len(rev), n_match=m))
            # (3) key order of objects keyed by key-like values
            ks = [key_like(k) for k in keys]
            if len(ks) >= 8 and all(k is not None for k in ks):
                check_sequence_keys(ks, S, where, f"object key order at {mask('/'.join(map(str, path)))}", findings)
            # (4) a record with an ID-valued field
            idf = [(f, v) for f, v in node.items() if isinstance(v, str) and len(S.ids_in(v)) == 1 and
                   S.ids_in(v)[0] == v.strip()]
            if len(idf) == 1:
                f, v = idf[0]
                file_records.setdefault((os.path.dirname(where), f, "record"), {}).setdefault(
                    v.strip(), {k: x for k, x in node.items() if k != f})
            for k in keys:
                walk(node[k], path + (k,))
        elif isinstance(node, list):
            ints = [key_like(x) if not isinstance(x, bool) else None for x in node]
            if len(node) >= 8 and all(isinstance(x, int) and not isinstance(x, bool) for x in node):
                check_sequence_keys([int(x) for x in node], S, where, f"list at {mask('/'.join(map(str, path)))}",
                                    findings)
            if len(node) >= 8 and all(isinstance(x, str) for x in node):
                ids = [S.ids_in(x)[0] for x in node if len(S.ids_in(x)) == 1]
                check_sequence_ids(ids, S, where, f"ID list at {mask('/'.join(map(str, path)))}", findings)
            # records inside lists are collected per list (same file)
            recs = {}
            for x in node:
                if isinstance(x, dict):
                    idf = [(f, v) for f, v in x.items() if isinstance(v, str) and len(S.ids_in(v)) == 1 and
                           S.ids_in(v)[0] == v.strip()]
                    if len(idf) == 1:
                        recs.setdefault(idf[0][1].strip(), {k: y for k, y in x.items() if k != idf[0][0]})
            if len(recs) >= 2:
                test_records(recs, S, where, findings)
            _ = ints
            for i, x in enumerate(node):
                walk(x, path + (i,))
    walk(obj, ())


# ============================================================================================ text scan
def scan_text(text, S, where, findings):
    if not S.id_re:
        return
    lines = text.split("\n")
    occ = list(S.id_re.finditer(text))
    groups = {}
    attr_groups = {}
    pts = {}
    for mo in occ:
        cid = mo.group(1)
        s, e = mo.span()
        # ---------- after the ID
        nl = text.find("\n", e)
        tail = text[e: min(e + 40, nl if nl >= 0 else len(text))]
        nxt = S.id_re.search(tail)
        lim = nxt.start() if nxt else len(tail)
        t = INT_TOKEN.search(tail[:lim])
        if t and t.start() <= 24:
            gap = tail[:t.start()]
            groups.setdefault(("after", mask(gap)), []).append((cid, int(t.group(1)), gap))
        lo = LOOSE_AFTER.match(tail[:lim])
        if lo and not (t and t.start() == lo.start(1)):
            gap = tail[:lo.start(1)]
            groups.setdefault(("after", mask(gap)), []).append((cid, int(lo.group(1)), gap + " key"))
        p = POINT_TOKEN.search(tail[:lim])
        if p:
            pts.setdefault(("point_after", mask(tail[:p.start()])), []).append((cid, (int(p.group(1)), int(p.group(2)))))
        kg = KG_TOKEN.search(tail[:lim])
        if kg:
            pts.setdefault(("kG_after", mask(tail[:kg.start()])), []).append((cid, int(kg.group(1))))
        # skip over chained IDs for attributes: "ID1·ID2 509"
        j = e
        while True:
            m2 = re.match(r"[\s·,/&+]*(and\s+)?", text[j:])
            k2 = j + m2.end()
            m3 = S.id_re.match(text, k2)
            if m3 and m3.start() == k2:
                j = m3.end()
                continue
            break
        t2 = INT_TOKEN.match(text, j + len(re.match(r"[\s:=(|·,]*", text[j:]).group(0)))
        if t2:
            attr_groups.setdefault(mask(S.id_re.sub("<ID>", text[e:t2.start()])), []).append((cid, int(t2.group(1))))
        # ---------- before the ID
        ls = text.rfind("\n", 0, s) + 1
        head = text[max(ls, s - 40): s]
        prv = list(S.id_re.finditer(head))
        if prv:
            head = head[prv[-1].end():]
        toks = list(INT_TOKEN.finditer(head))
        if toks and len(head) - toks[-1].end() <= 24:
            gap = head[toks[-1].end():]
            pre = head[max(0, toks[-1].start() - 8):toks[-1].start()]
            groups.setdefault(("before", mask(pre + "<n>" + gap)), []).append((cid, int(toks[-1].group(1)), pre + gap))
    for (direction, sig), lst in groups.items():
        keyed = [(c, n, g) for c, n, g in lst if c in S.keyed]
        strong = bool(STRONG_SEP.search(lst[0][2]))
        if len({c for c, _, _ in keyed}) < 2 and not (strong and keyed):
            continue
        for mname, f in KEYMAPS.items():
            if mname.startswith("point"):
                continue
            hits = [(c, n == f(S.keyed[c])) for c, n, _ in keyed]
            m_occ = sum(h for _, h in hits)
            ids_hit = {c for c, h in hits if h}
            ids_all = {c for c, _ in hits}
            frac = m_occ / len(hits)
            if (strong and mname == "key" and len(ids_hit) >= 2 and frac >= 0.9) or \
                    (len(ids_hit) >= 3 and frac >= 0.9 and binom_tail(len(ids_hit), len(ids_all)) <= 1e-3):
                findings.append(dict(path=where, type="text_pair",
                                     detail=f"'{('ID' + sig) if direction == 'after' else (sig + 'ID')}' -> {mname}",
                                     n_ids=len(ids_all), n_match=len(ids_hit)))
            elif strong and mname == "key" and len(ids_all) == 1 and len(ids_hit) == 1 and frac == 1.0:
                findings.append(dict(path=where, type="text_pair_single_review",
                                     detail=f"single '{('ID' + sig) if direction == 'after' else (sig + 'ID')}' = key "
                                            f"(one ID; 1-in-10 chance of coincidence; review by hand)",
                                     n_ids=1, n_match=1))
    for sig, lst in attr_groups.items():
        for a in {a for c, _ in lst for a in S.info[c]["attrs"]}:
            ap = [(c, n, S.info[c]["attrs"].get(a)) for c, n in lst if a in S.info[c]["attrs"]]
            ap = [(c, n, y) for c, n, y in ap if isinstance(y, int)]
            if len({y for _, _, y in ap}) < 2:
                continue
            ids_hit = {c for c, n, y in ap if n == y}
            frac = sum(n == y for _, n, y in ap) / max(1, len(ap))
            if len(ids_hit) >= 3 and frac >= 0.8:
                findings.append(dict(path=where, type="sealed_attribute",
                                     detail=f"text 'ID{sig}<number>' = sealed per-ID '{a}'", n_ids=len({c for c, _, _ in ap}),
                                     n_match=len(ids_hit)))
    for (kind, sig), lst in pts.items():
        keyed = [(c, v) for c, v in lst if c in S.keyed]
        f = KEYMAPS["point_[d]G"] if kind == "point_after" else KEYMAPS["key"]
        ids_hit = {c for c, v in keyed if v == f(S.keyed[c])}
        frac = sum(v == f(S.keyed[c]) for c, v in keyed) / max(1, len(keyed))
        if len(ids_hit) >= 2 and frac >= 0.9:
            findings.append(dict(path=where, type="text_point", detail=f"'ID{sig}' followed by {kind}",
                                 n_ids=len({c for c, _ in keyed}), n_match=len(ids_hit)))
    # hashes of sealed attributes near their ID
    for h in set(HEX64.findall(text)):
        if h in S.hashes:
            cid, a = S.hashes[h]
            for mo in re.finditer(h, text):
                ctx = text[max(0, mo.start() - 300): mo.end() + 300]
                if cid in S.ids_in(ctx):
                    findings.append(dict(path=where, type="sealed_attribute",
                                         detail=f"sealed per-ID '{a}' hash written near its ID", n_ids=1, n_match=1))
                    break
    # markdown tables
    scan_tables(lines, S, where, findings)
    # sequences on one line and first-appearance order
    for ln in lines:
        nums = [int(x) for x in INT_TOKEN.findall(ln)]
        run = []
        for x in nums:
            if 1 <= x <= 10 and x not in run:
                run.append(x)
            else:
                if len(run) >= 8:
                    check_sequence_keys(run, S, where, "integer run on one text line", findings)
                run = [x] if 1 <= x <= 10 else []
        if len(run) >= 8:
            check_sequence_keys(run, S, where, "integer run on one text line", findings)
        ids = S.ids_in(ln)
        if len(ids) >= 8:
            check_sequence_ids(ids, S, where, "IDs on one text line", findings)
    first = list(dict.fromkeys(m.group(1) for m in occ))
    check_sequence_ids(first, S, where, "first-appearance order of IDs in the file", findings)


def scan_tables(lines, S, where, findings):
    i = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        j = i
        rows = []
        while j < len(lines) and lines[j].lstrip().startswith("|"):
            cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
            rows.append(cells)
            j += 1
        idrows = []
        for cells in rows:
            ids = [x for c in cells for x in S.ids_in(c)]
            if len(ids) == 1:
                idrows.append((ids[0], cells))
        if len(idrows) >= 3:
            ncol = max(len(c) for _, c in idrows)
            for col in range(ncol):
                vals = [(cid, norm(cells[col])) for cid, cells in idrows if col < len(cells) and cid in S.keyed]
                vals = [(c, v) for c, v in vals if v is not None]
                if len(vals) < 3 or len({v for _, v in vals}) < 2:
                    continue
                for mname, f in KEYMAPS.items():
                    m = sum(v == f(S.keyed[c]) for c, v in vals)
                    if m >= 3 and m >= 0.8 * len(vals) and binom_tail(m, len(vals)) <= 1e-3:
                        findings.append(dict(path=where, type="table_column",
                                             detail=f"table at line {i + 1}, column {col} = {mname}", n_ids=len(vals),
                                             n_match=m))
                for a in {a for c, _ in vals for a in S.info[c]["attrs"]}:
                    ap = [(v, S.info[c]["attrs"].get(a)) for c, v in vals if a in S.info[c]["attrs"]]
                    if len({repr(y) for _, y in ap}) >= 2:
                        m = sum(v == y for v, y in ap)
                        if m >= 3 and m >= 0.8 * len(ap):
                            findings.append(dict(path=where, type="table_column",
                                                 detail=f"table at line {i + 1}, column {col} = sealed per-ID '{a}'",
                                                 n_ids=len(ap), n_match=m))
        i = j


# ============================================================================================ npz scan
def scan_npz(path, S, where, findings):
    try:
        z = np.load(path, allow_pickle=False)
    except Exception as exc:  # noqa: BLE001
        findings.append(dict(path=where, type="unreadable", detail=type(exc).__name__, n_ids=0, n_match=0))
        return
    groups = {}
    for name in z.files:
        ids = S.ids_in(name)
        if len(ids) == 1:
            groups.setdefault(name.replace(ids[0], "<ID>"), {})[ids[0]] = name
    for tmpl, recs in groups.items():
        dd = []
        for cid, name in recs.items():
            if cid not in S.keyed:
                continue
            p = as_distribution(z[name])
            if p is not None:
                dd.append((cid, p))
        if len(dd) >= 3:
            m = sum(decode(p) == S.keyed[c] for c, p in dd)
            if m >= 3 and m >= 0.8 * len(dd):
                findings.append(dict(path=where, type="decodable_data",
                                     detail=f"npz arrays named '{mask(tmpl)}' decode to the key", n_ids=len(dd), n_match=m))
        elif len(recs) >= 2:
            findings.append(dict(path=where, type="per_id_arrays_unclassified",
                                 detail=f"npz arrays named '{mask(tmpl)}' (not 256-cell distributions)",
                                 n_ids=len(recs), n_match=0))


# ============================================================================================ driver
def iter_files(paths, include_sealed=False):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in sorted(dirs) if d not in SKIP_DIRS and
                       (include_sealed or d not in ("referee_sealed", "referee_sim"))]
            for f in sorted(files):
                yield os.path.join(root, f)


def scan(sealed_paths, paths, include_sealed=False, rel_to=None):
    S = Sealed(sealed_paths)
    findings = []
    file_records = {}
    n_files = 0
    skipped = []
    names = []
    for fp in iter_files(paths, include_sealed):
        parts = set(os.path.normpath(fp).split(os.sep))
        where = os.path.relpath(fp, rel_to) if rel_to else fp
        if not include_sealed and parts & {"referee_sealed", "referee_sim"}:
            skipped.append(where)
            continue
        ext = os.path.splitext(fp)[1].lower()
        if ext in SKIP_EXT:
            continue
        try:
            size = os.path.getsize(fp)
        except OSError:
            continue
        if size > MAX_BYTES:
            skipped.append(where)
            continue
        n_files += 1
        names.append(where)
        if ext == ".npz":
            scan_npz(fp, S, where, findings)
            continue
        with open(fp, "rb") as fh:
            raw = fh.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scan_text(text, S, where, findings)
        if ext == ".json" or text.lstrip()[:1] in ("{", "["):
            try:
                obj = json.loads(text)
            except ValueError:
                obj = None
            if obj is not None:
                scan_json(obj, S, where, findings, file_records)
                # a file named by exactly one ID: its whole content is a record of that ID
                ids = S.ids_in(os.path.basename(fp))
                if len(ids) == 1 and isinstance(obj, (dict, list)):
                    tmpl = os.path.basename(fp).replace(ids[0], "<ID>")
                    file_records.setdefault((os.path.dirname(where), tmpl, "filename"), {}).setdefault(ids[0], obj)
    scan_text("\n".join(names), S, "<file and directory names of the scanned set>", findings)
    for (d, f, kind), recs in file_records.items():
        if len(recs) >= 2:
            test_records(recs, S, os.path.join(d, f"<files: {mask(f)}>") if kind == "filename" else
                         os.path.join(d, f"<records with ID field '{f}'>"), findings, kind="json")
    # de-duplicate
    seen, out = set(), []
    for x in findings:
        k = (x["path"], x["type"], x["detail"])
        if k not in seen:
            seen.add(k)
            out.append(x)
    by_type = {}
    for x in out:
        by_type[x["type"]] = by_type.get(x["type"], 0) + 1
    return dict(n_files_scanned=n_files, n_findings=len(out), by_type=by_type,
                files_flagged=sorted({x["path"] for x in out}), findings=out, skipped_sealed_or_large=len(skipped),
                n_ids_in_sealed=len(S.info), n_keyed=len(S.keyed))


def main(argv=None):
    ap = argparse.ArgumentParser(description="ID->key leak scanner (prints paths and leak types only)")
    ap.add_argument("--sealed", action="append", required=True)
    ap.add_argument("--include-sealed", action="store_true")
    ap.add_argument("--rel-to", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    res = scan(a.sealed, a.paths, a.include_sealed, a.rel_to)
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "findings"}, indent=1))
    for x in res["findings"]:
        print(f"{x['type']:28s} {x['path']}  ({x['detail']}; ids {x['n_ids']}, match {x['n_match']})")
    return 1 if res["n_findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
