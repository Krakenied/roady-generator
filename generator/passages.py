"""Physical reachability, any manoeuvre allowed (wrong way, reversing, turning round). What stops a truck:

- arrow walls and physical barriers
- the divider between carriageways (roads with a median offset)
- no room before a wall to swing from one ramp into the next
"""

import functools
import math
import pickle
import struct
import sys
import time

import numpy as np

from arrow_walls import (
    heading,
    hermite,
    inward,
    node_position,
    road_curve,
    visible_road_nodes,
    wall_distance,
)
from corridors import (
    divided,
    median,
    near_wall,
    node_median,
    node_pose,
    offset_curve,
    t0,
    used_roads,
    wall_tree,
)
from game_files import read_file
from geometry import lane_curves
from network import (
    connected,
    is_hidden,
    junction_hidden,
    junctions,
    node_table,
    road_looks,
    roads,
    sectors,
)
from physical_barriers import barrier_distance
from records import origin_index
from tokens import decode_token

PART, PARTS = int(sys.argv[1]), int(sys.argv[2])


divided_roads = [i for i in used_roads if divided(i)]
for i in divided_roads:
    median[i] = 0.01
print("roads with a barrier along the middle", len(divided_roads), round(time.time() - t0), "s")
for i in used_roads:
    if median[i]:
        node_median[roads[i].start] = node_median[roads[i].end] = median[i]


def left_hand_traffic(p):
    """is this point in the United Kingdom?"""
    return -64000 < p[0] < -27000 and -58000 < p[2] < -5000


def drive_road(i, c):
    """None if corridor c of road i can be driven, else distances to the wall from both ends"""
    r = roads[i]
    hh = (
        is_hidden(r) or median[i] == 0.01
    )  # lanes fenced off along a visible road can be closed with blocks too
    if not near_wall[i] and not hh:
        return None
    P = road_curve(r)
    L = road_looks[r.look]
    if c:
        O_ = [c * (-1 if left_hand_traffic(P[0]) else 1) * (median[i] + 2.25)]
    elif L["lanes_right"] and L["lanes_left"] and not is_hidden(r):
        O_ = [-2.0, 2.0]
    else:
        O_ = [0.0]
    best = None
    margin = 3.5 if is_hidden(r) else 1.3
    for o in O_:
        Q = offset_curve(P, o) if o else P
        d = wall_distance(Q, margin) if near_wall[i] else None
        if is_hidden(r):
            u0 = Q[0] - Q[1]
            u1 = Q[-1] - Q[-2]
            Q = np.concatenate(
                [[Q[0] + u0 / np.linalg.norm(u0) * 1.5], Q, [Q[-1] + u1 / np.linalg.norm(u1) * 1.5]]
            )
            if near_wall[i] and d is None:
                d = wall_distance(Q, margin)
        if hh:  # concrete blocks, fences and the like
            T_ = (
                [Q]
                if o or not (L["lanes_right"] and L["lanes_left"])
                else [offset_curve(Q, -2.0), offset_curve(Q, 2.0)]
            )
            hf = [barrier_distance(q_) for q_ in T_]
            if all(hf):
                hd = max(v[0] for v in hf)
                he = max(v[0] for v in (barrier_distance(q_[::-1]) for q_ in T_))
                d0_ = d
                d = hd if d is None else min(d, hd)
                e = wall_distance(Q[::-1], margin) if d0_ is not None else he
                e = min(e, he) if e is not None else he
                best = (max(best[0], d), max(best[1], e)) if best else (d, e)
                continue
        if d is None:
            return None
        e = wall_distance(Q[::-1], margin)
        best = (
            (max(best[0], d), max(best[1], e if e is not None else 0))
            if best
            else (d, e if e is not None else 0)
        )
    return best


@functools.lru_cache(None)
def connected_arms(tk):
    """arm pairs joined by real lanes"""
    b = read_file(junction_defs[tk]["pre"])
    h = struct.unpack_from("<14I", b)
    out = set()
    if h[0] != 25:
        return None
    io = [struct.unpack_from("<16i", b, h[12] + 104 * k + 40) for k in range(h[1])]
    endk = {}
    for k, v in enumerate(io):
        for e in v[8:]:
            if e >= 0:
                endk.setdefault(e, set()).add(k)
    nx = [struct.unpack_from("<4i", b, h[13] + 132 * c + 76) for c in range(h[2])]
    for k, v in enumerate(io):
        q = [e for e in v[:8] if e >= 0]
        s = set(q)
        while q:
            e = q.pop()
            for m in endk.get(e, ()):
                out.add((k, m))
            for x in nx[e]:
                if 0 <= x < h[2] and x not in s:
                    s.add(x)
                    q.append(x)
    return out


junction_defs = pickle.load(open("junction_defs.pkl", "rb"))
junction_type = {
    (f, p): decode_token(struct.unpack_from("<Q", sectors[f][1], p + 57)[0]) for f, p, ns in junctions
}
parent = {}


def find_root(x):
    """representative of a group (union-find)"""
    while parent.setdefault(x, x) != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


visible_edges = []
hidden_edges = []
corridor_links = []
partial_roads = []  # passable visible / hidden edges, all visible edges
for _q, i in enumerate(used_roads):
    if _q % PARTS != PART:
        continue
    a, b = roads[i].nodes
    h = is_hidden(roads[i])
    for c in ((1, -1) if median[i] else (0,)):
        e = ((a, c), (b, c))
        w = drive_road(i, c)
        if not h:
            corridor_links.append(e)
        if w is None:
            (hidden_edges if h else visible_edges).append((e, ("r", i)))
        elif h:
            partial_roads.append((i, a, (a, c), w[0]))
            partial_roads.append((i, b, (b, c), w[1]))
plain_nodes = set(n for i in used_roads if not median[i] for n in roads[i].nodes)
for n in plain_nodes & set(node_median):  # the divider ends here
    for c in (1, -1):
        visible_edges.append((((n, 0), (n, c)), None))
        corridor_links.append(((n, 0), (n, c)))
print("roads", len(used_roads), round(time.time() - t0), "s")
candidates = [
    (i, np.mean([node_position(n) for n in p[2]], 0), p[2])
    for i, p in enumerate(junctions)
    if all(n in node_table for n in p[2]) and len(p[2]) > 1 and any(n in connected for n in p[2])
]
radii = np.array([max(np.linalg.norm(node_position(n) - c) for n in ns) + 35 for _, c, ns in candidates])
junction_near_wall = (
    wall_tree.query_ball_point(np.array([c[[0, 2]] for _, c, _ in candidates]), radii, return_length=True) > 0
)
closed = 0
big = 0
yards = pickle.load(open("yards.pkl", "rb"))  # yards crossed by a building or a fence


@functools.lru_cache(None)
def junction_lanes(tk):
    """lane curves, exits, following lanes, lanes of each arm, entry lanes of each arm"""
    b = read_file(junction_defs[tk]["pre"])
    h = struct.unpack_from("<14I", b)
    if h[0] != 25 or not h[2]:
        return None
    C, nd = lane_curves(junction_defs[tk]["pre"])
    nx = [
        [x for x in struct.unpack_from("<4i", b, h[13] + 132 * c + 76) if 0 <= x < h[2]] for c in range(h[2])
    ]
    arm = [
        [e for e in struct.unpack_from("<16i", b, h[12] + 104 * k + 40) if 0 <= e < h[2]] for k in range(h[1])
    ]
    io = [struct.unpack_from("<16i", b, h[12] + 104 * k + 40) for k in range(h[1])]
    inp = [{e for e in v[:8] if 0 <= e < h[2]} for v in io]
    return C, nd, nx, arm, inp


def arm_groups(f, p, ns, origin, hard=False):
    """big junction: which arms are joined by real carriageways once those cut by a wall are
    removed (any driving direction)
    """
    q = junction_lanes(junction_type[f, p])
    if q is None or len(q[1]) != len(ns):
        return None
    C, nd, nx, arm, inp = q
    d0 = nd[origin % len(ns)]
    w0 = heading(node_table[ns[0]][4:8])
    yaw = math.atan2(w0[0], w0[2]) - math.atan2(d0[3], d0[5])
    c_, s_ = math.cos(yaw), math.sin(yaw)
    M = np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
    o0 = np.array(d0[:3])
    W0 = node_position(ns[0])
    ok = []
    for c in C:
        X = (c - o0) @ M.T + W0
        m = X.mean(0)
        r_ = float(np.hypot(*(X - m)[:, [0, 2]].T).max()) + 12
        ok.append(
            not wall_tree.query_ball_point(m[[0, 2]], r_, return_length=True) or wall_distance(X, 0.8) is None
        )
        if hard and ok[-1] and barrier_distance(X, 0.3) is not None:
            ok[-1] = False
    pa = list(range(len(C)))

    def g(x):
        while pa[x] != x:
            x = pa[x]
        return x

    for a, l in enumerate(nx):
        for b in l:
            if ok[a] and ok[b]:
                pa[g(a)] = g(b)
    res = []
    for k, n in enumerate(ns):
        l = arm[(k + origin) % len(ns)]
        if not l:
            res.append(None)
            continue
        pn = node_position(n)
        out = -inward(n, ns)
        out = out / np.linalg.norm(out)
        side = np.array([-out[2], 0, out[0]])
        E_ = {}
        for e in l:
            X = (C[e][[0, -1]] - o0) @ M.T + W0
            E_[e] = min(X, key=lambda q: np.linalg.norm(q - pn))
        o_ = sorted(set(l), key=lambda e: float((E_[e] - pn) @ side))
        use_ = set(e for e in l if ok[e])
        # a wall standing between two lanes of this arm: a lane counts only if it can be
        # followed away from the junction
        if any(
            np.linalg.norm(E_[a] - E_[b]) > 0.5 and wall_distance(np.array([E_[a], E_[b]]), 0.1) is not None
            for a, b in zip(o_, o_[1:])
        ):
            use_ = {
                e for e in use_ if wall_distance(E_[e] + out * np.linspace(0, 60, 16)[:, None], 0.8) is None
            }
        I_ = inp[(k + origin) % len(ns)]
        res.append(({g(e) for e in use_ if e in I_}, {g(e) for e in use_ if e not in I_}))
    return res


# junction meeting junction: no road there to tell about a divider, so read it from the gap
# between opposing lanes
road_nodes = {n for i in used_roads for n in roads[i].nodes}
divided_gaps = 0
for i, _, ns in candidates:
    f, p, _ = junctions[i]
    q = junction_lanes(junction_type[f, p])
    if q is None or len(q[1]) != len(ns) or all(n in road_nodes for n in ns):
        continue
    k = len(ns)
    b = sectors[f][1]
    origin = origin_index(b, p, k)
    for j, n in enumerate(ns):
        if n in road_nodes or n in node_median:
            continue
        a = (j + origin) % k
        P0 = np.array(q[1][a][:3])

        def en(e):
            return min(q[0][e][[0, -1]], key=lambda v: np.linalg.norm(v - P0))

        A = [en(e) for e in q[3][a] if e in q[4][a]]
        B = [en(e) for e in q[3][a] if e not in q[4][a]]
        if A and B:
            g_ = min(np.linalg.norm(u - v) for u in A for v in B)
            if g_ >= 5.6:
                node_median[n] = g_ / 2 - 2.25
                divided_gaps += 1
            else:
                d0 = q[1][origin % k]
                w0 = heading(node_table[ns[0]][4:8])
                yaw = math.atan2(w0[0], w0[2]) - math.atan2(d0[3], d0[5])
                c_, s_ = math.cos(yaw), math.sin(yaw)
                M = np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
                u, v = min(((u, v) for u in A for v in B), key=lambda w: np.linalg.norm(w[0] - w[1]))
                X = (np.array([u, v]) - np.array(d0[:3])) @ M.T + node_position(ns[0])
                if np.linalg.norm(X[0] - X[1]) > 0.5 and barrier_distance(X, 0.2, 2.0) is not None:
                    node_median[n] = 0.01
                    divided_gaps += 1
print("divided gaps between junctions", divided_gaps)
for _q, ((i, centre, ns), near) in enumerate(zip(candidates, junction_near_wall)):
    if _q % PARTS != PART:
        continue
    f, p, _ = junctions[i]
    allowed_arms = connected_arms(junction_type[f, p])
    k = len(ns)
    b = sectors[f][1]
    origin = origin_index(b, p, k)
    inward_directions = [inward(n, ns) for n in ns]
    arm_sign = [1 if inward_directions[j] @ node_pose(n)[1] > 0 else -1 for j, n in enumerate(ns)]
    h = junction_hidden[i]
    side_sign = -1 if left_hand_traffic(centre) else 1
    wall_groups = arm_groups(f, p, ns, origin) if near else None
    hx = h or any((n not in visible_road_nodes and n in connected) or node_median.get(n) == 0.01 for n in ns)
    barrier_groups = arm_groups(f, p, ns, origin, True) if hx else None
    big += wall_groups is not None
    for x in range(k):
        for y in range(k):
            if x == y:
                continue
            m, n = ns[x], ns[y]
            divided_m, divided_n = (m in node_median and m not in plain_nodes), (
                n in node_median and n not in plain_nodes
            )
            if not divided_m and not divided_n and x > y:
                continue  # undirected, once
            if (divided_m or divided_n) and (
                allowed_arms is None or ((x + origin) % k, (y + origin) % k) not in allowed_arms
            ):
                continue
            u = (m, arm_sign[x] if divided_m else 0)
            v = (n, -arm_sign[y] if divided_n else 0)
            A, B = node_pose(m)[0], node_pose(n)[0]
            heading_in = inward_directions[x] / np.linalg.norm(inward_directions[x])
            heading_out = -inward_directions[y] / np.linalg.norm(inward_directions[y])
            if divided_m:
                A = A + side_sign * (node_median[m] + 2.25) * np.array([-heading_in[2], 0, heading_in[0]])
            if divided_n:
                B = B + side_sign * (node_median[n] + 2.25) * np.array([-heading_out[2], 0, heading_out[0]])
            vis_ = not h
            if vis_:
                corridor_links.append((u, v))
            if (
                not near
                and heading_in @ heading_out < -0.7
                and any(w in node_median for w in ns if w not in (m, n))
            ):
                closed += 1
                continue
            if (
                type(yards.get(i)) is set
                and (h or n not in visible_road_nodes or m not in visible_road_nodes)
                and (x, y) not in yards[i]
            ):
                closed += 1
                continue
            touches_hidden = (
                h or n not in visible_road_nodes or m not in visible_road_nodes
            )  # a divider standing on the road usually runs on through the junction
            if barrier_groups is not None and (
                touches_hidden
                or (divided_m and node_median[m] == 0.01)
                or (divided_n and node_median[n] == 0.01)
            ):
                l = float(np.linalg.norm(B - A))
                if barrier_groups[x] is not None and barrier_groups[y] is not None:
                    ok = bool(
                        (barrier_groups[x][0] if divided_m else barrier_groups[x][0] | barrier_groups[x][1])
                        & (barrier_groups[y][1] if divided_n else barrier_groups[y][0] | barrier_groups[y][1])
                    )
                else:
                    ok = (
                        l < 0.5
                        or barrier_distance(hermite(A, B, heading_in * l, heading_out * l, l), 0.3) is None
                    )
                if ok and touches_hidden and near and heading_in @ heading_out >= -0.7 and l >= 0.5:
                    ok = wall_distance(hermite(A, B, heading_in * l, heading_out * l, l), 3.5) is None
                if not ok:
                    closed += 1
                    continue
            if near:
                l = float(np.linalg.norm(B - A))
                if wall_groups is not None and wall_groups[x] is not None and wall_groups[y] is not None:
                    ok = bool(
                        (wall_groups[x][0] if divided_m else wall_groups[x][0] | wall_groups[x][1])
                        & (wall_groups[y][1] if divided_n else wall_groups[y][0] | wall_groups[y][1])
                    )
                elif (
                    heading_in @ heading_out < -0.7
                ):  # two arms side by side: needs room to pull forward and back
                    # pull forward 25 m past the nose, then back into the
                    # other arm; a divider ahead makes it impossible
                    Q = (A + B) / 2 + heading_in * 25
                    l1 = float(np.linalg.norm(Q - A))
                    l2 = float(np.linalg.norm(Q - B))
                    margin = 3.5 if (n not in visible_road_nodes or m not in visible_road_nodes) else 0.5
                    ok = (
                        not any(w in node_median for w in ns if w not in (m, n))
                        and wall_distance(hermite(A, Q, heading_in * l1, heading_in * l1, l1), margin) is None
                        and wall_distance(hermite(Q, B, -heading_in * l2, heading_out * l2, l2), margin)
                        is None
                    )
                else:
                    ok = (
                        l < 0.5
                        or wall_distance(
                            hermite(A, B, heading_in * l, heading_out * l, l),
                            (
                                3.5
                                if h or (n not in visible_road_nodes) or (m not in visible_road_nodes)
                                else 0.5
                            ),
                        )
                        is None
                    )
                if not ok:
                    closed += 1
                    continue
            (hidden_edges if h else visible_edges).append(((u, v), ("p", i, m, n)))
print("junctions near walls", big)
print("junctions", len(candidates), "closed passages", closed, round(time.time() - t0), "s")
pickle.dump(
    (visible_edges, hidden_edges, corridor_links, partial_roads, median, used_roads),
    open("edges_%d.pkl" % PART, "wb"),
)
