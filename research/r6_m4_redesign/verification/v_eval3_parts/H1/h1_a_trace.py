"""h1_a_trace.py -- V-eval3 / H1: own provenance instrumentation of the H-direct compiler.

Checks (all with this verifier's own code; the compiler file is imported by path and NOT modified -- only its
module-level hook functions are rebound in a private module object):
  T1  dynamic provenance trace of compile_public for Q = [d]G, d = 1..10 (every input of the 13 delivered files),
      two semantics:
        base   : tags 'G' / 'Q' / 'curve' on coordinates, propagated through arithmetic, EC ops, points, labels,
                 tables, reachable domains and table / domain key strings;
        strict : base + library values inherit the tags of the key that selected them + function calls whose
                 arguments carry both G and Q are violations.
      violations: (a) comparison between a G-tagged and a Q-tagged value (==, !=, <, <=, >, >=; also inside dict /
      set probes), (b) arithmetic / EC / string op whose result carries both tags, (c) [strict] mixed-argument call,
      (d) a function invocation that hashes both G- and Q-tagged values (container mixing without __eq__),
      plus (e) tag-strip events (int()/float() on a tagged value) reported as untracked flows.
      Also recorded: functions executed (sys.setprofile), files opened (builtins.open), new modules imported.
  T2  canaries (h1_canaries.py, 10 kinds x 10 inputs x 2 semantics) must all be flagged.
  T3  outputs under instrumentation == uninstrumented outputs == delivered QASM3 (ops and full text).
  T4  functional dependence over all (G', Q) pairs, G' in the 10 generators, Q in the 10 non-zero points:
      a-part depends only on G', b-tables only on Q, b-ops only on (Q, placement); tables / domains = own EC.
  T5  static AST audit of the compiler; pinned sha256 of compiler and library.
No file-ID -> key mapping is written anywhere; per-input results are aggregated.
"""
import ast
import builtins
import collections
import glob
import hashlib
import importlib.util
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import h1lib as H  # noqa: E402
import h1_canaries as K  # noqa: E402

COMP = os.path.join(H.W8, "compile_hdirect.py")
LIBF = os.path.join(H.W8, "lib", "lib_hdirect_T5_by_table.json")
PIN_COMP = "cd6daf6692be397b71c4104124d8cca394c96e843267c25d2b7f8283d55cb3f2"   # campaign_v4.json pins
PIN_LIB = "0b67e786543747f25f43b86ca943d74587df5860f6bf220a226db80a925687ae"
THIS = os.path.abspath(__file__)


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, COMP)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ====================================================================== tracer
class Recorder:
    def __init__(self, mode):
        self.mode = mode
        self.cmp = collections.Counter()
        self.viol = []
        self.strips = []
        self.mixed_calls = []
        self.hash_tags = {}          # invocation id -> set of {'G','Q'}
        self.inv_name = {}
        self.calls = collections.Counter()
        self.c_calls = collections.Counter()
        self.opened = []
        self.n_ops = 0


REC = None
TRACKED_FILES = set()
_frame_inv = {}
_inv_counter = [0]


def gq(tags):
    return ("G" in tags, "Q" in tags)


def tags_of(x, depth=0):
    if isinstance(x, (TInt, TStr)):
        return x.tags
    if depth > 4:
        return frozenset()
    if isinstance(x, TagView):
        return x.tags
    out = frozenset()
    if isinstance(x, (list, tuple, set, frozenset)):
        for y in list(x)[:64]:
            out = out | tags_of(y, depth + 1)
    elif isinstance(x, dict):
        for k_, v in list(x.items())[:64]:
            out = out | tags_of(k_, depth + 1) | tags_of(v, depth + 1)
    return out


def _caller_inv():
    f = sys._getframe(2)
    while f is not None and (f.f_code.co_filename == THIS or f.f_code.co_name in
                             ("<listcomp>", "<dictcomp>", "<setcomp>", "<genexpr>")):
        f = f.f_back
    if f is None:
        return ("untracked", "?")
    inv = _frame_inv.get(id(f))
    if inv is None:
        return ("untracked:" + f.f_code.co_name, f.f_code.co_name)
    return inv


def _fn_name():
    f = sys._getframe(2)
    while f is not None and f.f_code.co_filename == THIS:
        f = f.f_back
    return f.f_code.co_name if f is not None else "?"


def note_cmp(kind, ta, tb):
    if REC is None:
        return
    REC.n_ops += 1
    ga, qa = gq(ta)
    gb, qb = gq(tb)
    cls = "-".join(sorted({("G" if ga else "") + ("Q" if qa else ""), ("G" if gb else "") + ("Q" if qb else "")}))
    REC.cmp[cls or "none"] += 1
    if (ga and qb) or (qa and gb) or (ga and qa) or (gb and qb):
        REC.viol.append(("compare-GQ", kind, _fn_name()))


def note_op(kind, tr):
    if REC is None:
        return
    REC.n_ops += 1
    g, q = gq(tr)
    if g and q:
        REC.viol.append(("mixed-op", kind, _fn_name()))


def note_hash(t):
    if REC is None or not t:
        return
    g, q = gq(t)
    if not (g or q):
        return
    inv = _caller_inv()
    s = REC.hash_tags.setdefault(inv, set())
    if g:
        s.add("G")
    if q:
        s.add("Q")


def note_strip(kind, t):
    if REC is None:
        return
    if "G" in t or "Q" in t:
        REC.strips.append((kind, _fn_name()))


class TInt(int):
    def __new__(cls, v, tags):
        o = int.__new__(cls, int.__int__(v) if isinstance(v, int) else v)
        o.tags = frozenset(tags)
        return o

    # --- arithmetic
    def _b(self, o, fn, name, mod=None):
        r = fn(self, o) if mod is None else fn(self, o, mod)
        if r is NotImplemented:
            return r
        t = self.tags | tags_of(o) | (tags_of(mod) if mod is not None else frozenset())
        note_op(name, t)
        return TInt(r, t) if isinstance(r, int) and not isinstance(r, bool) else r

    def __add__(self, o): return self._b(o, int.__add__, "+")
    def __radd__(self, o): return self._b(o, int.__radd__, "+")
    def __sub__(self, o): return self._b(o, int.__sub__, "-")
    def __rsub__(self, o): return self._b(o, int.__rsub__, "-")
    def __mul__(self, o): return self._b(o, int.__mul__, "*")
    def __rmul__(self, o): return self._b(o, int.__rmul__, "*")
    def __mod__(self, o): return self._b(o, int.__mod__, "%")
    def __rmod__(self, o): return self._b(o, int.__rmod__, "%")
    def __floordiv__(self, o): return self._b(o, int.__floordiv__, "//")
    def __rfloordiv__(self, o): return self._b(o, int.__rfloordiv__, "//")
    def __and__(self, o): return self._b(o, int.__and__, "&")
    def __rand__(self, o): return self._b(o, int.__rand__, "&")
    def __or__(self, o): return self._b(o, int.__or__, "|")
    def __ror__(self, o): return self._b(o, int.__ror__, "|")
    def __xor__(self, o): return self._b(o, int.__xor__, "^")
    def __rxor__(self, o): return self._b(o, int.__rxor__, "^")
    def __lshift__(self, o): return self._b(o, int.__lshift__, "<<")
    def __rshift__(self, o): return self._b(o, int.__rshift__, ">>")

    def __pow__(self, o, mod=None):
        return self._b(o, int.__pow__, "pow", mod)

    def __rpow__(self, o, mod=None):
        return self._b(o, int.__rpow__, "pow", mod)

    def __neg__(self):
        note_op("neg", self.tags)
        return TInt(int.__neg__(self), self.tags)

    def __pos__(self):
        return self

    def __abs__(self):
        return TInt(int.__abs__(self), self.tags)

    def __truediv__(self, o):
        note_strip("truediv", self.tags | tags_of(o))
        return int.__truediv__(self, o)

    # --- comparisons
    def _c(self, o, fn, name):
        r = fn(self, o)
        if r is NotImplemented:
            return r
        note_cmp(name, self.tags, tags_of(o))
        return r

    def __eq__(self, o): return self._c(o, int.__eq__, "==")
    def __ne__(self, o): return self._c(o, int.__ne__, "!=")
    def __lt__(self, o): return self._c(o, int.__lt__, "<")
    def __le__(self, o): return self._c(o, int.__le__, "<=")
    def __gt__(self, o): return self._c(o, int.__gt__, ">")
    def __ge__(self, o): return self._c(o, int.__ge__, ">=")

    def __hash__(self):
        note_hash(self.tags)
        return int.__hash__(self)

    # --- conversions (tag strips are recorded)
    def __int__(self):
        note_strip("int()", self.tags)
        return int.__int__(self)

    def __float__(self):
        note_strip("float()", self.tags)
        return int.__float__(self)

    def __str__(self):
        return TStr(int.__repr__(self), self.tags)

    __repr__ = __str__

    def __format__(self, spec):
        return TStr(int.__format__(self, spec), self.tags)


def plain(x):
    if isinstance(x, TInt):
        return int.__int__(x)
    if isinstance(x, TStr):
        return str.__str__(x)
    if isinstance(x, tuple):
        return tuple(plain(y) for y in x)
    if isinstance(x, list):
        return [plain(y) for y in x]
    if isinstance(x, dict):
        return {plain(k_): plain(v) for k_, v in x.items()}
    return x


class TStr(str):
    def __new__(cls, s, tags):
        o = str.__new__(cls, s)
        o.tags = frozenset(tags)
        return o

    def __eq__(self, o):
        r = str.__eq__(self, o)
        if r is not NotImplemented:
            note_cmp("str==", self.tags, tags_of(o))
        return r

    def __ne__(self, o):
        r = str.__ne__(self, o)
        if r is not NotImplemented:
            note_cmp("str!=", self.tags, tags_of(o))
        return r

    def __lt__(self, o):
        r = str.__lt__(self, o)
        if r is not NotImplemented:
            note_cmp("str<", self.tags, tags_of(o))
        return r

    def __gt__(self, o):
        r = str.__gt__(self, o)
        if r is not NotImplemented:
            note_cmp("str>", self.tags, tags_of(o))
        return r

    def __hash__(self):
        note_hash(self.tags)
        return str.__hash__(self)

    def __add__(self, o):
        t = self.tags | tags_of(o)
        note_op("str+", t)
        return TStr(str.__add__(self, o), t)

    def __radd__(self, o):
        t = self.tags | tags_of(o)
        note_op("str+", t)
        return TStr(str.__add__(o, self), t)


class TagView:
    """read-only view of a library dict; values inherit the tags of the selecting key (strict semantics)."""

    def __init__(self, d, tags):
        self.d = d
        self.tags = frozenset(tags)

    def _wrap(self, v, t):
        if isinstance(v, dict):
            return TagView(v, t)
        if isinstance(v, bool):
            return v
        if isinstance(v, int):
            return TInt(v, t) if t else v
        if isinstance(v, list) and v and all(isinstance(y, int) and not isinstance(y, bool) for y in v):
            return [TInt(y, t) for y in v] if t else v
        return v

    def __getitem__(self, k_):
        return self._wrap(self.d[k_], self.tags | tags_of(k_))

    def __contains__(self, k_):
        return k_ in self.d

    def __iter__(self):
        return iter(self.d)

    def __len__(self):
        return len(self.d)

    def keys(self):
        return self.d.keys()

    def items(self):
        return [(k_, self._wrap(v, self.tags | tags_of(k_))) for k_, v in self.d.items()]

    def get(self, k_, default=None):
        return self[k_] if k_ in self.d else default


def profiler(frame, event, arg):
    if REC is None:
        return
    fn = frame.f_code.co_filename
    if event == "call":
        if fn in TRACKED_FILES:
            _inv_counter[0] += 1
            inv = (_inv_counter[0], frame.f_code.co_name)
            _frame_inv[id(frame)] = inv
            REC.calls[(os.path.basename(fn), frame.f_code.co_name)] += 1
            if REC.mode == "strict" and frame.f_code.co_name not in ("compile_public",) \
                    and not frame.f_code.co_name.startswith("<"):
                t = frozenset()
                for v in list(frame.f_locals.values()):
                    t = t | tags_of(v)
                if "G" in t and "Q" in t:
                    REC.mixed_calls.append(frame.f_code.co_name)
        elif fn != THIS and frame.f_back is not None and frame.f_back.f_code.co_filename in TRACKED_FILES:
            REC.calls[(os.path.basename(fn), frame.f_code.co_name)] += 1
    elif event == "return":
        _frame_inv.pop(id(frame), None)
    elif event == "c_call":
        if fn in TRACKED_FILES:
            REC.c_calls[getattr(arg, "__name__", str(arg))] += 1


_real_open = builtins.open


def rec_open(file, *a, **kw):
    if REC is not None:
        REC.opened.append(os.path.abspath(str(file)))
    return _real_open(file, *a, **kw)


def instrument(C, mode):
    """rebind the compiler module's hook functions to tag-propagating versions (same values)."""
    orig_load = C.load_library
    orig_ec_add = C.ec_add
    last_o = {"tags": frozenset()}

    def ec_add(p, a, P1, P2):
        res = orig_ec_add(p, a, P1, P2)
        if res is None:                       # point at infinity: remember operand provenance for label_of
            last_o["tags"] = tags_of(P1) | tags_of(P2)
        return res

    def mkpt(x, y):
        if not isinstance(x, TInt):
            x = TInt(x, {"curve"})
        if not isinstance(y, TInt):
            y = TInt(y, {"curve"})
        return (x, y)

    def public_point(Pt, role):
        return (TInt(int(Pt[0]), {role}), TInt(int(Pt[1]), {role}))

    def label_of(labels, Pt):
        C.COUNTS["label_lookup"] += 1
        v = labels[Pt]
        t = tags_of(Pt) if Pt is not None else last_o["tags"]
        return TInt(v, t)

    def table_key(table):
        return TStr(",".join(int.__repr__(int.__int__(t)) for t in table), tags_of(list(table)))

    def domain_key(dom):
        return TStr(",".join(int.__repr__(int.__int__(t)) for t in dom), tags_of(list(dom)))

    def load_library(path=C.LIB_PATH):
        lib = orig_load(path)
        return TagView(lib, frozenset()) if mode == "strict" else lib

    C.mkpt = mkpt
    C.ec_add = ec_add
    C.public_point = public_point
    C.label_of = label_of
    C.table_key = table_key
    C.domain_key = domain_key
    C.load_library = load_library
    return C


def traced(fn, mode, *args, **kw):
    global REC
    R = Recorder(mode)
    mods0 = set(sys.modules)
    builtins.open = rec_open
    REC = R
    sys.setprofile(profiler)
    try:
        out = fn(*args, **kw)
    finally:
        sys.setprofile(None)
        REC = None
        builtins.open = _real_open
    R.new_modules = sorted(set(sys.modules) - mods0)
    R.hash_mix = sorted(str(k_) for k_, s in R.hash_tags.items() if s == {"G", "Q"})
    return out, R


def summarize(R):
    return dict(violations=len(R.viol), gq_compare=sum(1 for v in R.viol if v[0] == "compare-GQ"),
                mixed_ops=sum(1 for v in R.viol if v[0] == "mixed-op"), mixed_calls=len(R.mixed_calls),
                hash_mix_invocations=len(R.hash_mix), tag_strips=len(R.strips),
                flagged=bool(R.viol or R.mixed_calls or R.hash_mix or R.strips))


# ====================================================================== main
def main():
    t0 = time.time()
    out = {}
    log = []
    sha_comp0, sha_lib0 = sha(COMP), sha(LIBF)
    out["pins"] = dict(compiler_sha256=sha_comp0, compiler_pin_ok=sha_comp0 == PIN_COMP,
                       library_sha256=sha_lib0, library_pin_ok=sha_lib0 == PIN_LIB)

    base_mod = load_module("ch_plain")
    TRACKED_FILES.update({os.path.abspath(COMP), os.path.abspath(K.__file__)})
    qs = {d: H.ec_mul(d, H.G0) for d in range(1, 11)}

    # ---------------- baseline (uninstrumented) compiles
    base = {}
    for d, Q in qs.items():
        base[d] = base_mod.compile_public(7, 2, 6, H.G0, Q)

    # ---------------- T1 traced compiles
    T1 = {}
    calls_union = collections.Counter()
    c_calls_union = collections.Counter()
    opened_union = set()
    newmods_union = set()
    cmp_union = collections.Counter()
    counts_seen = set()
    for mode in ("base", "strict"):
        for rule in ("a-only", "total"):
            agg = collections.Counter()
            same = 0
            for d, Q in qs.items():
                C = instrument(load_module("ch_trace_%s_%s_%d" % (mode, rule.replace("-", ""), d)), mode)
                C._LIB = None
                for k_ in C.COUNTS:
                    C.COUNTS[k_] = 0
                res, R = traced(C.compile_public, mode, 7, 2, 6, H.G0, Q, placement_rule=rule)
                s = summarize(R)
                for k_, v in s.items():
                    agg[k_] += int(v)
                same += int(plain(res["ops"]) == base[d]["ops"] and plain(res["register_qubits"]) ==
                            base[d]["register_qubits"])
                if mode == "base" and rule == "a-only":
                    calls_union.update(R.calls)
                    c_calls_union.update(R.c_calls)
                    opened_union |= set(R.opened)
                    newmods_union |= set(R.new_modules)
                    cmp_union.update(R.cmp)
                    counts_seen.add(json.dumps(dict(C.COUNTS), sort_keys=True))
                if s["flagged"] and rule == "a-only":
                    log.append("FLAG %s %s: %s" % (mode, rule, sorted(set(R.viol))[:5]))
            agg["inputs"] = len(qs)
            agg["instrumented_output_equals_plain"] = same
            T1["%s/%s" % (mode, rule)] = dict(agg)
    out["T1_trace"] = T1
    out["T1_detail_base_a_only"] = dict(
        functions_executed=sorted("%s:%s" % k_ for k_ in calls_union),
        builtin_calls_from_compiler=sorted(c_calls_union),
        files_opened=sorted(opened_union),
        new_modules=sorted(newmods_union),
        comparison_classes_total=dict(cmp_union),
        counts_per_compile=sorted(json.loads(c) for c in counts_seen) if len(counts_seen) == 1 else
        [json.loads(c) for c in counts_seen],
        suspicious_function_names=sorted(n for (f, n) in calls_union
                                         if any(s in n.lower() for s in ("dlog", "log_g", "scalar", "ec_mul",
                                                                        "solve", "discrete"))))

    # ---------------- T2 canaries
    T2 = {}
    for mode in ("base", "strict"):
        for name, fn in K.CANARIES:
            det = 0
            kinds = collections.Counter()
            for d, Q in qs.items():
                C = instrument(load_module("ch_can_%s_%d" % (mode, d)), mode)
                C._LIB = None

                def run(C=C, Q=Q, fn=fn):
                    C.compile_public(7, 2, 6, H.G0, Q)
                    return fn(C, H.G0, Q)
                _, R = traced(run, mode)
                s = summarize(R)
                det += int(s["flagged"])
                for k_ in ("gq_compare", "mixed_ops", "mixed_calls", "hash_mix_invocations", "tag_strips"):
                    if s[k_]:
                        kinds[k_] += 1
            T2["%s | %s" % (mode, name)] = dict(detected=det, of=len(qs), by_rule=dict(kinds))
    out["T2_canaries"] = T2

    # ---------------- T3 outputs == delivered QASM3
    man = json.load(open(os.path.join(H.W8, "qasm", "manifest.json")))
    roles = {c["id"]: c["role"] for c in man["circuits"]}
    deliv = {}
    for cid, role in roles.items():
        f = os.path.join(H.W8, "qasm", cid + ".qasm")
        ops, info = H.load_qasm3(f)
        deliv[cid] = (role, ops, info)
    match_counts = collections.Counter()
    text_equal = 0
    target_keys, kat_keys = [], []
    for cid, (role, ops, info) in deliv.items():
        if role == "kf":
            continue
        m = [d for d in qs if base[d]["ops"] == ops]
        match_counts[len(m)] += 1
        if len(m) == 1:
            d = m[0]
            (target_keys if role == "target" else kat_keys).append(d)
            txt = base_mod.emit_qasm3(base[d]["ops"], base_mod.HEADER + ["file id: " + cid])
            text_equal += int(txt == info["text"])
    out["T3_compile_equals_delivered"] = dict(
        files_checked=sum(match_counts.values()), files_matching_exactly_one_input=match_counts.get(1, 0),
        files_matching_none=match_counts.get(0, 0), files_matching_several=sum(v for k_, v in match_counts.items()
                                                                               if k_ > 1),
        targets_cover_keys_1_to_10=sorted(target_keys) == list(range(1, 11)),
        kat_keys_set=sorted(set(kat_keys)), kat_keys_distinct=len(set(kat_keys)) == len(kat_keys),
        full_text_equal_compiler_emission=text_equal,
        note="matching done in memory; no file-ID -> key mapping written")

    # ---------------- T4 functional dependence over (G', Q)
    gens = [p for p in H.POINTS[1:]]
    comp = {}
    errors = 0
    for Gp_ in gens:
        for Q in gens:
            try:
                res = base_mod.compile_public(7, 2, 6, Gp_, Q)
            except Exception as ex:  # noqa: BLE001
                errors += 1
                log.append("T4 error %s %s: %r" % (Gp_, Q, ex))
                continue
            comp[(Gp_, Q)] = res
    # split ops of each compile into the 8 stage blocks via the stage hashes/tables recorded by the compiler
    a_part = collections.defaultdict(set)
    b_tab = collections.defaultdict(set)
    b_ops = collections.defaultdict(set)
    plc = collections.defaultdict(set)
    ec_ok = 0
    dom_ok = 0
    for (Gp_, Q), res in comp.items():
        st = res["stages"]
        a_sig = json.dumps([(s_["table"], s_["domain"], s_["ops_sha256"]) for s_ in st[:4]] +
                           [res["register_qubits"]])
        a_part[Gp_].add(a_sig)
        b_tab[Q].add(json.dumps([s_["table"] for s_ in st[4:]]))
        b_ops[(Q, tuple(res["register_qubits"]))].add(json.dumps([s_["ops_sha256"] for s_ in st[4:]]))
        plc[Gp_].add(tuple(res["register_qubits"]))
        ca, cb = H.stage_constants(Gp_, Q)
        ec_ok += int([s_["table"] for s_ in st] == [H.translation(c) for c in ca + cb])
        # domains used: either 'full' or the own reachable domain
        dom_ok += int(all(s_["domain"] == "full" or s_["domain"] == ",".join(map(str, H.a_domain(i, Gp_)))
                          for i, s_ in enumerate(st[:4])))
    # also check that the assembled ops equal the template + library blocks: done in h1_b_blocks for delivered files
    out["T4_functional_dependence"] = dict(
        compiles=len(comp), errors=errors,
        a_part_function_of_G_only=all(len(v) == 1 for v in a_part.values()),
        placement_function_of_G_only=all(len(v) == 1 for v in plc.values()),
        b_tables_function_of_Q_only=all(len(v) == 1 for v in b_tab.values()),
        b_ops_function_of_Q_and_placement_only=all(len(v) == 1 for v in b_ops.values()),
        tables_equal_own_EC=ec_ok, domains_equal_own_reachable_sets=dom_ok,
        distinct_placements_over_generators=sorted(set(p for v in plc.values() for p in v)))
    # b-stage blocks for the delivered G: also invariant when G' changes but placement stays the same
    # (covered by b_ops_function_of_Q_and_placement_only)

    # ---------------- T5 static audit
    src = open(COMP).read()
    tree = ast.parse(src)
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                     {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
    names = collections.Counter(n.id for n in ast.walk(tree) if isinstance(n, ast.Name))
    attrs = collections.Counter(n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute))
    funcs = sorted(n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))
    args = sorted({a.arg for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) for a in n.args.args})
    calls = collections.Counter()
    pow_calls = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            nm = n.func.id if isinstance(n.func, ast.Name) else (n.func.attr if isinstance(n.func, ast.Attribute)
                                                                  else "?")
            calls[nm] += 1
            if nm == "pow":
                pow_calls.append(ast.unparse(n))
    susp_pat = ("dlog", "log", "scalar", "mul", "solve", "discrete", "order", "secret")
    ident = set(names) | set(attrs) | set(funcs) | set(args)
    suspicious = sorted(i for i in ident if any(p in i.lower() for p in susp_pat) or i in ("d", "k", "key"))
    str_consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    paths_in_strings = sorted({s_ for s_ in str_consts if "/" in s_ and len(s_) < 200 and "\n" not in s_})
    out["T5_static"] = dict(imports=imports, functions=funcs, function_args=args, suspicious_identifiers=suspicious,
                            open_calls=calls.get("open", 0), pow_calls=pow_calls,
                            int_calls=calls.get("int", 0), float_calls=calls.get("float", 0),
                            str_calls=calls.get("str", 0), path_like_string_constants=paths_in_strings,
                            mentions_other_tracks=[s_ for s_ in ("w1a", "w1c", "w4_", "w5_", "w6", "r1_qasm", "dmsim",
                                                                 "w2_decoder") if s_ in src],
                            library_pin_in_source=PIN_LIB in src)
    # library content audit: no coordinates / multiples / names
    lib = json.load(open(LIBF))
    fields = collections.Counter()
    for tk, slot in lib["entries"].items():
        for dk, plcs in slot.items():
            for pk, e in plcs.items():
                fields.update(e.keys())
    libtxt = open(LIBF).read()
    out["T5_library"] = dict(entry_fields=dict(fields), n_tables=len(lib["entries"]),
                             has_bracket_k_G=("]G" in libtxt) or ("[k]" in libtxt),
                             has_point_field=any(f in fields for f in ("point", "constant", "name", "k", "key",
                                                                       "multiple", "stage")),
                             top_level_keys=sorted(lib.keys()))
    out["pins"]["compiler_unchanged_after"] = sha(COMP) == sha_comp0
    out["pins"]["library_unchanged_after"] = sha(LIBF) == sha_lib0
    out["log"] = log
    out["runtime_s"] = round(time.time() - t0, 1)
    with open(os.path.join(HERE, "out", "h1_a_trace.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps({k_: v for k_, v in out.items() if k_ not in ("T1_detail_base_a_only",)}, indent=1,
                     default=str))
    print(json.dumps(out["T1_detail_base_a_only"], indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
