"""position, rotation and scale of those models -> model_positions.pkl"""

import os
import pickle
import struct
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from find_barriers import read_u64
from find_objects import last_node_table


def scan_sector(x):
    """(token, position, rotation, scale, DLC condition) of every obstacle model in a sector"""
    f, b, toks = x
    a = np.frombuffer(b, "u1")
    n = len(a)
    if n < 400:
        return []
    c = np.nonzero(
        (a[: n - 360] == 5) & (a[1 : n - 359] == 0) & (a[2 : n - 358] == 0) & (a[3 : n - 357] == 0)
    )[0]
    m = read_u64(a, c + 57)
    k = np.isin(m, toks)
    I = []
    need = {}
    for q, t in zip(c[k].tolist(), m[k].tolist()):
        e = struct.unpack_from("<I", b, q + 81)[0]
        if e > 30:
            continue
        u = struct.unpack_from("<Q", b, q + 85 + 8 * e)[0]
        I.append((q, t, e, u))
        need.setdefault(u, [])
    if not I:
        return []
    tb = last_node_table(b)
    TP = set()
    if tb is not None and tb[1]:
        d = tb[2]
        o = np.argsort(d["u"])
        U = d["u"][o]
        K = np.array(list(need), "u8")
        j = np.clip(np.searchsorted(U, K), 0, len(U) - 1)
        for u, y, g in zip(K.tolist(), (tb[0] + 4 + 56 * o[j]).tolist(), (U[j] == K).tolist()):
            if g:
                need[u].append(int(y))
                TP.add(u)
    mis = np.array(sorted(u for u in need if u not in TP), "u8")
    if len(mis):
        hi = np.unique((mis >> np.uint64(32)).astype("u4"))
        lo = set(mis.tolist())
        for sh in range(4):
            v = np.frombuffer(b, "<u4", (n - sh) // 4, sh)
            if len(hi) > 400:
                p = np.isin(v, hi)
            else:
                p = np.zeros(len(v), bool)
                for g in hi:
                    p |= v == g
            for y in (np.nonzero(p)[0] * 4 + sh - 4).tolist():
                if 0 <= y < n - 60:
                    u = struct.unpack_from("<Q", b, y)[0]
                    if u in lo:
                        need[u].append(y)
    out = []
    for q, t, e, u in I:
        bb = struct.unpack_from("<10f", b, q + 12)
        for y in need[u]:
            if q <= y < q + 93 + 8 * e:
                continue
            v = struct.unpack_from("<3i4f", b, y + 8)
            px = tuple(g / 256.0 for g in v[:3])
            if (
                bb[0] - 30 <= px[0] <= bb[5] + 30
                and bb[2] - 30 <= px[2] <= bb[7] + 30
                and abs(sum(g * g for g in v[3:]) - 1) < 0.05
            ):
                s = struct.unpack_from("<3f", b, q + 93 + 8 * e)
                out.append((t, px, v[3:], s if all(0.05 < abs(z) < 20 for z in s) else (1, 1, 1), b[q + 53]))
                break
    return out


if __name__ == "__main__":
    t0 = time.time()
    sectors = pickle.load(open("sectors.pkl", "rb"))
    model_sizes = pickle.load(open("model_sizes.pkl", "rb"))
    toks = np.array(sorted(model_sizes), "u8")
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        results = [
            x
            for r in ex.map(
                scan_sector,
                [(f, v[1], toks) for f, v in sectors.items() if f.endswith((".aux", ".base"))],
                chunksize=6,
            )
            for x in r
        ]
    pickle.dump(results, open("model_positions.pkl", "wb"))
    print("models", len(results), round(time.time() - t0), "s")
