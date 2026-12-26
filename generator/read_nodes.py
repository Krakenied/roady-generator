"""node tables of the sectors -> nodes.pkl"""

import collections
import pickle
import struct


def find_node_table(b):
    """node table: count u32, 56-byte nodes, then u32 m + m*u64 visarea children, EOF"""
    L = len(b)
    r = []
    for m in range(0, 20000):
        t = L - 4 - 8 * m
        if t < 20:
            break
        if struct.unpack_from("<I", b, t)[0] != m:
            continue
        # nodes end at t; find count c with t-56c-4 holding c
        c = 1
        while t - 56 * c - 4 >= 20:
            if struct.unpack_from("<I", b, t - 56 * c - 4)[0] == c:
                r.append((t - 56 * c - 4, c, m))
            c += 1
        if t >= 24 and struct.unpack_from("<I", b, t - 4)[0] == 0:
            r.append((t - 4, 0, m))
        if r and r[-1][1] > 0:
            break
    return r


if __name__ == "__main__":
    sectors = pickle.load(open("sectors.pkl", "rb"))
    node_table = {}
    node_tables = {}
    amb = 0
    tail = collections.Counter()
    for f in sectors:
        if not f.endswith(".base"):
            continue
        b = sectors[f][1]
        r = find_node_table(b)
        g = []
        for p, c, m in r:
            ok = all(
                0.9 < sum(x * x for x in struct.unpack_from("<4f", b, p + 4 + 56 * i + 20)) < 1.1
                for i in range(0, c, max(1, c // 50))
            )
            if ok:
                g.append((p, c, m))
        tail[(len(r), len(g))] += 1
        if not g:
            print("none", f, len(b), struct.unpack_from("<I", b, 16)[0], r[:3])
            continue
        g = max(g, key=lambda x: x[1])
        node_tables[f] = g
        for i in range(g[1]):
            q = struct.unpack_from("<Q3i4fQQI", b, g[0] + 4 + 56 * i)
            node_table[q[0]] = (f,) + q[1:]
    print(tail, len(node_table), collections.Counter(t[2] for t in node_tables.values()).most_common(5))
    pickle.dump((node_table, node_tables), open("nodes.pkl", "wb"))
