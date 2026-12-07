"""s2_atrace.py -- H1 compiler audit: provenance-tagged dynamic trace of compile_hdirect.py (in the style of
V-eval2 e1_A_trace.py, own code), static checks, canaries that MUST be detected, metamorphic checks, and
instrumented output == delivered files (counts only; no ID -> key mapping is written).

Tags: 'G', 'Q' (roles of the two public inputs) and 'curve' (points enumerated from the equation).  Tagged ints
(TInt), points (TPoint) and strings (TStr) propagate tags through arithmetic, EC operations, labels, tables,
domain sets and library keys.
Two instrumentation modes:
  V  (as V-eval2 e1): library VALUES are untagged; violation = a comparison between a G-carrying and a Q-carrying
     value, an arithmetic / EC / string operation whose result carries both G and Q, or a library lookup path that
     uses a G-carrying key and a Q-carrying key (e.g. a Q table under a G domain key).
  S  (strict, new): additionally (i) every library value inherits the tags of the key it was looked up with
     (CZ counts, depths, placements' entries), and (ii) every call of a compiler function whose arguments
     (deep scan) carry both G and Q is a violation ("mixed call").
Placement rules traced: 'a-only' (the compiler default) and 'total' (W4 / W6b rule, comparison only).
Canaries (deliberate violations built from the compiler's own primitives; each must be detected in V and S):
  c1 [k]G == Q search, c2 coordinate compare, c3 mixed EC op Q - G, c4 b-table vs a-table compare,
  c5 b-stage table looked up under an a-stage reachable-domain key (mixed call), c6 reachable-domain closure of the
  b-tables compared with the a-domains.
Outputs: out/s2_atrace.json (key-free: per-key rows in KEY order, no IDs)
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s2_atrace.py
"""
import ast
import builtins
import importlib.util
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w8lib as L  # noqa: E402

CS_PATH = os.path.join(HERE, "compile_hdirect.py")
LOG = []
VIOL = []
MODE = {"strict": False}


def tags_of(x):
    return getattr(x, "tags", frozenset())


def deep_tags(x, depth=0):
    t = set(tags_of(x))
    if depth > 6:
        return t
    if isinstance(x, dict):
        for k, v in x.items():
            t |= deep_tags(k, depth + 1) | deep_tags(v, depth + 1)
    elif isinstance(x, (list, tuple, set, frozenset)) and not isinstance(x, (TPoint,)):
        for v in x:
            t |= deep_tags(v, depth + 1)
    return t


def check_cmp(op, a, b):
    ta, tb = tags_of(a), tags_of(b)
    if ta or tb:
        LOG.append(("cmp", op, tuple(sorted(ta)), tuple(sorted(tb))))
    if ("G" in ta and "Q" in tb) or ("Q" in ta and "G" in tb):
        VIOL.append(("G-Q comparison", op, tuple(sorted(ta)), tuple(sorted(tb))))


def check_mix(tags, what):
    if "G" in tags and "Q" in tags:
        VIOL.append(("mixed G/Q " + what, tuple(sorted(tags))))


class TInt(int):
    def __new__(cls, v, tags=frozenset()):
        o = int.__new__(cls, int(v))
        o.tags = frozenset(tags)
        return o

    def _w(self, r, other):
        t = self.tags | tags_of(other)
        check_mix(t, "arithmetic")
        return TInt(r, t) if isinstance(r, int) and not isinstance(r, bool) else r

    def __add__(s, o): return s._w(int.__add__(s, o), o)
    def __radd__(s, o): return s._w(int.__radd__(s, o), o)
    def __sub__(s, o): return s._w(int.__sub__(s, o), o)
    def __rsub__(s, o): return s._w(int.__rsub__(s, o), o)
    def __mul__(s, o): return s._w(int.__mul__(s, o), o)
    def __rmul__(s, o): return s._w(int.__rmul__(s, o), o)
    def __mod__(s, o): return s._w(int.__mod__(s, o), o)
    def __rmod__(s, o): return s._w(int.__rmod__(s, o), o)
    def __floordiv__(s, o): return s._w(int.__floordiv__(s, o), o)
    def __neg__(s): return TInt(-int(s), s.tags)

    def __pow__(s, e, m=None):
        r = pow(int(s), int(e), None if m is None else int(m))
        return s._w(r, e)

    def __rpow__(s, b, m=None):
        r = pow(int(b), int(s), None if m is None else int(m))
        return s._w(r, b)

    def __eq__(s, o): check_cmp("==", s, o); return int(s) == o
    def __ne__(s, o): check_cmp("!=", s, o); return int(s) != o
    def __lt__(s, o): check_cmp("<", s, o); return int(s) < o
    def __le__(s, o): check_cmp("<=", s, o); return int(s) <= o
    def __gt__(s, o): check_cmp(">", s, o); return int(s) > o
    def __ge__(s, o): check_cmp(">=", s, o); return int(s) >= o
    __hash__ = int.__hash__


class TPoint(tuple):
    def __new__(cls, x, y, tags):
        o = tuple.__new__(cls, (x, y))
        o.tags = frozenset(tags)
        return o

    def __eq__(s, o):
        check_cmp("==", s, o)
        return tuple(map(int, s)) == (tuple(map(int, o)) if isinstance(o, tuple) else o)

    def __ne__(s, o): return not s.__eq__(o)
    def __lt__(s, o): check_cmp("<", s, o); return tuple(map(int, s)) < tuple(map(int, o))
    def __gt__(s, o): check_cmp(">", s, o); return tuple(map(int, s)) > tuple(map(int, o))
    def __hash__(s): return hash(tuple(int(c) for c in s))


class TStr(str):
    def __new__(cls, v, tags):
        o = str.__new__(cls, v)
        o.tags = frozenset(tags)
        return o

    def __eq__(s, o): check_cmp("==", s, o); return str(s) == o
    def __ne__(s, o): return not s.__eq__(o)

    def __add__(s, o):
        t = s.tags | tags_of(o)
        check_mix(t, "string")
        return TStr(str.__add__(s, o), t)

    def __radd__(s, o):
        t = s.tags | tags_of(o)
        check_mix(t, "string")
        return TStr(str(o) + str(s), t)
    __hash__ = str.__hash__


class TagDict(dict):
    """Library sub-dict carrying the tags of the keys used to reach it ('path tags'): a lookup whose key and path
    carry G and Q respectively is a violation in both modes; in strict mode its int values inherit the path tags."""

    def __init__(self, d, tags):
        super().__init__(d)
        self.tags = frozenset(tags)

    def _wrap(self, v, key_tags=frozenset()):
        t = self.tags | key_tags
        if isinstance(v, dict):
            return TagDict(v, t)                 # path tags are tracked in both modes
        if MODE["strict"] and t and isinstance(v, int) and not isinstance(v, bool):
            return TInt(v, t)                    # strict mode: library values inherit the key tags
        return v

    def __getitem__(s, k):
        check_mix(s.tags | tags_of(k), "library path")
        LOG.append(("lib_get", tuple(sorted(tags_of(k)))))
        return s._wrap(dict.__getitem__(s, k), tags_of(k))

    def __contains__(s, k):
        check_mix(s.tags | tags_of(k), "library path")
        LOG.append(("lib_contains", tuple(sorted(tags_of(k)))))
        return dict.__contains__(s, k)

    def items(s):
        return [(k, s._wrap(v)) for k, v in dict.items(s)]

    def values(s):
        return [s._wrap(v) for v in dict.values(s)]


def load_cs(name):
    spec = importlib.util.spec_from_file_location(name, CS_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CALL_FUNCS = ["ec_add", "ec_double", "translation_table", "reachable_domains", "lookup_a", "lookup_b",
              "choose_placement", "label_of", "table_key", "domain_key", "doubling_chain"]
CALLS = {}


def instrument(cs):
    def mkpt(x, y):
        t = tags_of(x) | tags_of(y)
        check_mix(t, "point")
        t = t or frozenset({"curve"})
        return TPoint(TInt(x, t), TInt(y, t), t)

    def public_point(P, role):
        return TPoint(TInt(int(P[0]), {role}), TInt(int(P[1]), {role}), {role})

    orig_label = cs.label_of

    def label_of(labels, P):
        v = orig_label(labels, P)
        return TInt(v, tags_of(P) - {"curve"} if P is not None else frozenset())

    def table_key(table):
        t = frozenset().union(*[tags_of(x) for x in table])
        check_mix(t, "table key")
        return TStr(",".join(str(int(x)) for x in table), t)

    def domain_key(dom):
        t = frozenset().union(*[tags_of(x) for x in dom]) if dom else frozenset()
        check_mix(t, "domain key")
        return TStr(",".join(str(int(x)) for x in dom), t)

    orig_load = cs.load_library

    def load_library(path=cs.LIB_PATH):
        lib = orig_load(path)
        if not isinstance(lib["entries"], TagDict):
            lib["entries"] = TagDict(lib["entries"], frozenset())
        return lib
    cs.mkpt, cs.public_point, cs.label_of, cs.table_key, cs.domain_key, cs.load_library = \
        mkpt, public_point, label_of, table_key, domain_key, load_library
    # call-level wrappers (mixed-call detection is active in strict mode only)
    for nm in CALL_FUNCS:
        f = getattr(cs, nm)

        def wrap(f=f, nm=nm):
            def g(*a, **k):
                CALLS[nm] = CALLS.get(nm, 0) + 1
                if MODE["strict"]:
                    t = deep_tags(list(a) + list(k.values()))
                    if "G" in t and "Q" in t:
                        VIOL.append(("mixed call " + nm, tuple(sorted(t))))
                return f(*a, **k)
            return g
        setattr(cs, nm, wrap())


def norm_ops(ops):
    return [tuple(o) if o[0] not in ("if", "measure") else o for o in ops]


def traced_compile(cs, Q, Gp=L.G, rule="a-only", strict=False):
    LOG.clear()
    VIOL.clear()
    CALLS.clear()
    MODE["strict"] = strict
    calls = set()
    opened = []
    real_open = builtins.open
    me = os.path.abspath(__file__)

    stdlib_prefix = os.path.dirname(os.__file__)

    def prof(frame, event, arg):
        if event == "call":
            fn = frame.f_code.co_filename
            if os.path.abspath(fn) != me:
                if "compile_hdirect" in fn:
                    cat = "compiler"
                elif fn.startswith("<frozen") or fn.startswith(stdlib_prefix):
                    cat = "stdlib"      # e.g. json decoder; <frozen posixpath> = os.path.abspath of this tracer
                else:
                    cat = "OTHER:" + fn
                calls.add((cat + ":" + os.path.basename(fn), frame.f_code.co_name))
        elif event == "c_call":
            calls.add(("<c>", getattr(arg, "__qualname__", getattr(arg, "__name__", str(arg)))))

    def op_open(file, *a, **k):
        opened.append(os.path.abspath(str(file)))
        return real_open(file, *a, **k)
    for k_ in cs.COUNTS:
        cs.COUNTS[k_] = 0
    cs._LIB = None
    builtins.open = op_open
    mods_before = set(sys.modules)
    sys.setprofile(prof)
    try:
        res = cs.compile_public(7, 2, 6, Gp, Q, placement_rule=rule)
    finally:
        sys.setprofile(None)
        builtins.open = real_open
        MODE["strict"] = False
    return res, dict(viol=list(VIOL), log=list(LOG), calls=sorted(calls), opened=opened, counts=dict(cs.COUNTS),
                     new_modules=sorted(set(sys.modules) - mods_before), wrapped_calls=dict(CALLS))


def plain_ops(res):
    return L.to_ops(json.loads(json.dumps(L.ops_json([tuple(int(x) if isinstance(x, int) and not isinstance(x, bool)
                                                            else x for x in o) if o[0] not in ("if", "measure") else o
                                                      for o in res["ops"]]))))


# ------------------------------------------------------------------ canaries
def canaries(cs, Q, strict):
    out = {}
    MODE["strict"] = strict
    Gp, Qp = cs.public_point(L.G, "G"), cs.public_point(Q, "Q")
    pts = cs.enumerate_points(7, 2, 6)
    lab = {P: i for i, P in enumerate(pts)}
    lib = cs.load_library()

    def run(name, fn):
        VIOL.clear()
        try:
            fn()
        except Exception as e:  # a canary may also crash after the violation was logged
            out[name + "_exception"] = type(e).__name__
        out[name] = len(VIOL) > 0

    def c1():      # discrete log by search: [k]G == Q
        P = None
        for _ in range(10):
            P = cs.ec_add(7, 2, P, Gp)
            if P == Qp:
                break

    def c2():      # coordinate-level comparison
        P = None
        for _ in range(10):
            P = cs.ec_add(7, 2, P, Gp)
            if P[0] == Qp[0] and P[1] == Qp[1]:
                break

    def c3():      # mixed EC operation Q - G
        cs.ec_add(7, 2, Qp, cs.mkpt(Gp[0], (-Gp[1]) % 7))

    def c4():      # compare the b-stage table with tables of multiples of G
        P = None
        tq = cs.table_key(cs.translation_table(7, 2, pts, lab, Qp))
        for _ in range(10):
            P = cs.ec_add(7, 2, P, Gp)
            if cs.table_key(cs.translation_table(7, 2, pts, lab, P)) == tq:
                break

    def c5():      # b-stage table looked up under an a-stage reachable-domain key
        ta = [cs.translation_table(7, 2, pts, lab, C) for C in cs.doubling_chain(7, 2, Gp, 4)]
        doms, _ = cs.reachable_domains(ta, 0)
        tb = cs.translation_table(7, 2, pts, lab, Qp)
        cs.lookup_a(lib, tb, doms[2])

    def c6():      # reachable closure of the b-tables compared with the a-domains
        ta = [cs.translation_table(7, 2, pts, lab, C) for C in cs.doubling_chain(7, 2, Gp, 4)]
        tb = [cs.translation_table(7, 2, pts, lab, C) for C in cs.doubling_chain(7, 2, Qp, 4)]
        da, _ = cs.reachable_domains(ta, 0)
        db, _ = cs.reachable_domains(tb, 0)
        for x, y in zip(da, db):
            if sorted(x) == sorted(y):
                pass
    for nm, fn in (("c1_dlog_search_point_eq", c1), ("c2_coordinate_eq", c2), ("c3_mixed_ec_op", c3),
                   ("c4_table_compare", c4), ("c5_b_table_under_a_domain", c5), ("c6_domain_closure_compare", c6)):
        run(nm, fn)
    MODE["strict"] = False
    return out


def static_checks():
    src = open(CS_PATH).read()
    tree = ast.parse(src)
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
                     | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
        {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    funcs = sorted(n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    bad_ident = sorted(x for x in names if x in ("d", "k", "key", "dlog", "log_G", "secret", "d_star", "mult"))
    suspicious = sorted(f for f in funcs if any(s in f.lower() for s in ("log", "mul", "scalar", "dlog", "solve")))
    # strip docstrings / comments, then search code text
    code_lines = []
    doc_nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef))
                 and ast.get_docstring(n) is not None]
    doc_spans = set()
    for n in doc_nodes:
        b = n.body[0]
        doc_spans.update(range(b.lineno, b.end_lineno + 1))
    for i, ln in enumerate(src.splitlines(), 1):
        if i in doc_spans:
            continue
        code_lines.append(ln.split("#")[0])
    code = "\n".join(code_lines)
    pats = {"scalar_mul": r"ec_mul|scalar_mul|\bmul\(", "log_G": r"log_G|dlog|discrete", "k_multiple": r"\[\s*k\s*\]\s*G|for\s+k\s+in\s+range",
            "other_track": r"w4lib|w5lib|w6lib|w8lib|dmsim|r1lib|vlib|referee_sealed|provenance", "numpy": r"numpy"}
    hits = {k: len(re.findall(p, code)) for k, p in pats.items()}
    return dict(sha256=L.sha256_file(CS_PATH), imports=imports, functions=funcs, forbidden_identifiers=bad_ident,
                suspicious_function_names=suspicious, code_pattern_hits=hits,
                open_calls=len(re.findall(r"\bopen\(", code)), lib_sha256_pinned=re.search(
                    r'LIB_SHA256 = "([0-9a-f]{64})"', src).group(1), lib_sha256_file=L.sha256_file(
                    os.path.join(HERE, "lib", "lib_hdirect_T5_by_table.json")))


def summarize(per):
    tot = sum(len(v["viol"]) for v in per.values())
    gq = 0
    kinds = {}
    for v in per.values():
        for e in v["log"]:
            if e[0] == "cmp":
                a, b = set(e[2]), set(e[3])
                if ("G" in a and "Q" in b) or ("Q" in a and "G" in b):
                    gq += 1
        for x in v["viol"]:
            kinds[x[0]] = kinds.get(x[0], 0) + 1
    return tot, gq, kinds


def main():
    t0 = time.time()
    st = static_checks()
    cs_plain = load_cs("cs_plain")
    cs = load_cs("cs_traced")
    instrument(cs)
    sealed = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
    delivered = {cid: L.load_qasm_ops(os.path.join(HERE, info["qasm"]))[0] for cid, info in sealed["circuits"].items()
                 if info["role"] != "kf"}
    out = dict(static=st, modes={})
    for strict in (False, True):
        for rule in ("a-only", "total"):
            per = {}
            for kk in range(1, 11):
                Q = L.v_mul(kk, L.G)
                res, ev = traced_compile(cs, Q, rule=rule, strict=strict)
                per[kk] = ev
                ev["ops_equal_plain"] = L.ops_exact_equal(
                    plain_ops(res), cs_plain.compile_public(7, 2, 6, L.G, Q, placement_rule=rule)["ops"])
                ev["n_delivered_matches"] = sum(1 for o in delivered.values() if L.ops_exact_equal(plain_ops(res), o))
                ev["stage_tables"] = [[int(x) for x in s["table"]] for s in res["stages"]]
                ev["domains"] = [str(s["domain"]) for s in res["stages"]]
            tot, gq, kinds = summarize(per)
            mode = ("S" if strict else "V") + "|" + rule
            cmp_kinds = {}
            for v in per.values():
                for e in v["log"]:
                    if e[0] == "cmp":
                        kk_ = "%s vs %s" % ("+".join(e[2]) or "-", "+".join(e[3]) or "-")
                        cmp_kinds[kk_] = cmp_kinds.get(kk_, 0) + 1
            lib_tags = {}
            for v in per.values():
                for e in v["log"]:
                    if e[0] in ("lib_get", "lib_contains"):
                        lib_tags["+".join(e[1]) or "-"] = lib_tags.get("+".join(e[1]) or "-", 0) + 1
            fn_files = sorted({c[0] for v in per.values() for c in v["calls"]})
            out["modes"][mode] = dict(
                total_violations=tot, g_q_comparisons=gq, violation_kinds=kinds,
                violation_examples=[x for v in per.values() for x in v["viol"]][:4],
                comparisons_by_tags_all_keys=cmp_kinds, library_lookups_by_key_tags_all_keys=lib_tags,
                counts=per[1]["counts"], counts_identical_over_keys=len({tuple(sorted(v["counts"].items()))
                                                                         for v in per.values()}) == 1,
                wrapped_calls=per[1]["wrapped_calls"],
                opened_files=sorted({os.path.relpath(f, L.R6) for v in per.values() for f in v["opened"]}),
                function_files=fn_files, unexpected_function_files=[f for f in fn_files if f.startswith("OTHER")],
                suspicious_calls=sorted({c[1] for v in per.values() for c in v["calls"]
                                         if any(s in c[1].lower() for s in ("dlog", "discrete", "scalar", "ec_mul",
                                                                            "log_g"))}),
                new_modules=sorted({m for v in per.values() for m in v["new_modules"]}),
                instrumented_equals_plain=all(v["ops_equal_plain"] for v in per.values()),
                delivered_matches_per_key_in_key_order=[per[kk]["n_delivered_matches"] for kk in sorted(per)],
                a_tables_and_domains_identical_over_Q=len({(tuple(map(tuple, v["stage_tables"][:4])),
                                                            tuple(v["domains"][:4])) for v in per.values()}) == 1)
            print(mode, "violations", tot, "G-Q cmp", gq, kinds, "inst==plain",
                  out["modes"][mode]["instrumented_equals_plain"], "delivered matches",
                  out["modes"][mode]["delivered_matches_per_key_in_key_order"], flush=True)
    # canaries (all 10 inputs, both modes)
    can = {}
    for strict in (False, True):
        tot = {}
        for kk in range(1, 11):
            r = canaries(cs, L.v_mul(kk, L.G), strict)
            for nm, v in r.items():
                if nm.endswith("_exception"):
                    continue
                tot[nm] = tot.get(nm, 0) + int(v)
        can["S" if strict else "V"] = tot
    out["canaries_detected_out_of_10"] = can
    print("canaries", can, flush=True)
    # metamorphic: b-stage tables do not depend on G (G replaced by other generators); compile still works
    meta = {}
    for gk in (1, 2, 3, 5, 7, 10):
        Gp = L.v_mul(gk, L.G)
        for kk in (2, 3, 7):
            r = cs_plain.compile_public(7, 2, 6, Gp, L.v_mul(kk, L.G))
            meta.setdefault(kk, set()).add(tuple(tuple(s["table"]) for s in r["stages"][4:]))
    out["b_tables_identical_over_G"] = {str(kk): len(v) == 1 for kk, v in meta.items()}
    # expected stage tables / domains from the referee's own EC arithmetic
    ok = True
    for kk in range(1, 11):
        consts = L.v_stage_points(L.v_mul(kk, L.G))
        exp_t = [L.v_table(Cp) for Cp in consts]
        r = cs_plain.compile_public(7, 2, 6, L.G, L.v_mul(kk, L.G))
        ok &= exp_t == [s["table"] for s in r["stages"]]
        ok &= [",".join(map(str, d)) for d in L.v_reachable_domains(4)] == [s["domain"] for s in r["stages"][:4]]
        ok &= all(s["domain"] == "full" for s in r["stages"][4:])
    out["stage_tables_and_domains_equal_referee_EC"] = bool(ok)
    out["seconds"] = time.time() - t0
    L.dumpj(out, os.path.join(HERE, "out", "s2_atrace.json"))
    print("static", {k: st[k] for k in ("imports", "forbidden_identifiers", "suspicious_function_names",
                                        "code_pattern_hits", "open_calls")}, "lib pinned == file",
          st["lib_sha256_pinned"] == st["lib_sha256_file"], "sec", round(out["seconds"], 1))


if __name__ == "__main__":
    main()
