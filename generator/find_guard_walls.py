"""arrow walls that no def file declares (dlc_guard1..3) and other building schemes -> schemes.pkl"""

import collections
import os
import pickle
import struct
from concurrent.futures import ProcessPoolExecutor

from find_objects import last_node_table
from tokens import decode_token, encode_token


def scan_sector(a):
    """building schemes of one sector: (token, node offset, flags, start, end)"""
    f, b = a
    r = last_node_table(b)
    c = []
    if r is None:
        return c
    p, n, d = r
    ix = {int(u): i for i, u in enumerate(d["u"])}
    i = b.find(b"\2\0\0\0", 16, p)
    while i >= 0:
        if i + 90 < p:
            (u,) = struct.unpack_from("<Q", b, i + 4)
            (t,) = struct.unpack_from("<Q", b, i + 57)
            if 0 < t < 38**12:
                # two own nodes right after token + look
                for o in (65, 73):
                    x, y = struct.unpack_from("<QQ", b, i + o)
                    if x in ix and y in ix and u in (int(d["f"][ix[x]]), int(d["b"][ix[x]])):
                        c.append(
                            (
                                t,
                                o,
                                b[i + 52 : i + 57],
                                tuple(d["p"][ix[x]] / 256.0),
                                tuple(d["p"][ix[y]] / 256.0),
                            )
                        )
                        break
        i = b.find(b"\2\0\0\0", i + 1, p)
    return c


if __name__ == "__main__":
    sectors = pickle.load(open("sectors.pkl", "rb"))
    object_defs = pickle.load(open("object_defs.pkl", "rb"))
    kn = {encode_token(k) for t, k in object_defs if t == 2}
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        results = [
            x
            for r in ex.map(
                scan_sector,
                [(f, v[1]) for f, v in sectors.items() if f.endswith(".aux") and len(v[1]) > 60],
                chunksize=8,
            )
            for x in r
        ]
    c = collections.Counter(x[0] for x in results)
    u = {decode_token(k): n for k, n in c.items() if k not in kn}
    print("schemes", len(results), "undeclared", {k: n for k, n in u.items() if k.startswith("dlc_guard")})
    pickle.dump(results, open("schemes.pkl", "wb"))
