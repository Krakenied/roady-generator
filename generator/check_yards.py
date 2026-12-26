"""yards and junctions without lanes between their exits: can a truck physically cross them? (0.5
m raster on the paved area)
"""

import collections
import math
import os
import pickle
import re
import struct
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial import cKDTree

from game_files import material, model_looks, read_file
from geometry import lane_curves, variants
from records import origin_index
from tokens import encode_token

junction_defs = pickle.load(open("junction_defs.pkl", "rb"))


def heading(q):
    """horizontal direction of a node rotation"""
    return np.array([-2 * (q[1] * q[3] + q[0] * q[2]), 0, -(1 - 2 * (q[1] ** 2 + q[2] ** 2))])


def connected_exits(a):
    """pairs of exits joined by free ground, for one junction"""
    from PIL import Image, ImageDraw
    from scipy import ndimage

    key, tk, lk, va, zs, q0, org, obstacles_near = a
    k = len(zs)
    try:
        C, nd = lane_curves(junction_defs[tk]["pre"])
        if len(nd) != k:
            return key, None
        d0 = nd[org % k]
        w0 = heading(q0)
        yaw = math.atan2(w0[0], w0[2]) - math.atan2(d0[3], d0[5])
        c_, s_ = math.cos(yaw), math.sin(yaw)
        M = np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
        W0 = np.array(zs[0])

        def T(q):
            """model coordinates -> map coordinates"""
            return (np.asarray(q) - np.array(d0[:3])) @ M.T + W0

        b = read_file(junction_defs[tk]["name"])
        G_ = read_file(junction_defs[tk]["name"][:-1] + "g")
        L = model_looks(junction_defs[tk]["name"])
        ms = L.get(lk) or list(L.values())[0]
        prt = struct.unpack_from("<I", G_, 8)[0]
        po, _, pio = struct.unpack_from("<III", G_, 76)
        V = variants(b)
        vis = V.get(va) or V.get("default")
        z = np.array(zs)
        lo = z.min(0)[[0, 2]] - 140
        hi = z.max(0)[[0, 2]] + 140
        res = 0.5
        SX, SZ = ((hi - lo) / res).astype(int)
        if SX * SZ > 9e6:
            return key, None
        floor = Image.new("1", (int(SX), int(SZ)))
        blocked = Image.new("1", (int(SX), int(SZ)))
        df, dw = ImageDraw.Draw(floor), ImageDraw.Draw(blocked)

        def px(u):
            """map coordinates -> pixel"""
            return tuple(((np.asarray(u) - lo) / res).tolist())

        for i in range(prt):
            t, n, ix, ln, li = struct.unpack_from("<Q4I", G_, po + 24 * i)
            if vis and i < len(vis) and not vis[i]:
                continue
            for qq in range(ix, ix + n):
                q = pio + 100 * qq
                e, v, um, uc, mi = struct.unpack_from("<IIIIi", G_, q)
                if not e:
                    continue
                m = material(ms[mi]) if 0 <= mi < len(ms) else ("", "", "")
                if re.search(r"shadowonly|light|glow|flare|lamp", (m[1] + m[2]).lower()):
                    continue
                st = struct.unpack_from("<i", G_, q + 60)[0]
                pof = struct.unpack_from("<i", G_, q + 64)[0]
                iof = struct.unpack_from("<i", G_, q + 96)[0]
                X = T(np.array(np.ndarray((v, 3), "<f4", G_, pof, (st, 4))))[
                    np.frombuffer(G_, "<u2", e, iof).reshape(-1, 3)
                ]
                nn = np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0])
                r = np.abs(nn[:, 1]) / (np.linalg.norm(nn, axis=1) + 1e-12)
                for t3 in X[r > 0.9]:
                    if (
                        W0[1] - 3 < t3[:, 1].mean() < W0[1] + 3
                        or np.abs(t3[:, 1].mean() - z[:, 1]).min() < 1.5
                    ):
                        df.polygon([px(p[[0, 2]]) for p in t3], fill=1, outline=1)
                g0 = W0[1]
                y = X[:, :, 1]
                s3 = X[(r < 0.5) & (y.max(1) > g0 + 0.5) & (y.min(1) < g0 + 2.5)]
                for t3 in s3:
                    dw.line([px(p[[0, 2]]) for p in t3[[0, 1, 2, 0]]], fill=1)
        for u, v, y in obstacles_near:
            if abs(y - W0[1]) < 4:
                dw.line([px(u), px(v)], fill=1)
        for w in z:
            x, y = px(w[[0, 2]])
            df.ellipse([x - 16, y - 16, x + 16, y + 16], fill=1)
        floor = ndimage.binary_closing(np.array(floor), iterations=2)
        blocked = np.array(blocked)
        free = floor & (ndimage.distance_transform_edt(~blocked) * res > 1.4)
        regions, _n = ndimage.label(free)
        w = []
        for p in z:
            x, y = (int(t) for t in px(p[[0, 2]]))
            w.append(set(np.unique(regions[max(0, y - 8) : y + 9, max(0, x - 8) : x + 9])) - {0})
        return key, {(i, j) for i in range(k) for j in range(k) if i != j and w[i] & w[j]}
    except Exception as e:
        return key, repr(e)[:80]


if __name__ == "__main__":
    from network import is_hidden, junctions, node_table, roads, sectors
    from physical_barriers import arrow_walls, barrier_end, barrier_start, barrier_tree

    def node_position(n):
        """x, y, z in metres"""
        return np.array(node_table[n][1:4]) / 256.0

    t0 = time.time()
    hidden_nodes = {n for r in roads if is_hidden(r) for n in r.nodes}
    guard_tokens = {encode_token("dlc_guard%d" % q) for q in (1, 2, 3)}
    active_walls = [
        ((a[0], a[2]), (b[0], b[2]), a[1])
        for m, a, qa, b, qb, floor in arrow_walls
        if not (m in guard_tokens and floor[1])
    ]
    from scipy.spatial import cKDTree

    wall_tree = cKDTree([((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b, y in active_walls])
    junction_index = {(f, p): i for i, (f, p, ns) in enumerate(junctions)}
    jobs = []
    for f, p, ns, tk, va, lk, g in pickle.load(open("visible_junctions.pkl", "rb")):
        k = len(ns)
        if k < 2 or any(n not in node_table for n in ns) or not any(n in hidden_nodes for n in ns):
            continue
        b = read_file(junction_defs[tk]["pre"])
        h = struct.unpack_from("<14I", b)
        if h[0] == 25 and all(
            any(0 <= e < h[2] for e in struct.unpack_from("<16i", b, h[12] + 104 * j + 40))
            for j in range(h[1])
        ):
            continue
        b_ = sectors[f][1]
        org = origin_index(b_, p, k)
        z = np.array([node_position(n) for n in ns])
        c = z.mean(0)[[0, 2]]
        r = float(np.abs(z[:, [0, 2]] - c).max()) + 150
        obstacles = [
            (tuple(barrier_start[j][[0, 2]]), tuple(barrier_end[j][[0, 2]]), float(barrier_start[j, 1]))
            for j in barrier_tree.query_ball_point(c, r)
        ] + [active_walls[j] for j in wall_tree.query_ball_point(c, r)]
        jobs.append(
            (
                junction_index[f, p],
                tk,
                lk,
                va,
                [tuple(q) for q in z],
                tuple(node_table[ns[0]][4:8]),
                org,
                obstacles,
            )
        )
    print("yards", len(jobs), round(time.time() - t0), "s")
    with ProcessPoolExecutor(min(8, os.cpu_count())) as ex:
        results = dict(ex.map(connected_exits, jobs, chunksize=4))
    pickle.dump(results, open("yards.pkl", "wb"))
    c = collections.Counter()
    for v in results.values():
        c["error" if isinstance(v, str) else "no data" if v is None else "connected" if v else "cut"] += 1
    print(c, round(time.time() - t0), "s", [v for v in results.values() if isinstance(v, str)][:3])
