"""e1_A_trace.py -- MILESTONE A: own dynamic d-free trace of W6b compile_strict.py (+ static checks, canaries,
metamorphic independence, output == delivered files).

Instrumentation (written here, not W6b's s6_atrace.py):
  * provenance-tagged points (TPoint) whose coordinates are tagged ints (TInt), tagged labels (TInt) and tagged table
    keys (TStr).  Tags: 'G', 'Q' (roles of the two public inputs) and 'curve' (points enumerated from the equation).
  * every ==, !=, <, <=, >, >= and every arithmetic operation on tagged values is logged; a VIOLATION is
      - a comparison whose two operands carry G and Q respectively (e.g. [k]G == Q, coordinate compare, table compare)
      - an arithmetic / EC operation whose result carries both G and Q (e.g. Q - [k]G)
  * sys.setprofile: all Python and C functions executed during the compile
  * builtins.open: every file opened
Positive controls (canaries): 4 deliberately violating routines built from compile_strict's own primitives.
Metamorphic: a-stage tables do not change with Q; b-stage tables do not change with G (G replaced by other generators).
"""
import ast
import builtins
import importlib.util
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ev2lib as L  # noqa: E402

W6B = L.ROOT + "/w6_ldirect"
CS_PATH = W6B + "/compile_strict.py"
LOG = []          # (kind, detail)
VIOL = []


def tags_of(x):
    return getattr(x, "tags", frozenset())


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
        return TInt(r, t) if isinstance(r, int) else r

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

    def __eq__(s, o): check_cmp("==", s, o); return tuple(map(int, s)) == (tuple(map(int, o)) if isinstance(o, tuple) else o)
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
    __hash__ = str.__hash__


class LogDict(dict):
    def __getitem__(s, k):
        LOG.append(("lib_get", tuple(sorted(tags_of(k)))))
        return dict.__getitem__(s, k)

    def __contains__(s, k):
        LOG.append(("lib_contains", tuple(sorted(tags_of(k)))))
        return dict.__contains__(s, k)


def load_cs(name):
    spec = importlib.util.spec_from_file_location(name, CS_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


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
        check_mix(t, "table")
        return TStr(",".join(str(int(x)) for x in table), t)

    orig_load = cs.load_library

    def load_library(path=cs.LIB_PATH):
        lib = orig_load(path)
        if not isinstance(lib["entries"], LogDict):
            lib["entries"] = LogDict(lib["entries"])
        return lib
    cs.mkpt, cs.public_point, cs.label_of, cs.table_key, cs.load_library = mkpt, public_point, label_of, table_key, load_library


def norm_ops(ops):
    """compile_strict ops -> ev2lib op format."""
    out = []
    for o in ops:
        if o[0] == "measure":
            out.append(("meas", int(o[1]), (0 if o[2][0] == "ca" else 4) + int(o[2][1])))
        elif o[0] == "if":
            out.append(("if", (0 if o[1][0] == "ca" else 4) + int(o[1][1]), norm_ops(o[2])))
        elif o[0] == "rz":
            out.append(("rz", int(o[1]), float(o[2])))
        elif o[0] == "cz":
            out.append(("cz", int(o[1]), int(o[2])))
        else:
            out.append((o[0], int(o[1])))
    return out


def traced_compile(cs, Q, Gp=L.G):
    """one compile under profile + open instrumentation; returns result, events."""
    LOG.clear()
    VIOL.clear()
    calls = set()
    opened = []
    real_open = builtins.open
    me = os.path.abspath(__file__)

    def prof(frame, event, arg):
        if event == "call":
            fn = frame.f_code.co_filename
            if os.path.abspath(fn) != me:
                calls.add((fn if 'compile_strict' not in fn else 'compile_strict.py', frame.f_code.co_name))
        elif event == "c_call":
            calls.add(("<c>", getattr(arg, "__qualname__", getattr(arg, "__name__", str(arg)))))

    def op_open(file, *a, **k):
        opened.append(os.path.abspath(str(file)))
        return real_open(file, *a, **k)
    for k_ in cs.COUNTS:
        cs.COUNTS[k_] = 0
    builtins.open = op_open
    mods_before = set(sys.modules)
    sys.setprofile(prof)
    try:
        res = cs.compile_public(7, 2, 6, Gp, Q)
    finally:
        sys.setprofile(None)
        builtins.open = real_open
    new_mods = sorted(set(sys.modules) - mods_before)
    return res, dict(viol=list(VIOL), log=list(LOG), calls=sorted(calls), opened=opened, counts=dict(cs.COUNTS),
                     new_modules=new_mods)


# ------------------------------------------------------------------ canaries (deliberate violations)
def canaries(cs, Q):
    out = {}
    Gp, Qp = cs.public_point(L.G, "G"), cs.public_point(Q, "Q")

    def run(name, fn):
        VIOL.clear()
        fn()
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

    def c3():      # mixed EC operation Q - G (= Q + (-G))
        cs.ec_add(7, 2, Qp, cs.mkpt(Gp[0], (-Gp[1]) % 7))

    def c4():      # compare the b-stage table with a-stage tables
        pts = cs.enumerate_points(7, 2, 6)
        lab = {P: i for i, P in enumerate(pts)}
        P = None
        tq = cs.table_key(cs.translation_table(7, 2, pts, lab, Qp))
        for _ in range(10):
            P = cs.ec_add(7, 2, P, Gp)
            if cs.table_key(cs.translation_table(7, 2, pts, lab, P)) == tq:
                break
    for nm, fn in (("dlog_search_point_eq", c1), ("coordinate_eq", c2), ("mixed_ec_op", c3), ("table_compare", c4)):
        run(nm, fn)
    return out


def static_checks():
    src = open(CS_PATH).read()
    tree = ast.parse(src)
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
                     | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
        {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    funcs = sorted(n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    bad_ident = sorted(x for x in names if x in ("d", "k", "key", "dlog", "log_G", "secret", "d_star"))
    suspicious_funcs = sorted(f for f in funcs if any(s in f.lower() for s in ("log", "mul", "scalar", "dlog", "solve")))
    attrs = sorted({n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)})
    k_uses = [i + 1 for i, ln in enumerate(src.splitlines()) if __import__("re").search(r"\bk\b", ln)]
    k_context = [src.splitlines()[i - 1].strip() for i in k_uses]
    return dict(identifier_k_lines=k_uses, identifier_k_context=k_context, sha256=L.sha256(CS_PATH), imports=imports, functions=funcs, forbidden_identifiers=bad_ident,
                suspicious_function_names=suspicious_funcs, attributes=attrs,
                lib_sha256=L.sha256(W6B + "/lib/lib_ldirect_T5_by_table.json"))


def main():
    t0 = time.time()
    st = static_checks()
    cs_plain = load_cs("cs_plain")
    cs = load_cs("cs_traced")
    instrument(cs)
    delivered = {i: L.load_qasm2(f"{W6B}/qasm/{i}.qasm")[0] for i in L.IDS}
    deliv_text = {i: [ln for ln in open(f"{W6B}/qasm/{i}.qasm").read().splitlines() if not ln.startswith("//")]
                  for i in L.IDS}
    per_key = {}
    allowed_c = {"compile_strict.py", "__init__.py", "decoder.py", "scanner.py", "encoder.py", "<c>", "codecs.py",
                 "<frozen codecs>"}
    for k in range(1, 11):
        Q = L.MULT[k]
        res, ev = traced_compile(cs, Q)
        res0 = cs_plain.compile_public(7, 2, 6, L.G, Q)
        ops = norm_ops(res["ops"])
        ops0 = norm_ops(res0["ops"])
        match = [i for i in L.IDS if delivered[i] == ops]
        txt = [ln for ln in cs_plain.emit_qasm3(res0["ops"]).splitlines() if not ln.startswith("//")]
        tmatch = [i for i in L.IDS if deliv_text[i] == txt]
        cmp_kinds = {}
        for e in ev["log"]:
            if e[0] == "cmp":
                key = "%s vs %s" % ("+".join(e[2]) or "-", "+".join(e[3]) or "-")
                cmp_kinds[key] = cmp_kinds.get(key, 0) + 1
        lib_lookups = [e for e in ev["log"] if e[0] in ("lib_get", "lib_contains")]
        files = [os.path.relpath(f, L.ROOT) for f in ev["opened"]]
        fn_files = sorted({c[0] for c in ev["calls"]})
        suspicious_calls = sorted(c[1] for c in ev["calls"] if any(s in c[1].lower() for s in ("dlog", "discrete", "scalar", "mul_", "ec_mul", "log_g")))
        stage_tables = [s["table"] for s in res["stages"]]
        per_key[k] = dict(
            violations=len(ev["viol"]), violation_examples=ev["viol"][:3], comparisons_by_tags=cmp_kinds,
            lib_lookups_by_tag={("+".join(t) or "-"): sum(1 for e in lib_lookups if e[1] == t) for t in {e[1] for e in lib_lookups}},
            counts=ev["counts"], opened_files=files, function_files=fn_files, suspicious_calls=suspicious_calls,
            new_modules=ev["new_modules"], policy=res["policy"], layout=res["layout"], ma=res["ma"], mb=res["mb"],
            instrumented_equals_plain=(ops == ops0), delivered_ops_match=match, delivered_text_match=tmatch,
            register_qubits=res["register_qubits"], stage_tables=[list(map(int, t)) for t in stage_tables])
        print(k, "viol", len(ev["viol"]), "match", match, tmatch, ev["counts"], files, flush=True)
    # canaries on all 12 delivered files' inputs (Q of the matched key)
    can = {}
    for k in range(1, 11):
        can[k] = canaries(cs, L.MULT[k])
    can_tot = {nm: sum(1 for k in can if can[k][nm]) for nm in can[1]}
    # metamorphic: a-tables independent of Q; b-tables independent of G (other generators)
    a_tabs = {tuple(map(tuple, per_key[k]["stage_tables"][:4])) for k in per_key}
    b_by_G = {}
    for gk in (1, 2, 3, 5, 7, 10):
        Gp = L.MULT[gk]
        for k in (2, 3, 7):
            r = cs_plain.compile_public(7, 2, 6, Gp, L.MULT[k])
            b_by_G.setdefault(k, set()).add(tuple(tuple(s["table"]) for s in r["stages"][4:]))
    # expected tables (referee side, own EC arithmetic)
    exp_ok = True
    for k in range(1, 11):
        consts = [L.mul(c, L.G) for c in (8, 4, 2, 1)] + [L.mul(c * k, L.G) for c in (8, 4, 2, 1)]
        exp = [L.translation_perm(C) for C in consts]
        exp_ok &= (exp == per_key[k]["stage_tables"])
    # KAT files: equal to which compile output
    id_to_key = {}
    for k in per_key:
        for i in per_key[k]["delivered_ops_match"]:
            id_to_key.setdefault(i, []).append(k)
    summary = dict(
        static=st,
        total_violations=sum(v["violations"] for v in per_key.values()),
        g_q_comparisons=sum(n for v in per_key.values() for kk, n in v["comparisons_by_tags"].items()
                            if ("G" in kk.split(" vs ")[0] and "Q" in kk.split(" vs ")[1])
                            or ("Q" in kk.split(" vs ")[0] and "G" in kk.split(" vs ")[1])),
        counts_all_equal=len({tuple(sorted(v["counts"].items())) for v in per_key.values()}) == 1,
        counts=per_key[1]["counts"],
        opened_files=sorted({f for v in per_key.values() for f in v["opened_files"]}),
        policy=sorted({v["policy"] for v in per_key.values()}),
        instrumented_equals_plain=all(v["instrumented_equals_plain"] for v in per_key.values()),
        delivered_match_per_key={k: v["delivered_ops_match"] for k, v in per_key.items()},
        delivered_text_match_per_key={k: v["delivered_text_match"] for k, v in per_key.items()},
        every_delivered_file_matched=sorted(id_to_key) == sorted(L.IDS) and all(len(v) == 1 for v in id_to_key.values()),
        id_to_key_by_compile={i: v[0] for i, v in id_to_key.items()},
        canary_detection=can_tot, canary_inputs=len(can),
        a_tables_identical_over_Q=(len(a_tabs) == 1),
        b_tables_identical_over_G={k: len(v) == 1 for k, v in b_by_G.items()},
        stage_tables_equal_referee_EC=exp_ok,
        function_files=sorted({f for v in per_key.values() for f in v["function_files"]}),
        suspicious_calls=sorted({c for v in per_key.values() for c in v["suspicious_calls"]}),
        new_modules=sorted({m for v in per_key.values() for m in v["new_modules"]}),
        seconds=time.time() - t0)
    L.dump(dict(summary=summary, per_key=per_key, canaries=can), os.path.join(os.path.dirname(__file__), "out", "e1_A.json"))
    print({k: summary[k] for k in summary if k not in ("static", "per_key")})
    print("static", {k: st[k] for k in ("imports", "forbidden_identifiers", "suspicious_function_names", "sha256")})


if __name__ == "__main__":
    main()
