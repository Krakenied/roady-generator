"""drive 25000 ordinary roads through all barriers: types that keep blocking open roads are placed
or measured unreliably -> ignored_types.pkl
"""

import os

os.environ["ROADY_CALIBRATE"] = "1"  # before the imports below: ignore the list we are about to create

import collections
import pickle
import random
import re
import time

from arrow_walls import road_curve
from corridors import median, offset_curve, road_kinds, t0, used_roads
from network import is_hidden, road_looks, roads
from physical_barriers import barrier_distance, barrier_type

rnd = random.Random(3)


def lane(i):
    """the curve a truck would drive on a road"""
    r = roads[i]
    a, b = r.nodes
    P = road_curve(r)
    L = road_looks[r.look]
    return (
        offset_curve(P, median[i] + 2.0)
        if median[i]
        else offset_curve(P, 1.8) if L["lanes_right"] and L["lanes_left"] else P
    )


visible_roads = [i for i in used_roads if not is_hidden(roads[i]) and road_kinds[i] == "drive"]
hidden_roads = [i for i in used_roads if is_hidden(roads[i]) and road_kinds[i] == "drive"]
visible_hits, hidden_hits = collections.Counter(), collections.Counter()
nv = nh = 0
for i in rnd.sample(visible_roads, 25000):
    h = barrier_distance(lane(i))
    if h:
        visible_hits[int(barrier_type[h[1]])] += 1
        nv += 1
for i in rnd.sample(hidden_roads, 25000):
    h = barrier_distance(lane(i))
    if h:
        hidden_hits[int(barrier_type[h[1]])] += 1
        nh += 1
print("blocked: visible", nv, "hidden", nh, "of 25000", round(time.time() - t0), "s")
barrier_names = pickle.load(open("barriers.pkl", "rb"))[0]
model_sizes = pickle.load(open("model_sizes.pkl", "rb"))
B = 1 << 63
ignored = {
    m for m in visible_hits if visible_hits[m] >= 4 and visible_hits[m] >= 0.5 * max(hidden_hits[m], 1)
}
ignored |= {
    m
    for m, n in barrier_names.items()
    if re.search(r"bridge|harbour|roof|height_barrier|^concrete_wall_01", n)
} | {
    m | B
    for m, v in model_sizes.items()
    if re.search(
        r"shapes|round_center|gatehouse|stairs|roof|traffic_light|gas_station|barrier_static|_far/|asset/shape|border_\w+_gate|bridge",
        v[0],
    )
}
pickle.dump(ignored, open("ignored_types.pkl", "wb"))
print("ignored types", len(ignored))
