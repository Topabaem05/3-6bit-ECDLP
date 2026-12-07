"""s1_make_prereg_v3.py -- R6 / X2 (w9_rules3): build and freeze prereg_rule_s_v3.json = frozen v2 + explicit D0 tie rule.

MILESTONE_H decision H-D4: "rule S pre-registration v3 = v2, plus the D0 key-tie rule: keys whose D0 profile log-likelihood
is within relative 1e-9 of the best count as tied; choose the smallest key."

What this script does (no target data exist; nothing here depends on data):
  1. reads the frozen v2 file (path given on the command line or the default sibling path) and checks its sha256
     against the registered value d1dcf0c4...6e23;
  2. copies every v2 field, keeps the v2 "rule" dict byte-for-byte in meaning (alpha, statistic, theta grid,
     visibilities of both designs, split, independence components) and ADDS only:
       rule.independence.d0_key_selection   (the tie rule, normative)
       rule.independence.eta_solver         (the v2 profile-eta solver constants, made explicit; unchanged)
       rule.geometry                        (r = 11, (m_a, m_b) = (4, 4), cell index; unchanged)
       rule.reference_marginals             (the ideal marginals used for smoothing; unchanged formula)
  3. writes prereg_rule_s_v3.json and prereg_rule_s_v3.sha256 next to this script.  Refuses to overwrite an existing
     frozen file whose content differs (a different rule needs a new version number).
The v2 files in w6_rigorous/ are only read, never modified.

Run: /Users/topamini/code/양자연구/.venv/bin/python -I s1_make_prereg_v3.py [path/to/prereg_rule_s.json]
"""
import copy
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2_DEFAULT = os.path.join(os.path.dirname(HERE), "w6_rigorous", "prereg_rule_s.json")
V2_SHA = "d1dcf0c489c1d350adbe31343c98b2a3766078413db82e9d5dd5a7a2c4b06e23"
V2_RULE_CANON = "3af22ac6eb62b297f0bcae0a109b9548218d1b06987c0ac4d533e11852bca82e"
V2_RULE_S_PY_SHA = "208a8f43c2a808ff8d11b500fc5ec7b4ec0d9ebb50a26efff2cc6c026b045dfe"
OUT = os.path.join(HERE, "prereg_rule_s_v3.json")
OUT_SHA = os.path.join(HERE, "prereg_rule_s_v3.sha256")


def sha_file(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def canonical_sha256(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main():
    v2_path = sys.argv[1] if len(sys.argv) > 1 else V2_DEFAULT
    s = sha_file(v2_path)
    if s != V2_SHA:
        raise SystemExit(f"v2 prereg sha256 mismatch: {s}")
    with open(v2_path) as fh:
        v2 = json.load(fh)
    if canonical_sha256(v2["rule"]) != V2_RULE_CANON:
        raise SystemExit("v2 rule canonical sha256 mismatch")

    v3 = copy.deepcopy(v2)
    rule = v3["rule"]
    rule["independence"]["d0_key_selection"] = {
        "applies_to": "every 'fitted_single' independence component (both v2 components)",
        "statistic": "L_j = profile log-likelihood of candidate key j on the D0 counts (eta profiled over [0, 1] with the "
                     "solver in eta_solver), j = 1..10, computed exactly as in v2",
        "tie_rel_tol": 1e-9,
        "tolerance": "tol = tie_rel_tol * max(1, |L_max|),  L_max = max_j L_j",
        "tied_set": "T = { j : L_j >= L_max - tol }",
        "choice": "smallest key in T (the chosen key's profiled eta is used in Qhat)",
        "note": "Replaces the unregistered v2 behaviour (numpy argmax on floating-point values).  The two differ only "
                "when T has two or more keys and the v2 argmax is not the smallest of them.  |L_max| < 1 happens only "
                "for n0 = 0 (all L_j = 0, all tied, key 1), so the max(1, .) floor never changes a choice.",
    }
    rule["independence"]["eta_solver"] = {
        "method": "safeguarded Newton on the concave profile score with bisection fallback, start 0.5, bracket [0, 1]; "
                  "eta = 0 if the score at 0 is <= 0, eta = 1 if the score at 1 is >= 0",
        "iters": 40,
        "note": "explicit statement of the v2 solver (rule_s.py RuleS.profile_eta, iters = 40); unchanged",
    }
    rule["geometry"] = {"r": 11, "ma": 4, "mb": 4, "keys": list(range(1, 11)),
                        "cell_index": "x = 16*u + v, u = sum ca[i] 2^i, v = sum cb[i] 2^i"}
    rule["reference_marginals"] = {
        "what": "smoothing reference of the 'product_d0' background (smooth_reference = ideal_marginals)",
        "formula": "marginals of the ideal law P(u, v | 1) = (1/r) sum_k F_16(k/r - u/16) F_16(k/r - v/16), "
                   "F_M(x) = (sin(pi M x) / (M sin(pi x)))^2 (W2 decoder.ideal_joint; key-independent marginals)",
        "implementation": "vendored verbatim as the pure functions fejer() / ideal_joint() in rule_s_v3.py",
    }

    v3["version"] = 3
    v3["name"] = "rule S v3 (R6/X2 w9_rules3), frozen 2026-12-07 = v2 (amendment 1) + explicit D0 key-tie rule"
    v3["frozen_date"] = "2026-12-07"
    v3["note"] = ("Fixed from SIMULATION ONLY; no target data exist. v3 changes nothing in v2 except the D0 key-tie rule "
                  "(MILESTONE_H H-D4) and explicit statements of constants that v2 fixed implicitly in code (eta solver, "
                  "geometry, reference marginals). Any change of any field is a different rule and needs a new "
                  "registration.")
    v3["v3_amendment"] = {
        "date": "2026-12-07",
        "decision": "MILESTONE_H H-D4 (auto-approved by the orchestrator under the user's standing instruction)",
        "reason": "V-proof (verification/v_proof/RESULTS.md section 2) found that the D0 key-tie handling was not "
                  "registered; v2 used numpy argmax on floating-point values, so log E_I differed between "
                  "implementations on exact-tie tables (up to 8.4 nats at N <= 16). V-eval2 (VERIFICATION.md section 1) "
                  "used 'relative 1e-9, smallest key' and differed from v2 by <= 0.015 nats on two x2.5 tables. "
                  "No decision differed. Validity is unchanged: any D0-only selection keeps THEOREM.md Theorem 3 "
                  "(proof: THEOREM_v4.md section 1).",
        "changed_fields": ["rule.independence.d0_key_selection (new, normative)",
                           "rule.independence.eta_solver (explicit, unchanged)",
                           "rule.geometry (explicit, unchanged)",
                           "rule.reference_marginals (explicit, unchanged)",
                           "version, name, frozen_date, note, v3_amendment, base, rule_canonical_sha256"],
        "unchanged": ["alpha1", "alpha2", "statistic", "theta_grid", "designs (H-direct and L-direct visibilities)",
                      "independence.split", "independence.components"],
        "before_any_data": True,
    }
    v3["base"] = {"v2_file": "w6_rigorous/prereg_rule_s.json", "v2_file_sha256": V2_SHA,
                  "v2_rule_canonical_sha256": V2_RULE_CANON, "v2_rule_s_py_sha256": V2_RULE_S_PY_SHA}
    v3["implementation"] = {
        "module": "rule_s_v3.py (same directory)",
        "pinning": "rule_s_v3.py embeds the sha256 of this file and refuses to load any other file unless the caller "
                   "passes the matching expected sha256. The sha256 of rule_s_v3.py itself is written to "
                   "rule_s_v3.sha256 after it is final (it cannot be inside this file without a circular reference); "
                   "campaign_v4.json must pin both."}
    v3["rule_canonical_sha256"] = canonical_sha256(rule)

    text = json.dumps(v3, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    if os.path.exists(OUT):
        with open(OUT) as fh:
            old = fh.read()
        if old != text:
            raise SystemExit("prereg_rule_s_v3.json already frozen with different content; refusing to overwrite")
        print("already frozen, identical content")
    else:
        with open(OUT, "w") as fh:
            fh.write(text)
    sha = sha_file(OUT)
    line = f"{sha}  prereg_rule_s_v3.json\n"
    if os.path.exists(OUT_SHA):
        with open(OUT_SHA) as fh:
            if fh.read() != line:
                raise SystemExit("prereg_rule_s_v3.sha256 differs from the frozen file")
    else:
        with open(OUT_SHA, "w") as fh:
            fh.write(line)
    print("prereg_rule_s_v3.json sha256", sha)
    print("rule canonical sha256", v3["rule_canonical_sha256"])
    print("v2 sha256 (unchanged)", sha_file(v2_path))


if __name__ == "__main__":
    main()
