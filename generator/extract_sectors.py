"""map sector files -> sectors.pkl"""

import collections
import pickle
import time

from archive import GAME_DIR, Archive

t = time.time()
sectors = {}  # name -> (arc, bytes)
archives = ["base_map"] + [
    "dlc_" + x for x in "balkan_e balkan_w balt east fr greece iberia iceland it north polar".split()
]
for n in archives:
    a = Archive(GAME_DIR + n + ".scs")
    r = a.ls("map/europe")
    c = collections.Counter(f.rsplit(".", 1)[1] for f in r[1])
    print(n, r[0], dict(c), [f for f in r[1] if not f.startswith("sec")][:9])
    for f in r[1]:
        if f in sectors and f.endswith(".base"):
            print("dup", f, n, sectors[f][0])
        sectors[f] = (n, a.read("map/europe/" + f))
pickle.dump(sectors, open("sectors.pkl", "wb"))
print(len(sectors), "files", round(time.time() - t), "s")
