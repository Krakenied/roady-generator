"""road network: roads, junctions, hidden flags, and everything connected to the visible network"""

import collections
import pickle
import re

road_looks = pickle.load(open("road_looks.pkl", "rb"))
roads = pickle.load(open("roads.pkl", "rb"))
sectors = pickle.load(open("sectors.pkl", "rb"))
junctions = pickle.load(open("junctions.pkl", "rb"))
node_table, node_tables = pickle.load(open("nodes.pkl", "rb"))


def road_kind(L):
    """rail, invis, nolane, noveh (closed to vehicles) or drive"""
    l = L["lanes_right"] + L["lanes_left"]
    s = " ".join(l)
    if "train" in s or "tram" in s:
        return "rail"
    if re.search("invis", L["name"] or "", re.I):
        return "invis"
    if not l:
        return "nolane"
    return "noveh" if "no_vehicles" in s else "drive"


neighbours = collections.defaultdict(list)
for i, r in enumerate(roads):
    if road_kind(road_looks[r.look]) in ("rail",):
        continue
    neighbours[r.start].append(("r", i))
    neighbours[r.end].append(("r", i))
for i, (f, p, ns) in enumerate(junctions):
    for n in ns:
        neighbours[n].append(("p", i))


def is_hidden(r):
    """hidden on the map?"""
    return bool(r.flag_bytes[3] & 2)


junction_hidden = [bool(sectors[f][1][p + 54] & 2) for f, p, ns in junctions]
# distance (in road/prefab hops) from the visible network
visible_nodes = set()
for r in roads:
    if not is_hidden(r) and road_kind(road_looks[r.look]) not in ("rail", "nolane"):
        visible_nodes |= {r.start, r.end}
for (f, p, ns), h in zip(junctions, junction_hidden):
    if not h:
        visible_nodes |= set(ns)
connected = set(visible_nodes)
q = collections.deque(visible_nodes)
while q:
    n = q.popleft()
    for t, i in neighbours[n]:
        for m in ((roads[i].start, roads[i].end) if t == "r" else junctions[i][2]):
            if m not in connected:
                connected.add(m)
                q.append(m)
