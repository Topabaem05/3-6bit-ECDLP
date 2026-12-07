# load_data.py — loaders for the public Tippeconnic data (own code; reads JSON only).
# Published parsing (arXiv:2507.10592 code listing; experiment76 listing):
#   def bits_to_int(bs): return int(bs[::-1], 2)
#   counts = {(bits_to_int(k[N_Q:]), bits_to_int(k[:N_Q])): v for k, v in counts_raw.items()}
import json, base64, zlib, io
import numpy as np


def bits_to_int(bs):
    return int(bs[::-1], 2)


def parse_key(key, n):
    """published convention: a = bits_to_int(key[n:]), b = bits_to_int(key[:n])"""
    return bits_to_int(key[n:]), bits_to_int(key[:n])


def load_counts_grid(path, n):
    d = json.load(open(path))
    M = 2 ** n
    G = np.zeros((M, M), dtype=np.int64)
    for k, v in d["counts"].items():
        if len(k) != 2 * n:
            raise ValueError(f"unexpected key length {k}")
        a, b = parse_key(k, n)
        G[a, b] += int(v)
    meta = {kk: d[kk] for kk in d if kk != "counts"}
    return G, meta


def load_bitarray_keys(path):
    """Decode qiskit_ibm_runtime RuntimeEncoder ndarray (base64(zlib(np.save))) without pickle.
    Returns the list of per-shot keys (strings, highest clbit leftmost) in row order."""
    d = json.load(open(path))
    pr = d["__value__"]["pub_results"][0]["__value__"]
    fld = pr["data"]["__value__"]["fields"]["c"]["__value__"]
    num_bits = int(fld["num_bits"])
    raw = zlib.decompress(base64.b64decode(fld["array"]["__value__"]))
    arr = np.load(io.BytesIO(raw), allow_pickle=False)
    vals = [int.from_bytes(bytes(row), "big") for row in arr]
    keys = [format(v, f"0{num_bits}b") for v in vals]
    return keys, arr.shape, num_bits


def keys_to_cells(keys, n):
    return np.array([parse_key(k, n) for k in keys], dtype=np.int64)


def grid_to_cells(G, rng=None):
    """Expand a count grid into a list of shots (u, v); optionally shuffled by rng."""
    M = G.shape[0]
    idx = np.repeat(np.arange(M * M), G.ravel())
    if rng is not None:
        idx = rng.permutation(idx)
    return np.stack([idx // M, idx % M], axis=1)
