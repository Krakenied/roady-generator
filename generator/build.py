"""visible_marks.pkl + hidden_marks.pkl -> finished mod package"""

import argparse
import collections
import io
import math
import os
import pickle
import struct
import zipfile

import numpy as np
from PIL import Image

from art import art
from icons import COLOURS, NAMES, icon
from legend import KEYS, LOCALES, legend, legend_texts
from tokens import encode_token

parser = argparse.ArgumentParser()
parser.add_argument("out")
parser.add_argument("--author", default="Krakenied")
parser.add_argument("--version", default="1.1")
parser.add_argument("--full-screen-map", action="store_true")
options = parser.parse_args()
OUT = options.out
OVER = 1  # 1 = draw over the game's own map areas
marks = pickle.load(open("visible_marks.pkl", "rb"))
node_table, node_tables = pickle.load(open("nodes.pkl", "rb"))
sectors = pickle.load(open("sectors.pkl", "rb"))
_c = pickle.load(open("covered_secret.pkl", "rb"))
marks = [
    (
        (l[:4] + ("road",) + l[5:])
        if l[4] == "sec" and tuple(np.round(l[2][0], 1)) + tuple(np.round(l[2][-1], 1)) in _c
        else l
    )
    for l in marks
]
COLOUR_INDEX = {c: 4 + i for i, c in enumerate("GDCBWH")}


def sector_name(x, z):
    """sector file containing a point"""
    return "sec%+05d%+05d.base" % (math.floor(x / 4000), math.floor(z / 4000))


def simplify(P, tol):
    """indices of the points to keep (Douglas-Peucker)"""
    keep = {0, len(P) - 1}
    st = [(0, len(P) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        A, B = P[a], P[b]
        d = B - A
        n = np.linalg.norm(d)
        Q = P[a + 1 : b] - A
        e = np.linalg.norm(Q, axis=1) if n < 1e-6 else np.abs(Q[:, 0] * d[1] - Q[:, 1] * d[0]) / n
        i = int(e.argmax())
        if e[i] > tol:
            keep.add(a + 1 + i)
            st += [(a, a + 1 + i), (a + 1 + i, b)]
    return sorted(keep)


OVERLAP = 0.8  # overlap of neighbouring pieces [m]
new = collections.defaultdict(list)  # file -> [(type,flags,payload,nodes)]
stats = collections.Counter()
hidden_marks = pickle.load(open("hidden_marks.pkl", "rb"))
for c, g, P, hw, kind, TG in marks + hidden_marks:
    X = P[:, [0, 2]]
    k = simplify(X, 2.0 if c == "H" else 0.6)
    t = np.gradient(X, axis=0) if TG is None else TG.copy()
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nr = np.stack([-t[:, 1], t[:, 0]], 1)
    for a, b in zip(k, k[1:]):
        if np.linalg.norm(X[a] - X[b]) < 0.5:
            continue
        # roads: two side strips; prefabs: one thin centre line
        wd = 7.0 if c == "H" else 10.0
        bands = (
            [(hw, hw + wd), (-hw - wd, -hw)]
            if kind == "road"
            else [(-hw, hw)] if kind == "edge" else [(-2.0, 2.0)] if kind in ("mid", "sec") else [(-2.5, 2.5)]
        )
        f = sector_name(*((X[a] + X[b]) / 2))
        if f not in sectors:
            stats["nosec"] += 1
            continue
        for lo, hi in bands:
            q = [X[a] + nr[a] * hi, X[b] + nr[b] * hi, X[b] + nr[b] * lo, X[a] + nr[a] * lo]
            d = X[b] - X[a]
            d = d / np.linalg.norm(d)
            # tight bend: collapse an inverted edge instead of leaving a hole
            if (q[1] - q[0]) @ d <= 0:
                q[0] = q[1] = (q[0] + q[1]) / 2
                stats["folded"] += 1
            if (q[2] - q[3]) @ d <= 0:
                q[2] = q[3] = (q[2] + q[3]) / 2
                stats["folded"] += 1
            q = [q[0] - d * OVERLAP, q[1] + d * OVERLAP, q[2] + d * OVERLAP, q[3] - d * OVERLAP]
            ys = [P[a, 1], P[b, 1], P[b, 1], P[a, 1]]
            new[f].append((42, OVER | g << 8, COLOUR_INDEX[c], [(u[0], y, u[1]) for u, y in zip(q, ys)]))
            stats["area", c] += 1
# icons: cluster same-category pieces, then one sign per cluster / per ~1200 m
parent = list(range(len(marks)))


def find_root(x):
    """representative of a group (union-find)"""
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


marks_in_cell = collections.defaultdict(list)
CELL = 60
for i, (c, g, P, hw, kd, _t) in enumerate(marks):
    for p in P[:: max(1, len(P) // 12)].tolist() + [P[-1].tolist()]:
        marks_in_cell[c, int(p[0] // CELL), int(p[2] // CELL)].append(i)
for (c, x, z), v in list(marks_in_cell.items()):
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            for j in marks_in_cell.get((c, x + dx, z + dz), ()):
                parent[find_root(j)] = find_root(v[0])
cl = collections.defaultdict(list)
for i in range(len(marks)):
    cl[find_root(i)].append(i)


def mark_length(i):
    """length in metres"""
    return float(np.linalg.norm(np.diff(marks[i][2], axis=0), axis=1).sum())


for v in cl.values():
    c = marks[v[0]][0]
    tot = sum(map(mark_length, v))
    if tot < 15:
        continue
    A = np.concatenate([marks[i][2] for i in v])
    G_ = np.concatenate([[marks[i][1]] * len(marks[i][2]) for i in v])
    ctr = A[:, [0, 2]].mean(0)
    order = np.argsort(np.linalg.norm(A[:, [0, 2]] - ctr, axis=1))
    pl = []
    for j in order:
        if all(np.hypot(*(A[j, [0, 2]] - q)) > 1200 for q in pl):
            pl.append(A[j, [0, 2]])
            f = sector_name(A[j, 0], A[j, 2])
            if f in sectors:
                new[f].append((18, int(G_[j]) << 8, encode_token("n_" + NAMES[c]), [tuple(A[j])]))
                stats["icon", c] += 1
print({k: v for k, v in stats.items()}, "sectors", len(new))
files = {}
uid = 0x6F00000000000001
assert max(node_table) < uid
for f, its in sorted(new.items()):
    b = sectors[f][1]
    p, cn, m = node_tables[f]
    ni = struct.unpack_from("<I", b, 16)[0]
    ib = []
    nb = []
    for ty, fl, pay, ns in its:
        iu = uid
        uid += 1
        nu = []
        for i, (x, y, z) in enumerate(ns):
            nu.append(uid)
            nb.append(
                struct.pack(
                    "<Q3i4fQQI",
                    uid,
                    round(x * 256),
                    round(y * 256),
                    round(z * 256),
                    1,
                    0,
                    0,
                    0,
                    0,
                    iu,
                    1 if i == 0 else 0,
                )
            )
            uid += 1
        A = np.array(ns)
        my = 101.25 if ty == 42 else 15.125
        mm = 15.125
        d1 = (A[:, 0] + A[:, 2]) / 2
        d2 = (A[:, 0] - A[:, 2]) / 2
        q = mm * math.sqrt(0.5)
        kd = struct.pack(
            "<10f",
            A[:, 0].min() - mm,
            A[:, 1].min() - my,
            A[:, 2].min() - mm,
            d1.min() - q,
            d2.min() - q,
            A[:, 0].max() + mm,
            A[:, 1].max() + my,
            A[:, 2].max() + mm,
            d1.max() + q,
            d2.max() + q,
        )
        h = struct.pack("<IQ", ty, iu) + kd + struct.pack("<IB", fl, 0x28)
        ib.append(
            h
            + (
                struct.pack("<I", len(nu)) + struct.pack("<%dQ" % len(nu), *nu) + struct.pack("<I", pay)
                if ty == 42
                else struct.pack("<QQ", pay, nu[0])
            )
        )
    files["map/europe/" + f] = (
        b[:16]
        + struct.pack("<I", ni + len(its))
        + b[20:p]
        + b"".join(ib)
        + struct.pack("<I", cn + len(nb))
        + b[p + 4 : p + 4 + 56 * cn]
        + b"".join(nb)
        + b[p + 4 + 56 * cn :]
    )


# definitions
def abgr_colour(c):
    """colour in the notation of map_data.sii"""
    return "0xFF%02X%02X%02X" % COLOURS[c][::-1]


map_data = open("def/def.scs/def/map_data.sii", encoding="utf8", newline="").read()
add = "".join(
    '\n\tmap_area_color_name[]: "%s"\n\tmap_area_color[]: %s\n\tmap_area_discovered_color[]: %s\n'
    % ("Roady_" + NAMES[c], abgr_colour(c), abgr_colour(c))
    for c in "GDCBWH"
)
mark = "\t# Map zoom related params"
nl = "\r\n" if "\r\n" in map_data else "\n"
assert map_data.count(mark) == 1
files["def/map_data.sii"] = map_data.replace(mark, add.replace("\n", nl).lstrip() + nl + mark).encode()
# icons
HD = bytearray(128)
struct.pack_into("<4s7I", HD, 0, b"DDS ", 124, 0x100F, 64, 64, 256, 0, 1)
struct.pack_into("<IIIIIIIII", HD, 76, 32, 0x41, 0, 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000, 0x1000)
TOBJ = bytes.fromhex(
    "010ab17000000000000000000000000000000000010000000200030302000202000100000001000000"
)  # header of a plain 2D texture object
for c in "GDCBW":
    im = Image.new("RGBA", (64, 64))
    ic = icon(c, 44)
    im.paste(ic, (10, 10))
    n = "material/ui/map/road/road_n_" + NAMES[c]
    files[n + ".dds"] = bytes(HD) + im.tobytes("raw", "BGRA")
    pth = ("/" + n + ".dds").encode()
    files[n + ".tobj"] = TOBJ[:40] + struct.pack("<Q", len(pth)) + pth
    files[n + ".mat"] = (
        'effect : "ui.rfx" {\n\ttexture : "texture" {\n\t\tsource : "road_n_%s.tobj"\n\t\tu_address : clamp\n\t\tv_address : clamp\n\t\tmip_filter : none\n\t}\n}\n'
        % NAMES[c]
    ).encode()
files["ui/world_map_map.sii"] = legend(options.full_screen_map)
for l in LOCALES:
    files["locale/%s/local_module.roady.sii" % l] = (
        "SiiNunit\n{\nlocalization_db : .localization\n{\n"
        + "".join('\tkey[]: "roady_%s"\n\tval[]: "%s"\n' % x for x in zip(KEYS, legend_texts(l)))
        + "}\n}\n"
    ).encode("utf8")
# manifest: every DLC whose sectors are changed is required
used = sorted({sectors[f][0] for f in new} - {"base_map"})
files["manifest.sii"] = (
    'SiiNunit\n{\nmod_package : .package_name\n{\n\tpackage_version: "%s"\n\tdisplay_name: "Roady"\n\tauthor: "%s"\n\tcategory[]: "map"\n\tcategory[]: "ui"\n\ticon: "icon.jpg"\n\tdescription_file: "description.txt"\n\tcompatible_versions[]: "1.62.*"\n%s}\n}\n'
    % (options.version, options.author, "".join('\tdlc_dependencies[]: "%s"\n' % u for u in used))
).encode()
files["description.txt"] = (
    """Roady marks unusual road surfaces and hidden roads on the world map.

Coloured borders: gravel (cyan), dirt / sand / mud (pink), cobblestone (green), concrete slabs (white), damaged asphalt (blue).
Red borders: a road the game does not draw on the map, but which can be entered. The thin line in the middle shows its surface.

Requires all map DLCs. Not compatible with ProMods and other map mods.%s
""" % (" Made for use with Full Screen Map: place Roady above it." if options.full_screen_map else "")
).encode()
q = io.BytesIO()
art(276, 162, 0.5, 0).save(q, "JPEG", quality=93)
files["icon.jpg"] = q.getvalue()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    for n, b in files.items():
        zf.writestr(n, b)
print(OUT, len(files), "files", round(os.path.getsize(OUT) / 1e6, 1), "MB")
