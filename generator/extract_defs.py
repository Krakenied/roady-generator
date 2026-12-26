"""the definitions we need (def/world, map_data.sii) of every archive -> def/<archive>/def/..."""

import os

from archive import all_archives

archives = all_archives()
os.makedirs("def", exist_ok=True)
for a in archives:
    n = os.path.basename(a.p)
    r = a.ls("")
    if not r:
        print(n, "noroot", len(a.e))
        continue
    for f in [*a.walk("def/world"), *(["def/map_data.sii"] if a.has("def/map_data.sii") else [])]:
        if f.endswith((".sii", ".sui")):
            o = "def/%s/%s" % (n, f)
            os.makedirs(os.path.dirname(o), exist_ok=True)
            open(o, "wb").write(a.read(f))
