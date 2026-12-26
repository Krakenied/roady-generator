"""drivable corridors: dividers, nearby walls and helpers shared by calibrate.py and passages.py"""

import time

import numpy as np
from scipy.spatial import cKDTree

from arrow_walls import (
    CELL,
    heading,
    node_position,
    road_curve,
    wall_distance,
    wall_grid,
    walls,
)
from network import connected, is_hidden, node_table, road_kind, road_looks, roads
from physical_barriers import arrow_walls, barrier_distance
from tokens import encode_token

t0 = time.time()
MIN = 8

_have = {(round(a[0], 1), round(a[2], 1)) for a, c in walls}
_g3 = {encode_token("dlc_guard%d" % k) for k in (1, 2, 3)}
_ad = 0
for m, a, qa, b, qb, fl in arrow_walls:  # walls nested in groups, missed before
    if (
        (round(a[0], 1), round(a[2], 1)) in _have
        or (round(b[0], 1), round(b[2], 1)) in _have
        or (m in _g3 and fl[1])
    ):
        continue
    walls.append((np.array(a), np.array(b)))
    _ad += 1
    _i = len(walls) - 1
    for x, _, z in (
        np.array(a)
        + (np.array(b) - np.array(a))
        * np.linspace(0, 1, int(np.linalg.norm(np.array(b) - np.array(a)) // 12) + 2)[:, None]
    ):
        if _i not in wall_grid[(int(x // CELL), int(z // CELL))]:
            wall_grid[(int(x // CELL), int(z // CELL))].append(_i)
print("walls inside groups", _ad)
wp = []
for a, c in walls:
    wp.append(
        a[None]
        if c is None
        else a + (c - a) * np.linspace(0, 1, int(np.linalg.norm(c - a) // MIN) + 2)[:, None]
    )
wall_tree = cKDTree(np.concatenate(wp)[:, [0, 2]])
PO = {}


def node_pose(n):
    """position and unit direction of a node"""
    if n not in PO:
        d = heading(node_table[n][4:8])
        PO[n] = (node_position(n), d / np.linalg.norm(d))
    return PO[n]


median = []  # half width of a divider, 0 = none
for r in roads:
    L = road_looks[r.look]
    try:
        o = abs(float(L["offset"] or 0))
    except ValueError:
        o = 0
    median.append(o if o >= 0.5 and L["lanes_right"] and L["lanes_left"] else 0.0)
road_kinds = [road_kind(road_looks[r.look]) for r in roads]
used_roads = [
    i
    for i, r in enumerate(roads)
    if road_kinds[i] not in ("rail", "nolane") and (not is_hidden(r) or r.start in connected)
]
mid = np.array([(node_pose(roads[i].start)[0] + node_pose(roads[i].end)[0])[[0, 2]] / 2 for i in used_roads])
rad = np.array([roads[i].length * 0.6 + 25 for i in used_roads])
near_wall = dict(zip(used_roads, wall_tree.query_ball_point(mid, rad, return_length=True) > 0))
node_median = {}


def offset_curve(P, o):
    """parallel curve, o metres to the side"""
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    return P + o * np.stack([-t[:, 2], 0 * t[:, 0], t[:, 0]], 1)


def divided(i):
    """is there a barrier along the middle of an ordinary two-way road?"""
    r = roads[i]
    L = road_looks[r.look]
    if median[i] or is_hidden(r) or not (L["lanes_right"] and L["lanes_left"]) or r.length < 6:
        return False
    a, b = r.nodes
    P = road_curve(r)
    A = offset_curve(P, -2.2)
    B = offset_curve(P, 2.2)
    n = len(P)

    def cut(f):
        """is there a wall between both lanes at this fraction of the road?"""
        return (
            lambda j: barrier_distance(np.array([A[j], B[j]]), 0.4, 2.0) is not None
            or (near_wall[i] and wall_distance(np.array([A[j], B[j]]), 0.4) is not None)
        )(min(n - 1, max(0, int(n * f))))

    return bool(cut(0.5) and (cut(0.12) or cut(0.88)))
