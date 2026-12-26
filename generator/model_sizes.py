"""physical size of placeable models that can stand in the way -> model_sizes.pkl"""

import collections
import os
import pickle
import re
import struct

from game_files import read_file
from tokens import encode_token

all_defs = pickle.load(open("all_defs.pkl", "rb"))
model_sizes = {}
stats = collections.Counter()
NOT_OBSTACLE = r"light|lamp|tree|shrub|bush|grass|plant|foliage|forest|hedge|decal|horizon|far\b|_far\b|_far_|farlod|bridge|tunnel|pillar|cable|shadow|vegetation|flower|terrain|rock|cliff|hill|mountain|ground|road_|street_track|dirt|water|river|smoke|fog|bird|flag|sky|wire|portal|gantry|overhead|viaduct|flyover|crane|helper|sound|puddle|leaves|rail_|railway|track|drain|manhole|arrow|line|crosswalk|speedbump|curb|open"
for (t, k), (b, f) in all_defs.items():
    if t != "model_def":
        continue
    m = re.search(r'model_desc\s*:\s*"(.*?)"', b)
    if not m:
        continue
    p = m[1]
    n = (p + " " + (re.findall(r'^\s*name:\s*"(.*?)"', b, re.M) or [""])[0]).lower()
    bn = os.path.basename(p).lower()
    GATE = re.search(r"gate|toll_bar|barrier|roadblock|jersey|closed|fence", bn) and not re.search(
        r"open|roof|gatehouse|lamp|light|anim|rock|crane|frigate|_far\b|_far_|post|pillar", bn
    )
    if not GATE and re.search(NOT_OBSTACLE, bn) or (not GATE and ("/vegetation/" in n or "/dirt/" in n)):
        stats["name"] += 1
        continue
    g = read_file(p[:-1] + "g")
    if g is None or g[1:4] != b"gmP":
        stats["no geometry"] += 1
        continue
    mn = struct.unpack_from("<3f", g, 48)
    mx = struct.unpack_from("<3f", g, 60)
    w, h, d = (mx[i] - mn[i] for i in range(3))
    if h < 0.6 or max(w, d) < 1.2 or max(w, d) > 120 or mn[1] > 2.5 or mx[1] < 0.6:
        stats["size"] += 1
        continue
    model_sizes[encode_token(k)] = (p, mn, mx)
    stats["ok"] += 1
print(dict(stats))
pickle.dump(model_sizes, open("model_sizes.pkl", "wb"))
