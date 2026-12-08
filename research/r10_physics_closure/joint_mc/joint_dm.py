"""Fast vectorized 4-axis simultaneous branch density-matrix simulator.

Combines all four R9 physics axes simultaneously on 5-qubit dynamic circuits:
  1. Device heterogeneity (H8 / H9s): per-qubit T1, T2, e1, e01, e10, per-edge e2.
  2. Always-on ZZ & driven crosstalk (XT): internal edge ZZ, external heavy-hex
     spectator excitations (zz_spec_khz, p_th), measurement-induced dephasing
     (p_md, p_md_far), neighbor readout crosstalk (kappa), incoherent spillover
     (spill_c), and coherent drive phase (drive_phase).
  3. Coherent errors (OR / CP / RB): 1Q pulse over-rotations eps_sx, eps_x,
     CZ conditional phase phi_cz, and readout-basis tilt theta_ro (y or x axis).
  4. Drift & detuning: per-qubit T1q, T2q, coherent Z detuning det, asymmetric
     readout overrides (e01, e10), and computational-basis initialization.

Uses an optional C99 kernel (compiled once into tempfile.gettempdir() if `cc` is
available, with pure-NumPy fallback) operating on contiguous (B, 32, 32) branch
arrays, precompiled circuit schedule tapes, unitary-diagonal lazy flushing, and
fused multi-edge ZZ phase updates. Matches dmsim.BranchDM, HBranchDM,
CohBranchDM, XtBranchDM, DriftDM, and unoptimized 4-axis composition to <= 1e-12.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
R = ROOT / "research"
for _p in (
    R / "r1_qasm_audit",
    R / "r6_m4_redesign/kf_gap/physics",
    R / "r9_robustness/crosstalk",
    R / "r9_robustness/coherent",
    R / "r9_robustness/drift",
    R / "r9_robustness/hetero",
):
    _sp = str(_p)
    if _sp not in sys.path:
        sys.path.insert(0, _sp)

import dmsim  # noqa: E402
import r1lib  # noqa: E402
import physlib  # noqa: E402
import xtlib  # noqa: E402
import cohlib  # noqa: E402
import driftlib  # noqa: E402
import hlib  # noqa: E402

NQ = 5
T5_EDGES = tuple(xtlib.T5_EDGES)
EDGE_IDX = {e: i for i, e in enumerate(T5_EDGES)}
NEIGH = xtlib.NEIGH
NEIGH_CZ = {(a, b): tuple(sorted((set(NEIGH[a]) | set(NEIGH[b])) - {a, b})) for a in range(NQ) for b in range(NQ) if a != b}
ID4 = np.eye(4, dtype=complex)
IDX32 = np.arange(32)
ZZ_MASKS = tuple((((IDX32 >> a) & 1) & ((IDX32 >> b) & 1)).astype(float) for a, b in T5_EDGES)
Z_MASKS = tuple(((IDX32 >> q) & 1).astype(float) for q in range(NQ))
REC2CELL = np.array([16 * (r & 15) + (r >> 4) for r in range(256)], dtype=np.int64)

# B-last fallback permutations for pure-NumPy mode
def _ax_last(q: int) -> tuple[int, int]:
    return (4 - q), 5 + (4 - q)

HL = tuple((1 << (4 - q), 1 << q) for q in range(NQ))
PERM1 = []
for _q in range(NQ):
    _ar, _ac = _ax_last(_q)
    _rest = [i for i in range(11) if i not in (_ar, _ac)]
    _p = [_ar, _ac] + _rest
    PERM1.append((_p, np.argsort(_p).tolist()))

PERM2 = {}
for _a in range(NQ):
    for _b in range(NQ):
        if _a == _b:
            continue
        _ara, _aca = _ax_last(_a)
        _arb, _acb = _ax_last(_b)
        _rest = [i for i in range(11) if i not in (_ara, _arb, _aca, _acb)]
        _p = [_ara, _arb, _aca, _acb] + _rest
        PERM2[(_a, _b)] = (_p, np.argsort(_p).tolist())

# Precomputed neighbor readout-crosstalk bit counts on 32-dim ket/bra basis
_NB_EXC_32 = np.zeros(32, dtype=float)
for _nq in physlib.NEIGHBOURS:
    _NB_EXC_32 += (IDX32 >> _nq) & 1
_NB_ROW_BF = _NB_EXC_32[None, :, None]
_NB_COL_BF = _NB_EXC_32[None, None, :]
_NB_ROW_BL = _NB_EXC_32[:, None, None]
_NB_COL_BL = _NB_EXC_32[None, :, None]

_SX_MAT = r1lib.op_matrix_1q(("sx", 0))
_X_MAT = r1lib.op_matrix_1q(("x", 0))


# ============================================================================================ Optional C99 Kernel
_C_SRC = r"""
#include <stdint.h>
#include <math.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static inline void cmul(double ar, double ai, double br, double bi, double *rr, double *ri) {
    *rr = ar * br - ai * bi;
    *ri = ar * bi + ai * br;
}

static int _tbl_inited = 0;
static int _TBL1[5][256][4];
static int _TBL2[4][64][16];
static int _TBL1_BL[5][256][4];
static int _TBL2_BL[4][64][16];
static const int _EDGE_A[4] = {0, 1, 1, 3};
static const int _EDGE_B[4] = {1, 2, 3, 4};
static double _ZZ_MASKS[4][32];

static void init_tables(void) {
    if (_tbl_inited) return;
    for (int q = 0; q < 5; ++q) {
        int step = 1 << q;
        int low_mask = step - 1;
        int base16[16];
        for (int i = 0; i < 16; ++i) {
            base16[i] = ((i >> q) << (q + 1)) | (i & low_mask);
        }
        int t = 0;
        for (int ik = 0; ik < 16; ++ik) {
            int k0 = base16[ik] * 32;
            int k1 = (base16[ik] + step) * 32;
            for (int ib = 0; ib < 16; ++ib) {
                int c0 = base16[ib], c1 = c0 + step;
                _TBL1_BL[q][t][0] = k0 + c0;
                _TBL1_BL[q][t][1] = k0 + c1;
                _TBL1_BL[q][t][2] = k1 + c0;
                _TBL1_BL[q][t][3] = k1 + c1;
                _TBL1[q][t][0] = (k0 + c0) * 2;
                _TBL1[q][t][1] = (k0 + c1) * 2;
                _TBL1[q][t][2] = (k1 + c0) * 2;
                _TBL1[q][t][3] = (k1 + c1) * 2;
                ++t;
            }
        }
    }
    for (int ei = 0; ei < 4; ++ei) {
        int a = _EDGE_A[ei], bq = _EDGE_B[ei];
        int others[3], oi = 0;
        for (int q = 0; q < 5; ++q) {
            if (q != a && q != bq) others[oi++] = q;
        }
        int base8[8];
        for (int i = 0; i < 8; ++i) {
            base8[i] = ((i & 1) << others[0]) | (((i >> 1) & 1) << others[1]) | (((i >> 2) & 1) << others[2]);
        }
        int off4[4] = {0, (1 << bq), (1 << a), (1 << a) | (1 << bq)};
        int t = 0;
        for (int ik = 0; ik < 8; ++ik) {
            int rk = base8[ik];
            for (int ib = 0; ib < 8; ++ib) {
                int rb = base8[ib];
                for (int m = 0; m < 4; ++m) {
                    int k = (rk | off4[m]) * 32;
                    for (int n = 0; n < 4; ++n) {
                        _TBL2_BL[ei][t][m * 4 + n] = k + (rb | off4[n]);
                        _TBL2[ei][t][m * 4 + n] = (k + (rb | off4[n])) * 2;
                    }
                }
                ++t;
            }
        }
        for (int k = 0; k < 32; ++k) {
            _ZZ_MASKS[ei][k] = (double)(((k >> a) & 1) & ((k >> bq) & 1));
        }
    }
    _tbl_inited = 1;
}

static inline void reset_id4(double *P) {
    memset(P, 0, 32 * sizeof(double));
    P[0] = 1.0; P[10] = 1.0; P[20] = 1.0; P[30] = 1.0;
}

static inline void mat4_mul_l(const double *S, double *P) {
    double out[32];
    for (int r = 0; r < 4; ++r) {
        for (int c = 0; c < 4; ++c) {
            double or_ = 0.0, oi_ = 0.0;
            for (int k = 0; k < 4; ++k) {
                double sr = S[r * 8 + 2 * k], si = S[r * 8 + 2 * k + 1];
                if (sr != 0.0 || si != 0.0) {
                    double pr = P[k * 8 + 2 * c], pi = P[k * 8 + 2 * c + 1];
                    or_ += sr * pr - si * pi;
                    oi_ += sr * pi + si * pr;
                }
            }
            out[r * 8 + 2 * c] = or_;
            out[r * 8 + 2 * c + 1] = oi_;
        }
    }
    memcpy(P, out, 32 * sizeof(double));
}

static inline void rz_pend_l(double theta, double *P) {
    double c = cos(theta), s = -sin(theta);
    // Row 1 *= (c + i*s), Row 2 *= (c - i*s)
    for (int j = 0; j < 4; ++j) {
        double r1 = P[8 + 2 * j], i1 = P[8 + 2 * j + 1];
        P[8 + 2 * j]     = c * r1 - s * i1;
        P[8 + 2 * j + 1] = c * i1 + s * r1;
        double r2 = P[16 + 2 * j], i2 = P[16 + 2 * j + 1];
        P[16 + 2 * j]     = c * r2 + s * i2;
        P[16 + 2 * j + 1] = c * i2 - s * r2;
    }
}

static inline void relax_sop4_c(double t, double T1, double T2, double det_hz, double *S) {
    memset(S, 0, 32 * sizeof(double));
    if (T1 < 0.0 && T2 < 0.0) {
        double th = 2.0 * M_PI * det_hz * t;
        double c = cos(th), s = -sin(th);
        S[0] = 1.0; S[10] = c; S[11] = s; S[20] = c; S[21] = -s; S[30] = 1.0;
        return;
    }
    double g = 1.0 - exp(-t / T1);
    double coh = exp(-t / T2);
    S[0] = 1.0; S[6] = g; S[30] = 1.0 - g;
    if (det_hz != 0.0) {
        double th = 2.0 * M_PI * det_hz * t;
        double c = cos(th), s = -sin(th);
        S[10] = coh * c; S[11] = coh * s;
        S[20] = coh * c; S[21] = -coh * s;
    } else {
        S[10] = coh; S[20] = coh;
    }
}

void app1_branches(double *R, const int64_t *bidx, int64_t nb, const double *S, int q) {
    init_tables();
    int nnz[4], cols[4][4];
    double sr_nz[4][4], si_nz[4][4];
    for (int r = 0; r < 4; ++r) {
        int c = 0;
        for (int col = 0; col < 4; ++col) {
            double sr = S[r * 8 + 2 * col], si = S[r * 8 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t bi = 0; bi < nb; ++bi) {
        double *Rb = R + bidx[bi] * 2048;
        for (int p_idx = 0; p_idx < 256; ++p_idx) {
            const int *idx = _TBL1[q][p_idx];
            double vr[4] = {Rb[idx[0]], Rb[idx[1]], Rb[idx[2]], Rb[idx[3]]};
            double vi[4] = {Rb[idx[0]+1], Rb[idx[1]+1], Rb[idx[2]+1], Rb[idx[3]+1]};
            for (int r = 0; r < 4; ++r) {
                int k = nnz[r];
                double or_ = 0.0, oi_ = 0.0;
                for (int j = 0; j < k; ++j) {
                    int col = cols[r][j];
                    double sr = sr_nz[r][j], si = si_nz[r][j];
                    or_ += sr * vr[col] - si * vi[col];
                    oi_ += sr * vi[col] + si * vr[col];
                }
                int p = idx[r];
                Rb[p] = or_; Rb[p + 1] = oi_;
            }
        }
    }
}

static inline void app1_all_c(double *R, int64_t B, const double *S, int q) {
    init_tables();
    int nnz[4], cols[4][4];
    double sr_nz[4][4], si_nz[4][4];
    for (int r = 0; r < 4; ++r) {
        int c = 0;
        for (int col = 0; col < 4; ++col) {
            double sr = S[r * 8 + 2 * col], si = S[r * 8 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t b = 0; b < B; ++b) {
        double *Rb = R + b * 2048;
        for (int p_idx = 0; p_idx < 256; ++p_idx) {
            const int *idx = _TBL1[q][p_idx];
            double vr[4] = {Rb[idx[0]], Rb[idx[1]], Rb[idx[2]], Rb[idx[3]]};
            double vi[4] = {Rb[idx[0]+1], Rb[idx[1]+1], Rb[idx[2]+1], Rb[idx[3]+1]};
            for (int r = 0; r < 4; ++r) {
                int k = nnz[r];
                double or_ = 0.0, oi_ = 0.0;
                for (int j = 0; j < k; ++j) {
                    int col = cols[r][j];
                    double sr = sr_nz[r][j], si = si_nz[r][j];
                    or_ += sr * vr[col] - si * vi[col];
                    oi_ += sr * vi[col] + si * vr[col];
                }
                int p = idx[r];
                Rb[p] = or_; Rb[p + 1] = oi_;
            }
        }
    }
}

void app1_diag(double *R, int64_t B, const double *d4, int q) {
    init_tables();
    double d0r = d4[0], d0i = d4[1], d1r = d4[2], d1i = d4[3];
    double d2r = d4[4], d2i = d4[5], d3r = d4[6], d3i = d4[7];
    for (int64_t b = 0; b < B; ++b) {
        double *Rb = R + b * 2048;
        for (int p_idx = 0; p_idx < 256; ++p_idx) {
            const int *idx = _TBL1[q][p_idx];
            int p0 = idx[0], p1 = idx[1], p2 = idx[2], p3 = idx[3];
            double x0r, x0i, x1r, x1i, x2r, x2i, x3r, x3i;
            cmul(d0r, d0i, Rb[p0], Rb[p0+1], &x0r, &x0i);
            cmul(d1r, d1i, Rb[p1], Rb[p1+1], &x1r, &x1i);
            cmul(d2r, d2i, Rb[p2], Rb[p2+1], &x2r, &x2i);
            cmul(d3r, d3i, Rb[p3], Rb[p3+1], &x3r, &x3i);
            Rb[p0] = x0r; Rb[p0+1] = x0i;
            Rb[p1] = x1r; Rb[p1+1] = x1i;
            Rb[p2] = x2r; Rb[p2+1] = x2i;
            Rb[p3] = x3r; Rb[p3+1] = x3i;
        }
    }
}

static inline void app2_edge_c(double *R, int64_t B, const double *S16, int ei) {
    init_tables();
    int nnz[16], cols[16][16];
    double sr_nz[16][16], si_nz[16][16];
    for (int r = 0; r < 16; ++r) {
        int c = 0;
        for (int col = 0; col < 16; ++col) {
            double sr = S16[r * 32 + 2 * col], si = S16[r * 32 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t br = 0; br < B; ++br) {
        double *Rb = R + br * 2048;
        for (int p_idx = 0; p_idx < 64; ++p_idx) {
            const int *idx = _TBL2[ei][p_idx];
            double vr[16], vi[16];
            for (int m = 0; m < 16; ++m) {
                int p = idx[m]; vr[m] = Rb[p]; vi[m] = Rb[p + 1];
            }
            for (int row = 0; row < 16; ++row) {
                int k = nnz[row];
                double or_ = 0.0, oi_ = 0.0;
                for (int j = 0; j < k; ++j) {
                    int col = cols[row][j];
                    double sr = sr_nz[row][j], si = si_nz[row][j];
                    or_ += sr * vr[col] - si * vi[col];
                    oi_ += sr * vi[col] + si * vr[col];
                }
                int p = idx[row];
                Rb[p] = or_; Rb[p + 1] = oi_;
            }
        }
    }
}

void app2_all(double *R, int64_t B, const double *S16, int a, int bq) {
    init_tables();
    int ei = -1;
    for (int i = 0; i < 4; ++i) {
        if (_EDGE_A[i] == a && _EDGE_B[i] == bq) { ei = i; break; }
    }
    if (ei >= 0) {
        app2_edge_c(R, B, S16, ei);
        return;
    }
    int others[3], oi = 0;
    for (int q = 0; q < 5; ++q) {
        if (q != a && q != bq) others[oi++] = q;
    }
    int base8[8];
    for (int i = 0; i < 8; ++i) {
        base8[i] = ((i & 1) << others[0]) | (((i >> 1) & 1) << others[1]) | (((i >> 2) & 1) << others[2]);
    }
    int off4[4] = {0, (1 << bq), (1 << a), (1 << a) | (1 << bq)};
    int tbl[64][16];
    int t = 0;
    for (int ik = 0; ik < 8; ++ik) {
        int rk = base8[ik];
        for (int ib = 0; ib < 8; ++ib) {
            int rb = base8[ib];
            for (int m = 0; m < 4; ++m) {
                int k = (rk | off4[m]) * 32;
                for (int n = 0; n < 4; ++n) {
                    tbl[t][m * 4 + n] = (k + (rb | off4[n])) * 2;
                }
            }
            ++t;
        }
    }
    int nnz[16], cols[16][16];
    double sr_nz[16][16], si_nz[16][16];
    for (int r = 0; r < 16; ++r) {
        int c = 0;
        for (int col = 0; col < 16; ++col) {
            double sr = S16[r * 32 + 2 * col], si = S16[r * 32 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t br = 0; br < B; ++br) {
        double *Rb = R + br * 2048;
        for (int p_idx = 0; p_idx < 64; ++p_idx) {
            const int *idx = tbl[p_idx];
            double vr[16], vi[16];
            for (int m = 0; m < 16; ++m) {
                int p = idx[m]; vr[m] = Rb[p]; vi[m] = Rb[p + 1];
            }
            for (int row = 0; row < 16; ++row) {
                int k = nnz[row];
                double or_ = 0.0, oi_ = 0.0;
                for (int j = 0; j < k; ++j) {
                    int col = cols[row][j];
                    double sr = sr_nz[row][j], si = si_nz[row][j];
                    or_ += sr * vr[col] - si * vi[col];
                    oi_ += sr * vi[col] + si * vr[col];
                }
                int p = idx[row];
                Rb[p] = or_; Rb[p + 1] = oi_;
            }
        }
    }
}

void zz_diag_all(double *R, int64_t B, const double *M) {
    for (int64_t b = 0; b < B; ++b) {
        double *Rb = R + b * 2048;
        for (int i = 0; i < 2048; i += 2) {
            double mr = M[i], mi = M[i + 1];
            double rr = Rb[i], ri = Rb[i + 1];
            Rb[i] = mr * rr - mi * ri;
            Rb[i + 1] = mr * ri + mi * rr;
        }
    }
}

static inline void flush_c(double *R, int64_t B, int q, double *pend, int *dirty, int *is_diag) {
    if (!dirty[q]) return;
    double *Pq = pend + q * 32;
    if (is_diag[q]) {
        double d4[8] = {Pq[0], Pq[1], Pq[10], Pq[11], Pq[20], Pq[21], Pq[30], Pq[31]};
        app1_diag(R, B, d4, q);
    } else {
        app1_all_c(R, B, Pq, q);
    }
    reset_id4(Pq);
    dirty[q] = 0;
    is_diag[q] = 1;
}

static inline void idle_to_c(
    int q, double t, double *tm, double *pend, int *dirty, int *is_diag,
    int idle_relax, const double *T1, const double *T2, const double *det
) {
    double dt = t - tm[q];
    if (dt > 1e-15) {
        if (idle_relax || det[q] != 0.0) {
            if (!(T1[q] < 0.0 && det[q] == 0.0)) {
                double S[32];
                relax_sop4_c(dt, T1[q], T2[q], det[q], S);
                mat4_mul_l(S, pend + q * 32);
                dirty[q] = 1;
                is_diag[q] = 0;
            }
        }
        tm[q] = t;
    }
}

void run_segment_c(
    double *R, int64_t B,
    double *pend, int *dirty, int *is_diag, double *tm,
    int n_ops, const int *codes, const int *a1, const int *a2, const int *a3, const double *f1,
    const int *zz_ei, const double *zz_dt,
    const double *SX_SOP, const double *X_SOP, const double *CZN,
    const double *NB_SX, const int *has_nb_sx,
    const double *NB_X, const int *has_nb_x,
    const double *NB_CZ, const int *has_nb_cz,
    const int *neigh_idx, const int *neigh_len,
    const int *neigh_cz_idx, const int *neigh_cz_len,
    const double *T1, const double *T2, const double *det,
    const double *two_pi_rates, int has_zz,
    const double *zs_rad, int has_zs,
    double t1q, double t2q, int idle_relax, double spill_c
) {
    init_tables();
    for (int i = 0; i < n_ops; ++i) {
        int code = codes[i];
        if (code == 0) {
            int q = a1[i];
            rz_pend_l(f1[i], pend + q * 32);
            dirty[q] = 1;
        } else if (code == 1 || code == 2) {
            int q = a1[i];
            const double *S = (code == 1) ? (SX_SOP + q * 32) : (X_SOP + q * 32);
            mat4_mul_l(S, pend + q * 32);
            dirty[q] = 1;
            is_diag[q] = 0;
            tm[q] += t1q;
            int has_nb = (code == 1) ? has_nb_sx[q] : has_nb_x[q];
            if (has_nb) {
                const double *Snb = (code == 1) ? (NB_SX + q * 32) : (NB_X + q * 32);
                int nlen = neigh_len[q];
                for (int ni = 0; ni < nlen; ++ni) {
                    int r = neigh_idx[q * 4 + ni];
                    mat4_mul_l(Snb, pend + r * 32);
                    dirty[r] = 1;
                    if (spill_c > 0.0) is_diag[r] = 0;
                }
            }
        } else if (code == 3) {
            int a = a1[i], bq = a2[i], ei = a3[i];
            int ea = _EDGE_A[ei], eb = _EDGE_B[ei];
            double t0 = tm[a] > tm[bq] ? tm[a] : tm[bq];
            idle_to_c(a, t0, tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
            idle_to_c(bq, t0, tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
            const double *C = CZN + ei * 512;
            if (dirty[ea] || dirty[eb]) {
                const double *pa = pend + ea * 32;
                const double *pb = pend + eb * 32;
                double K16[512];
                for (int ka = 0; ka < 2; ++ka) {
                    for (int kb = 0; kb < 2; ++kb) {
                        for (int ba = 0; ba < 2; ++ba) {
                            int ra = 2 * ka + ba;
                            for (int bb = 0; bb < 2; ++bb) {
                                int rb = 2 * kb + bb;
                                int row = 8 * ka + 4 * kb + 2 * ba + bb;
                                for (int e = 0; e < 2; ++e) {
                                    for (int f = 0; f < 2; ++f) {
                                        for (int g = 0; g < 2; ++g) {
                                            int ca = 2 * e + g;
                                            double ar = pa[ra * 8 + 2 * ca], ai = pa[ra * 8 + 2 * ca + 1];
                                            if (ar == 0.0 && ai == 0.0) {
                                                for (int h = 0; h < 2; ++h) {
                                                    int col = 8 * e + 4 * f + 2 * g + h;
                                                    K16[row * 32 + 2 * col] = 0.0;
                                                    K16[row * 32 + 2 * col + 1] = 0.0;
                                                }
                                            } else {
                                                for (int h = 0; h < 2; ++h) {
                                                    int cb = 2 * f + h;
                                                    int col = 8 * e + 4 * f + 2 * g + h;
                                                    double br = pb[rb * 8 + 2 * cb], bi = pb[rb * 8 + 2 * cb + 1];
                                                    K16[row * 32 + 2 * col]     = ar * br - ai * bi;
                                                    K16[row * 32 + 2 * col + 1] = ar * bi + ai * br;
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                double S16[512];
                for (int r = 0; r < 16; ++r) {
                    for (int c = 0; c < 16; ++c) {
                        double or_ = 0.0, oi_ = 0.0;
                        for (int k = 0; k < 16; ++k) {
                            double kr = K16[k * 32 + 2 * c], ki = K16[k * 32 + 2 * c + 1];
                            if (kr != 0.0 || ki != 0.0) {
                                double cr = C[r * 32 + 2 * k], ci = C[r * 32 + 2 * k + 1];
                                or_ += cr * kr - ci * ki;
                                oi_ += cr * ki + ci * kr;
                            }
                        }
                        S16[r * 32 + 2 * c] = or_;
                        S16[r * 32 + 2 * c + 1] = oi_;
                    }
                }
                app2_edge_c(R, B, S16, ei);
            } else {
                app2_edge_c(R, B, C, ei);
            }
            reset_id4(pend + ea * 32);
            reset_id4(pend + eb * 32);
            dirty[ea] = 0; dirty[eb] = 0;
            is_diag[ea] = 1; is_diag[eb] = 1;
            tm[ea] = t0 + t2q; tm[eb] = t0 + t2q;
            if (has_nb_cz[ei]) {
                const double *Snb = NB_CZ + ei * 32;
                int nlen = neigh_cz_len[ei];
                for (int ni = 0; ni < nlen; ++ni) {
                    int r = neigh_cz_idx[ei * 4 + ni];
                    mat4_mul_l(Snb, pend + r * 32);
                    dirty[r] = 1;
                    if (spill_c > 0.0) is_diag[r] = 0;
                }
            }
        } else if (code == 4) {
            int zstart = a1[i], zlen = a2[i], qz = a3[i];
            if (has_zz && zlen > 0) {
                double acc[32];
                memset(acc, 0, sizeof(acc));
                int any = 0;
                for (int z = 0; z < zlen; ++z) {
                    int ei = zz_ei[zstart + z];
                    double dt = zz_dt[zstart + z];
                    double rate = two_pi_rates[ei];
                    if (rate != 0.0) {
                        int ea = _EDGE_A[ei], eb = _EDGE_B[ei];
                        if (dirty[ea] && !is_diag[ea]) flush_c(R, B, ea, pend, dirty, is_diag);
                        if (dirty[eb] && !is_diag[eb]) flush_c(R, B, eb, pend, dirty, is_diag);
                        double rd = rate * dt;
                        for (int k = 0; k < 32; ++k) acc[k] += rd * _ZZ_MASKS[ei][k];
                        any = 1;
                    }
                }
                if (any) {
                    double phr[32], phi[32];
                    for (int k = 0; k < 32; ++k) {
                        phr[k] = cos(-acc[k]);
                        phi[k] = sin(-acc[k]);
                    }
                    double Mr[1024], Mi[1024];
                    for (int k = 0; k < 32; ++k) {
                        for (int j = 0; j < 32; ++j) {
                            int p = k * 32 + j;
                            Mr[p] = phr[k] * phr[j] + phi[k] * phi[j];
                            Mi[p] = phi[k] * phr[j] - phr[k] * phi[j];
                        }
                    }
                    for (int64_t b = 0; b < B; ++b) {
                        double *Rb = R + b * 2048;
                        for (int idx = 0; idx < 1024; ++idx) {
                            double rr = Rb[2 * idx], ri = Rb[2 * idx + 1];
                            double mr = Mr[idx], mi = Mi[idx];
                            Rb[2 * idx]     = mr * rr - mi * ri;
                            Rb[2 * idx + 1] = mr * ri + mi * rr;
                        }
                    }
                }
            }
            if (has_zs && qz >= 0) {
                double rz = zs_rad[qz];
                if (rz != 0.0) {
                    rz_pend_l(-rz * f1[i], pend + qz * 32);
                    dirty[qz] = 1;
                }
            }
        } else if (code == 7) {
            int q = a1[i];
            idle_to_c(q, tm[q] + f1[i], tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
        }
    }
}

void app1_branches_blast(double *Rr, double *Ri, int64_t B, const int64_t *bidx, int64_t nb, const double *S, int q) {
    init_tables();
    int nnz[4], cols[4][4];
    double sr_nz[4][4], si_nz[4][4];
    for (int r = 0; r < 4; ++r) {
        int c = 0;
        for (int col = 0; col < 4; ++col) {
            double sr = S[r * 8 + 2 * col], si = S[r * 8 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int p_idx = 0; p_idx < 256; ++p_idx) {
        const int *idx = _TBL1_BL[q][p_idx];
        double *r0 = Rr + (int64_t)idx[0] * B, *i0 = Ri + (int64_t)idx[0] * B;
        double *r1 = Rr + (int64_t)idx[1] * B, *i1 = Ri + (int64_t)idx[1] * B;
        double *r2 = Rr + (int64_t)idx[2] * B, *i2 = Ri + (int64_t)idx[2] * B;
        double *r3 = Rr + (int64_t)idx[3] * B, *i3 = Ri + (int64_t)idx[3] * B;
        double *rp[4] = {r0, r1, r2, r3};
        double *ip[4] = {i0, i1, i2, i3};
        for (int64_t bi = 0; bi < nb; ++bi) {
            int64_t b = bidx[bi];
            double vr[4] = {r0[b], r1[b], r2[b], r3[b]};
            double vi[4] = {i0[b], i1[b], i2[b], i3[b]};
            for (int r = 0; r < 4; ++r) {
                int k = nnz[r];
                double or_ = 0.0, oi_ = 0.0;
                for (int j = 0; j < k; ++j) {
                    int col = cols[r][j];
                    double sr = sr_nz[r][j], si = si_nz[r][j];
                    or_ += sr * vr[col] - si * vi[col];
                    oi_ += sr * vi[col] + si * vr[col];
                }
                rp[r][b] = or_;
                ip[r][b] = oi_;
            }
        }
    }
}

static inline void app1_all_blast_c(double *Rr, double *Ri, int64_t B, const double *S, int q) {
    init_tables();
    int nnz[4], cols[4][4];
    double sr_nz[4][4], si_nz[4][4];
    for (int r = 0; r < 4; ++r) {
        int c = 0;
        for (int col = 0; col < 4; ++col) {
            double sr = S[r * 8 + 2 * col], si = S[r * 8 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t b0 = 0; b0 < B; b0 += 64) {
        int blen = (B - b0 < 64) ? (int)(B - b0) : 64;
        for (int p_idx = 0; p_idx < 256; ++p_idx) {
            const int *idx = _TBL1_BL[q][p_idx];
            double vr[4][64], vi[4][64];
            for (int m = 0; m < 4; ++m) {
                const double *pr = Rr + (int64_t)idx[m] * B + b0;
                const double *pi = Ri + (int64_t)idx[m] * B + b0;
                for (int b = 0; b < blen; ++b) {
                    vr[m][b] = pr[b];
                    vi[m][b] = pi[b];
                }
            }
            for (int r = 0; r < 4; ++r) {
                int k = nnz[r];
                double *or_p = Rr + (int64_t)idx[r] * B + b0;
                double *oi_p = Ri + (int64_t)idx[r] * B + b0;
                double out_r[64], out_i[64];
                for (int b = 0; b < blen; ++b) { out_r[b] = 0.0; out_i[b] = 0.0; }
                for (int j = 0; j < k; ++j) {
                    int col = cols[r][j];
                    double sr = sr_nz[r][j], si = si_nz[r][j];
                    const double *vrc = vr[col], *vic = vi[col];
                    for (int b = 0; b < blen; ++b) {
                        out_r[b] += sr * vrc[b] - si * vic[b];
                        out_i[b] += sr * vic[b] + si * vrc[b];
                    }
                }
                for (int b = 0; b < blen; ++b) {
                    or_p[b] = out_r[b];
                    oi_p[b] = out_i[b];
                }
            }
        }
    }
}

void app1_diag_blast(double *Rr, double *Ri, int64_t B, const double *d4, int q) {
    init_tables();
    for (int m = 0; m < 4; ++m) {
        double dr = d4[2 * m], di = d4[2 * m + 1];
        if (dr == 1.0 && di == 0.0) continue;
        for (int p_idx = 0; p_idx < 256; ++p_idx) {
            int row = _TBL1_BL[q][p_idx][m];
            double *pr = Rr + (int64_t)row * B;
            double *pi = Ri + (int64_t)row * B;
            for (int64_t b = 0; b < B; ++b) {
                double rr = pr[b], ri = pi[b];
                pr[b] = dr * rr - di * ri;
                pi[b] = dr * ri + di * rr;
            }
        }
    }
}

static inline void app2_edge_blast_c(double *Rr, double *Ri, int64_t B, const double *S16, int ei) {
    init_tables();
    int nnz[16], cols[16][16];
    double sr_nz[16][16], si_nz[16][16];
    for (int r = 0; r < 16; ++r) {
        int c = 0;
        for (int col = 0; col < 16; ++col) {
            double sr = S16[r * 32 + 2 * col], si = S16[r * 32 + 2 * col + 1];
            if (sr != 0.0 || si != 0.0) {
                cols[r][c] = col; sr_nz[r][c] = sr; si_nz[r][c] = si; ++c;
            }
        }
        nnz[r] = c;
    }
    for (int64_t b0 = 0; b0 < B; b0 += 64) {
        int blen = (B - b0 < 64) ? (int)(B - b0) : 64;
        for (int p_idx = 0; p_idx < 64; ++p_idx) {
            const int *idx = _TBL2_BL[ei][p_idx];
            double vr[16][64], vi[16][64];
            for (int m = 0; m < 16; ++m) {
                const double *pr = Rr + (int64_t)idx[m] * B + b0;
                const double *pi = Ri + (int64_t)idx[m] * B + b0;
                for (int b = 0; b < blen; ++b) {
                    vr[m][b] = pr[b];
                    vi[m][b] = pi[b];
                }
            }
            for (int row = 0; row < 16; ++row) {
                int k = nnz[row];
                double out_r[64], out_i[64];
                for (int b = 0; b < blen; ++b) { out_r[b] = 0.0; out_i[b] = 0.0; }
                for (int j = 0; j < k; ++j) {
                    int col = cols[row][j];
                    double sr = sr_nz[row][j], si = si_nz[row][j];
                    const double *vrc = vr[col], *vic = vi[col];
                    for (int b = 0; b < blen; ++b) {
                        out_r[b] += sr * vrc[b] - si * vic[b];
                        out_i[b] += sr * vic[b] + si * vrc[b];
                    }
                }
                double *or_p = Rr + (int64_t)idx[row] * B + b0;
                double *oi_p = Ri + (int64_t)idx[row] * B + b0;
                for (int b = 0; b < blen; ++b) {
                    or_p[b] = out_r[b];
                    oi_p[b] = out_i[b];
                }
            }
        }
    }
}

static inline void flush_blast_c(double *Rr, double *Ri, int64_t B, int q, double *pend, int *dirty, int *is_diag) {
    if (!dirty[q]) return;
    double *Pq = pend + q * 32;
    if (is_diag[q]) {
        double d4[8] = {Pq[0], Pq[1], Pq[10], Pq[11], Pq[20], Pq[21], Pq[30], Pq[31]};
        app1_diag_blast(Rr, Ri, B, d4, q);
    } else {
        app1_all_blast_c(Rr, Ri, B, Pq, q);
    }
    reset_id4(Pq);
    dirty[q] = 0;
    is_diag[q] = 1;
}

void run_segment_blast_c(
    double *Rr, double *Ri, int64_t B,
    double *pend, int *dirty, int *is_diag, double *tm,
    int n_ops, const int *codes, const int *a1, const int *a2, const int *a3, const double *f1,
    const int *zz_ei, const double *zz_dt,
    const double *SX_SOP, const double *X_SOP, const double *CZN,
    const double *NB_SX, const int *has_nb_sx,
    const double *NB_X, const int *has_nb_x,
    const double *NB_CZ, const int *has_nb_cz,
    const int *neigh_idx, const int *neigh_len,
    const int *neigh_cz_idx, const int *neigh_cz_len,
    const double *T1, const double *T2, const double *det,
    const double *two_pi_rates, int has_zz,
    const double *zs_rad, int has_zs,
    double t1q, double t2q, int idle_relax, double spill_c
) {
    init_tables();
    for (int i = 0; i < n_ops; ++i) {
        int code = codes[i];
        if (code == 0) {
            int q = a1[i];
            rz_pend_l(f1[i], pend + q * 32);
            dirty[q] = 1;
        } else if (code == 1 || code == 2) {
            int q = a1[i];
            const double *S = (code == 1) ? (SX_SOP + q * 32) : (X_SOP + q * 32);
            mat4_mul_l(S, pend + q * 32);
            dirty[q] = 1;
            is_diag[q] = 0;
            tm[q] += t1q;
            int has_nb = (code == 1) ? has_nb_sx[q] : has_nb_x[q];
            if (has_nb) {
                const double *Snb = (code == 1) ? (NB_SX + q * 32) : (NB_X + q * 32);
                int nlen = neigh_len[q];
                for (int ni = 0; ni < nlen; ++ni) {
                    int r = neigh_idx[q * 4 + ni];
                    mat4_mul_l(Snb, pend + r * 32);
                    dirty[r] = 1;
                    if (spill_c > 0.0) is_diag[r] = 0;
                }
            }
        } else if (code == 3) {
            int a = a1[i], bq = a2[i], ei = a3[i];
            int ea = _EDGE_A[ei], eb = _EDGE_B[ei];
            double t0 = tm[a] > tm[bq] ? tm[a] : tm[bq];
            idle_to_c(a, t0, tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
            idle_to_c(bq, t0, tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
            const double *C = CZN + ei * 512;
            if (dirty[ea] || dirty[eb]) {
                const double *pa = pend + ea * 32;
                const double *pb = pend + eb * 32;
                double K16[512];
                for (int ka = 0; ka < 2; ++ka) {
                    for (int kb = 0; kb < 2; ++kb) {
                        for (int ba = 0; ba < 2; ++ba) {
                            int ra = 2 * ka + ba;
                            for (int bb = 0; bb < 2; ++bb) {
                                int rb = 2 * kb + bb;
                                int row = 8 * ka + 4 * kb + 2 * ba + bb;
                                for (int e = 0; e < 2; ++e) {
                                    for (int f = 0; f < 2; ++f) {
                                        for (int g = 0; g < 2; ++g) {
                                            int ca = 2 * e + g;
                                            double ar = pa[ra * 8 + 2 * ca], ai = pa[ra * 8 + 2 * ca + 1];
                                            if (ar == 0.0 && ai == 0.0) {
                                                for (int h = 0; h < 2; ++h) {
                                                    int col = 8 * e + 4 * f + 2 * g + h;
                                                    K16[row * 32 + 2 * col] = 0.0;
                                                    K16[row * 32 + 2 * col + 1] = 0.0;
                                                }
                                            } else {
                                                for (int h = 0; h < 2; ++h) {
                                                    int cb = 2 * f + h;
                                                    int col = 8 * e + 4 * f + 2 * g + h;
                                                    double br = pb[rb * 8 + 2 * cb], bi = pb[rb * 8 + 2 * cb + 1];
                                                    K16[row * 32 + 2 * col]     = ar * br - ai * bi;
                                                    K16[row * 32 + 2 * col + 1] = ar * bi + ai * br;
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                double S16[512];
                for (int r = 0; r < 16; ++r) {
                    for (int c = 0; c < 16; ++c) {
                        double or_ = 0.0, oi_ = 0.0;
                        for (int k = 0; k < 16; ++k) {
                            double kr = K16[k * 32 + 2 * c], ki = K16[k * 32 + 2 * c + 1];
                            if (kr != 0.0 || ki != 0.0) {
                                double cr = C[r * 32 + 2 * k], ci = C[r * 32 + 2 * k + 1];
                                or_ += cr * kr - ci * ki;
                                oi_ += cr * ki + ci * kr;
                            }
                        }
                        S16[r * 32 + 2 * c] = or_;
                        S16[r * 32 + 2 * c + 1] = oi_;
                    }
                }
                app2_edge_blast_c(Rr, Ri, B, S16, ei);
            } else {
                app2_edge_blast_c(Rr, Ri, B, C, ei);
            }
            reset_id4(pend + ea * 32);
            reset_id4(pend + eb * 32);
            dirty[ea] = 0; dirty[eb] = 0;
            is_diag[ea] = 1; is_diag[eb] = 1;
            tm[ea] = t0 + t2q; tm[eb] = t0 + t2q;
            if (has_nb_cz[ei]) {
                const double *Snb = NB_CZ + ei * 32;
                int nlen = neigh_cz_len[ei];
                for (int ni = 0; ni < nlen; ++ni) {
                    int r = neigh_cz_idx[ei * 4 + ni];
                    mat4_mul_l(Snb, pend + r * 32);
                    dirty[r] = 1;
                    if (spill_c > 0.0) is_diag[r] = 0;
                }
            }
        } else if (code == 4) {
            int zstart = a1[i], zlen = a2[i], qz = a3[i];
            if (has_zz && zlen > 0) {
                double acc[32];
                memset(acc, 0, sizeof(acc));
                int any = 0;
                for (int z = 0; z < zlen; ++z) {
                    int ei = zz_ei[zstart + z];
                    double dt = zz_dt[zstart + z];
                    double rate = two_pi_rates[ei];
                    if (rate != 0.0) {
                        int ea = _EDGE_A[ei], eb = _EDGE_B[ei];
                        if (dirty[ea] && !is_diag[ea]) flush_blast_c(Rr, Ri, B, ea, pend, dirty, is_diag);
                        if (dirty[eb] && !is_diag[eb]) flush_blast_c(Rr, Ri, B, eb, pend, dirty, is_diag);
                        double rd = rate * dt;
                        for (int k = 0; k < 32; ++k) acc[k] += rd * _ZZ_MASKS[ei][k];
                        any = 1;
                    }
                }
                if (any) {
                    double phr[32], phi[32];
                    for (int k = 0; k < 32; ++k) {
                        if (acc[k] == 0.0) {
                            phr[k] = 1.0; phi[k] = 0.0;
                        } else {
                            phr[k] = cos(-acc[k]);
                            phi[k] = sin(-acc[k]);
                        }
                    }
                    for (int k = 0; k < 32; ++k) {
                        for (int j = 0; j < 32; ++j) {
                            if (acc[k] == acc[j]) continue;
                            double mr = phr[k] * phr[j] + phi[k] * phi[j];
                            double mi = phi[k] * phr[j] - phr[k] * phi[j];
                            double *pr = Rr + (int64_t)(k * 32 + j) * B;
                            double *pi = Ri + (int64_t)(k * 32 + j) * B;
                            for (int64_t b = 0; b < B; ++b) {
                                double rr = pr[b], ri = pi[b];
                                pr[b] = mr * rr - mi * ri;
                                pi[b] = mr * ri + mi * rr;
                            }
                        }
                    }
                }
            }
            if (has_zs && qz >= 0) {
                double rz = zs_rad[qz];
                if (rz != 0.0) {
                    rz_pend_l(-rz * f1[i], pend + qz * 32);
                    dirty[qz] = 1;
                }
            }
        } else if (code == 7) {
            int q = a1[i];
            idle_to_c(q, tm[q] + f1[i], tm, pend, dirty, is_diag, idle_relax, T1, T2, det);
        }
    }
}
"""


def _load_c_kernel():
    cc = shutil.which("cc") or shutil.which("clang")
    if not cc:
        return None
    h = hashlib.sha256(_C_SRC.encode("utf-8")).hexdigest()[:16]
    so_path = os.path.join(tempfile.gettempdir(), f"r10_jdm_kernel_{h}.so")
    if not os.path.exists(so_path):
        c_tmp = os.path.join(tempfile.gettempdir(), f"r10_jdm_kernel_{h}.{os.getpid()}.c")
        so_tmp = os.path.join(tempfile.gettempdir(), f"r10_jdm_kernel_{h}.{os.getpid()}.so")
        try:
            with open(c_tmp, "w", encoding="utf-8") as fh:
                fh.write(_C_SRC)
            try:
                subprocess.run(
                    [cc, "-O3", "-mcpu=native", "-shared", "-fPIC", c_tmp, "-o", so_tmp],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            except subprocess.CalledProcessError:
                subprocess.run(
                    [cc, "-O3", "-shared", "-fPIC", c_tmp, "-o", so_tmp],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            os.replace(so_tmp, so_path)
        except Exception:
            for f in (c_tmp, so_tmp):
                if os.path.exists(f):
                    try:
                        os.remove(f)
                    except OSError:
                        pass
            return None
        finally:
            if os.path.exists(c_tmp):
                try:
                    os.remove(c_tmp)
                except OSError:
                    pass
    try:
        lib = ctypes.CDLL(so_path)
        lib.app1_branches.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int]
        lib.app1_diag.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int]
        lib.app2_all.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        lib.zz_diag_all.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p]
        lib.run_segment_c.argtypes = [
            ctypes.c_void_p, ctypes.c_int64,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_int,
            ctypes.c_double, ctypes.c_double, ctypes.c_int, ctypes.c_double,
        ]
        lib.app1_branches_blast.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int]
        lib.app1_diag_blast.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int]
        lib.run_segment_blast_c.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_int,
            ctypes.c_double, ctypes.c_double, ctypes.c_int, ctypes.c_double,
        ]
        return lib
    except Exception:
        return None


_CKERNEL = _load_c_kernel()


# ============================================================================================ Helpers
def _rz_sop4(theta: float) -> np.ndarray:
    c = np.exp(-1j * float(theta))
    return np.diag([1.0, c, c.conjugate(), 1.0]).astype(complex)


def _zflip_sop4(p: float) -> np.ndarray:
    v = 1.0 - 2.0 * float(p)
    return np.diag([1.0, v, v, 1.0]).astype(complex)


def _relax_sop4(t: float, T1: float | None, T2: float | None, det_hz: float = 0.0) -> np.ndarray:
    if t <= 0 or (T1 is None and T2 is None):
        if det_hz == 0.0 or t <= 0:
            return ID4
        return _rz_sop4(2.0 * math.pi * det_hz * t)
    g = 1.0 - math.exp(-t / T1)
    coh = math.exp(-t / T2)
    S = np.zeros((4, 4), dtype=complex)
    S[0, 0] = 1.0
    S[0, 3] = g
    S[3, 3] = 1.0 - g
    S[1, 1] = coh
    S[2, 2] = coh
    if det_hz != 0.0:
        S = _rz_sop4(2.0 * math.pi * det_hz * t) @ S
    return S


def _kron4(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    return np.einsum("aceg,bdfh->abcdefgh", A.reshape(2, 2, 2, 2), B.reshape(2, 2, 2, 2)).reshape(16, 16)


OP_RZ = 0
OP_SX = 1
OP_X = 2
OP_CZ = 3
OP_ZZ = 4
OP_MEAS = 5
OP_IF = 6
OP_ID = 7

_TAPE_CACHE: dict[tuple, tuple] = {}


_SEG_CACHE: dict[int, tuple] = {}
_NEIGH_IDX = np.full((NQ, 4), -1, dtype=np.int32)
_NEIGH_LEN = np.zeros(NQ, dtype=np.int32)
for _q in range(NQ):
    _ns = list(NEIGH[_q])
    _NEIGH_LEN[_q] = len(_ns)
    for _j, _r in enumerate(_ns):
        _NEIGH_IDX[_q, _j] = _r

_NEIGH_CZ_IDX = np.full((4, 4), -1, dtype=np.int32)
_NEIGH_CZ_LEN = np.zeros(4, dtype=np.int32)
for _ei, _e in enumerate(T5_EDGES):
    _ns = list(NEIGH_CZ[_e])
    _NEIGH_CZ_LEN[_ei] = len(_ns)
    for _j, _r in enumerate(_ns):
        _NEIGH_CZ_IDX[_ei, _j] = _r


def _compile_segments(tape: tuple):
    tid = id(tape)
    cached = _SEG_CACHE.get(tid)
    if cached is not None and cached[0] is tape:
        return cached[1]
    segs = []
    cur = []

    def _pack_seg(ops_seg):
        n = len(ops_seg)
        if n == 0:
            return None
        codes = np.empty(n, dtype=np.int32)
        a1 = np.zeros(n, dtype=np.int32)
        a2 = np.zeros(n, dtype=np.int32)
        a3 = np.full(n, -1, dtype=np.int32)
        f1 = np.zeros(n, dtype=np.float64)
        zz_eis = []
        zz_dts = []
        for idx, ins in enumerate(ops_seg):
            c = ins[0]
            codes[idx] = c
            if c == OP_RZ:
                a1[idx] = ins[1]
                f1[idx] = ins[3]
            elif c == OP_SX or c == OP_X:
                a1[idx] = ins[1]
            elif c == OP_CZ:
                aa, bb = ins[1], ins[2]
                a1[idx] = aa
                a2[idx] = bb
                e = (aa, bb) if aa < bb else (bb, aa)
                a3[idx] = EDGE_IDX[e]
            elif c == OP_ZZ:
                zz_list, zs_dt = ins[1], ins[2]
                zstart = len(zz_eis)
                for ei, dt in zz_list:
                    zz_eis.append(ei)
                    zz_dts.append(dt)
                a1[idx] = zstart
                a2[idx] = len(zz_list)
                if zs_dt is not None:
                    a3[idx] = zs_dt[0]
                    f1[idx] = zs_dt[1]
            elif c == OP_ID:
                a1[idx] = ins[1]
                f1[idx] = ins[2]
        zz_ei_arr = np.array(zz_eis, dtype=np.int32) if zz_eis else np.zeros(1, dtype=np.int32)
        zz_dt_arr = np.array(zz_dts, dtype=np.float64) if zz_dts else np.zeros(1, dtype=np.float64)
        return (n, codes, a1, a2, a3, f1, zz_ei_arr, zz_dt_arr)

    for ins in tape:
        c = ins[0]
        if c == OP_MEAS or c == OP_IF:
            segs.append((0, _pack_seg(cur)))
            cur = []
            segs.append((1, ins))
        else:
            cur.append(ins)
    if cur:
        segs.append((0, _pack_seg(cur)))
    res = tuple(s for s in segs if not (s[0] == 0 and s[1] is None))
    if len(_SEG_CACHE) < 128:
        _SEG_CACHE[tid] = (tape, res)
    return res


def compile_circuit(ops, t1q: float, t2q: float, t_meas: float, t_ff: float, t_if_old: float = 0.0) -> tuple:
    """Time-order ops and precompute ZZ/ZS intervals for fixed gate durations."""
    key = (id(ops), len(ops), t1q, t2q, t_meas, t_ff, t_if_old)
    cached = _TAPE_CACHE.get(key)
    if cached is not None and cached[0] is ops:
        return cached[1]

    time_q = [0.0] * NQ
    bt = {}
    sch = []
    for op in ops:
        k = op[0]
        if k == "rz":
            sch.append((time_q[op[1]], 0.0))
        elif k in ("sx", "x", "id"):
            q = op[1]
            dur = float(op[2]) if (k == "id" and len(op) > 2) else t1q
            sch.append((time_q[q], dur))
            time_q[q] += dur
        elif k == "cz":
            a, b = op[1], op[2]
            s = max(time_q[a], time_q[b])
            sch.append((s, t2q))
            time_q[a] = time_q[b] = s + t2q
        elif k == "measure":
            q, b = op[1], dmsim.bitpos(op[2])
            s = time_q[q]
            sch.append((s, t_meas))
            time_q[q] = s + t_meas
            bt[b] = time_q[q]
        elif k == "if":
            b = dmsim.bitpos(op[1])
            q = op[2][0][1]
            fbt = bt[b]
            fresh = abs(fbt - time_q[q]) < 1e-15
            s = max(time_q[q], fbt + t_ff) if fresh else time_q[q] + t_if_old
            d = sum(1 for o in op[2] if o[0] != "rz") * t1q
            sch.append((s, d))
            time_q[q] = s + d
        else:
            raise ValueError(f"Unsupported op: {op}")

    order = sorted(range(len(ops)), key=lambda i: (sch[i][0], i))
    ops_t = [ops[i] for i in order]
    sch_t = [sch[i] for i in order]

    cz_iv = [[] for _ in range(4)]
    for op, (s, d) in zip(ops_t, sch_t):
        if op[0] == "cz":
            cz_iv[EDGE_IDX[tuple(sorted((op[1], op[2])))]].append((s, s + d))

    s_e = [0.0] * 4
    s_q = [0.0] * NQ
    tape = []
    for op, (s, d) in zip(ops_t, sch_t):
        k = op[0]
        q_nd = op[1] if k in ("sx", "x") else (op[2][0][1] if (k == "if" and any(b[0] in ("sx", "x") for b in op[2])) else None)
        if q_nd is not None:
            tm = s + 0.5 * d
            zz_list = []
            for ei, e in enumerate(T5_EDGES):
                if q_nd in e:
                    t0 = s_e[ei]
                    if tm > t0:
                        excl = sum(max(0.0, min(b, tm) - max(a, t0)) for a, b in cz_iv[ei])
                        dt = (tm - t0) - excl
                        if dt > 0:
                            zz_list.append((ei, dt))
                        s_e[ei] = tm
            zs_dt = (q_nd, tm - s_q[q_nd]) if tm > s_q[q_nd] else None
            if zs_dt is not None:
                s_q[q_nd] = tm
            if zz_list or zs_dt is not None:
                tape.append((OP_ZZ, tuple(zz_list), zs_dt))

        if k == "rz":
            tape.append((OP_RZ, op[1], _rz_sop4(op[2]), float(op[2])))
        elif k == "sx":
            tape.append((OP_SX, op[1]))
        elif k == "x":
            tape.append((OP_X, op[1]))
        elif k == "cz":
            tape.append((OP_CZ, op[1], op[2]))
        elif k == "measure":
            tape.append((OP_MEAS, op[1], dmsim.bitpos(op[2])))
        elif k == "if":
            body = op[2]
            q = body[0][1]
            dur = sum(1 for o in body if o[0] != "rz") * t1q
            kinds = tuple(o[0] for o in body if o[0] in ("sx", "x"))
            tape.append((OP_IF, dmsim.bitpos(op[1]), q, tuple(body), dur, kinds))
        elif k == "id":
            dur = float(op[2]) if len(op) > 2 else t1q
            tape.append((OP_ID, op[1], dur))

    res = tuple(tape)
    if len(_TAPE_CACHE) < 128:
        _TAPE_CACHE[key] = (ops, res)
    return res


def _resolve_params(noise, axes: dict | None):
    a = axes or {}
    h = a.get("heterogeneity") or {}
    c = a.get("coherent") or {}
    x = dict(a.get("crosstalk") or {})
    d = a.get("drift") or {}

    if isinstance(noise, hlib.HNoise):
        T1 = [float(v) if v is not None else None for v in noise.T1]
        T2 = [float(v) if v is not None else None for v in noise.T2]
        e1 = [float(v) for v in noise.e1]
        e01 = [float(v) for v in noise.e01]
        e10 = [float(v) for v in noise.e10]
        e2 = {tuple(sorted(k)): float(v) for k, v in noise.e2.items()}
        t1q, t2q, t_meas, t_ff, t_if_old = noise.t1q, noise.t2q, noise.t_meas, noise.t_ff, noise.t_if_old
        idle_relax = noise.idle_relax
        budget_relax = False
    else:
        T1 = [float(noise.T1) if noise.T1 is not None else None] * NQ
        T2 = [float(noise.T2) if noise.T2 is not None else None] * NQ
        e1 = [float(noise.e1)] * NQ
        e01 = [float(noise.e_ro)] * NQ
        e10 = [float(noise.e_ro)] * NQ
        e2 = {e: float(noise.e2) for e in T5_EDGES}
        t1q, t2q, t_meas, t_ff, t_if_old = noise.t1q, noise.t2q, noise.t_meas, noise.t_ff, noise.t_if_old
        idle_relax = noise.idle_relax
        budget_relax = getattr(noise, "budget_relax", False)

    if "T1" in h:
        T1 = [float(v) if v is not None else None for v in h["T1"]]
    if "T2" in h:
        T2 = [float(v) if v is not None else None for v in h["T2"]]
    if "e1" in h:
        e1 = [float(v) for v in h["e1"]]
    if "e01" in h:
        e01 = [float(v) for v in h["e01"]]
    if "e10" in h:
        e10 = [float(v) for v in h["e10"]]
    if "e2" in h:
        e2 = {tuple(sorted(k)): float(v) for k, v in h["e2"].items()}

    g_sc = float(h.get("gate_scale", 1.0))
    cz_sc = float(h.get("cz_scale", 1.0))
    ro_sc = float(h.get("readout_scale", 1.0))
    if g_sc != 1.0:
        e1 = [v * g_sc for v in e1]
    if cz_sc != 1.0:
        e2 = {k: v * cz_sc for k, v in e2.items()}
    if ro_sc != 1.0:
        e01 = [min(1.0, v * ro_sc) for v in e01]
        e10 = [min(1.0, v * ro_sc) for v in e10]

    if "T1q" in d:
        for q, v in d["T1q"].items():
            T1[int(q)] = float(v)
    if "T2q" in d:
        for q, v in d["T2q"].items():
            T2[int(q)] = float(v)
    for q in range(NQ):
        if T1[q] is not None and T2[q] is not None:
            T2[q] = min(T2[q], 2.0 * T1[q])
    det = [0.0] * NQ
    if "det" in d:
        for q, v in d["det"].items():
            det[int(q)] = float(v)
    if d.get("e01") is not None:
        v = d["e01"]
        e01 = [float(v[q]) for q in range(NQ)] if isinstance(v, (list, tuple)) else [float(v)] * NQ
    if d.get("e10") is not None:
        v = d["e10"]
        e10 = [float(v[q]) for q in range(NQ)] if isinstance(v, (list, tuple)) else [float(v)] * NQ
    init_basis = int(d.get("init_basis", 0))

    kappa = float(x.pop("kappa", 0.0))
    xt_cfg = xtlib.XT(**x) if x else xtlib.XT()

    eps_sx = float(c.get("eps_sx", 0.0))
    eps_x = float(c.get("eps_x", 0.0))
    phi_cz = float(c.get("phi_cz", 0.0))
    theta_ro = float(c.get("theta_ro", 0.0))
    ro_axis = str(c.get("ro_axis", "y"))

    return dict(
        T1=T1, T2=T2, e1=e1, e01=e01, e10=e10, e2=e2,
        t1q=t1q, t2q=t2q, t_meas=t_meas, t_ff=t_ff, t_if_old=t_if_old,
        idle_relax=idle_relax, budget_relax=budget_relax,
        det=det, init_basis=init_basis,
        kappa=kappa, xt=xt_cfg,
        eps_sx=eps_sx, eps_x=eps_x, phi_cz=phi_cz, theta_ro=theta_ro, ro_axis=ro_axis,
    )


class FastJointDM:
    """Simultaneous 4-axis simulator with C99 inner kernel and pure-NumPy fallback."""

    def __init__(self, noise, axes: dict | None = None, spec_plus: bool = False):
        self.prm = _resolve_params(noise, axes)
        self.spec_plus = bool(spec_plus)
        p = self.prm
        self._rc: dict[tuple[int, int], np.ndarray] = {}

        self.p1 = []
        self.D1 = []
        self.RL1 = []
        self.RL2 = []
        for q in range(NQ):
            r1 = dmsim.relax_avg_infidelity(p["t1q"], p["T1"][q], p["T2"][q]) if (p["budget_relax"] and p["T1"][q] is not None) else 0.0
            e1q = max(0.0, p["e1"][q] - r1) if p["budget_relax"] else p["e1"][q]
            p1q = 1.5 * e1q
            self.p1.append(p1q)
            self.D1.append(dmsim.dep1_sop(p1q).reshape(4, 4))
            self.RL1.append(self.relax_q(p["t1q"], q))
            self.RL2.append(self.relax_q(p["t2q"], q))

        U_sx = (cohlib.rx(p["eps_sx"]) @ _SX_MAT) if p["eps_sx"] != 0.0 else _SX_MAT
        U_x = (cohlib.rx(p["eps_x"]) @ _X_MAT) if p["eps_x"] != 0.0 else _X_MAT
        S_sx_u = dmsim.unitary_sop_1q(U_sx).reshape(4, 4)
        S_x_u = dmsim.unitary_sop_1q(U_x).reshape(4, 4)
        self.SX_SOP = [np.ascontiguousarray(self.RL1[q] @ self.D1[q] @ S_sx_u) for q in range(NQ)]
        self.X_SOP = [np.ascontiguousarray(self.RL1[q] @ self.D1[q] @ S_x_u) for q in range(NQ)]
        self._U_sx_sop = S_sx_u
        self._U_x_sop = S_x_u

        cp_s = cohlib.cp_sop(p["phi_cz"]) if p["phi_cz"] != 0.0 else dmsim.CZ_SOP
        self.p2 = {}
        self.CZN = {}
        for e in T5_EDGES:
            a, b = e
            r2 = (
                dmsim.relax_avg_infidelity(p["t2q"], p["T1"][a], p["T2"][a])
                + dmsim.relax_avg_infidelity(p["t2q"], p["T1"][b], p["T2"][b])
            ) if (p["budget_relax"] and p["T1"][a] is not None and p["T1"][b] is not None) else 0.0
            e2e = max(0.0, p["e2"][e] - r2) if p["budget_relax"] else p["e2"][e]
            p2e = 1.25 * e2e
            self.p2[e] = p2e
            D2 = dmsim.dep2_sop(p2e)
            RL_ab = dmsim.kron_sop(self.RL2[a].reshape(2, 2, 2, 2), self.RL2[b].reshape(2, 2, 2, 2))
            self.CZN[e] = np.ascontiguousarray(dmsim.compose2(dmsim.compose2(RL_ab, D2), cp_s).reshape(16, 16))

        if p["theta_ro"] != 0.0:
            R_tilt = cohlib.ry(p["theta_ro"]) if p["ro_axis"] == "y" else cohlib.rx(p["theta_ro"])
            self.RO_PRE = np.ascontiguousarray(dmsim.unitary_sop_1q(R_tilt.conj().T).reshape(4, 4))
            self.RO_POST = np.ascontiguousarray(dmsim.unitary_sop_1q(R_tilt).reshape(4, 4))
        else:
            self.RO_PRE = None
            self.RO_POST = None

        xt = p["xt"]
        self.DSX = _rz_sop4(xt.drive_phase) if xt.drive_phase != 0.0 else None
        self.DX = _rz_sop4(4.0 * xt.drive_phase) if xt.drive_phase != 0.0 else None
        self.DCZ = self.DSX
        self.MD = _zflip_sop4(xt.p_md) if xt.p_md > 0.0 else None
        self.MDF = _zflip_sop4(xt.p_md_far) if xt.p_md_far > 0.0 else None

        self.NB_SX = []
        self.NB_X = []
        for q in range(NQ):
            sp1 = dmsim.dep1_sop(min(1.0, xt.spill_c * self.p1[q])).reshape(4, 4) if xt.spill_c > 0.0 else None
            s_sx = sp1 if self.DSX is None else (self.DSX @ sp1 if sp1 is not None else self.DSX)
            s_x = sp1 if self.DX is None else (self.DX @ sp1 if sp1 is not None else self.DX)
            self.NB_SX.append(s_sx)
            self.NB_X.append(s_x)

        self.NB_CZ = {}
        for e in T5_EDGES:
            sp2 = dmsim.dep1_sop(min(1.0, xt.spill_c * self.p2[e])).reshape(4, 4) if xt.spill_c > 0.0 else None
            s_cz = sp2 if self.DCZ is None else (self.DCZ @ sp2 if sp2 is not None else self.DCZ)
            self.NB_CZ[e] = s_cz

        # Prepacked contiguous C arrays for run_segment_c
        self._c_sx = np.ascontiguousarray(np.stack(self.SX_SOP, axis=0), dtype=np.complex128)
        self._c_x = np.ascontiguousarray(np.stack(self.X_SOP, axis=0), dtype=np.complex128)
        self._c_czn = np.ascontiguousarray(np.stack([self.CZN[e] for e in T5_EDGES], axis=0), dtype=np.complex128)
        self._c_nb_sx = np.zeros((NQ, 4, 4), dtype=np.complex128)
        self._c_has_nb_sx = np.zeros(NQ, dtype=np.int32)
        self._c_nb_x = np.zeros((NQ, 4, 4), dtype=np.complex128)
        self._c_has_nb_x = np.zeros(NQ, dtype=np.int32)
        for q in range(NQ):
            if self.NB_SX[q] is not None:
                self._c_nb_sx[q] = self.NB_SX[q]
                self._c_has_nb_sx[q] = 1
            if self.NB_X[q] is not None:
                self._c_nb_x[q] = self.NB_X[q]
                self._c_has_nb_x[q] = 1
        self._c_nb_cz = np.zeros((4, 4, 4), dtype=np.complex128)
        self._c_has_nb_cz = np.zeros(4, dtype=np.int32)
        for ei, e in enumerate(T5_EDGES):
            if self.NB_CZ[e] is not None:
                self._c_nb_cz[ei] = self.NB_CZ[e]
                self._c_has_nb_cz[ei] = 1
        self._c_T1 = np.array([v if v is not None else -1.0 for v in p["T1"]], dtype=np.float64)
        self._c_T2 = np.array([v if v is not None else -1.0 for v in p["T2"]], dtype=np.float64)
        self._c_det = np.array(p["det"], dtype=np.float64)
        rates_hz = xt.edge_rates_hz()
        self._c_two_pi_rates = np.array([2.0 * math.pi * rates_hz[e] for e in T5_EDGES], dtype=np.float64)
        self._c_has_zz = int(np.any(self._c_two_pi_rates != 0.0))

    def relax_q(self, t: float, q: int) -> np.ndarray:
        p = self.prm
        T1, T2, det = p["T1"][q], p["T2"][q], p["det"][q]
        if t <= 0 or (T1 is None and det == 0.0):
            return ID4
        k = (q, round(t * 1e12))
        S = self._rc.get(k)
        if S is None:
            S = _relax_sop4(t, T1, T2, det)
            self._rc[k] = S
        return S

    # ------------------------------------------------------------------ C99 split-complex B-last path
    def _run_tape_c(self, tape: tuple, spec_shift_hz: dict[int, float]) -> np.ndarray:
        K = _CKERNEL
        p = self.prm
        xt = p["xt"]
        zs_rad = np.array([2.0 * math.pi * float(spec_shift_hz.get(q, 0.0)) for q in range(NQ)], dtype=np.float64)
        has_zs = int(np.any(zs_rad != 0.0))

        Rr = np.zeros((1024, 1), dtype=np.float64)
        Ri = np.zeros((1024, 1), dtype=np.float64)
        Rr[p["init_basis"] * 33, 0] = 1.0
        rec = np.zeros(1, dtype=np.int64)
        all_idx = np.arange(1, dtype=np.int64)

        pend = np.zeros((NQ, 4, 4), dtype=np.complex128)
        for q in range(NQ):
            pend[q] = ID4
        dirty = np.zeros(NQ, dtype=np.int32)
        is_diag = np.ones(NQ, dtype=np.int32)
        tm = np.zeros(NQ, dtype=np.float64)
        bt: dict[int, float] = {}

        def flush(q: int) -> None:
            if dirty[q]:
                B = Rr.shape[1]
                if is_diag[q]:
                    d4 = np.ascontiguousarray(np.diag(pend[q]), dtype=np.complex128)
                    K.app1_diag_blast(Rr.ctypes.data, Ri.ctypes.data, B, d4.ctypes.data, q)
                else:
                    S4 = np.ascontiguousarray(pend[q], dtype=np.complex128)
                    K.app1_branches_blast(Rr.ctypes.data, Ri.ctypes.data, B, all_idx.ctypes.data, B, S4.ctypes.data, q)
                pend[q] = ID4
                dirty[q] = 0
                is_diag[q] = 1

        def idle_to(q: int, t: float) -> None:
            dt = t - tm[q]
            if dt > 1e-15:
                if p["idle_relax"] or p["det"][q] != 0.0:
                    S = self.relax_q(dt, q)
                    if S is not ID4:
                        pend[q] = S @ pend[q]
                        dirty[q] = 1
                        is_diag[q] = 0
                tm[q] = t

        segs = _compile_segments(tape)
        c_pend_ptr = pend.ctypes.data
        c_dirty_ptr = dirty.ctypes.data
        c_is_diag_ptr = is_diag.ctypes.data
        c_tm_ptr = tm.ctypes.data
        c_sx_ptr = self._c_sx.ctypes.data
        c_x_ptr = self._c_x.ctypes.data
        c_czn_ptr = self._c_czn.ctypes.data
        c_nb_sx_ptr = self._c_nb_sx.ctypes.data
        c_has_nb_sx_ptr = self._c_has_nb_sx.ctypes.data
        c_nb_x_ptr = self._c_nb_x.ctypes.data
        c_has_nb_x_ptr = self._c_has_nb_x.ctypes.data
        c_nb_cz_ptr = self._c_nb_cz.ctypes.data
        c_has_nb_cz_ptr = self._c_has_nb_cz.ctypes.data
        c_neigh_idx_ptr = _NEIGH_IDX.ctypes.data
        c_neigh_len_ptr = _NEIGH_LEN.ctypes.data
        c_neigh_cz_idx_ptr = _NEIGH_CZ_IDX.ctypes.data
        c_neigh_cz_len_ptr = _NEIGH_CZ_LEN.ctypes.data
        c_T1_ptr = self._c_T1.ctypes.data
        c_T2_ptr = self._c_T2.ctypes.data
        c_det_ptr = self._c_det.ctypes.data
        c_tpr_ptr = self._c_two_pi_rates.ctypes.data
        c_has_zz = self._c_has_zz
        c_zsr_ptr = zs_rad.ctypes.data
        t1q = float(p["t1q"])
        t2q = float(p["t2q"])
        idle_rel = int(bool(p["idle_relax"]))
        spill_c = float(xt.spill_c)

        for kind, payload in segs:
            if kind == 0:
                n, codes, a1, a2, a3, f1, zz_ei, zz_dt = payload
                K.run_segment_blast_c(
                    Rr.ctypes.data, Ri.ctypes.data, Rr.shape[1],
                    c_pend_ptr, c_dirty_ptr, c_is_diag_ptr, c_tm_ptr,
                    n, codes.ctypes.data, a1.ctypes.data, a2.ctypes.data, a3.ctypes.data, f1.ctypes.data,
                    zz_ei.ctypes.data, zz_dt.ctypes.data,
                    c_sx_ptr, c_x_ptr, c_czn_ptr,
                    c_nb_sx_ptr, c_has_nb_sx_ptr,
                    c_nb_x_ptr, c_has_nb_x_ptr,
                    c_nb_cz_ptr, c_has_nb_cz_ptr,
                    c_neigh_idx_ptr, c_neigh_len_ptr,
                    c_neigh_cz_idx_ptr, c_neigh_cz_len_ptr,
                    c_T1_ptr, c_T2_ptr, c_det_ptr,
                    c_tpr_ptr, c_has_zz,
                    c_zsr_ptr, has_zs,
                    t1q, t2q, idle_rel, spill_c,
                )
                continue

            ins = payload
            code = ins[0]
            if code == OP_MEAS:
                q, b = ins[1], ins[2]
                if self.RO_PRE is not None:
                    pend[q] = self.RO_PRE @ pend[q]
                    dirty[q] = 1
                    is_diag[q] = 0
                flush(q)
                if self.spec_plus and p["t_meas"] > 0:
                    S_m = np.ascontiguousarray(self.relax_q(p["t_meas"], q), dtype=np.complex128)
                    if S_m is not ID4:
                        B = Rr.shape[1]
                        K.app1_branches_blast(Rr.ctypes.data, Ri.ctypes.data, B, all_idx.ctypes.data, B, S_m.ctypes.data, q)
                t0 = tm[q]
                kappa = p["kappa"]
                if kappa != 0.0:
                    for r in physlib.NEIGHBOURS:
                        flush(r)
                B = Rr.shape[1]
                H, Lq = HL[q]
                Tr = Rr.reshape(H, 2, Lq, H, 2, Lq, B)
                Ti = Ri.reshape(H, 2, Lq, H, 2, Lq, B)
                R0r = np.zeros_like(Tr); R0i = np.zeros_like(Ti)
                R1r = np.zeros_like(Tr); R1i = np.zeros_like(Ti)
                R0r[:, 0, :, :, 0, :, :] = Tr[:, 0, :, :, 0, :, :]
                R0i[:, 0, :, :, 0, :, :] = Ti[:, 0, :, :, 0, :, :]
                R1r[:, 1, :, :, 1, :, :] = Tr[:, 1, :, :, 1, :, :]
                R1i[:, 1, :, :, 1, :, :] = Ti[:, 1, :, :, 1, :, :]
                e0 = p["e01"][q]
                e1 = p["e10"][q]
                if kappa == 0.0:
                    R0r_f = R0r.reshape(1024, B); R0i_f = R0i.reshape(1024, B)
                    R1r_f = R1r.reshape(1024, B); R1i_f = R1i.reshape(1024, B)
                    rec0r = (1.0 - e0) * R0r_f + e1 * R1r_f
                    rec0i = (1.0 - e0) * R0i_f + e1 * R1i_f
                    rec1r = e0 * R0r_f + (1.0 - e1) * R1r_f
                    rec1i = e0 * R0i_f + (1.0 - e1) * R1i_f
                else:
                    R0rf = R0r.reshape(32, 32, B); R0if = R0i.reshape(32, 32, B)
                    R1rf = R1r.reshape(32, 32, B); R1if = R1i.reshape(32, 32, B)
                    er0 = np.clip(e0 + kappa * _NB_ROW_BL, 0.0, 1.0)
                    ec0 = np.clip(e0 + kappa * _NB_COL_BL, 0.0, 1.0)
                    w0_ok = np.sqrt((1.0 - er0) * (1.0 - ec0))
                    w0_wr = np.sqrt(er0 * ec0)
                    er1 = np.clip(e1 + kappa * _NB_ROW_BL, 0.0, 1.0)
                    ec1 = np.clip(e1 + kappa * _NB_COL_BL, 0.0, 1.0)
                    w1_ok = np.sqrt((1.0 - er1) * (1.0 - ec1))
                    w1_wr = np.sqrt(er1 * ec1)
                    rec0r = (w0_ok * R0rf + w1_wr * R1rf).reshape(1024, B)
                    rec0i = (w0_ok * R0if + w1_wr * R1if).reshape(1024, B)
                    rec1r = (w0_wr * R0rf + w1_ok * R1rf).reshape(1024, B)
                    rec1i = (w0_wr * R0if + w1_ok * R1if).reshape(1024, B)
                Rr = np.ascontiguousarray(np.concatenate([rec0r, rec1r], axis=1))
                Ri = np.ascontiguousarray(np.concatenate([rec0i, rec1i], axis=1))
                rec = np.concatenate([rec, rec | (1 << b)])
                all_idx = np.arange(Rr.shape[1], dtype=np.int64)
                if self.RO_POST is not None:
                    pend[q] = self.RO_POST
                    dirty[q] = 1
                    is_diag[q] = 0
                if self.MD is not None:
                    for r in xt.md_targets:
                        pend[r] = self.MD @ pend[r]
                        dirty[r] = 1
                if self.MDF is not None:
                    for r in range(NQ):
                        if r != q and r not in xt.md_targets:
                            pend[r] = self.MDF @ pend[r]
                            dirty[r] = 1
                tm[q] = t0 + p["t_meas"]
                bt[b] = tm[q]
            elif code == OP_IF:
                b, q, body, dur, kinds = ins[1], ins[2], ins[3], ins[4], ins[5]
                flush(q)
                fbt = bt[b]
                fresh = abs(fbt - tm[q]) < 1e-15
                t0 = max(tm[q], fbt + p["t_ff"]) if fresh else tm[q] + p["t_if_old"]
                idle_to(q, t0)
                flush(q)
                Sb = ID4.copy()
                for bo in body:
                    bk = bo[0]
                    if bk == "rz":
                        So = _rz_sop4(bo[2])
                    elif bk == "sx":
                        So = self.RL1[q] @ self.D1[q] @ self._U_sx_sop
                    else:
                        So = self.RL1[q] @ self.D1[q] @ self._U_x_sop
                    Sb = So @ Sb
                Si = self.relax_q(dur, q)
                m = ((rec >> b) & 1) == 1
                idx_t = np.ascontiguousarray(all_idx[m], dtype=np.int64)
                idx_f = np.ascontiguousarray(all_idx[~m], dtype=np.int64)
                B = Rr.shape[1]
                if len(idx_t):
                    Sb_c = np.ascontiguousarray(Sb, dtype=np.complex128)
                    K.app1_branches_blast(Rr.ctypes.data, Ri.ctypes.data, B, idx_t.ctypes.data, len(idx_t), Sb_c.ctypes.data, q)
                if len(idx_f) and (dur > 0 or p["det"][q] != 0.0):
                    if Si is not ID4:
                        Si_c = np.ascontiguousarray(Si, dtype=np.complex128)
                        K.app1_branches_blast(Rr.ctypes.data, Ri.ctypes.data, B, idx_f.ctypes.data, len(idx_f), Si_c.ctypes.data, q)
                tm[q] = t0 + dur
                if kinds and len(idx_t):
                    Sn = None
                    for kd in kinds:
                        Sk = self.NB_SX[q] if kd == "sx" else self.NB_X[q]
                        if Sk is not None:
                            Sn = Sk if Sn is None else (Sk @ Sn)
                    if Sn is not None:
                        Sn_c = np.ascontiguousarray(Sn, dtype=np.complex128)
                        for r in NEIGH[q]:
                            flush(r)
                            K.app1_branches_blast(Rr.ctypes.data, Ri.ctypes.data, B, idx_t.ctypes.data, len(idx_t), Sn_c.ctypes.data, r)

        for q in range(NQ):
            flush(q)
        tr = Rr[0::33, :].sum(axis=0)
        P = np.zeros(256, dtype=float)
        np.add.at(P, rec, tr)
        return P

    # ------------------------------------------------------------------ Pure-NumPy B-last fallback
    @staticmethod
    def _app1_np(R: np.ndarray, S4: np.ndarray, q: int) -> np.ndarray:
        B = R.shape[-1]
        perm, inv = PERM1[q]
        T = R.transpose(perm).reshape(4, 256 * B)
        return np.ascontiguousarray((S4 @ T).reshape((2, 2) + (2,) * 8 + (B,)).transpose(inv))

    @staticmethod
    def _app2_np(R: np.ndarray, S16: np.ndarray, a: int, b: int) -> np.ndarray:
        B = R.shape[-1]
        perm, inv = PERM2[(a, b)]
        T = R.transpose(perm).reshape(16, 64 * B)
        return np.ascontiguousarray((S16 @ T).reshape((2,) * 4 + (2,) * 6 + (B,)).transpose(inv))

    @staticmethod
    def _app1_diag_np(R: np.ndarray, d4: np.ndarray, q: int) -> None:
        B = R.shape[-1]
        H, L = HL[q]
        T = R.reshape(H, 2, L, H, 2, L, B)
        if d4[0] != 1.0:
            T[:, 0, :, :, 0, :, :] *= d4[0]
        if d4[1] != 1.0:
            T[:, 0, :, :, 1, :, :] *= d4[1]
        if d4[2] != 1.0:
            T[:, 1, :, :, 0, :, :] *= d4[2]
        if d4[3] != 1.0:
            T[:, 1, :, :, 1, :, :] *= d4[3]

    def _run_tape_np(self, tape: tuple, spec_shift_hz: dict[int, float]) -> np.ndarray:
        p = self.prm
        xt = p["xt"]
        rates_hz = xt.edge_rates_hz()
        two_pi_rates = [2.0 * math.pi * rates_hz[e] for e in T5_EDGES]
        has_zz = any(r != 0.0 for r in two_pi_rates)
        zs_rad = [2.0 * math.pi * float(spec_shift_hz.get(q, 0.0)) for q in range(NQ)]
        has_zs = any(r != 0.0 for r in zs_rad)

        init_idx = tuple(((p["init_basis"] >> q) & 1) for q in range(NQ - 1, -1, -1))
        R = np.zeros((2,) * 10 + (1,), dtype=complex)
        R[init_idx + init_idx + (0,)] = 1.0
        rec = np.zeros(1, dtype=np.int64)

        pend = [ID4.copy() for _ in range(NQ)]
        dirty = [False] * NQ
        is_diag = [True] * NQ
        tm = [0.0] * NQ
        bt: dict[int, float] = {}

        def flush(q: int) -> None:
            nonlocal R
            if dirty[q]:
                if is_diag[q]:
                    self._app1_diag_np(R, np.diag(pend[q]), q)
                else:
                    R = self._app1_np(R, pend[q], q)
                pend[q] = ID4.copy()
                dirty[q] = False
                is_diag[q] = True

        def idle_to(q: int, t: float) -> None:
            dt = t - tm[q]
            if dt > 1e-15:
                if p["idle_relax"] or p["det"][q] != 0.0:
                    S = self.relax_q(dt, q)
                    if S is not ID4:
                        pend[q] = S @ pend[q]
                        dirty[q] = True
                        is_diag[q] = False
                tm[q] = t

        for ins in tape:
            code = ins[0]
            if code == OP_RZ:
                q = ins[1]
                pend[q] = ins[2] @ pend[q]
                dirty[q] = True
            elif code == OP_SX:
                q = ins[1]
                pend[q] = self.SX_SOP[q] @ pend[q]
                dirty[q] = True
                is_diag[q] = False
                tm[q] += p["t1q"]
                Snb = self.NB_SX[q]
                if Snb is not None:
                    for r in NEIGH[q]:
                        pend[r] = Snb @ pend[r]
                        dirty[r] = True
                        if xt.spill_c > 0.0:
                            is_diag[r] = False
            elif code == OP_X:
                q = ins[1]
                pend[q] = self.X_SOP[q] @ pend[q]
                dirty[q] = True
                is_diag[q] = False
                tm[q] += p["t1q"]
                Snb = self.NB_X[q]
                if Snb is not None:
                    for r in NEIGH[q]:
                        pend[r] = Snb @ pend[r]
                        dirty[r] = True
                        if xt.spill_c > 0.0:
                            is_diag[r] = False
            elif code == OP_CZ:
                a, b = ins[1], ins[2]
                t0 = max(tm[a], tm[b])
                idle_to(a, t0)
                idle_to(b, t0)
                e = (a, b) if a < b else (b, a)
                czn = self.CZN[e]
                if dirty[a] or dirty[b]:
                    pa = pend[a] if a < b else pend[b]
                    pb = pend[b] if a < b else pend[a]
                    R = self._app2_np(R, czn @ _kron4(pa, pb), e[0], e[1])
                else:
                    R = self._app2_np(R, czn, e[0], e[1])
                pend[a] = ID4.copy()
                pend[b] = ID4.copy()
                dirty[a] = dirty[b] = False
                is_diag[a] = is_diag[b] = True
                tm[a] = tm[b] = t0 + p["t2q"]
                Snb = self.NB_CZ[e]
                if Snb is not None:
                    for r in NEIGH_CZ[e]:
                        pend[r] = Snb @ pend[r]
                        dirty[r] = True
                        if xt.spill_c > 0.0:
                            is_diag[r] = False
            elif code == OP_ZZ:
                zz_list, zs_dt = ins[1], ins[2]
                if has_zz and zz_list:
                    acc = None
                    for ei, dt in zz_list:
                        rate = two_pi_rates[ei]
                        if rate != 0.0:
                            ea, eb = T5_EDGES[ei]
                            if dirty[ea] and not is_diag[ea]:
                                flush(ea)
                            if dirty[eb] and not is_diag[eb]:
                                flush(eb)
                            term = (rate * dt) * ZZ_MASKS[ei]
                            acc = term if acc is None else (acc + term)
                    if acc is not None:
                        ph = np.exp(-1j * acc)
                        M = ph[:, None] * ph.conj()[None, :]
                        Rf = R.reshape(32, 32, R.shape[-1])
                        Rf *= M[:, :, None]
                if has_zs and zs_dt is not None:
                    qz, dtz = zs_dt
                    rz = zs_rad[qz]
                    if rz != 0.0:
                        pend[qz] = _rz_sop4(-rz * dtz) @ pend[qz]
                        dirty[qz] = True
            elif code == OP_MEAS:
                q, b = ins[1], ins[2]
                if self.RO_PRE is not None:
                    pend[q] = self.RO_PRE @ pend[q]
                    dirty[q] = True
                    is_diag[q] = False
                flush(q)
                if self.spec_plus and p["t_meas"] > 0:
                    S_m = self.relax_q(p["t_meas"], q)
                    if S_m is not ID4:
                        R = self._app1_np(R, S_m, q)
                t0 = tm[q]
                kappa = p["kappa"]
                if kappa != 0.0:
                    for r in physlib.NEIGHBOURS:
                        flush(r)
                B_curr = R.shape[-1]
                H, Lq = HL[q]
                T = R.reshape(H, 2, Lq, H, 2, Lq, B_curr)
                R0 = np.zeros_like(T)
                R1 = np.zeros_like(T)
                R0[:, 0, :, :, 0, :, :] = T[:, 0, :, :, 0, :, :]
                R1[:, 1, :, :, 1, :, :] = T[:, 1, :, :, 1, :, :]
                e0 = p["e01"][q]
                e1 = p["e10"][q]
                if kappa == 0.0:
                    rec0 = ((1.0 - e0) * R0 + e1 * R1).reshape((2,) * 10 + (B_curr,))
                    rec1 = (e0 * R0 + (1.0 - e1) * R1).reshape((2,) * 10 + (B_curr,))
                else:
                    R0f = R0.reshape(32, 32, B_curr)
                    R1f = R1.reshape(32, 32, B_curr)
                    er0 = np.clip(e0 + kappa * _NB_EXC_32[:, None, None], 0.0, 1.0)
                    ec0 = np.clip(e0 + kappa * _NB_EXC_32[None, :, None], 0.0, 1.0)
                    w0_ok = np.sqrt((1.0 - er0) * (1.0 - ec0))
                    w0_wr = np.sqrt(er0 * ec0)
                    er1 = np.clip(e1 + kappa * _NB_EXC_32[:, None, None], 0.0, 1.0)
                    ec1 = np.clip(e1 + kappa * _NB_EXC_32[None, :, None], 0.0, 1.0)
                    w1_ok = np.sqrt((1.0 - er1) * (1.0 - ec1))
                    w1_wr = np.sqrt(er1 * ec1)
                    rec0 = (w0_ok * R0f + w1_wr * R1f).reshape((2,) * 10 + (B_curr,))
                    rec1 = (w0_wr * R0f + w1_ok * R1f).reshape((2,) * 10 + (B_curr,))
                R = np.concatenate([rec0, rec1], axis=-1)
                rec = np.concatenate([rec, rec | (1 << b)])
                if self.RO_POST is not None:
                    pend[q] = self.RO_POST.copy()
                    dirty[q] = True
                    is_diag[q] = False
                if self.MD is not None:
                    for r in xt.md_targets:
                        pend[r] = self.MD @ pend[r]
                        dirty[r] = True
                if self.MDF is not None:
                    for r in range(NQ):
                        if r != q and r not in xt.md_targets:
                            pend[r] = self.MDF @ pend[r]
                            dirty[r] = True
                tm[q] = t0 + p["t_meas"]
                bt[b] = tm[q]
            elif code == OP_IF:
                b, q, body, dur, kinds = ins[1], ins[2], ins[3], ins[4], ins[5]
                flush(q)
                fbt = bt[b]
                fresh = abs(fbt - tm[q]) < 1e-15
                t0 = max(tm[q], fbt + p["t_ff"]) if fresh else tm[q] + p["t_if_old"]
                idle_to(q, t0)
                flush(q)
                Sb = ID4.copy()
                for bo in body:
                    bk = bo[0]
                    if bk == "rz":
                        So = _rz_sop4(bo[2])
                    elif bk == "sx":
                        So = self.RL1[q] @ self.D1[q] @ self._U_sx_sop
                    else:
                        So = self.RL1[q] @ self.D1[q] @ self._U_x_sop
                    Sb = So @ Sb
                Si = self.relax_q(dur, q)
                m = ((rec >> b) & 1) == 1
                if m.any():
                    R[..., m] = self._app1_np(R[..., m], Sb, q)
                if (~m).any() and (dur > 0 or p["det"][q] != 0.0):
                    if Si is not ID4:
                        R[..., ~m] = self._app1_np(R[..., ~m], Si, q)
                tm[q] = t0 + dur
                if kinds and m.any():
                    Sn = None
                    for kd in kinds:
                        Sk = self.NB_SX[q] if kd == "sx" else self.NB_X[q]
                        if Sk is not None:
                            Sn = Sk if Sn is None else (Sk @ Sn)
                    if Sn is not None:
                        for r in NEIGH[q]:
                            flush(r)
                            R[..., m] = self._app1_np(R[..., m], Sn, r)
            elif code == OP_ID:
                q, dur = ins[1], ins[2]
                idle_to(q, tm[q] + dur)

        for q in range(NQ):
            flush(q)
        B_tot = R.shape[-1]
        tr = np.real(np.einsum("iib->b", R.reshape(32, 32, B_tot)))
        P = np.zeros(256, dtype=float)
        np.add.at(P, rec, tr)
        return P

    def probs256(self, ops, tol: float = 0.0) -> np.ndarray:
        p = self.prm
        tape = compile_circuit(ops, p["t1q"], p["t2q"], p["t_meas"], p["t_ff"], p["t_if_old"])
        cfgs = xtlib.spectator_configs(p["xt"], tol=tol)
        runner = self._run_tape_c if _CKERNEL is not None else self._run_tape_np
        tot = np.zeros(256, dtype=float)
        w_sum = 0.0
        for w, sh in cfgs:
            tot += w * runner(tape, sh)
            w_sum += w
        if w_sum > 0 and tol > 0:
            tot /= w_sum
        return tot

    def campaign_law256(self, ops, tol: float = 1e-3) -> np.ndarray:
        p_rec = self.probs256(ops, tol=tol)
        P = np.zeros(256, dtype=float)
        P[REC2CELL] = p_rec
        P = np.clip(P, 0.0, None)
        s = float(P.sum())
        return P / s if s > 0 else P


class JointBranchDM:
    """Unified 4-axis simultaneous branch density-matrix simulator."""

    def __init__(self, noise, axes=None, spec_plus: bool = False):
        self.noise = noise
        self.axes = axes or {}
        self.spec_plus = bool(spec_plus)
        self._fast = FastJointDM(noise, self.axes, spec_plus=self.spec_plus)

    def probs256(self, ops, tol: float = 0.0) -> np.ndarray:
        return self._fast.probs256(ops, tol=tol)

    def campaign_law256(self, ops, tol: float = 1e-3) -> np.ndarray:
        return self._fast.campaign_law256(ops, tol=tol)


def score_layout(candidate: dict) -> tuple[bool, float]:
    """Fail-closed local layout scoring compatible with v4.4's scalar metric gates."""
    required = ("t1_us", "t2_us", "sx_error", "measure_error", "edge_error")
    try:
        vals = [float(candidate[k]) for k in required]
    except (KeyError, TypeError, ValueError):
        return False, -math.inf
    for k in required:
        if isinstance(candidate[k], bool):
            return False, -math.inf
    if any(not math.isfinite(x) or x <= 0 for x in vals):
        return False, -math.inf
    if any(x >= 1.0 for x in vals[2:]):
        return False, -math.inf
    if vals[1] > 2.0 * vals[0]:
        return False, -math.inf
    score = math.log(vals[0]) + math.log(vals[1]) - sum(math.log(x) for x in vals[2:])
    return True, score


def validate_candidate_pool(candidates):
    if len(candidates) != 10:
        raise ValueError("day selection requires exactly 10 candidates")
    scored = [(score_layout(c)[1], i, c) for i, c in enumerate(candidates) if score_layout(c)[0]]
    if not scored:
        return None
    return max(scored, key=lambda z: (z[0], -z[1]))[2]
