"""road looks -> road_looks.pkl, road items -> roads.pkl"""

import glob
import pickle
import re
import struct

from records import Road
from tokens import decode_token, encode_token

sectors = pickle.load(open("sectors.pkl", "rb"))
road_looks = {}
for f in sorted(glob.glob("def/*/def/world/road_look*.sii")):
    t = open(f, encoding="utf8", errors="replace").read()
    for m in re.finditer(
        r"^\s*road_look\s*:\s*road\.([a-z0-9_]+)\s*\{(.*?)^\s*\}",
        re.sub(r"#.*|//(?=\s).*", "", t),
        re.S | re.M,
    ):

        def g(k):
            return (re.findall(k + r':\s*"?([^"\n]*?)"?\s*(?:#.*)?$', m[2], re.M) or [None])[0]

        road_looks[m[1]] = dict(
            name=g("name"),
            template_right=g("template_right"),
            template_left=g("template_left"),
            lanes_right=re.findall(r"lanes_right\[\]:\s*(\S+)", m[2]),
            lanes_left=re.findall(r"lanes_left\[\]:\s*(\S+)", m[2]),
            offset=g("road_offset"),
        )
pickle.dump(road_looks, open("road_looks.pkl", "wb"))
rx = re.compile(
    b"(?=\3\0\0\0.{57}("
    + b"|".join(re.escape(struct.pack("<Q", encode_token(r))) for r in road_looks)
    + b"))",
    re.S,
)
roads = []
for f in sectors:
    if not f.endswith(".base"):
        continue
    b = sectors[f][1]
    for m in rx.finditer(b):
        p = m.start()
        q = struct.unpack_from("<Q40sI5B", b, p + 4)
        r = p + 61
        if r + 208 > len(b):
            continue
        t = struct.unpack_from("<9Q", b, r)
        l = struct.unpack_from("<3Q", b, r + 96)
        n0, n1, L = struct.unpack_from("<QQf", b, r + 188)
        roads.append(
            Road(
                sector=f,
                offset=p,
                uid=q[0],
                flags=b[p + 52 : p + 61].hex(),
                tokens=[decode_token(x) if x < 38**12 else "?" for x in t],
                materials=[decode_token(x) if x < 38**12 else "?" for x in l],
                start=n0,
                end=n1,
                length=L,
            )
        )
pickle.dump(roads, open("roads.pkl", "wb"))
print(len(roads))
print(len(road_looks), "looks")
