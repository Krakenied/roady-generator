"""positions of models / curves / buildings from .aux and .base"""

import os
import pickle
import struct
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tokens import encode_token


def last_node_table(b):
    # node table before the visarea list; accept the candidate with sorted uids and unit quaternions
    """(offset, count, records) of the node table at the end of a sector"""
    L = len(b)
    best = None
    for m in range(0, 4000):
        t = L - 4 - 8 * m
        if t < 24:
            break
        if struct.unpack_from("<I", b, t)[0] != m:
            continue
        # vectorised: count at t-56c-4 must equal c
        cmax = (t - 24) // 56
        if cmax < 1:
            continue
        a = np.frombuffer(b, "u1")
        off = t - 4 - 56 * np.arange(1, cmax + 1)
        v = (
            a[off].astype("u4")
            | a[off + 1].astype("u4") << 8
            | a[off + 2].astype("u4") << 16
            | a[off + 3].astype("u4") << 24
        )
        for c in np.nonzero(v == np.arange(1, cmax + 1))[0] + 1:
            p = t - 56 * int(c) - 4
            d = np.frombuffer(
                b,
                np.dtype(
                    [("u", "<u8"), ("p", "<i4", 3), ("q", "<f4", 4), ("b", "<u8"), ("f", "<u8"), ("g", "<u4")]
                ),
                int(c),
                p + 4,
            )
            if (
                (d["u"][1:] >= d["u"][:-1]).all()
                and np.abs((d["q"] ** 2).sum(1) - 1).max() < 0.1
                and (best is None or c > best[1])
            ):
                best = (p, int(c), d)
        if best:
            break
    return best


def scan_sector(a):
    """models, building schemes and curves of one sector with their node positions"""
    f, b, kn = a
    r = last_node_table(b)
    if r is None:
        return f, None, []
    p, c, d = r
    ix = {int(u): i for i, u in enumerate(d["u"])}
    out = []
    # every item owning a node: node.f = item uid. locate items by uid
    P = d["p"] / 256.0
    for ty in (5, 2, 44):
        pat = struct.pack("<I", ty)
        i = b.find(pat, 16, p)
        while i >= 0:
            if i + 100 < p:
                tk = struct.unpack_from("<Q", b, i + 57)[0]
                if (ty, tk) in kn:
                    u = struct.unpack_from("<Q", b, i + 4)[0]
                    ns = []
                    if ty == 5:
                        n = struct.unpack_from("<I", b, i + 81)[0]
                        if n < 30:
                            x = struct.unpack_from("<Q", b, i + 85 + 8 * n)[0]
                            if x in ix:
                                ns = [ix[x]]
                    else:
                        for o in range(i + 65, min(i + 260, p - 8)):
                            x = struct.unpack_from("<Q", b, o)[0]
                            if x in ix and u in (int(d["b"][ix[x]]), int(d["f"][ix[x]])) and ix[x] not in ns:
                                ns.append(ix[x])
                    if ns:
                        out.append(
                            (
                                ty,
                                tk,
                                [tuple(P[k]) + tuple(map(float, d["q"][k])) for k in ns[:2]],
                                b[i + 52 : i + 57],
                            )
                        )
            i = b.find(pat, i + 1, p)
    return f, c, out


if __name__ == "__main__":
    sectors = pickle.load(open("sectors.pkl", "rb"))
    object_defs = pickle.load(open("object_defs.pkl", "rb"))
    kn = {(a, encode_token(k)) for a, k in object_defs}
    t = time.time()
    fs = [(f, sectors[f][1], kn) for f in sectors if f.endswith(".aux") and len(sectors[f][1]) > 60]
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        results = list(ex.map(scan_sector, fs, chunksize=8))
    print(
        len(results),
        "without nodes",
        sum(r[1] is None for r in results),
        "items",
        sum(len(r[2]) for r in results),
        round(time.time() - t, 1),
    )
    pickle.dump([x for r in results for x in r[2]], open("objects.pkl", "wb"))
