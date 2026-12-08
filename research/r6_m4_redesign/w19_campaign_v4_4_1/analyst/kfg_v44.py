"""kfg_v44.py -- KF-G v4.4: SPLIT-FREE, ROW-ORDER-INVARIANT general-alternative independence e-value on the key-free
control (campaign v4.4, defects C7 + C8).  ANALYST-SIDE DECISION CODE (pinned by sha256 in the v4.4 registration).
Standard library + numpy ONLY (math.lgamma; no scipy; H6 analyst isolation).  No absolute path, no key, no circuit, no
law: the input is one table of per-shot cells x = 16 u + v.

The statistic is a function of the FULL-N count table c in Z_{>=0}^{256} (c(x) = #{t : x_t = 16 u + v}) ONLY.  No row is
split, so log E is bit-identical under any sorting, reversal or shuffling of the rows.

Components.  For a pair (Pu, Pv) of fixed PARTITIONS of {0..15} (u side and v side; names below) the coarse table
c~ = c pushed forward through (Pu(u), Pv(v)) has Gu x Gv cells.  If u and v are independent then Pu(u) and Pv(v) are
independent, so the product-law null is preserved by coarsening.  Fix the reference law pi_ref = (1 - eps) L_KF + eps/256
(noiseless KF law L_KF(u, v) = 1[u = 0] G(v), G(v) proportional to F_16(1/32 - v/16)) pushed forward to the coarse
cells, and alpha~ = s pi~_ref (Prod-directed shrinkage: the pre-registered fixed prior is a PRODUCT-FREE smoothed
noiseless law, never an empirical marginal).  The exchangeable Dirichlet-multinomial probability of the ordered
coarse sequence is
      Q(x~_1..x~_N) = Gamma(A0)/Gamma(N + A0) * prod_g Gamma(c~(g) + alpha~_g)/Gamma(alpha~_g),   A0 = sum_g alpha~_g,
a genuine probability law on the sequences (fixed before the data).  With the product MLE of the coarse table
      M(c~) = prod_a (ca~(a)/N)^ca~(a) * prod_b (cb~(b)/N)^cb~(b)
the component e-value is E_k = Q_k / M_k and the KF-G e-value is the EQUAL-WEIGHT mixture
      E = (1/|K|) sum_k E_k,   K = PARTITIONS x PARTITIONS (36 pairs, the pair (id, id) is the full 256-cell table).
Validity (exact, fixed N, any N >= 1, no split): under ANY i.i.d. product law P0 = p_a x p_b of the N rows, the coarse
rows are i.i.d. from a product law P0~ and M_k >= P0~ pointwise (the product MLE maximises the product likelihood), so
E_{P0}[E_k] <= sum_x~ Q_k(x~) = 1 by Tonelli, hence E_{P0}[E] <= 1 and P(log E >= ln(1/alpha_KF)) <= alpha_KF (Markov).
The delivered KF's noisy law is not exactly a product law (MI ~ 1e-6 nats/shot), so the false-STOP rate under honest
noise is a Monte Carlo statement (integrate/tools/kfg_eval.py).
Use: BLOCKING ONLY.  Job A: alarm -> gate STOP.  Job B: alarm on the KF replica -> Job B INVALID.
"""
from __future__ import annotations

import math

import numpy as np

KFG_FORMAT = "r6-kfg/2"
METHOD = "exchangeable_dm"
ALPHA_KF = 1e-3
NCELL = 256
EPS_REF = 0.10            # smoothing of the reference law toward uniform (sensitivity: 0.05 .. 0.20, kfg_eval.py)
S_CONC = 16.0             # Dirichlet concentration A0 = s (sensitivity: 4 .. 256, kfg_eval.py)
PARTITION_NAMES = ("id", "h1", "h2", "h3", "l1", "l2")


def partition(name):
    """map {0..15} -> group index."""
    u = np.arange(16)
    f = {"id": u, "h1": u >> 1, "h2": u >> 2, "h3": u >> 3, "l1": u & 1, "l2": u & 3}
    return f[name]


def threshold(alpha=ALPHA_KF):
    return math.log(1.0 / float(alpha))


def _fejer16(x):
    f = x - round(x)
    if abs(f) < 1e-13:
        return 1.0
    return (math.sin(math.pi * 16 * f) / (16 * math.sin(math.pi * f))) ** 2


def noiseless_kf_law():
    """L_KF(u, v) = 1[u = 0] G(v), G(v) = F_16(1/32 - v/16) / sum_v F_16(1/32 - v/16);  (16, 16)."""
    g = np.array([_fejer16(1.0 / 32 - v / 16.0) for v in range(16)])
    L = np.zeros((16, 16))
    L[0, :] = g / g.sum()
    return L


def reference_law(eps=EPS_REF):
    """pi_ref = (1 - eps) L_KF + eps / 256, shape (16, 16)."""
    return (1.0 - float(eps)) * noiseless_kf_law() + float(eps) / NCELL


def _onehot(g):
    G = int(g.max()) + 1
    M = np.zeros((16, G))
    M[np.arange(16), g] = 1.0
    return M


def components(eps=EPS_REF, s=S_CONC, names=PARTITION_NAMES):
    """list of dict(pu, pv, Mu (16,Gu), Mv (16,Gv), alpha (Gu*Gv,))."""
    ref = reference_law(eps)
    out = []
    for pu in names:
        Mu = _onehot(partition(pu))
        for pv in names:
            Mv = _onehot(partition(pv))
            alpha = float(s) * (Mu.T @ ref @ Mv).ravel()
            out.append(dict(pu=pu, pv=pv, Mu=Mu, Mv=Mv, alpha=alpha))
    return out


def counts_from_cells(cells):
    x = np.asarray(cells, dtype=np.int64).ravel()
    if x.size and (x.min() < 0 or x.max() >= NCELL):
        raise ValueError("cell outside 0..255")
    return np.bincount(x, minlength=NCELL).astype(np.int64)


_lgamma_v = np.frompyfunc(math.lgamma, 1, 1)


def lgamma_np(a):
    """math.lgamma on an array (float64); the analyst path always uses this."""
    return _lgamma_v(np.asarray(a, dtype=float)).astype(float)


def _xlx(c, n):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(c > 0, c * (np.log(np.where(c > 0, c, 1)) - np.log(n[:, None])), 0.0).sum(1)


def _logmeanexp(a):
    m = a.max(1)
    return m + np.log(np.exp(a - m[:, None]).mean(1))


def component_log_e(c, comp, lg=lgamma_np):
    """log E_k (T,) of one component; c (T, 256) full-N counts."""
    C = c.reshape(len(c), 16, 16)
    Ct = np.einsum("ua,tuv,vb->tab", comp["Mu"], C, comp["Mv"])            # (T, Gu, Gv) coarse counts
    n = c.sum(1)
    alpha = comp["alpha"]
    A0 = float(alpha.sum())
    flat = Ct.reshape(len(c), -1)
    logq = lg(np.full(len(c), A0)) - lg(n + A0) + (lg(flat + alpha[None, :]) - lg(alpha)[None, :]).sum(1)
    den = _xlx(Ct.sum(2), n) + _xlx(Ct.sum(1), n)
    return logq - den


def kfg_log_e(c, comps=None, lg=lgamma_np):
    """counts (T, 256) (or (256,)) -> log E (T,) of the equal-weight mixture over all components.  `lg` may be
    replaced by scipy.special.gammaln in SIMULATIONS (the analyst path uses math.lgamma)."""
    c = np.atleast_2d(np.asarray(c, dtype=float))
    comps = components() if comps is None else comps
    L = np.stack([component_log_e(c, k, lg) for k in comps], axis=1)
    return _logmeanexp(L)


def kfg_table(cells, alpha=ALPHA_KF):
    """KF-G verdict of one KF table (row order is irrelevant)."""
    c = counts_from_cells(cells)
    le = float(kfg_log_e(c)[0])
    thr = threshold(alpha)
    return dict(format=KFG_FORMAT, method=METHOD, N=int(c.sum()), log_E=le, threshold=thr, alpha_KF=float(alpha),
                alarm=bool(le >= thr), eps_ref=EPS_REF, s_conc=S_CONC, partitions=list(PARTITION_NAMES))
