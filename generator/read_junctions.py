"""junction definitions -> junction_defs.pkl, junction items and their nodes -> junctions.pkl"""

import glob
import pickle
import re
import struct

from tokens import encode_token

sectors = pickle.load(open("sectors.pkl", "rb"))
junction_defs = {}
for f in sorted(glob.glob("def/*/def/world/prefab*.sii")):
    t = open(f, encoding="utf8", errors="replace").read()
    for m in re.finditer(
        r"^\s*prefab_model\s*:\s*prefab\.([a-z0-9_]+)\s*\{(.*?)^\s*\}", re.sub(r"#.*", "", t), re.S | re.M
    ):

        def g(k):
            return (re.findall(k + r':\s*"?([^"\n]*?)"?\s*(?:#.*)?$', m[2], re.M) or [None])[0]

        junction_defs[m[1]] = dict(name=g("model_desc"), pre=g("prefab_desc"), surface_category=g("category"))
print(len(junction_defs))
pickle.dump(junction_defs, open("junction_defs.pkl", "wb"))
pat = {struct.pack("<Q", encode_token(r)) for r in junction_defs}
roads = []
for f in sectors:
    if not f.endswith(".base"):
        continue
    b = sectors[f][1]
    i = 0
    while 1:
        i = b.find(b"\4\0\0\0", i)
        if i < 0:
            break
        if b[i + 57 : i + 65] in pat:
            roads.append((f, i))
            i += 60
        else:
            i += 1
print(len(roads))
junctions = []
for f, p in roads:
    b = sectors[f][1]
    n = struct.unpack_from("<I", b, p + 73)[0]
    if n > 40:
        continue
    o = p + 77 + 8 * n
    m = struct.unpack_from("<I", b, o)[0]
    if not 1 <= m <= 16:
        continue
    junctions.append((f, p, struct.unpack_from("<%dQ" % m, b, o + 4)))
print("junctions", len(junctions))
pickle.dump(junctions, open("junctions.pkl", "wb"))
