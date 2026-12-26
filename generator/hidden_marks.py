"""red marks for hidden roads that can be entered -> hidden_marks_raw.pkl (same format as
visible_marks.pkl, category H)
"""

import collections
import math
import pickle

import numpy as np

from surfaces import (
    free_half_width,
    heading,
    hermite,
    node_position,
    node_table,
    road_curve,
    road_looks,
    road_surface,
    roads,
    sectors,
)

junctions = pickle.load(open("junctions.pkl", "rb"))
full, part, pj, reached = pickle.load(open("reached.pkl", "rb"))
# leave out groups shorter than 50 m in total: they are only stubs at junctions
parent = {}


def find_root(x):
    """representative of a group (union-find)"""
    while parent.setdefault(x, x) != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for i in full:
    parent[find_root(roads[i].start)] = find_root(roads[i].end)
for i in pj:
    for n, m in pj[i]:
        parent[find_root(n)] = find_root(m)
_hn = {n for i in full for n in roads[i].nodes} | {n for i, n in part}
for f, p, nn in junctions:  # stubs meeting at one junction count together
    z_ = [n for n in nn if n in _hn]
    for n in z_[1:]:
        parent[find_root(z_[0])] = find_root(n)
tot = collections.Counter()
for i in full:
    tot[find_root(roads[i].start)] += roads[i].length
for (i, n), d in part.items():
    tot[find_root(n)] += d
open_roads = sorted(i for i in full if tot[find_root(roads[i].start)] >= 50)
open_junctions = sorted(i for i in pj if pj[i] and tot[find_root(next(iter(pj[i]))[0])] >= 50)
part = {k: d for k, d in part.items() if tot[find_root(k[1])] >= 50 and d >= 8}
segments = {}
degree = collections.Counter()
start = {}
at = {}
for i in open_roads:
    r = roads[i]
    a, b = r.start, r.end
    P, t = road_curve(r)
    segments[i] = (
        a,
        b,
        P,
        t / (np.linalg.norm(t, axis=1)[:, None] + 1e-9),
        min(free_half_width(road_looks[r.look]), 16.0),
        r.flag_bytes[6],
        road_surface(r),
    )
    degree[a] += 1
    degree[b] += 1
    start.setdefault(a, []).append(i)
    at.setdefault(a, []).append(i)
    at.setdefault(b, []).append(i)
junction_count = collections.Counter(n for i in open_junctions for n in junctions[i][2])
visible_nodes = set()
for r in roads:
    if not r.flag_bytes[3] & 2:
        visible_nodes |= {r.start, r.end}


def next_segment(i):
    """the road that simply continues this one, if any"""
    b = segments[i][1]
    if degree[b] != 2 or junction_count[b] or len(start.get(b, ())) != 1:
        return None
    j = start[b][0]
    return j if j != i and segments[j][4:] == segments[i][4:] else None


following = {i: next_segment(i) for i in segments}
has = {j for j in following.values() if j is not None}
marks = []
done = set()
for i in [i for i in segments if i not in has] + list(segments):
    if i in done:
        continue
    chain = []
    while i is not None and i not in done:
        done.add(i)
        chain.append(i)
        i = following[i]
    P = np.concatenate([segments[chain[0]][2]] + [segments[j][2][1:] for j in chain[1:]])
    t = np.concatenate([segments[chain[0]][3]] + [segments[j][3][1:] for j in chain[1:]])
    marks.append(("H", segments[chain[0]][5], P, segments[chain[0]][4], "road", t))
    sc = segments[chain[0]][6]
    if sc:
        marks.append((sc, segments[chain[0]][5], P, segments[chain[0]][4], "mid", t))
nr = len(marks)
c = 0


def half_width(n):
    """half width of the unmarked middle at a node"""
    w = [segments[k][4] for k in at.get(n, ())]
    return min(w) if w else visible_width.get(n, 6.0)


visible_width = {}
for r in roads:
    if not r.flag_bytes[3] & 2:
        for n in (r.start, r.end):
            visible_width[n] = min(free_half_width(road_looks[r.look]), 16.0)
# roads that end at a blocker: draw only the part that can be reached
for (i, n), d in part.items():
    r = roads[i]
    a, b = r.start, r.end
    P, t = road_curve(r)
    if n == b:
        P = P[::-1]
        t = -t[::-1]
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    k = max(2, int((l <= d).sum()))
    w = min(free_half_width(road_looks[r.look]), 16.0)
    g = r.flag_bytes[6]
    sc = road_surface(r)
    marks.append(("H", g, P[:k], w, "road", t[:k]))
    if sc:
        marks.append((sc, g, P[:k], w, "mid", t[:k]))
# secret junctions (own flag, bit 5): like the secret roads, the game draws them only once
# discovered
secret_surfaces = collections.defaultdict(set)
visible_road_nodes = set()
for r in roads:
    x = r.flag_bytes
    L_ = road_looks[r.look]
    if (
        x[3] & 2
        or not (L_["lanes_right"] or L_["lanes_left"])
        or any("train" in q or "tram" in q for q in L_["lanes_right"] + L_["lanes_left"])
    ):
        continue
    for n in r.nodes:
        visible_road_nodes.add(n)
        if x[2] & 1:
            secret_surfaces[n].add(road_surface(r))
hidden_road_nodes = {n for i in full for n in roads[i].nodes} | {n for (i, n) in part}
shared = collections.Counter(n for f, p, nn in junctions if not sectors[f][1][p + 54] & 2 for n in nn)
ns_ = 0
for i, (f, p, nn) in enumerate(junctions):
    b_ = sectors[f][1]
    if b_[p + 54] & 2 or not b_[p + 52] & 32 or any(n not in node_table for n in nn):
        continue
    u = [n for n in nn if n in visible_road_nodes or n in hidden_road_nodes or shared[n] > 1]
    if len(u) < 2:
        continue
    pj[i] = {(a, b) for a in u for b in u if a != b}
    open_junctions.append(i)
    ns_ += 1
print("secret junctions", ns_)
# hidden junctions: outline drawn from each arm to the next one
for i in open_junctions:
    f, p, nn = junctions[i]
    g = sectors[f][1][p + 53]
    u = sorted({n for e in pj[i] for n in e})
    X = np.array([node_position(n) for n in u])
    ctr = np.mean([node_position(n) for n in nn], 0) if len(u) < 3 else X.mean(0)
    o = []
    for x, n in zip(X, u):
        d = heading(node_table[n][4:8])[[0, 2]]
        d = d / np.linalg.norm(d)
        o.append(d if d @ (x - ctr)[[0, 2]] >= 0 else -d)
    k = sorted(range(len(u)), key=lambda q: math.atan2(*(X[q] - ctr)[[2, 0]]))
    if len(u) < 2 or np.linalg.norm(X.max(0) - X.min(0)) > 300:
        continue
    for q in range(len(k)):
        a, b = k[q], k[(q + 1) % len(k)]
        pa = np.array([-o[a][1], o[a][0]])
        pb = np.array([o[b][1], -o[b][0]])
        A = X[a].copy()
        B = X[b].copy()
        A[[0, 2]] += pa * (half_width(u[a]) + 3.5)
        B[[0, 2]] += pb * (half_width(u[b]) + 3.5)
        l = float(np.linalg.norm(B - A))
        if l < 1:
            continue
        m0 = np.array([-o[a][0], 0, -o[a][1]]) * l
        m1 = np.array([o[b][0], 0, o[b][1]]) * l
        P, t = hermite(A, B, m0, m1, l)
        t = np.where(np.linalg.norm(t, axis=1)[:, None] < 1e-6, (B - A)[[0, 2]], t)
        marks.append(("H", g, P, 3.5, "edge", t))
        c += 1
    sc = {segments[j][6] for n in u for j in at.get(n, ())} | {
        q for n in u for q in secret_surfaces.get(n, ())
    }
    if len(sc) == 1 and None not in sc:
        sc = sc.pop()
        for x, d in zip(X, o):
            e = ctr if len(u) > 2 else X.mean(0)
            l = float(np.linalg.norm(e - x))
            if l > 1:
                P, t = hermite(x, e, np.array([-d[0], 0, -d[1]]) * l, (e - x), l)
                marks.append((sc, g, P, 6.0, "mid", t))
# secret roads: drawn by the game only once discovered -> red border, middle left free for the
# game's own colour
sec = collections.Counter()
for r in roads:
    x = r.flag_bytes
    L_ = road_looks[r.look]
    if (
        x[3] & 2
        or not x[2] & 1
        or not (L_["lanes_right"] or L_["lanes_left"])
        or any("train" in q or "tram" in q for q in L_["lanes_right"] + L_["lanes_left"])
    ):
        continue
    a, b = r.start, r.end
    P, t = road_curve(r)
    k = road_surface(r)
    marks.append(("H", x[6], P, free_half_width(L_), "road", t))
    sec[k, "n"] += 1
    sec[k, "m"] += round(r.length)
print("secret roads", dict(sec))
mid = collections.Counter()
for o in marks:
    if o[4] == "mid":
        mid[o[0]] += round(np.linalg.norm(np.diff(o[2], axis=0), axis=1).sum())
print("centre lines, m", dict(mid))
print(
    "roads",
    len(open_roads),
    "-> chains",
    nr,
    "junction edges",
    c,
    "km",
    round(sum(np.linalg.norm(np.diff(o[2], axis=0), axis=1).sum() for o in marks if o[4] == "road") / 1000),
)
pickle.dump(marks, open("hidden_marks_raw.pkl", "wb"))
