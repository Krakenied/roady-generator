"""flood from the visible network through all passages -> reached.pkl"""

import collections
import glob
import pickle
import time

import numpy as np

from network import is_hidden, node_table, roads

t0 = time.time()


def node_position(n):
    """x, y, z in metres"""
    return np.array(node_table[n][1:4]) / 256.0


parts = [pickle.load(open(f, "rb")) for f in sorted(glob.glob("edges_*.pkl"))]
visible_edges, hidden_edges, corridor_links, partial_roads = (
    sum((e[j] for e in parts), []) for j in range(4)
)
median, used_roads = parts[0][4:]
parent = {}


def find_root(x):
    """representative of a group (union-find)"""
    while parent.setdefault(x, x) != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for u, v in corridor_links:
    parent[find_root(u)] = find_root(v)
cluster_of = {x: find_root(x) for x in list(parent)}
parent = {}
for (u, v), _ in visible_edges:
    parent[find_root(u)] = find_root(v)
component_size = collections.Counter(find_root(x) for x in cluster_of)
largest_part = {}
for x, c in cluster_of.items():
    r_ = find_root(x)
    if c not in largest_part or component_size[r_] > component_size[largest_part[c]]:
        largest_part[c] = r_
road_cl = collections.Counter()
for i in used_roads:
    if not is_hidden(roads[i]):
        road_cl[cluster_of[roads[i].start, 1 if median[i] else 0]] += roads[i].length
start_corridors = {x for x, c in cluster_of.items() if find_root(x) == largest_part[c] and road_cl[c] > 0}
visible_roads = {i for i in used_roads if not is_hidden(roads[i])}
unreachable = [i for i in visible_roads if (roads[i].start, 1 if median[i] else 0) not in start_corridors]
print(
    "check: visible roads judged unreachable",
    len(unreachable),
    "of",
    len(visible_roads),
    round(100 * len(unreachable) / len(visible_roads), 2),
    "%",
)
# entrances checked by hand and found closed (x, z)
CLOSED = [(-12116, -15595)]
closed_nodes = {
    n
    for (u, v), e in hidden_edges
    for n in (u[0], v[0])
    if any(abs(node_position(n)[0] - x) < 4 and abs(node_position(n)[2] - z) < 4 for x, z in CLOSED)
}
hidden_edges = [h for h in hidden_edges if h[0][0][0] not in closed_nodes and h[0][1][0] not in closed_nodes]
partial_roads = [p for p in partial_roads if p[1] not in closed_nodes]
graph = collections.defaultdict(list)
for (u, v), e in hidden_edges:
    graph[u].append((v, e))
    graph[v].append((u, e))
for (u, v), e in visible_edges:
    graph[u].append((v, None))
    graph[v].append((u, None))
q = collections.deque(start_corridors)
reached_corridors = set(start_corridors)
full = set()
junction_pairs = collections.defaultdict(set)
while q:
    u = q.popleft()
    for v, e in graph[u]:
        if e:
            if e[0] == "r":
                full.add(e[1])
            else:
                junction_pairs[e[1]] |= {(e[2], e[3]), (e[3], e[2])}
        if v not in reached_corridors:
            reached_corridors.add(v)
            q.append(v)
partial = {}
for i, n, s, d in partial_roads:
    if s in reached_corridors and i not in full and d > 1:
        partial[i, n] = max(d, partial.get((i, n), 0))
reached = {n for n, c in reached_corridors}


def total_km(I):
    """length of roads"""
    return round(sum(roads[i].length for i in I) / 1000)


print(
    "hidden roads open",
    len(full),
    total_km(full),
    "km; partly",
    len(partial),
    round(sum(partial.values()) / 1000),
    "km",
    round(time.time() - t0),
    "s",
)
pickle.dump((full, partial, dict(junction_pairs), reached), open("reached.pkl", "wb"))
