/* row_sampler.c -- Fast, exact per-shot row-order sampler (Vose alias method + xoshiro256++)
 * for independent V-eval6 H3/H5 verification.
 * Computes exact D0 (t mod 8 < 2) and D1 (t mod 8 >= 2) 256-cell histograms,
 * exact adjacent-row order_guard(z, frac) on x, u, v (matching analyst.py:order_guard),
 * modal cell, and count of (u == v) in a single pass over genuine row-order shots.
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint64_t s[4];
} xoshiro256pp_t;

static inline uint64_t rotl(const uint64_t x, int k) {
    return (x << k) | (x >> (64 - k));
}

static inline uint64_t splitmix64(uint64_t *x) {
    uint64_t z = (*x += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static inline void rng_seed(xoshiro256pp_t *rng, uint64_t seed) {
    uint64_t x = seed;
    rng->s[0] = splitmix64(&x);
    rng->s[1] = splitmix64(&x);
    rng->s[2] = splitmix64(&x);
    rng->s[3] = splitmix64(&x);
}

static inline uint64_t rng_next(xoshiro256pp_t *rng) {
    const uint64_t result = rotl(rng->s[0] + rng->s[3], 23) + rng->s[0];
    const uint64_t t = rng->s[1] << 17;
    rng->s[2] ^= rng->s[0];
    rng->s[3] ^= rng->s[1];
    rng->s[1] ^= rng->s[2];
    rng->s[0] ^= rng->s[3];
    rng->s[2] ^= t;
    rng->s[3] = rotl(rng->s[3], 45);
    return result;
}

typedef struct {
    uint64_t prob[256];   /* scaled threshold in [0, 2^56]; compared against high 56 bits */
    uint8_t alias[256];
} alias256_t;

static void build_alias256(const double *p_in, alias256_t *tab) {
    double scaled[256];
    int small[256], large[256];
    int ns = 0, nl = 0;
    double sum = 0.0;
    for (int i = 0; i < 256; ++i) {
        double v = p_in[i] > 0.0 ? p_in[i] : 0.0;
        scaled[i] = v;
        sum += v;
    }
    double inv_sum = 256.0 / sum;
    for (int i = 0; i < 256; ++i) {
        scaled[i] *= inv_sum;
        if (scaled[i] < 1.0) small[ns++] = i;
        else large[nl++] = i;
    }
    const double SCALE56 = 72057594037927936.0; /* 2^56 */
    while (ns > 0 && nl > 0) {
        int s = small[--ns];
        int l = large[--nl];
        double ps = scaled[s];
        if (ps < 0.0) ps = 0.0;
        if (ps > 1.0) ps = 1.0;
        tab->prob[s] = (uint64_t)(ps * SCALE56 + 0.5);
        tab->alias[s] = (uint8_t)l;
        scaled[l] = (scaled[l] + scaled[s]) - 1.0;
        if (scaled[l] < 1.0) small[ns++] = l;
        else large[nl++] = l;
    }
    while (nl > 0) {
        int l = large[--nl];
        tab->prob[l] = (1ULL << 56);
        tab->alias[l] = (uint8_t)l;
    }
    while (ns > 0) {
        int s = small[--ns];
        tab->prob[s] = (1ULL << 56);
        tab->alias[s] = (uint8_t)s;
    }
}

static inline uint8_t draw_cell(xoshiro256pp_t *rng, const alias256_t *tab) {
    uint64_t r = rng_next(rng);
    uint8_t col = (uint8_t)(r & 0xFFULL);
    uint64_t u56 = (r >> 8); /* uniform in [0, 2^56) */
    return (u56 < tab->prob[col]) ? col : tab->alias[col];
}

/* Sample T tables of N shots each in genuine row order.
 * Outputs:
 *   d0_out: int32 [T * 256] (counts for t % 8 < 2) -- may be NULL if not needed
 *   d1_out: int32 [T * 256] (counts for t % 8 >= 2) -- may be NULL if not needed
 *   full_out: int32 [T * 256] (total counts) -- may be NULL if not needed
 *   og_flag_out: uint8 [T] (1 if order_guard flagged on x, u, or v)
 *   modal_out: int32 [T] (argmax of full counts, smallest index on tie)
 *   ueqv_out: int32 [T] (count of shots with u == v)
 */
void sample_batch_tables(
    const double *p256,
    int32_t N,
    int32_t T,
    uint64_t seed,
    double z_thr,
    double frac_thr,
    int32_t *d0_out,
    int32_t *d1_out,
    int32_t *full_out,
    uint8_t *og_flag_out,
    int32_t *modal_out,
    int32_t *ueqv_out
) {
    alias256_t tab;
    build_alias256(p256, &tab);
    xoshiro256pp_t rng;
    rng_seed(&rng, seed);

    int32_t d0[256], d1[256], full[256];
    int32_t cu[16], cv[16];
    const double dN = (double)N;
    const double fracN = frac_thr * dN;

    for (int32_t t = 0; t < T; ++t) {
        memset(d0, 0, sizeof(d0));
        memset(d1, 0, sizeof(d1));
        int32_t Ax = 0, Au = 0, Av = 0, ueqv = 0;
        uint8_t prev = 0;

        for (int32_t i = 0; i < N; ++i) {
            uint8_t x = draw_cell(&rng, &tab);
            if ((i & 7) < 2) d0[x]++;
            else d1[x]++;
            uint8_t u = x >> 4;
            uint8_t v = x & 15;
            if (u == v) ueqv++;
            if (i > 0) {
                if (x == prev) Ax++;
                if (u == (prev >> 4)) Au++;
                if (v == (prev & 15)) Av++;
            }
            prev = x;
        }

        memset(cu, 0, sizeof(cu));
        memset(cv, 0, sizeof(cv));
        int32_t modal = 0, max_c = -1;
        double sum_x = 0.0;
        for (int c = 0; c < 256; ++c) {
            int32_t fc = d0[c] + d1[c];
            full[c] = fc;
            if (fc > max_c) {
                max_c = fc;
                modal = c;
            }
            if (fc > 0) {
                sum_x += (double)fc * (double)(fc - 1);
                cu[c >> 4] += fc;
                cv[c & 15] += fc;
            }
        }
        double sum_u = 0.0, sum_v = 0.0;
        for (int j = 0; j < 16; ++j) {
            sum_u += (double)cu[j] * (double)(cu[j] - 1);
            sum_v += (double)cv[j] * (double)(cv[j] - 1);
        }
        double Ex = (N > 0) ? (sum_x / dN) : 0.0;
        double Eu = (N > 0) ? (sum_u / dN) : 0.0;
        double Ev = (N > 0) ? (sum_v / dN) : 0.0;

        uint8_t flag = 0;
        if ((double)Ax > Ex + z_thr * sqrt(Ex + 1.0) + fracN) flag = 1;
        else if ((double)Au > Eu + z_thr * sqrt(Eu + 1.0) + fracN) flag = 1;
        else if ((double)Av > Ev + z_thr * sqrt(Ev + 1.0) + fracN) flag = 1;

        if (d0_out) memcpy(d0_out + (size_t)t * 256, d0, sizeof(d0));
        if (d1_out) memcpy(d1_out + (size_t)t * 256, d1, sizeof(d1));
        if (full_out) memcpy(full_out + (size_t)t * 256, full, sizeof(full));
        if (og_flag_out) og_flag_out[t] = flag;
        if (modal_out) modal_out[t] = modal;
        if (ueqv_out) ueqv_out[t] = ueqv;
    }
}

/* Also export a raw-sequence sampler for exact bit-for-bit cross-checking against Python analyst.py */
void sample_one_raw(
    const double *p256,
    int32_t N,
    uint64_t seed,
    uint8_t *cells_out
) {
    alias256_t tab;
    build_alias256(p256, &tab);
    xoshiro256pp_t rng;
    rng_seed(&rng, seed);
    for (int32_t i = 0; i < N; ++i) {
        cells_out[i] = draw_cell(&rng, &tab);
    }
}
