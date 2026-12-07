"""h2leak.py -- V-eval4 / H2: OWN leak detector (file ID <-> key) for public / analyst files.  No producer code.

The detector receives a Truth object (IDs, roles, keys and key-dependent circuit properties) that the caller builds IN
MEMORY (real truth: h2truth.py from the operator-side QASM; controls: fake IDs and fake keys).  Findings never contain a
key value or a per-ID property; they carry the file, the check type, counts and p-values only.

Checks (all files that decode as text; npz: member names only):
  J1 explicit pair     ID-keyed JSON dict / object with an "id" field: an integer leaf equal to f(key) for >= 3 IDs
                       (all IDs carrying that leaf), or one ID with a key-named leaf equal to f(key) (REVIEW)
  J2 parallel lists    a JSON list of >= 3 IDs with a sibling list of the same length whose entries equal f(key)
  J3 reverse           a JSON dict keyed by key values 1..10 whose values hold IDs with key == f(dict key)
  J4 per-ID law        a 256-vector under an ID whose maximum-likelihood key (own ideal laws) is the true key, >= 3 IDs
  J5 per-ID circuit    an integer leaf under an ID equal to the ID's CZ count (>= 3 IDs, not all CZ equal) -> LEAK;
                       a string leaf equal to the ID's circuit-file sha256 -> CIRCUIT_LINK
  J6 points            [x, y] under an ID equal to [f(key)]G
  O1 insertion order   order of >= 4 keyed IDs in a JSON list, the key order of a JSON dict, and the first-appearance
                       order in the text: sorted / registered / role-block orders are clean; an order that sorts the
                       keys (any f, ascending or descending) -> LEAK; Kendall |tau| >= 0.8 with n >= 6 -> REVIEW
  T1 text pairs        integer tokens 1..10 on lines that carry exactly one ID: #IDs whose lines carry f(key);
                       Poisson-binomial p <= 1e-3 and >= 3 IDs -> LEAK; key-phrase line "key/d/k/=/:/->" with f(key) for
                       one ID -> REVIEW (>= 2 IDs -> LEAK)
  T2 markdown tables   a table with an ID column: another column equal to f(key) on >= 3 rows (all int rows) -> LEAK
  S1 sequences         every numeric list of length 10, 12 or 13 (JSON lists, bracketed text lists, table columns):
                       equal to f(key) or CZ in a canonical ID order -> LEAK; collected for the cross-file
                       permutation test (a list in ID order that equals another file's key-ordered list) by the caller
  N1 npz               member names that contain IDs (REVIEW outside operator files)
"""
from __future__ import annotations

import collections
import io
import json
import math
import re
import zipfile

import numpy as np

R = 11


def finv(k):
    return pow(int(k), -1, R)


FUNCS = {"d": lambda k: k, "-d": lambda k: (R - k) % R, "d^-1": lambda k: finv(k), "-d^-1": lambda k: (R - finv(k)) % R}
KEYWORD = re.compile(r"(?i)(\bkey\b|\bkeys\b|\bd\s*[=:]|\bk\s*[=:]|d_hat|cert_key|true_key|\bkat_key|키|->|=>|→)")
INT_TOK = re.compile(r"(?<![\w.])(-?\d+)(?![\w.])")
NUM_TOK = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.])")
BRACKET = re.compile(r"[\[\(]([^\[\]\(\)]{0,600})[\]\)]")
HEX64 = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
POINT = re.compile(r"\(\s*(\d)\s*,\s*(\d)\s*\)")


class Truth:
    """ids -> role, key (None for kf), cz, file sha; orders; key laws; curve points."""

    def __init__(self, roles, keys, cz, file_sha, key_laws, points, registered_order):
        self.roles = dict(roles)
        self.keys = dict(keys)
        self.cz = dict(cz)
        self.file_sha = {i: (set(v) if isinstance(v, (set, list, tuple)) else {v}) for i, v in dict(file_sha).items()}
        self.key_laws = key_laws               # {d: (256,)}
        self.points = points                   # {d: (x, y)}
        self.ids = sorted(self.roles)
        self.keyed = sorted(i for i in self.ids if self.keys.get(i))
        self.targets = sorted(i for i in self.ids if self.roles[i] == "target")
        self.kats = sorted(i for i in self.ids if self.roles[i] == "kat")
        self.registered_order = list(registered_order)
        self.id_re = re.compile("|".join(re.escape(i) for i in sorted(self.ids, key=len, reverse=True)))
        # canonical ID orders (lists of IDs); None entries are allowed in value sequences
        self.orders = {"targets_sorted": self.targets, "keyed_sorted": self.keyed, "all_sorted": self.ids,
                       "registered": [i for i in self.registered_order if i in self.roles],
                       "registered_keyed": [i for i in self.registered_order if i in self.keyed]}
        self.clean_orders = set()
        for nm, o in self.orders.items():
            self.clean_orders.add(tuple(o))
        self.clean_orders.add(tuple(self.targets + self.kats))
        self.clean_orders.add(tuple(self.kats + self.targets))

    def fk(self, i, f):
        k = self.keys.get(i)
        return None if not k else FUNCS[f](k)


# ------------------------------------------------------------------ helpers
def poisson_binomial_tail(qs, m):
    """P(sum Bernoulli(q_i) >= m)."""
    dist = np.zeros(len(qs) + 1)
    dist[0] = 1.0
    for q in qs:
        dist[1:] = dist[1:] * (1 - q) + dist[:-1] * q
        dist[0] *= (1 - q)
    return float(dist[m:].sum())


def kendall(seq):
    n = len(seq)
    s = 0
    for i in range(n):
        for j in range(i + 1, n):
            s += (seq[j] > seq[i]) - (seq[j] < seq[i])
    return s / (n * (n - 1) / 2) if n > 1 else 0.0


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def norm_val(x):
    if x is None:
        return "N"
    if isinstance(x, bool):
        return "B" + str(int(x))
    if is_int(x):
        return int(x)
    if isinstance(x, float):
        if math.isnan(x) or math.isinf(x):
            return "F"
        if x == int(x) and abs(x) < 1e15:
            return int(x)
        return float(f"{x:.6g}")
    return None


def leaves(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, f"{path}/{k}")
    elif isinstance(o, list):
        if o and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in o):
            yield path, o
        else:
            for i, v in enumerate(o):
                yield from leaves(v, f"{path}[]")
    else:
        yield path, o


# ------------------------------------------------------------------ order classification
def _order_check(truth, ids_seq):
    """ids_seq: sequence of IDs (registered IDs only, first occurrences).  Returns (status, detail)."""
    seq = [i for i in dict.fromkeys(ids_seq) if i in truth.roles]
    keyed = [i for i in seq if truth.keys.get(i)]
    if len(keyed) < 4:
        return "short", None
    tseq = tuple(seq)
    for o in truth.clean_orders:
        oo = [i for i in o if i in seq]
        if list(tseq) == oo:
            return "clean", "canonical"
    if list(seq) == sorted(seq) or list(seq) == sorted(seq, reverse=True):
        return "clean", "sorted"
    # role blocks each sorted?
    blocks = []
    for i in seq:
        r = truth.roles[i]
        if not blocks or blocks[-1][0] != r:
            blocks.append([r, []])
        blocks[-1][1].append(i)
    if len({b[0] for b in blocks}) == len(blocks) and all(b[1] == sorted(b[1]) for b in blocks):
        return "clean", "role-blocks-sorted"
    czs = [truth.cz.get(i) for i in keyed if truth.cz.get(i) is not None]
    if len(czs) >= 7 and len(set(czs)) >= 3 and (czs == sorted(czs) or czs == sorted(czs, reverse=True)):
        return "LEAK", f"IDs ordered by their (key-dependent) CZ count, n={len(czs)}"
    worst = ("other", None)
    tg = [i for i in keyed if truth.roles[i] == "target"]
    for f in FUNCS:
        # targets only (distinct keys 1..10): exact key sort; chance level 8/n! over the 4 f and 2 directions
        ks = [truth.fk(i, f) for i in tg]
        if len(ks) >= 5 and (ks == sorted(ks) or ks == sorted(ks, reverse=True)):
            sev = "LEAK" if len(ks) >= 7 else "REVIEW"
            return sev, f"target IDs key-sorted under {f}, n={len(ks)} (chance <= {8 / math.factorial(len(ks)):.1e})"
        # all keyed IDs (KAT keys tie with target keys): non-decreasing / non-increasing
        ka = [truth.fk(i, f) for i in keyed]
        if len(ka) >= 7 and (ka == sorted(ka) or ka == sorted(ka, reverse=True)):
            return "LEAK", f"keyed IDs key-sorted (ties allowed) under {f}, n={len(ka)}"
        if len(ks) >= 6:
            tau = kendall(ks)
            if abs(tau) >= 0.8:
                worst = ("REVIEW", f"|tau|={abs(tau):.2f} under {f}, n={len(ks)}")
    return worst


ORDER_STATS = collections.Counter()
ORDER_EVENTS = []
CURRENT = [None]


def order_check(truth, ids_seq):
    st, det = _order_check(truth, ids_seq)
    ORDER_STATS[st if st != "clean" else f"clean:{det}"] += 1
    if st != "short":
        ORDER_EVENTS.append(dict(where=CURRENT[0], status=st, detail=det,
                                 n_keyed=len([i for i in dict.fromkeys(ids_seq) if truth.keys.get(i)])))
    return st, det


# ------------------------------------------------------------------ JSON checks
def json_checks(truth, obj, findings, seqs, fname):
    def add(kind, sev, detail):
        findings.append(dict(file=fname, check=kind, severity=sev, detail=detail))

    def per_id_objects(o):
        """yield dict {id: value} groups: ID-keyed dicts and lists of objects with an id-like field."""
        if isinstance(o, dict):
            idk = [k for k in o if k in truth.roles]
            if idk:
                yield "dict", {k: o[k] for k in idk}, list(o.keys())
            tmpl = {}
            for k in o:
                if isinstance(k, str) and k not in truth.roles:
                    hits = set(truth.id_re.findall(k))
                    if len(hits) == 1:
                        i = next(iter(hits))
                        tmpl.setdefault(k.replace(i, "{ID}"), {})[i] = o[k]
            for t, grp in tmpl.items():
                yield "dict", grp, list(grp.keys())
            for v in o.values():
                yield from per_id_objects(v)
        elif isinstance(o, list):
            group = {}
            fgroups = {}
            for v in o:
                if isinstance(v, dict):
                    for fld in ("id", "cid", "circuit", "circuit_id", "file_id", "ID"):
                        if isinstance(v.get(fld), str) and v[fld] in truth.roles:
                            group[v[fld]] = v
                            break
                    else:
                        for fld, x in v.items():
                            if isinstance(x, str):
                                hits = set(truth.id_re.findall(x))
                                if len(hits) == 1:
                                    fgroups.setdefault(fld, {})[next(iter(hits))] = v
            if group:
                yield "list", group, None
            for fld, grp in fgroups.items():
                yield "list", grp, list(grp.keys())
            ids_in_list = [v for v in o if isinstance(v, str) and v in truth.roles]
            if ids_in_list:
                yield "idlist", ids_in_list, None
            for v in o:
                yield from per_id_objects(v)

    def parallel(o):
        if isinstance(o, dict):
            lists = {k: v for k, v in o.items() if isinstance(v, list)}
            for k, v in lists.items():
                ids = [x for x in v if isinstance(x, str) and x in truth.roles]
                if len(ids) >= 3 and len(ids) == len(v):
                    for k2, v2 in lists.items():
                        if k2 == k or len(v2) != len(v):
                            continue
                        for f in FUNCS:
                            m = sum(1 for i, x in zip(v, v2) if is_int(x) and truth.fk(i, f) is not None and x == truth.fk(i, f))
                            n = sum(1 for i, x in zip(v, v2) if is_int(x) and truth.keys.get(i))
                            if m >= 3 and m == n:
                                add("J2_parallel_list", "LEAK", f"sibling list equals f(key) under {f} for {m} IDs")
                        cm = sum(1 for i, x in zip(v, v2) if is_int(x) and x == truth.cz.get(i))
                        if cm >= 3 and cm == len(v) and len({truth.cz[i] for i in v}) > 1:
                            add("J2_parallel_cz", "LEAK", f"sibling list equals per-ID CZ for {cm} IDs")
            for v in o.values():
                parallel(v)
        elif isinstance(o, list):
            for v in o:
                parallel(v)

    def reverse(o):
        if isinstance(o, dict):
            ks = [k for k in o if (isinstance(k, str) and k.strip().lstrip("dk=").isdigit())]
            if len(ks) >= 3:
                for f in FUNCS:
                    m = n = 0
                    for k in ks:
                        kv = int(k.strip().lstrip("dk="))
                        txt = json.dumps(o[k])
                        ids = [i for i in truth.id_re.findall(txt)]
                        for i in set(ids):
                            if truth.keys.get(i):
                                n += 1
                                m += int(truth.fk(i, f) == kv)
                    if m >= 3 and m == n:
                        add("J3_reverse", "LEAK", f"key-indexed dict holds IDs with matching key under {f} ({m})")
            for v in o.values():
                reverse(v)
        elif isinstance(o, list):
            for v in o:
                reverse(v)

    for kind, grp, order in per_id_objects(obj):
        if kind == "idlist":
            st, det = order_check(truth, grp)
            if st in ("LEAK", "REVIEW"):
                add("O1_json_list_order", st, det)
            continue
        if order is not None:
            st, det = order_check(truth, order)
            if st in ("LEAK", "REVIEW"):
                add("O1_json_dict_key_order", st, det)
        # J1 / J4 / J5 / J6 on leaves under each ID
        leafmap = {}
        for i, v in grp.items():
            for p, val in leaves(v):
                leafmap.setdefault(p, {})[i] = val
        for p, d in leafmap.items():
            ints = {i: x for i, x in d.items() if is_int(x) and truth.keys.get(i)}
            name = p.rsplit("/", 1)[-1].lower()
            for f in FUNCS:
                m = sum(1 for i, x in ints.items() if x == truth.fk(i, f))
                if len(ints) >= 3 and m == len(ints):
                    add("J1_explicit_pair", "LEAK", f"leaf '{name}' equals f(key) under {f} for {m} IDs")
                elif m >= 1 and re.search(r"key|^d$|^k$|d_hat|cert", name) and m == len(ints):
                    add("J1_explicit_pair", "REVIEW" if m < 2 else "LEAK", f"key-named leaf '{name}' equals f(key) ({m})")
            czm = sum(1 for i, x in d.items() if is_int(x) and x == truth.cz.get(i))
            czn = sum(1 for i, x in d.items() if is_int(x))
            if czm >= 3 and czm == czn and len({truth.cz[i] for i in d if i in truth.cz}) > 1:
                add("J5_per_id_cz", "LEAK", f"leaf '{name}' equals per-ID CZ for {czm} IDs")
            shm = sum(1 for i, x in d.items() if isinstance(x, str) and x in truth.file_sha.get(i, ()))
            if shm:
                add("J5_circuit_sha", "CIRCUIT_LINK", f"leaf '{name}' equals the circuit-file sha256 for {shm} IDs")
            arr = {i: x for i, x in d.items() if isinstance(x, list) and len(x) == 256 and truth.keys.get(i)}
            if len(arr) >= 3:
                hits = 0
                for i, x in arr.items():
                    a = np.asarray(x, float)
                    if a.sum() <= 0:
                        continue
                    a = a / a.sum()
                    ml = min(truth.key_laws, key=lambda k: 0.5 * np.abs(a - truth.key_laws[k]).sum())
                    hits += int(ml == truth.keys[i])
                if hits >= 3:
                    add("J4_per_id_law", "LEAK", f"256-vectors under '{name}' give the true key for {hits}/{len(arr)} IDs")
            pts = {i: x for i, x in d.items() if isinstance(x, list) and len(x) == 2 and all(is_int(y) for y in x)
                   and truth.keys.get(i)}
            for f in FUNCS:
                m = sum(1 for i, x in pts.items() if tuple(x) == truth.points.get(truth.fk(i, f)))
                if m >= 2 and m == len(pts):
                    add("J6_points", "LEAK", f"[x,y] under '{name}' equals [f(key)]G under {f} for {m} IDs")
    parallel(obj)
    reverse(obj)
    # numeric sequences of length 10 / 12 / 13 for S1 and the cross-file permutation test
    for p, val in leaves(obj):
        if isinstance(val, list) and len(val) in (10, 12, 13):
            seqs.append((fname, "json:" + p, [norm_val(x) for x in val]))


# ------------------------------------------------------------------ text checks
def text_checks(truth, text, findings, seqs, fname):
    def add(kind, sev, detail):
        findings.append(dict(file=fname, check=kind, severity=sev, detail=detail))

    lines = text.splitlines()
    first = truth.id_re.findall(text)
    st, det = order_check(truth, first)
    if st in ("LEAK", "REVIEW"):
        add("O1_text_first_appearance", st, det)
    # T1 line pairs
    toks = {}
    phrase = {}
    for ln in lines:
        ids = set(truth.id_re.findall(ln))
        if len(ids) != 1:
            continue
        i = next(iter(ids))
        if not truth.keys.get(i):
            continue
        ln_wo = truth.id_re.sub(" ", ln)
        nums = {int(t) for t in INT_TOK.findall(ln_wo) if 1 <= int(t) <= 10}
        toks.setdefault(i, set()).update(nums)
        if KEYWORD.search(ln_wo):
            phrase.setdefault(i, set()).update(nums)
    if len(toks) >= 3:
        for f in FUNCS:
            hits = [i for i, s in toks.items() if truth.fk(i, f) in s]
            qs = [len(s) / 10.0 for s in toks.values()]
            if len(hits) >= 3:
                p = poisson_binomial_tail(qs, len(hits))
                if p <= 1e-3:
                    add("T1_line_pairs", "LEAK", f"{len(hits)}/{len(toks)} ID lines carry f(key) under {f}, p={p:.2e}")
    for f in FUNCS:
        ph = [i for i, s in phrase.items() if truth.fk(i, f) in s and len(s) == 1]
        if len(ph) >= 2:
            add("T1_key_phrase", "LEAK", f"{len(ph)} key-phrase lines with a single number = f(key) under {f}")
        elif len(ph) == 1:
            add("T1_key_phrase", "REVIEW", f"1 key-phrase line with a single number = f(key) under {f}")
    # per-ID circuit / ops file sha256 anywhere in the text (with or without the ID on the line)
    hexes = set(HEX64.findall(text))
    if hexes:
        allsha = {}
        for i, ss in truth.file_sha.items():
            for h in ss:
                allsha[h] = i
        found = [allsha[h] for h in hexes if h in allsha]
        if found:
            add("C1_circuit_file_sha_in_text", "CIRCUIT_LINK",
                f"{len(set(found))} per-ID circuit/ops file sha256 values appear in the file")
    # points next to IDs
    for ln in lines:
        ids = set(truth.id_re.findall(ln))
        if len(ids) == 1:
            i = next(iter(ids))
            if truth.keys.get(i):
                for m in POINT.finditer(ln):
                    pt = (int(m.group(1)), int(m.group(2)))
                    for f in FUNCS:
                        if pt == truth.points.get(truth.fk(i, f)):
                            add("J6_text_point", "REVIEW", f"point (x, y) = [f(key)]G next to an ID under {f}")
    # T2 markdown tables
    table = []
    for ln in lines + [""]:
        if ln.strip().startswith("|"):
            table.append([c.strip() for c in ln.strip().strip("|").split("|")])
            continue
        if len(table) >= 3:
            rows = [r for r in table if not all(set(c) <= set("-: ") for c in r)]
            ncol = max(len(r) for r in rows)
            cols = [[r[j] if j < len(r) else "" for r in rows] for j in range(ncol)]
            idcol = None
            for j, col in enumerate(cols):
                ids = [truth.id_re.search(x) for x in col]
                if sum(1 for x in ids if x) >= 3:
                    idcol = j
            for j, col in enumerate(cols):
                nums = []
                for x in col[1:]:
                    t = NUM_TOK.findall(x)
                    nums.append(norm_val(float(t[0])) if len(t) == 1 and x.strip().replace(",", "") == t[0] else None)
                vals = [v for v in nums if v is not None]
                if len(vals) in (10, 12, 13) and len(vals) == len(nums):
                    seqs.append((fname, f"table-col{j}", vals))
                if idcol is not None and j != idcol:
                    pairs = []
                    for r_i, x in enumerate(col[1:]):
                        mm = truth.id_re.search(cols[idcol][1 + r_i])
                        if mm and truth.keys.get(mm.group(0)) and x.strip().isdigit():
                            pairs.append((mm.group(0), int(x.strip())))
                    for f in FUNCS:
                        m = sum(1 for i, v in pairs if v == truth.fk(i, f))
                        if m >= 3 and m == len(pairs):
                            add("T2_table_column", "LEAK", f"table column equals f(key) under {f} on {m} ID rows")
                    czm = sum(1 for i, v in pairs if v == truth.cz.get(i))
                    if czm >= 3 and czm == len(pairs) and len({truth.cz[i] for i, _ in pairs}) > 1:
                        add("T2_table_cz", "LEAK", f"table column equals per-ID CZ on {czm} rows")
        table = []
    # bracketed numeric lists in text (S1)
    for m in BRACKET.finditer(text):
        body = m.group(1)
        parts = [p.strip() for p in body.split(",")]
        if len(parts) in (10, 12, 13) and all(re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?|None|null", p) for p in parts):
            seqs.append((fname, "text-list", [None if p in ("None", "null") else norm_val(float(p)) for p in parts]))


def seq_direct_checks(truth, seqs, findings):
    """S1: a sequence equal to f(key) (or CZ) listed in a canonical ID order."""
    targets = {}
    for nm, order in truth.orders.items():
        for f in FUNCS:
            targets[(nm, "key", f)] = [truth.fk(i, f) if truth.keys.get(i) else None for i in order]
        targets[(nm, "cz", "-")] = [truth.cz.get(i) for i in order]
    keyorder = {}
    for nm, order in truth.orders.items():
        ko = sorted((i for i in order if truth.keys.get(i)), key=lambda i: truth.keys[i])
        keyorder[nm] = [truth.cz.get(i) for i in ko]
    for fname, where, s in seqs:
        for (nm, kind, f), t in targets.items():
            if len(t) != len(s):
                continue
            tt = [x if x is not None else "N" for x in t]
            ss = [x if x is not None else "N" for x in s]
            s2 = [x for x, y in zip(ss, tt) if y != "N"]
            t2 = [y for y in tt if y != "N"]
            if s2 == t2 and len(set(t2)) > 1:
                if kind == "cz" and s2 == [x for x in keyorder.get(nm, [])]:
                    continue
                findings.append(dict(file=fname, check="S1_sequence_in_id_order", severity="LEAK",
                                     detail=f"{where}: equals {kind} in ID order '{nm}' ({f})"))


def permutation_test(truth, seqs, findings, min_distinct=6):
    """Cross-file: a sequence Y in a canonical ID order whose key-ordered rearrangement equals another sequence X."""
    index = {}
    for n_i, (fname, where, s) in enumerate(seqs):
        key = tuple("N" if x is None else x for x in s)
        index.setdefault((len(s), key), []).append(n_i)
    for n_i, (fname, where, s) in enumerate(seqs):
        if len({x for x in s if x is not None}) < min_distinct:
            continue
        for nm, order in truth.orders.items():
            if len(order) != len(s):
                continue
            pos = {i: j for j, i in enumerate(order)}
            for f in FUNCS:
                keyed = [i for i in order if truth.keys.get(i)]
                ko = sorted(keyed, key=lambda i: truth.fk(i, f))
                if len(ko) != len(s):
                    continue
                re_ = tuple("N" if s[pos[i]] is None else s[pos[i]] for i in ko)
                if re_ == tuple("N" if x is None else x for x in s):
                    continue                       # the rearrangement does not change the list: no information
                for m_i in index.get((len(s), re_), []):
                    if m_i == n_i:
                        continue
                    findings.append(dict(file=fname, check="P1_permutation_match", severity="LEAK",
                                         detail=f"{where} in ID order '{nm}' equals {seqs[m_i][0]}:{seqs[m_i][1]} "
                                                f"in key order ({f})"))


def npz_names(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            return z.namelist()
    except Exception:
        return None


def scan_bytes(truth, fname, raw, findings, seqs):
    """Returns dict(n_ids, kind)."""
    if fname.endswith(".npz"):
        names = npz_names(raw) or []
        hit = [n for n in names if truth.id_re.search(n)]
        if hit:
            findings.append(dict(file=fname, check="N1_npz_names", severity="NPZ_ID_NAMES", detail=f"{len(hit)} members named by ID"))
        return dict(n_ids=len({truth.id_re.search(n).group(0) for n in hit}), kind="npz")
    if b"\x00" in raw[:4096] and not fname.endswith((".json", ".md", ".py", ".txt", ".log")):
        return dict(n_ids=0, kind="binary")
    text = raw.decode("utf-8", errors="replace")
    ids = set(truth.id_re.findall(text))
    if fname.endswith(".json") or fname.endswith(".jsonl"):
        try:
            objs = [json.loads(text)] if fname.endswith(".json") else [json.loads(x) for x in text.splitlines() if x.strip()]
            for o in objs:
                json_checks(truth, o, findings, seqs, fname)
        except Exception:
            pass
    text_checks(truth, text, findings, seqs, fname)
    return dict(n_ids=len(ids), kind="text")
