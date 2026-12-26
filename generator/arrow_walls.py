"""arrow walls and other blockers that only allow a yes/no test"""

import collections
import math
import pickle
import re

import numpy as np

from network import is_hidden, node_table, road_kind, road_looks, roads
from tokens import decode_token, encode_token

objects = pickle.load(open("objects.pkl", "rb"))
object_defs = pickle.load(open("object_defs.pkl", "rb"))
blocking = {}
for (ty, k), v in object_defs.items():
    n = v[1].lower()
    if ty == 2 and re.search(
        r"^dead end|^invisible wall|wall_concrete|^concrete wall|^barrier concrete|wall 01 fr|^bra_metal_barrier",
        n,
    ):
        blocking[ty, encode_token(k)] = 1
    if (
        ty == 5
        and re.search(
            r"gates/gate_|/toll_bar_|closed_barrier|closed barrier|gate_closed|^gate (industrial|small|metal|village|fence|generic)|white-gate|gate_barrier|roadblock|jersey barrier",
            n,
        )
        and "open" not in n
    ):
        blocking[ty, encode_token(k)] = 2
for ty, k in pickle.load(open("limiters.pkl", "rb")):
    blocking[ty, encode_token(k)] = 1  # player_limiter in the game's own definitions
_lim = {(t, encode_token(k)) for t, k in pickle.load(open("limiters.pkl", "rb"))}
walls = []
gu = collections.Counter()
for ty, tk, ns, fl in objects:
    b = blocking.get((ty, tk))
    if not b or (ty, tk) not in _lim:
        continue  # ordinary walls and gates are tested by their exact size (physical_barriers.py)
    gu[b, fl[1]] += 1
    a = np.array(ns[0][:3])
    if len(ns) == 2:
        c = np.array(ns[1][:3])
    else:  # single gate/barrier: 5 m to both sides, any orientation
        c = None
    walls.append((a, c))
# dlc_guard1..3: arrow walls placed on the map but not declared in any def file
_g = {encode_token("dlc_guard%d" % k) for k in range(1, 10)}
_c = collections.Counter()
for t, o, fl, a, b in pickle.load(open("schemes.pkl", "rb")):
    if t in _g and fl[1] == 0:  # walls with a DLC condition exist only when that DLC is missing
        walls.append((np.array(a), np.array(b)))
        _c[decode_token(t)] += 1
print("dlc_guard", dict(_c))
print("blockers", len(walls), "guard", gu.most_common(12))
EXT = 3.5  # truck half-width + margin added to both ends of a blocker
wall_grid = collections.defaultdict(list)
CELL = 32
for i, (a, c) in enumerate(walls):
    p = (
        a[None]
        if c is None
        else a + (c - a) * np.linspace(0, 1, int(np.linalg.norm(c - a) // 12) + 2)[:, None]
    )
    for q in {(int(x // CELL), int(z // CELL)) for x, _, z in p}:
        wall_grid[q].append(i)


def wall_distance(P, ext=EXT):
    """distance along P (n,3) to the first blocker, or None"""
    s = 0.0
    for k in range(len(P) - 1):
        p, q = P[k], P[k + 1]
        L = float(np.hypot(q[0] - p[0], q[2] - p[2]))
        cx, cz = int(p[0] // CELL), int(p[2] // CELL)
        for i in {i for dx in (-1, 0, 1) for dz in (-1, 0, 1) for i in wall_grid.get((cx + dx, cz + dz), ())}:
            a, c = walls[i]
            if c is None:
                if abs(a[1] - p[1]) < 4 and np.hypot(a[0] - p[0], a[2] - p[2]) < 4.5:
                    return s
                continue
            y = min(a[1], c[1])
            Y = max(a[1], c[1])
            if p[1] < y - 5 or p[1] > Y + 5:
                continue
            u = c - a
            l = np.hypot(u[0], u[2]) + 1e-6
            e = u / l * ext
            a2 = a - e
            u = (c + e) - a2
            r = q - p
            den = r[0] * u[2] - r[2] * u[0]
            if abs(den) < 1e-9:
                continue
            w = a2 - p
            t = (w[0] * u[2] - w[2] * u[0]) / den
            v = (w[0] * r[2] - w[2] * r[0]) / den
            if -1e-6 <= t <= 1 + 1e-6 and 0 <= v <= 1:
                return s + t * L
        s += L
    return None


def heading(q):
    """direction vector of a node rotation"""
    return np.array(
        [
            -2 * (q[1] * q[3] + q[0] * q[2]),
            2 * (q[0] * q[1] - q[2] * q[3]),
            -(1 - 2 * (q[1] ** 2 + q[2] ** 2)),
        ]
    )


def node_position(n):
    """x, y, z in metres"""
    return np.array(node_table[n][1:4]) / 256.0


def hermite(p, q, m0, m1, L):
    """points every 4 m along a cubic curve"""
    n = max(2, int(math.ceil(L / 4)) + 1)
    t = np.linspace(0, 1, n)[:, None]
    return (
        (2 * t**3 - 3 * t**2 + 1) * p
        + (t**3 - 2 * t**2 + t) * m0
        + (3 * t**2 - 2 * t**3) * q
        + (t**3 - t**2) * m1
    )


def road_curve(road):
    """points along the middle of a road"""
    start, end, length = road.start, road.end, road.length
    return hermite(
        node_position(start),
        node_position(end),
        heading(node_table[start][4:8]) * length,
        heading(node_table[end][4:8]) * length,
        length,
    )


visible_road_nodes = set()
for r in roads:
    if not is_hidden(r) and road_kind(road_looks[r.look]) not in ("rail", "nolane"):
        visible_road_nodes |= {r.start, r.end}


def inward(n, ns):
    """direction from an exit into the junction"""
    c = np.mean([node_position(m) for m in ns], 0) - node_position(n)
    d = heading(node_table[n][4:8])
    return d if d @ c >= 0 else -d
