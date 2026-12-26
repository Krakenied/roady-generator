"""structural check of the finished package: every sector must equal the original plus our own
items and nodes
"""

import pickle
import struct
import sys
import zipfile

z = zipfile.ZipFile(sys.argv[1])
assert z.testzip() is None
sectors = pickle.load(open("sectors.pkl", "rb"))
node_table, node_tables = pickle.load(open("nodes.pkl", "rb"))
allu = set()
n = 0
for f in z.namelist():
    if not f.endswith(".base"):
        continue
    b = z.read(f)
    k = f.split("/")[-1]
    o = sectors[k][1]
    p, c, m = node_tables[k]
    oi = struct.unpack_from("<I", o, 16)[0]
    ni = struct.unpack_from("<I", b, 16)[0]
    q = p
    for i in range(ni - oi):
        q += (
            65 + 8 * struct.unpack_from("<I", b, q + 57)[0] if struct.unpack_from("<I", b, q)[0] == 42 else 73
        )
    g = (q, struct.unpack_from("<I", b, q)[0], m)
    assert len(b) == q + 4 + 56 * g[1] + 4 + 8 * m
    assert g[2] == m and b[:16] == o[:16] and b[20:p] == o[20:p]
    u = [struct.unpack_from("<Q", b, g[0] + 4 + 56 * i)[0] for i in range(g[1])]
    assert u == sorted(u) and len(set(u)) == len(u)
    us = set(u)
    assert b[g[0] + 4 + 56 * g[1] :] == o[p + 4 + 56 * c :]
    q = p
    last = 0
    for i in range(ni - oi):
        ty, iu = struct.unpack_from("<IQ", b, q)
        assert ty in (18, 42) and iu > last and iu not in allu
        last = iu
        allu.add(iu)
        if ty == 42:
            k2 = struct.unpack_from("<I", b, q + 57)[0]
            ns = struct.unpack_from("<%dQ" % k2, b, q + 61)
            q += 65 + 8 * k2
        else:
            ns = struct.unpack_from("<Q", b, q + 65)
            q += 73
        assert all(x in us for x in ns)
        n += 1
    assert q == g[0]
print("OK", n, "items;", sum(f.endswith(".base") for f in z.namelist()), "sectors")
