"""surface under every lane of every junction type -> junction_surfaces.pkl"""

import collections
import os
import pickle
import time
from concurrent.futures import ProcessPoolExecutor

from geometry import lane_curves, surface_triangles, surface_under

junction_defs = pickle.load(open("junction_defs.pkl", "rb"))


def junction_lanes_surface(k):
    """surface under every lane of one junction kind"""
    t, l, v = k
    try:
        surface_triangles.bad = surface_triangles.ok = 0
        g = surface_triangles(junction_defs[t]["name"], l, v)
        if g is None:
            return k, None, surface_triangles.bad, surface_triangles.ok
        c, nd = lane_curves(junction_defs[t]["pre"])
        return k, ([(x, surface_under(*g, x)) for x in c], nd), surface_triangles.bad, surface_triangles.ok
    except Exception as e:
        return k, repr(e), 0, 0


if __name__ == "__main__":
    visible_junctions = pickle.load(open("visible_junctions.pkl", "rb"))
    kinds = sorted({(x[3], x[5], x[4]) for x in visible_junctions})
    print(len(kinds))
    t = time.time()
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        results = list(ex.map(junction_lanes_surface, kinds, chunksize=20))
    pickle.dump({r[0]: r[1] for r in results}, open("junction_surfaces.pkl", "wb"))
    print(
        time.time() - t,
        collections.Counter(type(r[1]).__name__ for r in results),
        sum(r[2] for r in results),
        sum(r[3] for r in results),
    )
    print(collections.Counter(r[1] for r in results if isinstance(r[1], str)).most_common(6))
    n = collections.Counter((x[3], x[5], x[4]) for x in visible_junctions)
    Q = collections.Counter()
    for r in results:
        if isinstance(r[1], tuple):
            for x, c in r[1][0]:
                for q in c:
                    Q[q] += n[r[0]] * 2
    print(Q)
