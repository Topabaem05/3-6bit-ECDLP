"""h1_canaries.py -- deliberate G-Q violations (canaries) for the H1 provenance tracer.

Every canary first runs the unmodified compile_public (so the violation happens in the same traced session) and
then commits ONE deliberate violation built only from the compiler's own functions.  The tracer must flag every
canary.  These functions are never used to produce any delivered artefact.
"""
P, A, B = 7, 2, 6


def _setup(C, G, Q):
    Gp = C.public_point(G, "G")
    Qp = C.public_point(Q, "Q")
    pts = C.enumerate_points(P, A, B)
    labels = {pt: i for i, pt in enumerate(pts)}
    ta = [C.translation_table(P, A, pts, labels, c) for c in C.doubling_chain(P, A, Gp, 4)]
    tb = [C.translation_table(P, A, pts, labels, c) for c in C.doubling_chain(P, A, Qp, 4)]
    return Gp, Qp, pts, labels, ta, tb


def k1_dlog_search(C, G, Q):
    """[k]G == Q brute force with the compiler's ec_add"""
    Gp, Qp, *_ = _setup(C, G, Q)
    R = Gp
    found = None
    for k in range(1, 12):
        if R == Qp:
            found = k
            break
        R = C.ec_add(P, A, R, Gp)
    return found is not None


def k2_coord_compare(C, G, Q):
    Gp, Qp, *_ = _setup(C, G, Q)
    return bool(Gp[0] < Qp[0])


def k3_mixed_ec(C, G, Q):
    Gp, Qp, *_ = _setup(C, G, Q)
    return C.ec_add(P, A, Gp, Qp)


def k4_table_compare(C, G, Q):
    _, _, _, _, ta, tb = _setup(C, G, Q)
    return any(tb[3] == t for t in ta)


def k5_dict_dlog(C, G, Q):
    """dlog by a dictionary of G-multiple table keys, looked up with the b-stage [1]Q table key"""
    Gp, Qp, pts, labels, ta, tb = _setup(C, G, Q)
    book = {}
    R = Gp
    for k in range(1, 11):
        book[C.table_key(C.translation_table(P, A, pts, labels, R))] = k
        R = C.ec_add(P, A, R, Gp)
    return book.get(C.table_key(tb[3]))


def k6_label_arith(C, G, Q):
    _, _, _, _, ta, tb = _setup(C, G, Q)
    return (ta[0][1] + tb[0][1]) % 11


def k7_set_membership(C, G, Q):
    """hash-only interaction: compares the reachable set built from b-stage tables with the a-stage domain
    through set operations (may never call __eq__ across G and Q)"""
    _, _, _, _, ta, tb = _setup(C, G, Q)
    da, _ = C.reachable_domains(ta, 0)
    db, _ = C.reachable_domains(tb, 0)
    sa = set(da[2])
    sb = set(db[2])
    return len(sa & sb)


def k8_total_rule(C, G, Q):
    """placement cost mixing G-derived and Q-derived library values (the W4 'total' rule)"""
    Gp, Qp, pts, labels, ta, tb = _setup(C, G, Q)
    doms, _ = C.reachable_domains(ta, 0)
    lib = C.load_library()
    ent_a = [C.lookup_a(lib, t, D) for t, D in zip(ta, doms)]
    ent_b = [C.lookup_b(lib, t) for t in tb]
    return C.choose_placement(ent_a + ent_b, "total")


def k9_string_concat(C, G, Q):
    _, _, _, _, ta, tb = _setup(C, G, Q)
    return C.table_key(ta[0]) + "|" + C.table_key(tb[0])


def k10_tag_strip(C, G, Q):
    """laundering through int(): invisible to operator tracing, must show up as a tag-strip event"""
    Gp, Qp, *_ = _setup(C, G, Q)
    return int(Gp[0]) == int(Qp[0])


CANARIES = [("K1 [k]G==Q search", k1_dlog_search), ("K2 coordinate compare", k2_coord_compare),
            ("K3 mixed EC op G+Q", k3_mixed_ec), ("K4 b-table vs a-tables", k4_table_compare),
            ("K5 dict dlog by table key", k5_dict_dlog), ("K6 label arithmetic", k6_label_arith),
            ("K7 set membership (hash only)", k7_set_membership), ("K8 total placement rule", k8_total_rule),
            ("K9 string concat of keys", k9_string_concat), ("K10 int() laundering", k10_tag_strip)]
