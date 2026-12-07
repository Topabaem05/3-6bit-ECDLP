# V-F1 공통 함수 (독립 재분석; 생산자 코드는 쓰지 않는다).
# 외부 파일은 경로 인자로만 받는다. 외부 코드는 실행하지 않는다.
import base64, io, json, zlib
import numpy as np


def load_counts(path):
    """Tippeconnic 계수 JSON -> (dict bitstring->count, meta). 삽입 순서를 보존한다."""
    with open(path) as f:
        d = json.load(f)
    return d["counts"], {k: v for k, v in d.items() if k != "counts"}


def parse_main(bitstring, n):
    """저자 주 코드의 파싱: a = int(key[n:][::-1], 2), b = int(key[:n][::-1], 2)."""
    a = int(bitstring[n:][::-1], 2)
    b = int(bitstring[:n][::-1], 2)
    return a, b


def parse_visual(bitstring, n):
    """저자 시각화 코드(5비트 논문 부록)의 파싱: (bits_to_int(k[:n]), bits_to_int(k[n:]))."""
    return int(bitstring[:n][::-1], 2), int(bitstring[n:][::-1], 2)


def counts_grid(counts, n, parser=parse_main):
    M = 1 << n
    g = np.zeros((M, M), dtype=np.int64)
    for k, v in counts.items():
        a, b = parser(k, n)
        g[a, b] += v
    return g


def decode_bitarray(result_json_path):
    """IBM SamplerV2 결과 JSON의 BitArray -> 샷별 정수(행 순서 그대로), num_bits."""
    with open(result_json_path) as f:
        d = json.load(f)
    pr = d["__value__"]["pub_results"][0]["__value__"]
    fields = pr["data"]["__value__"]["fields"]
    (name, ba), = fields.items()
    arr_enc = ba["__value__"]["array"]["__value__"]
    nbits = ba["__value__"]["num_bits"]
    raw = zlib.decompress(base64.b64decode(arr_enc))
    arr = np.load(io.BytesIO(raw), allow_pickle=False)
    # 바이트는 big-endian으로 묶여 있다(마지막 바이트가 가장 낮은 비트).
    vals = np.zeros(arr.shape[0], dtype=np.int64)
    for j in range(arr.shape[1]):
        vals = (vals << 8) | arr[:, j].astype(np.int64)
    vals &= (1 << nbits) - 1
    return vals, nbits, arr.shape


def int_to_key(v, nbits):
    return format(int(v), "0%db" % nbits)


# ---------- 통계 도구 ----------

def g_stat(grid):
    """독립성 G 통계량 2*sum O log(O/E), E = 행합*열합/N."""
    g = np.asarray(grid, dtype=float)
    N = g.sum()
    E = np.outer(g.sum(1), g.sum(0)) / N
    m = g > 0
    return 2.0 * np.sum(g[m] * np.log(g[m] / E[m]))


def perm_test_G(grid, B, rng):
    """주변분포를 고정한 순열 귀무: 샷 목록에서 b열을 섞는다."""
    g = np.asarray(grid)
    M1, M2 = g.shape
    a_list = np.repeat(np.arange(M1), g.sum(1))
    b_list = np.repeat(np.arange(M2), g.sum(0))
    G0 = g_stat(g)
    cnt = 0
    Gs = np.empty(B)
    for i in range(B):
        bp = rng.permutation(b_list)
        h = np.zeros((M1, M2))
        np.add.at(h, (a_list, bp), 1)
        Gs[i] = g_stat(h)
    p = (1 + np.sum(Gs >= G0 - 1e-9)) / (B + 1)
    return G0, p, float(Gs.mean()), float(np.quantile(Gs, 0.99))


def double_center(f):
    return f - f.mean(1, keepdims=True) - f.mean(0, keepdims=True) + f.mean()


THETAS = np.geomspace(0.05, 0.95, 12)


def pair_logE(n_counts, fj, fi, thetas=THETAS):
    """고정 N 쌍 e-값 log E^{ji}: 셀 계수 n_counts와 통계량 f_j, f_i(같은 모양)."""
    diff = (fj - fi)
    b = np.max(fi - fj)
    Y = diff / b
    m = n_counts > 0
    lw = np.log(1.0 / len(thetas))
    terms = [np.sum(n_counts[m] * np.log1p(t * Y[m])) for t in thetas]
    terms = np.array(terms) + lw
    mx = terms.max()
    return float(mx + np.log(np.sum(np.exp(terms - mx))))
