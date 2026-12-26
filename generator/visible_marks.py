"""marks for roads the game draws: (category, dlc guard, pts[n,3], half width, kind, tangents) ->
visible_marks.pkl
"""

import collections
import math
import pickle

import numpy as np

from records import origin_index
from surfaces import (
    free_half_width,
    heading,
    hermite,
    hermite_tangents,
    node_position,
    node_table,
    road_looks,
    road_surface,
    roads,
    sectors,
)

visible_junctions = pickle.load(open("visible_junctions.pkl", "rb"))
lane_surfaces = pickle.load(open("junction_surfaces.pkl", "rb"))
junction_defs = pickle.load(open("junction_defs.pkl", "rb"))
node_half_width = {}
_f, _p, _pj, reached_nodes = pickle.load(open("reached.pkl", "rb"))
marks = []
stats = collections.Counter()
visroad = collections.Counter()
anyroad = collections.Counter()
for r in roads:
    h = r.flag_bytes[3] & 2
    L = road_looks[r.look]
    rail = any("train" in x or "tram" in x for x in L["lanes_right"] + L["lanes_left"])
    for n in (r.start, r.end):
        if not h and not rail:
            visroad[n] += 1
for r in roads:
    fl = r.flag_bytes
    if fl[3] & 2:
        continue
    c = road_surface(r)
    if not c:
        continue
    a, b = r.start, r.end
    L = r.length
    p, q = node_position(a), node_position(b)
    m0, m1 = heading(node_table[a][4:8]) * L, heading(node_table[b][4:8]) * L
    node_half_width[a] = node_half_width[b] = free_half_width(road_looks[r.look])
    n = max(2, int(math.ceil(L / 4)) + 1)
    t = np.linspace(0, 1, n)[:, None]
    marks.append(
        (
            c,
            fl[6],
            (2 * t**3 - 3 * t**2 + 1) * p
            + (t**3 - 2 * t**2 + t) * m0
            + (3 * t**2 - 2 * t**3) * q
            + (t**3 - t**2) * m1,
            free_half_width(road_looks[r.look]),
            "sec" if fl[2] & 1 else "road",
            hermite_tangents(t, p, q, m0, m1),
        )
    )
    stats["road", c] += L
junction_count = collections.Counter(n for x in visible_junctions for n in x[2])
res = []
for f, p, ns, tk, va, lk, g in visible_junctions:
    z = lane_surfaces.get((tk, lk, va))
    if not z:
        continue
    if len(ns) > 1 and sectors[f][1][p + 52] & 32:
        continue  # secret junction: marked together with the secret roads (hidden_marks.py)
    if not any(q in tuple("GDCBW") for x, c in z[0] for q in c):
        continue
    nm = junction_defs[tk]["name"]
    if len(z[1]) != len(ns):
        stats["nodecount"] += 1
        continue
    b = sectors[f][1]
    org = origin_index(b, p, len(ns))
    k = len(ns)
    loc = np.array([z[1][(i + org) % k][:3] for i in range(k)])
    arm_positions = np.array([node_position(n) for n in ns])
    d0 = z[1][org % k][3:6]
    w0 = heading(node_table[ns[0]][4:8])
    best = None
    for sgn in (1, -1):
        yaw = math.atan2(sgn * w0[0], sgn * w0[2]) - math.atan2(d0[0], d0[2])
        c_, s_ = math.cos(yaw), math.sin(yaw)
        M = np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
        X = (loc - loc[0]) @ M.T + arm_positions[0]
        e = np.abs((X - arm_positions)[:, [0, 2]]).max()
        if best is None or e < best[0] - 1e-3:
            best = (e, M, sgn)
    res.append((k, best[0], best[2]))
    if best[0] > 5:
        stats["badfit"] += 1
        continue
    M = best[1]
    okn = np.array([visroad[n] > 0 or junction_count[n] > 1 for n in ns])
    acc = {}
    first = len(marks)
    if k == 2 and 1 < np.linalg.norm(arm_positions[1] - arm_positions[0]) < 100:
        # short connector between two roads: draw it exactly like a road
        allc = [q for x, cs in z[0] for q in cs if q]
        sp = collections.Counter(q for q in allc if q in "GDCBW")
        c, nn = sp.most_common(1)[0]
        if nn > 0.5 * len(allc):
            v = arm_positions[1] - arm_positions[0]
            l = np.linalg.norm(v)
            ds = []
            for n in ns:
                d = heading(node_table[n][4:8])
                ds.append(d * l * (1 if d @ v >= 0 else -1))
            H, barrier_tree = hermite(arm_positions[0], arm_positions[1], ds[0], ds[1], l)
            A = np.concatenate([(x - loc[0]) @ M.T + arm_positions[0] for x, _ in z[0]])
            if np.linalg.norm(A[:, None, [0, 2]] - H[None][:, :, [0, 2]], axis=2).min(1).max() < 10:
                marks.append(
                    (
                        c,
                        g,
                        H,
                        node_half_width.get(ns[0], node_half_width.get(ns[1], 6.0)),
                        "road",
                        barrier_tree,
                    )
                )
                stats["connector"] += 1
                continue
    if k >= 3 and all(n in node_table for n in ns):
        # junction lying on this surface: border from arm to arm, like the roads around it
        allc = [q for x, cs in z[0] for q in cs if q]
        c, nn = (collections.Counter(q for q in allc if q in "GDCBW").most_common(1) or [("", 0)])[0]
        arm = [j for j, n in enumerate(ns) if visroad[n] > 0 or n in reached_nodes]
        if (
            nn > 0.6 * len(allc)
            and len(arm) >= 2
            and np.linalg.norm(np.ptp(arm_positions[arm][:, [0, 2]], axis=0)) < 120
        ):
            ctr = arm_positions.mean(0) if len(arm) < 3 else arm_positions[arm].mean(0)
            od = {}
            for j in arm:
                d = heading(node_table[ns[j]][4:8])[[0, 2]]
                d = d / np.linalg.norm(d)
                od[j] = d if d @ (arm_positions[j] - ctr)[[0, 2]] >= 0 else -d
            arm.sort(key=lambda j: math.atan2(arm_positions[j][2] - ctr[2], arm_positions[j][0] - ctr[0]))
            for u, v in zip(arm, arm[1:] + arm[:1]):
                A, B = arm_positions[u].copy(), arm_positions[v].copy()
                h = [node_half_width.get(ns[j], 6.0) + 5 for j in (u, v)]
                A[[0, 2]] += np.array([-od[u][1], od[u][0]]) * h[0]
                B[[0, 2]] += np.array([od[v][1], -od[v][0]]) * h[1]
                l = float(np.linalg.norm(B - A))
                if l < 1:
                    continue
                H, barrier_tree = hermite(
                    A, B, np.array([-od[u][0], 0, -od[u][1]]) * l, np.array([od[v][0], 0, od[v][1]]) * l, l
                )
                barrier_tree = np.where(
                    np.linalg.norm(barrier_tree, axis=1)[:, None] < 1e-6, (B - A)[[0, 2]], barrier_tree
                )
                marks.append((c, g, H, 5.0, "edge", barrier_tree))
            stats["junction"] += 1
            continue
    for x, cs in z[0]:
        # fill unknown gaps from neighbours
        cs = list(cs)
        for i in range(1, len(cs)):
            if cs[i] is None:
                cs[i] = cs[i - 1]
        for i in range(len(cs) - 2, -1, -1):
            if cs[i] is None:
                cs[i] = cs[i + 1]
        w = (x - loc[0]) @ M.T + arm_positions[0]
        i = 0
        while i < len(cs):
            j = i
            while j < len(cs) and cs[j] == cs[i]:
                j += 1
            c = cs[i]
            seg = w[i : j + 1] if j < len(cs) else w[i:j]
            if c in tuple("GDCBW") and not (c == "C" and "gas" in nm) and len(seg) >= 2:
                near = np.linalg.norm(
                    seg[:, None, [0, 2]] - arm_positions[None][:, :, [0, 2]], axis=2
                ).argmin(1)
                if k <= 2 or okn[near].mean() > 0.5:
                    old = acc.setdefault(c, [])
                    cov = False
                    if old:
                        O = np.concatenate(old)
                        dd = np.linalg.norm(seg[:, None, [0, 2]] - O[None][:, :, [0, 2]], axis=2).min(1)
                        cov = (dd < 4).mean() > 0.7
                    if not cov:
                        old.append(seg)
                        marks.append((c, g, seg, 7.0, "pref", None))
                        stats["pref", c] += np.linalg.norm(np.diff(seg, axis=0), axis=1).sum()
                else:
                    stats["deadend"] += 1
            i = j
    # stray specks: a junction with only a few metres of this surface
    tot = collections.Counter()
    for l_ in marks[first:]:
        tot[l_[0]] += np.linalg.norm(np.diff(l_[2], axis=0), axis=1).sum()
    keep = [l_ for l_ in marks[first:] if tot[l_[0]] >= 15]
    stats["specks"] += len(marks) - first - len(keep)
    marks[first:] = keep
print({k: round(float(v)) for k, v in stats.items()})
r = np.array([(a, b, c) for a, b, c in res])
print(
    "fit err >0.5m:",
    (r[:, 1] > 0.5).sum(),
    "of",
    len(r),
    "sign",
    collections.Counter(r[r[:, 0] > 1][:, 2]),
    collections.Counter(r[r[:, 0] == 1][:, 2]),
)
pickle.dump(marks, open("visible_marks.pkl", "wb"))
print(len(marks))
