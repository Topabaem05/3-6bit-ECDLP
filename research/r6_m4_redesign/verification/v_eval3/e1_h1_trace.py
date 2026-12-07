"""e1_h1_trace.py -- V-eval3 H1(a): own provenance-tag trace of w8_hdirect/compile_hdirect.py (the object under test).

The compiler file is not modified: it is imported by path and its hook functions are replaced in the module object.
Tags: 'G' (input G), 'Q' (input Q), 'curve' (enumerated points).  Tags propagate through coordinates (TInt), points,
labels, translation tables (every entry also gets the tags of the stage point), domains and table/domain key strings
(TStr).  Recorded VIOLATIONS: (1) any comparison with a G-tagged operand on one side and a Q-tagged operand on the
other, (2) any arithmetic / EC operation whose inputs carry both G and Q, (3) any library lookup whose keys carry both.
Modes: V (values only), S (library values inherit the lookup-key tags), S+ (also the placement-key strings inherit the
tags of the entries they come from; G-placement-key contacts with Q-keyed block sets are counted separately).
Eight canaries (deliberate violations) must be detected.  Also: compiled ops == delivered QASM (12 files, matched in
memory, aggregate only), open() audit during compile, library structure scan.
"""
import copy
import importlib.util
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3lib as L

LOG = []
MODE = {"m": "V"}
CTX = {}


def tags(x):
    if isinstance(x, (TInt, TStr)):
        return x.tags
    if isinstance(x, tuple):
        s = frozenset()
        for e in x:
            s |= tags(e)
        return s
    if isinstance(x, (list, set, frozenset)):
        s = frozenset()
        for e in x:
            s |= tags(e)
        return s
    return frozenset()


def _gq(ta, tb):
    return ("G" in ta and "Q" in tb) or ("Q" in ta and "G" in tb)


def _mixed(t):
    return "G" in t and "Q" in t


def note(kind, detail):
    LOG.append((kind, detail))


class TInt(int):
    def __new__(cls, v, t=()):
        o = int.__new__(cls, int(v))
        o.tags = frozenset(t)
        return o

    def __repr__(self):
        return int.__repr__(self)

    __str__ = __repr__

    def __hash__(self):
        return int.__hash__(self)

    def _bin(self, other, f, name):
        t = self.tags | tags(other)
        if _mixed(t):
            note("mixed_arith", name)
        return TInt(f(int(self), int(other)), t)

    def __add__(self, o): return self._bin(o, lambda a, b: a + b, "+")
    def __radd__(self, o): return self._bin(o, lambda a, b: b + a, "+")
    def __sub__(self, o): return self._bin(o, lambda a, b: a - b, "-")
    def __rsub__(self, o): return self._bin(o, lambda a, b: b - a, "-")
    def __mul__(self, o): return self._bin(o, lambda a, b: a * b, "*")
    def __rmul__(self, o): return self._bin(o, lambda a, b: b * a, "*")
    def __mod__(self, o): return self._bin(o, lambda a, b: a % b, "%")
    def __rmod__(self, o): return self._bin(o, lambda a, b: b % a, "%")
    def __floordiv__(self, o): return self._bin(o, lambda a, b: a // b, "//")

    def __pow__(self, o, m=None):
        t = self.tags | tags(o) | tags(m)
        if _mixed(t):
            note("mixed_arith", "pow")
        return TInt(pow(int(self), int(o), None if m is None else int(m)), t)

    def __neg__(self):
        return TInt(-int(self), self.tags)

    def _cmp(self, o, f, name):
        if _gq(self.tags, tags(o)) or _mixed(self.tags | tags(o)):
            note("gq_compare", name)
        return f(int(self), int(o) if isinstance(o, int) else o)

    def __eq__(self, o):
        if not isinstance(o, int):
            return NotImplemented
        return self._cmp(o, lambda a, b: a == b, "==")

    def __ne__(self, o):
        if not isinstance(o, int):
            return NotImplemented
        return self._cmp(o, lambda a, b: a != b, "!=")

    def __lt__(self, o): return self._cmp(o, lambda a, b: a < b, "<")
    def __le__(self, o): return self._cmp(o, lambda a, b: a <= b, "<=")
    def __gt__(self, o): return self._cmp(o, lambda a, b: a > b, ">")
    def __ge__(self, o): return self._cmp(o, lambda a, b: a >= b, ">=")


class TStr(str):
    def __new__(cls, v, t=()):
        o = str.__new__(cls, v)
        o.tags = frozenset(t)
        return o

    def __hash__(self):
        return str.__hash__(self)

    def __eq__(self, o):
        if not isinstance(o, str):
            return NotImplemented
        ta, tb = self.tags, tags(o)
        if _gq(ta, tb):
            note("placement_key_contact" if CTX.get("in_placement") else "gq_compare", "str==")
        return str.__eq__(self, o)

    def __ne__(self, o):
        r = self.__eq__(o)
        return r if r is NotImplemented else not r

    def __lt__(self, o):
        if _gq(self.tags, tags(o)):
            note("gq_compare", "str<")
        return str.__lt__(self, o)


def load_compiler():
    p = os.path.join(L.W8, "compile_hdirect.py")
    spec = importlib.util.spec_from_file_location("compile_hdirect_under_test", p)
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    return cm


def instrument(cm, canary=None):
    orig = dict(translation_table=cm.translation_table, reachable_domains=cm.reachable_domains,
                lookup_a=cm.lookup_a, lookup_b=cm.lookup_b, ec_add=cm.ec_add, ec_double=cm.ec_double,
                label_of=cm.label_of, choose_placement=cm.choose_placement)
    CTX.clear()
    CTX["tables"] = []

    def public_point(P, role):
        pt = (TInt(P[0], {role}), TInt(P[1], {role}))
        CTX[role] = pt
        return pt

    def mkpt(x, y):
        if not isinstance(x, TInt):
            x = TInt(x, {"curve"})
        if not isinstance(y, TInt):
            y = TInt(y, {"curve"})
        return (x, y)

    def ec_add(p, a, P, R_):
        if _gq(tags(P), tags(R_)) or _mixed(tags(P) | tags(R_)):
            note("mixed_ec", "ec_add")
        return orig["ec_add"](p, a, P, R_)

    def ec_double(p, a, P):
        if _mixed(tags(P)):
            note("mixed_ec", "ec_double")
        return orig["ec_double"](p, a, P)

    def label_of(labels, P):
        return TInt(labels[P], tags(P) if P is not None else {"curve"})

    def translation_table(p, a, points, labels, C):
        t = orig["translation_table"](p, a, points, labels, C)
        tt = [TInt(int(x), tags(x) | tags(C) | {"curve"}) for x in t]
        CTX["tables"].append(tt)
        return tt

    def table_key(table):
        return TStr(",".join(str(int(t)) for t in table), tags(table))

    def domain_key(dom):
        return TStr(",".join(str(int(x)) for x in dom), tags(dom))

    def _tag_entries(out, t):
        if MODE["m"] == "V":
            return out
        new = {}
        for pk, (dk, e) in out.items():
            e2 = dict(e)
            e2["cz"] = TInt(e["cz"], t)
            e2["cz_depth"] = TInt(e["cz_depth"], t)
            pk2 = TStr(pk, t) if MODE["m"] == "S+" else pk
            new[pk2] = (dk, e2)
        return new

    def lookup_a(lib, table, dom):
        t = tags(table) | tags(dom)
        if _mixed(t):
            note("mixed_lookup", "lookup_a")
        return _tag_entries(orig["lookup_a"](lib, table, dom), t)

    def lookup_b(lib, table):
        t = tags(table)
        if _mixed(t):
            note("mixed_lookup", "lookup_b")
        return _tag_entries(orig["lookup_b"](lib, table), t)

    def reachable_domains(tables_a, origin):
        r = orig["reachable_domains"](tables_a, origin)
        if canary:
            canary(cm, r)
        return r

    def choose_placement(entries, rule="a-only"):
        res = orig["choose_placement"](entries, rule)
        CTX["in_placement"] = True            # from here on: placement-key handling in compile_public
        return res

    cm.public_point = public_point
    cm.mkpt = mkpt
    cm.ec_add = ec_add
    cm.ec_double = ec_double
    cm.label_of = label_of
    cm.translation_table = translation_table
    cm.table_key = table_key
    cm.domain_key = domain_key
    cm.lookup_a = lookup_a
    cm.lookup_b = lookup_b
    cm.reachable_domains = reachable_domains
    cm.choose_placement = choose_placement
    return orig


# ------------------------------------------------------------------ canaries (deliberate violations)
def c1_dlog_search(cm, r):
    Gp, Qp = CTX["G"], CTX["Q"]
    P = Gp
    for _ in range(10):
        if P == Qp:
            break
        P = cm.ec_add(7, 2, P, Gp)


def c2_coord_compare(cm, r):
    _ = CTX["G"][0] == CTX["Q"][0]


def c3_mixed_ec(cm, r):
    Gp, Qp = CTX["G"], CTX["Q"]
    negG = (Gp[0], (-Gp[1]) % 7)
    cm.ec_add(7, 2, Qp, negG)


def c4_table_compare(cm, r):
    _ = CTX["tables"][4] == CTX["tables"][0]


def c5_mixed_lookup(cm, r):
    lib = cm.load_library()
    try:
        cm.lookup_a(lib, CTX["tables"][4], r[0][1])
    except KeyError:
        pass


def c6_b_reach_compare(cm, r):
    rb, _ = cm.__dict__["_orig_reach"](CTX["tables"][4:8], 0)
    _ = rb == r[0]


def c7_label_dlog(cm, r):
    qlab = CTX["tables"][7][0]      # label of [1]Q (= table entry of O + Q)
    for t in CTX["tables"][:4]:
        if t[0] == qlab:
            break


CANARIES = {"c1_dlog_search": c1_dlog_search, "c2_coord_compare": c2_coord_compare, "c3_mixed_ec": c3_mixed_ec,
            "c4_table_compare": c4_table_compare, "c5_mixed_lookup": c5_mixed_lookup,
            "c6_b_reach_compare": c6_b_reach_compare, "c7_label_dlog": c7_label_dlog}


def run_compile(Qpt, mode, canary=None, rule="a-only"):
    cm = load_compiler()
    cm.__dict__["_orig_reach"] = cm.reachable_domains
    MODE["m"] = mode
    LOG.clear()
    instrument(cm, canary)
    res = cm.compile_public(7, 2, 6, (1, 3), Qpt, placement_rule=rule)
    kinds = {}
    for k, _ in LOG:
        kinds[k] = kinds.get(k, 0) + 1
    return res, kinds, cm


def main():
    t0 = time.time()
    out = dict(modes={}, canaries={}, notes=[])
    Qs = {d: L.ec_mul(d, L.G) for d in L.KEYS}          # referee side
    # --- honest compiles
    plain_cm = load_compiler()
    plain = {d: plain_cm.compile_public(7, 2, 6, (1, 3), Qs[d]) for d in L.KEYS}
    for mode in ("V", "S", "S+"):
        for rule in ("a-only", "total"):
            agg = {}
            same = 0
            for d in L.KEYS:
                res, kinds, _ = run_compile(Qs[d], mode, rule=rule)
                same += int([tuple(map(lambda x: x if not isinstance(x, list) else tuple(x), o)) for o in res["ops"]] ==
                            [tuple(map(lambda x: x if not isinstance(x, list) else tuple(x), o)) for o in plain[d]["ops"]])
                for k, v in kinds.items():
                    agg[k] = agg.get(k, 0) + v
            out["modes"][f"{mode}/{rule}"] = dict(counts=agg, instrumented_output_equals_plain=f"{same}/10")
            print(mode, rule, agg, same, flush=True)
    # --- canaries
    for name, fn in CANARIES.items():
        for mode in ("V", "S"):
            det = 0
            for d in L.KEYS:
                _, kinds, _ = run_compile(Qs[d], mode, canary=fn)
                bad = sum(v for k, v in kinds.items() if k != "placement_key_contact")
                det += int(bad > 0)
            out["canaries"][f"{name}/{mode}"] = f"{det}/10"
    # placement-rule canary: 'total' in S mode must be flagged
    det = 0
    for d in L.KEYS:
        _, kinds, _ = run_compile(Qs[d], "S", rule="total")
        det += int(sum(v for k, v in kinds.items() if k != "placement_key_contact") > 0)
    out["canaries"]["c8_total_placement_rule/S"] = f"{det}/10"
    print(out["canaries"], flush=True)

    # --- compiled ops vs delivered QASM (12 files): in-memory matching, aggregates only
    man = L.loadj(os.path.join(L.W8, "qasm", "manifest.json"))
    comp_ops = {d: L.ops_from_json(json.loads(json.dumps(plain[d]["ops"]))) for d in L.KEYS}
    n_match1 = 0
    matched_keys = []
    kat_keys = []
    text_equal = 0
    for c in man["circuits"]:
        if c["role"] == "kf":
            continue
        txt = open(os.path.join(L.W8, c["file"])).read()
        ops = L.qasm_ops(txt)
        hits = [d for d in L.KEYS if comp_ops[d] == ops]
        n_match1 += int(len(hits) == 1)
        if len(hits) == 1:
            (matched_keys if c["role"] == "target" else kat_keys).append(hits[0])
            em = plain_cm.emit_qasm3(plain[hits[0]]["ops"], plain_cm.HEADER)
            body = [ln for ln in txt.splitlines() if not ln.startswith("// file id")]
            text_equal += int("\n".join(body) + "\n" == em)
    out["delivery_match"] = dict(files_matching_exactly_one_key=f"{n_match1}/12",
                                 targets_cover_keys_1_to_10=sorted(matched_keys) == L.KEYS,
                                 kat_key_set=sorted(kat_keys), qasm_text_equal_to_compiler_emission=f"{text_equal}/12")
    # --- open() audit during one compile, static checks
    opened = []

    def hook(ev, args):
        if ev == "open":
            opened.append(str(args[0]))

    sys.addaudithook(hook)
    cm2 = load_compiler()
    opened.clear()
    cm2.compile_public(7, 2, 6, (1, 3), Qs[5])
    out["open_audit_during_compile"] = sorted({os.path.relpath(p, L.R6) if p.startswith(L.R6) else p for p in opened
                                               if not p.endswith(".pyc")})
    src = open(os.path.join(L.W8, "compile_hdirect.py")).read()
    imports = sorted({ln.split()[1] for ln in src.splitlines() if ln.startswith("import ") or ln.startswith("from ")})
    out["static"] = dict(imports=imports, lib_sha256_pinned_in_compiler=plain_cm.LIB_SHA256,
                         lib_file_sha256=L.sha256_file(os.path.join(L.W8, "lib", "lib_hdirect_T5_by_table.json")),
                         campaign_pin_compiler=L.loadj(os.path.join(L.W11, "campaign_v4.json"))["pins"]["w8_hdirect/compile_hdirect.py"],
                         compiler_file_sha256=L.sha256_file(os.path.join(L.W8, "compile_hdirect.py")))
    # --- library structure scan
    lib = json.load(open(os.path.join(L.W8, "lib", "lib_hdirect_T5_by_table.json")))
    ekeys = set()
    nblocks = 0
    dom_keys = set()
    for tk, slot in lib["entries"].items():
        for dk, pl in slot.items():
            dom_keys.add(dk)
            for pk, e in pl.items():
                nblocks += 1
                ekeys |= set(e.keys())
    txt = open(os.path.join(L.W8, "lib", "lib_hdirect_T5_by_table.json")).read()
    pts = [f"[{x}, {y}]" for (x, y) in L.POINTS[1:]] + [f"[{x},{y}]" for (x, y) in L.POINTS[1:]]
    out["library"] = dict(top_level_keys=sorted(lib.keys()), n_blocks=nblocks, entry_fields=sorted(ekeys),
                          domain_keys=sorted(dom_keys), n_tables=len(lib["entries"]),
                          contains_point_literals=any(p in txt for p in pts), contains_G_name="]G" in txt,
                          contains_Q_name="]Q" in txt)
    out["wall_s"] = time.time() - t0
    L.dumpj(out, os.path.join(L.V3, "out", "e1_h1_trace.json"))
    print(json.dumps(out, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
