"""visible junctions with their variant and look -> visible_junctions.pkl"""

import pickle
import struct

from tokens import decode_token

junction_defs = pickle.load(open("junction_defs.pkl", "rb"))
junctions = pickle.load(open("junctions.pkl", "rb"))
sectors = pickle.load(open("sectors.pkl", "rb"))
visible_junctions = []
ix = {}
for f, p, ns in junctions:
    b = sectors[f][1]
    if b[p + 54] & 2:
        continue
    d = sectors[f[:-4] + "data"][1]
    if f not in ix:
        ix = {f: {}}
    u = b[p + 4 : p + 12]
    i = d.find(u)
    lk = decode_token(struct.unpack_from("<Q", d, i + 8)[0]) if i >= 0 else "default"
    visible_junctions.append(
        (
            f,
            p,
            ns,
            decode_token(struct.unpack_from("<Q", b, p + 57)[0]),
            decode_token(struct.unpack_from("<Q", b, p + 65)[0]),
            lk,
            b[p + 53],
        )
    )
pickle.dump(visible_junctions, open("visible_junctions.pkl", "wb"))
print(len(visible_junctions))
