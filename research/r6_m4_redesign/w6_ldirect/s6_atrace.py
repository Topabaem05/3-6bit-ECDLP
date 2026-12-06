"""s6_atrace.py -- MILESTONE criterion A trace for compile_strict.py (dynamic instrumentation + static checks).

Dynamic (for each of the 12 sealed inputs Q; the compiler receives coordinates only):
  * taint tracking: G and Q enter as TPoint objects tagged 'G' / 'Q'; enumerated curve points are tagged 'curve';
    every EC result carries the union of its operands' tags.  Logged: every EC operation (operand tags) and every
    equality test between points (TPoint.__eq__, which also catches dict-key lookups).
    Violations: an EC operation or an equality test that involves a G-derived and a Q-derived point; any point that
    carries both tags.
  * call profile (sys.setprofile): every Python function executed inside compile_public; violations: any function
    whose name contains mul / log / scalar / dlog / discrete, any code from another track's module.
  * builtins.open log: the only file opened must be the pinned library.
  * counters: ec_double must be 6 (3 + 3), ec_add 88 (8 stages x 11 labels), no other EC entry point.
  * the compiled ops must equal the delivered ops JSON of that input exactly.
Canary (negative control for the instrumentation): a deliberately non-compliant routine (builds [k]G by repeated
  addition and compares Q with the list, i.e. computes d) is run under the same harness; it MUST raise violations.
Static: AST import list (stdlib only), names called, grep for forbidden tokens, files opened.
Output: out/a_trace.json
Run: /Users/topamini/code/양자연구/.venv/bin/python -I s6_atrace.py
"""
import ast
import builtins
import importlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import w6lib as L  # noqa: E402

SEALED = json.load(open(os.path.join(HERE, "referee_sealed", "sealed_manifest.json")))
SRC = os.path.join(HERE, "compile_strict.py")
FORBIDDEN_FN = re.compile(r"mul|log|scalar|discrete", re.I)

LOG = dict(ec_ops=[], eq=[], violations=[], opened=[], calls={})


class TPoint(tuple):
    def __new__(cls, xy, tags):
        o = super().__new__(cls, (int(xy[0]), int(xy[1])))
        o.tags = frozenset(tags)
        return o

    def __eq__(self, other):
        ot = other.tags if isinstance(other, TPoint) else frozenset(["raw"])
        LOG["eq"].append((tuple(sorted(self.tags)), tuple(sorted(ot))))
        if ("G" in self.tags and "Q" in ot) or ("Q" in self.tags and "G" in ot):
            LOG["violations"].append(f"equality test between G-derived {self.tags} and Q-derived {ot}")
        return tuple.__eq__(self, other)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return tuple.__hash__(self)


def tags_of(P):
    return P.tags if isinstance(P, TPoint) else frozenset()


def install(CS):
    orig_core = CS._add_core
    CS.mkpt = lambda x, y: TPoint((x, y), ["curve"])
    CS.public_point = lambda P, role: TPoint(P, [role])

    def core(p, a, P, R):
        tp, tr = tags_of(P), tags_of(R)
        LOG["ec_ops"].append((tuple(sorted(tp)), tuple(sorted(tr))))
        if ("G" in tp and "Q" in tr) or ("Q" in tp and "G" in tr):
            LOG["violations"].append(f"EC operation mixing G-derived {tp} and Q-derived {tr}")
        res = orig_core(p, a, P, R)
        if res is None:
            return None
        t = tp | tr | tags_of(res)
        t = (t - {"curve"}) | ({"curve"} if not (t - {"curve"}) else set())
        if "G" in t and "Q" in t:
            LOG["violations"].append("point carrying both G and Q tags")
        return TPoint(res, t)
    CS._add_core = core


def profiler(frame, event, arg):
    if event == "call":
        co = frame.f_code
        key = f"{os.path.basename(co.co_filename)}:{co.co_name}"
        LOG["calls"][key] = LOG["calls"].get(key, 0) + 1
        if FORBIDDEN_FN.search(co.co_name) and os.path.basename(co.co_filename) == "compile_strict.py":
            LOG["violations"].append(f"forbidden-looking function called: {key}")
        fn = co.co_filename
        for bad in ("r1lib", "w4lib", "w5lib", "dmsim", "r3lib", "w1a_lib", "vlib", "w6lib"):
            if bad in os.path.basename(fn):
                LOG["violations"].append(f"code from another module executed: {key}")


_real_open = builtins.open


def logged_open(file, *a, **k):
    LOG["opened"].append(os.path.abspath(str(file)))
    return _real_open(file, *a, **k)


def run_traced(fn, *args):
    for k in ("ec_ops", "eq", "violations", "opened"):
        LOG[k] = []
    LOG["calls"] = {}
    builtins.open = logged_open
    sys.setprofile(profiler)
    try:
        res = fn(*args)
    finally:
        sys.setprofile(None)
        builtins.open = _real_open
    return res


def summarize_eq():
    out = {}
    for a, b in LOG["eq"]:
        k = "/".join(a) + " vs " + "/".join(b)
        out[k] = out.get(k, 0) + 1
    return out


def summarize_ec():
    out = {}
    for a, b in LOG["ec_ops"]:
        k = ("/".join(a) or "O") + " + " + ("/".join(b) or "O")
        out[k] = out.get(k, 0) + 1
    return out


def static_checks():
    src = open(SRC).read()
    tree = ast.parse(src)
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                     {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    called = sorted({(n.func.id if isinstance(n.func, ast.Name) else
                      (n.func.attr if isinstance(n.func, ast.Attribute) else "?"))
                     for n in ast.walk(tree) if isinstance(n, ast.Call)})
    fdefs = sorted(n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    names = sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name)})
    code_lines = [ln for ln in src.splitlines() if not ln.strip().startswith("#")]
    # strip the module docstring for the grep of executable code
    doc_end = tree.body[0].end_lineno          # module docstring excluded from the grep of executable code
    body_src = "\n".join(src.splitlines()[doc_end:])
    pats = {
        "ec_mul / scalar multiplication": r"ec_mul|\bmul\(|scalar_mult|\*\s*G\b|k\s*\*\s*P",
        "discrete log / d": r"\blog_G\b|\bdlog\b|discrete_log|\bkey_d\b|\bd\s*=|\bd\b\s*\)",
        "multiples-of-G list": r"\[k\]G|multiples|for\s+k\s+in\s+range",
        "other tracks / sealed files": r"r1lib|w4lib|w5lib|dmsim|referee_sealed|provenance|sealed",
        "file access": r"\bopen\(",
    }
    hits = {}
    for name, p in pats.items():
        hits[name] = [f"{i + 1 + doc_end}: {ln.strip()}" for i, ln in enumerate(body_src.splitlines())
                      if re.search(p, ln)]
    stdlib = {"hashlib", "json", "math", "os", "sys"}
    return dict(imports=imports, imports_stdlib_only=set(imports) <= stdlib, functions_defined=fdefs,
                names_called=called, identifier_d_present=("d" in names), identifier_k_present=("k" in names),
                grep_hits=hits, n_code_lines=len(code_lines), sha256=L.sha256_file(SRC))


def canary(CS):
    """Deliberately NON-compliant routine (computes d by comparing Q with a list of multiples of G)."""
    def bad(p, a, b, G, Q):
        Gp = CS.public_point(G, "G")
        Qp = CS.public_point(Q, "Q")
        mult = [None, Gp]
        for _ in range(9):
            mult.append(CS.ec_add(p, a, mult[-1], Gp))
        for k, P in enumerate(mult):
            if P == Qp:
                return k
        return None
    return bad


def main():
    import compile_strict as CS
    CS = importlib.reload(CS)
    CS.load_library()                       # pinned library read once (logged separately below)
    lib_open_check = None
    install(CS)
    rows = {}
    for cid, info in sorted(SEALED["circuits"].items()):
        for k in CS.COUNTS:
            CS.COUNTS[k] = 0
        CS._LIB = None                      # force the library read inside the traced call (file-access log)
        Q = tuple(info["Q"])
        res = run_traced(CS.compile_public, 7, 2, 6, L.G, Q)
        delivered = L.to_ops(json.load(open(os.path.join(HERE, info["ops"])))["ops"])
        same = L.ops_exact_equal(res["ops"], delivered)
        opened = sorted(set(LOG["opened"]))
        lib_open_check = opened == [os.path.abspath(CS.LIB_PATH)]
        forbidden_calls = [c for c in LOG["calls"] if c.startswith("compile_strict.py:")
                           and FORBIDDEN_FN.search(c.split(":")[1])]
        rows[cid] = dict(counts=dict(CS.COUNTS), violations=list(LOG["violations"]), ec_operand_tags=summarize_ec(),
                         equality_tests=summarize_eq(), files_opened=opened, only_library_opened=lib_open_check,
                         calls_in_compile_strict={k: v for k, v in LOG["calls"].items()
                                                  if k.startswith("compile_strict.py:")},
                         forbidden_name_calls=forbidden_calls, ops_equal_delivered=same,
                         expected_counts_ok=(CS.COUNTS["ec_double"] == 6 and CS.COUNTS["ec_add"] == 88))
        print(cid, CS.COUNTS, "viol", len(LOG["violations"]), "opened", [os.path.basename(f) for f in opened],
              "same", same, flush=True)
    # canary
    det = []
    kinds = set()
    for cid in sorted(SEALED["circuits"]):        # per-input violation counts are NOT stored (they would encode d)
        cres = run_traced(canary(CS), 7, 2, 6, L.G, tuple(SEALED["circuits"][cid]["Q"]))
        det.append(len(LOG["violations"]) > 0 and cres is not None)
        kinds |= set(LOG["violations"])
    can = dict(inputs=len(det), detected_on_inputs=sum(det), violation_kinds=sorted(kinds), detected=all(det))
    print("canary detected on", sum(det), "/", len(det), "inputs")
    st = static_checks()
    out = dict(
        per_input=rows,
        canary_noncompliant_routine=can,
        static=st,
        summary=dict(
            inputs=len(rows),
            total_violations=sum(len(r["violations"]) for r in rows.values()),
            ec_double_counts=sorted({r["counts"]["ec_double"] for r in rows.values()}),
            ec_add_counts=sorted({r["counts"]["ec_add"] for r in rows.values()}),
            forbidden_name_calls_in_compiler=sum(len(r["forbidden_name_calls"]) for r in rows.values()),
            g_vs_q_equality_tests=sum(v for r in rows.values() for k, v in r["equality_tests"].items()
                                      if ("G" in k.split(" vs ")[0] and "Q" in k.split(" vs ")[1]) or
                                      ("Q" in k.split(" vs ")[0] and "G" in k.split(" vs ")[1])),
            only_library_opened=all(r["only_library_opened"] for r in rows.values()),
            all_ops_equal_delivered=all(r["ops_equal_delivered"] for r in rows.values()),
            canary_detected=can["detected"],
            imports_stdlib_only=st["imports_stdlib_only"]),
        note=("The compiler's only key-dependent lookups are (i) label lookups of P_x + C among the enumerated curve "
              "points and (ii) the library lookup by permutation table.  The library necessarily contains blocks for "
              "all 10 nonzero translations (it is indexed by table, carries no multiple index k and no G reference); "
              "a table determines its stage point (table[0] = label(C)), so this is an implementation of 'blocks keyed "
              "by the stage point's table', not a hiding of the point."),
    )
    L.dumpj(out, os.path.join(HERE, "out", "a_trace.json"))
    print(json.dumps(out["summary"], indent=1))
    print("static imports", st["imports"], "grep", {k: len(v) for k, v in st["grep_hits"].items()})


if __name__ == "__main__":
    main()
