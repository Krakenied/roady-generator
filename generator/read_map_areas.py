"""map overlays and map areas already present in the game -> map_areas.pkl"""

import pickle
import struct

from tokens import decode_token

sectors = pickle.load(open("sectors.pkl", "rb"))
node_table, node_tables = pickle.load(open("nodes.pkl", "rb"))
overlays = []
areas = []
for f in node_tables:
    b = sectors[f][1]
    e = node_tables[f][0]
    for ty, L in ((18, overlays), (42, areas)):
        i = 16
        while 1:
            i = b.find(struct.pack("<I", ty), i, e)
            if i < 0:
                break
            u = struct.unpack_from("<Q", b, i + 4)[0]
            if ty == 18:
                t, n = struct.unpack_from("<QQ", b, i + 57)
                if n in node_table and (node_table[n][8] == u or node_table[n][9] == u):
                    L.append((f, i, u, b[i + 52 : i + 57].hex(), decode_token(t), n))
                    i += 73
                    continue
            else:
                c = struct.unpack_from("<I", b, i + 57)[0]
                if 2 <= c <= 5000 and i + 65 + 8 * c <= e:
                    ns = struct.unpack_from("<%dQ" % c, b, i + 61)
                    if all(n in node_table for n in ns):
                        L.append(
                            (
                                f,
                                i,
                                u,
                                b[i + 52 : i + 57].hex(),
                                struct.unpack_from("<I", b, i + 61 + 8 * c)[0],
                                ns,
                            )
                        )
                        i += 65 + 8 * c
                        continue
            i += 1
print(len(overlays), len(areas))
pickle.dump((overlays, areas), open("map_areas.pkl", "wb"))
