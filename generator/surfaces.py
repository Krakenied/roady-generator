"""surface of a road and curve helpers"""

import glob
import math
import pickle
import re

import numpy as np

from game_files import material, model_looks
from material_surface import surface_category

road_looks = pickle.load(open("road_looks.pkl", "rb"))
roads = pickle.load(open("roads.pkl", "rb"))
node_table, node_tables = pickle.load(open("nodes.pkl", "rb"))
sectors = pickle.load(open("sectors.pkl", "rb"))
road_materials = {}
for f in sorted(glob.glob("def/*/def/world/road_material*.sii")):
    for a, b in re.findall(
        r'^\s*road_material_def\s*:\s*road_mat\.([a-z0-9_]+)\s*\{.*?path:\s*"(.*?)"',
        open(f, encoding="utf8", errors="replace").read(),
        re.S | re.M,
    ):
        road_materials[a] = b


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


def road_surface(r):
    """surface letter of a road, None for asphalt, rails and pavements"""
    L = road_looks[r.look]
    if not (L["lanes_right"] or L["lanes_left"]) and (L["template_right"] or L["template_left"]):
        return None  # rails, sidewalks
    if any("tram" in x or "train" in x for x in L["lanes_right"] + L["lanes_left"]):
        return None
    c = []
    if L["template_right"] or L["template_left"]:
        for s, l in (
            (L["template_right"], r.materials[0]),
            (L["template_left"], r.materials[1] or r.materials[0]),
        ):
            d = model_looks(s) if s else None
            if not d:
                continue
            for m in d.get(l) or []:
                a = material(m)
                k = surface_category(a[0], a[2])
                if k:
                    c.append(k)
    elif r.materials[2] in road_materials:
        a = material(road_materials[r.materials[2]])
        c = [surface_category(a[0], a[2])]
    c = set(c) - {"X", None}
    if not c or "A" in c:
        return None
    return sorted(c, key="GDCBW".index)[0]


def hermite_tangents(t, p, q, m0, m1):
    """horizontal direction along a cubic curve"""
    d = (
        (6 * t**2 - 6 * t) * p
        + (3 * t**2 - 4 * t + 1) * m0
        + (6 * t - 6 * t**2) * q
        + (3 * t**2 - 2 * t) * m1
    )
    return d[:, [0, 2]]


def hermite(p, q, m0, m1, L):
    """points every 4 m along a cubic curve, and their directions"""
    n = max(2, int(math.ceil(L / 4)) + 1)
    t = np.linspace(0, 1, n)[:, None]
    return (2 * t**3 - 3 * t**2 + 1) * p + (t**3 - 2 * t**2 + t) * m0 + (
        3 * t**2 - 2 * t**3
    ) * q + (t**3 - t**2) * m1, hermite_tangents(t, p, q, m0, m1)


def road_curve(road):
    """points along the middle of a road and its direction at each point"""
    start, end, length = road.start, road.end, road.length
    return hermite(
        node_position(start),
        node_position(end),
        heading(node_table[start][4:8]) * length,
        heading(node_table[end][4:8]) * length,
        length,
    )


def free_half_width(L):
    # half of the carriageway left uncovered, so the discovered/undiscovered colour stays visible
    try:
        off = abs(float(L["offset"] or 0))
    except ValueError:
        off = 0.0
    return max(6.0, off + 4.5 * max(len(L["lanes_right"]), len(L["lanes_left"])) - 1)
