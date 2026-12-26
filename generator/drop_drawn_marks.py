"""post-processing: red marks only where the game draws nothing. Covered stretches with a special
surface become ordinary (visible) marks.
"""

import collections
import pickle

import numpy as np
from matplotlib.path import Path
from scipy.spatial import cKDTree

from network import (
    is_hidden,
    junction_hidden,
    junctions,
    node_table,
    road_kind,
    road_looks,
    roads,
    sectors,
)

hidden_marks = pickle.load(open("hidden_marks_raw.pkl", "rb"))
_overlays, map_areas = pickle.load(open("map_areas.pkl", "rb"))
visible_marks = pickle.load(open("visible_marks.pkl", "rb"))
grid = collections.defaultdict(list)
CELL = 64
polygons = []


def node_position(n):
    """x, y, z in metres"""
    return np.array(node_table[n][1:4]) / 256.0


for f, p, u, fl, col, ns in map_areas:
    if len(ns) < 3 or bytes.fromhex(fl)[0] & 16:
        continue  # bit 16 = secret area, drawn only once discovered
    q = np.array([node_position(n)[[0, 2]] for n in ns])
    k = len(polygons)
    polygons.append((Path(q), col, q))
    a, b = q.min(0) // CELL, q.max(0) // CELL
    if (b - a).max() > 60:
        continue
    for x in range(int(a[0]), int(b[0]) + 1):
        for z in range(int(a[1]), int(b[1]) + 1):
            grid[x, z].append(k)


def heading(q):
    """horizontal direction of a node rotation"""
    return np.array([-2 * (q[1] * q[3] + q[0] * q[2]), 0, -(1 - 2 * (q[1] ** 2 + q[2] ** 2))])


def road_curve(r):
    """points every 4 m along a road"""
    a, b = node_table[r.start], node_table[r.end]
    p, q = node_position(r.start), node_position(r.end)
    l = r.length
    n = max(2, int(l / 4) + 1)
    t = np.linspace(0, 1, n)[:, None]
    return (
        (2 * t**3 - 3 * t**2 + 1) * p
        + (t**3 - 2 * t**2 + t) * heading(a[4:8]) * l
        + (3 * t**2 - 2 * t**3) * q
        + (t**3 - t**2) * heading(b[4:8]) * l
    )[:, [0, 2]]


visible_points = np.concatenate(
    [
        road_curve(r)
        for r in roads
        if not is_hidden(r)
        and not r.flag_bytes[2] & 1
        and road_kind(road_looks[r.look]) not in ("rail", "nolane")
    ]
)
visible_tree = cKDTree(visible_points)
# visible junctions: straight arm lines
junction_points = []
for (f, p, ns), h in zip(junctions, junction_hidden):
    if h or any(n not in node_table for n in ns) or len(ns) < 2 or sectors[f][1][p + 52] & 32:
        continue  # bit 5 = secret junction, not drawn
    z = np.array([node_position(n)[[0, 2]] for n in ns])
    m = z.mean(0)
    for w in z:
        junction_points.append(
            m + (w - m) * np.linspace(0, 1, max(2, int(np.hypot(*(w - m)) / 4) + 1))[:, None]
        )
junction_tree = cKDTree(np.concatenate(junction_points))


def coverage(X):
    """for each point: inside a map area, on a visible road, on a visible junction"""
    a = np.zeros(len(X), bool)
    for i, x in enumerate(X):
        a[i] = any(
            polygons[k][1] in (0, 1) and polygons[k][0].contains_point(x)
            for k in grid.get((int(x[0] // CELL), int(x[1] // CELL)), ())
        )
    return a, visible_tree.query(X)[0] < 4.5, junction_tree.query(X)[0] < 6


result = []
stats = collections.Counter()


def polyline_length(P):
    """length in metres"""
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


for h in hidden_marks:
    c, g, P, w, k, t = h
    X = P[:, [0, 2]]
    a, v, j = coverage(X)
    if k == "edge" and c == "H":
        if (a | v).mean() > 0.5:
            stats["junction outline"] += 1
            continue
        result.append(h)
        continue
    if (
        c == "H" and not a.any() and v.mean() > 0.5
    ):  # lies on a visible road (touching a junction is not enough)
        stats["on a visible road"] += 1
        continue
    m = a.copy()
    n = len(m)
    if m.mean() > 0.8:
        m[:] = True
    # ignore crossings shorter than 12 m
    i = 0
    while i < n:
        q = i
        while q < n and m[q] == m[i]:
            q += 1
        if m[i] and not (i == 0 and q == n) and polyline_length(P[i:q]) < 12:
            m[i:q] = False
        i = q
    i = 0
    while i < n:
        q = i
        while q < n and m[q] == m[i]:
            q += 1
        s, e = max(0, i - (0 if i == 0 else 1)), q
        if e - s >= 2 and polyline_length(P[s:e]) >= (8 if n != e - s else 0):
            seg = (c, g, P[s:e], w, k, t[s:e])
            if not m[i]:
                result.append(seg)
            else:
                stats[c, "covered m"] += round(polyline_length(P[s:e]))
                if c != "H" and k == "mid":
                    result.append((c, g, P[s:e], w, "road", t[s:e]))
        i = q
covered_secret = set()
for l in visible_marks:
    if l[4] == "sec" and coverage(l[2][:, [0, 2]])[0].mean() > 0.5:
        covered_secret.add(tuple(np.round(l[2][0], 1)) + tuple(np.round(l[2][-1], 1)))
pickle.dump(result, open("hidden_marks.pkl", "wb"))
pickle.dump(covered_secret, open("covered_secret.pkl", "wb"))
print(dict(stats), "lines", len(hidden_marks), "->", len(result))
